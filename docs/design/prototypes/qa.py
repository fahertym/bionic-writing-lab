"""Browser QA for the visual prototypes: responsive overflow (with culprits),
axe-core audits, scripted keyboard walks, and screenshots.

    <venv>/bin/python docs/design/prototypes/qa.py --axe /path/to/axe.min.js

Writes dist/prototypes/qa/report.json and screenshots to dist/prototypes/shots/.
Overflow is reported by element, so a fix can target the cause instead of
clipping the page.
"""

from __future__ import annotations

import argparse
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "dist" / "prototypes"
WIDTHS = (375, 430, 768, 1024, 1440, 1920)
ORIGINAL = {d: ("home", "essay", "fragment") for d in ("electric", "cosmic", "radical")}
BIONIC = ("home", "home-sparse", "writing", "writing-sparse", "essay-dark", "essay-light",
          "fragment-quiet", "fragment-analytic", "poem", "ideas", "ideas-sparse", "book", "marks")

OVERFLOW_JS = """() => {
  const W = document.documentElement.clientWidth;
  const path = (el) => {
    const parts = [];
    for (let e = el; e && e !== document.body && parts.length < 4; e = e.parentElement) {
      parts.unshift(e.tagName.toLowerCase() + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\\s+/).join('.') : ''));
    }
    return parts.join(' > ');
  };
  const clipped = (el) => {
    for (let a = el.parentElement; a && a !== document.documentElement; a = a.parentElement) {
      if (/(hidden|clip|auto|scroll)/.test(getComputedStyle(a).overflowX)) return true;
    }
    return false;
  };
  const hits = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    // Only the right edge creates horizontal scroll; off-screen-left items (skip links) do not.
    if (r.right > W + 1 && !clipped(el)) {
      if (!hits.some((h) => h.el.contains(el))) hits.push({ el, right: Math.round(r.right), left: Math.round(r.left) });
    }
  }
  // Pseudo-elements have no DOM node; measure absolutely positioned ones from their host.
  const pseudo = [];
  for (const el of document.querySelectorAll('body *')) {
    for (const which of ['::before', '::after']) {
      const s = getComputedStyle(el, which);
      if (s.content === 'none' || s.position !== 'absolute') continue;
      const host = el.getBoundingClientRect();
      const w = parseFloat(s.width), left = parseFloat(s.left);
      const tx = new DOMMatrix(s.transform === 'none' ? undefined : s.transform).m41;
      const right = host.left + left + tx + w;
      if (right > W + 1 && !clipped(el.firstElementChild || el) && !/(hidden|clip)/.test(getComputedStyle(el).overflowX)) {
        pseudo.push({ sel: path(el) + which, left: Math.round(host.left + left + tx), right: Math.round(right), width: W });
      }
    }
  }
  return {
    scroll: document.documentElement.scrollWidth - W,
    pseudo,
    culprits: hits.slice(0, 6).map((h) => ({ sel: path(h.el), left: h.left, right: h.right, width: W })),
  };
}"""

FOCUS_JS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const s = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  const ring = (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none';
  // SVG links show focus on their label instead of an outline.
  const svgRing = el.closest('svg') && getComputedStyle(el.querySelector('text') || el).textDecorationLine.includes('underline');
  const name = (el.getAttribute('aria-label') || el.innerText || el.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 48);
  return { tag: el.tagName.toLowerCase(), name, visible: r.width > 0 && r.height > 0, ring: ring || Boolean(svgRing) };
}"""


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def keyboard_walk(page, url: str) -> dict:
    page.goto(url)
    page.keyboard.press("Tab")
    first = page.evaluate("() => document.activeElement.getAttribute('href')")
    page.keyboard.press("Enter")
    main_focused = page.evaluate("() => document.activeElement.id") == "main"
    stops, problems = 0, []
    for _ in range(200):
        page.keyboard.press("Tab")
        info = page.evaluate(FOCUS_JS)
        if info is None:
            break
        # Each element is marked on first focus; meeting a marked one means the cycle is complete.
        if page.evaluate("() => { const e = document.activeElement; if (e.dataset.kb) return true; e.dataset.kb = '1'; return false; }"):
            break
        stops += 1
        if not info["visible"] or not info["ring"]:
            problems.append(info)
    return {"skip_link_first": first == "#main", "skip_moves_focus": main_focused, "stops": stops, "problems": problems}


def interactions(page, base: str) -> dict:
    out = {}
    page.goto(f"{base}/bionic/essay-dark.html")
    page.focus("[data-theme-toggle]")
    page.keyboard.press("Space")
    out["theme_toggle_keyboard"] = page.evaluate("() => document.documentElement.dataset.theme") == "light"
    page.goto(f"{base}/bionic/writing.html")
    total = page.locator(".cat-item").count()
    page.focus(".filters button[data-kind='Fragment']")
    page.keyboard.press("Enter")
    shown = page.locator(".cat-item:not([hidden])").count()
    out["filter_keyboard"] = {"total": total, "fragments_shown": shown,
                              "status": page.locator("#filter-status").inner_text()}
    page.goto(f"{base}/bionic/ideas.html")
    page.focus(".map .node-concept[data-concept='coercion']")
    out["map_focus_traces_index"] = page.evaluate("() => document.querySelector('.idx-item.on')?.id") == "coercion"
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--axe", type=Path, required=True)
    ap.add_argument("--no-shots", action="store_true")
    args = ap.parse_args()
    shots = OUT / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(OUT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    targets = [(d, p) for d, ps in ORIGINAL.items() for p in ps] + [("bionic", p) for p in BIONIC]
    report = {"overflow": [], "axe": {}, "keyboard": {}, "interactions": {}}

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w in WIDTHS:
            ctx = browser.new_context(viewport={"width": w, "height": 900}, reduced_motion="reduce")
            page = ctx.new_page()
            for d, p in targets:
                page.goto(f"{base}/{d}/{p}.html")
                page.evaluate("document.fonts.ready")
                res = page.evaluate(OVERFLOW_JS)
                if res["scroll"] > 0 or res["culprits"] or res["pseudo"]:
                    report["overflow"].append({"page": f"{d}/{p}", "width": w, **res})
            ctx.close()

        for label, (w, h, scale) in {"desktop": (1440, 900, 1), "mobile": (390, 844, 2)}.items():
            ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale, reduced_motion="reduce")
            page = ctx.new_page()
            for p in BIONIC:
                page.goto(f"{base}/bionic/{p}.html")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(200)
                if not args.no_shots:
                    page.screenshot(path=shots / f"bionic-{p}-{label}-fold.jpg", type="jpeg", quality=86)
                    page.screenshot(path=shots / f"bionic-{p}-{label}-full.jpg", type="jpeg", quality=80, full_page=True)
                page.add_script_tag(path=str(args.axe))
                violations = page.evaluate("""async () => (await axe.run({runOnly: {type: 'tag',
                    values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}})).violations
                    .map(v => ({id: v.id, impact: v.impact, n: v.nodes.length,
                                targets: v.nodes.slice(0, 4).map(n => n.target.join(' ')),
                                summary: v.nodes[0].failureSummary}))""")
                report["axe"][f"bionic/{p}@{label}"] = violations
            if label == "desktop":
                for d, ps in ORIGINAL.items():
                    for p in ps:
                        page.goto(f"{base}/{d}/{p}.html")
                        page.add_script_tag(path=str(args.axe))
                        report["axe"][f"{d}/{p}@desktop"] = page.evaluate("""async () => (await axe.run({runOnly:
                            {type: 'tag', values: ['wcag2a','wcag2aa','wcag21aa']}})).violations
                            .map(v => ({id: v.id, impact: v.impact, n: v.nodes.length}))""")
                for p in BIONIC:
                    report["keyboard"][p] = keyboard_walk(page, f"{base}/bionic/{p}.html")
                report["interactions"] = interactions(page, base)
            ctx.close()
        browser.close()
    server.shutdown()

    (OUT / "qa").mkdir(exist_ok=True)
    (OUT / "qa" / "report.json").write_text(json.dumps(report, indent=1))
    print("overflow findings:", len(report["overflow"]))
    for o in report["overflow"]:
        print(f"  {o['page']} @{o['width']}: scroll +{o['scroll']}px; " + "; ".join(f"{c['sel']} [{c['left']}..{c['right']}]" for c in (o["culprits"] + o["pseudo"])[:3]))
    print("axe violations:")
    for k, v in report["axe"].items():
        if v:
            print(f"  {k}: " + ", ".join(f"{x['id']}({x['n']}) {x.get('targets', '')}" for x in v))
    print("keyboard:")
    for k, v in report["keyboard"].items():
        print(f"  {k}: skip={v['skip_link_first']}/{v['skip_moves_focus']} stops={v['stops']} problems={len(v['problems'])} {v['problems'][:2]}")
    print("interactions:", report["interactions"])


if __name__ == "__main__":
    main()
