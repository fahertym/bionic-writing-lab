# Bionic Writing Lab as the Writing Forge

Bionic Writing Lab holds cleared publishing masters in Markdown. The catalogue in `publications/` controls editorial presentation, status, and routes. Manuscript projects can keep their own writing and print workflows and deliver a release bundle when ready.

## Editorial workflow

1. Capture the conversation or research in its original workspace. Keep raw dialogue, private notes, and sensitive source information outside this public repository.
2. Extract a standalone piece. Keep its natural length and form. Ask which facts need verification, who supplied the words, and whether quoted material or artwork is cleared.
3. Start with `make new kind=fragment title="A title"`, or use `make import source=/path/to/cleared.md kind=fragment dry_run=1` for a loose Markdown extract. A work from another checkout comes through `make ingest-release`.
4. Inspect the title, description, byline, date, and concepts with `make review id=a-title`. Add one existing idea with `make review id=a-title concept=coercion`. Preview by ID with `make preview id=a-title`. Work explicitly with `review` when the draft is ready for an editorial decision.
5. After approval, set `status` to `published` and record the real release date where known. Run `make test build smoke` and inspect the public page. A release of the site still requires the owner’s approval.

The live preview updates the rendered web page after source changes. Full preview exports are available with `make build-drafts`. Keep `dist/preview/` local. Although only published work appears in `dist/site/`, all committed files remain readable from the repository.

## Moving the Villain book in

**Do not copy the manuscript by hand.** An earlier version of this note
described a `cp -r` plus a rename of `publications/villain-in-the-verse.json.pending`.
That path is now wrong: it bypasses reconciliation, both release gates, and
provenance, and it would overwrite the catalogue description, the five fragment
relationships, curated tags, `order`, and `target_words` with generated
placeholders.

The book arrives as a release bundle instead. The writing repository emits one;
this repository ingests it, merging rather than overwriting:

```bash
# in the writing repository, writing outside both repos
python3 -m scripts.villain_cli handoff --publication book1 --output-dir /tmp/handoff

# here
make ingest-release source=/tmp/handoff/villain-in-the-verse dry_run=1
```

The dry run shows every file and field it would touch. See
[release-bundles.md](/home/matt/docs/bionic-writing-lab/docs/release-bundles.md) for the contract and
[integrations/villain-in-the-verse.md](/home/matt/docs/bionic-writing-lab/docs/integrations/villain-in-the-verse.md) for this book's mapping,
including why the manuscript is not in this repository yet.

The parked `.json.pending` manifest stays where it is. Ingestion reads it for
the catalogue fields it holds and reports that it has been superseded; deleting
it is a deliberate step afterwards.

---

## Day-to-day commands

| Task | Command |
| --- | --- |
| Live preview while writing (drafts visible) | `make preview id=publication-slug` |
| Preview exactly what ships publicly | `python scripts/preview.py --public` |
| Word counts + progress to target for everything | `python scripts/stats.py` |
| Progress on just the book | `python scripts/stats.py --publication villain-in-the-verse` |
| Validate all manifests | `python scripts/validate_publications.py` |
| Build the public site | `python scripts/build_site.py` |
| Import a new piece from a Markdown file/folder | `python scripts/import_markdown.py --source <path> --kind <kind>` |
| Scaffold a new publication | `python scripts/new_publication.py` |

`target_words` is an optional manifest field (the book sets `80000`); `stats.py`
turns it into a `47k of 80k` progress bar.

---

## Deploying (GitHub Pages)

GitHub Pages serves the generated `dist/site/` artifact. The publish workflow runs on `main` and verifies the public build before uploading it. Use the [release procedure](../README.md#release-to-github-pages) for an approved deployment. Earlier Cloudflare settings describe a hosting option from the project’s prior development.
