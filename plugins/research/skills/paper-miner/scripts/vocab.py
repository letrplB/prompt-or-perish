#!/usr/bin/env python3
"""The measurement vocabulary: measurands, methods, steps, component roles, quantity kinds.

Search order for the vocabulary folder: `--vocab-dir`, then the environment
variable PAPER_MINER_VOCAB, then the snapshot bundled with the skill
(`vocabulary/`). A mining project's own proposals (`schema/proposed/*.json`) are
merged on top with `--proposed DIR`; every proposed term carries
`"proposed": true`, and a proposal that repeats a known key is an error.

    python scripts/vocab.py check
    python scripts/vocab.py show measurand pore_diameter
    python scripts/vocab.py show method bjh_desorption      # with its parent chain
    python scripts/vocab.py units specific_surface_area
    python scripts/vocab.py convert 0.85 cm3/g mL/g specific_pore_volume

The format is described in references/vocabulary.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
BUNDLED = SKILL_DIR / "vocabulary"
ENV_VAR = "PAPER_MINER_VOCAB"
FORMAT = "measurement-vocabulary/1"

# registry name -> (file stem, id key)
REGISTRIES = {
    "measurands": "key",
    "methods": "key",
    "steps": "key",
    "component_roles": "key",
    "quantity_kinds": "id",
}
ALIASES = {
    "measurand": "measurands", "method": "methods", "step": "steps",
    "component_role": "component_roles", "role": "component_roles",
    "quantity_kind": "quantity_kinds", "kind": "quantity_kinds",
}

# The platform's unit-token fold: spellings fold onto one key, synonyms never do.
# Case is semantic (mV != mv) and is kept.
SUPERSCRIPTS = {"²": "2", "³": "3", "¹": "1", "⁰": "0", "⁴": "4", "⁵": "5", "⁶": "6",
                "⁷": "7", "⁸": "8", "⁹": "9", "⁻": "-", "⁺": "+"}
SYMBOL_SPELLINGS = {"°": "deg", "Å": "Ang", "Å": "Ang", "Ω": "ohm", "Ω": "ohm",
                    "·": ".", "⋅": ".", "−": "-"}


def normalize_unit_token(unit: str) -> str:
    out = []
    for ch in unit.strip():
        if ch == "^":
            continue
        if ch in ("µ", "μ"):
            out.append("u")
            continue
        out.append(SUPERSCRIPTS.get(ch) or SYMBOL_SPELLINGS.get(ch) or ch)
    return "".join(out)


def factor_offset(conversion) -> tuple[float, float]:
    if isinstance(conversion, dict):
        return float(conversion["factor"]), float(conversion.get("offset", 0.0))
    return float(conversion), 0.0


def resolve_vocab_dir(vocab_dir: str | os.PathLike | None = None) -> Path:
    for candidate in (vocab_dir, os.environ.get(ENV_VAR)):
        if candidate:
            path = Path(candidate).expanduser()
            if not (path / "manifest.json").is_file():
                raise FileNotFoundError(f"{path}: no manifest.json; not a vocabulary folder")
            return path
    return BUNDLED


class Vocabulary:
    def __init__(self, directory: Path, tables: dict[str, dict[str, dict]], manifest: dict,
                 proposal_files: list[Path]):
        self.directory = directory
        self.tables = tables
        self.manifest = manifest
        self.proposal_files = proposal_files
        self._folded: dict[str, dict[str, object]] = {}
        self._unit_kinds: dict[str, set[str]] | None = None

    # ── lookups ──
    def get(self, registry: str, key: str) -> dict | None:
        return self.tables[ALIASES.get(registry, registry)].get(key)

    def require(self, registry: str, key: str) -> dict:
        term = self.get(registry, key)
        if term is None:
            raise KeyError(f"unknown {ALIASES.get(registry, registry)[:-1]} {key!r}")
        return term

    def is_proposed(self, registry: str, key: str) -> bool:
        term = self.get(registry, key)
        return bool(term and term.get("proposed"))

    def measurand(self, key: str) -> dict | None:
        return self.get("measurands", key)

    def method(self, key: str) -> dict | None:
        return self.get("methods", key)

    def step(self, key: str) -> dict | None:
        return self.get("steps", key)

    def component_role(self, key: str) -> dict | None:
        return self.get("component_roles", key)

    def quantity_kind(self, kind_id: str) -> dict | None:
        return self.get("quantity_kinds", kind_id)

    def unit_kind(self, measurand: str) -> dict | None:
        """The quantity kind a measurand's values are expressed in."""
        term = self.measurand(measurand)
        return self.quantity_kind(term["quantityKind"]) if term else None

    def parent_chain(self, registry: str, key: str) -> list[str]:
        """[key, parent, grandparent, ...] for a hierarchical registry (methods, steps, measurands)."""
        chain, seen = [], set()
        while key and key not in seen:
            seen.add(key)
            chain.append(key)
            term = self.get(registry, key)
            key = term.get("parent") if term else None
        return chain

    def method_chain(self, key: str) -> list[str]:
        return self.parent_chain("methods", key)

    def method_required_facets(self, method: str) -> list[str]:
        """Conditions a method family requires (a gas physisorption evaluation needs the adsorptive)."""
        out: list[str] = []
        for key in self.method_chain(method):
            for facet in (self.method(key) or {}).get("methodRequiredFacets") or []:
                if facet not in out:
                    out.append(facet)
        return out

    def find(self, registry: str, text: str, exact: bool = False) -> list[str]:
        """Keys whose key, label or alias equals `text`, then those containing it (case-insensitive)."""
        needle = text.strip().lower()
        hits, partial = [], []
        for key, term in self.tables[ALIASES.get(registry, registry)].items():
            names = [str(n).lower() for n in [key, term.get("label", ""), *(term.get("aliases") or [])]]
            if needle in names:
                hits.append(key)
            elif not exact and any(needle in n for n in names):
                partial.append(key)
        return hits + partial

    # ── units ──
    def folded_units(self, kind_id: str) -> dict[str, object]:
        if kind_id not in self._folded:
            kind = self.quantity_kind(kind_id) or {}
            folded: dict[str, object] = {}
            for unit, conv in (kind.get("units") or {}).items():
                folded[normalize_unit_token(unit)] = conv
            self._folded[kind_id] = folded
        return self._folded[kind_id]

    def kinds_for_unit(self, unit: str) -> list[str]:
        if self._unit_kinds is None:
            self._unit_kinds = {}
            for kind_id in self.tables["quantity_kinds"]:
                for token in self.folded_units(kind_id):
                    self._unit_kinds.setdefault(token, set()).add(kind_id)
        token = normalize_unit_token(unit)
        return sorted(self._unit_kinds.get(token, ())) if token else []

    def unit_fits(self, unit: str, kind_id: str) -> bool:
        """The platform's unit rule: polymorphic kinds take any unit, categorical ones none."""
        kind = self.quantity_kind(kind_id) or {}
        if kind.get("polymorphic"):
            return True
        if kind.get("categorical"):
            return False
        return kind_id in self.kinds_for_unit(unit)

    def to_pivot(self, value: float, unit: str, kind_id: str) -> float:
        conv = self.folded_units(kind_id).get(normalize_unit_token(unit))
        if conv is None:
            raise KeyError(f"{unit!r} is not a unit of {kind_id}")
        factor, offset = factor_offset(conv)
        return value * factor + offset

    def convert(self, value: float, unit: str, to: str, kind_id: str) -> float:
        conv = self.folded_units(kind_id).get(normalize_unit_token(to))
        if conv is None:
            raise KeyError(f"{to!r} is not a unit of {kind_id}")
        factor, offset = factor_offset(conv)
        return (self.to_pivot(value, unit, kind_id) - offset) / factor

    # ── integrity ──
    def check(self) -> list[str]:
        """Manifest drift of the base snapshot: counts and sha256 per file."""
        problems = []
        if self.manifest.get("format") != FORMAT:
            problems.append(f"manifest format {self.manifest.get('format')!r}, expected {FORMAT!r}")
        for name, entry in (self.manifest.get("files") or {}).items():
            path = self.directory / name
            if not path.is_file():
                problems.append(f"{name}: missing")
                continue
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            count = len(json.loads(data))
            if digest != entry.get("sha256"):
                problems.append(f"{name}: sha256 {digest[:12]}… differs from the manifest; re-import, never hand-edit")
            if count != entry.get("count"):
                problems.append(f"{name}: {count} entries, the manifest says {entry.get('count')}")
        for registry in REGISTRIES:
            if f"{registry}.json" not in (self.manifest.get("files") or {}):
                problems.append(f"{registry}.json: not in the manifest")
        return problems


def _read_proposals(dirs: list[Path]) -> tuple[dict[str, list[dict]], list[Path]]:
    merged: dict[str, list[dict]] = {}
    files: list[Path] = []
    for directory in dirs:
        paths = [directory] if directory.is_file() else sorted(directory.glob("*.json"))
        for path in paths:
            files.append(path)
            content = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(content, dict):
                raise ValueError(f"{path}: a proposals file is an object of registry -> [terms]")
            for name, terms in content.items():
                registry = ALIASES.get(name, name)
                if registry not in REGISTRIES:
                    raise ValueError(f"{path}: unknown registry {name!r}")
                for term in terms:
                    merged.setdefault(registry, []).append({**term, "_file": path.name})
    return merged, files


def load(vocab_dir=None, proposed=None) -> Vocabulary:
    directory = resolve_vocab_dir(vocab_dir)
    proposal_dirs = [Path(p) for p in (proposed if isinstance(proposed, (list, tuple)) else [proposed]) if p]
    proposals, files = _read_proposals(proposal_dirs)
    tables: dict[str, dict[str, dict]] = {}
    for registry, id_key in REGISTRIES.items():
        rows = json.loads((directory / f"{registry}.json").read_text(encoding="utf-8"))
        table = {row[id_key]: row for row in rows}
        for term in proposals.get(registry, []):
            key = term.get(id_key)
            source = term.pop("_file")
            if not key:
                raise ValueError(f"{source}: a proposed {registry} term has no {id_key!r}")
            if key in table:
                if table[key].get("proposed"):
                    raise ValueError(f"{source}: {registry} term {key!r} is proposed twice")
                raise ValueError(f"{source}: proposed {registry} term {key!r} is already known; delete the proposal")
            table[key] = {**term, "proposed": True}
        tables[registry] = table
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    return Vocabulary(directory, tables, manifest, files)


def add_vocab_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--vocab-dir", help=f"vocabulary folder (default: ${ENV_VAR}, then the bundled snapshot)")
    parser.add_argument("--proposed", action="append", default=[],
                        help="folder (or file) of proposed terms to merge; repeatable")


def from_args(args) -> Vocabulary:
    return load(args.vocab_dir, args.proposed)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    add_vocab_args(common)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", parents=[common], help="verify manifest counts and sha256; validate proposals")
    show = sub.add_parser("show", parents=[common], help="print one term")
    show.add_argument("registry")
    show.add_argument("key")
    find = sub.add_parser("find", parents=[common], help="keys whose key, label or alias matches")
    find.add_argument("registry")
    find.add_argument("text")
    units = sub.add_parser("units", parents=[common], help="units of a quantity kind (or of a measurand's kind)")
    units.add_argument("kind")
    conv = sub.add_parser("convert", parents=[common], help="convert a value between two units of a quantity kind")
    conv.add_argument("value", type=float)
    conv.add_argument("unit")
    conv.add_argument("to")
    conv.add_argument("kind")
    args = parser.parse_args(argv)

    try:
        vocab = from_args(args)
    except (ValueError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.cmd == "check":
        problems = vocab.check()
        for kind_id, term in vocab.tables["measurands"].items():
            if term.get("proposed"):
                problems += proposal_problems(vocab, "measurands", kind_id, term)
        for registry in ("methods", "steps", "measurands"):
            for key, term in vocab.tables[registry].items():
                parent = term.get("parent")
                if parent and parent not in vocab.tables[registry]:
                    problems.append(f"{registry} {key!r}: parent {parent!r} is unknown")
        counts = ", ".join(f"{r} {len(t)}" for r, t in vocab.tables.items())
        proposed = sum(1 for t in vocab.tables.values() for x in t.values() if x.get("proposed"))
        print(f"vocabulary {vocab.directory} ({counts}; {proposed} proposed)")
        for problem in problems:
            print(f"  DRIFT {problem}")
        print("ok" if not problems else f"{len(problems)} problem(s)")
        return 1 if problems else 0
    if args.cmd == "show":
        registry = ALIASES.get(args.registry, args.registry)
        term = vocab.get(registry, args.key)
        if term is None:
            hits = vocab.find(registry, args.key)
            print(f"unknown {registry[:-1]} {args.key!r}" + (f"; did you mean {', '.join(hits)}?" if hits else ""),
                  file=sys.stderr)
            return 1
        out = dict(term)
        if registry in ("methods", "steps", "measurands") and term.get("parent"):
            out["_chain"] = vocab.parent_chain(registry, args.key)
        if registry == "methods":
            out["_requiredFacets"] = vocab.method_required_facets(args.key)
        if registry == "measurands":
            out["_quantityKind"] = vocab.quantity_kind(term["quantityKind"])
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "find":
        print("\n".join(vocab.find(args.registry, args.text)) or "(no match)")
        return 0
    if args.cmd == "units":
        kind = vocab.quantity_kind(args.kind) or vocab.unit_kind(args.kind)
        if kind is None:
            print(f"unknown quantity kind or measurand {args.kind!r}", file=sys.stderr)
            return 1
        flags = [f for f in ("categorical", "polymorphic", "tagBased") if kind.get(f)]
        print(f"{kind['id']}  pivot {kind.get('pivotUnit')!r}" + (f"  [{', '.join(flags)}]" if flags else ""))
        for unit, conv in (kind.get("units") or {}).items():
            factor, offset = factor_offset(conv)
            print(f"  {unit:<16} x{factor:g}" + (f" +{offset:g}" if offset else ""))
        return 0
    if args.cmd == "convert":
        print(f"{vocab.convert(args.value, args.unit, args.to, args.kind):.10g} {args.to}")
        return 0
    return 2


def proposal_problems(vocab: Vocabulary, registry: str, key: str, term: dict) -> list[str]:
    problems = []
    kind_id = term.get("quantityKind")
    kind = vocab.quantity_kind(kind_id) if kind_id else None
    if kind is None:
        problems.append(f"proposed measurand {key!r}: quantity kind {kind_id!r} is unknown")
    elif term.get("canonicalUnit") and not vocab.unit_fits(term["canonicalUnit"], kind_id):
        problems.append(f"proposed measurand {key!r}: canonical unit {term['canonicalUnit']!r} is not a unit of {kind_id}")
    if term.get("role") not in ("characteristic", "amount", "condition"):
        problems.append(f"proposed measurand {key!r}: role must be characteristic, amount or condition")
    return problems


if __name__ == "__main__":
    sys.exit(main())
