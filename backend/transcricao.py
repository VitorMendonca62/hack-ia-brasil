# dono: C
from fastapi import APIRouter, UploadFile

from contrato import Transcricao

router = APIRouter()


@router.post("/transcricao", response_model=Transcricao)
async def transcrever(audio: UploadFile):
    await audio.read()
    return {"texto": "Paciente estável, sem queixas, aceitando dieta."}
