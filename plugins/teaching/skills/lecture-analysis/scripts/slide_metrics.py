#!/usr/bin/env python3
"""Per-slide presentation metrics from a lecture PDF's text layer (deterministic, no model).

The presentation pass judges text load and legibility from the slide images; these
numbers keep that judgement honest. Font sizes are scaled to a 1080-pixel-high
projection, the size a student in the room actually gets.

    python scripts/slide_metrics.py <lecture.pdf> <lecture-folder>/_analysis/<chapter>

Writes <chapter>/00_ingest/metrics.json: per page words, text lines, smallest and
median font size (px at 1080p, weighted by characters), share of characters below
18 px, embedded images and vector drawings. Pen annotations flattened into the page
are not in the text layer, so a handwritten slide reads as light here — the images
are the judge for those.
"""
import json
import statistics
import sys
from pathlib import Path

import fitz  # pymupdf

SMALL_PX = 18  # below this, text on a projected slide is hard to read from the back rows


def page_metrics(page):
    scale = 1080 / page.rect.height
    sizes, words, lines = [], 0, 0
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(s["text"] for s in line["spans"]).strip()
            if not text:
                continue
            lines += 1
            words += len(text.split())
            for span in line["spans"]:
                n = len(span["text"].strip())
                if n:
                    sizes += [span["size"] * scale] * n
    small = sum(1 for s in sizes if s < SMALL_PX)
    return {
        "words": words,
        "lines": lines,
        "min_font_px": round(min(sizes), 1) if sizes else None,
        "median_font_px": round(statistics.median(sizes), 1) if sizes else None,
        "small_text_share": round(small / len(sizes), 2) if sizes else 0,
        "images": len(page.get_images(full=True)),
        "drawings": len(page.get_drawings()),
    }


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__)
    pdf, chapter_dir = Path(argv[1]), Path(argv[2])
    doc = fitz.open(pdf)
    if doc.page_count == 0:
        sys.exit("0 readable pages")
    pages = {f"{i + 1:03d}": page_metrics(p) for i, p in enumerate(doc)}
    out = chapter_dir / "00_ingest" / "metrics.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"pdf": pdf.name, "small_px": SMALL_PX, "pages": pages}, indent=1))
    heavy = [k for k, v in pages.items() if v["words"] > 80]
    tiny = [k for k, v in pages.items() if v["small_text_share"] > 0.2]
    print(f"{len(pages)} pages -> {out}  ·  >80 words: {len(heavy)}  ·  >20% text under {SMALL_PX}px: {len(tiny)}")


if __name__ == "__main__":
    main(sys.argv)
