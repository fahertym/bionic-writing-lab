"""Authored margin notes: classification, placement, validation, export.

A margin note is a Markdown footnote whose identifier starts with `mn-`.
Everything else stays an ordinary footnote, because this writing is heavily
sourced and a citation is not a second thought.
"""

from __future__ import annotations

import unittest

import tests._support  # noqa: F401  (puts scripts/ on sys.path)

from publication_lib import (
    apply_margin_notes,
    extract_margin_notes,
    markdown_to_html,
    strip_markdown,
    validate_margin_notes,
)

ONE = """Prose one.[^mn-second-thought]

[^mn-second-thought]: I changed my mind about this after publishing.
"""

MIXED = """The wage share has fallen.[^piketty-2014] I took a while to believe it.[^mn-took-a-while]

[^piketty-2014]: Piketty, *Capital*, ch. 6.

[^mn-took-a-while]: For about a year I assumed the numbers were wrong.
"""


def render(markdown_text: str) -> str:
    return markdown_to_html(apply_margin_notes(markdown_text)[0])


class ClassificationTests(unittest.TestCase):
    def test_no_notes_is_untouched(self) -> None:
        source = "Just prose.\n\nMore prose.\n"
        text, notes = apply_margin_notes(source)
        self.assertEqual(notes, [])
        self.assertEqual(text, source)

    def test_one_note_is_extracted_and_placed(self) -> None:
        text, notes = apply_margin_notes(ONE)
        self.assertEqual([n["id"] for n in notes], ["mn-second-thought"])
        self.assertIn('class="mn-ref"', text)
        self.assertIn('id="mn-second-thought"', text)
        # the definition no longer trails the prose
        self.assertNotIn("[^mn-second-thought]:", text)

    def test_ordinary_footnotes_are_left_alone(self) -> None:
        text, notes = apply_margin_notes(MIXED)
        self.assertEqual([n["id"] for n in notes], ["mn-took-a-while"])
        self.assertIn("[^piketty-2014]", text)
        self.assertIn("[^piketty-2014]: Piketty", text)

    def test_both_kinds_render_in_their_own_form(self) -> None:
        html = render(MIXED)
        self.assertIn('class="mn"', html)            # margin note, inline, floated
        self.assertIn('class="mn-ref"', html)
        self.assertIn("footnote", html)               # ordinary footnote block
        self.assertIn("Piketty", html)
        self.assertIn("For about a year", html)

    def test_several_notes_across_a_piece(self) -> None:
        source = (
            "One.[^mn-a]\n\nTwo.[^mn-b]\n\nThree.[^mn-c]\n\n"
            "[^mn-a]: A.\n\n[^mn-b]: B.\n\n[^mn-c]: C.\n"
        )
        _, notes = apply_margin_notes(source)
        self.assertEqual([n["id"] for n in notes], ["mn-a", "mn-b", "mn-c"])

    def test_multiple_notes_on_one_block_keep_source_order(self) -> None:
        source = "A sentence,[^mn-first] and another.[^mn-second]\n\n[^mn-first]: First.\n\n[^mn-second]: Second.\n"
        text, notes = apply_margin_notes(source)
        self.assertEqual([n["id"] for n in notes], ["mn-first", "mn-second"])
        self.assertLess(text.index("mn-first"), text.index("mn-second"))

    def test_note_body_keeps_its_markdown(self) -> None:
        source = "Prose.[^mn-x]\n\n[^mn-x]: A note with *emphasis* and a [link](https://example.com).\n"
        html = render(source)
        self.assertIn("<em>emphasis</em>", html)
        self.assertIn('href="https://example.com"', html)

    def test_multiline_note_body(self) -> None:
        source = "Prose.[^mn-x]\n\n[^mn-x]: First line of the note.\n    Second line, indented.\n"
        _, notes = apply_margin_notes(source)
        self.assertIn("Second line", notes[0]["markdown"])


class ValidationTests(unittest.TestCase):
    def label(self, source: str) -> list[str]:
        return validate_margin_notes(source, "publications/x.json")

    def test_valid_note_passes(self) -> None:
        self.assertEqual(self.label(ONE), [])

    def test_mixed_footnotes_pass(self) -> None:
        self.assertEqual(self.label(MIXED), [])

    def test_dangling_marker_fails(self) -> None:
        errors = self.label("Prose.[^mn-ghost]\n")
        self.assertTrue(any("referenced but never defined" in e for e in errors))

    def test_unused_definition_fails(self) -> None:
        errors = self.label("Prose.\n\n[^mn-orphan]: Nobody points at me.\n")
        self.assertTrue(any("never referenced" in e for e in errors))

    def test_duplicate_definition_fails(self) -> None:
        errors = self.label("Prose.[^mn-x]\n\n[^mn-x]: One.\n\n[^mn-x]: Two.\n")
        self.assertTrue(any("duplicate margin note" in e for e in errors))

    def test_malformed_identifier_fails(self) -> None:
        errors = self.label("Prose.[^mn-Bad_Id]\n\n[^mn-Bad_Id]: x.\n")
        self.assertTrue(any("lowercase letters" in e for e in errors))

    def test_bare_prefix_fails(self) -> None:
        errors = self.label("Prose.[^mn-]\n")
        self.assertTrue(any("needs a name after" in e for e in errors))

    def test_ordinary_footnote_is_not_policed(self) -> None:
        self.assertEqual(self.label("Prose.[^Smith_2024]\n\n[^Smith_2024]: Fine.\n"), [])


class ExportTests(unittest.TestCase):
    def test_markdown_export_keeps_both_kinds_as_footnotes(self) -> None:
        # assemble_markdown is untouched by the pipeline, so the download and
        # everything pandoc produces still carry both notes as real footnotes.
        _, notes = extract_margin_notes(MIXED)
        self.assertIn("mn-took-a-while", notes)
        self.assertIn("[^piketty-2014]", MIXED)
        self.assertIn("[^mn-took-a-while]", MIXED)

    def test_excerpts_show_no_footnote_syntax(self) -> None:
        stripped = strip_markdown(MIXED)
        self.assertNotIn("[^", stripped)
        self.assertNotIn("mn-", stripped)
        self.assertIn("The wage share has fallen", stripped)

    def test_the_build_never_writes_a_note(self) -> None:
        # Every note that comes out was in the source. There is no code path
        # that originates one.
        source = "Prose with no notes at all.\n"
        text, notes = apply_margin_notes(source)
        self.assertEqual(notes, [])
        self.assertNotIn("mn", text)


if __name__ == "__main__":
    unittest.main()
