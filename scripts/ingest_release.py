"""Ingest a release bundle handed over by a writing workspace.

This is the consumer half of the contract in docs/release-bundles.md. It is a
separate operation from `scripts/import_markdown.py`: that tool takes loose
Markdown and derives a manifest from command-line flags, which is exactly the
wrong thing here. A bundle brings its own manifest, and the catalogue already
holds work the bundle knows nothing about -- descriptions, relationships,
curated tags, editions. A naive overwrite destroys that silently.

Nothing is written until the whole plan is known and printed. Use --dry-run.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from publication_lib import (
    ROOT,
    load_publications,
    load_site_config,
    repository_visibility,
    validate_publications,
)
from release_bundle import (
    PROVENANCE_DIR,
    BundleError,
    build_provenance_record,
    existing_manifest,
    existing_provenance,
    plan_content_sync,
    provenance_record_path,
    read_bundle,
    reconcile,
    target_manifest_paths,
)

REPORTS_DIR = ROOT / "reports" / "releases"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest a release bundle into the Bionic Writing Lab catalogue.",
    )
    parser.add_argument("--source", required=True, type=Path, help="Release bundle directory")
    parser.add_argument("--dry-run", action="store_true", help="Print the plan without writing anything")
    parser.add_argument(
        "--keep-stale",
        action="store_true",
        help="Keep managed Markdown the bundle no longer carries, instead of removing it",
    )
    parser.add_argument(
        "--allow-publish",
        action="store_true",
        help="Permit a bundle that asserts a public status to ingest as public. Off by default.",
    )
    parser.add_argument(
        "--allow-unreleased-text",
        action="store_true",
        help=(
            "Permit an unreleased manuscript to be written into a repository whose own contents are "
            "world-readable. Off by default. This is a decision about the text, not about the website."
        ),
    )
    return parser.parse_args()


def relative(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def print_plan(
    *,
    dry_run: bool,
    bundle: Dict[str, Any],
    merged: Dict[str, Any],
    previous: Dict[str, Any],
    manifest_path: Path,
    source_manifest: Path | None,
    sync: Dict[str, Any],
    notes: List[str],
    preserved: List[str],
    managed: bool,
    prune: bool,
) -> None:
    incoming = bundle["manifest"]
    provenance = bundle["provenance"]
    lifecycle = provenance.get("lifecycle", {})
    print("DRY RUN: nothing will be written." if dry_run else "Ingesting release bundle.")
    print()
    print(f"  Publication   {merged['title']} ({merged['kind']})")
    print(f"  Id / slug     {merged['id']} / {merged['slug']}")
    print(f"  Bundle        {bundle['root']}")
    print(f"  Source repo   {provenance.get('source_repo')} @ {provenance.get('source_commit')}")
    print(f"  Generated     {provenance.get('generated_at')}")
    print(f"  Releaseable   {bundle['releaseable']}")
    print(f"  Lifecycle     source '{lifecycle.get('source_status', incoming['status'])}' "
          f"-> bundle '{incoming['status']}' -> catalogue '{merged['status']}'")
    print(f"  Public?       {'YES' if merged['status'] == 'published' else 'no'} "
          f"(only 'published' is public in this repo)")
    print(f"  Route         {merged.get('web_route')}")
    print(f"  Manifest      {relative(manifest_path)}")
    print(f"  Provenance    {relative(provenance_record_path(merged['slug']))}")
    print(f"  Content root  {relative(sync['destination'])} ({'managed' if managed else 'not previously managed'})")
    print(f"  Sources       {len(sync['copies'])} incoming"
          + (f" (catalogue had {len(previous.get('files', []))})" if previous.get("files") else ""))
    print(f"  Digest        {bundle['content_sha256'][:16]}"
          + (f" (was {str(previous.get('content_sha256'))[:16]})" if previous.get("content_sha256") else ""))
    if source_manifest:
        print(f"  Reconciled    against {relative(source_manifest)}")
    else:
        print("  Reconciled    against nothing; this is a first ingestion")
    print()

    for path in sync["added"]:
        print(f"  + add      {relative(path)}")
    for path in sync["replaced"]:
        print(f"  ~ replace  {relative(path)}")
    for path in sync["stale"]:
        verb = "- remove  " if prune else "! stale   "
        suffix = "" if prune else "  (left in place)"
        print(f"  {verb} {relative(path)}{suffix}")
    if notes:
        print()
        for note in notes:
            print(f"  field      {note}")
    if preserved:
        print()
        print(f"  Catalogue fields kept: {', '.join(preserved)}")
    if bundle["notes"]:
        print()
        for note in bundle["notes"]:
            print(f"  note       {note}")


def write_report(payload: Dict[str, Any], slug: str) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    report_path = REPORTS_DIR / f"{timestamp}-{slug}.json"
    report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return report_path


def main() -> int:
    args = parse_args()

    try:
        bundle = read_bundle(args.source)
        slug = bundle["manifest"]["slug"]
        current, source_manifest = existing_manifest(slug)
        previous = existing_provenance(slug)
        merged, notes, preserved = reconcile(bundle, current, allow_publish=args.allow_publish)
        sync = plan_content_sync(bundle, merged["kind"], slug)
    except BundleError as exc:
        print(f"release bundle rejected: {exc}", file=sys.stderr)
        return 1

    site_config = load_site_config()

    # A content root is managed only once ingestion has written a provenance
    # record for it. Without that, the Markdown there was authored by hand and
    # nothing in it is safe to delete.
    managed = bool(previous)
    prune = managed and not args.keep_stale
    live_manifest, pending_manifest = target_manifest_paths(slug)

    print_plan(
        dry_run=args.dry_run,
        bundle=bundle,
        merged=merged,
        previous=previous,
        manifest_path=live_manifest,
        source_manifest=source_manifest,
        sync=sync,
        notes=notes,
        preserved=preserved,
        managed=managed,
        prune=prune,
    )

    # Site visibility and repository visibility are different things, and the
    # release gate only ever covered the first. A publication held at 'draft' is
    # absent from the built site, but its Markdown still sits in this repository
    # where anyone with read access can see it. Moving an unreleased manuscript
    # out of a private writing workspace and into a world-readable repository is
    # a decision about the text, so it is made deliberately or not at all.
    visibility = repository_visibility(site_config)
    text_blocked = (
        not bundle["releaseable"]
        and visibility == "public"
        and not args.allow_unreleased_text
    )
    if text_blocked:
        print()
        print("  BLOCKED    the bundle reports releaseable: false, and this repository's")
        print(f"             declared repository_visibility is '{visibility}'. Writing the")
        print("             manuscript here would make an unreleased text world-readable")
        print("             even though the built site would still exclude it.")
        print("             Pass --allow-unreleased-text to proceed deliberately, or set")
        print("             repository_visibility to 'private' in site/site.json if that")
        print("             is what this repository actually is.")
        if args.dry_run:
            return 0
        return 2

    if args.dry_run:
        return 0

    for source_path, target_path in sync["copies"]:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, target_path)

    pruned: List[str] = []
    if prune:
        for path in sync["stale"]:
            path.unlink()
            pruned.append(relative(path))

    live_manifest.parent.mkdir(parents=True, exist_ok=True)
    live_manifest.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")

    record = build_provenance_record(bundle, merged, previous)
    PROVENANCE_DIR.mkdir(parents=True, exist_ok=True)
    provenance_path = provenance_record_path(slug)
    provenance_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    warnings = list(bundle["notes"])
    if source_manifest == pending_manifest and pending_manifest.is_file():
        warnings.append(
            f"{relative(pending_manifest)} supplied the catalogue fields and is now superseded by "
            f"{relative(live_manifest)}; delete it once you are satisfied with the ingestion"
        )
    if sync["stale"] and not prune:
        reason = (
            "this content root was not created by ingestion, so nothing in it is deleted automatically"
            if not managed
            else "--keep-stale was given"
        )
        warnings.append(
            f"{len(sync['stale'])} Markdown file(s) under {relative(sync['destination'])} are no longer in "
            f"the bundle and were left in place: {reason}"
        )

    validation_errors = validate_publications(load_publications(), site_config)
    payload = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bundle_path": str(bundle["root"]),
        "publication_id": merged["id"],
        "slug": slug,
        "kind": merged["kind"],
        "source_repo": bundle["provenance"].get("source_repo"),
        "source_commit": bundle["provenance"].get("source_commit"),
        "releaseable": bundle["releaseable"],
        "bundle_status": bundle["manifest"]["status"],
        "catalogue_status": merged["status"],
        "allow_publish": args.allow_publish,
        "manifest_path": relative(live_manifest),
        "provenance_path": relative(provenance_path),
        "reconciled_against": relative(source_manifest) if source_manifest else None,
        "content_sha256": bundle["content_sha256"],
        "managed_content_root": managed,
        "files_added": [relative(path) for path in sync["added"]],
        "files_replaced": [relative(path) for path in sync["replaced"]],
        "files_pruned": pruned,
        "files_stale_left": [] if prune else [relative(path) for path in sync["stale"]],
        "catalogue_fields_kept": preserved,
        "reconcile_notes": notes,
        "warnings": warnings,
        "validation_errors": validation_errors,
    }
    report_path = write_report(payload, slug)

    print()
    for warning in warnings:
        print(f"  warning    {warning}")
    print(f"  report     {relative(report_path)}")

    if validation_errors:
        print("\nIngestion wrote files, but validation failed:", file=sys.stderr)
        for error in validation_errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"\nIngested {merged['id']} at status '{merged['status']}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
