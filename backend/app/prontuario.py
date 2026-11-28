import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException

from app import enfermeiros
from app.contrato import Fonte, NovoRegistro, Paciente, PedidoAssinar, Prontuario, Registro

PASTA_DADOS = Path(__file__).resolve().parents[2] / "data" / "pacientes"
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
_arquivos: dict[str, Path] = {}


def carregar():
    _pacientes.clear()
    _registros.clear()
    _maior.clear()
    _arquivos.clear()
    for arquivo in sorted(PASTA_DADOS.glob("*.json")):
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        p = Paciente(**dados["paciente"])
        _pacientes[p.id] = p
        _arquivos[p.id] = arquivo
        _registros[p.id] = [Registro(**r) for r in dados["registros"]]
        _maior[p.id] = {}
        for r in _registros[p.id]:
            prefixo, numero = r.id.split("-")
            _maior[p.id][prefixo] = max(_maior[p.id].get(prefixo, 0), int(numero))


def salvar(paciente_id: str) -> None:
    lista = []
    for r in registros(paciente_id):
        dados = {"id": r.id, **r.model_dump(mode="json", exclude={"id"})}
        if dados["nota"] is None:
            del dados["nota"]
        lista.append(dados)
    conteudo = {"paciente": paciente(paciente_id).model_dump(mode="json"), "registros": lista}
    texto = json.dumps(conteudo, ensure_ascii=False, indent=2)
    _arquivos[paciente_id].write_text(texto, encoding="utf-8")


def normalizar(texto: str) -> str:
    return " ".join(texto.split()).lower()


def paciente(paciente_id: str) -> Paciente:
    if paciente_id not in _pacientes:
        raise HTTPException(404, f"Paciente {paciente_id} não encontrado")
    return _pacientes[paciente_id]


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
    salvar(paciente_id)
    return registro


def remover_registro(paciente_id: str, registro_id: str) -> None:
    registro = buscar_registro(paciente_id, registro_id)
    if registro is not None:
        _registros[paciente_id].remove(registro)
        salvar(paciente_id)


def trecho_existe(paciente_id: str, registro_id: str, trecho: str) -> bool:
    if paciente_id not in _pacientes or not trecho.strip():
        return False
    registro = buscar_registro(paciente_id, registro_id)
    return registro is not None and normalizar(trecho) in normalizar(registro.texto)


def fontes_validas(paciente_id: str, fontes, transcricao: str = "") -> list[Fonte]:
    validas = []
    for f in fontes:
        fonte = f if isinstance(f, Fonte) else Fonte(**f)
        if fonte.registro_id.startswith("AUDIO-"):
            ok = bool(fonte.trecho.strip()) and normalizar(fonte.trecho) in normalizar(transcricao)
        else:
            ok = trecho_existe(paciente_id, fonte.registro_id, fonte.trecho)
        if ok and fonte not in validas:
            validas.append(fonte)
    return validas


def substituir_rascunho_passagem(paciente_id: str, registro: NovoRegistro | dict) -> Registro:
    for r in list(registros(paciente_id)):
        if r.tipo == "passagem" and r.status == "rascunho":
            remover_registro(paciente_id, r.id)
    return adicionar_registro(paciente_id, registro)


def assinar(paciente_id: str, registro_id: str, enfermeiro_id: str) -> Registro:
    nome = enfermeiros.enfermeiro(enfermeiro_id).nome
    registro = buscar_registro(paciente_id, registro_id)
    if registro is None:
        raise HTTPException(404, f"Registro {registro_id} não encontrado")
    if registro.status != "rascunho" or registro.tipo not in ("enfermagem", "passagem"):
        raise HTTPException(409, "Só rascunhos de enfermagem ou de passagem podem ser assinados")
    registro.status = "assinado"
    registro.autor = f"Assinado por {nome} às {datetime.now().strftime('%H:%M')}"
    salvar(paciente_id)
    return registro


router = APIRouter()


@router.get("/pacientes")
def listar_pacientes() -> list[Paciente]:
    return list(_pacientes.values())


@router.get("/pacientes/{paciente_id}/prontuario")
def ver_prontuario(paciente_id: str) -> Prontuario:
    return Prontuario(paciente=paciente(paciente_id), registros=registros(paciente_id))


@router.post("/pacientes/{paciente_id}/registros")
def criar_registro(paciente_id: str, novo: NovoRegistro) -> Registro:
    return adicionar_registro(paciente_id, novo)


@router.post("/pacientes/{paciente_id}/registros/{registro_id}/assinar")
def assinar_registro(paciente_id: str, registro_id: str, pedido: PedidoAssinar) -> Registro:
    return assinar(paciente_id, registro_id, pedido.enfermeiro_id)


carregar()
