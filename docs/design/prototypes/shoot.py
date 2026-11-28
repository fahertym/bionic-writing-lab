"""Capture desktop and mobile screenshots of every prototype page.

Serves dist/prototypes locally and writes JPEGs to dist/prototypes/shots/.
Viewport shots show first impression; full-page shots show composition and rhythm.
"""

from __future__ import annotations

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "dist" / "prototypes"
SHOTS = OUT / "shots"
DIRECTIONS = ("electric", "cosmic", "radical")
PAGES = ("home", "essay", "fragment")
SIZES = {"desktop": (1440, 900, 1), "mobile": (390, 844, 2)}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(Quiet, directory=str(OUT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size, (w, h, scale) in SIZES.items():
            ctx = browser.new_context(
                viewport={"width": w, "height": h}, device_scale_factor=scale,
                reduced_motion="reduce",
            )
            page = ctx.new_page()
            for d in DIRECTIONS:
                for name in PAGES:
                    page.goto(f"{base}/{d}/{name}.html")
                    page.evaluate("document.fonts.ready")
                    page.wait_for_timeout(250)
                    overflow = page.evaluate(
                        "document.documentElement.scrollWidth - window.innerWidth"
                    )
                    if overflow > 0:
                        print(f"WARN horizontal overflow {overflow}px: {d}/{name} {size}")
                    stem = SHOTS / f"{d}-{name}-{size}"
                    page.screenshot(path=f"{stem}-fold.jpg", type="jpeg", quality=88)
                    page.screenshot(
                        path=f"{stem}-full.jpg", type="jpeg", quality=82, full_page=True
                    )
            ctx.close()
        browser.close()
    server.shutdown()
    print(f"wrote {len(list(SHOTS.glob('*.jpg')))} screenshots to {SHOTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
