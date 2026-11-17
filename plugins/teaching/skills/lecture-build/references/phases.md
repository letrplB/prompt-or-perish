# Phases 0–9

Each phase names its input, its output, the prompt that starts it, what the lecturer does, and the traps seen in real courses. File names follow the course layout in SKILL.md; `LNN` is a lecture code (L01, L02, …).

---

## 0 · Collect sources

**From slides:** the decks or handouts as shown to students, one per lecture day; any version with the lecturer's handwriting or board work (these show what is **derived live**: those derivations stay live in the new deck as a built-up derivation that also appears finished in the handout); seminar and tutorial sheets (they define what students must be able to **calculate**); old exams; the textbook's chapter list.

**From scratch:** the module description and learning outcomes, the exam catalogue or past exams, the seminar sheets if they exist, the textbook, the timetable.

**Check completeness against the timetable before phase 1.** One line per lecture date → source file, checked by the lecturer. A missing deck (e.g. a guest lecturer's) makes the later review wrong ("no thermodynamics anywhere") and everything built on it — storyline, seminar plan, lecture plans — inherits the error for weeks.

## 1 · Analyse the old lecture

Run `/lecture-analysis` (the sibling skill; `--phase all`, `--language` of the slides) on the whole semester as one arc, not lecture by lecture. Its phase 0 runs `/lecture-ingest` first, which writes the verified slide transcript the rest of the course work cites:

> Analyse `master.pdf` as ONE semester. Map every seminar task to the slides that prepare it.

For several decks, first build one master PDF in date order in the course root, with a page map beside it (`page-map.json`: page range → lecture date → lecturer). Ingest it as one chapter named `course`, so the transcript lands in `_analysis/course/` and the analysis next to it in `_analysis/`, where every brief expects them. **A deck found later is appended, not inserted**: inserting shifts every page reference already written into the transcript, review, question banks and plans. The page map records the teaching position.

Outputs used later: page renders (`_analysis/course/00_ingest/pages/page-NNN.full.png`), the verified transcript with every slide's printed text, handwriting, visuals and one-sentence message (`_analysis/course/01_slides/`), per-topic presentation notes with ⚠️ errors, build and split suggestions (`_analysis/02_topics/`), the didactic review (`_analysis/03_didactic-review.md`), question banks.

**The lecturer reads the review.** It is the one document of this phase meant for them: scope problems (a lecture that overflowed into the next), errors (a missing factor, wrong dates, a law misapplied, invented quotes), missed chances (static curves where a dynamic would teach).

From scratch: skip, or analyse the closest existing material (a colleague's deck, the textbook chapter) to find the conventional order and the known pitfalls.

## 2 · Storyboard the course

> Read the didactic review, the presentation notes, the transcript and the seminar task index. Write `_rebuild/01_storyline.md`: audience and constraints, the spine of the course (one idea that carries all lectures), the recurring devices (references/patterns.md), a quantitative thread, one row per lecture day (guiding question, device and thread entries), reorder proposals from the review, and the per-lecture rhythm. Planning doc in English, slides in <language>.

Template and example: references/templates.md § Storyline.

- **Spine:** one sentence the whole course argues; ideally the lecturer's own stance made explicit (their opening lecture usually contains it).
- **Thread:** a quantity or scale that fills up across lectures and prepares a later one (an energy scale in kJ/mol filled with photons, ionisation and lattice energies, intermolecular forces).
- **Rhythm per lecture:** hook (resolved later, with a vote) · quiz on the last lecture · build · the frame device · one seminar-style exercise · summary and "next time" · optional buffer slides.

With a running case, write the whole case now as `_rebuild/02a_case.md` (template: references/templates.md § Running case): every line, the lecture that unlocks it, the resolution and the first lecture allowed to name it.

**The lecturer's job:** accept or change the spine and the devices. They appear in every lecture.

## 3 · Decisions and design system

`_rebuild/02c_decisions.md` **overrides the lecture plans** and is binding for every worker. Four parts (template: references/templates.md § Decisions):

| Part | Content |
|---|---|
| A · Decisions | scope cuts, constants and data sources, notation, quotes and images, examples per audience |
| B · Questions for the lecturer | everything the agent cannot decide: a debatable value, a didactic choice, a scope cut |
| C · Corrections to the old slides | page · old · new. The rebuild never carries an error forward |
| D · Design system | colour tokens with one meaning each, type, layout, component list |

**Deriving the design from the lecturer's slides:** look at a handful of renders and write down the grammar they already use (title style, which colour asks and which answers, which colour stands for which model or species, dividers). Make it strict: a colour means one thing everywhere, including inside animations. Pick type that renders the subject: a text face plus a maths face with italic variables; Greek letters from the maths face if the text face draws ν like v. Then pick or build an `html-presentations` theme (its `references/themes.md`) that implements it.

**The lecturer's job:** answer Part B. Short answers are enough ("use 2.36", "keep the old derivation").

Start phase 5 now: once Part D stands, the deck, the theme and the model-file skeleton can exist, so the planners in phase 4 compute with them.

## 4 · Plan each lecture

> Plan lecture LNN (date; old pages from the page map) as `_rebuild/02_lectures/LNN-<slug>.md` in the format of references/templates.md § Lecture plan: header, operationalised learning goals, the arc in one paragraph, the slide table, animation specs, quiz on the previous lecture, assessment check, device entries, summary sentences. Compute every number with the model file; a number that needs a function the model lacks gets ⚠️ and the function goes under open questions. Respect `02c_decisions.md`.

Run one planner agent per lecture in parallel with `briefs/lecture-planner.md` once the storyline and decisions stand; plan the first lecture yourself.

Rules that hold across courses:
- **90 minutes ≈ 30–36 main slides**, plus 3–6 optional buffer slides at the end.
- **Check the old material for overflow.** If the next lecture's handout repeats slides, the old plan did not fit; cut there.
- **Every animation fills a didactic gap:** a quantity changing, a mechanism, a comparison with measurement. No decoration.
- **Every part ends in something the students do:** a vote with a reason for each wrong answer, or a calculation built in steps.
- **Hooks come from the students' world** (sunburn vs. a heater, not "the solar spectrum" alone); give each part one example from the audience's field.

**The lecturer's job:** read the slide table (5 minutes) and strike or add rows.

## 5 · Engine and model (once, alongside phase 3)

Create the deck with `html-presentations` (`scripts/create_deck.py _rebuild/deck --code L01 --mode course --theme … --lang …`). It writes `lectures/L01.html`, the engine, theme and fonts under `sdk/`, the tools under `tools/`, and an `index.html` that redirects to L01; replace that with a course page linking every lecture (sync never overwrites it) and create `notes/`. Each further lecture starts as a copy of a built one (`lectures/LNN.html`), with its own scene file; the script order is `lecture.js`, add-on scripts (sync links them), `plot.js`, the model file, shared scene files, `scenes/lNN.js`, then `Lecture.start({ course, code, title })`. Run `sync_engine.py` after adding lectures: it mints their slide IDs. Then add the **model file** (`deck/sdk/model.js` or a domain name such as `phys.js`): constants with their source (CODATA, a data handbook) and the functions every slide number comes from. **Every number on a slide is computed with it**; new lectures extend it (energy levels for one lecture, a lattice-energy formula for another). Optional engine modules (`assets/modules/chem.js` for aqueous equilibria) are used where they fit. Fonts are self-hosted, so the deck runs offline in the lecture hall.

## 6 · Build

**First lecture: the orchestrator builds it** (the vertical slice). It sets the quality bar and shakes out engine and theme gaps (in practice: a missing glyph, an axis-label helper, CSS inlining for the export). Write its build log in full; later builders copy its idioms.

**Later lectures: one builder per lecture, in parallel**, with the course's copy of `briefs/slide-builder.md` (reading order, file ownership, standards, QA duty, build-log format):

> Use builder agents to build L07–L09, one per lecture, brief `_rebuild/_briefs/slide-builder.md`. You orchestrate: review every lecture slide by slide against its plan and 02c, verify numbers, check didactics, send fixes back to the builder with SendMessage, keep a review ledger in `deck/notes/_review.md`.

**Images** come only from the lecturer's own material (e.g. `pdfimages -j -f N -l N handout.pdf out` into `deck/assets/LNN/`, or a PPTX's `ppt/media/`), with a source line on the slide. Everything else (apparatus, molecules, schemes) is drawn as SVG. No web downloads; a missing photo becomes a labelled placeholder frame and an entry in the build log.

## 7 · QA and review (the loop that makes it good)

    cd _rebuild/deck
    DECK_URL="file://$PWD" node tools/qa.mjs LNN --steps --sheet

The tools are the deck's own copies (Node 22+, Chrome). `qa.mjs` opens the deck headless, photographs every slide and every click, and reports console errors, content outside the stage or in the chrome band, overlapping text, hyphen-minus before digits, decimal points in German decks, dead and empty steps, scene jumps, and (for recap decks `S01…` only) dense slides and small text. Word counts and type sizes in lectures are checked by eye.

**Then someone looks at every screenshot.** The checks do not see the subject. Errors found only by looking, in a single lecture: particles leaving a cathode in a diagonal line (a random-number artefact), hits drawn behind a screen, a ring with the wrong atoms bonded, two photon energies in the same grey, a label crossing an arrow, portraits cut at the eyes, a formula clipped by its card. references/error-classes.md lists the classes worth checking deliberately; when the lecturer finds a new one, extend the QA tool or the brief.

The orchestrator recomputes the key numbers of every lecture and diffs it against decisions Part C.

## 8 · Refine with the lecturer

The lecturer clicks through and says what they see, one sentence per issue: "L06, slide 35, step 3: the click does nothing"; "4 g / 180 g/mol is not 22" (the slide skipped a step: 0.022 mol = 22 mmol; it now shows the mol step, because if the lecturer stumbles, students will too); "the bullets look plain". The agent fixes, re-runs QA for that slide, shows a screenshot, and extends the QA tool when the error class is new. Over time, **skip, don't delete**: mark slides to skip live or move them to the optional appendix; students use the full deck at home.

## 9 · Teach and publish

**In the lecture hall:** laptop with an extended display, deck on the projector, `f` for fullscreen; `Shift+P` opens the synchronised presenter window (notes, next slide in its final state, timer, ghost of the next click); a clicker works (PageDown/PageUp); sliders need the mouse.

**For students:** `node tools/export.mjs LNN --scorm --strict` and upload the zip unchanged as a SCORM activity; some LMS setups strip CSS and JavaScript from plain file uploads. The export removes speaker notes and warns about visible placeholders (⚠, "placeholder", "TODO", …); `--strict` refuses to export them. Release after the lecture, or at least after the hook has been used.

## Recap decks

Short decks that open a seminar, presented by the seminar lead: references/recap-decks.md and `briefs/recap-builder.md`.
