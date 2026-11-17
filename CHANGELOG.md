# Changelog

Both plugins share one version line.

## 1.0.0 — 2026-11-17

The repository becomes a Claude Code plugin marketplace with two plugins: `research-review` (paper-review, abstract-review, session-host, docx-forensics) and `teaching` (lecture-analysis, lecture-build, html-presentations, presentation-review, exam-solutions). Skills moved from `skills/` to `plugins/<plugin>/skills/`.

### Added
- **`html-presentations`** — the deck engine (internal engine version 1.6.0): click builds, state-driven scenes, presenter view with a ghost of the next click, offline and SCORM exports, screenshot QA. Ships the neutral theme; themes (`theme.json` + `theme.css` + fonts) and add-ons (`addon.json` + runtime scripts + tools) come from folders on a search path (`--addons-dir`, `HTML_PRESENTATIONS_ADDONS`). Hooks for add-ons and host pages: `Lecture.on('move' | 'ready' | 'scene-input')`, `Lecture.deck.goto/state`. Number formatting follows the deck language.
- **`lecture-build`** — build or rebuild a lecture course as animated decks with an agent team: ten phases, two ways in (existing slides, from scratch), templates with a worked example, optional patterns (frame device, running case, assessment alignment), error classes, checklists, recap decks, and briefs for planner, builder and recap-builder agents.

### Changed
- `session-host`, `exam-solutions`, `paper-review`: agents are started with the `Agent` tool and corrected with `SendMessage` (they keep their context); the experimental agent-teams tools are no longer required.
- `paper-review`: runs in the main conversation (no `context: fork`) so its three checkpoints actually pause for you.
- `presentation-review`: detects the deck's conventions (slide element, notes, stable IDs, numbering, builds and scene files) instead of assuming one HTML format.
- `exam-solutions`, `abstract-review`: install Python dependencies into a project `.venv`.

### Fixed
- `lecture-analysis`: `render_pdfs.py` accepts topic files without a sub-number.

## 2026-05-05 — first release

Seven skills under `skills/`, installed by copying: paper-review, abstract-review, presentation-review, lecture-analysis, session-host, exam-solutions, docx-forensics.
