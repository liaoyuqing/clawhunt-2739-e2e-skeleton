"""API smoke cases.

The suite talks to E2E_API_BASE over a real socket with a real HTTP client.
It asserts on the contract a caller depends on: the endpoint answers, the
envelope has the documented shape, and a row created by this run comes back
with the run-tagged values it was given.
"""

from __future__ import annotations

from typing import Any, Dict, List

import httpx
import pytest

pytestmark = [pytest.mark.smoke, pytest.mark.loop1]


def test_health_endpoint_reports_ok(api_client: httpx.Client) -> None:
    """The stub answers the health probe the deployment pipeline uses."""
    response = api_client.get("/healthz")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ok"


def test_site_list_requires_and_accepts_bearer_token(api_client: httpx.Client) -> None:
    """Without the bearer token the endpoint refuses; with it, it lists rows."""
    unauthenticated = httpx.get(str(api_client.base_url) + "/api/v1/sites", timeout=10.0)
    assert unauthenticated.status_code == 401

    response = api_client.get("/api/v1/sites")
    assert response.status_code == 200, response.text
    body: Dict[str, Any] = response.json()
    assert isinstance(body["items"], list)
    assert body["total"] == len(body["items"])


def test_created_site_round_trips_run_tagged_payload(
    api_client: httpx.Client,
    seeded_api: List[Dict[str, str]],
    json_headers: Dict[str, str],
) -> None:
    """A row created by this run keeps the run-tagged values it was given."""
    payload = seeded_api[0]
    created = api_client.post("/api/v1/sites", json=payload, headers=json_headers)
    assert created.status_code == 201, created.text
    row = created.json()
    assert row["name"] == payload["name"]
    assert row["name"].startswith("E2E-")
    assert row["org_id"] == payload["org_id"]
    assert row["created_at"]


@pytest.mark.smoke
def test_echo_reflects_request_line(api_client: httpx.Client, run_id: str) -> None:
    """The endpoint sees exactly the query the suite sent, run id included."""
    response = api_client.get("/api/v1/echo", params={"run_id": run_id})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["path"] == "/api/v1/echo"
    assert body["query"]["run_id"] == run_id
