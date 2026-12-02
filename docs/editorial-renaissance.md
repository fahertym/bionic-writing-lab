# Editorial renaissance

## Baseline · 27 November 2026

The Codex worktree started clean on `codex/editorial-renaissance` at `487b7d7`. The Claude worktree and the local backup branch `backup/bwl-claude-redesign-20261127` point to that commit. The Claude worktree was clean. The original worktree was on `research/library-reconstruction` with an untracked `.claude/` directory. Both sibling worktrees were inspected read-only.

| Lineage | What it contributes |
| --- | --- |
| `origin/main` at `a892ed3` | Production identity, social metadata, and two public essays. Merged PRs 5–8 trace the earlier launch and writing-first refinements. |
| Local `main` at `f0fcbc0` | Forge preview, stats, Pages workflow work, and the parked Villain metadata. One commit ahead of remote main. |
| `c42f195`, `ed2727b` | September corpus reconstruction and corrected Gospel evidence. The branch matches its remote. The American projects have uneven recovery and completion evidence. Gospel is a roughly 5,800-word constructive bridge with October 2024 development and a later format touch. Its prose is unsuitable as authorial style evidence. The reconstruction distinguishes conceptual affinity with ICN from documented causation. |
| `2223a62` | Working release-bundle preflight, ingestion, catalogue reconciliation, provenance, editions, and print-production guidance. |
| `6312247` | Working press layout, unified Writing catalogue, book-cover slot, and restrained catalogue rows. |
| `467abf4`, `cb444bb`, `f8dc314` | The Cutaway, light Field Station, and Phase Space proofs led to a neutral composition with optional apparatus. Home, annotated and plain essays, warm prose, fragment, book, and cosmic expansion are available as standalone proofs. Their sample prose and artwork belong to the design record. |
| `8e022ab`, `0287ab6` | Working neutral tokens, authored `mn-` footnotes, and essay framing. The stylesheet floats notes to the margin and returns them to the text flow on narrower screens. |
| `c80a612`, `d260e15`, `e5e17b4`, `d4e18db` | Working fragment template with text fitting and concept neighbors. Open field, tension, and extracted are proofs. The runtime adopted the extracted treatment with optional concept lettering. The dense and minimal synthetic states live in test fixtures. |
| `487b7d7` | Working essay opening, offset reading column, and wider ending. |

At handoff the redesign was 15 commits ahead of remote main. The first-essay branch is already in its ancestry. The four creative-synthesis commits at `59fc588` remain in [open draft PR 9](https://github.com/fahertym/bionic-writing-lab/pull/9). The branch contains a creative archive map, a draft collection, and a draft prose-poem, *The Universe Does Not Mourn Us*. A future editorial review needs to confirm source permissions, authorship of the synthesis, final form, and collection membership. None was merged or ingested. The parked Villain manifest remains outside the catalogue pending a cleared bundle from its writing workspace.

The baseline passed 101 tests and the production build and smoke check. It has 17 publication manifests, eight kinds, six draft reading paths, 11 draft concepts, two published essays, and three public download links. There are five imported fragments, two works in review, and eight draft examples. The published writing and existing URLs are the release corpus for this pass.

GitHub’s Pages API reported workflow deployment on `main` and the custom domain `bionicwritinglab.com`. The latest listed deployment succeeded at `a892ed3`. GitHub Pages is the release path. Cloudflare is a historical hosting option. No deployment, DNS, or GitHub configuration changes were made.

## Rendering findings and decisions

Playwright captured 110 baseline screenshots in `/tmp/bwl-editorial-review/baseline-screens`. Fourteen generated surfaces were exercised from local HTTP at 375, 430, 768, 1024, 1440, and 1920 pixels. All 13 standalone proofs were captured at 430 and 1440 pixels. The visual review favored the warm graphite, neutral typography, open essay entry, annotated reading margin, and fragment-first composition. The light and cosmic directions remain available as references for individual works. The dense technical apparatus would add noise to the current small catalogue. The production fragment overflowed horizontally at all six widths. The baseline masthead and publication pages competed for heading rank, the homepage repeated the same work across several navigation blocks, and Books occupied the primary nav with zero public books.

Use the existing HTML and CSS idiom. Give the masthead consistent institutional identity, let the actual writing lead, and offer subject and form navigation as the available corpus earns it. Use Newsreader for literary typography, system sans for the interface, and mono for compact metadata. Keep author notes amber, links sage or emerald, and page temperatures subordinate to the work. Reserve distinct cover and social imagery for works with approved art.

## Implementation sequence

1. Separate deployable and preview output. Exercise public and preview in either order and verify preview-only work stays out of public assets, indexes, downloads, and routes. Bind live review to loopback. Validate route and source confinement before output generation. Sanitize rendered manuscript HTML while preserving headings, links, images, and both kinds of notes.
2. Refine the masthead, homepage, and catalogue around the published essays. Keep existing public and legacy shelf URLs. Surface formats, concepts, and reading paths when they have content. Make bylines, date and revision semantics, mobile navigation, and unbroken fragment layouts part of the reading surface.
3. Introduce optional stable author IDs and profiles alongside legacy author names. Keep contributor policy informational until an owner-approved contact exists. Add validated optional artwork and social metadata, with publication artwork copied when the referring work is included.
4. Correct feed discovery and JSON Feed, generate a public sitemap, and provide canonical structured data. Verify public output, with tests for visibility, internal links, annotation and section deep links, multi-author work, and real browser navigation. Record the editorial review and release procedure alongside the results.

## Operational boundaries

- The public build and the all-status preview use separate directories. Only `published` enters public pages, linked metadata, search, or syndication. The preview banner and robots directive help identify local output. Loopback binding limits the preview server to this machine.
- The renderer sanitizes manuscript HTML before embedding it in a template. The allowlist preserves ordinary reading markup, inline figures, note anchors, and citation links. Pandoc and its engine still require reviewed source material. Use the web-only live preview when assessing an unfamiliar extract.
- Local intake records the creation of a catalogue record and preserves source bytes. The editorial release date and status require a separate decision. Bundle ingestion preserves catalogue ownership and requires explicit clearance for publication.
- A contributor registry holds public attribution. The contribution page stays closed while a private contact channel and intake process await owner approval.
- The publishing surfaces leave the research taxonomy provisional. Concept and path navigation can appear as actual entries go public. The prompt’s conversation samples, the creative-synthesis branch, and archived candidate works supplied design evidence.

## Reproduce the release review

```bash
make test build build-drafts smoke
```

The optional browser review needs Playwright and its Chromium binary. From the worktree root, run:

```bash
.venv/bin/python tests/browser_review.py --output /tmp/bwl-editorial-review/local
```

Pass `--axe /path/to/axe.min.js` to run the WCAG A/AA axe rules at 375 and 1440 pixels. Add `--proofs docs/design/proofs` to also capture the historical standalone proofs. Keep screenshots local. Automated accessibility results cover the browser, viewport, and page states exercised here. A full WCAG conformance evaluation includes assistive-technology and manual coverage beyond this review.

## Integrated result

The regression suite has 118 passing tests. The public build contains the two approved essays and their three download links. The preview includes all 17 publication records. Release and preview builds passed with the Unicode PDF engine. The asterisms in the preview essay *Everyone at That Table* survived PDF text extraction. The specialized print workflow remains in its publishing workspace.

The browser review captured 96 final screenshots across 16 pages and six viewport widths. It found one main heading per page, zero horizontal overflow, and zero broken images on those routes. Keyboard skip navigation, multiword search, subject filtering, author navigation, essay contents links, and reading with JavaScript disabled were exercised. The final axe run reported zero violations across 33 sampled states. The baseline and final screenshots, including the homepage comparison, are in `/tmp/bwl-editorial-review/`.

The release review covers local output. Owner decisions remain for a production release, an approved contributor contact, and any additions to the public corpus or idea catalogue. The creative synthesis needs its own editorial clearance. The Villain manifest needs a releaseable bundle. Research gaps remain archive questions independent of the publishing queue.
