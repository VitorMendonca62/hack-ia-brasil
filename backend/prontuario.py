# dono: A
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from contrato import NovoRegistro, Paciente, Registro

PASTA_DADOS = Path(__file__).resolve().parent.parent / "data" / "pacientes"
PREFIXOS = {
    "evolucao": "EV",
    "enfermagem": "EN",
    "prescricao": "PR",
    "exame": "EX",
    "nutricao": "NU",
    "passagem": "PA",
}

_pacientes: dict[str, Paciente] = {}
_registros: dict[str, list[Registro]] = {}
_maior: dict[str, dict[str, int]] = {}


def carregar():
    _pacientes.clear()
    _registros.clear()
    _maior.clear()
    for arquivo in sorted(PASTA_DADOS.glob("*.json")):
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        p = Paciente(**dados["paciente"])
        _pacientes[p.id] = p
        _registros[p.id] = [Registro(**r) for r in dados["registros"]]
        _maior[p.id] = {}
        for r in _registros[p.id]:
            prefixo, numero = r.id.split("-")
            _maior[p.id][prefixo] = max(_maior[p.id].get(prefixo, 0), int(numero))


def normalizar(texto: str) -> str:
    return " ".join(texto.split()).lower()


def paciente(paciente_id: str) -> Paciente:
    if paciente_id not in _pacientes:
        raise HTTPException(404, f"Paciente {paciente_id} não encontrado")
    return _pacientes[paciente_id]


buscar = paciente


def registros(paciente_id: str) -> list[Registro]:
    paciente(paciente_id)
    return _registros[paciente_id]


def buscar_registro(paciente_id: str, registro_id: str) -> Registro | None:
    return next((r for r in registros(paciente_id) if r.id == registro_id), None)


def _proximo_id(paciente_id: str, tipo: str) -> str:
    paciente(paciente_id)
    prefixo = PREFIXOS[tipo]
    numero = _maior[paciente_id].get(prefixo, 0) + 1
    _maior[paciente_id][prefixo] = numero
    return f"{prefixo}-{numero}"


def adicionar_registro(paciente_id: str, novo: NovoRegistro | dict) -> Registro:
    if isinstance(novo, dict):
        novo = NovoRegistro(**novo)
    registro = Registro(id=_proximo_id(paciente_id, novo.tipo), **novo.model_dump())
    _registros[paciente_id].append(registro)
    return registro


def remover_registro(paciente_id: str, registro_id: str) -> bool:
    registro = buscar_registro(paciente_id, registro_id)
    if registro is None:
        return False
    _registros[paciente_id].remove(registro)
    return True


def trecho_existe(paciente_id: str, registro_id: str, trecho: str) -> bool:
    if paciente_id not in _pacientes or not trecho.strip():
        return False
    registro = buscar_registro(paciente_id, registro_id)
    return registro is not None and normalizar(trecho) in normalizar(registro.texto)


router = APIRouter()


@router.get("/pacientes")
def listar_pacientes() -> list[Paciente]:
    return list(_pacientes.values())


@router.get("/pacientes/{paciente_id}/prontuario")
def ver_prontuario(paciente_id: str):
    return {"paciente": paciente(paciente_id), "registros": registros(paciente_id)}


@router.post("/pacientes/{paciente_id}/registros")
def criar_registro(paciente_id: str, novo: NovoRegistro) -> Registro:
    return adicionar_registro(paciente_id, novo)


carregar()