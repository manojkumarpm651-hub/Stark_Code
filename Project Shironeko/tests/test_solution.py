"""Model and work-list invariants on a small synthetic ledger."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from shironeko.features.ledger import build_ledger_features
from shironeko.models.late_payment import LatePaymentModel
from shironeko.models.worklist import SEGMENT_ACTIONS, build_worklist
from shironeko.synth.ledger import LedgerParams, calibration_report, generate_ledger


@pytest.fixture(scope="module")
def fitted():
    inv, _, _ = generate_ledger(LedgerParams(n_customers=80, months=12, seed=7))
    X = build_ledger_features(inv)
    split = pd.Timestamp("2024-09-01")
    tr, te = X[X.inv_dt < split], X[X.inv_dt >= split]
    model = LatePaymentModel(seed=7).fit(tr, tr.late, tr.days_late, tr.inv_dt)
    return inv, X, tr, te, model


def test_ledger_is_deterministic_and_calibrated():
    a, _, _ = generate_ledger(LedgerParams(n_customers=50, months=6, seed=3))
    b, _, _ = generate_ledger(LedgerParams(n_customers=50, months=6, seed=3))
    pd.testing.assert_frame_equal(a, b)
    rep = calibration_report(a)
    assert 0.15 <= rep["late_rate"] <= 0.45
    assert rep["disputed_late_rate"] > rep["undisputed_late_rate"]


def test_model_predicts_probabilities_and_days(fitted):
    _, _, _, te, model = fitted
    p = model.predict_proba(te)
    assert p.shape == (len(te),) and ((p >= 0) & (p <= 1)).all()
    d = model.predict_days_late(te)
    assert ((d >= 0) & (d <= 120)).all()
    # better than chance on unseen months
    from sklearn.metrics import roc_auc_score

    assert roc_auc_score(te.late, p) > 0.7


def test_explanations_are_sentences(fitted):
    _, _, _, te, model = fitted
    reasons = model.explain(te.head(5))
    assert len(reasons) == 5 and all(isinstance(s, str) and len(s) > 10 for s in reasons)
    assert any("risk" in s for s in reasons)


def test_worklist_invariants(fitted):
    inv, X, _, _, model = fitted
    as_of = pd.Timestamp("2024-10-15")
    open_mask = (X.inv_dt <= as_of) & (X.pay_dt.isna() | (X.pay_dt > as_of))
    wl = build_worklist(X[open_mask], model, as_of)
    assert len(wl) == int(open_mask.sum())
    assert list(wl["rank"]) == list(range(1, len(wl) + 1))
    # giants first, by amount; then non-giants by expected late value, descending
    g = wl[wl.giant]
    ng = wl[~wl.giant]
    assert (np.diff(g.amount.values) <= 1e-9).all()
    assert (np.diff(ng.expected_late_value.values) <= 1e-9).all()
    assert wl.segment.isin(SEGMENT_ACTIONS).all()
    assert wl.action.notna().all() and wl.reason.str.len().gt(0).all()
    assert set(wl.status.unique()) <= {"overdue", "due this week", "not yet due"}


def test_model_round_trips_through_joblib(fitted, tmp_path):
    _, _, _, te, model = fitted
    p1 = model.predict_proba(te.head(20))
    path = model.save(tmp_path / "m.joblib")
    p2 = LatePaymentModel.load(path).predict_proba(te.head(20))
    np.testing.assert_allclose(p1, p2)
