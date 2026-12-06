"""Cases that prove the session guards, rather than the system under test.

AC3 and AC4 are properties of the harness: a session without E2E_API_BASE,
or one pointed at production, must fail before it can touch anything. The
cases below do not assert on behaviour in-process - that would only re-read
the same code path twice. They start a second, isolated `pytest` process with
a deliberately broken environment and assert on what that process printed and
on the artifact it left behind. What is verified is therefore the real entry
point a CI job would run.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import pytest

ROOT = Path(__file__).resolve().parents[1]


def clean_env() -> Dict[str, str]:
    """The parent environment minus every E2E_* variable the suites read."""
    return {k: v for k, v in os.environ.items() if not k.startswith("E2E_")}


def run_pytest(
    args: List[str],
    env: Dict[str, str],
    cwd: Path = ROOT,
    timeout: float = 180.0,
) -> Tuple[int, str]:
    """Run `python -m pytest` in a child process and return (code, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return completed.returncode, (completed.stdout or "") + (completed.stderr or "")


def witness_entries(path: Path) -> List[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
