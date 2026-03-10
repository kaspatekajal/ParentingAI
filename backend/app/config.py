"""
Configuration management for the Co-Parenting AI application.
Uses Pydantic Settings for environment variable management.
"""

from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Co-Parenting AI Agents"
    debug: bool = False

    # Anthropic API (for negotiation agents)
    anthropic_api_key: str
    anthropic_model: str = "claude-sonnet-4-20250514"
    anthropic_model_judge: str = "claude-opus-4-20250514"  # Kept for judge.py backward compatibility

    # OpenAI API (for LLM-as-Judge — different model family to avoid self-evaluation bias)
    openai_api_key: Optional[str] = None
    openai_model_judge: str = "gpt-5.1"

    # Google Calendar OAuth - Parent A
    google_credentials_parent_a: Optional[str] = None  # Path to credentials file for Parent A
    google_calendar_id_parent_a: str = "primary"

    # Google Calendar OAuth - Parent B
    google_credentials_parent_b: Optional[str] = None  # Path to credentials file for Parent B
    google_calendar_id_parent_b: str = "primary"

    # Legacy single-account settings (for backwards compatibility)
    google_client_id: Optional[str] = None
    google_client_secret: Optional[str] = None
    google_redirect_uri: str = "http://localhost:3000/api/auth/callback/google"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/coparenting.db"

    # Agent Configuration
    max_negotiation_turns: int = 15
    default_privacy_level: str = "medium"  # low, medium, high

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Privacy level configurations
PRIVACY_LEVELS = {
    "low": {
        "mask_medical": False,
        "mask_legal": False,
        "mask_financial": True,
        "mask_personal": False,
        "description": "Minimal privacy - only financial details hidden"
    },
    "medium": {
        "mask_medical": True,
        "mask_legal": False,
        "mask_financial": True,
        "mask_personal": True,
        "description": "Moderate privacy - medical, financial, personal details hidden"
    },
    "high": {
        "mask_medical": True,
        "mask_legal": True,
        "mask_financial": True,
        "mask_personal": True,
        "description": "Maximum privacy - all sensitive categories masked"
    }
}

# Big Five personality trait ranges and descriptions
BIG_FIVE_TRAITS = {
    "openness": {
        "low": "prefers routine and familiar scheduling patterns",
        "high": "open to creative and flexible scheduling solutions",
        "description": "Openness to Experience - affects flexibility in scheduling"
    },
    "conscientiousness": {
        "low": "relaxed about exact timing and details",
        "high": "very precise about schedules and punctuality",
        "description": "Conscientiousness - affects attention to scheduling details"
    },
    "extraversion": {
        "low": "prefers brief, direct communication",
        "high": "engages in detailed discussion and explanation",
        "description": "Extraversion - affects communication verbosity"
    },
    "agreeableness": {
        "low": "prioritizes own constraints, competitive approach",
        "high": "seeks compromise, cooperative approach",
        "description": "Agreeableness - affects negotiation style"
    },
    "neuroticism": {
        "low": "calm and relaxed during scheduling conflicts",
        "high": "anxious about potential issues, seeks reassurance",
        "description": "Neuroticism - affects stress response in conflicts"
    }
}
