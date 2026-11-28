import asyncio

import httpx
import pytest

from app import llm
from app.llm import LLMIndisponivel, transcrever


@pytest.fixture
def elevenlabs(monkeypatch, settings):
    settings(elevenlabs_api_key="chave-teste", elevenlabs_transcribe_model="scribe_v1")
    pedidos = []

    def instalar(resposta):
        def responder(pedido):
            pedidos.append(pedido)
            if isinstance(resposta, Exception):
                raise resposta
            return resposta

        original = httpx.AsyncClient

        def cliente(**kwargs):
            return original(transport=httpx.MockTransport(responder), **kwargs)

        monkeypatch.setattr(llm.httpx, "AsyncClient", cliente)
        return pedidos

    return instalar


def rodar():
    return asyncio.run(transcrever(b"audio", "fala.webm", "Enf. Paula"))


def test_transcreve_com_elevenlabs(elevenlabs):
    pedidos = elevenlabs(httpx.Response(200, json={"text": "seu José desorientado"}))
    assert rodar() == "seu José desorientado"
    pedido = pedidos[0]
    assert str(pedido.url) == llm.URL_ELEVENLABS
    assert pedido.headers["xi-api-key"] == "chave-teste"
    corpo = pedido.content.decode(errors="ignore")
    assert 'name="model_id"' in corpo and "scribe_v1" in corpo
    assert 'name="language_code"' in corpo and "por" in corpo
    assert 'filename="fala.webm"' in corpo


def test_sem_chave_503(settings):
    settings(elevenlabs_api_key=None)
    with pytest.raises(LLMIndisponivel) as erro:
        rodar()
    assert erro.value.status_code == 503


@pytest.mark.parametrize(
    ("resposta", "status"),
    [
        (httpx.Response(401, json={}), 502),
        (httpx.Response(429, json={}), 503),
        (httpx.Response(500, json={}), 502),
        (httpx.ReadTimeout("lento"), 504),
        (httpx.ConnectError("fora"), 502),
    ],
)
def test_erros_viram_status(elevenlabs, resposta, status):
    elevenlabs(resposta)
    with pytest.raises(LLMIndisponivel) as erro:
        rodar()
    assert erro.value.status_code == status
