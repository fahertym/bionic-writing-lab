from __future__ import annotations

import json
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

from publication_lib import (
    DIST_SITE_DIR,
    PANDOC_OUTPUT_FORMATS,
    build_download_filename,
    build_publication_contexts,
    custom_domain_from_base_url,
    filter_concepts_for_build,
    filter_publications_for_build,
    filter_reading_paths_for_build,
    include_drafts_enabled,
    proposal_enabled,
    join_url,
    load_concepts,
    load_publications,
    load_reading_paths,
    load_site_config,
    route_to_output_path,
)


REQUIRED_FILES = (
    "404.html",
    "index.html",
    "about/index.html",
    "concepts/index.html",
    "paths/index.html",
    "writing/index.html",
    "publications.json",
    "feed.json",
    "rss.xml",
    "sitemap.xml",
    "robots.txt",
    "search-index.json",
    "search/index.html",
)

SEARCH_INDEX_REQUIRED_FIELDS = (
    "id",
    "title",
    "kind",
    "status",
    "tags",
    "year",
    "concept_ids",
    "path_ids",
    "relationship_ids",
    "search_text",
)


def require_path(path: Path, label: str, failures: list[str]) -> None:
    if not path.exists():
        failures.append(f"missing {label}: {path}")


class Page(HTMLParser):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self.ids: Counter[str] = Counter()
        self.references: set[str] = set()
        self.headings = 0
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if attributes.get("id"):
            self.ids[attributes["id"]] += 1
        if tag == "h1":
            self.headings += 1
        for name in ("href", "src"):
            if (reference := attributes.get(name)):
                self.references.add(reference)


def check_internal_links(base_url: str, failures: list[str]) -> None:
    pages = {path: Page(path) for path in sorted(DIST_SITE_DIR.rglob("*.html"))}
    base = urlsplit(base_url)
    for path, page in pages.items():
        relative = path.relative_to(DIST_SITE_DIR).as_posix()
        if page.headings != 1:
            failures.append(f"{relative}: expected one page heading, found {page.headings}")
        for anchor, count in page.ids.items():
            if count > 1:
                failures.append(f"{relative}: repeated ID #{anchor}")
        for reference in sorted(page.references):
            target_url = urlsplit(urljoin(join_url(base_url, relative), reference))
            if (target_url.scheme, target_url.netloc) != (base.scheme, base.netloc):
                continue
            target_path = unquote(target_url.path).removeprefix(base.path.rstrip("/") + "/")
            target = DIST_SITE_DIR / target_path.lstrip("/")
            if target.is_dir():
                target = target / "index.html"
            if not target.is_file():
                failures.append(f"{relative}: broken local reference {reference}")
            anchor = unquote(target_url.fragment.split(":~:", 1)[0])
            if anchor and target in pages and anchor not in pages[target].ids:
                failures.append(f"{relative}: missing anchor {reference}")


def main() -> int:
    if include_drafts_enabled():
        print("Smoke check requires a public build.")
        return 1
    if proposal_enabled():
        print("Smoke check requires a public build; unset RELEASE_PROPOSAL.")
        return 1
    failures: list[str] = []

    for relative_path in REQUIRED_FILES:
        require_path(DIST_SITE_DIR / relative_path, relative_path, failures)

    site_config = load_site_config()
    social_image = site_config.get("social_image", "/assets/social-preview.jpg")
    if not isinstance(social_image, str) or not social_image:
        social_image = "/assets/social-preview.jpg"
    if isinstance(social_image, str) and social_image.startswith("/assets/"):
        require_path(DIST_SITE_DIR / social_image.lstrip("/"), "social preview image", failures)

    custom_domain = custom_domain_from_base_url(site_config["base_url"])
    cname_path = DIST_SITE_DIR / "CNAME"
    if cname_path.exists():
        actual_cname = cname_path.read_text(encoding="utf-8").strip()
        if actual_cname != custom_domain:
            failures.append(f"CNAME contains {actual_cname!r}, expected {custom_domain!r}")
    else:
        failures.append(f"missing CNAME: {cname_path}")

    index_path = DIST_SITE_DIR / "index.html"
    if index_path.exists():
        index_html = index_path.read_text(encoding="utf-8")
        canonical_url = f"{site_config['base_url'].rstrip('/')}/"
        if f'<link rel="canonical" href="{canonical_url}" />' not in index_html:
            failures.append(f"index canonical URL does not use {canonical_url}")
        if f'<meta property="og:url" content="{canonical_url}" />' not in index_html:
            failures.append(f"index Open Graph URL does not use {canonical_url}")
        if '<meta property="og:image" content="' not in index_html:
            failures.append("index Open Graph image metadata is missing")
        if site_config.get("social_image_width") and '<meta property="og:image:width" content="' not in index_html:
            failures.append("index Open Graph image width metadata is missing")
        if site_config.get("social_image_height") and '<meta property="og:image:height" content="' not in index_html:
            failures.append("index Open Graph image height metadata is missing")
        if '<meta name="twitter:card" content="summary_large_image" />' not in index_html:
            failures.append("index Twitter summary card metadata is missing")

    publications = build_publication_contexts(filter_publications_for_build(load_publications()))
    expected_ids = {publication["id"] for publication in publications}
    expected_urls = {join_url(site_config["base_url"], work["_route"]) for work in publications}
    reading_paths = filter_reading_paths_for_build(load_reading_paths())
    concepts = filter_concepts_for_build(load_concepts())
    search_index_path = DIST_SITE_DIR / "search-index.json"
    if search_index_path.exists():
        search_index = json.loads(search_index_path.read_text(encoding="utf-8"))
        if {item["id"] for item in search_index.get("publications", [])} != expected_ids:
            failures.append("search-index.json does not match the published catalogue")
        for item in search_index.get("publications", []):
            missing_fields = [
                field for field in SEARCH_INDEX_REQUIRED_FIELDS if field not in item
            ]
            if missing_fields:
                failures.append(
                    f"search-index publication {item.get('id', '<unknown>')} missing "
                    f"{', '.join(missing_fields)}"
                )
            if item.get("status") != "published":
                failures.append("search index contains a non-public entry")

    catalogue_path = DIST_SITE_DIR / "publications.json"
    if catalogue_path.exists():
        catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))
        if {item["id"] for item in catalogue.get("publications", [])} != expected_ids:
            failures.append("publications.json does not match the published catalogue")
        if catalogue["site"]["visibility"]["include_drafts"]:
            failures.append("catalogue is from an all-status preview")

    feeds = {"feed.json": None, "rss.xml": None}
    if (DIST_SITE_DIR / "feed.json").exists():
        feed = json.loads((DIST_SITE_DIR / "feed.json").read_text(encoding="utf-8"))
        feeds["feed.json"] = {item["url"] for item in feed["items"]}
    if (DIST_SITE_DIR / "rss.xml").exists():
        feeds["rss.xml"] = {node.text for node in ET.parse(DIST_SITE_DIR / "rss.xml").iterfind("./channel/item/link")}
    for filename, urls in feeds.items():
        if urls is not None and urls != expected_urls:
            failures.append(f"{filename} does not match the published catalogue")

    sitemap_path = DIST_SITE_DIR / "sitemap.xml"
    if sitemap_path.exists():
        locations = {node.text for node in ET.parse(sitemap_path).iterfind("./{*}url/{*}loc")}
        if not expected_urls <= locations:
            failures.append("sitemap is missing published works")
        for location in locations:
            path = urlsplit(location).path
            require_path(route_to_output_path(DIST_SITE_DIR, path), f"sitemap route {path}", failures)

    for publication in publications:
        require_path(
            route_to_output_path(DIST_SITE_DIR, publication["_route"]),
            f"publication route {publication['_route']}",
            failures,
        )

    for publication in publications:
        if not publication["multi_file"]:
            continue
        for section in publication["sections"]:
            require_path(
                route_to_output_path(DIST_SITE_DIR, section["route"]),
                f"section route {section['route']}",
                failures,
            )

    if any(publication.get("downloadable") for publication in publications):
        require_path(DIST_SITE_DIR / "downloads", "downloads directory", failures)

    for publication in publications:
        if not publication.get("downloadable"):
            continue
        formats = ["md", *(fmt for fmt in publication["output_formats"] if fmt in PANDOC_OUTPUT_FORMATS)]
        for fmt in formats:
            download = DIST_SITE_DIR / "downloads" / publication["_section"] / build_download_filename(publication, fmt)
            require_path(download, f"{fmt} download for {publication['id']}", failures)

    for reading_path in reading_paths:
        require_path(
            route_to_output_path(DIST_SITE_DIR, reading_path["_route"]),
            f"reading path route {reading_path['_route']}",
            failures,
        )

    for concept in concepts:
        require_path(
            route_to_output_path(DIST_SITE_DIR, concept["_route"]),
            f"concept route {concept['_route']}",
            failures,
        )

    check_internal_links(site_config["base_url"], failures)
    if failures:
        print("Smoke check failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("Smoke check passed for public routes, internal links, downloads, and discovery files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
