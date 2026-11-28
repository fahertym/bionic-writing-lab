# Bionic Editorial integration

## Lineage

`codex/bionic-editorial-integration` starts from the verified `codex/editorial-renaissance` implementation at `df69684`. Its next commit, `20b3d37`, archives the four visual explorations on `design/visual-prototypes` with their fixtures, reproduction guide, and font licenses. The archive is under [Prototypes](prototypes/README.md). It is outside the production asset tree.

## Design decisions

The cursor wordmark, neutral surfaces, electric emerald, and Inter Tight display type come from the approved synthesis. Newsreader carries prose and verse. Light mode uses a deeper emerald for legible text and keeps the electric signal in the mark. The theme updates without a color transition and remembers the reader’s choice in local browser storage. Dark mode is the default.

The front page quotes a bounded opening from the featured work’s rendered Markdown. Its title, byline, and date come from the same visible publication record as the writing catalogue. The next works sit in a contrasting editorial band. Full manuscripts retain the narrower editorial column, canonical route, authored notes, and section anchors. Fragment and poem pages emphasize the work’s own scale and lineation. The manuscript view exposes downloads where present and a browser print action. Print removes the navigation and controls and uses dark type on white.

The Ideas index gives each visible concept its own place and links to actual works and adjacent public concepts. A concept’s fuller definition and connections live on its canonical concept page. The radial map remains a visual experiment in the archive. The empty state points to Writing. Existing lifecycle and navigation rules determine when Ideas appears in the masthead.

Non-neutral publication temperatures map to violet, coral, and cyan accents. They share the same black and white foundations. The only promoted prototype imagery is the approved brand mark. The default social preview uses that mark. Individual publication artwork remains optional and attached through manifest metadata.

## Approving and reviewing artwork

`artwork` identifies a raster source under `site/artwork/` with dimensions and alternative text. Optional `variants` provide responsive widths. Add `crop` as `landscape` (16:9), `square`, or `portrait` (2:3) when the editor intends a crop. `focal_point` supplies horizontal and vertical percentages, such as `[30, 65]`. Leave both unset to keep the original framing. Choose a separate `social_image` crop for sharing when the work needs one.

An artwork record such as `provenance/artwork/illustrations/door.webp.json` follows the exact primary image filename under `site/artwork/`. Its optional `public_license` may hold a display `label` and an HTTPS `url`. The figure can display that approved notice with the asset’s caption and credit. Store confidential rights documents outside the public repository. Review permission for derivatives and social crops before publishing.

## Local editorial workflow

```sh
make new kind=fragment title="An exact title"
make review id=an-exact-title
make review id=an-exact-title concept=coercion
make preview id=an-exact-title
```

The optional concept argument adds the work to one existing concept and is safe to repeat. It leaves the source, publication dates, and publication status alone. The editor approves the text, attribution, date, and status in the manifest. Intake from another writing repository still uses a release bundle.

For the deployable catalogue on loopback, run `.venv/bin/python scripts/preview.py --public --port 8010 --no-browser`. For all-status review, run `make preview PORT=8011 with_downloads=1 no_browser=1`. Preview routes and copied artwork go to `dist/preview/`. GitHub Pages takes only `dist/site/` from the designated main workflow. The branded `404.html` is part of that public artifact. The Forge server also uses it for unknown paths.

## Reproduce visual review

```sh
make test build build-drafts smoke
.venv/bin/python docs/design/prototypes/build.py
.venv/bin/python docs/design/prototypes/bionic/build.py
.venv/bin/python tests/browser_review.py --prototype dist/prototypes \
  --output /tmp/bwl-publication/review --axe /path/to/axe.min.js
```

The browser check covers sparse and populated catalogues, both themes, mobile through wide desktop, keyboard access, search, bylines, article contents, PDF downloads, browser print, and a nested missing URL. Keep generated output and comparison screenshots local.

## Integration results

- The validation suite passed 123 tests. Public and all-status builds passed, and the public smoke check verified routes, internal links, download files, feeds, and sitemap.
- Chromium checked 21 integrated routes at six widths from 375 to 1920 pixels. Axe reported zero violations across 85 sampled states covering both themes and the open search filters. Browser actions exercised keyboard navigation, theme persistence, search, a real 404 response, PDF download, and print layout.
- An isolated 64-work synthetic catalogue exercised headline wrapping and the Writing list at 375, 768, and 1440 pixels. The long-title treatment kept all text in the viewport. Long titles still occupy more vertical space on phones. The populated masthead can wrap to a second row.
- The before, prototype, and integrated comparisons are in `/tmp/bwl-publication/comparisons/`. The browser audit and individual captures are in `/tmp/bwl-publication/final/`.
- The two loopback previews returned their expected pages. A draft-only fragment returned the branded 404 on port 8010 and its draft page on port 8011.
- The public catalogue contains the two approved essays. The Ideas index and artwork treatments were exercised with local drafts and fixtures. Additional manuscripts, concepts, production illustrations, contributor contact details, and the production release await owner approval. Accessibility results are limited to the sampled browser states and automated rules.
