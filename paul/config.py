"""Configuration from environment variables only.

Secrets are never read from code or committed files. In GitHub Actions they
come from GitHub Secrets; locally they come from your shell environment.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    # Optional AI provider (any OpenAI-compatible chat-completions API).
    # Without a key PAUL still works using its built-in rule-based planner.
    ai_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    data_dir: Path = Path("data")
    reports_dir: Path = Path("reports")
    headless: bool = True
    browser_timeout_ms: int = 30_000
    respect_robots: bool = True
    allow_private_urls: bool = False
    max_retries: int = 2

    @classmethod
    def from_env(cls) -> "Config":
        def _bool(name: str, default: bool) -> bool:
            raw = os.environ.get(name)
            if raw is None:
                return default
            return raw.strip().lower() in {"1", "true", "yes", "on"}

        return cls(
            ai_api_key=os.environ.get("AI_API_KEY") or os.environ.get("OPENAI_API_KEY", ""),
            ai_base_url=(os.environ.get("AI_BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
            ai_model=os.environ.get("AI_MODEL") or "gpt-4o-mini",
            data_dir=Path(os.environ.get("PAUL_DATA_DIR", "data")),
            reports_dir=Path(os.environ.get("PAUL_REPORTS_DIR", "reports")),
            headless=_bool("PAUL_HEADLESS", True),
            browser_timeout_ms=int(os.environ.get("PAUL_BROWSER_TIMEOUT_MS", "30000")),
            respect_robots=_bool("PAUL_RESPECT_ROBOTS", True),
            allow_private_urls=_bool("PAUL_ALLOW_PRIVATE_URLS", False),
            max_retries=int(os.environ.get("PAUL_MAX_RETRIES", "2")),
        )
