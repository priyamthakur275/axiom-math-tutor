"""Configuration from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    """Tiny .env loader so we don't need python-dotenv. Existing env vars win."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@dataclass(frozen=True)
class Settings:
    provider: str  # "gemini" | "anthropic" | "none"
    gemini_key: str
    gemini_model: str
    anthropic_key: str
    anthropic_model: str
    max_upload_mb: float
    request_timeout: float

    @property
    def vision_ready(self) -> bool:
        return self.provider != "none"

    @property
    def model(self) -> str:
        return {"gemini": self.gemini_model, "anthropic": self.anthropic_model}.get(self.provider, "")


def get_settings() -> Settings:
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    wanted = os.getenv("VISION_PROVIDER", "auto").strip().lower()
    if wanted == "gemini":
        provider = "gemini" if gemini_key else "none"
    elif wanted == "anthropic":
        provider = "anthropic" if anthropic_key else "none"
    else:
        provider = "gemini" if gemini_key else ("anthropic" if anthropic_key else "none")
    return Settings(
        provider=provider,
        gemini_key=gemini_key,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        anthropic_key=anthropic_key,
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5").strip(),
        max_upload_mb=float(os.getenv("MAX_UPLOAD_MB", "8")),
        request_timeout=float(os.getenv("VISION_TIMEOUT_SECONDS", "60")),
    )
