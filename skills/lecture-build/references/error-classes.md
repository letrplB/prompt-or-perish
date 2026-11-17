# Recurring error classes

Found again and again across rebuilt courses. Check each deliberately in review; when the lecturer finds a new class, add it here or to the course's brief, and to the QA tool if a check can see it.

| # | Class | Typical symptom | How to catch | The fix |
|---|---|---|---|---|
| 1 | **A number typed instead of computed** | a value on the slide disagrees with the scene's readout or the build log | every number appears in the build log's verified-numbers table with its model function; the orchestrator recomputes the key ones | change the model or its input, never the slide text alone |
| 2 | **A click that does nothing** | the presenter needs two clicks for one change | `qa.mjs --steps`: `empty-step` (pixel comparison), `dead-step` | the scene declares more steps than it draws, or a build element cannot fade (`display: contents`) |
| 3 | **CSS that rewrites text** | C₆H₁₂O₆ shown as c₆h₁₂o₆ | look at every heading and kicker with formulas | no `text-transform` on content that holds formulas or symbols |
| 4 | **A glyph the font lacks** | ∝ renders tiny; ν looks like v; a missing subscript letter | look at every formula at full size | take Greek and maths from the maths face; avoid symbols the theme does not cover (write "proportional to") |
| 5 | **Labels crowding** | labels on log scales or dense charts overlap | `text-overlap` warning plus a look | stagger heights, label fewer points, move labels to a legend |
| 6 | **An old error carried forward** | a value or claim that decisions Part C corrects | diff each lecture against Part C | use the corrected value; the notes say what the old slide showed |
| 7 | **An example that pre-solves a task** | a lecture or recap example uses a seminar, tutorial or exam system | grep the sheets for every example system before and after building (references/patterns.md) | another system of the same type |
| 8 | **A walk-through in disguise** | a recap shows the solution path of a task type on an analogous system; a dense slide | read recaps against the sheet; `qa.mjs` `dense` and `small-text` on recap decks | show why the method works (picture, direction of a dependence, limiting case), not its steps |
| 9 | **An animation that replays** | a later click replays an earlier animation, or a scene jumps on a click that is not its own | `qa.mjs` jump-step check; step backwards as well as forwards | reveal elements with the engine's `reveal` helper keyed to their own step |
| 10 | **Typography of the slide language** | hyphen-minus before a number, decimal point in a decimal-comma language, units without a space | `qa.mjs` `hyphen-minus`, and `decimal-point` for decks with `lang="de"`; other languages by eye | true minus (U+2212), the language's decimal mark, a (thin) space before units, italic variables |

## The checks do not see the subject

Scripts find layout faults; only looking finds wrong science. Errors found only by looking, in one lecture: particles leaving a cathode along a diagonal line (a random-number artefact), hits drawn behind the screen they should land on, a ring with the wrong atoms bonded, two photon energies in the same grey, a label crossing an arrow, a portrait cut at the eyes, a formula clipped by its card. A builder looks at every screenshot and every intermediate step of animated slides, at full size for dense slides, before reporting.

**Invented examples (L08 · Reaction rates):** a concentration curve that rises again after the reactant is used up (the scene's model has no floor at zero); a rate constant labelled "s" instead of "s⁻¹"; the half-life marker drawn at 28.9 min while the label says 30 (the label typed, the marker computed); a 10 °C slider step that reads "2×" exactly because the readout rounds to integers.
