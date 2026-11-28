# dono: B
import json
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

_cliente = None


class ErroLLM(Exception):
    pass


def cliente():
    global _cliente
    if not GEMINI_API_KEY or not GEMINI_MODEL:
        raise ErroLLM("GEMINI_API_KEY e GEMINI_MODEL precisam estar no .env")
    if _cliente is None:
        _cliente = genai.Client(api_key=GEMINI_API_KEY)
    return _cliente


def _config(schema):
    return types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=schema,
        temperature=0.1,
    )


def _ler(resposta) -> dict:
    if not resposta.text:
        raise ErroLLM("o modelo devolveu uma resposta vazia")
    try:
        return json.loads(resposta.text)
    except json.JSONDecodeError as e:
        raise ErroLLM(f"o modelo não devolveu JSON válido: {e}") from e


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
