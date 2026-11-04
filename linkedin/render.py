# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.52.0"]
# ///
"""Render linkedin/carousel.html to one PNG per slide (1080x1350) and a combined PDF.

Usage: uv run --script linkedin/render.py      (needs: playwright install chromium)
"""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent


def main() -> None:
    out = HERE / "slides"
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1350})
        page.goto((HERE / "carousel.html").as_uri(), wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        slides = page.locator("section.slide")
        n = slides.count()
        for i in range(n):
            slides.nth(i).screenshot(path=str(out / f"slide-{i + 1:02d}.png"))
        page.pdf(
            path=str(HERE / "carousel.pdf"),
            width="1080px",
            height="1350px",
            print_background=True,
            prefer_css_page_size=True,
        )
        browser.close()
    print(f"rendered {n} slides")


if __name__ == "__main__":
    main()
