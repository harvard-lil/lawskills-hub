"""Run with pytest and Playwright (Chromium) after skills-hub-builder build."""

from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")
SITE = Path(__file__).resolve().parents[1] / "_site"


@pytest.mark.parametrize("fail_first", [False, True])
def test_late_trace_cannot_replace_current_selection(fail_first):
    if not (SITE / "traces/index.html").exists():
        pytest.skip("Build the site first")

    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.route("**/*", lambda route: route.abort())
        page.route("http://hub.test/**", lambda route: route.fulfill(
            path=SITE / route.request.url.removeprefix("http://hub.test/")
        ))
        page.goto("http://hub.test/traces/index.html")
        bars = page.locator(".tl-bar")
        bars.first.wait_for()
        # Hold the first response until the next selection has rendered.
        page.evaluate("""() => {
            const request = window.fetch;
            window.fetch = (...args) => {
                window.fetch = request;
                return new Promise((resolve, reject) => {
                    window.finish = fail => fail ? reject(new Error("late")) : resolve(request(...args));
                });
            };
            const load = window.loadDetail;
            window.loadDetail = path => window.pending = load(path);
        }""")
        bars.first.click()
        page.evaluate("window.first = window.pending; void 0")
        page.keyboard.press("Escape")
        bars.last.click()
        page.evaluate("window.pending")
        panel = page.locator("#traces-detail")
        assert panel.locator("h3").count() == 1
        selected = panel.inner_text()
        page.evaluate("fail => { window.finish(fail); return window.first; }", fail_first)
        assert panel.inner_text() == selected
        browser.close()
