"""Review local editorial metadata and optionally associate an existing concept."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from publication_lib import (
    PUBLIC_STATUSES,
    ROOT,
    SINGLE_FILE_KINDS,
    build_publication_context,
    load_concepts,
    load_reading_paths,
    load_publications,
    load_site_config,
    resolve_byline,
    validate_publications,
)


def save_concept(concept: dict) -> None:
    path = concept["_manifest_path"]
    if path.resolve() != path:
        raise ValueError("Concept manifests must be regular files within concepts/.")
    # Keep the serialized record independent of loader-only fields.
    entry = {key: value for key, value in concept.items() if key not in {"_manifest_path", "_route"}}
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
        staged = Path(temporary.name)
        try:
            json.dump(entry, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
            temporary.close()
            staged.chmod(path.stat().st_mode & 0o777)
            os.replace(staged, path)
        finally:
            staged.unlink(missing_ok=True)


SOURCES_HEADING_RE = re.compile(
    r"^#{2,4}\s+.*\b(sources?|notes|references|bibliography|further reading)\b",
    re.IGNORECASE | re.MULTILINE,
)
# Short forms argue without footnotes by design; longer arguments carry receipts.
SOURCED_KINDS = ("essay", "pamphlet", "book")


def readiness(work: dict, concepts: list[dict], reading_paths: list[dict]) -> list[str]:
    """What an editor checks before approving: facts, never judgements about the prose."""
    lines: list[str] = []

    def check(ok: bool, good: str, missing: str) -> None:
        lines.append(f"ok     {good}" if ok else f"needs  {missing}")

    check(bool(work.get("date")), f'publication date {work.get("date")}', "publication date (set it to the real release date)")
    check(bool(work.get("description")), "description", "a description for listings and search")
    if work["kind"] in SOURCED_KINDS and work["kind"] in SINGLE_FILE_KINDS and work.get("source"):
        text = (ROOT / work["source"]).read_text(encoding="utf-8")
        check(bool(SOURCES_HEADING_RE.search(text)), "sources or notes section", "a sources or notes section for factual claims")
    attached = [f'{item["id"]} ({item.get("status")})' for item in concepts if work["id"] in item.get("publications", [])]
    check(bool(attached), "concepts: " + ", ".join(attached), "at least one concept (make review id=... concept=...)")
    paths = [f'{item["id"]} ({item.get("status")})' for item in reading_paths if work["id"] in item.get("items", [])]
    lines.append(("ok     reading paths: " + ", ".join(paths)) if paths else "note   not in any reading path")
    if work.get("status") in PUBLIC_STATUSES:
        lines.append("public")
    else:
        lines.append(f'not public: status is {work.get("status")}; only the author sets "published"')
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("publication_id")
    parser.add_argument("--concept", metavar="ID", help="Add this publication to an existing concept")
    args = parser.parse_args()

    publications = load_publications()
    config = load_site_config()
    concepts = load_concepts()
    work = next((item for item in publications if item["id"] == args.publication_id), None)
    if work is None:
        parser.error(f"unknown publication ID: {args.publication_id}")

    concept_to_save = None
    if args.concept:
        concept = next((item for item in concepts if item["id"] == args.concept), None)
        if concept is None:
            parser.error(f"unknown concept ID: {args.concept}")
        members = concept.get("publications", [])
        if isinstance(members, list) and work["id"] not in members:
            concept["publications"] = [*members, work["id"]]
            concept_to_save = concept

    errors = validate_publications(publications, config, load_reading_paths(), concepts)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    if concept_to_save:
        try:
            save_concept(concept_to_save)
        except (OSError, ValueError) as exc:
            print(f"Concept was not saved: {exc}", file=sys.stderr)
            return 1

    people = resolve_byline(work, config.get("authors", {}))
    attached = [f'{item["title"]} ({item["status"]})' for item in concepts if work["id"] in item.get("publications", [])]
    context = build_publication_context(work)
    print(work["title"])
    print(f'{work.get("form") or work["kind"].capitalize()} · {context["status_label"]} · {context["word_count"]} words')
    print("By " + ", ".join(person["name"] for person in people))
    if work.get("subtitle"):
        print(work["subtitle"])
    print(work["description"])
    print("Publication date: " + (work.get("date") or "unset"))
    print("Concepts: " + (", ".join(attached) or "none"))
    print("Manifest: " + work["_manifest_path"].relative_to(ROOT).as_posix())
    print("Route: " + work["_route"])
    print("Preview: make preview id=" + work["id"])
    print()
    print("Readiness")
    for line in readiness(work, concepts, load_reading_paths()):
        print("  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
