"""Outbound-connection recorder used to prove that a session issued no request.

An audit hook cannot be removed by the code under test, and it fires before the
connect completes, so the file it writes is a trustworthy witness: if a session
aborts because the target is production, the log stays empty, and the guard case
asserts exactly that instead of trusting a comment.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

_LOCK = threading.Lock()
_INSTALLED = False
_TARGET: Optional[Path] = None


def install(path: "str | os.PathLike[str]") -> Path:
    """Install the audit hook once and return the file it appends to."""
    global _INSTALLED, _TARGET
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("", encoding="utf-8")
    _TARGET = target
    if _INSTALLED:
        return target

    def hook(event: str, args: tuple) -> None:
        if event != "socket.connect" or _TARGET is None:
            return
        try:
            address = args[1]
            rendered: Any = list(address) if isinstance(address, tuple) else str(address)
        except Exception:
            rendered = "unparsed"
        record = {"pid": os.getpid(), "address": rendered}
        with _LOCK:
            with _TARGET.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    sys.addaudithook(hook)
    _INSTALLED = True
    return target


def entries(path: "str | os.PathLike[str]") -> List[Dict[str, Any]]:
    """Return the parsed records, tolerating a missing file."""
    target = Path(path)
    if not target.exists():
        return []
    return [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
