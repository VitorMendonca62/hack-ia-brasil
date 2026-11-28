# dono: B
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from contrato import Achado, Fonte, Gravidade
from llm import ErroLLM, gerar_json_async
from prontuario import paciente, registros, trecho_existe

PASTA_PROMPTS = Path(__file__).parent / "prompts"
AGENTES = ["clinico", "enfermagem", "farmacia", "nutricao"]
MAX_ACHADOS = 3

router = APIRouter()


class AchadoModelo(BaseModel):
    titulo: str
    gravidade: Gravidade
    explicacao: str
    acao_sugerida: str
    fontes: list[Fonte]


class RespostaModelo(BaseModel):
    achados: list[AchadoModelo]


def linha(r) -> str:
    return f"[{r.id} | {r.tipo} | Dia {r.dia} {r.hora} | {r.autor}] {r.texto}"


def montar_prompt(paciente_id: str, agente: str) -> str:
    p = paciente(paciente_id)
    cabecalho = (
        f"{p.nome}, {p.idade} anos, leito {p.leito}. Motivo da internação: {p.motivo_internacao} "
        f"Hoje é o dia {p.dia_internacao} de internação."
    )
    linhas = [linha(r) for r in registros(paciente_id) if r.tipo != "passagem"]
    return "\n\n".join([
        (PASTA_PROMPTS / f"{agente}.md").read_text(encoding="utf-8"),
        (PASTA_PROMPTS / "comum.md").read_text(encoding="utf-8"),
        "## Paciente\n\n" + cabecalho,
        "## Prontuário\n\n" + "\n".join(linhas),
    ])


def validar(paciente_id: str, agente: str, dados: dict) -> tuple[list[Achado], int]:
    achados, descartados = [], 0
    for a in dados.get("achados", [])[:MAX_ACHADOS]:
        fontes = []
        for f in a["fontes"]:
            if trecho_existe(paciente_id, f["registro_id"], f["trecho"]) and f not in fontes:
                fontes.append(f)
        if not fontes:
            descartados += 1
            continue
        achados.append(Achado(id=f"{agente}-{len(achados) + 1}", agente=agente, **{**a, "fontes": fontes}))
    return achados, descartados


async def revisar(paciente_id: str, agente: str) -> dict:
    if agente not in AGENTES:
        raise HTTPException(404, f"agente {agente} não existe")
    prompt = montar_prompt(paciente_id, agente)
    try:
        dados = await gerar_json_async(prompt, RespostaModelo)
    except ErroLLM as e:
        raise HTTPException(502, str(e)) from e
    achados, descartados = validar(paciente_id, agente, dados)
    return {"agente": agente, "achados": achados, "descartados": descartados}


@router.post("/pacientes/{paciente_id}/agentes/{agente}")
async def rodar_agente(paciente_id: str, agente: str):
    return await revisar(paciente_id, agente)


if __name__ == "__main__":
    import asyncio
    import sys

    paciente_id = sys.argv[1] if len(sys.argv) > 1 else "leito3"
    escolhidos = sys.argv[2:] or AGENTES

    async def rodar():
        respostas = await asyncio.gather(*(revisar(paciente_id, a) for a in escolhidos))
        for r in respostas:
            print(f"\n=== {r['agente']} ({len(r['achados'])} achados, {r['descartados']} descartados)")
            for a in r["achados"]:
                fontes = ", ".join(f"{f.registro_id}: \"{f.trecho}\"" for f in a.fontes)
                print(f"- [{a.gravidade}] {a.titulo}\n  {a.explicacao}\n  Ação: {a.acao_sugerida}\n  Fontes: {fontes}")

    asyncio.run(rodar())
