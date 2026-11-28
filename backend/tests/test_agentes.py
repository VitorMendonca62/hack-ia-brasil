import pytest
from fastapi.testclient import TestClient

from app import agentes, prontuario
from app.llm import LLMIndisponivel
from app.main import app

client = TestClient(app)


def fonte(registro_id, trecho):
    return {"registro_id": registro_id, "trecho": trecho}


def achado(titulo, *fontes):
    return {
        "titulo": titulo,
        "gravidade": "alta",
        "explicacao": "e",
        "acao_sugerida": "a",
        "fontes": list(fontes),
    }


@pytest.fixture(autouse=True)
def recarregar():
    prontuario.carregar()
    yield
    prontuario.carregar()


@pytest.fixture
def modelo(monkeypatch):
    def responder(resposta):
        async def falso(prompt, schema, *_, **__):
            assert schema is agentes.RespostaModelo
            if isinstance(resposta, Exception):
                raise resposta
            return resposta

        monkeypatch.setattr(agentes, "gerar_json_async", falso)

    return responder


def test_prompt_tem_agente_regras_e_registros():
    prompt = agentes.montar_prompt("leito3", "farmacia")
    assert prompt.startswith("# Agente Farmácia")
    assert "## Fontes: a regra mais importante" in prompt
    assert "[PR-3 | prescricao | Dia 3 11:30 | Dr. Ricardo Lima]" in prompt
    assert "Hoje é o dia 3 de internação." in prompt


def test_prompt_ignora_passagem():
    prontuario.adicionar_registro(
        "leito3",
        {"tipo": "passagem", "dia": 3, "hora": "12:00", "autor": "IA", "texto": "nota antiga"},
    )
    assert "nota antiga" not in agentes.montar_prompt("leito3", "clinico")


def test_valida_fontes_e_gera_ids(modelo):
    modelo(
        {
            "achados": [
                achado(
                    "valido",
                    fonte("PR-3", "insulina  nph 20 UI"),
                    fonte("NU-2", "Dieta zero a partir de 00h"),
                    fonte("PR-3", "insulina  nph 20 UI"),
                ),
                achado("inventado", fonte("PR-3", "insulina regular")),
                achado("meio", fonte("XX-9", "x"), fonte("EX-2", "Creatinina 1,9 mg/dL")),
            ]
        }
    )
    corpo = client.post("/pacientes/leito3/agentes/farmacia").json()
    assert corpo["descartados"] == 1
    assert [a["id"] for a in corpo["achados"]] == ["farmacia-1", "farmacia-2"]
    assert [a["agente"] for a in corpo["achados"]] == ["farmacia", "farmacia"]
    assert len(corpo["achados"][0]["fontes"]) == 2
    assert corpo["achados"][1]["fontes"] == [fonte("EX-2", "Creatinina 1,9 mg/dL")]


def test_limita_a_tres_achados(modelo):
    modelo({"achados": [achado(str(i), fonte("EX-2", "Creatinina 1,9")) for i in range(5)]})
    assert len(client.post("/pacientes/leito3/agentes/clinico").json()["achados"]) == 3


def test_lista_vazia(modelo):
    modelo({"achados": []})
    corpo = client.post("/pacientes/leito5/agentes/nutricao").json()
    assert corpo == {"agente": "nutricao", "achados": [], "descartados": 0}


def test_agente_ou_paciente_inexistente_404(modelo):
    modelo({"achados": []})
    assert client.post("/pacientes/leito3/agentes/cardio").status_code == 404
    assert client.post("/pacientes/x/agentes/farmacia").status_code == 404


def test_erro_do_llm(modelo):
    modelo(LLMIndisponivel(503, "LLM não configurado"))
    resp = client.post("/pacientes/leito3/agentes/farmacia")
    assert resp.status_code == 503
    assert resp.json() == {"detail": "LLM não configurado"}
