PYTHON ?= $(shell if [ -x .venv/bin/python ]; then printf .venv/bin/python; else printf python3; fi)
PORT ?= 8000

# A proposal is chosen per command (make propose plan=...). A RELEASE_PROPOSAL left in
# the shell must never redirect make site, build or smoke away from dist/site/.
unexport RELEASE_PROPOSAL

.PHONY: validate site downloads build smoke test clean serve preview propose review new import ingest-release site-drafts downloads-drafts build-drafts

new:
	@if [ -z "$(kind)" ] || [ -z "$(title)" ]; then \
		echo 'Usage: make new kind=essay title="My New Essay"'; \
		exit 1; \
	fi
	$(PYTHON) scripts/new_publication.py --kind "$(kind)" --title "$(title)" $(if $(subtitle),--subtitle "$(subtitle)") $(if $(description),--description "$(description)") $(if $(slug),--slug "$(slug)") $(if $(author),--author "$(author)") $(if $(status),--status "$(status)") $(if $(tags),--tags "$(tags)") $(if $(formats),--formats "$(formats)")

import:
	@if [ -z "$(source)" ] || [ -z "$(kind)" ]; then \
		echo 'Usage: make import source=/path/to/file.md kind=essay'; \
		exit 1; \
	fi
	$(PYTHON) scripts/import_markdown.py --source "$(source)" --kind "$(kind)" $(if $(title),--title "$(title)") $(if $(subtitle),--subtitle "$(subtitle)") $(if $(description),--description "$(description)") $(if $(slug),--slug "$(slug)") $(if $(author),--author "$(author)") $(if $(status),--status "$(status)") $(if $(tags),--tags "$(tags)") $(if $(formats),--formats "$(formats)") $(if $(filter 1 true yes,$(dry_run)),--dry-run)

ingest-release:
	@if [ -z "$(source)" ]; then \
		echo 'Usage: make ingest-release source=/path/to/package [dry_run=1] [keep_stale=1] [allow_publish=1]'; \
		exit 1; \
	fi
	$(PYTHON) scripts/ingest_release.py --source "$(source)" $(if $(filter 1 true yes,$(dry_run)),--dry-run) $(if $(filter 1 true yes,$(keep_stale)),--keep-stale) $(if $(filter 1 true yes,$(allow_publish)),--allow-publish)

validate:
	$(PYTHON) scripts/validate_publications.py

site:
	$(PYTHON) scripts/build_site.py

site-drafts:
	INCLUDE_DRAFTS=1 $(PYTHON) scripts/build_site.py

downloads:
	$(PYTHON) scripts/export_downloads.py

downloads-drafts:
	INCLUDE_DRAFTS=1 $(PYTHON) scripts/export_downloads.py

build: validate site

build-drafts: validate site-drafts

smoke:
	$(PYTHON) scripts/smoke_check.py

test:
	$(PYTHON) -m unittest discover --start-directory tests --top-level-directory . --verbose

clean:
	rm -rf dist/site dist/preview dist/proposal dist/build
	mkdir -p dist
	touch dist/.gitkeep

serve:
	$(PYTHON) -m http.server $(PORT) --bind 127.0.0.1 --directory dist/site

preview:
	$(PYTHON) scripts/preview.py --port "$(PORT)" $(if $(id),--publication "$(id)") $(if $(filter 1 true yes,$(with_downloads)),--with-downloads) $(if $(filter 1 true yes,$(no_browser)),--no-browser)

propose:
	$(PYTHON) scripts/preview.py --proposal "$(plan)" --port "$(PORT)" $(if $(id),--publication "$(id)") $(if $(filter 1 true yes,$(with_downloads)),--with-downloads) $(if $(filter 1 true yes,$(no_browser)),--no-browser)

review:
	$(PYTHON) scripts/review_publication.py "$(id)" $(if $(concept),--concept "$(concept)")
