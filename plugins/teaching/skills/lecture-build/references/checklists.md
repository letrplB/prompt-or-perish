# Checklists

## A slide is done when

- [ ] it says one thing and its title states that thing (the slide-level rules are in `html-presentations/references/didactics.md`); at most ~45 words are visible at once, text ≥ 22 px (checked by eye: qa.mjs measures this only for recap decks);
- [ ] every number is computed and appears in the build log;
- [ ] colour follows the grammar in decisions Part D (nothing decorative);
- [ ] every click changes something, and the order of reveals follows the argument, forwards and backwards;
- [ ] the speaker notes say what to say, what to ask (with the expected answer), the time and the pitfall;
- [ ] QA is clean and the screenshot of every step has been looked at, at full size if dense.

## A lecture is done when

- [ ] the hook is resolved explicitly, on a slide that calls back to it;
- [ ] the quiz covers the previous lecture;
- [ ] each part ends in an exercise, a vote with reasons or an assessment check;
- [ ] the device entries are made (frame device, running-case unlock: exactly this lecture's, nothing later);
- [ ] the summary answers the learning goals, and "next time" is set;
- [ ] no example collides with a seminar, tutorial or exam task;
- [ ] it was diffed against decisions Part C;
- [ ] `qa.mjs --steps` shows 0 errors and 0 warnings, or each one is justified in the build log;
- [ ] the build log lists deviations, verified numbers, ⚠️ items and SDK requests;
- [ ] `export.mjs LNN --strict` passes (no visible placeholder).

## A recap deck is done when

- [ ] 4–6 slides, 10–12 minutes, `data-time` on every slide;
- [ ] slide 1 maps each task to the idea behind it, in words, and to its lecture topic;
- [ ] one idea per slide, picture first, each concept explained on the slide (symbols in words, why it holds, how to read it, where it stops);
- [ ] no worked calculation chain; at most one quick check of ≤ 2 steps on a different system;
- [ ] one "note" line per slide, phrased as the correct rule;
- [ ] no system from the sheet or the tutorial versions, and only content taught before the seminar;
- [ ] `qa.mjs` shows `dense` and `small-text` at zero, and the speaker notes work for someone who did not build the deck.
