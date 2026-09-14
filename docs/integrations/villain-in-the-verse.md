# Integration: The Villain in the Verse

The first book to travel the release-bundle path, and the reason that path was
built. Nothing in the publishing machinery is specific to it: this document
records how one real writing workspace maps onto the generic contract in
[release-bundles.md](/home/matt/docs/bionic-writing-lab/docs/release-bundles.md), and what remains unresolved.

**Status: verified by dry run, not ingested.** See "Why not ingested" below.

The writing workspace at `/home/matt/docs/villain-in-the-verse` is read-only
from here. It was not modified to produce any of this.

---

## Producing a bundle

The workspace already implements the producing side, in
`scripts/villain_cli/handoff.py`, documented at `docs/agent/PUBLICATION-HANDOFF.md`.
Direct the output somewhere outside both repositories:

```bash
cd /home/matt/docs/villain-in-the-verse
python3 -m scripts.villain_cli handoff --publication book1 --output-dir /tmp/handoff
```

Then, from this repository:

```bash
make ingest-release source=/tmp/handoff/villain-in-the-verse dry_run=1
```

## Field mapping

Verified against a real package generated at workspace commit `080d93d`.

| Writing workspace | Bundle field | Here | Ownership |
|---|---|---|---|
| `artifact_slug` | `id`, `slug` | `id`, `slug` | workspace |
| `title` | `title` | `title` | workspace |
| `subtitle` | `subtitle` | `subtitle` | workspace |
| `build/pandoc-epub.yaml` `author:` | `author` | `author` | workspace |
| `kind: book` | `kind: book` | `kind: book` | workspace |
| `status: editorial` | `status: draft` | `status: draft` | negotiated |
| `releaseable: false` | `lifecycle.releaseable` | gates, provenance record | workspace |
| `build_sources` (19) | `sources` (19) | `sources` (19) | workspace |
| `manuscript_root` | `content/` | `content/books/villain-in-the-verse/` | workspace |
| `web.canonical_path` | `web_route` | `/books/villain-in-the-verse/` | **catalogue** |
| `web.tags` + slug | `tags` | catalogue's curated tags | **catalogue** |
| `subtitle` (placeholder) | `description` | catalogue's written description | **catalogue** |
| `rights.*` | `provenance.rights` | `provenance/villain-in-the-verse.json` | workspace |
| — | `provenance.files` | per-file origin in the provenance record | workspace |

What the dry run confirmed, against the parked manifest already in this repo:

- **19 sources arrive; the parked manifest's 20 are reconciled away.** The extra
  entry is `00-frontmatter.md`, the Author's Note removed from the publication on
  2026-08-27. The bundle is authoritative and the stale reference disappears.
- **The written catalogue description survives.** The bundle ships the subtitle
  as an explicit placeholder — the workspace records that its internal
  `web.description` is a repository label and must not ship as book copy.
- **The five fragment relationships survive**, and all five resolve to real
  publications here: `collective-punishment-as-coercion`,
  `bitter-water-as-control`, `coercion-with-gift-wrapping`,
  `cosmic-monarchy-fossilized`, `gods-name-on-the-letterhead`.
- **Curated tags and `order` survive.**
- **`target_words` survives**, which a plain Markdown import would have dropped.

## Why not ingested

The workspace repository is **private**. This repository is **public**.

`releaseable: false` keeps the book off the built site. It does not keep the
manuscript out of the repository, and a public repository is readable by anyone
regardless of what the site renders. Ingesting would move 78,534 words of an
unreleased book from a private repository into a public one — not by publishing
it, but by committing it.

That is a decision about the text, and it belongs to Matt, so ingestion now
refuses it by default. The gate is described in
[release-bundles.md](/home/matt/docs/bionic-writing-lab/docs/release-bundles.md#the-gates).

Three ways forward, none of which this session chose:

1. Keep the manuscript out until release, and ingest when the gate opens.
   Everything else can be built and previewed against a dry run.
2. Make this repository private, set `repository_visibility` to `private`, and
   ingest freely. The built site stays public either way.
3. Ingest deliberately with `--allow-unreleased-text`, accepting that the draft
   text becomes world-readable in git history.

Option 1 is the default and costs nothing today.

## Mismatches worth naming

**The workspace's `release` block does not travel.** It carries `edition`,
`publication_date`, `isbn`, `publisher`, `imprint`, `canonical_url`, and
`cover_asset` — every value currently `null` — and the handoff does not emit
them. This is consistent rather than broken: editions are catalogue-owned here,
so they are maintained in this repository's `editions` array, not imported. But
when a real print interior or EPUB exists, its **artifact path** will need to
reach an edition record, and nothing carries it today. That is the one genuine
extension the contract will need.

**`target_words` disagrees with the workspace.** The parked manifest here says
`80000`. The workspace's own `word_count` block gives a preferred maximum of
`68000` and a hard maximum of `72000`, against a current manuscript of ~78,534
words. `target_words` only drives a progress bar in `scripts/stats.py`, so
nothing is broken, but the number is stale and misleading. A catalogue-owned
field, so a person should correct it here.

**Reader-edition, sample, and accessibility metadata do not travel**, by design.
They describe how the workspace builds artifacts, and the publisher cannot act
on them.

**Rights travel and are retained** in the provenance record, including the KJV
territorial note: three Job quotations use the 1769 KJV, which is public domain
in the US but remains under Crown letters patent in the UK. Moot for a US-only
release; not moot for worldwide rights. That is a live constraint on any
territory decision, and it is recorded where a future edition can be checked
against it.

## Canonical route

`/books/villain-in-the-verse/` — unchanged, and asserted by both sides.
