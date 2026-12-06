"""Bounded request log used as failure evidence.

Both suites feed the same object: the api suite records every httpx exchange,
the web suite records every request the browser context makes. Only the most
recent entries are kept - a failing run is diagnosed from the tail of the
conversation with the system under test, not from its whole history.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Deque, Iterable, List

DEFAULT_LIMIT = 20


class RequestLog:
    """FIFO of at most `limit` rendered request lines."""

    def __init__(self, limit: int = DEFAULT_LIMIT) -> None:
        self._limit = limit
        self._entries: Deque[str] = deque(maxlen=limit)

    @property
    def limit(self) -> int:
        return self._limit

    def record(
        self,
        source: str,
        method: str,
        url: str,
        status: str | int | None = None,
        detail: str = "",
    ) -> None:
        line = "[%s] %-6s %s" % (source, method.upper(), url)
        if status is not None:
            line += " -> " + str(status)
        if detail:
            line += " (" + detail + ")"
        self._entries.append(line)

    def entries(self) -> List[str]:
        return list(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def render(self) -> str:
        if not self._entries:
            return "(no requests recorded)"
        return "\n".join(self._entries)

    def write(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.render() + "\n", encoding="utf-8")
        return path


def merge(logs: Iterable[RequestLog]) -> RequestLog:
    """Flatten several logs into one, keeping the last `limit` lines overall."""
    combined = RequestLog(limit=max((log.limit for log in logs), default=DEFAULT_LIMIT))
    for log in logs:
        for line in log.entries():
            combined._entries.append(line)  # noqa: SLF001 - same module
    return combined
