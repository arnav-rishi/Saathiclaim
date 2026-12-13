"""Central configuration, loaded from environment (.env in development)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:  # pragma: no cover - dotenv optional
    pass

ROOT = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool = False) -> bool:
    v = os.getenv(name)
    if v is None or v == "":
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str) -> list[str]:
    v = os.getenv(name, "")
    return [x.strip().rstrip("/") for x in v.split(",") if x.strip()]


@dataclass(frozen=True)
class Settings:
    gnani_api_key: str = field(default_factory=lambda: os.getenv("GNANI_API_KEY", "").strip())
    gnani_base_url: str = field(default_factory=lambda: os.getenv("GNANI_BASE_URL", "https://api.vachana.ai").rstrip("/"))
    stt_model: str = field(default_factory=lambda: os.getenv("STT_MODEL", "prisma-v3.0"))
    stt_format: str = field(default_factory=lambda: os.getenv("STT_FORMAT", "codemix"))
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "evon-v3.5"))
    tts_model: str = field(default_factory=lambda: os.getenv("TTS_MODEL", "timbre-v3.0"))
    tts_voice: str = field(default_factory=lambda: os.getenv("TTS_VOICE", "Shivani"))
    tts_sample_rate: int = field(default_factory=lambda: int(os.getenv("TTS_SAMPLE_RATE", "24000")))

    prune_base_url: str = field(default_factory=lambda: os.getenv("PRUNE_BASE_URL", "https://api.withprune.com").rstrip("/"))
    prune_api_key: str = field(default_factory=lambda: os.getenv("PRUNE_API_KEY", "").strip())
    # Prune fronts the offline Claude calls (synthetic data); model name as Prune expects it for Anthropic
    prune_model: str = field(default_factory=lambda: os.getenv("PRUNE_MODEL", "claude-haiku-5-5"))

    anthropic_model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5"))

    injury_model_url: str = field(default_factory=lambda: os.getenv("INJURY_MODEL_URL", "").strip())
    injury_model_api_key: str = field(default_factory=lambda: os.getenv("INJURY_MODEL_API_KEY", "").strip())
    injury_model_live: bool = field(default_factory=lambda: _bool("INJURY_MODEL_LIVE", False))

    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", "change-me"))
    allowed_origins: list[str] = field(default_factory=lambda: _list("ALLOWED_ORIGINS"))
    admin_token: str = field(default_factory=lambda: os.getenv("ADMIN_TOKEN", "").strip())
    db_path: str = field(default_factory=lambda: os.getenv("DB_PATH", str(ROOT / "data" / "claims.db")))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

    # Limits
    max_turn_audio_s: float = 30.0
    max_text_chars: int = 500
    max_session_s: int = 15 * 60
    llm_timeout_s: float = 4.0

    @property
    def live_ai(self) -> bool:
        return bool(self.gnani_api_key)


settings = Settings()
