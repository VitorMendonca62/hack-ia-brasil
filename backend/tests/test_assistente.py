import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.prebuilt import create_react_agent

from app import assistente, passagem, prontuario
from app.ferramentas import FERRAMENTAS
from app.main import app

client = TestClient(app)


class Falso(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture(autouse=True)
def limpo():
    prontuario.carregar()
    passagem._passagens.clear()
    yield
    prontuario.carregar()
    passagem._passagens.clear()


def roteiro(monkeypatch, *mensagens):
    modelo = Falso(messages=iter(mensagens))
    grafo = create_react_agent(modelo, FERRAMENTAS)
    monkeypatch.setattr(assistente, "agente", lambda: grafo)


def chamada(nome, args, id_="c1"):
    return AIMessage(content="", tool_calls=[{"name": nome, "args": args, "id": id_}])


def test_registra_evolucao_ditada_em_rascunho(monkeypatch):
    roteiro(
        monkeypatch,
        chamada(
            "registrar_evolucao", {"paciente_id": "leito3", "texto": "Intercorrências: agitado."}
        ),
        AIMessage(content="Registrei a EN-3 em rascunho."),
    )
    resp = client.post(
        "/voz/texto",
        json={"texto": "leito 3 agitado", "enfermeiro_id": "paula", "paciente_id": "leito3"},
    ).json()
    assert resp["resposta"] == "Registrei a EN-3 em rascunho."
    assert resp["acoes"][0]["tool"] == "registrar_evolucao"
    registro = resp["registros"][0]
    assert registro["id"] == "EN-3" and registro["status"] == "rascunho"
    assert registro["autor"] == "Enf. Paula Martins"


def test_o_modelo_nao_escolhe_o_autor(monkeypatch):
    roteiro(
        monkeypatch,
        chamada("registrar_evolucao", {"paciente_id": "leito3", "texto": "x"}),
        AIMessage(content="ok"),
    )
    resp = client.post("/voz/texto", json={"texto": "x", "enfermeiro_id": "marcos"}).json()
    assert resp["registros"][0]["autor"] == "Enf. Marcos Alves"


def test_erro_de_tool_volta_para_o_agente(monkeypatch):
    roteiro(
        monkeypatch,
        chamada("ler_prescricao", {"paciente_id": "leito9"}),
        AIMessage(content="Não achei esse paciente."),
    )
    resp = client.post("/voz/texto", json={"texto": "x", "enfermeiro_id": "paula"}).json()
    assert "não encontrado" in resp["acoes"][0]["resultado"]


def test_buscar_paciente_pelo_nome_e_leito():
    from app.ferramentas import buscar_paciente

    assert "leito3" in buscar_paciente.invoke({"termo": "seu José"})
    assert "leito5" in buscar_paciente.invoke({"termo": "leito 5"})


def test_passagem_pelo_botao_nao_envia_sozinha(monkeypatch):
    async def nota(paciente_id, audio=None, audio_id="AUDIO"):
        return passagem.NotaIPASS(
            gravidade_geral="estavel", resumo="r", acoes=[], contingencias="", sintese_receptor=""
        )

    monkeypatch.setattr(passagem, "escrever_nota", nota)
    resp = client.post(
        "/voz/texto",
        json={
            "texto": "Leito 3 ok.",
            "enfermeiro_id": "paula",
            "modo": "passagem",
            "para": "marcos",
        },
    ).json()
    assert resp["passagem"]["status"] == "rascunho"
    assert "Enf. Marcos Alves?" in resp["resposta"]
    assert client.get("/enfermeiros/marcos/passagens").json() == []


def test_fala_vazia_400():
    resp = client.post("/voz/texto", json={"texto": "  ", "enfermeiro_id": "paula"})
    assert resp.status_code == 400
