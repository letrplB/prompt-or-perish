#!/usr/bin/env python3
"""
restructure_corpus.py — apply a clean layout to a triaged corpus, reversibly.

Phase-0 (corpus triage) step 4 — OPTIONAL and only after the human approves
(it moves files). Reads corpus-map.json and:

  1. MOVES each distinct paper (is_semantic_dup == false) to its target bucket with
     its clean proposed_filename. The target bucket per paper is, in priority order:
       --bucket-key field on the map entry  (e.g. "bucket": "01-doping")  >
       the entry's "folder"  (keep the human's topical folders, just clean names)  >
       --default-bucket.
  2. QUARANTINES every remaining file (byte-duplicates, semantic-duplicate copies,
     stray exports, junk like Thumbs.db/.DS_Store) into _archive_duplicates/,
     preserving sub-paths. Nothing is deleted — the human deletes the archive later.
  3. Removes now-empty old folders.
  4. Writes restore-original-layout.sh (un-does step 1) and updates each map entry's
     `current_path`.
  5. Verifies every original PDF content hash is still present (bucket or archive).

Safe by construction: reversible, non-destructive (quarantine, not delete), integrity-
checked. Re-run is idempotent-ish only on a fresh tree; run once on the original layout.

Usage:
  restructure_corpus.py ROOT --map ROOT/_corpus/corpus-map.json
        [--bucket-key bucket] [--default-bucket 00-unsorted]
        [--keep NAME ...]      # extra top-level files/dirs to never move (your map/overview)
"""
import argparse, json, os, shutil, hashlib, sys


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 16), b""):
            h.update(c)
    return h.hexdigest()


def hashes(root):
    s = set()
    for dp, _, fs in os.walk(root):
        for fn in fs:
            if fn.lower().endswith(".pdf"):
                s.add(md5(os.path.join(dp, fn)))
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--map", required=True)
    ap.add_argument("--bucket-key", default="bucket")
    ap.add_argument("--default-bucket", default="00-unsorted")
    ap.add_argument("--keep", nargs="*", default=[])
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    papers = json.load(open(args.map))

    ARCH = "_archive_duplicates"
    before_hashes = hashes(root)
    before_n = sum(1 for dp, _, fs in os.walk(root) for fn in fs if fn.lower().endswith(".pdf"))

    buckets = set()
    for p in papers:
        if not p.get("is_semantic_dup"):
            buckets.add(p.get(args.bucket_key) or p.get("folder") or args.default_bucket)
    KEEP_TOP = set(args.keep) | {ARCH, "_corpus", "restore-original-layout.sh"} | buckets

    # 1. move distinct canonical files into buckets
    moves = []
    for p in papers:
        if p.get("is_semantic_dup"):
            continue
        b = p.get(args.bucket_key) or p.get("folder") or args.default_bucket
        src = os.path.join(root, p["canonical_path"])
        if not os.path.exists(src):
            print(f"  WARN missing: {p['canonical_path']}", file=sys.stderr); continue
        dst_rel = f"{b}/{p['proposed_filename']}"
        dst = os.path.join(root, dst_rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst):
            print(f"  COLLISION, skipping: {dst_rel}", file=sys.stderr); continue
        shutil.move(src, dst)
        p["current_path"] = dst_rel
        moves.append((dst_rel, p["canonical_path"]))
    print(f"moved {len(moves)} distinct papers into buckets")

    # 2. quarantine everything else still present
    archived = 0
    for dp, dirs, files in os.walk(root):
        rel = os.path.relpath(dp, root)
        top = rel.split(os.sep)[0]
        if top in buckets or top in (ARCH, "_corpus"):
            dirs[:] = []
            continue
        for fn in files:
            if rel == "." and fn in KEEP_TOP:
                continue
            src = os.path.join(dp, fn)
            adir = os.path.join(root, ARCH, rel if rel != "." else "_root")
            os.makedirs(adir, exist_ok=True)
            dst, k = os.path.join(adir, fn), 1
            while os.path.exists(dst):
                stem, ext = os.path.splitext(os.path.join(adir, fn)); dst = f"{stem}__{k}{ext}"; k += 1
            shutil.move(src, dst); archived += 1
    print(f"quarantined {archived} redundant/extra files into {ARCH}/")

    # 3. remove empty old dirs
    removed = 0
    for dp, dirs, files in os.walk(root, topdown=False):
        rel = os.path.relpath(dp, root)
        if rel == ".":
            continue
        top = rel.split(os.sep)[0]
        if top in buckets or top in (ARCH, "_corpus"):
            continue
        if not os.listdir(dp):
            os.rmdir(dp); removed += 1
    print(f"removed {removed} empty old folders")

    # 4. mark semantic dups + write reverse script + persist updated map
    for p in papers:
        if p.get("is_semantic_dup"):
            p["current_path"] = f"ARCHIVED (redundant same-DOI copy of id {p.get('doi_cluster_primary')})"
    json.dump(papers, open(args.map, "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(root, "restore-original-layout.sh"), "w") as f:
        f.write('#!/bin/bash\n# Reverse the restructure: move clean-named files back to original paths.\n')
        f.write('cd "$(dirname "$0")" || exit 1\n')
        for new_rel, old_rel in moves:
            od = os.path.dirname(old_rel)
            if od:
                f.write(f'mkdir -p {json.dumps(od)}\n')
            f.write(f'mv {json.dumps(new_rel)} {json.dumps(old_rel)}\n')
    os.chmod(os.path.join(root, "restore-original-layout.sh"), 0o755)

    # 5. integrity
    after_hashes = hashes(root)
    after_n = sum(1 for dp, _, fs in os.walk(root) for fn in fs if fn.lower().endswith(".pdf"))
    lost = before_hashes - after_hashes
    print(f"\nintegrity: pdf files {before_n} -> {after_n} | unique hashes {len(before_hashes)} -> {len(after_hashes)}")
    print("LOST CONTENT HASHES:" if lost else "no content lost (every original hash still present).",
          (" " + ", ".join(list(lost)[:5])) if lost else "")
    print("reverse with ./restore-original-layout.sh")
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main())
