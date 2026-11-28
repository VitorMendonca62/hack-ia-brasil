from functools import lru_cache

import openai
from fastapi import APIRouter, Form, HTTPException, UploadFile
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.prebuilt import create_react_agent
from pydantic import BaseModel

from app import enfermeiros, passagem
from app.contrato import AcaoVoz, Passagem, RespostaVoz
from app.ferramentas import FERRAMENTAS
from app.llm import get_llm, traduzir_erro
from app.prompts import carregar_prompt
from app.prontuario import paciente, registros
from app.transcricao import transcrever_com_cache

router = APIRouter()


class PedidoTexto(BaseModel):
    texto: str
    enfermeiro_id: str
    paciente_id: str | None = None
    modo: str | None = None
    para: str | None = None


@lru_cache
def agente():
    return create_react_agent(get_llm(), FERRAMENTAS, prompt=carregar_prompt("assistente"))


def mensagem(texto: str, enfermeiro_id: str, paciente_id: str | None, modo: str | None) -> str:
    e = enfermeiros.buscar(enfermeiro_id)
    leitos = ", ".join(
        f"{pid} (leito {paciente(pid).leito}, {paciente(pid).nome})" for pid in e.leitos
    )
    na_tela = paciente_id or "nenhum"
    return (
        f"[Contexto] Quem fala: {e.nome} (id {e.id}, plantão {e.turno}). "
        f"Escala: {leitos}. Paciente aberto na tela: {na_tela}. "
        f"Modo: {modo or 'livre'}.\n\n[Fala] {texto}"
    )


def acoes(mensagens) -> list[AcaoVoz]:
    resultados = {m.tool_call_id: m.content for m in mensagens if isinstance(m, ToolMessage)}
    lista = []
    for m in mensagens:
        if isinstance(m, AIMessage):
            for chamada in m.tool_calls:
                lista.append(
                    AcaoVoz(
                        tool=chamada["name"],
                        argumentos=chamada["args"],
                        resultado=str(resultados.get(chamada["id"], "")),
                    )
                )
    return lista


def resposta_passagem(p: Passagem) -> str:
    para = enfermeiros.buscar(p.para).nome
    faltaram = [paciente(i.paciente_id).leito for i in p.pacientes if not i.mencionado_no_audio]
    texto = f"Passagem pronta para {para}, com {len(p.pacientes)} pacientes."
    if faltaram:
        texto += " Não mencionados no áudio: " + ", ".join(f"leito {n}" for n in faltaram) + "."
    return texto + f" É a passagem do seu plantão para {para}? Revise e toque em Enviar."


async def passagem_direta(texto: str, enfermeiro_id: str, para: str) -> RespostaVoz:
    nova = await passagem.preparar(enfermeiro_id, para, texto)
    acao = AcaoVoz(tool="preparar_passagem", argumentos={"para": para}, resultado=nova.id)
    return RespostaVoz(
        transcricao=texto,
        resposta=resposta_passagem(nova),
        acoes=[acao],
        fontes=[],
        registros=[],
        passagem=nova,
    )


async def responder(
    texto: str,
    enfermeiro_id: str,
    paciente_id: str | None = None,
    modo: str | None = None,
    para: str | None = None,
) -> RespostaVoz:
    if not texto.strip():
        raise HTTPException(400, "Não deu para entender a fala")
    if paciente_id:
        registros(paciente_id)
    if modo == "passagem" and para:
        return await passagem_direta(texto, enfermeiro_id, para)

    saida = {"registros": [], "fontes": [], "passagem": None}
    config = {
        "configurable": {
            "enfermeiro_id": enfermeiro_id,
            "paciente_id": paciente_id,
            "transcricao": texto,
            "saida": saida,
        },
        "recursion_limit": 12,
    }
    pedido = {"messages": [("user", mensagem(texto, enfermeiro_id, paciente_id, modo))]}
    try:
        estado = await agente().ainvoke(pedido, config)
    except openai.APIError as exc:
        raise traduzir_erro(exc) from exc

    nova = saida["passagem"]
    final = estado["messages"][-1]
    return RespostaVoz(
        transcricao=texto,
        resposta=final.content if isinstance(final.content, str) else str(final.content),
        acoes=acoes(estado["messages"]),
        fontes=saida["fontes"],
        registros=saida["registros"],
        passagem=nova,
    )


def vocabulario(enfermeiro_id: str) -> str:
    termos = []
    for pid in enfermeiros.buscar(enfermeiro_id).leitos:
        termos.append(paciente(pid).nome)
        termos += [r.texto for r in registros(pid) if r.tipo == "prescricao"][-1:]
    return " ".join(termos)[:800]


@router.post("/voz/texto")
async def voz_texto(pedido: PedidoTexto) -> RespostaVoz:
    return await responder(**pedido.model_dump())


@router.post("/voz")
async def voz(
    arquivo: UploadFile,
    enfermeiro_id: str = Form(...),
    paciente_id: str | None = Form(None),
    modo: str | None = Form(None),
    para: str | None = Form(None),
) -> RespostaVoz:
    conteudo = await arquivo.read()
    if not conteudo:
        raise HTTPException(400, "Áudio vazio")
    texto = await transcrever_com_cache(
        arquivo.filename or "audio.webm",
        conteudo,
        arquivo.content_type or "audio/webm",
        vocabulario(enfermeiro_id),
    )
    return await responder(texto, enfermeiro_id, paciente_id, modo, para)
