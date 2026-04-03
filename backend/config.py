"""
Configuration management for Dynamic PowerTechsOS backend.
Uses pydantic-settings for environment variable handling.
"""

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    database_url: str = (
        "postgresql+asyncpg://powertechs:dev_password@localhost:5432/powertechs"
    )
    database_echo: bool = False  # Set True for SQL logging

    # OpenAI
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o-mini"
    openai_validation_model: str = "gpt-4o"

    # API settings
    api_prefix: str = "/api/v1"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "https://powertechs-frontend.onrender.com",
        "https://powertechs.onrender.com",
    ]

    # Rate limiting
    rate_limit_per_minute: int = 60
    etd_rate_limit_per_minute: int = 20

    # Computation settings
    clustering_k: int = 20  # Number of skill clusters
    min_validation_score: float = 3.5  # Minimum score for task validation
    dedup_similarity_threshold: float = 0.85  # Cosine similarity threshold

    # Feature flags
    auto_recompute_on_push: bool = True
    use_precomputed_notebook_outputs: bool = True
    precomputed_data_root: str = str(Path(__file__).parent / "data")

    @property
    def sync_database_url(self) -> str:
        """Get synchronous database URL for Alembic migrations."""
        return self.database_url.replace("+asyncpg", "")


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
