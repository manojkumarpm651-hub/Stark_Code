# ruff: noqa: E501
"""Solution v0.1, end to end: synthetic ledger -> features -> model -> evaluation -> work list.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution/solution_run.py"

Outputs
  data/processed/synthetic_ledger/{invoices,customers,credit_notes}.parquet
  models/late_payment_v0.1.joblib
  reports/b2b7/solution/solution.json                    metrics, calibration, segment analysis
  reports/b2b7/solution/worklist_<as_of>.csv     the ranked collections list
  reports/figures/b2b7/solution/sol1_*.png
"""

from __future__ import annotations

import json
import time
import warnings
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from shironeko.features.ledger import FEATURES, build_ledger_features  # noqa: E402
from shironeko.models.late_payment import LatePaymentModel  # noqa: E402
from shironeko.models.worklist import MIN_HISTORY, build_worklist  # noqa: E402
from shironeko.paths import (  # noqa: E402
    FIGURES,
    MODELS,
    PARQUET_COMPRESSION,
    PROCESSED_DATA,
    REPORTS,
)
from shironeko.synth.ledger import LedgerParams, calibration_report, generate_ledger  # noqa: E402
from sklearn.metrics import (
    average_precision_score,
    mean_absolute_error,
    roc_auc_score,
)  # noqa: E402

warnings.filterwarnings("ignore")
FIG = FIGURES / "b2b7"
OUT = REPORTS / "b2b7"
SOL = OUT / "solution"
NAVY, GREY, GOLD, RED = "#1F3864", "#8A8A8A", "#C99A2E", "#B3392F"
SEED = 42
SPLIT = pd.Timestamp("2025-07-01")
AS_OF = pd.Timestamp("2025-11-01")
# Recalibration cohort (Audit 02, F-1). HORIZON: how long after the due date an invoice's
# outcome is treated as final -- 60 days covers 98.4 % of settlements in this ledger, the same
# standard Audit 01 applied to Oklahoma at 105 days (97.3 %). WINDOW: the trailing span of
# matured invoices to calibrate on, so the cohort tracks the recent rate rather than the
# training-period one.
RECAL_HORIZON_DAYS = 60
RECAL_WINDOW_DAYS = 180
rng = np.random.default_rng(SEED)


def r(x, n=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def recall_at(y, p, frac=0.2):
    k = max(1, int(frac * len(y)))
    return float(y[np.argsort(-p)[:k]].sum() / max(1, y.sum()))


def capture(y, p, amt, frac=0.2, cap_q=None):
    a = np.minimum(amt, np.quantile(amt, cap_q)) if cap_q else amt
    late = a * y
    k = max(1, int(frac * len(y)))
    return float(late[np.argsort(-(p * a))[:k]].sum() / late.sum()), float(
        late[np.argsort(-a)[:k]].sum() / late.sum()
    )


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
    return float(out), rows


def top_decile_gap(y: np.ndarray, p: np.ndarray, frac: float = 0.1) -> float:
    """Predicted minus observed late rate in the top-scoring slice -- where the list is worked."""
    k = max(1, int(frac * len(y)))
    top = np.argsort(-p)[:k]
    return float(p[top].mean() - y[top].mean())


def drift_stress(model: LatePaymentModel, te: pd.DataFrame, target_rate: float) -> dict:
    """Force a base-rate shift on the test set and check the calibration repairs still work.

    Audit 02, F-1 found this failure on real data and could not find it on this ledger, which
    has no drift of its own: the calibrator fitted during training carries the training base
    rate, and when the real rate falls the frozen calibrator pushes scores the wrong way. Here
    the shift is induced by thinning the late invoices, so the defect and its two fixes are
    measurable on generated data and a regression would be caught.
    """
    late_idx = np.flatnonzero(te.late.values == 1)
    ontime_idx = np.flatnonzero(te.late.values == 0)
    keep_late = int(len(ontime_idx) * target_rate / (1 - target_rate))
    if keep_late >= len(late_idx):
        return {"skipped": "test set already at or below the target rate"}
    chosen = np.concatenate([ontime_idx, rng.choice(late_idx, keep_late, replace=False)])
    sh = te.iloc[np.sort(chosen)].sort_values("inv_dt")
    y = sh.late.values

    as_trained = model.predict_proba(sh)
    # (a) the shipped behaviour: calibrator frozen at the training base rate
    out = {
        "induced_base_rate": r(float(y.mean())),
        "calibration_rate_at_training": r(model.calibration_rate),
        "n": int(len(sh)),
        "as_trained": {
            "ece": r(ece(y, as_trained)[0]),
            "top_decile_gap": r(top_decile_gap(y, as_trained)),
        },
    }
    # (b) prior correction: no labels needed, just the rate we expect to see
    try:
        model.set_prior(float(y.mean()))
        p = model.predict_proba(sh)
        out["prior_corrected"] = {"ece": r(ece(y, p)[0]), "top_decile_gap": r(top_decile_gap(y, p))}
    finally:
        model.set_prior(None)
    # (c) refit the calibrator on the earliest quarter of the shifted period, score the rest
    n_fresh = int(0.25 * len(sh))
    fresh, rest = sh.iloc[:n_fresh], sh.iloc[n_fresh:]
    fresh = fresh[fresh.pay_dt.notna()]  # written-off invoices settle at a horizon, not a date
    snapshot = (model.calibrator, model.calibration_rate, dict(model.meta))
    try:
        model.recalibrate(fresh, fresh.late, as_of=fresh.pay_dt.max())
        p = model.predict_proba(rest)
        out["recalibrated"] = {
            "n_fit": int(len(fresh)),
            "n_scored": int(len(rest)),
            "ece": r(ece(rest.late.values, p)[0]),
            "top_decile_gap": r(top_decile_gap(rest.late.values, p)),
        }
    finally:
        model.calibrator, model.calibration_rate, model.meta = snapshot
    best = min(
        ("as_trained", "prior_corrected", "recalibrated"),
        key=lambda k_: abs(out.get(k_, {}).get("top_decile_gap") or 9),
    )
    out["smallest_gap"] = best
    return out


def evaluate(model: LatePaymentModel, te: pd.DataFrame) -> dict:
    y, amt = te.late.values, te.amount.values
    p = model.predict_proba(te)
    p_raw = model.predict_proba(te, calibrated=False)
    cap_m, cap_a = capture(y, p, amt)
    capc_m, capc_a = capture(y, p, amt, cap_q=0.95)
    e, bins = ece(y, p)
    e_raw, _ = ece(y, p_raw)
    late_te = te[te.late == 1]
    mae = mean_absolute_error(late_te.days_late.clip(upper=120), model.predict_days_late(late_te))
    mae_naive = mean_absolute_error(
        late_te.days_late.clip(upper=120),
        np.full(len(late_te), late_te.days_late.clip(upper=120).median()),
    )
    boots = {"auc": [], "recall20": [], "capture_capped": []}
    idx = np.arange(len(y))
    for _ in range(200):
        s = rng.choice(idx, len(idx), replace=True)
        boots["auc"].append(roc_auc_score(y[s], p[s]))
        boots["recall20"].append(recall_at(y[s], p[s]))
        boots["capture_capped"].append(capture(y[s], p[s], amt[s], cap_q=0.95)[0])

    # Audit 02, F-2 / Roadmap 02 phase A1: one figure covering two populations is a reporting
    # failure, so report both. A payer below MIN_HISTORY has nothing for the history features
    # to read, and its score is a prior rather than a prediction.
    known = te.h_n.fillna(0).values >= MIN_HISTORY
    by_history = {}
    for name, m in (("known_payer", known), ("no_payer_history", ~known)):
        if m.sum() < 30:
            by_history[name] = {"n": int(m.sum()), "note": "too few rows to score"}
            continue
        by_history[name] = {
            "n": int(m.sum()),
            "share_of_rows": r(float(m.mean())),
            "base_rate": r(float(y[m].mean())),
            "auc": r(roc_auc_score(y[m], p[m])) if len(set(y[m])) > 1 else None,
            "recall_at_20": r(recall_at(y[m], p[m])),
            "ece": r(ece(y[m], p[m])[0]),
            "basis": "prediction" if name == "known_payer" else f"prior (< {MIN_HISTORY} settled)",
        }
    if all("auc" in v and v["auc"] for v in by_history.values()):
        by_history["auc_gap"] = r(
            by_history["known_payer"]["auc"] - by_history["no_payer_history"]["auc"]
        )
    else:
        # The generator creates every customer at t=0, so by the test cutoff almost nobody is
        # new and this ledger cannot exercise the split. The real figures for it come from
        # Oklahoma (Audit 02, F-2: 0.826 known against 0.775 unseen). F-3 again: a generated
        # ledger does not reproduce the populations real data contains. Acquiring customers
        # over time is a candidate change to synth/ledger.py, not made here because it would
        # move every v0.1 headline.
        by_history["coverage_gap"] = (
            "this ledger has too few payers without history to score the split; the real "
            "measurement is in audit2.json -> f2, from Oklahoma"
        )
    return {
        "n_test": int(len(te)),
        "base_rate": r(y.mean()),
        "auc": r(roc_auc_score(y, p)),
        "pr_auc": r(average_precision_score(y, p)),
        "recall_at_20": r(recall_at(y, p)),
        "precision_at_20": r(y[np.argsort(-p)[: int(0.2 * len(y))]].mean()),
        "capture_top20_model": r(cap_m),
        "capture_top20_amount": r(cap_a),
        "capture_top20_model_capped": r(capc_m),
        "capture_top20_amount_capped": r(capc_a),
        "ece_calibrated": r(e),
        "ece_raw": r(e_raw),
        "by_payer_history": by_history,
        "mean_pred": r(p.mean()),
        "reliability_bins": bins,
        "days_late_mae_model": r(mae, 1),
        "days_late_mae_naive": r(mae_naive, 1),
        "ci": {
            k: {"lo": r(np.percentile(v, 2.5)), "hi": r(np.percentile(v, 97.5))}
            for k, v in boots.items()
        },
        "p": p,
    }


def main() -> None:
    t0 = time.time()
    params = LedgerParams(n_customers=600, months=24, seed=SEED)
    inv, cust, credits = generate_ledger(params)
    calib = calibration_report(inv)
    pdir = PROCESSED_DATA / "synthetic_ledger"
    pdir.mkdir(parents=True, exist_ok=True)
    inv.to_parquet(pdir / "invoices.parquet", index=False, compression=PARQUET_COMPRESSION)
    cust.reset_index().to_parquet(
        pdir / "customers.parquet", index=False, compression=PARQUET_COMPRESSION
    )
    credits.to_parquet(pdir / "credit_notes.parquet", index=False, compression=PARQUET_COMPRESSION)
    print(
        f"ledger: {len(inv):,} invoices, {len(cust)} customers, {len(credits):,} credit notes ({time.time() - t0:.0f}s)"
    )

    X = build_ledger_features(inv)
    tr, te = X[X.inv_dt < SPLIT], X[X.inv_dt >= SPLIT]
    model = LatePaymentModel(seed=SEED).fit(tr, tr.late, tr.days_late, tr.inv_dt)
    ev = evaluate(model, te)
    p_te = ev.pop("p")
    print(
        f"test: n={ev['n_test']:,} base {ev['base_rate']:.3f} AUC {ev['auc']:.3f} recall@20 {ev['recall_at_20']:.3f} capture {ev['capture_top20_model']:.3f} vs amount {ev['capture_top20_amount']:.3f} ECE {ev['ece_calibrated']:.3f} ({time.time() - t0:.0f}s)"
    )

    stress = drift_stress(model, te, target_rate=0.8 * float(te.late.mean()))
    if "as_trained" in stress:
        print(
            f"drift stress: base {stress['induced_base_rate']:.3f} -> top-decile gap "
            f"as-trained {stress['as_trained']['top_decile_gap']:+.3f}, "
            f"prior-corrected {stress['prior_corrected']['top_decile_gap']:+.3f}, "
            f"recalibrated {stress['recalibrated']['top_decile_gap']:+.3f}"
        )

    # baselines: history only, and amount only
    base = {}
    for name, score in (
        ("prior_late_rate", te.h_late_rate.fillna(tr.late.mean()).values),
        ("amount", te.amount.values),
        ("disputed", te.disputed.values.astype(float)),
    ):
        base[name] = {
            "auc": r(roc_auc_score(te.late, score)),
            "recall_at_20": r(recall_at(te.late.values, score)),
        }

    # rolling cutoffs
    rolling = []
    for c in ("2025-04-01", "2025-07-01", "2025-10-01"):
        cut = pd.Timestamp(c)
        tr_, te_ = (
            X[X.inv_dt < cut],
            X[(X.inv_dt >= cut) & (X.inv_dt < cut + pd.DateOffset(months=3))],
        )
        m_ = LatePaymentModel(seed=SEED).fit(tr_, tr_.late, tr_.days_late, tr_.inv_dt)
        p_ = m_.predict_proba(te_)
        rolling.append(
            {
                "cutoff": c,
                "n_train": int(len(tr_)),
                "n_test": int(len(te_)),
                "auc": r(roc_auc_score(te_.late, p_)),
                "recall_at_20": r(recall_at(te_.late.values, p_)),
            }
        )

    # does the model separate the hidden segments? (segment is never a feature)
    seg = (
        te.assign(p=p_te)
        .groupby("segment")
        .agg(n=("late", "size"), actual_late=("late", "mean"), mean_p=("p", "mean"))
        .round(3)
    )

    # work list as of AS_OF: invoices raised on or before AS_OF and not yet settled/written off
    known_at = inv.pay_dt.copy()
    wo = inv.written_off == 1
    known_at[wo] = inv.due_dt[wo] + pd.to_timedelta(180, unit="D")
    open_mask = (X.inv_dt <= AS_OF) & (known_at.isna() | (known_at > AS_OF))
    open_inv = X[open_mask]

    # Audit 02, F-1: refresh the calibrator before scoring anything. The cohort is invoices that
    # fell due at least RECAL_HORIZON_DAYS before AS_OF, not simply those that have settled --
    # "settled so far" conditions on the outcome, because the slow payers are still open.
    mature_by = AS_OF - pd.to_timedelta(RECAL_HORIZON_DAYS, unit="D")
    window_from = mature_by - pd.to_timedelta(RECAL_WINDOW_DAYS, unit="D")
    matured = X[(X.due_dt <= mature_by) & (X.due_dt > window_from)]
    matured_late = ((matured.days_late > 0) | matured.pay_dt.isna()).astype(float)
    settled_only = X[X.pay_dt.notna() & (X.pay_dt <= AS_OF) & (X.inv_dt >= SPLIT)]
    settled_only_rate = float((settled_only.days_late > 0).mean())
    rate_before = model.calibration_rate
    model.recalibrate(matured, matured_late, as_of=AS_OF, horizon_days=RECAL_HORIZON_DAYS)
    print(
        f"recalibrated on {len(matured):,} invoices due {window_from.date()} to "
        f"{mature_by.date()}: calibration rate {rate_before:.3f} -> "
        f"{model.calibration_rate:.3f} (a settled-only cohort would read "
        f"{settled_only_rate:.3f}, biased low by censoring)"
    )

    wl = build_worklist(open_inv, model, AS_OF)
    SOL.mkdir(parents=True, exist_ok=True)
    wl_path = SOL / f"worklist_{AS_OF.date()}.csv"
    wl.to_csv(wl_path, index=False)
    # how good is that list against what actually happened to the open invoices?
    truth = inv.set_index("invoice_id").loc[wl.invoice_id]
    wl_eval = wl.assign(actual_late=truth.late.values, actual_amt=truth.amount.values)
    not_due = wl_eval[wl_eval.status == "not yet due"]
    k = max(1, int(0.2 * len(not_due)))
    top = not_due.head(k)  # the list is already in rank order
    late_val = not_due.actual_late * not_due.actual_amt
    wl_stats = {
        "as_of": str(AS_OF.date()),
        "open_invoices": int(len(wl)),
        "open_value": r(wl.amount.sum(), 0),
        "status_counts": {k_: int(v) for k_, v in wl.status.value_counts().items()},
        "segment_counts": {k_: int(v) for k_, v in wl.segment.value_counts().items()},
        "giants": int(wl.giant.sum()),
        "not_yet_due_n": int(len(not_due)),
        "not_yet_due_eventually_late_rate": r(not_due.actual_late.mean()),
        "top20_of_not_yet_due_precision": r(top.actual_late.mean()),
        "top20_of_not_yet_due_late_value_captured": r(
            (top.actual_late * top.actual_amt).sum() / late_val.sum()
        ),
        "top20_amount_first_late_value_captured": r(
            (
                not_due.sort_values("amount", ascending=False)
                .head(k)
                .pipe(lambda d: (d.actual_late * d.actual_amt).sum())
            )
            / late_val.sum()
        ),
    }

    # segment agreement: worklist segment vs hidden truth
    seg_map = {
        "prompt": "reliable",
        "steady": "occasional",
        "chronic_consistent": "chronic, consistent lag",
        "chronic_erratic": "chronic, erratic",
        "improving": "occasional",
        "worsening": "worsening",
    }
    agree = (wl_eval.segment.values == truth.segment.map(seg_map).values).mean()

    model_path = model.save(MODELS / "late_payment_v0.1.joblib")
    res = {
        "version": "0.1",
        "ledger_params": {
            k: (v if not isinstance(v, dict) else v) for k, v in params.__dict__.items()
        },
        "calibration": calib,
        "split": str(SPLIT.date()),
        "n_train": int(len(tr)),
        "features": FEATURES,
        "model_meta": model.meta,
        "test": ev,
        "drift_stress": stress,
        "calibration_refresh": {
            "horizon_days": RECAL_HORIZON_DAYS,
            "window_days": RECAL_WINDOW_DAYS,
            "cohort_due_between": [str(window_from.date()), str(mature_by.date())],
            "n_matured_cohort": int(len(matured)),
            "share_of_cohort_still_unsettled": r(float(matured.pay_dt.isna().mean())),
            "calibration_rate_at_training": r(rate_before),
            "calibration_rate_at_scoring": r(model.calibration_rate),
            "settled_only_rate_would_be": r(settled_only_rate),
            "note": "a settled-only cohort reads low because the slow payers are still open; "
            "the matured cohort counts an invoice unpaid past the horizon as late",
        },
        "baselines": base,
        "rolling": rolling,
        "segment_separation": {k_: v for k_, v in seg.to_dict("index").items()},
        "feature_importance_top": model.feature_importance().head(8).to_dict(),
        "worklist": wl_stats,
        "worklist_segment_agreement_with_truth": r(agree),
        "worklist_path": str(wl_path),
        "model_path": str(model_path),
        "runtime_s": r(time.time() - t0, 0),
    }
    # Stamped so a report cannot be mistaken for a stale copy of itself (record.json, A-6).
    res["generated"] = str(date.today())
    (OUT / "solution" / "solution.json").write_text(
        json.dumps(res, indent=2, default=str), encoding="utf-8"
    )

    # figures
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "bold",
            "axes.titlesize": 10,
        }
    )
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.0))
    y, amt = te.late.values, te.amount.values
    xs = np.linspace(0.02, 1, 50)
    for name, order, c in (
        ("model", np.argsort(-(p_te * amt)), NAVY),
        ("largest amount first", np.argsort(-amt), GOLD),
    ):
        cum = np.cumsum((amt * y)[order]) / (amt * y).sum()
        axes[0].plot(
            xs * 100,
            [cum[min(int(f * len(y)) - 1, len(y) - 1)] * 100 for f in xs],
            color=c,
            lw=2,
            label=name,
        )
    axes[0].plot([0, 100], [0, 100], ls="--", color=GREY, lw=1, label="random")
    axes[0].axvline(20, color=GREY, ls=":", lw=0.8)
    axes[0].set_xlabel("% of list worked")
    axes[0].set_ylabel("% of late value captured")
    axes[0].set_title("Work-list capture (test period)")
    axes[0].legend(frameon=False, fontsize=8, loc="lower right")
    b = ev["reliability_bins"]
    axes[1].plot([x["pred"] for x in b], [x["actual"] for x in b], marker="o", color=NAVY, lw=2)
    axes[1].plot([0, 1], [0, 1], ls="--", color=GREY, lw=1)
    axes[1].set_xlabel("predicted probability")
    axes[1].set_ylabel("observed share late")
    axes[1].set_title(f"Calibration (ECE {ev['ece_calibrated']:.3f})")
    segs = list(seg.index)
    x = np.arange(len(segs))
    axes[2].bar(x - 0.2, seg.actual_late.values * 100, width=0.4, color=NAVY, label="actual % late")
    axes[2].bar(x + 0.2, seg.mean_p.values * 100, width=0.4, color=GOLD, label="mean predicted %")
    axes[2].set_xticks(x)
    axes[2].set_xticklabels([s.replace("_", "\n") for s in segs], fontsize=7)
    axes[2].set_title("Hidden segments (never a feature)")
    axes[2].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "solution" / "sol1_capture_calibration_segments.png", dpi=200)
    plt.close(fig)
    print("segments:\n" + seg.to_string())
    print(
        "worklist:",
        {k_: v for k_, v in wl_stats.items() if k_ not in ("status_counts", "segment_counts")},
    )
    print("baselines:", base)
    print(f"saved solution.json, {wl_path.name}, {model_path.name} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
