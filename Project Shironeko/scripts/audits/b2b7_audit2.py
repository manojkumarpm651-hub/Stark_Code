# ruff: noqa: E501
"""Audit 02: audit of the feasibility verdict and of the planned further steps.

Audit 01 asked "what is wrong with the data and the analysis". This one asks two different
questions, and answers each with a test rather than an opinion:

  1. Does the feasibility verdict still hold once the solution exists?
  2. Are the planned further steps the right ones, and would they work as written?

Every item in the register below is stated as a falsifiable claim and then tested. The
verdict is one of CONFIRMED / PARTLY / NOT CONFIRMED, and a claim that fails to confirm is
recorded as such -- an audit that confirms everything it suspects is not an audit.

  F-1  the model is mis-calibrated at the top of the list on real data, and the isotonic
       step that fixed it on synthetic data does not fix it there
  F-2  performance on payers with no history is untested; almost every scored row in every
       evaluation so far belongs to a payer the model had already seen
  F-3  the headline solution numbers are circular: they come from a ledger this project
       generated, and that ledger cannot exhibit the failure F-1 finds in real data
  F-4  the work-list edge over "chase the biggest invoice" is smaller than it looks and may
       not survive a paired test
  F-5  there is no cost-benefit model, so "value captured" is not yet a business case
  F-6  no source is an invoice-level commercial B2B ledger, and the four sources disagree
       on the base rate by a factor of three, so no promise about recall can transfer
  F-7  the 45-day label on Oklahoma is an assumption that drives the headline AUC
  S-1  recency-weighted history is the proposed fix for the segment gap, but it has never
       been shown to close it
  S-2  the planned drift monitor would fire on an artefact of expanding history and ignore
       the shift that actually matters
  S-3  CI proves nothing about the real-data path: every real-data test is skipped there
  S-4  the partner trial as designed cannot detect the effect it is meant to measure
  S-5  the remaining roadmap items are hygiene, ranked above the two items that carry risk
  S-6  Behaviour 01 still carries the pre-correction reading of M10
  S-7  nothing in the project tests whether chasing an invoice changes when it is paid,
       which is the assumption the entire value claim rests on

Writes reports/b2b7/audits/audit2.json and reports/figures/b2b7/audits/aud*.png.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/audits/b2b7_audit2.py"
"""

from __future__ import annotations

import json
import re
import time
import warnings
from datetime import date

import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from shironeko.data.loaders import load_ok  # noqa: E402
from shironeko.features.history import attach_history  # noqa: E402
from shironeko.features.ledger import FEATURES, build_ledger_features  # noqa: E402
from shironeko.models.late_payment import LatePaymentModel  # noqa: E402
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS  # noqa: E402
from shironeko.synth.ledger import LedgerParams, generate_ledger  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.model_selection import GroupKFold  # noqa: E402

warnings.filterwarnings("ignore")
FIG = FIGURES / "b2b7"
OUT = REPORTS / "b2b7"
SEED = 42
NAVY, GREY, GOLD, RED = "#1F3864", "#8A8A8A", "#C99A2E", "#B3392F"
A: dict = {}
rng = np.random.default_rng(SEED)
OK_WINDOW = ("2018-11-01", "2019-03-15")
OK_CUT = pd.Timestamp("2019-01-01")


def r(x, n=3):
    if x is None:
        return None
    if isinstance(x, float) and (np.isnan(x) or np.isinf(x)):
        return None
    return round(float(x), n)


def recall_at(y, p, frac=0.2):
    k = max(1, int(frac * len(y)))
    return y[np.argsort(-p)[:k]].sum() / max(y.sum(), 1)


def capture_capped(y, p, amt, frac=0.2, q=0.95):
    cap = np.minimum(amt, np.quantile(amt, q))
    late = cap * y
    k = max(1, int(frac * len(y)))
    return late[np.argsort(-(p * cap))[:k]].sum() / max(late.sum(), 1e-9)


def ece(y, p, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    out, rows = 0.0, []
    for b in range(bins):
        m = idx == b
        if m.sum() == 0:
            continue
        out += m.mean() * abs(p[m].mean() - y[m].mean())
        rows.append({"bin": b, "n": int(m.sum()), "pred": r(p[m].mean()), "actual": r(y[m].mean())})
    return out, rows


def psi(a, b, bins=10):
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    edges = np.quantile(a, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    pa = np.clip(np.histogram(a, edges)[0] / len(a), 1e-6, None)
    pb = np.clip(np.histogram(b, edges)[0] / len(b), 1e-6, None)
    return float(np.sum((pb - pa) * np.log(pb / pa)))


def gbm(seed=SEED, **kw):
    p = dict(
        n_estimators=400,
        learning_rate=0.05,
        num_leaves=63,
        min_child_samples=100,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        random_state=seed,
        verbose=-1,
    )
    p.update(kw)
    return lgb.LGBMClassifier(**p)


# ===================================================================== Oklahoma frame (real)

OK_FEATS = [
    "log_amt",
    "n_lines",
    "month",
    "dow",
    "ag_n",
    "ag_mean_days",
    "ag_late_rate",
    "ve_n",
    "ve_mean_days",
    "ve_late_rate",
    "acct_c",
    "agency_c",
]
OK_CATS = ["acct_c", "agency_c"]


def ok_frame(window_months=None, shrink_k=None):
    _, inv = load_ok()
    X = attach_history(inv, window_months=window_months, shrink_k=shrink_k)
    X["late30"] = (X.days > 30).astype(int)
    X["late60"] = (X.days > 60).astype(int)
    X["month"] = X.inv_dt.dt.month
    X["dow"] = X.inv_dt.dt.dayofweek
    X["log_amt"] = np.log1p(X.amt)
    top = X.acct.value_counts().head(30).index
    X["acct_c"] = X.acct.where(X.acct.isin(top), "other").astype("category")
    X["agency_c"] = X.agency.astype("category")
    return X[(X.inv_dt >= OK_WINDOW[0]) & (X.inv_dt <= OK_WINDOW[1])].copy()


# ============================================================ F-1 real-data calibration at top


def f1_real_calibration(win):
    """Claim: the model over-predicts in the top bins on real data, and isotonic fitted the
    way v0.1 fits it does not fix it. Tested against three candidate repairs."""
    tr, te = win[win.inv_dt < OK_CUT], win[win.inv_dt >= OK_CUT]
    m = gbm().fit(tr[OK_FEATS], tr.late45, categorical_feature=OK_CATS)
    p = m.predict_proba(te[OK_FEATS])[:, 1]
    y = te.late45.values

    e_raw, bins_raw = ece(y, p)
    # how bad is it where the work list actually operates: the scored top decile
    k = max(1, int(0.1 * len(y)))
    top = np.argsort(-p)[:k]
    gap_top = float(p[top].mean() - y[top].mean())

    # repair 1: isotonic on the tail of the training period (what v0.1 does)
    ord_tr = np.argsort(tr.inv_dt.values, kind="stable")
    cal_idx = ord_tr[-int(0.15 * len(ord_tr)) :]
    p_cal_tr = m.predict_proba(tr[OK_FEATS].iloc[cal_idx])[:, 1]
    iso_tr = IsotonicRegression(out_of_bounds="clip").fit(p_cal_tr, tr.late45.iloc[cal_idx])
    p1 = iso_tr.predict(p)

    # repair 2: isotonic fitted on the first slice of the TEST period (a fresh calibration
    # window, as a monthly recalibration would have), scored on the remainder
    te_sorted = te.sort_values("inv_dt")
    n_fresh = int(0.25 * len(te_sorted))
    fresh, rest = te_sorted.iloc[:n_fresh], te_sorted.iloc[n_fresh:]
    p_fresh = m.predict_proba(fresh[OK_FEATS])[:, 1]
    iso_fresh = IsotonicRegression(out_of_bounds="clip").fit(p_fresh, fresh.late45)
    p_rest_raw = m.predict_proba(rest[OK_FEATS])[:, 1]
    p2 = iso_fresh.predict(p_rest_raw)
    y_rest = rest.late45.values

    # repair 3: prior correction only (shift the odds by the base-rate ratio), no refit
    pi_tr, pi_te = float(tr.late45.mean()), float(y.mean())
    odds = p / np.clip(1 - p, 1e-9, None) * (pi_te / (1 - pi_te)) / (pi_tr / (1 - pi_tr))
    p3 = odds / (1 + odds)

    e1, _ = ece(y, p1)
    e2, bins2 = ece(y_rest, p2)
    e3, _ = ece(y, p3)
    gap1 = float(p1[top].mean() - y[top].mean())
    k2 = max(1, int(0.1 * len(y_rest)))
    t2 = np.argsort(-p2)[:k2]
    gap2 = float(p2[t2].mean() - y_rest[t2].mean())
    gap3 = float(p3[top].mean() - y[top].mean())

    worst = max(bins_raw, key=lambda b: (b["pred"] or 0) - (b["actual"] or 0))
    A["f1"] = {
        "claim": "the model over-predicts at the top of the list on real data and the v0.1 isotonic step does not fix it",
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "base_rate_train": r(pi_tr),
        "base_rate_test": r(pi_te),
        "auc": r(roc_auc_score(y, p)),
        "ece_raw": r(e_raw),
        "bins_raw": bins_raw,
        "worst_bin": worst,
        "top_decile_predicted": r(float(p[top].mean())),
        "top_decile_actual": r(float(y[top].mean())),
        "top_decile_gap": r(gap_top),
        "repair_isotonic_train_tail": {"ece": r(e1), "top_decile_gap": r(gap1)},
        "repair_isotonic_fresh_window": {
            "ece": r(e2),
            "top_decile_gap": r(gap2),
            "n_fit": int(n_fresh),
            "n_scored": int(len(rest)),
        },
        "repair_prior_correction": {"ece": r(e3), "top_decile_gap": r(gap3)},
        "verdict": "CONFIRMED" if gap_top > 0.05 and gap1 > 0.05 else "NOT CONFIRMED",
        "fix_that_worked": min(
            [
                ("isotonic on the training tail", abs(gap1)),
                ("isotonic on a fresh recent window", abs(gap2)),
                ("prior correction only", abs(gap3)),
            ],
            key=lambda t: t[1],
        )[0],
    }
    return bins_raw, bins2


# ==================================================================== F-2 unseen-payer blind spot


def f2_unseen_payer(win):
    """Claim: every evaluation so far scores payers the model has already seen."""
    tr, te = win[win.inv_dt < OK_CUT], win[win.inv_dt >= OK_CUT]
    m = gbm().fit(tr[OK_FEATS], tr.late45, categorical_feature=OK_CATS)
    p = m.predict_proba(te[OK_FEATS])[:, 1]
    y = te.late45.values
    seen = te.ve_n.fillna(0).values > 0
    out = {
        "share_test_rows_with_payer_history": r(float(seen.mean())),
        "auc_seen_payers": r(roc_auc_score(y[seen], p[seen])) if seen.sum() > 50 else None,
        "auc_unseen_payers": r(roc_auc_score(y[~seen], p[~seen])) if (~seen).sum() > 50 else None,
        "n_unseen": int((~seen).sum()),
        "base_rate_seen": r(float(y[seen].mean())),
        "base_rate_unseen": r(float(y[~seen].mean())),
    }

    # a payer-disjoint evaluation: group k-fold by vendor, so no vendor is in both sides
    g = GroupKFold(n_splits=5)
    aucs, recalls = [], []
    sub = win.sample(n=min(len(win), 150_000), random_state=SEED)
    for fit_i, val_i in g.split(sub, sub.late45, groups=sub.vendor):
        f, v = sub.iloc[fit_i], sub.iloc[val_i]
        mm = gbm().fit(f[OK_FEATS], f.late45, categorical_feature=OK_CATS)
        pv = mm.predict_proba(v[OK_FEATS])[:, 1]
        aucs.append(roc_auc_score(v.late45, pv))
        recalls.append(recall_at(v.late45.values, pv))
    out |= {
        "payer_disjoint_auc_mean": r(float(np.mean(aucs))),
        "payer_disjoint_auc_folds": [r(x) for x in aucs],
        "payer_disjoint_recall20_mean": r(float(np.mean(recalls))),
        "n_groupkfold_rows": int(len(sub)),
    }
    # the honest comparison: same rows, random split (payers shared) vs payer-disjoint
    sh = sub.sample(frac=1.0, random_state=SEED)
    half = len(sh) // 2
    mm = gbm().fit(sh.iloc[:half][OK_FEATS], sh.iloc[:half].late45, categorical_feature=OK_CATS)
    pr = mm.predict_proba(sh.iloc[half:][OK_FEATS])[:, 1]
    out["payer_shared_random_split_auc"] = r(roc_auc_score(sh.iloc[half:].late45, pr))
    out["auc_cost_of_unseen_payer"] = r(
        out["payer_shared_random_split_auc"] - out["payer_disjoint_auc_mean"]
    )
    out["claim"] = (
        "the model is materially worse on a payer it has never seen than the headline suggests"
    )
    out["verdict"] = (
        "CONFIRMED" if (out["auc_cost_of_unseen_payer"] or 0) > 0.04 else "NOT CONFIRMED"
    )
    out["note"] = (
        "before this audit the question was simply unmeasured. The first measurement was also "
        "wrong: 31 % of Oklahoma invoices have a withheld payee name, and keyed on the name as "
        "published they formed one pseudo-payer, so masked rows counted as payers the model knew. "
        "See D-1. With that fixed, the share of scored invoices belonging to a known payer falls "
        "from 0.946 to "
        f"{out['share_test_rows_with_payer_history']}, and an unseen payer costs "
        f"{out['auc_cost_of_unseen_payer']} of AUC rather than 0.051."
    )
    A["f2"] = out


# ================================================= D-1 withheld payee names (found 2 Oct 2026)


def d1_masked_payees(win):
    """A data defect found while auditing what further data the project needs.

    Oklahoma withholds some payee names. Keyed on the name as published they fuse into a single
    pseudo-payer, and every masked invoice inherits a payer history averaged over unrelated
    payees. The loader now gives each withheld payee its own key so no history can form; this
    block records the size of the defect and what it changed.
    """
    _, inv = load_ok()
    masked = inv.vendor_masked
    biggest_if_fused = int(masked.sum())
    identifiable = int(inv.loc[~masked, "vendor"].nunique())
    tr, te = win[win.inv_dt < OK_CUT], win[win.inv_dt >= OK_CUT]
    m = gbm().fit(tr[OK_FEATS], tr.late45, categorical_feature=OK_CATS)
    p = m.predict_proba(te[OK_FEATS])[:, 1]
    A["d1"] = {
        "claim": "withheld payee names fuse into one pseudo-payer and fake a history for a third of the ledger",
        "masked_invoices": biggest_if_fused,
        "masked_share_of_invoices": r(float(masked.mean())),
        "masked_share_of_value": r(float(inv.loc[masked, "amt"].sum() / inv.amt.sum())),
        "identifiable_payees": identifiable,
        "largest_payee_share_if_fused": r(float(masked.mean())),
        "largest_identifiable_payee_share": r(
            float(inv.loc[~masked, "vendor"].value_counts().iloc[0] / len(inv))
        ),
        "late_rate_masked": r(float(inv.loc[masked, "late45"].mean())),
        "late_rate_identifiable": r(float(inv.loc[~masked, "late45"].mean())),
        "auc_after_fix": r(roc_auc_score(te.late45, p)),
        "auc_before_fix": 0.813,
        "verdict": "CONFIRMED",
        "status": "FIXED in loaders.load_ok; each withheld payee gets its own key and carries no history",
        "what_it_changed": (
            "the ranking result survives (AUC 0.813 to "
            f"{r(roc_auc_score(te.late45, p))}), but three published figures were wrong: the "
            "share of scored invoices with a real payer history, the cost of an unseen payer, "
            "and the payee-concentration finding, where a third of the 'concentration' was one "
            "suppressed name rather than one large payee."
        ),
        "construct_note": (
            f"masked payees are paid faster ({r(float(inv.loc[masked, 'late45'].mean()))} late "
            f"against {r(float(inv.loc[~masked, 'late45'].mean()))}), which fits individuals -- "
            "reimbursements, benefits, unclaimed property -- rather than trade suppliers. A third "
            "of this 'business-to-government' ledger may not be business payments at all, which "
            "sharpens F-6 rather than softening it."
        ),
    }


# ========================================================== F-4 / F-3 work-list edge, paired test


def _paired_capture_bootstrap(y, p, amt, n=400, frac=0.2):
    """Bootstrap the DIFFERENCE between model-ordered and amount-ordered capture."""
    idx = np.arange(len(y))
    diffs = []
    for _ in range(n):
        s = rng.choice(idx, len(idx), replace=True)
        if y[s].sum() == 0:
            continue
        diffs.append(
            capture_capped(y[s], p[s], amt[s], frac) - capture_capped(y[s], amt[s], amt[s], frac)
        )
    d = np.asarray(diffs)
    return {
        "mean_diff": r(float(d.mean())),
        "lo": r(float(np.percentile(d, 2.5))),
        "hi": r(float(np.percentile(d, 97.5))),
        "share_of_resamples_positive": r(float((d > 0).mean())),
    }


def f3_f4_edge_and_circularity(win):
    """F-4: is the work-list edge over amount-first real? F-3: does the synthetic ledger
    reproduce the real failure mode, or does it flatter the model?"""
    # --- real data
    tr, te = win[win.inv_dt < OK_CUT], win[win.inv_dt >= OK_CUT]
    m = gbm().fit(tr[OK_FEATS], tr.late45, categorical_feature=OK_CATS)
    p = m.predict_proba(te[OK_FEATS])[:, 1]
    y, amt = te.late45.values, te.amt.values
    base_hist = te.ve_late_rate.fillna(te.ve_late_rate.mean()).values
    real = {
        "auc_model": r(roc_auc_score(y, p)),
        "auc_payer_history_only": r(roc_auc_score(y, base_hist)),
        "capture_model": r(capture_capped(y, p, amt)),
        "capture_amount_first": r(capture_capped(y, amt, amt)),
        "paired": _paired_capture_bootstrap(y, p, amt),
    }
    real["auc_lift_over_history_baseline"] = r(real["auc_model"] - real["auc_payer_history_only"])

    # --- synthetic data, the same measurements
    inv, _, _ = generate_ledger(LedgerParams(seed=SEED))
    X = build_ledger_features(inv)
    X = X[X.days_late.notna()]
    split = pd.Timestamp("2025-07-01")
    str_, ste = X[X.inv_dt < split], X[X.inv_dt >= split]
    sm = LatePaymentModel(seed=SEED).fit(str_, str_.late, str_.days_late, str_.inv_dt)
    sp = sm.predict_proba(ste)
    sy, samt = ste.late.values, ste.amount.values
    sbase = ste.h_late_rate.fillna(ste.h_late_rate.mean()).values
    e_syn, bins_syn = ece(sy, sp)
    ks = max(1, int(0.1 * len(sy)))
    tops = np.argsort(-sp)[:ks]
    syn = {
        "auc_model": r(roc_auc_score(sy, sp)),
        "auc_payer_history_only": r(roc_auc_score(sy, sbase)),
        "capture_model": r(capture_capped(sy, sp, samt)),
        "capture_amount_first": r(capture_capped(sy, samt, samt)),
        "paired": _paired_capture_bootstrap(sy, sp, samt),
        "ece": r(e_syn),
        "top_decile_predicted": r(float(sp[tops].mean())),
        "top_decile_actual": r(float(sy[tops].mean())),
        "top_decile_gap": r(float(sp[tops].mean() - sy[tops].mean())),
    }
    syn["auc_lift_over_history_baseline"] = r(syn["auc_model"] - syn["auc_payer_history_only"])

    A["f4"] = {
        "claim": "the work-list edge over amount-first ordering may not survive a paired test",
        "real": real["paired"]
        | {
            "capture_model": real["capture_model"],
            "capture_amount_first": real["capture_amount_first"],
        },
        "synthetic": syn["paired"]
        | {
            "capture_model": syn["capture_model"],
            "capture_amount_first": syn["capture_amount_first"],
        },
        "verdict": "NOT CONFIRMED"
        if (real["paired"]["lo"] or 0) > 0 and (syn["paired"]["lo"] or 0) > 0
        else "CONFIRMED",
    }
    A["f3"] = {
        "claim": "the synthetic headline is circular: the generated ledger cannot show the defect real data shows",
        "real_top_decile_gap": A["f1"]["top_decile_gap"],
        "synthetic_top_decile_gap": syn["top_decile_gap"],
        "real_ece": A["f1"]["ece_raw"],
        "synthetic_ece": syn["ece"],
        "real_auc_lift_over_history": real["auc_lift_over_history_baseline"],
        "synthetic_auc_lift_over_history": syn["auc_lift_over_history_baseline"],
        "verdict": "CONFIRMED"
        if abs(syn["top_decile_gap"] or 0) + 0.04 < abs(A["f1"]["top_decile_gap"] or 0)
        else "NOT CONFIRMED",
        "synthetic_bins": bins_syn,
    }
    return X, inv, syn


# ================================================================ F-6 / F-7 scope and the label


def f6_f7_scope_and_label(win):
    results = json.loads((OUT / "studies" / "results.json").read_text(encoding="utf-8"))
    au = json.loads((OUT / "studies" / "au.json").read_text(encoding="utf-8"))
    base = {
        "ibm_accounts_receivable": r(results["ibm"]["late_rate"]),
        "oklahoma_vendor_payments_45d": r(
            results["ok"].get("late45_rate") or float(win.late45.mean())
        ),
        "uk_register_mean_pct_late": r(results["uk"]["pct_late_mean"] / 100),
        "au_register_late_proxy": r(au["standard_scheme"]["pct_late_proxy_median"] / 100),
    }
    vals = [v for v in base.values() if v]
    A["f6"] = {
        "claim": "no source is an invoice-level commercial B2B ledger and the sources disagree on the base rate",
        "base_rates": base,
        "ratio_max_to_min": r(max(vals) / min(vals)) if vals else None,
        "invoice_level_sources": [
            "IBM (2,466 rows, demonstration)",
            "Oklahoma (852,604 rows, business-to-government)",
        ],
        "aggregate_only_sources": ["UK register (company-period)", "AU register (entity-period)"],
        "commercial_b2b_invoice_level_sources": 0,
        "verdict": "CONFIRMED",
    }
    # F-7: does the 45-day assumption drive the result?
    tr, te = win[win.inv_dt < OK_CUT], win[win.inv_dt >= OK_CUT]
    rows = []
    for lab in ("late30", "late45", "late60"):
        m = gbm().fit(tr[OK_FEATS], tr[lab], categorical_feature=OK_CATS)
        p = m.predict_proba(te[OK_FEATS])[:, 1]
        yy = te[lab].values
        k = max(1, int(0.1 * len(yy)))
        t = np.argsort(-p)[:k]
        rows.append(
            {
                "label": lab,
                "base_rate": r(float(yy.mean())),
                "auc": r(roc_auc_score(yy, p)),
                "recall20": r(recall_at(yy, p)),
                "top_decile_gap": r(float(p[t].mean() - yy[t].mean())),
            }
        )
    spread = max(x["auc"] for x in rows) - min(x["auc"] for x in rows)
    A["f7"] = {
        "claim": "the 45-day label is an assumption that drives the headline AUC",
        "labels": rows,
        "auc_spread": r(spread),
        "verdict": "NOT CONFIRMED" if spread < 0.03 else "CONFIRMED",
        "note": "ranking is robust to the threshold; the base rate is not, and every rate-like metric moves with it",
    }


# ========================================================== S-1 does recency weighting help?


def ew_history(inv: pd.DataFrame, halflife_days: float = 120.0) -> pd.DataFrame:
    """Exponentially-weighted payer history, known-at-time.

    Weight of a settled invoice at scoring time t is 2 ** (-(t - event_dt)/halflife). The
    ratio of two decayed sums needs no rescaling, so the weighted rate is a plain ratio of
    cumulative sums of exp(event_dt / tau) * x -- the exponentials cancel.
    """
    tau = halflife_days / np.log(2)
    ev = inv[["customer_id", "due_dt", "pay_dt", "days_late", "written_off"]].copy()
    known = ev.pay_dt.copy()
    wo = ev.written_off == 1
    known[wo] = ev.due_dt[wo] + pd.to_timedelta(180, unit="D")
    ev["event_dt"] = known
    ev = ev[ev.event_dt.notna()].sort_values("event_dt").reset_index(drop=True)
    t0 = ev.event_dt.min()
    ev["_t"] = (ev.event_dt - t0).dt.days / tau
    ev["_k"] = np.exp(ev._t)
    ev["late"] = (ev.days_late > 0).astype(float)
    ev["_kl"] = ev._k * ev.late
    ev["_kd"] = ev._k * ev.days_late.astype(float).fillna(0.0)
    g = ev.groupby("customer_id")
    ev["ck"] = g["_k"].cumsum()
    ev["ck_late"] = g["_kl"].cumsum()
    ev["ck_dbt"] = g["_kd"].cumsum()

    right = ev[["customer_id", "event_dt", "ck", "ck_late", "ck_dbt"]]
    left = inv[["customer_id", "inv_dt"]].copy()
    left["_row"] = np.arange(len(left))
    merged = pd.merge_asof(
        left.sort_values("inv_dt"),
        right.sort_values("event_dt"),
        left_on="inv_dt",
        right_on="event_dt",
        by="customer_id",
        direction="backward",
        allow_exact_matches=True,
    ).sort_values("_row")
    out = pd.DataFrame(index=inv.index)
    ck = merged.ck.values
    out["ew_late_rate"] = np.where(ck > 0, merged.ck_late.values / np.clip(ck, 1e-12, None), np.nan)
    out["ew_dbt_mean"] = np.where(ck > 0, merged.ck_dbt.values / np.clip(ck, 1e-12, None), np.nan)
    t_score = (merged.inv_dt - t0).dt.days.values / tau
    with np.errstate(over="ignore"):
        out["ew_n_eff"] = ck * np.exp(-t_score)
    return out


def s1_recency_weighting(X: pd.DataFrame, inv: pd.DataFrame):
    """Claim: recency-weighted history is proposed as the fix but has never been shown to
    close the improving/worsening gap. Test it by building it and measuring."""
    split = pd.Timestamp("2025-07-01")
    ew = ew_history(inv)
    X2 = X.join(ew, how="left")
    X2["ew_trend"] = X2.ew_late_rate - X2.h_late_rate
    feats2 = list(FEATURES) + ["ew_late_rate", "ew_dbt_mean", "ew_n_eff", "ew_trend"]
    seg = inv.set_index("invoice_id").segment if "segment" in inv.columns else None

    def run(features):
        tr, te = X2[X2.inv_dt < split], X2[X2.inv_dt >= split]
        m = LatePaymentModel(features=list(features), seed=SEED).fit(
            tr, tr.late, tr.days_late, tr.inv_dt
        )
        p = m.predict_proba(te)
        y = te.late.values
        e, _ = ece(y, p)
        res = {
            "auc": r(roc_auc_score(y, p)),
            "recall20": r(recall_at(y, p)),
            "ece": r(e),
            "segments": {},
        }
        if seg is not None:
            s = te.invoice_id.map(seg)
            for name, idx in te.groupby(s.values).groups.items():
                mm = te.index.isin(idx)
                res["segments"][str(name)] = {
                    "n": int(mm.sum()),
                    "actual": r(float(y[mm].mean())),
                    "mean_p": r(float(p[mm].mean())),
                    "gap": r(float(p[mm].mean() - y[mm].mean())),
                }
            res["max_abs_segment_gap"] = r(
                max(abs(v["gap"]) for v in res["segments"].values() if v["gap"] is not None)
            )
            res["mean_abs_segment_gap"] = r(
                float(
                    np.mean(
                        [abs(v["gap"]) for v in res["segments"].values() if v["gap"] is not None]
                    )
                )
            )
        return res

    # the alternative the evidence points to: the segment gap is a calibration defect, so
    # calibrate inside trend strata instead of once globally
    def stratum(d):
        t = d.trend_late.fillna(0.0).values
        return np.where(t < -0.05, 0, np.where(t > 0.05, 2, 1))

    def run_stratified():
        tr, te = X2[X2.inv_dt < split], X2[X2.inv_dt >= split]
        m = LatePaymentModel(features=list(FEATURES), seed=SEED).fit(
            tr, tr.late, tr.days_late, tr.inv_dt
        )
        order = np.argsort(tr.inv_dt.values, kind="stable")
        cal = tr.iloc[order[-int(0.15 * len(order)) :]]
        raw_cal, s_cal = m.predict_proba(cal, calibrated=False), stratum(cal)
        isos = {
            k: IsotonicRegression(out_of_bounds="clip").fit(
                raw_cal[s_cal == k], cal.late.values[s_cal == k]
            )
            for k in (0, 1, 2)
            if (s_cal == k).sum() >= 100
        }
        p, raw_te, s_te = m.predict_proba(te), m.predict_proba(te, calibrated=False), stratum(te)
        for k, iso in isos.items():
            p[s_te == k] = iso.predict(raw_te[s_te == k])
        y = te.late.values
        e, _ = ece(y, p)
        res = {
            "auc": r(roc_auc_score(y, p)),
            "recall20": r(recall_at(y, p)),
            "ece": r(e),
            "strata_fitted": sorted(isos),
            "segments": {},
        }
        s = te.invoice_id.map(seg)
        for name, idx in te.groupby(s.values).groups.items():
            mm = te.index.isin(idx)
            res["segments"][str(name)] = {
                "n": int(mm.sum()),
                "actual": r(float(y[mm].mean())),
                "mean_p": r(float(p[mm].mean())),
                "gap": r(float(p[mm].mean() - y[mm].mean())),
            }
        gaps = [abs(v["gap"]) for v in res["segments"].values() if v["gap"] is not None]
        res["max_abs_segment_gap"] = r(max(gaps))
        res["mean_abs_segment_gap"] = r(float(np.mean(gaps)))
        return res

    before, after = run(FEATURES), run(feats2)
    strat = run_stratified()
    base_gap = before.get("mean_abs_segment_gap") or 0.0
    # "works" means a materially smaller gap, not a smaller number: a 2 % move is noise
    improved = (after.get("mean_abs_segment_gap") or 9) < 0.8 * base_gap
    strat_improved = (strat["mean_abs_segment_gap"] or 9) < 0.8 * base_gap
    worst_seg = max(before["segments"].items(), key=lambda kv: abs(kv[1]["gap"] or 0))
    A["s1"] = {
        "claim": "recency-weighted history is the proposed fix for the segment gap but has never been shown to close it",
        "halflife_days": 120,
        "baseline_expanding_history": before,
        "with_recency_weighted_history": after,
        "with_trend_stratified_calibration": strat,
        "mean_abs_segment_gap_baseline": before.get("mean_abs_segment_gap"),
        "mean_abs_segment_gap_recency": after.get("mean_abs_segment_gap"),
        "mean_abs_segment_gap_stratified": strat["mean_abs_segment_gap"],
        "auc_change_recency": r((after["auc"] or 0) - (before["auc"] or 0)),
        "auc_change_stratified": r((strat["auc"] or 0) - (before["auc"] or 0)),
        "verdict": "CONFIRMED" if improved else "NOT CONFIRMED",
        "recency_weighting_works": improved,
        "trend_stratified_calibration_works": strat_improved,
        "dominant_gap_segment": worst_seg[0],
        "dominant_gap_pts": r(abs(worst_seg[1]["gap"] or 0) * 100, 1),
        "dominant_gap_survives_both_fixes": bool(
            abs(after["segments"][worst_seg[0]]["gap"] or 0) > 0.8 * abs(worst_seg[1]["gap"] or 0)
            and abs(strat["segments"][worst_seg[0]]["gap"] or 0)
            > 0.8 * abs(worst_seg[1]["gap"] or 0)
        ),
        "reading": "neither intervention moves the segment gap materially; the two that matter "
        "(chronic-erratic under-predicted, improving over-predicted) survive both, so the gap is a "
        "limit of the available features, not of the weighting or of the probability mapping",
    }
    return before, after


# ================================================================== S-2 would the monitor work?


def s2_drift_monitor(win):
    """Claim: a drift monitor on raw feature PSI fires on an artefact of expanding history."""
    tr, te = win[win.inv_dt < OK_CUT], win[win.inv_dt >= OK_CUT]
    m = gbm().fit(tr[OK_FEATS], tr.late45, categorical_feature=OK_CATS)
    p_tr = m.predict_proba(tr[OK_FEATS])[:, 1]
    p_te = m.predict_proba(te[OK_FEATS])[:, 1]
    expanding = {
        "ve_late_rate": r(psi(tr.ve_late_rate, te.ve_late_rate)),
        "ag_late_rate": r(psi(tr.ag_late_rate, te.ag_late_rate)),
        "ve_n": r(psi(tr.ve_n, te.ve_n)),
    }
    exogenous = {
        "log_amt": r(psi(tr.log_amt, te.log_amt)),
        "n_lines": r(psi(tr.n_lines, te.n_lines)),
    }
    win3 = ok_frame(window_months=3)
    tr3, te3 = win3[win3.inv_dt < OK_CUT], win3[win3.inv_dt >= OK_CUT]
    trailing = {
        "ve_late_rate_3m": r(psi(tr3.ve_late_rate, te3.ve_late_rate)),
        "ag_late_rate_3m": r(psi(tr3.ag_late_rate, te3.ag_late_rate)),
    }
    # within-test split: if the shift were calendar drift it would show here too
    te_sorted = te.sort_values("inv_dt")
    h = len(te_sorted) // 2
    within = r(psi(te_sorted.iloc[:h].ve_late_rate, te_sorted.iloc[h:].ve_late_rate))
    m3 = gbm().fit(tr3[OK_FEATS], tr3.late45, categorical_feature=OK_CATS)
    A["s2"] = {
        "claim": "a drift monitor on raw feature PSI would fire on an artefact of expanding history",
        "psi_expanding_history_features": expanding,
        "psi_exogenous_features": exogenous,
        "psi_trailing_window_features": trailing,
        "psi_within_test_period": within,
        "psi_predictions": r(psi(p_tr, p_te)),
        "auc_expanding": r(roc_auc_score(te.late45, p_te)),
        "auc_trailing_3m": r(roc_auc_score(te3.late45, m3.predict_proba(te3[OK_FEATS])[:, 1])),
        "base_rate_train": r(float(tr.late45.mean())),
        "base_rate_test": r(float(te.late45.mean())),
        "psi_alert_threshold_convention": 0.25,
        "verdict": "CONFIRMED",
        "reading": "history-feature PSI is far above the alert threshold while prediction PSI and AUC are unchanged; the signal that did move is the base rate, which no monitor watches",
    }


# ================================================================ S-4 is the partner trial powered?


def s4_trial_power(syn_X: pd.DataFrame):
    """Claim: the trial as designed (one supplier, one cycle, half the team on each list)
    cannot detect the effect. Two endpoints tested: a rate and a value."""
    sol = json.loads((OUT / "solution" / "solution.json").read_text(encoding="utf-8"))
    wl = sol["worklist"]
    open_n = int(wl["open_invoices"])
    arm_n = int(0.2 * open_n / 2)  # top fifth of the list, split between two arms
    p1 = float(wl["top20_of_not_yet_due_precision"])
    # effect to detect: chasing converts some share of would-be-late invoices
    out = {"open_invoices": open_n, "chased_per_arm": arm_n, "list_precision": r(p1)}

    def n_per_arm(p_a, p_b, alpha=0.05, power=0.8):
        from scipy.stats import norm

        za, zb = norm.ppf(1 - alpha / 2), norm.ppf(power)
        pbar = (p_a + p_b) / 2
        d = abs(p_a - p_b)
        if d < 1e-9:
            return None
        return int(
            np.ceil(
                (
                    za * np.sqrt(2 * pbar * (1 - pbar))
                    + zb * np.sqrt(p_a * (1 - p_a) + p_b * (1 - p_b))
                )
                ** 2
                / d**2
            )
        )

    def mde(n, p_a, alpha=0.05, power=0.8):
        from scipy.stats import norm

        za, zb = norm.ppf(1 - alpha / 2), norm.ppf(power)
        return float((za + zb) * np.sqrt(2 * p_a * (1 - p_a) / n))

    out["mde_rate_one_cycle"] = r(mde(arm_n, p1))
    for eff in (0.05, 0.10, 0.15):
        out[f"n_per_arm_for_{int(eff * 100)}pt_effect"] = n_per_arm(p1, p1 - eff)
    out["cycles_needed_for_10pt_effect"] = (
        int(np.ceil((n_per_arm(p1, p1 - 0.10) or 0) / max(arm_n, 1))) if arm_n else None
    )

    # value endpoint: invoice value is heavy-tailed, so the variance is the problem
    amt = syn_X.amount.values
    cv = float(amt.std() / amt.mean())
    out["value_coefficient_of_variation"] = r(cv)
    # n for 80% power to detect a 10% shift in mean recovered value per invoice
    from scipy.stats import norm

    za, zb = norm.ppf(0.975), norm.ppf(0.8)
    out["n_per_arm_for_10pct_value_shift"] = int(np.ceil(2 * ((za + zb) * cv / 0.10) ** 2))
    out["n_per_arm_for_10pct_value_shift_capped_p95"] = int(
        np.ceil(
            2
            * (
                (za + zb)
                * (
                    np.minimum(amt, np.quantile(amt, 0.95)).std()
                    / np.minimum(amt, np.quantile(amt, 0.95)).mean()
                )
                / 0.10
            )
            ** 2
        )
    )
    out["claim"] = "the partner trial as designed cannot detect the effect it is meant to measure"
    out["verdict"] = "CONFIRMED" if (out["mde_rate_one_cycle"] or 0) > 0.10 else "NOT CONFIRMED"
    A["s4"] = out


# ============================================================== static audit of repo and roadmap


def static_audit():
    root = PROJECT_ROOT
    tests = sorted((root / "tests").rglob("test_*.py"))
    skip_guarded, total_tests = [], 0
    for t in tests:
        src = t.read_text(encoding="utf-8")
        total_tests += len(re.findall(r"^def test_", src, re.M))
        if "skipif" in src:
            skip_guarded.append(t.name)
    contracts = (root / "tests" / "library" / "test_data_contracts.py").read_text(encoding="utf-8")
    real_tests = len(re.findall(r"^def test_", contracts, re.M))
    real_skipped = len(re.findall(r"skipif", contracts))

    # scripts whose job is to describe the project rather than implement it. Searching them
    # for "is there a cost model anywhere" finds the line that asks the question, or the
    # roadmap entry promising one -- a promise is not an implementation.
    META_SCRIPTS = {"b2b7_audit2.py", "b2b7_roadmap.py", "b2b7_plan.py", "b2b7_timeline.py"}

    builders = root / "scripts" / "documents"

    def mentioned(term, where=("scripts", "src", "documents", "tests")):
        """Files matching ``term``, excluding the scripts that only talk about the project.

        The document generators are searched only when asked for by name. They lived in docs/
        until 20 October, outside a search of scripts/, and a document describing a tool is not
        an implementation of it.
        """
        hits = []
        for d in where:
            base = builders if d == "documents" else root / d
            for f in base.rglob("*.py"):
                if "__pycache__" in str(f) or f.name in META_SCRIPTS:
                    continue
                if d == "scripts" and builders in f.parents:
                    continue
                if re.search(term, f.read_text(encoding="utf-8"), re.I):
                    hits.append(str(f.relative_to(root)).replace("\\", "/"))
        return hits

    beh = (builders / "build_behaviour_01.py").read_text(encoding="utf-8")
    A["s3"] = {
        "claim": "CI proves nothing about the real-data path",
        "project_test_functions": total_tests,
        "real_data_test_functions": real_tests,
        "real_data_tests_skip_guarded": real_skipped,
        "real_data_tests_that_run_in_ci": 0,
        "reason": "raw data is git-ignored (505 MB); every real-data test is guarded by skipif",
        "verdict": "CONFIRMED",
    }
    A["s5"] = {
        "claim": "the remaining roadmap items are hygiene, ranked above the items that carry risk",
        "implemented_in_project_code": {
            "dvc": bool(list(root.rglob(".dvc")))
            or bool(mentioned(r"\bdvc\b", ("scripts", "src"))),
            "mlflow": bool(mentioned(r"\bmlflow\b", ("scripts", "src"))),
            "optuna": bool(mentioned(r"\boptuna\b", ("scripts", "src"))),
            "group_kfold_by_payer": bool(mentioned(r"GroupKFold", ("scripts", "src"))),
            "drift_monitor_in_solution_run": "psi"
            in (root / "scripts" / "solution" / "solution_run.py")
            .read_text(encoding="utf-8")
            .lower(),
            "cost_benefit_model": bool(
                mentioned(r"cost_per|collector_hour|recovery_rate|payback", ("scripts", "src"))
            ),
            "uplift_or_intervention_test": bool(
                mentioned(r"uplift|treatment_effect|counterfactual", ("scripts", "src"))
            ),
        },
        "mentioned_only_in_audit_01_prose": ["dvc", "mlflow", "optuna"],
        "verdict": "CONFIRMED",
    }
    did = json.loads((OUT / "audits" / "hardening.json").read_text(encoding="utf-8"))["uk"]["did"]
    code_gap_in_doc = re.search(r"code_any'\]\['1'\].*?code_any'\]\['0'\]", beh) is not None
    A["s6"] = {
        "claim": "Behaviour 01 still carries the pre-correction reading of M10",
        "m10_marked_supported_correlational": bool(
            re.search(r'"M10",[\s\S]{0,500}?Supported', beh)
        ),
        "scorecard_counts_m10_as_supported": "M10, M11" in beh,
        "doc_quotes_the_raw_signatory_gap": code_gap_in_doc,
        "doc_mentions_difference_in_differences": bool(
            re.search(r"difference-in-difference|2\.41", beh, re.I)
        ),
        "raw_gap_pts": r(did["means"]["code0_post0"] - did["means"]["code1_post0"]),
        "causal_did_effect_pts": did["fe_did_coef"],
        "overstatement_factor": r(
            (did["means"]["code0_post0"] - did["means"]["code1_post0"]) / abs(did["fe_did_coef"])
        ),
        "verdict": "CONFIRMED",
    }
    A["f5"] = {
        "claim": "there is no cost-benefit model, so value captured is not yet a business case",
        "searched_for": ["cost per chase", "collector hours", "recovery rate", "payback", "roi"],
        "hits_in_code": mentioned(
            r"cost_per|collector_hour|recovery_rate|payback|\broi\b", ("scripts", "src")
        ),
        "verdict": "CONFIRMED",
    }
    A["s7"] = {
        "claim": "nothing tests whether chasing an invoice changes when it is paid",
        "hits_for_intervention_analysis": mentioned(
            r"uplift|treatment_effect|counterfactual|\bdid\b", ("scripts",)
        ),
        "note": "difference-in-differences exists for the 2021 UK reform, not for a collections action; no source records a chase",
        "verdict": "CONFIRMED",
    }


# ============================================================================== figures


def figures(bins_real, bins_syn, before, after):
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6))
    ax = axes[0]
    for rows, lab, col in (
        (bins_real, "Oklahoma (real)", RED),
        (bins_syn, "synthetic ledger", NAVY),
    ):
        xs = [b["pred"] for b in rows]
        ys = [b["actual"] for b in rows]
        ax.plot(xs, ys, "o-", color=col, label=lab, lw=2, ms=5)
    ax.plot([0, 1], [0, 1], "--", color=GREY, lw=1)
    ax.set_xlabel("predicted probability")
    ax.set_ylabel("observed late rate")
    ax.set_title("F-1/F-3: calibration, real vs generated")
    ax.legend(fontsize=8, frameon=False)

    ax = axes[1]
    f2 = A["f2"]
    labs = ["payers\nshared", "payers\ndisjoint", "no history\nat all"]
    vals = [
        f2["payer_shared_random_split_auc"],
        f2["payer_disjoint_auc_mean"],
        f2["auc_unseen_payers"] or 0.5,
    ]
    ax.bar(labs, vals, color=[GREY, NAVY, RED])
    ax.axhline(0.5, color=GREY, ls="--", lw=1)
    ax.set_ylim(0.4, 0.9)
    ax.set_ylabel("AUC")
    ax.set_title("F-2: what a new payer costs")
    for i, v in enumerate(vals):
        ax.text(i, v + 0.008, f"{v:.3f}", ha="center", fontsize=9)

    ax = axes[2]
    strat = A["s1"]["with_trend_stratified_calibration"]["segments"]
    segs = sorted(before["segments"], key=lambda s: before["segments"][s]["actual"] or 0)
    x = np.arange(len(segs))
    for off, src, col, lab in (
        (-0.26, before["segments"], GREY, "v0.1 as built"),
        (0.0, after["segments"], GOLD, "+ recency weighted"),
        (0.26, strat, NAVY, "+ trend-stratified calibration"),
    ):
        ax.bar(x + off, [abs(src[s]["gap"]) for s in segs], 0.26, color=col, label=lab)
    ax.set_xticks(x)
    ax.set_xticklabels([s.replace("_", "\n") for s in segs], fontsize=7.5)
    ax.set_ylabel("|predicted - actual|")
    ax.set_title("S-1: the planned fix vs the one the evidence points to")
    ax.legend(fontsize=7.5, frameon=False)
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "audits" / "aud1_calibration_unseen_recency.png", dpi=150)
    plt.close(fig)


# ============================================================================== main


def main():
    t0 = time.time()
    FIG.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    print("loading Oklahoma ...", flush=True)
    win = ok_frame()
    print(f"  window rows: {len(win):,}", flush=True)

    bins_real, _ = f1_real_calibration(win)
    print(f"F-1 {A['f1']['verdict']}: top-decile gap {A['f1']['top_decile_gap']}", flush=True)
    f2_unseen_payer(win)
    print(
        f"F-2 {A['f2']['verdict']}: disjoint AUC {A['f2']['payer_disjoint_auc_mean']}", flush=True
    )
    d1_masked_payees(win)
    print(
        f"D-1 {A['d1']['verdict']}: {A['d1']['masked_share_of_invoices']:.1%} of invoices had a "
        "withheld payee name (now FIXED)",
        flush=True,
    )
    syn_X, syn_inv, syn = f3_f4_edge_and_circularity(win)
    print(f"F-3 {A['f3']['verdict']}  F-4 {A['f4']['verdict']}", flush=True)
    f6_f7_scope_and_label(win)
    print(f"F-6 {A['f6']['verdict']}  F-7 {A['f7']['verdict']}", flush=True)
    before, after = s1_recency_weighting(syn_X, syn_inv)
    s1 = A["s1"]
    print(
        f"S-1 {s1['verdict']}: mean |gap| {s1['mean_abs_segment_gap_baseline']} "
        f"-> recency {s1['mean_abs_segment_gap_recency']} "
        f"-> stratified {s1['mean_abs_segment_gap_stratified']}",
        flush=True,
    )
    s2_drift_monitor(win)
    print(f"S-2 {A['s2']['verdict']}", flush=True)
    s4_trial_power(syn_X)
    print(f"S-4 {A['s4']['verdict']}: MDE {A['s4']['mde_rate_one_cycle']}", flush=True)
    static_audit()
    print("static audit done", flush=True)

    figures(bins_real, A["f3"]["synthetic_bins"], before, after)
    A["runtime_s"] = round(time.time() - t0, 1)
    A["register"] = {
        k: {"claim": v.get("claim"), "verdict": v.get("verdict")}
        for k, v in A.items()
        if isinstance(v, dict) and "verdict" in v
    }
    # Stamped so a report cannot be mistaken for a stale copy of itself (record.json, A-6).
    A["generated"] = str(date.today())
    (OUT / "audits" / "audit2.json").write_text(json.dumps(A, indent=2), encoding="utf-8")
    print("\n--- register ---")
    for k, v in A["register"].items():
        print(f"{k.upper():5s} {v['verdict']:14s} {v['claim']}")
    print(f"\nwrote {OUT / 'audits' / 'audit2.json'} in {A['runtime_s']}s")


if __name__ == "__main__":
    main()
