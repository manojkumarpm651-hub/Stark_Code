# ruff: noqa: E501
"""Calibrated synthetic B2B invoice ledger (Milestone 1).

No public dataset has real business-to-business invoices with due dates at scale, so the
solution is developed on a simulated supplier ledger whose statistical shape is pinned to
numbers measured on real data. Every calibration target below names its source; the
generator's ``calibration_report`` measures the ledger against the same targets so drift
between the simulation and the evidence is visible, not assumed.

Targets (source):
- Customer behaviour types and shares: prompt 22 %, steady 37 %, chronic 12 %, improving 20 %,
  worsening 9 % (UK statutory reports, Behaviour 01 typology, 7,915 companies with 4+ reports).
  Chronic payers split into consistent-lag and erratic halves (IBM typology, 18 vs 17).
- Persistence: worst quartile of payers late on ~53 % of invoices next period, best ~3 %
  (UK); correlation of a payer's lateness with its next period ~0.86 (UK) / 0.87 (Australia).
- Payment terms: <=30 days 87 %, 31-60 days 11 %, >60 days 2 % of company-periods (UK);
  long terms are taken in full (UK, AU: terms >60 -> median 60 days to pay).
- Disputed invoices: late 68 % vs 26 %, settled ~14 days later (IBM).
- Invoice size: share paid late rises ~1.6x from the smallest to the largest amount decile
  (Oklahoma: 9.4 % -> 15.1 %).
- Payment runs: weekly cadence (Oklahoma: spikes at 7, 14, 21, 28 days); January slowest.
- Credit notes: ~3.7 % of lines are non-positive (Oklahoma: 43,051 of 1.17 M).
- Never paid: bad debts ~5 % of long-overdue invoices (Atradius, US 2025).
- Amount distribution: heavy-tailed; top 1 % of invoices ~30-40 % of value (B2B moderated
  from Oklahoma's 68 %, which a few mega-payees dominate).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

SEGMENT_SHARES = {
    "prompt": 0.22,
    "steady": 0.37,
    "chronic_consistent": 0.06,
    "chronic_erratic": 0.06,
    "improving": 0.20,
    "worsening": 0.09,
}
TERMS_CHOICES = np.array([30, 60, 90])
TERMS_PROBS = np.array([0.87, 0.11, 0.02])


@dataclass
class LedgerParams:
    n_customers: int = 400
    months: int = 24
    start: str = "2024-01-01"
    seed: int = 42
    dispute_rate: float = 0.06
    dispute_late_multiplier: float = 2.6  # IBM: 68 % vs 26 %
    dispute_extra_days: float = 14.0  # IBM: settled ~14 days later
    credit_note_rate: float = 0.037  # Oklahoma: 3.7 % of lines non-positive
    write_off_rate_long_overdue: float = 0.05  # Atradius: 5 % of long-overdue
    amount_median: float = 2500.0
    amount_sigma: float = 1.7  # lognormal spread; top 1 % ~ a third of value
    january_slowdown_days: float = 4.0
    long_tail_share: float = 0.06  # share of late invoices that drift far past due
    long_tail_days: float = 60.0
    segment_shares: dict = field(default_factory=lambda: dict(SEGMENT_SHARES))


# base probability of paying late and the lag distribution when late, by segment
SEGMENT_BEHAVIOUR = {
    #                      p_late  lag_mean  lag_cv   trend (change in p_late over the horizon)
    "prompt": dict(p=0.03, lag=4.0, cv=0.8, trend=0.0),
    "steady": dict(p=0.19, lag=9.0, cv=0.9, trend=0.0),
    "chronic_consistent": dict(p=0.55, lag=14.0, cv=0.25, trend=0.0),  # fixed habitual lag
    "chronic_erratic": dict(p=0.55, lag=20.0, cv=1.1, trend=0.0),
    "improving": dict(p=0.36, lag=11.0, cv=0.9, trend=-0.35),
    "worsening": dict(p=0.14, lag=10.0, cv=0.9, trend=+0.40),
}


def _customers(p: LedgerParams, rng: np.random.Generator) -> pd.DataFrame:
    segs = list(p.segment_shares)
    probs = np.array([p.segment_shares[s] for s in segs])
    probs = probs / probs.sum()
    n = p.n_customers
    seg = rng.choice(segs, size=n, p=probs)
    # customer-specific offsets so two customers of the same type are not identical
    p_late = np.array([SEGMENT_BEHAVIOUR[s]["p"] for s in seg]) * rng.lognormal(0, 0.25, n)
    lag = np.array([SEGMENT_BEHAVIOUR[s]["lag"] for s in seg]) * rng.lognormal(0, 0.3, n)
    cv = np.array([SEGMENT_BEHAVIOUR[s]["cv"] for s in seg])
    trend = np.array([SEGMENT_BEHAVIOUR[s]["trend"] for s in seg])
    size = rng.lognormal(0, 0.9, n)  # invoices per month scale
    return pd.DataFrame(
        {
            "customer_id": [f"C{i:04d}" for i in range(n)],
            "segment": seg,
            "base_p_late": np.clip(p_late, 0.01, 0.95),
            "lag_mean": lag,
            "lag_cv": cv,
            "trend": trend,
            "terms": rng.choice(TERMS_CHOICES, size=n, p=TERMS_PROBS),
            "invoices_per_month": np.clip(1.5 * size, 0.3, 40),
            "amount_scale": rng.lognormal(0, 0.6, n),
            "run_weekday": rng.integers(0, 5, n),  # weekly payment run, Mon-Fri
            "dispute_propensity": np.clip(rng.beta(2, 30, n) * 5, 0.01, 0.4),
            "write_off_propensity": np.where(
                np.isin(seg, ["chronic_erratic", "worsening"]), 2.5, 1.0
            ),
        }
    )


def generate_ledger(
    params: LedgerParams | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (invoices, customers, credit_notes).

    invoices columns: invoice_id, customer_id, inv_dt, terms, due_dt, amount, disputed,
    pay_dt (NaT when written off), days_to_pay, days_late (>= 0), late, written_off,
    segment (the hidden truth; for evaluation only, never a feature).
    """
    p = params or LedgerParams()
    rng = np.random.default_rng(p.seed)
    cust = _customers(p, rng)
    start = pd.Timestamp(p.start)
    horizon_days = int(p.months * 30.44)
    rows = []
    for c in cust.itertuples(index=False):
        n_inv = rng.poisson(c.invoices_per_month * p.months)
        if n_inv == 0:
            continue
        offsets = np.sort(rng.integers(0, horizon_days, n_inv))
        inv_dt = start + pd.to_timedelta(offsets, unit="D")
        frac = offsets / horizon_days  # position in the horizon, for trends
        amount = rng.lognormal(np.log(p.amount_median * c.amount_scale), p.amount_sigma, n_inv)
        disputed = rng.random(n_inv) < np.clip(
            p.dispute_rate * c.dispute_propensity / 0.06 * 0.6 + p.dispute_rate * 0.4, 0, 0.5
        )
        # probability of paying late: segment base, trend over time, dispute, amount, January
        p_late = c.base_p_late * (1 + c.trend * (frac - 0.5) * 2)
        amt_rank = pd.Series(amount).rank(pct=True).values  # within-customer size effect
        p_late = p_late * (0.8 + 0.5 * amt_rank)  # ~1.6x from smallest to largest
        p_late = np.where(disputed, p_late * p.dispute_late_multiplier, p_late)
        month = inv_dt.month
        p_late = np.where(np.isin(month, [12, 1]), p_late * 1.15, p_late)
        p_late = np.clip(p_late, 0.005, 0.97)
        is_late = rng.random(n_inv) < p_late
        # days late when late: gamma with the customer's mean and coefficient of variation
        shape = 1 / (c.lag_cv**2)
        lag = rng.gamma(shape, c.lag_mean / shape, n_inv)
        tail = rng.random(n_inv) < p.long_tail_share
        lag = np.where(tail, lag + rng.exponential(p.long_tail_days, n_inv), lag)
        lag = np.where(disputed, lag + rng.exponential(p.dispute_extra_days, n_inv), lag)
        lag = np.where(np.isin(month, [12, 1]), lag + p.january_slowdown_days, lag)
        # days before due when on time: most on-time payment lands in the last week before due
        early = rng.integers(0, 8, n_inv)
        days_to_pay = np.where(is_late, c.terms + np.round(lag), c.terms - early).astype(int)
        days_to_pay = np.clip(days_to_pay, 1, None)
        pay_dt = inv_dt + pd.to_timedelta(days_to_pay, unit="D")
        # snap to the customer's weekly payment run: on-time payments go out on the last run
        # on or before the target (payers schedule runs before due dates); late ones on the
        # next run after it
        fwd = (c.run_weekday - pay_dt.dayofweek) % 7
        back = (pay_dt.dayofweek - c.run_weekday) % 7
        shift = np.where(is_late, fwd, -back)
        pay_dt = pay_dt + pd.to_timedelta(shift, unit="D")
        days_to_pay = np.clip((pay_dt - inv_dt).days.values, 1, None)
        pay_dt = inv_dt + pd.to_timedelta(days_to_pay, unit="D")
        days_late = np.clip(days_to_pay - c.terms, 0, None)
        # write-offs among the long overdue (> 60 days late)
        long_overdue = days_late > 60
        wo = long_overdue & (
            rng.random(n_inv) < p.write_off_rate_long_overdue * c.write_off_propensity
        )
        rows.append(
            pd.DataFrame(
                {
                    "customer_id": c.customer_id,
                    "inv_dt": inv_dt,
                    "terms": int(c.terms),
                    "amount": np.round(amount, 2),
                    "disputed": disputed.astype(int),
                    "pay_dt": pay_dt,
                    "days_to_pay": days_to_pay,
                    "days_late": days_late,
                    "written_off": wo.astype(int),
                    "segment": c.segment,
                }
            )
        )
    inv = (
        pd.concat(rows, ignore_index=True)
        .sort_values(["inv_dt", "customer_id"])
        .reset_index(drop=True)
    )
    inv.insert(0, "invoice_id", [f"INV{i:07d}" for i in range(len(inv))])
    inv["due_dt"] = inv.inv_dt + pd.to_timedelta(inv.terms, unit="D")
    inv.loc[inv.written_off == 1, "pay_dt"] = pd.NaT
    inv["late"] = ((inv.days_late > 0) | (inv.written_off == 1)).astype(int)
    inv.loc[inv.written_off == 1, "days_late"] = 180  # censored at write-off horizon
    # credit notes: a later partial credit against ~3.7 % of invoices
    k = int(round(p.credit_note_rate * len(inv)))
    idx = rng.choice(len(inv), size=k, replace=False)
    credits = pd.DataFrame(
        {
            "credit_id": [f"CN{i:06d}" for i in range(k)],
            "invoice_id": inv.invoice_id.values[idx],
            "customer_id": inv.customer_id.values[idx],
            "credit_dt": inv.inv_dt.values[idx] + pd.to_timedelta(rng.integers(3, 45, k), unit="D"),
            "amount": -np.round(inv.amount.values[idx] * rng.uniform(0.05, 0.5, k), 2),
        }
    )
    cust = cust.set_index("customer_id")
    return inv, cust, credits


def as_exported(inv: pd.DataFrame, as_of, *, write_off_horizon: int = 180) -> pd.DataFrame:
    """The generated ledger as an accounts-receivable export taken on ``as_of`` would carry it.

    The generator knows every invoice's whole future; an export does not. Invoices raised after the
    day are absent, a payment made after it has not happened so its invoice is open, a write-off
    is known only once its horizon has passed, and the hidden segment and the derived outcome
    columns are not exported at all. This is what the operating cycle reads, one export a cycle.
    """
    as_of = pd.Timestamp(as_of)
    e = inv[inv.inv_dt <= as_of].copy()
    e.loc[e.pay_dt.notna() & (e.pay_dt > as_of), "pay_dt"] = pd.NaT
    unknown = (e.written_off == 1) & (
        e.due_dt + pd.to_timedelta(write_off_horizon, unit="D") > as_of
    )
    e.loc[unknown, "written_off"] = 0
    keep = [
        "invoice_id",
        "customer_id",
        "inv_dt",
        "due_dt",
        "terms",
        "amount",
        "disputed",
        "pay_dt",
        "written_off",
    ]
    return e[keep].reset_index(drop=True)


def calibration_report(inv: pd.DataFrame) -> dict:
    """Measure the ledger against the calibration targets in the module docstring."""
    paid = inv[inv.written_off == 0]
    out = {
        "invoices": int(len(inv)),
        "customers": int(inv.customer_id.nunique()),
        "late_rate": round(float(inv.late.mean()), 3),
        "target_late_rate": "0.20-0.30 (UK median company 20 %, mean 26 %; AU 27 %)",
        "written_off_share": round(float(inv.written_off.mean()), 4),
        "disputed_late_rate": round(float(inv[inv.disputed == 1].late.mean()), 3),
        "undisputed_late_rate": round(float(inv[inv.disputed == 0].late.mean()), 3),
        "target_dispute": "IBM 0.68 vs 0.26",
        "median_days_late_when_late": round(float(paid[paid.late == 1].days_late.median()), 1),
        "terms_shares": {
            int(k): round(float(v), 3) for k, v in inv.terms.value_counts(normalize=True).items()
        },
        "target_terms": "30: 0.87, 60: 0.11, 90: 0.02",
    }
    # size effect: late rate by amount decile
    dec = pd.qcut(inv.amount.rank(method="first"), 10, labels=False) + 1
    by_dec = inv.groupby(dec)["late"].mean()
    out["late_rate_decile1_vs_10"] = [
        round(float(by_dec.iloc[0]), 3),
        round(float(by_dec.iloc[-1]), 3),
    ]
    out["target_size_effect"] = "Oklahoma 0.094 -> 0.151 (x1.6)"
    # value concentration
    a = np.sort(inv.amount.values)[::-1]
    out["top1pct_value_share"] = round(float(a[: max(1, len(a) // 100)].sum() / a.sum()), 3)
    out["target_top1pct"] = "0.30-0.40"
    # persistence: split the horizon in halves per customer
    mid = inv.inv_dt.min() + (inv.inv_dt.max() - inv.inv_dt.min()) / 2
    g1 = inv[inv.inv_dt < mid].groupby("customer_id")["late"]
    g2 = inv[inv.inv_dt >= mid].groupby("customer_id")["late"]
    both = pd.concat(
        [g1.mean(), g2.mean(), g1.size(), g2.size()], axis=1, keys=["h1", "h2", "n1", "n2"]
    ).dropna()
    both = both[
        (both.n1 >= 15) & (both.n2 >= 15)
    ]  # the UK figure is per company with hundreds of invoices
    q = pd.qcut(both.h1.rank(method="first"), 4, labels=False)
    out["persistence_corr"] = round(float(both.h1.corr(both.h2)), 3)
    out["target_persistence"] = "UK 0.86, AU 0.87 (company level, consecutive periods)"
    out["persistence_customers"] = int(len(both))
    out["next_half_late_rate_by_prior_quartile"] = [
        round(float(v), 3) for v in both.groupby(q)["h2"].mean()
    ]
    out["target_quartiles"] = "UK next-period median % late: 3 / 13 / 27 / 53"
    out["segment_shares"] = {
        k: round(float(v), 3)
        for k, v in inv.drop_duplicates("customer_id").segment.value_counts(normalize=True).items()
    }
    return out


__all__ = [
    "LedgerParams",
    "as_exported",
    "generate_ledger",
    "calibration_report",
    "SEGMENT_BEHAVIOUR",
    "SEGMENT_SHARES",
]
