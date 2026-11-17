# The schema model

How a mining schema is built, what it compiles to, and what every slot of a
measurement means. Read this before designing a schema (`schema-derivation.md`
is the process; this is the model). The format is shared with a research
platform that imports these records as they are, so the details below are a
contract, not a style: `schema_tree.py compile` emits the same JSON Schema the
platform's serializer emits for the same tree, key for key.

## 1. Files

| File | Format | Holds |
|---|---|---|
| `schema/tree.json` | `mining-schema-tree/1` | The authored tree: `{format, schemaKey, version, label, description, tree: [SchemaNode…]}`. Modules are already stamped in. |
| `schema/schema.json` | JSON Schema 2020-12 | The compiled contract (`schema_tree.py compile`). Never edit by hand. |
| `modules/<id>.json` | `mining-module/1` | A reusable block: `{format, moduleId, version, label, description, body: [SchemaNode…]}`. |
| `schema/proposed/<topic>.json` | vocabulary arrays | Terms the vocabulary lacks (see `vocabulary.md`). |
| one JSON per paper | the record | An object valid against `schema.json` (`check_records.py`). |

## 2. The node tree

A schema is one recursive tree of three node kinds. Every node carries:

| Key | Meaning |
|---|---|
| `node` | `field`, `measurement` or `group` |
| `key` | Property name in the parent object. Authoritative; unique among siblings. |
| `id` | Stable node identity (a UUID), kept through renames and moves. Fresh on every stamp. |
| `moduleNodeId` | On stamped nodes: the id of the module-body node it was copied from. The same in every schema that stamps the module, so values from different schemas can be matched node to node. |
| `label`, `description` | Human text (for a field these live in its `field` definition instead). |
| `occurrence` | `one` (default) or `many`. `many` makes the node an array. |
| `required` | Listed in the parent's `required`. |

**field** — a scalar: identity and annotation, never a measured number with
comparability. `field` is the field definition: `key` (mirrors the node key),
`label`, `type` (`text`, `number`, `unit`, `select`, `boolean`, `date`, `table`,
`entityRef`, `quantity`), and optional `description`, `unit`, `quantityKind`,
`options` (a select's closed list), `registry` (`component_role`: values are
registry keys checked at write time, no `options`), `allowMultiple`, `default`,
`precision`, `mandation`, `placeholder`. A field node may carry
`autoFill: "sampleName"` (the platform writes the resolved sample name there).

**measurement** — `measurand: <key>` from the vocabulary. The measurement record
(section 4) is expanded at compile time; it is never written by hand. Optional
`series: {axisLabel, axisUnit?}` makes it a declared series (section 7).

**group** — `children: [SchemaNode…]`. With `occurrence: "many"` it is a
**collection** (`samples[]`, `stages[]`, `claims[]`) and should name a
`keyField`: the child key that identifies a row across records (`label` for
samples, `stage_label` for stages). `fromModule: "<moduleId>@v<N>"` marks a
stamped module.

### Compiled form

`compile` turns the tree into JSON Schema draft 2020-12. Every object is closed
(`additionalProperties: false`). Field types map to `string` (text, select,
date with `format: date`, table, entityRef), `number` (number, unit, quantity)
or `boolean`; a select's `options` become `enum` unless the field is
registry-bound. The extension markers are the compatibility surface:

| Marker | On | Says |
|---|---|---|
| `x-measurand` | a measurement object | the measurand key |
| `x-module` | a stamped group | `<moduleId>@v<N>` |
| `x-keyField` | a collection's array | the row identity key |
| `x-series` | a series' array | `{axisLabel, axisUnit?}` |
| `x-fieldDef` | a field | the full field definition, verbatim |
| `x-nodeId`, `x-moduleNodeId` | any node (the array wrapper for collections) | node identity, stamp provenance |
| `x-autoFill` | a field | `sampleName` |

Key order follows the platform's serializer; do not post-process the output.

## 3. The literature schema

One record is one paper. `schema_tree.py new` builds the start:

```text
label            ┐ basic envelope: label (required), data_origin,
data_origin      │ produced_by, verification. Root only; locked.
produced_by      │
verification     ┘
paper { … }        the Paper block (module `paper`, stamped)
<question fields>  paper-level fields the question needs (gate flags)
samples [ {        collection keyed by label
  label,
  <modules>        stamped per sample: stages, gas_physisorption, …
  <fields>         sample-level fields of the question
} ]
```

- **Envelope** vocabularies: `data_origin` measured | literature;
  `produced_by` agent_extracted | matrix_lifted | hand_authored | si_followup;
  `verification` unverified | human_corrected | gold. A miner writes
  `literature`, `agent_extracted`, `unverified`; only a person promotes
  verification. Never reuse these keys deeper in the tree with another meaning.
- **Paper block** (`paper@v2`): `literature_id`, `literature_doi` (written by the
  importing platform, not the miner), `summary`, `research_focus`, `keywords[]`,
  `claims[]` keyed by `id` (`statement` required; `kind` empirical |
  mechanistic | comparative; `strength`, `evidence_type[]`, `support`,
  `quantitative`, `origin`, `quote`, `location`, `dossier_item_id`, `about[]` =
  sample labels, `values[]` = value paths like `samples[].sorption.pore_diameter`),
  `known_gaps` {`needed`, `items[]` {`text` required, `field_path`},
  `reference_hint`}, `extraction_notes`. Leave claim `id`s empty: the importer
  derives them from the paper and the statement. A frozen system module: never
  edit it in a project.
- **Samples**: one item per distinct material the paper reports, keyed by the
  paper's own label. The same modules a lab schema uses, so mined values sit in
  the same slots as measured ones.

## 4. The measurement record

27 stored slots, 3 derived slots that are never stored, 2 series-item keys.
"Miner" = the extraction agent writes it from the paper; "platform" = computed or
written on import. A slot left out and a slot written `null` mean the same.

| Slot | Type | Meaning | Who fills |
|---|---|---|---|
| `measurand` | key, **required** | Which registered measurand (a `const` in the schema). | miner |
| `method` | key \| null | The most specific known method term (`bjh_desorption`, not `gas_physisorption`, when the paper says BJH desorption). | miner |
| `value` | number \| null | The reading. Never a threshold or limit, never a range midpoint. | miner |
| `value_min`, `value_max` | number \| null | Ends of a reported range or bound. Never a detection limit. | miner |
| `unit` | string \| null | Unit **as printed**; must be a unit of the measurand's quantity kind. Conversion happens on read. | miner |
| `value_shape` | point \| range \| bound \| qualitative | The form of the result. Narrowed per measurand (`adsorptive` is qualitative only). | miner |
| `category` | string \| null | A qualitative answer: the canonical value of the measurand's category list (`n2`, `water`), never an alias. | miner |
| `derivation` | stated \| approximate \| computed \| null | Printed as is, printed approximate (~, ca.), or computed. | miner |
| `value_nature` | measured \| target \| setpoint \| modelled \| null | Null = measured. An oven set to 550 °C is a `setpoint`; a DFT value is `modelled`. | miner |
| `statistic` | single \| mean \| median \| geometric_mean \| harmonic_mean \| mode \| null | Which summary the value is. A PSD peak is `mode`. | miner |
| `uncertainty` | number > 0 \| null | Symmetric ± half-width. | miner |
| `uncertainty_type` | token | instrument_spec, std, sem, ci, fit_error, parenthetical, not_stated, combined. `not_stated` when the paper prints ± without saying what. | miner |
| `uncertainty_mode` | absolute \| relative | Required whenever a ± is given. | miner |
| `uncertainty_unit` | string \| null | Null = same as `unit`. Relative: `%`, `fraction`, `ppm`. | miner |
| `uncertainty_minus`, `uncertainty_plus` | number > 0 \| null | Asymmetric half-widths (+12/−8), both or neither. | miner |
| `coverage_factor` | number > 0 \| null | k in U = k·u. Null = unknown, never 1. | miner |
| `coverage_probability` | 0 < p < 1 \| null | 0.95 for a 95 % interval. | miner |
| `n` | integer ≥ 1 \| null | Repeats behind a mean or spread, as reported, never defaulted. | miner |
| `replicate_level` | token | What `n` counts: technical_run, parallel_aliquots, independent_preparation, biological_unit, subject, particles_counted, not_stated. | miner |
| `status` | token, **required** | reported, not_reported, not_applicable, below_detection, below_quantification, above_range. | miner |
| `censoring_limit` | number \| null | The limit a censored value sits beyond, in the value's unit. | miner |
| `raw` | string \| null | The string exactly as printed ("2.8 ± 0.3", "< 5"). | miner |
| `quote` | string \| null | The sentence or table cell the value came from, verbatim. | miner |
| `location` | non-blank string, **required** | Human-readable place: "Table 2", "p. 5, Fig. 3b", "SI Table S1". | miner |
| `source` | object (`at` required) | Typed pointer. For papers: `{at: "literature", page, table, figure, text}` (at least one locator); a value read off a plot adds `read_from_figure: true` with `figure` and `page`. Other arms (`matrix_cell`, `node_file`) are written by the platform. | miner (literature arm) |
| `normalized_value`, `normalization_basis`, `comparability` | derived | Computed on read. **Never store them**: the schema refuses them. | platform |
| `axis_value` | number \| string, required on series items | The point's position on the series axis. | miner |
| `axis_unit` | string \| null | The axis unit (h, cycle), never the value's unit. | miner |

A gap is data: a measurement the paper does not report but the schema asks for
is written `{measurand, status: "not_reported", location}` or simply left out;
an absent status carries no value, no uncertainty and no limit.

## 5. The measurement rules

The schema checks shape; `check_records.py` runs the platform's write-time rules,
which JSON Schema cannot express. Same codes, same order, same JSON Pointers.

| Code | Fires when |
|---|---|
| `measurand_missing`, `location_missing`, `status_missing` | a required slot is empty |
| `absent_with_value` | not_reported / not_applicable carries a value, ±, `n`, or limit |
| `censored_without_limit` | a censored status has no `censoring_limit` |
| `limit_without_censoring` | a `censoring_limit` without a censored status |
| `censored_reading_outside_limit` | below_* reading above its limit, or above_range reading below it |
| `value_shape_missing` | a reported measurement without `value_shape` |
| `point_without_value` | point without `value` |
| `range_end_missing` | range without both ends |
| `bound_not_one_sided` | bound with zero or two ends |
| `range_or_bound_with_value` | range or bound that also carries `value` |
| `qualitative_without_category`, `qualitative_with_number` | qualitative without category, or with a number |
| `category_requires_qualitative` | a category on a non-qualitative shape |
| `min_greater_than_max` | `value_min` > `value_max` |
| `uncertainty_mode_missing`, `uncertainty_type_missing` | a ± without its mode or type |
| `uncertainty_orphan_field` | mode/type/unit/coverage without any ± |
| `asymmetric_pair_incomplete`, `asymmetric_with_symmetric` | half a ± pair, or both forms |
| `relative_unit_invalid` | relative ± not in %, fraction, ppm; or absolute ± in fraction |
| `replicate_pair` | `n` without `replicate_level` or the reverse |
| `statistic_missing` | `n`, or a std/sem ±, without `statistic` |
| `single_with_replicates` | statistic single with n > 1 |
| `derived_field_stored` | a derived slot is present |
| `source_invalid` | a malformed source pointer |
| `measurand_unknown`, `method_unknown` | the key is not in the vocabulary |
| `unit_not_in_quantity_kind` | `unit` (or an absolute ± unit) is not a unit of the measurand's quantity kind; a categorical measurand takes no unit |
| `category_not_in_vocabulary` | the category is not a canonical value of the measurand's list |
| `value_shape_not_allowed` | the shape is not allowed for the measurand |
| `registry_value_unknown` | a registry-bound field (an input's `role`) holds a label or alias, not a key |

Shape errors are reported as `schema/<keyword>`. Warnings (do not block):
`measurand_proposed` / `method_proposed`, `required_condition_missing`,
`claim_about_unknown_sample`, `claim_value_path_unknown`. With
`--strict-proposed`, proposed terms count as unknown, as they will on the
platform until registered.

## 6. Conditions, facets and pooling

**Conditions** are measurements (or fields) in a group keyed exactly
`conditions`, placed beside the measurements they qualify (`sorption.conditions.
adsorptive`, `colloid.conditions.medium`, `stages[].conditions.temperature`).
The key is the convention; there is no marker. A conditions group is
`occurrence: one`: it holds one run's conditions. A condition that varies (pH 5
and pH 7.4) is two runs, so two samples or two blocks, never an array.

**Required conditions.** A measurand may require facets (`zeta_potential` needs
`medium`); a method family may too (every `gas_physisorption` method needs
`adsorptive`). A value lacking one is not interpretable and is quarantined from
pooling. Lint warns when the schema cannot express a measurand's required
condition; `check_records` warns when a record leaves it empty.

**Pooling.** Two values are averaged together only when all of these agree:

1. the measurand (through its shared term);
2. the exact method term, when the measurand is `methodSensitive` (BJH, NLDFT
   and bare gas physisorption are three pools; a missing method is its own);
3. the `statistic` (a mean never pools with a mode) and the `value_nature`
   (a setpoint never pools with a measured value);
4. every filled condition (`medium=water` vs `medium=pbs`).

Not in the key: the unit (converted through the quantity kind), the ±, `n`,
the replicate level, the derivation. A range is never pooled as its midpoint.

## 7. One value, many values

| Situation | Model |
|---|---|
| one value per sample | a measurement node |
| a value along an axis (capacity per cycle, size over time) | a measurement with `series: {axisLabel, axisUnit}`; items carry `axis_value` |
| several things of one kind (peaks, inputs, stages) | a collection group with a `keyField`, the measurement inside it |
| the same quantity by two evaluations (BJH and NLDFT pore size) | the method distinguishes them; give each its own node or block, never one value |
| the peak and the span of a distribution | two nodes on the same measurand: a point (`statistic: mode`) and a `range` |

A measurement with `occurrence: many` and no series is refused: say what the
repetition is about (an axis, or a keyed collection).

## 8. Modules and stamping

A module is a versioned block of nodes. Stamping **copies** it into the tree:
the stamped group gets `fromModule: <id>@v<N>`, the module's label, and every
node gets a fresh `id` plus `moduleNodeId` = the module-body node id. A
single-group body is stamped as that group (its own `occurrence` and `keyField`
survive: `stages[]`); a multi-node body is wrapped in a new group. Nothing
propagates afterwards: the schema is self-contained. Stamp into a list item with
`--into samples`; rename with `--key` (`gas_physisorption` as `sorption`).

Bundled: `paper@v2` (system, never edit), `stages@v4` (synthesis stages: inputs
with role, amounts and subcomponents; conditions duration, atmosphere,
temperature), `gas_physisorption@v1`, `colloid_size_charge@v1`. Promote a block
to a module once two questions need it; a module once used is frozen, so a
change is a new version.

## 9. Measurand, field, method or condition?

- **Measurand**: a quantity with a unit (or a closed category list) that you
  would ever compare or average across papers. Reuse an existing one; a new one
  needs a quantity kind, a canonical unit and a role (characteristic, amount,
  condition). Propose it (`vocabulary.md`); never invent a key in a record.
- **Method**: *how* a value was obtained. Not a new measurand: "BET surface
  area" is `specific_surface_area` with `method: bet`.
- **Condition**: a measurand with role `condition` (temperature, pH, medium,
  adsorptive) that a value cannot be read without, in a `conditions` group.
- **Statistic / value nature**: "mean particle size", "target loading" are the
  same measurand with `statistic: mean` or `value_nature: target`, not new terms.
- **Field**: identity and annotation (labels, free text, a route chosen from a
  closed list of step keys, a boolean gate flag), or a reported number that is
  never compared (the BET C constant when nobody pools it).
- **Step / component role**: values of fields (a template-removal step, an
  input's role), from the steps and component-role registries.

## 10. Refused constructs

The platform's importer refuses these; `lint` reports them with its codes. The
compiler never emits them, so they only appear in hand-made schemas.

| Code | Construct |
|---|---|
| `ONEOF_AMBIGUOUS` | `oneOf` / `anyOf` |
| `CONDITIONAL` | `if` / `then` / `else` / `not` / `dependentSchemas` |
| `PATTERN_PROPS` | `patternProperties` |
| `TUPLE_ARRAY` | `prefixItems` or array-valued `items` |
| `FREEFORM_OBJECT` | an object without declared properties |
| `EXTERNAL_REF`, `DYNAMIC_REF` | non-local `$ref`, `$dynamicRef` / `$recursiveRef` |
| `DEPTH_CAP` | nesting deeper than 16 |
| `RESERVED_ENVELOPE_KEY` | an envelope key below the root with another vocabulary (error) or the same (warning) |

## 11. Lint codes

Errors: `node_invalid`, `key_duplicate`, `measurand_unknown`,
`measurement_has_children`, `measurement_many`, `series_axis_missing`,
`key_field_unknown`, `conditions_many`, `registry_binding`, `module_tag_invalid`,
`field_type_unknown`, `quantity_kind_unknown`, `unit_not_in_quantity_kind`,
`envelope_missing` (no required `label`), `proposal_invalid`, plus section 10.
Warnings: `measurand_proposed`, `condition_outside_conditions`,
`not_a_condition`, `required_condition_unexpressed`,
`collection_without_key_field`, `key_field_ignored`, `select_without_options`,
`field_key_mismatch`, `term_unknown` / `term_proposed` (options of fields named
`method`, `step`, `*_method`, `*_step`), `group_empty`, `paper_block_not_stamped`,
`envelope_missing` (an optional envelope field).

The worked example (`references/examples/msn-template-removal.*`) is built by
`scripts/selftest.py`; its record is illustrative, with invented values.
