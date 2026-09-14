# Print Production

A PDF is not a print-ready interior. Treating those as the same thing is how a
book arrives at a printer with the wrong trim, unembedded fonts, and margins
that vanish into the gutter.

This repository supports two production patterns and does not pretend they are
one.

## Pattern A: publisher-generated

```text
Markdown source -> pandoc defaults in site/pandoc/ -> PDF / EPUB / DOCX
```

The generic path. Good for essays, poems, pamphlets, collections, and books
with no specialised pipeline of their own. Kind-aware defaults live in
[`site/pandoc/defaults/`](/home/matt/docs/bionic-writing-lab/site/pandoc/defaults), close to pandoc's stable behaviour, and no PDF
engine or reference document is mandatory. If pandoc is missing, the build warns
and continues.

These are **reader-grade** artifacts. They are not print interiors and nothing
here claims otherwise.

## Pattern B: workspace-produced

```text
writing workspace -> release-gated, preflighted artifact -> edition record here
```

When a book project already has a mature production pipeline — its own
templates, filters, accessibility passes, preflight measurements — that pipeline
is authoritative. This repository records the resulting artifact as an edition
and does not regenerate it.

Do not force a specialised, measured print build through a weaker generic
renderer to make an architecture diagram look uniform. Uniform metadata is
worth having. Uniform rendering is not.

## Recording a print specification

A print edition can declare what it physically is, under `print`:

| Field | Meaning |
|---|---|
| `trim_width_in`, `trim_height_in` | finished page size; both or neither |
| `margin_top_in`, `margin_bottom_in` | vertical margins |
| `margin_inner_in`, `margin_outer_in` | mirrored margins; inner is the gutter side |
| `bleed_in` | bleed, where the interior needs it |
| `page_count` | measured, not estimated |
| `color` | `black-and-white`, `grayscale`, `color` |
| `paper`, `binding` | stock, and `perfect` / `case` / `saddle-stitch` / `coil` |
| `fonts_embedded` | whether every face is embedded and subsetted |
| `pdf_profile` | e.g. `PDF/X-1a:2001`, or `none` when none is claimed |
| `spine_width_in`, `spine_source` | spine, and where the number came from |
| `interior_artifact` | the print interior itself |
| `preflight_report` | the record of what was measured |

This is a **declaration of what an artifact is**, not a configuration that
generates one. It is the answer to "what did we send to the printer?", recorded
where it can be checked later.

## Spine width

`spine_width_in` requires `spine_source`, and the validator enforces it.

A spine is derived from page count, paper caliper, and binding. It changes when
any of those change. A spine width carried without a note saying where it came
from is how a stale measurement survives a reprint and ruins a cover. Naming the
printer template or the caliper measurement makes the number checkable, and
makes it obvious when it needs recomputing.

Cover and spine generation is out of scope here. When a printer's template or a
physical measurement is required, that boundary is real and this repository does
not paper over it.
