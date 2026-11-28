from functools import lru_cache

import openai
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app import config


class LLMIndisponivel(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@lru_cache
def get_llm() -> ChatOpenAI:
    s = config.settings
    if s.openai_api_key is None or not s.openai_api_key.get_secret_value() or not s.openai_model:
        raise LLMIndisponivel(503, "LLM não configurado")
    return ChatOpenAI(
        model=s.openai_model,
        api_key=s.openai_api_key,
        temperature=s.openai_temperature,
        timeout=s.openai_timeout_seconds,
        max_retries=s.openai_max_retries,
    )


def traduzir_erro(exc: openai.APIError) -> LLMIndisponivel:
    if isinstance(exc, openai.AuthenticationError):
        return LLMIndisponivel(502, "Falha ao autenticar com o provedor de LLM")
    if isinstance(exc, openai.RateLimitError):
        return LLMIndisponivel(503, "Provedor de LLM sobrecarregado, tente novamente")
    if isinstance(exc, openai.APITimeoutError):
        return LLMIndisponivel(504, "Provedor de LLM não respondeu a tempo")
    return LLMIndisponivel(502, "Erro no provedor de LLM")


async def gerar_json_async(prompt: str, schema: type[BaseModel]) -> dict:
    llm = get_llm().with_structured_output(schema)
    try:
        saida = await llm.ainvoke(prompt)
    except openai.APIError as exc:
        raise traduzir_erro(exc) from exc
    return saida.model_dump() if isinstance(saida, BaseModel) else saida


async def transcrever(arquivo: bytes, nome: str, vocabulario: str) -> str:
    s = config.settings
    if s.openai_api_key is None or not s.openai_api_key.get_secret_value():
        raise LLMIndisponivel(503, "LLM não configurado")
    cliente = openai.AsyncOpenAI(
        api_key=s.openai_api_key.get_secret_value(),
        timeout=s.openai_timeout_seconds,
        max_retries=s.openai_max_retries,
    )
    try:
        r = await cliente.audio.transcriptions.create(
            model=s.openai_transcribe_model,
            file=(nome, arquivo),
            language="pt",
            prompt=vocabulario,
        )
    except openai.APIError as exc:
        raise traduzir_erro(exc) from exc
    return r.text
