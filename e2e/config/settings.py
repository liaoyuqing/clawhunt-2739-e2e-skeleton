"""Environment-backed settings for the e2e project.

Everything is read from the process environment - no file is parsed and no
credential is hard-coded. Two guarantees are enforced here, before any socket
is opened:

* a missing required variable aborts the session with its name in the message;
* E2E_ENV=prod aborts the session instead of touching a production system.

Every test artefact produced by the suites is named after one run id, and every
row of data the suites create carries the same id as a prefix, so a run can be
traced (and cleaned up) from a single string.
"""

from __future__ import annotations

import os
import secrets
import socket
from dataclasses import dataclass, field
from datetime import datetime
from typing import List

REQUIRED_VARIABLES = ("E2E_ENV", "E2E_API_BASE", "E2E_WORKBENCH_URL", "E2E_SITE_URL")
ALLOWED_ENVIRONMENTS = ("test", "staging")
FORBIDDEN_ENVIRONMENTS = ("prod", "production")
ALLOWED_TARGETS = ("stub", "live")
RUN_ID_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"


class ConfigError(RuntimeError):
    """Raised when the environment cannot be used for a test session."""


def _read(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def loopback_host() -> str:
    """Resolve the interface used by the local stub without hard-coding it."""
    return socket.gethostbyname(socket.gethostname())


def make_run_id(now: datetime | None = None, suffix: str | None = None) -> str:
    """Return <yyyymmddThhmmss>-<4 random chars>, unique per invocation."""
    moment = now or datetime.now()
    tail = suffix or "".join(secrets.choice(RUN_ID_ALPHABET) for _ in range(4))
    return moment.strftime("%Y%m%dT%H%M%S") + "-" + tail


def dataset_name(run_id: str, label: str) -> str:
    """Every row a suite creates carries this prefix, so cleanup is a LIKE."""
    return "E2E-" + run_id + "-" + label


@dataclass(frozen=True)
class Settings:
    env: str
    target: str
    api_base: str
    workbench_url: str
    site_url: str
    admin_url: str
    artifacts_dir: str
    http_timeout: float
    stub_host: str
    stub_port: int
    devtools_cli: str = ""
    mini_project_path: str = ""
    missing_optional: List[str] = field(default_factory=list)


def load_settings(require_mini: bool = False) -> Settings:
    """Validate and materialise the settings for one session.

    Raises ConfigError naming every offending variable, so the failure is
    actionable from the console alone.
    """
    missing = [name for name in REQUIRED_VARIABLES if not _read(name)]
    if require_mini:
        missing += [n for n in ("E2E_MINI_PROJECT_PATH", "E2E_DEVTOOLS_CLI") if not _read(n)]
    if missing:
        raise ConfigError(
            "missing required environment variable(s): "
            + ", ".join(missing)
            + " - export them in the shell or copy .env.example to .env and load it"
        )

    api_base = _read("E2E_API_BASE").rstrip("/")

    env = _read("E2E_ENV").lower()
    if env in FORBIDDEN_ENVIRONMENTS:
        raise ConfigError(
            "E2E_ENV=" + env + " is refused: the e2e suites only run against test or staging "
            "and must never issue a request to production; the refused target was "
            + api_base
            + " and it was not contacted"
        )
    if env not in ALLOWED_ENVIRONMENTS:
        raise ConfigError(
            "E2E_ENV=" + env + " is not supported, expected one of: "
            + ", ".join(ALLOWED_ENVIRONMENTS)
        )

    target = (_read("E2E_TARGET") or "stub").lower()
    if target not in ALLOWED_TARGETS:
        raise ConfigError(
            "E2E_TARGET=" + target + " is not supported, expected one of: "
            + ", ".join(ALLOWED_TARGETS)
        )

    workbench = _read("E2E_WORKBENCH_URL").rstrip("/")
    site = _read("E2E_SITE_URL").rstrip("/")
    admin = _read("E2E_ADMIN_URL").rstrip("/") or workbench + "/admin"
    artifacts = _read("E2E_ARTIFACTS_DIR") or "reports"

    optional_missing = [n for n in ("E2E_MINI_PROJECT_PATH", "E2E_DEVTOOLS_CLI") if not _read(n)]

    return Settings(
        env=env,
        target=target,
        api_base=api_base,
        workbench_url=workbench,
        site_url=site,
        admin_url=admin,
        artifacts_dir=artifacts,
        http_timeout=float(_read("E2E_HTTP_TIMEOUT") or 15),
        stub_host=_read("E2E_STUB_HOST") or loopback_host(),
        stub_port=int(_read("E2E_STUB_PORT") or 0),
        devtools_cli=_read("E2E_DEVTOOLS_CLI"),
        mini_project_path=_read("E2E_MINI_PROJECT_PATH"),
        missing_optional=optional_missing,
    )