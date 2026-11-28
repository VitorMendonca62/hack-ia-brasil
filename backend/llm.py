# dono: B
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv(Path(__file__).parent.parent / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL")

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
        resposta = cliente().models.generate_content(
            model=GEMINI_MODEL, contents=prompt, config=_config(schema)
        )
    except ErroLLM:
        raise
    except Exception as e:
        raise ErroLLM(f"falha ao chamar o Gemini: {e}") from e
    return _ler(resposta)


async def gerar_json_async(prompt: str, schema) -> dict:
    try:
        resposta = await cliente().aio.models.generate_content(
            model=GEMINI_MODEL, contents=prompt, config=_config(schema)
        )
    except ErroLLM:
        raise
    except Exception as e:
        raise ErroLLM(f"falha ao chamar o Gemini: {e}") from e
    return _ler(resposta)


if __name__ == "__main__":
    import asyncio

    from pydantic import BaseModel

    class Teste(BaseModel):
        cidade: str
        estado: str

    print(gerar_json("Qual é a capital de Pernambuco?", Teste))
    print(asyncio.run(gerar_json_async("Qual é a capital da Bahia?", Teste)))
