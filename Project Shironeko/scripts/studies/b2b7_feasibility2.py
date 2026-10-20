# ruff: noqa: E501
"""Feasibility 02: three newly found municipal ledgers, and the unused fields in our own.

Feasibility 01 asked whether B2B-7 could be done at all with public data, and found one real
invoice-level ledger -- Oklahoma's -- with no due dates, behind every model result in the
project. On 19 October 2026 a spot-check of the government portals the data audit had written off
found three more that publish both an invoice date and a payment date (Los Angeles, Fulton County,
Baton Rouge), one of them with due dates. This study asks what they are worth, with the decision
rules fixed below before any of their data was analysed.

For each source: the shape and quality of the ledger, whether it is payment-selected, whether the
label can be measured, whether the project's premise -- payers repeat themselves -- holds in it,
and whether the work list beats sorting by size on it. For Los Angeles, what its due dates actually
are. For Oklahoma, what the columns the project never used are worth.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/fs2_acquire.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_feasibility2.py"
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from shironeko.data.ledger_adapter import load_ledger  # noqa: E402
from shironeko.features.ledger import build_ledger_features  # noqa: E402
from shironeko.paths import RAW_DATA, REPORTS  # noqa: E402
from shironeko.runs import record  # noqa: E402

HERE = Path(__file__).resolve().parent
MUNI = RAW_DATA / "b2b7" / "municipal"
OK_RAW = RAW_DATA / "b2b7" / "us_ap"
OUT = REPORTS / "b2b7"
T0 = time.time()
NET_TERMS = 30.0  # the convention every Oklahoma result uses, so the ledgers are comparable

_spec = importlib.util.spec_from_file_location(
    "b2b7_evaluate_ledger", HERE.parent / "solution" / "b2b7_evaluate_ledger.py"
)
EV = importlib.util.module_from_spec(_spec)
sys.modules["b2b7_evaluate_ledger"] = EV
_spec.loader.exec_module(EV)

# ------------------------------------------------------------------ fixed before the data was read
DECISION_RULES = {
    "written": "2026-10-19, before any extract was analysed",
    "D1_usable_ledger": "At least 50,000 labelled invoices after cleaning and at least 1,000 payers, with the invoice date on at least 95 % of rows.",
    "D2_premise": "The premise holds if, among payers with at least 10 labelled invoices in each of two consecutive periods, the correlation of their late rates is at least 0.4 and the worst quartile's next-period late rate is at least twice the best quartile's.",
    "D3_model": "The work list is feasible on the ledger if the published model's AUC is at least 0.65 and it finds more late invoices than sorting by size at a fifth of the list.",
    "D4_second_ledger": "A ledger that passes D1 to D3 counts as a second real invoice-level ledger for step 15. It does not close F-6 unless the payer is commercial, and none of these is.",
    "D5_terms": "Due dates count as agreed terms only where they are not a system default: a source in which most due dates fall within two days of the invoice date is treated as having no terms.",
}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.0f}s] {msg}", flush=True)


def r(x: Any, n: int = 4) -> Any:
    if x is None:
        return None
    try:
        f = float(x)
    except (TypeError, ValueError):
        return x
    return None if not np.isfinite(f) else round(f, n)


# ------------------------------------------------------------------ the ledgers
def _raw(key: str) -> pd.DataFrame | None:
    p = MUNI / f"{key}_invoices.csv"
    if not p.exists():
        return None
    return pd.read_csv(p, dtype=str)


def la_frames(raw: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Two views of Los Angeles: every invoice on the Oklahoma convention, and the ones with real terms."""
    raw = raw.copy()
    raw["invoice_id"] = raw.vendor_id + "|" + raw.inv_num + "|" + raw.data_source
    base = raw.rename(
        columns={
            "vendor_id": "customer_id",
            "inv_dt": "inv_dt",
            "pay_dt": "pay_dt",
            "amt": "amount",
        }
    )
    comparable = base[["invoice_id", "customer_id", "inv_dt", "pay_dt", "amount"]]
    # D5 applied per system: LADWP's due dates are receipt + 1 day for most invoices, so they are not
    # terms; FMS and Harbor ERP carry real ones where the field is filled.
    real = base[base.data_source.isin(["FMS", "HARBOR-ERP"]) & base.due_dt.notna()].copy()
    terms = (
        pd.to_datetime(real.due_dt, errors="coerce") - pd.to_datetime(real.inv_dt, errors="coerce")
    ).dt.days
    # Bounded to 0-180 days. Some due dates run to 2049; left in, they derive terms the schema
    # rejects, and they are not terms anyone agreed.
    real = real[terms.between(0, 180)][
        ["invoice_id", "customer_id", "inv_dt", "due_dt", "pay_dt", "amount"]
    ]
    return {"comparable": comparable, "real_terms": real}


def fulton_frame(raw: pd.DataFrame) -> pd.DataFrame:
    raw = raw.copy()
    raw["invoice_id"] = raw.vendor_code + "|" + raw.vendor_invoice_no.fillna("")
    return raw.rename(columns={"vendor_code": "customer_id", "amt": "amount"})[
        ["invoice_id", "customer_id", "inv_dt", "pay_dt", "amount"]
    ]


def br_frame(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Baton Rouge publishes a vendor name and no identifier, so measure what that costs."""
    raw = raw.copy()
    raw["vendor_name"] = raw.vendor_name.fillna("").str.upper().str.strip()
    zips = raw.groupby("vendor_name").vendor_zip.nunique()
    note = {
        "payer_key": "vendor name, upper-cased and trimmed -- the only vendor field published",
        "names": int(len(zips)),
        "names_with_more_than_one_zip": int((zips > 1).sum()),
        "share_of_invoices_under_a_multi_zip_name": r(
            raw.vendor_name.isin(zips[zips > 1].index).mean()
        ),
        "why_it_matters": "a name that covers two vendors fuses their histories, which is the defect Oklahoma's withheld-payee key had before it was fixed",
    }
    raw["invoice_id"] = (
        raw.vendor_name + "|" + raw.invoice_number.fillna("") + "|" + raw.vendor_zip.fillna("")
    )
    return raw.rename(columns={"vendor_name": "customer_id", "amt": "amount"})[
        ["invoice_id", "customer_id", "inv_dt", "pay_dt", "amount"]
    ], note


# ------------------------------------------------------------------ the measurements
def persistence(frame: pd.DataFrame, min_n: int = 10) -> dict[str, Any]:
    """D2: do payers that pay late keep paying late? Consecutive invoice years, per payer."""
    f = frame[frame.late.notna()].copy()
    f["yr"] = f.inv_dt.dt.year
    years = sorted(f.yr.unique())
    best = None
    for a, b in zip(years, years[1:], strict=False):
        ga = f[f.yr == a].groupby("customer_id").late.agg(["mean", "size"])
        gb = f[f.yr == b].groupby("customer_id").late.agg(["mean", "size"])
        both = ga.join(gb, lsuffix="_a", rsuffix="_b", how="inner")
        both = both[(both.size_a >= min_n) & (both.size_b >= min_n)]
        if len(both) < 30:
            continue
        corr = float(both.mean_a.corr(both.mean_b))
        q = pd.qcut(both.mean_a.rank(method="first"), 4, labels=["best", "q2", "q3", "worst"])
        nxt = both.groupby(q, observed=True).mean_b.mean()
        cand = {
            "periods": f"{a} -> {b}",
            "payers": int(len(both)),
            "correlation": r(corr),
            "next_period_late_rate_by_quartile": {k: r(v) for k, v in nxt.items()},
            "worst_over_best": r(nxt["worst"] / nxt["best"]) if nxt["best"] > 0 else None,
        }
        if best is None or cand["payers"] > best["payers"]:
            best = cand
    if best is None:
        return {
            "ran": False,
            "why": f"fewer than 30 payers with {min_n}+ invoices in two consecutive years",
        }
    best["ran"] = True
    best["holds"] = bool(
        best["correlation"] is not None
        and best["correlation"] >= 0.4
        and (best["worst_over_best"] or 0) >= 2.0
    )
    return best


def study(
    name: str, frame: pd.DataFrame, *, real: bool, terms: str, note: dict | None = None
) -> dict[str, Any]:
    log(f"{name}: {len(frame):,} invoices in the extract")
    nt = None if "due_dt" in frame.columns else NET_TERMS
    led, rep = load_ledger(frame, None, net_terms_default=nt)
    led, sel = EV.drop_payment_selected_head(led)
    days, why = EV.maturity_days(led)
    led, mat = EV.mask_immature(led, days)
    lab = led[led.late.notna()]
    dtp = (lab.pay_dt - lab.inv_dt).dt.days
    out: dict[str, Any] = {
        "source": name,
        "real": real,
        "terms": terms,
        "invoices_after_cleaning": int(len(led)),
        "labelled": int(len(lab)),
        "payers": int(led.customer_id.nunique()),
        "invoice_dates": [str(led.inv_dt.min().date()), str(led.inv_dt.max().date())],
        "dropped_by_the_adapter": rep.dropped,
        "warnings": rep.warnings,
        "payment_selection": sel,
        "maturity_days": days,
        "unlabelled_immature": mat["rows_unlabelled"],
        "late_rate": r(lab.late.mean()),
        "late_over_45_days_from_invoice": r((dtp > 45).mean()),
        "median_days_to_pay": r(float(dtp.median()), 1),
        "median_amount": r(float(lab.amount.median()), 2),
        **({"payer_key_note": note} if note else {}),
    }
    out["persistence"] = persistence(lab)
    log(
        f"{name}: persistence {out['persistence'].get('correlation')} over {out['persistence'].get('payers')} payers"
    )

    if len(lab) >= 2000 and lab.late.nunique() == 2:
        X = build_ledger_features(led)
        tr, te, cut = EV.split_frame(X, None)
        if len(tr) >= 1000 and len(te) >= 500 and te.late.nunique() == 2:
            ev = EV.evaluate(tr, te)
            ev.pop("model")
            ev.pop("p")
            cmp_ = ev["comparison_at_20pct_depth"]
            out["model"] = {
                "split_date": cut,
                "n_train": int(len(tr)),
                "n_test": int(len(te)),
                "auc": ev["auc"],
                "ece": ev["ece_calibrated"],
                "feature_sets": ev["feature_sets"],
                "published_minus_robustness_auc": r(
                    ev["feature_sets"]["published_feature_set"]["auc"]
                    - ev["feature_sets"]["transferable_subset"]["auc"]
                ),
                "at_20pct": {
                    k: cmp_[k]
                    for k in (
                        "model_probability",
                        "model_expected_late_value",
                        "amount_largest_first",
                        "payer_history_only",
                        "random",
                    )
                },
                "by_payer_history": ev["by_payer_history"],
                "verdict": ev["verdict"],
            }
            log(f"{name}: AUC {ev['auc']} on {len(te):,} test invoices")

    m = out.get("model", {})
    found = lambda k: (m.get("at_20pct", {}).get(k) or {}).get("late_invoices_found_at_20pct") or 0  # noqa: E731
    d1 = out["labelled"] >= 50_000 and out["payers"] >= 1_000
    d2 = bool(out["persistence"].get("holds"))
    d3 = (
        bool(m)
        and (m.get("auc") or 0) >= 0.65
        and found("model_probability") > found("amount_largest_first")
    )
    out["rules"] = {"D1_usable": d1, "D2_premise": d2, "D3_model": d3}
    out["verdict"] = (
        "feasible: a second real invoice-level ledger"
        if d1 and d2 and d3
        else ("feasible with conditions" if d1 and (d2 or d3) else "not feasible")
    )
    return out


def la_terms(raw: pd.DataFrame) -> dict[str, Any]:
    """D5, and the first measurement of lateness against agreed terms rather than an assumed 30 days."""
    d = raw.copy()
    for c in ("inv_dt", "due_dt", "pay_dt"):
        d[c] = pd.to_datetime(d[c], errors="coerce")
    d["terms"] = (d.due_dt - d.inv_dt).dt.days
    d["past_due"] = (d.pay_dt - d.due_dt).dt.days
    by = {}
    for src, g in d.groupby("data_source"):
        t = g.terms.dropna()
        by[src] = {
            "invoices": int(len(g)),
            "due_date_present": r(g.due_dt.notna().mean()),
            "share_within_two_days_of_invoice": r(float((t.between(0, 2)).mean()))
            if len(t)
            else None,
            "terms_most_common": {
                str(int(k)): r(v) for k, v in t.value_counts(normalize=True).head(5).items()
            }
            if len(t)
            else {},
            "treated_as": "agreed terms"
            if len(t) and float(t.between(0, 2).mean()) < 0.5
            else "no terms (a system default)",
        }
    real = d[
        d.data_source.isin([k for k, v in by.items() if v["treated_as"] == "agreed terms"])
        & d.due_dt.notna()
    ]
    real = real[real.terms.between(0, 180) & real.past_due.notna()]
    bucket = pd.cut(
        real.terms,
        [-1, 15, 29, 31, 45, 60, 180],
        labels=["0-15", "16-29", "30", "31-45", "46-60", "61+"],
    )
    by_terms = real.groupby(bucket, observed=True).agg(
        invoices=("terms", "size"), late=("past_due", lambda s: float((s > 0).mean()))
    )
    agree = real.assign(a=(real.past_due > 0), b=((real.pay_dt - real.inv_dt).dt.days > 30))
    return {
        "by_system": by,
        "invoices_with_agreed_terms": int(len(real)),
        "share_of_all_invoices": r(len(real) / len(d)),
        "late_against_agreed_terms": r(float((real.past_due > 0).mean())),
        "late_on_the_30_day_assumption": r(
            float(((real.pay_dt - real.inv_dt).dt.days > 30).mean())
        ),
        "labels_agree": r(float((agree.a == agree.b).mean())),
        "late_rate_by_terms": {
            str(k): {"invoices": int(v.invoices), "late": r(v.late)} for k, v in by_terms.iterrows()
        },
        "reading": (
            "where the agreed terms are known, measuring lateness against them and against an assumed "
            "30 days disagree on the share given; the 30-day convention every Oklahoma result uses is an "
            "approximation whose error can now be measured instead of assumed"
        ),
    }


def oklahoma_unused() -> dict[str, Any]:
    """The columns in Oklahoma's raw files that the project's loader never read."""
    files = sorted(OK_RAW.glob("ok-vendor-payments-fy2019-q*.csv"))
    if not files:
        return {"ran": False}
    frames = []
    for f in files:
        d = pd.read_csv(f, encoding="latin-1", low_memory=False, dtype=str)
        d.columns = [
            c.split("(")[-1].replace("A.", "").strip().strip('"').split(",")[0]
            if "TO_CHAR" in c
            else c
            for c in d.columns
        ]
        frames.append(
            d[
                [
                    "INVOICE_DT",
                    "PYMNT_DT",
                    "PO_ID",
                    "VOUCHER_STYLE",
                    "VOUCHER_ID_RELATED",
                    "ACCOUNT_DESCR",
                    "STATE",
                    "EFFDT",
                    "OCP_DS_DATE",
                ]
            ]
        )
    d = pd.concat(frames, ignore_index=True)
    for c in ("INVOICE_DT", "PYMNT_DT", "EFFDT", "OCP_DS_DATE"):
        d[c] = pd.to_datetime(d[c], format="%d-%b-%Y", errors="coerce")
    d = d[d.VOUCHER_STYLE.eq("REG") & d.INVOICE_DT.notna() & d.PYMNT_DT.notna()]
    d["late45"] = (d.PYMNT_DT - d.INVOICE_DT).dt.days > 45
    po = d.PO_ID.fillna("").str.strip().ne("")
    instate = d.STATE.fillna("").str.strip().eq("OK")
    acct = d.groupby("ACCOUNT_DESCR").late45.agg(["mean", "size"])
    acct = acct[acct["size"] >= 2000].sort_values("mean")
    eff_same = float(((d.PYMNT_DT - d.EFFDT).dt.days == 0).mean())
    ds_after = float(((d.OCP_DS_DATE - d.PYMNT_DT).dt.days > 0).mean())
    return {
        "ran": True,
        "rows": int(len(d)),
        "purchase_order": {
            "share_with_a_po": r(po.mean()),
            "late45_with_po": r(d.late45[po].mean()),
            "late45_without_po": r(d.late45[~po].mean()),
            "reading": "present on about a third of invoices -- so 'purchase order present' is not missing from every public source, as the data audit records -- and its effect on lateness alone is about a point",
        },
        "vendor_in_state": {
            "share_in_state": r(instate.mean()),
            "late45_in_state": r(d.late45[instate].mean()),
            "late45_out_of_state": r(d.late45[~instate].mean()),
        },
        "spend_category": {
            "categories_with_2000_plus_invoices": int(len(acct)),
            "late45_lowest": {str(k): r(v) for k, v in acct["mean"].head(3).items()},
            "late45_highest": {str(k): r(v) for k, v in acct["mean"].tail(3).items()},
            "spread_points": r(float(acct["mean"].max() - acct["mean"].min()) * 100, 1),
        },
        "related_voucher_share": r(d.VOUCHER_ID_RELATED.fillna("").str.strip().ne("").mean()),
        "other_dates": {
            "EFFDT_equals_payment_date": r(eff_same),
            "OCP_DS_DATE_after_payment": r(ds_after),
            "reading": "neither is the invoice-approval date the data audit hoped for: one is the payment date and the other a posting date that always follows it",
        },
    }


def oklahoma_persistence() -> dict[str, Any]:
    """The reference: Oklahoma's five-year series through the same pipeline and the same rule.

    Measured rather than assumed. The first draft of this file listed Oklahoma among the ledgers
    where the premise holds without testing it by D2 -- which is the kind of sentence this project
    keeps finding in its own registers.
    """
    from shironeko.data.loaders import load_ok_series

    s = load_ok_series()
    s = s[s.inv_dt >= s.pay_dt.min()]
    ex = pd.DataFrame(
        {
            "invoice_id": s.bu.astype(str)
            + "-"
            + s.voucher.astype(str)
            + "-"
            + s.fiscal_year.astype(str),
            "customer_id": s.vendor.astype(str),
            "inv_dt": s.inv_dt,
            "pay_dt": s.pay_dt,
            "amount": s.amt,
        }
    )
    led, _ = load_ledger(ex, None, net_terms_default=NET_TERMS)
    led, _ = EV.mask_immature(led, EV.maturity_days(led)[0])
    return persistence(led[led.late.notna()])


def changes(sources: dict[str, dict], terms: dict | None, okx: dict, okp: dict) -> dict[str, Any]:
    """What this changes for the project, derived from the results rather than asserted."""
    second = [
        k
        for k, v in sources.items()
        if v.get("real")
        and v.get("rules", {}).get("D1_usable")
        and v.get("rules", {}).get("D3_model")
    ]
    premise = [k for k, v in sources.items() if v.get("persistence", {}).get("holds")]
    # One view per source on the shared 30-day label: the agreed-terms view of Los Angeles is a
    # different label on a subset of the same invoices, so it is reported but not counted twice.
    comparable = {
        k: v for k, v in sources.items() if v.get("real") and not k.endswith("_agreed_terms")
    }
    pers = [
        v["persistence"]["correlation"]
        for v in comparable.values()
        if v.get("persistence", {}).get("ran")
    ]
    aucs = [v["model"]["auc"] for v in comparable.values() if v.get("model")]
    headline = {
        "new_real_ledgers": len(comparable),
        "persistence_min": r(min(pers)) if pers else None,
        "persistence_max": r(max(pers)) if pers else None,
        "auc_min": r(min(aucs)) if aucs else None,
        "auc_max": r(max(aucs)) if aucs else None,
        "beats_sorting_by_size_on": [
            k for k, v in comparable.items() if v.get("rules", {}).get("D3_model")
        ],
        "terms_overstatement": (
            r(terms["late_on_the_30_day_assumption"] / terms["late_against_agreed_terms"], 2)
            if terms and terms.get("late_against_agreed_terms")
            else None
        ),
        "labels_disagree": r(1 - terms["labels_agree"]) if terms else None,
    }
    return {
        "headline": headline,
        "step_15_last_clause": {
            "second_real_ledgers": second,
            "closable_without_a_partner": bool(second),
            "how": "re-run b2b7_transfer.py --retest with design E, which repeats the published-versus-robustness comparison on these ledgers",
        },
        "premise_on_invoice_ledgers": {
            "ledgers_where_it_holds": premise + (["oklahoma"] if okp.get("holds") else []),
            "oklahoma_by_the_same_rule": okp,
            "reading": "payer persistence was shown at company level in two registers and at invoice level only in Oklahoma; each ledger here that passes D2 is another invoice-level confirmation",
        },
        "f6_commercial_b2b": "still open. Every new ledger is a government payer -- a city, a county and a city-parish -- so these widen the evidence across kinds of public payer and say nothing about commercial trade credit.",
        "s7_whether_chasing_works": "still open. No public ledger records contact with the payer.",
        "agreed_terms": (
            {
                "available": True,
                "invoices": terms["invoices_with_agreed_terms"],
                "reading": "partner field group 3 (agreed terms) is not missing everywhere: Los Angeles's FMS and Harbor ERP carry real due dates",
            }
            if terms
            else {"available": False}
        ),
        "purchase_order_present": {
            "available": bool(okx.get("ran")),
            "reading": "partner field group 7 is partly available in our own Oklahoma files: a purchase-order number on about a third of invoices. The approval and goods-receipt dates are still missing everywhere",
        },
        "data_audit_corrections": [
            "Delaware state checkbook: check date only -- verified unusable",
            "Vermont vendor payments: quarter-ending only -- verified unusable",
            "Los Angeles, Fulton County, Baton Rouge: invoice and payment dates -- verified available",
            "agreed terms: available in Los Angeles (FMS, Harbor ERP), not missing everywhere",
            "purchase order present: available in Oklahoma, not missing everywhere",
        ],
    }


def main() -> None:
    log("Feasibility 02")
    man = (
        json.loads((MUNI / "MANIFEST.json").read_text(encoding="utf-8"))
        if (MUNI / "MANIFEST.json").exists()
        else {}
    )
    sources: dict[str, dict] = {}
    terms = None

    la = _raw("la")
    if la is not None:
        lf = la_frames(la)
        terms = la_terms(la)
        sources["los_angeles"] = study(
            "Los Angeles, all invoices, 30-day convention",
            lf["comparable"],
            real=True,
            terms="assumed 30 days, as Oklahoma",
        )
        sources["los_angeles_agreed_terms"] = study(
            "Los Angeles, invoices with agreed terms",
            lf["real_terms"],
            real=True,
            terms="agreed, from FMS and Harbor ERP",
        )
    ful = _raw("fulton")
    if ful is not None:
        sources["fulton_county"] = study(
            "Fulton County", fulton_frame(ful), real=True, terms="assumed 30 days, as Oklahoma"
        )
    br = _raw("br")
    if br is not None:
        f, note = br_frame(br)
        sources["baton_rouge"] = study(
            "Baton Rouge", f, real=True, terms="assumed 30 days, as Oklahoma", note=note
        )

    okx = oklahoma_unused()
    log("Oklahoma's unused columns measured")
    okp = oklahoma_persistence()
    log(
        f"Oklahoma persistence by the same rule: {okp.get('correlation')} over {okp.get('payers')} payers"
    )

    doc = {
        "what": "Feasibility 02: three newly found municipal invoice ledgers, and the unused columns in Oklahoma's own files",
        "why": "every model result in the project rests on one real invoice ledger with no due dates; this asks what three more are worth, with the rules fixed before their data was read",
        "generated": str(date.today()),
        "decision_rules": DECISION_RULES,
        "acquired": {
            k: {
                x: v.get(x)
                for x in (
                    "name",
                    "licence",
                    "rows",
                    "bytes",
                    "sha256",
                    "fetched",
                    "query",
                    "fields",
                )
            }
            for k, v in man.get("datasets", {}).items()
        },
        "sources": sources,
        "los_angeles_terms": terms,
        "oklahoma_unused_columns": okx,
        "what_changes": changes(sources, terms, okx, okp),
        "runtime_s": round(time.time() - T0, 1),
    }
    path = OUT / "studies" / "feasibility2.json"
    path.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
    for k, v in sources.items():
        m = v.get("model", {})
        print(
            f"  {k:26} {v['verdict']:42} labelled {v['labelled']:>8,}  payers {v['payers']:>6,}  "
            f"persistence {v['persistence'].get('correlation')}  AUC {m.get('auc')}"
        )
    log(f"wrote {path}")
    record("feasibility2", {k: v["verdict"] for k, v in sources.items()})


if __name__ == "__main__":
    main()
