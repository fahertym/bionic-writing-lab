# Provenance Records

One JSON file per publication received from another repository, written by
`scripts/ingest_release.py`.

A record answers, six months later, the only questions that matter about
borrowed text:

- which repository produced this, and which publication inside it
- which exact commit
- when the package was generated, and when it was ingested
- which source file produced each imported file
- the content digest now, and the one before it, so "has this fallen behind the
  writing repository?" has an answer

These are **publication-control information**, not catalogue metadata. They live
here rather than in `publications/` so the site build cannot render them: nothing
in `scripts/build_site.py` reads this directory, and the validator rejects a
publication manifest carrying a `provenance` or `rights` key.

Rights travel with the work and are retained here. A publisher that does not
receive a work's quotation permissions and territorial limits will eventually
publish something it had no right to.

Commit these files. They are the record. See
[../docs/release-bundles.md](/home/matt/docs/bionic-writing-lab/docs/release-bundles.md).
