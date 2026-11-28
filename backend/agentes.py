# dono: B
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from contrato import Achado, RespostaAgente
from prontuario import buscar

MOCK = Path(__file__).parent.parent / "data" / "mocks" / "achados.json"
AGENTES = ["clinico", "enfermagem", "farmacia", "nutricao"]

router = APIRouter()


@router.post("/pacientes/{paciente_id}/agentes/{agente}", response_model=RespostaAgente)
def rodar_agente(paciente_id: str, agente: str):
    if agente not in AGENTES:
        raise HTTPException(404, f"agente {agente} não existe")
    buscar(paciente_id)
    achados = [Achado(**a) for a in json.loads(MOCK.read_text(encoding="utf-8"))]
    return {"agente": agente, "achados": [a for a in achados if a.agente == agente]}
