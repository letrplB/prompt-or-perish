---
name: lecture-build
description: Build or rebuild a university lecture course as animated HTML decks with an agent team — from existing slides or from scratch — through ten phases (sources, analysis, course storyline, binding decisions and design system, per-lecture plans, engine and model, parallel builds, screenshot QA, refinement with the lecturer, teaching and export), plus short recap decks for seminars. The lecturer decides; agents draft, compute, draw and fix. Use when someone wants to turn a lecture or a whole course into html-presentations decks, plan lectures slide by slide, or run worker agents that build lectures in parallel.
argument-hint: "[course folder] [--from-slides | --from-scratch] [--phase 0-9]"
---

# Lecture build

Turns a lecture course into animated HTML decks with the `html-presentations` engine. An AI agent builds good lecture slides when three things are fixed first:
- **what** the lecture must say (analysis and plan),
- **how** it must look (a small design system with a colour grammar),
- **how** it gets checked (a QA tool that renders every slide and every click).

The lecturer's time goes into decisions, not into building: is this the right hook, is this value correct, does this derivation stay on the board. The agents' time goes into drafting, computing, drawing and fixing. Each lecture is one HTML file; each animation is a scene whose picture depends only on the click; every number on a slide comes from a model file, so it can be recomputed and checked.

## Two ways in

| | From existing slides | From scratch |
|---|---|---|
| Start | old decks, handouts, lecture notes with board work | a module description, a syllabus, an exam catalogue, a textbook's chapter list |
| Phase 1 | `/lecture-ingest` transcribes the old slides, `/lecture-analysis` reviews them | skipped, or used on related material (a colleague's deck, a textbook chapter) |
| Planning | every slide row names its old page (keep · adapt · rebuild · replace · new) | every row is `new`; the plan carries more of the content |
| Main risk | carrying an old error forward (decisions Part C lists corrections) | scope creep and invented facts (every number from the model, ⚠️ for anything unsure) |

## Phases

| # | Phase | Output | Who decides |
|---|---|---|---|
| 0 | Collect sources | slides, notes, seminar and exam tasks, a timetable check | lecturer |
| 1 | Analyse the old lecture | `_analysis/` (verified transcript, presentation notes, didactic review, question banks) | agent; the lecturer reads the review |
| 2 | Storyboard the course | `_rebuild/01_storyline.md` (+ `02a_case.md` for a running case) | lecturer approves the spine |
| 3 | Decisions and design system | `_rebuild/02c_decisions.md` (binding) | lecturer answers Part B |
| 4 | Plan each lecture | `_rebuild/02_lectures/LNN-<slug>.md` | lecturer strikes or adds rows |
| 5 | Engine and model (with phase 3) | the deck, its theme, a model file for every number | — |
| 6 | Build | `deck/lectures/LNN.html`, `deck/sdk/scenes/lNN.js`, build logs | — |
| 7 | QA and review | screenshots of every slide and step, review ledger | agents loop until clean |
| 8 | Refine with the lecturer | small edits, one click at a time | lecturer |
| 9 | Teach and publish | presenter setup, student export (SCORM for an LMS) | lecturer |

Phase 5 starts as soon as the design system stands, so planners in phase 4 already compute with the model file. Read `references/phases.md` for each phase: what goes in, the prompt that starts it, what the lecturer does, and the traps. Phases 0–4 work with any slide tool; phases 5–9 use `html-presentations` (its SKILL.md, `references/authoring.md`, `references/didactics.md` for the slide-level rules, and the deck's own `tools/qa.mjs` and `tools/export.mjs`, which create_deck/sync_engine install into the deck and which run from the deck folder).

## Agents

- **The orchestrator** (the main conversation) writes the storyline and decisions with the lecturer, builds the **first lecture itself** as the vertical slice that sets the quality bar and shakes out engine gaps, then reviews every later lecture slide by slide against its plan and the decisions, recomputes key numbers, and keeps a review ledger (`deck/notes/_review.md`).
- **Planner agents** (phase 4) and **builder agents** (phase 6) work one lecture each, in parallel, from the briefs in `briefs/`. Copy a brief into the course (`_rebuild/_briefs/`) and fill its placeholders once; the course's copy is then binding for every worker. Start each worker with the `Agent` tool in the background; send corrections with `SendMessage` to the same agent so it keeps its context. A cheaper model is usually enough for builders once the plan is detailed; the orchestrator's review is where judgement goes.
- **File ownership** makes parallel work safe: a builder writes only its lecture, its scene file (scene names prefixed with the lecture code), its assets and its build log, never the engine, the theme, the model file or another lecture. Engine and model gaps go under "SDK requests" in the build log; the orchestrator promotes them.

## Filling in the briefs

Copy each brief into `_rebuild/_briefs/` and replace its `{{…}}` placeholders once, after phases 2–3:

| Placeholder | Example |
|---|---|
| `{{COURSE}}`, `{{INSTITUTION_AND_SEMESTER}}`, `{{AUDIENCE}}`, `{{EXAM}}` | General Chemistry I · University X, 1st semester · ~250 students from chemistry, biology, pharmacy · written exam, single choice + calculations |
| `{{COURSE_ROOT}}`, `{{DECK_DIR}}` | absolute path of the course folder · `{{COURSE_ROOT}}/_rebuild/deck` |
| `{{COURSE_LINE}}` | the course name as the footer shows it (passed to `Lecture.start({ course })`) |
| `{{SLOT}}`, `{{MAIN_SLIDES}}`, `{{RHYTHM}}` | 90 · 30–36 · storyline § 7 in one line |
| `{{SLIDE_LANGUAGE}}`, `{{NOTES_LANGUAGE}}`, `{{TYPOGRAPHY}}` | English · English · decimal point, true minus, space before units, italic variables |
| `{{MODEL_FILE}}` | `model.js` (phase 5) |
| `{{REFERENCE_LECTURE}}`, `{{REFERENCE_PLAN}}`, `{{REFERENCE_IDIOMS}}` | the vertical slice (e.g. L08) and its plan · the component classes and scene patterns it uses, listed by name |
| `{{COLOUR_GRAMMAR}}` | decisions Part D in one line |
| `{{CASE_RESOLUTION_LECTURE}}` | the first lecture allowed to name the case's resolution |
| `{{SEMINAR_SHEETS}}`, `{{EXAM_ITEMS}}` / `{{EXAM_CATALOGUE_OR_ITEMS}}`, `{{TUTORIAL_OR_EXAM_VERSIONS}}`, `{{SEMINAR_PLAN}}`, `{{SEMINAR_LABEL}}` | paths to the sheets, exam items and seminar timing · the label for recap sections (e.g. "Seminar") |
| `{{IMAGE_SOURCES}}`, `{{SCOPE_LIMITS}}`, `{{NOTE_LABEL}}` | where the lecturer's own images are · topics that belong to another course · the label of the recap's "note" line (e.g. "Note") |

## Optional patterns

`references/patterns.md` describes three devices that make a course hang together: a **frame device** that returns in every lecture (e.g. a card that puts each model on trial), a **running case** revealed lecture by lecture (and never solved early), and **assessment alignment** (every lecture prepares the seminar and exam tasks without pre-solving them). Choose them in phase 2; they then appear in the decisions, every lecture plan and every brief.

## References

- `references/phases.md` — phases 0–9 in detail, with prompts
- `references/templates.md` — storyline, decisions, lecture plan and build log, each with a short worked example (an invented first-year chemistry course; lecture: reaction rates)
- `references/patterns.md` — frame device, running case, assessment alignment
- `references/error-classes.md` — recurring errors and how to catch each
- `references/checklists.md` — when a slide, a lecture and a recap deck are done
- `references/recap-decks.md` — 10-minute recap decks that open a seminar
- `briefs/lecture-planner.md`, `briefs/slide-builder.md`, `briefs/recap-builder.md` — worker briefs with placeholders

## Course layout

    <course>/
    ├─ sources/                 old decks, notes with board work, seminar and exam tasks (phase 0)
    ├─ master.pdf               all old decks in teaching order (phase 1 input; page-map.json beside it)
    ├─ _analysis/               phase 1 output: the transcript (`course/`, lecture-ingest) and the analysis (lecture-analysis)
    └─ _rebuild/
       ├─ 01_storyline.md       phase 2
       ├─ 02a_case.md           phase 2, only with a running case (references/patterns.md)
       ├─ 02c_decisions.md      phase 3, binding: overrides every lecture plan
       ├─ 02_lectures/LNN-….md  phase 4, one per lecture
       ├─ _briefs/              the course's filled-in worker briefs
       └─ deck/                 an html-presentations deck: lectures/, sdk/ (engine, theme, model, scenes/), assets/, notes/, tools/

Planning documents can be in English while the slides are in the course's language; the slide language sets the typography rules (decimal comma, quotation marks, how a mistake box is labelled) that go into the decisions.
