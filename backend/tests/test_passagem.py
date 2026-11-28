import asyncio

import pytest
from fastapi.testclient import TestClient

from app import passagem, prontuario
from app.main import app

client = TestClient(app)

AUDIO = (
    "Passando o plantão pro Marcos. Leito 3, seu José, passou a noite agitado, chamou várias vezes."
)


@pytest.fixture(autouse=True)
def limpo():
    prontuario.carregar()
    passagem._passagens.clear()
    yield
    prontuario.carregar()
    passagem._passagens.clear()


@pytest.fixture
def modelo(monkeypatch):
    prompts = []

    async def falso(prompt, schema, prefixo, esperar=False):
        prompts.append((prefixo, prompt))
        return {
            "gravidade_geral": "atencao",
            "resumo": "Resumo do paciente.",
            "pontos": [
                {
                    "texto": "Ponto com fonte boa",
                    "fontes": [{"registro_id": "EN-1", "trecho": "tentou sair do leito sozinho"}],
                },
                {
                    "texto": "Ponto inventado",
                    "fontes": [{"registro_id": "EN-1", "trecho": "caiu da cama"}],
                },
                {
                    "texto": "Do áudio",
                    "fontes": [{"registro_id": "AUDIO", "trecho": "passou a noite agitado"}],
                },
            ],
            "acoes": [
                {
                    "texto": "Ação sem fonte válida",
                    "fontes": [{"registro_id": "XX-9", "trecho": "nada"}],
                },
                {
                    "texto": "Confirmar com o médico",
                    "fontes": [{"registro_id": "PR-2", "trecho": "Clonazepam 2mg VO à noite"}],
                },
            ],
            "contingencias": "",
        }

    monkeypatch.setattr(passagem, "gerar_json_async", falso)
    return prompts


def preparar(**kw):
    return asyncio.run(passagem.preparar("paula", "marcos", kw.get("audio", AUDIO), kw.get("ids")))


def test_fontes_invalidas_saem(modelo):
    nota = asyncio.run(passagem.escrever_nota("leito3"))
    assert [p.texto for p in nota.pontos] == ["Ponto com fonte boa"]
    assert [a.texto for a in nota.acoes] == ["Confirmar com o médico"]
    assert nota.sintese_receptor == ""


def test_passagem_cobre_a_escala_e_marca_nao_mencionado(modelo):
    p = preparar()
    assert p.id == "PS-1" and p.status == "rascunho"
    citados = {i.paciente_id: i.mencionado_no_audio for i in p.pacientes}
    assert citados == {"leito3": True, "leito5": False}
    prompt_leito5 = next(t for prefixo, t in modelo if prefixo == "leito5_passagem")
    assert "não foi mencionado no áudio" in prompt_leito5


def test_fonte_do_audio_vira_audio_da_passagem(modelo):
    p = preparar()
    registro = prontuario.buscar_registro("leito3", p.pacientes[0].registro_id)
    fontes = [f for ponto in registro.nota.pontos for f in ponto.fontes]
    assert any(f.registro_id == "AUDIO-PS-1" for f in fontes)
    sem_audio = prontuario.buscar_registro("leito5", p.pacientes[1].registro_id)
    assert all(
        f.registro_id != "AUDIO-PS-1" for ponto in sem_audio.nota.pontos for f in ponto.fontes
    )


def test_nota_entra_como_rascunho_e_substitui_o_anterior(modelo):
    preparar()
    preparar()
    rascunhos = [r for r in prontuario.registros("leito3") if r.tipo == "passagem"]
    assert len(rascunhos) == 1 and rascunhos[0].status == "rascunho"


def test_recusa_enfermeiro_invalido_e_leito_fora_da_escala(modelo):
    with pytest.raises(Exception, match="não encontrado"):
        asyncio.run(passagem.preparar("paula", "ninguem", AUDIO))
    with pytest.raises(Exception, match="outro enfermeiro"):
        asyncio.run(passagem.preparar("paula", "paula", AUDIO))
    with pytest.raises(Exception, match="Fora da escala"):
        asyncio.run(passagem.preparar("paula", "marcos", AUDIO, ["leito9"]))


def test_entrega_caixa_e_ciente(modelo):
    p = preparar()
    assert client.get("/enfermeiros/marcos/passagens").json() == []
    assert client.post(f"/passagens/{p.id}/enviar").json()["status"] == "entregue"
    caixa = client.get("/enfermeiros/marcos/passagens").json()
    assert [c["id"] for c in caixa] == ["PS-1"]
    resp = client.post(f"/passagens/{p.id}/ciente", json={"sintese_receptor": "Entendi."})
    assert resp.json()["status"] == "ciente"
    registro = prontuario.buscar_registro("leito3", p.pacientes[0].registro_id)
    assert registro.status == "assinado"
    assert registro.nota.sintese_receptor == "Entendi."
    assert "Ciente: Enf. Marcos Alves" in registro.autor


def test_ciente_antes_da_entrega_400(modelo):
    p = preparar()
    assert client.post(f"/passagens/{p.id}/ciente", json={}).status_code == 400


def test_assinar_rascunho_de_enfermagem():
    r = prontuario.adicionar_registro(
        "leito3",
        {
            "tipo": "enfermagem",
            "dia": 3,
            "hora": "03:00",
            "autor": "Enf. Paula Martins",
            "texto": "x",
            "status": "rascunho",
        },
    )
    resp = client.post(f"/pacientes/leito3/registros/{r.id}/assinar")
    assert resp.json()["status"] == "assinado"
    assert client.post(f"/pacientes/leito3/registros/{r.id}/assinar").status_code == 400
    assert client.post("/pacientes/leito3/registros/PR-1/assinar").status_code == 400
    assert client.post("/pacientes/leito3/registros/EN-99/assinar").status_code == 404


def test_lista_enfermeiros():
    assert [e["id"] for e in client.get("/enfermeiros").json()] == ["paula", "marcos"]


def test_quem_assume_ve_so_os_pacientes_dele(modelo, monkeypatch):
    from app import enfermeiros

    monkeypatch.setattr(enfermeiros.buscar("marcos"), "leitos", ["leito3"])
    p = preparar()
    assert [i.paciente_id for i in p.pacientes] == ["leito3"]
