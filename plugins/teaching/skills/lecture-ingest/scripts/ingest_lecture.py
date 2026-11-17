#!/usr/bin/env python3
"""
ingest_lecture.py — handwriting-aware deterministic render pass for lecture slides.

Built for slide decks that carry hand-written annotations flattened into the page
(e.g. Keynote/PowerPoint exported through "PDF Annotator", where the ink is a raster
overlay, NOT vector paths — so get_drawings() is blind to it).

The fidelity problem it solves
------------------------------
Anthropic vision downscales any single image to ~1.15 MP / ≤1568 px long edge before
the model sees it. A 1024x768 slide therefore arrives at ~1240 px long edge no matter
what DPI you render — enough for layout and gist, but fine handwriting (long digit
strings, sub/superscripts, small symbols) sits right at the legibility edge and gets
SILENTLY MISREAD. The fix is tiling: render content-bearing slides as a grid of
overlapping high-DPI tiles, each kept just under the downscale threshold, so each tile
is seen at full native resolution (~2-2.5x the full-page linear resolution).

Tiling is driven by rendered-pixel DENSITY, not by trying to classify
handwriting-vs-figure (unreliable from pixels, and both benefit from zoom anyway):
  - near-empty slide (divider/title)      -> full page only
  - moderate content                      -> 2x2 tile grid
  - dense content (heavy ink / figures)   -> 2x3 tile grid
Tiles overlap (default 8%) so a stroke straddling a boundary survives whole in a
neighbour. The full-page render is always produced and is the agent's layout anchor;
tiles are the fidelity zoom.

Outputs into <out>/00_ingest/:
  pages/page-{NNN}.txt                 extracted text layer (often sparse on these decks)
  pages/page-{NNN}.full.png            full-page render, long edge ~--full-long-edge
  pages/page-{NNN}.r{R}c{C}.png        high-DPI tiles (only for content-bearing slides)
  manifest.json                        per-page profile, classification, tile list

Idempotent: skips pages whose outputs exist unless --force.

Usage:
  ingest_lecture.py <pdf> <out_dir> [--full-long-edge 1540] [--tile-mp 1.10]
                    [--overlap 0.08] [--force] [--max-pages N]
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

import fitz  # pymupdf
import numpy as np
from PIL import Image


def render_pix(page, zoom: float, clip: fitz.Rect | None = None) -> Image.Image:
    pm = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False)
    return Image.frombytes("RGB", (pm.width, pm.height), pm.samples)


def density_profile(page) -> dict:
    """Cheap pixel stats on a low-res render: how much non-background content,
    and how much of it is saturated colour (a handwriting fingerprint here)."""
    img = render_pix(page, zoom=0.5)  # ~512 px wide proxy, fast
    a = np.asarray(img).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    background = (r > 245) & (g > 245) & (b > 245)
    ink = ~background
    saturated = (mx - mn) > 60          # chromatic pixels (coloured ink / coloured figures)
    n = a.shape[0] * a.shape[1]
    return {
        "ink_frac": round(float(ink.sum()) / n, 4),
        "color_frac": round(float(saturated.sum()) / n, 4),
    }


def classify(prof: dict, text_len: int) -> str:
    ink = prof["ink_frac"]
    if ink < 0.02:
        return "sparse"      # divider / title slide -> full page only
    if ink < 0.12:
        return "moderate"    # -> 2x2
    return "dense"           # -> 2x3


GRID = {"sparse": (0, 0), "moderate": (2, 2), "dense": (2, 3)}  # (rows, cols)


def tile_rects(W: float, H: float, rows: int, cols: int, overlap: float) -> list[tuple[int, int, fitz.Rect]]:
    """Overlapping grid of clip rects in PDF points. overlap is fraction of a cell."""
    out = []
    cw, ch = W / cols, H / rows
    ox, oy = cw * overlap, ch * overlap
    for rr in range(rows):
        for cc in range(cols):
            x0 = max(0.0, cc * cw - ox)
            y0 = max(0.0, rr * ch - oy)
            x1 = min(W, (cc + 1) * cw + ox)
            y1 = min(H, (rr + 1) * ch + oy)
            out.append((rr + 1, cc + 1, fitz.Rect(x0, y0, x1, y1)))
    return out


def zoom_for_mp(rect: fitz.Rect, target_mp: float, max_long_edge: int = 1568) -> float:
    """Largest zoom keeping a tile under target_mp AND under the long-edge cap,
    so Anthropic vision does not re-downscale it."""
    w, h = rect.width, rect.height
    z_mp = (target_mp * 1e6 / (w * h)) ** 0.5
    z_edge = max_long_edge / max(w, h)
    return max(0.1, min(z_mp, z_edge))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("out_dir")
    ap.add_argument("--full-long-edge", type=int, default=1540)
    ap.add_argument("--tile-mp", type=float, default=1.10, help="target megapixels per tile")
    ap.add_argument("--overlap", type=float, default=0.08)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--max-pages", type=int, default=None)
    args = ap.parse_args()

    pdf_path = Path(args.pdf).resolve()
    if not pdf_path.exists():
        print(f"PDF not found: {pdf_path}", file=sys.stderr)
        return 2

    base = Path(args.out_dir).resolve() / "00_ingest"
    pages_dir = base / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(pdf_path))
    if doc.page_count == 0:
        print(f"ERROR: {pdf_path.name} has 0 readable pages (corrupt/truncated?).", file=sys.stderr)
        return 3

    n_pages = doc.page_count if not args.max_pages else min(doc.page_count, args.max_pages)
    records = []

    for i in range(n_pages):
        idx = i + 1
        pg = doc[i]
        W, H = pg.rect.width, pg.rect.height

        txt_path = pages_dir / f"page-{idx:03d}.txt"
        full_path = pages_dir / f"page-{idx:03d}.full.png"

        text = pg.get_text("text") or ""
        if args.force or not txt_path.exists():
            txt_path.write_text(text)

        prof = density_profile(pg)
        cls = classify(prof, len(text.strip()))
        rows, cols = GRID[cls]

        # Full-page render (layout anchor)
        if args.force or not full_path.exists():
            z_full = args.full_long_edge / max(W, H)
            render_pix(pg, z_full).save(full_path, optimize=True)

        # Tiles (fidelity zoom)
        tiles = []
        if rows and cols:
            for (rr, cc, rect) in tile_rects(W, H, rows, cols, args.overlap):
                tpath = pages_dir / f"page-{idx:03d}.r{rr}c{cc}.png"
                if args.force or not tpath.exists():
                    z = zoom_for_mp(rect, args.tile_mp)
                    render_pix(pg, z, clip=rect).save(tpath, optimize=True)
                tiles.append(tpath.name)

        records.append({
            "page": idx, "text_len": len(text.strip()),
            "n_images": len(pg.get_images()),
            "ink_frac": prof["ink_frac"], "color_frac": prof["color_frac"],
            "class": cls, "grid": f"{rows}x{cols}" if rows else "none",
            "full": full_path.name, "tiles": tiles,
        })
        print(f"  p{idx:>3} {cls:>8} ink={prof['ink_frac']:.3f} "
              f"col={prof['color_frac']:.3f} txt={len(text.strip()):>4} "
              f"grid={records[-1]['grid']} tiles={len(tiles)}")

    md = doc.metadata or {}
    manifest = {
        "pdf": str(pdf_path), "title": md.get("title", ""), "author": md.get("author", ""),
        "producer": md.get("producer", ""), "n_pages": n_pages,
        "full_long_edge": args.full_long_edge, "tile_mp": args.tile_mp, "overlap": args.overlap,
        "pages": records,
    }
    (base / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    n_tiled = sum(1 for r in records if r["tiles"])
    print(f"\ningest complete · {n_pages} pages · {n_tiled} tiled · "
          f"{sum(len(r['tiles']) for r in records)} tiles · out={base}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
