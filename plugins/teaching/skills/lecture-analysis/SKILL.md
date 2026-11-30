---
name: lecture-analysis
description: Analyse a lecture on top of its lecture-ingest transcript — an overview and topic plan, a presentation pass in which vision agents look at every slide image for how the content is presented (text load and legibility, the role and quality of figures, visual hierarchy and consistency, pacing and builds), a didactic review of the red line, and per-topic question banks. Writes into the lecture's `_analysis/` sidecar next to the transcript. Use when the user provides a lecture PDF (or an ingested lecture) and asks to analyse, critique didactically or for presentation, summarise its structure, or generate study questions.
argument-hint: "[lecture.pdf | lecture folder] [--phase 0|1|2|3|4|5|all] [--language auto|de|en] [--topics N]"
user-invocable: true
---

# Lecture analysis

The interpretation layer of the teaching pipeline. **`lecture-ingest` reads the content** (a verified slide-by-slide transcript plus page renders); this skill reads that transcript for *what* the lecture says and looks at the slide images for *how* it says it, then critiques both and writes questions. It never transcribes slides itself.

0. **Ingest** — run `lecture-ingest` (transcript only) if the lecture has no transcript yet
1. **Overview** — topic plan from the transcript, confirmed by you
2. **Presentation** — parallel topic agents look at every slide image: text load and legibility, figures, hierarchy and consistency, pacing and builds; plus a content check that flags errors in the slides (⚠️)
3. **Didactic review** — red line, gaps, order, and the presentation audit
4. **Questions** — a 10-question bank per topic, grounded in the transcript
5. **PDF export** (optional, no model) — the review and the question banks as clean PDFs

Phases are resumable through `manifest.json`; `--phase N` runs one.

## When to use

- A lecture PDF (or an already ingested lecture) and a request for an overview, a didactic or presentation critique, or study questions
- `/lecture-analysis <path>`
- Phase 1 of `lecture-build` (analysing the old slides before a rebuild)

## Inputs

- A lecture PDF, or a lecture folder whose `_analysis/<chapter>/01_slides/` already exists. Several decks of one course: ingest each deck as its own chapter, then analyse the chapters in order as one arc; or build one master PDF in date order and ingest it as chapter `course`.
- `--phase 0|1|2|3|4|5|all` — default `all`, with pauses.
- `--language auto|de|en` — output language; default the lecture's.
- `--topics N` — target number of topics.

DOCX or text scripts have no slides to look at: phases 1, 3 and 4 work on their ingest text, phase 2 is skipped.

## Sidecar layout

```
<lecture-folder>/_analysis/
├── manifest.json                 phase status, chapters, topic plan
├── <chapter>/                    written by lecture-ingest (+ metrics.json, phase 0)
│   ├── 00_ingest/                pages/ (page-NNN.full.png, tiles, page-NNN.txt), manifest.json
│   ├── 00_ingest/metrics.json    words, font sizes at 1080p, images per page
│   └── 01_slides/batch-NNN.md    the verified transcript: printed, handwriting, visual, key message
├── 01_overview.md                phase 1
├── 02_topics/topic-NN-<slug>.md  phase 2: per-slide presentation notes + topic summary
├── 03_didactic-review.md         phase 3
├── 04_questions/topic-NN-<slug>.questions.md
└── pdf/                          phase 5
```

`manifest.json`:

```json
{
  "title": "…", "language": "de",
  "chapters": [{"id": "course", "pdf": "<path>", "pages": 424}],
  "phases": {"0_ingest": {}, "1_overview": {}, "2_presentation": {}, "3_review": {}, "4_questions": {}},
  "topics": [
    {"id": 1, "slug": "atomic-structure", "title": "Atomic structure", "chapter": "course",
     "pages": [1, 35], "brief": "…",
     "presentation_path": "02_topics/topic-01-atomic-structure.md",
     "questions_path": "04_questions/topic-01-atomic-structure.questions.md"}
  ]
}
```

Each phase entry carries `status: done | pending | failed` and its artifacts. Read the manifest first on every invocation; create it if absent.

---

# Phase 0 — Ingest

If `_analysis/<chapter>/01_slides/` is missing, run the **lecture-ingest** skill on the PDF with its default work folder (`<lecture-folder>/_analysis/<chapter>/`), transcript only (no `--chapters`). Then, for every chapter:

```bash
.venv/bin/python <skill>/scripts/slide_metrics.py "<lecture.pdf>" "<lecture-folder>/_analysis/<chapter>"
```

Check that every page has a `page-NNN.full.png` and a transcript section. No pause.

---

# Phase 1 — Overview

Solo, main thread. Goal: a persistent overview and a topic plan you sign off on.

## 1.1 — Read the lecture as a whole

Read the transcript, every slide, in order: titles, types, key messages, and enough body to see the argument. Section dividers are `Type: divider` (or sparse slides with one large title). The first slides usually declare the structure (cover, outline, aims). PDF bookmarks help only when they are real headings (`python -c "import fitz; print(fitz.open('<pdf>').get_toc())"`); PowerPoint exports often have one per slide.

Detect the language from the transcript unless `--language` is given.

## 1.2 — Derive a topic plan

Group contiguous slide ranges into topics (`chapter` + `[start, end]`):

- **Contiguous only**, never across a gap.
- **Match the lecture's own granularity.** For a semester lecture on the chemistry of the elements the natural unit is one topic per main group plus atomic structure / periodic trends, hydrogen, transition metals (a few chunks) and coordination chemistry: 12–20 topics for 400 slides, not 8.
- **Dividers are strong boundary candidates.**
- **One theme an agent can hold in one head.** "Group 14" is right; "elements" is too broad; "carbon allotropes" is a slide-level subsection inside it.
- **Slug**: lowercase ASCII, hyphenated, ≤ 30 chars.
- **File names** carry the topic id zero-padded to two digits (`topic-01-<slug>.md`); the `lecture-build` briefs cite that form, and the PDF export orders the files by name.

`--topics N` overrides the target count.

## 1.3 — Write `01_overview.md`

```markdown
# Lecture overview — <title>

**Source**: <relative path(s)>  ·  **Slides**: <N>  ·  **Language**: <lang>  ·  **Generated**: <date>

## Course thesis (implicit)
One sentence: what is this lecture trying to teach overall?

## Structure as declared
The outline slide's wording if there is one; otherwise "no explicit outline".

## Topic plan
| # | Topic | Slug | Chapter | Slides | Brief |
|---|-------|------|---------|--------|-------|

## Notes for later phases
Divider style, language switches, heavy use of one representation, anomalous slides, handwriting-heavy stretches.
```

Write `topics` to the manifest, set `1_overview` done.

## 1.4 — Pause

> "Here's the topic plan. Adjust boundaries, merges or splits before the presentation pass? Reply 'go' to proceed."

---

# Phase 2 — Presentation (parallel topic agents, vision)

One background `Agent` per topic, all in one message (batches of ~8 for long lectures). Each looks at the slide **images** of its range for how the content is presented. The content itself is already in the transcript: agents cite it, they don't re-transcribe it.

## 2.1 — Presentation agent prompt

```
You are a lecture PRESENTATION analyst. You judge how slides present their content, not
whether the content is right. LANGUAGE: <language> — write in it.

LECTURE: <title>    TOPIC: <title> (#<id>), chapter <chapter>, slides <start>–<end>
INPUTS:
- Slide images: <sidecar>/<chapter>/00_ingest/pages/page-NNN.full.png  (look at EVERY one)
- Transcript (ground truth for content): <sidecar>/<chapter>/01_slides/batch-*.md, your slides only
- Metrics: <sidecar>/<chapter>/00_ingest/metrics.json  (words, min/median font px at 1080p,
  share of text under 18 px, images, drawings; handwriting is NOT in these numbers)
OUTPUT: <sidecar>/02_topics/topic-<NN>-<slug>.md  (NN = the topic id, two digits: 01, 02, …)

For EVERY slide, look at the image and judge four things:
1. TEXT LOAD AND LEGIBILITY — how much there is to read (use the metrics), whether it can be read
   from the back of a lecture hall (font size, contrast, handwriting size and colour), reading vs
   listening: does the slide compete with the speaker?
2. FIGURES — for each figure: its ROLE (carries the argument / evidence / illustration /
   decoration) and its QUALITY (labelled axes and units, readable labels, resolution, source
   credited, one message or several).
3. HIERARCHY AND CONSISTENCY — where the eye lands first and whether that is the point; whether
   the headline states the message or just names a topic; colours, symbols, notation and layout
   consistent with the neighbouring slides.
4. PACING AND BUILDS — how much new information the slide adds; whether it should be built up
   step by step, split, merged with a neighbour, or is a re-show ("= slide N").
Also give the slide TYPE and its MESSAGE in one sentence (start from the transcript's key
message; sharpen it if the image shows a different emphasis).
And one CONTENT CHECK, separate from the four above: if the slide states something wrong (a
wrong value or unit, a law misapplied, a wrong date or attribution, a quote that does not
exist), flag it with ⚠️ and why. You are not a full fact-checker; flag what a subject expert
would stop at, and say how sure you are.

Write exactly:

    # Topic <id>: <title> — presentation (slides <start>–<end>)

    > <n> slides · <k> with figures · <m> text-heavy (> 80 words) · <s> with small text

    ## Summary
    3–6 sentences: the topic's visual language, what works, the recurring problems, the two or
    three changes with the biggest effect.

    ## Slides

    ### Slide <n> · <title>
    **Type**: … · **Message**: …
    **Text**: <words> words, min <px> px — <verdict> 
    **Figures**: <role, quality — or "none">
    **Hierarchy**: <verdict>
    **Pacing**: <verdict; build / split / merge suggestion if any>
    **Flag**: <only if something should change: what and why, one line>
    **⚠️ Error**: <only if the content is wrong: what, why, how sure>

Rules: judge what you SEE; never rely on the transcript for layout. Be concrete ("y-axis
unlabelled", "three diagrams compete, the one the headline needs is smallest"), not generic
("could be clearer"). Most slides need one line per field; say "fine" when it is. A divider or
title slide gets one line.

Return: slides done, the three most common problems in this topic, ⚠️ errors found, slides
you could not judge.
```

## 2.2 — Aggregate and pause

Record the paths and each agent's top problems in the manifest (`2_presentation`), then show one line per topic and the recurring problems:

> "Presentation pass complete. Proceed to the didactic review and question banks? Reply 'go'."

---

# Phase 3 — Didactic review

Solo, main thread. Inputs: the transcript's key messages (the story), the topic summaries and flags from phase 2 (the presentation), the metrics. Look at slide images only to confirm a specific flag.

## 3.1 — Red line

Build the message list, one line per slide in order, and read it as a paragraph: a story or a topic dump? The implicit thesis? Weak transitions (slide N raises no question N+1 answers)? Concepts used before they are introduced, or introduced and never used?

## 3.2 — Gap audit

Concepts referenced before introduction; concepts that live only in text and never get a picture (weakly anchored); standard topics for this kind of lecture that are missing (suggest, don't insist).

## 3.3 — Order

Do topics build their dependencies forward? Specific reorders only if the gain is clear.

## 3.4 — Presentation audit

From phase 2: per topic, text-heavy slides, small text, figures that decorate instead of carry, headline-as-topic-label, inconsistent notation, slides that want a build or a split. Separate the systematic problems (a template, a habit) from single slides.

## 3.5 — Write `03_didactic-review.md`

```markdown
# Didactic review — <title>

**Generated**: <date>

## Implicit thesis
## Red line — does it read as a story?
## Strengths
## Weaknesses (ranked by impact)
1. **<issue>** — <description with slide refs>. <suggested fix>

## Presentation audit
| Topic | Slides | Text-heavy | Small text | Figures carrying / decorating | Headline = message | Build or split |
|-------|--------|------------|------------|-------------------------------|--------------------|----------------|

Systematic problems: … · Single slides: …

## Errors in the slides
Every ⚠️ from phase 2, with slide, what is wrong and the correction. These are what a rebuild must never carry forward.

## Gap audit
## Topic order
## Slide-level flags
≤ 20 slides worth a second look, ranked by impact, content and presentation together.
```

Set `3_review` done.

---

# Phase 4 — Questions

One background `Agent` per topic. Default mix per topic: 4 easy (remember, understand), 4 medium (apply, analyse), 2 hard (evaluate, create); accept another mix from the user.

```
You are a lecture-analysis QUESTION agent. Write a 10-question bank for ONE topic at mixed
difficulty, grounded in the topic's transcript. LANGUAGE: <language> — everything in it.

LECTURE: <title>   TOPIC: <title> (#<id>), chapter <chapter>, slides <start>–<end>
INPUT: <sidecar>/<chapter>/01_slides/batch-*.md, your slides only
OUTPUT: <sidecar>/04_questions/topic-<NN>-<slug>.questions.md  (NN = the topic id, two digits)

Mix: 4 easy, 4 medium, 2 hard (Bloom: remember/understand · apply/analyse · evaluate/create).
- Every question is answerable from these slides (outside knowledge only for distractors).
- Per question: stem, choices only when multiple choice fits, MODEL ANSWER, the SLIDE(S) it
  tests, the BLOOM LEVEL.
- Vary the form: short answer, multiple choice, true/false with justification, calculation,
  draw or describe a structure, predict the product, interpret a figure.
- Prefer reasoning over trivia ("Why is Cs the most reactive alkali metal?" beats "Name the
  alkali metals."). Hard questions integrate several slides.

Format (labels translated to the lecture's language):

    # Questions — Topic <id>: <title>
    > Source: slides <start>–<end> · <n> slides covered
    ## Easy
    ### Q1 — <short label> (Slide <n>, Bloom: remember)
    **Q**: …
    **A**: …
    ## Medium
    …
    ## Hard
    …

Return: question count, and whether the topic was too thin for 10 distinct questions.
```

Record the paths and thin-topic flags; set `4_questions` done. Final summary:

```
Lecture analysis complete · <title>
  0 · Ingest        → _analysis/<chapter>/  (<n> slides, transcript verified)
  1 · Overview      → 01_overview.md  (<k> topics)
  2 · Presentation  → 02_topics/
  3 · Review        → 03_didactic-review.md
  4 · Questions     → 04_questions/  (<10·k> questions)
Flags worth reviewing: …
```

---

# Phase 5 — PDF export (optional)

Deterministic, no model: the review and every question bank as A4 PDFs in `<sidecar>/pdf/`.

```bash
.venv/bin/python <skill>/scripts/render_pdfs.py "<sidecar>"
```

- `03_didactic-review.md` → `<prefix>-Didactic-Review.pdf`; `04_questions/*.questions.md` → `<prefix>-Questions-NN-<topic>.pdf`
- `--review-only`, `--questions-only`, `--include-topics` (also the presentation notes), `--prefix "…"`, `--chrome <path>`
- Prefix: `--prefix`, else the manifest title's leading acronym, else the parent folder name
- Templates: `templates/pdf-review.css`, `templates/pdf-questions.css` (green / amber / red difficulty bands); edit in place
- Needs `pandoc` and a Chromium-based browser (auto-discovered); TeX maths renders as MathML. HTML intermediates in `<sidecar>/.pdf-build/`, safe to delete.

---

# Resume, parallelism, pauses

- **Resume:** read the manifest; `--phase N` checks that upstream phases are done and refuses otherwise; without it, run the next pending phase. A failed phase is marked `failed` and retried alone next time.
- **Parallel:** phases 2 and 4 (one agent per topic, disjoint output files). Solo: 0 (it delegates to lecture-ingest), 1 and 3 (they need the whole lecture).
- **Pauses:** after phase 1 (topic plan) and after phase 2 (before review and questions).
- **Slide numbers are authoritative** across transcript, presentation notes, review and questions, so any agent can cite "slide 47".
- **Fix content errors in the transcript**, not here: if an analysis agent finds the transcript wrong, correct `01_slides/` (lecture-ingest's repair prompt) so every reader gets the fix.
- Python from a project-local `.venv` (`pymupdf` for the metrics).
