"""Generate the Bionic Editorial marks as outlined SVG paths.

The wordmark is set in Inter Tight (OFL), instanced at a fixed weight, and
outlined so the logo never depends on a web font loading. The cursor is drawn,
not typed: a static insertion caret sized from the font's own metrics.

Requires system python3 with fontTools + brotli (woff2). Writes marks/*.svg.
    python3 docs/design/prototypes/bionic/make_marks.py
"""

from __future__ import annotations

import glob
import re
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).resolve().parent
FONT = glob.glob(str(HERE.parent / "fonts" / "InterTight-normal-*.woff2"))[0]
OUT = HERE / "marks"

WHITE, VOID, SIGNAL = "#F4F5F7", "#08090D", "#00F5A0"


class Setter:
    def __init__(self, weight: int):
        font = TTFont(FONT)
        self.font = instantiateVariableFont(font, {"wght": weight})
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.hmtx = self.font["hmtx"]
        self.upm = self.font["head"].unitsPerEm
        self.cap = self.font["OS/2"].sCapHeight

    def path(self, text: str, size: float, x: float, baseline: float, tracking: float):
        """Return (svg path data, advance width) for text at size px."""
        scale = size / self.upm
        pen = SVGPathPen(self.glyphs)
        cursor = 0.0
        for ch in text:
            name = self.cmap[ord(ch)]
            tp = TransformPen(pen, (scale, 0, 0, -scale, x + cursor, baseline))
            self.glyphs[name].draw(tp)
            cursor += self.hmtx[name][0] * scale + tracking * size
        return pen.getCommands(), cursor - tracking * size

    def ink_right(self, text: str, size: float, x: float, tracking: float) -> float:
        """Right edge of the last glyph's ink (not its advance)."""
        scale = size / self.upm
        advance = 0.0
        for ch in text[:-1]:
            advance += self.hmtx[self.cmap[ord(ch)]][0] * scale + tracking * size
        bp = BoundsPen(self.glyphs)
        self.glyphs[self.cmap[ord(text[-1])]].draw(bp)
        return x + advance + bp.bounds[2] * scale


def tidy(d: str) -> str:
    return re.sub(r"-?\d+\.\d+", lambda m: f"{float(m.group()):.1f}".rstrip("0").rstrip("."), d)


def svg(w, h, body, title, bg=None, rx=0):
    body = tidy(body)
    rect = f'<rect width="{w}" height="{h}" rx="{rx}" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" '
            f'role="img" aria-label="{title}"><title>{title}</title>{rect}{body}</svg>\n')


def caret(x, cap_top, baseline, size, colour=SIGNAL):
    """The cursor: a caret, not a block. Stem-weight wide, cap height plus a
    small descent so it reads as an insertion point sitting on the line."""
    w = size * 0.115
    top = cap_top - size * 0.02
    bottom = baseline + size * 0.09
    return f'<rect x="{x:.1f}" y="{top:.1f}" width="{w:.1f}" height="{bottom - top:.1f}" fill="{colour}"/>', w


def main() -> None:
    OUT.mkdir(exist_ok=True)
    heavy = Setter(820)
    label = Setter(600)
    S, TR = 200.0, -0.045
    base = S * 0.98
    cap_top = base - heavy.cap * S / heavy.upm

    # Full: Bionic▍ with "Writing / Lab" stacked against the baseline.
    word, _ = heavy.path("Bionic", S, 0, base, TR)
    right = heavy.ink_right("Bionic", S, 0, TR)
    cx = right + S * 0.07
    bar, bw = caret(cx, cap_top, base, S)
    lx = cx + bw + S * 0.11
    ls = S * 0.205
    l1, w1 = label.path("Writing", ls, lx, base - ls * 1.08, 0.01)
    l2, w2 = label.path("Lab", ls, lx, base, 0.01)
    W = lx + max(w1, w2) + 2
    H = base + S * 0.1
    for name, ink, stack in (("full", WHITE, "#B5BDCB"), ("full-light", VOID, "#3c4352")):
        body = (f'<path d="{word}" fill="{ink}"/>{bar.replace(SIGNAL, SIGNAL if ink == WHITE else "#00A86B")}'
                f'<path d="{l1} {l2}" fill="{stack}"/>')
        (OUT / f"wordmark-{name}.svg").write_text(svg(W, H, body, "Bionic Writing Lab"))

    # Compact: Bionic▍ alone (headers on reading pages, phones).
    Wc = cx + bw + 2
    for name, ink in (("compact", WHITE), ("compact-light", VOID)):
        colour = SIGNAL if ink == WHITE else "#00A86B"
        body = f'<path d="{word}" fill="{ink}"/>' + bar.replace(SIGNAL, colour)
        (OUT / f"wordmark-{name}.svg").write_text(svg(Wc, H, body, "Bionic Writing Lab"))

    # Monogram (large uses) and favicon (16-32px: heavier caret, bigger glyph).
    # Optically centred, not box-centred.
    for name, ms, cw_ratio in (("monogram", 330, 0.115), ("favicon", 380, 0.17)):
        M = 512
        mbase = M * 0.5 + heavy.cap * ms / heavy.upm * 0.5
        mcap = mbase - heavy.cap * ms / heavy.upm
        b_ink = heavy.ink_right("B", ms, 0, 0)
        gap = ms * 0.07
        cw = ms * cw_ratio
        x0 = (M - (b_ink + gap + cw)) / 2 - ms * 0.03
        bpath, _ = heavy.path("B", ms, x0, mbase, 0)
        top = mcap - ms * 0.02
        bottom = mbase + ms * 0.09
        mbar = f'<rect x="{x0 + b_ink + gap:.1f}" y="{top:.1f}" width="{cw:.1f}" height="{bottom - top:.1f}" fill="{SIGNAL}"/>'
        body = f'<path d="{bpath}" fill="{WHITE}"/>{mbar}'
        (OUT / f"{name}.svg").write_text(svg(M, M, body, "Bionic Writing Lab", bg=VOID, rx=M * 0.2))
    print("wrote", sorted(p.name for p in OUT.glob("*.svg")))


if __name__ == "__main__":
    main()
