#!/usr/bin/env python3
"""Import a measurement-vocabulary export into a vocabulary folder.

The skill ships one vocabulary snapshot in `vocabulary/`. When you have a newer
export (from your own registry, a colleague, or a platform that speaks this
format), import it instead of hand-editing: the files are copied as they are and
the manifest is rewritten with fresh counts and sha256 hashes, keeping only the
source revision and dates. `scripts/vocab.py --check` then refuses any later
hand edit.

    python scripts/import_vocabulary.py <export-dir> [vocabulary-dir]

The export dir must hold measurands.json, methods.json, steps.json,
component_roles.json and quantity_kinds.json (JSON arrays) plus a manifest.json
whose `format` ends in `-vocabulary/1`. The format is described in
references/vocabulary.md.
"""
import hashlib
import json
import pathlib
import sys

FILES = ["measurands.json", "methods.json", "steps.json", "component_roles.json", "quantity_kinds.json"]
FORMAT = "measurement-vocabulary/1"


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    src = pathlib.Path(argv[1])
    dst = pathlib.Path(argv[2]) if len(argv) > 2 else pathlib.Path(__file__).resolve().parent.parent / "vocabulary"
    manifest = json.loads((src / "manifest.json").read_text())
    if not str(manifest.get("format", "")).endswith("-vocabulary/1"):
        sys.exit(f"unknown export format {manifest.get('format')!r}; expected '*-vocabulary/1'")
    dst.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in FILES:
        data = (src / name).read_bytes()
        items = json.loads(data)
        if not isinstance(items, list):
            sys.exit(f"{name}: expected a JSON array")
        (dst / name).write_bytes(data)
        files[name] = {"count": len(items), "sha256": hashlib.sha256(data).hexdigest()}
    source = manifest.get("source", {})
    out = {
        "format": FORMAT,
        "source": {k: source[k] for k in ("commit", "commit_date") if k in source},
        "exported_at": manifest.get("exported_at"),
        "files": files,
    }
    (dst / "manifest.json").write_text(json.dumps(out, indent=2) + "\n")
    counts = ", ".join(f"{n[:-5]} {v['count']}" for n, v in files.items())
    print(f"imported {counts} into {dst}")


if __name__ == "__main__":
    main(sys.argv)
