import asyncio
import hashlib
import json
import random
from pathlib import Path

from app import config, llm

PASTA = Path(__file__).resolve().parents[2] / "data" / "cache"


def chave(*partes: str) -> str:
    return hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()[:10]


def caminho(nome: str) -> Path:
    return PASTA / f"{nome}.json"


def ler(nome: str):
    arquivo = caminho(nome)
    if not config.settings.demo_cache or not arquivo.exists():
        return None
    return json.loads(arquivo.read_text(encoding="utf-8"))


def salvar(nome: str, dados) -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    caminho(nome).write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


async def gerar_json_async(prompt: str, schema, prefixo: str, esperar: bool = False) -> dict:
    nome = f"{prefixo}_{chave(schema.__name__, prompt)}"
    guardado = ler(nome)
    if guardado is not None:
        if esperar:
            await asyncio.sleep(random.uniform(1, 3))
        return guardado
    dados = await llm.gerar_json_async(prompt, schema)
    salvar(nome, dados)
    return dados
