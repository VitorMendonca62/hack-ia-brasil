import json

from fastapi import HTTPException
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from app import enfermeiros, passagem
from app.prontuario import adicionar_registro, normalizar, paciente, registros
from app.prontuario import listar_pacientes as todos_pacientes


def contexto(config: RunnableConfig) -> dict:
    return config["configurable"]


def saida(config: RunnableConfig) -> dict:
    return contexto(config)["saida"]


def erro(exc: HTTPException) -> str:
    return f"Erro: {exc.detail}"


@tool
def listar_meus_pacientes(config: RunnableConfig) -> str:
    """Lista os pacientes do enfermeiro que está falando, pela escala do turno."""
    enfermeiro = enfermeiros.buscar(contexto(config)["enfermeiro_id"])
    lista = [paciente(pid) for pid in enfermeiro.leitos]
    return json.dumps(
        [{"paciente_id": p.id, "leito": p.leito, "nome": p.nome} for p in lista],
        ensure_ascii=False,
    )


@tool
def buscar_paciente(termo: str) -> str:
    """Resolve um paciente dito na fala ("leito 3", "seu José") no id do prontuário."""
    texto = normalizar(termo)
    achados = [
        {"paciente_id": p.id, "leito": p.leito, "nome": p.nome}
        for p in todos_pacientes()
        if f"leito {p.leito}" in texto
        or texto.strip() == str(p.leito)
        or any(n in texto.split() for n in normalizar(p.nome).split() if len(n) > 3)
    ]
    return json.dumps(achados, ensure_ascii=False) if achados else "Nenhum paciente encontrado"


@tool
def consultar_escala() -> str:
    """Mostra a escala da unidade: cada enfermeiro, o turno e os leitos dele."""
    return json.dumps([e.model_dump() for e in enfermeiros.todos()], ensure_ascii=False)


def ler(paciente_id: str, tipos: set[str], desde_dia: int | None) -> str:
    try:
        lista = [
            passagem.linha(r)
            for r in registros(paciente_id)
            if r.tipo in tipos and (desde_dia is None or r.dia >= desde_dia)
        ]
    except HTTPException as exc:
        return erro(exc)
    return "\n".join(lista) or "Nenhum registro"


@tool
def ler_evolucoes(paciente_id: str, desde_dia: int | None = None) -> str:
    """Lê evoluções, anotações de enfermagem, nutrição e exames do paciente, a partir de um dia."""
    return ler(paciente_id, {"evolucao", "enfermagem", "nutricao", "exame"}, desde_dia)


@tool
def ler_prescricao(paciente_id: str) -> str:
    """Lê as prescrições do paciente; a última é a que vale agora."""
    return ler(paciente_id, {"prescricao"}, None)


@tool
def registrar_evolucao(paciente_id: str, texto: str, config: RunnableConfig) -> str:
    """Registra no prontuário uma evolução de enfermagem ditada, como rascunho."""
    try:
        autor = enfermeiros.buscar(contexto(config)["enfermeiro_id"]).nome
        registro = adicionar_registro(
            paciente_id,
            {
                "tipo": "enfermagem",
                "dia": paciente(paciente_id).dia_internacao,
                "hora": passagem.agora(),
                "autor": autor,
                "texto": texto.strip(),
                "status": "rascunho",
            },
        )
    except HTTPException as exc:
        return erro(exc)
    saida(config)["registros"].append(registro)
    return json.dumps({"registro_id": registro.id, "status": "rascunho"})


@tool
async def resumir_paciente(paciente_id: str, config: RunnableConfig) -> str:
    """Resume o estado do paciente para o plantão, com fontes conferidas no prontuário."""
    try:
        nota = await passagem.escrever_nota(paciente_id)
    except HTTPException as exc:
        return erro(exc)
    for item in [*nota.pontos, *nota.acoes]:
        saida(config)["fontes"].extend(item.fontes)
    return nota.model_dump_json(exclude={"sintese_receptor"})


@tool
async def preparar_passagem(para: str, paciente_ids: list[str], config: RunnableConfig) -> str:
    """Prepara o rascunho da passagem de plantão para o enfermeiro `para`; só é enviada depois que
    o enfermeiro confirmar na tela."""
    ctx = contexto(config)
    try:
        nova = await passagem.preparar(ctx["enfermeiro_id"], para, ctx["transcricao"], paciente_ids)
    except HTTPException as exc:
        return erro(exc)
    saida(config)["passagem"] = nova
    return json.dumps(
        {
            "passagem_id": nova.id,
            "para": nova.para,
            "pacientes": [p.model_dump() for p in nova.pacientes],
        },
        ensure_ascii=False,
    )


FERRAMENTAS = [
    listar_meus_pacientes,
    buscar_paciente,
    consultar_escala,
    ler_evolucoes,
    ler_prescricao,
    resumir_paciente,
    registrar_evolucao,
    preparar_passagem,
]
