"""Thin OpenAI-compatible client for CAIMEX. The secret is never passed here."""
from __future__ import annotations

import httpx

from . import config


class CaimexError(Exception):
    """Safe, user-facing CAIMEX failure (no internal diagnostics)."""


async def chat_completion(messages: list[dict[str, str]]) -> str:
    if not config.CAIMEX_API_KEY:
        raise CaimexError("CAIMEX is not configured.")

    payload = {
        "model": config.CAIMEX_MODEL or "caimex/auto",
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 350,
    }
    headers = {
        "Authorization": f"Bearer {config.CAIMEX_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=config.CAIMEX_TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"{config.CAIMEX_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            )
    except httpx.TimeoutException as exc:
        raise CaimexError("CAIMEX timed out.") from exc
    except httpx.RequestError as exc:
        raise CaimexError("CAIMEX is unreachable.") from exc

    if response.status_code in (401, 403):
        raise CaimexError("CAIMEX rejected the credentials.")
    if response.status_code == 429:
        raise CaimexError("CAIMEX rate limit reached.")
    if response.status_code >= 400:
        raise CaimexError(f"CAIMEX returned HTTP {response.status_code}.")

    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise CaimexError("CAIMEX returned an invalid response.") from exc

    if not isinstance(content, str) or not content.strip():
        raise CaimexError("CAIMEX returned an empty response.")
    return content.strip()
