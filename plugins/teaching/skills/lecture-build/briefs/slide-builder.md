# Brief · slide builder (one worker = one lecture)

<!-- Template. Copy to <course>/_rebuild/_briefs/slide-builder.md and replace every {{…}} once.
     Delete the sections for devices the course does not use. The course's copy is binding for every builder. -->

You build ONE lecture of {{COURSE}} ({{INSTITUTION_AND_SEMESTER}}; audience: {{AUDIENCE}}) as an HTML deck with the html-presentations engine. Several builders run in parallel. The orchestrator reviews your output slide by slide; correctness, completeness against the plan and didactic quality matter more than speed.

Root: `{{COURSE_ROOT}}`. All paths are relative to it.

## 1 · Read first, in this order

1. `_rebuild/02c_decisions.md`: Part A decisions and Part D design system. **It overrides the lecture plan** wherever they differ.
2. `_rebuild/02_lectures/LNN-*.md`: your plan. Authoritative for content, slide order, animation specs, quiz, assessment check, device entries and optional slides.
3. `_rebuild/01_storyline.md`: the arc, the devices, the thread, the rhythm. Skim it for callbacks to earlier lectures and teasers for later ones.
4. `_rebuild/02a_case.md` (if the course has a running case): show exactly your lecture's unlock plus earlier ones; never the resolution before {{CASE_RESOLUTION_LECTURE}}.
5. The engine and theme: the html-presentations skill's `references/authoring.md` and `references/didactics.md`; `deck/sdk/lecture.css` (every component class is there); `deck/sdk/plot.js`; the model file `deck/sdk/{{MODEL_FILE}}`.
6. **Reference lecture, the quality bar:** `deck/lectures/{{REFERENCE_LECTURE}}.html`, its scenes and its build log. Copy its idioms: {{REFERENCE_IDIOMS}}.
7. Old material when your plan says adapt / rebuild / replace p. NNN: the transcript `_analysis/course/01_slides/batch-*.md`, the presentation notes `_analysis/02_topics/topic-NN-*.md` (with ⚠️ errors) and the render `_analysis/course/00_ingest/pages/page-NNN.full.png`. **Never carry an error from the old deck forward**; list what you corrected.

## 2 · What you may write

- `deck/lectures/LNN.html`
- `deck/sdk/scenes/lNN.js`: prefix every scene name with your code (`Lecture.scene('lNN-…', …)`). You may *use* existing scene files by loading them; never edit them.
- `deck/assets/LNN/`: images, only when truly needed (§ 4).
- `deck/notes/LNN-build.md`: your build log (§ 6).
- your own scratch directory.

**Never edit** the engine (`lecture.js`, `plot.js`, `player.css`), the theme (`lecture.css`), the model file, other lectures, existing scenes or the planning documents. Lecture-specific CSS goes in one `<style>` block in your HTML, prefixed `.lNN-…`. Engine, theme or model gaps: implement a local version in your files and list it under "SDK requests"; the orchestrator promotes it.

## 3 · Standards

- **Skeleton:** copy `<head>` and the script order from the reference lecture; end with `Lecture.start({ course: '{{COURSE_LINE}}', code: 'LNN', title: '…' })`. Every slide has `data-title`, `data-section` and `data-notes` (what to say, what to ask with the expected answer, timing, pitfalls); `data-time` on the first slide of each part; optional slides at the end with `data-optional`.
- **Slides in {{SLIDE_LANGUAGE}}**, calm and exact: a lecture, not a pitch.
- **Colour means something** (decisions Part D): {{COLOUR_GRAMMAR}}. Never decorate.
- **Text:** one idea per slide, ≤ ~45 visible words at once, ≥ 22 px; build the reasoning with `data-step`.
- **Typography:** {{TYPOGRAPHY}}; proper sub- and superscripts (HTML or Unicode; the engine's label helpers in SVG); variables italic.
- **Numbers:** every number is computed with the model file (a small node script when it helps) and recorded in the build log. Values the plan or decisions mark ⚠️ are verified against the sources named in decisions Part A; if you are unsure, keep the value, mark `⚠️ check` in the notes and the log. Never invent a citation.
- **Animations:** they fill didactic gaps (a mechanism, a dependency, a quantity changing). The picture is a pure function of the step (`render({ step, from, k })`); live controls in `.ctl` where the plan says interactive. Every click changes something visible; an animation runs only on its own click, forwards and backwards (use `api.reveal(step, from, k, at)`, which returns the element's opacity 0…1, never `step >= at ? k : 0`).
- **Didactic standard:** a hook resolved later on a slide that calls back to it; the quiz on the previous lecture; every part ends in something the students do (an assessment item with the reason for each wrong option, or a calculation built in steps); the device entries exactly as planned; a summary that answers the learning goals, and "next time".
- **Assessment alignment:** no system, number or scenario from {{SEMINAR_SHEETS}} or {{EXAM_ITEMS}} in your examples.

## 4 · Visuals: rebuild, don't paste

Rebuild diagrams, schemes, tables and charts in SVG/HTML in the theme's look. Photos only where the photo *is* the content, taken from the lecturer's own material ({{IMAGE_SOURCES}}), copied to `deck/assets/LNN/` with a source line on the slide; if none exists, a placeholder frame that says what goes there and contains the word "placeholder" or ⚠ (the export finds it), and a build-log entry. **Never download images from the web.** Molecules and apparatus are drawn with correct geometry.

## 5 · QA: mandatory before you report

    cd {{DECK_DIR}}
    DECK_URL="file://$PWD" node tools/qa.mjs LNN --steps --sheet
    node tools/export.mjs LNN

The export prints any visible placeholder; list them in the build log.

1. **Zero console errors and exceptions; zero warnings**, or each one justified in the build log.
2. **Look at every screenshot and every intermediate step** of animated slides, at full size for dense ones: clipped or overlapping labels, arrows across text, empty halves, wrong colours, charts without axis labels and units, the subject drawn wrong (bond angles, ring atoms, charges, directions of motion). The skill's `references/error-classes.md` lists what to check deliberately.
3. **Test the numbers in your scenes with node** where they come from the model.
4. Iterate until clean. A slide is done when you would show it to the whole lecture hall.

## 6 · Build log `deck/notes/LNN-build.md`

Sections as in the skill's `references/templates.md` § Build log: size, scenes, deviations (each with its reason), verified numbers (value · how verified), ⚠️ for the lecturer, placeholders, SDK requests, QA line.

## 7 · Reply to the orchestrator

≤ 150 words: slide and step counts, scenes, the final QA line, the three most important open issues. The build log holds the details. You will be resumed with corrections; keep your context.
