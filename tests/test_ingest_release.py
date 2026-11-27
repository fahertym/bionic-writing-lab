"""End-to-end ingestion against a throwaway repo."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests._support import make_bundle, make_repo, read_json, run_ingest, run_script, snapshot


class IngestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.repo = make_repo(self.tmp / "repo")
        self.bundles = self.tmp / "bundles"
        self.bundles.mkdir()

    # -- helpers ----------------------------------------------------------
    def ingest(self, bundle: Path, *flags: str, expect: int = 0):
        result = run_ingest(self.repo, bundle, *flags)
        self.assertEqual(result.returncode, expect, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}")
        return result

    def manifest(self, slug: str = "sample-book") -> dict:
        return read_json(self.repo / "publications" / f"{slug}.json")

    def provenance(self, slug: str = "sample-book") -> dict:
        return read_json(self.repo / "provenance" / f"{slug}.json")

    def add_fragment(self, slug: str = "a-fragment") -> None:
        """A real publication for relationships to point at."""
        target = self.repo / "content" / "fragments"
        target.mkdir(parents=True, exist_ok=True)
        (target / f"{slug}.md").write_text(f"# {slug}\n\nA fragment.\n", encoding="utf-8")
        (self.repo / "publications" / f"{slug}.json").write_text(
            json.dumps(
                {
                    "id": slug,
                    "title": slug.replace("-", " ").title(),
                    "author": "Matt Faherty",
                    "kind": "fragment",
                    "slug": slug,
                    "description": "A fragment the book relates to.",
                    "status": "draft",
                    "source": f"content/fragments/{slug}.md",
                    "web_route": f"/fragments/{slug}/",
                    "output_formats": ["site", "markdown"],
                    "downloadable": False,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    # -- tests ------------------------------------------------------------
    def test_dry_run_writes_nothing(self) -> None:
        bundle = make_bundle(self.bundles)
        before = snapshot(self.repo)
        result = self.ingest(bundle, "--dry-run")
        self.assertEqual(before, snapshot(self.repo))
        self.assertIn("DRY RUN", result.stdout)
        self.assertIn("Public?       no", result.stdout)

    def test_dry_run_does_not_touch_the_bundle(self) -> None:
        bundle = make_bundle(self.bundles)
        before = snapshot(bundle)
        self.ingest(bundle, "--dry-run")
        self.ingest(bundle)
        self.assertEqual(before, snapshot(bundle), "ingestion must never mutate the source bundle")

    def test_first_ingestion_creates_expected_state(self) -> None:
        self.ingest(make_bundle(self.bundles))
        manifest = self.manifest()
        self.assertEqual(manifest["id"], "sample-book")
        self.assertEqual(manifest["status"], "draft")
        self.assertEqual(manifest["source"], "content/books/sample-book")
        self.assertEqual(manifest["sources"], ["00-open.md", "part1/01-one.md", "part1/02-two.md"])
        for name in manifest["sources"]:
            self.assertTrue((self.repo / "content" / "books" / "sample-book" / name).is_file(), name)
        self.assertTrue((self.repo / "provenance" / "sample-book.json").is_file())
        reports = list((self.repo / "reports" / "releases").glob("*.json"))
        self.assertEqual(len(reports), 1)

    def test_provenance_is_retained_and_kept_out_of_the_manifest(self) -> None:
        self.ingest(make_bundle(self.bundles))
        record = self.provenance()
        self.assertEqual(record["source_repo"], "a-writing-workspace")
        self.assertEqual(record["source_commit"], "0123456789abcdef0123456789abcdef01234567")
        self.assertEqual(record["generated_at"], "2026-09-14T00:00:00Z")
        self.assertEqual(record["file_count"], 3)
        self.assertEqual(len(record["content_sha256"]), 64)
        self.assertEqual(record["rights"], {"translation_default": "WEB"})
        # Which source file produced each imported file.
        self.assertEqual({entry["path"] for entry in record["files"]}, set(self.manifest()["sources"]))
        manifest = self.manifest()
        self.assertNotIn("provenance", manifest)
        self.assertNotIn("rights", manifest)

    def test_reingest_replaces_writing_fields_and_keeps_catalogue_fields(self) -> None:
        self.add_fragment()
        self.ingest(make_bundle(self.bundles))

        manifest = self.manifest()
        manifest.update(
            {
                "description": "A description a person wrote.",
                "tags": ["curated", "book"],
                "order": 5,
                "date": "2026-06-13",
                "relationships": {"related": ["a-fragment"]},
                "target_words": 80000,
            }
        )
        (self.repo / "publications" / "sample-book.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        shutil.rmtree(self.bundles / "sample-book")
        self.ingest(
            make_bundle(
                self.bundles,
                title="A Sample Book, Revised",
                files={"00-open.md": "# Opening\n\nRewritten.\n", "part1/01-one.md": "# One\n\nKept.\n"},
            )
        )

        updated = self.manifest()
        self.assertEqual(updated["title"], "A Sample Book, Revised")
        self.assertEqual(updated["sources"], ["00-open.md", "part1/01-one.md"])
        self.assertEqual(updated["description"], "A description a person wrote.")
        self.assertEqual(updated["tags"], ["curated", "book"])
        self.assertEqual(updated["order"], 5)
        self.assertEqual(updated["date"], "2026-06-13")
        self.assertEqual(updated["relationships"], {"related": ["a-fragment"]})
        self.assertEqual(updated["target_words"], 80000)

    def test_removed_source_is_pruned_from_managed_content(self) -> None:
        self.ingest(make_bundle(self.bundles))
        stale = self.repo / "content" / "books" / "sample-book" / "part1" / "02-two.md"
        self.assertTrue(stale.is_file())

        shutil.rmtree(self.bundles / "sample-book")
        result = self.ingest(
            make_bundle(
                self.bundles,
                files={"00-open.md": "# Opening\n\nFirst words.\n", "part1/01-one.md": "# One\n\nChapter one.\n"},
            )
        )
        self.assertFalse(stale.exists(), "a source the bundle no longer carries must not linger")
        self.assertIn("remove", result.stdout)

    def test_keep_stale_leaves_managed_content_alone(self) -> None:
        self.ingest(make_bundle(self.bundles))
        stale = self.repo / "content" / "books" / "sample-book" / "part1" / "02-two.md"
        shutil.rmtree(self.bundles / "sample-book")
        self.ingest(
            make_bundle(self.bundles, files={"00-open.md": "# Opening\n\nFirst words.\n"}),
            "--keep-stale",
        )
        self.assertTrue(stale.is_file())

    def test_unmanaged_content_is_never_deleted(self) -> None:
        # Hand-authored Markdown that ingestion did not create. Nothing in it is
        # safe to remove, because no provenance record claims it.
        target = self.repo / "content" / "books" / "sample-book"
        target.mkdir(parents=True)
        (target / "hand-written.md").write_text("# By hand\n\nNot from any bundle.\n", encoding="utf-8")
        result = self.ingest(make_bundle(self.bundles))
        self.assertTrue((target / "hand-written.md").is_file())
        self.assertIn("not created by ingestion", result.stdout)

    def test_unrelated_publications_are_untouched(self) -> None:
        other_dir = self.repo / "content" / "essays"
        other_dir.mkdir(parents=True)
        (other_dir / "unrelated.md").write_text("# Unrelated\n\nStays.\n", encoding="utf-8")
        other_manifest = {
            "id": "unrelated",
            "title": "Unrelated",
            "author": "Matt Faherty",
            "kind": "essay",
            "slug": "unrelated",
            "description": "An unrelated essay.",
            "status": "draft",
            "source": "content/essays/unrelated.md",
            "web_route": "/essays/unrelated/",
            "output_formats": ["site", "markdown"],
            "downloadable": False,
        }
        path = self.repo / "publications" / "unrelated.json"
        path.write_text(json.dumps(other_manifest, indent=2), encoding="utf-8")
        before = snapshot(other_dir)

        self.ingest(make_bundle(self.bundles))
        self.ingest(make_bundle(self.bundles))

        self.assertEqual(before, snapshot(other_dir))
        self.assertEqual(read_json(path), other_manifest)

    def test_validator_passes_after_ingestion(self) -> None:
        self.ingest(make_bundle(self.bundles))
        result = run_script(self.repo, "validate_publications.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_parked_pending_manifest_supplies_catalogue_fields(self) -> None:
        self.add_fragment()
        pending = {
            "id": "sample-book",
            "title": "Stale Parked Title",
            "description": "The catalogue description, written by hand.",
            "tags": ["parked", "book"],
            "relationships": {"related": ["a-fragment"]},
            "target_words": 80000,
            "sources": ["stale-a.md", "stale-b.md", "gone.md"],
        }
        parked = self.repo / "publications" / "sample-book.json.pending"
        parked.write_text(json.dumps(pending, indent=2), encoding="utf-8")

        result = self.ingest(make_bundle(self.bundles))
        merged = self.manifest()
        self.assertEqual(merged["title"], "A Sample Book")
        self.assertEqual(merged["description"], "The catalogue description, written by hand.")
        self.assertEqual(merged["relationships"], {"related": ["a-fragment"]})
        self.assertEqual(merged["target_words"], 80000)
        self.assertEqual(merged["sources"], ["00-open.md", "part1/01-one.md", "part1/02-two.md"])
        self.assertTrue(parked.is_file(), "the parked manifest is reported, not silently deleted")
        self.assertIn("superseded", result.stdout)

    def test_non_public_ingestion_stays_out_of_the_public_build(self) -> None:
        self.ingest(make_bundle(self.bundles))
        public = run_script(self.repo, "build_site.py")
        self.assertEqual(public.returncode, 0, public.stdout + public.stderr)
        self.assertFalse((self.repo / "dist" / "site" / "books" / "sample-book" / "index.html").exists())

        preview = run_script(self.repo, "build_site.py", env={"INCLUDE_DRAFTS": "1"})
        self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
        page = self.repo / "dist" / "preview" / "books" / "sample-book" / "index.html"
        self.assertTrue(page.is_file(), "draft preview should render the book")
        self.assertIn("A Sample Book", page.read_text(encoding="utf-8"))

    def test_malformed_bundle_is_rejected_without_writing(self) -> None:
        bundle = make_bundle(self.bundles, omit_provenance=True)
        before = snapshot(self.repo)
        result = run_ingest(self.repo, bundle)
        self.assertEqual(result.returncode, 1)
        self.assertIn("release bundle rejected", result.stderr)
        self.assertEqual(before, snapshot(self.repo))


if __name__ == "__main__":
    unittest.main()


class RepositoryVisibilityGateTests(unittest.TestCase):
    """Site visibility and repository visibility are different safety questions.

    A publication held at 'draft' never reaches the built site. Its Markdown
    still sits in the repository. When that repository is world-readable and the
    writing workspace has not released the work, copying the manuscript in is a
    decision about the text itself.
    """

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.bundles = self.tmp / "bundles"
        self.bundles.mkdir()

    def test_public_repo_refuses_an_unreleased_manuscript(self) -> None:
        repo = make_repo(self.tmp / "repo", visibility="public")
        before = snapshot(repo)
        result = run_ingest(repo, make_bundle(self.bundles, releaseable=False))
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("BLOCKED", result.stdout)
        self.assertEqual(before, snapshot(repo), "a blocked ingest must write nothing")

    def test_dry_run_reports_the_block_without_failing(self) -> None:
        repo = make_repo(self.tmp / "repo", visibility="public")
        result = run_ingest(repo, make_bundle(self.bundles, releaseable=False), "--dry-run")
        self.assertEqual(result.returncode, 0)
        self.assertIn("BLOCKED", result.stdout)

    def test_explicit_acknowledgement_proceeds(self) -> None:
        repo = make_repo(self.tmp / "repo", visibility="public")
        result = run_ingest(
            repo, make_bundle(self.bundles, releaseable=False), "--allow-unreleased-text"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((repo / "publications" / "sample-book.json").is_file())

    def test_releaseable_work_needs_no_acknowledgement(self) -> None:
        repo = make_repo(self.tmp / "repo", visibility="public")
        result = run_ingest(repo, make_bundle(self.bundles, releaseable=True))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((repo / "publications" / "sample-book.json").is_file())

    def test_private_repo_is_unaffected(self) -> None:
        repo = make_repo(self.tmp / "repo", visibility="private")
        result = run_ingest(repo, make_bundle(self.bundles, releaseable=False))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((repo / "publications" / "sample-book.json").is_file())

    def test_unset_visibility_fails_safe_to_public(self) -> None:
        repo = make_repo(self.tmp / "repo")
        config_path = repo / "site" / "site.json"
        config = read_json(config_path)
        del config["repository_visibility"]
        config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
        result = run_ingest(repo, make_bundle(self.bundles, releaseable=False))
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("BLOCKED", result.stdout)
