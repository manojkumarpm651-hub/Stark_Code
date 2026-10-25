"""Leakage and correctness tests for the due-date ledger feature builder."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from shironeko.features.ledger import FEATURES, build_ledger_features
from shironeko.synth.ledger import LedgerParams, generate_ledger


def _ledger() -> pd.DataFrame:
    rows = [
        # customer, invoiced, terms, amount, disputed, paid, written_off
        ("A", "2024-01-01", 30, 100.0, 0, "2024-01-25", 0),  # on time, settled early
        ("A", "2024-02-01", 30, 200.0, 0, "2024-03-20", 0),  # late by 18; open when inv 3 raised
        ("A", "2024-03-01", 30, 150.0, 1, "2024-04-05", 0),  # <- invoice under test (disputed)
        ("A", "2024-04-01", 30, 300.0, 0, None, 1),  # written off; known only at due + 180
        ("A", "2024-05-01", 30, 120.0, 0, "2024-05-20", 0),  # future
    ]
    df = pd.DataFrame(
        rows,
        columns=["customer_id", "inv_dt", "terms", "amount", "disputed", "pay_dt", "written_off"],
    )
    df["inv_dt"] = pd.to_datetime(df.inv_dt)
    df["pay_dt"] = pd.to_datetime(df.pay_dt)
    df["due_dt"] = df.inv_dt + pd.to_timedelta(df.terms, unit="D")
    df["days_late"] = (df.pay_dt - df.due_dt).dt.days.clip(lower=0).fillna(180).astype(int)
    df["late"] = ((df.days_late > 0) | (df.written_off == 1)).astype(int)
    df["invoice_id"] = [f"I{i}" for i in range(len(df))]
    return df


def test_history_counts_only_settled_before_invoice_date():
    X = build_ledger_features(_ledger())
    row = X.iloc[2]  # raised 2024-03-01
    assert row.h_n == 1  # only invoice 0 was settled by then
    assert row.h_late_rate == 0.0
    assert row.open_n == 1  # invoice 1 open (settled 2024-03-20)
    assert row.open_amt == pytest.approx(200.0)
    assert row.disputed == 1
    assert np.isnan(X.iloc[0].h_n)  # first invoice has no history


def test_features_immune_to_future_changes():
    df = _ledger()
    before = build_ledger_features(df).iloc[2][FEATURES]
    df2 = df.copy()
    df2.loc[4, "pay_dt"] = pd.Timestamp("2024-12-01")  # future invoice much later
    df2.loc[1, "pay_dt"] = pd.Timestamp("2024-06-01")  # open invoice settles later still
    df2.loc[3, "written_off"] = 0
    df2.loc[3, "pay_dt"] = pd.Timestamp("2024-05-05")
    df2["days_late"] = (df2.pay_dt - df2.due_dt).dt.days.clip(lower=0).fillna(180).astype(int)
    df2["late"] = ((df2.days_late > 0) | (df2.written_off == 1)).astype(int)
    after = build_ledger_features(df2).iloc[2][FEATURES]
    pd.testing.assert_series_equal(before, after, check_names=False)


def test_write_off_known_only_after_horizon():
    X = build_ledger_features(_ledger())
    row = X.iloc[4]  # raised 2024-05-01: the April write-off is not known until Nov
    assert row.h_n == 3  # invoices 0, 1, 2 settled; invoice 3 still open
    assert row.open_n == 1


def test_no_feature_is_an_outcome_column():
    forbidden = {"late", "days_late", "pay_dt", "days_to_pay", "segment", "written_off"}
    assert not forbidden & set(FEATURES)


def test_builder_scales_to_the_synthetic_ledger():
    inv, _, _ = generate_ledger(LedgerParams(n_customers=60, months=12, seed=1))
    X = build_ledger_features(inv)
    assert len(X) == len(inv)
    assert set(FEATURES) <= set(X.columns)
    assert (X.open_n >= 0).all() and (X.open_amt >= -1e-6).all()
    with_hist = X.dropna(subset=["h_late_rate"])
    assert with_hist.h_late_rate.between(0, 1).all()


def test_credit_fields_never_reach_the_feature_build():
    """D-13: credit limit, hold and block are carried as they stand on the export's day. A hold
    set this morning says nothing about an invoice raised last year, so the feature build refuses
    them, and an old invoice's features cannot move when today's flag does."""
    df = _ledger().assign(credit_limit=1000.0, credit_hold=False, order_block=False)
    X = build_ledger_features(df)
    assert not {"credit_limit", "credit_hold", "order_block"} & set(X.columns)
    before = X.iloc[2][FEATURES]
    after = build_ledger_features(df.assign(credit_hold=True, order_block=True)).iloc[2][FEATURES]
    pd.testing.assert_series_equal(before, after, check_names=False)


def test_history_counts_every_settlement_on_a_shared_day():
    """A payer that settles six invoices on one payment run has six invoices of history the next
    month, whatever order the rows arrive in. The as-of merge used an unstable sort, which could
    take an earlier settlement of the day as the last one and undercount the rest (FL-16, found by
    the step 27 replay). Three hundred payers, because a sort of a handful of rows is stable by
    accident: on this fixture the old merge undercounted 729 of 900 histories."""
    rng = np.random.default_rng(0)
    rows = []
    for p in range(300):
        run = pd.Timestamp("2024-02-15") + pd.Timedelta(int(rng.integers(0, 5)), unit="D")
        for d in rng.choice(np.arange(1, 28), 6, replace=False):
            rows.append((f"P{p:03d}", pd.Timestamp(2024, 1, int(d)), run))
        rows.append((f"P{p:03d}", pd.Timestamp("2024-03-01"), pd.NaT))
    df = pd.DataFrame(rows, columns=["customer_id", "inv_dt", "pay_dt"])
    df["terms"], df["amount"], df["disputed"], df["written_off"] = 30.0, 100.0, 0, 0
    df["due_dt"] = df.inv_dt + pd.to_timedelta(df.terms, unit="D")
    df["days_late"] = (df.pay_dt - df.due_dt).dt.days.clip(lower=0).astype(float)
    df["late"] = (df.days_late > 0).astype(float).where(df.pay_dt.notna())
    df["invoice_id"] = [f"I{i:05d}" for i in range(len(df))]
    later = df.loc[df.pay_dt.isna(), "invoice_id"]
    for seed in range(3):
        X = build_ledger_features(df.sample(frac=1.0, random_state=seed)).set_index("invoice_id")
        assert (X.loc[later, "h_n"] == 6).all(), f"shuffle {seed} undercounted a shared day"


def test_features_do_not_depend_on_invoices_raised_later():
    """An invoice's features are the same whether the ledger ends the day after it or a year
    later -- which is what lets a replay compute them once (step 27)."""
    from shironeko.data.guards import as_of_view

    inv, _, _ = generate_ledger(LedgerParams(n_customers=60, months=12, seed=4))
    full = build_ledger_features(inv)
    cut = pd.Timestamp("2024-08-31")
    early = build_ledger_features(as_of_view(inv, cut))
    pd.testing.assert_frame_equal(
        early[FEATURES], full.loc[early.index, FEATURES], check_dtype=False
    )
