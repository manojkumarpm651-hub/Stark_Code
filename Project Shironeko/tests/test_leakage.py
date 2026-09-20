"""Leakage tests for the known-at-time history builders.

The contract: a feature for an invoice may only depend on payments that existed when the
invoice was raised. Each test builds a tiny ledger, computes features, then changes a
FUTURE payment and asserts the earlier invoice's features are byte-for-byte unchanged.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from shironeko.features.history import (
    attach_history,
    ibm_known_at_time_history,
    monthly_cumulative_history,
)


def _ok_ledger() -> pd.DataFrame:
    rows = [
        # agency, vendor, invoiced, paid
        ("A", "V1", "2019-01-05", "2019-01-20"),  # 15 days
        ("A", "V1", "2019-01-10", "2019-03-01"),  # 50 days, paid in March
        ("A", "V2", "2019-02-03", "2019-02-10"),  # 7 days
        ("A", "V1", "2019-03-04", "2019-03-30"),  # 26 days  <- invoice under test
        ("A", "V1", "2019-04-02", "2019-06-01"),  # 60 days, future
    ]
    df = pd.DataFrame(rows, columns=["agency", "vendor", "inv_dt", "pay_dt"])
    df["inv_dt"] = pd.to_datetime(df.inv_dt)
    df["pay_dt"] = pd.to_datetime(df.pay_dt)
    df["days"] = (df.pay_dt - df.inv_dt).dt.days
    df["late45"] = (df.days > 45).astype(int)
    df["amt"] = 100.0
    return df


def test_monthly_history_uses_only_prior_months():
    df = _ok_ledger()
    h = monthly_cumulative_history(df, "agency", "ag")
    march = h[(h.agency == "A") & (h.pm == pd.Period("2019-03", "M"))].iloc[0]
    # payments dated before March: 2019-01-20 (15d) and 2019-02-10 (7d); the 50-day one was
    # paid on 2019-03-01 and must NOT be visible to a March invoice.
    assert march.ag_n == 2
    assert march.ag_mean_days == pytest.approx(11.0)
    assert march.ag_late_rate == 0.0
    jan = h[(h.agency == "A") & (h.pm == pd.Period("2019-01", "M"))]
    assert jan.empty or np.isnan(jan.iloc[0].ag_n)


def test_monthly_history_is_immune_to_future_changes():
    df = _ok_ledger()
    before = attach_history(df)
    under_test = before[before.inv_dt == "2019-03-04"].iloc[0]
    # change the future: make the April invoice absurdly late and the March-paid one on time
    df2 = df.copy()
    df2.loc[df2.inv_dt == "2019-04-02", "pay_dt"] = pd.Timestamp("2019-12-01")
    df2.loc[df2.inv_dt == "2019-01-10", "pay_dt"] = pd.Timestamp("2019-03-15")
    for c in ("days", "late45"):
        df2[c] = (
            ((df2.pay_dt - df2.inv_dt).dt.days)
            if c == "days"
            else (((df2.pay_dt - df2.inv_dt).dt.days) > 45).astype(int)
        )
    after = attach_history(df2)
    under_test2 = after[after.inv_dt == "2019-03-04"].iloc[0]
    for col in ("ag_n", "ag_mean_days", "ag_late_rate", "ve_n", "ve_mean_days", "ve_late_rate"):
        a, b = under_test[col], under_test2[col]
        assert (np.isnan(a) and np.isnan(b)) or a == b, f"{col} changed: {a} -> {b}"


def _ibm_ledger() -> pd.DataFrame:
    rows = [
        # customer, invoiced, due, settled
        ("C1", "2013-01-01", "2013-01-31", "2013-01-20"),  # on time, settled before inv 2
        ("C1", "2013-02-01", "2013-03-03", "2013-03-20"),  # late, still OPEN when inv 3 is raised
        ("C1", "2013-03-01", "2013-03-31", "2013-03-25"),  # <- invoice under test
        ("C1", "2013-04-01", "2013-05-01", "2013-06-30"),  # future, very late
    ]
    df = pd.DataFrame(rows, columns=["customerID", "InvoiceDate", "DueDate", "SettledDate"])
    for c in ("InvoiceDate", "DueDate", "SettledDate"):
        df[c] = pd.to_datetime(df[c])
    df["DaysToSettle"] = (df.SettledDate - df.InvoiceDate).dt.days
    df["DaysLate"] = (df.SettledDate - df.DueDate).dt.days.clip(lower=0)
    df["late"] = (df.DaysLate > 0).astype(int)
    df["InvoiceAmount"] = 50.0
    return df


def test_ibm_history_counts_only_settled_invoices():
    df = _ibm_ledger()
    h = ibm_known_at_time_history(df)
    row = h.loc[2]  # invoice raised 2013-03-01
    assert row.h_n == 1  # only invoice 0 was settled by then
    assert row.h_late_rate == 0.0
    assert row.open_n == 1  # invoice 1 is open (settled 2013-03-20)
    assert row.open_amt == 50.0


def test_ibm_history_is_immune_to_future_changes():
    df = _ibm_ledger()
    before = ibm_known_at_time_history(df).loc[2]
    df2 = df.copy()
    df2.loc[3, "SettledDate"] = pd.Timestamp("2014-01-01")  # future invoice, much later
    df2.loc[1, "SettledDate"] = pd.Timestamp("2013-04-15")  # open invoice settles later than before
    df2["DaysToSettle"] = (df2.SettledDate - df2.InvoiceDate).dt.days
    df2["DaysLate"] = (df2.SettledDate - df2.DueDate).dt.days.clip(lower=0)
    df2["late"] = (df2.DaysLate > 0).astype(int)
    after = ibm_known_at_time_history(df2).loc[2]
    pd.testing.assert_series_equal(before, after, check_names=False)


def test_trailing_window_forgets_old_payments():
    df = _ok_ledger()
    full = monthly_cumulative_history(df, "agency", "ag")
    trail = monthly_cumulative_history(df, "agency", "ag", window_months=1)
    april_full = full[(full.agency == "A") & (full.pm == pd.Period("2019-04", "M"))].iloc[0]
    april_trail = trail[(trail.agency == "A") & (trail.pm == pd.Period("2019-04", "M"))].iloc[0]
    # cumulative: Jan, Feb and March payments (4 invoices); trailing one month: March only (2)
    assert april_full.ag_n == 4
    assert april_trail.ag_n == 2
    assert april_trail.ag_late_rate == 0.5  # the 50-day invoice was paid in March
