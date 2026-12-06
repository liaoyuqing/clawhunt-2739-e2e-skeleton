"""Web smoke cases.

One case per entry point the release pipeline cares about: the staff
workbench, the admin console and the public site. Each drives a real Chromium
against a real origin and asserts on what a user can see, not on markup
details that a refactor is free to change.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

pytestmark = [pytest.mark.smoke, pytest.mark.loop1]


def test_workbench_renders_header_and_rows(web_page: Page) -> None:
    """The workbench loads, shows its header and renders the seeded rows."""
    web_page.goto("/workbench", wait_until="domcontentloaded")
    expect(web_page.get_by_test_id("app-header")).to_be_visible()
    expect(web_page.get_by_test_id("app-header")).to_contain_text("Workbench")
    rows = web_page.get_by_test_id("site-row")
    expect(rows.first).to_be_visible()
    assert rows.count() == 2


def test_admin_console_renders_audit_panel(web_page: Page) -> None:
    """The admin console loads and renders its audit panel."""
    web_page.goto("/admin", wait_until="domcontentloaded")
    expect(web_page.get_by_test_id("admin-header")).to_contain_text("Admin Console")
    expect(web_page.get_by_test_id("audit-panel")).to_be_visible()


def test_public_site_shows_call_to_action(web_page: Page) -> None:
    """The public site loads and its call to action leads into the workbench."""
    web_page.goto("/site", wait_until="domcontentloaded")
    expect(web_page.get_by_test_id("site-header")).to_contain_text("Fixture Site")
    cta = web_page.get_by_test_id("cta")
    expect(cta).to_have_attribute("href", "/workbench")
