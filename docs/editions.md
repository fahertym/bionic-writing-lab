# Editions

An **edition** is a released form of a publication that exists in the world: a
paperback with an ISBN, an EPUB on a retailer, the free web edition you are
reading. It is optional. Most publications here have none, and never will.

Editions are deliberately separate from `output_formats`, which describes what
a build generates. A build can produce an EPUB for a piece that has never been
released in any form. Those are different facts and the model keeps them apart.

## Shape

```json
"editions": [
  {
    "format": "paperback",
    "status": "planned",
    "edition": "1st",
    "publisher": "",
    "isbn": null,
    "price": null,
    "currency": null,
    "distributor": null,
    "retailer_url": null,
    "direct_url": null
  }
]
```

Only `format` and `status` are required. Every other field is optional, because
every other field encodes a decision that may not have been made yet. Nothing in
this system invents an ISBN, a price, a date, a URL, or a distributor.

| Field | Notes |
|---|---|
| `id` | optional stable handle for one edition |
| `label` | overrides the derived display name |
| `format` | `web`, `epub`, `pdf`, `paperback`, `hardcover`, `audiobook` |
| `status` | `planned`, `in-production`, `announced`, `available`, `out-of-print`, `withdrawn` |
| `edition` | free text: `1st`, `2.0`, `Advance Reader` |
| `isbn` | ISBN-10 or ISBN-13, checksum-validated |
| `publication_date` | ISO `YYYY-MM-DD` |
| `price` / `currency` | a number and an ISO 4217 code, together or not at all |
| `publisher`, `imprint` | free text |
| `distributor`, `external_id` | the service that carries it, and its identifier there |
| `retailer_url`, `direct_url` | absolute `http(s)`, or a site-relative route |
| `cover_asset`, `artifact` | the cover, and the file that is this edition |
| `territory`, `note` | rights limits, and anything else worth saying |
| `print` | physical specification; print formats only. See [print-production.md](/home/matt/docs/bionic-writing-lab/docs/print-production.md) |

## What the validator refuses

A missing value is always fine. A wrong one is not.

- an ISBN that fails its checksum, because a wrong ISBN sends orders to another
  book, which is worse than no ISBN at all
- a price without a currency, or a currency without a price
- a date that is not an ISO date
- a URL that is neither absolute `http(s)` nor a site-relative route
- two editions of the same format and revision
- a `print` block on anything but a paperback or hardcover
- a `spine_width_in` with no `spine_source` naming where the measurement came
  from
- an edition marked `available` with no `direct_url`, `retailer_url`, `artifact`,
  or generated download to reach it
- an edition marked `announced` or `available` on a publication that is not
  `published`

That last rule is the important one. Edition state is distinct from publication
state, but it cannot contradict it. A work that has not been published has not
released an edition, whatever proof artifacts exist in a writing workspace.
Forthcoming editions are staged as `planned` or `in-production`, which is
exactly what those statuses are for.

## What readers see

`planned` and `in-production` are roadmap state. They stay out of public builds
the same way a draft publication does, and appear in draft preview with a badge.

`announced` and `available` can render as an action link. `out-of-print` and
`withdrawn` render as a note, never a link.

When an edition carries both a `direct_url` and a `retailer_url`, the direct
link wins. The reader relationship is worth more than the retailer's.

A digital edition on a publication that already generates that format needs no
URL at all: the build points it at the file it just produced.

## Distribution without lock-in

This repository owns the canonical record. External services are endpoints.

```text
publication
    ├── direct sale
    ├── one retailer
    └── another distributor
```

There is no commerce backend here and none is planned for v1. A static site
with verified external links is a complete answer for a first book. The
templates know nothing about any particular retailer: they render whatever
`distributor`, `retailer_url`, and `direct_url` happen to contain, so adding a
new channel is a manifest edit and nothing else.

Store an identifier or URL only once it is real and verified. An unreleased
placeholder on a public page is worse than an absent one.
