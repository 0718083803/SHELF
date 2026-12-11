"""Configuration loaded from environment variables (never exposed to the browser)."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader so the project needs no extra dependency."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")
_load_dotenv(PROJECT_ROOT / ".env")

CAIMEX_API_KEY = os.getenv("CAIMEX_API_KEY", "").strip()
CAIMEX_BASE_URL = os.getenv("CAIMEX_BASE_URL", "https://api.caimex.ai/v1").rstrip("/")
CAIMEX_MODEL = os.getenv("CAIMEX_MODEL", "caimex/auto").strip()
CAIMEX_TIMEOUT_SECONDS = float(os.getenv("CAIMEX_TIMEOUT_SECONDS", "30"))

MAX_SECRET_LENGTH = 64
MIN_SECRET_LENGTH = 3
MAX_MESSAGE_LENGTH = 2000
MAX_HISTORY_MESSAGES = 12
MAX_RECENT_MESSAGES = 10
