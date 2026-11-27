"""Optional browser review of the committed catalogue and its local preview.

Run from the repository root after make build build-drafts.
Install Playwright and Chromium separately. Use --axe with a local axe-core JS file.
"""

from __future__ import annotations

import argparse
import functools
import json
import threading
from contextlib import ExitStack
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


PUBLIC_ROUTES = {
    "home": "/",
    "writing": "/writing/",
    "essay": "/essays/you-are-not-tired-because-you-are-weak/",
    "short-essay": "/essays/bionic-writing-lab-start-here/",
    "search": "/search/",
    "about": "/about/",
    "contribute": "/contribute/",
    "author": "/authors/matt-faherty/",
}
PREVIEW_ROUTES = {
    "fragment": "/fragments/coercion-with-gift-wrapping/",
    "book": "/books/example-book/",
    "section": "/books/example-book/01-opening/",
    "concept": "/concepts/coercion/",
    "collection": "/collections/example-collection/",
    "path": "/paths/capitalism-and-coercion/",
    "annotated": "/essays/example-essay/",
    "poem": "/poems/example-poem/",
}
WIDTHS = (375, 430, 768, 1024, 1440, 1920)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(directory: Path, stack: ExitStack) -> str:
    handler = functools.partial(QuietHandler, directory=str(directory.resolve()))
    server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), handler))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stack.callback(server.shutdown)
    return f"http://127.0.0.1:{server.server_port}"


def accessibility(page, script: Path) -> list[dict]:
    page.add_script_tag(path=script)
    return page.evaluate("""async () => {
      const report = await axe.run({runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
      }});
      return report.violations.map(({id, nodes}) => ({
        id, nodes: nodes.map(node => ({target: node.target, summary: node.failureSummary}))
      }));
    }""")


def check_reader_flows(browser, public: str, preview: str, axe: Path | None) -> list[dict]:
    page = browser.new_page(viewport={"width": 375, "height": 850})
    page.goto(public)
    page.keyboard.press("Tab")
    assert page.locator(":focus").get_attribute("href") == "#main"
    page.keyboard.press("Enter")
    assert page.locator(":focus").get_attribute("id") == "main"

    page.goto(public + "/search/")
    search = page.get_by_role("searchbox")
    search.fill("faherty exhaustion")
    expect(page.get_by_role("status")).to_have_text('1 result for "faherty exhaustion"')
    page.get_by_role("button", name="Clear search").click()
    assert search.input_value() == ""
    page.locator(".search-filters summary").click()
    subject = page.get_by_role("checkbox", name="capitalism 1")
    subject.check()
    expect(page.get_by_role("status")).to_have_text("1 result available")
    checks = accessibility(page, axe) if axe else []
    page.locator("#search-results h2 a").click()
    assert page.url.endswith(PUBLIC_ROUTES["essay"])
    page.locator(".essay-contents summary").click()
    page.locator(".essay-contents").get_by_role("link", name="The Bruise", exact=True).click()
    assert page.url.endswith("#the-bruise")
    page.get_by_role("link", name="Matt Faherty", exact=True).click()
    assert page.url.endswith(PUBLIC_ROUTES["author"])
    page.close()

    page = browser.new_page(java_script_enabled=False)
    page.goto(preview + PREVIEW_ROUTES["annotated"])
    assert page.locator(".body-copy .mn").count()
    page.goto(public + PUBLIC_ROUTES["essay"])
    assert page.locator("#the-bruise").is_visible()
    page.goto(public + "/search/")
    assert page.get_by_role("link", name="Browse the writing catalogue").is_visible()
    page.close()
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, default=Path("dist/site"))
    parser.add_argument("--preview", type=Path, default=Path("dist/preview"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--proofs", type=Path)
    parser.add_argument("--axe", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    records = []
    failures = []
    with ExitStack() as stack:
        public = serve(args.public, stack)
        preview = serve(args.preview, stack)
        routes = {name: public + path for name, path in PUBLIC_ROUTES.items()}
        routes.update({name: preview + path for name, path in PREVIEW_ROUTES.items()})
        if args.proofs:
            base = serve(args.proofs, stack)
            routes.update({f"proof-{path.stem}": f"{base}/{path.name}" for path in sorted(args.proofs.glob("*.html"))})

        playwright = stack.enter_context(sync_playwright())
        browser = playwright.chromium.launch()
        stack.callback(browser.close)
        page = browser.new_page()
        page.on("pageerror", lambda error: failures.append(str(error)))
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith("http://127.0.0.1:") else route.abort())

        for name, url in routes.items():
            proof = name.startswith("proof-")
            for width in (430, 1440) if proof else WIDTHS:
                page.set_viewport_size({"width": width, "height": 850 if width <= 768 else 920})
                response = page.goto(url)
                if name == "search":
                    page.get_by_role("searchbox").wait_for()
                page.evaluate("document.fonts.ready")
                metrics = page.evaluate("""() => ({
                    overflow: document.documentElement.scrollWidth - innerWidth,
                    headings: document.querySelectorAll("h1").length,
                    brokenImages: [...document.images].filter(img => img.complete && !img.naturalWidth).length
                })""")
                result = {"page": name, "width": width, "status": response.status, **metrics}
                if not proof and (response.status != 200 or metrics != {"overflow": 0, "headings": 1, "brokenImages": 0}):
                    failures.append(str(result))
                if args.axe and not proof and width in (375, 1440):
                    result["violations"] = accessibility(page, args.axe)
                    if result["violations"]:
                        failures.append(f"{name} at {width}px: {[violation['id'] for violation in result['violations']]}")
                records.append(result)
                page.screenshot(
                    path=args.output / f"{name}-{width}.png",
                    full_page=width in (375, 1440) and name in {"home", "writing", "fragment", "search", "annotated"},
                )
            print(name, response.status, flush=True)
        try:
            issues = check_reader_flows(browser, public, preview, args.axe)
            records.append({"page": "search-open-filters", "width": 375, "violations": issues})
            if issues:
                failures.append(f"open search filters: {[issue['id'] for issue in issues]}")
        except Exception as error:
            failures.append(f"reader interaction: {error}")

    (args.output / "audit.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    for error in failures:
        print(error)
    print(f"{len(routes)} routes checked. Evidence in {args.output}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
