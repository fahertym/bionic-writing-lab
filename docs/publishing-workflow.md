# Publishing workflow

The shortest path from an idea to a public page. Everything here uses commands that already exist. The longer explanations live in [publication-lifecycle.md](publication-lifecycle.md), [release-bundles.md](release-bundles.md), and [design/bionic-editorial.md](design/bionic-editorial.md).

```text
Idea -> Draft -> Editorial review -> Author approval -> Publication -> (Archive)
```

## Before you start: the repository is public

`fahertym/bionic-writing-lab` is a public GitHub repository. The site only shows `published` work, but **every committed file is readable on GitHub at every status**. Treat a commit here as a release of the text, even when the page is a draft.

- Keep private drafts, conversations, and the historical archive in a private writing workspace, not here.
- Bring work here when you are willing for the text to be seen. A draft that should stay private can still be previewed locally without committing it.
- Work from another repository arrives as a release bundle (`make ingest-release`). Ingestion refuses unreleased text into this public repository unless you pass the explicit override.

## One-time setup

```sh
cd ~/docs/bionic-writing-lab-codex   # or any worktree of the repository
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The Makefile uses `.venv/bin/python` automatically when it exists. PDF downloads also need `pandoc` and `xelatex`.

## 1. Idea and draft

```sh
make new kind=essay title="The Exact Title"
# kinds: essay, fragment, poem, post, pamphlet, collection, series, book
```

This writes `content/<kind>s/<slug>.md` and `publications/<slug>.json` with `status: draft`. Write in the Markdown file. The manifest holds title, subtitle, description, tags, and status.

To bring in an existing Markdown file instead:

```sh
make import source=/path/to/file.md kind=essay dry_run=1   # look first
make import source=/path/to/file.md kind=essay              # status: imported
```

## 2. Preview while writing

```sh
make preview id=the-exact-title           # all statuses, live rebuild, http://127.0.0.1:8000
make preview PORT=8031 with_downloads=1 no_browser=1
```

The all-status preview writes to `dist/preview/`, carries a "Local preview" banner, and is never deployed. To see exactly what will ship:

```sh
.venv/bin/python scripts/preview.py --public --port 8030 --no-browser
```

If a port is busy, pick another (`PORT=8032`). Do not stop processes you did not start.

## 3. Editorial review

```sh
make review id=the-exact-title                     # readiness report
make review id=the-exact-title concept=coercion    # also attach an existing concept
```

Set `"status": "review"` in the manifest while the piece is being shaped. Review is still invisible on the public site.

## 4. Author approval and publication

Only the author makes something `published`. In `publications/<slug>.json`:

```json
"status": "published",
"date": "YYYY-MM-DD"
```

Set `date` to the real release date. For a later public revision, keep `date` and set `updated`.

Then verify and ship:

```sh
make test build downloads smoke
git switch -c publish/the-exact-title
git add content/ publications/
git commit -m "publish: The Exact Title"
git push -u origin publish/the-exact-title
gh pr create --base main --fill
gh pr merge --merge          # merging to main deploys
gh run watch                 # follow the Publish Site workflow
```

Merging to `main` runs `.github/workflows/publish-site.yml`, which tests, builds `dist/site/`, smoke-checks it, and deploys it to GitHub Pages at https://bionicwritinglab.com. Nothing that fails a step is deployed.

To feature a different work on the homepage, set `homepage_featured_publication_id` in `site/site.json`.

## 5. Revise, archive, withdraw

| Intent | Manifest change | Public effect |
| --- | --- | --- |
| Revise | edit Markdown, set `updated` | Same URL, new text |
| Archive | `"status": "archived"` | Removed from public surfaces |
| Supersede | `"status": "superseded"` | Removed; kept for provenance |
| Withdraw | `"status": "private"` | Removed from the site. The text stays in Git history. |

Each change ships the same way as step 4.

## Rollback

Every deployment is a commit on `main`. To undo one:

```sh
git switch main && git pull
git revert -m 1 <merge-commit>     # or: git revert <commit> for a direct commit
git push origin main               # redeploys the previous site
gh run watch
```

The Pages workflow only runs for `main`, so a rollback is always a new commit on `main`, never a force push.

## Bringing in the private workspace and archive later

The safe model is one-way and explicit:

1. Keep the creative workspace and historical archive in a **private** repository. Draft, research, and converse there freely.
2. When a piece is ready to be seen, export a release bundle from the workspace (see [release-bundles.md](release-bundles.md)).
3. Dry-run ingestion here: `make ingest-release source=/path/to/bundle dry_run=1`.
4. Ingest, preview, review, and approve through steps 2 to 4 above.

This repository owns the catalogue: descriptions, tags, order, dates, and relationships are never overwritten on re-ingest. The workspace owns the words. Corpus research such as `docs/library-reconstruction/` is evidence, not a slate; none of its working titles become manifests without an explicit decision.
