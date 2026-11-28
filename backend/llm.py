# dono: B
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI, OpenAI

load_dotenv(Path(__file__).parent.parent / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL")

_cliente = None
_cliente_async = None


class ErroLLM(Exception):
    pass


def _conferir_env():
    if not OPENAI_API_KEY or not OPENAI_MODEL:
        raise ErroLLM("OPENAI_API_KEY e OPENAI_MODEL precisam estar no .env")


def cliente():
    global _cliente
    _conferir_env()
    if _cliente is None:
        _cliente = OpenAI(api_key=OPENAI_API_KEY)
    return _cliente


def cliente_async():
    global _cliente_async
    _conferir_env()
    if _cliente_async is None:
        _cliente_async = AsyncOpenAI(api_key=OPENAI_API_KEY)
    return _cliente_async


def _ler(resposta) -> dict:
    if resposta.output_parsed is None:
        raise ErroLLM("o modelo não devolveu uma resposta no formato pedido")
    return resposta.output_parsed.model_dump()


def gerar_json(prompt: str, schema) -> dict:
    try:
        resposta = cliente().responses.parse(model=OPENAI_MODEL, input=prompt, text_format=schema)
    except ErroLLM:
        raise
    except Exception as e:
        raise ErroLLM(f"falha ao chamar a OpenAI: {e}") from e
    return _ler(resposta)


async def gerar_json_async(prompt: str, schema) -> dict:
    try:
        resposta = await cliente_async().responses.parse(
            model=OPENAI_MODEL, input=prompt, text_format=schema
        )
    except ErroLLM:
        raise
    except Exception as e:
        raise ErroLLM(f"falha ao chamar a OpenAI: {e}") from e
    return _ler(resposta)


if __name__ == "__main__":
    import asyncio

    from pydantic import BaseModel

    class Teste(BaseModel):
        cidade: str
        estado: str

    print(gerar_json("Qual é a capital de Pernambuco?", Teste))
    print(asyncio.run(gerar_json_async("Qual é a capital da Bahia?", Teste)))
