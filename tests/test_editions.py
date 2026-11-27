"""The optional edition model: commercial metadata that essays never carry."""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

import tests._support  # noqa: F401  (puts scripts/ on sys.path)

from publication_lib import (
    build_edition_contexts,
    edition_label,
    format_price,
    isbn_is_valid,
    validate_editions,
)


def publication(**overrides) -> dict:
    base = {
        "id": "a-book",
        "slug": "a-book",
        "kind": "book",
        "status": "published",
        "output_formats": ["site", "markdown"],
        "downloadable": False,
    }
    base.update(overrides)
    return base


def errors_for(editions, **overrides) -> list[str]:
    return validate_editions(publication(editions=editions, **overrides), "publications/a-book.json")


class EditionOptionalityTests(unittest.TestCase):
    def test_a_publication_without_editions_is_fine(self) -> None:
        self.assertEqual(validate_editions(publication(), "publications/a-book.json"), [])

    def test_an_essay_never_needs_commercial_metadata(self) -> None:
        essay = publication(id="an-essay", kind="essay", status="published")
        self.assertEqual(validate_editions(essay, "publications/an-essay.json"), [])
        self.assertEqual(build_edition_contexts(essay), [])

    def test_minimal_edition_is_valid(self) -> None:
        self.assertEqual(errors_for([{"format": "web", "status": "available"}]), [])


class EditionVocabularyTests(unittest.TestCase):
    def test_unknown_format_is_rejected(self) -> None:
        self.assertIn("format", errors_for([{"format": "vinyl", "status": "planned"}])[0])

    def test_unknown_status_is_rejected(self) -> None:
        self.assertIn("status", errors_for([{"format": "paperback", "status": "shipping"}])[0])

    def test_unsupported_key_is_rejected(self) -> None:
        errors = errors_for([{"format": "web", "status": "planned", "royalty": 0.7}])
        self.assertTrue(any("unsupported key 'royalty'" in error for error in errors))

    def test_duplicate_edition_is_rejected(self) -> None:
        errors = errors_for(
            [
                {"format": "paperback", "status": "planned"},
                {"format": "paperback", "status": "planned"},
            ]
        )
        self.assertTrue(any("duplicates edition" in error for error in errors))

    def test_distinct_revisions_of_one_format_are_allowed(self) -> None:
        self.assertEqual(
            errors_for(
                [
                    {"format": "paperback", "status": "out-of-print", "edition": "1st"},
                    {"format": "paperback", "status": "planned", "edition": "2nd"},
                ]
            ),
            [],
        )


class EditionValueTests(unittest.TestCase):
    def test_isbn_checksums(self) -> None:
        self.assertTrue(isbn_is_valid("978-0-306-40615-7"))
        self.assertTrue(isbn_is_valid("0-306-40615-2"))
        self.assertTrue(isbn_is_valid("080442957X"))
        self.assertFalse(isbn_is_valid("978-0-306-40615-8"))
        self.assertFalse(isbn_is_valid("not-an-isbn"))

    def test_bad_isbn_is_rejected(self) -> None:
        errors = errors_for([{"format": "paperback", "status": "planned", "isbn": "978-0-306-40615-8"}])
        self.assertTrue(any("not a valid ISBN" in error for error in errors))

    def test_missing_isbn_is_fine(self) -> None:
        self.assertEqual(errors_for([{"format": "paperback", "status": "planned"}]), [])

    def test_price_needs_a_currency(self) -> None:
        errors = errors_for([{"format": "paperback", "status": "planned", "price": 18.0}])
        self.assertTrue(any("both price and currency" in error for error in errors))

    def test_price_and_currency_together_are_fine(self) -> None:
        self.assertEqual(
            errors_for([{"format": "paperback", "status": "planned", "price": 18.0, "currency": "USD"}]), []
        )

    def test_price_formatting(self) -> None:
        self.assertEqual(format_price(18, "USD"), "$18.00")
        self.assertEqual(format_price(9.99, "SEK"), "9.99 SEK")
        self.assertEqual(format_price(None, None), "")

    def test_bad_date_is_rejected(self) -> None:
        errors = errors_for([{"format": "paperback", "status": "planned", "publication_date": "Spring 2027"}])
        self.assertTrue(any("ISO date" in error for error in errors))

    def test_bad_url_is_rejected(self) -> None:
        errors = errors_for([{"format": "paperback", "status": "planned", "retailer_url": "example.com/book"}])
        self.assertTrue(any("retailer_url" in error for error in errors))

    def test_label_overrides_the_derived_name(self) -> None:
        self.assertEqual(edition_label({"format": "paperback"}), "Paperback")
        self.assertEqual(edition_label({"format": "paperback", "edition": "2nd"}), "Paperback (2nd)")
        self.assertEqual(edition_label({"format": "paperback", "label": "Trade paperback"}), "Trade paperback")


class EditionSafetyTests(unittest.TestCase):
    def test_available_edition_must_be_reachable(self) -> None:
        errors = errors_for([{"format": "paperback", "status": "available"}])
        self.assertTrue(any("no direct_url" in error for error in errors))

    def test_available_edition_with_a_retailer_is_fine(self) -> None:
        self.assertEqual(
            errors_for([{"format": "paperback", "status": "available", "retailer_url": "https://example.com/b"}]),
            [],
        )

    def test_generated_download_counts_as_reachable(self) -> None:
        self.assertEqual(
            errors_for(
                [{"format": "epub", "status": "available"}],
                output_formats=["site", "markdown", "epub"],
                downloadable=True,
            ),
            [],
        )

    def test_unreleased_publication_has_no_released_edition(self) -> None:
        # The steering rule: proof artifacts in a writing workspace do not make
        # a commercial edition. A draft book cannot advertise a paperback.
        errors = errors_for(
            [{"format": "paperback", "status": "available", "retailer_url": "https://example.com/b"}],
            status="draft",
        )
        self.assertTrue(any("has no released editions" in error for error in errors))

    def test_forthcoming_editions_may_be_staged_on_a_draft(self) -> None:
        self.assertEqual(
            errors_for(
                [
                    {"format": "paperback", "status": "planned"},
                    {"format": "epub", "status": "in-production"},
                ],
                status="draft",
            ),
            [],
        )


class PrintSpecTests(unittest.TestCase):
    def test_print_spec_only_applies_to_print_formats(self) -> None:
        errors = errors_for([{"format": "epub", "status": "planned", "print": {"page_count": 300}}])
        self.assertTrue(any("applies only to" in error for error in errors))

    def test_valid_print_spec(self) -> None:
        self.assertEqual(
            errors_for(
                [
                    {
                        "format": "paperback",
                        "status": "planned",
                        "print": {
                            "trim_width_in": 6,
                            "trim_height_in": 9,
                            "margin_inner_in": 0.875,
                            "margin_outer_in": 0.625,
                            "page_count": 307,
                            "color": "black-and-white",
                            "binding": "perfect",
                            "fonts_embedded": True,
                            "pdf_profile": "none",
                            "interior_artifact": "villain-in-the-verse-print.pdf",
                        },
                    }
                ]
            ),
            [],
        )

    def test_trim_needs_both_dimensions(self) -> None:
        errors = errors_for([{"format": "paperback", "status": "planned", "print": {"trim_width_in": 6}}])
        self.assertTrue(any("trim_width_in and trim_height_in" in error for error in errors))

    def test_spine_width_requires_its_source(self) -> None:
        errors = errors_for([{"format": "paperback", "status": "planned", "print": {"spine_width_in": 0.77}}])
        self.assertTrue(any("requires spine_source" in error for error in errors))

    def test_spine_width_with_a_source_is_fine(self) -> None:
        self.assertEqual(
            errors_for(
                [
                    {
                        "format": "paperback",
                        "status": "planned",
                        "print": {"spine_width_in": 0.77, "spine_source": "IngramSpark template 2026-09-14"},
                    }
                ]
            ),
            [],
        )

    def test_unknown_print_key_is_rejected(self) -> None:
        errors = errors_for([{"format": "paperback", "status": "planned", "print": {"deckle_edge": True}}])
        self.assertTrue(any("unsupported key 'deckle_edge'" in error for error in errors))


class EditionRenderingTests(unittest.TestCase):
    EDITIONS = [
        {"format": "web", "status": "available"},
        {"format": "paperback", "status": "planned"},
        {
            "format": "hardcover",
            "status": "available",
            "direct_url": "https://direct.example/hardcover",
            "retailer_url": "https://retailer.example/hardcover",
            "price": 32.0,
            "currency": "USD",
        },
    ]

    def contexts(self, include_drafts: bool):
        env = {"INCLUDE_DRAFTS": "1"} if include_drafts else {}
        with mock.patch.dict(os.environ, env, clear=not include_drafts):
            return build_edition_contexts(publication(editions=self.EDITIONS))

    def test_planned_editions_are_hidden_from_public_builds(self) -> None:
        formats = [item["format"] for item in self.contexts(include_drafts=False)]
        self.assertEqual(formats, ["web", "hardcover"])

    def test_draft_preview_shows_planned_editions(self) -> None:
        contexts = self.contexts(include_drafts=True)
        self.assertEqual([item["format"] for item in contexts], ["web", "paperback", "hardcover"])
        planned = next(item for item in contexts if item["format"] == "paperback")
        self.assertFalse(planned["is_public"])
        self.assertIsNone(planned["href"])
        self.assertEqual(planned["status_label"], "Planned")

    def test_direct_sale_beats_the_retailer(self) -> None:
        hardcover = next(item for item in self.contexts(include_drafts=False) if item["format"] == "hardcover")
        self.assertEqual(hardcover["href"], "https://direct.example/hardcover")
        self.assertTrue(hardcover["is_direct"])
        self.assertTrue(hardcover["is_external"])
        self.assertEqual(hardcover["price_display"], "$32.00")
        self.assertEqual(hardcover["action_label"], "Buy hardcover")


if __name__ == "__main__":
    unittest.main()


class EditionTemplateTests(unittest.TestCase):
    """The panel has to actually render, not just build a context dict."""

    def setUp(self) -> None:
        import shutil
        import tempfile
        from pathlib import Path

        from tests._support import make_repo, run_script

        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.repo = make_repo(self.tmp / "repo")
        self.run_script = run_script

        content = self.repo / "content" / "books" / "a-book"
        content.mkdir(parents=True)
        (content / "01-one.md").write_text("# One\n\nBody.\n", encoding="utf-8")
        (self.repo / "publications" / "a-book.json").write_text(
            json.dumps(
                {
                    "id": "a-book",
                    "title": "A Book",
                    "author": "Matt Faherty",
                    "kind": "book",
                    "slug": "a-book",
                    "description": "A book with editions.",
                    "status": "published",
                    "source": "content/books/a-book",
                    "sources": ["01-one.md"],
                    "web_route": "/books/a-book/",
                    "output_formats": ["site", "markdown"],
                    "downloadable": False,
                    "editions": [
                        {
                            "format": "hardcover",
                            "status": "available",
                            "direct_url": "https://direct.example/hardcover",
                            "price": 32.0,
                            "currency": "USD",
                            "isbn": "978-0-306-40615-7",
                            "publisher": "An Imprint",
                            "territory": "US only.",
                        },
                        {"format": "paperback", "status": "planned"},
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def page(self, include_drafts: bool = False) -> str:
        env = {"INCLUDE_DRAFTS": "1"} if include_drafts else None
        result = self.run_script(self.repo, "build_site.py", env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        output = "preview" if include_drafts else "site"
        return (self.repo / "dist" / output / "books" / "a-book" / "index.html").read_text(encoding="utf-8")

    def test_available_edition_renders_as_a_link(self) -> None:
        page = self.page()
        self.assertIn("Buy hardcover", page)
        self.assertIn('href="https://direct.example/hardcover"', page)
        self.assertIn("$32.00", page)
        self.assertIn("978-0-306-40615-7", page)
        self.assertIn("An Imprint", page)
        self.assertIn("US only.", page)

    def test_planned_edition_is_absent_from_the_public_page(self) -> None:
        self.assertNotIn("Paperback", self.page())

    def test_planned_edition_appears_in_draft_preview(self) -> None:
        page = self.page(include_drafts=True)
        self.assertIn("Paperback", page)
        self.assertIn("Planned", page)

    def test_template_names_no_particular_retailer(self) -> None:
        template = (self.repo / "site" / "templates" / "publication.html").read_text(encoding="utf-8")
        for name in ("kdp", "ingram", "amazon", "villain"):
            self.assertNotIn(name, template.lower(), f"the template must not know about {name}")
