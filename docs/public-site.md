# Public site

Bionic Writing Lab publishes independent literary and intellectual work. Its founding author is Matt Faherty. The homepage leads with a selected published work and a short list of other writing. The Writing catalogue exposes populated shelves and discovery pages. Existing shelf URLs remain available for links and bookmarks.

## Publication presentation

Markdown in `content/` is the manuscript. The manifest assigns a structural `kind`, public status, and permanent route. An optional `form` is a reader-facing literary label such as “Dialogue” or “Prose poem”. It can distinguish works that share the same underlying structure. It appears in the byline context and search.

The dark reading room uses a graphite ground, ivory type, restrained sage, and amber authored notes. Newsreader is self-hosted as Latin variable WOFF2 in roman and italic with system fallbacks. The [SIL Open Font License](../site/assets/fonts/OFL-Newsreader.txt) ships with the files. The essay opens with a wide title field and narrows into reading. A single file with at least four level-two headings gets a collapsible contents list derived from its anchors. Multi-file works keep the full publication as canonical. Poems preserve stanza and line breaks. Fragments give the prose the largest type and can sit in an open field or carry an extracted treatment with existing concept context.

The optional `temperature` changes palette and emphasis within the system. Current values are `neutral`, `warm`, `hard`, and `technical`. Existing light and speculative designs are [proofs](design/identity-exploration.md) available for future work. The CSS also provides a paper treatment for printing.

## Bylines and contributions

Keep the manifest’s plain `author` byline for portability. Register an author under `authors` in `site/site.json` with a stable slug, public display name or pseudonym, and optional approved bio. A unique exact match links an existing plain byline to a profile. For joint work, add ordered `author_ids` to the manifest. Their display names drive the site byline, search, feeds, and document metadata. Profiles list only work visible in the current build.

The Contribute page explains editorial review. It opens a contact action when an owner-approved web URL is configured in `site/site.json` as `contribution_url`. Keep private correspondence, legal names used solely for agreements, and contributor rights records out of public manifests and the public repository. Preserve consent and attribution when planning editorial changes.

## Artwork

Optional `artwork` and `social_image` objects reference an approved raster file under `site/artwork/`, relative to that directory. Specify its actual `width`, `height`, and descriptive `alt`. Use `artwork` for an editorial image or book cover and `social_image` for a dedicated share crop. The site-wide social image is the fallback. Artwork may have `caption`, `credit`, and responsive `variants`, each with `src` and `width`. Supply variants at the same aspect ratio. The builder copies the referenced files for works included in the current build. The draft book cover demonstrates this contract.

Inline artwork can use standard Markdown images or a simple figure with a caption. Use an authorized public asset and descriptive alt text. `site/assets/` is the shared public asset tree. Use `site/artwork/` for work-specific covers and social images and `docs/design/proofs/` for artwork under exploration. Record license, origin, derivation, and permissions separately under the appropriate provenance boundary. Keep draft art requiring confidentiality outside this public repository.

## Discovery

Canonical pages and section links keep their existing URLs. JSON Feed and RSS syndicate the published works. The JSON Feed uses the standard `items` array. Programmatic catalogue consumers can use `publications.json`. Feed timestamps represent recorded publication and revision dates at midnight UTC, with missing dates omitted. The sitemap lists canonical public routes and active discovery pages. The static search page also supports multiword queries for authors, forms, and subjects.
