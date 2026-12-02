from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests._support import make_repo, run_script, snapshot


class PublicSurfaceTests(unittest.TestCase):
    def setUp(self) -> None:
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.repo = make_repo(Path(workspace.name) / "press")
        self.public = self.repo / "dist/site"
        self.preview = self.repo / "dist/preview"

    def add_work(self, slug, status="published", **fields):
        source = self.repo / "content" / f"{slug}.md"
        source.write_text(f"# {slug}\n\nWords from {slug}.", encoding="utf-8")
        manifest = {
            "id": slug, "slug": slug, "title": slug, "author": "Matt Faherty",
            "kind": "fragment", "status": status, "description": "A short work.",
            "source": f"content/{slug}.md", "output_formats": ["site", "markdown"],
            "web_route": f"/fragments/{slug}/",
            "downloadable": True, "date": "2026-05-24",
            **fields,
        }
        (self.repo / "publications" / f"{slug}.json").write_text(json.dumps(manifest), encoding="utf-8")
        return source

    def run_build(self, preview=False, script="build_site.py"):
        result = run_script(self.repo, script, env={"INCLUDE_DRAFTS": "1" if preview else "0"})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_public_and_preview_artifacts_are_independent(self):
        self.add_work("first", relationships={"related": ["private-piece"]})
        self.add_work("private-piece", status="private")
        self.add_work("earlier-piece", status="archived")

        self.run_build()
        published = snapshot(self.public)
        self.assertNotIn(b"private-piece", b"".join(published.values()))
        self.assertNotIn(b"earlier-piece", b"".join(published.values()))

        self.run_build(preview=True)
        self.run_build(preview=True, script="export_downloads.py")
        self.assertEqual(snapshot(self.public), published)
        self.assertTrue((self.preview / "fragments/private-piece/index.html").exists())
        self.assertTrue((self.preview / "downloads/fragments/private-piece.md").exists())
        self.assertNotIn("feed.json", snapshot(self.preview))
        self.assertNotIn("CNAME", snapshot(self.preview))
        self.assertIn(b'noindex, nofollow', (self.preview / "index.html").read_bytes())

        draft = snapshot(self.preview)
        self.run_build()
        self.assertEqual(snapshot(self.preview), draft)

    def test_manifest_source_cannot_resolve_outside_checkout(self):
        outside = self.repo.parent / "external.md"
        outside.write_text("Outside the checkout", encoding="utf-8")
        self.add_work("outside", source="../external.md")
        result = run_script(self.repo, "validate_publications.py")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("source path", result.stdout + result.stderr)

    def test_nested_symlink_cannot_supply_manuscript(self):
        outside = self.repo.parent / "external.md"
        outside.write_text("Outside the checkout", encoding="utf-8")
        self.add_work("outside", kind="book", source="content/outside")
        source = self.repo / "content/outside"
        source.mkdir()
        (source / "chapter.md").symlink_to(outside)
        result = run_script(self.repo, "validate_publications.py")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("source path", result.stdout + result.stderr)

    def test_routes_cannot_escape_output_or_replace_system_pages(self):
        self.add_work("bad-route", web_route="/../other/")
        self.add_work("reserved-route", web_route="/writing/")
        result = run_script(self.repo, "validate_publications.py")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("/../other/", result.stdout + result.stderr)
        self.assertIn("/writing/", result.stdout + result.stderr)

    def test_manuscript_html_preserves_reading_markup(self):
        from publication_lib import apply_margin_notes, markdown_to_html

        source = """## Reading {#a-heading}

A [link](https://example.com) and a note.[^citation] A margin note.[^mn-context]

<figure><img src="/assets/photo.webp" alt="A photograph" width="320" height="240"><figcaption>A caption</figcaption></figure>

<iframe title="Embedded frame" src="https://example.com"></iframe>

[^citation]: The original source.
[^mn-context]: A second thought with *emphasis*.
"""
        rendered = markdown_to_html(apply_margin_notes(source)[0])
        self.assertIn('id="a-heading"', rendered)
        self.assertIn('id="fn:citation"', rendered)
        self.assertIn('aria-describedby="mn-context"', rendered)
        self.assertIn('<em>emphasis</em>', rendered)
        self.assertIn('<figcaption>A caption</figcaption>', rendered)
        self.assertIn('width="320"', rendered)
        self.assertNotIn('<iframe', rendered)

    def test_feeds_profiles_and_artwork_follow_public_visibility(self):
        from base64 import b64decode
        from xml.etree import ElementTree as ET

        config_path = self.repo / "site/site.json"
        config = json.loads(config_path.read_text())
        config["authors"].update({
            "lee-writer": {"name": "Lee Writer"},
            "private-writer": {"name": "Private Writer"},
        })
        config_path.write_text(json.dumps(config))
        artwork = self.repo / "site/artwork"
        artwork.mkdir(exist_ok=True)
        pixel = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+dRZkAAAAASUVORK5CYII=")
        for name in ("cover", "social", "unreleased"):
            (artwork / f"{name}.png").write_bytes(pixel)

        self.add_work(
            "together", author_ids=["matt-faherty", "lee-writer"], form="Prose poem",
            artwork={"src": "cover.png", "alt": "Cover proof", "width": 1, "height": 1, "credit": "Artwork credit"},
            social_image={"src": "social.png", "alt": "Social proof", "width": 1, "height": 1},
        )
        self.add_work(
            "unreleased", status="private", author_ids=["private-writer"],
            artwork={"src": "unreleased.png", "alt": "Unreleased proof", "width": 1, "height": 1},
        )
        self.add_work("undated", date=None)
        self.run_build()

        node = ET.parse(self.public / "rss.xml")
        self.assertEqual({item.text for item in node.iterfind("./channel/item/title")}, {"together", "undated"})
        feed = json.loads((self.public / "feed.json").read_text())
        works = {item["title"]: item for item in feed["items"]}
        self.assertEqual(works["together"]["date_published"], "2026-05-24T00:00:00Z")
        self.assertNotIn("date_published", works["undated"])
        self.assertEqual([author["name"] for author in works["together"]["authors"]], ["Matt Faherty", "Lee Writer"])

        page = (self.public / "fragments/together/index.html").read_text()
        self.assertIn("authors/lee-writer/", page)
        self.assertIn("Cover proof", page)
        self.assertIn("Artwork credit", page)
        self.assertIn("https://bionicwritinglab.com/assets/artwork/social.png", page)
        self.assertIn('"@type": "CreativeWork"', page)
        self.assertTrue((self.public / "authors/lee-writer/index.html").is_file())
        self.assertFalse((self.public / "authors/private-writer/index.html").exists())
        self.assertFalse((self.public / "assets/artwork/unreleased.png").exists())
        search = json.loads((self.public / "search-index.json").read_text())
        together = next(item for item in search["publications"] if item["id"] == "together")
        self.assertIn("prose poem", together["search_text"])
        self.assertIn("lee writer", together["search_text"])
        self.assertNotIn("unreleased", (self.public / "sitemap.xml").read_text())
        self.assertNotIn("Books", (self.public / "index.html").read_text())

    def test_invalid_artwork_and_unknown_author_fail_before_build(self):
        self.add_work(
            "bad-metadata", author_ids=["unknown"],
            artwork={"src": "../outside.png", "width": 0, "height": 15},
        )
        result = run_script(self.repo, "build_site.py")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown author ID", result.stdout)
        self.assertIn("image must be a relative raster path", result.stdout)
        self.assertIn("width must be a positive integer", result.stdout)
        self.assertFalse(self.public.exists())

    def test_multi_file_notes_are_scoped_on_the_canonical_page(self):
        self.add_work("book", kind="book", web_route="/books/book/", source="content/book", downloadable=False)
        root = self.repo / "content/book"
        root.mkdir()
        for chapter in ("beginning", "end"):
            (root / f"{chapter}.md").write_text(
                f"# {chapter}\n\nA sentence.[^cite] An aside.[^mn-note]\n\n"
                "[^cite]: A citation.\n\n[^mn-note]: A real note.\n",
                encoding="utf-8",
            )
        self.run_build()
        page = (self.public / "books/book/index.html").read_text()
        for chapter in ("beginning", "end"):
            self.assertIn(f'id="{chapter}--fn:cite"', page)
            self.assertIn(f'href="#{chapter}--fn:cite"', page)
            self.assertIn(f'aria-describedby="{chapter}--mn-note"', page)
        section = (self.public / "books/book/end/index.html").read_text()
        self.assertIn('id="fn:cite"', section)
        self.assertIn('<link rel="canonical" href="https://bionicwritinglab.com/books/book/"', section)
        self.assertNotIn("/books/book/end/", (self.public / "sitemap.xml").read_text())

    def test_poem_line_breaks_survive_the_web_build(self):
        source = self.add_work("verse", kind="poem", web_route="/poems/verse/")
        source.write_text("# A poem\n\nFirst line\nSecond line\n\nNew stanza.", encoding="utf-8")
        self.run_build()
        page = (self.public / "poems/verse/index.html").read_text()
        self.assertIn("First line<br>", page)
        self.assertIn("<p>New stanza.</p>", page)

    def test_collection_can_render_before_adding_members(self):
        self.add_work(
            "collection", kind="collection", web_route="/collections/collection/",
            members=[], downloadable=False,
        )
        self.run_build()
        page = (self.public / "collections/collection/index.html").read_text()
        self.assertIn("<h1>collection</h1>", page)
        self.assertNotIn("In this collection", page)

    def test_repeated_references_use_one_margin_note_anchor(self):
        from publication_lib import apply_margin_notes, markdown_to_html

        source = "One reference.[^mn-shared]\n\nAnother.[^mn-shared]\n\n[^mn-shared]: The note."
        html = markdown_to_html(apply_margin_notes(source)[0])
        self.assertEqual(html.count('id="mn-shared"'), 1)
        self.assertEqual(html.count('href="#mn-shared"'), 2)

    def test_authoring_preserves_the_original_and_leaves_release_date_for_review(self):
        source = self.repo.parent / "capture.md"
        original = "# A title from the source\n\nTwo lines of original writing.\n"
        source.write_text(original, encoding="utf-8")
        result = run_script(self.repo, "import_markdown.py", "--kind", "fragment", "--source", str(source))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        slug = "a-title-from-the-source"
        manifest = json.loads((self.repo / f"publications/{slug}.json").read_text())
        self.assertEqual(manifest["title"], "A title from the source")
        self.assertEqual(manifest["status"], "imported")
        self.assertNotIn("date", manifest)
        self.assertEqual((self.repo / f"content/fragments/{slug}.md").read_bytes(), source.read_bytes())
        start = run_script(self.repo, "new_publication.py", "--kind", "poem", "--title", "A poem")
        self.assertEqual(start.returncode, 0, start.stdout + start.stderr)
        poem = json.loads((self.repo / "publications/a-poem.json").read_text())
        self.assertEqual(poem["status"], "draft")
        self.assertNotIn("date", poem)

    def test_failed_intake_leaves_no_publication_files(self):
        source = self.repo.parent / "capture.md"
        source.write_text("# Broken capture\n\nA missing note.[^mn-lost]\n", encoding="utf-8")
        result = run_script(self.repo, "import_markdown.py", "--kind", "essay", "--source", str(source))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("referenced but never defined", result.stderr)
        self.assertEqual(list((self.repo / "publications").iterdir()), [])
        self.assertEqual(list((self.repo / "content").iterdir()), [])

    def test_repository_work_requires_bundle_intake(self):
        checkout = self.repo.parent / "other-checkout"
        checkout.mkdir()
        (checkout / ".git/objects").mkdir(parents=True)
        (checkout / ".git/HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        source = checkout / "chapter.md"
        source.write_text("A source from another checkout.", encoding="utf-8")
        result = run_script(self.repo, "import_markdown.py", "--kind", "essay", "--source", str(source))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Use ingest-release", result.stderr)
        self.assertEqual(list((self.repo / "publications").iterdir()), [])

    def add_concept(self, slug, status="published", **fields):
        path = self.repo / "concepts" / f"{slug}.json"
        entry = {
            "id": slug, "slug": slug, "title": slug,
            "short_definition": "An idea used for this regression.",
            "description": "A longer definition for this regression.",
            "status": status, "publications": [], "related_concepts": [], **fields,
        }
        path.write_text(json.dumps(entry), encoding="utf-8")
        return path

    def test_feature_uses_actual_prose_and_omits_annotation_text(self):
        source = self.add_work("a-lead")
        source.write_text(
            "# A lead\n\n## Opening\n\nAn actual first paragraph.[^mn-one]\n\nA second paragraph.\n\n"
            "[^mn-one]: The margin note belongs on the full page.\n",
            encoding="utf-8",
        )
        self.add_work("private-lead", status="private")
        self.run_build()
        home = (self.public / "index.html").read_text()
        self.assertIn("<p>An actual first paragraph.</p>", home)
        self.assertIn("<p>A second paragraph.</p>", home)
        self.assertNotIn("The margin note belongs", home)
        self.assertNotIn("private-lead", home)

    def test_front_page_states_the_publication_and_finishes_its_links(self):
        self.add_work("a-lead", kind="essay", web_route="/essays/a-lead/")
        self.add_work("a-second")
        self.run_build()
        config = json.loads((self.repo / "site/site.json").read_text(encoding="utf-8"))
        home = (self.public / "index.html").read_text()
        essay = (self.public / "essays/a-lead/index.html").read_text()
        self.assertIn(f'<p class="site-tagline">{config["tagline"]}</p>', home)
        self.assertNotIn("site-tagline", essay)
        self.assertIn("©", home)
        self.assertNotIn("(c)", home)
        self.assertRegex(home, r'class="front-read"[^>]*>Read the \w+<span class="link-arrow" aria-hidden="true">→</span></a>')
        self.assertRegex(home, r'class="front-index"[^>]*>Browse all writing<span class="link-arrow" aria-hidden="true">→</span></a>')
        # An empty shelf, like the other empty indexes, stays out of search engines.
        self.assertIn('content="noindex"', (self.public / "paths/index.html").read_text())
        # A work with no related writing still leads the reader onward.
        self.assertRegex(essay, r'class="essay-onward" href="\.\./\.\./writing/">All writing<span class="link-arrow" aria-hidden="true">→</span></a>')

    def test_error_page_has_root_links_and_stays_out_of_sitemap(self):
        self.run_build()
        error = (self.public / "404.html").read_text()
        self.assertIn('href="/assets/style.css?v=', error)
        self.assertIn('href="/writing/"', error)
        self.assertIn('content="noindex"', error)
        self.assertNotIn('rel="canonical"', error)
        self.assertNotIn("404", (self.public / "sitemap.xml").read_text())

    def test_review_adds_an_existing_concept_without_editing_the_publication(self):
        self.add_work("a-review", status="imported", date=None)
        self.add_work("already-there")
        concept = self.add_concept("an-idea", status="draft", publications=["already-there"])
        source_before = snapshot(self.repo / "content")
        publication_before = snapshot(self.repo / "publications")

        for _ in range(2):
            result = run_script(self.repo, "review_publication.py", "a-review", "--concept", "an-idea")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Publication date: unset", result.stdout)
            self.assertIn("Concepts: an-idea (draft)", result.stdout)

        data = json.loads(concept.read_text())
        self.assertEqual(data["publications"], ["already-there", "a-review"])
        self.assertNotIn("_route", data)
        self.assertEqual(snapshot(self.repo / "content"), source_before)
        self.assertEqual(snapshot(self.repo / "publications"), publication_before)

    def test_release_proposal_previews_approval_without_changing_anything_real(self):
        self.add_work("live")
        self.add_work("candidate", status="review")
        self.add_work("held", status="draft")
        self.add_concept("an-idea", status="draft", publications=["live", "candidate"])
        (self.repo / "paths" / "a-path.json").write_text(json.dumps({
            "id": "a-path", "slug": "a-path", "title": "A path", "description": "A route.",
            "status": "draft", "items": ["live", "candidate"],
        }), encoding="utf-8")
        self.run_build()
        public = snapshot(self.public)
        sources = {name: snapshot(self.repo / name) for name in ("publications", "concepts", "paths", "content")}

        plan = self.repo.parent / "plan.json"
        plan.write_text(json.dumps({"publications": ["candidate"], "concepts": ["an-idea"], "paths": ["a-path"]}))
        result = run_script(self.repo, "build_site.py", env={"INCLUDE_DRAFTS": "0", "RELEASE_PROPOSAL": str(plan)})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        proposal = self.repo / "dist/proposal"
        self.assertTrue((proposal / "fragments/candidate/index.html").is_file())
        self.assertTrue((proposal / "concepts/an-idea/index.html").is_file())
        self.assertTrue((proposal / "paths/a-path/index.html").is_file())
        built = b"".join(snapshot(proposal).values())
        self.assertNotIn(b"held", built)
        home = (proposal / "index.html").read_text()
        self.assertIn("Proposed release", home)
        self.assertIn("noindex, nofollow", home)
        self.assertFalse((proposal / "CNAME").exists())
        self.assertFalse((proposal / "sitemap.xml").exists())
        # Nothing real moved: the public build and every source are untouched.
        self.assertEqual(snapshot(self.public), public)
        for name, before in sources.items():
            self.assertEqual(snapshot(self.repo / name), before, name)

        plan.write_text(json.dumps({"publications": ["no-such-work"]}))
        result = run_script(self.repo, "build_site.py", env={"INCLUDE_DRAFTS": "0", "RELEASE_PROPOSAL": str(plan)})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no-such-work", result.stdout + result.stderr)

        # A proposal left in the environment can't pass for a public build:
        # the smoke check refuses it, and the build names its real mode.
        plan.write_text(json.dumps({"publications": ["candidate"]}))
        result = run_script(self.repo, "smoke_check.py", env={"INCLUDE_DRAFTS": "0", "RELEASE_PROPOSAL": str(plan)})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("RELEASE_PROPOSAL", result.stdout)
        result = run_script(self.repo, "build_site.py", env={"INCLUDE_DRAFTS": "0", "RELEASE_PROPOSAL": str(plan)})
        self.assertIn("proposal preview", result.stdout)

    def test_review_reports_what_a_work_still_needs_before_approval(self):
        source = self.add_work("bare-essay", status="review", kind="essay", web_route="/essays/bare-essay/", date=None)
        source.write_text("# Bare\n\nAn argument with no receipts.", encoding="utf-8")
        sourced = self.add_work("sourced-essay", status="review", kind="essay", web_route="/essays/sourced-essay/")
        sourced.write_text("# Sourced\n\nA claim.\n\n## Sources & Notes\n\nA receipt.", encoding="utf-8")
        self.add_concept("an-idea", status="draft", publications=["sourced-essay"])
        (self.repo / "paths" / "a-path.json").write_text(json.dumps({
            "id": "a-path", "slug": "a-path", "title": "A path", "description": "A route.",
            "status": "draft", "items": ["sourced-essay"],
        }), encoding="utf-8")

        bare = run_script(self.repo, "review_publication.py", "bare-essay")
        self.assertEqual(bare.returncode, 0, bare.stderr)
        self.assertIn("Readiness", bare.stdout)
        self.assertIn("needs  publication date", bare.stdout)
        self.assertIn("needs  a sources or notes section", bare.stdout)
        self.assertIn("needs  at least one concept", bare.stdout)
        self.assertIn("not public: status is review", bare.stdout)

        ready = run_script(self.repo, "review_publication.py", "sourced-essay").stdout
        self.assertIn("ok     sources or notes section", ready)
        self.assertIn("ok     concepts: an-idea (draft)", ready)
        self.assertIn("ok     reading paths: a-path (draft)", ready)

    def test_homepage_opens_the_configured_reading_path_only_once_it_is_public(self):
        for slug in ("lead", "second", "third", "elsewhere"):
            self.add_work(slug, kind="essay", web_route=f"/essays/{slug}/")
        path_file = self.repo / "paths" / "start-here.json"
        path = {"id": "start-here", "slug": "start-here", "title": "Start Here",
                "description": "The opening route.", "status": "draft", "items": ["lead", "second", "third"]}
        path_file.write_text(json.dumps(path), encoding="utf-8")
        config_path = self.repo / "site" / "site.json"
        config = json.loads(config_path.read_text())
        config.update(homepage_featured_publication_id="lead", homepage_reading_path_id="start-here")
        config_path.write_text(json.dumps(config), encoding="utf-8")

        self.run_build()
        self.assertNotIn("front-path", (self.public / "index.html").read_text())

        path_file.write_text(json.dumps({**path, "status": "published"}), encoding="utf-8")
        self.run_build()
        home = (self.public / "index.html").read_text()
        route = home[home.index('class="front-path"'):home.index('class="front-recent"')]
        self.assertLess(route.index(">lead<"), route.index(">second<"))
        self.assertLess(route.index(">second<"), route.index(">third<"))
        self.assertIn('href="paths/start-here/"', route)
        recent = home[home.index('class="front-recent"'):]
        self.assertIn(">elsewhere<", recent)
        self.assertNotIn(">second<", recent)
        self.assertNotIn(">third<", recent)
        # The path page itself reads as an order: numbered, title first.
        page = (self.public / "paths/start-here/index.html").read_text()
        self.assertIn('<ol class="path-list path-steps">', page)

    def test_straight_quotes_set_as_typographic_quotes_like_the_pdf(self):
        source = self.add_work("plain-quotes")
        source.write_text("# Plain\n\nHe said \"it's built\" and left.\n\n---\n\nAfter the rule.", encoding="utf-8")
        self.run_build()
        page = (self.public / "fragments/plain-quotes/index.html").read_text()
        self.assertRegex(page, r"(“|&ldquo;)it(’|&rsquo;)s built(”|&rdquo;)")
        self.assertIn("<hr", page)

    def test_ideas_index_links_only_visible_publications_and_related_concepts(self):
        self.add_work("public-piece")
        self.add_work("private-piece", status="private")
        self.add_concept("public-idea", publications=["public-piece", "private-piece"], related_concepts=["private-idea"])
        self.add_concept("private-idea", status="private")
        self.run_build()
        page = (self.public / "concepts/index.html").read_text()
        self.assertIn('href="../fragments/public-piece/"', page)
        self.assertNotIn("private-piece", page)
        self.assertNotIn("private-idea", page)

    def test_artwork_crop_and_public_license_stay_separate_from_private_rights(self):
        from base64 import b64decode

        root = self.repo / "site/artwork"
        root.mkdir(exist_ok=True)
        pixel = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+dRZkAAAAASUVORK5CYII=")
        (root / "cover.png").write_bytes(pixel)
        self.add_work(
            "illustrated",
            artwork={
                "src": "cover.png", "alt": "A cover proof", "width": 1, "height": 1,
                "credit": "Artwork credit", "crop": "landscape", "focal_point": [25, 66],
            },
        )
        provenance = self.repo / "provenance/artwork"
        provenance.mkdir(parents=True)
        rights = provenance / "cover.png.json"
        rights.write_text(json.dumps({
            "public_license": {"label": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/"},
            "review_note": "private-to-the-renderer text",
        }))
        self.run_build()
        html = (self.public / "fragments/illustrated/index.html").read_text()
        self.assertIn('artwork-landscape', html)
        self.assertIn('object-position: 25% 66%', html)
        self.assertIn("CC BY 4.0", html)
        self.assertNotIn("private-to-the-renderer text", html)
        self.assertNotIn("private-to-the-renderer text", (self.public / "publications.json").read_text())

        rights.write_text(json.dumps({"public_license": {"label": "URL check", "url": "relative"}}))
        result = run_script(self.repo, "validate_publications.py")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("public license URL must be HTTPS", result.stdout + result.stderr)
