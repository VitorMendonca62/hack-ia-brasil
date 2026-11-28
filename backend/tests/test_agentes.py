import asyncio
from pathlib import Path

import httpx
import openai
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import agentes, llm, prontuario
from app.agentes import AchadoModelo, RespostaModelo
from app.contrato import Fonte
from app.llm import LLMIndisponivel
from app.main import llm_indisponivel

api = FastAPI()
api.include_router(agentes.router)
api.add_exception_handler(LLMIndisponivel, llm_indisponivel)
client = TestClient(api)


def achado(*fontes, titulo="Risco"):
    return AchadoModelo(
        titulo=titulo,
        gravidade="alta",
        explicacao="Explicação.",
        acao_sugerida="Reavaliar.",
        fontes=[Fonte(registro_id=r, trecho=t) for r, t in fontes],
    )


VALIDA = ("EX-2", "Creatinina 1,9 mg/dL")


@pytest.fixture
def modelo(monkeypatch):
    chamadas = []

    def montar(*achados, erro=None):
        async def fake(prompt, schema):
            chamadas.append(prompt)
            if erro:
                raise erro
            return RespostaModelo(achados=list(achados))

        monkeypatch.setattr(agentes.llm, "gerar_json_async", fake)
        return chamadas

    return montar


def revisar(agente="farmacia", paciente="leito3"):
    return client.post(f"/pacientes/{paciente}/agentes/{agente}")


def test_formatar_registro():
    r = prontuario.buscar_registro("leito3", "PR-3")
    assert (
        agentes.formatar_registro(r)
        == f"[PR-3 | prescricao | Dia 3 11:30 | Dr. Ricardo Lima] {r.texto}"
    )


def test_prompt_sem_passagem_e_com_dia(modelo):
    chamadas = modelo()
    nota = prontuario.adicionar_registro(
        "leito3",
        {
            "tipo": "passagem",
            "dia": 3,
            "hora": "18:00",
            "autor": "IA",
            "texto": "nota",
            "status": "rascunho",
        },
    )
    try:
        assert revisar().status_code == 200
    finally:
        prontuario.remover_registro("leito3", nota.id)
    prompt = chamadas[0]
    assert nota.id not in prompt
    assert "[PR-3 |" in prompt and "[NU-2 |" in prompt and "[EV-3 |" in prompt
    assert "dia 3 de internação" in prompt


def test_remove_fonte_com_trecho_inexistente(modelo):
    modelo(achado(VALIDA, ("PR-3", "texto que não existe")))
    fontes = revisar().json()["achados"][0]["fontes"]
    assert fontes == [{"registro_id": "EX-2", "trecho": "Creatinina 1,9 mg/dL"}]


def test_remove_fonte_com_registro_inexistente(modelo):
    modelo(achado(VALIDA, ("PR-99", "Creatinina 1,9 mg/dL")))
    assert len(revisar().json()["achados"][0]["fontes"]) == 1


def test_descarta_achado_sem_fonte_valida(modelo):
    modelo(achado(("PR-3", "inventado")))
    corpo = revisar().json()
    assert corpo["achados"] == []
    assert corpo["descartados"] == 1


def test_fontes_duplicadas_viram_uma(modelo):
    modelo(achado(VALIDA, ("EX-2 ", "creatinina  1,9 MG/dL")))
    assert len(revisar().json()["achados"][0]["fontes"]) == 1


def test_ids_em_sequencia_entre_os_validos(modelo):
    modelo(achado(VALIDA), achado(("PR-3", "inventado")), achado(VALIDA))
    corpo = revisar().json()
    assert [a["id"] for a in corpo["achados"]] == ["farmacia-1", "farmacia-2"]
    assert all(a["agente"] == "farmacia" for a in corpo["achados"])
    assert corpo["descartados"] == 1


def test_corta_em_tres(modelo):
    modelo(*[achado(VALIDA) for _ in range(5)])
    corpo = revisar().json()
    assert len(corpo["achados"]) == 3
    assert corpo["descartados"] == 0


def test_lista_vazia(modelo):
    modelo()
    resp = revisar()
    assert resp.status_code == 200
    assert resp.json() == {"agente": "farmacia", "achados": [], "descartados": 0}


def test_agente_inexistente(modelo):
    chamadas = modelo()
    assert revisar(agente="xyz").status_code == 404
    assert chamadas == []


def test_paciente_inexistente(modelo):
    assert revisar(paciente="leito99").status_code == 404


def test_llm_indisponivel(modelo):
    modelo(erro=LLMIndisponivel(504, "timeout"))
    assert revisar().status_code == 504


def test_sem_chave(settings):
    settings(openai_api_key=None, openai_model=None)
    assert revisar().status_code == 503


def test_prompts_nao_citam_gabarito():
    termos = [
        "insulina",
        "jejum",
        "creatinina",
        "clonazepam",
        "endoscopia",
        "metformina",
        "cetoprofeno",
    ]
    for arquivo in (Path(agentes.__file__).parents[1] / "prompts").glob("*.md"):
        texto = arquivo.read_text(encoding="utf-8").lower()
        assert not [t for t in termos if t in texto], arquivo.name


class LLMFalso:
    def __init__(self, resultado=None, erro=None):
        self.resultado = resultado
        self.erro = erro

    def with_structured_output(self, schema):
        return self

    async def ainvoke(self, prompt):
        if self.erro:
            raise self.erro
        return self.resultado


def test_gerar_json_async_devolve_schema(monkeypatch):
    esperado = RespostaModelo(achados=[])
    monkeypatch.setattr(llm, "get_llm", lambda: LLMFalso(resultado=esperado))
    assert asyncio.run(llm.gerar_json_async("p", RespostaModelo)) is esperado


def test_gerar_json_async_timeout(monkeypatch):
    erro = openai.APITimeoutError(httpx.Request("POST", "https://api.openai.com"))
    monkeypatch.setattr(llm, "get_llm", lambda: LLMFalso(erro=erro))
    with pytest.raises(LLMIndisponivel) as exc:
        asyncio.run(llm.gerar_json_async("p", RespostaModelo))
    assert exc.value.status_code == 504
