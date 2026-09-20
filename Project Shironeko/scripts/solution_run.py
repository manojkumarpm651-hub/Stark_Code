# ruff: noqa: E501
"""Solution v0.1, end to end: synthetic ledger -> features -> model -> evaluation -> work list.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution_run.py"

Outputs
  data/processed/synthetic_ledger/{invoices,customers,credit_notes}.parquet
  models/late_payment_v0.1.joblib
  reports/b2b7/solution.json                    metrics, calibration, segment analysis
  reports/b2b7/solution/worklist_<as_of>.csv     the ranked collections list
  reports/figures/b2b7/sol1_*.png
"""

from __future__ import annotations

import json
import time
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from shironeko.features.ledger import FEATURES, build_ledger_features  # noqa: E402
from shironeko.models.late_payment import LatePaymentModel  # noqa: E402
from shironeko.models.worklist import build_worklist  # noqa: E402
from shironeko.paths import FIGURES, MODELS, PROCESSED_DATA, REPORTS  # noqa: E402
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
    inv.to_parquet(pdir / "invoices.parquet", index=False)
    cust.reset_index().to_parquet(pdir / "customers.parquet", index=False)
    credits.to_parquet(pdir / "credit_notes.parquet", index=False)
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
    (OUT / "solution.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")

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
    fig.savefig(FIG / "sol1_capture_calibration_segments.png", dpi=200)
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
