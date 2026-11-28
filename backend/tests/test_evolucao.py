import asyncio
from pathlib import Path

import pytest
from fastapi import HTTPException

from app import evolucao, llm, prontuario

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

    monkeypatch.setattr(llm, "gerar_json_async", falso, raising=False)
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
    assert "Sem registro do respiratório" in lista


def test_fonte_do_ditado_precisa_estar_no_ditado(modelo):
    modelo["resposta"] = resposta(circulatorio=secao("PA 150x90 mmHg.", "ditado", "PA 150 por 90"))
    registro, _ = rascunhar()
    assert "Circulatório" not in registro.texto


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
    for rotulo in ("neurológico", "respiratório", "circulatório", "nutricional e digestivo"):
        assert f"Sem registro do {rotulo}" in lista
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


def test_tambem_nao_e_termo_de_valor():
    secoes = {campo: "x" for campo, _ in evolucao.SISTEMAS}
    secoes["circulatorio"] = "PA 120x80 mmHg, também FC 80."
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
