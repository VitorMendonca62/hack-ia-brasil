import json

import pytest
from fastapi.testclient import TestClient

from app import prontuario
from app.main import app

client = TestClient(app)

NOVA_EVOLUCAO = {"tipo": "evolucao", "dia": 3, "hora": "18:00", "autor": "Dra. Teste", "texto": "x"}


@pytest.fixture(autouse=True)
def recarregar():
    prontuario.carregar()
    yield
    prontuario.carregar()


def test_lista_pacientes():
    ids = {p["id"] for p in client.get("/pacientes").json()}
    assert {"leito3", "leito5"} <= ids


@pytest.mark.parametrize(("paciente_id", "total"), [("leito3", 12), ("leito5", 6)])
def test_prontuario(paciente_id, total):
    resp = client.get(f"/pacientes/{paciente_id}/prontuario")
    assert resp.status_code == 200
    assert len(resp.json()["registros"]) == total


def test_paciente_inexistente_404():
    assert client.get("/pacientes/x/prontuario").status_code == 404
    assert client.post("/pacientes/x/registros", json=NOVA_EVOLUCAO).status_code == 404


def test_trecho_existe():
    assert prontuario.trecho_existe("leito3", "PR-3", "insulina  nph 20 UI")
    assert not prontuario.trecho_existe("leito3", "PR-3", "insulina regular")
    assert not prontuario.trecho_existe("leito3", "PR-3", "   ")
    assert not prontuario.trecho_existe("leito3", "XX-9", "insulina")
    assert not prontuario.trecho_existe("x", "PR-3", "insulina")


def test_cria_registro_com_id_novo():
    resp = client.post("/pacientes/leito3/registros", json=NOVA_EVOLUCAO)
    assert resp.status_code == 200
    assert resp.json()["id"] == "EV-4"


def test_tipo_invalido_422():
    resp = client.post("/pacientes/leito3/registros", json={**NOVA_EVOLUCAO, "tipo": "outro"})
    assert resp.status_code == 422


def test_id_nao_repete_depois_de_remover():
    primeiro = prontuario.adicionar_registro("leito3", NOVA_EVOLUCAO)
    prontuario.remover_registro("leito3", primeiro.id)
    segundo = prontuario.adicionar_registro("leito3", NOVA_EVOLUCAO)
    assert (primeiro.id, segundo.id) == ("EV-4", "EV-5")


def test_cors_127():
    resp = client.options(
        "/pacientes",
        headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "GET"},
    )
    assert resp.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"


def test_registro_novo_fica_salvo_no_json():
    novo = {**NOVA_EVOLUCAO, "tipo": "enfermagem", "status": "rascunho"}
    criado = client.post("/pacientes/leito3/registros", json=novo).json()
    client.post(
        f"/pacientes/leito3/registros/{criado['id']}/assinar", json={"enfermeiro_id": "paula"}
    )
    prontuario.carregar()
    salvo = prontuario.buscar_registro("leito3", criado["id"])
    assert salvo.status == "assinado"
    arquivo = json.loads((prontuario.PASTA_DADOS / "leito3.json").read_text(encoding="utf-8"))
    assert "nota" not in arquivo["registros"][0]
