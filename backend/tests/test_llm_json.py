import asyncio

import pytest
from pydantic import BaseModel

from app import llm


class Cidade(BaseModel):
    nome: str


class Falso:
    def __init__(self, resposta):
        self.resposta = resposta

    def with_structured_output(self, schema, **_):
        return self

    def _responder(self):
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return self.resposta

    def invoke(self, prompt):
        return self._responder()

    async def ainvoke(self, prompt):
        return self._responder()


@pytest.fixture
def usar(monkeypatch):
    def aplicar(resposta):
        monkeypatch.setattr(llm, "get_llm", lambda: Falso(resposta))

    return aplicar


def test_devolve_dict(usar):
    usar(Cidade(nome="Recife"))
    assert llm.gerar_json("x", Cidade) == {"nome": "Recife"}
    assert asyncio.run(llm.gerar_json_async("x", Cidade)) == {"nome": "Recife"}


def test_resposta_invalida_vira_502(usar):
    usar(ValueError("json quebrado"))
    with pytest.raises(llm.LLMIndisponivel) as erro:
        asyncio.run(llm.gerar_json_async("x", Cidade))
    assert erro.value.status_code == 502


def test_sem_configuracao_vira_503(settings):
    settings(openai_api_key=None, openai_model=None)
    with pytest.raises(llm.LLMIndisponivel) as erro:
        llm.gerar_json("x", Cidade)
    assert erro.value.status_code == 503
