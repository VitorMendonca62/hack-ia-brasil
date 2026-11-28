# dono: C
import json
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from contrato import Achado, Alerta, Gravidade, NomeAgente, NotaIPASS
from llm import ErroLLM, gerar_json_async
from prontuario import adicionar_registro, buscar_registro, paciente, registros, remover_registro

ORDEM_GRAVIDADE = {"alta": 0, "media": 1, "baixa": 2}
ORDEM_AGENTES = ["clinico", "enfermagem", "farmacia", "nutricao"]
MEDICO = "Dr. Ricardo Lima"

router = APIRouter()


class Pedido(BaseModel):
    achados: list[Achado]
    alertas_anteriores: list[Alerta] | None = None


class Grupo(BaseModel):
    titulo: str
    gravidade: Gravidade
    achado_ids: list[str]


class Grupos(BaseModel):
    grupos: list[Grupo]


class Acao(BaseModel):
    texto: str
    alerta_id: str


class NotaModelo(BaseModel):
    gravidade_geral: Literal["estavel", "atencao", "instavel"]
    resumo: str
    acoes: list[Acao]
    contingencias: str


class Resolvido(BaseModel):
    alerta_id: str
    registro_id: str


class Resolvidos(BaseModel):
    resolvidos: list[Resolvido]


PROMPT_AGRUPAR = """Você coordena uma equipe de revisão clínica (clínico, enfermagem, farmácia e nutrição) que revisou o prontuário de um paciente internado antes da troca de plantão.

Abaixo estão os achados de cada membro da equipe. Junte em um mesmo grupo os achados que tratam do MESMO problema clínico, mesmo vindos de agentes diferentes ou escritos com palavras diferentes. Por exemplo, a farmácia apontar um medicamento incompatível com o estado do paciente e a nutrição apontar a mesma incompatibilidade pelo lado da dieta é um problema só.

Regras:
- Cada achado entra em no máximo um grupo. Use os ids exatamente como aparecem.
- Não junte problemas diferentes só porque envolvem o mesmo medicamento ou o mesmo dia.
- Achado que não se parece com nenhum outro vira um grupo sozinho.
- `titulo`: até 12 palavras, concreto, dizendo o problema e a circunstância.
- `gravidade`: a maior gravidade entre os achados do grupo, a menos que juntos eles mostrem um risco maior.

Achados:
{achados}
"""

PROMPT_NOTA = """Você escreve a nota de passagem de plantão no formato I-PASS para o médico que vai assumir a enfermaria. A nota é um rascunho que o médico vai revisar e assinar.

Definições do I-PASS:
- Illness severity (`gravidade_geral`): "estavel", "atencao" ou "instavel".
- Patient summary (`resumo`): 3 a 5 frases com quem é o paciente, por que está internado, como evoluiu e o que está programado.
- Action list (`acoes`): o que quem assume precisa fazer neste plantão. Cada ação aponta para o `alerta_id` que a justifica.
- Situation awareness and contingency (`contingencias`): o que pode acontecer e o que fazer, no formato "Se acontecer X, fazer Y".
- Synthesis by receiver: é preenchido por quem recebe o plantão. Você não escreve.

Regras:
- Use só o que está no prontuário e nos alertas. Não invente dados.
- Toda ação aponta para um alerta da lista abaixo. Nenhuma ação pode trazer um problema que não está nos alertas.
- Ordene as ações pela gravidade do alerta.
- Escreva em português do Brasil, de forma direta, como um médico escreve para outro.

{paciente}

Prontuário:
{prontuario}

Alertas da equipe:
{alertas}
"""

PROMPT_RESOLVIDOS = """Na revisão anterior do prontuário, a equipe gerou os alertas abaixo. Desde então, entraram novos registros.

Diga quais alertas anteriores foram RESOLVIDOS por algum registro do prontuário, ou seja, um registro que suspendeu ou ajustou a causa do problema, ou definiu uma conduta que o elimina. Para cada um, informe o `alerta_id` e o `registro_id` que resolveu.

Só conte como resolvido se o registro tratar diretamente do problema. Se a dúvida persistir, não inclua.

Alertas anteriores:
{alertas}

Prontuário:
{prontuario}
"""


def linha(r) -> str:
    return f"[{r.id} | {r.tipo} | Dia {r.dia} {r.hora} | {r.autor}] {r.texto}"


def texto_prontuario(paciente_id: str) -> str:
    return "\n".join(linha(r) for r in registros(paciente_id) if r.tipo != "passagem")


def texto_paciente(paciente_id: str) -> str:
    p = paciente(paciente_id)
    return (
        f"Paciente: {p.nome}, {p.idade} anos, leito {p.leito}. Motivo da internação: {p.motivo_internacao} "
        f"Dia {p.dia_internacao} de internação."
    )


async def agrupar(achados: list[Achado]) -> list[Grupo]:
    if not achados:
        return []
    lista = [
        {"id": a.id, "agente": a.agente, "titulo": a.titulo, "gravidade": a.gravidade, "explicacao": a.explicacao}
        for a in achados
    ]
    dados = await gerar_json_async(PROMPT_AGRUPAR.format(achados=json.dumps(lista, ensure_ascii=False, indent=1)), Grupos)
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
        alertas.append({"titulo": titulo, "gravidade": gravidade, "agentes": agentes, "achado_ids": ids, "fontes": fontes})

    alertas.sort(key=lambda a: (ORDEM_GRAVIDADE[a["gravidade"]], -len(a["agentes"])))
    return [Alerta(id=f"AL-{n}", **a) for n, a in enumerate(alertas, start=1)]


def texto_alertas(alertas: list[Alerta], achados: list[Achado]) -> str:
    por_id = {a.id: a for a in achados}
    linhas = []
    for al in alertas:
        detalhes = " ".join(por_id[i].explicacao for i in al.achado_ids if i in por_id)
        linhas.append(f"- {al.id} [{al.gravidade}] ({', '.join(al.agentes)}) {al.titulo}. {detalhes}")
    return "\n".join(linhas) or "(nenhum alerta)"


async def escrever_nota(paciente_id: str, alertas: list[Alerta], achados: list[Achado]) -> NotaIPASS:
    prompt = PROMPT_NOTA.format(
        paciente=texto_paciente(paciente_id),
        prontuario=texto_prontuario(paciente_id),
        alertas=texto_alertas(alertas, achados),
    )
    dados = await gerar_json_async(prompt, NotaModelo)
    ids = {a.id for a in alertas}
    acoes = [a for a in dados["acoes"] if a["alerta_id"] in ids]
    return NotaIPASS(**{**dados, "acoes": acoes, "sintese_receptor": ""})


async def marcar_resolvidos(paciente_id: str, anteriores: list[Alerta], proximo: int) -> list[Alerta]:
    abertos = [a for a in anteriores if a.status != "resolvido"]
    if not abertos:
        return []
    texto = "\n".join(f"- {a.id} [{a.gravidade}] {a.titulo}" for a in abertos)
    dados = await gerar_json_async(
        PROMPT_RESOLVIDOS.format(alertas=texto, prontuario=texto_prontuario(paciente_id)), Resolvidos
    )
    por_id = {a.id: a for a in abertos}
    resolvidos = []
    for r in dados["resolvidos"]:
        alerta = por_id.pop(r["alerta_id"], None)
        if alerta is None or buscar_registro(paciente_id, r["registro_id"]) is None:
            continue
        if r["registro_id"] in {f.registro_id for f in alerta.fontes}:
            continue
        resolvidos.append(alerta.model_copy(update={"id": f"AL-{proximo}", "status": "resolvido", "resolvido_em": r["registro_id"]}))
        proximo += 1
    return resolvidos


def gravar_nota(paciente_id: str, nota: NotaIPASS):
    for r in list(registros(paciente_id)):
        if r.tipo == "passagem" and r.status != "assinado":
            remover_registro(paciente_id, r.id)
    return adicionar_registro(paciente_id, {
        "tipo": "passagem",
        "dia": paciente(paciente_id).dia_internacao,
        "hora": datetime.now().strftime("%H:%M"),
        "autor": "Equipe de IA",
        "texto": nota.resumo,
        "status": "rascunho",
        "nota": nota,
    })


@router.post("/pacientes/{paciente_id}/sintese")
async def sintetizar(paciente_id: str, pedido: Pedido):
    paciente(paciente_id)
    try:
        alertas = montar_alertas(pedido.achados, await agrupar(pedido.achados))
        if pedido.alertas_anteriores:
            alertas += await marcar_resolvidos(paciente_id, pedido.alertas_anteriores, len(alertas) + 1)
        ativos = [a for a in alertas if a.status != "resolvido"]
        nota = await escrever_nota(paciente_id, ativos, pedido.achados)
    except ErroLLM as e:
        raise HTTPException(502, str(e)) from e
    return {"alertas": alertas, "nota": nota, "registro_nota": gravar_nota(paciente_id, nota)}


@router.post("/pacientes/{paciente_id}/registros/{registro_id}/assinar")
def assinar(paciente_id: str, registro_id: str):
    registro = buscar_registro(paciente_id, registro_id)
    if registro is None:
        raise HTTPException(404, f"registro {registro_id} não encontrado")
    if registro.tipo != "passagem":
        raise HTTPException(400, "só a nota de passagem pode ser assinada")
    registro.status = "assinado"
    registro.autor = f"Assinado por {MEDICO}"
    registro.hora = datetime.now().strftime("%H:%M")
    return registro
