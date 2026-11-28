"""Render the three visual-direction prototypes from one shared content file.

Isolated from production: reads published Markdown and test fixtures, writes only
to dist/prototypes/. Nothing here touches publications/, site/ or the build.

    .venv/bin/python docs/design/prototypes/build.py
    .venv/bin/python docs/design/prototypes/shoot.py   # screenshots
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import markdown
from jinja2 import Environment, FileSystemLoader, StrictUndefined

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "dist" / "prototypes"
DIRECTIONS = ("electric", "cosmic", "radical")
PAGES = ("home", "essay", "fragment")


def md_sections(path: Path) -> tuple[str, list[dict]]:
    """Split a Markdown file into its H1 and H2 sections, each rendered to HTML."""
    text = (ROOT / path).read_text(encoding="utf-8")
    title = re.search(r"^# (.+)$", text, re.M).group(1)
    body = re.sub(r"^# .+\n", "", text, count=1, flags=re.M)
    parts = re.split(r"^## (.+)$", body, flags=re.M)
    sections = []
    if parts[0].strip():
        sections.append({"heading": None, "html": markdown.markdown(parts[0])})
    for heading, chunk in zip(parts[1::2], parts[2::2]):
        sections.append({"heading": heading.strip(), "html": markdown.markdown(chunk)})
    return title, sections


def build() -> None:
    content = json.loads((HERE / "content.json").read_text(encoding="utf-8"))

    lead = content["lead"]
    _, sections = md_sections(Path(lead["source"]))
    lead["sections"] = sections[: lead["sections_for_essay_page"]]
    lead["opening"] = re.sub(r"<[^>]+>", "", sections[0]["html"]).split("\n")[0]
    note = content["annotation_fixture"]
    marker = (
        '<mark class="anno-anchor" id="anno-1">{0}</mark>'
        '<span class="anno" role="note" aria-label="{1}"><span class="anno-label">{1} · fixture</span>{2}</span>'
    ).format(note["anchor"], note["label"], note["text"])
    for section in lead["sections"]:
        section["html"] = section["html"].replace(
            "It is infrastructure.", f"It is {marker}.", 1
        )

    _, second = md_sections(Path(content["second"]["source"]))
    content["second"]["html"] = second[0]["html"]

    frag = content["fragment_page"]
    frag["title"], frag_sections = md_sections(Path(frag["source"]))
    frag["html"] = frag_sections[0]["html"]

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(HERE / "fonts", OUT / "fonts")
    for direction in DIRECTIONS:
        src = HERE / direction
        env = Environment(
            loader=FileSystemLoader([src, HERE / "shared"]),
            undefined=StrictUndefined,
            autoescape=True,
        )
        dest = OUT / direction
        dest.mkdir(parents=True)
        shutil.copy(src / "style.css", dest / "style.css")
        for page in PAGES:
            html = env.get_template(f"{page}.html").render(
                c=content, page=page, direction=direction
            )
            (dest / f"{page}.html").write_text(html, encoding="utf-8")
    print(f"built {len(DIRECTIONS) * len(PAGES)} pages into {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
