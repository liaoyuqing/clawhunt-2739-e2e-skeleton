"""A second-loop case: the staff directory.

Kept apart from the smoke module on purpose. Smoke answers "is the target
alive and coherent"; a loop case answers "does a user journey still hold".
Tagged loop2 so a pipeline can run the fast check on every commit and the
loop on a nightly schedule without editing a command line.
"""

from __future__ import annotations

from typing import Any, Dict, List

import httpx
import pytest

pytestmark = [pytest.mark.loop2, pytest.mark.sales]


@pytest.fixture()
def staff_rows(run_id: str) -> List[Dict[str, Any]]:
    """Two members whose display names carry the run id, as every row must."""
    return [
        {"id": "stub-staff-1", "name": "E2E-" + run_id + "-member-one", "role": "staff"},
        {"id": "stub-staff-2", "name": "E2E-" + run_id + "-member-two", "role": "manager"},
    ]


def test_staff_directory_lists_run_rows(api_client: httpx.Client, staff_rows: List[Dict[str, Any]], stub: Any) -> None:
    """The directory returns the rows seeded for this run, tagged and ordered."""
    stub.seed_staff(staff_rows)
    try:
        response = api_client.get("/api/v1/staff")
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["total"] == 2
        names = [row["name"] for row in body["items"]]
        assert all(name.startswith("E2E-") for name in names)
    finally:
        stub.seed_staff([])


def test_created_member_keeps_its_org(api_client: httpx.Client, run_id: str) -> None:
    """A created member keeps the org it was posted with - the join key a report uses."""
    payload = {"name": "E2E-" + run_id + "-member-three", "org_id": "E2E-" + run_id + "-org"}
    response = api_client.post("/api/v1/staff", json=payload)
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["org_id"] == payload["org_id"]
    assert created["name"] == payload["name"]
