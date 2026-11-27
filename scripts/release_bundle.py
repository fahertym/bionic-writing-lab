"""Reading and reconciling release bundles handed over by a writing workspace.

A *writing workspace* owns the work: drafting, revision, rights, source order,
and the decision that something is finished. A *publishing layer* owns the
catalogue: routes, descriptions, relationships, reading paths, editions, and the
site. A release bundle is the interface between them, and it is a copied
directory -- not a submodule, not an import path, not a remote read. Either
repository can be renamed, moved, or deleted without breaking the other.

This module knows the bundle format and the reconcile rules. It deliberately
knows nothing about any particular writing project. See docs/release-bundles.md.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from publication_lib import (
    FOLDER_KINDS,
    KIND_TO_SECTION,
    PUBLIC_STATUSES,
    ROOT,
    SINGLE_FILE_KINDS,
    SUPPORTED_KINDS,
    SUPPORTED_OUTPUT_FORMATS,
    SUPPORTED_STATUSES,
    slugify,
)

BUNDLE_MANIFEST_NAME = "publication.json"
BUNDLE_PROVENANCE_NAME = "provenance.json"
BUNDLE_CONTENT_DIR = "content"

# Provenance is publication-control information, not catalogue metadata. It
# lives beside the catalogue rather than inside it, so the site build cannot
# render it by accident: build_site.py never reads this directory.
PROVENANCE_DIR = ROOT / "provenance"

# A bundle that cannot answer "where did this come from and is it current?"
# is not a handoff, it is a pile of files.
REQUIRED_PROVENANCE_FIELDS = (
    "source_repo",
    "source_publication_id",
    "source_commit",
    "generated_at",
)

# Fields the writing workspace owns. A re-ingest overwrites these, because the
# work changed and the catalogue's copy is now stale.
WRITER_OWNED_FIELDS = (
    "id",
    "kind",
    "slug",
    "title",
    "subtitle",
    "author",
    "source",
    "sources",
    "output_formats",
    "downloadable",
)

# Fields the publishing layer owns. A re-ingest must never overwrite these:
# they are the catalogue work, and a bundle cannot know about them. This list
# is the whole reason ingest_release.py exists instead of a plain file copy.
#
# target_words is here deliberately. It is not in the publication schema, but
# scripts/stats.py reads it and a live manifest carries it, so dropping it as
# "not a real field" would silently break a working tool. Schema drift handled
# rather than ignored: it is now declared in schema/publication.schema.json.
PUBLISHER_OWNED_FIELDS = (
    "description",
    "tags",
    "order",
    "date",
    "updated",
    "relationships",
    "cover",
    "artwork",
    "social_image",
    "author_ids",
    "form",
    "collection",
    "series",
    "members",
    "editions",
    "target_words",
    "web_route",
)

# The receiving gate. A bundle may assert that its writing workspace considers
# the work releaseable; that is necessary but not sufficient. Publishing is a
# decision made here, by a person, so an ingest can never reach a public status
# on its own. Ingesting is loading the dock, not opening the doors.
INGEST_MAX_STATUS = "review"


class BundleError(Exception):
    """The bundle is not usable. Raised before anything is written."""


def find_bundle_root(source: Path) -> Path:
    """Accept either the package directory or a parent holding exactly one."""
    source = source.expanduser().resolve()
    if not source.exists():
        raise BundleError(f"bundle path does not exist: {source}")
    if not source.is_dir():
        raise BundleError(f"bundle path is not a directory: {source}")
    if (source / BUNDLE_MANIFEST_NAME).is_file():
        return source

    candidates = sorted(
        child for child in source.iterdir()
        if child.is_dir() and (child / BUNDLE_MANIFEST_NAME).is_file()
    )
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise BundleError(
            f"no {BUNDLE_MANIFEST_NAME} found in {source} or any immediate subdirectory"
        )
    names = ", ".join(child.name for child in candidates)
    raise BundleError(f"{source} holds several bundles ({names}); pass the one you mean")


def _check_relative(entry: str, label: str) -> Path:
    """Reject anything that could write outside the publication's content root."""
    candidate = Path(entry)
    if candidate.is_absolute() or entry.startswith("/") or (len(entry) > 1 and entry[1] == ":"):
        raise BundleError(f"{label}: absolute paths are not allowed: {entry}")
    parts = candidate.parts
    if not parts:
        raise BundleError(f"{label}: empty source path")
    if ".." in parts:
        raise BundleError(f"{label}: source paths may not traverse upward: {entry}")
    return candidate


def _load_json_object(path: Path) -> Dict[str, Any]:
    if path.is_symlink():
        raise BundleError(f"{path.name}: symlinks are not allowed")
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BundleError(f"{path}: is not valid JSON ({exc})") from exc
    if not isinstance(loaded, dict):
        raise BundleError(f"{path}: must contain a JSON object")
    return loaded


def read_bundle(source: Path) -> Dict[str, Any]:
    """Parse and check a bundle. Raises BundleError rather than half-reading one."""
    root = find_bundle_root(source)
    manifest_path = root / BUNDLE_MANIFEST_NAME
    manifest = _load_json_object(manifest_path)

    provenance_path = root / BUNDLE_PROVENANCE_NAME
    if not provenance_path.is_file():
        raise BundleError(
            f"{root}: bundle has no {BUNDLE_PROVENANCE_NAME}; without it the catalogue cannot "
            f"answer where this text came from or whether it is current"
        )
    provenance = _load_json_object(provenance_path)
    missing_provenance = [field for field in REQUIRED_PROVENANCE_FIELDS if not provenance.get(field)]
    if missing_provenance:
        raise BundleError(
            f"{provenance_path}: missing required provenance field(s): {', '.join(missing_provenance)}"
        )
    lifecycle = provenance.get("lifecycle")
    if not isinstance(lifecycle, dict) or type(lifecycle.get("releaseable")) is not bool:
        raise BundleError(f"{provenance_path.name}: lifecycle.releaseable must be true or false")
    releaseable = lifecycle["releaseable"]

    notes: List[str] = []

    for field in ("id", "title", "kind", "slug", "status"):
        if not manifest.get(field):
            raise BundleError(f"{manifest_path}: missing required field '{field}'")

    kind = manifest["kind"]
    if kind not in SUPPORTED_KINDS:
        raise BundleError(
            f"{manifest_path}: kind '{kind}' is not one of: {', '.join(SUPPORTED_KINDS)}"
        )

    slug = manifest["slug"]
    if not isinstance(slug, str) or slugify(slug) != slug:
        raise BundleError(f"{manifest_path}: slug '{slug}' must be lowercase letters, numbers, and dashes")

    publication_id = manifest["id"]
    if not isinstance(publication_id, str) or slugify(publication_id) != publication_id:
        raise BundleError(f"{manifest_path}: id '{publication_id}' must be lowercase letters, numbers, and dashes")

    status = manifest["status"]
    if status not in SUPPORTED_STATUSES:
        raise BundleError(
            f"{manifest_path}: status '{status}' is not one of: {', '.join(SUPPORTED_STATUSES)}"
        )
    if status in PUBLIC_STATUSES and not releaseable:
        raise BundleError("a published bundle must declare lifecycle.releaseable: true")

    formats = manifest.get("output_formats") or []
    if not isinstance(formats, list) or not formats:
        raise BundleError(f"{manifest_path}: output_formats must be a non-empty list")
    for fmt in formats:
        if fmt not in SUPPORTED_OUTPUT_FORMATS:
            raise BundleError(
                f"{manifest_path}: unsupported output format '{fmt}' "
                f"(expected one of: {', '.join(SUPPORTED_OUTPUT_FORMATS)})"
            )

    content_root = root / BUNDLE_CONTENT_DIR
    if content_root.is_symlink():
        raise BundleError(f"{BUNDLE_CONTENT_DIR}/ must not be a symlink")
    if not content_root.is_dir():
        raise BundleError(f"{root}: bundle has no {BUNDLE_CONTENT_DIR}/ directory")

    entries = list(content_root.rglob("*"))
    if any(path.is_symlink() for path in entries):
        raise BundleError(f"{BUNDLE_CONTENT_DIR}/ must not contain symlinks")
    present = sorted(
        path.relative_to(content_root).as_posix()
        for path in entries
        if path.is_file()
    )
    markdown_present = [name for name in present if name.lower().endswith(".md")]
    skipped = [name for name in present if not name.lower().endswith(".md")]
    if not markdown_present:
        raise BundleError(f"{content_root}: contains no Markdown files")

    declared = manifest.get("sources")
    if declared is not None:
        if not isinstance(declared, list) or not all(isinstance(item, str) for item in declared):
            raise BundleError(f"{manifest_path}: sources must be a list of strings")
        seen: set[str] = set()
        ordered: List[str] = []
        available = set(markdown_present)
        for entry in declared:
            _check_relative(entry, str(manifest_path))
            if entry in seen:
                raise BundleError(f"{manifest_path}: duplicate source path '{entry}'")
            seen.add(entry)
            if entry not in available:
                raise BundleError(
                    f"{manifest_path}: sources names '{entry}', which is not in {BUNDLE_CONTENT_DIR}/"
                )
            ordered.append(entry)
        undeclared = [name for name in markdown_present if name not in seen]
        if undeclared:
            notes.append(
                f"bundle carries {len(undeclared)} Markdown file(s) not named in sources; "
                f"they will not become part of the publication: {', '.join(undeclared)}"
            )
    else:
        # Order is the one thing a publisher must not guess. With no declared
        # order, only a single file is unambiguous.
        if len(markdown_present) > 1:
            raise BundleError(
                f"{manifest_path}: bundle has {len(markdown_present)} Markdown files but declares no "
                f"'sources' order; a publisher must not invent reading order"
            )
        ordered = markdown_present

    if kind in SINGLE_FILE_KINDS and len(ordered) != 1:
        raise BundleError(
            f"{manifest_path}: kind '{kind}' takes exactly one Markdown file; bundle declares {len(ordered)}"
        )
    if kind in FOLDER_KINDS and not ordered:
        raise BundleError(f"{manifest_path}: kind '{kind}' needs at least one source")

    if skipped:
        notes.append(f"ignored {len(skipped)} non-Markdown file(s) in the bundle: {', '.join(skipped)}")

    return {
        "root": root,
        "manifest": manifest,
        "provenance": provenance,
        "content_root": content_root,
        "sources": ordered,
        "skipped": skipped,
        "notes": notes,
        "content_sha256": content_digest(content_root, ordered),
        "releaseable": releaseable,
    }


def content_digest(content_root: Path, sources: List[str]) -> str:
    """One hash over path-and-bytes, so 'is this the same text?' is answerable."""
    digest = hashlib.sha256()
    for name in sources:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update((content_root / name).read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def clamp_status(bundle_status: str, allow_publish: bool) -> Tuple[str, str | None]:
    """Apply the receiving gate. Returns (status, note-if-clamped).

    Two independent systems and one human action have to agree before anything
    becomes public: the writing workspace's own release gate decides what status
    the bundle may even assert, and --allow-publish is the person here saying
    yes. Neither alone is enough.
    """
    if bundle_status not in SUPPORTED_STATUSES:
        return INGEST_MAX_STATUS, f"unknown bundle status '{bundle_status}' held at '{INGEST_MAX_STATUS}'"
    if bundle_status in PUBLIC_STATUSES and not allow_publish:
        return (
            INGEST_MAX_STATUS,
            f"the bundle asserts '{bundle_status}'; held at '{INGEST_MAX_STATUS}' "
            f"because --allow-publish was not given",
        )
    return bundle_status, None


def target_manifest_paths(slug: str) -> Tuple[Path, Path]:
    """The live manifest path, and the parked one that may hold catalogue work."""
    return ROOT / "publications" / f"{slug}.json", ROOT / "publications" / f"{slug}.json.pending"


def provenance_record_path(slug: str) -> Path:
    return PROVENANCE_DIR / f"{slug}.json"


def existing_manifest(slug: str) -> Tuple[Dict[str, Any], Path | None]:
    """Whichever manifest already holds publisher-owned fields for this slug.

    The live manifest wins. A parked `.json.pending` is the fallback, because
    that is where a hand-written catalogue entry waits for its content to
    arrive -- and it is invisible to the `*.json` glob, so the ordinary
    refuse-to-overwrite check never sees it.
    """
    live, pending = target_manifest_paths(slug)
    for candidate in (live, pending):
        if candidate.is_file():
            return _load_json_object(candidate), candidate
    return {}, None


def existing_provenance(slug: str) -> Dict[str, Any]:
    path = provenance_record_path(slug)
    return _load_json_object(path) if path.is_file() else {}


def content_target(kind: str, slug: str) -> Path:
    section = KIND_TO_SECTION[kind]
    if kind in SINGLE_FILE_KINDS:
        return ROOT / "content" / section / f"{slug}.md"
    return ROOT / "content" / section / slug


def reconcile(
    bundle: Dict[str, Any],
    current: Dict[str, Any],
    *,
    allow_publish: bool = False,
) -> Tuple[Dict[str, Any], List[str], List[str]]:
    """Merge a bundle into any existing manifest under the ownership rules.

    Returns (manifest, replaced-notes, preserved-notes).
    """
    incoming = bundle["manifest"]
    kind = incoming["kind"]
    slug = incoming["slug"]
    replaced: List[str] = []
    preserved: List[str] = []

    merged: Dict[str, Any] = dict(current)

    for field in WRITER_OWNED_FIELDS:
        if field not in incoming:
            continue
        if field in current and current[field] != incoming[field]:
            replaced.append(field)
        merged[field] = incoming[field]

    for field in PUBLISHER_OWNED_FIELDS:
        if field in current:
            if field in incoming and incoming[field] != current[field]:
                preserved.append(field)
            continue
        if field in incoming:
            merged[field] = incoming[field]

    # Publication-control information never enters the catalogue manifest.
    for control_field in ("rights", "provenance"):
        merged.pop(control_field, None)

    status, clamp_note = clamp_status(incoming["status"], allow_publish and bundle["releaseable"])
    if current.get("status") not in (None, status):
        replaced.append("status")
    merged["status"] = status

    # Source paths are stated in the publisher's own layout, never the bundle's.
    section = KIND_TO_SECTION[kind]
    if kind in SINGLE_FILE_KINDS:
        merged["source"] = f"content/{section}/{slug}.md"
        merged.pop("sources", None)
    else:
        merged["source"] = f"content/{section}/{slug}"
        merged["sources"] = list(bundle["sources"])

    merged.setdefault("web_route", f"/{section}/{slug}/")
    if "description" not in merged:
        merged["description"] = incoming.get("description") or incoming.get("subtitle") or incoming["title"]

    notes = [f"{field}: replaced from the bundle" for field in replaced]
    notes += [f"{field}: kept the catalogue's value" for field in preserved]
    if clamp_note:
        notes.append(f"status: {clamp_note}")
    return merged, notes, preserved


def build_provenance_record(
    bundle: Dict[str, Any],
    merged: Dict[str, Any],
    previous: Dict[str, Any],
) -> Dict[str, Any]:
    """The publication-control record. Never read by the site build."""
    incoming = bundle["manifest"]
    provenance = bundle["provenance"]
    record = {
        "publication_id": merged["id"],
        "slug": merged["slug"],
        "source_repo": provenance.get("source_repo"),
        "source_publication_id": provenance.get("source_publication_id"),
        "source_commit": provenance.get("source_commit"),
        "generated_at": provenance.get("generated_at"),
        "generator": provenance.get("generator"),
        "ingested_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bundle_path": str(bundle["root"]),
        "content_sha256": bundle["content_sha256"],
        "file_count": len(bundle["sources"]),
        "bundle_status": incoming["status"],
        "catalogue_status": merged["status"],
        "releaseable": bundle["releaseable"],
        "lifecycle": provenance.get("lifecycle", {}),
        "rights": provenance.get("rights", {}),
        "files": provenance.get("files", []),
        "previous_source_commit": previous.get("source_commit"),
        "previous_content_sha256": previous.get("content_sha256"),
        "notes": list(bundle["notes"]),
    }
    return record


def plan_content_sync(bundle: Dict[str, Any], kind: str, slug: str) -> Dict[str, Any]:
    """Every file write and every file the bundle no longer carries.

    Stale removal is scoped to this publication's own managed content root and
    to Markdown only. Nothing outside that directory is ever considered.
    """
    destination = content_target(kind, slug)
    if destination.resolve() != destination:
        raise BundleError("the local content destination must not use symlinks")
    content_root = bundle["content_root"]
    copies: List[Tuple[Path, Path]] = []

    if kind in SINGLE_FILE_KINDS:
        copies.append((content_root / bundle["sources"][0], destination))
        existing_files: List[Path] = []
    else:
        for name in bundle["sources"]:
            copies.append((content_root / name, destination / _check_relative(name, "bundle sources")))
        existing_files = (
            sorted(path for path in destination.rglob("*.md") if path.is_file())
            if destination.is_dir()
            else []
        )

    incoming_targets = {target for _, target in copies}
    if any(path.resolve() != path for path in incoming_targets | set(existing_files)):
        raise BundleError("local content paths must not use symlinks")
    added = [target for _, target in copies if not target.exists()]
    replaced = [target for _, target in copies if target.exists()]
    stale = [path for path in existing_files if path not in incoming_targets]
    return {
        "destination": destination,
        "copies": copies,
        "added": added,
        "replaced": replaced,
        "stale": stale,
    }
