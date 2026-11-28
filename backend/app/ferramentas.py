import inspect
import logging
import re
import unicodedata
from datetime import datetime
from difflib import SequenceMatcher

from fastapi import HTTPException
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import ToolException, tool
from pydantic import BaseModel

from app import enfermeiros, evolucao, prontuario
from app.contrato import Ponto, Registro
from app.llm import gerar_json_async
from app.prompts import ENFERMAGEM, PROMPT_RESUMO

log = logging.getLogger(__name__)


class SaidaResumo(BaseModel):
    pontos: list[Ponto]


def _sessao(config: RunnableConfig) -> dict:
    return config.get("configurable", {})


def formatar(registros: list[Registro]) -> str:
    return "\n".join(
        f"[{r.id} | {r.tipo} | Dia {r.dia} {r.hora} | {r.autor}] {r.texto}" for r in registros
    )


def _texto_pontos(pontos: list[Ponto]) -> str:
    linhas = [f"- {p.texto} ({', '.join(f.registro_id for f in p.fontes)})" for p in pontos]
    return "\n".join(linhas) or "Nenhum ponto com fonte válida."


IGNORAR = {
    "seu",
    "sr",
    "senhor",
    "dona",
    "sra",
    "senhora",
    "paciente",
    "leito",
    "o",
    "a",
    "do",
    "da",
    "de",
    "dos",
    "das",
    "e",
    "no",
    "na",
}


def _palavras(texto: str) -> list[str]:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return [p for p in re.findall(r"[a-z]+", sem_acento.lower()) if p not in IGNORAR]


def _parecida(a: str, b: str) -> bool:
    return a == b or (len(a) > 3 and SequenceMatcher(None, a, b).ratio() >= 0.8)


def resolver_paciente(referencia: str) -> tuple[str | None, str]:
    pacientes = prontuario.listar_pacientes()
    if any(p.id == referencia for p in pacientes):
        return referencia, ""
    numeros = {int(n) for n in re.findall(r"\d+", referencia)}
    por_leito = {p.id for p in pacientes if p.leito in numeros}
    palavras = _palavras(referencia)
    pontos = {
        p.id: sum(any(_parecida(a, b) for b in _palavras(p.nome)) for a in palavras)
        for p in pacientes
    }
    melhor = max(pontos.values(), default=0)
    por_nome = {pid for pid, n in pontos.items() if n and n == melhor}
    opcoes = "; ".join(f"{p.id} (leito {p.leito}, {p.nome})" for p in pacientes)
    if por_leito and por_nome and not por_leito & por_nome:
        return (
            None,
            f"Nome e leito de '{referencia}' não batem. Pacientes: {opcoes}. Pergunte qual é.",
        )
    achados = por_leito & por_nome if por_leito and por_nome else por_leito or por_nome
    if len(achados) == 1:
        return achados.pop(), ""
    motivo = "ambíguo" if achados else "não encontrado"
    return None, f"Paciente '{referencia}' {motivo}. Pacientes: {opcoes}. Pergunte qual é."


async def _talvez_await(valor):
    return await valor if inspect.isawaitable(valor) else valor


@tool(response_format="content_and_artifact")
def listar_pacientes(config: RunnableConfig) -> tuple[str, None]:
    """Lista os pacientes (leitos) do enfermeiro que está falando."""
    try:
        leitos = enfermeiros.enfermeiro(_sessao(config).get("enfermeiro_id", "")).leitos
    except HTTPException as exc:
        raise ToolException(exc.detail) from exc
    linhas = []
    for pid in leitos:
        p = prontuario.paciente(pid)
        linhas.append(f"{p.id}: {p.nome}, leito {p.leito}, {p.idade} anos, {p.motivo_internacao}")
    return "\n".join(linhas), None


@tool(response_format="content_and_artifact")
def ler_prontuario(
    paciente_id: str,
    config: RunnableConfig,
    tipos: list[str] | None = None,
    desde_dia: int | None = None,
) -> tuple[str, None]:
    """Lê os registros de um paciente (id, leito ou nome falado), com filtro por tipo e dia."""
    paciente_id, erro = resolver_paciente(paciente_id)
    if erro:
        raise ToolException(erro)
    registros = prontuario.registros(paciente_id)
    escolhidos = [
        r
        for r in registros
        if (not tipos or r.tipo in tipos) and (desde_dia is None or r.dia >= desde_dia)
    ]
    return formatar(escolhidos) or "Nenhum registro encontrado.", None


@tool(response_format="content_and_artifact")
def registrar_evolucao(
    paciente_id: str, texto: str, config: RunnableConfig
) -> tuple[str, Registro | None]:
    """Registra em rascunho a evolução ditada; paciente_id aceita id, leito ou nome falado."""
    sessao = _sessao(config)
    paciente_id, erro = resolver_paciente(paciente_id)
    if erro:
        raise ToolException(erro)
    try:
        p = prontuario.paciente(paciente_id)
        autor = enfermeiros.enfermeiro(sessao.get("enfermeiro_id", "")).nome
    except HTTPException as exc:
        raise ToolException(exc.detail) from exc
    ditado = sessao.get("transcricao") or ""
    corpo = texto + (f"\n\nDitado: {ditado}" if ditado else "")
    registro = prontuario.adicionar_registro(
        paciente_id,
        {
            "tipo": "enfermagem",
            "status": "rascunho",
            "dia": p.dia_internacao,
            "hora": datetime.now().strftime("%H:%M"),
            "autor": autor,
            "texto": corpo,
        },
    )
    return f"Registrou {registro.id} em rascunho.", registro


@tool(response_format="content_and_artifact")
async def rascunhar_evolucao(paciente_id: str, config: RunnableConfig):
    """Rascunha a evolução de enfermagem das últimas 24 horas, por sistemas, a partir do ditado."""
    sessao = _sessao(config)
    paciente_id, erro = resolver_paciente(paciente_id)
    if erro:
        return erro, None
    try:
        registro, lista = await evolucao.rascunhar(
            paciente_id, sessao.get("enfermeiro_id", ""), sessao.get("transcricao") or ""
        )
    except (ValueError, HTTPException) as exc:
        return f"Não foi possível rascunhar a evolução: {_motivo(exc)}", None
    texto = f"Rascunhou {registro.id} em rascunho."
    if lista:
        texto += " Faltou registrar: " + "; ".join(lista) + "."
    return texto, registro


@tool(response_format="content_and_artifact")
async def resumir_paciente(paciente_id: str, config: RunnableConfig) -> tuple[str, dict | None]:
    """Resume um paciente (id, leito ou nome falado), cada ponto com a fonte no prontuário."""
    paciente_id, erro = resolver_paciente(paciente_id)
    if erro:
        raise ToolException(erro)
    registros = prontuario.registros(paciente_id)
    prompt = PROMPT_RESUMO.replace("{criterios}", ENFERMAGEM).replace(
        "{prontuario}", formatar(registros)
    )
    bruto = await gerar_json_async(prompt, SaidaResumo)
    pontos = []
    for ponto in bruto.get("pontos", []):
        fontes = prontuario.fontes_validas(paciente_id, ponto.get("fontes", []))
        if fontes:
            pontos.append(Ponto(texto=ponto["texto"], fontes=fontes))
    descartados = len(bruto.get("pontos", [])) - len(pontos)
    log.info("resumo %s: %d pontos, %d descartados", paciente_id, len(pontos), descartados)
    return _texto_pontos(pontos), {"pontos": pontos}


@tool(response_format="content_and_artifact")
def listar_enfermeiros(config: RunnableConfig) -> tuple[str, None]:
    """Lista os enfermeiros da escala, para descobrir o id de quem assume o plantão."""
    linhas = [f"{e.id}: {e.nome} ({e.turno})" for e in enfermeiros.enfermeiros()]
    return "\n".join(linhas), None


@tool(response_format="content_and_artifact")
async def preparar_passagem(para: str, paciente_ids: list[str], config: RunnableConfig):
    """Prepara a passagem de plantão do enfermeiro que fala para quem assume, com os leitos dele."""
    from app import passagem

    sessao = _sessao(config)
    ids = []
    for referencia in paciente_ids:
        pid, erro = resolver_paciente(referencia)
        if erro:
            raise ToolException(f"Não foi possível preparar a passagem: {erro}")
        ids.append(pid)
    try:
        ps = await _talvez_await(
            passagem.preparar(
                sessao.get("enfermeiro_id", ""), para, ids, sessao.get("transcricao", "")
            )
        )
    except (ValueError, HTTPException) as exc:
        raise ToolException(f"Não foi possível preparar a passagem: {_motivo(exc)}") from exc
    return f"Passagem {ps.id} preparada de {ps.de} para {ps.para}.", ps


@tool(response_format="content_and_artifact")
async def entregar_passagem(passagem_id: str, config: RunnableConfig):
    """Entrega a passagem de plantão preparada para o enfermeiro que assume."""
    from app import passagem

    try:
        ps = await _talvez_await(passagem.entregar(passagem_id))
    except (ValueError, KeyError, HTTPException) as exc:
        raise ToolException(f"Não foi possível entregar a passagem: {_motivo(exc)}") from exc
    return f"Passagem {ps.id} entregue para {ps.para}.", ps


def _motivo(exc: Exception) -> str:
    return exc.detail if isinstance(exc, HTTPException) else str(exc)


FERRAMENTAS = [
    listar_pacientes,
    ler_prontuario,
    registrar_evolucao,
    rascunhar_evolucao,
    resumir_paciente,
    listar_enfermeiros,
    preparar_passagem,
    entregar_passagem,
]

for _ferramenta in FERRAMENTAS:
    _ferramenta.handle_tool_error = True
