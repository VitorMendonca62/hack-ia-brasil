import json
import sys
import types
from pathlib import Path

import openai
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app import assistente, ferramentas, prontuario, voz
from app.main import app
from tests.falsos import LLMComTools, PassagemFalsa, chamada
from tests.test_api import erro_status

EVOLUCAO = "três da manhã, seu José desorientado, tentou sair do leito, grades elevadas"
GABARITO = [
    "insulina",
    "jejum",
    "nph",
    "creatinina",
    "metformina",
    "cetoprofeno",
    "clonazepam",
    "endoscopia",
]


@pytest.fixture(autouse=True)
def prontuario_limpo():
    prontuario.carregar()
    yield
    prontuario.carregar()


@pytest.fixture
def llm(monkeypatch):
    def instalar(*respostas):
        falso = LLMComTools(responses=list(respostas))
        falso.recebidas = []
        monkeypatch.setattr(assistente, "get_llm", lambda: falso)
        return falso

    return instalar


@pytest.fixture
def passagem_falsa(monkeypatch):
    falsa = PassagemFalsa()
    modulo = types.SimpleNamespace(preparar=falsa.preparar, entregar=falsa.entregar)
    monkeypatch.setitem(sys.modules, "app.passagem", modulo)
    monkeypatch.setattr("app.passagem", modulo, raising=False)
    return falsa


def enviar(**corpo):
    return TestClient(app).post("/voz/texto", json={"enfermeiro_id": "paula", **corpo})


def test_evolucao_por_nome_vira_rascunho(llm):
    llm(
        chamada("registrar_evolucao", paciente_id="seu José", texto="Desorientado às 3h."),
        AIMessage(content="Registrei EN-3 em rascunho."),
    )
    resp = enviar(texto=EVOLUCAO, paciente_id="leito5")
    assert resp.status_code == 200
    dados = resp.json()
    assert dados["acoes"][0]["tool"] == "registrar_evolucao"
    assert dados["registros"][0]["id"] == "EN-3"
    assert dados["registros"][0]["autor"] == "Enf. Paula Martins"
    assert dados["resposta"] == "Registrei EN-3 em rascunho."
    assert prontuario.buscar_registro("leito3", "EN-3").status == "rascunho"


def test_paciente_da_tela_vai_na_fala(llm):
    falso = llm(AIMessage(content="ok"))
    enviar(texto="como está?", paciente_id="leito3")
    assert "leito3" in falso.recebidas[0][-1].content


def test_resumo_traz_pontos_e_fontes_validas(llm, monkeypatch):
    async def falso(prompt, schema):
        return {
            "pontos": [
                {"texto": "a", "fontes": [{"registro_id": "EN-1", "trecho": "Sem acompanhante"}]},
                {"texto": "b", "fontes": [{"registro_id": "EN-1", "trecho": "inventado"}]},
            ]
        }

    monkeypatch.setattr(ferramentas, "gerar_json_async", falso)
    llm(chamada("resumir_paciente", paciente_id="leito 3"), AIMessage(content="1 ponto."))
    dados = enviar(texto="como está o leito 3?").json()
    acao = dados["acoes"][0]
    assert acao["tool"] == "resumir_paciente"
    assert [p["texto"] for p in json.loads(acao["resultado"])["pontos"]] == ["a"]
    assert dados["fontes"] == [{"registro_id": "EN-1", "trecho": "Sem acompanhante"}]


def test_passagem_chama_preparar_e_entregar(llm, passagem_falsa):
    falso = llm(
        chamada("preparar_passagem", 1, para="marcos", paciente_ids=["seu José", "leito5"]),
        chamada("entregar_passagem", 2, passagem_id="PS-1"),
        AIMessage(content="Passagem entregue para o Marcos."),
    )
    dados = enviar(texto="passando pro Marcos, seu José ...", modo="passagem").json()
    assert assistente.AVISO_PASSAGEM in falso.recebidas[0][-1].content
    assert [a["tool"] for a in dados["acoes"]] == ["preparar_passagem", "entregar_passagem"]
    assert [c[0] for c in passagem_falsa.chamadas] == ["preparar", "entregar"]
    assert dados["passagem"]["status"] == "entregue"


def test_passagem_invalida_agente_pergunta(llm, passagem_falsa):
    passagem_falsa.erro = "enfermeiro pedro não existe"
    llm(
        chamada("preparar_passagem", para="pedro", paciente_ids=["leito3"]),
        AIMessage(content="Para quem é a passagem?"),
    )
    resp = enviar(texto="passando pro Pedro")
    assert resp.status_code == 200
    assert resp.json()["resposta"] == "Para quem é a passagem?"
    assert resp.json()["passagem"] is None
    assert resp.json()["acoes"] == []


def test_evolucao_recusada_nao_aparece_como_acao(llm):
    llm(
        chamada("registrar_evolucao", paciente_id="Pedro", texto="x"),
        chamada("listar_pacientes", n=2),
        AIMessage(content="Qual paciente?"),
    )
    dados = enviar(texto="registra pro Pedro").json()
    assert [a["tool"] for a in dados["acoes"]] == ["listar_pacientes"]
    assert dados["registros"] == []


def test_enfermeiro_inexistente_404_sem_modelo(llm):
    falso = llm(AIMessage(content="x"))
    resp = TestClient(app).post("/voz/texto", json={"texto": "oi", "enfermeiro_id": "ninguem"})
    assert resp.status_code == 404
    assert falso.recebidas == []


def test_voz_transcreve_com_vocabulario(llm, monkeypatch):
    recebido = {}

    async def transcrever(arquivo, nome, vocabulario):
        recebido.update(nome=nome, vocabulario=vocabulario)
        return EVOLUCAO

    monkeypatch.setattr(voz, "transcrever", transcrever)
    llm(
        chamada("registrar_evolucao", paciente_id="José", texto="Desorientado."),
        AIMessage(content="Registrei EN-3."),
    )
    resp = TestClient(app).post(
        "/voz",
        data={"enfermeiro_id": "paula"},
        files={"arquivo": ("fala.webm", b"audio", "audio/webm")},
    )
    assert resp.status_code == 200
    dados = resp.json()
    assert dados["transcricao"] == EVOLUCAO
    assert dados["registros"][0]["texto"].endswith(f"Ditado: {EVOLUCAO}")
    assert recebido["nome"] == "fala.webm"
    assert "José Carlos Ferreira" in recebido["vocabulario"]
    assert "Maria das Dores Silva" in recebido["vocabulario"]


def test_vocabulario_longo_guarda_os_nomes():
    for _ in range(30):
        prontuario.adicionar_registro(
            "leito3",
            {"tipo": "prescricao", "dia": 3, "hora": "08:00", "autor": "Dr.", "texto": "x" * 50},
        )
    vocabulario = voz.vocabulario_de("paula")
    assert len(vocabulario) == voz.MAX_VOCABULARIO
    assert vocabulario.startswith("Enf. Paula Martins")
    assert "José Carlos Ferreira" in vocabulario


def test_voz_audio_grande_413(monkeypatch):
    monkeypatch.setattr(voz, "MAX_BYTES", 3)
    resp = TestClient(app).post(
        "/voz", data={"enfermeiro_id": "paula"}, files={"arquivo": ("a.webm", b"1234")}
    )
    assert resp.status_code == 413


def test_voz_transcricao_vazia_422(monkeypatch):
    async def transcrever(*_):
        return "  "

    monkeypatch.setattr(voz, "transcrever", transcrever)
    resp = TestClient(app).post(
        "/voz", data={"enfermeiro_id": "paula"}, files={"arquivo": ("a.webm", b"1")}
    )
    assert resp.status_code == 422


def test_erro_do_provedor_vira_503(monkeypatch):
    class Falha(LLMComTools):
        def _generate(self, *args, **kwargs):
            raise erro_status(openai.RateLimitError, 429)

    monkeypatch.setattr(assistente, "get_llm", lambda: Falha(responses=[]))
    assert enviar(texto="oi").status_code == 503


def test_prompts_nao_citam_o_gabarito():
    for arquivo in (Path(__file__).parents[1] / "prompts").glob("*.md"):
        texto = arquivo.read_text(encoding="utf-8").lower()
        assert not [p for p in GABARITO if p in texto], arquivo.name
