# Bionic Writing Lab visual explorations

Four reproducible browser studies based on the editorial renaissance publishing engine.

| Direction | Design decisions |
| --- | --- |
| Electric Editorial | Neutral near-black, an electric emerald signal, heavy Inter Tight display and Newsreader prose. |
| Cosmic Humanism | Optical serif typography, generous space, violet and cyan, with room for speculative imagery. |
| Radical Modernism | Black and white, sharp section boundaries, condensed poster scale and a coral signal. |
| Bionic Editorial | The approved foundation for integration. Cursor wordmark, mixed-case display type, dark and light reading, selective art, typographic fragments and an ideas view. |

From the repository root with Python dependencies installed:

```sh
.venv/bin/python docs/design/prototypes/build.py
.venv/bin/python docs/design/prototypes/bionic/build.py
.venv/bin/python -m http.server 8012 --bind 127.0.0.1 --directory dist/prototypes
```

Open `/bionic/home-sparse.html` for the reference based on the two public works or `/bionic/home.html` for the larger fixture catalogue. The other route families are `/electric/`, `/cosmic/`, and `/radical/`, each with a home, essay, and fragment page. `bionic/marks.html` covers the wordmark system. Install Playwright separately to run `shoot.py` or `qa.py`, which save browser evidence under the ignored `dist/prototypes/` tree.

The builders read editorially published Markdown and clearly labelled fixtures from this repository. Prototype annotations, dates and issue labels, concept graphs, and illustrated placements are design demonstrations. The three SVG illustrations are prototype artwork awaiting editorial clearance. The typography files are the bundled Google Fonts subsets, with SIL Open Font License notices in `fonts/licenses/`. The wordmark source script outlines Inter Tight. Production integration takes the palette, hierarchy, and branding from Bionic Editorial and derives publication details from actual manifests and Markdown.
