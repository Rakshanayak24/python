from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Website Link Analysis API"
    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    openai_base_url: str = "https://api.openai.com/v1"
    request_timeout_seconds: float = 20.0
    llm_timeout_seconds: float = 60.0
    max_page_bytes: int = 1_500_000
    max_content_chars: int = 16_000
    cache_ttl_seconds: int = 900
    cache_max_entries: int = 128
    user_agent: str = "LinkAnalysisBot/1.0 (+website content analysis)"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
