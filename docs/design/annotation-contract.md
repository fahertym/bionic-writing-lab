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

A margin note is a Markdown footnote whose **identifier begins with `mn-`**.
Everything else stays an ordinary footnote.

```markdown
Put the stack down for a minute.

I want to show you the machine.[^mn-blamed-the-reader]

The wage share of national income has fallen since 1975.[^picketty-2014]

[^mn-blamed-the-reader]: The first two drafts of this opening blamed the reader.
    I caught it the third time. That is the whole trick of the essay and I
    nearly fell for it while writing it.

[^picketty-2014]: Piketty, *Capital in the Twenty-First Century*, ch. 6.
```

`mn-` marks an authored Bionic margin annotation. `[^picketty-2014]`, `[^1]`,
`[^note3]` remain ordinary footnotes and render as ordinary footnotes.

This matters because the writing is heavily sourced. A citation and a second
thought are different acts, and collapsing them would force one semantic role
into the other. The prefix buys the distinction without inventing custom
Markdown: a margin note is still a completely valid footnote everywhere else in
the world.

Identifiers after the prefix are words, not numbers, so a note survives having
paragraphs moved around it. Definitions may sit at the end of the section or the
end of the file.

For a note belonging to a whole section rather than a sentence, anchor the
heading — `## The Bruise {#the-bruise}` — and attach the marker to the heading.
Both parsers already agree on that form.

**No layout coordinates ever appear in manuscript Markdown.** The source says
*this note belongs to this thought*. Where it lands is computed at build time
from the position of the marker's containing block. The grid rows in the proof
files are hand-written because they are static mockups; production derives them.

## Placement

1. Parse to HTML; footnote markers keep their position in the flow.
2. Classify each marker by identifier: `mn-` is a margin note, anything else is
   an ordinary footnote and is left alone.
3. For each margin-note marker, find the containing top-level block.
4. Emit that block into the text column and its note into the margin column at
   the same grid row.
5. Several notes on one block stack in that row, in source order.
6. Below the margin breakpoint the rows are released and each note renders as a
   ruled interruption immediately after its block — which is what a marginal
   note is when there is no margin.
7. Ordinary footnotes keep their normal marker and collect in the usual footnote
   block at the end of the publication.

## Export

Authored annotations are never silently dropped from a non-web format.

| Format | Behaviour |
|---|---|
| Web | `mn-`: margin note beside its block, ruled interruption on narrow screens. Others: ordinary footnotes at the end |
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
- a bare `mn-` with nothing after the prefix
- a heading anchor referenced by a note that no heading declares

None of these are new machinery: they are the same style of dangling-reference
check the validator already performs for relationships, concepts, and paths.

## Why a prefix rather than a separate construct

The alternative was a custom block syntax, which the parser probe ruled out: any
form expressive enough to carry a role either breaks Python-Markdown or breaks
pandoc. A prefix costs one convention, is trivial to validate, and keeps the
source valid Markdown that renders sensibly in any other reader — including
GitHub, where this repository is public.

If the vocabulary ever needs more roles, the same mechanism extends without
changing what authors already typed.
