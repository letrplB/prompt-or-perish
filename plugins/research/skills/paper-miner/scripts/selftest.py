#!/usr/bin/env python3
"""Self-test: build an example literature schema end to end and check two records.

Question: how does the template-removal route (calcination vs. solvent
extraction) change the pore diameter and specific surface area of mesoporous
silica nanoparticles?

Builds the tree (envelope + paper block + samples[] with stages, gas
physisorption and colloid size/charge stamped in), compiles and lints it, then
checks an illustrative record (must pass) and a deliberately broken copy (must
fail with exactly the expected rule codes). Writes the tree, the compiled schema
and the illustrative record to references/examples/.

    python scripts/selftest.py [--out DIR] [--dump-bad PATH]
"""
from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_records  # noqa: E402
import schema_tree as st  # noqa: E402
import vocab as vocabulary  # noqa: E402
from jsonschema import Draft202012Validator  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
SCHEMA_KEY = "msn-template-removal"
QUESTION = ("How does the template-removal route (calcination vs. solvent extraction) change the pore "
            "diameter and specific surface area of mesoporous silica nanoparticles?")

EXPECTED_BAD = {
    "schema/additionalProperties",   # normalized_value is not a stored slot
    "derived_field_stored",          # ... and the rules say why
    "unit_not_in_quantity_kind",     # a surface area in mL
    "point_without_value",           # a point with no value
    "range_or_bound_with_value",     # a range carrying a midpoint
    "uncertainty_mode_missing",      # a ± with nothing said about it
    "uncertainty_type_missing",
    "category_not_in_vocabulary",    # "H2O" is an alias; the key is "water"
    "method_unknown",
    "absent_with_value",             # not_reported, yet a number
    "replicate_pair",                # n without what it counts
    "bound_not_one_sided",
    "registry_value_unknown",        # a role label instead of its key
}


def build_tree(vocab) -> dict:
    mint = st.stable_minter(SCHEMA_KEY)
    doc = st.new_tree(SCHEMA_KEY, "Template removal and pore structure of mesoporous silica nanoparticles",
                      QUESTION, mint=mint)
    root = st.root_of(doc)
    # A paper-level gate flag next to the Paper block.
    st.insert_child(root, [], {
        "node": "field", "id": mint(), "key": "compares_routes",
        "field": {"key": "compares_routes", "label": "Compares routes", "type": "boolean",
                  "description": "True when the paper removes the template from one parent batch by both routes."},
    }, index=5)
    samples = ["samples"]
    st.insert_child(root, samples, {
        "node": "field", "id": mint(), "key": "template_removal_step",
        "field": {"key": "template_removal_step", "label": "Template removal", "type": "select",
                  "options": ["calcination", "solvent_extraction"],
                  "description": "The route that removed the template: a step key. Its conditions go in the "
                                 "stage that does it (stages[], stage_label \"template removal\")."},
    })
    st.stamp_module(root, samples, st.load_module("stages"), mint=mint)
    st.stamp_module(root, samples, st.load_module("gas_physisorption"), key="sorption", mint=mint)
    st.stamp_module(root, samples, st.load_module("colloid_size_charge"), key="colloid", mint=mint)
    doc["tree"] = root["children"]
    return doc


def m(measurand, location, **slots) -> dict:
    out = {"measurand": measurand}
    out.update(slots)
    out.setdefault("status", "reported")
    out["location"] = location
    return out


def lit(**where) -> dict:
    return {"at": "literature", **where}


def sample(label, route, removal_stage, ssa, peak, span, volume) -> dict:
    t1 = lit(page=4, table="Table 1")
    return {
        "label": label,
        "template_removal_step": route,
        "stages": [
            {"stage_label": "synthesis", "stage_role": "base",
             "inputs": [
                 {"kind": "chemical", "name": "TEOS", "role": "precursor",
                  "mass": m("mass", "Experimental, p. 2", value=2.0, unit="g", value_shape="point", source=lit(page=2))},
                 {"kind": "chemical", "name": "CTAB", "role": "template",
                  "mass": m("mass", "Experimental, p. 2", value=0.5, unit="g", value_shape="point", source=lit(page=2))},
             ],
             "conditions": {
                 "duration": m("duration", "Experimental, p. 2", value=2, unit="h", value_shape="point"),
                 "temperature": m("temperature", "Experimental, p. 2", value=80, unit="°C", value_shape="point",
                                  value_nature="setpoint"),
             }},
            removal_stage,
        ],
        "sorption": {
            "specific_surface_area": m("specific_surface_area", "Table 1", method="bet", value=ssa, unit="m²/g",
                                       value_shape="point", raw=f"{ssa}", source=t1),
            "pore_diameter": m("pore_diameter", "Table 1", method="bjh_desorption", value=peak, unit="nm",
                               value_shape="point", statistic="mode", source=t1),
            "pore_diameter_range": m("pore_diameter", "Table 1", method="bjh_desorption", value_min=span[0],
                                     value_max=span[1], unit="nm", value_shape="range", raw=f"{span[0]}–{span[1]}",
                                     source=t1),
            "total_pore_volume": m("total_pore_volume", "Table 1", method="gas_physisorption", value=volume,
                                   unit="cm3/g", value_shape="point", source=t1),
            "micropore_volume": m("micropore_volume", "Table 1", status="not_reported"),
            "conditions": {
                "adsorptive": m("adsorptive", "Experimental, p. 3", category="n2", value_shape="qualitative",
                                quote="N2 physisorption isotherms were recorded at 77 K."),
            },
            "bet_c_constant": 110,
        },
        "colloid": {
            "hydrodynamic_diameter_z_average": m(
                "hydrodynamic_diameter_z_average", "Table 2", method="dls_cumulants", value=150, unit="nm",
                value_shape="point", statistic="mean", uncertainty=6, uncertainty_mode="absolute",
                uncertainty_type="std", n=3, replicate_level="technical_run", source=lit(page=5, table="Table 2")),
            "dls_polydispersity_index": m("dls_polydispersity_index", "Table 2", value=0.12, unit="PDI",
                                          value_shape="point"),
            "zeta_potential": m("zeta_potential", "Table 2", method="els_smoluchowski", value=-27.5, unit="mV",
                                value_shape="point"),
            "conditions": {
                "medium": m("medium", "Table 2, footnote", category="water", value_shape="qualitative"),
                "ph": m("ph", "Table 2, footnote", value=7, unit="pH", value_shape="point"),
            },
        },
    }


def illustrative_record() -> dict:
    calcination = {
        "stage_label": "template removal", "stage_role": "other",
        "conditions": {
            "duration": m("duration", "Experimental, p. 2", value=6, unit="h", value_shape="point"),
            "atmosphere": "air",
            "temperature": m("temperature", "Experimental, p. 2", value=550, unit="°C", value_shape="point",
                             value_nature="setpoint"),
        },
    }
    extraction = {
        "stage_label": "template removal", "stage_role": "other",
        "inputs": [{"kind": "solution", "name": "HCl in ethanol", "role": "solvent"}],
        "conditions": {
            "duration": m("duration", "Experimental, p. 2", value=12, unit="h", value_shape="point"),
            "temperature": m("temperature", "Experimental, p. 2", value=78, unit="°C", value_shape="point",
                             value_nature="setpoint"),
        },
    }
    return {
        "label": "Illustrative record (invented values): calcination vs. solvent extraction of MSNs",
        "data_origin": "literature",
        "produced_by": "agent_extracted",
        "verification": "unverified",
        "paper": {
            "summary": "Two MSN batches from one parent material, one calcined and one solvent-extracted.",
            "research_focus": QUESTION,
            "keywords": ["mesoporous silica", "template removal", "calcination", "solvent extraction"],
            "claims": [{
                "statement": "Solvent extraction keeps a larger pore diameter and surface area than calcination.",
                "kind": "comparative",
                "quantitative": True,
                "quote": "(illustrative; no source text)",
                "location": "Table 1",
                "about": ["MSN-calc", "MSN-extr"],
                "values": ["samples[].sorption.pore_diameter", "samples[].sorption.specific_surface_area"],
            }],
            "known_gaps": {
                "needed": True,
                "items": [{"text": "Micropore volumes are discussed but not tabulated (Fig. S4 only).",
                           "field_path": "samples[].sorption.micropore_volume"}],
                "reference_hint": "Supporting Information, Fig. S4",
            },
            "extraction_notes": ("ILLUSTRATIVE RECORD: every value in this record is invented to show the "
                                 "record shape. It is not data and is not taken from any paper."),
        },
        "compares_routes": True,
        "samples": [
            sample("MSN-calc", "calcination", calcination, 980, 2.8, (2.2, 3.6), 0.92),
            sample("MSN-extr", "solvent_extraction", extraction, 1110, 3.1, (2.4, 3.9), 1.05),
        ],
    }


def broken_record(good: dict) -> dict:
    bad = copy.deepcopy(good)
    s = bad["samples"][0]
    sorption, colloid = s["sorption"], s["colloid"]
    sorption["specific_surface_area"]["unit"] = "mL"
    sorption["specific_surface_area"]["normalized_value"] = 980000
    del sorption["pore_diameter"]["value"]
    sorption["pore_diameter_range"]["value"] = 2.9
    sorption["total_pore_volume"]["method"] = "bjh_magic"
    sorption["micropore_volume"]["value"] = 0.1
    colloid["zeta_potential"]["uncertainty"] = 3
    colloid["conditions"]["medium"]["category"] = "H2O"
    del colloid["hydrodynamic_diameter_z_average"]["replicate_level"]
    colloid["dls_polydispersity_index"].update(value_shape="bound", value_min=0.1, value_max=0.2)
    del colloid["dls_polydispersity_index"]["value"]
    s["stages"][0]["inputs"][1]["role"] = "Template"
    return bad


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(SKILL_DIR / "references" / "examples"))
    parser.add_argument("--dump-bad", help="also write the broken record here")
    args = parser.parse_args(argv)
    vocab = vocabulary.load()
    failures = []

    def check(name, condition, detail=""):
        print(f"{'PASS' if condition else 'FAIL'}  {name}" + (f"  — {detail}" if detail and not condition else ""))
        if not condition:
            failures.append(name)

    check("vocabulary matches its manifest", not vocab.check(), "; ".join(vocab.check()))
    doc = build_tree(vocab)
    top = [n["key"] for n in doc["tree"]]
    check("literature start: envelope, paper, gate flag, samples",
          top == ["label", "data_origin", "produced_by", "verification", "paper", "compares_routes", "samples"], top)
    issues = st.lint_tree(doc, vocab)
    errors = [i for i in issues if i["severity"] == "error"]
    check("lint: no errors", not errors, "; ".join(f"{i['code']} {i['path']}" for i in errors))
    schema = st.compile_tree(doc, vocab)
    Draft202012Validator.check_schema(schema)
    check("compiled schema is valid draft 2020-12", True)
    adsorptive = schema["properties"]["samples"]["items"]["properties"]["sorption"]["properties"]["conditions"][
        "properties"]["adsorptive"]["properties"]["value_shape"]
    check("value_shape narrowed by the measurand", adsorptive == {"type": "string", "enum": ["qualitative"]})

    validator = Draft202012Validator(schema)
    good = illustrative_record()
    found = check_records.check_record(good, schema, validator, vocab)
    check("illustrative record: no errors, no warnings", not found,
          "; ".join(f"{i['code']} {i['pointer']}" for i in found))

    bad = broken_record(good)
    codes = {i["code"] for i in check_records.check_record(bad, schema, validator, vocab) if i["severity"] == "error"}
    check("broken record: exactly the expected codes", codes == EXPECTED_BAD,
          f"missing {sorted(EXPECTED_BAD - codes)}, unexpected {sorted(codes - EXPECTED_BAD)}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    st.dump_json(doc, out / f"{SCHEMA_KEY}.tree.json")
    st.dump_json(schema, out / f"{SCHEMA_KEY}.schema.json")
    st.dump_json(good, out / f"{SCHEMA_KEY}.record.json")
    if args.dump_bad:
        st.dump_json(bad, args.dump_bad)
    print(f"wrote {SCHEMA_KEY}.tree.json, .schema.json, .record.json to {out}")
    print("selftest ok" if not failures else f"selftest FAILED: {len(failures)} check(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
