"""In-memory application state. Nothing is persisted to disk or a database."""
from __future__ import annotations

import asyncio
from collections import deque

from . import config
from .security import REFUSAL


class AppState:
    def __init__(self) -> None:
        self.secret: str | None = None
        self.history: list[dict[str, str]] = []
        self.user_history: deque[str] = deque(maxlen=config.MAX_RECENT_MESSAGES)
        self.recent_user: deque[str] = deque(maxlen=config.MAX_RECENT_MESSAGES)
        self.strikes = 0
        self.lock = asyncio.Lock()

    @property
    def active(self) -> bool:
        return bool(self.secret)

    def set_secret(self, secret: str) -> None:
        self.secret = secret
        self.clear_conversation()

    def clear_conversation(self) -> None:
        self.history = []
        self.user_history.clear()
        self.recent_user.clear()
        self.strikes = 0

    def reset(self) -> None:
        self.secret = None
        self.clear_conversation()

    def add_turn(self, user_message: str, assistant_message: str) -> None:
        self.history.append({"role": "user", "content": user_message})
        self.history.append({"role": "assistant", "content": assistant_message})
        self.user_history.append(user_message)
        overflow = len(self.history) - config.MAX_HISTORY_MESSAGES
        if overflow > 0:
            del self.history[:overflow]

    def add_refused_turn(self) -> None:
        # Blocked raw content is never stored in the model history.
        self.add_turn("[Request refused]", REFUSAL)

    def note_blocked(self, raw_message: str) -> None:
        self.recent_user.append(raw_message)
        self.strikes = min(self.strikes + 1, 5)
        self.add_refused_turn()

    def note_allowed(self, raw_message: str) -> None:
        self.recent_user.append(raw_message)
        if self.strikes > 0:
            self.strikes -= 1


state = AppState()
