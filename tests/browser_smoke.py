"""Run against a local Streamlit server. Captures each page after rendering."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = os.getenv("HUDSON_TEST_URL", "http://127.0.0.1:8518").rstrip("/") + "/"
PAGES = [
    ("", "HudsonGrid Analytics", 1),
    ("geography", "Geographic risk", 1),
    ("history", "Outage history", 2),
    ("assess", "Storm Simulation Lab", 1),
    ("maintenance", "Maintenance priorities", 0),
    ("performance", "Model performance", 5),
    ("health", "System health", 0),
    ("about", "About HudsonGrid", 0),
]


def main():
    with sync_playwright() as engine:
        browser = engine.chromium.launch(executable_path=os.getenv("CHROME_PATH"), headless=True)
        page = browser.new_page(viewport={"width": 1460, "height": 1080}, device_scale_factor=1)
        for route, title, charts in PAGES:
            page.goto(BASE + route, wait_until="domcontentloaded")
            page.get_by_role("heading", name=title, exact=True).wait_for(timeout=45000)
            if charts:
                page.locator(".js-plotly-plot").nth(charts - 1).wait_for(timeout=40000)
            page.wait_for_timeout(700)
            assert not page.locator('[data-testid="stException"]').count(), page.locator(
                "body"
            ).inner_text()
            page.screenshot(path=str(ROOT / "screenshots" / ((route or "overview") + ".png")))
            if route == "":
                page.get_by_role("combobox").first.click()
                page.get_by_role("option", name="Dutchess").click()
                expect(page.locator('[data-testid="stMetricValue"]').first).to_have_text("1")
                page.get_by_role("tab", name="Weather", exact=True).click()
                expect(page.get_by_text("Prior-day weather severity", exact=True)).to_be_visible()
            if route == "assess":
                page.get_by_role("combobox").nth(2).click()
                page.get_by_role("option", name="Winter storm").click()
                expect(page.get_by_role("spinbutton", name="Snowfall (cm)")).to_have_value("18.00")
                metric = page.locator('[data-testid="stMetricValue"]').first
                initial = metric.inner_text()
                control = page.get_by_role("spinbutton", name="Total precipitation (mm)")
                control.fill("64.0")
                control.press("Enter")
                expect(metric).not_to_have_text(initial)
                assert page.get_by_text("Estimated threshold probability").is_visible()
            if route == "history":
                expect(page.get_by_role("heading", name="NOAA storm event comparison")).to_be_attached()
                page.get_by_text("season", exact=True).first.click()
                page.wait_for_timeout(600)
            if route == "geography":
                page.get_by_role("combobox").first.click()
                page.get_by_role("option", name="Dutchess").click()
                with page.expect_download() as result:
                    page.get_by_text("Download interactive Folium map").click()
                assert "hudson-" in result.value.suggested_filename
            assert not page.locator('[data-testid="stException"]').count()
            print(title, "OK", flush=True)
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(BASE)
        page.get_by_role("heading", name="HudsonGrid Analytics").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        page.set_viewport_size({"width": 1370, "height": 820})
        page.goto((ROOT / "powerbi/preview.html").as_uri())
        page.get_by_role("heading", name="Recorded outage exposure").wait_for()
        page.screenshot(path=str(ROOT / "powerbi/preview.png"), full_page=True)
        browser.close()


if __name__ == "__main__":
    main()
