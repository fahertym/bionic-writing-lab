# Release Bundles

How a finished work arrives here from somewhere else.

Some writing is drafted in this repository. Longer work often is not: a book
gets its own repository, with its own revision history, its own editorial
process, and often its own production machinery. Bionic Writing Lab is the
publishing layer for that work, not its second home.

A **release bundle** is the interface. It is a copied directory. Not a
submodule, not an import path, not a remote read. Either repository can be
renamed, moved, or taken offline without breaking the other.

This document describes the contract from the receiving side. The producing
side is whatever the writing workspace wants it to be, as long as it emits this
shape.

---

## The boundary

A **writing workspace** owns the work: drafting, revision, voice, chapter
structure, source order, rights, production machinery, and the decision that
something is finished.

A **publishing layer** owns the catalogue: routes, public descriptions, tags,
concepts, reading paths, relationships, collections and series, editions,
distribution metadata, and the public site.

Neither reaches into the other. Nothing in this repository reads a writing
workspace during a build.

## Package shape

```text
<slug>/
  publication.json    identity and lifecycle, in this repo's schema
  provenance.json     where this came from, and what it is not
  content/            canonical Markdown at publisher-relative paths
  README.md           the contract, restated in place
```

`publication.json` is shaped to [`schema/publication.schema.json`](/home/matt/docs/bionic-writing-lab/schema/publication.schema.json).
`content/` ships Markdown byte for byte: a bundle that contains rendered HTML
has shipped a derivative, and the publisher can never re-render it.

## Preflight

Ingestion refuses a bundle before writing anything if any of this fails:

- `publication.json`, `provenance.json`, and `content/` are all present
- the manifest has `id`, `title`, `kind`, `slug`, `status`, `output_formats`
- `kind` and `status` are values this repository knows
- `id` and `slug` are lowercase, numbers, and dashes
- provenance carries `source_repo`, `source_publication_id`, `source_commit`,
  and `generated_at`
- every path in `sources` exists under `content/`
- no source path is absolute, duplicated, or traverses upward
- a single-file kind declares exactly one source
- a multi-file bundle declares `sources`

That last one matters more than it looks. Reading order is the one piece of
structure a publisher cannot infer and must not guess. A poem has no order; a
book's order is load-bearing. A bundle with several files and no declared order
is rejected rather than sorted alphabetically and hoped for.

## Field ownership

A re-ingest is a merge, not an overwrite. The alternative is a month of
catalogue work destroyed by a command that reports success.

| Owner | Fields | On re-ingest |
|---|---|---|
| Writing workspace | `id`, `kind`, `slug`, `title`, `subtitle`, `author`, `source`, `sources`, `output_formats`, `downloadable` | replaced |
| Publishing layer | `description`, `tags`, `order`, `date`, `updated`, `relationships`, `cover`, `artwork`, `social_image`, `author_ids`, `form`, `collection`, `series`, `members`, `editions`, `target_words`, `web_route` | preserved |
| Negotiated | `status` | see the gates below |

A bundle may name a `description`; it is used only when the catalogue has none.
A writing workspace rarely has approved catalogue copy, and a repository label
is not a book description.

`target_words` is in that table deliberately. It is read by
[`scripts/stats.py`](/home/matt/docs/bionic-writing-lab/scripts/stats.py) and carried by a live manifest, so dropping it
as "not a real schema field" would silently break a working tool. It is now
declared in the schema instead.

## Content reconciliation

Ingestion is not copy-over-the-top.

- Files the bundle carries are added or replaced.
- Markdown under this publication's own content root that the bundle no longer
  carries is **stale**, and is removed.
- Nothing outside that one content root is ever considered.

Stale removal only happens for a **managed** content root: one that a previous
ingestion created, evidenced by a record in `provenance/`. Markdown that was
authored by hand has no provenance record, so nothing in it is deleted
automatically. `--keep-stale` turns removal off for a managed root as well.

## Provenance

Every ingestion writes `provenance/<slug>.json`, which answers:

- which repository produced this, and which publication inside it
- which exact commit
- when the package was generated, and when it was ingested
- which source file produced each imported file
- the content digest, and the previous one, so "has this fallen behind?" has an
  answer

This is publication-control information, not catalogue metadata. It lives in
its own directory, which the site build never reads, so it cannot be rendered
onto a public page by accident. Manifests that carry a `provenance` or `rights`
key are rejected by the validator for the same reason.

## The gates

Three separate things have to agree before a bundle becomes public here, and
they guard two different exposures.

**Gate one, in the writing workspace.** A bundle can only assert a status its
own release process permits. A workspace whose release gate is closed emits a
non-public status whatever its internal manifest says.

**Gate two, on arrival.** This repository treats exactly one status as public:
`published`. An ingest clamps anything public down to `review` unless
`--allow-publish` is given. Publishing is a decision made here, by a person.
Ingesting is loading the dock, not opening the doors.

**Gate three, about the text rather than the site.** These are not the same
question, and conflating them is the mistake this gate exists to prevent. A
publication held at `draft` never appears on the built site — but its Markdown
still sits in this repository, readable by anyone who can read the repository.
When a writing workspace is private and its release gate is closed, copying its
manuscript into a world-readable repository publishes that text, whatever the
site does.

So `site/site.json` declares `repository_visibility`. When it is `public` and a
bundle reports `releaseable: false`, ingestion refuses and says why.
`--allow-unreleased-text` proceeds deliberately. An unset or unrecognised value
is treated as `public`, because failing safe means assuming the worst.

## Commands

```bash
make ingest-release source=/path/to/package dry_run=1
make ingest-release source=/path/to/package
```

Flags, when running the script directly:

| Flag | Effect |
|---|---|
| `--dry-run` | print the whole plan, write nothing |
| `--keep-stale` | keep managed Markdown the bundle no longer carries |
| `--allow-publish` | let a bundle asserting a public status arrive public |
| `--allow-unreleased-text` | let an unreleased manuscript into a public repository |

A dry run is genuinely non-mutating, and it reports the identity, source commit,
lifecycle, releaseable state, source count, target paths, every file added,
replaced, or found stale, which fields the bundle replaces, which the catalogue
keeps, the resulting status, and whether anything could become public.

Run it first. It exists so the answer is never a surprise.

## This is not the Markdown importer

[`scripts/import_markdown.py`](/home/matt/docs/bionic-writing-lab/scripts/import_markdown.py) takes loose Markdown and derives a
manifest from command-line flags. That is the right tool for a file with no
publishing history. It is the wrong tool here: a bundle brings its own manifest,
and a flag-derived one would overwrite catalogue work with generated
placeholders. The two paths stay separate on purpose.

Catalogue field ownership follows key presence, including explicitly empty fields. A bundle declaring a published status must report a boolean `lifecycle.releaseable: true`. Bundle content paths are relative and symlink-free.
