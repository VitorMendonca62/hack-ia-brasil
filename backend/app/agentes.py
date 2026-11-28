import logging
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import llm
from app.contrato import Achado, Fonte, Gravidade, Paciente, Registro, RespostaAgente
from app.prompts import carregar_prompt
from app.prontuario import normalizar, paciente, registros, trecho_existe

log = logging.getLogger(__name__)

AGENTES = ("clinico", "enfermagem", "farmacia", "nutricao")
LIMITE = 3


class AchadoModelo(BaseModel):
    titulo: str
    gravidade: Gravidade
    explicacao: str
    acao_sugerida: str
    fontes: list[Fonte]


class RespostaModelo(BaseModel):
    achados: list[AchadoModelo]


def formatar_registro(r: Registro) -> str:
    return f"[{r.id} | {r.tipo} | Dia {r.dia} {r.hora} | {r.autor}] {r.texto}"


def cabecalho(p: Paciente) -> str:
    return (
        f"Paciente de {p.idade} anos. Motivo da internação: {p.motivo_internacao} "
        f"Hoje é o dia {p.dia_internacao} de internação."
    )


def montar_prompt(agente: str, paciente_id: str) -> str:
    linhas = [formatar_registro(r) for r in registros(paciente_id) if r.tipo != "passagem"]
    partes = [
        carregar_prompt(agente),
        carregar_prompt("comum"),
        "## Paciente",
        cabecalho(paciente(paciente_id)),
        "## Prontuário",
        "\n".join(linhas),
    ]
    return "\n\n".join(partes)


def fontes_validas(paciente_id: str, fontes: list[Fonte]) -> list[Fonte]:
    vistas = set()
    validas = []
    for f in fontes:
        registro_id = f.registro_id.strip()
        chave = (registro_id, normalizar(f.trecho))
        if chave in vistas or not trecho_existe(paciente_id, registro_id, f.trecho):
            continue
        vistas.add(chave)
        validas.append(Fonte(registro_id=registro_id, trecho=f.trecho))
    return validas


def validar(paciente_id: str, agente: str, brutos: list[AchadoModelo]) -> tuple[list[Achado], int]:
    achados = []
    descartados = 0
    for bruto in brutos:
        fontes = fontes_validas(paciente_id, bruto.fontes)
        if not fontes:
            descartados += 1
            continue
        if len(achados) < LIMITE:
            dados = bruto.model_dump(exclude={"fontes"})
            achados.append(
                Achado(id=f"{agente}-{len(achados) + 1}", agente=agente, fontes=fontes, **dados)
            )
    return achados, descartados


router = APIRouter()


@router.post("/pacientes/{paciente_id}/agentes/{agente}")
async def revisar(paciente_id: str, agente: str) -> RespostaAgente:
    if agente not in AGENTES:
        raise HTTPException(404, f"Agente {agente} não existe")
    prompt = montar_prompt(agente, paciente_id)
    inicio = time.perf_counter()
    resposta = await llm.gerar_json_async(prompt, RespostaModelo)
    achados, descartados = validar(paciente_id, agente, resposta.achados)
    log.info(
        "agente=%s paciente=%s %.1fs achados=%d descartados=%d",
        agente,
        paciente_id,
        time.perf_counter() - inicio,
        len(achados),
        descartados,
    )
    return RespostaAgente(agente=agente, achados=achados, descartados=descartados)
