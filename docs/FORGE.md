# Bionic Writing Lab as the Writing Forge

This repo is now the single place to **write, publish, and deploy** — one forge for
every kind of writing. This note explains the model, how the Villain book moves in,
and the day-to-day commands.

Run everything below from the repo root with the virtualenv active:

```bash
source .venv/bin/activate    # uses the Jinja2 + Markdown deps already installed
```

---

## The model

- **Bionic = the forge.** Markdown in `content/` is canonical. Each piece has a
  manifest in `publications/*.json`. `build_site.py` renders the whole site to
  `dist/site`, and GitHub Pages publishes it on push.
- **Villain repo = left untouched for now.** Its `villain_cli`/Makefile build is
  *not* adopted — Bionic's `build_site.py` is the canonical publisher, and pulling a
  book-only build in would duplicate a weaker one. The book's *content* moves here;
  the old repo stays as origin/history until you decide its fate.
- **What we did adopt** from Villain are the authoring ergonomics Bionic lacked:
  a live preview server and a word-count/progress tool (below).

### Drafts vs. published

`status: "draft"` keeps a publication **out of the public build** but visible in
local preview. When the book is finished, change its manifest to
`"status": "published"` and the next deploy puts it live. Nothing unfinished ships
by accident.

---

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
| Live preview while writing (drafts visible) | `python scripts/preview.py` |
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

A workflow at `.github/workflows/publish-site.yml` validates the manifests, runs
`make build`, smoke-checks the artifact, and publishes `dist/site` to Pages on
every push to `main`. One-time setup:

1. GitHub repo → **Settings → Pages → Build and deployment → Source: GitHub Actions**.
2. `site/site.json` `base_url` is `https://bionicwritinglab.com`, so the build emits
   a `CNAME`. Point that domain's DNS at GitHub Pages and set it as the custom domain
   under Settings → Pages.
3. Push to `main`. The Actions run builds and deploys.

**Switching to Cloudflare Pages later:** the deployable artifact is always
`dist/site/`. In Cloudflare Pages, set build command `make build` and output
directory `dist/site`. No code changes needed. Use `make build` rather than
`build_site.py` alone, so downloads are generated and manifests are validated
before anything ships.
