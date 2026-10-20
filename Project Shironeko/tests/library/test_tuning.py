"""Tests for the single model definition and the rolling-origin objective (phase A5, step 10).

The point of ``OK_PARAMS`` is that it is the only definition. Before A5 the same configuration
was copy-pasted into five scripts, so the test that matters most here is the one that fails when
somebody pastes it into a sixth.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import pytest
from shironeko.paths import PROJECT_ROOT
from shironeko.tuning import (
    OK_FEATURES,
    OK_PARAMS,
    SEARCH_SPACE,
    best_of,
    rolling_origin_cutoffs,
    rolling_origin_score,
    sample_params,
)

SCRIPTS = PROJECT_ROOT / "scripts"
SRC = PROJECT_ROOT / "src" / "shironeko"
# The production Oklahoma model's fingerprint. Deliberately the pair, not either alone: Audit 02
# fits 400 trees with two extra categorical features and is a different model, so a looser
# pattern would flag it and the only way to pass would be to loosen the test.
FINGERPRINT = re.compile(r"n_estimators\s*=\s*300(?s:.{0,200}?)num_leaves\s*=\s*63")
# scripts whose models are deliberately different: feasibility fits four datasets with their own
# shapes, and hardening fits a company-level panel model
ALLOWED_OWN_PARAMS = {"b2b7_feasibility.py", "b2b7_hardening.py"}


def frame(n=12000, seed=0):
    rng = np.random.default_rng(seed)
    days = rng.integers(0, 360, n)
    z = rng.normal(size=n)
    return pd.DataFrame(
        {
            "inv_dt": pd.Timestamp("2019-01-01") + pd.to_timedelta(days, unit="D"),
            "late45": rng.binomial(1, 1 / (1 + np.exp(-(1.2 * z - 1.8)))),
            **{f: rng.normal(size=n) for f in OK_FEATURES if f != "log_amt"},
            "log_amt": z,
        }
    )


def test_the_model_is_defined_once():
    """A configuration held in five places is maintained by memory, which is how Audit 03's
    stale status field happened. This fails when it is pasted into a sixth."""
    offenders = []
    for f in list(SCRIPTS.rglob("*.py")) + list(SRC.rglob("*.py")):
        if f.name in ALLOWED_OWN_PARAMS or f.name == "tuning.py" or "__pycache__" in str(f):
            continue
        text = f.read_text(encoding="utf-8")
        if FINGERPRINT.search(text) and "OK_PARAMS" not in text:
            offenders.append(f.name)
    assert not offenders, f"these declare the Oklahoma model instead of importing it: {offenders}"


def test_the_search_space_brackets_the_baseline():
    """A space that excludes the hand-set values cannot tell you whether they were any good."""
    for name, (kind, lo, hi) in SEARCH_SPACE.items():
        assert name in OK_PARAMS, f"{name} is searched but is not part of the model"
        v = OK_PARAMS[name]
        assert lo <= v <= hi, f"{name}={v} is outside its own search range {lo}-{hi}"
        assert kind in {"int", "float", "logfloat"}


def test_sampled_params_stay_inside_the_space_and_keep_their_types():
    rng = np.random.default_rng(0)
    for _ in range(50):
        p = sample_params(rng)
        assert set(p) == set(SEARCH_SPACE)
        for name, (kind, lo, hi) in SEARCH_SPACE.items():
            assert lo <= p[name] <= hi, name
            assert isinstance(p[name], int if kind == "int" else float), name


def test_cutoffs_are_ordered_and_leave_rows_on_both_sides():
    f = frame()
    cuts = rolling_origin_cutoffs(f.inv_dt, n=4)
    assert len(cuts) == 4
    assert cuts == sorted(cuts)
    for c in cuts:
        assert (f.inv_dt < c).sum() > 0 and (f.inv_dt >= c).sum() > 0


def test_the_objective_averages_several_cutoffs_and_shows_its_working():
    """A mean that hides a collapsed fold is worse than no mean, so the folds come back too."""
    f = frame()
    cuts = rolling_origin_cutoffs(f.inv_dt, n=3)
    s = rolling_origin_score(f, {**OK_PARAMS, "n_estimators": 40}, cutoffs=cuts, seed=0)
    assert s["folds_scored"] == 3
    assert len(s["folds"]) == 3
    assert 0.0 <= s["mean_auc"] <= 1.0
    assert s["min_auc"] <= s["mean_auc"]
    assert all({"cutoff", "auc", "n_train", "n_test"} <= set(x) for x in s["folds"])


def test_a_fold_that_cannot_be_scored_is_recorded_rather_than_dropped():
    f = frame()
    far = [pd.Timestamp("2030-01-01")]
    s = rolling_origin_score(f, {**OK_PARAMS, "n_estimators": 20}, cutoffs=far, seed=0)
    assert s["folds_scored"] == 0
    assert s["folds"][0]["auc"] is None
    assert np.isnan(s["mean_auc"])


def test_best_of_ignores_unscored_trials():
    trials = [
        {"trial": 0, "mean_auc": float("nan"), "params": {}},
        {"trial": 1, "mean_auc": 0.7, "params": {}},
        {"trial": 2, "mean_auc": 0.8, "params": {}},
    ]
    assert best_of(trials)["trial"] == 2
    assert best_of([]) == {}


def test_the_features_the_model_reads_are_defined_once_too():
    assert len(OK_FEATURES) == len(set(OK_FEATURES))
    assert "late45" not in OK_FEATURES, "the label must not be a feature"
    assert "days" not in OK_FEATURES and "pay_dt" not in OK_FEATURES, "no outcome-derived feature"


@pytest.mark.parametrize("name", ["n_estimators", "num_leaves", "min_child_samples"])
def test_integer_hyperparameters_stay_integers(name):
    rng = np.random.default_rng(3)
    assert all(isinstance(sample_params(rng)[name], int) for _ in range(20))
