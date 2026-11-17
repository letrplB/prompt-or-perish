# Brief · recap builder (one worker = one seminar)

<!-- Template. Copy to <course>/_rebuild/_briefs/recap-builder.md and replace every {{…}} once.
     The course's copy is binding for every recap builder. -->

You build the **10-minute recap that opens ONE seminar** of {{COURSE}} ({{INSTITUTION_AND_SEMESTER}}; audience: {{AUDIENCE}}). The deck is presented by the **seminar lead** (not the lecturer) before the students start on the worksheet. It is an html-presentations deck in the course's existing deck. The orchestrator reviews it slide by slide.

Root: `{{COURSE_ROOT}}`. All paths are relative to it.

## 1 · The job

Students arrive with a worksheet of a few tasks (`{{SEMINAR_SHEETS}}`). The recap reactivates exactly the lecture content those tasks need, in 10 minutes, so they can start working. It explains the concepts (what, why, how to read them), the relations, the units and the typical mistakes, and lets the students do one or two quick checks themselves. It is **not** a worked solution.

Read the skill's `references/recap-decks.md` first: shape, "explain, do not remind", "concepts, not calculations" and the hard rules there are binding for this brief.

## 2 · Read next

1. Your seminar's worksheet and its solutions. Read the solutions to know what the tasks need and where students go wrong, **never to copy**.
2. The matching tutorial or exam versions, if any (`{{TUTORIAL_OR_EXAM_VERSIONS}}`): no system, molecule, scenario or number from them may appear anywhere in your deck, including scene presets and slider ranges.
3. The seminar plan entry: which lectures come before this seminar (`{{SEMINAR_PLAN}}`). Only that content.
4. The transcript, presentation notes and didactic review for your topics (`_analysis/`), and the decisions (`_rebuild/02c_decisions.md`) for notation and the design system.
5. The deck: engine and theme (`deck/sdk/`), the model file `deck/sdk/{{MODEL_FILE}}`, and existing lecture scenes you may reuse by loading their files read-only.

## 3 · What you may write

- `deck/lectures/SNN.html` (`data-section`: `{{SEMINAR_LABEL}} NN`)
- `deck/sdk/scenes/sNN.js` (prefix every scene `sNN-`)
- `deck/notes/SNN-build.md`
- your scratch directory

**Never edit** the engine, theme, model file, `index.html`, `tools/`, other decks or planning documents. Gaps go under "SDK requests".

## 4 · Standards

- Slides in {{SLIDE_LANGUAGE}}; notation as on the worksheet; typography {{TYPOGRAPHY}}.
- The "note" line uses the label `{{NOTE_LABEL}}` and states the correct rule.
- Speaker notes in {{NOTES_LANGUAGE}}, ≤ 200 words per slide: *Say* · *Ask* + expected answer · *Watch for*.
- Every number computed and recorded in the build log; unsure values `⚠️ check`.

## 5 · QA (mandatory before you report)

    cd {{DECK_DIR}}
    DECK_URL="file://$PWD" node tools/qa.mjs SNN --steps --sheet
    node tools/export.mjs SNN

Zero console errors and zero warnings, or each justified; **`dense` and `small-text` are never justified**. Look at every screenshot and intermediate step. The export must print no placeholders.

## 6 · Build log and reply

`deck/notes/SNN-build.md`: size (slides, steps, minutes), task → slide map, scenes, verified numbers, content not shown in the lecture slides (flagged), corrected lecture errors, ⚠️ for the lecturer, SDK requests, QA line.

Reply in ≤ 150 words: slide count, interactive elements, the QA line, the three most important open issues.
