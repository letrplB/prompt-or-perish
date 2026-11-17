#!/usr/bin/env python3
"""
dedupe_manifest.py — byte-level dedup + manifest for a messy pile of PDFs.

Phase-0 (corpus triage) step 1. Walks a directory tree of PDFs, hashes every file,
collapses byte-identical duplicates, and records which topical sub-folder each unique
file was filed under (the folder name is the human's topic hint). Output drives the
characterization fan-out and, later, the corpus map.

This catches BYTE duplicates only. Same-paper-different-bytes (a re-download, preprint
vs published, main vs ESI) survive here and are caught later by DOI clustering in
build_corpus_map.py once each file has been characterized.

Output: <root>/_corpus/manifest.json — one entry per unique md5:
  {hash, canonical_path, n_copies, all_paths[], folder, needs_homing}
canonical_path prefers a real topical sub-folder over a loose/root or export file,
and a name without a -1/-2 dup suffix.

Usage:
  dedupe_manifest.py ROOT [--exclude DIRNAME ...] [--out ROOT/_corpus/manifest.json]
"""
import argparse, hashlib, json, os, collections, sys


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 16), b""):
            h.update(c)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--exclude", nargs="*", default=["_corpus", "_archive_duplicates"],
                    help="top-level folder names to skip (outputs, archives)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    out = args.out or os.path.join(root, "_corpus", "manifest.json")

    records = collections.defaultdict(list)
    for dirpath, dirs, files in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        top = rel.split(os.sep)[0]
        if top in args.exclude:
            dirs[:] = []
            continue
        for fn in files:
            if not fn.lower().endswith(".pdf"):
                continue
            records[md5(os.path.join(dirpath, fn))].append(
                os.path.relpath(os.path.join(dirpath, fn), root))

    def folder_of(r):
        parts = r.split(os.sep)
        return "ROOT" if len(parts) == 1 else os.sep.join(parts[:-1])

    def score(r):
        d, base, s = folder_of(r), os.path.basename(r), 0.0
        # prefer a real topical folder over loose root / a flat export
        if d == "ROOT":
            s += 50
        if any(x in d.lower() for x in ("export", "my collection", ".data")):
            s += 100
        if any(base[:-4].endswith(f"-{n}") for n in "123456789"):
            s += 5  # de-prioritize "-1"/"-2" dup-suffixed names
        return s + len(r) * 0.001

    manifest = []
    for h, paths in records.items():
        paths = sorted(paths, key=score)
        folders = sorted({folder_of(p) for p in paths
                          if folder_of(p) != "ROOT"
                          and not any(x in folder_of(p).lower() for x in ("export", "my collection", ".data"))})
        manifest.append({
            "hash": h[:10],
            "canonical_path": paths[0],
            "n_copies": len(paths),
            "all_paths": paths,
            "folder": folders[0] if folders else "",     # primary topic hint
            "all_folders": folders,
            "needs_homing": not folders,                  # only ever lived loose / in an export
        })
    manifest.sort(key=lambda r: (not r["needs_homing"], r["canonical_path"].lower()))

    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(manifest, open(out, "w"), indent=1, ensure_ascii=False)

    total = sum(r["n_copies"] for r in manifest)
    print(f"files scanned : {total}")
    print(f"unique (md5)  : {len(manifest)}")
    print(f"byte-dups     : {total - len(manifest)}")
    print(f"need homing   : {sum(1 for r in manifest if r['needs_homing'])}")
    print(f"-> {out}")
    fc = collections.Counter(r["folder"] or "UNSORTED" for r in manifest)
    print("\ntopic-folder distribution (unique files):")
    for f, c in fc.most_common():
        print(f"  {c:4d}  {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
