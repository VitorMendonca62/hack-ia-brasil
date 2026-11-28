import shutil

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import FakeListChatModel

from app import config, prontuario
from app.graph import build_graph, get_graph
from app.llm import get_llm
from app.main import app


def limpar_cache():
    get_llm.cache_clear()
    get_graph.cache_clear()


@pytest.fixture
def client_com_llm():
    def montar(llm=None, respostas=None):
        llm = llm or FakeListChatModel(responses=respostas or ["ok"])
        app.dependency_overrides[get_graph] = lambda: build_graph(llm)
        return TestClient(app)

    yield montar
    app.dependency_overrides.clear()


@pytest.fixture
def settings(monkeypatch):
    def aplicar(**valores):
        novo = config.Settings(_env_file=None, **valores)
        monkeypatch.setattr(config, "settings", novo)
        limpar_cache()
        return novo

    yield aplicar
    limpar_cache()


@pytest.fixture(autouse=True)
def pacientes_temporarios(tmp_path, monkeypatch):
    pasta = tmp_path / "pacientes"
    shutil.copytree(prontuario.PASTA_DADOS, pasta)
    monkeypatch.setattr(prontuario, "PASTA_DADOS", pasta)
    prontuario.carregar()
    yield
    monkeypatch.undo()
    prontuario.carregar()
