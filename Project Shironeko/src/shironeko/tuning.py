# ruff: noqa: E501
"""One definition of the model, and the objective any search for a better one has to beat.

Roadmap 02 phase A5, step 10. The step's done_when asks for a hyperparameter search that uses
the rolling-origin objective. Building one turned up something that had to be fixed first: there
was no single definition of the model to search over. The Oklahoma configuration -- 300 trees,
learning rate 0.05, 63 leaves, 100 minimum child samples -- was copy-pasted into five scripts
(b2b7_audit2, b2b7_cost, b2b7_drift, b2b7_monitor, b2b7_hardening), and nothing checked they
agreed. A winning configuration would have had five places to land and no way to tell whether it
had landed in all of them. That is the same shape as the stale status field Audit 03 found: a
fact held in several places, maintained by memory.

So ``OK_PARAMS`` is the definition, the scripts import it, and a test asserts none of them
declares its own.

The objective is rolling-origin because a single cutoff is one draw from a noisy process:
Audit 01 (H2) found AUC moving between 0.807 and 0.816 across five cutoffs of the same year, a
range wider than most of what tuning is likely to buy. Scoring on one cutoff would let the search
chase that noise.

    from shironeko.tuning import OK_PARAMS, rolling_origin_score, SEARCH_SPACE
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

# The Oklahoma model. One definition, imported rather than repeated.
OK_PARAMS: dict[str, Any] = {
    "n_estimators": 300,
    "learning_rate": 0.05,
    "num_leaves": 63,
    "min_child_samples": 100,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
}

# The features the Oklahoma model reads, also duplicated across scripts before A5.
OK_FEATURES = [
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

# What a search is allowed to vary, and over what. Deliberately centred on the hand-set values
# rather than around them, so a search that finds nothing returns something close to the baseline
# and the comparison stays interpretable.
SEARCH_SPACE: dict[str, tuple] = {
    "n_estimators": ("int", 150, 600),
    "learning_rate": ("logfloat", 0.01, 0.20),
    "num_leaves": ("int", 15, 127),
    "min_child_samples": ("int", 20, 400),
    "subsample": ("float", 0.6, 1.0),
    "colsample_bytree": ("float", 0.5, 1.0),
    "reg_lambda": ("logfloat", 0.01, 20.0),
}


def sample_params(rng: np.random.Generator) -> dict[str, Any]:
    """One draw from the search space, for a random search."""
    out: dict[str, Any] = {}
    for name, spec in SEARCH_SPACE.items():
        kind, lo, hi = spec
        if kind == "int":
            out[name] = int(rng.integers(lo, hi + 1))
        elif kind == "logfloat":
            out[name] = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
        else:
            out[name] = float(rng.uniform(lo, hi))
    return out


def suggest_params(trial) -> dict[str, Any]:
    """One draw from the same space, for an Optuna trial. Same space, different sampler."""
    out: dict[str, Any] = {}
    for name, (kind, lo, hi) in SEARCH_SPACE.items():
        if kind == "int":
            out[name] = trial.suggest_int(name, lo, hi)
        elif kind == "logfloat":
            out[name] = trial.suggest_float(name, lo, hi, log=True)
        else:
            out[name] = trial.suggest_float(name, lo, hi)
    return out


def rolling_origin_cutoffs(
    dates: pd.Series, n: int = 4, first_q: float = 0.45, last_q: float = 0.75
) -> list[pd.Timestamp]:
    """Evenly spaced date cutoffs inside a year, each leaving enough on both sides to fit and score."""
    qs = np.linspace(first_q, last_q, n)
    return [pd.Timestamp(dates.quantile(q)).normalize() for q in qs]


def rolling_origin_score(
    frame: pd.DataFrame,
    params: dict[str, Any],
    *,
    cutoffs: list[pd.Timestamp],
    features: list[str] | None = None,
    label: str = "late45",
    date_col: str = "inv_dt",
    seed: int = 42,
    min_rows: int = 2_000,
) -> dict:
    """Mean AUC over rolling-origin cutoffs: train on everything before, score everything after.

    Returns the mean and the per-cutoff detail, because a mean that hides one collapsed fold is
    worse than no mean. A configuration that cannot be fitted at a cutoff scores nothing there
    rather than being silently dropped.
    """
    import lightgbm as lgb

    feats = features or OK_FEATURES
    per = []
    for c in cutoffs:
        tr = frame[frame[date_col] < c]
        te = frame[frame[date_col] >= c]
        if (
            len(tr) < min_rows
            or len(te) < min_rows
            or tr[label].nunique() < 2
            or te[label].nunique() < 2
        ):
            per.append(
                {
                    "cutoff": str(c.date()),
                    "auc": None,
                    "n_train": int(len(tr)),
                    "n_test": int(len(te)),
                }
            )
            continue
        model = lgb.LGBMClassifier(random_state=seed, verbose=-1, **params).fit(
            tr[feats], tr[label]
        )
        p = model.predict_proba(te[feats])[:, 1]
        per.append(
            {
                "cutoff": str(c.date()),
                "auc": float(roc_auc_score(te[label], p)),
                "n_train": int(len(tr)),
                "n_test": int(len(te)),
            }
        )
    got = [x["auc"] for x in per if x["auc"] is not None]
    return {
        "mean_auc": float(np.mean(got)) if got else float("nan"),
        "min_auc": float(np.min(got)) if got else float("nan"),
        "spread": float(np.max(got) - np.min(got)) if len(got) > 1 else float("nan"),
        "folds_scored": len(got),
        "folds": per,
    }


def random_search(
    frame: pd.DataFrame,
    *,
    cutoffs: list[pd.Timestamp],
    n_trials: int = 30,
    seed: int = 42,
    features: list[str] | None = None,
    on_trial=None,
) -> list[dict]:
    """A random search over the same space Optuna gets, so the comparison is of samplers."""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n_trials):
        params = sample_params(rng)
        score = rolling_origin_score(frame, params, cutoffs=cutoffs, features=features, seed=seed)
        out.append(
            {"trial": i, "params": params, **{k: v for k, v in score.items() if k != "folds"}}
        )
        if on_trial:
            on_trial(out[-1])
    return out


def best_of(trials: list[dict], key: str = "mean_auc") -> dict:
    scored = [t for t in trials if t.get(key) == t.get(key)]  # drop nan
    return max(scored, key=lambda t: t[key]) if scored else {}


__all__ = [
    "OK_FEATURES",
    "OK_PARAMS",
    "SEARCH_SPACE",
    "best_of",
    "random_search",
    "rolling_origin_cutoffs",
    "rolling_origin_score",
    "sample_params",
    "suggest_params",
]
