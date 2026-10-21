# ruff: noqa: E501
"""Step 15: re-test the feature-transfer defect, on more than one draw.

On 15 October the generic ledger evaluator, run on Oklahoma's FY2019 payment file, found the
published 23-feature set scoring AUC 0.485 against 0.749 for a subset that excludes eight
features, with the published set predicting 77 % late where the base rate was 23 %. The
explanation given was extrapolation: features that grow with the calendar put the test period
outside the training range, and a tree clamps rather than extrapolates. That was one file, one
split and one seed, and it went into the README and a commit message.

Two things found on 18 October, before this file was written, make that explanation doubtful.

* The FY2019 file is selected on *payment* date at both ends. An invoice issued in 2017 appears
  in a FY2019 payment file only if it was paid a year late, so all 3,627 invoices issued from
  2017 Q3 to 2018 Q1 are late -- a late rate of exactly 1.000. The evaluator's maturity mask
  removed the censored tail and kept this head in the training set, which teaches a model that
  an early position in the file means late.
* The feature-drift block the evaluator printed found only 5.8 % of test rows outside the
  training range on its worst feature. Clamping that share is hard to square with an AUC falling
  from 0.75 to 0.49.

So this is built to discriminate between the explanations rather than to confirm either, and
the decision rule below is fixed before any number exists. Four designs:

  A  the demo exactly as published, reproduced, over three seeds
  B  the same file and the same test set with the payment-selected head removed
  C  the five-year series in invoice-year cohorts, both selections removed, four year pairs
  D  IBM's accounts-receivable sample -- reported, and not counted as a real ledger, because the
     project's own manifest records it as demonstration data

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_transfer.py"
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
from shironeko.data.loaders import load_ibm, load_ok_series  # noqa: E402
from shironeko.features.ledger import FEATURES, build_ledger_features  # noqa: E402
from shironeko.models.late_payment import LatePaymentModel  # noqa: E402
from shironeko.paths import REPORTS  # noqa: E402
from shironeko.runs import record  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

OUT = REPORTS / "b2b7"
HERE = Path(__file__).resolve().parent
T0 = time.time()

# One definition of the evaluator's pieces, imported rather than copied, so the reproduction in
# design A is the evaluator's computation and not a second implementation of it.
_spec = importlib.util.spec_from_file_location(
    "b2b7_evaluate_ledger", HERE.parent / "solution" / "b2b7_evaluate_ledger.py"
)
EV = importlib.util.module_from_spec(_spec)
sys.modules["b2b7_evaluate_ledger"] = EV
_spec.loader.exec_module(EV)

# The eight excluded features, split by mechanism. The 15 October grouping lumped them together
# as "growing with the calendar", which three of them do not do: month, the due weekday and the
# December-January flag are cyclic and cannot leave the training range, and a trailing-window
# count is bounded by its window. Only the accumulating four can extrapolate. If the defect is
# extrapolation, removing those four should recover the gap; if it is something else, it should
# not, and the ablation is what tells the two apart.
ACCUMULATING = ("rel_age_days", "open_n", "open_amt", "h_n")
CYCLIC = ("month", "due_dow", "dec_jan")
SETS = {
    "published": list(FEATURES),
    "minus_accumulating": [f for f in FEATURES if f not in ACCUMULATING],
    "minus_cyclic": [f for f in FEATURES if f not in CYCLIC],
    "transferable": list(EV.TRANSFERABLE),
}
SEEDS = (42, 7, 2026)
COHORT_CAP = 120_000  # b2b7_drift's PER_YEAR_CAP, so design C is comparable with drift.json
NET_TERMS = 30.0  # the demo's declared default; Oklahoma publishes no due date

# ------------------------------------------------------------------ fixed before running
DECISION_RULE = {
    "written": "2026-10-18, before any result in this file existed",
    "gap": "AUC of the transferable subset minus AUC of the published set, both calibrated",
    "R1_reproduction": "Design A's gap must exceed 0.15 at every seed, or the published number is not reproducible and is withdrawn on that ground alone.",
    "R2_selection": "If design B's gap is less than half of design A's, the payment-selected head carries most of the effect, and the extrapolation explanation is withdrawn.",
    "R3_clean_transfer": "Across design C's year pairs: a gap above 0.05 in every pair means a transfer defect survives clean data; a gap below 0.02 in at least three of four means it does not; anything else is mixed and reported as such.",
    "R4_component": "Whichever ablation recovers at least 80 % of the gap names the features that carry it. If none does, the effect is not attributable to one group.",
    "R5_generalisation": "A second real invoice-level ledger is required to generalise. None is held: IBM is demonstration data by the project's own manifest and is reported but not counted.",
    # Added 19 October, before design E's data was analysed. R5 was written when no second real
    # ledger existed; three were found that day (Feasibility 02), and this is the test they get.
    "R6_second_real_ledger": "Design E repeats the comparison on each municipal ledger with both selections removed, in consecutive invoice-year cohorts. A gap above 0.05 in any pair means a transfer defect exists after all and the withdrawal is revisited; a gap at or below 0.02 in every pair means the withdrawal generalises beyond Oklahoma.",
}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:7.0f}s] {msg}", flush=True)


def r(x: Any, n: int = 4) -> Any:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return None
    return round(float(x), n)


def fit_score(tr: pd.DataFrame, te: pd.DataFrame, feats: list[str], seed: int) -> dict[str, Any]:
    """Raw and calibrated AUC separately, because they answer different questions.

    Raw AUC is the ranking. Calibrated AUC is the ranking after isotonic mapping, which is
    monotone but flat in places, so it can only lose ranking by creating ties -- and a calibrator
    that clips most of a test set to one value creates a great many. A gap that lives in the
    calibrated figure and not the raw one is a calibration collapse, not a ranking failure, and
    those have different fixes.
    """
    m = LatePaymentModel(features=feats, seed=seed).fit(
        tr, tr.late, tr.days_late.fillna(0), tr.inv_dt
    )
    y = te.late.to_numpy(int)
    pc = m.predict_proba(te)
    pr = m.predict_proba(te, calibrated=False)
    ok = 0 < y.sum() < len(y)
    return {
        "auc": r(roc_auc_score(y, pc)) if ok else None,
        "auc_raw": r(roc_auc_score(y, pr)) if ok else None,
        "ece": r(EV.ece(y, pc)),
        "mean_predicted": r(float(pc.mean())),
        "base_rate": r(float(y.mean())),
        "share_tied_at_top": r(float((pc >= pc.max() - 1e-12).mean())),
    }


def gap(res: dict[str, Any]) -> float | None:
    a, b = res.get("transferable", {}).get("auc"), res.get("published", {}).get("auc")
    return None if a is None or b is None else r(a - b)


def recovered(res: dict[str, Any], name: str) -> float | None:
    """Share of the published-to-transferable gap an ablation recovers on its own."""
    g = gap(res)
    s, p = res.get(name, {}).get("auc"), res.get("published", {}).get("auc")
    if not g or s is None or p is None or abs(g) < 0.01:
        return None
    return r((s - p) / g, 3)


# ------------------------------------------------------------------ A and B: the FY2019 file
def demo_frame(drop_head: bool, maturity: int | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """The FY2019 file through the evaluator's own path.

    ``maturity`` pins the immature-invoice threshold instead of deriving it. Design B needs that:
    the threshold is the 95th percentile of days late, and the head being removed is 64 % late
    and much of it very late, so deriving it afresh lowers it and labels some 50,000 more recent
    invoices. The first run of this file did exactly that, and a test set of 160,073 against
    design A's 110,566 is not the identical test set the comparison claims.
    """
    ex, mapping, _ = EV.oklahoma_demo()
    first_pay = pd.to_datetime(ex["Paid Date"]).min()
    note: dict[str, Any] = {"rows_in": int(len(ex)), "first_payment_in_file": str(first_pay.date())}
    if drop_head:
        head = pd.to_datetime(ex["Invoice Date"]) < first_pay
        note |= {
            "head_rows_removed": int(head.sum()),
            "why": f"issued before the first payment in the file ({first_pay.date()}), so present only because paid late",
        }
        ex = ex[~head].copy()
    frame, _ = load_ledger(ex, mapping, net_terms_default=NET_TERMS)
    days = maturity if maturity is not None else EV.maturity_days(frame)[0]
    frame, mat = EV.mask_immature(frame, days)
    note |= {
        "maturity_days": days,
        "maturity_pinned": maturity is not None,
        "rows_unlabelled_immature": mat["rows_unlabelled"],
    }
    return build_ledger_features(frame), note


def design_a() -> dict[str, Any]:
    log("A: reproducing the demo as published")
    X, note = demo_frame(drop_head=False)
    tr, te, cut = EV.split_frame(X, None)
    log(f"A: split at {cut}, train {len(tr):,}, test {len(te):,}")
    by_seed = {}
    for seed in SEEDS:
        sets = SETS if seed == SEEDS[0] else {k: SETS[k] for k in ("published", "transferable")}
        res = {}
        for name, feats in sets.items():
            res[name] = fit_score(tr, te, feats, seed)
            log(
                f"A seed {seed} {name:18} AUC {res[name]['auc']} raw {res[name]['auc_raw']} mean_p {res[name]['mean_predicted']}"
            )
        by_seed[str(seed)] = res
    head = tr.inv_dt < pd.Timestamp(note["first_payment_in_file"])
    return {
        "design": "A",
        "what": "the demo exactly as published: FY2019 payment file, invoice-date split, censored tail masked, payment-selected head kept",
        "ledger": "Oklahoma vendor payments",
        "real": True,
        "split_date": cut,
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "head_rows_in_training": int(head.sum()),
        "head_late_rate_in_training": r(float(tr.loc[head, "late"].mean())) if head.any() else None,
        "by_seed": by_seed,
        "gap_by_seed": {s: gap(v) for s, v in by_seed.items()},
        "recovered_by": {
            k: recovered(by_seed[str(SEEDS[0])], k) for k in ("minus_accumulating", "minus_cyclic")
        },
        **note,
    }


def design_b(cut: str, maturity: int, n_test_a: int) -> dict[str, Any]:
    log("B: same file, same test set, payment-selected head removed")
    X, note = demo_frame(drop_head=True, maturity=maturity)
    # A's cut and A's maturity, so the test rows are A's test rows and only training changes.
    tr, te, _ = EV.split_frame(X, cut)
    log(f"B: split at {cut}, maturity pinned at {maturity} d, train {len(tr):,}, test {len(te):,}")
    if len(te) != n_test_a:
        raise SystemExit(
            f"B's test set has {len(te):,} rows against A's {n_test_a:,}: the comparison would not be "
            "controlled, so it is refused rather than reported"
        )
    res = {}
    for name, feats in SETS.items():
        res[name] = fit_score(tr, te, feats, SEEDS[0])
        log(
            f"B {name:18} AUC {res[name]['auc']} raw {res[name]['auc_raw']} mean_p {res[name]['mean_predicted']}"
        )
    return {
        "design": "B",
        "what": "design A with the payment-selected head removed and the split date held fixed, so the test set is identical and only the training data differs",
        "ledger": "Oklahoma vendor payments",
        "real": True,
        "split_date": cut,
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "results": res,
        "gap": gap(res),
        "recovered_by": {k: recovered(res, k) for k in ("minus_accumulating", "minus_cyclic")},
        **note,
    }


# ------------------------------------------------------------------ C: the five-year series
def invoice_fy(d: pd.Series) -> pd.Series:
    """Oklahoma's fiscal year runs July to June, so July 2016 opens FY2017."""
    return d.dt.year + (d.dt.month >= 7).astype(int)


def design_c() -> list[dict[str, Any]]:
    """Cohorts by the year an invoice was *issued*, not the year it was paid.

    The fiscal-year files are payment files, so a file-year split carries the same selection at
    each end of every year. Re-cohorting by issue date and dropping the invoices issued before the
    first payment in the series removes the head; masking the immature invoices removes the tail.
    What is left is as close to an invoice-complete ledger as public data gets.
    """
    log("C: loading the five-year series")
    s = load_ok_series()
    first_pay = s.pay_dt.min()
    head = s.inv_dt < first_pay
    log(f"C: {len(s):,} rows; dropping {int(head.sum()):,} issued before {first_pay.date()}")
    s = s[~head].copy()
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
    del s
    frame, rep = load_ledger(ex, None, net_terms_default=NET_TERMS)
    del ex
    days, _ = EV.maturity_days(frame)
    frame, mat = EV.mask_immature(frame, days)
    log(
        f"C: {len(frame):,} rows after the adapter; maturity {days} d, {mat['rows_unlabelled']:,} unlabelled; building features"
    )
    X = build_ledger_features(frame)
    del frame
    X["cohort"] = invoice_fy(X.inv_dt)
    # Deduplicated: `amount` is itself a feature, and listing it twice gave the frame two
    # columns of that name, which LightGBM refused after a three-minute feature build.
    keep = list(dict.fromkeys([*FEATURES, "late", "days_late", "inv_dt", "amount", "cohort"]))
    X = X[keep]
    log(f"C: features built on {len(X):,} rows; cohorts {sorted(X.cohort.unique())}")

    out = []
    cohorts = sorted(int(c) for c in X.cohort.unique())
    for a, b in zip(cohorts, cohorts[1:], strict=False):
        tr = X[(X.cohort == a) & X.late.notna()]
        te = X[(X.cohort == b) & X.late.notna()]
        if len(tr) < 5000 or len(te) < 5000:
            log(f"C FY{a}->FY{b}: too few labelled rows, skipped")
            continue
        tr = tr.sample(n=min(len(tr), COHORT_CAP), random_state=SEEDS[0])
        te = te.sample(n=min(len(te), COHORT_CAP), random_state=SEEDS[0])
        res = {}
        for name, feats in SETS.items():
            res[name] = fit_score(tr, te, feats, SEEDS[0])
            log(
                f"C FY{a}->FY{b} {name:18} AUC {res[name]['auc']} raw {res[name]['auc_raw']} mean_p {res[name]['mean_predicted']}"
            )
        out.append(
            {
                "design": "C",
                "ledger": "Oklahoma vendor payments",
                "real": True,
                "year_pair": f"FY{a}->FY{b}",
                "n_train": int(len(tr)),
                "n_test": int(len(te)),
                "results": res,
                "gap": gap(res),
                "recovered_by": {
                    k: recovered(res, k) for k in ("minus_accumulating", "minus_cyclic")
                },
            }
        )
    return out


# ------------------------------------------------------------------ D: IBM, demonstration data
def design_d() -> dict[str, Any]:
    log("D: IBM accounts-receivable sample (demonstration data)")
    d = load_ibm()
    mapping = {
        "invoiceNumber": "invoice_id",
        "customerID": "customer_id",
        "InvoiceDate": "inv_dt",
        "DueDate": "due_dt",
        "SettledDate": "pay_dt",
        "InvoiceAmount": "amount",
        "Disputed": "disputed",
    }
    frame, _ = load_ledger(d[list(mapping)], mapping)
    X = build_ledger_features(frame)
    tr, te, cut = EV.split_frame(X, None)
    res = {name: fit_score(tr, te, SETS[name], SEEDS[0]) for name in ("published", "transferable")}
    # 536 test invoices is too few for a point estimate to mean much, so bootstrap the gap.
    y = te.late.to_numpy(int)
    mp = LatePaymentModel(features=SETS["published"], seed=SEEDS[0]).fit(
        tr, tr.late, tr.days_late.fillna(0), tr.inv_dt
    )
    mt = LatePaymentModel(features=SETS["transferable"], seed=SEEDS[0]).fit(
        tr, tr.late, tr.days_late.fillna(0), tr.inv_dt
    )
    pp, pt = mp.predict_proba(te), mt.predict_proba(te)
    rng = np.random.default_rng(SEEDS[0])
    gaps = []
    for _ in range(1000):
        i = rng.integers(0, len(y), len(y))
        if 0 < y[i].sum() < len(i):
            gaps.append(roc_auc_score(y[i], pt[i]) - roc_auc_score(y[i], pp[i]))
    lo, hi = np.percentile(gaps, [2.5, 97.5])
    log(
        f"D: published {res['published']['auc']} transferable {res['transferable']['auc']} gap 95% [{lo:+.3f}, {hi:+.3f}]"
    )
    return {
        "design": "D",
        "ledger": "IBM accounts-receivable sample",
        "real": False,
        "why_not_counted": "the project manifest records this file as IBM sample data distributed for demonstration and learning: fine for feasibility, not for commercial claims",
        "split_date": cut,
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "results": res,
        "gap": gap(res),
        "gap_95ci": [r(lo), r(hi)],
        "gap_interval_excludes_zero": bool(lo > 0 or hi < 0),
    }


# ------------------------------------------------------------------ the verdict
def design_e() -> list[dict[str, Any]]:
    """Step 15's last clause: the comparison on a second real invoice-level ledger.

    The ledgers come from Feasibility 02's extracts, built by that script's own frame functions so
    the two cannot load a source differently. Same treatment as design C -- the payment-selected
    head removed, the immature tail unlabelled, consecutive invoice-year cohorts, the drift cap.
    """
    spec = importlib.util.spec_from_file_location(
        "b2b7_feasibility2", HERE / "b2b7_feasibility2.py"
    )
    f2 = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_feasibility2"] = f2
    spec.loader.exec_module(f2)
    builders = {
        "Los Angeles, City Controller": ("la", lambda raw: f2.la_frames(raw)["comparable"]),
        "Fulton County, Georgia": ("fulton", f2.fulton_frame),
        "Baton Rouge City-Parish": ("br", lambda raw: f2.br_frame(raw)[0]),
    }
    out: list[dict[str, Any]] = []
    for ledger, (key, build) in builders.items():
        raw = f2._raw(key)
        if raw is None:
            log(f"E {ledger}: no extract, skipped")
            continue
        led, _ = load_ledger(build(raw), None, net_terms_default=NET_TERMS)
        led, sel = EV.drop_payment_selected_head(led)
        led, _ = EV.mask_immature(led, EV.maturity_days(led)[0])
        X = build_ledger_features(led)
        X["cohort"] = X.inv_dt.dt.year
        cohorts = sorted(int(c) for c in X.cohort.unique())
        for a, b in zip(cohorts, cohorts[1:], strict=False):
            tr = X[(X.cohort == a) & X.late.notna()]
            te = X[(X.cohort == b) & X.late.notna()]
            if len(tr) < 5000 or len(te) < 5000 or te.late.nunique() < 2:
                continue
            tr = tr.sample(n=min(len(tr), COHORT_CAP), random_state=SEEDS[0])
            te = te.sample(n=min(len(te), COHORT_CAP), random_state=SEEDS[0])
            res = {name: fit_score(tr, te, feats, SEEDS[0]) for name, feats in SETS.items()}
            log(
                f"E {ledger} {a}->{b}: published {res['published']['auc']} "
                f"transferable {res['transferable']['auc']} gap {gap(res)}"
            )
            out.append(
                {
                    "design": "E",
                    "ledger": ledger,
                    "real": True,
                    "cohorts": f"{a}->{b}",
                    "head_removed": sel.get("dropped"),
                    "n_train": int(len(tr)),
                    "n_test": int(len(te)),
                    "results": res,
                    "gap": gap(res),
                    "recovered_by": {
                        k: recovered(res, k) for k in ("minus_accumulating", "minus_cyclic")
                    },
                }
            )
    return out


def verdict(
    a: dict, b: dict, c: list[dict], d: dict, e: list[dict] | None = None
) -> dict[str, Any]:
    ga = [v for v in a["gap_by_seed"].values() if v is not None]
    gb = b["gap"]
    gc = [x["gap"] for x in c if x["gap"] is not None]

    r1 = bool(ga) and all(g > 0.15 for g in ga)
    r2 = bool(gb is not None and ga and gb < 0.5 * float(np.mean(ga)))
    if gc and all(g > 0.05 for g in gc):
        r3 = "a transfer defect survives clean data"
    elif gc and sum(g < 0.02 for g in gc) >= min(3, len(gc)):
        r3 = "no transfer defect on clean data"
    else:
        r3 = "mixed"

    comp = {}
    for name, x in (
        ("A", a["recovered_by"]),
        ("B", b["recovered_by"]),
        *((p["year_pair"], p["recovered_by"]) for p in c),
    ):
        comp[name] = {k: v for k, v in x.items() if v is not None and v >= 0.8}

    lines = []
    lines.append(
        f"R1: the published number {'reproduces' if r1 else 'does not reproduce'} -- design A's gap is "
        + ", ".join(f"{g:+.3f}" for g in ga)
        + f" across seeds {', '.join(str(s) for s in SEEDS)}."
    )
    lines.append(
        f"R2: removing the payment-selected head moves the gap from {np.mean(ga):+.3f} to {gb:+.3f} on an identical test set, "
        + (
            "so the head carries most of the effect and the extrapolation explanation is withdrawn."
            if r2
            else "so the head does not carry most of it."
        )
    )
    lines.append(
        "R3: on the five-year series in invoice-year cohorts with both selections removed, the gap is "
        + ", ".join(f"{x['year_pair']} {x['gap']:+.3f}" for x in c if x["gap"] is not None)
        + f" -- {r3}."
    )
    # R4 is read on design A, the only place the gap exists to be attributed.
    rec_a = a["recovered_by"]
    lines.append(
        "R4: on design A, removing the four accumulating features recovers "
        f"{(rec_a.get('minus_accumulating') or 0):.0%} of the gap and removing the three cyclic ones recovers "
        f"{(rec_a.get('minus_cyclic') or 0):.0%}. "
        + (
            "The cyclic features carry it -- the ones the 15 October explanation said could not extrapolate -- so the stated mechanism was backwards: "
            "month and the December-January flag learned where an invoice sat in a payment-selected file."
            if (rec_a.get("minus_cyclic") or 0) >= 0.8 > (rec_a.get("minus_accumulating") or 0)
            else "No single group carries it on its own."
        )
    )
    e = e or []
    ge = [x["gap"] for x in e if x["gap"] is not None]
    # Until 20 October this line said no second real ledger was held even after design E had
    # run on three, so the verdict contradicted itself two lines apart. R5's rule is unchanged;
    # what changed is that the ledgers it waited for exist.
    lines.append(
        "R5: "
        + (
            "the second real invoice-level ledgers it waited for are design E's, under R6. "
            if ge
            else "no second real invoice-level ledger is held, so nothing here generalises beyond one state government's payments. "
        )
        + f"IBM's demonstration sample gives {d['gap']:+.3f} with a 95 % interval of [{d['gap_95ci'][0]:+.3f}, {d['gap_95ci'][1]:+.3f}], reported and not counted."
    )
    if ge:
        r6 = (
            "a transfer defect appears on a second real ledger"
            if any(g > 0.05 for g in ge)
            else (
                "the withdrawal generalises"
                if all(g <= 0.02 for g in ge)
                else "mixed on the second ledgers"
            )
        )
        lines.append(
            "R6: on the municipal ledgers, both selections removed, the gap is "
            + ", ".join(
                f"{x['ledger']} {x['cohorts']} {x['gap']:+.3f}" for x in e if x["gap"] is not None
            )
            + f" -- {r6}."
        )
    else:
        r6 = "not run: no second real ledger"
    if (
        r2
        and r3 != "a transfer defect survives clean data"
        and r6 == "a transfer defect appears on a second real ledger"
    ):
        headline = "withdrawal revisited"
        summary = (
            "Oklahoma's result is a selection artefact, but a second real ledger shows a transfer gap of its own, "
            "so the general claim is reopened on that ledger's evidence rather than Oklahoma's."
        )
    elif r2 and r3 != "a transfer defect survives clean data":
        headline = "withdrawn"
        closes = (
            "closes the whole gap and reverses it"
            if gb is not None and gb <= 0
            else "closes most of the gap"
        )
        summary = (
            "The 15 October finding is withdrawn. The number reproduces, but it is an artefact of evaluating on a payment-selected extract "
            f"as if it were an invoice-complete ledger, not a defect in the published feature set: removing the selected head {closes} "
            "on an identical test set, and on clean cohorts the published set does not lose to the subset."
        )
    elif r3 == "a transfer defect survives clean data":
        headline = "confirmed, mechanism revised" if r2 else "confirmed"
        summary = "A transfer defect survives clean data, so the finding stands in substance" + (
            " -- but the payment-selected head accounted for most of the original 0.26, so the size and the stated mechanism are both revised."
            if r2
            else "."
        )
    else:
        headline = "partly withdrawn" if r2 else "unresolved"
        summary = (
            "The selection artefact accounts for most of the published number, and what is left on clean data is mixed across year pairs -- "
            "too inconsistent to claim a defect and too present to call it nothing."
        )
    return {
        "headline": headline,
        "summary": summary,
        "rules": {
            "R1_reproduces": r1,
            "R2_selection_carries_it": bool(r2),
            "R3_clean_transfer": r3,
            "R4_components_recovering_80pct": comp,
            "R6_second_real_ledger": r6,
        },
        "lines": lines,
    }


def main() -> None:
    log("step 15: re-testing the 15 October transfer finding")
    a = design_a()
    b = design_b(a["split_date"], a["maturity_days"], a["n_test"])
    c = design_c()
    d = design_d()
    e = design_e()
    v = verdict(a, b, c, d, e)

    gc = [x["gap"] for x in c if x["gap"] is not None]
    draws = [
        {"ledger": a["ledger"], "real": a["real"], "design": "A"},
        {"ledger": b["ledger"], "real": b["real"], "design": "B"},
        *(
            {"ledger": x["ledger"], "real": x["real"], "design": "C", "year_pair": x["year_pair"]}
            for x in c
        ),
        {"ledger": d["ledger"], "real": d["real"], "design": "D"},
        *(
            {"ledger": x["ledger"], "real": x["real"], "design": "E", "cohorts": x["cohorts"]}
            for x in e
        ),
    ]
    doc = {
        "what": "step 15: the 15 October feature-transfer finding, re-tested across four designs and three seeds",
        "why": "one ledger, one split and one seed went into the README and a commit message; phase A6 took back three conclusions that each rested on a single draw",
        "generated": str(date.today()),
        "decision_rule": DECISION_RULE,
        "feature_sets": {k: len(v) for k, v in SETS.items()},
        "ablation_groups": {
            "accumulating": list(ACCUMULATING),
            "cyclic": list(CYCLIC),
            "bounded_window": ["t_n"],
        },
        "designs": {"A": a, "B": b, "C": c, "D": d, "E": e},
        "draws": draws,
        "spread": {
            "clean_year_pairs": len(gc),
            "gap_min": r(min(gc)) if gc else None,
            "gap_max": r(max(gc)) if gc else None,
            "gap_mean": r(float(np.mean(gc))) if gc else None,
            "design_a_gap_by_seed": a["gap_by_seed"],
            "design_b_gap": b["gap"],
            "ibm_gap_95ci": d["gap_95ci"],
        },
        "verdict": v,
        "runtime_s": round(time.time() - T0, 1),
    }
    path = OUT / "studies" / "transfer.json"
    path.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
    log(f"verdict: {v['headline']}")
    for line in v["lines"]:
        print("  " + line, flush=True)
    print("  " + v["summary"], flush=True)
    log(f"wrote {path}")
    record(
        "transfer",
        {"headline": v["headline"], "clean_pairs": len(gc), "gap_mean": doc["spread"]["gap_mean"]},
    )


if __name__ == "__main__":
    main()
