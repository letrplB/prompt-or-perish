# Brief · lecture planner (one worker = one lecture)

<!-- Template. Copy to <course>/_rebuild/_briefs/lecture-planner.md and replace every {{…}} once.
     Delete the sections for devices the course does not use. The course's copy is binding for every planner. -->

You plan ONE lecture of {{COURSE}} ({{INSTITUTION_AND_SEMESTER}}; audience: {{AUDIENCE}}; exam: {{EXAM}}). The lecture will be built as an HTML deck with animated scenes. Your output is the **content plan** the slide builder implements; the orchestrator reviews it before any building starts.

Root: `{{COURSE_ROOT}}`. All paths are relative to it.

## 1 · Read first, in this order

1. `_rebuild/01_storyline.md`: the whole course, the rhythm, your lecture's row. Binding.
2. `_rebuild/02c_decisions.md`: Part A decisions and Part C corrections. **It overrides everything else.**
3. `_rebuild/02a_case.md` (if the course has a running case): your lecture unlocks specific lines. **Never name the resolution before {{CASE_RESOLUTION_LECTURE}}.**
4. The didactic review (`_analysis/03_didactic-review.md`) and the corrections list: known weaknesses and errors in the old slides. **Never carry an error forward.**
5. The assessment material for your topics: {{SEMINAR_SHEETS}}, {{EXAM_CATALOGUE_OR_ITEMS}}.
6. The old slides named in your prompt: the transcript (`_analysis/course/01_slides/batch-*.md`, verbatim with visual descriptions) and the presentation notes (`_analysis/02_topics/topic-NN-*.md`: ⚠️ errors, build and split suggestions). Open a render (`_analysis/course/00_ingest/pages/page-NNN.full.png`) only when they leave you unsure.
7. The model file `deck/sdk/{{MODEL_FILE}}`: compute numbers with it (`node -e` with `require`). A number that needs a function it lacks: mark it ⚠️ and list the function under open questions.
8. The reference plan `_rebuild/02_lectures/{{REFERENCE_PLAN}}`: the level of detail expected.

## 2 · Constraints

- **Time:** {{SLOT}} minutes; aim for **{{MAIN_SLIDES}} main slides** (a statement or divider counts as one) plus 3–6 optional buffer slides at the end.
- **Fixed rhythm** (storyline § 7): {{RHYTHM}}.
- **Language:** slide content in {{SLIDE_LANGUAGE}}; planning notes may be English.
- **Animations are the point of the rebuild.** For every slide where motion teaches (a process, a dependence on a parameter, a graph the exam asks students to read), specify it precisely: what moves and in which order, axes and units, live parameters, the aha moment, the model function behind the numbers. Never animate decoration.
- **Images:** prefer new drawings (SVG, scenes). Reuse an old image only when it is the lecturer's own or the photo *is* the content; give its old page. Replace stock photos, unsourced screenshots, textbook scans and watermarked images.
- **Correctness:** every number, formula and statement must be right; compute every number yourself with the model. Typography of the slide language ({{TYPOGRAPHY}}). When unsure, mark `⚠️ check` and list it under open questions.
- **Assessment alignment:** prepare the tasks mapped to your lecture; never use their systems or numbers in examples (another system of the same type). Assessment checks are written fresh, never copied.
- **Scope:** {{SCOPE_LIMITS}}.

## 3 · Output: write exactly one file, `_rebuild/02_lectures/LNN-<slug>.md`

Use the lecture-plan format of the skill's `references/templates.md`: header, learning goals (4–6, operationalised), arc, slide table (Type and Source vocabularies as given there), animation specs, quiz on the previous lecture, assessment check (2 items in the exam's format, with solution path and the reason for each wrong option), device entries (exact text), from the old deck (kept / adapted / replaced / cut / corrected), summary sentences, open questions (≤ 5).

## 4 · Reply

≤ 120 words: slide count, the three most important animations, conflicts with the storyline or decisions, model functions you need, open questions.
