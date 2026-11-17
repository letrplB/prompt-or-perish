# Vision granular reading & supplementary-information handling

Two extraction-time realities that silently corrupt a dataset if ignored:
1. The numbers you want live in **tables and figures**, where text extraction fails or
   downscaled vision misreads them.
2. A large fraction of the numbers live in the **Supplementary Information**, which you
   usually don't have at extraction time.

Both must be handled by *every* extraction agent, not patched afterward.

---

## A. Vision granular reading (verify tables & figures at native resolution)

### The failure mode

- PDF **text extraction** silently mangles characters: `µg` → `mg` (a 1000× error),
  sub/superscripts collapse (`10⁻¹¹` → `10-11` or `1011`), merged table columns, lost
  minus signs. A capacity of **152** becomes **132**; a diffusion coefficient of
  **10⁻¹¹** becomes **10¹¹**.
- **Whole-page vision** doesn't save you: Anthropic vision downscales any image to
  ~1.15 MP / ≤1568 px long edge before the model sees it. A full journal page arrives at
  ~1240 px long edge regardless of render DPI — fine for layout, but the small digits in a
  results table or the axis ticks of a figure sit at the legibility edge and get **silently
  misread**.

### The fix — tile the page

`scripts/render_tiles.py` renders the page as a grid of **overlapping** tiles, each kept
just under the 1.15 MP threshold, so each tile is seen at full native resolution (~1.6×
the full-page linear resolution for a 2×2 grid, more for 2×3). The full-page render is the
layout anchor; the tiles are the fidelity zoom.

```bash
# render page 5 (a results-table page) and page 7 (a figure) for verification:
.venv/bin/python scripts/render_tiles.py PAPER.pdf 5 7 --out /tmp/v
#   then Read /tmp/v/page-005.full.png   (layout)
#        Read /tmp/v/page-005.r*c*.png   (fine numbers, native res)
# data-dense table/figure page -> add --dense for a 2x3 grid
```

### When an extraction agent must use it (rule, not option)

- **Any number that feeds a headline result** (capacity, retention, lattice parameter,
  rate, barrier, concentration) — verify the parsed value against the table/figure tile
  before recording it.
- **Whenever a unit prefix is suspicious** (an implausibly large mass-per-volume, a
  power-of-ten that looks off) — render and read the prefix visually.
- **Garbled or image-only text layer** — render the page and read tiles instead of trusting
  `get_text()`.
- Record in `extraction_notes` which figures/tables were vision-verified, so coverage is
  auditable. The grounding `quote` for a figure datum is the caption/label text; the
  `location` is the figure/table id.

The extraction subagent therefore needs `.venv/bin/python` (PyMuPDF + Pillow), `Bash`,
and `Read`. Render on demand per paper — don't pre-tile the whole corpus.

### Escape hatch: structure→SMILES from drawn reaction schemes

Native VLM vision (Opus 4.8) reads scheme *text* — reagents, solvents, conditions,
stoichiometry — reliably, so use it by default. The one residual gap is **OCSR**:
transcribing a *drawn* skeletal structure to canonical SMILES (dense/fused rings,
stereochemistry). If a run needs structure→SMILES from drawn schemes *at scale* and VLM
transcription proves unreliable, the deterministic fallback is **RxnScribe / OpenChemIE**
(pix2seq; bbox-grounded reactants/products/conditions with SMILES via bundled MolScribe).
Heavy — PyTorch + HF checkpoints + a figure-region crop pre-step — so don't pull it in
unless that specific failure mode shows up. `github.com/thomas0809/RxnScribe`.

---

## B. Supplementary-information handling (extract now, flag, follow up)

### The reality

Per-sample crystallographic tables (Rietveld lattice params), GITT diffusion values,
electrolyte formulations, mass loadings, and full method details are routinely **SI-only**.
At first-pass extraction you typically have the main article but not the ESI. Do **not**
block on it and do **not** guess.

### The rule (every agent, every paper)

1. **Extract everything the main text supports**, fully grounded.
2. **Flag the gap** in the paper block's `known_gaps` — machine-readable so the follow-up
   run is programmatic:
   ```json
   "paper": {
     "known_gaps": {
       "needed": true,
       "items": [{"text": "per-sample Rietveld lattice params (Tables S1-S5)"},
                 {"text": "GITT D values (Fig S7)"},
                 {"text": "electrolyte salt/solvent/conc (Experimental, SI)"}],
       "reference_hint": "aenm202203126-sup-0001-suppmat.pdf"
     }
   }
   ```
   Be specific: name *what* is in the SI and *which* SI float, so the human knows exactly
   which ESI files to fetch and the follow-up agent knows exactly what to pull.

### The follow-up SI run

After the main run, query the dataset for `paper.known_gaps.needed == true`, hand the human that
list (with `reference_hint`), and once the ESI PDFs are collected, run a **second,
narrow extraction pass** that reads only the SI and **fills the flagged fields** on the
existing records (merge, don't re-extract the whole paper). This is the same fan-out
machinery pointed at SI files with a "fill only these flagged fields" prompt.

### Don't throw ESI away in Phase 0

The DOI-dedup in corpus triage can mistake an **ESI PDF for a duplicate** of its main
article (same DOI, different bytes). Before deleting any same-DOI item, check for
`ESI`/`SI`/`suppmat`/`sup-`/`mmc` in the filename — if it's supplementary, **rescue it**
next to its main article (e.g. `…_SI.pdf`); it is exactly the data the SI follow-up
needs. (Calibration run: one ESI was caught this way and rescued; the rest of
the same-DOI items were genuine re-downloads.)

---

## Heuristics

- **Trust tiles over text for any number that matters.** Text extraction is a lossy OCR you
  didn't ask for.
- **`µ` vs `m` is the classic silent killer** — always visually verify a suspicious
  mass-per-volume prefix.
- **SI-only is a flag, not a failure.** A well-flagged gap is recoverable in one narrow
  follow-up pass; a silently-guessed value is a corrupted datapoint forever.
- **The ESI is data, not a duplicate.** Protect it through dedup and restructuring.
