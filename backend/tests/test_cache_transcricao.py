import asyncio

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app import cache, llm, transcricao
from app.main import app

client = TestClient(app)


class Cidade(BaseModel):
    nome: str


@pytest.fixture
def pasta(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "PASTA", tmp_path)
    return tmp_path


@pytest.fixture
def modelo(monkeypatch):
    chamadas = []

    async def falso(prompt, schema):
        chamadas.append(prompt)
        return {"nome": f"resposta {len(chamadas)}"}

    monkeypatch.setattr(llm, "gerar_json_async", falso)
    return chamadas


@pytest.fixture
def sem_espera(monkeypatch):
    async def nada(_):
        return None

    monkeypatch.setattr(cache.asyncio, "sleep", nada)


def gerar(prompt="p"):
    return asyncio.run(cache.gerar_json_async(prompt, Cidade, "leito3_agente_farmacia", True))


def test_sempre_salva_a_resposta(pasta, modelo, settings):
    settings(demo_cache=False)
    assert gerar() == {"nome": "resposta 1"}
    arquivos = list(pasta.glob("leito3_agente_farmacia_*.json"))
    assert len(arquivos) == 1


def test_sem_demo_cache_chama_o_modelo_de_novo(pasta, modelo, settings):
    settings(demo_cache=False)
    gerar()
    assert gerar() == {"nome": "resposta 2"}


def test_com_demo_cache_le_do_arquivo(pasta, modelo, settings, sem_espera):
    settings(demo_cache=False)
    gerar()
    settings(demo_cache=True)
    assert gerar() == {"nome": "resposta 1"}
    assert len(modelo) == 1


def test_prompt_diferente_nao_usa_cache_antigo(pasta, modelo, settings, sem_espera):
    settings(demo_cache=True)
    gerar("prontuário antes da EV-4")
    assert gerar("prontuário depois da EV-4") == {"nome": "resposta 2"}


@pytest.fixture
def transcritor(monkeypatch):
    chamadas = []

    async def falso(nome, conteudo, tipo, vocabulario=""):
        chamadas.append((nome, tipo))
        return "Suspendo a insulina NPH na manhã da EDA."

    monkeypatch.setattr(llm, "transcrever_audio", falso)
    return chamadas


def test_transcricao(pasta, transcritor):
    resp = client.post("/transcricao", files={"arquivo": ("fala.webm", b"abc", "audio/webm")})
    assert resp.json() == {"texto": "Suspendo a insulina NPH na manhã da EDA."}
    assert transcritor == [("fala.webm", "audio/webm")]


def test_transcricao_vazia_400(pasta, transcritor):
    resp = client.post("/transcricao", files={"arquivo": ("fala.webm", b"", "audio/webm")})
    assert resp.status_code == 400


def test_exemplo_sem_audio_404(pasta, transcritor, monkeypatch, tmp_path):
    monkeypatch.setattr(transcricao, "AUDIO_EXEMPLO", tmp_path / "nao_existe.mp3")
    assert client.post("/transcricao/exemplo").status_code == 404


def test_exemplo(pasta, transcritor, monkeypatch, tmp_path):
    audio = tmp_path / "exemplo.mp3"
    audio.write_bytes(b"mp3")
    monkeypatch.setattr(transcricao, "AUDIO_EXEMPLO", audio)
    assert client.post("/transcricao/exemplo").json()["texto"].startswith("Suspendo")
    assert transcritor == [("exemplo.mp3", "audio/mpeg")]


def test_transcricao_sem_chave_503(pasta, settings):
    settings(openai_api_key=None)
    resp = client.post("/transcricao", files={"arquivo": ("fala.webm", b"abc", "audio/webm")})
    assert resp.status_code == 503
