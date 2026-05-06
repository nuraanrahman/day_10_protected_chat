from functools import lru_cache
from pydantic_settings import BaseSettings
import os 
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "") 

class Settings(BaseSettings):
    openai_api_key: str = OPENAI_API_KEY
    anthropic_api_key: str = ""
    environment: str = "dev"
    log_level: str = "INFO"
    default_model: str = "gpt-5.4-mini-2026-03-17"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
