# Why high-DPI tiling is mandatory for handwritten slides

This note records the empirical reasoning behind the renderer. Read it before changing
`ingest_lecture.py` render parameters.

## The constraint

Anthropic's vision API resizes every image **before the model sees it** so that the long
edge is ≤ ~1568 px and the total is ≤ ~1.15 MP. Rendering a slide at a higher DPI does
**not** give the model more detail — it is downscaled back down. A 1024×768 pt slide
therefore always arrives at roughly **1240 px on the long edge**, no matter the render DPI.

That resolution is fine for layout, printed text, and the gist of a figure. It is **not**
fine for fine hand-writing: long digit strings, sub/superscripts, small symbols, and dense
derivations sit right at the legibility edge and get **silently misread** — the model
returns a confident but wrong transcription. For a tutoring-grounding document that is the
worst possible failure: a plausible wrong number with no flag.

## The fix: tile so each crop is seen at native resolution

If a crop is itself ≤ ~1.15 MP / ≤ 1568 px long edge, it is **not** downscaled. So we render
content-bearing slides as an overlapping grid of high-DPI tiles, each sized just under that
threshold. A quadrant of a slide rendered to ~1210 px shows that quarter at ~2.4× the linear
resolution of the full-page view. That is the difference between reading
`1,602 176 634 × 10⁻¹⁹ C` and guessing it.

### Calibration (a fully hand-written derivation of Coulomb's law on one slide)
- Full page, any DPI → effective ~1240 px long edge → magenta constants borderline.
- 2×2 quadrant tile @ ~1.1 MP (1212×909) → constants unambiguous, character by character.

## Why annotated slide PDFs need it

Slides annotated in tools such as **PDF Annotator** (or exported from a tablet note app) often carry the lecturer's ink
**flattened into a raster overlay**, so `page.get_drawings()` returns nothing — you cannot
detect or vectorise the handwriting. It only exists as pixels. Vision on native-resolution
tiles is the only way in.

## Why density-driven tiling (not handwriting detection)

You cannot reliably tell "handwriting" from "textbook figure" from pixels, and you don't need
to: a dense figure with small axis labels benefits from the same zoom a derivation does. So we
tile by **rendered-pixel ink density**:
- `ink_frac < 0.02` → sparse divider/title → full page only.
- `0.02 ≤ ink_frac < 0.12` → 2×2 tiles.
- `ink_frac ≥ 0.12` → 2×3 tiles.
Tiles overlap ~8 % so a stroke straddling a boundary survives whole in a neighbour. The
full-page render is always produced as the layout anchor that lets the agent stitch tiles.

## Knobs

`--full-long-edge 1540` (anchor render), `--tile-mp 1.10` (per-tile budget; keep < 1.15),
`--overlap 0.08`. Raising `--tile-mp` above ~1.15 is self-defeating: the tile gets downscaled
and you lose the fidelity you tiled for.
