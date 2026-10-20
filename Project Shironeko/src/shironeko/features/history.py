# ruff: noqa: E501
"""Known-at-time payer/payee history features.

The one rule: a feature for an invoice may depend only on information that existed on the
day the invoice was raised. Both builders here enforce it structurally, and
tests/library/test_leakage.py proves it by changing future payments and asserting nothing moves.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def ibm_known_at_time_history(df: pd.DataFrame) -> pd.DataFrame:
    """Per-invoice customer history using only invoices SETTLED on or before the invoice date.

    Expects columns customerID, InvoiceDate, SettledDate, late, DaysLate, DaysToSettle,
    InvoiceAmount. Returns a frame indexed like ``df`` with h_* and open_* columns.
    """
    rows = []
    for _, g in df.groupby("customerID"):
        g = g.sort_values("InvoiceDate")
        for i, row in g.iterrows():
            h = g[g.SettledDate <= row.InvoiceDate]
            open_inv = g[(g.InvoiceDate < row.InvoiceDate) & (g.SettledDate > row.InvoiceDate)]
            rows.append(
                {
                    "idx": i,
                    "h_n": len(h),
                    "h_late_rate": h.late.mean() if len(h) else np.nan,
                    "h_days_late": h.DaysLate.mean() if len(h) else np.nan,
                    "h_days_settle": h.DaysToSettle.mean() if len(h) else np.nan,
                    "h_last_late": h.sort_values("SettledDate").late.iloc[-1] if len(h) else np.nan,
                    "open_n": len(open_inv),
                    "open_amt": open_inv.InvoiceAmount.sum(),
                }
            )
    return pd.DataFrame(rows).set_index("idx").sort_index()


def monthly_cumulative_history(
    inv: pd.DataFrame,
    key: str,
    prefix: str,
    late_col: str = "late45",
    window_months: int | None = None,
    shrink_k: float | None = None,
) -> pd.DataFrame:
    """Per-``key`` history over invoices PAID before the start of a given month.

    Returns one row per (key, month) with ``{prefix}_n``, ``{prefix}_mean_days`` and
    ``{prefix}_late_rate`` usable for invoices raised in that month. Stats for month M
    include only payments dated in months strictly before M. With ``window_months`` set,
    only the last that-many months of payments count (a trailing window), which stops the
    feature distribution drifting as the data window ages. With ``shrink_k`` set, rates and
    means are shrunk toward the global mean with the weight of ``shrink_k`` pseudo-invoices
    (empirical Bayes), which tames the noise of keys with only a few invoices.
    """
    h = inv[[key, "pay_dt", "days", late_col]].copy()
    h["pm"] = h.pay_dt.dt.to_period("M")
    monthly = h.groupby([key, "pm"]).agg(
        n=("days", "size"), days_sum=("days", "sum"), late_sum=(late_col, "sum")
    )
    months = pd.period_range(h.pm.min(), h.pm.max() + 1, freq="M")
    keys = monthly.index.get_level_values(0).unique()
    grid = monthly.reindex(
        pd.MultiIndex.from_product([keys, months], names=[key, "pm"]), fill_value=0
    )
    cum = grid.groupby(level=0).cumsum()
    if window_months:
        cum = cum - cum.groupby(level=0).shift(window_months).fillna(0)
    usable = cum.groupby(level=0).shift(1).reset_index()  # known from the following month on
    n = usable.n
    usable[f"{prefix}_n"] = n.where(n > 0)
    if shrink_k:
        prior_days, prior_late = float(h.days.mean()), float(h[late_col].mean())
        usable[f"{prefix}_mean_days"] = (
            (usable.days_sum + shrink_k * prior_days) / (n + shrink_k)
        ).where(n > 0)
        usable[f"{prefix}_late_rate"] = (
            (usable.late_sum + shrink_k * prior_late) / (n + shrink_k)
        ).where(n > 0)
    else:
        usable[f"{prefix}_mean_days"] = (usable.days_sum / n).where(n > 0)
        usable[f"{prefix}_late_rate"] = (usable.late_sum / n).where(n > 0)
    return usable[[key, "pm", f"{prefix}_n", f"{prefix}_mean_days", f"{prefix}_late_rate"]]


def attach_history(
    inv: pd.DataFrame,
    late_col: str = "late45",
    window_months: int | None = None,
    shrink_k: float | None = None,
) -> pd.DataFrame:
    """Attach agency and vendor known-at-time history to an Oklahoma-style invoice frame."""
    X = inv.copy()
    X["im"] = X.inv_dt.dt.to_period("M")
    ag = monthly_cumulative_history(inv, "agency", "ag", late_col, window_months, shrink_k)
    ve = monthly_cumulative_history(inv, "vendor", "ve", late_col, window_months, shrink_k)
    X = X.merge(ag, left_on=["agency", "im"], right_on=["agency", "pm"], how="left").drop(
        columns="pm"
    )
    X = X.merge(ve, left_on=["vendor", "im"], right_on=["vendor", "pm"], how="left").drop(
        columns="pm"
    )
    return X


__all__ = ["ibm_known_at_time_history", "monthly_cumulative_history", "attach_history"]
