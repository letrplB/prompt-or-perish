#!/usr/bin/env python3
"""
build_corpus_map.py — fuse characterization records + manifest into the corpus map.

Phase-0 (corpus triage) step 3. Takes the per-paper records emitted by the
characterization fan-out (one JSON object per unique file, each carrying at least
`id`, a `bib` block with a `doi`, a `proposed_slug`, and whatever classification
fields your scope needs) and merges them with manifest.json (canonical_path,
all_paths, folder). Then it does SEMANTIC dedup by DOI (catches same-paper-different-
bytes that md5 missed) and writes three views:

  corpus-map.json   full record per file (machine)
  corpus-map.yaml   same, human-readable & greppable
  corpus-index.csv  flat table for awk/spreadsheet

The map is the index the mining run queries — never the directory tree.

Generic: it does not assume any domain fields. It keeps every key your records
carry and only ADDS merge/dedup fields (slug, canonical_path, folder, copies,
is_semantic_dup, doi_cluster_primary, same_doi_ids). The CSV emits a core column
set plus any of a known-useful set that happen to be present.

Inputs (paths configurable):
  records.json   list of characterization records (id -> index into manifest order)
  manifest.json  from dedupe_manifest.py

Usage:
  build_corpus_map.py --records records.json --manifest manifest.json --outdir DIR
"""
import argparse, json, os, re, csv, collections, sys


def safe_slug(s):
    s = (s or "").strip().lower().replace("'", "").replace("’", "")
    s = re.sub(r"[^a-z0-9._-]+", "-", s)
    return re.sub(r"-{2,}", "-", s).strip("-_")[:90] or "unnamed"


def norm_doi(d):
    d = (d or "").strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return d if d not in ("?", "", "na", "none", "n/a") else ""


def get_doi(rec):
    b = rec.get("bib") or {}
    return norm_doi(b.get("doi") or rec.get("doi"))


def yq(v):
    s = str(v)
    if s == "":
        return '""'
    if re.search(r'[:#\[\]\{\},&\*!\|>\'"%@`]', s) or s != s.strip() or s.lower() in ("null", "yes", "no", "true", "false"):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return s


def yv(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        return "[]" if not v else "[" + ", ".join(yq(x) for x in v) + "]"
    if isinstance(v, dict):
        return yq(json.dumps(v, ensure_ascii=False))
    return yq(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()

    records = json.load(open(args.records))
    manifest = json.load(open(args.manifest))
    man = {i: r for i, r in enumerate(manifest)}

    # de-collide slugs globally
    seen = collections.Counter()
    papers = []
    for rec in sorted(records, key=lambda r: r["id"]):
        i = rec["id"]; m = man[i]
        slug = safe_slug(rec.get("proposed_slug") or rec.get("slug") or f"paper-{i}")
        seen[slug] += 1
        if seen[slug] > 1:
            slug = f"{slug}-{chr(ord('a') + seen[slug] - 1)}"
        p = dict(rec)                       # keep every field the record carries
        p["slug"] = slug
        p["proposed_filename"] = slug + ".pdf"
        p["canonical_path"] = m["canonical_path"]
        p["folder"] = m.get("folder", "")
        p["copies"] = m["n_copies"]
        p["all_paths"] = m["all_paths"]
        p["needs_homing"] = m.get("needs_homing", False) or not m.get("folder")
        papers.append(p)

    # semantic dedup by DOI
    by_doi = collections.defaultdict(list)
    for p in papers:
        d = get_doi(p)
        if d:
            by_doi[d].append(p["id"])
    prim, dup_of = {}, {}
    for d, ids in by_doi.items():
        if len(ids) < 2:
            continue
        members = sorted((p for p in papers if p["id"] in ids),
                         key=lambda m: (0 if m.get("folder") else 1, m["id"]))
        for mm in members:
            prim[mm["id"]] = members[0]["id"]
            dup_of[mm["id"]] = [x for x in ids if x != mm["id"]]
    for p in papers:
        p["doi_cluster_primary"] = prim.get(p["id"], p["id"])
        p["is_semantic_dup"] = prim.get(p["id"], p["id"]) != p["id"]
        p["same_doi_ids"] = dup_of.get(p["id"], [])

    distinct = sum(1 for p in papers if not p["is_semantic_dup"])
    os.makedirs(args.outdir, exist_ok=True)
    json.dump(papers, open(os.path.join(args.outdir, "corpus-map.json"), "w"),
              indent=1, ensure_ascii=False)

    # YAML — scalar fields first (sorted, stable), then list/dict fields
    lines = [f"# corpus map — {len(papers)} unique files ({distinct} distinct papers after DOI dedup)",
             "# query this, not the directory tree. is_semantic_dup:false = the canonical set.", ""]
    SCALAR_FIRST = ["id", "slug", "proposed_filename", "canonical_path", "folder"]
    for p in papers:
        keys = SCALAR_FIRST + [k for k in p if k not in SCALAR_FIRST]
        lines.append(f"- id: {p['id']}")
        for k in keys:
            if k == "id":
                continue
            lines.append(f"  {k}: {yv(p[k])}")
        lines.append("")
    open(os.path.join(args.outdir, "corpus-map.yaml"), "w").write("\n".join(lines))

    # CSV — core columns + any of these present
    CORE = ["id", "slug", "canonical_path", "folder", "copies", "is_semantic_dup", "doi_cluster_primary"]
    EXTRA = ["paper_type", "first_author", "year", "relevance", "confidence",
             "title", "journal", "doi", "one_liner"]
    present = [c for c in EXTRA if any(c in p or c in (p.get("bib") or {}) for p in papers)]
    cols = CORE + present

    def cell(p, c):
        v = p.get(c, (p.get("bib") or {}).get(c, ""))
        if isinstance(v, list):
            return ";".join(map(str, v))
        if isinstance(v, bool):
            return "yes" if v else "no"
        if isinstance(v, dict):
            return json.dumps(v, ensure_ascii=False)
        return v
    with open(os.path.join(args.outdir, "corpus-index.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols)
        for p in papers:
            w.writerow([cell(p, c) for c in cols])

    print(f"unique files     : {len(papers)}")
    print(f"distinct papers  : {distinct}")
    print(f"semantic dups    : {len(papers) - distinct}")
    print(f"-> corpus-map.json / .yaml / corpus-index.csv in {args.outdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
