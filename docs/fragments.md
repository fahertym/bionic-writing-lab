# Fragments

Fragments are first-class publication kinds.

A fragment can be a self-contained distinction, an observation, a question, an aphorism, a reflection, or a compressed argument. Publication status describes editorial approval. Literary completeness belongs to the work.

A fragment can grow into another work through the normal editorial process. Use relationships such as `expands`, `responds_to`, and `excerpt_of` to record actual connections. Keep a published fragment’s own title and permanent URL when developing a later piece.

The fragment page adjusts the size of the thought to its length. Related ideas appear from visible concepts and publications. The open field, tension, and extracted compositions remain in the design proofs. The live design takes its typographic lead and contextual lettering from those proofs.

## Authoring

Create a new fragment with the normal scaffold:

```bash
make new kind=fragment title="Leave Who Alone"
```

This creates:

```text
content/fragments/leave-who-alone.md
publications/leave-who-alone.json
```

Fragments are single-file publications by default. New fragments default to `draft`, use `output_formats` of `site` and `markdown`, and default to `downloadable: false`.

## Importing

Import an existing Markdown note as a fragment:

```bash
make import source=/path/to/note.md kind=fragment
```

Imported fragments default to `status: imported`, obey dry-run and overwrite protection, and write import reports like other imported publications.

## Visibility

Fragments obey the normal lifecycle.

Normal public builds include only `published` fragments:

```bash
make build
```

Draft preview builds include all fragment statuses:

```bash
make build-drafts
INCLUDE_DRAFTS=1 make site
```

Draft, imported, review, private, archived, and superseded fragments do not leak into public search, listings, reading paths, concepts, relationship sections, feeds, or publication indexes unless the current build mode explicitly includes them.

## Organization

Fragments can appear anywhere a publication ID is valid:

- reading paths
- concepts
- publication relationships
- search
- generated publication indexes

They are general-purpose. They may eventually hold ICN-related governance notes, civic interface ideas, concept stubs, or explanatory arguments, but fragments are not ICN-specific. ICN is one future concept cluster and reading path, not the whole fragment system.
