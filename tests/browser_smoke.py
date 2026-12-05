"""Run against a local Streamlit server. Captures each page after rendering."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    ("", "Executive overview", 2),
    ("geography", "Geographic risk", 1),
    ("history", "Outage history", 2),
    ("assess", "Risk assessment", 1),
    ("maintenance", "Maintenance priorities", 0),
    ("performance", "Model performance", 5),
    ("health", "System health", 0),
]


def main():
    with sync_playwright() as engine:
        browser = engine.chromium.launch(executable_path=os.getenv("CHROME_PATH"), headless=True)
        page = browser.new_page(viewport={"width": 1460, "height": 1080}, device_scale_factor=1)
        for route, title, charts in PAGES:
            page.goto("http://127.0.0.1:8517/" + route, wait_until="domcontentloaded")
            page.get_by_role("heading", name=title, exact=True).wait_for(timeout=45000)
            if charts:
                page.locator(".js-plotly-plot").nth(charts - 1).wait_for(timeout=40000)
            page.wait_for_timeout(700)
            assert not page.locator('[data-testid="stException"]').count(), page.locator(
                "body"
            ).inner_text()
            page.screenshot(path=str(ROOT / "screenshots" / ((route or "overview") + ".png")))
            if route == "assess":
                control = page.get_by_role("spinbutton").first
                control.fill("30.0")
                control.press("Enter")
                page.wait_for_timeout(800)
                assert page.get_by_text("Estimated threshold probability").is_visible()
            if route == "history":
                page.get_by_text("season", exact=True).first.click()
                page.wait_for_timeout(600)
            if route == "geography":
                assert page.get_by_text("Download interactive Folium map").is_visible()
            assert not page.locator('[data-testid="stException"]').count()
            print(title, "OK", flush=True)
        browser.close()


if __name__ == "__main__":
    main()
