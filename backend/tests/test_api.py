import httpx
import openai
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import FakeListChatModel
from langchain_core.messages import AIMessage, SystemMessage

from app.main import app
from app.prompts import SYSTEM_PROMPT

CHAVE = "sk-teste-nao-vazar-123"


class LLMQueRegistra(FakeListChatModel):
    recebidas: list = []

    async def ainvoke(self, mensagens, *args, **kwargs):
        self.recebidas.append(mensagens)
        return AIMessage(content="registrado")


class LLMQueFalha(FakeListChatModel):
    erro: Exception

    async def ainvoke(self, *args, **kwargs):
        raise self.erro


def erro_status(cls, status):
    req = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    resp = httpx.Response(status, request=req)
    return cls("falhou", response=resp, body=None)


def erro_timeout():
    return openai.APITimeoutError(httpx.Request("POST", "https://api.openai.com"))


def test_health_sem_chave(settings):
    settings(openai_api_key=None, openai_model=None)
    resp = TestClient(app).get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_chat_sucesso(client_com_llm):
    resp = client_com_llm(respostas=["Olá do modelo"]).post("/chat", json={"message": "olá"})
    assert resp.status_code == 200
    assert resp.json() == {"reply": "Olá do modelo"}


def test_prompt_de_sistema_vai_primeiro(client_com_llm):
    llm = LLMQueRegistra(responses=["x"])
    llm.recebidas = []
    resp = client_com_llm(llm=llm).post("/chat", json={"message": "olá"})
    assert resp.status_code == 200
    primeira = llm.recebidas[0][0]
    assert isinstance(primeira, SystemMessage)
    assert primeira.content == SYSTEM_PROMPT


@pytest.mark.parametrize("valores", [{}, {"openai_model": "m"}, {"openai_api_key": CHAVE}])
def test_chat_sem_configuracao_503(settings, valores):
    settings(**{"openai_api_key": None, "openai_model": None, **valores})
    resp = TestClient(app).post("/chat", json={"message": "olá"})
    assert resp.status_code == 503
    assert resp.json() == {"detail": "LLM não configurado"}


@pytest.mark.parametrize(
    ("erro", "status"),
    [
        (lambda: erro_status(openai.RateLimitError, 429), 503),
        (lambda: erro_status(openai.AuthenticationError, 401), 502),
        (erro_timeout, 504),
        (lambda: erro_status(openai.InternalServerError, 500), 502),
    ],
)
def test_erro_do_provedor(client_com_llm, erro, status):
    llm = LLMQueFalha(responses=["x"], erro=erro())
    resp = client_com_llm(llm=llm).post("/chat", json={"message": "olá"})
    assert resp.status_code == status
    assert "falhou" not in resp.text


def test_resposta_de_erro_nao_vaza_chave(settings, client_com_llm):
    settings(openai_api_key=CHAVE, openai_model="m")
    llm = LLMQueFalha(responses=["x"], erro=erro_status(openai.AuthenticationError, 401))
    resp = client_com_llm(llm=llm).post("/chat", json={"message": "olá"})
    assert resp.status_code == 502
    assert CHAVE not in resp.text
