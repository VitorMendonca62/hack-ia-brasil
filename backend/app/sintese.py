import json
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.cache import gerar_json_async
from app.contrato import (
    AcaoIPASS,
    Achado,
    Alerta,
    Gravidade,
    NotaIPASS,
    PedidoSintese,
    Registro,
    RespostaSintese,
)
from app.prompts import carregar_prompt
from app.prontuario import (
    adicionar_registro,
    buscar_registro,
    paciente,
    registros,
    remover_registro,
)

ORDEM_GRAVIDADE = {"alta": 0, "media": 1, "baixa": 2}
ORDEM_AGENTES = ["clinico", "enfermagem", "farmacia", "nutricao"]
MEDICO = "Dr. Ricardo Lima"

router = APIRouter()


class Grupo(BaseModel):
    titulo: str
    gravidade: Gravidade
    achado_ids: list[str]


class Grupos(BaseModel):
    grupos: list[Grupo]


class NotaModelo(BaseModel):
    gravidade_geral: Literal["estavel", "atencao", "instavel"]
    resumo: str
    acoes: list[AcaoIPASS]
    contingencias: str


class Resolvido(BaseModel):
    alerta_id: str
    registro_id: str


class Resolvidos(BaseModel):
    resolvidos: list[Resolvido]


PROMPT_AGRUPAR = carregar_prompt("sintese_agrupar")

PROMPT_NOTA = carregar_prompt("sintese_nota")

PROMPT_RESOLVIDOS = carregar_prompt("sintese_resolvidos")


def linha(r) -> str:
    return f"[{r.id} | {r.tipo} | Dia {r.dia} {r.hora} | {r.autor}] {r.texto}"


def texto_prontuario(paciente_id: str) -> str:
    return "\n".join(linha(r) for r in registros(paciente_id) if r.tipo != "passagem")


def texto_paciente(paciente_id: str) -> str:
    p = paciente(paciente_id)
    return (
        f"Paciente: {p.nome}, {p.idade} anos, leito {p.leito}. "
        f"Motivo da internação: {p.motivo_internacao} Dia {p.dia_internacao} de internação."
    )


async def agrupar(paciente_id: str, achados: list[Achado]) -> list[Grupo]:
    if not achados:
        return []
    lista = [
        {
            "id": a.id,
            "agente": a.agente,
            "titulo": a.titulo,
            "gravidade": a.gravidade,
            "explicacao": a.explicacao,
        }
        for a in achados
    ]
    prompt = PROMPT_AGRUPAR.format(achados=json.dumps(lista, ensure_ascii=False, indent=1))
    dados = await gerar_json_async(prompt, Grupos, f"{paciente_id}_sintese_grupos")
    return [Grupo(**g) for g in dados["grupos"]]


def montar_alertas(achados: list[Achado], grupos: list[Grupo]) -> list[Alerta]:
    por_id = {a.id: a for a in achados}
    usados = set()
    candidatos = []
    for g in grupos:
        ids = [i for i in g.achado_ids if i in por_id and i not in usados]
        if ids:
            usados.update(ids)
            candidatos.append((g.titulo, g.gravidade, ids))
    for a in achados:
        if a.id not in usados:
            candidatos.append((a.titulo, a.gravidade, [a.id]))

    alertas = []
    for titulo, gravidade, ids in candidatos:
        do_grupo = [por_id[i] for i in ids]
        agentes = [ag for ag in ORDEM_AGENTES if any(a.agente == ag for a in do_grupo)]
        fontes = []
        for a in do_grupo:
            for f in a.fontes:
                if f not in fontes:
                    fontes.append(f)
        alertas.append(
            {
                "titulo": titulo,
                "gravidade": gravidade,
                "agentes": agentes,
                "achado_ids": ids,
                "fontes": fontes,
            }
        )

    alertas.sort(key=lambda a: (ORDEM_GRAVIDADE[a["gravidade"]], -len(a["agentes"])))
    return [Alerta(id=f"AL-{n}", **a) for n, a in enumerate(alertas, start=1)]


def texto_alertas(alertas: list[Alerta], achados: list[Achado]) -> str:
    por_id = {a.id: a for a in achados}
    linhas = []
    for al in alertas:
        detalhes = " ".join(por_id[i].explicacao for i in al.achado_ids if i in por_id)
        linhas.append(
            f"- {al.id} [{al.gravidade}] ({', '.join(al.agentes)}) {al.titulo}. {detalhes}"
        )
    return "\n".join(linhas) or "(nenhum alerta)"


async def escrever_nota(
    paciente_id: str, alertas: list[Alerta], achados: list[Achado]
) -> NotaIPASS:
    prompt = PROMPT_NOTA.format(
        paciente=texto_paciente(paciente_id),
        prontuario=texto_prontuario(paciente_id),
        alertas=texto_alertas(alertas, achados),
    )
    dados = await gerar_json_async(prompt, NotaModelo, f"{paciente_id}_sintese_nota")
    ids = {a.id for a in alertas}
    acoes = [a for a in dados["acoes"] if a["alerta_id"] in ids]
    return NotaIPASS(**{**dados, "acoes": acoes, "sintese_receptor": ""})


async def marcar_resolvidos(
    paciente_id: str, anteriores: list[Alerta], proximo: int
) -> list[Alerta]:
    abertos = [a for a in anteriores if a.status != "resolvido"]
    if not abertos:
        return []
    texto = "\n".join(f"- {a.id} [{a.gravidade}] {a.titulo}" for a in abertos)
    dados = await gerar_json_async(
        PROMPT_RESOLVIDOS.format(alertas=texto, prontuario=texto_prontuario(paciente_id)),
        Resolvidos,
        f"{paciente_id}_sintese_resolvidos",
    )
    por_id = {a.id: a for a in abertos}
    resolvidos = []
    for r in dados["resolvidos"]:
        alerta = por_id.pop(r["alerta_id"], None)
        if alerta is None or buscar_registro(paciente_id, r["registro_id"]) is None:
            continue
        if r["registro_id"] in {f.registro_id for f in alerta.fontes}:
            continue
        resolvidos.append(
            alerta.model_copy(
                update={
                    "id": f"AL-{proximo}",
                    "status": "resolvido",
                    "resolvido_em": r["registro_id"],
                }
            )
        )
        proximo += 1
    return resolvidos


def gravar_nota(paciente_id: str, nota: NotaIPASS) -> Registro:
    for r in list(registros(paciente_id)):
        if r.tipo == "passagem" and r.status != "assinado":
            remover_registro(paciente_id, r.id)
    return adicionar_registro(
        paciente_id,
        {
            "tipo": "passagem",
            "dia": paciente(paciente_id).dia_internacao,
            "hora": datetime.now().strftime("%H:%M"),
            "autor": "Equipe de IA",
            "texto": nota.resumo,
            "status": "rascunho",
            "nota": nota,
        },
    )


@router.post("/pacientes/{paciente_id}/sintese")
async def sintetizar(paciente_id: str, pedido: PedidoSintese) -> RespostaSintese:
    paciente(paciente_id)
    alertas = montar_alertas(pedido.achados, await agrupar(paciente_id, pedido.achados))
    if pedido.alertas_anteriores:
        proximo = len(alertas) + 1
        alertas += await marcar_resolvidos(paciente_id, pedido.alertas_anteriores, proximo)
    ativos = [a for a in alertas if a.status != "resolvido"]
    nota = await escrever_nota(paciente_id, ativos, pedido.achados)
    registro_nota = gravar_nota(paciente_id, nota)
    return RespostaSintese(alertas=alertas, nota=nota, registro_nota=registro_nota)


@router.post("/pacientes/{paciente_id}/registros/{registro_id}/assinar")
def assinar(paciente_id: str, registro_id: str) -> Registro:
    registro = buscar_registro(paciente_id, registro_id)
    if registro is None:
        raise HTTPException(404, f"registro {registro_id} não encontrado")
    if registro.tipo != "passagem":
        raise HTTPException(400, "só a nota de passagem pode ser assinada")
    registro.status = "assinado"
    registro.autor = f"Assinado por {MEDICO}"
    registro.hora = datetime.now().strftime("%H:%M")
    return registro
