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


def _estruturado(schema):
    return get_llm().with_structured_output(schema, method="json_schema", strict=True)


def gerar_json(prompt: str, schema) -> dict:
    try:
        return _estruturado(schema).invoke(prompt).model_dump()
    except LLMIndisponivel:
        raise
    except openai.APIError as exc:
        raise traduzir_erro(exc) from exc
    except Exception as exc:
        raise LLMIndisponivel(502, "Resposta inválida do provedor de LLM") from exc


async def gerar_json_async(prompt: str, schema) -> dict:
    try:
        resposta = await _estruturado(schema).ainvoke(prompt)
    except LLMIndisponivel:
        raise
    except openai.APIError as exc:
        raise traduzir_erro(exc) from exc
    except Exception as exc:
        raise LLMIndisponivel(502, "Resposta inválida do provedor de LLM") from exc
    return resposta.model_dump()


MODELO_TRANSCRICAO = "gpt-4o-mini-transcribe"


async def transcrever_audio(nome: str, conteudo: bytes, tipo: str, vocabulario: str = "") -> str:
    s = config.settings
    if s.openai_api_key is None or not s.openai_api_key.get_secret_value():
        raise LLMIndisponivel(503, "LLM não configurado")
    cliente = openai.AsyncOpenAI(
        api_key=s.openai_api_key.get_secret_value(),
        timeout=s.openai_timeout_seconds,
        max_retries=s.openai_max_retries,
    )
    try:
        resposta = await cliente.audio.transcriptions.create(
            model=MODELO_TRANSCRICAO,
            file=(nome, conteudo, tipo),
            language="pt",
            prompt=vocabulario or openai.omit,
        )
    except openai.APIError as exc:
        raise traduzir_erro(exc) from exc
    return resposta.text.strip()
