from __future__ import annotations

import json
from datetime import date
from html import unescape
import os
import posixpath
import re
import shutil
import textwrap
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple
from urllib.parse import urlparse

import markdown
import nh3
from jinja2 import Environment, FileSystemLoader, select_autoescape

from editorial_metadata import read_artwork_license, resolve_byline, text_value, validate_author_registry, validate_byline, validate_image

ROOT = Path(__file__).resolve().parent.parent
PUBLICATIONS_DIR = ROOT / "publications"
CONTENT_DIR = ROOT / "content"
PATHS_DIR = ROOT / "paths"
CONCEPTS_DIR = ROOT / "concepts"
SCHEMA_PATH = ROOT / "schema" / "publication.schema.json"
SITE_DIR = ROOT / "site"
SITE_CONFIG_PATH = SITE_DIR / "site.json"
SITE_TEMPLATES_DIR = SITE_DIR / "templates"
SITE_ASSETS_DIR = SITE_DIR / "assets"
SITE_ARTWORK_DIR = SITE_DIR / "artwork"
ARTWORK_PROVENANCE_DIR = ROOT / "provenance" / "artwork"
SITE_PANDOC_DIR = SITE_DIR / "pandoc"
SITE_PANDOC_DEFAULTS_DIR = SITE_PANDOC_DIR / "defaults"
DIST_DIR = ROOT / "dist"
DIST_SITE_DIR = DIST_DIR / "site"
DIST_PREVIEW_DIR = DIST_DIR / "preview"
DIST_PROPOSAL_DIR = DIST_DIR / "proposal"

SUPPORTED_KINDS = (
    "book",
    "series",
    "essay",
    "fragment",
    "poem",
    "post",
    "pamphlet",
    "collection",
)
SUPPORTED_OUTPUT_FORMATS = ("site", "markdown", "pdf", "epub", "docx")
PANDOC_OUTPUT_FORMATS = ("pdf", "epub", "docx")
SINGLE_FILE_KINDS = ("essay", "fragment", "poem", "post", "pamphlet")
FOLDER_KINDS = ("book", "collection", "series")
DEFAULT_OUTPUT_FORMATS = {
    "book": ["site", "markdown", "pdf", "epub", "docx"],
    "collection": ["site", "markdown", "epub"],
    "essay": ["site", "markdown", "pdf"],
    "fragment": ["site", "markdown"],
    "pamphlet": ["site", "markdown", "pdf"],
    "poem": ["site", "markdown"],
    "post": ["site", "markdown"],
    "series": ["site", "markdown"],
}
SUPPORTED_STATUSES = (
    "draft",
    "imported",
    "review",
    "published",
    "archived",
    "superseded",
    "private",
)
PUBLIC_STATUSES = ("published",)

# Presentation temperatures. A work can set its own; the grammar around it does
# not change. Visual tendencies, not a protocol -- nothing is ever re-coloured
# because a piece "belongs" somewhere else.
TEMPERATURES = ("neutral", "warm", "hard", "technical")
DEFAULT_TEMPERATURE = "neutral"

# --- Editions -------------------------------------------------------------
# An edition is a released form of a publication that exists in the world:
# a paperback with an ISBN, an EPUB on a retailer, the free web edition.
# It is deliberately separate from `output_formats`, which describes what this
# build generates. A publication with no released edition simply omits the key,
# so essays, poems and fragments never carry commercial metadata.
EDITION_FORMATS = ("web", "epub", "pdf", "paperback", "hardcover", "audiobook")
EDITION_STATUSES = (
    "planned",
    "in-production",
    "announced",
    "available",
    "out-of-print",
    "withdrawn",
)
# Editions a reader may see. `planned` and `in-production` are roadmap state and
# stay out of public builds the same way a draft publication does.
EDITION_PUBLIC_STATUSES = ("announced", "available", "out-of-print", "withdrawn")
# Editions that may render as an action link.
EDITION_LINKABLE_STATUSES = ("announced", "available")
# Editions a reader can actually obtain right now.
EDITION_OBTAINABLE_STATUSES = ("available",)
# Formats that carry a physical `print` specification.
EDITION_PRINT_FORMATS = ("paperback", "hardcover")
# Formats this build can satisfy from its own downloads pipeline.
EDITION_GENERATED_FORMATS = {"epub": "epub", "pdf": "pdf"}
EDITION_FORMAT_LABELS = {
    "web": "Web edition",
    "epub": "EPUB",
    "pdf": "PDF",
    "paperback": "Paperback",
    "hardcover": "Hardcover",
    "audiobook": "Audiobook",
}
EDITION_ACTION_LABELS = {
    "web": "Read online",
    "epub": "Download EPUB",
    "pdf": "Download PDF",
    "paperback": "Buy paperback",
    "hardcover": "Buy hardcover",
    "audiobook": "Buy audiobook",
}
EDITION_STATUS_LABELS = {
    "planned": "Planned",
    "in-production": "In production",
    "announced": "Announced",
    "available": "Available",
    "out-of-print": "Out of print",
    "withdrawn": "Withdrawn",
}
EDITION_PRINT_KEYS = (
    "trim_width_in",
    "trim_height_in",
    "margin_top_in",
    "margin_bottom_in",
    "margin_outer_in",
    "margin_inner_in",
    "bleed_in",
    "page_count",
    "color",
    "paper",
    "binding",
    "fonts_embedded",
    "pdf_profile",
    "spine_width_in",
    "spine_source",
    "interior_artifact",
    "preflight_report",
)
EDITION_PRINT_COLORS = ("black-and-white", "grayscale", "color")
EDITION_PRINT_BINDINGS = ("perfect", "case", "saddle-stitch", "coil")
EDITION_KEYS = (
    "id",
    "label",
    "format",
    "status",
    "edition",
    "isbn",
    "publication_date",
    "price",
    "currency",
    "publisher",
    "imprint",
    "distributor",
    "retailer_url",
    "direct_url",
    "cover_asset",
    "artifact",
    "external_id",
    "territory",
    "note",
    "print",
)
# Direct sale is listed first on purpose: the reader relationship is worth more
# than the retailer's. See docs/editions.md.
EDITION_URL_KEYS = ("direct_url", "retailer_url")
CURRENCY_SYMBOLS = {"USD": "$", "CAD": "$", "AUD": "$", "EUR": "\u20ac", "GBP": "\u00a3", "JPY": "\u00a5"}
RELATIONSHIP_KINDS = ("series", "collection")
PUBLICATION_RELATIONSHIP_KEYS = (
    "expands",
    "responds_to",
    "supersedes",
    "related",
    "excerpt_of",
    "adapted_from",
)
PUBLICATION_RELATIONSHIP_LABELS = {
    "expands": "Expands",
    "responds_to": "Responds To",
    "supersedes": "Supersedes",
    "related": "Related",
    "excerpt_of": "Excerpt Of",
    "adapted_from": "Adapted From",
}
PUBLICATION_INVERSE_RELATIONSHIP_LABELS = {
    "expands": "Expanded By",
    "responds_to": "Responses",
    "supersedes": "Superseded By",
    "related": "Related",
    "excerpt_of": "Excerpts",
    "adapted_from": "Adaptations",
}
# Whether this repository's own contents are world-readable. Distinct from
# whether the built site shows a publication: a draft is excluded from the site
# but its Markdown still sits in the repo for anyone to read. Ingestion consults
# this before copying an unreleased manuscript in. See docs/release-bundles.md.
REPOSITORY_VISIBILITIES = ("public", "private")
DEFAULT_REPOSITORY_VISIBILITY = "public"

SITE_CONFIG_REQUIRED_FIELDS = (
    "site_title",
    "tagline",
    "author",
    "description",
    "base_url",
    "language",
    "copyright",
    "nav_links",
)
KIND_TO_SECTION = {
    "book": "books",
    "series": "series",
    "essay": "essays",
    "poem": "poems",
    "post": "posts",
    "pamphlet": "pamphlets",
    "collection": "collections",
    "fragment": "fragments",
}


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_json(path: Path, payload: Any) -> None:
    write_text(path, json.dumps(payload, indent=2) + "\n")


def create_publication_files(manifest_path: Path, manifest: dict, sources: dict[Path, bytes]) -> list[str]:
    """Write a new local work exclusively and undo our writes if validation fails."""
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    files = [*sources.items(), (manifest_path, manifest_bytes)]
    created_files: list[Path] = []
    created_dirs: list[Path] = []
    try:
        for path, payload in files:
            root = PUBLICATIONS_DIR if path == manifest_path else CONTENT_DIR
            if not path.resolve().is_relative_to(root):
                raise ValueError(f"output path must remain within {root.name}/")
            missing = []
            parent = path.parent
            while not parent.exists():
                missing.append(parent)
                parent = parent.parent
            for directory in reversed(missing):
                try:
                    directory.mkdir()
                    created_dirs.append(directory)
                except FileExistsError:
                    pass
            with path.open("xb") as handle:
                created_files.append(path)
                handle.write(payload)
        errors = validate_publications(load_publications(), load_site_config(), load_reading_paths(), load_concepts())
    except (OSError, ValueError) as exc:
        errors = [str(exc)]
    if errors:
        for path in reversed(created_files):
            path.unlink(missing_ok=True)
        for directory in reversed(created_dirs):
            try:
                directory.rmdir()
            except OSError:
                pass
    return errors


def list_manifest_paths() -> List[Path]:
    return sorted(PUBLICATIONS_DIR.glob("*.json"))


def list_reading_path_manifest_paths() -> List[Path]:
    return sorted(PATHS_DIR.glob("*.json"))


def list_concept_manifest_paths() -> List[Path]:
    return sorted(CONCEPTS_DIR.glob("*.json"))


def load_schema() -> Dict[str, Any]:
    return load_json(SCHEMA_PATH)


def load_site_config() -> Dict[str, Any]:
    if SITE_CONFIG_PATH.exists():
        site_config = load_json(SITE_CONFIG_PATH)
    else:
        site_config = {}
    site_config["_config_path"] = SITE_CONFIG_PATH
    site_config["_exists"] = SITE_CONFIG_PATH.exists()
    return site_config


def load_publications() -> List[Dict[str, Any]]:
    publications: List[Dict[str, Any]] = []
    for manifest_path in list_manifest_paths():
        publication = load_json(manifest_path)
        publication["_manifest_path"] = manifest_path
        publication["_section"] = KIND_TO_SECTION.get(publication.get("kind", ""), "writing")
        publication["_route"] = normalize_route(
            publication.get("web_route"),
            publication.get("kind", ""),
            publication.get("slug", ""),
        )
        publications.append(publication)
    return publications


def load_reading_paths() -> List[Dict[str, Any]]:
    reading_paths: List[Dict[str, Any]] = []
    for manifest_path in list_reading_path_manifest_paths():
        reading_path = load_json(manifest_path)
        reading_path["_manifest_path"] = manifest_path
        reading_path["_route"] = f"/paths/{reading_path.get('slug', reading_path.get('id', ''))}/"
        reading_paths.append(reading_path)
    return reading_paths


def load_concepts() -> List[Dict[str, Any]]:
    concepts: List[Dict[str, Any]] = []
    for manifest_path in list_concept_manifest_paths():
        concept = load_json(manifest_path)
        concept["_manifest_path"] = manifest_path
        concept["_route"] = f"/concepts/{concept.get('slug', concept.get('id', ''))}/"
        concepts.append(concept)
    return concepts


def normalize_route(route: str | None, kind: str, slug: str) -> str:
    if route:
        return "/" + route.strip("/") + "/"
    section = KIND_TO_SECTION.get(kind, "writing")
    return f"/{section}/{slug}/"


def join_url(base_url: str, route_or_path: str) -> str:
    normalized_base = base_url.rstrip("/")
    normalized_path = route_or_path.lstrip("/")
    if not normalized_path:
        return normalized_base + "/"
    return normalized_base + "/" + normalized_path


def custom_domain_from_base_url(base_url: str) -> str:
    parsed = urlparse(base_url)
    return (parsed.netloc or parsed.path).strip("/")


def resolve_manifest_path(publication: Dict[str, Any], reference: str) -> Path:
    if not isinstance(reference, str) or Path(reference).is_absolute():
        raise ValueError("source path must be relative to the checkout")
    candidate = (ROOT / reference).resolve()
    if not candidate.is_relative_to(ROOT):
        raise ValueError("source path resolves outside the checkout")
    if not candidate.is_relative_to(CONTENT_DIR) and not candidate.exists():
        candidate = (publication["_manifest_path"].parent / reference).resolve()
    if not candidate.is_relative_to(CONTENT_DIR):
        raise ValueError("source path must resolve within content/")
    return candidate


def expand_markdown_paths(path: Path) -> List[Path]:
    if path.is_file():
        return [path]
    children = sorted(child.resolve() for child in path.rglob("*.md") if child.is_file())
    if any(not child.is_relative_to(path) for child in children):
        raise ValueError("source path resolves outside its declared directory")
    return children


def dedupe_paths(paths: Iterable[Path]) -> List[Path]:
    seen: set[Path] = set()
    ordered: List[Path] = []
    for path in paths:
        if path not in seen:
            ordered.append(path)
            seen.add(path)
    return ordered


def resolve_source_paths(publication: Dict[str, Any]) -> List[Path]:
    resolved: List[Path] = []
    source_root: Path | None = None

    if publication.get("source"):
        source_root = resolve_manifest_path(publication, publication["source"])
        if not source_root.exists():
            raise ValueError("declared source path does not exist")

    if publication.get("sources"):
        if not isinstance(publication["sources"], list):
            raise ValueError("sources must be a list of relative source paths")
        for entry in publication["sources"]:
            if not isinstance(entry, str) or Path(entry).is_absolute():
                raise ValueError("sources must contain only relative source paths")
            if source_root and source_root.is_dir():
                candidate = (source_root / entry).resolve()
                if not candidate.is_relative_to(source_root):
                    raise ValueError("source path resolves outside its declared directory")
            else:
                candidate = resolve_manifest_path(publication, entry)
            if not candidate.exists():
                raise ValueError("referenced source path does not exist")
            resolved.extend(expand_markdown_paths(candidate))
        return dedupe_paths(resolved)

    if source_root:
        return dedupe_paths(expand_markdown_paths(source_root))

    return []


def slugify(value: str) -> str:
    lowered = value.strip().lower()
    return re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")


def parse_csv(value: str) -> List[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def validate_output_formats(formats: List[str]) -> List[str]:
    errors: List[str] = []
    if not formats:
        errors.append("formats must include at least one output format")
    for fmt in formats:
        if fmt not in SUPPORTED_OUTPUT_FORMATS:
            expected = ", ".join(SUPPORTED_OUTPUT_FORMATS)
            errors.append(f"unsupported output format '{fmt}' (expected one of: {expected})")
    return errors


def kind_label(kind: str) -> str:
    return KIND_TO_SECTION[kind].replace("-", " ").title()


def status_label(status: str) -> str:
    return status.replace("-", " ").title()


def include_drafts_enabled() -> bool:
    return os.environ.get("INCLUDE_DRAFTS", "").lower() in {"1", "true", "yes", "on"}


PROPOSAL_SECTIONS = ("publications", "concepts", "paths")


def release_proposal() -> Dict[str, List[str]] | None:
    """The proposed release named by RELEASE_PROPOSAL, or None.

    A proposal is a JSON file listing publication, concept, and reading-path
    IDs the author is considering approving. A proposal build renders the site
    as if those items were published, into dist/proposal/, without touching a
    single manifest. It answers "what would approval look like?" before anyone
    approves anything.
    """
    location = os.environ.get("RELEASE_PROPOSAL", "").strip()
    if not location:
        return None
    data = load_json(Path(location).expanduser())
    if not isinstance(data, dict):
        raise ValueError(f"{location}: a release proposal must be a JSON object")
    proposal: Dict[str, List[str]] = {}
    for section in PROPOSAL_SECTIONS:
        ids = data.get(section, [])
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise ValueError(f"{location}: '{section}' must be a list of IDs")
        proposal[section] = ids
    return proposal


def proposal_enabled() -> bool:
    return bool(os.environ.get("RELEASE_PROPOSAL", "").strip()) and not include_drafts_enabled()


def apply_release_proposal(
    publications: List[Dict[str, Any]],
    reading_paths: List[Dict[str, Any]],
    concepts: List[Dict[str, Any]],
) -> None:
    """In a proposal build, treat proposed items as published, in memory only.

    Only the site build calls this. Loaders stay faithful to disk so nothing
    that writes manifests back can ever persist a proposed status.
    """
    if not proposal_enabled():
        return
    proposal = release_proposal()
    for section, items in (("publications", publications), ("paths", reading_paths), ("concepts", concepts)):
        for item in items:
            if item.get("id") in proposal[section] and item.get("status") not in PUBLIC_STATUSES:
                item["_proposed_from"] = item.get("status")
                item["status"] = PUBLIC_STATUSES[0]


def unknown_proposal_ids(
    publications: List[Dict[str, Any]],
    reading_paths: List[Dict[str, Any]],
    concepts: List[Dict[str, Any]],
) -> List[str]:
    if not proposal_enabled():
        return []
    known = {
        "publications": {item.get("id") for item in publications},
        "paths": {item.get("id") for item in reading_paths},
        "concepts": {item.get("id") for item in concepts},
    }
    proposal = release_proposal()
    return [f"{section}: {item}" for section in PROPOSAL_SECTIONS for item in proposal[section] if item not in known[section]]


def site_output_dir() -> Path:
    if include_drafts_enabled():
        return DIST_PREVIEW_DIR
    return DIST_PROPOSAL_DIR if proposal_enabled() else DIST_SITE_DIR


def publication_is_public(publication: Dict[str, Any]) -> bool:
    return publication.get("status") in PUBLIC_STATUSES


def publication_is_included(publication: Dict[str, Any]) -> bool:
    return include_drafts_enabled() or publication_is_public(publication)


def reading_path_is_public(reading_path: Dict[str, Any]) -> bool:
    return reading_path.get("status") in PUBLIC_STATUSES


def reading_path_is_included(reading_path: Dict[str, Any]) -> bool:
    return include_drafts_enabled() or reading_path_is_public(reading_path)


def concept_is_public(concept: Dict[str, Any]) -> bool:
    return concept.get("status") in PUBLIC_STATUSES


def concept_is_included(concept: Dict[str, Any]) -> bool:
    return include_drafts_enabled() or concept_is_public(concept)


def filter_publications_for_build(publications: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [publication for publication in publications if publication_is_included(publication)]


def filter_reading_paths_for_build(reading_paths: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [reading_path for reading_path in reading_paths if reading_path_is_included(reading_path)]


def filter_concepts_for_build(concepts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [concept for concept in concepts if concept_is_included(concept)]


def build_visibility_metadata(publications: List[Dict[str, Any]], included_publications: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "mode": "all-status preview" if include_drafts_enabled() else ("proposal preview" if proposal_enabled() else "public"),
        "include_drafts": include_drafts_enabled(),
        "included_statuses": list(SUPPORTED_STATUSES) if include_drafts_enabled() else list(PUBLIC_STATUSES),
        "publication_count": len(publications),
        "included_publication_count": len(included_publications),
    }


def clear_directory(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def copy_site_assets(destination: Path) -> None:
    target = destination / "assets"
    shutil.copytree(SITE_ASSETS_DIR, target, dirs_exist_ok=True)


def route_directory(route: str) -> str:
    stripped = route.strip("/")
    return stripped or "."


def route_to_output_path(site_root: Path, route: str) -> Path:
    stripped = route.strip("/")
    if not stripped:
        return site_root / "index.html"
    return site_root / stripped / "index.html"


def extend_route(route: str, child_segment: str) -> str:
    parent = route.strip("/")
    child = child_segment.strip("/")
    if not parent:
        return f"/{child}/"
    if not child:
        return f"/{parent}/"
    return f"/{parent}/{child}/"


def relative_route(current_route: str, target_route: str) -> str:
    current_dir = route_directory(current_route)
    target_dir = route_directory(target_route)
    relative = posixpath.relpath(target_dir, start=current_dir)
    return "./" if relative == "." else relative.rstrip("/") + "/"


def relative_file(current_route: str, target_file: str) -> str:
    current_dir = route_directory(current_route)
    return posixpath.relpath(target_file.lstrip("/"), start=current_dir)


def load_site_environment() -> Environment:
    environment = Environment(
        loader=FileSystemLoader(str(SITE_TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    environment.filters["relative_route"] = relative_route
    environment.filters["display_date"] = display_date
    return environment


def display_date(value: str) -> str:
    day = date.fromisoformat(value)
    return f"{day:%B} {day.day}, {day.year}"


def strip_markdown(text: str) -> str:
    # Authored margin notes are asides: they belong beside the prose, not in a
    # one-line excerpt or a search snippet.
    text = ANY_FOOTNOTE_DEFINITION_RE.sub("", text)
    text = ANY_FOOTNOTE_REFERENCE_RE.sub("", text)
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_>~]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def render_excerpt(text: str, limit: int = 180) -> str:
    plain = strip_markdown(text)
    if len(plain) <= limit:
        return plain
    return plain[: limit - 1].rstrip() + "..."


# --- Margin annotations ---------------------------------------------------
# A margin note is an ordinary Markdown footnote whose identifier begins with
# "mn-". Everything else stays an ordinary footnote, because this writing is
# heavily sourced and a citation is not a second thought.
#
# The build may PLACE a note. It may never WRITE one: notes live in the
# author's Markdown and there is no code path that could originate one.
#
# See docs/design/annotation-contract.md.
MARGIN_NOTE_PREFIX = "mn-"
MARGIN_NOTE_MARKER = "\u25e6"

MARGIN_NOTE_DEFINITION_RE = re.compile(
    r"^\[\^(?P<id>mn-[A-Za-z0-9][A-Za-z0-9-]*)\]:[ \t]*(?P<body>.*(?:\n(?:[ \t]+.*|[ \t]*))*)",
    re.MULTILINE,
)
MARGIN_NOTE_REFERENCE_RE = re.compile(r"\[\^(?P<id>mn-[A-Za-z0-9][A-Za-z0-9-]*)\]")
# Anything that looks like it was meant to be a margin note, however misspelt.
MARGIN_NOTE_SUSPECT_RE = re.compile(r"\[\^(?P<id>mn-[^\]\s]*)\]")
# Every footnote marker or definition, of either kind. Excerpts and search
# snippets should never show raw footnote syntax.
ANY_FOOTNOTE_DEFINITION_RE = re.compile(
    r"^\[\^[^\]]+\]:[ \t]*(?:.*(?:\n(?:[ \t]+.*|[ \t]*))*)",
    re.MULTILINE,
)
ANY_FOOTNOTE_REFERENCE_RE = re.compile(r"\[\^[^\]]+\]")


def _render_inline_markdown(text: str) -> str:
    html = markdown.markdown(text, extensions=["extra", "smarty"], output_format="html5").strip()
    if html.startswith("<p>") and html.endswith("</p>") and html.count("<p>") == 1:
        html = html[3:-4]
    return html


def extract_margin_notes(text: str) -> Tuple[str, Dict[str, str]]:
    """Pull `mn-` footnote definitions out of Markdown, leaving the rest alone."""
    notes: Dict[str, str] = {}

    def take(match: "re.Match[str]") -> str:
        body = textwrap.dedent(match.group("body")).strip()
        notes[match.group("id")] = body
        return ""

    remaining = MARGIN_NOTE_DEFINITION_RE.sub(take, text)
    return remaining, notes


def validate_margin_notes(text: str, manifest_label: str) -> List[str]:
    """Dangling markers, unused definitions, duplicates, malformed identifiers."""
    errors: List[str] = []
    remaining, notes = extract_margin_notes(text)

    seen: set[str] = set()
    for match in MARGIN_NOTE_DEFINITION_RE.finditer(text):
        note_id = match.group("id")
        if note_id in seen:
            errors.append(f"{manifest_label}: duplicate margin note definition '[^{note_id}]'")
        seen.add(note_id)

    referenced: List[str] = []
    for match in MARGIN_NOTE_SUSPECT_RE.finditer(remaining):
        note_id = match.group("id")
        referenced.append(note_id)
        if note_id in {MARGIN_NOTE_PREFIX, MARGIN_NOTE_PREFIX.rstrip("-")}:
            errors.append(f"{manifest_label}: margin note identifier '[^{note_id}]' needs a name after '{MARGIN_NOTE_PREFIX}'")
            continue
        if slugify(note_id) != note_id:
            errors.append(f"{manifest_label}: margin note identifier '[^{note_id}]' must be lowercase letters, numbers, and dashes")
        if note_id not in notes:
            errors.append(f"{manifest_label}: margin note '[^{note_id}]' is referenced but never defined")

    for note_id in notes:
        if note_id not in referenced:
            errors.append(f"{manifest_label}: margin note '[^{note_id}]' is defined but never referenced")

    return errors


def apply_margin_notes(text: str) -> Tuple[str, List[Dict[str, str]]]:
    """Replace each `mn-` marker with a marker plus its note, in place.

    The note is emitted as an inline element at the marker's position and
    floated into the margin by CSS, so nothing here knows about columns, rows
    or coordinates. The source says which thought a note belongs to; the
    stylesheet decides where that lands.
    """
    remaining, notes = extract_margin_notes(text)
    if not notes:
        return remaining, []

    placed: List[Dict[str, str]] = []
    linked: set[str] = set()

    def replace(match: "re.Match[str]") -> str:
        note_id = match.group("id")
        body = notes.get(note_id)
        if body is None:
            return match.group(0)
        marker = (
            f'<a class="mn-ref" href="#{note_id}" aria-label="Margin note" '
            f'aria-describedby="{note_id}">{MARGIN_NOTE_MARKER}</a>'
        )
        if note_id in linked:
            return marker
        linked.add(note_id)
        placed.append({"id": note_id, "markdown": body})
        note_html = _render_inline_markdown(body)
        return marker + f'<span class="mn" id="{note_id}" role="note">{note_html}</span>'

    return MARGIN_NOTE_REFERENCE_RE.sub(replace, remaining), placed


MANUSCRIPT_HTML = nh3.Cleaner(
    tags=nh3.ALLOWED_TAGS | {"figure", "figcaption", "kbd", "mark", "time"},
    attributes={
        "*": {"id", "lang", "dir", "title"},
        "a": {"href", "aria-describedby", "aria-label"},
        "img": {"src", "alt", "width", "height", "loading"},
        "ol": {"start"},
        "span": {"role"},
        "td": {"colspan", "rowspan", "style"},
        "th": {"colspan", "rowspan", "scope", "style"},
        "time": {"datetime"},
    },
    allowed_classes={
        "a": {"mn-ref", "footnote-ref", "footnote-backref"},
        "div": {"footnote", "toc"},
        "span": {"mn"},
    },
    filter_style_properties={"text-align"},
    url_schemes={"https", "http", "mailto"},
    link_rel=None,
)


def render_manuscript(text: str, *, verse: bool = False) -> tuple[str, list[dict]]:
    extensions = ["extra", "toc", "sane_lists", "smarty"]
    if verse:
        extensions.append("nl2br")
    renderer = markdown.Markdown(extensions=extensions, output_format="html5")
    rendered = MANUSCRIPT_HTML.clean(renderer.convert(text))
    headings = [
        {"title": unescape(heading["name"]), "anchor": heading["id"]}
        for heading in renderer.toc_tokens
        if heading["level"] == 2
    ]
    return rendered, headings


def markdown_to_html(text: str, *, verse: bool = False) -> str:
    return render_manuscript(text, verse=verse)[0]


def humanize_filename(path: Path) -> str:
    stem = path.stem
    cleaned = re.sub(r"^[0-9]+[a-z]*-", "", stem)
    cleaned = cleaned.replace("-", " ").replace("_", " ").strip()
    return cleaned.title() if cleaned else path.name


def section_route_segment(path: Path) -> str:
    raw_parts = path.with_suffix("").parts
    cleaned_parts = [slugify(part) or "section" for part in raw_parts]
    return "/".join(cleaned_parts)


def extract_heading(content: str) -> str | None:
    match = re.search(r"^#\s+(.+?)\s*$", content, flags=re.MULTILINE)
    if not match:
        return None
    return match.group(1).strip()


def remove_first_h1(content: str) -> str:
    return re.sub(r"\A\s*#[ \t]+[^\n]+(?:\n+|\Z)", "", content).strip()


def scope_section_html(html: str, anchor: str) -> str:
    """Give a section's local anchors distinct IDs on the assembled page."""
    opening_tags = re.compile(r"<[a-z][^>]*>")
    ids = {
        match.group(1)
        for tag in opening_tags.findall(html)
        if (match := re.search(r'\sid="([^"]+)"', tag))
    }

    def scope(match: re.Match[str]) -> str:
        attr, fragment, target = match.groups()
        if attr == "href" and fragment != "#":
            return match[0]
        return f' {attr}="{fragment}{anchor}--{target}"' if target in ids else match[0]

    def scope_tag(match: re.Match[str]) -> str:
        return re.sub(r' (id|href|aria-describedby)="(#?)([^"]+)"', scope, match[0])

    return opening_tags.sub(scope_tag, html)


def source_root(publication: Dict[str, Any]) -> Path | None:
    if not publication.get("source"):
        return None
    return resolve_manifest_path(publication, publication["source"])


def source_display_path(publication: Dict[str, Any], path: Path) -> Path:
    root = source_root(publication)
    if root and root.exists() and root.is_dir():
        return path.relative_to(root)
    return Path(path.name)


def resolve_sections(publication: Dict[str, Any]) -> List[Dict[str, Any]]:
    paths = resolve_source_paths(publication)
    multi_file = len(paths) > 1
    sections: List[Dict[str, Any]] = []

    for index, path in enumerate(paths, start=1):
        raw = path.read_text(encoding="utf-8").strip()
        display_path = source_display_path(publication, path)
        title = extract_heading(raw) or humanize_filename(display_path)
        anchor = slugify(display_path.with_suffix("").as_posix().replace("/", "-")) or f"section-{index}"
        route_segment = section_route_segment(display_path)
        section_markdown = remove_first_h1(raw) if multi_file and extract_heading(raw) else raw
        rendered = markdown_to_html(apply_margin_notes(section_markdown)[0], verse=publication["kind"] == "poem")
        sections.append(
            {
                "index": index,
                "path": display_path.as_posix(),
                "title": title,
                "anchor": anchor,
                "route_segment": route_segment,
                "route": extend_route(publication["_route"], route_segment),
                "markdown": section_markdown,
                "html": rendered,
                "canonical_html": scope_section_html(rendered, anchor) if multi_file else rendered,
                "excerpt": render_excerpt(raw),
                "word_count": len(strip_markdown(raw).split()),
            }
        )

    for index, section in enumerate(sections):
        previous_section = sections[index - 1] if index > 0 else None
        next_section = sections[index + 1] if index + 1 < len(sections) else None
        section["previous_section"] = (
            {
                "title": previous_section["title"],
                "anchor": previous_section["anchor"],
                "route": previous_section["route"],
                "route_segment": previous_section["route_segment"],
            }
            if previous_section
            else None
        )
        section["next_section"] = (
            {
                "title": next_section["title"],
                "anchor": next_section["anchor"],
                "route": next_section["route"],
                "route_segment": next_section["route_segment"],
            }
            if next_section
            else None
        )

    return sections


def assemble_markdown(publication: Dict[str, Any]) -> str:
    parts: List[str] = []
    for path in resolve_source_paths(publication):
        content = path.read_text(encoding="utf-8").strip()
        if content:
            parts.append(content)
    return "\n\n".join(parts).strip() + "\n"


def assemble_pandoc_markdown(publication: Dict[str, Any]) -> str:
    paths = resolve_source_paths(publication)
    parts: List[str] = []
    for path in paths:
        content = path.read_text(encoding="utf-8").strip()
        if content:
            parts.append(content)

    if publication.get("kind") not in {"book", "collection"} or len(parts) <= 1:
        return "\n\n".join(parts).strip() + "\n"

    page_break = "\n\n\\newpage\n\n<div style=\"page-break-after: always;\"></div>\n\n"
    return page_break.join(parts).strip() + "\n"


def publication_word_count(publication: Dict[str, Any]) -> int:
    return len(strip_markdown(assemble_markdown(publication)).split())


def build_download_filename(publication: Dict[str, Any], extension: str) -> str:
    return f"{publication['slug']}.{extension}"


def default_downloadable(kind: str, formats: List[str]) -> bool:
    if kind == "fragment":
        return False
    return "markdown" in formats


def repository_visibility(site_config: Dict[str, Any] | None = None) -> str:
    """Fail safe: an unset or unknown value is treated as public."""
    site_config = site_config if site_config is not None else load_site_config()
    value = site_config.get("repository_visibility", DEFAULT_REPOSITORY_VISIBILITY)
    return value if value in REPOSITORY_VISIBILITIES else DEFAULT_REPOSITORY_VISIBILITY


def validate_site_config(site_config: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    config_label = str(site_config.get("_config_path", SITE_CONFIG_PATH))

    if not site_config.get("_exists", False):
        errors.append(f"{config_label}: site config file is missing")
        return errors

    visibility = site_config.get("repository_visibility")
    if visibility is not None and visibility not in REPOSITORY_VISIBILITIES:
        errors.append(
            f"{config_label}: repository_visibility '{visibility}' is not one of: "
            f"{', '.join(REPOSITORY_VISIBILITIES)}"
        )

    for field in SITE_CONFIG_REQUIRED_FIELDS:
        if field not in site_config:
            errors.append(f"{config_label}: missing required field '{field}'")

    if site_config.get("base_url") and not isinstance(site_config["base_url"], str):
        errors.append(f"{config_label}: base_url must be a string")
    errors.extend(validate_author_registry(site_config.get("authors", {}), config_label))
    if SITE_ASSETS_DIR.is_symlink() or any(path.is_symlink() for path in SITE_ASSETS_DIR.rglob("*")):
        errors.append(f"{config_label}: shared site/assets must not contain symlinks")
    if "contribution_url" in site_config:
        url = site_config["contribution_url"]
        if not isinstance(url, str) or not re.fullmatch(r"https?://[^/\s]+(?:/[^\s]*)?", url):
            errors.append(f"{config_label}: contribution_url must be an HTTP or HTTPS URL")

    nav_links = site_config.get("nav_links")
    if "nav_links" in site_config:
        if not isinstance(nav_links, list) or not nav_links:
            errors.append(f"{config_label}: nav_links must be a non-empty list")
        else:
            for index, link in enumerate(nav_links, start=1):
                if not isinstance(link, dict):
                    errors.append(f"{config_label}: nav_links[{index}] must be an object")
                    continue
                if not link.get("label"):
                    errors.append(f"{config_label}: nav_links[{index}] is missing 'label'")
                if not link.get("route") and not link.get("href"):
                    errors.append(f"{config_label}: nav_links[{index}] must define 'route' or 'href'")
                route = link.get("route")
                if route and normalize_route(route, "", "") != route:
                    errors.append(f"{config_label}: nav_links[{index}] route should begin and end with '/'")

    return errors


def validate_reading_paths(reading_paths: List[Dict[str, Any]], publications: List[Dict[str, Any]]) -> List[str]:
    errors: List[str] = []
    publication_ids = {publication.get("id") for publication in publications}
    id_to_manifest: Dict[str, str] = {}
    slug_to_manifest: Dict[str, str] = {}

    required_fields = ("id", "title", "slug", "description", "status", "items")
    for reading_path in reading_paths:
        manifest_label = str(reading_path["_manifest_path"].relative_to(ROOT))

        for field in required_fields:
            if field not in reading_path:
                errors.append(f"{manifest_label}: missing required field '{field}'")

        path_id = reading_path.get("id")
        if path_id:
            if not isinstance(path_id, str) or slugify(path_id) != path_id:
                errors.append(f"{manifest_label}: id '{path_id}' should use lowercase letters, numbers, and dashes only")
            other_manifest = id_to_manifest.get(path_id)
            if other_manifest:
                errors.append(f"{manifest_label}: duplicate reading path id '{path_id}' also used by {other_manifest}")
            id_to_manifest[path_id] = manifest_label

        slug = reading_path.get("slug")
        if slug:
            if not isinstance(slug, str) or slugify(slug) != slug:
                errors.append(f"{manifest_label}: slug '{slug}' should use lowercase letters, numbers, and dashes only")
            other_manifest = slug_to_manifest.get(slug)
            if other_manifest:
                errors.append(f"{manifest_label}: duplicate reading path slug '{slug}' also used by {other_manifest}")
            slug_to_manifest[slug] = manifest_label

        status = reading_path.get("status")
        if "status" not in reading_path:
            errors.append(f"{manifest_label}: missing required field 'status'")
        elif status not in SUPPORTED_STATUSES:
            expected_statuses = ", ".join(SUPPORTED_STATUSES)
            errors.append(f"{manifest_label}: invalid status '{status}' (expected one of: {expected_statuses})")

        title = reading_path.get("title")
        if "title" in reading_path and (not isinstance(title, str) or not title.strip()):
            errors.append(f"{manifest_label}: title must be a non-empty string")

        description = reading_path.get("description")
        if "description" in reading_path and (not isinstance(description, str) or not description.strip()):
            errors.append(f"{manifest_label}: description must be a non-empty string")

        tags = reading_path.get("tags", [])
        if tags and (not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags)):
            errors.append(f"{manifest_label}: tags must be a list of strings")

        items = reading_path.get("items")
        if "items" in reading_path:
            if not isinstance(items, list):
                errors.append(f"{manifest_label}: items must be a list")
            elif not items and status in PUBLIC_STATUSES:
                errors.append(f"{manifest_label}: published reading paths must have at least one item")
            else:
                seen_items: set[str] = set()
                for item_id in items:
                    if not isinstance(item_id, str):
                        errors.append(f"{manifest_label}: each item id must be a string")
                        continue
                    if item_id in seen_items:
                        errors.append(f"{manifest_label}: duplicate item id '{item_id}' in items")
                    seen_items.add(item_id)
                    if item_id not in publication_ids:
                        errors.append(f"{manifest_label}: item reference '{item_id}' does not match a known publication id")

    return errors


def validate_concepts(concepts: List[Dict[str, Any]], publications: List[Dict[str, Any]]) -> List[str]:
    errors: List[str] = []
    publication_ids = {publication.get("id") for publication in publications}
    concept_ids = {concept.get("id") for concept in concepts}
    id_to_manifest: Dict[str, str] = {}
    slug_to_manifest: Dict[str, str] = {}

    required_fields = (
        "id",
        "title",
        "slug",
        "short_definition",
        "description",
        "status",
        "related_concepts",
        "publications",
    )
    for concept in concepts:
        manifest_label = str(concept["_manifest_path"].relative_to(ROOT))

        for field in required_fields:
            if field not in concept:
                errors.append(f"{manifest_label}: missing required field '{field}'")

        concept_id = concept.get("id")
        if concept_id:
            if not isinstance(concept_id, str) or slugify(concept_id) != concept_id:
                errors.append(f"{manifest_label}: id '{concept_id}' should use lowercase letters, numbers, and dashes only")
            other_manifest = id_to_manifest.get(concept_id)
            if other_manifest:
                errors.append(f"{manifest_label}: duplicate concept id '{concept_id}' also used by {other_manifest}")
            id_to_manifest[concept_id] = manifest_label

        slug = concept.get("slug")
        if slug:
            if not isinstance(slug, str) or slugify(slug) != slug:
                errors.append(f"{manifest_label}: slug '{slug}' should use lowercase letters, numbers, and dashes only")
            other_manifest = slug_to_manifest.get(slug)
            if other_manifest:
                errors.append(f"{manifest_label}: duplicate concept slug '{slug}' also used by {other_manifest}")
            slug_to_manifest[slug] = manifest_label

        status = concept.get("status")
        if "status" not in concept:
            errors.append(f"{manifest_label}: missing required field 'status'")
        elif status not in SUPPORTED_STATUSES:
            expected_statuses = ", ".join(SUPPORTED_STATUSES)
            errors.append(f"{manifest_label}: invalid status '{status}' (expected one of: {expected_statuses})")

        for field in ("title", "short_definition", "description"):
            value = concept.get(field)
            if field in concept and (not isinstance(value, str) or not value.strip()):
                errors.append(f"{manifest_label}: {field} must be a non-empty string")

        tags = concept.get("tags", [])
        if tags and (not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags)):
            errors.append(f"{manifest_label}: tags must be a list of strings")

        related_concepts = concept.get("related_concepts", [])
        if "related_concepts" in concept:
            if not isinstance(related_concepts, list):
                errors.append(f"{manifest_label}: related_concepts must be a list")
            else:
                seen_related: set[str] = set()
                for related_id in related_concepts:
                    if not isinstance(related_id, str):
                        errors.append(f"{manifest_label}: each related concept id must be a string")
                        continue
                    if related_id in seen_related:
                        errors.append(f"{manifest_label}: duplicate related concept id '{related_id}' in related_concepts")
                    seen_related.add(related_id)
                    if related_id == concept_id:
                        errors.append(f"{manifest_label}: concept cannot reference itself in related_concepts")
                    if related_id not in concept_ids:
                        errors.append(f"{manifest_label}: related_concepts reference '{related_id}' does not match a known concept id")

        concept_publications = concept.get("publications", [])
        if "publications" in concept:
            if not isinstance(concept_publications, list):
                errors.append(f"{manifest_label}: publications must be a list")
            else:
                seen_publications: set[str] = set()
                for publication_id in concept_publications:
                    if not isinstance(publication_id, str):
                        errors.append(f"{manifest_label}: each publication id must be a string")
                        continue
                    if publication_id in seen_publications:
                        errors.append(f"{manifest_label}: duplicate publication id '{publication_id}' in publications")
                    seen_publications.add(publication_id)
                    if publication_id not in publication_ids:
                        errors.append(f"{manifest_label}: publications reference '{publication_id}' does not match a known publication id")

    return errors


ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def valid_calendar_date(value: object) -> bool:
    if not isinstance(value, str) or not ISO_DATE_PATTERN.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def isbn_is_valid(value: str) -> bool:
    """Checksum an ISBN-10 or ISBN-13.

    A wrong ISBN is worse than a missing one: it routes orders to another
    book. Missing is allowed everywhere; malformed is not.
    """
    digits = value.replace("-", "").replace(" ", "").upper()
    if len(digits) == 13:
        if not digits.isdigit():
            return False
        total = sum(int(digit) * (3 if index % 2 else 1) for index, digit in enumerate(digits))
        return total % 10 == 0
    if len(digits) == 10:
        if not digits[:9].isdigit() or digits[9] not in "0123456789X":
            return False
        total = sum(int(digit) * (10 - index) for index, digit in enumerate(digits[:9]))
        total += 10 if digits[9] == "X" else int(digits[9])
        return total % 11 == 0
    return False


def edition_url_is_valid(value: str) -> bool:
    """Absolute http(s), or a site-relative route beginning with '/'."""
    if value.startswith("/"):
        return True
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def edition_label(edition: Dict[str, Any]) -> str:
    """Human name for one edition row, e.g. 'Paperback' or 'Paperback (2nd)'."""
    explicit = edition.get("label")
    if explicit:
        return str(explicit)
    base = EDITION_FORMAT_LABELS.get(edition.get("format", ""), str(edition.get("format", "")))
    revision = edition.get("edition")
    return f"{base} ({revision})" if revision else base


def edition_key(edition: Dict[str, Any]) -> Tuple[str, str]:
    """Uniqueness key. A book may have a 1st and a 2nd paperback; not two 1sts."""
    if edition.get("id"):
        return ("id", str(edition["id"]))
    return (str(edition.get("format", "")), str(edition.get("edition", "")))


def format_price(price: Any, currency: Any) -> str:
    if not isinstance(price, (int, float)) or not isinstance(currency, str):
        return ""
    symbol = CURRENCY_SYMBOLS.get(currency)
    amount = f"{price:,.2f}"
    return f"{symbol}{amount}" if symbol else f"{amount} {currency}"


def publication_generates_format(publication: Dict[str, Any], fmt: str) -> bool:
    """True when this build can produce the file for `fmt` itself.

    An EPUB edition on a downloadable publication that already exports EPUB is
    obtainable without any external URL, so it should not be forced to invent one.
    """
    if fmt not in EDITION_GENERATED_FORMATS:
        return False
    if not publication.get("downloadable", False):
        return False
    return EDITION_GENERATED_FORMATS[fmt] in publication.get("output_formats", [])


def edition_is_public(edition: Dict[str, Any]) -> bool:
    return edition.get("status") in EDITION_PUBLIC_STATUSES


def edition_is_included(edition: Dict[str, Any]) -> bool:
    return edition_is_public(edition) or include_drafts_enabled()


def validate_print_spec(spec: Any, manifest_label: str, where: str) -> List[str]:
    errors: List[str] = []
    if not isinstance(spec, dict):
        return [f"{manifest_label}: {where}.print must be an object"]

    for key in spec:
        if key not in EDITION_PRINT_KEYS:
            errors.append(
                f"{manifest_label}: {where}.print has unsupported key '{key}' "
                f"(expected one of: {', '.join(EDITION_PRINT_KEYS)})"
            )

    for key in (
        "trim_width_in",
        "trim_height_in",
        "margin_top_in",
        "margin_bottom_in",
        "margin_outer_in",
        "margin_inner_in",
        "bleed_in",
        "spine_width_in",
    ):
        value = spec.get(key)
        if value is None:
            continue
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
            errors.append(f"{manifest_label}: {where}.print.{key} must be a non-negative number")

    has_width = spec.get("trim_width_in") is not None
    has_height = spec.get("trim_height_in") is not None
    if has_width != has_height:
        errors.append(
            f"{manifest_label}: {where}.print needs both trim_width_in and trim_height_in, or neither"
        )

    page_count = spec.get("page_count")
    if page_count is not None and (not isinstance(page_count, int) or isinstance(page_count, bool) or page_count <= 0):
        errors.append(f"{manifest_label}: {where}.print.page_count must be a positive integer")

    color = spec.get("color")
    if color is not None and color not in EDITION_PRINT_COLORS:
        errors.append(
            f"{manifest_label}: {where}.print.color '{color}' is not one of: {', '.join(EDITION_PRINT_COLORS)}"
        )

    binding = spec.get("binding")
    if binding is not None and binding not in EDITION_PRINT_BINDINGS:
        errors.append(
            f"{manifest_label}: {where}.print.binding '{binding}' is not one of: {', '.join(EDITION_PRINT_BINDINGS)}"
        )

    fonts_embedded = spec.get("fonts_embedded")
    if fonts_embedded is not None and not isinstance(fonts_embedded, bool):
        errors.append(f"{manifest_label}: {where}.print.fonts_embedded must be true or false")

    # A spine width is a printer's number, derived from page count, paper caliper
    # and binding. Carrying one without saying where it came from is how a stale
    # measurement survives a reprint and ruins a cover.
    if spec.get("spine_width_in") is not None and not spec.get("spine_source"):
        errors.append(
            f"{manifest_label}: {where}.print.spine_width_in requires spine_source "
            f"naming the printer template or caliper measurement it came from"
        )

    for key in ("paper", "pdf_profile", "spine_source", "interior_artifact", "preflight_report"):
        value = spec.get(key)
        if value is not None and not isinstance(value, str):
            errors.append(f"{manifest_label}: {where}.print.{key} must be a string")

    return errors


def validate_editions(publication: Dict[str, Any], manifest_label: str) -> List[str]:
    editions = publication.get("editions")
    if editions is None:
        return []

    errors: List[str] = []
    if not isinstance(editions, list):
        return [f"{manifest_label}: editions must be a list when provided"]

    seen: set[Tuple[str, str]] = set()
    for index, edition in enumerate(editions):
        where = f"editions[{index}]"
        if not isinstance(edition, dict):
            errors.append(f"{manifest_label}: {where} must be an object")
            continue

        for key in edition:
            if key not in EDITION_KEYS:
                errors.append(
                    f"{manifest_label}: {where} has unsupported key '{key}' "
                    f"(expected one of: {', '.join(EDITION_KEYS)})"
                )

        fmt = edition.get("format")
        if fmt not in EDITION_FORMATS:
            errors.append(
                f"{manifest_label}: {where}.format '{fmt}' is not one of: {', '.join(EDITION_FORMATS)}"
            )

        status = edition.get("status")
        if status not in EDITION_STATUSES:
            errors.append(
                f"{manifest_label}: {where}.status '{status}' is not one of: {', '.join(EDITION_STATUSES)}"
            )

        key = edition_key(edition)
        if key in seen:
            label = key[1] or "unlabelled"
            errors.append(f"{manifest_label}: {where} duplicates edition '{key[0]}' ({label})")
        seen.add(key)

        isbn = edition.get("isbn")
        if isbn is not None:
            if not isinstance(isbn, str) or not isbn_is_valid(isbn):
                errors.append(f"{manifest_label}: {where}.isbn '{isbn}' is not a valid ISBN-10 or ISBN-13")

        price = edition.get("price")
        currency = edition.get("currency")
        if price is not None and (not isinstance(price, (int, float)) or isinstance(price, bool) or price < 0):
            errors.append(f"{manifest_label}: {where}.price must be a non-negative number")
        if (price is None) != (currency is None):
            errors.append(
                f"{manifest_label}: {where} needs both price and currency, or neither "
                f"(a number without a currency is not a price)"
            )
        if currency is not None and (not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency)):
            errors.append(f"{manifest_label}: {where}.currency '{currency}' must be a 3-letter ISO 4217 code")

        publication_date = edition.get("publication_date")
        if publication_date is not None and (
            not isinstance(publication_date, str) or not ISO_DATE_PATTERN.match(publication_date)
        ):
            errors.append(f"{manifest_label}: {where}.publication_date must be an ISO date (YYYY-MM-DD)")

        for url_key in EDITION_URL_KEYS:
            value = edition.get(url_key)
            if value is None:
                continue
            if not isinstance(value, str) or not edition_url_is_valid(value):
                errors.append(
                    f"{manifest_label}: {where}.{url_key} must be an absolute http(s) URL "
                    f"or a site-relative route beginning with '/'"
                )

        edition_id = edition.get("id")
        if edition_id is not None and (not isinstance(edition_id, str) or slugify(edition_id) != edition_id):
            errors.append(f"{manifest_label}: {where}.id '{edition_id}' must be lowercase letters, numbers, and dashes")

        for text_key in (
            "label",
            "edition",
            "publisher",
            "imprint",
            "distributor",
            "cover_asset",
            "artifact",
            "external_id",
            "territory",
            "note",
        ):
            value = edition.get(text_key)
            if value is not None and not isinstance(value, str):
                errors.append(f"{manifest_label}: {where}.{text_key} must be a string")

        if "print" in edition:
            if fmt not in EDITION_PRINT_FORMATS:
                errors.append(
                    f"{manifest_label}: {where}.print applies only to "
                    f"{' and '.join(EDITION_PRINT_FORMATS)} editions, not '{fmt}'"
                )
            errors.extend(validate_print_spec(edition["print"], manifest_label, where))

        # Edition state is distinct from publication state, but it cannot
        # contradict it. A work that is not published has not released an
        # edition, whatever proof artifacts exist in a writing workspace. Stage
        # forthcoming editions as 'planned' or 'in-production' instead.
        if status in EDITION_LINKABLE_STATUSES and publication.get("status") not in PUBLIC_STATUSES:
            errors.append(
                f"{manifest_label}: {where} is '{status}' but the publication is "
                f"'{publication.get('status')}', not published; an unreleased publication "
                f"has no released editions (use 'planned' or 'in-production')"
            )

        # The anti-fabrication rule. Advertising an available edition the reader
        # cannot reach is worse than not listing it at all.
        if status in EDITION_OBTAINABLE_STATUSES and fmt != "web":
            reachable = any(edition.get(url_key) for url_key in EDITION_URL_KEYS)
            reachable = reachable or bool(edition.get("artifact"))
            reachable = reachable or publication_generates_format(publication, str(fmt))
            if not reachable:
                errors.append(
                    f"{manifest_label}: {where} is marked available but has no direct_url, "
                    f"retailer_url, artifact, or generated download to reach it"
                )

    return errors


def build_edition_contexts(publication: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Render-ready editions for the current build's visibility mode."""
    editions = publication.get("editions")
    if not isinstance(editions, list):
        return []

    contexts: List[Dict[str, Any]] = []
    for edition in editions:
        if not isinstance(edition, dict) or not edition_is_included(edition):
            continue
        fmt = str(edition.get("format", ""))
        status = str(edition.get("status", ""))
        # Direct sale wins over the retailer when both exist.
        href = next((edition[key] for key in EDITION_URL_KEYS if edition.get(key)), None)
        if status not in EDITION_LINKABLE_STATUSES:
            href = None
        contexts.append(
            {
                **edition,
                "label": edition_label(edition),
                "format_label": EDITION_FORMAT_LABELS.get(fmt, fmt),
                "action_label": EDITION_ACTION_LABELS.get(fmt, "Get this edition"),
                "status_label": EDITION_STATUS_LABELS.get(status, status),
                "href": href,
                "is_external": bool(href and not str(href).startswith("/")),
                "is_direct": bool(edition.get("direct_url")),
                "price_display": format_price(edition.get("price"), edition.get("currency")),
                "is_obtainable": status in EDITION_OBTAINABLE_STATUSES,
                "is_public": edition_is_public(edition),
                "is_generated": publication_generates_format(publication, fmt),
                "generated_format": EDITION_GENERATED_FORMATS.get(fmt),
                "print_spec": edition.get("print") or {},
            }
        )
    return contexts


def validate_publications(
    publications: List[Dict[str, Any]],
    site_config: Dict[str, Any] | None = None,
    reading_paths: List[Dict[str, Any]] | None = None,
    concepts: List[Dict[str, Any]] | None = None,
) -> List[str]:
    schema = load_schema()
    required = schema.get("required", [])
    site_config = site_config or load_site_config()
    errors = validate_site_config(site_config)

    id_to_publication: Dict[str, Dict[str, Any]] = {}
    id_to_manifest: Dict[str, str] = {}
    route_owners = {
        route: "the site"
        for route in {
            "/", "/about/", "/search/", "/writing/", "/paths/", "/concepts/", "/contribute/",
            *(f"/{section}/" for section in KIND_TO_SECTION.values()),
        }
    }
    slug_to_id: Dict[str, str] = {}

    def claim_route(route: str, owner: str) -> None:
        if route in route_owners:
            errors.append(f"{owner}: web route '{route}' already used by {route_owners[route]}")
        else:
            route_owners[route] = owner

    for entry in [*(reading_paths or []), *(concepts or [])]:
        claim_route(entry["_route"], str(entry["_manifest_path"].relative_to(ROOT)))

    for publication in publications:
        manifest_label = str(publication["_manifest_path"].relative_to(ROOT))
        publication_id = str(publication.get("id", manifest_label))

        for field in required:
            if field not in publication and field != "status":
                errors.append(f"{manifest_label}: missing required field '{field}'")

        kind = publication.get("kind")
        if kind not in SUPPORTED_KINDS:
            errors.append(
                f"{manifest_label}: invalid kind '{kind}' (expected one of: {', '.join(SUPPORTED_KINDS)})"
            )
        errors.extend(validate_byline(publication, site_config.get("authors", {}), manifest_label))
        if "form" in publication and not text_value(publication["form"]):
            errors.append(f"{manifest_label}: form must be nonempty text")
        for field in ("artwork", "social_image"):
            if field in publication:
                label = f"{manifest_label}: {field}"
                image_errors = validate_image(publication[field], SITE_ARTWORK_DIR, label, social=field == "social_image")
                errors.extend(image_errors)
                if not image_errors:
                    try:
                        read_artwork_license(ARTWORK_PROVENANCE_DIR, publication[field]["src"])
                    except ValueError as exc:
                        errors.append(f"{label}: {exc}")
        for field in ("created", "date", "updated"):
            value = publication.get(field)
            if value is not None and not valid_calendar_date(value):
                errors.append(f"{manifest_label}: {field} must be a calendar date in YYYY-MM-DD format")

        slug = publication.get("slug")
        if slug and slugify(slug) != slug:
            errors.append(f"{manifest_label}: slug '{slug}' should use lowercase letters, numbers, and dashes only")

        publication_id_value = publication.get("id")
        if publication_id_value:
            other_manifest = id_to_manifest.get(publication_id_value)
            if other_manifest:
                errors.append(
                    f"{manifest_label}: duplicate publication id '{publication_id_value}' also used by {other_manifest}"
                )
            id_to_manifest[publication_id_value] = manifest_label
            id_to_publication[publication_id_value] = publication

        if slug:
            other_slug_owner = slug_to_id.get(slug)
            if other_slug_owner and other_slug_owner != publication_id:
                errors.append(f"{manifest_label}: duplicate slug '{slug}' already used by {other_slug_owner}")
            slug_to_id[slug] = publication_id

        route = publication["_route"]
        if not re.fullmatch(r"/(?:[a-z0-9-]+/)+", route) or route.startswith(("/assets/", "/downloads/", "/authors/")):
            errors.append(f"{manifest_label}: invalid or reserved web route '{route}'")
        else:
            claim_route(route, manifest_label)
        if publication.get("web_route") and route != publication["web_route"]:
            errors.append(f"{manifest_label}: web_route should begin and end with '/'")

        output_formats = publication.get("output_formats", [])
        if not isinstance(output_formats, list) or not output_formats:
            errors.append(f"{manifest_label}: output_formats must be a non-empty list")
        else:
            for fmt in output_formats:
                if fmt not in SUPPORTED_OUTPUT_FORMATS:
                    errors.append(
                        f"{manifest_label}: unsupported output format '{fmt}' (expected one of: {', '.join(SUPPORTED_OUTPUT_FORMATS)})"
                    )

        tags = publication.get("tags", [])
        if tags and (not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags)):
            errors.append(f"{manifest_label}: tags must be a list of strings")

        relationships = publication.get("relationships")
        if relationships is not None:
            if not isinstance(relationships, dict):
                errors.append(f"{manifest_label}: relationships must be an object")
            else:
                for relationship_key, relationship_value in relationships.items():
                    if relationship_key not in PUBLICATION_RELATIONSHIP_KEYS:
                        expected_keys = ", ".join(PUBLICATION_RELATIONSHIP_KEYS)
                        errors.append(
                            f"{manifest_label}: unsupported relationship key '{relationship_key}' "
                            f"(expected one of: {expected_keys})"
                        )
                        continue
                    if not isinstance(relationship_value, list):
                        errors.append(f"{manifest_label}: relationships.{relationship_key} must be a list")
                    elif not all(isinstance(item, str) for item in relationship_value):
                        errors.append(f"{manifest_label}: relationships.{relationship_key} must contain publication id strings")

        errors.extend(validate_editions(publication, manifest_label))

        temperature = publication.get("temperature")
        if temperature is not None and temperature not in TEMPERATURES:
            errors.append(
                f"{manifest_label}: temperature '{temperature}' is not one of: {', '.join(TEMPERATURES)}"
            )

        target_words = publication.get("target_words")
        if target_words is not None and (
            not isinstance(target_words, (int, float)) or isinstance(target_words, bool) or target_words < 0
        ):
            errors.append(f"{manifest_label}: target_words must be a non-negative number")

        for control_field in ("rights", "provenance"):
            if control_field in publication:
                errors.append(
                    f"{manifest_label}: '{control_field}' is publication-control information and belongs "
                    f"in provenance/{publication.get('slug', 'SLUG')}.json, not in the publication manifest"
                )

        if not publication.get("source") and not publication.get("sources"):
            errors.append(f"{manifest_label}: at least one of 'source' or 'sources' is required")

        try:
            resolved_sources = resolve_source_paths(publication)
        except (ValueError, OSError, RuntimeError) as exc:
            errors.append(f"{manifest_label}: could not resolve sources ({exc})")
            resolved_sources = []

        if not resolved_sources:
            errors.append(f"{manifest_label}: no Markdown source files were resolved")
        elif not all(path.suffix.lower() == ".md" for path in resolved_sources):
            errors.append(f"{manifest_label}: all resolved sources must be Markdown files")
        else:
            for source_path in resolved_sources:
                try:
                    markdown_source = source_path.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    errors.append(f"{manifest_label}: cannot read Markdown source '{source_path.relative_to(ROOT)}'")
                    continue
                errors.extend(validate_margin_notes(markdown_source, manifest_label))
                if len(resolved_sources) > 1:
                    section = section_route_segment(source_display_path(publication, source_path))
                    claim_route(extend_route(route, section), f"{manifest_label} section {section}")

        members = publication.get("members")
        if members is not None:
            if publication.get("kind") not in {"series", "collection"}:
                errors.append(f"{manifest_label}: only series and collection manifests may define members")
            elif not isinstance(members, list):
                errors.append(f"{manifest_label}: members must be a list when provided")
            else:
                seen_members: set[str] = set()
                for member_id in members:
                    if not isinstance(member_id, str):
                        errors.append(f"{manifest_label}: each member id must be a string")
                        continue
                    if member_id == publication_id_value:
                        errors.append(f"{manifest_label}: a publication cannot include itself as a member")
                    if member_id in seen_members:
                        errors.append(f"{manifest_label}: duplicate member id '{member_id}' in members")
                    seen_members.add(member_id)

    for publication in publications:
        manifest_label = str(publication["_manifest_path"].relative_to(ROOT))
        publication_id = str(publication.get("id", manifest_label))

        members = publication.get("members", [])
        if isinstance(members, list):
            for member_id in members:
                member = id_to_publication.get(member_id)
                if not member:
                    errors.append(f"{manifest_label}: member reference '{member_id}' does not match a known publication id")

        for relation_kind in RELATIONSHIP_KINDS:
            parent_id = publication.get(relation_kind)
            if not parent_id:
                continue
            parent = id_to_publication.get(parent_id)
            if not parent:
                errors.append(f"{manifest_label}: {relation_kind} reference '{parent_id}' does not match a known publication id")
                continue
            if parent.get("kind") != relation_kind:
                errors.append(
                    f"{manifest_label}: {relation_kind} reference '{parent_id}' points to a {parent.get('kind')} manifest"
                )
            if parent_id == publication_id:
                errors.append(f"{manifest_label}: a publication cannot reference itself as its own {relation_kind}")

        relationships = publication.get("relationships")
        if isinstance(relationships, dict):
            for relationship_key, relationship_value in relationships.items():
                if relationship_key not in PUBLICATION_RELATIONSHIP_KEYS or not isinstance(relationship_value, list):
                    continue
                seen_related_publications: set[str] = set()
                for related_publication_id in relationship_value:
                    if not isinstance(related_publication_id, str):
                        continue
                    if related_publication_id == publication_id:
                        errors.append(
                            f"{manifest_label}: relationships.{relationship_key} cannot reference itself "
                            f"('{related_publication_id}')"
                        )
                    if related_publication_id in seen_related_publications:
                        errors.append(
                            f"{manifest_label}: duplicate relationships.{relationship_key} reference "
                            f"'{related_publication_id}'"
                        )
                    seen_related_publications.add(related_publication_id)
                    if related_publication_id not in id_to_publication:
                        errors.append(
                            f"{manifest_label}: relationships.{relationship_key} reference "
                            f"'{related_publication_id}' does not match a known publication id"
                        )

        status = publication.get("status")
        if "status" not in publication:
            errors.append(f"{manifest_label}: missing required field 'status'")
        elif status not in SUPPORTED_STATUSES:
            expected_statuses = ", ".join(SUPPORTED_STATUSES)
            errors.append(
                f"{manifest_label}: invalid status '{status}' (expected one of: {expected_statuses})"
            )

    if reading_paths is not None:
        errors.extend(validate_reading_paths(reading_paths, publications))
    if concepts is not None:
        errors.extend(validate_concepts(concepts, publications))

    return errors


def sort_publications(publications: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(
        publications,
        key=lambda item: (
            item.get("date") or "",
            item.get("updated") or "",
            -float(item.get("order", 0)),
            item.get("title", ""),
        ),
        reverse=True,
    )


def build_publication_context(publication: Dict[str, Any]) -> Dict[str, Any]:
    markdown_body = assemble_markdown(publication)
    sections = resolve_sections(publication)
    multi_file = len(sections) > 1
    single_file_body = remove_first_h1(markdown_body) if extract_heading(markdown_body) else markdown_body
    narrative, margin_notes = apply_margin_notes(single_file_body)
    body_html, headings = render_manuscript(narrative, verse=publication["kind"] == "poem") if not multi_file else ("", [])
    word_count = len(strip_markdown(markdown_body).split())
    return {
        **publication,
        "body_markdown": markdown_body,
        "body_html": body_html,
        "headings": headings,
        "excerpt": render_excerpt(markdown_body),
        "word_count": word_count,
        "status_label": status_label(publication.get("status", "")),
        "is_public": publication_is_public(publication),
        "sections": sections,
        "section_count": len(sections),
        "multi_file": multi_file,
        "toc": [{"anchor": section["anchor"], "title": section["title"]} for section in sections] if multi_file else [],
        "temperature": publication.get("temperature") or DEFAULT_TEMPERATURE,
        "margin_notes": margin_notes,
        "neighbours": [],
        "relation_lines": [],
        "ghosts": [],
        "thought_scale": (
            "short" if word_count < 30
            else "medium" if word_count < 90
            else "long"
        ),
        "editions": build_edition_contexts(publication),
        "downloads": [],
        "member_publications": [],
        "series_memberships": [],
        "collection_memberships": [],
        "relationship_groups": [],
        "inverse_relationship_groups": [],
    }


def dedupe_publications(publications: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: set[str] = set()
    ordered: List[Dict[str, Any]] = []
    for publication in publications:
        publication_id = publication["id"]
        if publication_id not in seen:
            ordered.append(publication)
            seen.add(publication_id)
    return ordered


def build_publication_contexts(publications: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    contexts = [build_publication_context(publication) for publication in publications]
    by_id = {context["id"]: context for context in contexts}

    for context in contexts:
        parent_members = context.get("members", [])
        if context["kind"] in {"series", "collection"} and isinstance(parent_members, list):
            for member_id in parent_members:
                member = by_id.get(member_id)
                if not member:
                    continue
                context["member_publications"].append(member)
                if context["kind"] == "series":
                    member["series_memberships"].append(context)
                else:
                    member["collection_memberships"].append(context)

    for context in contexts:
        for relation_kind in RELATIONSHIP_KINDS:
            parent_id = context.get(relation_kind)
            if not parent_id:
                continue
            parent = by_id.get(parent_id)
            if not parent:
                continue
            parent["member_publications"].append(context)
            if relation_kind == "series":
                context["series_memberships"].append(parent)
            else:
                context["collection_memberships"].append(parent)

    for context in contexts:
        context["member_publications"] = dedupe_publications(context["member_publications"])
        context["series_memberships"] = dedupe_publications(context["series_memberships"])
        context["collection_memberships"] = dedupe_publications(context["collection_memberships"])

    return contexts


def find_publication(publication_id: str, publications: List[Dict[str, Any]]) -> Dict[str, Any]:
    for publication in publications:
        if publication.get("id") == publication_id:
            return publication
    raise KeyError(f"Unknown publication id: {publication_id}")


def pandoc_available() -> bool:
    return shutil.which("pandoc") is not None


def pandoc_defaults_path(kind: str) -> Path | None:
    candidate = SITE_PANDOC_DEFAULTS_DIR / f"{kind}.yaml"
    if candidate.exists():
        return candidate
    return None


def pandoc_metadata_args(publication: Dict[str, Any], site_config: Dict[str, Any] | None) -> List[str]:
    byline = resolve_byline(publication, (site_config or load_site_config()).get("authors", {}))
    metadata: Dict[str, str] = {
        "title": publication["title"],
        "author": ", ".join(author["name"] for author in byline),
        "description": publication.get("description", ""),
    }
    if publication.get("subtitle"):
        metadata["subtitle"] = publication["subtitle"]
    if publication.get("date"):
        metadata["date"] = publication["date"]
    if publication.get("updated"):
        metadata["updated"] = publication["updated"]
    if publication.get("tags"):
        metadata["keywords"] = ", ".join(publication["tags"])
    if site_config and site_config.get("language"):
        metadata["lang"] = site_config["language"]

    args: List[str] = []
    for key, value in metadata.items():
        if value:
            args.extend(["--metadata", f"{key}={value}"])
    return args


def copy_source_markdown(publication: Dict[str, Any], destination_root: Path) -> List[Path]:
    copied: List[Path] = []
    bundle_root = destination_root / "source" / publication["slug"]
    root = source_root(publication)

    for source_path in resolve_source_paths(publication):
        if root and root.exists() and root.is_dir():
            relative_name = source_path.relative_to(root)
        else:
            relative_name = Path(source_path.name)
        destination = bundle_root / relative_name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination)
        copied.append(destination)
    return copied


def export_publication_downloads(
    publication: Dict[str, Any],
    site_root: Path,
    site_config: Dict[str, Any] | None = None,
) -> Tuple[List[Dict[str, str]], List[str]]:
    if not publication.get("downloadable", False):
        return [], []

    warnings: List[str] = []
    links: List[Dict[str, str]] = []
    downloads_dir = site_root / "downloads" / publication["_section"]
    downloads_dir.mkdir(parents=True, exist_ok=True)

    markdown_output = downloads_dir / build_download_filename(publication, "md")
    markdown_output.write_text(assemble_markdown(publication), encoding="utf-8")
    pandoc_input = downloads_dir / f"{publication['slug']}.pandoc.md"
    pandoc_input.write_text(assemble_pandoc_markdown(publication), encoding="utf-8")
    copy_source_markdown(publication, site_root / "downloads")
    links.append(
        {
            "label": "Markdown",
            "filename": markdown_output.name,
            "href": f"downloads/{publication['_section']}/{markdown_output.name}",
        }
    )

    requested = [fmt for fmt in publication.get("output_formats", []) if fmt in PANDOC_OUTPUT_FORMATS]
    if not requested:
        if pandoc_input.exists():
            pandoc_input.unlink()
        return links, warnings

    if not pandoc_available():
        warnings.append(f"{publication['id']}: pandoc is not available, skipped {', '.join(requested)} export")
        if pandoc_input.exists():
            pandoc_input.unlink()
        return links, warnings

    for fmt in requested:
        output_path = downloads_dir / build_download_filename(publication, fmt)
        defaults_path = pandoc_defaults_path(publication["kind"])
        command = [
            "pandoc",
            str(pandoc_input),
        ]
        if defaults_path:
            command.extend(["--defaults", str(defaults_path)])
        else:
            command.extend(["--from", "markdown", "--standalone"])
        command.extend(
            [
            "--output",
            str(output_path),
            ]
        )
        command.extend(pandoc_metadata_args(publication, site_config))
        if fmt == "pdf":
            command.extend(["--pdf-engine=xelatex", "-V", "mainfont=DejaVu Serif"])
        try:
            result = subprocess.run(command, capture_output=True, text=True, check=False)
        except OSError as exc:
            warnings.append(f"{publication['id']}: failed to invoke pandoc for {fmt} ({exc})")
            continue
        if result.returncode != 0:
            detail = result.stderr.strip() or result.stdout.strip() or "unknown pandoc error"
            warnings.append(f"{publication['id']}: pandoc could not create {fmt} ({detail})")
            continue
        links.append(
            {
                "label": fmt.upper(),
                "filename": output_path.name,
                "href": f"downloads/{publication['_section']}/{output_path.name}",
            }
        )

    if pandoc_input.exists():
        pandoc_input.unlink()

    return links, warnings


def print_errors(errors: List[str]) -> None:
    for error in errors:
        print(f"- {error}", file=sys.stderr)
