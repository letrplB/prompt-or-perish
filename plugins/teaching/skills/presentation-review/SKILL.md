---
name: presentation-review
description: Audit and refine a presentation deck through an orchestrated 4-pass workflow — diagnose the red line and verify the deck (machine QA, recomputed numbers, concept order, visible text, timing), report findings with stable IDs in a side-by-side MD file and pause for the presenter's choices, dispatch topical subagents to draft per-section patch manifests, then serially apply and validate. Can stop after the findings report (audit only, nothing changed). Grounded in Doumont's three laws with additions from Duarte and Reynolds. Covers content, structure and correctness, not visual style. Use when the user says "/presentation-review", "review this deck", "check this deck before I give it", "critique these slides", "refine this presentation", or provides an HTML deck and asks for feedback.
argument-hint: [path to deck.html] [--audience "..."] [--thesis "..."] [--focus audit|pass1|pass2|pass3|pass4|all]
---

# Presentation Review

Audit, plan, and refine a slide deck through a 4-pass workflow. Output a persistent review document next to the deck; verify the deck with two independent agents; dispatch subagents to deep-dive topical sections in parallel; apply changes serially from structured patch manifests.

**This skill is about content, structure and correctness.** It does not critique visual style, color palette, typography, or layout — assume those are intentional. If a style choice is breaking communication (type illegibly small, visual-speech competition, a label running through a curve), flag it; otherwise, don't.

**The presenter decides.** The first two passes change nothing in the deck. They end in a findings report with stable IDs; the presenter chooses what is fixed. `--focus audit` stops there.

## When to Use

Invoke when the user:
- Says `/presentation-review` with a path
- Provides an HTML slide deck and asks for review, critique, or refinement
- Wants a deck checked before it is shown or released ("is everything on these slides right?")
- Says "tighten this deck", "sharpen the story", "is the red line clear?"
- Wants Doumont-style feedback with concrete rewrites

## Inputs

**Required:**
- Path to an HTML deck: a single file, or a deck folder whose lecture/talk file loads separate scene or style modules. The slide markup, notes and numbering conventions are detected in Pass 1 (§1.0), not assumed.

**Strongly recommended — ASK before proceeding if missing:**
- **Audience** — specific. "A 20-person chemistry group at Uni X" beats "scientists".
- **Thesis** — if the audience remembers one thing, what?
- **Duration** — the real slot in minutes; the time budget is checked against it.
- **Binding material** — where the project keeps a plan or outline of this deck, agreed decisions, learning goals, earlier review notes, and the neighbouring decks if it is part of a series. What exists is read first and overrides the general rules (references/audit.md).

If audience or thesis is missing, ask once:
> *"Before I review: (1) who exactly is this for, and (2) if they remember one thing, what should it be?"*

Do not accept "general audience"; push back and ask for specifics.

---

# The 4-Pass Workflow

```
  Pass 1 · Diagnose       (main thread + two read-only lens agents)   → nothing changed
  Pass 2 · Manifest       (main thread, solo)      → findings report + plan in REVIEW.md, PAUSE
  ─────────────────────── --focus audit ends here ───────────────────────
  Pass 3 · Execute        (parallel subagents)     → each writes manifest into REVIEW.md
  Pass 4 · Integrate      (main thread, serial)    → applies chosen manifests, validates, status block
```

Passes 1 and 2 are the **audit**: they verify and diagnose, and they change nothing in the deck. Passes 3 and 4 act only on what the presenter chose at the pause.

The persistent artifact is **`{deckname}.REVIEW.md`** — created next to the HTML. It survives across sessions; a partial review can resume from any pass. If the project already keeps review notes in a place of its own (a notes folder, one file per deck, a ledger across a series), write there instead and follow its naming.

---

## Pass 1 — Diagnose

Main thread, plus two read-only agents in §1.5. Goal: understand the deck whole, and establish what on it is right.

### 1.0 · Detect the deck's conventions
Before parsing, read the deck's head, the first few slides and any linked deck config or engine docs (`deck.json`, README, an authoring guide). Record the answers at the top of §1 as **Deck conventions**. Every later pass, every subagent prompt and every manifest follows them:

- **Slide element**: the selector that marks one slide (e.g. `section.slide`, a web component's children)
- **Title**: where a slide's title lives (a heading element, a `data-title` attribute, …)
- **Speaker notes**: a positional array (e.g. `<script id="speaker-notes">` JSON, index = slide order) **or** per-slide (e.g. a `data-notes` attribute, an `<aside class="notes">`). Positional notes need re-indexing after inserts/cuts; per-slide notes move with their slide.
- **Stable slide IDs**: present? (e.g. `data-id`). If the deck has a tool that mints them, new slides get theirs from that tool, never hand-written.
- **Section labels and numbering**: hard-coded (`§` spans, folios) or computed by the engine at runtime
- **Builds and scenes**: click steps (e.g. `data-step`) and any JS scene modules that draw slide content. Changing a scene's steps means editing that module, not just the HTML.
- **Files**: single file, or the slide file plus which modules it loads
- **Models and QA**: a model file the numbers come from, and a QA or preview tool, if the deck has them
- **Binding material**: the plan, decisions, project rules, earlier review notes and neighbouring decks that exist (references/audit.md, "Binding material comes first"). Note what is missing.

See [Known deck conventions](#known-deck-conventions) for two common patterns. If a convention is unclear, ask the user once rather than guessing.

### 1.1 · Parse and inventory
Extract all slides. Build a table:

```
#  | §   | Group         | Title                              | Type          | Words  | SN
---|-----|---------------|------------------------------------|---------------|--------|----
01 | —   | —             | Cover                              | title         |   18   | ✓
02 | 01  | Primer        | A very expensive autocomplete      | text+diagram  |   65   | ✓
...
```

Columns: slide index, section label, group tag (usually top-right of header), slide title, primary content type (text / chart / table / diagram / quote / 2-col compare / list), approximate word count, speaker-note present.

### 1.2 · Red line extraction
List each slide's **distilled message** (one sentence each) in order. Read them as a paragraph. Answer:
- Does this read as a story or a ToC?
- What is the **implicit thesis** (the one sentence tying them all together)?
- Compare to the stated thesis from inputs. Mismatch = critical finding.

### 1.3 · Broad structural flags
Quick sweeps, not deep dives:
- **D8 · Section coherence** — do topical groups hold together?
- **D9 · Transition audit** — which adjacent-slide handoffs feel weak?
- **D14 · Closing audit** — does the close earn its weight or peter out?
- **Rhythm** — runs of >3 same-layout slides; absence of breathers.

### 1.4 · Machine QA, then look
If the deck has a QA or preview tool, run it over every slide and every click step, with contact sheets, into a temporary directory. Record the command and the counts. Judge each warning against its screenshot. Then look at every slide yourself, intermediate steps of animated slides included, and at dense slides and figures at full size. Without a tool, step through the deck in a browser. Keep a separate list of what only looking found. Details: references/audit.md, "Machine QA, then look".

### 1.5 · Two independent lenses
Start two read-only agents in **one message**, so they run in parallel and neither sees the other's result or your diagnosis:

- **Correctness**: recomputes every number from the deck's model or stated source, checks facts, units, answer keys and what each figure claims, and compares values across the deck and its series.
- **Didactics and visible text**: checks concept order (first use against introduction), rendered text, cross-references, the time budget against the slot, the plan diff and whether the closing covers the goals.

Use the two prompt templates in references/audit.md, and fill in the screenshot directory from 1.4 and the modules the deck loads, so the agents judge the rendered slide and not only its source. Each agent returns unnumbered findings with slide, quoted text, evidence, a concrete fix and its certainty, and a list of what it could not check; the correctness agent also returns the list of what it verified. **Recheck every claimed content error yourself** before it goes into the report: an agent's mistake reads as confidently as its finding.

The lenses are the expensive part: on a deck of about 40 slides with animated scenes, each agent runs for around 15 minutes and uses several hundred thousand tokens. Tell the presenter before starting them.

For a short talk with no numbers or models, the correctness lens may be a pass of your own instead of an agent. Say in the report which it was.

### 1.6 · Write §1 of REVIEW.md

```markdown
# Review: {deck title}

_Reviewed by presentation-review skill. Audience: {audience}. Thesis target: {thesis}._

## §1 · Diagnosis

### Deck conventions
(from 1.0, including the binding material found and missing)

### Summary
One paragraph. Biggest strengths, biggest weaknesses, red line clarity.

### Red line — current
Implicit thesis: "..."
Per-slide message list (numbered, one line each):
```

Hand off to Pass 2 without asking for approval — Pass 2 builds on this, still no edits.

---

## Pass 2 — Manifest

Solo, main thread. Turn the diagnosis and the two lens results into a findings report, then into a concrete plan.

### 2.0 · Findings report
Merge your own diagnosis, the QA result and both lens results. Drop duplicates, and fold a rule broken on many slides into one finding with a slide list; where the lenses disagree, give both readings and your own. Write **§2 · Findings** from the template in references/audit.md, in this order:

- **Machine QA** — command, counts, remaining warnings, and what only looking found
- **Blockers** — findings that are wrong and visible to the audience, or contradict a neighbouring deck or the decisions file; one line each, by ID
- **What holds** — the arc, the numbers that re-verify, the answer keys that are correct
- **A · Content errors** · **B · Questionable or misleading** · **C · Concept order** · **D · Visible text** · **E · Plan and timing**
- **Options for restructuring** — only when the findings call for it; lettered, each with what it saves and costs, one recommended
- **Open presenter decisions** — questions with options and a recommendation
- **Not checked** — what the QA run, the lenses and you did not cover, each with what would settle it

Number the findings continuously across categories (A1–A4, B5–B11, …) and never renumber them: the presenter answers by ID ("fix A1–A4 and C12"). The IDs are yours to assign; the lenses return their findings unnumbered. Every finding carries its concrete fix. A finding whose fix lands in another deck of the series keeps its ID, is marked "fix in {deck}", and goes into the series ledger. State the numbering basis: "slide numbers follow the deck as it stands: N slides".

With `--focus audit`, go straight to the pause in 2.4. Sections 2.1–2.3 follow only once the presenter has chosen.

### 2.1 · Target structure
Needed only when findings change the deck's shape (a restructuring option, a split, a cut). A deck whose findings are all in-place fixes keeps its structure; say so in §3 in one line and skip to 2.4.

Decide the final shape. For each current slide, assign one of:
- **KEEP** — no change or only minor polish (handled by subagent)
- **REFINE** — significant rewrite needed
- **REORDER** — move to position X
- **MERGE with** slide Y
- **SPLIT into** N new slides
- **CUT** — remove entirely
- **NEW** — add a new slide in position X (with brief)

Prefer **skipping to cutting** when the aim is to save time: a slide marked to skip live, or moved to an optional appendix, stays available to an audience that works through the deck later. Before proposing a cut or a skip, check which later slides, exercises or closing points depend on the slide (D29).

### 2.2 · Topical scoping
Divide the refined deck into **4–8 topical scopes**. Reuse the deck's existing group tags if they exist (e.g., Primer · Steering · Failure modes · Autonomy · Practice · Outlook · Close). Rules:
- Each scope is **contiguous** slides (to minimise renumbering conflicts)
- Each scope has **3–6 slides** (manageable for one agent; more = split)
- Each scope has a clear **theme** (a subagent needs to hold one idea, not a salad)

### 2.3 · Write §3 and §4 of REVIEW.md

```markdown
## §3 · Target Structure

(Before → After table or list. Show every slide's assigned action. New slides shown in their target position.)

## §4 · Agent Assignments

### Agent A — Foundations  [slides 02–03, § 01–02]
**Theme**: the mental model of what an LLM is and how reasoning sits on top.
**Goal after refinement**: two slides that make the audience able to name the base mechanism and the scratchpad extension without reading anything.
**Slides in scope**: 02, 03
**Findings in scope (from §2)**:
- D14 · Slide 02 title is a topic, not a message.
- C9 · Slide 03 scratchpad example is niche (SN2/E2) for mixed audience.
**Brief**:
- Rewrite titles as messages.
- Verify the System-1/System-2 analogy lands for the stated audience.
- Tighten body copy; cut anything not serving the message.
- Deliver a patch manifest at the end of §5 under "Agent A".

### Agent B — Steering  [slides 04–08, § 03–07]
...

### Agent C — Failure modes  [slides 09–12, § 08–11]
...
```

### 2.4 · Present the findings and PAUSE
Show the user the findings report (§2) and, if written, the plan (§3–§4). Lead with the blockers and the open decisions. Ask:
> *"These are the findings; nothing in the deck is changed yet. Which do you want fixed (by ID), and how do you decide the open questions?"*

Nothing is edited and no drafting subagent is launched until the presenter has answered. Record the answer in the review file: chosen IDs, decisions taken, and what is deliberately left as it is.

What happens next depends on the choice:
- **A handful of in-place fixes** (texts, values, labels): skip Pass 3. The main thread applies them as Pass 4 edits.
- **Many fixes, new slides or a restructuring**: write §3–§4 for the chosen option if not yet done, confirm the scopes, then run Pass 3.
- **`--focus audit`, or the presenter wants to walk through the deck first**: stop here. The review file is the result; a later round resumes from it.

---

## Pass 3 — Execute

Parallel subagents. One per topical scope. All invoked in a **single message with multiple Agent tool calls** so they run concurrently. They draft changes for the **chosen findings** and the agreed structure, nothing else.

### 3.1 · Subagent prompt template

Each subagent receives a self-contained prompt (it has no conversation context):

```
You are refining a topical section of an HTML slide deck.

DECK: {absolute path to HTML}
REVIEW PLAN: {absolute path to REVIEW.md}
YOUR SCOPE: slides {list} — {theme}
AUDIENCE: {audience}
DECK THESIS: {thesis}
DECK CONVENTIONS: {the Deck conventions block from §1: slide element, title,
  notes, stable IDs, numbering, builds/scenes, files}

Your task:
1. Read the deck file. Locate your assigned slides.
2. Read §4 of the REVIEW.md for your agent's brief, and in §2 the findings it
   lists for your scope. Draft a fix for each of them; add `finding: <ID>` to
   the edit. Never type a number: take it from the finding's evidence or
   recompute it from the deck's model.
3. Run these per-slide diagnostics on every slide in your scope:
   - D1 one-sentence message test
   - D2 title-as-message check
   - D3 3-second glance test
   - D4 signal/noise audit
   - D5 text density
   - D6 imprecision audit
   - D7 visual-speech competition
4. For any new slides in your scope, draft full HTML using the same markup
   and class conventions as the surrounding deck (DECK CONVENTIONS): notes
   where the deck keeps them, no hand-written stable IDs. Match the existing
   editorial style.
5. Produce a PATCH MANIFEST (see format below). DO NOT EDIT THE HTML.

Write your manifest into REVIEW.md under the heading "### Agent X manifest"
in §5. Follow the YAML block format exactly.

Style guardrails:
- Do not redesign the visual style. Keep class names, typography choices,
  color usage consistent with the deck's existing aesthetic.
- Match the tone register of the rest of the deck (check a few slides
  outside your scope to calibrate).
- Every proposed rewrite must be concrete — no "make clearer".
- When splitting or merging, spell out the final slide messages.

Do not modify the HTML. Manifests only.
```

Subagent type: `general-purpose` (needs Read, Write — to REVIEW.md only — and maybe WebSearch for fact-checks).

### 3.2 · Patch manifest format (enforced)

Each subagent writes one block to §5 of REVIEW.md. An edit that fixes a finding names it (`finding: D14`), so Pass 4 can report by ID what was fixed:

````markdown
### Agent B manifest — Steering (slides 04–08)

```yaml
agent: "B — Steering"
scope_slides: [04, 05, 06, 07, 08]

# Existing-slide edits. Each edit must be applyable by a single Edit tool call.
edits:
  - slide: 07
    finding: D14          # omit if the edit comes from the scope's own D1–D7 pass
    type: title
    selector: 'slide 07, <div class="title"> first child'
    before: |
      Most chemistry problems<br/>are <span class="accent">prompt + RAG</span> problems.
    after: |
      Prompt and retrieve first. <span class="accent">Fine-tune last</span>.
    reason: "Title-as-message; tighter phrasing; verdict now in title."

  - slide: 04
    type: body
    selector: 'slide 04, .body[max-width:560px] paragraph 1'
    before: "A rule of thumb, not a law. Resist fine-tuning until..."
    after: "..."
    reason: "Soft opener dilutes; lead with the operational rule."

# Net-new slides (full HTML). Position relative to existing slides.
new_slides:
  - position: after_slide_05
    label: "Context Accumulation"
    group: "Steering"
    section_number: "§ 04"   # if known; orchestrator may reassign
    message: "The model has no memory — only a growing transcript."
    brief: "Introduce what goes into the context across turns, setting up context rot later."
    draft_html: |   # in the deck's own slide markup (see Deck conventions)
      <section class="slide light" data-label="Context Accumulation">
        ...
      </section>
    speaker_note: "..."

# Restructuring flags for the orchestrator
restructure:
  - action: reorder
    from_slide: 09
    to_position: before_slide_07
    reason: "Sycophancy fits Steering arc; Context Rot needs agent concept first."
  - action: merge
    slides: [11, 12]
    into_title: "..."
    reason: "..."

# Cross-cutting concerns the orchestrator must resolve
conflicts_expected:
  - "This scope inserts 1 new slide; downstream § labels shift by +1."
  - "Positional notes only: speaker notes array index shifts by +1 for all later entries."
```
````

### 3.3 · Running the agents
Launch all topical agents in parallel:

```
Agent(description="Foundations review", subagent_type="general-purpose", prompt=<template-for-A>)
Agent(description="Steering review",    subagent_type="general-purpose", prompt=<template-for-B>)
Agent(description="Failure modes review",subagent_type="general-purpose", prompt=<template-for-C>)
...
```

Send in one message so they execute concurrently. Wait for all to finish before Pass 4.

---

## Pass 4 — Integrate

Main thread, serial. No new subagents. Apply only what the presenter chose.

### 4.1 · Read back
Re-read REVIEW.md §5 to collect every agent's manifest. If Pass 3 was skipped (a handful of in-place fixes), the edit list is the chosen findings from §2, each with the fix it already carries.

### 4.2 · Conflict detection
Walk every manifest and flag:
- **Same slide** edited by two agents (shouldn't happen if scopes are disjoint; if it does, ask user)
- **Adjacent inserts** that collide on position (e.g., "after_slide_05" from both A and B)
- **Speaker-note indices** (positional notes only) — any new slide insertion shifts all downstream indices; multiple insertions compound
- **Global renumber** (hard-coded numbering only) — sum inserts and cuts to compute final `§` labels and folio counts
- **Scene modules** — two agents changing slides that share one scene module, or a step change that the module must follow

### 4.3 · Resolve, plan the sequence
For a conflict-free plan, compute an **application order**:

1. Deletions (cuts) first — reduces index math.
2. In-place edits (titles, body copy, speaker notes) — each an independent Edit.
3. Reorders — treat as cut + insert.
4. Merges / splits — edit in place, then adjust siblings.
5. New slide insertions — bottom-up (highest-numbered position first) to avoid cascading renumber. If the deck uses stable slide IDs, mint them for new slides with the deck's own tool.
6. Global renumber pass — only if numbering is hard-coded: `§` labels and folios across the whole deck in one Python/Bash script.
7. Positional speaker notes only — rebuild the array to match the final slide count. Per-slide notes need no step.

Each step is a single Edit (or one Bash command for the renumber script or ID tool). Nothing parallel.

### 4.4 · Apply
Execute the sequence. After each meaningful group of edits, re-grep for the slide element (and § labels, if hard-coded) to confirm state.

### 4.5 · Validation pass
After all edits, run:
- **Structural sanity**: slide count matches the plan; where applicable, `§` label and folio sequences are continuous, the positional notes count equals the slide count, and stable IDs are unique.
- **Render check**: if the deck has a QA or preview tool, run it; otherwise open the deck in a browser and step through every touched slide, including its builds. Look at the screenshot of every touched slide and step; a clean exit is not a look.
- **Numbers and references**: every changed value is recomputed, and after any insert, cut or reorder every cross-reference ("see slide N") is followed again (D19, D25).
- **After a restructure**: re-run the concept-order check and the time sum (D26, D27).
- **Quick D1–D2 sweep**: for every touched slide, confirm the new title is a message (or intentionally not) and the slide has one distillable message.
- **Red line regression**: re-list new messages; does the arc still read as a story?

### 4.6 · Write §6 of REVIEW.md

Each round of changes appends one dated status block. Earlier sections and earlier blocks are not rewritten, so the file shows what was found, what was chosen and what was done.

```markdown
## §6 · Applied Changes

### Status {date}: {what triggered the round, e.g. "after the presenter's choices"}

**Fixed:** A1–A4, C12 (one line each; note where the applied text differs from the proposal).
**Re-checked:** {QA counts; which slides and steps were looked at}.
**Still open:** B5–B8, E21.
**Deliberately left as they are:** D17 ({reason}).
**Also changed:** {anything that was not a finding}.

{N} slides edited. {M} new slides. {K} reorders.
Section count: before {X} → after {Y}. Slide numbers now: {N} slides.

### Change log
- Slide 07 title: rewritten.
- Slides 09–10: swapped.
- Slide 11: new (Context Accumulation).
- ...

### Validation
- Section labels: sequential ✓ (if hard-coded)
- Folios: sequential ✓ (if hard-coded)
- Speaker notes: {count} aligned with {count} slides ✓ (if positional)
- Stable IDs: unique, new ones minted by the deck's tool ✓ (if used)
- Render check: {tool or browser} ✓
- D1 sweep: {N/N} slides have clear single messages.

### Red line after refinement
"..." (new implicit thesis, per-slide message list)
```

Tell the user what changed and what is still open, by ID. Offer a targeted next pass if anything is weak.

### 4.7 · Later rounds
When the presenter comes back with comments, typically after clicking through the deck, treat each comment as a finding: fix it, re-run QA for the touched slides, look, and append a new status block with one bullet per comment. New findings continue the ID numbering. If a comment shows a class of error the audit missed, say so and suggest adding a check for it to the project's rules or QA tool. For a series of decks, keep the one-line-per-deck ledger described in references/audit.md.

---

# Diagnostic Reference (D1–D32)

Shared across Pass 1 (broad) and Pass 3 (per-agent deep dive). D1–D18 below cover message, structure and story. **D19–D32 cover correctness, rendered text and the plan**; they are spelled out in references/audit.md and are what the two lenses in §1.5 run:

| | Diagnostics |
|---|---|
| Correctness | D19 recompute every number · D20 answer keys · D21 figures state facts · D22 one quantity, one value · D23 series consistency |
| Rendered text | D24 rendered-text leaks · D25 cross-references · D26 defined on the slide at first use |
| Plan and time | D27 time budget · D28 time against weight · D29 skip, do not delete · D30 plan diff · D31 goals covered · D32 builds |

## Per-slide — Message (D1–D7)

**D1 · One-sentence test.** State the slide's message in one complete sentence. If you can't, the slide doesn't have one yet.

**D2 · Title-as-message.** ✓ full-sentence claim · ⚠ topic-phrase pointing at a claim · ✗ bare topic. ⚠ acceptable only if paired with a visible claim (eyebrow / lede); ✗ is a failure.

**D3 · 3-second glance.** What does a reader get in 3 seconds? If the answer is "text", too dense. (Duarte: glance media.)

**D4 · Signal/noise audit.** Every element serves the message or it's noise. Enumerate each element; mark signal / noise.

**D5 · Text density.** Soft limits: title ≤ 15 words; body ≤ 40 words/column; single blocks ≤ 60 words unless quoted; tables ≤ 4 × 3 before compounding.

**D6 · Imprecision audit.** Flag: soft openers ("It's worth noting..."), vague quantifiers ("many", "often"), unearned intensifiers ("dramatically" with no number), abstract nouns instead of verbs, passive where active is sharper. Propose sharper rewrites.

**D7 · Visual-speech integration.** If projected while the speaker talks, does the slide compete (audience reads + listens → neither lands) or complement (image + speech)?

## Cross-slide — Structure (D8–D14)

**D8 · Section coherence.** Do slides within a group share a real theme, or is it a grab-bag? Could a slide move between groups equally well?

**D9 · Transition audit.** For each adjacent pair: what question does slide N raise that N+1 answers? If none, weak transition.

**D10 · Forward-reference audit.** Concepts referenced before introduction. Explicit forward-ref ("more on agents later") is good; silent is bad.

**D11 · Gap audit.** Concepts used without introduction.

**D12 · Redundancy audit.** Same ground twice. Deliberate reinforcement = good; accidental repetition = merge candidate.

**D13 · Opening audit (slides 1–3).** Promise what the deck delivers? Friction in first 30s? Cover informative without clutter?

**D14 · Closing audit.** Earns weight or peters out? Single memorable take-home? Call-to-action matches goal?

## Whole-deck — Story (D15–D18)

**D15 · Red line.** Message list reads as story or ToC? State implicit thesis. Compare to stated thesis.

**D16 · Rhythm.** Same-layout runs > 3 = monotony. Any breathers (pullquote, full-bleed visual, single-line slide)? Tonal variety (surprise, softness, punch)?

**D17 · Audience fit.** Against stated audience: undefined jargon; over-explained basics; inconsistent rhetorical register.

**D18 · Takeaway test.** Close the file. Write what they'll remember in a week. ≤ 3 items (Doumont's rule of three). Zero = no take-home; >3 = demote some.

---

# Principles — condensed reference

## Doumont — three laws
1. **Adapt to audience.** Same message, different forms for different people. Mismatch = wasted slide.
2. **Maximize signal-to-noise.** Every element helps. Noise dilutes signal even when it's pretty.
3. **Effective redundancy.** Repeat key ideas in different modes (visual + verbal; section headers + running heads; preview + payoff). Not the same words — different angles on the same point.

## Doumont — slide-specific
- One message per slide. One slide per message.
- Title = the message, as a full sentence.
- Text + speech compete in the audience's head. Prefer image + speech.
- Rule of three: ≤ 3 memorable items.
- Legibility: print 6 per letter page; if you can't read it, type is too small.

## MIT CommLab
- Titles are takeaways, not topics. *"M Dwarfs are the Most Common Type of Star"*, not *"Distribution of Stars"*.
- Prime with context before data — schematic before the chart.
- Phased reveal (animations) to prevent cognitive overload.
- Limit palette: base + one accent. Color codes (red=hot), not decoration.
- Strategic repetition: a figure in outline, body, conclusion.

## Duarte / Reynolds
- Slides are **glance media**. 3-second test.
- Story structure: empathy → contrast → variety. Introduce, complicate, resolve.
- Simplicity = clarity, directness, essentialness. Beauty is elimination.
- Spoken word carries argument and emotion; slide supports.

## When these rules conflict with the deck's existing style
Respect the style. Critique content and structure, not chosen aesthetic. The skill's job is to sharpen the message through the given style, not replace the style.

---

# Operational notes

## Parallel vs serial (deliberate design)
- **Parallel** is used in Pass 1 (the two lenses) and Pass 3 (analysis and drafting). The lenses read the same deck independently and only return findings. Pass 3 subagents work on disjoint scopes; they write to different headings in REVIEW.md. No file collision.
- **Serial** is used in Pass 4 (application). All writes to the HTML deck go through the orchestrator, one Edit at a time.

Subagents **never** edit the HTML. Lens agents return findings; Pass 3 agents only write manifests into REVIEW.md. This is the invariant that makes the workflow safe.

## The REVIEW.md artifact
- Persists next to the deck as `{deckname}.REVIEW.md`, or in the place the project already uses for review notes.
- Survives sessions. A user can say "continue the review from Pass 3" or "I walked through it, here are my comments", and the skill can resume.
- Sections: §1 Diagnosis · §2 Findings · §3 Target Structure · §4 Agent Assignments · §5 Patch Manifests · §6 Applied Changes (one dated status block per round).
- Each section is appended; nothing is overwritten. The file tells the story of the review itself.
- A review file written before the findings report existed has five sections (§2 Target Structure … §5 Applied Changes). Resume it under its own numbering.

## Pause points (where the user steers)
- After Pass 2: show the findings and, if written, the plan. The presenter chooses findings by ID and decides the open questions. With `--focus audit` the review ends here.
- Between Pass 3 and Pass 4: show the aggregated manifests, let user cherry-pick which changes to apply (or apply all).
- After Pass 4: show the status block and validation, offer targeted follow-up.

## Known deck conventions
Two patterns this skill has been used on. Treat them as examples; §1.0 decides what the deck in front of you does.

| | Single-file deck | Scene-engine deck |
|---|---|---|
| Slide | one `<section>` per slide, often inside a `<deck-stage>` web component that auto-counts children | `section.slide` in a lecture/talk HTML file |
| Title / label | heading in the slide; `data-label` gives a short semantic label | `data-title` (also shown in the footer), optional `data-section` |
| Notes | `<script type="application/json" id="speaker-notes">`: JSON array, index aligned with slide order | per-slide `data-notes`; optional `data-bridge` line to the next slide |
| Stable IDs | none | `data-id`, minted by the engine's ID tool, never hand-edited |
| Numbering | `§` labels in `<span class="sect">`, folios in `.foot` spans | computed at runtime |
| Builds | usually none or CSS-only | `data-step` / `data-until` on elements; scene functions in separate JS modules draw per step |
| Render check | open in a browser | the engine's QA tool (screenshots every slide and step) |
