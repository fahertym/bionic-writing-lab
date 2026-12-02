"""Fragment composition states, rendered from fixtures.

These cases used to live in publications/ as draft manifests, which meant two
QA artifacts were counted as Matt's publications by every tool that reads the
corpus. They are fixtures, so they live here and are rendered into a throwaway
repo instead.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests._support import REPO_ROOT, make_repo, read_json, run_script

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class FragmentStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.repo = make_repo(self.tmp / "repo")
        (self.repo / "content" / "fragments").mkdir(parents=True, exist_ok=True)

    def install(self, *names: str) -> None:
        for name in names:
            shutil.copy(FIXTURES / f"{name}.json", self.repo / "publications" / f"{name}.json")
            shutil.copy(FIXTURES / "fragments" / f"{name}.md", self.repo / "content" / "fragments" / f"{name}.md")

    def link(self, concept_id: str, *publication_ids: str) -> None:
        """A concept shared by several fixtures, so relations have somewhere to point."""
        source = REPO_ROOT / "concepts" / f"{concept_id}.json"
        data = json.loads(source.read_text(encoding="utf-8"))
        data["publications"] = list(publication_ids)
        data["status"] = "published"
        # The real concept points at sibling concepts absent from this
        # throwaway repo. The field is required, so empty it rather than drop it.
        data["related_concepts"] = []
        (self.repo / "concepts" / f"{concept_id}.json").write_text(
            json.dumps(data, indent=2), encoding="utf-8"
        )

    def render(self, name: str) -> str:
        result = run_script(self.repo, "build_site.py", env={"INCLUDE_DRAFTS": "1"})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return (self.repo / "dist" / "preview" / "fragments" / name / "index.html").read_text(encoding="utf-8")

    def test_minimal_fragment_has_no_ghosts_and_no_empty_field(self) -> None:
        # The hard case: nothing in the corpus touches it. The composition has
        # to stand on its own rather than render an empty rail.
        self.install("example-minimal-fragment")
        page = self.render("example-minimal-fragment")
        self.assertIn("frag-thought", page)
        self.assertNotIn("frag-ghost", page)
        self.assertNotIn("frag-relation", page)
        self.assertNotIn("frag-near", page)
        self.assertIn("Every institution that survives", page)

    def test_dense_fragment_renders_ghosts_and_relation_language(self) -> None:
        self.install("example-dense-fragment", "example-minimal-fragment")
        self.link("coercion", "example-dense-fragment", "example-minimal-fragment")
        self.link("legitimacy", "example-dense-fragment", "example-minimal-fragment")
        page = self.render("example-dense-fragment")
        self.assertIn("frag-ghost", page)
        self.assertIn('aria-hidden="true"', page)
        self.assertIn("This touches", page)
        self.assertIn("which also runs through", page)

    def test_ghosts_are_capped_and_hidden_from_assistive_tech(self) -> None:
        self.install("example-dense-fragment", "example-minimal-fragment")
        self.link("coercion", "example-dense-fragment", "example-minimal-fragment")
        self.link("legitimacy", "example-dense-fragment", "example-minimal-fragment")
        page = self.render("example-dense-fragment")
        ghost_line = next(line for line in page.splitlines() if "frag-ghost-top" in line)
        self.assertIn('aria-hidden="true"', ghost_line)
        self.assertLessEqual(ghost_line.count("·"), 2, "at most three ghost concepts")

    def test_fixtures_are_not_publications(self) -> None:
        # Guard the cleanup: a fixture must never reappear in the real corpus.
        live = {path.stem for path in (REPO_ROOT / "publications").glob("*.json")}
        self.assertNotIn("example-minimal-fragment", live)
        self.assertNotIn("example-dense-fragment", live)

    def test_fixture_manifests_stay_valid(self) -> None:
        for name in ("example-minimal-fragment", "example-dense-fragment"):
            data = read_json(FIXTURES / f"{name}.json")
            self.assertEqual(data["kind"], "fragment")
            self.assertEqual(data["status"], "draft")


if __name__ == "__main__":
    unittest.main()
