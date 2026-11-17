# The vocabulary

Every number a miner extracts is named by a vocabulary key: the measurand it
measures, the method that produced it, the unit's quantity kind. Steps and
component roles name what a synthesis did and what each input was for. Shared
keys are what let values from different papers, and different projects, pool.

The skill ships a snapshot in `vocabulary/`. It is data exported from a
registry, not hand-written: never edit it; propose missing terms instead.

## Files

Format `measurement-vocabulary/1`: five JSON arrays and a manifest.

### `measurands.json`

| Field | Meaning |
|---|---|
| `key` | The id records write (`pore_diameter`). Snake case, stable. |
| `label`, `definition`, `aliases` | Human name, one-sentence definition, other names (for search; never written in records). |
| `role` | `characteristic` (a property of an entity), `amount` (how much of a component), `condition` (a set or ambient parameter). |
| `quantityKind` | Id in `quantity_kinds.json`; it owns the admissible units. |
| `canonicalUnit` | The unit values normalise into (a unit of the quantity kind). |
| `displayUnit` | Optional unit for display (`°C` for a kind stored in K). |
| `methodSensitive` | Values split by exact method when pooled. |
| `allowedValueShapes` | Optional subset of point, range, bound, qualitative; narrows `value_shape` in the compiled schema. |
| `categories` | For categorical measurands: `[{value, aliases}]`. Records write `value`, never an alias. |
| `requiredFacets` | Conditions a value cannot be read without (`medium` for a zeta potential). |
| `parent` | A broader measurand (`hydrodynamic_diameter_z_average` → `hydrodynamic_diameter`). |

### `methods.json` and `steps.json`

Hierarchies: `key`, `label`, `parent`, `definition`, `aliases`. Write the most
specific term the paper supports (`bjh_desorption` < `bjh` < `gas_physisorption`
< `sorption`). Methods may carry `methodRequiredFacets`, inherited by every
child (all gas physisorption evaluations need `adsorptive`). Steps name process
steps (`calcination`, `solvent_extraction`) for fields such as a route choice.

### `component_roles.json`

`key`, `label`, `definition`, `aliases`, `fits` (synthesis, material, mixture,
polymer: where the role applies), `engineClass` (reactant, reagent, solvent,
catalyst, product: how a stoichiometry engine treats it). Values of
registry-bound fields (`stages[].inputs[].role`) must be keys.

### `quantity_kinds.json`

| Field | Meaning |
|---|---|
| `id` | `length`, `specific_surface_area`, `temperature`, … |
| `pivotUnit` | The unit every factor converts into. |
| `units` | `{token: factor}` or `{token: {factor, offset}}`: `pivot = value × factor + offset`. |
| `dimensionVector` | Exponents of length, mass, time, current, temperature, amount, luminous intensity. |
| `categorical` | The datum is a word: no unit fits. |
| `polymorphic` | No unit table on purpose: any reported unit fits, values pool only within one unit. |
| `tagBased`, `tagClasses` | All factors are 1 and tokens are labels, not scales (`pH` vs `fold`); `tagClasses` declares which tokens are the same tag. |
| `tableGroup`, `defaultAggregation`, `hint`, `domain` | Bookkeeping: lockstep groups, aggregation default, a hint, a domain. |

**Unit tokens** are matched after one fold, never through synonyms: `^` is
dropped (`m^2/g` = `m2/g`), superscripts become digits (`m²/g`), `µ`/`μ` become
`u`, `°` becomes `deg`, `Å` becomes `Ang`, `Ω` becomes `ohm`, `·` becomes `.`,
`−` becomes `-`. Case is kept (`mV` ≠ `mv`). So a record may write the unit as
printed (`m²/g`, `°C`) and still pass; a unit the kind does not list fails
`unit_not_in_quantity_kind`. `vocab.py units <kind>` lists a kind's units;
`vocab.py convert 25 °C K temperature` converts.

### `manifest.json`

```json
{"format": "measurement-vocabulary/1",
 "source": {"commit": "<revision>", "commit_date": "YYYY-MM-DD"},
 "exported_at": "<ISO time>",
 "files": {"measurands.json": {"count": 45, "sha256": "<hex>"}, "...": {}}}
```

`vocab.py check` recomputes each file's count and SHA-256 and exits 1 on any
difference: a hand edit is drift.

## Where the vocabulary comes from

Search order: `--vocab-dir DIR`, then the environment variable
`PAPER_MINER_VOCAB`, then the bundled `vocabulary/`. Point the variable at a
fresher export to work against it without touching the skill.

To refresh the bundled snapshot from a newer export (a folder with the five
arrays and a manifest whose format ends in `-vocabulary/1`):

    python scripts/import_vocabulary.py <export-dir> [vocabulary-dir]
    python scripts/vocab.py check

The importer copies the files byte for byte and rewrites the manifest with fresh
counts and hashes.

## Proposals

When a quantity has no measurand (or a method, step or role is missing), write
a proposal in the mining project, one file per topic, e.g.
`schema/proposed/physisorption.json`:

```json
{
  "measurands": [
    {"key": "bet_c_constant", "label": "BET C constant",
     "definition": "Constant C of the BET equation fitted to an isotherm.",
     "aliases": ["C constant"], "role": "characteristic",
     "quantityKind": "dimensionless", "canonicalUnit": "1", "methodSensitive": true}
  ],
  "methods": [],
  "quantity_kinds": []
}
```

Same fields as the snapshot arrays, grouped by registry (`measurands`,
`methods`, `steps`, `component_roles`, `quantity_kinds`). Pass the folder with
`--proposed schema/proposed` to `vocab.py`, `schema_tree.py` and
`check_records.py`. Merge rules:

- a proposed term is marked `"proposed": true` in lookups;
- a proposal that repeats a key the snapshot already has is an error (delete
  the proposal; the term exists), and so is the same key proposed twice;
- a proposed measurand needs a known quantity kind, a canonical unit of that
  kind and a valid role (`vocab.py check` and `lint` report it).

Proposed terms work locally but lint and `check_records` warn on every use: a
platform refuses them (`measurand_unknown`, `method_unknown`) until they are
registered. `check_records.py --strict-proposed` shows that verdict. Before a
term is proposed, search hard for an existing one (`vocab.py find measurands
"<name>"`) and check whether the difference is really a method, a statistic, a
value nature or a condition (`schema-model.md` §9).
