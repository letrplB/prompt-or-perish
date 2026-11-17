"""The measurement leaf: slot table, closed vocabularies, leaf JSON Schema, write-time rules.

A faithful port of the platform's measurement contract. Every list here is
written into frozen schemas as an `enum`, so it is append-only: change it only
when the platform does, and in the same order.
"""
from __future__ import annotations

import math
import re

# ── closed vocabularies ──
VOCABULARIES = {
    "status": ["reported", "not_reported", "not_applicable", "below_detection",
               "below_quantification", "above_range"],
    "valueShape": ["point", "range", "bound", "qualitative"],
    "derivation": ["stated", "approximate", "computed"],
    "valueNature": ["measured", "target", "setpoint", "modelled"],
    "statistic": ["single", "mean", "median", "geometric_mean", "harmonic_mean", "mode"],
    "uncertaintyType": ["instrument_spec", "std", "sem", "ci", "fit_error", "parenthetical",
                        "not_stated", "combined"],
    "uncertaintyMode": ["absolute", "relative"],
    "replicateLevel": ["technical_run", "parallel_aliquots", "independent_preparation",
                       "biological_unit", "subject", "particles_counted", "not_stated"],
    "comparability": ["comparable", "needs_conversion", "as_reported", "incommensurable", "unknown"],
}
MEASURAND_ROLES = ["characteristic", "amount", "condition"]
ABSENT_STATUSES = {"not_reported", "not_applicable"}
CENSORED_STATUSES = {"below_detection", "below_quantification", "above_range"}
BELOW_LIMIT_STATUSES = {"below_detection", "below_quantification"}
RELATIVE_UNCERTAINTY_UNITS = ["%", "fraction", "ppm"]
REPLICATE_SPREAD_TYPES = {"std", "sem"}
KNOWN_SOURCE_TYPES = ["matrix_cell", "literature", "node_file"]
MATRIX_CELL_SOURCE_KEYS = ["matrix_id", "row_id", "column"]
LITERATURE_LOCATOR_KEYS = ["page", "figure", "table", "text"]
READ_FROM_FIGURE_KEY = "read_from_figure"
NON_BLANK_PATTERN = "\\S"
SHA256_PATTERN = "^[0-9a-f]{64}$"

# ── the slot table: (stored key, group, type, vocabulary, flags, meaning) ──
# flags: n nullable, r required, v carries value, d derived (never stored), s series item only
SLOTS = [
    ("measurand", "what", "registry_key", None, "r", "Which registered measurand this is a measurement of."),
    ("method", "what", "registry_key", None, "n", "How the value was obtained: the most specific known term of the hierarchical method registry."),
    ("value", "value", "number", None, "nv", "The reading. Never a threshold or a limit."),
    ("value_min", "value", "number", None, "nv", "Lower end of a range or bound the source reported. Never a detection limit."),
    ("value_max", "value", "number", None, "nv", "Upper end of a range or bound the source reported. Never a detection limit."),
    ("unit", "value", "string", None, "n", "Unit as reported; converted on read through the quantity-kind catalogue."),
    ("value_shape", "value", "token", "valueShape", "", "The form of the result: point, range, bound or qualitative."),
    ("category", "value", "string", None, "nv", "The answer of a qualitative measurement, from the measurand's category list."),
    ("derivation", "value", "token", "derivation", "n", "Printed as is, printed as approximate (~, ca.), or computed by the platform."),
    ("value_nature", "value", "token", "valueNature", "n", "Measured (null), or a target, setpoint or modelled value that is not a reading."),
    ("statistic", "value", "token", "statistic", "n", "Which summary the value is."),
    ("uncertainty", "uncertainty", "positive_number", None, "n", "The symmetric ± half-width."),
    ("uncertainty_type", "uncertainty", "token", "uncertaintyType", "", "What the ± means."),
    ("uncertainty_mode", "uncertainty", "token", "uncertaintyMode", "", "Whether the ± is in the value's terms (absolute) or a ratio of it (relative)."),
    ("uncertainty_unit", "uncertainty", "string", None, "n", "Unit of the ±; null means the same as `unit`."),
    ("uncertainty_minus", "uncertainty", "positive_number", None, "n", "Lower half-width of an asymmetric interval (the 8 in +12/−8)."),
    ("uncertainty_plus", "uncertainty", "positive_number", None, "n", "Upper half-width of an asymmetric interval (the 12 in +12/−8)."),
    ("coverage_factor", "uncertainty", "positive_number", None, "n", "The k in U = k·u. Null means unknown, never 1."),
    ("coverage_probability", "uncertainty", "probability", None, "n", "The coverage of an interval, e.g. 0.95 for a 95 % CI."),
    ("n", "uncertainty", "positive_integer", None, "n", "Number of repeats behind a mean or spread. Written as reported, never defaulted."),
    ("replicate_level", "uncertainty", "token", "replicateLevel", "", "What `n` counts."),
    ("status", "limits", "token", "status", "r", "Whether a value exists, and why not."),
    ("censoring_limit", "limits", "number", None, "n", "The limit a censored value sits below or above, in the value's unit."),
    ("raw", "trace", "string", None, "n", "The string exactly as printed or exported."),
    ("quote", "trace", "string", None, "n", "The sentence or table cell the value came from."),
    ("location", "trace", "non_empty_string", None, "r", "Human-readable place in the source."),
    ("source", "trace", "source", None, "", "Typed pointer to the source; the set of source types is open."),
    ("normalized_value", "derived", "number", None, "nd", "The value in the measurand's canonical unit."),
    ("normalization_basis", "derived", "string", None, "nd", "How the value was converted."),
    ("comparability", "derived", "token", "comparability", "d", "Whether the platform considers the value comparable, and why not."),
    ("axis_value", "series", "number_or_string", None, "rs", "The point's position on the series axis."),
    ("axis_unit", "series", "string", None, "ns", "The axis's unit (h, cycle) — never the measurement's own unit."),
]
STORED_KEYS = [s[0] for s in SLOTS if not set(s[4]) & {"d", "s"}]
DERIVED_KEYS = [s[0] for s in SLOTS if "d" in s[4]]
SERIES_ITEM_KEYS = [s[0] for s in SLOTS if "s" in s[4]]
VALUE_KEYS = [s[0] for s in SLOTS if "v" in s[4] and s[0] in STORED_KEYS]
UNCERTAINTY_KEYS = [s[0] for s in SLOTS if s[1] == "uncertainty"]
UNCERTAINTY_MAGNITUDE_KEYS = ["uncertainty", "uncertainty_minus", "uncertainty_plus"]

RULE_CODES = [
    "measurand_missing", "location_missing", "status_missing",
    "absent_with_value",
    "censored_without_limit", "limit_without_censoring", "censored_reading_outside_limit",
    "value_shape_missing", "point_without_value", "range_end_missing", "bound_not_one_sided",
    "range_or_bound_with_value", "qualitative_without_category", "qualitative_with_number",
    "category_requires_qualitative", "min_greater_than_max",
    "uncertainty_mode_missing", "uncertainty_type_missing", "uncertainty_orphan_field",
    "asymmetric_pair_incomplete", "asymmetric_with_symmetric", "relative_unit_invalid",
    "replicate_pair", "statistic_missing", "single_with_replicates",
    "derived_field_stored", "source_invalid",
    "measurand_unknown", "unit_not_in_quantity_kind", "method_unknown",
    "category_not_in_vocabulary", "value_shape_not_allowed",
]


# ── leaf JSON Schema ──
def _non_empty_string() -> dict:
    return {"type": "string", "minLength": 1, "pattern": NON_BLANK_PATTERN}


def _base_schema(slot_type: str, vocabulary: str | None) -> dict:
    if slot_type == "registry_key":
        return {"type": "string", "minLength": 1}
    if slot_type == "number":
        return {"type": "number"}
    if slot_type == "positive_number":
        return {"type": "number", "exclusiveMinimum": 0}
    if slot_type == "probability":
        return {"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1}
    if slot_type == "positive_integer":
        return {"type": "integer", "minimum": 1}
    if slot_type == "string":
        return {"type": "string"}
    if slot_type == "non_empty_string":
        return _non_empty_string()
    if slot_type == "token":
        return {"type": "string", "enum": list(VOCABULARIES[vocabulary]) if vocabulary else []}
    if slot_type == "source":
        # Open by design: `at` is required, the node_file arm's keys are declared optional.
        return {
            "type": "object",
            "properties": {
                "at": _non_empty_string(),
                "node_file_id": _non_empty_string(),
                "sha256": {"type": "string", "pattern": SHA256_PATTERN},
                "locator": {
                    "type": "object",
                    "properties": {"row": {"type": "integer", "minimum": 1},
                                   "column": {"type": "integer", "minimum": 1}},
                    "required": ["row", "column"],
                    "additionalProperties": True,
                },
            },
            "required": ["at"],
            "additionalProperties": True,
        }
    if slot_type == "number_or_string":
        return {"type": ["number", "string"]}
    return {}


def _slot_schema(slot_type: str, vocabulary: str | None, flags: str) -> dict:
    base = _base_schema(slot_type, vocabulary)
    if "n" not in flags:
        return base
    types = base["type"] if isinstance(base.get("type"), list) else [base.get("type")]
    out = {**base, "type": [*types, "null"]}
    if isinstance(base.get("enum"), list):
        out["enum"] = [*base["enum"], None]
    return out


def leaf_schema(measurand: str, series_item: bool = False) -> dict:
    """The stored-leaf JSON Schema of one measurement of `measurand` (or of one series item)."""
    if not measurand.strip():
        raise ValueError("the measurand key is empty")
    properties, required = {}, []
    for stored, _group, slot_type, vocabulary, flags, _meaning in SLOTS:
        if "d" in flags or ("s" in flags and not series_item):
            continue
        properties[stored] = {"const": measurand} if stored == "measurand" else _slot_schema(slot_type, vocabulary, flags)
        if "r" in flags:
            required.append(stored)
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


# ── write-time rules (checkMeasurement) ──
def _filled(value) -> bool:
    if value is None:
        return False
    return not isinstance(value, str) or value.strip() != ""


def _has(m: dict, key: str) -> bool:
    return _filled(m.get(key))


def _number(m: dict, key: str):
    value = m.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return value


def _fmt(n) -> str:
    return str(int(n)) if isinstance(n, float) and n.is_integer() else str(n)


class _Out:
    def __init__(self):
        self.list: list[dict] = []

    def add(self, code: str, key: str, message: str) -> None:
        self.list.append({"code": code, "path": f"/{key}", "message": message})


def _check_required(m, out):
    if not _has(m, "measurand"):
        out.add("measurand_missing", "measurand", "measurand is required.")
    if not _has(m, "location"):
        out.add("location_missing", "location", "location is required: a human-readable place in the source.")
    if not _has(m, "status"):
        out.add("status_missing", "status", "status is required.")


def _check_absent(m, out):
    for key in [*VALUE_KEYS, *UNCERTAINTY_KEYS, "censoring_limit"]:
        if _has(m, key):
            out.add("absent_with_value", key,
                    f'status "{m.get("status")}" means no value exists, so {key} must be empty.')


def _check_censoring(m, out):
    status = m.get("status")
    censored = status in CENSORED_STATUSES
    if censored and not _has(m, "censoring_limit"):
        out.add("censored_without_limit", "censoring_limit",
                f'status "{status}" needs censoring_limit: the limit the value sits beyond.')
    if not censored and _has(m, "censoring_limit"):
        out.add("limit_without_censoring", "censoring_limit",
                "censoring_limit needs a censored status (below_detection, below_quantification or above_range).")
    reading, limit = _number(m, "value"), _number(m, "censoring_limit")
    if not censored or reading is None or limit is None:
        return
    if status in BELOW_LIMIT_STATUSES and reading > limit:
        out.add("censored_reading_outside_limit", "value",
                f'status "{status}" needs a reading at or below censoring_limit ({_fmt(reading)} > {_fmt(limit)}).')
    if status == "above_range" and reading < limit:
        out.add("censored_reading_outside_limit", "value",
                f'status "above_range" needs a reading at or above censoring_limit ({_fmt(reading)} < {_fmt(limit)}).')


def _no_point_value(m, out, shape):
    if _has(m, "value"):
        out.add("range_or_bound_with_value", "value",
                f"a {shape} carries its ends in value_min/value_max; value must be empty (no midpoint, no bound as a number).")


def _check_shape(m, out):
    shape = m.get("value_shape")
    if m.get("status") == "reported" and not _has(m, "value_shape"):
        out.add("value_shape_missing", "value_shape",
                "a reported measurement needs value_shape (point, range, bound or qualitative).")
    if _has(m, "category") and shape != "qualitative":
        out.add("category_requires_qualitative", "category",
                'category is the answer of a qualitative measurement; value_shape must be "qualitative".')
    lo, hi = _number(m, "value_min"), _number(m, "value_max")
    if lo is not None and hi is not None and lo > hi:
        out.add("min_greater_than_max", "value_min", f"value_min ({_fmt(lo)}) is greater than value_max ({_fmt(hi)}).")
    if shape == "point":
        if not _has(m, "value"):
            out.add("point_without_value", "value",
                    "a point needs value; a censored measurement without a reading omits value_shape.")
    elif shape == "range":
        for key in ("value_min", "value_max"):
            if not _has(m, key):
                out.add("range_end_missing", key, f"a range needs both value_min and value_max; {key} is empty.")
        _no_point_value(m, out, "range")
    elif shape == "bound":
        if _has(m, "value_min") == _has(m, "value_max"):
            out.add("bound_not_one_sided", "value_shape",
                    "a bound needs exactly one of value_min or value_max; two ends are a range.")
        _no_point_value(m, out, "bound")
    elif shape == "qualitative":
        if not _has(m, "category"):
            out.add("qualitative_without_category", "category", "a qualitative measurement needs category.")
        for key in ("value", "value_min", "value_max"):
            if _has(m, key):
                out.add("qualitative_with_number", key,
                        f"a qualitative measurement carries no number; {key} must be empty.")


def _has_uncertainty(m) -> bool:
    return any(_has(m, k) for k in UNCERTAINTY_MAGNITUDE_KEYS)


def _check_uncertainty(m, out):
    if not _has_uncertainty(m):
        for key in ("uncertainty_mode", "uncertainty_type", "uncertainty_unit", "coverage_factor", "coverage_probability"):
            if _has(m, key):
                out.add("uncertainty_orphan_field", key, f"{key} describes an uncertainty, but none is given.")
        return
    if not _has(m, "uncertainty_mode"):
        out.add("uncertainty_mode_missing", "uncertainty_mode",
                "an uncertainty needs uncertainty_mode (absolute or relative).")
    if not _has(m, "uncertainty_type"):
        out.add("uncertainty_type_missing", "uncertainty_type",
                'an uncertainty needs uncertainty_type; use "not_stated" when the source does not say.')
    minus, plus = _has(m, "uncertainty_minus"), _has(m, "uncertainty_plus")
    if minus != plus:
        missing = "uncertainty_plus" if minus else "uncertainty_minus"
        out.add("asymmetric_pair_incomplete", missing,
                f"an asymmetric uncertainty needs both uncertainty_minus and uncertainty_plus; {missing} is empty.")
    if _has(m, "uncertainty") and (minus or plus):
        out.add("asymmetric_with_symmetric", "uncertainty",
                "give either a symmetric uncertainty or the uncertainty_minus/uncertainty_plus pair, not both.")
    mode, unit = m.get("uncertainty_mode"), m.get("uncertainty_unit")
    if mode == "relative" and unit not in RELATIVE_UNCERTAINTY_UNITS:
        out.add("relative_unit_invalid", "uncertainty_unit",
                f"a relative uncertainty needs uncertainty_unit from {', '.join(RELATIVE_UNCERTAINTY_UNITS)}.")
    if mode == "absolute" and unit == "fraction":
        out.add("relative_unit_invalid", "uncertainty_unit",
                '"fraction" is a relative unit; an absolute uncertainty cannot use it.')


def _check_replicates(m, out):
    n, level = _has(m, "n"), _has(m, "replicate_level")
    if n != level:
        missing = "replicate_level" if n else "n"
        out.add("replicate_pair", missing, f"n and replicate_level go together; {missing} is empty.")
    spread = _has_uncertainty(m) and m.get("uncertainty_type") in REPLICATE_SPREAD_TYPES
    if (n or spread) and not _has(m, "statistic"):
        out.add("statistic_missing", "statistic",
                "a value with n or a std/sem uncertainty needs statistic (which summary it is).")
    count = _number(m, "n")
    if m.get("statistic") == "single" and count is not None and count > 1:
        out.add("single_with_replicates", "statistic", f'statistic "single" contradicts n = {_fmt(count)}.')


def _check_derived(m, out):
    for key in DERIVED_KEYS:
        if key in m:
            out.add("derived_field_stored", key, f"{key} is computed on read and is never stored.")


def _is_locator(key, value) -> bool:
    if key == "page" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value).is_integer() and value >= 1
    return isinstance(value, str) and value.strip() != ""


def _check_source(m, out):
    source = m.get("source")
    if source is None:
        return
    if not isinstance(source, dict):
        out.add("source_invalid", "source", "source must be an object.")
        return
    at = source.get("at")
    if not _filled(at) or not isinstance(at, str):
        out.add("source_invalid", "source/at", "source.at must name the source type.")
        return
    if at == "matrix_cell":
        for key in MATRIX_CELL_SOURCE_KEYS:
            if not _is_locator(key, source.get(key)):
                out.add("source_invalid", f"source/{key}", f"a matrix_cell source needs {key} (a non-empty string).")
    if at == "literature":
        locators = 0
        for key in LITERATURE_LOCATOR_KEYS:
            value = source.get(key)
            if value is None:
                continue
            if _is_locator(key, value):
                locators += 1
            else:
                out.add("source_invalid", f"source/{key}",
                        'source.page must be a page number (≥ 1) or a non-empty label such as "S12".'
                        if key == "page" else f"source.{key} must be a non-empty string.")
        if locators == 0:
            out.add("source_invalid", "source",
                    f"a literature source needs at least one of {', '.join(LITERATURE_LOCATOR_KEYS)}.")
        mark = source.get(READ_FROM_FIGURE_KEY)
        if mark is not None and mark is not False:
            if mark is not True:
                out.add("source_invalid", f"source/{READ_FROM_FIGURE_KEY}",
                        f"source.{READ_FROM_FIGURE_KEY} is true or absent.")
            else:
                for key in ("figure", "page"):
                    if not _is_locator(key, source.get(key)):
                        out.add("source_invalid", f"source/{key}",
                                f"a value read from a figure names the figure and its page: source.{READ_FROM_FIGURE_KEY} needs source.figure and source.page.")
    if at == "node_file":
        if not _is_locator("node_file_id", source.get("node_file_id")):
            out.add("source_invalid", "source/node_file_id", "a node_file source needs node_file_id (a non-empty string).")
        sha = source.get("sha256")
        if not (isinstance(sha, str) and re.fullmatch(SHA256_PATTERN[1:-1], sha)):
            out.add("source_invalid", "source/sha256", "a node_file source needs sha256 (64 lower-case hex digits).")
        locator = source.get("locator")
        if not isinstance(locator, dict):
            out.add("source_invalid", "source/locator", "a node_file source needs a locator with row and column.")
        else:
            for key in ("row", "column"):
                value = locator.get(key)
                if not (isinstance(value, (int, float)) and not isinstance(value, bool)
                        and float(value).is_integer() and value >= 1):
                    out.add("source_invalid", f"source/locator/{key}", f"source.locator.{key} must be a whole number from 1.")


def _check_context(m, ctx, out):
    measurand = m.get("measurand")
    known_measurand = ctx.get("is_known_measurand")
    if known_measurand and isinstance(measurand, str) and _filled(measurand) and not known_measurand(measurand):
        out.add("measurand_unknown", "measurand", f'measurand "{measurand}" is not in the measurand registry.')
    method = m.get("method")
    known_method = ctx.get("is_known_method")
    if known_method and isinstance(method, str) and _filled(method) and not known_method(method):
        out.add("method_unknown", "method", f'method "{method}" is not in the method registry.')
    facts = ctx.get("measurand")
    if not facts:
        return
    fits = ctx.get("unit_fits")
    if fits:
        unit = m.get("unit")
        if isinstance(unit, str) and _filled(unit) and not fits(unit, facts["quantityKind"]):
            out.add("unit_not_in_quantity_kind", "unit", f'unit "{unit}" is not a unit of {facts["quantityKind"]}.')
        u_unit = m.get("uncertainty_unit")
        if m.get("uncertainty_mode") != "relative" and isinstance(u_unit, str) and _filled(u_unit) \
                and not fits(u_unit, facts["quantityKind"]):
            out.add("unit_not_in_quantity_kind", "uncertainty_unit",
                    f'uncertainty_unit "{u_unit}" is not a unit of {facts["quantityKind"]}.')
    categories, category = facts.get("categories"), m.get("category")
    if isinstance(categories, list) and isinstance(category, str) and _filled(category) \
            and m.get("status") not in ABSENT_STATUSES and category not in categories:
        out.add("category_not_in_vocabulary", "category", f"category \"{category}\" is not in the measurand's category list.")
    shapes = facts.get("allowedValueShapes") or []
    shape = m.get("value_shape")
    if shapes and _has(m, "value_shape") and shape not in shapes:
        out.add("value_shape_not_allowed", "value_shape",
                f'value_shape "{shape}" is not allowed for this measurand (allowed: {", ".join(shapes)}).')


def check_measurement(m: dict, ctx: dict | None = None) -> list[dict]:
    """The platform's checkMeasurement: violations {code, path, message} in rule order."""
    out = _Out()
    _check_required(m, out)
    if m.get("status") in ABSENT_STATUSES:
        _check_absent(m, out)
    else:
        _check_censoring(m, out)
        _check_shape(m, out)
        _check_uncertainty(m, out)
        _check_replicates(m, out)
    _check_derived(m, out)
    _check_source(m, out)
    if ctx:
        _check_context(m, ctx, out)
    return out.list


def context_for(m: dict, vocab, proposed_known: bool = True) -> dict:
    """The registry facts the platform's write gate passes, resolved from a vocabulary."""
    def known(registry):
        def test(key):
            term = vocab.get(registry, key)
            return term is not None and (proposed_known or not term.get("proposed"))
        return test

    ctx = {"is_known_measurand": known("measurands"), "is_known_method": known("methods")}
    key = m.get("measurand") if isinstance(m.get("measurand"), str) else ""
    term = vocab.measurand(key) if key else None
    if term is not None and (proposed_known or not term.get("proposed")):
        facts = {"role": term.get("role"), "quantityKind": term.get("quantityKind")}
        if term.get("allowedValueShapes") is not None:
            facts["allowedValueShapes"] = term["allowedValueShapes"]
        cats = term.get("categories")
        facts["categories"] = None if cats is None else [c["value"] for c in cats]
        ctx["measurand"] = facts
        ctx["unit_fits"] = vocab.unit_fits
    return ctx


def find_measurements(payload, pointer: str = ""):
    """Every object with a string `measurand`, at any depth, with its JSON Pointer."""
    if isinstance(payload, list):
        for index, child in enumerate(payload):
            yield from find_measurements(child, f"{pointer}/{index}")
    elif isinstance(payload, dict):
        if isinstance(payload.get("measurand"), str):
            yield pointer, payload
            return
        for key, child in payload.items():
            token = key.replace("~", "~0").replace("/", "~1")
            yield from find_measurements(child, f"{pointer}/{token}")
