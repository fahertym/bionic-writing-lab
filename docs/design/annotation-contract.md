# Margin Annotations — Source Contract

How an authored margin note is written, placed, validated, and exported.

## The rule that comes first

**Margin notes are author content.**

The build system may *place* a note. It may never *write* one. Notes are never
invented from prose, never inferred, never generated from metadata, never
synthesised to fill a column. If a note says *"the first two drafts of this
opening blamed the reader"*, that sentence is Matt's.

This is enforced structurally rather than by policy: notes live in the author's
Markdown, so the build has no path by which it could originate one.

A note earns its place when it adds something the prose should not carry — a
second thought, a contradiction, a caveat, a joke, a memory, a provenance
clarification, a later correction, a connection found afterwards, an admission,
an unresolved question. **If the prose can absorb it, the prose should absorb
it.** A margin filled because the design has a margin is decoration, and this
contract exists partly to make that easy to refuse.

## What the stack actually supports

Tested against this repository's real pipeline rather than assumed: Python-Markdown
with `["extra", "fenced_code", "tables", "toc", "sane_lists"]` (so `attr_list` and
`footnotes` are live), and pandoc 3.1.3 reading `markdown+raw_tex+raw_html`.

| Candidate | Python-Markdown | pandoc | Usable |
|---|---|---|---|
| `## Heading {#a}` | `<h2 id="a">` | `<h2 id="a">` | **both — identical** |
| `## Heading {: #a}` | `<h2 id="a">` | leaks `{: #a}` into the title | no |
| paragraph + `{: #a}` | `<p id="a">` | leaks `{: #a}` into the text | no |
| `::: {.note ref=a}` | leaks the fence as literal text | native div | no |
| `[^a]` … `[^a]: body` | native footnote | native footnote | **both** |
| `> [!note](a)` | renders a stray link | renders a stray link | no |

Only two constructs survive both parsers untouched: **heading attributes** and
**footnotes**. That settles the syntax; nothing else is worth the custom parser
extension it would cost.

## The syntax

A margin note is a footnote. The marker marks the thought; the definition
carries the note.

```markdown
Put the stack down for a minute.

I want to show you the machine.[^blamed-the-reader]

[^blamed-the-reader]: The first two drafts of this opening blamed the reader.
    I caught it the third time. That is the whole trick of the essay and I
    nearly fell for it while writing it.
```

Identifiers are words, not numbers, so a note survives having paragraphs moved
around it. Definitions may sit at the end of the section or the end of the file;
Markdown does not care, and neither does the placement logic.

For a note belonging to a whole section rather than a sentence, anchor the
heading — `## The Bruise {#the-bruise}` — and attach the marker to the heading.
Both parsers already agree on that form.

**No layout coordinates ever appear in manuscript Markdown.** The source says
*this note belongs to this thought*. Where it lands is computed at build time
from the position of the marker's containing block. The grid rows in the proof
files are hand-written because they are static mockups; production derives them.

## Placement

1. Parse to HTML; footnote markers keep their position in the flow.
2. For each marker, find the containing top-level block.
3. Emit that block into the text column and its note into the margin column at
   the same grid row.
4. Several notes on one block stack in that row, in source order.
5. Below the margin breakpoint the rows are released and each note renders as a
   ruled interruption immediately after its block — which is what a marginal
   note is when there is no margin.

## Export

Authored annotations are never silently dropped from a non-web format.

| Format | Behaviour |
|---|---|
| Web | margin note beside its block; ruled interruption on narrow screens |
| PDF | pandoc footnote; a true sidenote if a template ever provides one |
| EPUB | pandoc's popup/endnote behaviour, unchanged |
| DOCX | Word footnote, editable |
| Markdown download | an ordinary footnote, legible and obviously attached |

Because the source *is* a footnote, every one of these is pandoc's existing
behaviour. No format-specific handling is required, which is most of the reason
to prefer this syntax over a prettier one.

## Validation

`validate_publications.py` should reject, with the publication and identifier
named:

- a marker with no matching definition
- a definition never referenced
- duplicate identifiers inside one publication
- an identifier that is not a slug
- a heading anchor referenced by a note that no heading declares

None of these are new machinery: they are the same style of dangling-reference
check the validator already performs for relationships, concepts, and paths.

## One deliberate non-decision

Every authored footnote becomes a margin note on the web. No prefix, no
convention, no manifest list distinguishing "footnote" from "margin note",
because on a reading site an aside attached to a passage belongs in the margin
whatever it is called. If that distinction is ever wanted, it can be added later
through the identifier or the manifest **without changing what authors type**,
which is the property worth protecting.
