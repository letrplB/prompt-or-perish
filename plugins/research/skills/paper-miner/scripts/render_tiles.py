#!/usr/bin/env python3
"""
render_tiles.py — high-resolution, vision-ready render of specific PDF pages.

Why this exists
---------------
Anthropic vision downscales any single image to ~1.15 MP / <=1568 px long edge
before the model sees it. A full journal page rendered at any DPI therefore arrives
at ~1240 px long edge — fine for layout, but the small digits in a results TABLE or
the axis ticks / data points of a FIGURE sit right at the legibility edge and get
SILENTLY MISREAD (a capacity of 152 read as 132, a 10^-11 read as 10^-1).

The fix is tiling: render the page as a grid of OVERLAPPING tiles, each kept just
under the downscale threshold, so every tile is seen at full native resolution
(~2-2.5x the full-page linear resolution). The full-page render is always produced
as the layout anchor; tiles are the fidelity zoom.

Use in paper extraction
------------------------
An extraction agent that has pulled a number from the (possibly garbled) text layer
and needs to VERIFY it against a table/figure — or that hit a scanned/garbled PDF —
renders the relevant page(s) and Reads the tiles:

    .venv/bin/python scripts/render_tiles.py PAPER.pdf 5 7
    # prints the output dir; then Read <dir>/page-005.full.png + <dir>/page-005.r*c*.png

By default each PDF renders into its OWN per-paper folder co-located with the PDF:
<pdf-dir>/_render_tiles/<pdf-stem>/ . So many papers can be rendered CONCURRENTLY
without overwriting each other's page-NNN.* files or manifest, the renders sit next
to the sources (easy to find and sweep), and a .gitignore is dropped in _render_tiles/
so the (large, transient) PNGs are never committed. The full-page render and its tiles
for a paper live together in that one folder. Delete _render_tiles/ when done.
Pass --out DIR to override; an explicit --out is used verbatim.

Pages default to a 2x2 grid; pass --dense for 2x3 (data-heavy tables/figures).
Idempotent: skips existing outputs unless --force.

Usage:
  render_tiles.py PDF [PAGES ...] [--out DIR] [--all] [--dense]
                  [--tile-mp 1.10] [--full-long-edge 1540] [--overlap 0.08] [--force]
  PAGES are 1-based page numbers. --all renders every page.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

import fitz  # pymupdf
from PIL import Image


def render_pix(page, zoom: float, clip: "fitz.Rect | None" = None) -> Image.Image:
    pm = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
    return Image.frombytes("RGB", (pm.width, pm.height), pm.samples)


def tile_rects(W, H, rows, cols, overlap):
    """Overlapping grid of clip rects in PDF points; overlap is a fraction of a cell."""
    out, cw, ch = [], W / cols, H / rows
    ox, oy = cw * overlap, ch * overlap
    for rr in range(rows):
        for cc in range(cols):
            out.append((rr + 1, cc + 1, fitz.Rect(
                max(0.0, cc * cw - ox), max(0.0, rr * ch - oy),
                min(W, (cc + 1) * cw + ox), min(H, (rr + 1) * ch + oy))))
    return out


def zoom_for_mp(rect, target_mp, max_long_edge=1568):
    """Largest zoom keeping a tile under target_mp AND under the long-edge cap,
    so vision does not re-downscale it."""
    w, h = rect.width, rect.height
    return max(0.1, min((target_mp * 1e6 / (w * h)) ** 0.5, max_long_edge / max(w, h)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("pages", nargs="*", type=int, help="1-based page numbers")
    ap.add_argument("--out", default=None,
                    help="output dir; default: <pdf-dir>/_render_tiles/<pdf-stem>/ so renders sit "
                         "beside the sources and concurrent papers never collide")
    ap.add_argument("--all", action="store_true", help="render every page")
    ap.add_argument("--dense", action="store_true", help="2x3 grid (data-heavy pages) instead of 2x2")
    ap.add_argument("--tile-mp", type=float, default=1.10)
    ap.add_argument("--full-long-edge", type=int, default=1540)
    ap.add_argument("--overlap", type=float, default=0.08)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    pdf = Path(args.pdf).resolve()
    if not pdf.exists():
        print(f"PDF not found: {pdf}", file=sys.stderr); return 2
    doc = fitz.open(str(pdf))
    if doc.page_count == 0:
        print(f"ERROR: {pdf.name} has 0 readable pages (corrupt/truncated?).", file=sys.stderr); return 3

    if args.out is None:
        # per-PDF folder co-located with the source; stems are unique within a dir, so no hash
        # needed and no collision across concurrent papers.
        base = pdf.parent / "_render_tiles"
        out = base / pdf.stem
        out.mkdir(parents=True, exist_ok=True)
        gi = base / ".gitignore"  # keep the large, transient PNGs out of git
        if not gi.exists():
            try: gi.write_text("*\n")
            except OSError: pass
    else:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
    out = out.resolve()
    rows, cols = (2, 3) if args.dense else (2, 2)
    pages = range(1, doc.page_count + 1) if args.all else [p for p in args.pages if 1 <= p <= doc.page_count]
    if not pages:
        print("No valid pages requested. Give 1-based page numbers or --all.", file=sys.stderr); return 2

    records = []
    for idx in pages:
        pg = doc[idx - 1]
        W, H = pg.rect.width, pg.rect.height
        full = out / f"page-{idx:03d}.full.png"
        if args.force or not full.exists():
            render_pix(pg, args.full_long_edge / max(W, H)).save(full, optimize=True)
        tiles = []
        for (rr, cc, rect) in tile_rects(W, H, rows, cols, args.overlap):
            tp = out / f"page-{idx:03d}.r{rr}c{cc}.png"
            if args.force or not tp.exists():
                render_pix(pg, zoom_for_mp(rect, args.tile_mp), clip=rect).save(tp, optimize=True)
            tiles.append(tp.name)
        records.append({"page": idx, "grid": f"{rows}x{cols}", "full": full.name, "tiles": tiles})
        print(f"  p{idx:>3}  {full}  (+{len(tiles)} tiles, {rows}x{cols})")

    (out / "render_manifest.json").write_text(json.dumps(
        {"pdf": str(pdf), "tile_mp": args.tile_mp, "overlap": args.overlap, "pages": records},
        indent=2, ensure_ascii=False))
    print(f"\nrendered {len(records)} page(s) for {pdf.name}")
    print(f"OUTPUT DIR: {out}")
    print(f"Read <dir>/page-NNN.full.png for layout, <dir>/page-NNN.r*c*.png tiles for fine numbers.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
