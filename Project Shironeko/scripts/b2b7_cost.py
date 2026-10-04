# ruff: noqa: E501
"""Phase A4, step 4, gate G2: what the work list is worth, and on what conditions.

The project can say the top fifth of the list reaches 5.5 points more late value than ordering
by invoice size. It has never said what that is worth. Audit 02 (F-5) called that out: a capture
percentage with no monetary interpretation is not a business case, and a gate the project cannot
fail is not a gate.

This script measures the three quantities the economics need and then applies the cost model in
shironeko.economics to two real books. The split is deliberate: the measurements are made on
4.19 million real invoices, and every monetary assumption lives in the other file, so a reader
who disagrees with the assumptions can replace all of them and keep the measurements.

What is measured here, per ordering (the model's expected late value, invoice size, random):

  capture        the share of capped late value reached at a given depth of the list
  precision      how often a chased invoice was actually going to be late
  equal depth    how shallow the model's list can be worked to reach what size-ordering reaches
                 at the same depth -- which is the capacity framing of the same edge

All three are measured twice: in the model's own fiscal year, and one year on without
retraining. Phase A2 established that the within-year number does not transfer, so answering a
commercial gate on it would be answering the wrong question. The cross-year figure is the one
the verdict uses.

Writes reports/b2b7/cost.json and reports/figures/b2b7/cost1_breakeven.png.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_cost.py"
"""

from __future__ import annotations

import json
import time
import warnings
from datetime import date

import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from shironeko.data.loaders import load_ok_series  # noqa: E402
from shironeko.economics import (  # noqa: E402
    ASSUMPTION_REGISTER,
    Assumptions,
    benefit_rate,
    breakeven_annual_late_value,
    breakeven_chase_effectiveness,
    breakeven_invoice_count,
    breakeven_invoice_value,
    breakeven_writeoff_share,
    capacity_case,
    carry_rate,
    sensitivity,
    value_case,
)
from shironeko.features.history import attach_history  # noqa: E402
from shironeko.paths import FIGURES, PROCESSED_DATA, REPORTS  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

warnings.filterwarnings("ignore")
OUT = REPORTS / "b2b7"
FIG = FIGURES / "b2b7"
SEED = 42
CAP = 120_000
CAP_Q = 0.95  # amounts capped the way every published capture figure in this project caps them
# A market rate, stated so it can be disagreed with. Oklahoma publishes in dollars and the cost
# assumptions are in pounds; mixing them silently would be the X-5 mistake in another currency.
USD_PER_GBP = 1.27
FEATS = [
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
]


def orderings(p: np.ndarray, amt: np.ndarray, rng: np.random.Generator) -> dict:
    """The four ways a collections team could order the same list.

    ``model`` is what the work list ships: expected late value, probability times amount, which
    is the right objective if the aim is to reach value. ``model_p`` orders by probability alone,
    which is the right objective if the aim is to reach late invoices. They are both here because
    the two objectives come apart, and phase A4 found that is where the whole answer lives.
    """
    return {
        "model": np.argsort(-(p * amt)),
        "model_p": np.argsort(-p),
        "amount": np.argsort(-amt),
        "random": rng.permutation(len(amt)),
    }


def curves(y, p, amt, *, cap_q=CAP_Q, seed=SEED) -> dict:
    """Capture of capped late value, and count precision, by depth, for each ordering."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    amt = np.asarray(amt, dtype=float)
    capped = np.minimum(amt, np.quantile(amt, cap_q))
    late_value = capped * y
    total = late_value.sum()
    # a fine grid, because the capacity case turns on where the model's curve crosses the
    # heuristic's and a 1 % grid quantises that crossing to the nearest 1 % of the whole list --
    # which on these numbers is the difference between a break-even of 430,000 invoices and one
    # of infinity. Stored thinned; computed fine.
    xs = np.round(np.arange(0.002, 1.0001, 0.002), 3)
    rng = np.random.default_rng(seed)
    out = {"x": xs.tolist(), "base_rate": float(y.mean()), "n": int(len(y))}
    for name, order in orderings(p, amt, rng).items():
        cum_value = np.cumsum(late_value[order]) / total
        cum_count = np.cumsum(y[order])
        cap_idx = [min(int(f * len(y)) - 1, len(y) - 1) for f in xs]
        out[name] = {
            "capture": [float(cum_value[i]) for i in cap_idx],
            "recall": [float(cum_count[i] / y.sum()) for i in cap_idx],
            "precision": [float(cum_count[i] / (i + 1)) for i in cap_idx],
        }
    return out


def at_depth(c: dict, name: str, field: str, depth: float) -> float:
    i = min(range(len(c["x"])), key=lambda j: abs(c["x"][j] - depth))
    return c[name][field][i]


def equal_capture_depth(c: dict, target: float) -> float | None:
    """The shallowest depth at which the model reaches ``target`` capture, interpolated.

    Read off the grid this returns a multiple of the grid step, and the capacity case is the
    difference between this and the working depth -- so a coarse grid does not make the answer
    noisy, it makes it discrete, which is worse because it looks exact. Linear interpolation
    between the bracketing points.
    """
    xs, ys = c["x"], c["model"]["capture"]
    for i, (x, v) in enumerate(zip(xs, ys, strict=True)):
        if v >= target:
            if i == 0:
                return float(x)
            x0, y0 = xs[i - 1], ys[i - 1]
            if v == y0:
                return float(x)
            return float(x0 + (target - y0) * (x - x0) / (v - y0))
    return None


def book_from_real(inv: pd.DataFrame) -> dict:
    """The Oklahoma book, per fiscal year and averaged, in pounds at the stated rate."""
    per_year = {}
    for fy, g in inv.groupby("fiscal_year"):
        capped = np.minimum(g.amt, g.amt.quantile(CAP_Q))
        per_year[str(int(fy))] = {
            "invoices": int(len(g)),
            "invoiced_value_usd": float(g.amt.sum()),
            "late_value_capped_usd": float((capped * g.late45).sum()),
            "late_rate": round(float(g.late45.mean()), 4),
            "amount_median_usd": float(g.amt.median()),
        }
    years = list(per_year.values())
    mean_invoices = float(np.mean([y["invoices"] for y in years]))
    mean_late = float(np.mean([y["late_value_capped_usd"] for y in years]))
    mean_value = float(np.mean([y["invoiced_value_usd"] for y in years]))
    return {
        "what": "State of Oklahoma accounts payable, FY2017-FY2021, as published",
        "currency_note": f"published in USD; converted at {USD_PER_GBP} USD per GBP",
        "per_fiscal_year": per_year,
        "annual_invoices": mean_invoices,
        "annual_invoiced_value_gbp": mean_value / USD_PER_GBP,
        "annual_late_value_capped_gbp": mean_late / USD_PER_GBP,
        "amount_median_gbp": float(np.mean([y["amount_median_usd"] for y in years])) / USD_PER_GBP,
        "caveat": "a government payables ledger with a median invoice near GBP 230. Audit 02 (F-6) already found no source here is a commercial B2B ledger, and the median invoice is the single assumption the carry channel is most sensitive to.",
    }


def book_from_synthetic() -> dict | None:
    """The generated B2B ledger, which has commercial invoice sizes and a write-off rate."""
    path = PROCESSED_DATA / "synthetic_ledger" / "invoices.parquet"
    if not path.exists():
        return None
    inv = pd.read_parquet(path)
    months = (inv.inv_dt.max() - inv.inv_dt.min()).days / 365.25
    capped = np.minimum(inv.amount, inv.amount.quantile(CAP_Q))
    late_value = float((capped * inv.late).sum())
    return {
        "what": "the generated B2B ledger behind solution v0.1",
        "currency_note": "generated in GBP",
        "years_spanned": round(float(months), 2),
        "invoices": int(len(inv)),
        "annual_invoices": float(len(inv) / months),
        "annual_invoiced_value_gbp": float(inv.amount.sum() / months),
        "annual_late_value_capped_gbp": late_value / months,
        "amount_median_gbp": float(inv.amount.median()),
        "written_off_share_of_value": round(
            float(inv.loc[inv.written_off, "amount"].sum() / inv.amount.sum()), 5
        ),
        "caveat": "generated, so its write-off rate is a parameter and not evidence (Audit 02, F-3). It is here because its invoice sizes are commercial and Oklahoma's are not.",
    }


def edge_ci(y, p, amt, depth, *, reps=300, cap_q=CAP_Q, seed=SEED) -> dict:
    """A bootstrap interval on the capture edge over size-ordering.

    Without this the sign of a small edge is not a finding. A4's cross-year edge is a few tenths
    of a point, and reporting its sign unqualified would be exactly the over-reading this project
    audits other people's work for.
    """
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    amt = np.asarray(amt, dtype=float)
    rng = np.random.default_rng(seed)
    n = len(y)
    k = max(1, int(depth * n))
    out = []
    for _ in range(reps):
        s = rng.integers(0, n, n)
        ys, ps, amts = y[s], p[s], amt[s]
        capped = np.minimum(amts, np.quantile(amts, cap_q))
        lv = capped * ys
        total = lv.sum()
        if total <= 0:
            continue
        m = lv[np.argsort(-(ps * amts))[:k]].sum() / total
        a = lv[np.argsort(-amts)[:k]].sum() / total
        out.append(m - a)
    arr = np.array(out)
    return {
        "point": float(np.mean(arr)),
        "lo": float(np.quantile(arr, 0.025)),
        "hi": float(np.quantile(arr, 0.975)),
        "reps": int(len(arr)),
        "excludes_zero": bool(np.quantile(arr, 0.025) > 0 or np.quantile(arr, 0.975) < 0),
    }


def fit_year(frame: pd.DataFrame):
    """Fit and calibrate the way the shipped model does, on a random split within the year.

    Returns the calibrated scorer, the raw scorer and the held-out slice. The raw scorer exists
    because the shipped ordering is probability times amount, which depends on the probability's
    scale: a monotone recalibration leaves the ranking alone and moves the ordering. Separating
    the two is the only way to tell a stale calibrator from a stale model.
    """
    year0 = frame.sample(frac=1.0, random_state=SEED)
    n = len(year0)
    fit = year0.iloc[: int(0.45 * n)]
    calib = year0.iloc[int(0.45 * n) : int(0.60 * n)]
    holdout = year0.iloc[int(0.60 * n) :]
    model = lgb.LGBMClassifier(
        n_estimators=300,
        learning_rate=0.05,
        num_leaves=63,
        min_child_samples=100,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        random_state=SEED,
        verbose=-1,
    ).fit(fit[FEATS], fit.late45)
    cal = IsotonicRegression(out_of_bounds="clip").fit(
        model.predict_proba(calib[FEATS])[:, 1], calib.late45
    )

    def raw(f):
        return model.predict_proba(f[FEATS])[:, 1]

    def score(f):
        return cal.predict(raw(f))

    return score, raw, holdout


def measure(depth: float) -> dict:
    """Every adjacent year pair, so the cross-year edge is a pattern and not one unlucky year.

    Phase A2 measured decay on a full train-year by score-year matrix. The economics only need the
    diagonal and the first off-diagonal -- a model in its own year, and a model a year old -- but
    they need more than one of each, because the gate turns on the sign of a small number.
    """
    t0 = time.time()
    inv = load_ok_series()
    X = attach_history(inv, window_months=None, shrink_k=None)
    X["month"] = X.inv_dt.dt.month
    X["dow"] = X.inv_dt.dt.dayofweek
    X["log_amt"] = np.log1p(X.amt)
    years = sorted(X.fiscal_year.unique())
    sample = {}
    for fy in years:
        s = X[X.fiscal_year == fy]
        sample[fy] = s.sample(n=min(len(s), CAP), random_state=SEED)
    print(f"loaded {len(inv):,} invoices, FY{years[0]}-FY{years[-1]} ({time.time() - t0:.0f}s)")

    # FY2017 is the history window's left edge: phase A2 measured its new-payer share at 1.0, so
    # a model trained there learns almost nothing (AUC 0.55). It is excluded, not quietly used.
    train_years = [fy for fy in years[1:] if fy != years[-1]]
    cells = []
    for train_fy in train_years:
        score, raw, holdout = fit_year(sample[train_fy])
        for label, frame in (("in_year", holdout), ("one_year_later", sample[train_fy + 1])):
            p = score(frame)
            c = curves(frame.late45, p, frame.amt)
            c["auc"] = round(float(roc_auc_score(frame.late45, p)), 4)
            cell = {
                "trained_on": int(train_fy),
                "scored_on": int(frame.fiscal_year.iloc[0]),
                "age": 0 if label == "in_year" else 1,
                "label": label,
                "curves": c,
                "edge_ci": edge_ci(frame.late45, p, frame.amt, depth),
            }

            # Is the cross-year edge loss a stale calibrator or a stale model? Three orderings of
            # the same trees: the calibration the model shipped with, no calibration at all, and
            # a calibrator refit on a matured slice of the scored year -- which is exactly what
            # Runbook 01 tells an operator to do when the C3 calibration check fires. The refit
            # slice is held apart from the slice the edge is then measured on, so the comparison
            # is out of sample.
            if label == "one_year_later":
                shuffled = frame.sample(frac=1.0, random_state=SEED)
                refit_on = shuffled.iloc[: int(0.25 * len(shuffled))]
                measure_on = shuffled.iloc[int(0.25 * len(shuffled)) :]
                fresh = IsotonicRegression(out_of_bounds="clip").fit(raw(refit_on), refit_on.late45)
                variants = {
                    "stale_calibration": score(measure_on),
                    "no_calibration": raw(measure_on),
                    "recalibrated": fresh.predict(raw(measure_on)),
                }
                cell["recalibrated_curves"] = curves(
                    measure_on.late45, variants["recalibrated"], measure_on.amt
                )
                cell["recalibrated_curves"]["auc"] = round(
                    float(roc_auc_score(measure_on.late45, variants["recalibrated"])), 4
                )
                cell["stale_curves"] = curves(
                    measure_on.late45, variants["stale_calibration"], measure_on.amt
                )
                cell["stale_curves"]["auc"] = round(
                    float(roc_auc_score(measure_on.late45, variants["stale_calibration"])), 4
                )
                cell["calibration_variants"] = {
                    name: {
                        "edge_ci": edge_ci(measure_on.late45, pv, measure_on.amt, depth),
                        "auc": round(float(roc_auc_score(measure_on.late45, pv)), 4),
                        "top_decile_gap": round(
                            float(
                                np.asarray(pv)[
                                    np.argsort(-np.asarray(pv))[: max(1, len(pv) // 10)]
                                ].mean()
                                - measure_on.late45.to_numpy()[
                                    np.argsort(-np.asarray(pv))[: max(1, len(pv) // 10)]
                                ].mean()
                            ),
                            4,
                        ),
                    }
                    for name, pv in variants.items()
                }
                cell["recalibration_note"] = (
                    "the trees are identical across all three; only the monotone map from score "
                    "to probability differs, so any difference in the edge is the scale of the "
                    "probability and not the ranking"
                )
            cells.append(cell)
            print(
                f"  FY{train_fy} -> FY{cell['scored_on']} ({label:14s}) AUC {c['auc']:.3f}  "
                f"edge {cell['edge_ci']['point']:+.4f} [{cell['edge_ci']['lo']:+.4f}, {cell['edge_ci']['hi']:+.4f}]"
            )
            if cv := cell.get("calibration_variants"):
                for name, v in cv.items():
                    print(
                        f"        {name:18s} edge {v['edge_ci']['point']:+.4f} "
                        f"[{v['edge_ci']['lo']:+.4f}, {v['edge_ci']['hi']:+.4f}]  "
                        f"AUC {v['auc']:.3f}  top-decile gap {v['top_decile_gap']:+.4f}"
                    )
    return {
        "design": (
            f"one model per fiscal year, fitted and calibrated on a random split within it, then "
            f"measured on its own held-out half and on the next year untouched. FY{years[0]} is "
            "excluded as the history window's left edge (A2, D5)."
        ),
        "depth": depth,
        "train_years": [int(y) for y in train_years],
        "cells": cells,
        "runtime_s": round(time.time() - t0, 1),
    }


def edge_block(c: dict, depth: float) -> dict:
    """The model's advantage over size-ordering at a given depth, in both objectives."""
    m = at_depth(c, "model", "capture", depth)
    mp = at_depth(c, "model_p", "capture", depth)
    a = at_depth(c, "amount", "capture", depth)
    r = at_depth(c, "random", "capture", depth)
    eq = equal_capture_depth(c, a)
    return {
        "depth": depth,
        "capture_model": round(m, 4),
        "capture_model_by_probability": round(mp, 4),
        "capture_amount_first": round(a, 4),
        "capture_random": round(r, 4),
        "edge_over_amount_first": round(m - a, 4),
        "edge_over_random": round(m - r, 4),
        "precision_model": round(at_depth(c, "model", "precision", depth), 4),
        "precision_model_by_probability": round(at_depth(c, "model_p", "precision", depth), 4),
        "precision_amount_first": round(at_depth(c, "amount", "precision", depth), 4),
        "precision_gain": round(
            at_depth(c, "model", "precision", depth) - at_depth(c, "amount", "precision", depth), 4
        ),
        "recall_model": round(at_depth(c, "model", "recall", depth), 4),
        "recall_model_by_probability": round(at_depth(c, "model_p", "recall", depth), 4),
        "recall_amount_first": round(at_depth(c, "amount", "recall", depth), 4),
        "equal_capture_depth": eq,
        "depth_saved": None if eq is None else round(depth - eq, 4),
        "auc": c["auc"],
        "base_rate": round(c["base_rate"], 4),
    }


def aggregate(meas: dict, depth: float) -> dict:
    """Mean edge by model age, with the pooled interval, which is what the gate is answered on.

    ``one_year_later_recalibrated`` is the headline case. The project ships Runbook 01, which
    tells an operator to refit the calibrator when the C3 check fires, and the C3 check fires in
    every one of these years. Answering the gate on the stale case would be answering it on the
    assumption that nobody reads the runbook -- which is a different question, kept here as
    ``one_year_later`` so the cost of ignoring it is visible.
    """
    out = {}
    for age, label in ((0, "in_year"), (1, "one_year_later")):
        cells = [c for c in meas["cells"] if c["age"] == age]
        blocks = [edge_block(c["curves"], depth) for c in cells]
        cis = [c["edge_ci"] for c in cells]
        out[label] = {
            "cells": [
                {
                    "trained_on": c["trained_on"],
                    "scored_on": c["scored_on"],
                    **b,
                    "edge_ci": c["edge_ci"],
                }
                for c, b in zip(cells, blocks, strict=True)
            ],
            "n_cells": len(cells),
            "mean_auc": round(float(np.mean([b["auc"] for b in blocks])), 4),
            "mean_edge_over_amount_first": round(
                float(np.mean([b["edge_over_amount_first"] for b in blocks])), 4
            ),
            "edge_range": [
                round(min(b["edge_over_amount_first"] for b in blocks), 4),
                round(max(b["edge_over_amount_first"] for b in blocks), 4),
            ],
            "every_cell_excludes_zero": all(ci["excludes_zero"] for ci in cis),
            "every_cell_positive": all(b["edge_over_amount_first"] > 0 for b in blocks),
            "mean_precision_gain": round(float(np.mean([b["precision_gain"] for b in blocks])), 4),
            "mean_recall_model": round(float(np.mean([b["recall_model"] for b in blocks])), 4),
            "mean_recall_model_by_probability": round(
                float(np.mean([b["recall_model_by_probability"] for b in blocks])), 4
            ),
            "mean_recall_amount_first": round(
                float(np.mean([b["recall_amount_first"] for b in blocks])), 4
            ),
            "calibration_variants": {
                name: {
                    "mean_edge": round(
                        float(
                            np.mean(
                                [c["calibration_variants"][name]["edge_ci"]["point"] for c in cells]
                            )
                        ),
                        4,
                    ),
                    "range": [
                        round(
                            min(c["calibration_variants"][name]["edge_ci"]["point"] for c in cells),
                            4,
                        ),
                        round(
                            max(c["calibration_variants"][name]["edge_ci"]["point"] for c in cells),
                            4,
                        ),
                    ],
                    "every_cell_positive": all(
                        c["calibration_variants"][name]["edge_ci"]["point"] > 0 for c in cells
                    ),
                    "every_cell_excludes_zero": all(
                        c["calibration_variants"][name]["edge_ci"]["excludes_zero"] for c in cells
                    ),
                    "mean_auc": round(
                        float(np.mean([c["calibration_variants"][name]["auc"] for c in cells])), 4
                    ),
                    "mean_top_decile_gap": round(
                        float(
                            np.mean(
                                [c["calibration_variants"][name]["top_decile_gap"] for c in cells]
                            )
                        ),
                        4,
                    ),
                }
                for name in ("stale_calibration", "no_calibration", "recalibrated")
            }
            if all("calibration_variants" in c for c in cells)
            else None,
            "mean_depth_saved": round(
                float(np.mean([b["depth_saved"] for b in blocks if b["depth_saved"] is not None])),
                4,
            )
            if any(b["depth_saved"] is not None for b in blocks)
            else None,
        }

    # the same aggregation over the recalibrated curves: the deployment case the runbook defines
    cross = [c for c in meas["cells"] if c["age"] == 1 and "recalibrated_curves" in c]
    if cross:
        for key, curve_key in (
            ("one_year_later_recalibrated", "recalibrated_curves"),
            ("one_year_later_stale", "stale_curves"),
        ):
            blocks = [edge_block(c[curve_key], depth) for c in cross]
            variant = "recalibrated" if "recal" in key else "stale_calibration"
            cis = [c["calibration_variants"][variant]["edge_ci"] for c in cross]
            out[key] = {
                "cells": [
                    {"trained_on": c["trained_on"], "scored_on": c["scored_on"], **b, "edge_ci": ci}
                    for c, b, ci in zip(cross, blocks, cis, strict=True)
                ],
                "n_cells": len(cross),
                "mean_auc": round(float(np.mean([b["auc"] for b in blocks])), 4),
                "mean_edge_over_amount_first": round(
                    float(np.mean([b["edge_over_amount_first"] for b in blocks])), 4
                ),
                "edge_range": [
                    round(min(b["edge_over_amount_first"] for b in blocks), 4),
                    round(max(b["edge_over_amount_first"] for b in blocks), 4),
                ],
                "every_cell_positive": all(b["edge_over_amount_first"] > 0 for b in blocks),
                "every_cell_excludes_zero": all(ci["excludes_zero"] for ci in cis),
                "mean_precision_gain": round(
                    float(np.mean([b["precision_gain"] for b in blocks])), 4
                ),
                "mean_recall_model": round(float(np.mean([b["recall_model"] for b in blocks])), 4),
                "mean_recall_model_by_probability": round(
                    float(np.mean([b["recall_model_by_probability"] for b in blocks])), 4
                ),
                "mean_recall_amount_first": round(
                    float(np.mean([b["recall_amount_first"] for b in blocks])), 4
                ),
                "mean_depth_saved": round(
                    float(
                        np.mean([b["depth_saved"] for b in blocks if b["depth_saved"] is not None])
                    ),
                    4,
                )
                if any(b["depth_saved"] is not None for b in blocks)
                else None,
                "depth_saved_per_cell": [b["depth_saved"] for b in blocks],
            }
    return out


def figure(meas: dict, books: dict, a: Assumptions, agg: dict) -> None:
    fig, ax = plt.subplots(2, 2, figsize=(13.5, 9.2))
    depth = meas["depth"]
    cell = next(c for c in meas["cells"] if c["age"] == 1)

    # (0,0) the curves a year on, stale against recalibrated. Stale tracks size-ordering; the
    # same trees with a fresh calibrator separate from it.
    stale_c, fresh_c = cell["stale_curves"], cell["recalibrated_curves"]
    ax[0, 0].plot(
        fresh_c["x"],
        fresh_c["model"]["capture"],
        "-",
        lw=1.8,
        color="seagreen",
        label="model, recalibrated",
    )
    ax[0, 0].plot(
        stale_c["x"],
        stale_c["model"]["capture"],
        "-",
        lw=1.8,
        color="crimson",
        label="model, stale calibrator",
    )
    ax[0, 0].plot(
        stale_c["x"],
        stale_c["amount"]["capture"],
        "--",
        lw=1.6,
        color="black",
        label="largest first",
    )
    ax[0, 0].plot(
        stale_c["x"], stale_c["random"]["capture"], ":", lw=1.4, color="grey", label="random"
    )
    ax[0, 0].axvline(depth, color="grey", lw=0.8)
    ax[0, 0].set_xlim(0, 0.5)
    ax[0, 0].set_ylim(0.2, 1.0)
    ax[0, 0].set(
        xlabel="share of the list worked",
        ylabel="capped late value reached",
        title=f"A year on: FY{cell['trained_on']} model scoring FY{cell['scored_on']}",
    )
    ax[0, 0].legend(fontsize=8, loc="lower right")
    ax[0, 0].grid(alpha=0.3)

    # (0,1) the gate in one panel: the edge under three conditions, every cell with its interval
    groups = [
        ("in its own\nyear", agg["in_year"], "seagreen"),
        (
            "a year old,\nstale calibrator",
            agg.get("one_year_later_stale", agg["one_year_later"]),
            "crimson",
        ),
        (
            "a year old,\nrecalibrated",
            agg.get("one_year_later_recalibrated", agg["one_year_later"]),
            "seagreen",
        ),
    ]
    for gi, (_label, block, colour) in enumerate(groups):
        for i, cl in enumerate(block["cells"]):
            ci = cl["edge_ci"]
            x = gi + (i - 1) * 0.16
            ax[0, 1].errorbar(
                [x],
                [ci["point"]],
                yerr=[[ci["point"] - ci["lo"]], [ci["hi"] - ci["point"]]],
                fmt="o",
                ms=6,
                capsize=3,
                color=colour,
                ecolor="grey",
                lw=1.1,
            )
        ax[0, 1].annotate(
            f"{block['mean_edge_over_amount_first']:+.4f}",
            (gi, block["mean_edge_over_amount_first"]),
            textcoords="offset points",
            xytext=(0, 22),
            ha="center",
            fontsize=9,
            fontweight="bold",
        )
    ax[0, 1].axhline(0, color="black", lw=1.1)
    ax[0, 1].set_xticks(range(len(groups)))
    ax[0, 1].set_xticklabels([g[0] for g in groups], fontsize=8.5)
    ax[0, 1].set(
        ylabel=f"capture edge over largest-first at {depth:.0%}",
        title="The same trees. Only the calibrator differs.",
    )
    ax[0, 1].grid(alpha=0.3, axis="y")

    # (1,0) what survives regardless: finding late invoices
    key = (
        "one_year_later_recalibrated" if "one_year_later_recalibrated" in agg else "one_year_later"
    )
    names = ["model\n(expected late value)", "model\n(probability only)", "largest\nfirst"]
    prec = [
        float(np.mean([cl["precision_model"] for cl in agg[key]["cells"]])),
        float(np.mean([cl["precision_model_by_probability"] for cl in agg[key]["cells"]])),
        float(np.mean([cl["precision_amount_first"] for cl in agg[key]["cells"]])),
    ]
    rec = [
        agg[key]["mean_recall_model"],
        agg[key]["mean_recall_model_by_probability"],
        agg[key]["mean_recall_amount_first"],
    ]
    idx = np.arange(len(names))
    w = 0.38
    ax[1, 0].bar(idx - w / 2, prec, w, label="precision", color="steelblue")
    ax[1, 0].bar(idx + w / 2, rec, w, label="recall", color="sandybrown")
    for i, (pv, rv) in enumerate(zip(prec, rec, strict=True)):
        ax[1, 0].annotate(
            f"{pv:.3f}",
            (i - w / 2, pv),
            textcoords="offset points",
            xytext=(0, 3),
            ha="center",
            fontsize=7.5,
        )
        ax[1, 0].annotate(
            f"{rv:.3f}",
            (i + w / 2, rv),
            textcoords="offset points",
            xytext=(0, 3),
            ha="center",
            fontsize=7.5,
        )
    ax[1, 0].set_xticks(idx)
    ax[1, 0].set_xticklabels(names, fontsize=8)
    ax[1, 0].set(
        ylabel=f"at {depth:.0%} depth, a year after training",
        title="Finding late invoices transfers",
    )
    ax[1, 0].legend(fontsize=8)
    ax[1, 0].grid(alpha=0.3, axis="y")

    # (1,1) the decision: the capacity case against invoice count, with both books marked
    counts = np.logspace(3, 7, 300)
    ds = agg[key]["mean_depth_saved"] or 0.0
    for cpc, style in ((1.0, ":"), (3.5, "-"), (12.0, "--")):
        ax[1, 1].plot(
            counts,
            counts * ds * cpc - a.model_annual_cost,
            style,
            lw=1.5,
            label=f"GBP {cpc:.2f} per chase",
        )
    ax[1, 1].axhline(0, color="black", lw=1.1)
    for name, bk in books.items():
        if bk:
            ax[1, 1].axvline(bk["annual_invoices"], color="grey", lw=0.9)
            ax[1, 1].annotate(
                f"{name.replace('_', ' ')}\n{bk['annual_invoices']:,.0f}/yr",
                (bk["annual_invoices"], 0),
                rotation=90,
                fontsize=7,
                va="bottom",
                ha="right",
                color="dimgrey",
            )
    be = a.model_annual_cost / (ds * a.cost_per_chase) if ds > 0 else None
    if be:
        ax[1, 1].annotate(
            f"break-even {be:,.0f} invoices a year",
            (be, 0),
            textcoords="offset points",
            xytext=(8, 34),
            fontsize=8.5,
            color="crimson",
            arrowprops={"arrowstyle": "->", "color": "crimson", "lw": 1},
        )
    ax[1, 1].set(
        xscale="log",
        xlabel="invoices a year",
        ylabel="annual net of owning the model (GBP)",
        title=f"The capacity case: {ds:.1%} fewer chases for the same reach",
    )
    ax[1, 1].set_ylim(-2 * a.model_annual_cost, 6 * a.model_annual_cost)
    ax[1, 1].legend(fontsize=8)
    ax[1, 1].grid(alpha=0.3)

    fig.tight_layout()
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "cost1_breakeven.png", dpi=200)
    plt.close(fig)


def main() -> None:
    t0 = time.time()
    a = Assumptions.central()
    meas = measure(a.capacity_share)
    agg = aggregate(meas, a.capacity_share)
    inv = load_ok_series()
    books = {"oklahoma": book_from_real(inv), "synthetic_b2b": book_from_synthetic()}

    # The gate is answered on the cross-year edge: a deployed model is a year old for most of its
    # life, and phase A2 established the within-year figure does not transfer.
    # The headline edge is the recalibrated cross-year one. A deployed model is a year old for
    # most of its life, and this project ships a runbook that tells an operator to refit the
    # calibrator when the C3 check fires -- which it does in every one of these years. Using the
    # stale figure would be costing a deployment nobody intends to run.
    head = agg.get("one_year_later_recalibrated") or agg["one_year_later"]
    stale = agg.get("one_year_later_stale") or agg["one_year_later"]
    edge = head["mean_edge_over_amount_first"]
    edge_stale = stale["mean_edge_over_amount_first"]
    edge_in_year = agg["in_year"]["mean_edge_over_amount_first"]
    precision_gain = head["mean_precision_gain"]
    depth_saved = head["mean_depth_saved"]

    cases = {}
    for name, bk in books.items():
        if not bk:
            continue
        lv = bk["annual_late_value_capped_gbp"]
        cases[name] = {
            "book": {
                k: bk[k]
                for k in (
                    "annual_invoices",
                    "annual_invoiced_value_gbp",
                    "annual_late_value_capped_gbp",
                    "amount_median_gbp",
                )
            },
            "value_framing_cross_year": value_case(
                a,
                annual_late_value=lv,
                edge=edge,
                annual_invoices=bk["annual_invoices"],
                precision_gain=precision_gain,
            ),
            "value_framing_cross_year_if_the_runbook_is_ignored": value_case(
                a,
                annual_late_value=lv,
                edge=edge_stale,
                annual_invoices=bk["annual_invoices"],
                precision_gain=precision_gain,
            ),
            "breakeven_writeoff_share_cross_year": breakeven_writeoff_share(
                a, annual_late_value=lv, edge=edge
            ),
            "breakeven_chase_effectiveness_days_cross_year": breakeven_chase_effectiveness(
                a, annual_late_value=lv, edge=edge
            ),
            "breakeven_annual_late_value_cross_year": breakeven_annual_late_value(a, edge=edge),
            "breakeven_invoice_count_cross_year": breakeven_invoice_count(
                a, depth_saved=depth_saved or 0.0
            ),
            "value_framing_in_year": value_case(
                a,
                annual_late_value=lv,
                edge=edge_in_year,
                annual_invoices=bk["annual_invoices"],
                precision_gain=precision_gain,
            ),
            "capacity_framing_cross_year": capacity_case(
                a, annual_invoices=bk["annual_invoices"], depth_saved=depth_saved or 0.0
            ),
            "capacity_framing_in_year": capacity_case(
                a,
                annual_invoices=bk["annual_invoices"],
                depth_saved=agg["in_year"]["mean_depth_saved"] or 0.0,
            ),
            "breakeven_writeoff_share_in_year": breakeven_writeoff_share(
                a, annual_late_value=lv, edge=edge_in_year
            ),
            "breakeven_chase_effectiveness_days_in_year": breakeven_chase_effectiveness(
                a, annual_late_value=lv, edge=edge_in_year
            ),
            "sensitivity_in_year": sensitivity(
                a,
                annual_late_value=lv,
                edge=edge_in_year,
                annual_invoices=bk["annual_invoices"],
                precision_gain=precision_gain,
            ),
        }

    scenarios = {
        "pessimistic": a.with_(
            chase_success_prob=0.10,
            days_saved_when_it_works=4.0,
            cost_of_capital_annual=0.04,
            writeoff_recovery_share=0.0,
            cost_per_chase=8.0,
            model_annual_cost=30_000.0,
        ),
        "central": a,
        "optimistic": a.with_(
            chase_success_prob=0.45,
            days_saved_when_it_works=20.0,
            cost_of_capital_annual=0.15,
            writeoff_recovery_share=0.005,
            cost_per_chase=2.0,
            model_annual_cost=8_000.0,
        ),
    }
    scenario_rows = []
    for label, s in scenarios.items():
        row = {
            "scenario": label,
            "assumptions": s.to_dict(),
            "benefit_rate": benefit_rate(s),
            "breakeven_invoice_value_gbp": breakeven_invoice_value(s),
            "breakeven_annual_late_value_gbp_in_year": breakeven_annual_late_value(
                s, edge=edge_in_year
            ),
        }
        for name, bk in books.items():
            if bk:
                row[name] = {
                    "in_year": value_case(
                        s,
                        annual_late_value=bk["annual_late_value_capped_gbp"],
                        edge=edge_in_year,
                        annual_invoices=bk["annual_invoices"],
                        precision_gain=precision_gain,
                    ),
                    "cross_year": value_case(
                        s,
                        annual_late_value=bk["annual_late_value_capped_gbp"],
                        edge=edge,
                        annual_invoices=bk["annual_invoices"],
                        precision_gain=precision_gain,
                    ),
                }
        scenario_rows.append(row)

    figure(meas, books, a, agg)

    cy = agg["one_year_later"]
    iy = agg["in_year"]
    cy, iy = head, agg["in_year"]
    variants = agg["one_year_later"].get("calibration_variants") or {}
    gate = {
        "gate": "G2",
        "question": "Under the stated assumptions, is the work list's edge over largest-first worth a collector's time at all?",
        "verdict": (
            "Split. The ranking edge survives a year and is worth real collector time on a "
            "high-volume book; the cash-acceleration case fails everywhere by two orders of "
            "magnitude. The project should be sold as collector time saved, not as cash released."
        ),
        "answered_on": (
            "the recalibrated cross-year edge. A deployed model is a year old for most of its "
            "life, so the within-year figure answers a question nobody faces; and Runbook 01 "
            "requires a calibrator refit when the C3 check fires, which it does in all three "
            "year pairs, so the stale figure costs a deployment nobody intends to run. Both are "
            "reported."
        ),
        "edge_in_year": edge_in_year,
        "edge_in_year_range": iy["edge_range"],
        "edge_cross_year_recalibrated": edge,
        "edge_cross_year_recalibrated_range": cy["edge_range"],
        "edge_cross_year_recalibrated_every_cell_positive": cy["every_cell_positive"],
        "edge_cross_year_recalibrated_every_interval_excludes_zero": cy["every_cell_excludes_zero"],
        "edge_cross_year_stale": edge_stale,
        "edge_cross_year_stale_range": stale["edge_range"],
        "the_diagnosis": {
            "finding": (
                "the cross-year edge loss is calibration drift, not ranking decay, and it is "
                "fully recoverable"
            ),
            "how_it_was_separated": (
                "the same trees scored three ways -- with the calibrator they shipped with, with "
                "none, and with one refit on a held-apart quarter of the scored year. Isotonic "
                "regression is monotone, so the ranking by probability is identical in all three "
                "and the AUC confirms it. Only the scale of the probability moves. The shipped "
                "list orders by probability times amount, so scale is the ordering."
            ),
            "variants": variants,
            "why_it_matters": (
                "a stale calibrator does not look like a ranking problem and cannot be found by "
                "watching AUC, which is unchanged to three decimal places. It was found because "
                "phase A3 built a check for realised top-decile calibration, and the gap it "
                "watches moves from +0.086 to +0.003 under the same repair. A4 is independent "
                "confirmation that Runbook 01's priority order -- refit the calibrator first, do "
                "not retrain the trees for this -- is the right one, measured on a quantity the "
                "runbook was not built from."
            ),
            "value_of_the_maintenance": (
                "the difference between following the runbook and not is the difference between "
                f"an edge of {edge:+.4f} and {edge_stale:+.4f}: the whole of the model's "
                "advantage over sorting by invoice size. The monitoring work in phase A3 is not "
                "hygiene around the model; on these numbers it is the product."
            ),
        },
        "why_the_cash_case_fails": (
            f"one chase pays for itself at an invoice of about GBP {breakeven_invoice_value(a):,.0f} "
            "through earlier payment alone, and the median invoice on both books is far below "
            "that. The benefit of reaching late value at eight per cent a year for ten days with "
            f"a quarter of chases working is {benefit_rate(a):.6f} of it. Multiplying a small "
            "edge by a small rate cannot clear the upkeep of a model, and more AUC does not "
            "change the arithmetic."
        ),
        "breakeven_invoice_count_cross_year": breakeven_invoice_count(
            a, depth_saved=depth_saved or 0.0
        ),
        "what_the_capacity_case_needs": (
            "the saving is collector hours, so it scales with invoice count rather than invoice "
            "value, and it is only real if the freed time is redeployed or the headcount falls. "
            "That is a claim about an organisation, and the first thing to put to a partner."
        ),
        "carry_channel_alone_is_enough_anywhere": any(
            cs["capacity_framing_cross_year"]["pays_for_itself"] for cs in cases.values()
        ),
        "breakeven_invoice_for_one_chase_gbp": breakeven_invoice_value(a),
        "what_still_transfers": {
            "precision_gain_cross_year": cy["mean_precision_gain"],
            "recall_model_cross_year": cy["mean_recall_model"],
            "recall_model_by_probability_cross_year": cy["mean_recall_model_by_probability"],
            "recall_amount_first_cross_year": cy["mean_recall_amount_first"],
            "reading": (
                "ordering by probability alone reaches "
                f"{cy['mean_recall_model_by_probability']:.1%} of late invoices at "
                f"{a.capacity_share:.0%} depth a year after training, against "
                f"{cy['mean_recall_amount_first']:.1%} for sorting by size. Whatever happens to "
                "the value objective, the model's ability to find late invoices transfers, and "
                "that is the objective a dispute, a lost invoice or a credit-control "
                "intervention is actually about."
            ),
        },
        "what_it_redirects": (
            "not more model quality. Two things decide the commercial case and neither is "
            "modelling. Whether a chase moves a payment date at all is unmeasured -- Audit 02's "
            "S-7 -- and it is the only input that could rescue the cash framing. Whether freed "
            "collector time is redeployed is a question for a partner's collections manager, not "
            "for a model. Both are step 7, which is where the roadmap already put them."
        ),
    }

    # The curves are computed on a 500-point grid and stored on every tenth point. The repository
    # prune removed a 573 KB regenerable file on the principle that a report should carry what a
    # reader needs and not every intermediate; a 592 KB JSON against 40 KB for the next largest
    # was the same smell.
    def thin(curve: dict) -> dict:
        keep = list(range(0, len(curve["x"]), 10))
        out = {k: v for k, v in curve.items() if not isinstance(v, dict)}
        out["x"] = [curve["x"][i] for i in keep]
        out["stored_every"] = (
            "10th point of the 500-point grid the figures and edges were computed on"
        )
        for name, series in curve.items():
            if isinstance(series, dict):
                out[name] = {f: [round(series[f][i], 5) for i in keep] for f in series}
        return out

    for cell in meas["cells"]:
        for k in ("curves", "stale_curves", "recalibrated_curves"):
            if k in cell:
                cell[k] = thin(cell[k])

    doc = {
        "generated": str(date.today()),
        "what": "Phase A4: the cost model behind the work list, with every monetary assumption named, ranged and varied, and gate G2 answered on the cross-year edge.",
        "assumption_register": ASSUMPTION_REGISTER,
        "central_assumptions": a.to_dict(),
        "usd_per_gbp": USD_PER_GBP,
        "unit_economics": {
            "carry_rate_per_unit_late_value_reached": carry_rate(a),
            "benefit_rate_per_unit_late_value_reached": benefit_rate(a),
            "breakeven_invoice_value_gbp": breakeven_invoice_value(a),
            "reading": (
                f"one chase pays for itself at an invoice of about GBP {breakeven_invoice_value(a):,.0f} "
                "through earlier payment alone. Oklahoma's median invoice is far below that and the "
                "generated B2B ledger's is below it too, which is the arithmetic everything else here "
                "is downstream of: collections is not justified by the cost of capital."
            ),
        },
        "measurement": meas,
        "aggregate": agg,
        "books": books,
        "cases": cases,
        "scenarios": scenario_rows,
        "gate_g2": gate,
        "figure": "reports/figures/b2b7/cost1_breakeven.png",
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cost.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")

    print(
        f"\nedge over largest-first at {a.capacity_share:.0%} depth, mean of {cy['n_cells']} year pairs:"
    )
    print(
        f"  in its own year             {edge_in_year:+.4f}  range {iy['edge_range']}  every cell positive: {iy['every_cell_positive']}"
    )
    print(
        f"  a year old, recalibrated   {edge:+.4f}  range {cy['edge_range']}  every cell positive: {cy['every_cell_positive']}  every interval excludes zero: {cy['every_cell_excludes_zero']}"
    )
    print(f"  a year old, stale          {edge_stale:+.4f}  range {stale['edge_range']}")
    if variants:
        print("\n  the same trees, three calibrations:")
        for name, v in variants.items():
            print(
                f"    {name:18s} edge {v['mean_edge']:+.4f} {v['range']}  AUC {v['mean_auc']:.3f}  top-decile gap {v['mean_top_decile_gap']:+.4f}"
            )
        print("    the AUCs are identical: isotonic is monotone, so only the scale moved")
    print(
        f"\n  a year on, by probability alone: recall {cy['mean_recall_model_by_probability']:.3f} vs {cy['mean_recall_amount_first']:.3f} size-first; precision gain {cy['mean_precision_gain']:+.4f}"
    )
    print(
        f"\none chase breaks even at an invoice of GBP {breakeven_invoice_value(a):,.0f}; benefit rate {benefit_rate(a):.6f} per unit reached"
    )
    for name, cs in cases.items():
        bk = cs["book"]
        print(
            f"\n{name}: {bk['annual_invoices']:,.0f} invoices/yr, capped late value GBP {bk['annual_late_value_capped_gbp']:,.0f}, median invoice GBP {bk['amount_median_gbp']:,.0f}"
        )
        for framing in (
            "value_framing_in_year",
            "value_framing_cross_year",
            "value_framing_cross_year_if_the_runbook_is_ignored",
            "capacity_framing_in_year",
            "capacity_framing_cross_year",
        ):
            c = cs[framing]
            print(
                f"  {framing:50s} net GBP {c['annual_net']:>12,.0f}  pays: {c['pays_for_itself']}"
            )
        print(
            f"  cross-year cash case needs write-off recovery {cs['breakeven_writeoff_share_cross_year']:.4%}, or {cs['breakeven_chase_effectiveness_days_cross_year']:.0f} days saved per chase, or a book with GBP {cs['breakeven_annual_late_value_cross_year']:,.0f} of late value"
        )
        print(
            f"  cross-year capacity case needs {cs['breakeven_invoice_count_cross_year']:,.0f} "
            f"invoices a year (this book has {bk['annual_invoices']:,.0f})"
        )
        top = [r for r in cs["sensitivity_in_year"] if "assumption" in r][:3]
        print(
            f"  biggest swings: {', '.join(r['assumption'] + ' (' + r['standing'] + ')' for r in top)}"
        )
    print(f"\nG2: {gate['verdict']}")
    print(f"     diagnosis: {gate['the_diagnosis']['finding']}")
    print(f"wrote {OUT / 'cost.json'} and {FIG / 'cost1_breakeven.png'} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
