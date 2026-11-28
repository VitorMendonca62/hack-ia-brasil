import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import contrato, prontuario
from app.contrato import Fonte
from app.main import app

client = TestClient(app)

RASCUNHO = {
    "tipo": "enfermagem",
    "dia": 3,
    "hora": "03:00",
    "autor": "Enf. Paula Martins",
    "texto": "Paciente agitado.",
    "status": "rascunho",
}
NOTA = {
    "gravidade_geral": "estavel",
    "resumo": "r",
    "pontos": [],
    "acoes": [],
    "contingencias": "",
}


@pytest.fixture(autouse=True)
def recarregar():
    prontuario.carregar()
    yield
    prontuario.carregar()


def fonte(registro_id, trecho):
    return {"registro_id": registro_id, "trecho": trecho}


def test_fonte_do_registro():
    validas = prontuario.fontes_validas("leito3", [fonte("EN-1", "tentou sair do leito sozinho")])
    assert validas == [Fonte(registro_id="EN-1", trecho="tentou sair do leito sozinho")]


def test_fonte_ignora_maiusculas_e_espacos():
    assert prontuario.fontes_validas("leito3", [fonte("EN-1", "TENTOU   sair do\nleito")])


def test_fonte_inventada_ou_de_outro_registro_sai():
    fontes = [
        fonte("EN-1", "caiu da cama"),
        fonte("EN-2", "tentou sair do leito"),
        fonte("XX-1", "a"),
    ]
    assert prontuario.fontes_validas("leito3", fontes) == []


def test_fonte_do_audio():
    fala = "Leito 3, seu José, passou a noite   Agitado."
    fontes = [fonte("AUDIO-PS-1", "passou a noite agitado"), fonte("AUDIO-PS-1", "dormiu bem")]
    validas = prontuario.fontes_validas("leito3", fontes, fala)
    assert [f.trecho for f in validas] == ["passou a noite agitado"]
    assert prontuario.fontes_validas("leito3", fontes[:1]) == []


def test_fonte_repetida_entra_uma_vez():
    f = fonte("EN-1", "Grades elevadas")
    assert len(prontuario.fontes_validas("leito3", [f, f])) == 1


def test_substitui_so_o_rascunho_de_passagem():
    passagem = {**RASCUNHO, "tipo": "passagem", "nota": NOTA}
    assinada = prontuario.adicionar_registro("leito3", {**passagem, "status": "assinado"})
    prontuario.substituir_rascunho_passagem("leito3", passagem)
    nova = prontuario.substituir_rascunho_passagem("leito3", passagem)
    passagens = [r for r in prontuario.registros("leito3") if r.tipo == "passagem"]
    assert [r.id for r in passagens] == [assinada.id, nova.id]


def test_assinar_rascunho():
    r = prontuario.adicionar_registro("leito3", RASCUNHO)
    url = f"/pacientes/leito3/registros/{r.id}/assinar"
    resp = client.post(url, json={"enfermeiro_id": "paula"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "assinado"
    assert resp.json()["autor"].startswith("Assinado por Enf. Paula Martins às ")
    assert client.post(url, json={"enfermeiro_id": "paula"}).status_code == 409


def test_assinar_erros():
    corpo = {"enfermeiro_id": "paula"}
    assert client.post("/pacientes/leito3/registros/EN-99/assinar", json=corpo).status_code == 404
    assert client.post("/pacientes/leito3/registros/PR-1/assinar", json=corpo).status_code == 409
    r = prontuario.adicionar_registro("leito3", RASCUNHO)
    url = f"/pacientes/leito3/registros/{r.id}/assinar"
    assert client.post(url, json={"enfermeiro_id": "ninguem"}).status_code == 404


def test_lista_enfermeiros():
    resp = client.get("/enfermeiros").json()
    assert [(e["id"], e["turno"]) for e in resp] == [("paula", "noite"), ("marcos", "dia")]


def test_nome_da_paula_bate_com_o_prontuario():
    paula = client.get("/enfermeiros").json()[0]["nome"]
    autores = {r.id: r.autor for r in prontuario.registros("leito3")}
    assert autores["EN-1"] == autores["EN-2"] == paula


def test_v1_saiu_do_contrato():
    for nome in ("Achado", "Alerta", "RespostaAgente", "PedidoSintese", "RespostaSintese"):
        assert not hasattr(contrato, nome)


def test_escala_aponta_para_pacientes_que_existem():
    arquivo = Path(__file__).resolve().parents[2] / "data" / "enfermeiros.json"
    ids = {p["id"] for p in client.get("/pacientes").json()}
    for e in json.loads(arquivo.read_text(encoding="utf-8")):
        assert set(e["leitos"]) <= ids
