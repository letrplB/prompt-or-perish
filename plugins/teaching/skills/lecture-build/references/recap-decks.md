# Recap decks

A 10-minute deck that opens a seminar. It is presented by the **seminar lead** (a tutor or assistant, not the lecturer) before the students start on the worksheet, and reactivates exactly the lecture content the sheet's tasks need. It is built in the same deck with the same engine, one builder per seminar, with `briefs/recap-builder.md`. Name the decks `S01`, `S02`, …: `qa.mjs` applies its density checks (`dense`, `small-text`) to codes that start with S and a digit.

## Why it exists

Students saw the lecture a week earlier; many missed it or did not follow it. The recap is their catch-up, so it **explains**, it does not just remind. It is **not** a worked solution: the worksheet is the calculation, the recap is the idea behind it.

## Shape

- **4–6 slides, 10–12 minutes**, `data-time` on each slide.
- **Slide 1 · map:** each task of the sheet (number and short name) → the idea it needs, in words (one short relation at most, no formula list) → the lecture topic it comes from (topic name only; no lecture numbers or dates).
- **Slides 2–6 · one idea each**, in the order the tasks need them. Each has a statement title naming that idea, the core relation with its units, **one interactive element** (a slider scene that shows the dependence with a live readout, or a vote with a reason for each wrong option, preferably on a misconception), and **one "note" line**: the typical mistake on the sheet, phrased as the correct rule ("insert T in kelvin", not "used the Celsius number").
- No formula-sheet ("toolbox") slide: formulas and data belong to the worksheet.

## Explain, do not remind

Every concept slide explains its concept from the slide itself:
- **what the symbols mean**, in words, next to the formula (a formula never stands alone: say that Δ means *spread* here, not *change*);
- **why it holds**, in one or two sentences giving the picture behind it;
- **how to read it**: the direction of the dependence ("the larger m, the smaller λ") and where it stops applying;
- the interactive element **demonstrates that explanation** and is labelled so it works without the speaker.

## Concepts, not calculations

- **One idea per slide**; two topics on one slide means split or cut.
- **Measured caps:** ≤ 60 visible words outside scenes, HTML text ≥ 22 px, SVG text ≥ 18 px; `qa.mjs` enforces both, and neither warning is ever justified.
- **No worked calculation chains** (no numbered chain of computed values, no filled-in table, no full recipe). Instead: the picture that makes the relation obvious, a limiting case, a misconception vote. A live readout in a slider scene shows a dependence; it is fine. At most one quick numeric check per deck, ≤ 2 steps, on a different system.
- **Picture first:** every content slide has a figure or scene that carries the idea; the text is its caption. Reuse and simplify existing lecture scenes before building new ones.
- **Consistent type:** the theme's sizes, no per-slide overrides.

## Hard rules

1. **Never pre-solve a task**, on the sheet or in any tutorial version: no system, molecule, scenario or number from them on a slide, in a scene preset or reachable via a slider (references/patterns.md § Assessment alignment).
2. **Only content taught before the seminar.** Something the tasks need but no slide showed may be included, flagged in the notes and the build log.
3. **Never carry a lecture-slide error forward**; the notes say when the lecture slide differs.
4. **Notation as on the worksheet**, so students recognise the symbols.
5. **Every number computed** and recorded in the build log.
6. **No meta-text on slides** (how the deck works, "then you work on the sheet", pointers to this deck's slide numbers, instructions like "move the slider until …"): all of that goes in the notes.
7. **Speaker notes for someone who did not build the deck**, ≤ 200 words per slide: *Say* (2–4 sentences), *Ask* + expected answer, *Watch for* (the pitfall).
8. No decorative application call-outs; a real-world system is fine as the example itself.

## Hand-out to the seminar leads

`node tools/export.mjs SNN --presenter` writes one offline file with the speaker notes for the lead.
