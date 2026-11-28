import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import llm, passagem, prontuario
from app.main import app

client = TestClient(app)

FALA = (
    "Passando o plantão pro Marcos. Leito 3, seu José, passou a noite agitado, chamou várias vezes."
)


def item(texto, registro_id, trecho):
    return {"texto": texto, "fontes": [{"registro_id": registro_id, "trecho": trecho}]}


RESPOSTA = {
    "gravidade_geral": "atencao",
    "resumo": "Paciente internado.",
    "pontos": [
        item("Tentou sair do leito", "EN-1", "tentou sair do leito sozinho"),
        item("Inventado", "EN-1", "caiu da cama"),
        item("De outro registro", "EN-2", "tentou sair do leito sozinho"),
        item("Da fala", "AUDIO-PS-1", "passou a noite agitado"),
        item("Fala em minúsculas", "audio-ps-1", "chamou várias vezes"),
        item("Fora da fala", "AUDIO-PS-1", "dormiu bem"),
    ],
    "acoes": [item("Confirmar com o médico", "PR-2", "Clonazepam 2mg VO à noite")],
    "contingencias": "",
}


@pytest.fixture(autouse=True)
def limpo():
    prontuario.carregar()
    passagem._passagens.clear()
    yield
    prontuario.carregar()
    passagem._passagens.clear()


@pytest.fixture
def modelo(monkeypatch):
    prompts = {}

    async def falso(prompt, schema):
        paciente_id = "leito3" if "José Carlos" in prompt else "leito5"
        prompts[paciente_id] = prompt
        return RESPOSTA

    monkeypatch.setattr(llm, "gerar_json_async", falso, raising=False)
    return prompts


def preparar(paciente_ids=("leito3",), de="paula", para="marcos"):
    return asyncio.run(passagem.preparar(de, para, list(paciente_ids), FALA))


def nota(paciente_id, p):
    item = next(i for i in p.pacientes if i.paciente_id == paciente_id)
    return prontuario.buscar_registro(paciente_id, item.registro_id)


def test_fontes_do_prontuario_e_da_fala(modelo):
    pontos = nota("leito3", preparar()).nota.pontos
    assert [p.texto for p in pontos] == ["Tentou sair do leito", "Da fala", "Fala em minúsculas"]
    assert pontos[2].fontes[0].registro_id == "AUDIO-PS-1"


def test_fonte_que_cita_passagem_antiga_sai(modelo):
    antiga = prontuario.adicionar_registro(
        "leito3",
        {
            "tipo": "passagem",
            "dia": 2,
            "hora": "07:00",
            "autor": "x",
            "texto": "nota antiga sobre o paciente",
            "status": "assinado",
            "nota": {
                "gravidade_geral": "estavel",
                "resumo": "r",
                "pontos": [],
                "acoes": [],
                "contingencias": "",
            },
        },
    )
    fontes = [{"registro_id": antiga.id, "trecho": "nota antiga sobre o paciente"}]
    assert (
        passagem.itens_validos("leito3", [{"texto": "t", "fontes": fontes}], "", "AUDIO-PS-1") == []
    )


def test_nao_mencionado(modelo):
    p = preparar()
    assert {i.paciente_id: i.mencionado_no_audio for i in p.pacientes} == {
        "leito3": True,
        "leito5": False,
    }
    leito5 = nota("leito5", p)
    assert leito5.nota.resumo.startswith("Não mencionado no áudio.")
    assert all(f.registro_id != "AUDIO-PS-1" for x in leito5.nota.pontos for f in x.fontes)
    assert "passou a noite agitado" not in modelo["leito5"]
    assert "passou a noite agitado" in modelo["leito3"]


def test_rascunho_autor_e_sem_passagem_no_prompt(modelo):
    p = preparar()
    r = nota("leito3", p)
    assert r.tipo == "passagem" and r.status == "rascunho"
    assert r.autor == "Passagem de Enf. Paula Martins para Enf. Marcos Oliveira"
    assert r.nota.sintese_receptor == ""
    assert "| passagem |" not in modelo["leito3"]
    assert p.status == "rascunho" and p.id == "PS-1"


@pytest.mark.parametrize(
    ("de", "para", "ids", "erro"),
    [
        ("paula", "ninguem", ["leito3"], "Não achei"),
        ("paula", "paula", ["leito3"], "outro enfermeiro"),
        ("paula", "marcos", ["leito9"], "não está na sua escala"),
        ("ninguem", "marcos", [], "não encontrado"),
    ],
)
def test_validacoes(modelo, de, para, ids, erro):
    with pytest.raises(ValueError, match=erro):
        preparar(ids, de, para)
    assert not any(r.tipo == "passagem" for r in prontuario.registros("leito3"))
    assert passagem._passagens == {}


def test_substitui_rascunho_e_mantem_assinado(modelo):
    primeira = preparar()
    passagem.entregar(primeira.id)
    passagem.ciente(primeira.id, "ok")
    preparar()
    preparar()
    tipos = [r.status for r in prontuario.registros("leito3") if r.tipo == "passagem"]
    assert tipos == ["assinado", "rascunho"]


def test_caixa_de_quem_assume(modelo):
    p = preparar()
    assert client.get("/enfermeiros/marcos/passagens").json() == []
    assert passagem.entregar(p.id).status == "entregue"
    assert [x["id"] for x in client.get("/enfermeiros/marcos/passagens").json()] == ["PS-1"]
    assert client.get("/enfermeiros/paula/passagens").json() == []
    assert client.get("/passagens/PS-1").json()["status"] == "entregue"


def test_ciente(modelo):
    p = preparar()
    passagem.entregar(p.id)
    resp = client.post("/passagens/PS-1/ciente", json={"sintese_receptor": "Entendi."})
    assert resp.status_code == 200 and resp.json()["status"] == "ciente"
    for pid in ("leito3", "leito5"):
        r = nota(pid, p)
        assert r.status == "assinado"
        assert r.nota.sintese_receptor == "Entendi."
        assert r.autor.startswith("Ciente: Enf. Marcos Oliveira às ")
    de_novo = client.post("/passagens/PS-1/ciente", json={"sintese_receptor": "outra"})
    assert de_novo.json()["ciente_em"] == resp.json()["ciente_em"]
    assert nota("leito3", p).nota.sintese_receptor == "Entendi."


def test_erros_das_rotas(modelo):
    preparar()
    assert client.post("/passagens/PS-1/ciente", json={}).status_code == 409
    assert client.post("/passagens/PS-9/ciente", json={}).status_code == 404
    assert client.get("/passagens/PS-9").status_code == 404
    assert client.get("/enfermeiros/ninguem/passagens").status_code == 404


def test_prompt_sem_gabarito():
    texto = (Path(passagem.__file__).parents[1] / "prompts" / "passagem.md").read_text().lower()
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
