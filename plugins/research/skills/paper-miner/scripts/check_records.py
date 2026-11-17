#!/usr/bin/env python3
"""Check extracted records against a compiled mining schema and the measurement rules.

    python scripts/check_records.py schema.json records/            # a folder of records
    python scripts/check_records.py msn.tree.json paper-01.json --json

Each record is one JSON object (one paper); a file holding an array is read as
several records. Two gates, in the platform's order:

1. shape: JSON Schema draft 2020-12 (codes `schema/<keyword>`);
2. the measurement rules on every object carrying a `measurand`, with the
   platform's rule codes (`point_without_value`, `unit_not_in_quantity_kind`, …),
   the registry facts taken from the vocabulary; plus `registry_value_unknown`
   for fields bound to the component-role registry.

Warnings (never block): terms that are only proposed, required conditions a
measurement lacks, paper claims that point at no sample or no schema path.
Exit status 1 when any record has an error.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measurement as mc  # noqa: E402
import schema_tree  # noqa: E402
import vocab as vocabulary  # noqa: E402

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    sys.exit("check_records needs the `jsonschema` package (pip install jsonschema, in a virtual environment)")


def pointer_of(parts) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def load_schema(path, vocab) -> dict:
    data = schema_tree.load_json(path)
    if data.get("format") == schema_tree.TREE_FORMAT:
        return schema_tree.compile_tree(data, vocab)
    return data


def iter_records(paths):
    for raw in paths:
        path = Path(raw)
        files = sorted(p for p in path.glob("*.json")
                       if not p.name.endswith((".schema.json", ".tree.json"))) if path.is_dir() else [path]
        for file in files:
            data = json.loads(file.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for index, record in enumerate(data):
                    yield f"{file}#{index}", record
            else:
                yield str(file), data


def registry_bound_values(schema, payload, parts=()):
    """(pointer, registry, value) for every value of a registry-bound field."""
    if not isinstance(schema, dict):
        return
    if schema.get("type") == "array" and isinstance(payload, list):
        for index, item in enumerate(payload):
            yield from registry_bound_values(schema.get("items"), item, (*parts, index))
        return
    registry = (schema.get("x-fieldDef") or {}).get("registry")
    if registry and isinstance(payload, str):
        yield pointer_of(parts), registry, payload
        return
    if isinstance(payload, dict):
        for key, sub in (schema.get("properties") or {}).items():
            if key in payload:
                yield from registry_bound_values(sub, payload[key], (*parts, key))


def resolve_path(schema: dict, path: str) -> bool:
    """Whether a claim's value path (samples[].sorption.pore_diameter) names a node of the schema."""
    node = schema
    for part in [p for p in path.split(".") if p]:
        many = part.endswith("[]")
        part = part[:-2] if many else part
        while isinstance(node, dict) and node.get("type") == "array" and "x-measurand" not in node.get("items", {}):
            node = node.get("items")
        props = (node or {}).get("properties") if isinstance(node, dict) else None
        if not isinstance(props, dict) or part not in props:
            return False
        node = props[part]
    return True


def _filled_condition(value) -> bool:
    if isinstance(value, dict) and "measurand" in value:
        return value.get("status") not in mc.ABSENT_STATUSES and any(
            mc._filled(value.get(k)) for k in ("value", "value_min", "value_max", "category"))
    return mc._filled(value)


def walk_measurements(payload, parts=(), ancestors=()):
    """(pointer parts, measurement, ancestor objects nearest last) for every measurement."""
    if isinstance(payload, list):
        for index, child in enumerate(payload):
            yield from walk_measurements(child, (*parts, index), ancestors)
    elif isinstance(payload, dict):
        if isinstance(payload.get("measurand"), str):
            yield parts, payload, ancestors
            return
        for key, child in payload.items():
            yield from walk_measurements(child, (*parts, key), (*ancestors, payload))


def check_record(record, schema, validator, vocab, strict_proposed=False) -> list[dict]:
    found: list[dict] = []

    def add(severity, code, pointer, message):
        found.append({"severity": severity, "code": code, "pointer": pointer or "/", "message": message})

    for error in sorted(validator.iter_errors(record), key=lambda e: list(map(str, e.absolute_path))):
        add("error", f"schema/{error.validator}", pointer_of(error.absolute_path), error.message[:300])

    for parts, m, ancestors in walk_measurements(record):
        pointer = pointer_of(parts)
        ctx = mc.context_for(m, vocab, proposed_known=not strict_proposed)
        for v in mc.check_measurement(m, ctx):
            message = v["message"]
            if v["code"] == "category_not_in_vocabulary":
                term = vocab.measurand(m.get("measurand")) or {}
                for entry in term.get("categories") or []:
                    if m.get("category") in entry.get("aliases", []):
                        message += f' It is an alias of "{entry["value"]}"; store the canonical value.'
            elif v["code"] == "measurand_unknown":
                message += " Use a vocabulary key, or propose the term in schema/proposed/."
            add("error", v["code"], pointer + v["path"], message)
        for registry, key in (("measurands", m.get("measurand")), ("methods", m.get("method"))):
            if isinstance(key, str) and vocab.is_proposed(registry, key) and not strict_proposed:
                add("warning", f"{registry[:-1]}_proposed", pointer,
                    f"{registry[:-1]} {key!r} is only proposed; register it before importing")
        term = vocab.measurand(m.get("measurand")) if isinstance(m.get("measurand"), str) else None
        if term and m.get("status") not in mc.ABSENT_STATUSES:
            required = list(term.get("requiredFacets") or [])
            if isinstance(m.get("method"), str):
                required += [f for f in vocab.method_required_facets(m["method"]) if f not in required]
            present = set()
            for holder in ancestors:
                conditions = holder.get("conditions")
                if isinstance(conditions, dict):
                    present |= {k for k, v in conditions.items() if _filled_condition(v)}
            missing = [f for f in required if f not in present]
            if missing:
                add("warning", "required_condition_missing", pointer,
                    f"{m['measurand']} cannot be read without {', '.join(missing)}: fill it in a `conditions` "
                    f"group beside or above the value (the platform quarantines it from pooling otherwise)")

    for pointer, registry, value in registry_bound_values(schema, record):
        term = vocab.get(registry + "s", value)
        if term is None or (strict_proposed and term.get("proposed")):
            hits = vocab.find(registry + "s", value, exact=True)
            hint = f' "{value}" is a label or alias of "{hits[0]}"; write the key.' if hits else ""
            add("error", "registry_value_unknown", pointer, f'"{value}" is not a {registry} key.{hint}')

    paper = record.get("paper") if isinstance(record.get("paper"), dict) else {}
    labels = {s.get("label") for s in record.get("samples") or [] if isinstance(s, dict)}
    for index, claim in enumerate(paper.get("claims") or []):
        if not isinstance(claim, dict):
            continue
        for label in claim.get("about") or []:
            if label not in labels:
                add("warning", "claim_about_unknown_sample", f"/paper/claims/{index}/about",
                    f"claim is about {label!r}, which is not a sample label of this record")
        for path in claim.get("values") or []:
            if isinstance(path, str) and not resolve_path(schema, path):
                add("warning", "claim_value_path_unknown", f"/paper/claims/{index}/values",
                    f"{path!r} names no value of this schema")
    return found


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    vocabulary.add_vocab_args(parser)
    parser.add_argument("schema", help="compiled schema (.schema.json) or a schema tree (.tree.json)")
    parser.add_argument("records", nargs="+", help="record files or folders")
    parser.add_argument("--strict-proposed", action="store_true",
                        help="treat proposed terms as unknown, as the platform does until they are registered")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    vocab = vocabulary.from_args(args)
    schema = load_schema(args.schema, vocab)
    validator = Draft202012Validator(schema)
    results = []
    for name, record in iter_records(args.records):
        issues = check_record(record, schema, validator, vocab, args.strict_proposed)
        measurements = sum(1 for _ in mc.find_measurements(record))
        results.append({"record": name, "measurements": measurements,
                        "ok": not any(i["severity"] == "error" for i in issues), "issues": issues})
    by_code = Counter(i["code"] for r in results for i in r["issues"] if i["severity"] == "error")
    warn_code = Counter(i["code"] for r in results for i in r["issues"] if i["severity"] == "warning")
    ok = all(r["ok"] for r in results)

    if args.json:
        print(json.dumps({"ok": ok, "records": results, "errors_by_code": dict(by_code),
                          "warnings_by_code": dict(warn_code)}, indent=2, ensure_ascii=False))
    else:
        for r in results:
            errors = sum(1 for i in r["issues"] if i["severity"] == "error")
            print(f"{'OK  ' if r['ok'] else 'FAIL'} {r['record']}  ({r['measurements']} measurements, "
                  f"{errors} error(s), {len(r['issues']) - errors} warning(s))")
            for i in r["issues"]:
                print(f"     {i['severity'][:4].upper()} {i['code']:<30} {i['pointer']}  {i['message']}")
        if by_code or warn_code:
            print("by code: " + ", ".join(f"{c} {n}" for c, n in (by_code + warn_code).most_common()))
        print(f"{sum(r['ok'] for r in results)}/{len(results)} record(s) pass")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
