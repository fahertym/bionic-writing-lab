# Launch handoff · 2 December 2026

This records the production launch of the integrated Bionic Editorial design at https://bionicwritinglab.com. It builds on [editorial-renaissance.md](editorial-renaissance.md) and [design/bionic-editorial.md](design/bionic-editorial.md). The day-to-day process is in [publishing-workflow.md](publishing-workflow.md).

## Starting state

| Item | Finding |
| --- | --- |
| Worktree | `~/docs/bionic-writing-lab-codex`, clean, branch `codex/bionic-editorial-integration` at `60cd64e` |
| Other worktrees | `~/docs/bionic-writing-lab` (`research/library-reconstruction`), `bwl-visual-prototypes` (`design/visual-prototypes`, `20b3d37`), the Claude redesign worktree (`487b7d7`). All left untouched. |
| Preserved branches | `backup/bwl-claude-redesign-20261127`, `codex/editorial-renaissance`, `design/visual-prototypes`, `feat/*`. None changed. |
| `origin/main` | `a892ed3`, 19 commits behind the integration branch, 0 ahead. Local `main` (`f0fcbc0`) is already in the integration branch's ancestry. |
| Open PRs | Draft PR 9 (creative-works synthesis). Untouched, not merged. |
| Environment | `.venv` on Python 3.12.3 with Jinja2, Markdown, nh3 and Playwright present. `pandoc` and `xelatex` present. Ports 8010, 8011, 8030 and 8031 were free. |
| Baseline checks | 123 tests passed. Public and all-status builds and the smoke check passed. |

## Production infrastructure

| Item | Finding |
| --- | --- |
| Repository | `github.com/fahertym/bionic-writing-lab`, **public** |
| Mechanism | GitHub Pages, `build_type: workflow`. `.github/workflows/publish-site.yml` runs on push to `main` (and manual dispatch on `main`): tests, `make build`, `make smoke`, upload `dist/site`, deploy. |
| Environment rule | `github-pages` environment allows the `main` branch only. `main` has no branch protection. |
| Domain | Pages custom domain `bionicwritinglab.com`. Apex A records are the four GitHub Pages addresses (185.199.108–111.153). `www` is a CNAME to `fahertym.github.io`. The certificate covers apex and `www` and expires 2027-02-17. |
| Live before launch | `server: GitHub.com`, `last-modified: Mon, 25 May 2026 17:21:36 GMT`. That matches the last successful Publish Site run (`26412108769`, `a892ed3`). |
| DNS changes | None needed. None made. |

`https_enforced` is `false` on the Pages settings. HTTPS works, but plain HTTP is not redirected. Enabling *Enforce HTTPS* in repository Settings → Pages is a one-click owner decision. It was left unchanged.

## Changes in this pass

1. **Front page identity.** The approved `tagline` now sits under the full wordmark, so a first visit says what the publication is. At phone widths the theme control keeps its place on the first row.
2. **Finished links.** The underline on "Read the essay" and "Browse all writing" now stops before the arrow. Before, the arrow carried its own detached underline.
3. **Footer.** `(c)` became `©`.
4. **Essay exit.** An essay with no public related writing ended in a rule and then the footer. It now offers a quiet "All writing →" exit. Fragments keep their own sparse ending.
5. **Search hygiene.** The empty `/paths/` shelf is now `noindex`, like the other empty shelves.
6. **Repository links.** Markdown links pointed at `/home/matt/docs/bionic-writing-lab/...`, which is broken on GitHub. They are now relative, and all 37 resolve.

A regression test covers items 1 to 5 (`test_front_page_states_the_publication_and_finishes_its_links`).

## Verification before release

- `make test`: 124 tests passed.
- `make build`, `make downloads`, `make smoke`, `make build-drafts`: all passed. The public build has 2 of 17 publications and 3 download links.
- Browser review (`tests/browser_review.py` with axe-core): 22 pages at 375, 430, 768, 1024, 1440 and 1920 px. Axe ran on 85 sampled states in both themes with **0 violations**. There was no horizontal overflow, no broken images, and one `h1` per page. Additional manual captures covered the header at 320, 375 and 768 px and essay endings at 375 and 1440 px.
- Audit of the generated `dist/site/`:
  - 44 files. `CNAME` is `bionicwritinglab.com`.
  - `robots.txt` points to the sitemap. The sitemap lists 8 URLs, all public.
  - Canonical URLs are absolute on `https://bionicwritinglab.com`. Empty shelves are `noindex`.
  - No preview banner. No draft, imported or review slugs anywhere. No local paths, emails or credentials.
- Newly public repository files: GitHub will expose the 19 integration commits, including `docs/design/` prototypes and proofs. Most of `docs/library-reconstruction/` is already public on `origin/research/library-reconstruction`. A keyword scan for personal, medical, benefits and contact data found only benign matches: design prose, the word "transcripts" in the published *Start Here* essay, and "diagnosis" used as argument.

## Release record

| Item | Value |
| --- | --- |
| Production before launch | `a892ed3` (Pages run `26412108769`, 2026-05-25) |
| Release commit | `5105fe4` on `codex/bionic-editorial-integration`, merged to `main` as `3c54e1f` (PR 10) |
| CI | Quality on PR 10 passed. Publish Site run `46875303495` built and deployed successfully, live `last-modified` Wed, 02 Dec 2026 11:52:51 GMT |
| Rollback | `git revert -m 1 3c54e1f` on `main`, then push. Publish Site redeploys the `a892ed3` site. |

### Live verification

- HTTPS 200 from `server: GitHub.com` on `https://bionicwritinglab.com`. `www` redirects 301 to the apex.
- 43 of the 44 deployed files are byte-identical to the local release build of `5105fe4`. The essay PDF is regenerated in CI. It differs only in TeX producer version and timestamp: 11 pages and 6,442 words in both.
- The homepage serves the new tagline, the canonical `https://bionicwritinglab.com/` and the title. Chromium at 390 and 1440 px loaded Inter Tight and Newsreader, had no failed requests, and showed no horizontal overflow on the homepage or featured essay.
- Public boundary: review, imported, and example routes and `/dist/preview/` return 404. `search-index.json` lists exactly the 2 published works.

## Proposed launch collection (needs author decision)

The site ships with what is already approved. Nothing below changed status in this pass.

**Public now (approved)**
- *You Are Not Tired Because You Are Weak*, essay, 6,402 words, 2026-05-24. Featured.
- *Bionic Writing Lab: Start Here*, essay, 141 words, 2026-05-22.

**Ready for your review (already in the repository, so already readable on GitHub)**

| Work | Kind, size | Status | What it needs |
| --- | --- | --- | --- |
| *Everyone at That Table* | essay, ~5,900 words | review | The launch report asks for source notes before publication |
| *We Built the Machine. We Can Build the Door.* | pamphlet, ~5,500 words | review | Read-through and approval |
| Five fragments: *Bitter Water As Control*, *Coercion With Gift Wrapping*, *Collective Punishment As Coercion*, *Cosmic Monarchy Fossilized*, *God's Name On The Letterhead* | fragments, 130–210 words each | imported | Approval. Their descriptions tie them to *Villain in the Verse*, so decide whether they stand alone or wait for the book. |
| `paths/start-here.json` | reading path | draft | Publish once at least the pamphlet is public |
| 7 concepts on the featured essay | concepts | draft | Publishing any of them turns on the Ideas index and "shares an idea with" links |

A three-piece opening would make a strong first release: the featured essay, *We Built the Machine*, and *Everyone at That Table*, joined by the Start Here path. The fragments would add the second form the design was built for. Each is a one-line status change through [publishing-workflow.md](publishing-workflow.md).

**Not candidates without separate clearance:** draft PR 9 (creative synthesis), the parked Villain manifest, the `example-*` scaffolding, and anything in `docs/library-reconstruction/`.

## Remaining issues

- **Enforce HTTPS** is off in the Pages settings. This is an owner toggle.
- The contribution page stays closed until you approve a contact channel.
- The populated masthead can wrap to a second row once Ideas, Collections and Books all appear. This is acceptable, but worth rechecking when the catalogue grows.
- Accessibility results cover the sampled states and automated rules only. They are not a full WCAG evaluation.
