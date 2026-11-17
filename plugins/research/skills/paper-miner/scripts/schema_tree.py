#!/usr/bin/env python3
"""Author, stamp, compile and lint a mining schema tree.

A schema tree file is the authoring form of a mining schema:

    {"format": "mining-schema-tree/1", "schemaKey": "...", "version": 1,
     "label": "...", "description": "...", "tree": [SchemaNode, ...]}

    python scripts/schema_tree.py new msn-pores "Template removal and pore structure" -o msn.tree.json
    python scripts/schema_tree.py stamp msn.tree.json gas_physisorption --into samples --key sorption
    python scripts/schema_tree.py outline msn.tree.json
    python scripts/schema_tree.py lint msn.tree.json
    python scripts/schema_tree.py compile msn.tree.json -o msn.schema.json

`compile` emits the JSON Schema (draft 2020-12) the platform's serializer emits
for the same tree, key for key. Modules are looked up in `--modules-dir`
(repeatable; a project's `schema/modules/` first) and then in the skill's
`modules/`. See references/schema-model.md.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measurement as mc  # noqa: E402
import vocab as vocabulary  # noqa: E402

TREE_FORMAT = "mining-schema-tree/1"
MODULE_FORMAT = "mining-module/1"
BUNDLED_MODULES = Path(__file__).resolve().parent.parent / "modules"
DRAFT = "https://json-schema.org/draft/2020-12/schema"

FIELD_TYPES = ["text", "number", "unit", "select", "boolean", "date", "table", "entityRef", "quantity"]
JSON_TYPE_BY_FIELD = {"text": "string", "number": "number", "unit": "number", "select": "string",
                      "boolean": "boolean", "date": "string", "table": "string", "entityRef": "string",
                      "quantity": "number"}
FIELD_REGISTRIES = ["component_role"]
CONDITIONS_KEY = "conditions"
PAPER_KEY = "paper"
SAMPLES_KEY = "samples"
SAMPLE_LABEL_KEY = "label"
MAX_TREE_DEPTH = 16

# The basic envelope every schema carries: label (required), then three optional selects.
DATA_ORIGINS = ["measured", "literature"]
PRODUCED_BY_VALUES = ["agent_extracted", "matrix_lifted", "hand_authored", "si_followup"]
VERIFICATION_VALUES = ["unverified", "human_corrected", "gold"]
ENVELOPE_VOCABULARY = {"data_origin": DATA_ORIGINS, "produced_by": PRODUCED_BY_VALUES,
                       "verification": VERIFICATION_VALUES}
ENVELOPE_KEYS = ["label", "data_origin", "produced_by", "verification"]


def uuid_minter():
    return lambda: str(uuid.uuid4())


def stable_minter(seed: str):
    """Deterministic ids (uuid5 over a seed and a counter), for reproducible example files."""
    counter = iter(range(1, 1_000_000))
    namespace = uuid.uuid5(uuid.NAMESPACE_URL, f"paper-miner:{seed}")
    return lambda: str(uuid.uuid5(namespace, str(next(counter))))


# ── files ────────────────────────────────────────────────────────────────────

def load_json(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump_json(data, path=None) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if path in (None, "-"):
        sys.stdout.write(text)
    else:
        Path(path).write_text(text, encoding="utf-8")


def load_tree(path) -> dict:
    doc = load_json(path)
    if doc.get("format") != TREE_FORMAT:
        raise ValueError(f"{path}: format {doc.get('format')!r}, expected {TREE_FORMAT!r}")
    return doc


def module_paths(dirs=()) -> list[Path]:
    return [Path(d) for d in dirs] + [BUNDLED_MODULES]


def load_module(module_id: str, dirs=()) -> dict:
    """A module file by id (or by path), searching the given folders, then the bundled modules."""
    candidate = Path(module_id)
    if candidate.suffix == ".json" and candidate.is_file():
        doc = load_json(candidate)
    else:
        for folder in module_paths(dirs):
            path = folder / f"{module_id}.json"
            if path.is_file():
                doc = load_json(path)
                break
        else:
            known = sorted({p.stem for f in module_paths(dirs) if f.is_dir() for p in f.glob("*.json")})
            raise FileNotFoundError(f"no module {module_id!r}; known: {', '.join(known)}")
    if doc.get("format") != MODULE_FORMAT:
        raise ValueError(f"module {module_id}: format {doc.get('format')!r}, expected {MODULE_FORMAT!r}")
    return doc


# ── tree ops (the platform's withEnvelope / stampModule / withLiteratureStart) ──

def root_of(doc: dict) -> dict:
    return {"node": "group", "key": "", "children": doc["tree"]}


def find_node(root: dict, path: list[str]) -> dict | None:
    node = root
    for key in path:
        if node.get("node") != "group":
            return None
        node = next((c for c in node["children"] if c.get("key") == key), None)
        if node is None:
            return None
    return node


def insert_child(root: dict, path: list[str], node: dict, index: int | None = None) -> None:
    """Insert in place. The platform silently no-ops a duplicate key; here it is an error."""
    parent = find_node(root, path)
    if parent is None or parent.get("node") != "group":
        raise KeyError(f"no group at {'.'.join(path) or '<root>'}")
    if any(c.get("key") == node["key"] for c in parent["children"]):
        raise KeyError(f"{'.'.join(path) or '<root>'} already has a child {node['key']!r}")
    children = parent["children"]
    at = len(children) if index is None else max(0, min(index, len(children)))
    children.insert(at, node)


def envelope_nodes(require_label: bool = True) -> list[dict]:
    label = {"node": "field", "key": "label"}
    if require_label:
        label["required"] = True
    label["field"] = {"key": "label", "label": "Label", "type": "text"}
    def select(key, label_text, options):
        return {"node": "field", "key": key,
                "field": {"key": key, "label": label_text, "type": "select", "options": list(options)}}
    return [label,
            select("data_origin", "Data origin", DATA_ORIGINS),
            select("produced_by", "Produced by", PRODUCED_BY_VALUES),
            select("verification", "Verification", VERIFICATION_VALUES)]


def with_envelope(root: dict, mint=None) -> None:
    insert_at = 0
    for node in envelope_nodes():
        existing = next((i for i, c in enumerate(root["children"]) if c.get("key") == node["key"]), -1)
        if existing == -1:
            insert_child(root, [], {**node, "id": mint()} if mint else node, insert_at)
            insert_at += 1
        else:
            insert_at = existing + 1


def _record_module_provenance(node: dict) -> None:
    if node.get("id") is not None:
        node["moduleNodeId"] = node["id"]
    for child in node.get("children", []) if node.get("node") == "group" else []:
        _record_module_provenance(child)


def _remint(node: dict, mint) -> None:
    node["id"] = mint()
    for child in node.get("children", []) if node.get("node") == "group" else []:
        _remint(child, mint)


def stamped_body(module: dict, key: str) -> dict:
    provenance = f"{module['moduleId']}@v{module['version']}"
    body = module["body"]
    if len(body) == 1 and body[0].get("node") == "group":
        return {**copy.deepcopy(body[0]), "key": key, "label": module["label"], "fromModule": provenance}
    out = {"node": "group", "key": key, "label": module["label"]}
    if module.get("description") is not None:
        out["description"] = module["description"]
    out["fromModule"] = provenance
    out["children"] = copy.deepcopy(body)
    return out


def stamp_module(root: dict, path: list[str], module: dict, key: str | None = None,
                 index: int | None = None, mint=None) -> dict:
    """Copy a module into the group at `path`: fresh ids, `moduleNodeId` = the module body's ids."""
    stamped = stamped_body(module, key or module["moduleId"])
    _record_module_provenance(stamped)
    _remint(stamped, mint or uuid_minter())
    insert_child(root, path, stamped, index)
    return stamped


def samples_list_node(mint) -> dict:
    return {"node": "group", "id": mint(), "key": SAMPLES_KEY, "label": "Samples", "occurrence": "many",
            "keyField": SAMPLE_LABEL_KEY,
            "children": [{"node": "field", "id": mint(), "key": SAMPLE_LABEL_KEY, "required": True,
                          "field": {"key": SAMPLE_LABEL_KEY, "label": "Label", "type": "text"}}]}


def with_literature_start(root: dict, paper_module: dict, mint) -> None:
    """Envelope, the Paper block right after it, then an empty samples list keyed by label."""
    with_envelope(root, mint)
    envelope_count = sum(1 for c in root["children"] if c.get("key") in ENVELOPE_KEYS)
    if not any(c.get("key") == PAPER_KEY for c in root["children"]):
        stamp_module(root, [], paper_module, key=PAPER_KEY, index=envelope_count, mint=mint)
    if not any(c.get("key") == SAMPLES_KEY for c in root["children"]):
        insert_child(root, [], samples_list_node(mint))


def new_tree(schema_key: str, label: str, description: str | None = None, mint=None,
             module_dirs=()) -> dict:
    mint = mint or uuid_minter()
    root = {"node": "group", "key": "", "children": []}
    with_literature_start(root, load_module(PAPER_KEY, module_dirs), mint)
    doc = {"format": TREE_FORMAT, "schemaKey": schema_key, "version": 1, "label": label}
    if description is not None:
        doc["description"] = description
    doc["tree"] = root["children"]
    return doc


# ── compile (the platform's serializeSchemaTree) ─────────────────────────────

def _decorate(target: dict, label, description) -> None:
    if label is not None:
        target["title"] = label
    if description is not None:
        target["description"] = description


def _serialize_field(field: dict) -> dict:
    out = {"type": JSON_TYPE_BY_FIELD.get(field.get("type"))}
    if field.get("label") is not None:
        out["title"] = field["label"]
    if field.get("description") is not None:
        out["description"] = field["description"]
    if field.get("type") == "date":
        out["format"] = "date"
    if field.get("registry") is None and field.get("options"):
        out["enum"] = list(field["options"])
    if field.get("unit") is not None:
        out["unit"] = field["unit"]
    out["x-fieldDef"] = dict(field)
    return out


def _serialize_measurement(node: dict, vocab) -> dict:
    measurand = node["measurand"]
    term = vocab.measurand(measurand) if vocab else None
    series = node.get("series")
    leaf = mc.leaf_schema(measurand, series_item=series is not None)
    properties = dict(leaf["properties"])
    shapes = (term or {}).get("allowedValueShapes")
    if shapes:
        properties["value_shape"] = {"type": "string", "enum": list(shapes)}
    shell = {"type": "object", "x-measurand": measurand, "properties": properties,
             "required": leaf["required"], "additionalProperties": False}
    if series is not None:
        axis = {"axisLabel": series.get("axisLabel")}
        if series.get("axisUnit") is not None:
            axis["axisUnit"] = series["axisUnit"]
        arr = {"type": "array", "items": shell, "x-series": axis}
        _decorate(arr, node.get("label"), node.get("description"))
        return arr
    _decorate(shell, node.get("label"), node.get("description"))
    return shell


def _serialize_body(children: list[dict], vocab) -> tuple[dict, list[str]]:
    properties, required = {}, []
    for child in children:
        properties[child["key"]] = serialize_node(child, vocab)
        if child.get("required"):
            required.append(child["key"])
    return properties, required


def _serialize_singular(node: dict, vocab) -> dict:
    kind = node.get("node")
    if kind == "measurement":
        return _serialize_measurement(node, vocab)
    if kind == "field":
        return _serialize_field(node["field"])
    if kind == "group":
        properties, required = _serialize_body(node.get("children", []), vocab)
        out = {"type": "object", "properties": properties}
        if required:
            out["required"] = required
        out["additionalProperties"] = False
        if node.get("fromModule") is not None:
            out["x-module"] = node["fromModule"]
        _decorate(out, node.get("label"), node.get("description"))
        return out
    return {}


def serialize_node(node: dict, vocab) -> dict:
    inner = _serialize_singular(node, vocab)
    if node.get("occurrence") == "many":
        out = {"type": "array", "items": inner}
        if node.get("node") == "group" and node.get("keyField") is not None:
            out["x-keyField"] = node["keyField"]
        _decorate(out, node.get("label"), node.get("description"))
    else:
        out = inner
    if node.get("id") is not None:
        out["x-nodeId"] = node["id"]
    if node.get("moduleNodeId") is not None:
        out["x-moduleNodeId"] = node["moduleNodeId"]
    if node.get("node") == "field" and node.get("autoFill") is not None:
        out["x-autoFill"] = node["autoFill"]
    return out


def compile_tree(doc: dict, vocab) -> dict:
    out = {"$schema": DRAFT, "type": "object"}
    if doc.get("label") is not None:
        out["title"] = doc["label"]
    if doc.get("description") is not None:
        out["description"] = doc["description"]
    properties, required = _serialize_body(doc["tree"], vocab)
    out["properties"] = properties
    if required:
        out["required"] = required
    out["additionalProperties"] = False
    return out


# ── lint ─────────────────────────────────────────────────────────────────────

class Issues:
    def __init__(self):
        self.items: list[dict] = []

    def add(self, severity: str, code: str, path: str, message: str) -> None:
        self.items.append({"severity": severity, "code": code, "path": path or "<root>", "message": message})

    def error(self, code, path, message):
        self.add("error", code, path, message)

    def warn(self, code, path, message):
        self.add("warning", code, path, message)


def scan_constructs(schema: dict, issues: Issues) -> None:
    """The constructs the platform's schema importer refuses (its diagnostic codes)."""
    def walk(node, path, depth, key_field=None):
        if not isinstance(node, dict):
            return
        ref = node.get("$ref")
        if isinstance(ref, str) and not ref.startswith("#"):
            issues.error("EXTERNAL_REF", path, f"$ref {ref!r} points outside the document")
        if "$dynamicRef" in node or "$recursiveRef" in node:
            issues.error("DYNAMIC_REF", path, "dynamic/recursive references have no tree equivalent")
        if isinstance(node.get("oneOf"), list) or isinstance(node.get("anyOf"), list):
            issues.error("ONEOF_AMBIGUOUS", path, "oneOf/anyOf declares alternatives; split the schema or flatten the union")
        if any(k in node for k in ("if", "then", "else", "not", "dependentSchemas")):
            issues.error("CONDITIONAL", path, "if/then/else/not/dependentSchemas are refused; store the concrete shape")
        if isinstance(node.get("patternProperties"), dict):
            issues.error("PATTERN_PROPS", path, "patternProperties declares dynamic keys; name the fields")
        if isinstance(node.get("items"), list) or "prefixItems" in node:
            issues.error("TUPLE_ARRAY", path, "tuple arrays are refused; use an object with named fields")
        if "allOf" in node:
            issues.warn("ALLOF_MERGED", path, "allOf is merged only when every entry carries properties/required alone")
        declares_object = node.get("type") == "object" or (isinstance(node.get("type"), list) and "object" in node["type"])
        if path and declares_object and not any(k in node for k in ("allOf", "oneOf", "anyOf")) \
                and not (isinstance(node.get("properties"), dict) and node["properties"]):
            issues.error("FREEFORM_OBJECT", path, "an object with no declared properties carries nothing")
        if depth > MAX_TREE_DEPTH:
            issues.error("DEPTH_CAP", path, f"nesting exceeds the depth cap ({MAX_TREE_DEPTH})")
            return
        for key, child in (node.get("properties") or {}).items():
            child_path = f"{path}.{key}" if path else key
            # A collection's own row identity (samples[].label) is the convention, not a shadow.
            if path and key in ENVELOPE_KEYS and key != key_field:
                _reserved_key(key, child_path, child, issues)
            walk(child, child_path, depth + 1)
        if isinstance(node.get("items"), dict):
            walk(node["items"], path, depth + 1, node.get("x-keyField"))
    walk(schema, "", 1)


def _reserved_key(key: str, path: str, node, issues: Issues) -> None:
    owned = ENVELOPE_VOCABULARY.get(key)
    declared = None
    if isinstance(node, dict):
        if isinstance(node.get("enum"), list):
            declared = node["enum"]
        elif "const" in node:
            declared = [node["const"]]
    if owned and declared is not None:
        foreign = [v for v in declared if v is not None and (not isinstance(v, str) or v not in owned)]
        if foreign:
            issues.error("RESERVED_ENVELOPE_KEY", path,
                         f"{key!r} is an envelope key with the vocabulary {' | '.join(owned)}; this declares "
                         f"{', '.join(map(str, foreign))}. Rename it (e.g. source_{key}).")
            return
    issues.warn("RESERVED_ENVELOPE_KEY", path,
                f"{key!r} is an envelope key; below the root it shadows the record's own. Rename it unless it means the same.")


TERM_FIELD = re.compile(r"(^|_)(method|step)$")


def lint_tree(doc: dict, vocab) -> list[dict]:
    issues = Issues()
    for key in ("schemaKey", "label"):
        if not isinstance(doc.get(key), str) or not doc[key].strip():
            issues.error("node_invalid", "", f"the tree file needs a {key}")
    root = root_of(doc)
    top = {c.get("key"): c for c in root["children"]}
    label = top.get("label")
    if not (label and label.get("node") == "field" and label.get("required")):
        issues.error("envelope_missing", "", "the root needs the basic envelope: a required text field `label` (run `new`)")
    for key in ENVELOPE_KEYS[1:]:
        if key not in top:
            issues.warn("envelope_missing", "", f"the envelope field {key!r} is missing")
    paper = top.get(PAPER_KEY)
    if paper is not None and not str(paper.get("fromModule", "")).startswith(f"{PAPER_KEY}@v"):
        issues.warn("paper_block_not_stamped", PAPER_KEY, "a `paper` group should be a stamp of the paper module")
    _lint_children(root["children"], "", [], issues, vocab)

    for registry in ("measurands", "methods", "steps", "component_roles"):
        for key, term in vocab.tables[registry].items():
            if term.get("proposed") and registry == "measurands":
                for problem in vocabulary.proposal_problems(vocab, registry, key, term):
                    issues.error("proposal_invalid", "", problem)

    try:
        schema = compile_tree(doc, vocab)
    except (KeyError, ValueError, TypeError) as exc:
        issues.error("node_invalid", "", f"the tree does not compile: {exc}")
    else:
        scan_constructs(schema, issues)
    return issues.items


def _lint_children(children, path, ancestors, issues: Issues, vocab) -> None:
    seen = set()
    for child in children:
        key = child.get("key")
        here = f"{path}.{key}" if path else str(key)
        if not isinstance(key, str) or not key:
            issues.error("node_invalid", here, "every node needs a non-empty key")
            continue
        if key in seen:
            issues.error("key_duplicate", here, f"two siblings share the key {key!r}")
        seen.add(key)
        _lint_node(child, here, ancestors, issues, vocab)


def _conditions_in_scope(ancestors) -> set[str]:
    """Condition keys a measurement can read: a conditions group beside it or above it."""
    keys = set()
    for group in ancestors:
        for sibling in group.get("children", []):
            if sibling.get("node") == "group" and sibling.get("key") == CONDITIONS_KEY:
                keys |= {c.get("key") for c in sibling.get("children", [])}
                keys |= {c.get("measurand") for c in sibling.get("children", []) if c.get("node") == "measurement"}
    return keys


def _lint_node(node, here, ancestors, issues: Issues, vocab) -> None:
    kind = node.get("node")
    if node.get("occurrence") not in (None, "one", "many"):
        issues.error("node_invalid", here, f"occurrence {node.get('occurrence')!r} is not one or many")
    in_conditions = bool(ancestors) and ancestors[-1].get("key") == CONDITIONS_KEY
    if kind == "measurement":
        if "children" in node:
            issues.error("measurement_has_children", here,
                         "a measurement is a leaf; put its conditions in a `conditions` group beside it")
        measurand = node.get("measurand")
        term = vocab.measurand(measurand) if isinstance(measurand, str) else None
        if term is None:
            issues.error("measurand_unknown", here, f"measurand {measurand!r} is not in the vocabulary; propose it")
        elif term.get("proposed"):
            issues.warn("measurand_proposed", here,
                        f"measurand {measurand!r} is only proposed: the platform refuses it until it is registered")
        if node.get("occurrence") == "many" and node.get("series") is None:
            issues.error("measurement_many", here,
                         "a repeated measurement needs a declared series (an axis) or a collection group around it")
        series = node.get("series")
        if series is not None and not (isinstance(series, dict) and isinstance(series.get("axisLabel"), str)
                                       and series["axisLabel"].strip()):
            issues.error("series_axis_missing", here, "a series needs an axisLabel")
        if term is not None:
            if term.get("role") == "condition" and not in_conditions:
                issues.warn("condition_outside_conditions", here,
                            f"{measurand!r} is a condition; place it in a `conditions` group")
            if in_conditions and term.get("role") != "condition":
                issues.warn("not_a_condition", here, f"{measurand!r} is a {term.get('role')}, not a condition")
            if not in_conditions:
                missing = [f for f in term.get("requiredFacets") or [] if f not in _conditions_in_scope(ancestors)]
                if missing:
                    issues.warn("required_condition_unexpressed", here,
                                f"{measurand!r} cannot be read without {', '.join(missing)}; add it to a "
                                f"`conditions` group beside or above it")
    elif kind == "field":
        field = node.get("field")
        if not isinstance(field, dict):
            issues.error("node_invalid", here, "a field node needs a `field` definition")
            return
        if field.get("type") not in FIELD_TYPES:
            issues.error("field_type_unknown", here, f"field type {field.get('type')!r} is not one of {', '.join(FIELD_TYPES)}")
        if field.get("key") != node.get("key"):
            issues.warn("field_key_mismatch", here, f"field.key {field.get('key')!r} should mirror the node key")
        if not field.get("label"):
            issues.error("node_invalid", here, "a field needs a label")
        registry = field.get("registry")
        if registry is not None:
            if registry not in FIELD_REGISTRIES:
                issues.error("registry_binding", here, f"registry {registry!r} is not one of {', '.join(FIELD_REGISTRIES)}")
            if field.get("type") != "select":
                issues.error("registry_binding", here, f"a field bound to the {registry} registry is a 'select' field")
            if field.get("options"):
                issues.error("registry_binding", here, "a registry-bound field takes its values from the registry; remove the options")
        elif field.get("type") == "select" and not field.get("options"):
            issues.warn("select_without_options", here, "a select field without options or a registry accepts any string")
        kind_id = field.get("quantityKind")
        if kind_id is not None:
            if vocab.quantity_kind(kind_id) is None:
                issues.error("quantity_kind_unknown", here, f"quantity kind {kind_id!r} is unknown")
            elif field.get("unit") and not vocab.unit_fits(field["unit"], kind_id):
                issues.error("unit_not_in_quantity_kind", here, f"unit {field['unit']!r} is not a unit of {kind_id}")
        match = TERM_FIELD.search(node["key"])
        if match:
            registry_name = match.group(2) + "s"
            values = list(field.get("options") or [])
            if isinstance(field.get("default"), str):
                values.append(field["default"])
            for value in values:
                term = vocab.get(registry_name, value)
                if term is None:
                    issues.warn("term_unknown", here, f"option {value!r} is not a known {match.group(2)}")
                elif term.get("proposed"):
                    issues.warn("term_proposed", here, f"option {value!r} is only a proposed {match.group(2)}")
    elif kind == "group":
        children = node.get("children")
        if not isinstance(children, list):
            issues.error("node_invalid", here, "a group needs children")
            return
        if not children:
            issues.warn("group_empty", here, "an empty group carries nothing")
        from_module = node.get("fromModule")
        if from_module is not None and not re.fullmatch(r"[A-Za-z0-9_.-]+@v\d+", str(from_module)):
            issues.error("module_tag_invalid", here, f"fromModule {from_module!r} is not <moduleId>@v<N>")
        if node.get("key") == CONDITIONS_KEY and node.get("occurrence") == "many":
            issues.error("conditions_many", here,
                         "a conditions group holds one run's conditions; a condition that varies is a second run")
        if node.get("occurrence") == "many":
            key_field = node.get("keyField")
            if key_field is None and node.get("moduleNodeId") is None:
                # A module's keyless list is the module author's decision (known_gaps.items).
                issues.warn("collection_without_key_field", here,
                            "a collection without keyField cannot align rows across records or merges")
            elif key_field is not None and key_field not in {c.get("key") for c in children}:
                issues.error("key_field_unknown", here, f"keyField {key_field!r} is not a child key")
        elif node.get("keyField") is not None:
            issues.warn("key_field_ignored", here, "keyField only applies to a collection (occurrence many)")
        _lint_children(children, here, [*ancestors, node], issues, vocab)
    else:
        issues.error("node_invalid", here, f"node {kind!r} is not field, measurement or group")


# ── outline ──────────────────────────────────────────────────────────────────

def outline(doc: dict) -> str:
    lines = [f"{doc.get('schemaKey')} v{doc.get('version')} — {doc.get('label')}"]
    def walk(children, depth):
        for node in children:
            many = "[]" if node.get("occurrence") == "many" else ""
            req = "*" if node.get("required") else ""
            kind = node.get("node")
            if kind == "measurement":
                extra = f"measurement {node.get('measurand')}" + (" series" if node.get("series") else "")
            elif kind == "field":
                f = node.get("field", {})
                extra = f"field {f.get('type')}" + (f" registry={f['registry']}" if f.get("registry") else "") \
                    + (f" options={len(f['options'])}" if f.get("options") else "")
            else:
                extra = "group" + (f" key={node['keyField']}" if node.get("keyField") else "") \
                    + (f" from {node['fromModule']}" if node.get("fromModule") else "")
            lines.append(f"{'  ' * depth}{node.get('key')}{many}{req}  ({extra})")
            if kind == "group":
                walk(node.get("children", []), depth + 1)
    walk(doc["tree"], 1)
    return "\n".join(lines)


# ── CLI ──────────────────────────────────────────────────────────────────────

def _print_issues(issues: list[dict], as_json: bool) -> int:
    errors = [i for i in issues if i["severity"] == "error"]
    if as_json:
        print(json.dumps({"ok": not errors, "issues": issues}, indent=2, ensure_ascii=False))
    else:
        for issue in issues:
            print(f"{issue['severity'].upper():<7} {issue['code']:<32} {issue['path']}: {issue['message']}")
        warnings = len(issues) - len(errors)
        print(f"{len(errors)} error(s), {warnings} warning(s)")
    return 1 if errors else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    vocabulary.add_vocab_args(common)
    common.add_argument("--modules-dir", action="append", default=[], help="module folder searched before the bundled one")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", parents=[common], help="start a literature schema: envelope + paper block + samples[] keyed by label")
    p.add_argument("schema_key")
    p.add_argument("label")
    p.add_argument("--description")
    p.add_argument("-o", "--output")
    p = sub.add_parser("stamp", parents=[common], help="stamp a module into the tree (in place unless -o)")
    p.add_argument("tree")
    p.add_argument("module")
    p.add_argument("--into", default="", help="dotted path of the target group, e.g. samples")
    p.add_argument("--key", help="key of the stamped group (default: the module id)")
    p.add_argument("--index", type=int)
    p.add_argument("-o", "--output")
    p = sub.add_parser("compile", parents=[common], help="compile to JSON Schema 2020-12")
    p.add_argument("tree")
    p.add_argument("-o", "--output")
    p = sub.add_parser("lint", parents=[common], help="check a tree (or a JSON Schema) before freezing it")
    p.add_argument("tree")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("outline", parents=[common], help="print the tree compactly")
    p.add_argument("tree")
    p = sub.add_parser("modules", parents=[common], help="list the modules on the search path")
    args = parser.parse_args(argv)

    try:
        vocab = vocabulary.from_args(args)
        if args.cmd == "new":
            dump_json(new_tree(args.schema_key, args.label, args.description, module_dirs=args.modules_dir),
                      args.output)
        elif args.cmd == "stamp":
            doc = load_tree(args.tree)
            module = load_module(args.module, args.modules_dir)
            root = root_of(doc)
            path = [p for p in re.split(r"[./]", args.into) if p]
            stamped = stamp_module(root, path, module, key=args.key, index=args.index)
            doc["tree"] = root["children"]
            dump_json(doc, args.output or args.tree)
            print(f"stamped {stamped['fromModule']} as {'.'.join([*path, stamped['key']])}", file=sys.stderr)
        elif args.cmd == "compile":
            doc = load_tree(args.tree)
            dump_json(compile_tree(doc, vocab), args.output)
        elif args.cmd == "lint":
            data = load_json(args.tree)
            if data.get("format") == TREE_FORMAT:
                return _print_issues(lint_tree(data, vocab), args.json)
            issues = Issues()
            scan_constructs(data, issues)
            return _print_issues(issues.items, args.json)
        elif args.cmd == "outline":
            print(outline(load_tree(args.tree)))
        elif args.cmd == "modules":
            for folder in module_paths(args.modules_dir):
                for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
                    m = load_json(path)
                    print(f"{m.get('moduleId')}@v{m.get('version')}  {m.get('label')}  ({path})")
    except (KeyError, ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
