from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Multi-Platform Prospect Discovery API"
    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    openai_base_url: str = "https://api.openai.com/v1"
    brave_api_key: str = ""
    search_timeout_seconds: float = 15.0
    llm_timeout_seconds: float = 30.0
    max_results_per_platform: int = 5
    cache_ttl_seconds: int = 300
    cache_max_entries: int = 64
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
