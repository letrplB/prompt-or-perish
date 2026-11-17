# Templates

Four documents carry a rebuild: the storyline (phase 2), the decisions (phase 3), one plan per lecture (phase 4) and one build log per lecture (phase 6). Each template below is followed by a short worked example from an invented course: *General Chemistry I*, first semester, about 250 students from chemistry, biology and pharmacy, slides in English. The example lecture is **L08 · Reaction rates**. The examples show the expected level of detail; they are not content from any real course.

---

## Storyline — `_rebuild/01_storyline.md`

```
# <Course> · storyline

## 1 · Audience and constraints
Who sits there (programmes, semester, size, prior knowledge), slot length, number of lecture days, language, exam.

## 2 · Spine
One sentence the whole course argues, and how each lecture serves it.

## 3 · Recurring devices
Frame device, running case, assessment alignment (references/patterns.md): what each is, how it appears per lecture.

## 4 · Quantitative thread
The scale or quantity that fills up across lectures; which lecture adds what.

## 5 · Lecture table
| # | Date | Title | Guiding question | Device entry | Thread entry | Seminar tasks |

## 6 · Reorder proposals
From the review: what moves where, and why.

## 7 · Rhythm per lecture
The fixed sequence every lecture follows.
```

**Example (excerpt).**

> **Spine:** *Chemistry predicts.* Every model in this course is introduced by what it lets us predict, and judged by whether the prediction holds.
>
> **Running case:** *The expiring tablet.* A pharmacy finds that a batch of tablets lost potency faster than its label promised. Each lecture unlocks one line of the investigation file; the cause (storage temperature) is named only in L09.
>
> **Thread:** a time axis from femtoseconds to years, filled by bond vibrations (L03), diffusion (L06), half-lives (L08) and shelf lives (L09).
>
> | # | Title | Guiding question | Device entry | Thread entry | Seminar tasks |
> |---|---|---|---|---|---|
> | L08 | Reaction rates | Why does the same reaction take minutes in one flask and years on a shelf? | case file: the assay data over 12 months | half-life, 30 min | S08 tasks 1–3 |

---

## Running case — `_rebuild/02a_case.md` (only with a running case)

```
# <Course> · running case

Situation in 3 sentences (who, what went wrong, what the file is).
Resolution: <one sentence> · first lecture allowed to name it: LNN

| Line | Text on the card | Unlocked in | Needs from the lectures |
```

**Example (excerpt).** *Resolution: the tablets were stored at 35 °C next to a radiator; Arrhenius explains the 1.9-fold faster loss. First named in L09.*

| Line | Text on the card | Unlocked in | Needs |
|---|---|---|---|
| 8 | Assay at 25 °C: potency 90 % after 4.6 months, falling exponentially | L08 | first-order kinetics, t₉₀ |
| 9 | Storage log: cabinet next to a radiator, 35 °C | L09 | Arrhenius |

---

## Decisions — `_rebuild/02c_decisions.md`

```
# <Course> · decisions (binding; overrides every lecture plan)

## A · Decisions
| # | Topic | Decision | Reason |

## B · Questions for the lecturer
| # | Question | Options | Agent's proposal | Answer |

## C · Corrections to the old slides
| Old page | Old | New | Source |

## D · Design system
Colour tokens (one meaning each), type (text face, maths face, Greek), layout, components, slide-language typography.
```

**Example (excerpt).**

> **A3 · Constants:** CODATA 2018 for R, k_B, h; activation energies from one data handbook, cited on the slide that uses them. *Reason:* one source per quantity avoids two values for the same constant on different slides.
>
> **A7 · Rate laws:** introduce rates as concentration change per time before any rate law; first-order integrated law only, second order as an optional slide. *Reason:* the seminar sheet uses first order only.
>
> **B2 · Question:** Arrhenius with ln k against 1/T as a live derivation on the board, or built on the slide? *Proposal:* board, with the finished line in the handout. *Answer:* —
>
> **C4 · Correction:** old p. 212 · "half-life depends on the starting concentration" (stated for a first-order example) · "a first-order half-life is independent of the starting concentration: t½ = ln 2 / k" · textbook ch. 14.
>
> **D · Colour grammar:** green asks, red answers; blue is measured data, amber a model curve; grey for spectator species. A colour means the same thing in every scene.

---

## Lecture plan — `_rebuild/02_lectures/LNN-<slug>.md`

```
# LNN · <Title>

> Course part · date · 90 min · old pages · device entries · seminar tasks prepared

## Learning goals (4–6, operationalised: "You can …")

## Arc
3–5 sentences: from the hook question to its answer.

## Slide table
| # | Title | Type | Content | Visual / animation | Source |
Type ∈ hook, quiz, divider, statement, concept, figure, animation, interactive, worked-example, exercise, check, device, summary, optional
Source ∈ keep p.NNN · adapt p.NNN · rebuild p.NNN · replace p.NNN · new

## Animation specs
One block per animated or interactive slide: what moves and in which order, axes and units, live parameters, the aha moment, which model function supplies the numbers.

## Quiz on the previous lecture
3 items with answers.

## Assessment check
2 items in the exam's format, written fresh (never copied), with solution path and the reason for each wrong option.

## Device entries
The exact text of the frame-device card / running-case unlock for this lecture.

## From the old deck
kept · adapted · replaced (why) · cut (why) · corrected (which Part C rows)

## Summary sentences
One per learning goal.

## Open questions for the lecturer (≤ 5)
```

**Example (slide table excerpt, L08 · Reaction rates).**

| # | Title | Type | Content | Visual / animation | Source |
|---|---|---|---|---|---|
| 2 | Same molecule, minutes or years | hook | H₂O₂ with a catalyst foams in seconds; the bottle in the cabinet lasts months. Vote: what makes the difference? | two photos from the lecturer's demo, side by side | new |
| 9 | Rate is a slope | concept | rate = −Δc/Δt; the tangent at any time | scene: c(t) curve, the tangent slides along it, its slope read out live (mol L⁻¹ s⁻¹) | rebuild p. 203 |
| 14 | Half-life does not depend on how much you start with | animation | first order: every 30 min the amount halves, whatever c₀ | scene: three curves with c₀ = 1.0, 0.5, 0.25 mol/L, k = 0.0231 min⁻¹; markers at 30, 60, 90 min | replace p. 212 (Part C4) |
| 21 | 10 °C can double a rate | interactive | Arrhenius: k = A·e^(−Eₐ/RT); slider for T | scene: slider 0–60 °C, Eₐ = 50 kJ/mol; readout k(T)/k(25 °C); 35 °C gives 1.92 | new |
| 27 | Back to the cabinet | device | case file line 8 unlocked: assay at 25 °C, potency 90 % after 4.6 months | `.case` card, new row highlighted | new |

**Example (animation spec, slide 14).**

> Steps: (0) one curve, c₀ = 1.0 mol/L; (1) a marker at 30 min reads 0.50; (2) a second marker at 60 min reads 0.25; (3) the curves for c₀ = 0.5 and 0.25 appear, with their 30-min markers at half their start. Axes: t in min (0–120), c in mol/L. Numbers from `model.js: firstOrder(c0, k, t)`. Aha: the halving time is the same for every curve.

---

## Build log — `deck/notes/LNN-build.md`

```
# LNN · build log

Size: main slides · optional slides · steps
Scenes: one line each on what it shows
Deviations from the plan: each with its reason
Verified numbers:
| Slide | Value | How verified |
⚠️ for the lecturer: values or claims to check
Placeholders: images still missing
SDK requests: engine, theme or model functions this lecture needed (implemented locally meanwhile)
QA: the final line of qa.mjs, plus any warning left in and why
```

**Example (verified numbers).**

| Slide | Value | How verified |
|---|---|---|
| 14 | t½ = 30.0 min for k = 0.0231 min⁻¹ | `model.js` halfLife(); ln 2 / 0.0231 = 30.01 |
| 21 | k(35 °C)/k(25 °C) = 1.92 for Eₐ = 50 kJ/mol | `model.js` arrheniusRatio() |
| 27 | 90 % potency after 4.6 months | t₉₀ = ln(10/9)/k with k from the case's assay fit; ⚠️ fit to be confirmed by the lecturer |
