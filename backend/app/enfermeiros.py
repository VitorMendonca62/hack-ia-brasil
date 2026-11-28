import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.contrato import Enfermeiro

ARQUIVO = Path(__file__).resolve().parents[2] / "data" / "enfermeiros.json"

_enfermeiros = {e["id"]: Enfermeiro(**e) for e in json.loads(ARQUIVO.read_text(encoding="utf-8"))}


def enfermeiros() -> list[Enfermeiro]:
    return list(_enfermeiros.values())


def enfermeiro(enfermeiro_id: str) -> Enfermeiro:
    if enfermeiro_id not in _enfermeiros:
        raise HTTPException(404, f"Enfermeiro {enfermeiro_id} não encontrado")
    return _enfermeiros[enfermeiro_id]


router = APIRouter()


@router.get("/enfermeiros")
def listar_enfermeiros() -> list[Enfermeiro]:
    return enfermeiros()
