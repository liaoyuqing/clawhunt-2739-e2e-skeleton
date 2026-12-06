"""A staff workbench journey, one level above smoke.

Smoke proves the page renders. This proves a user can act on it: type into the
list filter and see the table narrow to the matching row. The filter is
rendered by the stub from the same rows the api suite uses, so the two suites
agree on what a "row" is.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

pytestmark = [pytest.mark.loop1, pytest.mark.loop2]


def test_filtering_the_site_table_narrows_it(web_page: Page) -> None:
    """Typing a code into the filter leaves only the matching row visible."""
    web_page.goto("/workbench", wait_until="domcontentloaded")
    rows = web_page.get_by_test_id("site-row")
    expect(rows.first).to_be_visible()
    assert rows.count() == 2

    web_page.get_by_test_id("search-input").fill("FX-1")
    web_page.get_by_test_id("search-input").press("Enter")

    visible = web_page.locator('[data-testid="site-row"]:visible')
    expect(visible).to_have_count(1)
    expect(visible.first).to_contain_text("FX-1")
