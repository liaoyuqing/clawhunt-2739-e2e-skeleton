"""Cases that prove the session guards (AC3 and AC4).

These do not assert on behaviour in-process: that would exercise the same code
path twice and prove nothing about the entry point. Each case starts a second,
isolated `pytest` process with a deliberately broken environment and asserts on
what that process printed, on its exit code, and on the artifact it left
behind. What is verified is therefore the real command a CI job runs.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from support.guard import clean_env, run_pytest, witness_entries

GUARD_ARGS = ["api/test_smoke.py::test_health_endpoint_reports_ok", "-p", "no:cacheprovider"]
BASE_VARIABLES = ("E2E_ENV", "E2E_API_BASE", "E2E_WORKBENCH_URL", "E2E_SITE_URL")


def _complete_env(**overrides: str) -> dict:
    """A healthy environment; overrides are applied on top."""
    env = clean_env()
    for name in BASE_VARIABLES:
        env.pop(name, None)
    env.update(
        {
            "E2E_ENV": "test",
            "E2E_API_BASE": "http://stub.invalid:9",
            "E2E_WORKBENCH_URL": "http://stub.invalid:9",
            "E2E_SITE_URL": "http://stub.invalid:9",
        }
    )
    env.update(overrides)
    return env


@pytest.mark.smoke
def test_session_aborts_when_api_base_is_unset(tmp_path: Path) -> None:
    """AC3: without E2E_API_BASE the run stops before the first case starts."""
    env = _complete_env()
    env.pop("E2E_API_BASE")
    env["E2E_ARTIFACTS_DIR"] = str(tmp_path)

    code, output = run_pytest(GUARD_ARGS, env)

    assert code == 2, output
    assert "E2E_API_BASE" in output
    assert "missing required environment variable" in output
    witnesses = sorted(tmp_path.rglob("outbound-connections.jsonl"))
    for path in witnesses:
        assert witness_entries(path) == [], (
            "the session dialled out despite the missing variable: " + str(path)
        )


@pytest.mark.smoke
@pytest.mark.loop3
def test_session_refuses_production_env_and_issues_no_request(tmp_path: Path) -> None:
    """AC4: E2E_ENV=prod stops the session and nothing is sent anywhere."""
    env = _complete_env(E2E_ENV="prod")
    env["E2E_ARTIFACTS_DIR"] = str(tmp_path)

    code, output = run_pytest(GUARD_ARGS, env)

    assert code == 2, output
    assert "E2E_ENV=prod is refused" in output

    witnesses = sorted(tmp_path.rglob("outbound-connections.jsonl"))
    assert witnesses, "the recorder must be installed before the abort decision"
    recorded = witness_entries(witnesses[0])
    assert recorded == [], (
        "a production session recorded an outbound connection: "
        + witnesses[0].read_text(encoding="utf-8")
    )
    assert "http://stub.invalid:9" in output, (
        "the refusal must name the target it refused, so the operator can see it: " + output
    )
