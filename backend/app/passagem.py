import asyncio
import re
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import enfermeiros
from app.cache import gerar_json_async
from app.contrato import (
    AcaoIPASS,
    Fonte,
    NotaIPASS,
    Passagem,
    PassagemPaciente,
    PontoIPASS,
    Registro,
)
from app.prompts import carregar_prompt
from app.prontuario import (
    adicionar_registro,
    buscar_registro,
    normalizar,
    paciente,
    registros,
    remover_registro,
    trecho_existe,
)

router = APIRouter()

_passagens: dict[str, Passagem] = {}


class FonteModelo(BaseModel):
    registro_id: str
    trecho: str


class ItemModelo(BaseModel):
    texto: str
    fontes: list[FonteModelo]


class NotaModelo(BaseModel):
    gravidade_geral: Literal["estavel", "atencao", "instavel"]
    resumo: str
    pontos: list[ItemModelo]
    acoes: list[ItemModelo]
    contingencias: str


class PedidoCiente(BaseModel):
    sintese_receptor: str = ""


def agora() -> str:
    return datetime.now().strftime("%H:%M")


def linha(r: Registro) -> str:
    return f"[{r.id} | {r.tipo} | Dia {r.dia} {r.hora} | {r.autor}] {r.texto}"


def montar_prompt(paciente_id: str, audio: str | None) -> str:
    p = paciente(paciente_id)
    linhas = [linha(r) for r in registros(paciente_id) if r.tipo != "passagem"]
    partes = [
        carregar_prompt("passagem"),
        "## Paciente",
        f"Leito {p.leito}, {p.nome}, {p.idade} anos. Internado por: {p.motivo_internacao} "
        f"Hoje é o dia {p.dia_internacao} de internação.",
        "## Prontuário",
        "\n".join(linhas),
        "## Áudio da passagem",
        audio if audio else "(este paciente não foi mencionado no áudio)",
    ]
    return "\n\n".join(partes)


def fontes_validas(paciente_id: str, fontes, audio: str | None, audio_id: str) -> list[Fonte]:
    validas = []
    for f in fontes:
        trecho = f["trecho"].strip()
        if f["registro_id"].upper().startswith("AUDIO"):
            ok = bool(audio and trecho and normalizar(trecho) in normalizar(audio))
            registro_id = audio_id
        else:
            registro_id = f["registro_id"].strip()
            ok = trecho_existe(paciente_id, registro_id, trecho)
            if ok and buscar_registro(paciente_id, registro_id).tipo == "passagem":
                ok = False
        fonte = Fonte(registro_id=registro_id, trecho=trecho)
        if ok and fonte not in validas:
            validas.append(fonte)
    return validas


def validar_nota(paciente_id: str, dados: dict, audio: str | None, audio_id: str) -> NotaIPASS:
    pontos = []
    for item in dados["pontos"]:
        fontes = fontes_validas(paciente_id, item["fontes"], audio, audio_id)
        if fontes:
            pontos.append(PontoIPASS(texto=item["texto"], fontes=fontes))
    acoes = []
    for item in dados["acoes"]:
        fontes = fontes_validas(paciente_id, item["fontes"], audio, audio_id)
        if fontes:
            acoes.append(AcaoIPASS(texto=item["texto"], fontes=fontes))
    return NotaIPASS(
        gravidade_geral=dados["gravidade_geral"],
        resumo=dados["resumo"],
        pontos=pontos,
        acoes=acoes,
        contingencias=dados["contingencias"],
        sintese_receptor="",
    )


async def escrever_nota(paciente_id: str, audio: str | None = None, audio_id: str = "AUDIO"):
    prompt = montar_prompt(paciente_id, audio)
    dados = await gerar_json_async(prompt, NotaModelo, f"{paciente_id}_passagem")
    return validar_nota(paciente_id, dados, audio, audio_id)


def gravar_nota(paciente_id: str, nota: NotaIPASS, autor: str) -> Registro:
    for r in list(registros(paciente_id)):
        if r.tipo == "passagem" and r.status == "rascunho":
            remover_registro(paciente_id, r.id)
    return adicionar_registro(
        paciente_id,
        {
            "tipo": "passagem",
            "dia": paciente(paciente_id).dia_internacao,
            "hora": agora(),
            "autor": autor,
            "texto": nota.resumo,
            "status": "rascunho",
            "nota": nota,
        },
    )


def mencionado(paciente_id: str, transcricao: str) -> bool:
    p = paciente(paciente_id)
    texto = normalizar(transcricao)
    palavras = set(re.findall(r"\w+", texto))
    nomes = [n for n in normalizar(p.nome).split() if len(n) > 3]
    return f"leito {p.leito}" in texto or any(n in palavras for n in nomes)


def proximo_id() -> str:
    return f"PS-{len(_passagens) + 1}"


async def preparar(
    de_id: str, para_id: str, transcricao: str, paciente_ids: list[str] | None = None
) -> Passagem:
    de = enfermeiros.buscar(de_id)
    para = enfermeiros.buscar(para_id)
    if para.id == de.id:
        raise HTTPException(400, "A passagem precisa ser para outro enfermeiro")
    fora = [pid for pid in paciente_ids or [] if pid not in de.leitos]
    if fora:
        raise HTTPException(400, f"Fora da escala de {de.nome}: {', '.join(fora)}")
    leitos = [pid for pid in de.leitos if pid in para.leitos]
    if not leitos:
        raise HTTPException(400, f"{para.nome} não assume nenhum paciente de {de.nome}")

    passagem_id = proximo_id()
    audio_id = f"AUDIO-{passagem_id}"
    citados = {pid: mencionado(pid, transcricao) for pid in leitos}
    for pid in paciente_ids or []:
        if pid in citados:
            citados[pid] = True

    notas = await asyncio.gather(
        *[escrever_nota(pid, transcricao if citados[pid] else None, audio_id) for pid in leitos]
    )
    pacientes = []
    for pid, nota in zip(leitos, notas, strict=True):
        registro = gravar_nota(pid, nota, de.nome)
        pacientes.append(
            PassagemPaciente(
                paciente_id=pid, registro_id=registro.id, mencionado_no_audio=citados[pid]
            )
        )
    passagem = Passagem(
        id=passagem_id,
        de=de.id,
        para=para.id,
        criada_em=datetime.now().strftime("%Y-%m-%d %H:%M"),
        transcricao=transcricao,
        pacientes=pacientes,
    )
    _passagens[passagem.id] = passagem
    return passagem


def buscar(passagem_id: str) -> Passagem:
    if passagem_id not in _passagens:
        raise HTTPException(404, f"Passagem {passagem_id} não encontrada")
    return _passagens[passagem_id]


def entregar(passagem_id: str) -> Passagem:
    passagem = buscar(passagem_id)
    if passagem.status == "rascunho":
        passagem.status = "entregue"
    return passagem


def assinar(paciente_id: str, registro_id: str, autor: str | None = None) -> Registro:
    registro = buscar_registro(paciente_id, registro_id)
    if registro is None:
        raise HTTPException(404, f"Registro {registro_id} não encontrado")
    if registro.status != "rascunho":
        raise HTTPException(400, "Só rascunhos podem ser assinados")
    registro.status = "assinado"
    registro.hora = agora()
    if autor:
        registro.autor = autor
    return registro


@router.get("/enfermeiros/{enfermeiro_id}/passagens")
def caixa(enfermeiro_id: str) -> list[Passagem]:
    enfermeiros.buscar(enfermeiro_id)
    return [p for p in _passagens.values() if p.para == enfermeiro_id and p.status != "rascunho"]


@router.get("/passagens/{passagem_id}")
def ver(passagem_id: str) -> Passagem:
    return buscar(passagem_id)


@router.post("/passagens/{passagem_id}/enviar")
def enviar(passagem_id: str) -> Passagem:
    return entregar(passagem_id)


@router.post("/passagens/{passagem_id}/ciente")
def ciente(passagem_id: str, pedido: PedidoCiente) -> Passagem:
    passagem = buscar(passagem_id)
    if passagem.status == "rascunho":
        raise HTTPException(400, "A passagem ainda não foi entregue")
    if passagem.status == "ciente":
        return passagem
    de = enfermeiros.buscar(passagem.de)
    para = enfermeiros.buscar(passagem.para)
    for item in passagem.pacientes:
        registro = buscar_registro(item.paciente_id, item.registro_id)
        if registro is not None and registro.status == "rascunho":
            registro.nota.sintese_receptor = pedido.sintese_receptor
            assinar(item.paciente_id, item.registro_id, f"{de.nome} · Ciente: {para.nome}")
    passagem.status = "ciente"
    passagem.ciente_em = agora()
    return passagem


@router.post("/pacientes/{paciente_id}/registros/{registro_id}/assinar")
def assinar_registro(paciente_id: str, registro_id: str) -> Registro:
    return assinar(paciente_id, registro_id)
