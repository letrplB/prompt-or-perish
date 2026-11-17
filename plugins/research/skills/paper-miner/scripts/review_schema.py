#!/usr/bin/env python3
"""Render a mining-schema tree as one self-contained HTML page for review.

This is the human-in-the-loop step of schema design. The agent drafts a schema
tree with the researcher; this script turns it into a single HTML file the
researcher opens in any browser (file:// is fine, nothing is fetched), reads,
annotates node by node and exports as a feedback JSON. The agent applies that
feedback to the next revision of the tree.

    python scripts/review_schema.py <tree.json> [-o review.html]
        [--vocab-dir DIR] [--proposed DIR] [--feedback previous.feedback.json]

Input  `<tree.json>`: {"format": "mining-schema-tree/1", "schemaKey", "version",
       "label", "description", "tree": [SchemaNode, ...]}. A node is a `field`
       (with a `field` definition), a `measurement` (with a `measurand` key and an
       optional `series`) or a `group` (with `children`, optional `keyField` and
       `fromModule`). See references/ for the full node shape.
Vocabulary: --vocab-dir, else $PAPER_MINER_VOCAB, else the bundled vocabulary/.
Proposed terms: every *.json in --proposed DIR, either an object with arrays per
       registry ({"measurands": [...], "quantity_kinds": [...]}) or a bare array in
       a file named after its registry (measurands.json). Shown as "proposed".
Prior round: --feedback loads an earlier export; it is shown read-only next to
       the nodes it refers to.

Output: one HTML file (default: next to the tree, `<name>.review.html`). Its
Export button downloads `<schemaKey>-v<version>.feedback.json`:

    {"format": "mining-schema-feedback/1", "schemaKey", "version", "exported_at",
     "items": [{"nodeId", "path", "key", "verdict", "note", "suggestion"?}]}

Each item is anchored twice: by `nodeId` (null when the node has no id) and by
the dotted `path` (`samples[].gas_physisorption.specific_surface_area`; `[]`
marks a list). Apply by nodeId first, fall back to the path when the id is gone.
`verdict` is keep | change | remove | question, or null when the reviewer left
only a note or a suggestion. `suggestion` (groups only) proposes a new child.
An item with path "$" and key null is about the schema as a whole.

The script also prints a summary and the vocabulary checks (unknown measurands,
missing required facets, keyField errors) to stdout. Python 3.10+, stdlib only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import sys

TREE_FORMAT = "mining-schema-tree/1"
FEEDBACK_FORMAT = "mining-schema-feedback/1"
REGISTRIES = ("measurands", "methods", "steps", "component_roles", "quantity_kinds")
CONDITIONS_KEY = "conditions"
VERDICTS = ("keep", "change", "remove", "question")
BUNDLED_VOCAB = pathlib.Path(__file__).resolve().parent.parent / "vocabulary"


# ── vocabulary ──────────────────────────────────────────────────────────────


def term_key(registry: str, entry: dict) -> str | None:
    value = entry.get("id" if registry == "quantity_kinds" else "key")
    if value is None and registry == "quantity_kinds":
        value = entry.get("key")
    return value if isinstance(value, str) else None


def find_vocab_dir(cli_dir: str | None) -> tuple[pathlib.Path, str]:
    for source, cand in (("--vocab-dir", cli_dir), ("PAPER_MINER_VOCAB", os.environ.get("PAPER_MINER_VOCAB"))):
        if cand:
            path = pathlib.Path(cand).expanduser()
            if not (path / "measurands.json").is_file():
                sys.exit(f"{source}: no measurands.json in {path}")
            return path, source
    return BUNDLED_VOCAB, "bundled"


def load_vocab(vocab_dir: pathlib.Path) -> tuple[dict, dict]:
    vocab: dict[str, dict[str, dict]] = {}
    for registry in REGISTRIES:
        path = vocab_dir / f"{registry}.json"
        entries = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
        if not isinstance(entries, list):
            sys.exit(f"{path}: expected a JSON array")
        vocab[registry] = {k: e for e in entries if isinstance(e, dict) and (k := term_key(registry, e))}
    manifest = {}
    if (vocab_dir / "manifest.json").is_file():
        raw = json.loads((vocab_dir / "manifest.json").read_text(encoding="utf-8"))
        manifest = {
            "format": raw.get("format"),
            "exported_at": raw.get("exported_at"),
            "commit_date": (raw.get("source") or {}).get("commit_date"),
        }
    return vocab, manifest


def load_proposed(proposed_dir: str | None) -> tuple[dict, list[str]]:
    proposed: dict[str, dict[str, dict]] = {r: {} for r in REGISTRIES}
    notes: list[str] = []
    if not proposed_dir:
        return proposed, notes
    root = pathlib.Path(proposed_dir).expanduser()
    if not root.is_dir():
        sys.exit(f"--proposed: not a directory: {root}")
    for path in sorted(root.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as err:
            sys.exit(f"{path.name}: invalid JSON ({err})")
        if isinstance(data, list):
            batches = {path.stem: data} if path.stem in REGISTRIES else {}
            if not batches:
                notes.append(f"{path.name}: bare array but the file name is not a registry name; skipped")
        elif isinstance(data, dict):
            batches = {r: v for r, v in data.items() if r in REGISTRIES and isinstance(v, list)}
        else:
            batches = {}
        for registry, entries in batches.items():
            for entry in entries:
                key = term_key(registry, entry) if isinstance(entry, dict) else None
                if key:
                    proposed[registry][key] = {**entry, "_file": path.name}
    return proposed, notes


# ── tree resolution ─────────────────────────────────────────────────────────


class Resolver:
    def __init__(self, vocab: dict, proposed: dict):
        self.vocab = vocab
        self.proposed = proposed
        self.counts = {"groups": 0, "lists": 0, "fields": 0, "measurements": 0}
        self.modules: set[str] = set()
        self.unknown: dict[str, set[str]] = {"measurands": set(), "quantity_kinds": set()}
        self.used_proposed: dict[str, list[str]] = {}
        self.ids: dict[str, str] = {}
        self.anchors: set[str] = set()
        self.by_id: dict[str, dict] = {}
        self.by_path: dict[str, dict] = {}
        self.issue_count = {"error": 0, "warn": 0}
        self.alias_index = {}
        for key, entry in {**vocab["measurands"], **proposed["measurands"]}.items():
            for alias in [key, entry.get("label"), *(entry.get("aliases") or [])]:
                if isinstance(alias, str):
                    self.alias_index.setdefault(alias.strip().lower(), key)

    def lookup(self, registry: str, key: str) -> tuple[dict | None, str]:
        if key in self.vocab[registry]:
            return self.vocab[registry][key], "known"
        if key in self.proposed[registry]:
            return self.proposed[registry][key], "proposed"
        return None, "unknown"

    def quantity_kind(self, qk: str | None, anchor: str) -> dict | None:
        if not qk:
            return None
        entry, status = self.lookup("quantity_kinds", qk)
        if status == "proposed":
            self.used_proposed.setdefault(f"quantity_kinds/{qk}", []).append(anchor)
        if status == "unknown":
            if qk != "categorical":
                self.unknown["quantity_kinds"].add(qk)
            return {"id": qk, "status": "categorical" if qk == "categorical" else "unknown"}
        units = entry.get("units") or {}
        return {
            "id": qk,
            "status": status,
            "domain": entry.get("domain"),
            "pivotUnit": entry.get("pivotUnit"),
            "hint": entry.get("hint"),
            "units": list(units) if isinstance(units, dict) else list(units or []),
        }

    def resolve_measurand(self, key: str, anchor: str, issues: list) -> dict:
        entry, status = self.lookup("measurands", key)
        if status == "unknown":
            self.unknown["measurands"].add(key)
            hint = self.alias_index.get(key.strip().lower()) or self.alias_index.get(key.replace("_", " ").lower())
            msg = f"measurand '{key}' is not in the vocabulary or the proposed terms"
            if hint and hint != key:
                msg += f"; did you mean '{hint}'?"
            issues.append(["error", msg])
            return {"key": key, "status": "unknown"}
        if status == "proposed":
            self.used_proposed.setdefault(f"measurands/{key}", []).append(anchor)
        qk = self.quantity_kind(entry.get("quantityKind"), anchor)
        if qk and qk["status"] == "unknown":
            issues.append(["warn", f"quantity kind '{qk['id']}' of measurand '{key}' is not in the vocabulary"])
        keep = ("label", "definition", "aliases", "role", "canonicalUnit", "displayUnit", "methodSensitive",
                "requiredFacets", "allowedValueShapes", "categories", "parent")
        out = {"key": key, "status": status, **{k: entry[k] for k in keep if k in entry}}
        out["quantityKind"] = qk
        if status == "proposed":
            out["proposedIn"] = entry.get("_file")
        return out

    def walk(self, nodes, parent_path: str, parent: dict | None, in_conditions: bool) -> list[dict]:
        out = []
        if not isinstance(nodes, list):
            return out
        sibling_keys: dict[str, int] = {}
        for raw in nodes:
            if not isinstance(raw, dict):
                continue
            key = raw.get("key") or ""
            sibling_keys[key] = sibling_keys.get(key, 0) + 1
        conditions = next(
            (n for n in nodes if isinstance(n, dict) and n.get("node") == "group" and n.get("key") == CONDITIONS_KEY),
            None,
        )
        for raw in nodes:
            if not isinstance(raw, dict):
                continue
            out.append(self.node(raw, parent_path, sibling_keys, conditions, in_conditions))
        return out

    def node(self, raw: dict, parent_path: str, sibling_keys: dict, conditions: dict | None, in_conditions: bool) -> dict:
        kind = raw.get("node")
        key = raw.get("key") or ""
        many = raw.get("occurrence") == "many"
        segment = (key or "?") + ("[]" if many else "")
        path = f"{parent_path}.{segment}" if parent_path else segment
        node_id = raw.get("id") if isinstance(raw.get("id"), str) else None
        anchor = node_id or f"path:{path}"
        while anchor in self.anchors:
            anchor += "+"
        self.anchors.add(anchor)
        issues: list[list[str]] = []
        if not key:
            issues.append(["error", "node has no key"])
        elif sibling_keys.get(key, 0) > 1:
            issues.append(["error", f"key '{key}' is used by more than one sibling"])
        if node_id:
            if node_id in self.ids:
                issues.append(["error", f"id {node_id} is also used at {self.ids[node_id]}"])
            else:
                self.ids[node_id] = path
        out = {
            "anchor": anchor,
            "id": node_id,
            "key": key,
            "path": path,
            "node": kind,
            "label": raw.get("label"),
            "description": raw.get("description"),
            "occurrence": "many" if many else "one",
            "required": bool(raw.get("required")),
        }
        if raw.get("moduleNodeId"):
            out["moduleNodeId"] = raw["moduleNodeId"]
        if kind == "group":
            self.counts["lists" if many else "groups"] += 1
            children = raw.get("children")
            if not isinstance(children, list):
                issues.append(["error", "group has no children array"])
                children = []
            elif not children:
                issues.append(["warn", "group is empty"])
            if raw.get("fromModule"):
                out["fromModule"] = raw["fromModule"]
                self.modules.add(raw["fromModule"])
            key_field = raw.get("keyField")
            if key_field:
                out["keyField"] = key_field
                child_keys = {c.get("key") for c in children if isinstance(c, dict)}
                if key_field not in child_keys:
                    issues.append(["error", f"keyField '{key_field}' is not a child key"])
                if not many:
                    issues.append(["warn", "keyField is set but the group is not a list (occurrence many)"])
            elif many and not raw.get("moduleNodeId"):
                # a module's own lists are keyless on purpose (e.g. known-gap items); only flag authored ones
                issues.append(["warn", "list has no keyField: rows cannot be aligned across samples"])
            if key == CONDITIONS_KEY:
                out["conditions"] = True
                if many:
                    issues.append(["warn", "a conditions group holds one run's conditions; "
                                           "a varying condition is a separate run, not a list"])
            out["children"] = self.walk(children, path, raw, in_conditions or key == CONDITIONS_KEY)
        elif kind == "measurement":
            self.counts["measurements"] += 1
            measurand_key = raw.get("measurand")
            if not isinstance(measurand_key, str) or not measurand_key:
                issues.append(["error", "measurement has no measurand"])
            else:
                m = self.resolve_measurand(measurand_key, anchor, issues)
                out["measurand"] = m
                role = m.get("role")
                if in_conditions and role and role != "condition":
                    issues.append(["warn", f"'{measurand_key}' has role '{role}' but sits in a conditions group"])
                for facet in m.get("requiredFacets") or []:
                    if not conditions or not has_facet(conditions, facet):
                        issues.append(["warn", f"required facet '{facet}' has no node in a sibling conditions group"])
            series = raw.get("series")
            if isinstance(series, dict):
                out["series"] = {"axisLabel": series.get("axisLabel"), "axisUnit": series.get("axisUnit")}
        elif kind == "field":
            self.counts["fields"] += 1
            field = raw.get("field")
            if not isinstance(field, dict):
                issues.append(["warn", "field node has no field definition"])
                field = {}
            keep = ("type", "unit", "quantityKind", "options", "optionLabels", "registry", "allowMultiple",
                    "poolable", "mandation", "default", "refTargetTypes", "precision")
            out["field"] = {k: field[k] for k in keep if k in field}
            if raw.get("autoFill"):
                out["field"]["autoFill"] = raw["autoFill"]
            qk = self.quantity_kind(field.get("quantityKind"), anchor)
            if qk:
                out["field"]["quantityKind"] = qk
                if qk["status"] == "unknown":
                    issues.append(["warn", f"quantity kind '{qk['id']}' is not in the vocabulary"])
            if field.get("type") == "select" and not field.get("options") and not field.get("registry"):
                issues.append(["warn", "select field without options or registry"])
        else:
            issues.append(["error", f"unknown node type {kind!r}"])
        for severity, _ in issues:
            self.issue_count[severity] += 1
        out["issues"] = issues
        if node_id:
            self.by_id[node_id] = out
        self.by_path.setdefault(path, out)
        return out


def has_facet(group: dict, facet: str) -> bool:
    for child in group.get("children") or []:
        if not isinstance(child, dict):
            continue
        if child.get("key") == facet or child.get("measurand") == facet:
            return True
        if child.get("node") == "group" and has_facet(child, facet):
            return True
    return False


def attach_prior(resolver: Resolver, feedback_path: str | None, schema_key: str) -> dict | None:
    if not feedback_path:
        return None
    data = json.loads(pathlib.Path(feedback_path).expanduser().read_text(encoding="utf-8"))
    if data.get("format") != FEEDBACK_FORMAT:
        sys.exit(f"--feedback: format {data.get('format')!r}, expected {FEEDBACK_FORMAT!r}")
    if data.get("schemaKey") != schema_key:
        print(f"note: prior feedback is for schema {data.get('schemaKey')!r}, this tree is {schema_key!r}",
              file=sys.stderr)
    unmatched = []
    root_items = []
    for item in data.get("items") or []:
        if not isinstance(item, dict):
            continue
        clean = {k: item.get(k) for k in ("nodeId", "path", "key", "verdict", "note", "suggestion")}
        if clean["path"] == "$":
            root_items.append(clean)
            continue
        target = resolver.by_id.get(clean["nodeId"] or "") or resolver.by_path.get(clean["path"] or "")
        if target is None:
            unmatched.append(clean)
        else:
            clean["matchedBy"] = "id" if clean["nodeId"] and clean["nodeId"] == target["id"] else "path"
            target.setdefault("prior", []).append(clean)
    return {
        "version": data.get("version"),
        "exported_at": data.get("exported_at"),
        "count": len(data.get("items") or []),
        "root": root_items,
        "unmatched": unmatched,
    }


def build_payload(tree_doc: dict, args) -> dict:
    if tree_doc.get("format") != TREE_FORMAT:
        print(f"note: tree format {tree_doc.get('format')!r}, expected {TREE_FORMAT!r}", file=sys.stderr)
    if not isinstance(tree_doc.get("tree"), list):
        sys.exit("tree.json: 'tree' must be an array of schema nodes")
    vocab_dir, vocab_source = find_vocab_dir(args.vocab_dir)
    vocab, manifest = load_vocab(vocab_dir)
    proposed, notes = load_proposed(args.proposed)
    for note in notes:
        print(f"note: {note}", file=sys.stderr)
    resolver = Resolver(vocab, proposed)
    nodes = resolver.walk(tree_doc["tree"], "", None, False)
    schema_key = str(tree_doc.get("schemaKey") or "schema")
    prior = attach_prior(resolver, args.feedback, schema_key)

    proposed_list = []
    for registry in REGISTRIES:
        for key, entry in proposed[registry].items():
            clash = key in vocab[registry]
            proposed_list.append({
                "registry": registry,
                "key": key,
                "label": entry.get("label"),
                "definition": entry.get("definition") or entry.get("hint"),
                "file": entry.get("_file"),
                "usedBy": resolver.used_proposed.get(f"{registry}/{key}", []),
                "clash": clash,
            })
    unknown_terms = sorted(resolver.unknown["measurands"]) + [
        f"quantity kind: {q}" for q in sorted(resolver.unknown["quantity_kinds"])
    ]
    return {
        "meta": {
            "schemaKey": schema_key,
            "version": tree_doc.get("version"),
            "label": tree_doc.get("label") or schema_key,
            "description": tree_doc.get("description"),
            "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "vocab": {
            "source": vocab_source,
            **manifest,
            "counts": {r: len(vocab[r]) for r in REGISTRIES},
        },
        "counts": {
            **resolver.counts,
            "modules": len(resolver.modules),
            "proposed": len(proposed_list),
            "unknown": len(unknown_terms),
            "errors": resolver.issue_count["error"],
            "warnings": resolver.issue_count["warn"],
        },
        "modules": sorted(resolver.modules),
        "unknownTerms": unknown_terms,
        "proposed": proposed_list,
        "prior": prior,
        "tree": nodes,
    }


# ── HTML ────────────────────────────────────────────────────────────────────


def render_html(payload: dict) -> str:
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    title = escape(f"{payload['meta']['label']} v{payload['meta']['version']} — schema review")
    return TEMPLATE.replace("__TITLE__", title).replace("__DATA__", data)


def escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root {
  color-scheme: light dark;
  --bg: #f7f7f5; --surface: #ffffff; --surface-2: #f1f1ee; --fg: #1f1f22; --muted: #6a6a70;
  --line: #e2e2dd; --line-strong: #cfcfc8; --accent: #2d5f8b; --focus: #2d5f8b;
  --keep: #2b7a4b; --keep-bg: #e5f2ea; --change: #2d5f8b; --change-bg: #e4edf6;
  --remove: #a8322a; --remove-bg: #f8e6e4; --question: #5b4ca8; --question-bg: #ece9f7;
  --unknown: #a8322a; --unknown-bg: #fbe9e7; --proposed: #8a5a00; --proposed-bg: #fbf0d9;
  --warn: #8a5a00; --chip-bg: #efefeb; --hilite: #fff6d6;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #161618; --surface: #1e1e21; --surface-2: #26262a; --fg: #e8e8e6; --muted: #9c9ca3;
    --line: #313136; --line-strong: #43434a; --accent: #8fb6dc; --focus: #8fb6dc;
    --keep: #7fcf9c; --keep-bg: #1d3226; --change: #8fb6dc; --change-bg: #1d2a38;
    --remove: #f0958c; --remove-bg: #3a2220; --question: #b6aaf0; --question-bg: #2a2640;
    --unknown: #f0958c; --unknown-bg: #3a2220; --proposed: #e8c07a; --proposed-bg: #3a2f17;
    --warn: #e8c07a; --chip-bg: #2a2a2f; --hilite: #3a3420;
  }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--fg);
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
button, input, textarea, select { font: inherit; color: inherit; }
code, .mono { font-family: var(--mono); font-size: 0.88em; }
header.page { padding: 20px 16px 12px; max-width: 1280px; margin: 0 auto; }
header.page h1 { font-size: 1.35rem; margin: 0 0 2px; font-weight: 600; }
.sub { color: var(--muted); font-size: 0.9rem; }
.desc { margin: 8px 0 0; max-width: 75ch; }
.stats { display: flex; flex-wrap: wrap; gap: 6px 18px; margin: 12px 0 0; padding: 0; list-style: none; font-size: 0.9rem; }
.stats b { font-weight: 600; font-variant-numeric: tabular-nums; }
.stats .bad b { color: var(--unknown); } .stats .amb b { color: var(--proposed); }
.toolbar { position: sticky; top: 0; z-index: 5; background: var(--bg); border-bottom: 1px solid var(--line); }
.toolbar .inner { max-width: 1280px; margin: 0 auto; padding: 8px 16px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.toolbar input[type=search] { flex: 1 1 200px; min-width: 0; padding: 6px 10px; border: 1px solid var(--line-strong);
  border-radius: 6px; background: var(--surface); }
.btn { padding: 6px 12px; border: 1px solid var(--line-strong); border-radius: 6px; background: var(--surface); cursor: pointer; white-space: nowrap; }
.btn:hover { background: var(--surface-2); }
.btn.primary { background: var(--accent); border-color: var(--accent); color: var(--bg); font-weight: 600; }
.btn.primary:hover { filter: brightness(1.08); }
.btn.small { padding: 2px 8px; font-size: 0.85rem; }
.seg { display: inline-flex; border: 1px solid var(--line-strong); border-radius: 6px; overflow: hidden; }
.seg button { border: 0; padding: 6px 10px; background: var(--surface); cursor: pointer; }
.seg button + button { border-left: 1px solid var(--line-strong); }
.seg button[aria-pressed=true] { background: var(--surface-2); font-weight: 600; }
:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
main { max-width: 1280px; margin: 0 auto; padding: 12px 16px 64px; display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 20px; align-items: start; }
@media (max-width: 900px) { main { grid-template-columns: minmax(0, 1fr); } aside.side { position: static !important; max-height: none !important; } }
section.tree { min-width: 0; }
ul.nodes { list-style: none; margin: 0; padding: 0; }
ul.nodes ul.nodes { margin-left: 13px; padding-left: 10px; border-left: 1px solid var(--line); }
li.node { margin: 2px 0; }
li.node[hidden] { display: none; }
.row { display: flex; align-items: flex-start; gap: 4px; border-radius: 6px; border-left: 3px solid transparent; }
.row.verdict-keep { border-left-color: var(--keep); } .row.verdict-change { border-left-color: var(--change); }
.row.verdict-remove { border-left-color: var(--remove); } .row.verdict-question { border-left-color: var(--question); }
.row.verdict-note { border-left-color: var(--muted); }
.row.flash { background: var(--hilite); transition: background 1.2s; }
.twisty { flex: 0 0 26px; height: 30px; border: 0; background: none; cursor: pointer; color: var(--muted); padding: 0; }
.twisty::before { content: ""; display: inline-block; width: 7px; height: 7px; border-right: 1.5px solid currentColor;
  border-bottom: 1.5px solid currentColor; transform: rotate(-45deg); transition: transform .12s; }
.twisty[aria-expanded=true]::before { transform: rotate(45deg) translate(-2px, -1px); }
.twisty.leaf { visibility: hidden; }
.head { flex: 1 1 auto; min-width: 0; display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 8px; text-align: left;
  border: 0; background: none; padding: 4px 6px; border-radius: 6px; cursor: pointer; }
.head:hover { background: var(--surface-2); }
.head[aria-expanded=true] { background: var(--surface); box-shadow: 0 0 0 1px var(--line); }
.key { font-family: var(--mono); font-size: 0.9rem; font-weight: 600; overflow-wrap: anywhere; }
.lbl { color: var(--muted); }
.chips { display: inline-flex; flex-wrap: wrap; gap: 4px; }
.chip { display: inline-block; padding: 0 7px; border-radius: 999px; font-size: 0.76rem; line-height: 1.6; background: var(--chip-bg);
  color: var(--muted); white-space: nowrap; }
.chip.type-group, .chip.type-list { color: var(--fg); }
.chip.mod { font-family: var(--mono); }
.chip.unknown { background: var(--unknown-bg); color: var(--unknown); font-weight: 600; }
.chip.proposed { background: var(--proposed-bg); color: var(--proposed); font-weight: 600; }
.chip.err { background: var(--unknown-bg); color: var(--unknown); }
.chip.warn { background: var(--proposed-bg); color: var(--warn); }
.chip.v-keep { background: var(--keep-bg); color: var(--keep); } .chip.v-change { background: var(--change-bg); color: var(--change); }
.chip.v-remove { background: var(--remove-bg); color: var(--remove); } .chip.v-question { background: var(--question-bg); color: var(--question); }
.chip.v-note { color: var(--fg); }
.chip.meas { background: var(--surface-2); color: var(--fg); }
.detail { margin: 4px 0 8px 30px; padding: 12px 14px; background: var(--surface); border: 1px solid var(--line); border-radius: 8px; }
.detail[hidden] { display: none; }
.detail p.d { margin: 0 0 10px; max-width: 75ch; }
dl.kv { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 3px 14px; margin: 0 0 12px; font-size: 0.9rem; }
dl.kv dt { color: var(--muted); }
dl.kv dd { margin: 0; overflow-wrap: anywhere; }
@media (max-width: 520px) { dl.kv { grid-template-columns: minmax(0, 1fr); } dl.kv dd { margin-bottom: 6px; } .detail { margin-left: 6px; } }
details.units summary { cursor: pointer; color: var(--accent); }
.unitlist { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 4px; }
.issues { margin: 0 0 12px; padding: 0; list-style: none; font-size: 0.9rem; }
.issues li { padding: 3px 8px; border-radius: 4px; margin-bottom: 3px; }
.issues li.error { background: var(--unknown-bg); color: var(--unknown); }
.issues li.warn { background: var(--proposed-bg); color: var(--warn); }
.cats { margin: 0; padding-left: 18px; }
fieldset.annot { border: 1px solid var(--line); border-radius: 8px; margin: 0; padding: 10px 12px 12px; }
fieldset.annot legend { padding: 0 4px; font-weight: 600; font-size: 0.9rem; }
.verdicts { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
.verdicts button { border: 1px solid var(--line-strong); background: var(--surface); border-radius: 6px; padding: 4px 10px; cursor: pointer; }
.verdicts button[aria-pressed=true].keep { background: var(--keep-bg); color: var(--keep); border-color: var(--keep); }
.verdicts button[aria-pressed=true].change { background: var(--change-bg); color: var(--change); border-color: var(--change); }
.verdicts button[aria-pressed=true].remove { background: var(--remove-bg); color: var(--remove); border-color: var(--remove); }
.verdicts button[aria-pressed=true].question { background: var(--question-bg); color: var(--question); border-color: var(--question); }
label.ta { display: block; font-size: 0.85rem; color: var(--muted); margin: 6px 0 2px; }
textarea { width: 100%; min-height: 64px; padding: 6px 8px; border: 1px solid var(--line-strong); border-radius: 6px; background: var(--bg); resize: vertical; }
.prior { margin: 0 0 12px; padding: 8px 10px; border: 1px dashed var(--line-strong); border-radius: 6px; font-size: 0.9rem; }
.prior h4 { margin: 0 0 4px; font-size: 0.8rem; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }
.prior p { margin: 2px 0; white-space: pre-wrap; }
aside.side { position: sticky; top: 60px; max-height: calc(100vh - 72px); overflow: auto; display: flex; flex-direction: column; gap: 14px; }
aside.side section { background: var(--surface); border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; }
aside.side h2 { font-size: 0.95rem; margin: 0 0 6px; font-weight: 600; display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
aside.side h2 .count { color: var(--muted); font-weight: 400; font-variant-numeric: tabular-nums; }
ul.list { list-style: none; margin: 0; padding: 0; font-size: 0.88rem; }
ul.list li { padding: 5px 0; border-top: 1px solid var(--line); }
ul.list li:first-child { border-top: 0; }
a.jump { color: var(--accent); text-decoration: none; font-family: var(--mono); font-size: 0.85rem; overflow-wrap: anywhere; cursor: pointer; }
a.jump:hover { text-decoration: underline; }
.excerpt { color: var(--muted); display: block; white-space: pre-wrap; overflow-wrap: anywhere; }
.empty { color: var(--muted); font-size: 0.88rem; margin: 0; }
.jsonbox { max-width: 1280px; margin: 0 auto; padding: 0 16px 12px; }
.jsonbox textarea { min-height: 220px; font-family: var(--mono); font-size: 0.82rem; }
.foot { color: var(--muted); font-size: 0.8rem; }
@media (max-width: 600px) {
  .toolbar { position: static; }
  ul.nodes ul.nodes { margin-left: 9px; padding-left: 6px; }
  .twisty { flex-basis: 22px; }
}
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
</head>
<body>
<header class="page" id="top"></header>
<div class="toolbar"><div class="inner">
  <input type="search" id="q" placeholder="Filter by key, label or measurand" aria-label="Filter nodes">
  <div class="seg" role="group" aria-label="Show">
    <button type="button" data-show="all" aria-pressed="true">All</button>
    <button type="button" data-show="annotated" aria-pressed="false">Annotated</button>
    <button type="button" data-show="flagged" aria-pressed="false">Flagged</button>
  </div>
  <button type="button" class="btn" id="expand">Expand all</button>
  <button type="button" class="btn" id="collapse">Collapse all</button>
  <button type="button" class="btn" id="showjson">Show JSON</button>
  <button type="button" class="btn primary" id="export">Export feedback</button>
</div></div>
<div class="jsonbox" id="jsonbox" hidden>
  <label class="ta" for="jsontext">Feedback JSON (copy it if the download is blocked)</label>
  <textarea id="jsontext" readonly></textarea>
</div>
<main>
  <section class="tree" aria-label="Schema tree"><ul class="nodes" id="tree"></ul></section>
  <aside class="side" id="side" aria-label="Review panel"></aside>
</main>
<script type="application/json" id="schema-data">__DATA__</script>
<script>
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("schema-data").textContent);
  var META = DATA.meta;
  var STORE_KEY = "mining-schema-review:" + META.schemaKey + "@v" + META.version;
  var VERDICTS = ["keep", "change", "remove", "question"];
  var ROOT = { anchor: "$root", id: null, key: null, path: "$", node: "group", label: "Whole schema", root: true, children: DATA.tree };
  var byAnchor = {}, parentOf = {}, order = [], dom = {};
  var drafts = loadDrafts();
  var showMode = "all";

  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) continue;
      if (k === "text") el.textContent = v;
      else if (k === "class") el.className = v;
      else if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    for (var i = 2; i < arguments.length; i++) append(el, arguments[i]);
    return el;
  }
  function append(el, c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) { c.forEach(function (x) { append(el, x); }); return; }
    el.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
  }
  function chip(text, cls, title) { return h("span", { class: "chip " + (cls || ""), title: title }, text); }

  function loadDrafts() {
    try { var raw = window.localStorage.getItem(STORE_KEY); var d = raw ? JSON.parse(raw) : {}; return d && typeof d === "object" ? d : {}; }
    catch (e) { return {}; }
  }
  function saveDrafts() {
    try { window.localStorage.setItem(STORE_KEY, JSON.stringify(drafts)); } catch (e) { /* storage unavailable: keep in memory */ }
  }
  function isAnnotated(d) { return !!(d && (d.verdict || (d.note && d.note.trim()) || (d.suggestion && d.suggestion.trim()))); }

  function index(n, parent) {
    byAnchor[n.anchor] = n; parentOf[n.anchor] = parent ? parent.anchor : null; order.push(n);
    (n.children || []).forEach(function (c) { index(c, n); });
  }
  index(ROOT, null);

  // ── header ──
  function renderHeader() {
    var c = DATA.counts, top = document.getElementById("top");
    var stats = [
      ["groups", c.groups], ["lists", c.lists], ["fields", c.fields], ["measurements", c.measurements],
      ["modules", c.modules], ["proposed terms", c.proposed, c.proposed ? "amb" : ""],
      ["unknown terms", c.unknown, c.unknown ? "bad" : ""], ["errors", c.errors, c.errors ? "bad" : ""],
      ["checks", c.warnings, c.warnings ? "amb" : ""]
    ];
    var v = DATA.vocab, vc = v.counts || {};
    append(top, [
      h("h1", { text: META.label }),
      h("div", { class: "sub" }, h("code", { text: META.schemaKey }), " \u00b7 version " + META.version),
      META.description ? h("p", { class: "desc", text: META.description }) : null,
      h("ul", { class: "stats" }, stats.map(function (s) { return h("li", { class: s[2] || "" }, h("b", { text: String(s[1]) }), " " + s[0]); })),
      h("p", { class: "foot" }, "Vocabulary: " + (vc.measurands || 0) + " measurands, " + (vc.quantity_kinds || 0) + " quantity kinds, " +
        (vc.methods || 0) + " methods" + (v.commit_date ? " (snapshot " + v.commit_date + ")" : "") +
        (v.source !== "bundled" ? ", " + v.source : "") + ". Page generated " + META.generated_at +
        ". Drafts are kept in this browser only until you export.")
    ]);
  }

  // ── tree ──
  function typeChip(n) {
    if (n.node === "group") return chip(n.occurrence === "many" ? "list" : (n.conditions ? "conditions" : "group"), "type-" + (n.occurrence === "many" ? "list" : "group"));
    if (n.node === "measurement") return chip("measurement", "type-meas");
    if (n.node === "field") return chip("field" + (n.field && n.field.type ? " \u00b7 " + n.field.type : ""), "type-field");
    return chip(String(n.node), "err");
  }
  function measurandChip(m) {
    if (!m) return null;
    if (m.status === "unknown") return chip("unknown: " + m.key, "unknown", "Not in the vocabulary or the proposed terms");
    var unit = m.canonicalUnit ? " \u00b7 " + m.canonicalUnit : "";
    return chip((m.label || m.key) + unit, m.status === "proposed" ? "proposed" : "meas", m.definition || "");
  }
  function issueChip(n) {
    var e = 0, w = 0;
    (n.issues || []).forEach(function (i) { if (i[0] === "error") e++; else w++; });
    if (e) return chip(e + (e === 1 ? " error" : " errors"), "err");
    if (w) return chip(w + (w === 1 ? " check" : " checks"), "warn");
    return null;
  }
  function verdictChip(d) {
    if (!isAnnotated(d)) return null;
    return chip(d.verdict || "note", "v-" + (d.verdict || "note"));
  }

  function renderNode(n) {
    var isGroup = n.node === "group";
    var detailId = "d-" + order.indexOf(n);
    var twisty = h("button", { type: "button", class: "twisty" + (isGroup ? "" : " leaf"), "aria-label": isGroup ? "Toggle children of " + n.key : null,
      "aria-expanded": isGroup ? "true" : null, tabindex: isGroup ? null : "-1" });
    var chipsEl = h("span", { class: "chips" });
    var head = h("button", { type: "button", class: "head", "aria-expanded": "false", "aria-controls": detailId },
      h("span", { class: "key", text: n.key || "(no key)" }), n.label ? h("span", { class: "lbl", text: n.label }) : null, chipsEl);
    var row = h("div", { class: "row" }, twisty, head);
    var detail = h("div", { class: "detail", id: detailId, hidden: true });
    var li = h("li", { class: "node", "data-anchor": n.anchor }, row, detail);
    var kids = null;
    if (isGroup) {
      kids = h("ul", { class: "nodes" });
      n.children.forEach(function (c) { kids.appendChild(renderNode(c)); });
      li.appendChild(kids);
      twisty.addEventListener("click", function () { setOpen(n.anchor, twisty.getAttribute("aria-expanded") !== "true"); });
    }
    head.addEventListener("click", function () { toggleDetail(n.anchor); });
    dom[n.anchor] = { li: li, row: row, head: head, chips: chipsEl, detail: detail, kids: kids, twisty: twisty, built: false };
    refreshChips(n);
    return li;
  }

  function refreshChips(n) {
    var d = dom[n.anchor]; if (!d) return;
    d.chips.textContent = "";
    var dr = drafts[n.anchor];
    if (n.root) {
      append(d.chips, [chip("schema-level note"), DATA.prior && DATA.prior.root.length ? chip("prior round") : null, verdictChip(dr)]);
      d.row.className = "row" + (isAnnotated(dr) ? " verdict-" + (dr.verdict || "note") : "");
      return;
    }
    append(d.chips, [
      typeChip(n),
      n.node === "measurement" ? measurandChip(n.measurand) : null,
      n.series ? chip("series: " + (n.series.axisLabel || "?") + (n.series.axisUnit ? " / " + n.series.axisUnit : "")) : null,
      n.node !== "group" && n.occurrence === "many" ? chip("list") : null,
      n.required ? chip("required") : null,
      n.keyField ? chip("key: " + n.keyField) : null,
      n.fromModule ? chip("module " + n.fromModule, "mod") : null,
      issueChip(n),
      n.prior && n.prior.length ? chip("prior round", "", "Annotated in the previous round") : null,
      verdictChip(dr)
    ]);
    d.row.className = "row" + (isAnnotated(dr) ? " verdict-" + (dr.verdict || "note") : "");
  }

  function setOpen(anchor, open) {
    var d = dom[anchor]; if (!d || !d.kids) return;
    d.kids.hidden = !open; d.twisty.setAttribute("aria-expanded", open ? "true" : "false");
  }
  function toggleDetail(anchor, force) {
    var d = dom[anchor];
    var open = force === undefined ? d.detail.hidden : force;
    if (open && !d.built) { buildDetail(byAnchor[anchor], d.detail); d.built = true; }
    d.detail.hidden = !open; d.head.setAttribute("aria-expanded", open ? "true" : "false");
  }

  function kv(pairs) {
    var dl = h("dl", { class: "kv" });
    pairs.forEach(function (p) { if (p && p[1] !== null && p[1] !== undefined && p[1] !== "") { dl.appendChild(h("dt", { text: p[0] })); dl.appendChild(h("dd", null, p[1])); } });
    return dl.childNodes.length ? dl : null;
  }
  function yesno(v) { return v ? "yes" : "no"; }
  function qkBlock(qk) {
    if (!qk) return null;
    if (qk.status === "categorical") return "categorical";
    if (qk.status === "unknown") return h("span", null, h("code", { text: qk.id }), " ", chip("unknown", "unknown"));
    return h("span", null, h("code", { text: qk.id }), qk.domain ? " (" + qk.domain + ")" : "", qk.status === "proposed" ? [" ", chip("proposed", "proposed")] : null,
      qk.hint ? h("span", { class: "excerpt", text: qk.hint }) : null);
  }
  function unitsBlock(qk) {
    if (!qk || !qk.units || !qk.units.length) return null;
    return h("details", { class: "units" }, h("summary", { text: qk.units.length + " accepted units" }),
      h("div", { class: "unitlist" }, qk.units.map(function (u) { return chip(u, "mono"); })));
  }

  function nodeFacts(n) {
    var out = [];
    if (n.description) out.push(h("p", { class: "d", text: n.description }));
    var common = [["path", h("code", { text: n.path })], ["node id", n.id ? h("code", { text: n.id }) : "none"],
      ["occurrence", n.occurrence === "many" ? "many (list)" : "one"], ["required", yesno(n.required)]];
    if (n.moduleNodeId) common.push(["module node", h("code", { text: n.moduleNodeId })]);
    if (n.node === "group") {
      common.push(["children", String(n.children.length)]);
      if (n.keyField) common.push(["key field", h("code", { text: n.keyField })]);
      if (n.fromModule) common.push(["module", h("code", { text: n.fromModule })]);
    }
    if (n.node === "field" && n.field) {
      var f = n.field;
      common.push(["type", f.type || "?"]);
      if (f.unit) common.push(["unit", h("code", { text: f.unit })]);
      if (f.quantityKind) common.push(["quantity kind", qkBlock(f.quantityKind)]);
      if (f.options) common.push(["options", h("span", { class: "unitlist" }, f.options.map(function (o) {
        return chip(f.optionLabels && f.optionLabels[o] ? o + " \u2014 " + f.optionLabels[o] : o, "mono"); }))]);
      if (f.registry) common.push(["values from", "registry " + f.registry]);
      if (f.allowMultiple) common.push(["multiple", "yes"]);
      if (f.poolable) common.push(["poolable facet", "yes"]);
      if (f.mandation) common.push(["mandation", f.mandation]);
      if (f.autoFill) common.push(["auto-fill", f.autoFill]);
      if (f.refTargetTypes) common.push(["refers to", f.refTargetTypes.join(", ")]);
      if (f.default !== undefined) common.push(["default", JSON.stringify(f.default)]);
    }
    if (n.series) common.push(["series axis", (n.series.axisLabel || "?") + (n.series.axisUnit ? " (" + n.series.axisUnit + ")" : "")]);
    out.push(kv(common));
    if (n.node === "measurement" && n.measurand) {
      var m = n.measurand;
      out.push(h("h4", { class: "sr", text: "Measurand" }));
      if (m.status === "unknown") {
        out.push(kv([["measurand", h("span", null, h("code", { text: m.key }), " ", chip("unknown", "unknown"))]]));
      } else {
        out.push(kv([
          ["measurand", h("span", null, h("b", { text: m.label || m.key }), " ", h("code", { text: m.key }), " ",
            chip(m.status, m.status === "proposed" ? "proposed" : ""))],
          ["definition", m.definition],
          ["role", m.role],
          ["quantity kind", qkBlock(m.quantityKind)],
          ["canonical unit", m.canonicalUnit ? h("code", { text: m.canonicalUnit }) : null],
          ["display unit", m.displayUnit ? h("code", { text: m.displayUnit }) : null],
          ["accepted units", unitsBlock(m.quantityKind)],
          ["method-sensitive", m.methodSensitive === undefined ? null : yesno(m.methodSensitive)],
          ["required facets", m.requiredFacets && m.requiredFacets.length ? m.requiredFacets.join(", ") : null],
          ["value shapes", m.allowedValueShapes && m.allowedValueShapes.length ? m.allowedValueShapes.join(", ") : null],
          ["aliases", m.aliases && m.aliases.length ? m.aliases.join(", ") : null],
          ["parent", m.parent],
          ["proposed in", m.proposedIn],
          ["categories", m.categories && m.categories.length ? h("ul", { class: "cats" }, m.categories.map(function (c) {
            return h("li", null, h("code", { text: c.value }), c.aliases && c.aliases.length ? " \u2014 " + c.aliases.join(", ") : "");
          })) : null]
        ]));
      }
    }
    if (n.issues && n.issues.length) out.push(h("ul", { class: "issues" }, n.issues.map(function (i) { return h("li", { class: i[0], text: i[1] }); })));
    return out;
  }

  function priorBlock(items, label) {
    if (!items || !items.length) return null;
    return h("div", { class: "prior" }, h("h4", { text: label }), items.map(function (p) {
      return h("div", null, chip(p.verdict || "note", "v-" + (p.verdict || "note")), p.matchedBy === "path" ? " (matched by path)" : "",
        p.note ? h("p", { text: p.note }) : null, p.suggestion ? h("p", { text: "Suggested child: " + p.suggestion }) : null);
    }));
  }

  function buildDetail(n, el) {
    if (!n.root) append(el, nodeFacts(n));
    var priorLabel = "Prior round" + (DATA.prior && DATA.prior.version !== undefined ? " (v" + DATA.prior.version + ")" : "") + ", read-only";
    append(el, priorBlock(n.root ? (DATA.prior && DATA.prior.root) : n.prior, priorLabel));
    var d = drafts[n.anchor] || {};
    var uid = order.indexOf(n);
    var vbtns = VERDICTS.map(function (v) {
      return h("button", { type: "button", class: v, "aria-pressed": d.verdict === v ? "true" : "false", "data-v": v, text: v });
    });
    var note = h("textarea", { id: "note-" + uid });
    note.value = d.note || "";
    var sugg = null;
    if (n.node === "group") { sugg = h("textarea", { id: "sugg-" + uid, placeholder: "e.g. key bet_c_constant, measurement of ..., one per sample" }); sugg.value = d.suggestion || ""; }
    var clear = h("button", { type: "button", class: "btn small", text: "Clear" });
    var fs = h("fieldset", { class: "annot" }, h("legend", { text: n.root ? "Comment on the whole schema" : "Your review" }),
      h("div", { class: "verdicts", role: "group", "aria-label": "Verdict" }, vbtns),
      h("label", { class: "ta", for: "note-" + uid, text: "Note" }), note,
      sugg ? [h("label", { class: "ta", for: "sugg-" + uid, text: "Suggest a child to add" }), sugg] : null,
      h("div", { style: "margin-top:8px" }, clear));
    el.appendChild(fs);
    function update(patch) {
      var cur = Object.assign({}, drafts[n.anchor] || {}, patch, { t: new Date().toISOString() });
      if (isAnnotated(cur)) drafts[n.anchor] = cur; else delete drafts[n.anchor];
      saveDrafts(); refreshChips(n); renderSide();
    }
    vbtns.forEach(function (b) {
      b.addEventListener("click", function () {
        var v = b.getAttribute("data-v"), cur = (drafts[n.anchor] || {}).verdict;
        var next = cur === v ? null : v;
        vbtns.forEach(function (o) { o.setAttribute("aria-pressed", o.getAttribute("data-v") === next ? "true" : "false"); });
        update({ verdict: next });
      });
    });
    note.addEventListener("input", function () { update({ note: note.value }); });
    if (sugg) sugg.addEventListener("input", function () { update({ suggestion: sugg.value }); });
    clear.addEventListener("click", function () {
      note.value = ""; if (sugg) sugg.value = "";
      vbtns.forEach(function (o) { o.setAttribute("aria-pressed", "false"); });
      delete drafts[n.anchor]; saveDrafts(); refreshChips(n); renderSide();
    });
  }

  function jumpTo(anchor) {
    var n = byAnchor[anchor]; if (!n) return;
    if (!dom[anchor]) { anchor = "$root"; }
    var p = parentOf[anchor];
    while (p) { setOpen(p, true); if (dom[p]) dom[p].li.hidden = false; p = parentOf[p]; }
    dom[anchor].li.hidden = false;
    toggleDetail(anchor, true);
    var row = dom[anchor].row;
    row.scrollIntoView({ block: "center", behavior: "smooth" });
    row.classList.add("flash"); setTimeout(function () { row.classList.remove("flash"); }, 1400);
    dom[anchor].head.focus({ preventScroll: true });
  }
  function jumpLink(anchor, text) {
    return h("a", { class: "jump", href: "#", text: text, onclick: function (e) { e.preventDefault(); jumpTo(anchor); } });
  }

  // ── side panel ──
  function sideSection(title, count, body) {
    return h("section", null, h("h2", null, title, count === null ? null : h("span", { class: "count", text: String(count) })), body);
  }
  function renderSide() {
    var side = document.getElementById("side"); side.textContent = "";
    var annotated = order.filter(function (n) { return isAnnotated(drafts[n.anchor]); });
    var orphans = Object.keys(drafts).filter(function (a) { return !byAnchor[a]; });
    side.appendChild(sideSection("Your annotations", annotated.length, annotated.length ? h("ul", { class: "list" }, annotated.map(function (n) {
      var d = drafts[n.anchor];
      return h("li", null, chip(d.verdict || "note", "v-" + (d.verdict || "note")), " ", jumpLink(n.anchor, n.root ? "whole schema" : n.path),
        d.note ? h("span", { class: "excerpt", text: d.note.length > 140 ? d.note.slice(0, 140) + "\u2026" : d.note }) : null,
        d.suggestion ? h("span", { class: "excerpt", text: "+ child: " + d.suggestion }) : null);
    })) : h("p", { class: "empty", text: "None yet. Open a node to give a verdict or a note." })));
    if (orphans.length) {
      side.appendChild(sideSection("Drafts for nodes not in this tree", orphans.length, [
        h("p", { class: "empty", text: "Saved earlier for nodes this version no longer has. They are not exported." }),
        h("button", { type: "button", class: "btn small", text: "Discard them", onclick: function () { orphans.forEach(function (a) { delete drafts[a]; }); saveDrafts(); renderSide(); } })
      ]));
    }
    var flagged = order.filter(function (n) { return n.issues && n.issues.length; });
    side.appendChild(sideSection("Checks", flagged.reduce(function (s, n) { return s + n.issues.length; }, 0), flagged.length ? h("ul", { class: "list" }, flagged.map(function (n) {
      return h("li", null, jumpLink(n.anchor, n.path), n.issues.map(function (i) { return h("span", { class: "excerpt", text: (i[0] === "error" ? "Error: " : "Check: ") + i[1] }); }));
    })) : h("p", { class: "empty", text: "No structural or vocabulary problems found." })));
    if (DATA.unknownTerms.length) {
      side.appendChild(sideSection("Unknown terms", DATA.unknownTerms.length, h("ul", { class: "list" }, DATA.unknownTerms.map(function (t) {
        var users = order.filter(function (n) { return n.measurand && n.measurand.status === "unknown" && n.measurand.key === t; });
        return h("li", null, chip(t, "unknown"), " ", users.map(function (u) { return [jumpLink(u.anchor, u.path), " "]; }));
      }))));
    }
    if (DATA.proposed.length) {
      side.appendChild(sideSection("Proposed terms", DATA.proposed.length, h("ul", { class: "list" }, DATA.proposed.map(function (p) {
        return h("li", null, chip(p.registry.replace(/_/g, " ").replace(/s$/, ""), "proposed"), " ", h("code", { text: p.key }), p.label ? " \u2014 " + p.label : "",
          p.clash ? h("span", { class: "excerpt", text: "Already in the vocabulary: the existing term wins." }) : null,
          p.definition ? h("span", { class: "excerpt", text: p.definition }) : null,
          p.usedBy.length ? h("span", { class: "excerpt" }, "used by ", p.usedBy.map(function (a) { return [jumpLink(a, byAnchor[a] ? byAnchor[a].path : a), " "]; })) :
            h("span", { class: "excerpt", text: "not used in this tree" }));
      }))));
    }
    if (DATA.prior) {
      var pr = DATA.prior;
      side.appendChild(sideSection("Prior round" + (pr.version !== undefined && pr.version !== null ? " (v" + pr.version + ")" : ""), pr.count, [
        h("p", { class: "empty", text: "Exported " + (pr.exported_at || "?") + ". Shown read-only inside each node." }),
        pr.unmatched.length ? h("div", null, h("p", { class: "empty", text: pr.unmatched.length + " item(s) no longer match a node (id and path both gone):" }),
          h("ul", { class: "list" }, pr.unmatched.map(function (p) {
            return h("li", null, chip(p.verdict || "note", "v-" + (p.verdict || "note")), " ", h("code", { text: p.path || p.key || "?" }),
              p.note ? h("span", { class: "excerpt", text: p.note }) : null);
          }))) : null
      ]));
    }
  }

  // ── filter ──
  function nodeMatches(n, q) {
    if (!q) return true;
    var hay = [n.key, n.label, n.path, n.measurand && n.measurand.key, n.measurand && n.measurand.label, n.fromModule].join(" ").toLowerCase();
    return hay.indexOf(q) >= 0;
  }
  function modeMatches(n) {
    if (showMode === "annotated") return isAnnotated(drafts[n.anchor]) || !!(n.prior && n.prior.length);
    if (showMode === "flagged") return !!(n.issues && n.issues.length) || (n.measurand && n.measurand.status !== "known");
    return true;
  }
  function applyFilter() {
    var q = document.getElementById("q").value.trim().toLowerCase();
    var active = !!q || showMode !== "all";
    function visit(n) {
      var self = nodeMatches(n, q) && modeMatches(n);
      var anyKid = false;
      (n.children || []).forEach(function (c) { if (visit(c)) anyKid = true; });
      var show = !active || self || anyKid;
      if (dom[n.anchor]) {
        dom[n.anchor].li.hidden = !show;
        if (active && anyKid) setOpen(n.anchor, true);
      }
      return show;
    }
    DATA.tree.forEach(visit);
  }

  // ── export ──
  function buildFeedback() {
    var items = [];
    order.forEach(function (n) {
      var d = drafts[n.anchor];
      if (!isAnnotated(d)) return;
      var item = { nodeId: n.id || null, path: n.path, key: n.key || null, verdict: d.verdict || null, note: (d.note || "").trim() };
      if (n.node === "group" && d.suggestion && d.suggestion.trim()) item.suggestion = d.suggestion.trim();
      items.push(item);
    });
    return { format: "mining-schema-feedback/1", schemaKey: META.schemaKey, version: META.version,
      exported_at: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"), items: items };
  }
  function feedbackName() { return META.schemaKey + "-v" + META.version + ".feedback.json"; }
  function doExport() {
    var text = JSON.stringify(buildFeedback(), null, 2) + "\n";
    document.getElementById("jsontext").value = text;
    try {
      var url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
      var a = h("a", { href: url, download: feedbackName() });
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 0);
    } catch (e) { document.getElementById("jsonbox").hidden = false; }
  }

  // ── wire up ──
  renderHeader();
  var treeEl = document.getElementById("tree");
  var rootLi = renderNode(ROOT);
  treeEl.appendChild(rootLi);
  dom.$root.head.querySelector(".key").textContent = "(whole schema)";
  dom.$root.twisty.className = "twisty leaf"; dom.$root.twisty.removeAttribute("aria-label");
  // top-level nodes appear flat under the root, without extra indentation
  var rootKids = dom.$root.kids; rootKids.style.marginLeft = "0"; rootKids.style.paddingLeft = "0"; rootKids.style.borderLeft = "0";
  // groups deeper than three levels start collapsed
  order.forEach(function (n) { var depth = n.path === "$" ? 0 : n.path.split(".").length; if (n.node === "group" && depth >= 4) setOpen(n.anchor, false); });
  renderSide();

  document.getElementById("q").addEventListener("input", applyFilter);
  Array.prototype.forEach.call(document.querySelectorAll("[data-show]"), function (b) {
    b.addEventListener("click", function () {
      showMode = b.getAttribute("data-show");
      document.querySelectorAll("[data-show]").forEach(function (o) { o.setAttribute("aria-pressed", o === b ? "true" : "false"); });
      applyFilter();
    });
  });
  document.getElementById("expand").addEventListener("click", function () { order.forEach(function (n) { if (n.node === "group" && !n.root) setOpen(n.anchor, true); }); });
  document.getElementById("collapse").addEventListener("click", function () { order.forEach(function (n) { if (n.node === "group" && !n.root) setOpen(n.anchor, false); }); });
  document.getElementById("export").addEventListener("click", doExport);
  document.getElementById("showjson").addEventListener("click", function () {
    var box = document.getElementById("jsonbox"), show = box.hidden;
    if (show) document.getElementById("jsontext").value = JSON.stringify(buildFeedback(), null, 2) + "\n";
    box.hidden = !show; this.textContent = show ? "Hide JSON" : "Show JSON";
  });
  window.schemaReview = { buildFeedback: buildFeedback, feedbackName: feedbackName, jumpTo: jumpTo, storageKey: STORE_KEY };
})();
</script>
</body>
</html>
"""


# ── CLI ─────────────────────────────────────────────────────────────────────


def default_output(tree_path: pathlib.Path) -> pathlib.Path:
    name = tree_path.name
    for suffix in (".tree.json", ".json"):
        if name.endswith(suffix):
            return tree_path.with_name(name[: -len(suffix)] + ".review.html")
    return tree_path.with_name(name + ".review.html")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render a mining-schema tree as a self-contained HTML review page.")
    parser.add_argument("tree", help="tree JSON (format mining-schema-tree/1)")
    parser.add_argument("-o", "--output", help="output HTML (default: <tree>.review.html)")
    parser.add_argument("--vocab-dir", help="vocabulary folder (default: $PAPER_MINER_VOCAB or the bundled one)")
    parser.add_argument("--proposed", help="folder of proposed-term JSON files")
    parser.add_argument("--feedback", help="previous feedback export, shown as the prior round")
    args = parser.parse_args(argv)

    tree_path = pathlib.Path(args.tree).expanduser()
    try:
        tree_doc = json.loads(tree_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        sys.exit(f"cannot read tree: {err}")
    if not isinstance(tree_doc, dict):
        sys.exit("tree.json: expected a JSON object")
    payload = build_payload(tree_doc, args)
    out = pathlib.Path(args.output).expanduser() if args.output else default_output(tree_path)
    out.write_text(render_html(payload), encoding="utf-8")

    c = payload["counts"]
    meta = payload["meta"]
    print(f"{meta['schemaKey']} v{meta['version']}: {c['groups']} groups, {c['lists']} lists, {c['fields']} fields, "
          f"{c['measurements']} measurements, {c['modules']} modules, {c['proposed']} proposed, "
          f"{c['unknown']} unknown terms, {c['errors']} errors, {c['warnings']} checks")
    for term in payload["unknownTerms"]:
        print(f"  unknown: {term}")

    def print_issues(nodes):
        for n in nodes:
            for severity, message in n["issues"]:
                print(f"  {severity}: {n['path']}: {message}")
            print_issues(n.get("children") or [])

    print_issues(payload["tree"])
    if payload["prior"]:
        p = payload["prior"]
        print(f"  prior round: {p['count']} items, {len(p['unmatched'])} no longer match a node")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
