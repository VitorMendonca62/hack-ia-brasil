import asyncio
import logging
import time
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import llm
from app.contrato import Fonte, NotaIPASS, Passagem, PassagemPaciente, PedidoCiente, Ponto
from app.enfermeiros import enfermeiro, enfermeiros
from app.prompts import carregar_prompt
from app.prontuario import (
    buscar_registro,
    fontes_validas,
    paciente,
    registros,
    salvar,
    substituir_rascunho_passagem,
)

log = logging.getLogger(__name__)
router = APIRouter()

_passagens: dict[str, Passagem] = {}


class FonteModelo(BaseModel):
    registro_id: str
    trecho: str


class ItemModelo(BaseModel):
    texto: str
    fontes: list[FonteModelo]


class NotaModelo(BaseModel):
    gravidade_geral: Literal["estavel", "atencao", "instavel"]
    resumo: str
    pontos: list[ItemModelo]
    acoes: list[ItemModelo]
    contingencias: str


def agora() -> str:
    return datetime.now().strftime("%H:%M")


def montar_prompt(paciente_id: str, fala: str | None, audio_id: str) -> str:
    p = paciente(paciente_id)
    linhas = [
        f"[{r.id} | {r.tipo} | Dia {r.dia} {r.hora} | {r.autor}] {r.texto}"
        for r in registros(paciente_id)
        if r.tipo != "passagem"
    ]
    return "\n\n".join(
        [
            carregar_prompt("passagem").replace("{audio_id}", audio_id),
            "## Critérios de enfermagem\n\n" + carregar_prompt("enfermagem"),
            f"## Paciente\n\nLeito {p.leito}, {p.nome}, {p.idade} anos. "
            f"Internado por: {p.motivo_internacao} Hoje é o dia {p.dia_internacao} de internação.",
            "## Prontuário\n\n" + "\n".join(linhas),
            f"## Fala de quem sai ({audio_id})\n\n"
            + (fala or "Este paciente não foi mencionado na fala."),
        ]
    )


def itens_validos(paciente_id: str, itens: list[dict], fala: str, audio_id: str) -> list[Ponto]:
    validos = []
    for item in itens:
        fontes = []
        for f in item["fontes"]:
            registro_id = f["registro_id"].strip()
            if registro_id.lower().startswith("audio"):
                registro_id = audio_id
            else:
                registro = buscar_registro(paciente_id, registro_id)
                if registro is not None and registro.tipo == "passagem":
                    continue
            fontes.append(Fonte(registro_id=registro_id, trecho=f["trecho"]))
        fontes = fontes_validas(paciente_id, fontes, fala)
        if fontes:
            validos.append(Ponto(texto=item["texto"], fontes=fontes))
    log.info(
        "passagem %s: %d mantidos, %d descartados",
        paciente_id,
        len(validos),
        len(itens) - len(validos),
    )
    return validos


async def nota_paciente(paciente_id: str, mencionado: bool, transcricao: str, audio_id: str):
    fala = transcricao if mencionado else ""
    bruto = await llm.gerar_json_async(montar_prompt(paciente_id, fala, audio_id), NotaModelo)
    resumo = bruto["resumo"] if mencionado else f"Não mencionado no áudio. {bruto['resumo']}"
    return NotaIPASS(
        gravidade_geral=bruto["gravidade_geral"],
        resumo=resumo,
        pontos=itens_validos(paciente_id, bruto["pontos"], fala, audio_id),
        acoes=itens_validos(paciente_id, bruto["acoes"], fala, audio_id),
        contingencias=bruto["contingencias"],
        sintese_receptor="",
    )


async def preparar(de: str, para: str, paciente_ids: list[str], transcricao: str) -> Passagem:
    escala = {e.id: e for e in enfermeiros()}
    if de not in escala:
        raise ValueError(f"Enfermeiro {de} não encontrado")
    if para not in escala:
        raise ValueError(f"Não achei o enfermeiro {para}")
    if para == de:
        raise ValueError("A passagem precisa ser para outro enfermeiro")
    fora = [pid for pid in paciente_ids if pid not in escala[de].leitos]
    if fora:
        raise ValueError(f"Leito {', '.join(fora)} não está na sua escala")

    inicio = time.monotonic()
    passagem_id = f"PS-{len(_passagens) + 1}"
    audio_id = f"AUDIO-{passagem_id}"
    leitos = escala[de].leitos
    notas = await asyncio.gather(
        *[nota_paciente(pid, pid in paciente_ids, transcricao, audio_id) for pid in leitos]
    )
    autor = f"Passagem de {escala[de].nome} para {escala[para].nome}"
    pacientes = []
    for pid, nota in zip(leitos, notas, strict=True):
        registro = substituir_rascunho_passagem(
            pid,
            {
                "tipo": "passagem",
                "dia": paciente(pid).dia_internacao,
                "hora": agora(),
                "autor": autor,
                "texto": nota.resumo,
                "status": "rascunho",
                "nota": nota,
            },
        )
        pacientes.append(
            PassagemPaciente(
                paciente_id=pid, registro_id=registro.id, mencionado_no_audio=pid in paciente_ids
            )
        )
    nova = Passagem(
        id=passagem_id,
        de=de,
        para=para,
        criada_em=datetime.now().strftime("%Y-%m-%d %H:%M"),
        transcricao=transcricao,
        pacientes=pacientes,
    )
    _passagens[nova.id] = nova
    log.info("passagem %s preparada em %.1fs", nova.id, time.monotonic() - inicio)
    return nova


def buscar(passagem_id: str) -> Passagem:
    if passagem_id not in _passagens:
        raise HTTPException(404, f"Passagem {passagem_id} não encontrada")
    return _passagens[passagem_id]


def entregar(passagem_id: str) -> Passagem:
    passagem = buscar(passagem_id)
    if passagem.status == "rascunho":
        passagem.status = "entregue"
    return passagem


def passagens_para(enfermeiro_id: str) -> list[Passagem]:
    enfermeiro(enfermeiro_id)
    lista = [p for p in _passagens.values() if p.para == enfermeiro_id and p.status != "rascunho"]
    return sorted(lista, key=lambda p: int(p.id.split("-")[1]), reverse=True)


def ciente(passagem_id: str, sintese_receptor: str) -> Passagem:
    passagem = buscar(passagem_id)
    if passagem.status == "rascunho":
        raise HTTPException(409, "A passagem ainda não foi entregue")
    if passagem.status == "ciente":
        return passagem
    hora = agora()
    nome = enfermeiro(passagem.para).nome
    for item in passagem.pacientes:
        registro = buscar_registro(item.paciente_id, item.registro_id)
        if registro is None or registro.status != "rascunho":
            continue
        registro.nota.sintese_receptor = sintese_receptor
        registro.status = "assinado"
        registro.autor = f"Ciente: {nome} às {hora}"
        salvar(item.paciente_id)
    passagem.status = "ciente"
    passagem.ciente_em = hora
    return passagem


@router.get("/enfermeiros/{enfermeiro_id}/passagens")
def listar_passagens(enfermeiro_id: str) -> list[Passagem]:
    return passagens_para(enfermeiro_id)


@router.get("/passagens/{passagem_id}")
def ver_passagem(passagem_id: str) -> Passagem:
    return buscar(passagem_id)


@router.post("/passagens/{passagem_id}/ciente")
def dar_ciente(passagem_id: str, pedido: PedidoCiente) -> Passagem:
    return ciente(passagem_id, pedido.sintese_receptor)
