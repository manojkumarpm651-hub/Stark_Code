"""Model and work-list invariants on a small synthetic ledger."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from shironeko.features.ledger import build_ledger_features
from shironeko.models.late_payment import LatePaymentModel
from shironeko.models.worklist import (
    CREDIT_ACTIONS,
    DEFAULT_ORDERING,
    ORDERINGS,
    OUTPUT_COLUMNS,
    PRODUCT_ORDERING,
    SEGMENT_ACTIONS,
    build_worklist,
)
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


def test_the_list_can_be_ranked_on_either_objective(fitted):
    """Phase A6, step 11. The two objectives are not the same list, and the project had been
    choosing between them in a sort key without the trade being stated anywhere."""
    inv, X, _, _, model = fitted
    as_of = pd.Timestamp("2024-10-15")
    open_mask = (X.inv_dt <= as_of) & (X.pay_dt.isna() | (X.pay_dt > as_of))
    openi = X[open_mask]

    by_value = build_worklist(openi, model, as_of, rank_by="expected_late_value")
    by_prob = build_worklist(openi, model, as_of, rank_by="probability")

    assert len(by_value) == len(by_prob) == int(open_mask.sum())
    assert set(by_value.ranked_by) == {"expected_late_value"}
    assert set(by_prob.ranked_by) == {"probability"}

    # each is sorted on its own key within the non-giants
    ngv = by_value[~by_value.giant]
    ngp = by_prob[~by_prob.giant]
    assert (np.diff(ngv.expected_late_value.values) <= 1e-9).all()
    assert (np.diff(ngp.p_late.values) <= 1e-9).all()

    # and they are genuinely different lists, or there would be nothing to decide
    top_v = set(by_value.head(max(5, len(by_value) // 5)).invoice_id)
    top_p = set(by_prob.head(max(5, len(by_prob) // 5)).invoice_id)
    assert top_v != top_p, "the two objectives produced the same list"


def test_an_unknown_ordering_is_refused_rather_than_silently_defaulted(fitted):
    inv, X, _, _, model = fitted
    as_of = pd.Timestamp("2024-10-15")
    openi = X[(X.inv_dt <= as_of) & (X.pay_dt.isna() | (X.pay_dt > as_of))]
    with pytest.raises(ValueError, match="rank_by"):
        build_worklist(openi, model, as_of, rank_by="whatever_is_cheapest")


def test_every_ordering_names_what_it_reaches_and_when_to_use_it():
    """An ordering without a stated purpose is a sort key, which is what step 11 was about."""
    assert DEFAULT_ORDERING in ORDERINGS
    for name, spec in ORDERINGS.items():
        assert {"by", "reaches", "use_when"} <= set(spec), name
        assert len(spec["use_when"]) > 30, name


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


def test_worklist_separates_prediction_from_prior(fitted):
    """Audit 02, F-2: a payer with no history gets a prior, not a prediction, and is labelled.

    The generated ledger creates every customer at t=0, so it contains almost no new payers at
    any realistic as-of date. The routing is therefore tested directly, by blanking the history
    on some rows, rather than by hoping the ledger produces them.
    """
    from shironeko.models.worklist import MIN_HISTORY

    _, X, _, _, model = fitted
    as_of = pd.Timestamp("2024-10-15")
    open_mask = (X.inv_dt <= as_of) & (X.pay_dt.isna() | (X.pay_dt > as_of))
    open_inv = X[open_mask].copy()
    assert len(open_inv) > 20

    # make the first third look like payers nobody has seen settle anything yet
    newcomers = open_inv.index[: max(1, len(open_inv) // 3)]
    for col in ("h_n", "h_late_rate", "h_dbt_mean", "h_dbt_std", "trend_late"):
        open_inv.loc[newcomers, col] = np.nan

    wl = build_worklist(open_inv, model, as_of)
    assert {"basis", "known_payer", "payer_history_n"} <= set(wl.columns)

    unseen = wl[~wl.known_payer]
    assert len(unseen) >= len(newcomers), "every blanked row must be flagged as having no history"
    assert (unseen.payer_history_n < MIN_HISTORY).all()
    assert unseen.basis.str.startswith("prior").all()
    assert (wl[wl.known_payer].basis == "prediction").all()
    # and they route to the credit-control rule rather than to a prediction
    assert (unseen.segment == "new customer").all()
    assert unseen.action.str.contains("credit limit").all()


def test_model_round_trips_through_joblib(fitted, tmp_path):
    _, _, _, te, model = fitted
    p1 = model.predict_proba(te.head(20))
    path = model.save(tmp_path / "m.joblib")
    loaded = LatePaymentModel.load(path)
    np.testing.assert_allclose(p1, loaded.predict_proba(te.head(20)))
    assert loaded.calibration_rate == pytest.approx(model.calibration_rate)


# ---- calibration maintenance (Audit 02, F-1)


def test_recalibrate_refuses_rows_with_no_knowable_outcome(fitted):
    _, _, tr, _, model = fitted
    as_of = tr.inv_dt.max()
    unsettled = tr[tr.pay_dt.isna() | (tr.pay_dt > as_of)]
    if len(unsettled) < 5:  # make sure the guard has something to object to
        unsettled = tr.head(400).assign(pay_dt=pd.NaT)
    rows = pd.concat([tr[tr.pay_dt.notna() & (tr.pay_dt <= as_of)].head(400), unsettled.head(50)])
    with pytest.raises(ValueError, match="no knowable outcome"):
        model.recalibrate(rows, rows.late, as_of=as_of)


def test_recalibrate_accepts_a_matured_cohort_and_records_its_rate(fitted):
    _, _, tr, _, model = fitted
    as_of = tr.inv_dt.max()
    horizon = 60
    cohort = tr[tr.due_dt <= as_of - pd.to_timedelta(horizon, unit="D")]
    late = ((cohort.days_late > 0) | cohort.pay_dt.isna()).astype(float)
    before = model.calibration_rate
    model.recalibrate(cohort, late, as_of=as_of, horizon_days=horizon)
    try:
        assert model.calibration_rate == pytest.approx(float(late.mean()))
        assert model.meta["recalibration_horizon_days"] == horizon
        assert model.meta["n_recalibration"] == len(cohort)
    finally:
        model.fit(tr, tr.late, tr.days_late, tr.inv_dt)  # restore for the other tests
        assert model.calibration_rate == pytest.approx(before)


def test_calibration_repairs_are_monotone_so_the_list_order_is_unchanged(fitted):
    _, _, _, te, model = fitted
    order = np.argsort(-model.predict_proba(te))
    model.set_prior(0.5 * model.calibration_rate)
    try:
        shifted = model.predict_proba(te)
        assert np.array_equal(np.argsort(-shifted), order)
        assert ((shifted >= 0.0) & (shifted <= 1.0)).all()
        # a lower prior moves every probability down, except the degenerate 0 and 1 the
        # isotonic calibrator emits, which a prior shift leaves exactly where they are
        model.set_prior(None)
        unshifted = model.predict_proba(te)
        interior = (unshifted > 0.0) & (unshifted < 1.0)
        assert interior.sum() > 0
        assert (shifted[interior] < unshifted[interior]).all()
        np.testing.assert_array_equal(shifted[~interior], unshifted[~interior])
    finally:
        model.set_prior(None)


def test_set_prior_validates_and_clears(fitted):
    _, _, _, te, model = fitted
    base = model.predict_proba(te.head(50))
    for bad in (0.0, 1.0, -0.1, 1.5):
        with pytest.raises(ValueError, match="between 0 and 1"):
            model.set_prior(bad)
    model.set_prior(0.9)
    assert not np.allclose(base, model.predict_proba(te.head(50)))
    model.set_prior(None)
    np.testing.assert_allclose(base, model.predict_proba(te.head(50)))


def test_a_base_rate_shift_breaks_the_frozen_calibrator_and_the_repairs_fix_it(fitted):
    """The regression test for Audit 02, F-1.

    Thin the late invoices to force the base rate down, as it drifted down in the Oklahoma
    ledger. The calibrator frozen at training time must over-predict at the top of the list,
    and both documented repairs must reduce that over-statement.
    """
    _, _, _, te, model = fitted
    rng = np.random.default_rng(0)
    late_i = np.flatnonzero(te.late.values == 1)
    ontime_i = np.flatnonzero(te.late.values == 0)
    target = 0.6 * float(te.late.mean())
    keep = int(len(ontime_i) * target / (1 - target))
    assert keep < len(late_i), "fixture must have enough late invoices to thin"
    sh = te.iloc[np.sort(np.concatenate([ontime_i, rng.choice(late_i, keep, replace=False)]))]
    y = sh.late.values

    def top_gap(p, frac=0.2):
        k = max(1, int(frac * len(y)))
        top = np.argsort(-p)[:k]
        return float(p[top].mean() - y[top].mean())

    frozen = top_gap(model.predict_proba(sh))
    assert frozen > 0.03, "the shift must actually break the frozen calibrator"

    model.set_prior(float(y.mean()))
    try:
        corrected = top_gap(model.predict_proba(sh))
    finally:
        model.set_prior(None)
    assert abs(corrected) < abs(frozen), "prior correction must reduce the over-statement"

    sh_sorted = sh.sort_values("inv_dt")
    n_fresh = int(0.3 * len(sh_sorted))
    fresh = sh_sorted.iloc[:n_fresh]
    fresh = fresh[fresh.pay_dt.notna()]
    rest = sh_sorted.iloc[n_fresh:]
    snapshot = (model.calibrator, model.calibration_rate)
    try:
        model.recalibrate(fresh, fresh.late, as_of=fresh.pay_dt.max(), min_rows=50)
        p = model.predict_proba(rest)
        yr = rest.late.values
        k = max(1, int(0.2 * len(yr)))
        top = np.argsort(-p)[:k]
        refit = float(p[top].mean() - yr[top].mean())
    finally:
        model.calibrator, model.calibration_rate = snapshot
    assert abs(refit) < abs(frozen), "refitting on a fresh window must reduce the over-statement"


# ---- the product's list (C-5): credit actions, the probability ordering, outstanding balances

# The output contract as it stood before the design stage added credit_action.
CONTRACT_BEFORE = [c for c in OUTPUT_COLUMNS if c != "credit_action"]


def _open(X, as_of="2024-10-15"):
    as_of = pd.Timestamp(as_of)
    return X[(X.inv_dt <= as_of) & (X.pay_dt.isna() | (X.pay_dt > as_of))].copy(), as_of


def _payer_with(openi, n=2):
    counts = openi.customer_id.value_counts()
    return counts[counts >= n].index[0]


def test_without_credit_fields_the_list_is_unchanged(fitted):
    _, X, _, _, model = fitted
    openi, as_of = _open(X)
    plain = build_worklist(openi, model, as_of)
    assert (plain.credit_action == "").all()
    assert [c for c in plain.columns if c != "credit_action"] == CONTRACT_BEFORE
    neutral = build_worklist(
        openi.assign(credit_limit=np.nan, credit_hold=False, order_block=False), model, as_of
    )
    pd.testing.assert_frame_equal(plain, neutral)


def test_a_payer_over_its_limit_is_told_to_hold_the_next_order(fitted):
    _, X, _, _, model = fitted
    openi, as_of = _open(X)
    payer = _payer_with(openi)
    exposure = openi.loc[openi.customer_id == payer, "amount"].sum()
    limits = np.where(openi.customer_id == payer, exposure - 1.0, 1e12)
    wl = build_worklist(openi.assign(credit_limit=limits), model, as_of)
    assert (wl[wl.customer_id == payer].credit_action == CREDIT_ACTIONS["over limit"]).all()
    assert (wl[wl.customer_id != payer].credit_action == "").all()


def test_a_payer_already_on_hold_is_marked_not_escalated(fitted):
    _, X, _, _, model = fitted
    openi, as_of = _open(X)
    payer = _payer_with(openi)
    on = openi.customer_id == payer
    exposure = openi.loc[on, "amount"].sum()
    wl = build_worklist(
        openi.assign(credit_limit=np.where(on, exposure - 1.0, 1e12), credit_hold=on),
        model,
        as_of,
    )
    mine = wl[wl.customer_id == payer]
    assert (mine.credit_action == CREDIT_ACTIONS["on hold"]).all()
    assert not mine.credit_action.str.contains("over limit").any(), (
        "a held account is not escalated"
    )


def test_the_product_ranks_on_probability_and_says_so(cycle_run):
    """The list a cycle writes, not one built in a test, is ranked on the product's ordering."""
    for rep in cycle_run.reports:
        wl = pd.read_csv(cycle_run.store / "outputs" / rep.cycle_id / "worklist.csv")
        assert set(wl.ranked_by) == {PRODUCT_ORDERING} == {"probability"}
        assert (np.diff(wl.p_late.to_numpy()) <= 1e-9).all()


def test_giants_do_not_displace_the_probability_ranking(fitted):
    """FL-8: the giants-first rule pushed down the very invoices a collector-time list is for."""
    _, X, _, _, model = fitted
    openi, as_of = _open(X)
    wl = build_worklist(openi, model, as_of, rank_by=PRODUCT_ORDERING)
    assert (np.diff(wl.p_late.to_numpy()) <= 1e-12).all(), "rank follows probability throughout"
    giants = wl[wl.giant]
    assert len(giants) >= 1
    low = giants.loc[giants.p_late.idxmin()]
    above, below = wl[wl["rank"] < low["rank"]], wl[wl["rank"] > low["rank"]]
    assert (above.p_late >= low.p_late).all() and (below.p_late <= low.p_late).all()
    if (wl.p_late > low.p_late).any():
        assert low["rank"] > 1, "a low-probability giant does not sit at the top"
    # the research ordering is unchanged: giants first, by amount
    research = build_worklist(openi, model, as_of, rank_by="expected_late_value")
    assert research.head(int(research.giant.sum())).giant.all()


def test_an_outstanding_balance_replaces_the_original_amount_where_present(fitted):
    """FL-9: a part-paid invoice counts at what is still owed towards exposure and the limit."""
    _, X, _, _, model = fitted
    openi, as_of = _open(X)
    payer = _payer_with(openi)
    on = openi.customer_id == payer
    exposure = openi.loc[on, "amount"].sum()
    limits = np.where(on, exposure - 1.0, 1e12)
    full = build_worklist(openi.assign(credit_limit=limits), model, as_of)
    assert (full[full.customer_id == payer].credit_action == CREDIT_ACTIONS["over limit"]).all()
    part_paid = openi.loc[on].index[0]
    owed = openi.amount.copy()
    owed.loc[part_paid] = 0.1 * owed.loc[part_paid]  # nine tenths already paid
    part = build_worklist(openi.assign(credit_limit=limits, open_amount=owed), model, as_of)
    assert (part[part.customer_id == payer].credit_action == "").all()


# ---- the optimised paths give exactly what the row-by-row rules give (23 October 2026)


def test_the_vectorised_segments_are_the_row_by_row_rule(fitted):
    """segments() replaced segment_of applied row by row; the rules' edges are where they'd part."""
    from shironeko.models.worklist import MIN_HISTORY, segment_of, segments

    _, X, _, _, _ = fitted
    f = X.head(2000).copy()
    edges = f.index[:12]
    f.loc[edges[0], "h_n"], f.loc[edges[1], "h_n"] = MIN_HISTORY, np.nan
    f.loc[edges[2:4], "h_late_rate"] = [0.15, 0.5]
    f.loc[edges[4], ["trend_late", "h_late_rate"]] = [0.15, 0.2]
    f.loc[edges[5], ["trend_late", "h_late_rate"]] = [0.16, 0.15]
    f.loc[edges[6], ["h_dbt_std", "h_late_rate"]] = [8.0, 0.7]
    f.loc[edges[7], ["h_dbt_std", "h_late_rate"]] = [np.nan, 0.7]
    f.loc[edges[8], "trend_late"] = np.nan
    f.loc[edges[9:12], "h_n"] = [MIN_HISTORY - 1, MIN_HISTORY + 1, 0]
    assert list(segments(f)) == list(f.apply(segment_of, axis=1))


def test_the_vectorised_credit_actions_are_the_row_by_row_rule():
    from shironeko.models.worklist import credit_action, credit_actions

    rng = np.random.default_rng(3)
    n = 500
    f = pd.DataFrame(
        {
            "credit_limit": np.where(rng.random(n) < 0.3, np.nan, rng.uniform(0, 5000, n)),
            "credit_hold": rng.random(n) < 0.1,
            "order_block": rng.random(n) < 0.1,
            "payer_exposure": rng.uniform(0, 6000, n),
        }
    )
    assert list(credit_actions(f)) == list(f.apply(credit_action, axis=1))
    only_limit = f[["credit_limit", "payer_exposure"]]
    assert list(credit_actions(only_limit)) == list(only_limit.apply(credit_action, axis=1))


def test_reasons_are_unchanged_by_sorting_all_rows_at_once(fitted):
    """explain() sorts the whole contribution matrix in one call; the reasons must not move."""
    from shironeko.models.late_payment import _phrase

    _, _, _, te, model = fitted
    rows = te.head(1500)
    contrib = model.clf.booster_.predict(rows[model.features], pred_contrib=True)[:, :-1]
    vals = rows[model.features].values
    expected = []
    for i in range(len(rows)):  # the row-by-row algorithm explain() used until 23 October
        parts = []
        for j in np.argsort(-np.abs(contrib[i]))[:3]:
            if abs(contrib[i, j]) < 1e-6:
                continue
            direction = "raises" if contrib[i, j] > 0 else "lowers"
            parts.append(f"{_phrase(model.features[j], vals[i, j])} ({direction} risk)")
        expected.append("; ".join(parts) if parts else "no strong signal")
    assert model.explain(rows) == expected
