# Changelog

Both plugins share one version line.

## 1.0.0 — 2026-11-17

The repository becomes a Claude Code plugin marketplace with two plugins: `research` (paper-review, paper-miner, abstract-review, session-host, docx-forensics) and `teaching` (lecture-analysis, lecture-ingest, lecture-build, html-presentations, presentation-review, exam-solutions). Skills moved from `skills/` to `plugins/<plugin>/skills/`.

### Added
- **`paper-miner`** — literature mining into schema-checked datasets: discovery or pile triage, a mining schema composed with the researcher from a bundled vocabulary (`measurement-vocabulary/1`: measurands, methods, steps, component roles, quantity kinds with unit conversions; override with `--vocab-dir` / `PAPER_MINER_VOCAB`, project proposals merged on top) and reusable modules (paper, stages, gas physisorption, colloid size and charge), compiled to JSON Schema 2020-12 with `x-measurand` / `x-module` markers; an annotatable review page with feedback export; parallel extraction with vision-verified numbers and SI-gap flags; a record checker for schema and measurement rules; gated analysis.
- **`html-presentations`** — the deck engine (internal engine version 1.6.1): click builds, state-driven scenes, presenter view with a ghost of the next click, offline and SCORM exports, screenshot QA. Slide titles may mark sub- and superscripts (`H_2O`, `Ca^{2+}`); the footer and the slide index render them. Ships the neutral theme; themes (`theme.json` + `theme.css` + fonts) and add-ons (`addon.json` + runtime scripts + tools) come from folders on a search path (`--addons-dir`, `HTML_PRESENTATIONS_ADDONS`). Hooks for add-ons and host pages: `Lecture.on('move' | 'ready' | 'scene-input')`, `Lecture.deck.goto/state`. Number formatting follows the deck language.
- **`lecture-ingest`** — the first step of the teaching pipeline: slide PDFs (handwriting included) and lecture scripts → a verified slide-by-slide transcript in the lecture's `_analysis/` sidecar. Density-adaptive high-resolution tiles against vision downscaling; extract → adversarial verify → repair on the transcript, then optional chapter documents (synthesize → check) with profiles `faithful` and `tutor`; optional Workflow fast path.
- **`lecture-build`** — build or rebuild a lecture course as animated decks with an agent team: ten phases, two ways in (existing slides, from scratch), templates with a worked example, optional patterns (frame device, running case, assessment alignment), error classes, checklists, recap decks, and briefs for planner, builder and recap-builder agents.

### Changed
- `lecture-analysis` builds on `lecture-ingest` instead of rendering and transcribing slides itself: phase 0 runs the ingest, the old detail phase becomes a **presentation pass** in which vision agents judge every slide image (text load and legibility with measured font sizes, figure role and quality, hierarchy and consistency, pacing and builds) and flag content errors; the didactic review gains a presentation audit and an errors list. `scripts/ingest_pdf.py` is replaced by `scripts/slide_metrics.py`.
- `lecture-build` reads the transcript and the presentation notes (`_analysis/course/01_slides/`, `_analysis/02_topics/`).
- The plugin `research-review` is now `research`.
- `html-presentations` neutral theme: all class and token names in English (`.question`, `.answer`, `.stamp`, `.trial`, `.derivation`, `.credit`, `--wave`, `--particle`, …); the component list is at the top of `theme.css`.
- `session-host`, `exam-solutions`, `paper-review`: agents are started with the `Agent` tool and corrected with `SendMessage` (they keep their context); the experimental agent-teams tools are no longer required.
- `paper-review`: runs in the main conversation (no `context: fork`) so its three checkpoints actually pause for you.
- `presentation-review`: detects the deck's conventions (slide element, notes, stable IDs, numbering, builds and scene files) instead of assuming one HTML format.
- `exam-solutions`, `abstract-review`: install Python dependencies into a project `.venv`.

### Fixed
- `lecture-analysis`: `render_pdfs.py` accepts topic files without a sub-number.

## 2026-05-05 — first release

Seven skills under `skills/`, installed by copying: paper-review, abstract-review, presentation-review, lecture-analysis, session-host, exam-solutions, docx-forensics.
