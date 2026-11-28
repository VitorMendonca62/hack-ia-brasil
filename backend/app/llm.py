from functools import lru_cache

import openai
from langchain_openai import ChatOpenAI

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
