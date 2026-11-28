from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from app import cache, llm
from app.contrato import Transcricao

AUDIO_EXEMPLO = Path(__file__).resolve().parents[2] / "data" / "audio" / "exemplo.mp3"

router = APIRouter()


async def transcrever_com_cache(
    nome: str, conteudo: bytes, tipo: str, vocabulario: str = ""
) -> str:
    chave = f"transcricao_{cache.chave(conteudo.hex())}"
    guardado = cache.ler(chave)
    if guardado is not None:
        return guardado["texto"]
    texto = await llm.transcrever_audio(nome, conteudo, tipo, vocabulario)
    cache.salvar(chave, {"texto": texto})
    return texto


@router.post("/transcricao")
async def transcrever(arquivo: UploadFile) -> Transcricao:
    conteudo = await arquivo.read()
    if not conteudo:
        raise HTTPException(400, "Áudio vazio")
    tipo = arquivo.content_type or "audio/webm"
    texto = await transcrever_com_cache(arquivo.filename or "audio.webm", conteudo, tipo)
    return Transcricao(texto=texto)


@router.post("/transcricao/exemplo")
async def transcrever_exemplo() -> Transcricao:
    if not AUDIO_EXEMPLO.exists():
        raise HTTPException(404, "O áudio de exemplo ainda não está em data/audio/exemplo.mp3")
    texto = await transcrever_com_cache("exemplo.mp3", AUDIO_EXEMPLO.read_bytes(), "audio/mpeg")
    return Transcricao(texto=texto)
