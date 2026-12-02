# Editorial architecture handoff · 2 December 2026

Session two after the launch in [launch-handoff.md](launch-handoff.md). The goal moved from building the publication to operating it. This file covers only engineering and housekeeping. Editorial analysis of unpublished work is kept in the author's private workspace, not here.

## Production housekeeping

| Check | Result |
| --- | --- |
| Latest deploy | Publish Site run `46875999507` (PR 11, `2615811`) succeeded. Live `last-modified` is Wed, 02 Dec 2026 11:57:28 GMT. |
| Enforce HTTPS | Was `false`. Enabled through the Pages API with the owner's authorisation. It now reads `https_enforced: true`. |
| Redirects | `http://` apex, `http://www.` and `https://www.` all return 301 to `https://bionicwritinglab.com/`. HTTPS returns 200. |
| Local previews | Public 8030, all-status 8031, proposal 8032. All bind `127.0.0.1` only. |
| Public boundary | The public build still contains exactly 2 of 17 publications. Every change below leaves the published HTML unchanged, apart from the stylesheet version hash and one blank line on the homepage. That was checked by diffing `dist/site/` before and after. |

No DNS or other infrastructure changed.

## What changed

1. **Proposal previews** (`make propose plan=FILE`, `scripts/preview.py --proposal`).
   - **What it does.** It renders the public site as if the IDs in a plan file were published. Manifests on disk are never touched, because the overlay is applied in memory inside `render_site` only. Loaders stay faithful to disk, so `review_publication.py` cannot persist a proposed status.
   - **Where output goes.** Output lands in `dist/proposal/`, with a "Proposed release · Not approved" banner and `noindex, nofollow`. No `CNAME`, sitemap or feeds are written. An unknown ID fails the build.
2. **The homepage opens a reading path.** `site.json` gains `homepage_reading_path_id: "start-here"`.
   - **When it appears.** Once that path is published and has public works, the homepage shows it as a numbered route under the featured work, and those works aren't repeated under More writing.
   - **Why it's needed.** Before this, a published path was reachable only from inside a publication, because paths aren't in the masthead.
3. **Path pages read as an order.** Steps are numbered (`.path-steps`), and in path and concept lists the title now leads its description. Before, each description was set larger than its title.
4. **Typographic quotes.** Python-Markdown's `smarty` extension now renders straight quotes and apostrophes as typographic ones, matching what pandoc already does in the PDFs. The published essays were already typographic, so their output is byte-identical.
5. **Readiness checklist.** `make review id=…` now ends with factual checks: date, description, a sources or notes section for essays, pamphlets and books, concepts, reading paths, and whether the work is public.
6. **The preview banner sits in a labelled landmark,** which clears the one axe `region` finding that previews had.

Tests: 128 pass, including new tests for proposals, the homepage path, typographic quotes and readiness. `make build downloads smoke` passes.

## Populated-design review

Proposal preview with 8 of 17 publications, 4 concepts and 2 paths, at 390, 768 and 1440 px in both themes:
- The masthead holds one row with Ideas present.
- There's no horizontal overflow, and each page has one `h1`.
- axe reports 0 violations on the homepage, path, Ideas and concept pages.

Not changed: the masthead would wrap only when Collections and Books also appear. That still needs rechecking then.

## Private workspace

`~/docs/bwl-workspace` is a local git repository with no remote, mode 700. It holds `ideas/`, `sources/`, `pieces/`, `editorial/`, `proposals/` and a standard-library `scripts/export_bundle.py`. The exporter emits the bundle shape in [release-bundles.md](release-bundles.md).

Verified end to end on a throwaway piece:
- It refused uncommitted text.
- It exported only the manuscript.
- `make ingest-release … dry_run=1` planned the piece at `review` status and wrote nothing.

*The Villain in the Verse* keeps its own repository and exporter.

## Open decisions (owner)

- **Merging this branch.** Merging deploys, but the public output doesn't change until something is approved.
- **A private GitHub remote for the workspace.** Not created.
- **Every status change, concept attachment and path edit.** None were made.
