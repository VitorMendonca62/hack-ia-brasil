import pytest
from fastapi.testclient import TestClient

from app import prontuario, sintese
from app.main import app

client = TestClient(app)


def fonte(registro_id, trecho):
    return {"registro_id": registro_id, "trecho": trecho}


def achado(id_, agente, gravidade, *fontes):
    return {
        "id": id_,
        "agente": agente,
        "titulo": id_,
        "gravidade": gravidade,
        "explicacao": f"explicação de {id_}",
        "acao_sugerida": "a",
        "fontes": list(fontes),
    }


ACHADOS = [
    achado("farmacia-1", "farmacia", "alta", fonte("PR-3", "Insulina NPH 20 UI SC às 7h")),
    achado("nutricao-1", "nutricao", "alta", fonte("NU-2", "Dieta zero a partir de 00h")),
    achado("enfermagem-1", "enfermagem", "media", fonte("EN-1", "Paciente desorientado")),
    achado("clinico-1", "clinico", "alta", fonte("EX-2", "Creatinina 1,9 mg/dL")),
]

NOTA = {
    "gravidade_geral": "atencao",
    "resumo": "Paciente de 68 anos.",
    "acoes": [
        {"texto": "Rever a NPH", "alerta_id": "AL-1"},
        {"texto": "fantasma", "alerta_id": "AL-99"},
    ],
    "contingencias": "Se X, fazer Y.",
}


@pytest.fixture(autouse=True)
def recarregar():
    prontuario.carregar()
    yield
    prontuario.carregar()


@pytest.fixture
def modelo(monkeypatch):
    chamadas = []

    async def falso(prompt, schema, *_, **__):
        chamadas.append(schema)
        if schema is sintese.Grupos:
            return {
                "grupos": [
                    {
                        "titulo": "Insulina NPH mantida com dieta zero",
                        "gravidade": "alta",
                        "achado_ids": ["farmacia-1", "nutricao-1", "inexistente-9"],
                    },
                    {"titulo": "Repetido", "gravidade": "baixa", "achado_ids": ["farmacia-1"]},
                ]
            }
        if schema is sintese.NotaModelo:
            return NOTA
        return {"resolvidos": [{"alerta_id": "AL-1", "registro_id": "EV-4"}]}

    monkeypatch.setattr(sintese, "gerar_json_async", falso)
    return chamadas


def passagens(paciente_id="leito3"):
    return [r for r in prontuario.registros(paciente_id) if r.tipo == "passagem"]


def test_agrupa_ordena_e_une_fontes(modelo):
    corpo = client.post("/pacientes/leito3/sintese", json={"achados": ACHADOS}).json()
    alertas = corpo["alertas"]
    assert [a["id"] for a in alertas] == ["AL-1", "AL-2", "AL-3"]
    assert alertas[0]["agentes"] == ["farmacia", "nutricao"]
    assert alertas[0]["achado_ids"] == ["farmacia-1", "nutricao-1"]
    assert len(alertas[0]["fontes"]) == 2
    assert alertas[1]["achado_ids"] == ["clinico-1"]
    assert alertas[2]["gravidade"] == "media"
    assert all(a["status"] == "ativo" for a in alertas)


def test_nota_descarta_acao_sem_alerta_e_grava_rascunho(modelo):
    corpo = client.post("/pacientes/leito3/sintese", json={"achados": ACHADOS}).json()
    assert corpo["nota"]["acoes"] == [{"texto": "Rever a NPH", "alerta_id": "AL-1"}]
    assert corpo["nota"]["sintese_receptor"] == ""
    registro = corpo["registro_nota"]
    assert registro["tipo"] == "passagem"
    assert registro["status"] == "rascunho"
    assert registro["autor"] == "Equipe de IA"
    assert registro["dia"] == 3
    assert registro["nota"]["gravidade_geral"] == "atencao"


def test_substitui_rascunho_e_preserva_assinada(modelo):
    client.post("/pacientes/leito3/sintese", json={"achados": ACHADOS})
    client.post("/pacientes/leito3/sintese", json={"achados": ACHADOS})
    assert len(passagens()) == 1
    assinada = passagens()[0].id
    assert client.post(f"/pacientes/leito3/registros/{assinada}/assinar").status_code == 200
    client.post("/pacientes/leito3/sintese", json={"achados": ACHADOS})
    assert [(r.id == assinada, r.status) for r in passagens()] == [
        (True, "assinado"),
        (False, "rascunho"),
    ]


def test_sem_achados_nao_chama_agrupamento(modelo):
    corpo = client.post("/pacientes/leito5/sintese", json={"achados": []}).json()
    assert corpo["alertas"] == []
    assert sintese.Grupos not in modelo


def test_marca_resolvido(modelo):
    anteriores = client.post("/pacientes/leito3/sintese", json={"achados": ACHADOS}).json()
    prontuario.adicionar_registro(
        "leito3",
        {
            "tipo": "evolucao",
            "dia": 3,
            "hora": "14:00",
            "autor": "Dr. Ricardo Lima (ditado)",
            "texto": "Suspendo a insulina NPH na manhã da EDA.",
        },
    )
    corpo = client.post(
        "/pacientes/leito3/sintese",
        json={"achados": ACHADOS[2:], "alertas_anteriores": anteriores["alertas"]},
    ).json()
    resolvidos = [a for a in corpo["alertas"] if a["status"] == "resolvido"]
    assert len(resolvidos) == 1
    assert resolvidos[0]["titulo"] == "Insulina NPH mantida com dieta zero"
    assert resolvidos[0]["resolvido_em"] == "EV-4"


def test_assinar(modelo):
    registro = client.post("/pacientes/leito3/sintese", json={"achados": ACHADOS}).json()
    assinado = client.post(
        f"/pacientes/leito3/registros/{registro['registro_nota']['id']}/assinar"
    ).json()
    assert assinado["status"] == "assinado"
    assert assinado["autor"] == "Assinado por Dr. Ricardo Lima"
    assert client.post("/pacientes/leito3/registros/PR-3/assinar").status_code == 400
    assert client.post("/pacientes/leito3/registros/ZZ-1/assinar").status_code == 404
