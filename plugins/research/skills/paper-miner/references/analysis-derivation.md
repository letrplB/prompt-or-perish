# Analysis derivation — from a locked dataset to verified findings (Phase 4)

Phases 0–3 give you a grounded, queryable dataset. Phase 4 is where it becomes
*findings* — and it has its own reusable structure that decides whether those findings
are trustworthy. An earlier version of this skill treated this as "write `analyze.py`, write
`findings.md`." The calibration run showed that a clean dataset still yields a **wrong
paper** if the derivation layer is sloppy: you can pool incommensurable quantities into a
sign-flipped correlation, let a review's cited materials contaminate a primary statistic,
or report a champion number the paper's own data doesn't back. This doc is the blueprint
for the layer between `dataset.json` and `findings.md`.

The seven moves below are ordered: gate → pair → ask-about-absence → de-conflate →
verify → deepen → architect. Each ties to a concrete defect it prevents.

---

## 1 — Gate before you aggregate (data-hygiene gates)

Every quantitative claim runs on a **gated subset**, never the raw corpus. The gate is the
*first thing* every analysis script does, and **every figure caption states the gate it
applied** (`N` + the host / origin filter). Each gate is tied to an observed defect so
the analysis cannot repeat it:

- **Identity / host gate** — keep analogues and off-class rows out of the primary statistic
  (e.g. `host_cation == K`). *Defect it prevents:* a Li-spinel and a Na-oxide silently
  plotted as if they were genuine doping points.
- **Evidence-quality gate** — regress on measured data only (a sample-level `origin ==
  primary` field — never a second `data_origin`, which belongs to the record envelope); computed (DFT) and cited (review) rows are mechanism context on a
  separate lane. *Defect:* a review's 27 cited materials polluting primary granularity.
- **Paper-type gate** — `primary-experimental` / `combined-exp-theory` for the data axis.
- **Sort-the-axis-you-annotate** — if a row carries an annotated variable (`[Ni 0.x]`),
  sort rows by that exact variable, not by element or paper id. *Defect:* an annotated Ni
  column that read as a jumble because rows were sorted by paper id.
- **Quote-or-it-didn't-happen / absence-is-a-datum** — `not_reported` is a tracked value,
  never silently merged with a real measurement or a zero (see §3).
- **Deep-over-broad** — where a deep analytical module exists it is authoritative; keyword
  classification of free text is a fallback only (see §6).

> Calibration run (battery-cathode corpus): raw **495 material rows / 94 papers** → gated **228 materials**
> (`host_cation==K` AND `origin==primary`) is the substrate for *every* lever
> claim. The gate logic lives at the top of each thread's `audit.py`; a shared `style.py`
> carries the palette **and** the one-line `GATE_CAPTION` every figure prints.

## 2 — Compute relations; don't extract them (within-unit pairing)

The nested schema extracted **both sides per entity** (a variant's properties *and* a
`baseline_ref` link to the in-study control). The relation is computed **now**, at analysis
time — you never asked an extraction agent to judge "did doping help?" Pair each variant to
the control **its own paper names**, take the within-paper Δ, and cross-lab noise cancels.

- Match `baseline_ref` to a sibling entity's `label`; fall back to a `role==baseline-*`
  sibling that passes the identity gate. Report how many pairs came from each path.
- Read both metrics of a pair from **one consistent measurement entry**, not two
  independent ones (mixing entries shifts the median).
- A within-unit Δ is the honest version of the relation; a cross-paper pooled regression is
  the noisy one — prefer the pair, report the pool only as context.

> Calibration run (battery-cathode corpus, thread 3): **86 doped→control pairs / 47 papers** (83 via
> `baseline_ref`). Retention improves in **90 %** of pairs (median +19 pp); capacity is a
> **coin-flip, 57 %** (34/79 pairs *lose* capacity). The asymmetry is invisible to a pooled
> regression and obvious in the pairs.

## 3 — Absence is a finding (the reporting / blind-spot axis)

Because the schema distinguishes `not_reported` from `not_applicable`, you can ask a
question the data's *presence* answers: **how often is parameter X reported at all?** That
is the blind-spot statistic, and it is often the most defensible contribution — a reporting
gap no narrative review quantifies. Split it **overall vs. the top performers** (do the
papers a reader most wants to copy document the decisive parameters *less*?).

> Calibration run (battery-cathode corpus, thread 2): the thermal endpoint is well reported (method 96 %, temp
> 75 %) but the kinetic/handling path collapses — cooling rate **3 %**, heating ramp 19 %,
> humidity handling 41 %. And the top-retention quartile reports the handling parameters
> *less* than the rest. "The absence is the datum" only works because `not_reported` was a
> tracked value at extraction — the schema decision (§schema-derivation) pays off here.

## 4 — De-conflate before you correlate (the Simpson's-paradox trap)

One field label routinely hides **physically incommensurable quantities**. Pool them and
you can manufacture a correlation with the *wrong sign*. The thing that saves you is the
grounding **quote**: the verbatim text says which quantity each number actually is.
Procedure: classify each value by *what it physically measures*, then correlate only within
a like-for-like subset — and show the pooled fit beside it, labelled spurious.

> Calibration run (battery-cathode corpus): "volume change %" conflated four quantities — per-cycle operando
> strain, full-charge lattice change, Na→K ion-exchange during *synthesis*, and electrode
> swelling after 100 cycles. Pooled, they gave **r = +0.64** ("more strain, better
> cycling" — physically backwards). The genuine per-cycle subset gave **r = −0.55 (n = 8)**,
> the correct physics. The trap was only visible *because the strain-type quotes were
> kept*; a naïve meta-analysis would have published the artifact.

## 5 — Adversarially verify every headline

Treat the first number as a draft. For each headline: **re-derive it independently from the
raw records** (a second pass that re-reads `dataset.json` rather than trusting the analysis
script), and for any judgment call (claim strength, an "overclaim" verdict) have a
**separate skeptic agent re-grade** it. Bake this into every thread, not a final QA sweep —
it routinely moves numbers and flips verdicts.

> Calibration run (battery-cathode corpus): the verify pass flipped one paper's capacity claim
> *thin → overclaimed* and another *supported → thin*, and corrected a retention median;
> in Thread 1 it surfaced sub-physical d-spacing artifacts that tightened a gate (≥ 5.5 Å)
> and caught a dehydrated row leaking into the anhydrous bin. None were visible from the
> headline alone.

## 6 — Two-tier data: a deep module beats broad free-text

When one sub-question needs more than the base record carries, don't bloat the base schema —
run a **targeted deep-extraction module as a follow-up pass** (the same fan-out machinery as
the SI pass in §vision-and-si, but pointed at analytical depth, not SI gaps). It augments
existing records with a structured sub-object and is authoritative wherever it exists; the
broad base field is the fallback. Keep the module as its own schema file
(`schema-modules/<name>.module.json`) that declares the base path it fills and when it
applies.

> Calibration run (battery-cathode corpus, thread 4): `samples[].peak_shape_analysis` — per-peak
> shape / symmetry / FWHM / `vs_baseline` morphology, all vision-verified — was filled by a
> dedicated dQ/dU follow-up pass over **193 materials / 64 papers**, *deeper and broader*
> than the broad `redox_features[]` read it supplements. Every Thread-4 symmetry finding
> runs on the module; the broad field only backstops where the module is absent.

## 7 — One corpus, many analyses (the multi-thread architecture)

A rich nested dataset answers *several* questions, so the analysis layer is **not one
script** — it is a set of focused threads over the same gated corpus, plus one broad
mechanism analysis the focused threads cite. Each thread is self-contained and re-runnable:

```
04_analysis/
├── <broad mechanism analysis>/   # the cross-cutting regression doc the threads cite
└── <thread_N>/                   # one focused question
    ├── audit.py                  #   re-applies the gate, writes intermediate/
    ├── intermediate/             #   the paired/aggregated CSVs (the audit trail)
    ├── figN_*.py                 #   numbered in reading order == "Figure N" in the write-up
    ├── style.py                  #   shared palette + GATE_CAPTION
    ├── README.md                 #   question, gates, findings, run order
    └── FIGURES.md
```

Rules that keep it a blueprint, not a mess:
- **Each script auto-globs the full corpus and re-applies the gate itself** — no script
  depends on another's filtered output; any one is reproducible alone.
- **Numbers flow into the write-up with author-year + a numbered citation**; the analysis
  -internal corpus ids (`idNN`) stay in the analysis folder (scripts, READMEs, intermediate
  CSVs) and **never** appear in the reader-facing document.
- **Figures are numbered in reading order** and the caption restates the gate (`N` + filter).
- The **broad mechanism doc is kept** as the integrative backbone; the focused threads sharpen
  one slice each and link back to it.

> Calibration run (battery-cathode corpus): one gated corpus → Threads 1–4 (hydration, synthesis-reporting,
> doping-benefit, dQ/dV assignments) + a broad structure↔echem mechanism analysis, each its
> own folder; findings feed a set of cross-linked write-ups with proper citations.

---

## Heuristics

- **The gate is the substrate.** State it in every caption; if you can't name the filter, you
  don't know what you measured.
- **Extract both sides, compute the relation.** A relation an agent "judged" during
  extraction is unverifiable; a Δ you computed from two grounded numbers is auditable.
- **The grounding quote is the antidote to the conflation trap** — keep it, and read it
  before you correlate two columns that share a label.
- **A headline you didn't independently re-derive is a draft**, and a strength verdict you
  didn't have a skeptic re-grade is an opinion.
- **Absence is a datum only if `not_reported` was tracked** at extraction — the blind-spot
  statistic is a payoff of the schema decision, not an afterthought.
- **Deep module authoritative where present; broad field is the fallback** — don't average
  the two, prefer the deep one and backfill.
- **One corpus → many threads, each re-runnable from the raw corpus.** Reproducibility per
  thread beats a single monolithic notebook.
