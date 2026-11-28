# dono: A
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from contrato import NovoRegistro, Paciente, Prontuario, Registro

PASTA_PACIENTES = Path(__file__).parent.parent / "data" / "pacientes"

router = APIRouter()


def carregar():
    dados = {}
    for arquivo in sorted(PASTA_PACIENTES.glob("*.json")):
        conteudo = json.loads(arquivo.read_text(encoding="utf-8"))
        paciente = Paciente(**conteudo["paciente"])
        registros = [Registro(**r) for r in conteudo["registros"]]
        dados[paciente.id] = Prontuario(paciente=paciente, registros=registros)
    return dados


PRONTUARIOS = carregar()


def buscar(paciente_id: str) -> Prontuario:
    if paciente_id not in PRONTUARIOS:
        raise HTTPException(404, f"paciente {paciente_id} não encontrado")
    return PRONTUARIOS[paciente_id]


def normalizar(texto: str) -> str:
    return " ".join(texto.split()).lower()


def trecho_existe(paciente_id: str, registro_id: str, trecho: str) -> bool:
    prontuario = PRONTUARIOS.get(paciente_id)
    if not prontuario:
        return False
    for r in prontuario.registros:
        if r.id == registro_id:
            return normalizar(trecho) in normalizar(r.texto)
    return False


@router.get("/pacientes", response_model=list[Paciente])
def listar_pacientes():
    return [p.paciente for p in PRONTUARIOS.values()]


@router.get("/pacientes/{paciente_id}/prontuario", response_model=Prontuario)
def ver_prontuario(paciente_id: str):
    return buscar(paciente_id)


@router.post("/pacientes/{paciente_id}/registros", response_model=Registro)
def criar_registro(paciente_id: str, novo: NovoRegistro):
    prontuario = buscar(paciente_id)
    registro = Registro(id=f"{paciente_id}-r{len(prontuario.registros) + 1}", **novo.model_dump())
    prontuario.registros.append(registro)
    return registro
