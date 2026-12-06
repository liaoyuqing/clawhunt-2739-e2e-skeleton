"""A deliberately failing case, used to inspect the failure evidence.

This module is not under `testpaths`, so a normal session never runs it. It
exists so the failure path can be demonstrated on demand: run it, then look at
the run directory - there must be a Playwright trace, a full-page screenshot
and a JUnit XML, and the JUnit entry must name the assertion that failed.

Run (from the repository root; the JUnit report lands in e2e/reports/):

    python -m pytest e2e/demo/test_failure_demo.py -m demo
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

pytestmark = [pytest.mark.demo]


def test_workbench_shows_a_row_count_it_cannot_satisfy(web_page: Page) -> None:
    """Fails on purpose: the seeded page has two rows, not ninety-nine."""
    web_page.goto("/workbench", wait_until="domcontentloaded")
    expect(web_page.get_by_test_id("app-header")).to_contain_text("Workbench")
    rows = web_page.get_by_test_id("site-row")
    assert rows.count() == 99, "deliberate failure: expected 99 rows, the fixture has 2"
