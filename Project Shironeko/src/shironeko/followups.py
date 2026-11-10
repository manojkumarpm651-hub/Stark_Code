"""The follow-ups a cycle writes beside its list (step 63; Methods 01, M-2 and M-8).

The list says which invoices to work first. Two things it does not say are worked out here, from
the list the cycle has just ranked, and written beside it as ``followups.csv``:

    a reminder before due   every invoice falling due between the cycle's date and the next cycle
                            -- a week, or as long as the last cycle came before this one, if that
                            was longer -- the likeliest to be paid late first, each to be reminded
                            the day before it falls due: the timing after which a regulator's
                            study found the share of customers paying a late fee fell by at least a
                            fifth (Methods 01, S-4). One already that close is reminded on the
                            cycle's date.
    the statutory sums      for every overdue invoice, what the Late Payment of Commercial Debts
                            (Interest) Act 1998 gives its supplier: the fixed sum of section 5A --
                            GBP 40, 70 or 100 by the size of the debt -- and interest from the day
                            after the due date to the cycle's date at 8 % over the Bank of
                            England's reference rate for the half-year in which interest began

Both are worked on what an invoice still owes, and both are contacts with its payer. So an invoice
the trial holds gets neither -- it is on the file, marked held, as it is on the list -- and nor
does an invoice in dispute. Nothing here is sent anywhere and nothing is decided: the team's own
systems send the reminders, and whether a sum is claimed -- it applies to a business contract under
UK law that sets no other remedy for late payment -- is the team's call. The sums are in pounds: a
ledger in another currency gets none, and one that names no currency has them worked out as pounds,
which the run report says. Every text cell is written so a spreadsheet cannot run it (R-19).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pandas as pd

from shironeko.delivery import FORMULA_START, safe_text

FILE = "followups.csv"
REMIND_WITHIN_DAYS = 7  # at the least: the list's own 'due this week'
REMIND_DAYS_BEFORE = 1
# Section 5A, as the Late Payment of Commercial Debts Regulations 2002 inserted it: the fixed sum by
# the size of the debt -- less than GBP 1,000; less than GBP 10,000; and GBP 10,000 or more.
FIXED_SUMS: tuple[tuple[float, float], ...] = ((1_000.0, 40.0), (10_000.0, 70.0), (math.inf, 100.0))
STATUTORY_MARGIN = 0.08  # over the reference rate
# Every change to Bank Rate since August 2018 -- the day each took effect and the rate from then --
# as the Bank of England's own record of them read on the date below.
BANK_RATE_CHANGES: tuple[tuple[str, float], ...] = (
    ("2018-08-02", 0.0075),
    ("2020-03-11", 0.0025),
    ("2020-03-19", 0.0010),
    ("2021-12-16", 0.0025),
    ("2022-02-03", 0.0050),
    ("2022-03-17", 0.0075),
    ("2022-05-05", 0.0100),
    ("2022-06-16", 0.0125),
    ("2022-08-04", 0.0175),
    ("2022-09-22", 0.0225),
    ("2022-11-03", 0.0300),
    ("2022-12-15", 0.0350),
    ("2023-02-02", 0.0400),
    ("2023-03-23", 0.0425),
    ("2023-05-11", 0.0450),
    ("2023-06-22", 0.0500),
    ("2023-08-03", 0.0525),
    ("2024-08-01", 0.0500),
    ("2024-11-07", 0.0475),
    ("2025-02-06", 0.0450),
    ("2025-05-08", 0.0425),
    ("2025-08-07", 0.0400),
    ("2025-12-18", 0.0375),
    ("2026-11-05", 0.0400),
)
REFERENCE_RATES_READ = "2026-11-07"
REFERENCE_RATES_SOURCE = (
    "the Bank of England's Bank Rate history, bankofengland.co.uk/boeapps/database/Bank-Rate.asp"
)


def _reference_rates() -> dict[str, float]:
    """The reference rate for interest that begins in each half-year: Bank Rate in force at the end
    of the day before the half-year began -- 31 December for January to June, 30 June for July to
    December. Only for a half-year that had begun when the changes were read, and that began after
    the first change read: any other has no rate, and its interest is left unworked, and says so."""
    first, read = pd.Timestamp(BANK_RATE_CHANGES[0][0]), pd.Timestamp(REFERENCE_RATES_READ)
    rates = {}
    for year in range(first.year, read.year + 1):
        for month in (1, 7):
            start = pd.Timestamp(year=year, month=month, day=1)
            if first < start <= read:
                eve = start - pd.Timedelta(1, unit="D")
                rates[str(start.date())] = [
                    r for d, r in BANK_RATE_CHANGES if pd.Timestamp(d) <= eve
                ][-1]
    return rates


REFERENCE_RATES: dict[str, float] = _reference_rates()

REMIND = "remind before due"
CLAIM = "overdue: statutory sum"
NO_CLAIM = "overdue: no sum worked out"
HELD = "held by the trial"
DISPUTED = "in dispute"
FOLLOW_UPS = (REMIND, CLAIM, NO_CLAIM, HELD, DISPUTED)
FOLLOWUP_COLUMNS = (
    "follow_up",
    "rank",
    "invoice_id",
    "customer_id",
    "amount",
    "outstanding",
    "due_dt",
    "days_to_due",
    "p_late",
    "remind_on",
    "days_overdue",
    "statutory_fixed_sum",
    "statutory_interest_rate",
    "statutory_interest",
    "statutory_total",
    "basis",
)
TEXT_COLUMNS = ("follow_up", "invoice_id", "customer_id", "due_dt", "remind_on", "basis")
TRIAL_BASIS = "the trial holds it: do not contact its payer about it until the trial has ended"
UNDER = "if the contract is a business one under UK law that sets no other remedy for late payment"
ACT = "the fixed sum of section 5A of the Late Payment of Commercial Debts (Interest) Act 1998"
DISPUTE_CLAIM = "in dispute: a sum is claimed on a debt that is owed, once the dispute is settled"


# ---------------------------------------------------------------------- the Act's sums
def fixed_sum(debt: float) -> float:
    """The fixed sum section 5A gives a supplier for one late debt of ``debt`` pounds."""
    return next(s for limit, s in FIXED_SUMS if debt < limit)


def reference_rate(interest_starts: Any) -> float | None:
    """The reference rate for interest that begins to run on ``interest_starts``: the one for its
    half-year, or None where that half-year is not tabulated."""
    t = pd.Timestamp(interest_starts)
    return REFERENCE_RATES.get(f"{t.year}-{1 if t.month <= 6 else 7:02d}-01")


def statutory_interest(debt: float, due: Any, as_of: Any) -> tuple[float | None, float | None]:
    """Interest on ``debt`` from the day after ``due`` to ``as_of``, and its rate a year: simple
    interest by the day, on a 365-day year, at 8 % over the reference rate for the half-year in
    which it began -- the rate stays that one however Bank Rate moves after. Nothing accrues on a
    debt not yet overdue; (None, None) where the half-year has no rate tabulated."""
    due, as_of = pd.Timestamp(due).normalize(), pd.Timestamp(as_of).normalize()
    ref = reference_rate(due + pd.Timedelta(1, unit="D"))
    if ref is None:
        return None, None
    rate = round(ref + STATUTORY_MARGIN, 4)
    days = int((as_of - due).days)
    return (round(debt * rate * days / 365.0, 2) if days > 0 else 0.0), rate


def in_pounds(currency: str | None) -> bool | None:
    """True for a ledger in pounds, False for one in another currency, None for one that names
    none -- whose sums are worked out as pounds, and say so."""
    if currency is None or not str(currency).strip() or str(currency).strip().lower() == "nan":
        return None
    return str(currency).strip().upper() == "GBP"


def assumption(currency: str | None) -> str:
    """What the follow-ups assumed, for the run report's own list of what the cycle assumed."""
    pounds = in_pounds(currency)
    if pounds is False:
        return (
            f"follow-ups: no statutory sums -- the ledger is in {str(currency).strip().upper()}, "
            "and the Act's sums are in pounds"
        )
    return (
        "follow-ups: the statutory sums are "
        + (
            "in pounds, as the ledger says,"
            if pounds
            else "worked out as pounds, the ledger naming no currency,"
        )
        + " on what each overdue invoice still owes, at 8 % over the Bank of England's reference "
        f"rate as read on {REFERENCE_RATES_READ}; they apply {UNDER}"
    )


# ---------------------------------------------------------------------- the follow-ups
def remind_within(as_of: Any, previous_as_of: Any | None) -> int:
    """How far ahead to remind: a week, or as long as the last cycle came before this one if that
    was longer -- so no invoice falls due between two cycles' reminders if the next is as late."""
    if previous_as_of is None:
        return REMIND_WITHIN_DAYS
    gap = int((pd.Timestamp(as_of).normalize() - pd.Timestamp(previous_as_of).normalize()).days)
    return max(REMIND_WITHIN_DAYS, gap)


def followups(
    worklist: pd.DataFrame,
    as_of: Any,
    *,
    currency: str | None = None,
    outstanding: Mapping[str, float] | None = None,
    disputed: Iterable[str] = (),
    within_days: int = REMIND_WITHIN_DAYS,
) -> pd.DataFrame:
    """The follow-ups for a ranked list on ``as_of``: the invoices falling due within
    ``within_days``, the likeliest to be paid late first, then every overdue invoice by its rank.

    ``currency`` is the ledger's one currency, or None if it names none; ``outstanding`` what each
    invoice still owes, by invoice id -- an invoice it does not name owes its amount; ``disputed``
    the ids of invoices in dispute. An invoice with no due date is on neither part."""
    as_of = pd.Timestamp(as_of).normalize()
    w = worklist.copy()
    w["due_dt"] = pd.to_datetime(w["due_dt"], errors="coerce")
    w["days_to_due"] = (w["due_dt"] - as_of).dt.days
    ids = w["invoice_id"].astype(str)
    owes = {str(k): float(v) for k, v in (outstanding or {}).items()}
    w["outstanding"] = [
        owes.get(i, float(a)) for i, a in zip(ids, pd.to_numeric(w["amount"]), strict=True)
    ]
    w["_held"] = w["arm"].astype(str).eq("hold") if "arm" in w.columns else False
    w["_disputed"] = ids.isin({str(x) for x in disputed})

    soon = w[w["days_to_due"].between(0, within_days)].sort_values(
        ["p_late", "rank"], ascending=[False, True]
    )
    late = w[w["days_to_due"] < 0].sort_values("rank")
    pounds = in_pounds(currency)
    rows = [_reminder(r, as_of, within_days) for _, r in soon.iterrows()]
    rows += [_overdue(r, as_of, pounds, currency) for _, r in late.iterrows()]
    out = pd.DataFrame(rows, columns=list(FOLLOWUP_COLUMNS))
    # whole days, blank where a row has none, rather than a float with a decimal point
    out["days_overdue"] = pd.to_numeric(out["days_overdue"]).astype("Int64")
    return out


def _row(r: pd.Series) -> dict[str, Any]:
    return {
        "rank": int(r["rank"]),
        "invoice_id": r["invoice_id"],
        "customer_id": r["customer_id"],
        "amount": float(r["amount"]),
        "outstanding": float(r["outstanding"]),
        "due_dt": r["due_dt"].date().isoformat(),
        "days_to_due": int(r["days_to_due"]),
        "p_late": float(r["p_late"]),
        "remind_on": None,
        "days_overdue": None,
        "statutory_fixed_sum": None,
        "statutory_interest_rate": None,
        "statutory_interest": None,
        "statutory_total": None,
    }


def _reminder(r: pd.Series, as_of: pd.Timestamp, within_days: int) -> dict[str, Any]:
    row = _row(r)
    if r["_held"]:
        return {**row, "follow_up": HELD, "basis": TRIAL_BASIS}
    if r["_disputed"]:
        return {
            **row,
            "follow_up": DISPUTED,
            "basis": "in dispute: settle the dispute before a reminder",
        }
    on = max(as_of, r["due_dt"] - pd.Timedelta(REMIND_DAYS_BEFORE, unit="D"))
    d = row["days_to_due"]
    when = "today" if d == 0 else "tomorrow" if d == 1 else f"in {d} days"
    return {
        **row,
        "follow_up": REMIND,
        "remind_on": on.date().isoformat(),
        "basis": f"falls due {when}, within the {within_days} days before the next cycle; the "
        f"likeliest to be paid late come first; reminded {REMIND_DAYS_BEFORE} day before it falls "
        "due, or on the cycle's date if that day has passed",
    }


def _overdue(
    r: pd.Series, as_of: pd.Timestamp, pounds: bool | None, currency: str | None
) -> dict[str, Any]:
    row = {**_row(r), "days_overdue": -int(r["days_to_due"])}
    debt = row["outstanding"]
    if r["_held"]:
        return {**row, "follow_up": HELD, "basis": TRIAL_BASIS}
    if r["_disputed"]:
        return {
            **row,
            "follow_up": DISPUTED,
            "basis": DISPUTE_CLAIM,
        }
    if pounds is False:
        code = str(currency).strip().upper()
        return {
            **row,
            "follow_up": NO_CLAIM,
            "basis": f"the ledger is in {code}: the Act's sums are in pounds",
        }
    if debt <= 0:
        return {**row, "follow_up": NO_CLAIM, "basis": "nothing is still owed on it"}
    fixed = fixed_sum(debt)
    interest, rate = statutory_interest(debt, r["due_dt"], as_of)
    as_pounds = "" if pounds else "; worked out as pounds: the ledger names no currency"
    if interest is None:
        return {
            **row,
            "follow_up": CLAIM,
            "statutory_fixed_sum": fixed,
            "statutory_total": fixed,
            "basis": f"{ACT}, claimable {UNDER}; its interest is not worked out: no reference "
            f"rate is tabulated for the half-year it began in{as_pounds}",
        }
    return {
        **row,
        "follow_up": CLAIM,
        "statutory_fixed_sum": fixed,
        "statutory_interest_rate": rate,
        "statutory_interest": interest,
        "statutory_total": round(fixed + interest, 2),
        "basis": f"{ACT}, and interest at {rate:.2%} a year -- 8 % over the reference rate for the "
        "half-year it began in -- on what it still owes, from the day after the due date to "
        f"{as_of.date()}; claimable {UNDER}{as_pounds}",
    }


def summary(fu: pd.DataFrame) -> dict[str, Any]:
    """What the follow-ups add up to, from their own rows: how many to remind, how many overdue
    with a sum and without, how many held by the trial or in dispute, and the sums, added."""
    kind = fu["follow_up"].astype(str)
    claims = fu[kind == CLAIM]
    interest = pd.to_numeric(claims["statutory_interest"], errors="coerce")
    return {
        "to_remind": int((kind == REMIND).sum()),
        "overdue_with_a_sum": int(len(claims)),
        "overdue_without_a_sum": int((kind == NO_CLAIM).sum()),
        "held_by_the_trial": int((kind == HELD).sum()),
        "in_dispute": int((kind == DISPUTED).sum()),
        "fixed_sums": round(
            float(pd.to_numeric(claims["statutory_fixed_sum"], errors="coerce").sum()), 2
        ),
        "interest": round(float(interest.fillna(0).sum()), 2),
        "interest_not_worked_out": int(interest.isna().sum()),
    }


# ---------------------------------------------------------------------- the file
def write_followups(fu: pd.DataFrame, out_dir: Path | str) -> Path:
    """The follow-ups as CSV beside the list, every text cell formula-safe (R-19)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    table = fu.copy()
    for c in TEXT_COLUMNS:
        table[c] = table[c].map(safe_text)
    path = out_dir / FILE
    table.to_csv(path, index=False, encoding="utf-8")
    return path


def read_followups(path: Path | str) -> pd.DataFrame | None:
    """The follow-ups as they were written, each text as it was before it was made safe -- or None
    where there is no file."""
    path = Path(path)
    if not path.exists():
        return None
    fu = pd.read_csv(
        path, dtype={c: str for c in TEXT_COLUMNS}, keep_default_na=False, na_values=[""]
    )
    for c in TEXT_COLUMNS:
        fu[c] = fu[c].map(
            lambda v: (
                v[1:] if isinstance(v, str) and v[:1] == "'" and v[1:2] in FORMULA_START else v
            )
        )
    return fu


__all__ = [
    "BANK_RATE_CHANGES",
    "CLAIM",
    "DISPUTED",
    "FILE",
    "FIXED_SUMS",
    "FOLLOWUP_COLUMNS",
    "FOLLOW_UPS",
    "HELD",
    "NO_CLAIM",
    "REFERENCE_RATES",
    "REFERENCE_RATES_READ",
    "REFERENCE_RATES_SOURCE",
    "REMIND",
    "REMIND_DAYS_BEFORE",
    "REMIND_WITHIN_DAYS",
    "STATUTORY_MARGIN",
    "assumption",
    "fixed_sum",
    "followups",
    "in_pounds",
    "read_followups",
    "reference_rate",
    "remind_within",
    "statutory_interest",
    "summary",
    "write_followups",
]
