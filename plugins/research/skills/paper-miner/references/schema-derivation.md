# Schema derivation — from research scope to a locked mining schema (Phase 2)

The model is in `schema-model.md` (node tree, measurement record, envelope, paper block, samples, modules) and the vocabulary in `vocabulary.md`. This doc is the *process*: design with the researcher → resolve every quantity to a measurand → compose from modules → review → stress-test → critique → lock. It is a loop, not a one-shot.

Two schemas exist in a mining run; don't conflate them:
- **Characterization schema** (Phase 1B, light): bibliography + classification + proposed filename, from ~4 pages per paper. See `corpus-triage.md`.
- **Mining schema** (this doc, deep): one record per paper, the whole paper read, every result-bearing number a measurement with its quote and location.

All commands run from the skill folder with the project's `.venv/bin/python`.

---

## Step 1 — Fix the unit of analysis

Ask: *what is the row in the final table?* Almost never "a paper". A paper reports several samples (a baseline and N variants), each with its own measurements. So the record is **one paper** and the queryable rows are its **`samples[]`**, keyed by `label`. Every literature schema starts this way:

    python scripts/schema_tree.py new <schemaKey> "<label>" -o schema/tree.json

which writes the basic envelope (`label`, `data_origin`, `produced_by`, `verification`), the `paper` block (summary, research focus, keywords, claims, known gaps, extraction notes) and an empty `samples` list.

If the questions are relations (dopant → capacity, template removal → pore size), add the fields that make pairing computable *on the sample*: `role` (baseline / variant / reference), `baseline_ref` (the label of the sample its own paper compares it to), and `origin` (primary / computational / cited) when reviews or theory are in scope. Relations are computed at analysis time from these, never extracted as prose (`analysis-derivation.md` §2).

> Calibration (battery-cathode corpus): one paper → baseline + 4 doping levels = 5 sample rows.

## Step 2 — Settle the design forks with the researcher

| Fork | Options | Default |
|---|---|---|
| **Granularity** | every sample / regression-ready only / champion + baseline | every sample |
| **Coverage depth** | deep on all / deep on core, light on rest / core only | deep on core, light on rest |
| **Grounding strictness** | quote every datum / quote claims and key relations only | quote every datum |

The measurement record only *requires* `measurand`, `status` and `location`; the miner's own rule is stricter — **every result-bearing number carries `raw` and `quote`**. Enforce that in the extraction rules, not by bending the schema.

## Step 3 — Resolve every measured quantity to a measurand

This is the step that makes mined values comparable with each other and with lab data. For each quantity in scope:

1. **Find the measurand** in the vocabulary (`python scripts/vocab.py find measurands <text>` searches keys, labels and aliases; `show measurands <key>` prints one). Its quantity kind owns the units: the record stores the unit *as reported*, and it must be one of that kind's units.
2. **Method, condition and statistic are not new measurands.** Ask of every candidate leaf: *new quantity, or a known measurand under a method, a condition or a statistic?*

   | tempting new measurand | resolves to |
   |---|---|
   | `bet_surface_area` | `specific_surface_area` + `method: bet` |
   | `dls_size_in_water` | `hydrodynamic_diameter` + `method: dls_cumulants` + condition `medium: water` |
   | `zeta_at_ph7` | `zeta_potential` + conditions `medium`, `ph` |
   | `mean_particle_size_tem` | `particle_diameter` + `method: transmission_electron_microscopy` + `statistic: mean` |
   | `relative_pressure_p_p0` | a condition, not a result |

   A method-sensitive measurand (`methodSensitive: true`) pools only within one method, so the method is part of its identity in analysis — but still a slot, not a new key. Required facets (`requiredFacets`, e.g. `medium` for zeta potential) go into the sibling `conditions` group; a value without them is set aside at analysis time, never guessed.
3. **Sweeps → `series`** on the measurement node (`axisLabel`, `axisUnit`), never a list of separate measurements.
4. **Descriptive facts → fields** (text, select, boolean, entity reference, component role), not measurements: the surfactant name, the shape class, the synthesis route.
5. **Propose a new term only for a genuinely new quantity** (or method, step, component role). Write it to `schema/proposed/<topic>.json` in the vocabulary format: key, label, one-line definition, aliases, and for a measurand its role, quantity kind, canonical unit and allowed value shapes. If no quantity kind fits, propose that too — with its unit table checked against the SI brochure, never guessed. Most corpora need few or none.

## Step 4 — Compose from modules

Modules are the reusable blocks (`modules/`): stamp them into each sample rather than rebuilding them.

    python scripts/schema_tree.py stamp schema/tree.json gas_physisorption --into samples
    python scripts/schema_tree.py stamp schema/tree.json colloid_size_charge --into samples

A stamped group keeps its module identity (`fromModule`, `moduleNodeId`), so every schema that stamps the same module yields values that pool together. Add the research question's own fields and measurements next to the modules. When a block recurs across two questions, promote it to a module file (`modules/<id>.json`, `mining-module/1`); until then keep it local.

Then lint and compile:

    python scripts/schema_tree.py lint schema/tree.json --proposed schema/proposed
    python scripts/schema_tree.py compile schema/tree.json -o schema/schema.json

Lint refuses unknown terms, units outside their quantity kind, duplicate keys, collections without a key field, and constructs an importer refuses (`oneOf`, `anyOf`, conditionals); proposed terms pass with a warning. The compiled schema is JSON Schema 2020-12 with `additionalProperties: false` everywhere and `x-measurand` / `x-module` / `x-fieldDef` markers, so it works both as forced structured output for extraction agents and as an import contract.

## Step 5 — Review with the researcher

    python scripts/review_schema.py schema/tree.json -o schema/review.html --proposed schema/proposed

The researcher opens the page, reads each measurement with its unit, method sensitivity and required facets, marks nodes keep / change / remove / question with a note, and exports `<key>-v<N>.feedback.json`. Apply every item (anchored by node id and path), bump the version, regenerate, and pass `--feedback` with the previous export so the next round shows what was asked. Repeat until there are no open items.

## Step 6 — Stress-test on representatives, then a critic

Pick 4–6 papers spanning the **hard cases** (multi-variant primary, theory, an edge sub-type, a review, an anomaly). Run the full deep extraction against the draft (Phase 3 rules), check the records with `scripts/check_records.py`, then a separate **schema critic** reports:

1. Fields systematically **empty** → demote to optional or drop.
2. Real information with **no home** → add a field or measurement.
3. Fields used **inconsistently** → tighten (select options, a narrower definition).
4. Whether **granularity** held (samples split and merged right; cited materials kept out of primary rows by `origin`).
5. **Over-specialisation:** every measurement that should be a known measurand plus a method, condition or statistic.
6. Concrete ADD / REMOVE / RENAME / RE-MEASURAND / RESTRUCTURE recommendations.

> Calibration (battery-cathode corpus): one pass found a field holding three incompatible quantities (cm²/s, CV, eV) — three measurands; a review's cited materials polluting primary rows (fixed by `origin`); and the metric papers actually report (Mn³⁺:Mn⁴⁺ ratio) having no home. None were visible from the abstract design.

## Step 7 — Lock

Apply the critic's changes, re-test if anything structural moved, then lock `schema/tree.json` + `schema/schema.json` (+ `schema/proposed/`) under a version. The schema may still evolve during the run: keep changes **additive and optional** so completed batches stay valid, note them for a final reconciliation pass, and keep the versioned files as the audit trail.

---

## Heuristics

- **The unit of analysis is the spine.** Get it wrong and no measurand choice saves you.
- **Reach for the vocabulary before a proposal.** The quantity almost always exists; the "new measurand" is almost always a known one under a method, condition or statistic.
- **A schema you didn't test on a real paper is a guess.** Five papers expose more than five hours of design.
- **Over-specification costs as much as omission** — empty fields train extractors to fill them with noise; a measurand per method fragments every pool.
- **`not_reported` is data.** The measurement `status` distinguishes it from `not_applicable`; record-level absence goes in `paper.known_gaps`.
- **Keep the critic adversarial and separate** — its job is to break the schema, not to defend the extractions.
