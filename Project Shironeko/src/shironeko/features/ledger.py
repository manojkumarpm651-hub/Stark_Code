# ruff: noqa: E501
"""Known-at-time features for a due-date invoice ledger (Milestone 2).

Input: one row per invoice with customer_id, inv_dt, due_dt, terms, amount, disputed, and,
for settled invoices, pay_dt and days_late (written-off invoices have pay_dt NaT and their
outcome becomes known at the write-off date). Output: the same rows plus features, every
one of which depends only on events dated on or before the invoice date. The Oklahoma
lesson (Audit 01, H12) is built in: history is available both expanding and over a
trailing window, and rates can be shrunk toward the global mean.

Feature groups
  customer history (expanding)   h_n, h_late_rate, h_dbt_mean, h_dbt_std, h_dispute_rate,
                                 h_last_late, h_days_since_last_settle, h_last_pay_weekday
  customer history (trailing)    t_n, t_late_rate, t_dbt_mean  (window_days, default 90)
  trend                          trend_late = t_late_rate - h_late_rate
  exposure                       open_n, open_amt, rel_age_days
  invoice                        amount, log_amount, amount_rel, terms, disputed,
                                 month, due_dow, dec_jan
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from shironeko.data.ledger_schema import snapshot_names

WRITE_OFF_HORIZON_DAYS = 180
SNAPSHOT = frozenset(snapshot_names())

FEATURES = [
    "h_n",
    "h_late_rate",
    "h_dbt_mean",
    "h_dbt_std",
    "h_dispute_rate",
    "h_last_late",
    "h_days_since_last_settle",
    "h_last_pay_weekday",
    "t_n",
    "t_late_rate",
    "t_dbt_mean",
    "trend_late",
    "open_n",
    "open_amt",
    "rel_age_days",
    "amount",
    "log_amount",
    "amount_rel",
    "terms",
    "disputed",
    "month",
    "due_dow",
    "dec_jan",
]


def _events(inv: pd.DataFrame) -> pd.DataFrame:
    """One row per settled invoice at the moment its outcome became known."""
    ev = inv[
        [
            "customer_id",
            "inv_dt",
            "due_dt",
            "pay_dt",
            "amount",
            "disputed",
            "days_late",
            "written_off",
        ]
    ].copy()
    known = ev.pay_dt.copy()
    wo = ev.written_off == 1
    known[wo] = ev.due_dt[wo] + pd.to_timedelta(WRITE_OFF_HORIZON_DAYS, unit="D")
    ev["event_dt"] = known
    ev = ev[ev.event_dt.notna()].copy()
    ev["late"] = (ev.days_late > 0).astype(float)
    ev["dbt"] = ev.days_late.astype(float)
    ev["dbt2"] = ev.dbt**2
    ev["disp"] = ev.disputed.astype(float)
    ev["pay_wd"] = ev.pay_dt.dt.dayofweek.astype(float)
    ev = ev.sort_values(["event_dt", "customer_id"], kind="stable").reset_index(drop=True)
    g = ev.groupby("customer_id")
    for c in ("late", "dbt", "dbt2", "disp", "amount"):
        ev[f"cum_{c}"] = g[c].cumsum()
    ev["cum_n"] = g.cumcount() + 1
    ev["last_late"] = ev.late
    ev["last_event_dt"] = ev.event_dt
    ev["last_pay_wd"] = ev.pay_wd
    return ev


def _asof(
    left: pd.DataFrame, ev: pd.DataFrame, on_left: str, cols: list[str], suffix: str
) -> pd.DataFrame:
    right = ev[["customer_id", "event_dt", *cols]].rename(columns={c: f"{c}{suffix}" for c in cols})
    # Both sorts stable. A payer that settles several invoices on one day leaves events that share
    # an event_dt, and merge_asof takes the last of them -- which has to be the one whose running
    # totals include all of them. The default sort is not stable, so it could put an earlier tie
    # last and undercount the payer's history by the rest of that day's settlements, differently
    # on a subset of the same ledger. Payment runs make such days common. Found by the step 27
    # replay, whose features computed once disagreed with a fresh build on 22 October.
    left_sorted = left.sort_values(on_left, kind="stable")
    merged = pd.merge_asof(
        left_sorted,
        right.sort_values("event_dt", kind="stable"),
        left_on=on_left,
        right_on="event_dt",
        by="customer_id",
        direction="backward",
        allow_exact_matches=True,
    ).drop(columns="event_dt")
    return merged.set_index(left_sorted.index).loc[left.index]


def build_ledger_features(
    inv: pd.DataFrame, window_days: int = 90, shrink_k: float | None = None
) -> pd.DataFrame:
    X = inv.copy()
    X["_row"] = np.arange(len(X))
    ev = _events(inv)
    cum_cols = [
        "cum_n",
        "cum_late",
        "cum_dbt",
        "cum_dbt2",
        "cum_disp",
        "cum_amount",
        "last_late",
        "last_event_dt",
        "last_pay_wd",
    ]

    # expanding history: events on or before the invoice date
    X = _asof(X, ev, "inv_dt", cum_cols, "")
    # trailing window: subtract the cumulative state as of (inv_dt - window)
    X["_win_start"] = X.inv_dt - pd.to_timedelta(window_days, unit="D")
    X = _asof(X, ev, "_win_start", ["cum_n", "cum_late", "cum_dbt"], "_w")

    n = X.cum_n.fillna(0)
    prior_late = float(ev.late.mean()) if len(ev) else 0.0
    prior_dbt = float(ev.dbt.mean()) if len(ev) else 0.0
    if shrink_k:
        X["h_late_rate"] = ((X.cum_late.fillna(0) + shrink_k * prior_late) / (n + shrink_k)).where(
            n > 0
        )
        X["h_dbt_mean"] = ((X.cum_dbt.fillna(0) + shrink_k * prior_dbt) / (n + shrink_k)).where(
            n > 0
        )
    else:
        X["h_late_rate"] = (X.cum_late / n).where(n > 0)
        X["h_dbt_mean"] = (X.cum_dbt / n).where(n > 0)
    var = (X.cum_dbt2 / n - (X.cum_dbt / n) ** 2).where(n > 1)
    X["h_dbt_std"] = np.sqrt(var.clip(lower=0))
    X["h_dispute_rate"] = (X.cum_disp / n).where(n > 0)
    X["h_n"] = n.where(n > 0)
    X["h_last_late"] = X.last_late
    X["h_days_since_last_settle"] = (X.inv_dt - X.last_event_dt).dt.days.astype(float)
    X["h_last_pay_weekday"] = X.last_pay_wd

    tn = n - X.cum_n_w.fillna(0)
    X["t_n"] = tn.where(tn > 0)
    X["t_late_rate"] = ((X.cum_late.fillna(0) - X.cum_late_w.fillna(0)) / tn).where(tn > 0)
    X["t_dbt_mean"] = ((X.cum_dbt.fillna(0) - X.cum_dbt_w.fillna(0)) / tn).where(tn > 0)
    X["trend_late"] = X.t_late_rate - X.h_late_rate

    # exposure: invoices issued strictly before this one, minus those settled by its date
    Xs = X.sort_values(["inv_dt", "_row"])
    g = Xs.groupby("customer_id")
    issued_n = g.cumcount()
    issued_amt = g["amount"].cumsum() - Xs.amount
    first_dt = g["inv_dt"].cummin()
    X.loc[Xs.index, "issued_n"] = issued_n.values
    X.loc[Xs.index, "issued_amt"] = issued_amt.values
    X.loc[Xs.index, "first_dt"] = first_dt.values
    X["open_n"] = (X.issued_n - n).clip(lower=0)
    X["open_amt"] = (X.issued_amt - X.cum_amount.fillna(0)).clip(lower=0)
    X["rel_age_days"] = (X.inv_dt - X.first_dt).dt.days.astype(float)
    mean_issued = (X.issued_amt / X.issued_n).where(X.issued_n > 0)
    X["amount_rel"] = (X.amount / mean_issued).where(X.issued_n > 0)

    X["log_amount"] = np.log1p(X.amount)
    X["month"] = X.inv_dt.dt.month
    X["due_dow"] = X.due_dt.dt.dayofweek
    X["dec_jan"] = X.month.isin([12, 1]).astype(int)

    # Snapshot fields -- credit limit, hold and block, carried as they stand on the export's day --
    # are refused here (D-13): a hold set this morning says nothing about an invoice raised last
    # year, and a feature built from one would read the future. They reach the list as actions.
    drop = [
        c
        for c in X.columns
        if c.startswith("cum_")
        or c.startswith("_")
        or c in ("last_late", "last_event_dt", "last_pay_wd", "issued_n", "issued_amt", "first_dt")
        or c in SNAPSHOT
    ]
    return X.drop(columns=drop)


__all__ = ["build_ledger_features", "FEATURES", "WRITE_OFF_HORIZON_DAYS"]
