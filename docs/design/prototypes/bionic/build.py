"""Build the Bionic Editorial synthesis prototype (direction 4).

Real works come from their published Markdown and manifests; every other work
is an existing repo fixture and carries a visible label. Presentation fields an
editor would author (treatment, accent, emphasis, artwork) live in
fixtures.json. Output: dist/prototypes/bionic/. Production is never touched.

    <venv>/bin/python docs/design/prototypes/bionic/build.py
"""

from __future__ import annotations

import html
import json
import math
import re
import shutil
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build import md_sections  # noqa: E402  shared Markdown splitter

ROOT = HERE.parents[3]
OUT = ROOT / "dist" / "prototypes" / "bionic"
PAGES = {
    "home": {"state": "populated"},
    "home-sparse": {"state": "sparse", "template": "home"},
    "writing": {"state": "populated"},
    "writing-sparse": {"state": "sparse", "template": "writing"},
    "essay-dark": {"theme": "dark", "template": "essay"},
    "essay-light": {"theme": "light", "template": "essay"},
    "fragment-quiet": {"work": "example-minimal-fragment", "template": "fragment"},
    "fragment-analytic": {"work": "example-dense-fragment", "template": "fragment"},
    "poem": {"work": "example-poem", "theme": "dark"},
    "ideas": {"state": "populated"},
    "ideas-sparse": {"state": "sparse", "template": "ideas"},
    "book": {"work": "example-book"},
    "marks": {},
}


def plain(markup: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", markup)).strip()


def load_work(entry: dict, real: bool) -> dict:
    work = dict(entry, real=real, fixture=not real)
    if "manifest" in entry:
        m = json.loads((ROOT / entry["manifest"]).read_text(encoding="utf-8"))
        work.update(title=m["title"], subtitle=m.get("subtitle"), description=m.get("description"),
                    tags=[t.replace("-", " ") for t in m.get("tags", [])], date_iso=m.get("date"))
        if not real and m.get("status") == "published":
            raise SystemExit(f"{entry['id']} is published; it must not be treated as a fixture")
        if real and m.get("status") != "published":
            raise SystemExit(f"{entry['id']} is not published; it cannot appear as real content")
        work.setdefault("source", m.get("source"))
    src = work.get("source")
    if src and (ROOT / src).is_file():
        title, sections = md_sections(Path(src))
        work.setdefault("title", title)
        work["sections"] = sections
        work["paragraphs"] = re.findall(r"<p>(.*?)</p>", "".join(s["html"] for s in sections), re.S)
    elif src and (ROOT / src).is_dir():
        chapters = []
        for name in sorted(p.name for p in (ROOT / src).glob("*.md")):
            title, sections = md_sections(Path(src) / name)
            first = re.search(r"<p>(.*?)</p>", sections[0]["html"], re.S)
            chapters.append({"title": title, "first": plain(first.group(1)) if first else ""})
        work["chapters"] = chapters
    if work.get("emphasis"):
        phrase = work["emphasis"]
        hits = [i for i, p in enumerate(work["paragraphs"]) if phrase in p]
        if len(hits) != 1:
            raise SystemExit(f"authored emphasis for {work['id']} must match exactly one paragraph")
        i = hits[0]
        work["paragraphs"][i] = work["paragraphs"][i].replace(
            phrase, f'<strong class="authored">{phrase}</strong>', 1)
    work.setdefault("concepts", [])
    for key in ("reading", "artwork", "subtitle", "description", "treatment", "statement", "date"):
        work.setdefault(key, None)
    work.setdefault("accent", "signal")
    work.setdefault("excerpt", 0)
    return work


def verse(markdown_text: str) -> list[list[str]]:
    """Stanzas as lists of lines; poems keep their line breaks."""
    body = re.sub(r"^# .+\n", "", markdown_text, count=1).strip()
    return [[html.escape(l) for l in s.splitlines() if l.strip()] for s in re.split(r"\n\s*\n", body)]


def concept_map(concepts: list[dict], works: dict) -> dict:
    """Works on an inner ring, concepts on an outer ring. Each concept sits at
    the circular mean angle of the works it links to, then neighbours are
    pushed apart to a minimum gap, so edges stay short and rarely cross.
    Edges are only relationships present in the data (concept -> work)."""
    used = sorted({w for c in concepts for w in c["works"]}, key=lambda w: (not works[w]["real"], w))
    W, H = 1000, 720
    cx, cy = W / 2, H / 2
    nodes, edges, wang = {}, [], {}
    for i, wid in enumerate(used):
        a = -math.pi / 2 + 2 * math.pi * i / max(len(used), 1)
        wang[wid] = a
        r = 0 if len(used) == 1 else 175
        nodes[wid] = {"x": cx + r * math.cos(a), "y": cy + r * 0.78 * math.sin(a), "kind": "work"}
    angles = []
    for c in concepts:
        sx = sum(math.cos(wang[w]) for w in c["works"])
        sy = sum(math.sin(wang[w]) for w in c["works"])
        # Tiny stable offset so concepts sharing one work start in name order.
        angles.append([(math.atan2(sy, sx) if (sx or sy) else 0.0) + len(angles) * 1e-6, c])
    gap = 2 * math.pi / max(len(angles), 1) * 0.8
    for _ in range(60):
        angles.sort(key=lambda t: t[0])  # pushes can reorder neighbours
        for i in range(len(angles)):
            a, b = angles[i], angles[(i + 1) % len(angles)]
            d = (b[0] - a[0]) % (2 * math.pi)
            if len(angles) > 1 and d < gap:
                push = (gap - d) / 2
                a[0] -= push
                b[0] += push
    for a, c in angles:
        nodes[c["slug"]] = {"x": cx + 420 * math.cos(a), "y": cy + 290 * math.sin(a), "kind": "concept"}
        for wid in c["works"]:
            edges.append({"from": c["slug"], "to": wid})
    for wid in used:
        n = nodes[wid]
        n["below"] = n["y"] >= cy
    return {"w": W, "h": H, "nodes": nodes, "edges": edges}


def build() -> None:
    data = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))
    real = [load_work(e, True) for e in data["real"]]
    fixtures = [load_work(e, False) for e in data["fixtures"]]
    works = {w["id"]: w for w in real + fixtures}

    lead = works["you-are-not-tired-because-you-are-weak"]
    lead["concepts"] = lead["tags"]
    note = data["annotation_fixture"]
    marker = (f'<mark class="anno-anchor">{note["anchor"]}</mark>'
              f'<span class="anno" role="note"><span class="anno-label">Margin note</span>{note["text"]}</span>')
    for s in lead["sections"][:2]:
        s["html"] = s["html"].replace("It is infrastructure.", f"It is {marker}.", 1)
    lead["opening"] = [plain(p) for p in lead["paragraphs"][:3]]
    works["example-poem"]["stanzas"] = verse((ROOT / works["example-poem"]["source"]).read_text())

    def concepts_for(state: str) -> list[dict]:
        pool = works.values() if state == "populated" else real
        names: dict[str, list[str]] = {}
        for w in pool:
            for c in w["concepts"]:
                names.setdefault(c, []).append(w["id"])
        out = []
        for name in sorted(names):
            ids = names[name]
            out.append({"name": name, "slug": re.sub(r"\W+", "-", name), "works": ids,
                        "definition": data["fixture_concepts"].get(name),
                        "fixture": all(works[i]["fixture"] for i in ids)})
        return out

    marks = {}
    for name in ("full", "compact", "monogram"):
        svg = (HERE / "marks" / f"wordmark-{name}.svg" if name != "monogram" else HERE / "marks" / "monogram.svg").read_text()
        svg = svg.replace('fill="#F4F5F7"', 'class="mk-ink"').replace('fill="#00F5A0"', 'class="mk-signal"')
        svg = svg.replace('fill="#B5BDCB"', 'class="mk-sub"').replace('role="img"', 'aria-hidden="true" focusable="false"')
        marks[name] = re.sub(r"<title>.*?</title>", "", svg)
    env = Environment(loader=FileSystemLoader(HERE / "templates"), undefined=StrictUndefined, autoescape=True, extensions=["jinja2.ext.do"])
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for folder in ("marks", "art"):
        shutil.copytree(HERE / folder, OUT / folder)
    shutil.copy(HERE / "style.css", OUT / "style.css")
    shutil.copy(HERE / "site.js", OUT / "site.js")

    for page, opts in PAGES.items():
        state = opts.get("state", "populated")
        pool = list(works.values()) if state == "populated" else real
        concepts = concepts_for(state)
        ctx = dict(marks=marks, page=page, state=state, theme=opts.get("theme", "dark"), works=works, real=real,
                   fixtures=fixtures, pool=pool, lead=lead, quotes=data["quotes"],
                   concepts=concepts, cmap=concept_map(concepts, works),
                   work=works.get(opts.get("work", ""), None))
        tpl = env.get_template(f"{opts.get('template', page)}.html")
        (OUT / f"{page}.html").write_text(tpl.render(**ctx), encoding="utf-8")
    print(f"built {len(PAGES)} Bionic Editorial pages into {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
