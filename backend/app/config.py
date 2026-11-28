from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações lidas de variáveis de ambiente ou do arquivo .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Hack IA Brasil API"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    openai_api_key: SecretStr | None = None
    openai_model: str | None = None
    openai_temperature: float = 0
    openai_timeout_seconds: float = 30
    openai_max_retries: int = 2

    elevenlabs_api_key: SecretStr | None = None
    elevenlabs_transcribe_model: str = "scribe_v1"

    demo_cache: str = ""


settings = Settings()
