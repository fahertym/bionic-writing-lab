"""Shared scaffolding: a throwaway repo, and synthetic release bundles.

Tests exercise the generic contract with fixtures rather than the live Villain
checkout, so the suite stays green whether or not that repository is present.
The one real-repository check is a separate dry-run integration script.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def make_repo(tmp: Path, *, visibility: str = "private") -> Path:
    """A minimal but real Bionic repo: the machinery, none of the catalogue.

    Defaults to declaring itself private, because a temporary directory is not
    published. Tests that exercise the world-readable-repository gate pass
    visibility="public" explicitly.
    """
    for name in ("schema", "site", "scripts"):
        shutil.copytree(REPO_ROOT / name, tmp / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("publications", "paths", "concepts", "content", "dist"):
        (tmp / name).mkdir(parents=True, exist_ok=True)
    set_visibility(tmp, visibility)
    return tmp


def set_visibility(repo: Path, visibility: str) -> None:
    path = repo / "site" / "site.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    config["repository_visibility"] = visibility
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


DEFAULT_SOURCES = {
    "00-open.md": "# Opening\n\nFirst words.\n",
    "part1/01-one.md": "# One\n\nChapter one.\n",
    "part1/02-two.md": "# Two\n\nChapter two.\n",
}


def make_bundle(
    root: Path,
    *,
    slug: str = "sample-book",
    kind: str = "book",
    status: str = "draft",
    title: str = "A Sample Book",
    files: dict[str, str] | None = None,
    sources: list[str] | None = None,
    output_formats: list[str] | None = None,
    downloadable: bool = False,
    releaseable: bool = False,
    provenance: dict | None = None,
    omit_provenance: bool = False,
    omit_content: bool = False,
    manifest_overrides: dict | None = None,
) -> Path:
    """Write a release bundle in the shape docs/release-bundles.md describes."""
    package = root / slug
    content = package / "content"
    content.mkdir(parents=True, exist_ok=True)

    files = DEFAULT_SOURCES if files is None else files
    if not omit_content:
        for name, body in files.items():
            target = content / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body, encoding="utf-8")

    manifest = {
        "id": slug,
        "title": title,
        "author": "Matt Faherty",
        "kind": kind,
        "slug": slug,
        "description": "Placeholder description from the writing workspace.",
        "status": status,
        "tags": [slug],
        "source": f"content/books/{slug}",
        "sources": list(files) if sources is None else sources,
        "web_route": f"/books/{slug}/",
        "output_formats": output_formats or ["site", "markdown"],
        "downloadable": downloadable,
    }
    manifest.update(manifest_overrides or {})
    package.joinpath("publication.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    if not omit_provenance:
        record = {
            "source_repo": "a-writing-workspace",
            "source_publication_id": "book1",
            "source_commit": "0123456789abcdef0123456789abcdef01234567",
            "generated_at": "2026-09-14T00:00:00Z",
            "generator": "workspace handoff",
            "lifecycle": {"source_status": status, "mapped_status": status, "releaseable": releaseable},
            "rights": {"translation_default": "WEB"},
            "files": [{"path": name, "source_path": f"manuscript/{name}", "bytes": 1} for name in files],
        }
        record.update(provenance or {})
        package.joinpath("provenance.json").write_text(
            json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    return package


def run_ingest(repo: Path, bundle: Path, *flags: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "scripts/ingest_release.py", "--source", str(bundle), *flags],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def run_script(repo: Path, script: str, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    import os

    merged = dict(os.environ)
    merged.update(env or {})
    return subprocess.run(
        [sys.executable, f"scripts/{script}", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        env=merged,
    )


def snapshot(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
