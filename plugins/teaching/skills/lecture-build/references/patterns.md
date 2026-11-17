# Optional patterns

Three devices that turn a sequence of lectures into one course. Choose them in phase 2 (storyline § 3); from then on the decisions, every lecture plan and every brief name them, and the orchestrator checks them in review. Use none, one or all; a device that does not fit the course is worse than none.

---

## Frame device

A small, fixed form that returns in every lecture and carries the spine. The students learn the form once and then read each new instance in seconds.

**Shape:** a card or table with the same fields every time, a fixed place in the rhythm (e.g. "today on trial" after the quiz, the verdicts at the end), and a cumulative review in a late lecture where the whole pile is seen at once.

**Example form (a model on trial):** *Model · Prediction · Experiment · Verdict*, with a stamp: *holds* / *partly* / *refuted*. A lecture puts 2–4 models on trial; the last lecture of the part reviews every card.

**Rules:**
- The fields never change; the content of each card fits on one slide.
- The verdict follows from the experiment shown, never from authority ("as everyone knows").
- A model that "partly" holds says where it stops working.
- Every lecture plan lists its device entries; the summary slide refers back to them.

**Invented example (General Chemistry I):** a *prediction card* — *Claim · What it predicts · How we tested it · Verdict*. L08: "Rate is proportional to concentration" · "halving c halves the initial rate" · "initial-rate data, three runs" · *holds for first order; refuted for zero order (enzyme saturated)*.

---

## Running case

One situation from the students' world, unlocked line by line across the course, so that each lecture's content is needed to read the next line. Typical forms: a patient's lab report, an investigation file, a lab notebook, a product failure.

**Rules:**
- **Write the whole case first** (all lines, the resolution, the lecture that unlocks each line) as `_rebuild/02a_case.md`, before any lecture plan. Every line must be readable with exactly the lectures before it.
- **Never leak the resolution early.** Name the lecture where it may first appear; before that, no slide, note, quiz option or optional slide may name it. Later lines are hidden, not greyed in.
- Each unlock is shown on a fixed card (one component, new rows highlighted) at a fixed point in the rhythm.
- Numbers in the case come from the model file like every other number; a clinical or technical claim stays at textbook consensus, and anything beyond goes to the lecturer as ⚠️.
- A builder shows exactly its lecture's unlock plus the earlier ones (the brief names the leak rule).

**Invented example:** *The expiring tablet* — L02 unlocks the label (dose, shelf life 24 months at 25 °C); L06 the assay method; L08 the potency over 12 months (first order, 90 % after 4.6 months); L09 the storage log (the cabinet next to a radiator) and the resolution: temperature, via Arrhenius.

---

## Assessment alignment

Every lecture prepares the tasks students will meet (seminar sheets, tutorial versions, the exam catalogue), and **never pre-solves them**.

**Rules:**
- **Map tasks to slides** in the storyline (§ 5 "Seminar tasks") and in each lecture plan's header. A task that no slide prepares is a gap to fix in the plan; content that never was on a slide is allowed but flagged in the notes and the build log.
- **No collisions.** A lecture or recap example never uses the system, numbers or scenario of a seminar task, a tutorial version or an exam item. Grep the sheets for every example system before building, and again after.
- **Same type, different system.** The example teaches the idea with another substance or situation of the same kind (a task on N₂O₅ decomposition → the lecture uses H₂O₂).
- **No disguised walk-through.** A different system protects the numbers but not the solution path: a numbered chain, a filled-in table or a full recipe on an analogous case still pre-solves the task type. Show why the method works, not the steps of the task.
- **Assessment checks** in the lecture (2 items per lecture in the exam's format) are written fresh, inspired by the catalogue's real items, never copied, each with its solution path and the reason for every wrong option.
- **Scope by date.** A recap or exercise uses only what was taught up to that seminar's deadline.
