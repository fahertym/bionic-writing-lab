"""Preflight and reconcile rules for release bundles."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests._support import make_bundle, read_json

import release_bundle
from release_bundle import BundleError, read_bundle, reconcile


class BundlePreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))

    def test_valid_bundle_preflights(self) -> None:
        bundle = read_bundle(make_bundle(self.tmp))
        self.assertEqual(bundle["manifest"]["slug"], "sample-book")
        self.assertEqual(len(bundle["sources"]), 3)
        self.assertEqual(bundle["sources"][0], "00-open.md")
        self.assertFalse(bundle["releaseable"])
        self.assertEqual(len(bundle["content_sha256"]), 64)

    def test_parent_directory_holding_one_package_is_accepted(self) -> None:
        make_bundle(self.tmp)
        self.assertEqual(read_bundle(self.tmp)["manifest"]["slug"], "sample-book")

    def test_malformed_manifest_json_fails(self) -> None:
        package = make_bundle(self.tmp)
        (package / "publication.json").write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "not valid JSON"):
            read_bundle(package)

    def test_missing_manifest_fails(self) -> None:
        package = make_bundle(self.tmp)
        (package / "publication.json").unlink()
        with self.assertRaisesRegex(BundleError, "no publication.json"):
            read_bundle(package)

    def test_missing_provenance_fails(self) -> None:
        package = make_bundle(self.tmp, omit_provenance=True)
        with self.assertRaisesRegex(BundleError, "no provenance.json"):
            read_bundle(package)

    def test_incomplete_provenance_fails(self) -> None:
        package = make_bundle(self.tmp)
        record = read_json(package / "provenance.json")
        del record["source_commit"]
        (package / "provenance.json").write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "missing required provenance field"):
            read_bundle(package)

    def test_missing_source_file_fails(self) -> None:
        package = make_bundle(self.tmp)
        (package / "content" / "part1" / "02-two.md").unlink()
        with self.assertRaisesRegex(BundleError, "which is not in content/"):
            read_bundle(package)

    def test_path_traversal_fails(self) -> None:
        package = make_bundle(self.tmp, sources=["00-open.md", "../../escape.md"])
        with self.assertRaisesRegex(BundleError, "may not traverse upward"):
            read_bundle(package)

    def test_bundle_source_symlink_fails(self) -> None:
        package = make_bundle(self.tmp)
        outside = self.tmp / "external.md"
        outside.write_text("A file outside the bundle.", encoding="utf-8")
        chapter = package / "content/00-open.md"
        chapter.unlink()
        chapter.symlink_to(outside)
        with self.assertRaisesRegex(BundleError, "must not contain symlinks"):
            read_bundle(package)

    def test_absolute_source_path_fails(self) -> None:
        package = make_bundle(self.tmp, sources=["/etc/passwd"])
        with self.assertRaisesRegex(BundleError, "absolute paths are not allowed"):
            read_bundle(package)

    def test_duplicate_source_path_fails(self) -> None:
        package = make_bundle(self.tmp, sources=["00-open.md", "00-open.md"])
        with self.assertRaisesRegex(BundleError, "duplicate source path"):
            read_bundle(package)

    def test_unsupported_kind_fails(self) -> None:
        package = make_bundle(self.tmp, kind="manifesto")
        with self.assertRaisesRegex(BundleError, "kind 'manifesto' is not one of"):
            read_bundle(package)

    def test_unsupported_status_fails(self) -> None:
        package = make_bundle(self.tmp, status="editorial")
        with self.assertRaisesRegex(BundleError, "status 'editorial' is not one of"):
            read_bundle(package)

    def test_no_content_directory_fails(self) -> None:
        package = make_bundle(self.tmp)
        __import__("shutil").rmtree(package / "content")
        with self.assertRaisesRegex(BundleError, "has no content/ directory"):
            read_bundle(package)

    def test_multi_file_bundle_without_declared_order_fails(self) -> None:
        package = make_bundle(self.tmp, manifest_overrides={"sources": None})
        manifest = read_json(package / "publication.json")
        del manifest["sources"]
        (package / "publication.json").write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(BundleError, "must not invent reading order"):
            read_bundle(package)

    def test_single_file_kind_rejects_several_sources(self) -> None:
        package = make_bundle(self.tmp, kind="essay")
        with self.assertRaisesRegex(BundleError, "takes exactly one Markdown file"):
            read_bundle(package)

    def test_undeclared_markdown_is_noted_not_imported(self) -> None:
        package = make_bundle(self.tmp, sources=["00-open.md", "part1/01-one.md"])
        bundle = read_bundle(package)
        self.assertEqual(len(bundle["sources"]), 2)
        self.assertTrue(any("not named in sources" in note for note in bundle["notes"]))

    def test_digest_tracks_content_not_just_names(self) -> None:
        first = read_bundle(make_bundle(self.tmp))["content_sha256"]
        (self.tmp / "sample-book" / "content" / "00-open.md").write_text("# Opening\n\nEdited.\n", encoding="utf-8")
        self.assertNotEqual(first, read_bundle(self.tmp / "sample-book")["content_sha256"])


class ReconcileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.bundle = read_bundle(make_bundle(self.tmp))

    def test_first_ingest_takes_the_bundle_wholesale(self) -> None:
        merged, _, _ = reconcile(self.bundle, {})
        self.assertEqual(merged["title"], "A Sample Book")
        self.assertEqual(merged["sources"], ["00-open.md", "part1/01-one.md", "part1/02-two.md"])
        self.assertEqual(merged["source"], "content/books/sample-book")
        self.assertNotIn("provenance", merged)
        self.assertNotIn("rights", merged)

    def test_catalogue_fields_survive_reingest(self) -> None:
        catalogue = {
            "description": "A description a person wrote.",
            "tags": ["curated", "book"],
            "order": 5,
            "date": "2026-06-13",
            "updated": "2026-06-13",
            "relationships": {"related": ["some-fragment"]},
            "target_words": 80000,
            "editions": [{"format": "web", "status": "planned"}],
            "web_route": "/books/sample-book/",
        }
        merged, _, preserved = reconcile(self.bundle, dict(catalogue))
        for field, value in catalogue.items():
            self.assertEqual(merged[field], value, f"{field} should survive")
        self.assertIn("description", preserved)
        self.assertIn("tags", preserved)

    def test_deliberately_empty_catalogue_fields_survive_reingest(self) -> None:
        bundle = read_bundle(make_bundle(
            self.tmp, slug="new-cover",
            manifest_overrides={"cover": "/assets/new.jpg", "relationships": {"related": ["elsewhere"]}},
        ))
        catalogue = {"tags": [], "cover": "", "relationships": {}}
        merged, _, preserved = reconcile(bundle, catalogue)
        self.assertEqual({field: merged[field] for field in catalogue}, catalogue)
        self.assertEqual(set(preserved), set(catalogue))

    def test_writing_workspace_fields_are_replaced(self) -> None:
        catalogue = {"title": "An Old Title", "sources": ["stale.md"], "subtitle": "Old sub"}
        merged, notes, _ = reconcile(self.bundle, catalogue)
        self.assertEqual(merged["title"], "A Sample Book")
        self.assertEqual(merged["sources"], ["00-open.md", "part1/01-one.md", "part1/02-two.md"])
        self.assertTrue(any(note.startswith("title:") for note in notes))

    def test_published_bundle_is_clamped_without_the_flag(self) -> None:
        bundle = read_bundle(make_bundle(self.tmp, slug="published-book", status="published", releaseable=True))
        merged, notes, _ = reconcile(bundle, {})
        self.assertEqual(merged["status"], "review")
        self.assertTrue(any("allow-publish" in note for note in notes))

    def test_published_bundle_passes_with_the_flag(self) -> None:
        bundle = read_bundle(make_bundle(self.tmp, slug="published-book", status="published", releaseable=True))
        merged, _, _ = reconcile(bundle, {}, allow_publish=True)
        self.assertEqual(merged["status"], "published")

    def test_non_releaseable_bundle_can_never_be_public(self) -> None:
        # The writing workspace's own gate maps a closed gate to a non-public
        # status before the bundle is even written. Even --allow-publish then
        # has nothing public to let through.
        bundle = read_bundle(make_bundle(self.tmp, slug="gated-book", status="draft", releaseable=False))
        merged, _, _ = reconcile(bundle, {}, allow_publish=True)
        self.assertEqual(merged["status"], "draft")
        self.assertNotIn(merged["status"], release_bundle.PUBLIC_STATUSES)

    def test_conflicting_published_status_and_release_gate_is_rejected(self) -> None:
        package = make_bundle(self.tmp, slug="blocked", status="published", releaseable=False)
        with self.assertRaisesRegex(BundleError, "published bundle must declare"):
            read_bundle(package)


if __name__ == "__main__":
    unittest.main()
