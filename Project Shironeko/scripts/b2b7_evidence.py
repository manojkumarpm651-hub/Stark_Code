# ruff: noqa: E501
"""Build the evidence folder: proof of the data this project required and used.

The raw data is 529.7 MB and is deliberately never committed. What can be committed is
evidence that it exists, that it is the file the manifest claims, that the project's own
loaders read it, and what is in it. This script produces that, under evidence/:

  VERIFICATION.md / verification.json  every raw file re-hashed now and checked against the
                                       manifest, plus what the project's own loader makes of it
  profiles/<dataset>.json              column-level profile of the loaded frame: dtype, nulls,
                                       distinct values, date range, numeric range
  samples/<dataset>.csv                the first rows of the raw file, for the three sources
                                       whose licence permits redistribution -- never for IBM
  a1_inputs.json                       the figures Phase A1 used, each traced to the file and
                                       key it came from, so a claim in a document can be
                                       followed back to the data

Licence discipline is the point of the samples, not an afterthought. UK (Open Government
Licence v3.0), Oklahoma (Creative Commons Attribution) and Australia (CC BY 4.0) all permit
redistribution with attribution, so a small extract is published with its attribution. The
IBM file is demonstration data with no licence on the mirror the project took it from, and
our own manifest says not to redistribute it -- so it gets a checksum and a profile and no
rows at all.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_evidence.py"
"""

from __future__ import annotations

import hashlib
import json
from datetime import date

import pandas as pd
from shironeko.data.loaders import load_au, load_ibm, load_ok, load_uk
from shironeko.paths import PROJECT_ROOT, RAW_DATA, REPORTS

RAW = RAW_DATA / "b2b7"
EVID = PROJECT_ROOT / "evidence"
OUT = REPORTS / "b2b7"
SAMPLE_ROWS = 25

# Per dataset: the subfolder, whether a sample may be published, and the attribution to carry.
DATASETS = {
    "uk_ppr": {
        "folder": "uk_ppr",
        "redistributable": True,
        "attribution": "Contains public sector information licensed under the Open Government Licence v3.0. Source: UK Department for Business and Trade, Payment Practices and Performance Reporting.",
        "why_used": "The only large real source of payer behaviour over time. Establishes that lateness persists (0.86) and measures the terms, payment-code and transparency effects.",
    },
    "us_ap": {
        "folder": "us_ap",
        "redistributable": True,
        "attribution": "State of Oklahoma vendor payments, Office of Management and Enterprise Services, licensed Creative Commons Attribution.",
        "why_used": "The only large real invoice-level source. Every real-data model result, calibration finding and unseen-payer figure comes from it.",
    },
    "au_ptrs": {
        "folder": "au_ptrs",
        "redistributable": True,
        "attribution": "Payment Times Reports Register, Australian Government Department of the Treasury, licensed CC BY 4.0.",
        "why_used": "Independent replication of the UK findings in a second country and scheme (persistence 0.87), and the only source built to detect late payment to small business.",
    },
    "ibm_ar": {
        "folder": "ibm_ar",
        "redistributable": False,
        "attribution": "IBM Watson Analytics sample, accounts receivable. Demonstration data; no licence stated on the mirror it was taken from.",
        "why_used": "The only invoice-level source with a real agreed due date and a dispute flag. Proves the modelling pattern; its effect sizes are not evidence of anything.",
        "no_sample_reason": "Our own manifest classifies this as demonstration data not for redistribution, so no rows are published here -- only its checksum and a profile of what it contains.",
    },
}


def sha256(path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def profile(df: pd.DataFrame, name: str) -> dict:
    """Column-level profile of a loaded frame. Small, and says what is actually in the data."""
    cols = []
    for c in df.columns:
        s = df[c]
        row = {
            "column": str(c),
            "dtype": str(s.dtype),
            "non_null": int(s.notna().sum()),
            "null": int(s.isna().sum()),
            "distinct": int(s.nunique(dropna=True)),
        }
        if pd.api.types.is_datetime64_any_dtype(s) and s.notna().any():
            row["min"] = str(s.min().date())
            row["max"] = str(s.max().date())
        elif pd.api.types.is_numeric_dtype(s) and s.notna().any():
            row["min"] = round(float(s.min()), 4)
            row["max"] = round(float(s.max()), 4)
            row["mean"] = round(float(s.mean()), 4)
        cols.append(row)
    return {
        "dataset": name,
        "rows_after_loading": int(len(df)),
        "columns": len(df.columns),
        "cleaning_ledger": {
            k: int(v) if isinstance(v, int | float) else v
            for k, v in (df.attrs.get("cleaning") or {}).items()
        },
        "column_profile": cols,
    }


def a1_inputs() -> dict:
    """The figures Phase A1 uses, each traced to the file and key it came from."""
    h = json.loads((OUT / "hardening.json").read_text(encoding="utf-8"))
    b = json.loads((OUT / "behaviour.json").read_text(encoding="utf-8"))
    a = json.loads((OUT / "audit2.json").read_text(encoding="utf-8"))
    did, pr, f2 = h["uk"]["did"], b["uk"]["practices_median_late"], a["f2"]
    return {
        "step_9_behaviour_01_m10_correction": {
            "source_dataset": "uk_ppr",
            "new_data_required": "none",
            "root_cause": "docs/build_behaviour_01.py read behaviour.json and results.json only. The difference-in-differences correction has been in hardening.json since 20 September 2026 and the document builder never imported it, so the prose could not have reflected it.",
            "figures": {
                "raw_signatory_gap_pts": {
                    "value": round(did["means"]["code0_post0"] - did["means"]["code1_post0"], 2),
                    "from": "hardening.json -> uk.did.means (code0_post0 - code1_post0)",
                },
                "median_late_signatory_pct": {
                    "value": pr["code_any"]["1"],
                    "from": "behaviour.json -> uk.practices_median_late.code_any['1']",
                },
                "median_late_non_signatory_pct": {
                    "value": pr["code_any"]["0"],
                    "from": "behaviour.json -> uk.practices_median_late.code_any['0']",
                },
                "did_effect_pts": {
                    "value": did["fe_did_coef"],
                    "from": "hardening.json -> uk.did.fe_did_coef",
                },
                "did_standard_error": {
                    "value": did["fe_did_se"],
                    "from": "hardening.json -> uk.did.fe_did_se",
                },
                "pre_reform_code_coefficient": {
                    "value": did["fe_code_coef_pre"],
                    "from": "hardening.json -> uk.did.fe_code_coef_pre",
                },
                "reports_in_did": {
                    "value": did["n_reports"],
                    "from": "hardening.json -> uk.did.n_reports",
                },
                "companies_in_did": {
                    "value": did["companies"],
                    "from": "hardening.json -> uk.did.companies",
                },
                "overstatement_factor": {
                    "value": round(
                        (did["means"]["code0_post0"] - did["means"]["code1_post0"])
                        / abs(did["fe_did_coef"]),
                        2,
                    ),
                    "from": "derived from the two above",
                },
            },
        },
        "step_3_unseen_payer_reporting": {
            "source_dataset": "us_ap",
            "new_data_required": "none",
            "root_cause": "The work list quotes one performance figure for a book containing two populations. The first measurement of the gap was also wrong, because withheld payee names were fusing into one payer (Audit 02, D-1), which has since been fixed in the loader.",
            "figures": {
                "share_scored_rows_with_payer_history": {
                    "value": f2["share_test_rows_with_payer_history"],
                    "from": "audit2.json -> f2",
                },
                "auc_known_payers": {"value": f2["auc_seen_payers"], "from": "audit2.json -> f2"},
                "auc_unseen_payers": {
                    "value": f2["auc_unseen_payers"],
                    "from": "audit2.json -> f2",
                },
                "base_rate_known": {"value": f2["base_rate_seen"], "from": "audit2.json -> f2"},
                "base_rate_unseen": {"value": f2["base_rate_unseen"], "from": "audit2.json -> f2"},
                "auc_cost_of_payer_disjointness": {
                    "value": f2["auc_cost_of_unseen_payer"],
                    "from": "audit2.json -> f2",
                },
                "payer_disjoint_auc_mean": {
                    "value": f2["payer_disjoint_auc_mean"],
                    "from": "audit2.json -> f2",
                },
                "payer_disjoint_auc_folds": {
                    "value": f2["payer_disjoint_auc_folds"],
                    "from": "audit2.json -> f2",
                },
            },
        },
    }


def main() -> None:
    man = json.loads((RAW / "MANIFEST.json").read_text(encoding="utf-8"))
    (EVID / "profiles").mkdir(parents=True, exist_ok=True)
    (EVID / "samples").mkdir(parents=True, exist_ok=True)

    # --- 1. re-hash every raw file and check it against the manifest
    files, all_ok = [], True
    for key, ds in man["datasets"].items():
        for f in ds["files"]:
            p = RAW / DATASETS[key]["folder"] / f["file"]
            if not p.exists():
                files.append({"dataset": key, "file": f["file"], "state": "MISSING"})
                all_ok = False
                continue
            got_size, got_hash = p.stat().st_size, sha256(p)
            ok = got_size == f["bytes"] and got_hash == f["sha256"]
            all_ok &= ok
            files.append(
                {
                    "dataset": key,
                    "file": f["file"],
                    "manifest_bytes": f["bytes"],
                    "actual_bytes": got_size,
                    "manifest_sha256": f["sha256"],
                    "actual_sha256": got_hash,
                    "manifest_rows": f.get("rows"),
                    "downloaded": f.get("downloaded"),
                    "state": "VERIFIED" if ok else "MISMATCH",
                }
            )
            print(f"  {'ok ' if ok else 'BAD'} {f['file'][:46]:48s} {got_size:>12,} bytes")

    # --- 2. load each dataset through the project's own loader and profile it
    loaded = {
        "uk_ppr": load_uk(),
        "us_ap": load_ok()[1],
        "ibm_ar": load_ibm(),
        "au_ptrs": load_au(),
    }
    profiles = {}
    for key, df in loaded.items():
        prof = profile(df, key)
        profiles[key] = {"rows": prof["rows_after_loading"], "columns": prof["columns"]}
        (EVID / "profiles" / f"{key}.json").write_text(json.dumps(prof, indent=2), encoding="utf-8")
        print(
            f"  profiled {key:9s} {prof['rows_after_loading']:>9,} rows x {prof['columns']:>2} cols"
        )

    # --- 3. publish a small sample where the licence allows it
    samples = {}
    for key, meta in DATASETS.items():
        target = (
            EVID / "samples" / f"{key}_sample.csv"
        )  # row count lives in verification.json, not the name
        if not meta["redistributable"]:
            samples[key] = {"published": False, "reason": meta["no_sample_reason"]}
            if target.exists():
                target.unlink()
            continue
        src = man["datasets"][key]["files"][0]
        p = RAW / meta["folder"] / src["file"]
        if p.suffix.lower() in (".xlsx", ".xls"):
            df = pd.read_excel(p, sheet_name=0, header=1, nrows=SAMPLE_ROWS)
        else:
            df = pd.read_csv(p, nrows=SAMPLE_ROWS, dtype=str, encoding="latin-1", low_memory=False)
        header = f"# {meta['attribution']}\n# Extract: the first {SAMPLE_ROWS} rows of {src['file']}, published as evidence under that licence.\n"
        target.write_text(header + df.to_csv(index=False), encoding="utf-8")
        samples[key] = {
            "published": True,
            "file": f"samples/{target.name}",
            "rows": int(len(df)),
            "of_source": src["file"],
            "attribution": meta["attribution"],
        }
        print(f"  sample   {key:9s} {len(df)} rows -> {target.name}")

    verification = {
        "generated": str(date.today()),
        "all_files_verified": bool(all_ok),
        "raw_bytes_total": sum(f.get("actual_bytes", 0) for f in files),
        "files": files,
        "loaded": profiles,
        "samples": samples,
        "a1_inputs": a1_inputs(),
    }
    (EVID / "verification.json").write_text(json.dumps(verification, indent=2), encoding="utf-8")
    print(
        f"\n{sum(1 for f in files if f['state'] == 'VERIFIED')}/{len(files)} files verified, "
        f"{verification['raw_bytes_total'] / 1e6:.1f} MB"
    )
    print(f"wrote {EVID / 'verification.json'}")


if __name__ == "__main__":
    main()
