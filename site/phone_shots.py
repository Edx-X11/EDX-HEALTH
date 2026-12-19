#!/usr/bin/env python3
"""Takes the phone app's pictures for the website: python3 site/phone_shots.py http://127.0.0.1:8429/ OUT_DIR"""

import os
import shutil
import sys

from playwright.sync_api import sync_playwright

CHROME = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")


def main() -> int:
    url, out = sys.argv[1], sys.argv[2]
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"]) if CHROME else p.chromium.launch()
        for scheme in ("dark", "light"):
            page = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme=scheme).new_page()
            page.goto(url)
            for _ in range(100):
                if page.text_content("#badge") == "Synced":
                    break
                page.wait_for_timeout(100)
            page.screenshot(path=f"{out}/phone-today-{scheme}.png")
            if scheme == "dark":
                page.locator("#h-cycle").scroll_into_view_if_needed()
                page.evaluate("window.scrollBy(0, -70)")
                page.wait_for_timeout(200)
                page.screenshot(path=f"{out}/phone-cycle-dark.png")
                page.locator("#h-meds").scroll_into_view_if_needed()
                page.evaluate("window.scrollBy(0, -70)")
                page.wait_for_timeout(200)
                page.screenshot(path=f"{out}/phone-meds-dark.png")
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
