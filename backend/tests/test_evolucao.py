import asyncio
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app import assistente, evolucao, ferramentas, llm, prontuario
from app.main import app
from tests.falsos import LLMComTools, chamada, rodar_tool

DITADO = "Evolução do leito 3: consciente, desorientado de madrugada, PA 130 por 80, FC 88."


def secao(texto="", registro_id="", trecho=""):
    fontes = [{"registro_id": registro_id, "trecho": trecho}] if registro_id else []
    return {"texto": texto, "fontes": fontes}


def resposta(**secoes):
    return {campo: secoes.get(campo, secao()) for campo, _ in evolucao.SISTEMAS}


@pytest.fixture(autouse=True)
def limpo():
    prontuario.carregar()
    yield
    prontuario.carregar()


@pytest.fixture
def modelo(monkeypatch):
    estado = {"resposta": resposta(), "prompts": []}

    async def falso(prompt, schema):
        estado["prompts"].append(prompt)
        return estado["resposta"]

    monkeypatch.setattr(llm, "gerar_json_async", falso)
    return estado


def rascunhar(ditado=DITADO, paciente_id="leito3", enfermeiro_id="paula"):
    return asyncio.run(evolucao.rascunhar(paciente_id, enfermeiro_id, ditado))


def test_secoes_com_fonte_entram_na_ordem(modelo):
    modelo["resposta"] = resposta(
        circulatorio=secao("PA 130x80 mmHg, FC 88 bpm.", "DITADO", "PA 130 por 80"),
        neurologico=secao(
            "Consciente, desorientado à noite.", "EN-1", "desorientado durante a madrugada"
        ),
        geniturinario_eliminacoes=secao(
            "Diurese de 300 ml em 12h.", "EN-2", "cerca de 300 ml em 12h"
        ),
    )
    registro, _ = rascunhar()
    linhas = registro.texto.split("\n")
    assert linhas[0] == "Dia 3 de internação."
    assert linhas[1].startswith("Neurológico:")
    assert linhas[2].startswith("Circulatório:")
    assert linhas[3].startswith("Geniturinário e eliminações:")
    assert registro.texto.endswith(f"Ditado: {DITADO}")
    assert registro.tipo == "enfermagem" and registro.status == "rascunho"
    assert registro.autor == "Enf. Paula Martins"


def test_secao_inventada_some_e_vira_falta(modelo):
    modelo["resposta"] = resposta(
        respiratorio=secao("Eupneico, SpO2 97%.", "EN-1", "saturação 97%"),
        circulatorio=secao("FC 88 bpm.", "audio", "FC 88"),
    )
    registro, lista = rascunhar()
    assert "Respiratório" not in registro.texto
    assert "Circulatório: FC 88 bpm." in registro.texto
    assert "Sem registro: Respiratório" in lista


def test_fonte_do_ditado_precisa_estar_no_ditado(modelo):
    modelo["resposta"] = resposta(circulatorio=secao("PA 150x90 mmHg.", "ditado", "PA 150 por 90"))
    registro, _ = rascunhar()
    assert "Circulatório" not in registro.texto


def test_valor_sem_fonte_derruba_a_secao(modelo):
    modelo["resposta"] = resposta(
        circulatorio=secao("PA 190x100 mmHg, FC 88 bpm.", "DITADO", "FC 88"),
    )
    registro, lista = rascunhar()
    assert "Circulatório" not in registro.texto
    assert "Sem registro: Circulatório" in lista


@pytest.mark.parametrize(
    "texto", ["PA 130x100 mmHg.", "PA 130x99 mmHg.", "FC 130 bpm.", "Pressão arterial 80x130."]
)
def test_medida_trocada_derruba_a_secao(modelo, texto):
    modelo["resposta"] = resposta(circulatorio=secao(texto, "DITADO", "PA 130 por 80"))
    registro, _ = rascunhar()
    assert "Circulatório" not in registro.texto


def test_medida_igual_com_outra_grafia_entra(modelo):
    modelo["resposta"] = resposta(
        circulatorio=secao("Pressão arterial 130/80 mmHg, FC de 88 bpm.", "DITADO", "FC 88")
    )
    registro, _ = rascunhar()
    assert "Circulatório: Pressão arterial 130/80 mmHg, FC de 88 bpm." in registro.texto


def test_sem_secoes_nao_sobra_linha_em_branco(modelo):
    registro, _ = rascunhar()
    assert registro.texto == f"Dia 3 de internação.\n\nDitado: {DITADO}"


def test_registro_fora_da_janela_nao_entra_nem_vale_como_fonte(modelo):
    futuro = prontuario.adicionar_registro(
        "leito3",
        {"tipo": "enfermagem", "dia": 4, "hora": "08:00", "autor": "x", "texto": "PA 100x60"},
    )
    modelo["resposta"] = resposta(
        circulatorio=secao("PA 100x60 mmHg.", futuro.id, "PA 100x60"),
        neurologico=secao("Paciente internado.", "EV-1", "Paciente"),
    )
    registro, _ = rascunhar()
    assert f"[{futuro.id} |" not in modelo["prompts"][0]
    assert "Circulatório" not in registro.texto
    assert "Neurológico" not in registro.texto


def test_contexto_de_ontem_e_hoje_sem_passagem(modelo):
    prontuario.adicionar_registro(
        "leito3",
        {
            "tipo": "passagem",
            "dia": 3,
            "hora": "07:00",
            "autor": "x",
            "texto": "nota de passagem",
            "status": "rascunho",
            "nota": {
                "gravidade_geral": "estavel",
                "resumo": "r",
                "pontos": [],
                "acoes": [],
                "contingencias": "",
            },
        },
    )
    rascunhar()
    prompt = modelo["prompts"][0]
    assert "[EN-1 |" in prompt and "[PR-3 |" in prompt
    assert "[EV-1 |" not in prompt and "[PR-1 |" not in prompt
    assert "| passagem |" not in prompt
    assert DITADO in prompt


def test_faltas_dos_sistemas_vazios(modelo):
    _, lista = rascunhar()
    for rotulo in ("Neurológico", "Respiratório", "Circulatório", "Locomotor e pele"):
        assert f"Sem registro: {rotulo}" in lista
    assert "Sem registro de dispositivos (ou 'sem dispositivos')" in lista


def test_faltas_de_forma():
    secoes = {campo: "" for campo, _ in evolucao.SISTEMAS}
    secoes["circulatorio"] = "Normotenso, evoluindo bem."
    secoes["dispositivos"] = "Acesso venoso em MSE."
    texto = "Dia 3.\nCirculatório: Normotenso, evoluindo bem.\n\nDitado: está tudo muito bem"
    lista = evolucao.faltas(secoes, texto)
    assert "Sinais vitais sem valor (o Cofen pede valores exatos)" in lista
    assert "Troque 'normotenso' pelo valor medido" in lista
    assert "Evite 'bem': descreva o que foi observado" in lista
    assert not any("muito" in item for item in lista)
    assert not any("dispositivos" in item for item in lista)


def test_cada_sinal_vital_precisa_de_valor():
    secoes = {campo: "x" for campo, _ in evolucao.SISTEMAS}
    texto = "Circulatório: PA 130x80 mmHg, afebril há 24h.\nRespiratório: saturação adequada."
    lista = evolucao.faltas(secoes, texto)
    assert "Temperatura sem valor (o Cofen pede valores exatos)" in lista
    assert "Saturação sem valor (o Cofen pede valores exatos)" in lista
    assert not any("Pressão" in item for item in lista)


@pytest.mark.parametrize(
    ("texto", "sem_valor", "com_valor"),
    [
        ("FC não registrada. PA 130x80 mmHg.", "Frequência cardíaca", "Pressão arterial"),
        ("FC normal, FR 18 irpm.", "Frequência cardíaca", "Frequência respiratória"),
        ("Afebril, Tax 36,5 °C. Saturando 97%.", None, "Temperatura"),
        ("Temperatura 40,0 °C. SpO2 em ar ambiente.", "Saturação", "Temperatura"),
    ],
)
def test_aviso_de_vital_sem_valor(texto, sem_valor, com_valor):
    secoes = {campo: "x" for campo, _ in evolucao.SISTEMAS}
    secoes["circulatorio"] = secoes["respiratorio"] = "1"
    lista = evolucao.faltas(secoes, f"Circulatório: {texto}")
    if sem_valor:
        assert f"{sem_valor} sem valor (o Cofen pede valores exatos)" in lista
    assert not any(item.startswith(com_valor) for item in lista)


def test_resposta_do_agente_traz_o_que_faltou(modelo, monkeypatch):
    falso = LLMComTools(
        responses=[
            chamada("rascunhar_evolucao", paciente_id="leito3"),
            AIMessage(content="Rascunhei a evolução."),
        ]
    )
    monkeypatch.setattr(assistente, "get_llm", lambda: falso)
    dados = (
        TestClient(app)
        .post("/voz/texto", json={"enfermeiro_id": "paula", "texto": "a evolução do dia"})
        .json()
    )
    assert dados["registros"][0]["status"] == "rascunho"
    assert dados["resposta"].startswith("Rascunhei a evolução. Faltou registrar: Sem registro:")


def test_tambem_nao_e_termo_de_valor():
    secoes = {campo: "x" for campo, _ in evolucao.SISTEMAS}
    secoes["circulatorio"] = "PA 120x80 mmHg, também FC 80."
    secoes["respiratorio"] = "FR 18 irpm."
    assert evolucao.faltas(secoes, "Circulatório: PA 120x80 mmHg, também FC 80.") == []


def test_ditado_vazio_nao_grava(modelo):
    antes = len(prontuario.registros("leito3"))
    with pytest.raises(ValueError):
        rascunhar("   ")
    assert len(prontuario.registros("leito3")) == antes
    assert modelo["prompts"] == []


@pytest.mark.parametrize(
    ("paciente_id", "enfermeiro_id"), [("leito9", "paula"), ("leito3", "ninguem")]
)
def test_paciente_ou_enfermeiro_inexistente(modelo, paciente_id, enfermeiro_id):
    with pytest.raises(HTTPException) as erro:
        rascunhar(paciente_id=paciente_id, enfermeiro_id=enfermeiro_id)
    assert erro.value.status_code == 404
    assert modelo["prompts"] == []


def test_prompt_sem_gabarito():
    texto = (Path(evolucao.__file__).parents[1] / "prompts" / "evolucao.md").read_text().lower()
    for termo in (
        "insulina",
        "jejum",
        "nph",
        "creatinina",
        "metformina",
        "cetoprofeno",
        "clonazepam",
        "endoscopia",
    ):
        assert termo not in texto


def test_tool_rascunha_e_lista_o_que_faltou(modelo):
    msg = rodar_tool(ferramentas.rascunhar_evolucao, paciente_id="seu José")
    assert msg.artifact.tipo == "enfermagem" and msg.artifact.status == "rascunho"
    assert msg.content.startswith(f"Rascunhou {msg.artifact.id} em rascunho. Faltou registrar:")


def test_tool_sem_ditado_volta_como_texto(modelo):
    sessao = {"configurable": {"enfermeiro_id": "paula", "transcricao": ""}}
    msg = rodar_tool(ferramentas.rascunhar_evolucao, config=sessao, paciente_id="leito3")
    assert msg.artifact is None
    assert "Não foi possível rascunhar a evolução" in msg.content
