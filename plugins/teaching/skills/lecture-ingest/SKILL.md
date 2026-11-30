---
name: lecture-ingest
description: Turn lecture material into a faithful, agent-readable transcript — slide PDFs including hand-written annotations, and DOCX or text-first PDF scripts. Verbatim printed text, transcribed handwriting and every figure described in words, slide by slide, checked by adversarial verifiers against high-resolution tiles so fine handwriting and long numbers are not silently misread; optionally composed into one readable document per chapter. The first step of the teaching pipeline (lecture-analysis and lecture-build read its transcript). Profiles for a faithful transcript or for grounding an AI tutor. Use when someone wants slides or a lecture script turned into text an agent (or a screen reader) can use, wants handwritten lecture notes transcribed reliably, or before analysing a lecture.
argument-hint: "[lecture.pdf | lecture.docx | folder] [--chapters] [--profile faithful|tutor] [--lang de|en|auto] [--phase ingest|extract|verify|chapter]"
---

# Lecture ingest

The content layer of the teaching pipeline. It turns lecture sources into a **verified slide-by-slide transcript** that a reader who cannot see the slides can rely on: an AI tutor, a screen-reader user, and the other teaching skills — `lecture-analysis` reads it (and the page renders) instead of reading the PDF again, `lecture-build` cites it when adapting old slides. Everything on the slide is in the text — printed content verbatim, handwriting transcribed, each figure described as what it shows and what it teaches — and nothing is in it that was not on the slide.

On request it also composes **one readable document per chapter** (`--chapters`): the slide stream reorganised into a topical flow, for a tutor, an accessibility version or an archive.

**The hard case this skill exists for:** slides with hand-written annotations flattened into the PDF. Vision models downscale every image to about 1.15 megapixels before reading it, so a whole slide arrives at about 1240 px on the long edge whatever its DPI; fine handwriting (long digit strings, sub- and superscripts, small symbols) sits at the edge of legibility and is **misread without any warning**. The renderer therefore cuts content-bearing slides into overlapping tiles that each stay under the threshold and are read at native resolution, and verifier agents re-check the transcript against those tiles. Read `references/why-tiling.md` before changing render settings.

## Where things go

All work lives in the lecture's sidecar, shared with `lecture-analysis`:

```
<lecture-folder>/_analysis/
└── <chapter>/                    one per deck (or per master PDF)
    ├── 00_ingest/                pages/ (page-NNN.full.png, page-NNN.rRcC.png, page-NNN.txt), manifest.json
    └── 01_slides/batch-NNN.md    the verified slide transcript (the layer everyone reads)
<lecture-folder>/content/NN-<chapter>.md   chapter documents, only with --chapters
```

`<chapter>` is a short kebab id (`01-electric-charge`, or `course` for a whole-semester master PDF).

## Two source branches

**A · Slide PDFs (main path; handles handwriting).** For slide decks, especially ones annotated with a pen (PDF Annotator, tablet note apps): the ink is a raster overlay that `get_drawings()` and the text layer cannot see, so vision on tiles is the only way in.

**B · DOCX or text-first PDF scripts.** Extract the text (python-docx or pandoc) and any embedded images (`word/media/`); describe the images with vision; the text is the transcript. With `--chapters`, run synthesize and check as in branch A. A script without images needs no vision at all.

## Pipeline (branch A)

Work one chapter (one deck) at a time; chapters run in parallel.

### 1 · Ingest (deterministic, no model)

    .venv/bin/python <skill>/scripts/ingest_lecture.py "<lecture.pdf>" "<lecture-folder>/_analysis/<chapter>"

Writes `00_ingest/pages/`: `page-NNN.full.png` (layout anchor, long edge ~1540 px), `page-NNN.rRcC.png` (tiles, only for content-bearing slides), `page-NNN.txt` (text layer), and `manifest.json` (per page: ink density, class, tile list). The grid follows ink density: sparse → none, moderate → 2×2, dense → 2×3, tiles overlapping 8 %. Requires `pymupdf`, `pillow`, `numpy` in a project `.venv`. A corrupt or truncated PDF exits non-zero with "0 readable pages": ask for a re-export.

### 2–4 · Extract → verify → repair (the transcript)

Fill the prompts in `references/prompts.md` (the profile from `references/profiles.md` only matters for chapter documents; the transcript is always faithful). Then:

1. **Extract** — one background `Agent` per batch of ~6 slides, all in one message. Each reads the full page plus every tile, transcribes printed text and handwriting verbatim (digit strings cross-checked on tiles), describes every figure, writes `01_slides/batch-NNN.md`, and returns its handwriting slides. Keep the agents' names or IDs.
2. **Verify** — one background `Agent` per slide that is `dense` in `manifest.json` or reported as handwritten; each compares the slide's section with the tiles and returns `{slide, faithful, issues[], severity}`. Long numbers are checked character by character; counts are recounted.
3. **Repair** — send each batch's actionable verdicts with `SendMessage` to the extract agent that wrote it (it keeps its context of those slides), using the repair prompt. Repairs are surgical edits to the affected sections.

### 5 · Chapter document (only with `--chapters`)

Choose a profile (**faithful** by default, **tutor** for AI-tutor grounding). One `Agent` per chapter composes the document from the verified transcript (synth prompt); keep its name. A **check** agent then compares document and transcript, text against text: dropped slides, changed numbers, reworded claims, additions the profile does not allow. Send its findings back to the synthesis agent with `SendMessage`.

**Optional fast path:** if the `Workflow` tool is available, `scripts/ingest_workflow.js` runs the same stages pipelined across chapters (chapter B extracts while chapter A verifies). Pass `args = { chapters: [{ chapter, title, pagesDir, transcriptDir, outMd?, nPages, denseSlides }], batchSize, vars: { COURSE, LANGUAGE, SLIDE_WORD, SUBJECT_TERMS, POLICY, VOICE, FORMAT }, prompts: { extract, verify, repair, synth?, check? } }`, with the prompt texts and profile blocks copied from the two reference files; leave out `outMd` for a transcript-only run.

## Output

- **Always:** the verified transcript `_analysis/<chapter>/01_slides/`, one section per slide (type, printed, handwriting, visual, key message), plus the renders and tiles in `00_ingest/`. Report: slides per chapter, handwriting slides, slides verified, findings repaired, anything unreadable.
- **With `--chapters`:** one markdown file per chapter, ordered kebab names (`01-electric-charge.md`), in the folder the user names (default `<lecture-folder>/content/`), with references to slides as "(Slide N)" in the source language and one closing *italic* provenance line naming the works the slides credit.
- Language of the source unless the user asks otherwise.

## Gotchas

- **Downscaling is the whole reason for tiles.** Rendering a full slide at high DPI does not help; only crops under ~1.15 MP are seen at native resolution. Don't raise `--tile-mp` above ~1.15.
- **Pen annotations are raster.** Never treat `page-NNN.txt` as the content of an annotated deck.
- **Verifiers must be sceptical.** A confident, plausible, wrong number is the failure this skill exists to prevent; the verify prompt says so, keep it that way.
- **The transcript is ground truth downstream.** Fix errors there, not only in a chapter document or an analysis that read it.
- **Maths rendered with KaTeX** needs the KaTeX-safe rules in the tutor profile, and a render check over every maths span after the run.

## Files

- `scripts/ingest_lecture.py` — handwriting-aware renderer (full page + density-adaptive overlapping tiles)
- `scripts/ingest_workflow.js` — optional Workflow fast path
- `references/why-tiling.md` — why tiles, and the calibration behind the defaults
- `references/prompts.md` — extract, verify, repair, synthesize and check prompts
- `references/profiles.md` — chapter-document profiles: faithful, tutor
