"""Fixtures local to the api suite."""

from __future__ import annotations

from typing import Any, Dict, Iterator, List

import pytest


@pytest.fixture()
def seeded_api(stub: Any, seeded_rows: List[Dict[str, str]]) -> Iterator[List[Dict[str, str]]]:
    """Load the run-tagged rows into the stub, then restore what was there.

    The stub is session-scoped, so a case must leave it the way it found it -
    the web cases that run later read the same rows.
    """
    previous = list(stub.state["sites"])
    stub.seed_sites(seeded_rows)
    try:
        yield seeded_rows
    finally:
        stub.seed_sites(previous)


@pytest.fixture()
def json_headers() -> Dict[str, str]:
    return {"Content-Type": "application/json", "Accept": "application/json"}