# Phase 0 — Corpus triage (sorting a messy pile)

Use this phase when the researcher **already has a pile of PDFs** (dumped in folders,
exported from a reference manager, downloaded ad hoc) instead of starting from a
discovery search. It turns the pile into a deduplicated, characterized, greppable
corpus with a clean layout — the substrate the extraction run queries.

Goal artifacts (all written under `<root>/_corpus/`, plus a clean folder layout):
- `manifest.json` — byte-unique files + their duplicate locations
- `corpus-map.{json,yaml}` + `corpus-index.csv` — one rich record per paper
- `corpus-overview.md` — the human-readable read of the pile (themes, gaps, key papers)
- a clean bucket layout + `restore-original-layout.sh` (if the human approves restructuring)

The four steps below are mechanical except step 2 (a characterization fan-out) and the
restructure approval. Scripts live in `../scripts/`.

---

## Step 1 — Map & deduplicate (byte level)

```bash
python scripts/dedupe_manifest.py "<root>"            # writes <root>/_corpus/manifest.json
```

This walks the tree, md5-hashes every PDF, collapses byte-identical copies, and records
the topical sub-folder each unique file was filed under (the folder name **is** the
human's topic hint — preserve it). Reference-manager exports (`*.Data/PDF`, "My
Collection") and loose root files are de-prioritized as canonical locations but kept in
`all_paths`.

Expect a big collapse: in the calibration run (a battery-cathode corpus) **195 PDFs → 129
byte-unique** — a 65-file flat export mirrored the topical folders. Confirm there is no
live reference-manager database before recommending any deletion (a `.Data`/`storage`
folder with a sibling `.sqlite`/`.bib` means renames could break a managed library;
Windows `Thumbs.db`/`.DS_Store` are just junk).

## Step 2 — Characterize every unique paper (fan-out)

One agent per unique file reads the **first ~4 pages** (title, abstract, intro — enough
to classify, not to extract) and returns a structured record. This is a Workflow fan-out
(see `../scripts/` for the orchestration pattern and `schema-derivation.md` for how the
characterization schema differs from the deep-extraction schema — it is lighter).

Each record must carry at least:
- `id` (index into manifest order), `bib{first_author, year, title, journal, doi}`
- a scope-relevant classification (paper_type, relevance to the question, topic tags)
- `proposed_slug` — a clean `<author>-<year>_<subject>_<descriptor>` filename stem
- `one_liner`, `confidence`

Feed each agent the file's **absolute path** and its **folder hint**, plus a one-paragraph
statement of the research scope so "relevance" is judged against the actual question.
Read PDFs directly with the `Read` tool (it renders pages as images — robust to scanned
and cryptically-named files). Persist all records to `records.json`.

## Step 3 — Build the corpus map (+ semantic dedup)

```bash
python scripts/build_corpus_map.py --records records.json \
       --manifest "<root>/_corpus/manifest.json" --outdir "<root>/_corpus"
```

Merges records with the manifest and does a **second dedup by DOI** — this catches
same-paper-different-bytes that md5 missed (a re-download, a preprint vs the published
version, or a main-article-vs-ESI pair). Marks the redundant members `is_semantic_dup`
and records each cluster's canonical `doi_cluster_primary`. In the calibration run this
took 129 byte-unique files down to **111 distinct papers** (18 same-DOI copies across 15
clusters; one four-copy review).

⚠️ **The DOI-dedup can hide unique supplementary content.** A same-DOI "duplicate" is
sometimes the paper's **ESI/SI** (different bytes, genuinely different content). Before
treating a same-DOI item as throwaway, check its filename/notes for `ESI`/`SI`/`suppmat`/
`sup-`/`mmc` — if it is supplementary, it is unique data (often the exact tables you will
mine), not a duplicate. Rescue it. (See `vision-and-si.md`.)

The map is the index the mining run queries — `awk -F, '...' corpus-index.csv`, or grep
the YAML. Never make the directory tree the query surface.

## Step 4 — Overview + (optional) restructure

Write `corpus-overview.md` from the records + a small synthesis fan-out (coverage & gaps,
the highest-value subset for the question, triage of off-topic/analogue/review papers, a
naming/sorting recommendation). This is the deliverable the human reads to decide the
research question and what to keep.

Restructuring the files is **hard to reverse — get the human's explicit choice first.**
Offer the spectrum: (a) restructure into strategy/theme buckets, (b) rename in place
keeping current folders, (c) non-destructive symlink mirror, (d) map-only, touch nothing.
The map already makes the corpus queryable regardless, so (d) is always viable.

If they approve a move, add a `bucket` field to each map entry (a small project rule —
group by *modification strategy / sub-topic*, not by a single tag, since one paper often
spans several; element/keyword folders scatter multi-factor studies), then:

```bash
python scripts/restructure_corpus.py "<root>" --map "<root>/_corpus/corpus-map.json" \
       --keep corpus-overview.md schema
```

It moves distinct papers into buckets with clean names, **quarantines** (never deletes)
every duplicate/junk file into `_archive_duplicates/`, writes `restore-original-layout.sh`,
updates each entry's `current_path`, and **verifies no content hash was lost**. The human
deletes the archive later — and only after you have rescued any ESI/SI from it.

---

## Heuristics

- **The folder the human chose is signal.** Carry it as a topic hint; don't discard it.
- **Two dedup passes, not one.** md5 catches byte copies; DOI catches re-downloads. You
  need both, and you must still hand-check ESI/SI before deleting same-DOI items.
- **Characterization is shallow; extraction is deep.** Step 2 reads 4 pages to classify
  100+ papers cheaply. Don't extract data here — that's the schema-driven run later.
- **Quarantine, then let the human delete.** Restructuring is reversible by construction;
  keep it that way until the human signs off and the ESI is safe.
- **Report the funnel honestly:** files → byte-unique → distinct papers → on-topic → core.
  The shrinkage is the most useful single fact about a messy pile.
