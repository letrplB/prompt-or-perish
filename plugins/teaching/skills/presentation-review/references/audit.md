# Audit: verify the deck before refining it

An audit answers two questions before anything is changed: is everything on the slides right, and does the deck build its content in an order the audience can follow? It ends in a findings report. The presenter reads it, chooses what to fix, and only then are slides edited.

Passes 1 and 2 of the skill run the audit; `--focus audit` stops after it. This file holds the parts that are too long for SKILL.md: what to read first, how to run QA, the two lens briefs, the report template, the diagnostics D19–D32 and the status rounds.

## Binding material comes first

Before judging the deck against general rules, find what the project has already decided. Ask the presenter once where these live, and read what exists:

- **Plan or outline** of this deck (slide list, time per part, learning goals).
- **Decisions file**: agreed conventions, corrected values, notation, which deck of a series owns which topic.
- **Rules of the deck's engine or project**: an authoring guide, didactics rules, checklists, a list of recurring error classes.
- **Earlier review notes and a review ledger**, if the project keeps them.
- **Neighbouring decks** when this one is part of a series: at least the one before and the one after.

Binding material overrides the general diagnostics wherever the two differ. If a kind of material does not exist, say so in the report ("no plan: deviations cannot be diffed"), because a missing check is a finding the presenter should know about.

## Machine QA, then look

1. **Run the deck's own QA or preview tool** if it has one: every slide, every click step, contact sheets. Write the output to a temporary directory. Record the exact command, the environment and the counts (slides, steps, errors, warnings) in the report.
2. **Judge each warning against its screenshot.** A warning is a hint. List the ones that remain, each with a reason: a real fault, by design, or not yet inspected live.
3. **Look at every slide yourself**, at its final step and at every intermediate step of animated slides. Open dense slides and every figure at full size. Record what only looking found under its own heading in the report, so the presenter sees what the tool cannot catch.
4. **No QA tool:** open the deck in a browser, step through every slide and build, and take screenshots.

A clean script exit does not make a deck visually verified. Say what was looked at and what was not.

## Two independent lenses

Start two agents in one message so they run in parallel. Both are read-only on the deck. Neither sees the other's findings or your own diagnosis: a reviewer handed a hypothesis tends to confirm it.

Give both agents the directory with the QA screenshots and the modules the deck loads. An agent that reads only the source judges a figure by its code and misses what the rendered slide shows.

The two lenses are the expensive part of the audit. On a deck of about 40 slides with animated scenes, expect each agent to run for around 15 minutes and to use several hundred thousand tokens. Tell the presenter before you start them.

### Lens 1: correctness

```
You are checking a slide deck for factual and numerical correctness. Change nothing.

DECK: {absolute path}; files it loads: {scene and model modules}
RENDERED: {directory with a screenshot of every slide and step, and how the files
  are named; or "none: open the deck in a browser yourself"}
DECK CONVENTIONS: {block from §1 of the review file}
BINDING MATERIAL: {paths to plan, decisions, neighbouring decks; or "none"}
AUDIENCE: {audience}

Check, slide by slide, including speaker notes:
1. Every number. Recompute it from the deck's own model or from the stated source,
   by running code where a model exists. Report the value you get next to the value
   shown. Do not change a model.
2. Facts, definitions, equations, units and notation.
3. Every quiz or exercise item: is the key right, is each distractor wrong for the
   stated reason, can the item be solved with what the deck has taught by then?
4. Every figure and drawing: state what it claims, then whether that is true.
   Look at the rendered slide, not only the source.
5. The same quantity shown twice with different values, in this deck or against
   the binding material and the neighbouring decks.

Return three lists.
VERIFIED: each number or claim you recomputed and found correct, with slide and value.
FINDINGS: one entry each, with
  slide and step · what is shown (quoted) · what is right · your evidence
  (calculation, source or what you saw) · a concrete replacement text or value ·
  certainty (certain / likely / to check).
  Do not number or categorise the findings; the orchestrator assigns the IDs.
  A fault that repeats on several slides is one entry with the list of slides.
NOT CHECKED: what you could not recompute, source or look at, and what would settle it.
```

### Lens 2: didactics and visible text

```
You are checking whether a slide deck teaches its content in an order the audience
can follow, and whether its visible text is fit for that audience. Change nothing.

DECK: {absolute path}; files it loads: {scene and model modules}
RENDERED: {directory with a screenshot of every slide and step, and how the files
  are named; or "none: open the deck in a browser yourself"}
DECK CONVENTIONS: {block from §1 of the review file}
BINDING MATERIAL: {plan, decisions, engine or project rules, neighbouring decks; or "none"}
AUDIENCE: {audience}   THESIS: {thesis}   SLOT: {minutes}

Check:
1. Red line: does the opening question return and get answered? Does each slide
   follow from the one before?
2. Concept order: for every term, symbol and tool, find its first use and its
   introduction. The introduction must not come later, and it must be on a slide,
   not only in the notes.
3. Content that needs a later deck of the series, or repeats an earlier one.
4. Visible text: does each heading state one claim? Is anything rendered that is
   not meant for the audience (working notes, raw markup, placeholders, references
   to material the audience never saw)?
5. Cross-references: does every "see slide N" and every "as before" still point
   at the right slide?
6. Plan and timing: sum the time estimates against the slot. Which part gets the
   most time, and which part carries the most weight for the stated goal or
   assessment? Name skip candidates and the slides that must stay because later
   slides or exercises depend on them.
7. Plan diff: what does the deck do differently from its plan?
8. Closing: does the summary cover every stated goal?

Return findings in the same shape as above:
  slide and step · what is shown (quoted) · what is wrong · evidence ·
  a concrete rewrite · certainty.
Do not number or categorise the findings; the orchestrator assigns the IDs.
A rule broken on several slides is one entry: name the rule, list the slides,
and give the rewrite for each in a table.
Judge visible text and figures from the rendered slide, not only from the source.
Also return WHAT HOLDS: the parts of the arc that work, in three to six lines,
and NOT CHECKED: what you could not judge, and what would settle it.
```

### Check the lenses before you report

An agent's mistake comes back in the same confident register as its finding. Before a finding enters the report as a content error, recompute it or look at the slide yourself. Merge duplicates, and fold entries that break the same rule into one finding. Where the two lenses disagree about a slide, say so and give your own reading. A finding both lenses reached separately is well supported; say so in the report.

## The findings report

Write it as §2 of the review file. Order by what the presenter must act on first.

```markdown
## §2 · Findings ({date}, analysis only: nothing in the deck is changed)

**How this was run:** {QA tool and flags; two independent agents, one on correctness,
one on didactics and text; what the orchestrator inspected at full size}.
**Read first:** {binding material found; material that is missing}.
Slide numbers follow the deck as it stands: {N} slides ({M} main + {K} optional).

### Machine QA
- Command and result: {N} slides, {S} steps, {E} errors, {W} warnings.
- Remaining warnings, each with a reason.
- Found by eye; the tool does not see these: …

### Blockers
Short list of what must be fixed before the deck is shown, each pointing at its finding.

### What holds
- The arc, in two or three lines.
- The numbers that re-verify, listed with their values.
- Answer keys that are correct.

### A · Content errors (fix before release)
1. **#{slide} {the wrong statement, in a few words}.** What is shown, what is right,
   the evidence. → the concrete fix.

### B · Questionable or misleading
### C · Concept order
### D · Visible text
### E · Plan and timing

### Options for restructuring (only if the findings call for it)
**A. {option} (recommended)** what moves, what it saves, what it costs.
**B. …**

### Open presenter decisions
- {question}: {option 1}, or {option 2}? Recommendation and reason.

### Not checked
- {what was not stepped through, recomputed or sourced}: {what would settle it}.
```

Rules for the report:

- **Stable IDs.** Number findings continuously across the categories (A1–A4, B5–B11, C12 …), so that "fix A1–A4 and C12" names exactly one set. Never renumber after the report has been shown. Findings from later rounds continue the numbering.
- **Every finding carries its fix.** Give the replacement text or value, not "make clearer". If the fix depends on a choice, the finding goes under open decisions.
- **"What holds" is part of the result.** It tells the presenter what was checked and found right, which is as useful as the error list and keeps later rounds from re-litigating it.
- **Categories sort by consequence.** A is wrong and visible to the audience. B is defensible but likely to mislead. C to E are about order, wording and time.
- **Blockers point at findings.** A finding is a blocker when it is wrong and the audience sees it, or when it contradicts a neighbouring deck or the decisions file. The blocker list is not a category of its own: each entry is one line that names the finding by ID. An error on an optional slide or in the speaker notes is a finding, not a blocker.
- **One finding per broken rule.** A rule broken on many slides (headings that name a topic, a separator used inconsistently, a box with the wrong label) is one finding with the list of slides and the rewrite for each. Twenty findings of the same kind bury the rest, and the presenter decides the rule once anyway.
- **A fix that lands in another deck.** When the fault shows in this deck but the fix belongs in a neighbouring one, or the reverse, the finding keeps its ID here and is marked "fix in {deck}, slide N". Copy it to the series ledger, so the review of that deck picks it up.
- **Unverified is a state.** A value nobody could recompute or source is listed as "to check", with what would settle it. It is neither reported as correct nor silently dropped.
- **"Not checked" closes the report.** Collect what the QA run, the two lenses and you did not cover: interactive states nobody stepped through, warnings not inspected live, values without a source at hand. The presenter should be able to tell an item that was checked and holds from one nobody looked at.

## Diagnostics D19–D32

D1–D18 in SKILL.md cover message, structure and story. These cover correctness, rendered text and the plan. The examples are invented, from a first-year lecture on reaction rates.

### Correctness

**D19 · Recompute every number.** Each value on a slide or in the notes is recomputed from the deck's model or its stated source. A number that was typed while its neighbour was computed is the usual failure: a half-life label reads 30 min, and the marker next to it is drawn at 28.9.

**D20 · Answer keys.** Solve every quiz and exercise item independently. Check the key, check each distractor, and check that the item needs nothing the deck has not taught by that slide.

**D21 · Figures state facts.** A drawing can be wrong the way a sentence can: a concentration curve that rises again after the reactant is used up, a rate constant labelled "s" instead of "s⁻¹", an arrow that ends between two things. Say what each figure claims, then check the claim. Only looking finds these.

**D22 · One quantity, one value.** The same quantity shown twice in the deck must agree, or the slide must say why it differs (other temperature, rounded, simplified).

**D23 · Series consistency.** Against the neighbouring decks and the decisions file: same values, same terms, same notation, same classification. A concept the previous deck introduced is used here, not taught again; two consecutive decks must not give two answers to one question.

### Rendered text

**D24 · Rendered-text leaks.** Everything on screen is for the audience, including footers, running titles, labels and the overview. Flag working notes ("answer to the hook"), raw markup shown as text (an underscore where a subscript was meant), placeholders, suggestions to the presenter, and remarks about an earlier version of the deck that the audience never saw.

**D25 · Cross-references.** Every "see slide N", "as on the last slide" and "next time" is followed to its target. References by slide number break whenever a slide is added or removed, so propose names instead ("as with the first-order plot").

**D26 · Defined on the slide, at first use.** Extends D10 and D11: a term needs its one-sentence definition on a slide at or before first use. A definition that exists only in the speaker notes does not count, because the slides are also the audience's copy.

### Plan and time

**D27 · Time budget.** Sum the per-slide or per-part time estimates against the real slot. Count animated scenes and live interactions at their real cost. State the total and the buffer.

**D28 · Time against weight.** Set the time each part gets beside what that part is worth for the stated goal: the thesis of a talk, the assessed content of a lecture. The part that matters most should not sit last, where an overrun squeezes it.

**D29 · Skip, do not delete.** Shortening means marking slides the presenter skips live or moving them to an optional appendix; the audience may still work through the full deck later. For every skip candidate, check what depends on it, and list the slides that must stay with the reason (a later slide, an exercise, the closing).

**D30 · Plan diff.** If a plan exists, list where the deck departs from it: slides added or dropped, a figure replaced by text, a promised example missing. A departure may be an improvement; it should be a recorded one.

**D31 · Goals covered.** Each stated goal or learning objective appears in the closing summary, and each summary point was taught in the deck.

**D32 · Builds.** Every click changes something visible, reveals follow the order of the argument, and stepping backwards works. The QA tool finds dead and repeated steps; whether the order makes sense needs a reader.

## Rounds: the review file as a running record

A review rarely ends in one pass. After each round, append a dated status block to §6 of the review file. Do not rewrite earlier sections.

```markdown
### Status {date}: {what triggered this round, e.g. "after the presenter's choices"}

**Fixed:** A1–A4, C12 (one line each on what the slide says now; note where the
applied text differs from the proposed one, and why).
**Re-checked:** {QA counts after the changes; which slides were looked at}.
**Still open:** B5–B8, E21.
**Deliberately left as they are:** D17 (reason).
**Also changed:** anything that was not a finding (a redrawn figure, a new slide).
Slide numbers now: {N} slides ({M} main + {K} optional); references renumbered.
```

- **Walkthrough comments.** When the presenter clicks through the deck and comments, record each comment as one bullet with what was changed, in a status block of its own. If a comment reveals a new class of error, add a check for it to the project's rules or QA tool.
- **Slide numbers move.** State the numbering basis again whenever a slide was added or removed. Findings keep their IDs; the slide number in an old finding refers to the deck as it stood then.
- **A series needs a ledger.** When several decks of one series are reviewed, keep one line per deck (slides, QA result, verdict, open items) in a shared ledger, and collect fixes that affect every deck at the bottom. Apply those once, in a pass over all decks, instead of deck by deck. The ledger also holds the findings that one deck's review raised against another deck, each with its ID and the review it came from.
