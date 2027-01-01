"""Rebuild the local retina-resolution backdrop with python -m gridline.artwork."""

from pathlib import Path

from playwright.sync_api import sync_playwright

from .city import district

if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 3200, "height": 2160})
        page.set_content('<body style="margin:0">' + district() + "</body>")
        page.screenshot(path=Path(__file__).resolve().parents[1] / "assets" / "district.png")
        browser.close()
