import json
import logging
import time

import openai
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from langgraph.prebuilt import create_react_agent
from pydantic import BaseModel

from app.contrato import AcaoVoz, Fonte, Passagem, Registro, RespostaVoz
from app.enfermeiros import enfermeiro
from app.ferramentas import FERRAMENTAS
from app.llm import get_llm, traduzir_erro
from app.prompts import PROMPT_ASSISTENTE

log = logging.getLogger(__name__)

AVISO_PASSAGEM = "(O enfermeiro apertou 'Passar plantão': esta fala é uma passagem de plantão.)"


def montar(llm=None):
    return create_react_agent(llm or get_llm(), FERRAMENTAS, prompt=PROMPT_ASSISTENTE)


async def responder(
    texto: str,
    enfermeiro_id: str,
    paciente_id: str | None = None,
    modo: str | None = None,
    transcricao: str = "",
    agente=None,
) -> RespostaVoz:
    enfermeiro(enfermeiro_id)
    transcricao = transcricao or texto
    fala = texto
    if paciente_id:
        fala += f"\n\n(Paciente aberto na tela: {paciente_id})"
    if modo == "passagem":
        fala += f"\n\n{AVISO_PASSAGEM}"
    config = {
        "configurable": {
            "enfermeiro_id": enfermeiro_id,
            "paciente_id": paciente_id,
            "transcricao": transcricao,
        },
        "recursion_limit": 12,
    }
    inicio = time.monotonic()
    try:
        estado = await (agente or montar()).ainvoke({"messages": [("user", fala)]}, config)
    except GraphRecursionError:
        log.warning("agente estourou o recursion_limit")
        return RespostaVoz(
            transcricao=transcricao,
            resposta="Não consegui concluir. Tente de novo.",
            acoes=[],
            fontes=[],
            registros=[],
        )
    except openai.APIError as exc:
        raise traduzir_erro(exc) from exc
    resposta = montar_resposta(estado["messages"], transcricao)
    log.info(
        "voz em %.1fs, tools: %s",
        time.monotonic() - inicio,
        [a.tool for a in resposta.acoes],
    )
    return resposta


def _serializar(artifact) -> str:
    if isinstance(artifact, BaseModel):
        return artifact.model_dump_json()
    return json.dumps(artifact, ensure_ascii=False, default=lambda o: o.model_dump())


def montar_resposta(mensagens: list, transcricao: str) -> RespostaVoz:
    saidas = {m.tool_call_id: m for m in mensagens if isinstance(m, ToolMessage)}
    acoes, registros, fontes, faltas, passagem = [], [], [], [], None
    for m in mensagens:
        if not isinstance(m, AIMessage):
            continue
        for chamada in m.tool_calls:
            saida = saidas.get(chamada["id"])
            if saida is None or saida.status == "error":
                continue
            artifact = saida.artifact
            resultado = saida.content if artifact is None else _serializar(artifact)
            acoes.append(
                AcaoVoz(tool=chamada["name"], argumentos=chamada["args"], resultado=resultado)
            )
            if isinstance(artifact, Registro):
                registros.append(artifact)
                if "Faltou registrar:" in saida.content:
                    faltas.append(saida.content.split("Faltou registrar:", 1)[1].strip())
            elif isinstance(artifact, Passagem):
                passagem = artifact
            elif isinstance(artifact, dict):
                for ponto in artifact.get("pontos", []):
                    for f in ponto.fontes:
                        if f not in fontes:
                            fontes.append(Fonte(**f.model_dump()))
    finais = [m for m in mensagens if isinstance(m, AIMessage) and not m.tool_calls]
    resposta = finais[-1].content if finais else ""
    resposta = resposta if isinstance(resposta, str) else str(resposta)
    for falta in faltas:
        if "faltou registrar" not in resposta.lower():
            resposta = f"{resposta} Faltou registrar: {falta}".strip()
    return RespostaVoz(
        transcricao=transcricao,
        resposta=resposta,
        acoes=acoes,
        fontes=fontes,
        registros=registros,
        passagem=passagem,
    )
