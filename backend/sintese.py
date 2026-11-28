# dono: C
from fastapi import APIRouter

from contrato import PedidoSintese, RespostaSintese
from prontuario import buscar

router = APIRouter()

FONTE_K = {"registro_id": "leito3-r3", "trecho": "K+ 3,1"}

RESPOSTA_FIXA = {
    "alertas": [
        {
            "id": "a1",
            "titulo": "Hipocalemia com furosemida em uso",
            "gravidade": "alta",
            "agentes": ["clinico", "farmacia"],
            "achado_ids": ["clinico-0", "farmacia-0"],
            "fontes": [FONTE_K, {"registro_id": "leito3-r2", "trecho": "Furosemida 40 mg EV 12/12h"}],
        }
    ],
    "nota": {
        "gravidade_geral": "observacao",
        "resumo": "Paciente com IC descompensada em diurese, evoluindo com K+ baixo.",
        "acoes": [{"texto": "Repor potássio e repetir eletrólitos amanhã cedo", "alerta_id": "a1"}],
        "contingencias": "Se arritmia ou K+ < 3,0, chamar plantonista.",
        "sintese_receptor": "",
    },
}


@router.post("/pacientes/{paciente_id}/sintese", response_model=RespostaSintese)
def sintetizar(paciente_id: str, pedido: PedidoSintese):
    buscar(paciente_id)
    return RESPOSTA_FIXA
