---
name: paper-miner
description: Mine a body of literature into a structured, queryable dataset — design the mining schema with the researcher from a shared vocabulary of measurands, methods and reusable modules, extract every number with its verbatim quote and location by parallel agents with vision on tables and figures, check each record against the schema and the measurement rules, then analyse on gated subsets. Two ways in: discover papers for a quantitative question, or triage a pile of PDFs the researcher already has. Use when someone wants statistics or relations across many papers ("in what fraction of reports…", "how does X change Y across the literature"), a literature dataset, or a schema for mining papers.
argument-hint: "[project-dir] — scaffold or resume; without it, asks for the question or the pile"
---

# Paper miner

Turns a body of literature into a **dataset**: one record per paper, its samples as rows, every number traceable to a verbatim quote and a location in the source. Then answers the question on that dataset, with the gate of every statistic stated.

The schema is not invented per project. It is composed from a **vocabulary** (measurands with their quantity kinds and units, methods, steps, component roles — `vocabulary/`) and **modules** (reusable blocks such as gas physisorption or colloid size and charge — `modules/`), so values from different papers, and from different mining projects, land in the same slots and can be pooled, converted and compared. The schema format is a node tree compiled to JSON Schema 2020-12 with `x-measurand` / `x-module` markers; a platform that speaks this format can import the records as they are.

Typical shapes:
- *"In what fraction of reports of {phenomenon} was {parameter} ≤ {threshold}?"* (discovery)
- *"Here are 200 PDFs on {topic} — sort them, then extract {structure / method / measurement} data so I can find X → Y relations."* (existing pile)

## What it produces

- a clean, deduplicated corpus with a greppable map (`corpus-map.{json,yaml}`, `corpus-index.csv`)
- a **mining schema** designed with the researcher, reviewed on an annotatable page, stress-tested on real papers: `schema/tree.json`, `schema/schema.json`, `schema/proposed/` for any new terms
- one checked **record per paper** (`03_extraction/`), with supplementary-information gaps listed per paper
- an **analysis** answering the question(s), with gates, limitations and links back to the records

## Two ways in — decide first

| | **A · Discovery** | **B · Existing pile** |
|---|---|---|
| Start | a question, no PDFs | a folder of PDFs |
| First phase | **1A** search → candidates → the human fetches PDFs | **1B** dedup → characterize → map → restructure |
| Then | both continue with **2 Schema → 3 Extract → 4 Analyze → 5 SI follow-up** |

They combine: triage a pile, then run discovery to fill the gaps the overview exposed.

## References (read the one for the phase you are in)

- `references/schema-model.md` — **read before Phase 2.** The node tree, the measurement record (27 fields, who fills which), the envelope, the paper block, samples, modules, conditions and series, pooling, the measurement rules.
- `references/vocabulary.md` — the vocabulary format, the override search path, proposals, refreshing a snapshot.
- `references/schema-derivation.md` — Phase 2, step by step.
- `references/corpus-triage.md` — Phase 1B.
- `references/vision-and-si.md` — Phase 3: tiles for tables and figures; supplementary-information gaps.
- `references/analysis-derivation.md` — Phase 4: gate → pair → absence → de-conflate → verify → deepen → architect.
- `references/examples/msn-template-removal.*` — a complete small example: tree, compiled schema, an illustrative record.

## Scripts (`scripts/`, run with the project's `.venv/bin/python`; `pip install jsonschema pymupdf pillow`)

- `vocab.py` — look up terms and units, check the snapshot's hashes (`check`, `find <registry> <text>`, `show <registry> <key>`, `units <quantity_kind>`, `convert`)
- `schema_tree.py` — `new` (literature start), `stamp` (a module into the tree), `lint`, `compile`
- `review_schema.py` — the annotatable review page; exports a feedback JSON
- `check_records.py` — validate records against the compiled schema and the measurement rules
- `import_vocabulary.py` — replace the vocabulary snapshot with a newer export
- `dedupe_manifest.py`, `build_corpus_map.py`, `restructure_corpus.py` — Phase 1B
- `render_tiles.py` — a PDF page as full view plus sub-1.15 MP overlapping tiles for vision

**Vocabulary search path:** `--vocab-dir`, then `PAPER_MINER_VOCAB`, then the bundled `vocabulary/`. Point it at a newer or house export without touching the skill; project proposals in `schema/proposed/` are merged on top and marked as proposed.

## Project layout

```
{project-dir}/
├── workflow.md          # question(s), unit of analysis, design forks, inclusion criteria
├── _corpus/             # B: manifest.json, corpus-map.{json,yaml}, corpus-index.csv
├── corpus-overview.md   # the human read of the pile
├── 01_discovery/        # A: queries.md, candidates.md, relevance_gate_drops.md
├── 02_sources/          # PDFs + _status.md
├── schema/              # tree.json, schema.json, proposed/, review.html, *.feedback.json, versions/
├── 03_extraction/       # one record per paper (<id>.json), excluded.md, aggregate.md
└── 04_analysis/         # dataset.json, a flattened sample table, one folder per thread
```

---

## Phase 0 — Scope and unit of analysis (always)

Write `workflow.md`: the question(s) and hypothesis; **the unit of analysis** (usually the sample, not the paper — `schema-derivation.md` Step 1); inclusion criteria; the statistic(s) wanted and their caveats. Then pick the way in.

## Phase 1A — Discovery

Goal: `01_discovery/candidates.md`, covering the question from several angles, with enough metadata for the human to fetch PDFs.

1. Brainstorm 5–10 **search clusters** (obvious phrasing, synonyms, adjacent mechanism, controls and methodology). Log them in `queries.md`.
2. Run each against a paper-search MCP if one is connected (`search_papers`, `get_citation_graph` to snowball from a strong seed) and web search. Run independent searches in parallel.
3. **Relevance gate before any candidate is added.** `workflow.md` lists `must_match` terms the abstract must name (material class, modality, assay). Resolve the metadata, check the abstract names every term, and log failures in `relevance_gate_drops.md` (DOI + reason). *Without this gate a calibration run saw ~43 % false positives at extraction, a third of them wrong-material-class hits the abstract would have caught.*
4. Per passing candidate: title, authors, year, journal, DOI, link, source cluster, why included, the `must_match` terms it names.
5. **Dedup by DOI** (fallback: first author + year + title prefix). Report counts, cluster coverage and gate drops. **Stop** until the human has put the PDFs in `02_sources/`.

Then the human drops the PDFs (any names) and notes what they couldn't get. Map files to candidates (filename DOI hints, then order; spot-check three), rename to `{NN}_{firstauthor-or-year}-{shortslug}.pdf`, write `02_sources/_status.md`, and report `N of M` with the missing ones by reason. Missing PDFs leave the denominator.

## Phase 1B — Corpus triage → `references/corpus-triage.md`

1. **Dedup** — `dedupe_manifest.py <root>` → byte-unique `manifest.json`.
2. **Characterize** — one agent per unique file reads ~4 pages → bibliography, classification against the scope, proposed slug, one line. Persist `records.json`.
3. **Map** — `build_corpus_map.py` → the map plus a **second dedup by DOI**. A same-DOI item may be the **SI** with unique data: rescue it, don't drop it.
4. **Overview and restructure** — write `corpus-overview.md`; then, **only with the human's explicit approval**, `restructure_corpus.py` moves papers into theme folders, quarantines duplicates (never deletes), writes a reverse script and checks no content hash was lost.

Report the funnel: files → byte-unique → distinct papers → on-topic → core.

## Phase 2 — Design the schema with the researcher → `references/schema-derivation.md`

1. `schema_tree.py new` — envelope, paper block, empty `samples` list.
2. Settle the design forks (granularity, depth, grounding).
3. Resolve every quantity to a **measurand** from the vocabulary; method, conditions, statistic and series are slots, not new measurands. Descriptive facts are fields.
4. **Stamp modules** into the samples (`schema_tree.py stamp … --into samples`); add the question's own fields.
5. Propose new terms only for genuinely new quantities, into `schema/proposed/`.
6. `lint`, `compile`, then **review**: `review_schema.py` → the researcher annotates → feedback JSON → apply → next version. Repeat until nothing is open.
7. **Stress-test** the full extraction on 4–6 hard papers, check the records, have a separate **critic** break the schema (empty fields, homeless information, ambiguity, granularity, over-specialised measurands). Refine, then **lock** `tree.json` + `schema.json` + `proposed/` under a version.

## Phase 3 — Extraction (a parallel agent team; vision and SI mandatory)

One record per included paper in `03_extraction/`. **Never extract serially in the main conversation** — it burns context on full texts and is slower.

**Orchestration.** By default, background `Agent` calls in one message: batches of 5–8 papers, grouped by theme, each agent writing only its own records. If the `Workflow` tool is available and the run is large, a pipeline fan-out with the compiled `schema/schema.json` as the agents' structured-output schema gives validated, resumable returns.

**Each agent prompt is self-contained** (agents share no memory): the question and unit of analysis, its paper list (id, file, DOI), the compiled schema inline, the tool list, and the rules below.

**Per paper:** pull the text layer (PyMuPDF or `pdftotext`); if it is empty or garbled, render pages and read images. Read the whole paper (in chunks if long). Decide inclusion. Fill the record.

**Rules for every agent:**
- **Never invent quotes or numbers. Empty beats a guess.** Every result-bearing number gets `raw` (the token as printed), `quote` (the sentence or table cell, character-faithful) and `location` (page, table, figure).
- **One measurement = one measurand.** The unit exactly as reported (it must belong to the measurand's quantity kind); the technique in `method`; required facets and other conditions in the `conditions` group; a swept axis as a `series`; `statistic` (mean, median, …) and `value_shape` (point, range, bound, qualitative) as reported. Leave derived fields (normalised value, comparability) out: they are computed on read.
- **`status` honestly:** `reported`, `not_reported`, `not_applicable`, `below_detection`, `below_quantification`, `above_range`. A measurement the schema asks for and the paper doesn't give is `not_reported`, not omitted.
- **Vision-verify every result-bearing number** from a table or figure. Text extraction silently corrupts them (`µ`→`m` is a 1000× error, `10⁻¹¹`→`1011`, lost minus signs). Render with `render_tiles.py PAPER.pdf <pages…>` and read the sub-1.15 MP tiles at native resolution; note what was vision-checked in `paper.extraction_notes`. A value printed in a figure (a label, an inset table) may be read and marked as read from the figure; **a curve is never digitised** — record it as a gap with its location.
- **Flag SI gaps, don't block on them.** Fill `paper.known_gaps` with exactly what only the SI holds and where it is referenced. Never guess an SI value.
- **Claims** go in `paper.claims`, each naming the samples it is about.
- **The disk is the source of truth** — each agent writes only its own files.

**Return contract** (≤200 words): included / excluded with reasons; key values per paper; schema surprises; SI-gap count; anything that needs a human look.

**After all return:** `check_records.py schema/schema.json 03_extraction/` — every record must pass. Send failures back to the agent that wrote them (`SendMessage` keeps its context) with the rule codes, not to a new agent. Then aggregate counts and exclusion reasons in `aggregate.md`.

## Phase 4 — Dataset and analysis → `references/analysis-derivation.md`

A clean dataset still yields a **wrong paper** if the derivation is sloppy. The spine is **gate → pair → ask about absence → de-conflate → verify → deepen → architect**.

1. Assemble `dataset.json` from the checked records and a **flattened sample table** (one row per sample, measurements converted to each measurand's canonical unit with `vocab.py`, method and conditions as columns).
2. **Pool only like with like:** same measurand, same method where the measurand is method-sensitive, same statistic, same value nature, required facets present. Rows missing a required facet are set aside and counted, never guessed.
3. **Gate before you aggregate** — every statistic runs on a stated subset, and every caption states it (`N` + filter).
4. **Compute relations, don't extract them** — pair each variant with the baseline its own paper names; treat `not_reported` as data; de-conflate quantities that share a label before correlating.
5. **Adversarially verify every headline** — re-derive it independently from the records; a separate skeptic re-grades judgment calls.
6. Several focused threads over one gated corpus beat one script.
7. `findings.md` per thread: headline with N and caveats, distributions, subgroup and relation splits, **limitations** (conversions, missing PDFs, open SI gaps, method heterogeneity), citations by author-year, links to records.

## Phase 5 — SI follow-up and deep modules (optional) → `references/vision-and-si.md` §B

Collect `paper.known_gaps` across the records, hand the human the list so they can fetch the SI files, then run a narrow second pass that reads only the SI and **fills the flagged slots** on the existing records (merge, don't re-extract). Re-run the analysis.

When one sub-question needs more depth than the base schema carries, don't bloat it: define an extra module, stamp it into a schema version, and run a targeted follow-up pass that fills it on the existing records (`analysis-derivation.md` §6).

## Phase 6 — Hand-off (optional)

The locked `schema/` folder plus `03_extraction/` is a self-contained import package: the tree, the compiled contract, proposed terms with definitions, and records that already pass the measurement rules. Records leave as `data_origin: literature`, `produced_by: agent_extracted`, `verification: unverified`; a human review flips `verification`, never `produced_by`. Proposed terms are for a registry owner to accept or map to existing terms — never assume a proposal was accepted.

## Operating rules

- **Compose, don't invent.** Measurands from the vocabulary, blocks from modules; method, conditions, statistic and series are slots. A measurand per method fragments every pool.
- **Never invent papers, DOIs, quotes or numbers.** Candidates come from real searches, values from real PDFs. A statistic without a traceable quote is retracted.
- **Two dedup passes for a pile:** bytes, then DOI. Check same-DOI items for SI before setting them aside.
- **Discovery halts at the PDF-collection boundary.** No scraping, no guessing.
- **Restructuring a pile is reversible by construction:** quarantine, reverse script, content-hash check.
- **The schema is reviewed and tested, not guessed:** the researcher annotates it, real papers stress it, a critic breaks it.
- **Extraction is a parallel team:** vision-verified numbers, units as reported, SI gaps flagged, empty beats a guess, every record passes `check_records.py`.
- **Analysis runs on gated, like-for-like subsets, and every headline is re-derived.** Keep internal ids out of the write-up.
