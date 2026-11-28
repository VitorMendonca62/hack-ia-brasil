from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile

from app import enfermeiros, prontuario
from app.assistente import responder
from app.contrato import PedidoVozTexto, RespostaVoz
from app.llm import transcrever

MAX_BYTES = 25 * 1024 * 1024
MAX_VOCABULARIO = 800

router = APIRouter()


def vocabulario_de(enfermeiro_id: str) -> str:
    partes = [e.nome for e in enfermeiros.enfermeiros()]
    prescricoes = []
    for pid in enfermeiros.enfermeiro(enfermeiro_id).leitos:
        partes.append(prontuario.paciente(pid).nome)
        prescricoes += [r.texto for r in prontuario.registros(pid) if r.tipo == "prescricao"]
    texto = ". ".join(partes + prescricoes)
    return texto[-MAX_VOCABULARIO:] if len(texto) > MAX_VOCABULARIO else texto


@router.post("/voz/texto")
async def voz_texto(pedido: PedidoVozTexto) -> RespostaVoz:
    return await responder(pedido.texto, pedido.enfermeiro_id, pedido.paciente_id, pedido.modo)


@router.post("/voz")
async def voz(
    arquivo: UploadFile,
    enfermeiro_id: Annotated[str, Form()],
    paciente_id: Annotated[str | None, Form()] = None,
    modo: Annotated[str | None, Form()] = None,
) -> RespostaVoz:
    dados = await arquivo.read()
    if len(dados) > MAX_BYTES:
        raise HTTPException(413, "Áudio maior que 25 MB")
    if not dados:
        raise HTTPException(400, "Áudio vazio")
    if modo not in (None, "", "passagem"):
        raise HTTPException(422, "Modo inválido")
    vocabulario = vocabulario_de(enfermeiro_id)
    texto = await transcrever(dados, arquivo.filename or "audio.webm", vocabulario)
    if not texto.strip():
        raise HTTPException(422, "Não entendi o áudio")
    return await responder(
        texto, enfermeiro_id, paciente_id or None, modo or None, transcricao=texto
    )
