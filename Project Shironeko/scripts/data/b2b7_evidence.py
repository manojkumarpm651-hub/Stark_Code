# ruff: noqa: E501
"""Build the evidence folder: proof of the data this project required and used.

The raw data is 2.70 GB and is deliberately never committed. What can be committed is
evidence that it exists, that it is the file the manifest claims, that the project's own
loaders read it, and what is in it. This script produces that, under evidence/:

Audit 03 (V-4) found this folder covering 529.7 MB -- the four datasets phase A1 used -- and
none of the 2.18 GB fiscal-year series that arrived a day later, on which every finding since
rests: the base-rate movement, the agency-against-payee decay split, every actionable monitor
threshold and the committed CI fixture. A folder whose job is to prove which data was used had
stopped covering the data being used. The series is now re-hashed, loaded, profiled per fiscal
year and sampled on its second layout, and the figures A2 and A3 published are traced back to
the key they came from the same way A1's are.

  VERIFICATION.md / verification.json  every raw file re-hashed now and checked against the
                                       manifest, plus what the project's own loader makes of it
  profiles/<dataset>.json              column-level profile of the loaded frame: dtype, nulls,
                                       distinct values, date range, numeric range
  samples/<dataset>.csv                the first rows of the raw file, for the three sources
                                       whose licence permits redistribution -- never for IBM
  a1_inputs.json                       the figures Phase A1 used, each traced to the file and
                                       key it came from, so a claim in a document can be
                                       followed back to the data
  profiles/us_ap_series.json           the five-year series: per-fiscal-year rows, late rates
                                       and withheld-payee share, through load_ok_series
  samples/us_ap_series_sample.csv      25 rows of a FY2020 file -- the wide 51-column layout,
                                       which is the one phase A2 had to harmonise
  phase_inputs.json                    the same tracing for the figures A2 and A3 published

Licence discipline is the point of the samples, not an afterthought. UK (Open Government
Licence v3.0), Oklahoma (Creative Commons Attribution) and Australia (CC BY 4.0) all permit
redistribution with attribution, so a small extract is published with its attribution. The
IBM file is demonstration data with no licence on the mirror the project took it from, and
our own manifest says not to redistribute it -- so it gets a checksum and a profile and no
rows at all.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/b2b7_evidence.py"
"""

from __future__ import annotations

import hashlib
import json
from datetime import date

import pandas as pd
from shironeko.data.loaders import load_au, load_ibm, load_ok, load_ok_series, load_uk
from shironeko.paths import PROJECT_ROOT, RAW_DATA, REPORTS

RAW = RAW_DATA / "b2b7"
SERIES = RAW / "us_ap_series"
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
    h = json.loads((OUT / "audits" / "hardening.json").read_text(encoding="utf-8"))
    b = json.loads((OUT / "studies" / "behaviour.json").read_text(encoding="utf-8"))
    a = json.loads((OUT / "audits" / "audit2.json").read_text(encoding="utf-8"))
    did, pr, f2 = h["uk"]["did"], b["uk"]["practices_median_late"], a["f2"]
    return {
        "step_9_behaviour_01_m10_correction": {
            "source_dataset": "uk_ppr",
            "new_data_required": "none",
            "root_cause": "scripts/documents/build_behaviour_01.py read behaviour.json and results.json only. The difference-in-differences correction has been in hardening.json since 20 September 2026 and the document builder never imported it, so the prose could not have reflected it.",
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


def series_files() -> dict:
    """Re-hash the fiscal-year series against its own manifest, grouped by year.

    FY2022 is in the folder and not in the study: it was downloaded, inspected and disqualified
    (three partial month stubs and one differently generated export). Its files are kept and
    reported as excluded, because the evidence for a disqualification is the file that was
    disqualified.

    FY2008-FY2016 arrived in phase A11 for the long series, which judges each by its own rules
    (reports/b2b7/studies/long_series.json). 'In the study' still means the five-year study; a year
    the long series reads says so separately, and a year it left out carries its reason.
    """
    man = json.loads((SERIES / "MANIFEST.json").read_text(encoding="utf-8"))
    comparable = set(man["comparable_years"])
    long_path = OUT / "studies" / "long_series.json"
    long_reg = json.loads(long_path.read_text(encoding="utf-8")) if long_path.exists() else {}
    long_years = set(long_reg.get("series_years", []))
    long_out = {
        str(c["fiscal_year"]): c["why_left_out"]
        for c in long_reg.get("comparability", [])
        if c.get("why_left_out")
    }
    years: dict[str, dict] = {}
    rows, all_ok = [], True
    for f in man["files"]:
        fy = int(f["fiscal_year"])
        path = SERIES / f["file"]
        rec = {
            "fiscal_year": fy,
            "file": f["file"],
            "layout": f["layout"],
            "in_the_study": fy in comparable,
            "in_the_long_series": fy in long_years,
        }
        if not path.exists():
            rec["state"] = "MISSING"
            all_ok = False
        else:
            got_size, got_hash = path.stat().st_size, sha256(path)
            ok = got_size == f["bytes"] and got_hash == f["sha256"]
            all_ok &= ok
            rec |= {
                "manifest_bytes": f["bytes"],
                "actual_bytes": got_size,
                "manifest_sha256": f["sha256"],
                "actual_sha256": got_hash,
                "state": "VERIFIED" if ok else "MISMATCH",
            }
        rows.append(rec)
        y = years.setdefault(
            str(fy),
            {
                "files": 0,
                "bytes": 0,
                "in_the_study": fy in comparable,
                "in_the_long_series": fy in long_years,
                "layout": f["layout"],
            },
        )
        y["files"] += 1
        y["bytes"] += rec.get("actual_bytes", 0)
    print(
        f"  series   {sum(1 for r in rows if r['state'] == 'VERIFIED')}/{len(rows)} files verified, "
        f"{sum(r.get('actual_bytes', 0) for r in rows) / 1e9:.2f} GB"
    )
    return {
        "all_files_verified": bool(all_ok),
        "licence": man["licence"],
        "fiscal_years_in_the_study": sorted(comparable),
        "fiscal_years_held_but_excluded": sorted(
            {int(f["fiscal_year"]) for f in man["files"]} - comparable
        ),
        "exclusion_reasons": man["fiscal_years_excluded"],
        "fiscal_years_in_the_long_series": sorted(long_years),
        "left_out_of_the_long_series": long_out,
        "fy2019_held_elsewhere": man["fiscal_years_already_held"],
        "layouts": man["layouts"],
        "bytes_total": sum(r.get("actual_bytes", 0) for r in rows),
        "bytes_in_the_study": sum(r.get("actual_bytes", 0) for r in rows if r["in_the_study"]),
        "by_fiscal_year": years,
        "files": rows,
    }


def series_profile() -> dict:
    """Load the series through the project's own loader and profile it by fiscal year.

    The point is the loader, not the numbers: a checksum proves a file is intact, and only
    reading it through load_ok_series proves the two published layouts harmonise into one frame
    the features can read.
    """
    inv = load_ok_series()
    prof = profile(inv, "us_ap_series")
    per_year = {}
    for fy, g in inv.groupby("fiscal_year"):
        per_year[str(int(fy))] = {
            "invoices": int(len(g)),
            "payees": int(g.vendor.nunique()),
            "late45_rate": round(float(g.late45.mean()), 4),
            "withheld_payee_share": round(float(g.vendor_masked.mean()), 4),
            "days_median": float(g.days.median()),
            "inv_dt_range": [str(g.inv_dt.min().date()), str(g.inv_dt.max().date())],
        }
    prof["per_fiscal_year"] = per_year
    prof["loaded_by"] = "shironeko.data.loaders.load_ok_series"
    return prof


def phase_inputs() -> dict:
    """The figures phases A2 and A3 published, each traced to the file and key it came from."""
    d = json.loads((OUT / "studies" / "drift.json").read_text(encoding="utf-8"))
    m = json.loads((OUT / "solution" / "monitor.json").read_text(encoding="utf-8"))
    fx = json.loads(
        (PROJECT_ROOT / "tests" / "fixtures" / "ok_fy2019_sample.json").read_text(encoding="utf-8")
    )
    wd, decay = d["what_decays"], d["decay_by_model_age_years"]
    return {
        "step_2_phase_a2_the_series": {
            "source_dataset": "us_ap_series",
            "new_data_required": "28 files, 2.18 GB, acquired 3 October 2026 under the same CC-BY licence as FY2019",
            "figures": {
                "invoices_in_the_series": {
                    "value": sum(y["invoices"] for y in d["per_year"]),
                    "from": "drift.json -> sum(per_year[].invoices)",
                },
                "late45_min": {
                    "value": d["drift"]["late45_min"],
                    "from": "drift.json -> drift.late45_min",
                },
                "late45_max": {
                    "value": d["drift"]["late45_max"],
                    "from": "drift.json -> drift.late45_max",
                },
                "auc_in_year": {
                    "value": decay["auc"]["0"]["mean_auc"],
                    "from": "drift.json -> decay_by_model_age_years.auc['0'].mean_auc",
                },
                "auc_one_year_later": {
                    "value": decay["auc"]["1"]["mean_auc"],
                    "from": "drift.json -> decay_by_model_age_years.auc['1'].mean_auc",
                },
                "agency_history_auc_lost": {
                    "value": wd["agency_history_lost"],
                    "from": "drift.json -> what_decays.agency_history_lost",
                },
                "payee_history_auc_lost": {
                    "value": wd["payee_history_lost"],
                    "from": "drift.json -> what_decays.payee_history_lost",
                },
            },
        },
        "step_5_phase_a3_the_monitor": {
            "source_dataset": "us_ap_series",
            "new_data_required": "none; the thresholds are read from the A2 measurements",
            "figures": {
                "base_rate_alert_relative": {
                    "value": d["recommendations"]["base_rate_alert_relative"],
                    "from": "drift.json -> recommendations.base_rate_alert_relative",
                },
                "top_decile_gap_after_one_year": {
                    "value": decay["top_decile_gap"]["1"]["mean_gap"],
                    "from": "drift.json -> decay_by_model_age_years.top_decile_gap['1'].mean_gap",
                },
                "trained_on_fiscal_year": {
                    "value": m["trained_on_fiscal_year"],
                    "from": "monitor.json -> trained_on_fiscal_year",
                },
                "quiet_in_the_training_year": {
                    "value": m["self_check"]["quiet_in_the_training_year"],
                    "from": "monitor.json -> self_check.quiet_in_the_training_year",
                },
                "calibration_alarm_years": {
                    "value": m["self_check"]["calibration_alarm_years"],
                    "from": "monitor.json -> self_check.calibration_alarm_years",
                },
                "base_rate_alarm_years": {
                    "value": m["self_check"]["base_rate_alarm_years"],
                    "from": "monitor.json -> self_check.base_rate_alarm_years",
                },
            },
        },
        "step_8_phase_a3_the_ci_fixture": {
            "source_dataset": "us_ap (FY2019)",
            "new_data_required": "none; cut from data already held",
            "figures": {
                "rows": {
                    "value": fx["rows"],
                    "from": "tests/fixtures/ok_fy2019_sample.json -> rows",
                },
                "sha256": {
                    "value": fx["sha256"],
                    "from": "tests/fixtures/ok_fy2019_sample.json -> sha256",
                },
                "late45_rate": {"value": fx["late45_rate"], "from": "the fixture metadata"},
                "withheld_payee_share": {
                    "value": fx["withheld_payee_share"],
                    "from": "the fixture metadata",
                },
                "anonymisation": {"value": fx["anonymisation"], "from": "the fixture metadata"},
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

    # --- 1b. the fiscal-year series, which this folder did not cover until Audit 03 (V-4)
    series = series_files()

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

    series_prof = series_profile()
    (EVID / "profiles" / "us_ap_series.json").write_text(
        json.dumps(series_prof, indent=2), encoding="utf-8"
    )
    print(
        f"  profiled us_ap_series {series_prof['rows_after_loading']:>9,} rows x "
        f"{series_prof['columns']:>2} cols over {len(series_prof['per_fiscal_year'])} fiscal years"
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

    # one sample from the second layout: the FY2020 wide export, which is the file phase A2 had
    # to harmonise against the quarterly one. Same publisher, same CC-BY licence as FY2019.
    wide = next(
        (f for f in series["files"] if f["layout"] == "wide_51col" and f["state"] == "VERIFIED"),
        None,
    )
    if wide:
        src = SERIES / wide["file"]
        df = pd.read_csv(src, nrows=SAMPLE_ROWS, dtype=str, encoding="latin-1", low_memory=False)
        attribution = DATASETS["us_ap"]["attribution"]
        target = EVID / "samples" / "us_ap_series_sample.csv"
        target.write_text(
            f"# {attribution}\n# Extract: the first {SAMPLE_ROWS} rows of {wide['file']} "
            f"(FY{wide['fiscal_year']}, the 51-column layout), published as evidence under that licence.\n"
            + df.to_csv(index=False),
            encoding="utf-8",
        )
        samples["us_ap_series"] = {
            "published": True,
            "file": f"samples/{target.name}",
            "rows": int(len(df)),
            "of_source": wide["file"],
            "layout": wide["layout"],
            "why_this_file": "the second published layout, which is the one A2 had to harmonise",
            "attribution": attribution,
        }
        print(f"  sample   us_ap_series {len(df)} rows -> {target.name}")

    verification = {
        "generated": str(date.today()),
        "all_files_verified": bool(all_ok and series["all_files_verified"]),
        "raw_bytes_total": sum(f.get("actual_bytes", 0) for f in files) + series["bytes_total"],
        "raw_bytes_by_part": {
            "four_datasets": sum(f.get("actual_bytes", 0) for f in files),
            "fiscal_year_series": series["bytes_total"],
            "of_which_in_the_study": series["bytes_in_the_study"],
        },
        "files": files,
        "series": series,
        "loaded": profiles,
        "series_profile": {
            "rows": series_prof["rows_after_loading"],
            "columns": series_prof["columns"],
            "per_fiscal_year": series_prof["per_fiscal_year"],
        },
        "samples": samples,
        "a1_inputs": a1_inputs(),
        "phase_inputs": phase_inputs(),
    }
    (EVID / "verification.json").write_text(json.dumps(verification, indent=2), encoding="utf-8")
    n_ok = sum(1 for f in files if f["state"] == "VERIFIED") + sum(
        1 for f in series["files"] if f["state"] == "VERIFIED"
    )
    print(
        f"\n{n_ok}/{len(files) + len(series['files'])} files verified, "
        f"{verification['raw_bytes_total'] / 1e9:.2f} GB"
    )
    print(f"wrote {EVID / 'verification.json'}")


if __name__ == "__main__":
    main()
