import sys
import types

import pytest

from app import ferramentas, prontuario
from app.ferramentas import resolver_paciente
from tests.falsos import PassagemFalsa, rodar_tool


@pytest.fixture(autouse=True)
def prontuario_limpo():
    prontuario.carregar()
    yield
    prontuario.carregar()


@pytest.fixture
def passagem_falsa(monkeypatch):
    def instalar(erro=None):
        falsa = PassagemFalsa(erro)
        modulo = types.SimpleNamespace(preparar=falsa.preparar, entregar=falsa.entregar)
        monkeypatch.setitem(sys.modules, "app.passagem", modulo)
        monkeypatch.setattr("app.passagem", modulo, raising=False)
        return falsa

    return instalar


@pytest.mark.parametrize(
    ("falado", "esperado"),
    [
        ("leito3", "leito3"),
        ("leito 3", "leito3"),
        ("seu José", "leito3"),
        ("Jose Carlo Ferreira", "leito3"),
        ("José do 3", "leito3"),
        ("dona Maria", "leito5"),
        ("Marya das Dores", "leito5"),
        ("o do 5", "leito5"),
    ],
)
def test_resolve_paciente_pelo_que_foi_falado(falado, esperado):
    assert resolver_paciente(falado) == (esperado, "")


@pytest.mark.parametrize("falado", ["Pedro", "leito 9", "José do leito 5"])
def test_paciente_desconhecido_ou_conflitante_pede_para_perguntar(falado):
    pid, erro = resolver_paciente(falado)
    assert pid is None
    assert "Pergunte" in erro


def test_registrar_evolucao_cria_rascunho_com_autor_da_sessao():
    msg = rodar_tool(ferramentas.registrar_evolucao, paciente_id="seu José", texto="Desorientado.")
    reg = msg.artifact
    assert reg.id == "EN-3"
    assert reg.status == "rascunho"
    assert reg.tipo == "enfermagem"
    assert reg.autor == "Enf. Paula Martins"
    assert reg.texto.endswith("Ditado: texto ditado")
    assert prontuario.buscar_registro("leito3", "EN-3") is not None


def test_registrar_evolucao_paciente_inexistente_nao_cria_nada():
    antes = len(prontuario.registros("leito3"))
    msg = rodar_tool(ferramentas.registrar_evolucao, paciente_id="Pedro", texto="x")
    assert msg.artifact is None
    assert "não encontrado" in msg.content
    assert len(prontuario.registros("leito3")) == antes


def test_resumo_descarta_ponto_sem_fonte_valida(monkeypatch):
    async def falso(prompt, schema):
        assert "EN-1" in prompt
        return {
            "pontos": [
                {"texto": "bom", "fontes": [{"registro_id": "EN-1", "trecho": "Sem acompanhante"}]},
                {"texto": "inventado", "fontes": [{"registro_id": "EN-1", "trecho": "caiu"}]},
                {"texto": "id falso", "fontes": [{"registro_id": "EN-99", "trecho": "Grades"}]},
                {
                    "texto": "misto",
                    "fontes": [
                        {"registro_id": "EN-1", "trecho": "grades   ELEVADAS"},
                        {"registro_id": "EV-1", "trecho": "não está lá"},
                    ],
                },
            ]
        }

    monkeypatch.setattr(ferramentas, "gerar_json_async", falso)
    msg = rodar_tool(ferramentas.resumir_paciente, paciente_id="leito 3")
    pontos = msg.artifact["pontos"]
    assert [p.texto for p in pontos] == ["bom", "misto"]
    assert [f.registro_id for f in pontos[1].fontes] == ["EN-1"]


def test_preparar_passagem_resolve_nomes(passagem_falsa):
    falsa = passagem_falsa()
    msg = rodar_tool(ferramentas.preparar_passagem, para="marcos", paciente_ids=["seu José", "5"])
    assert msg.artifact.id == "PS-1"
    assert falsa.chamadas[0] == ("preparar", "paula", "marcos", ["leito3", "leito5"])


def test_preparar_passagem_erro_volta_como_texto(passagem_falsa):
    passagem_falsa(erro="enfermeiro pedro não existe")
    msg = rodar_tool(ferramentas.preparar_passagem, para="pedro", paciente_ids=["leito3"])
    assert msg.artifact is None
    assert "pedro não existe" in msg.content
