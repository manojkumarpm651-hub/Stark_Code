# ruff: noqa: E501
"""The guards every path to the model passes through (component C-2).

Four checks stand between an export and a model. Each catches a way a file can mislead that no
schema check sees, because every row is valid on its own and only the file as a whole is wrong:

  bound_terms                 terms no contract could carry lose their due date
  drop_payment_selected_head  a payment extract's head, present only because it was paid late
  maturity_days               how long after the due date an outcome is safely observable
  mask_immature               unlabel the invoices whose outcome window had not closed

Three of them lived in the ledger evaluator until the design stage moved them here (decision D-8),
so that the evaluator and the operating cycle run one implementation of each rather than two that
could drift apart. ``guard`` runs all four in their fixed order: terms first, because the label
depends on the due date; then the selected head, before anything is split; then maturity, which a
late-paying head would otherwise stretch.

A guard that fires reports what it removed or unlabelled. None of them stops a run.

    from shironeko.data.guards import guard
    frame, report = guard(frame, as_of=as_of)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from shironeko.data.ledger_schema import WRITE_OFF_HORIZON_DAYS

# The longest terms a real contract carries, in days. Feasibility 02 found the shortest agreed
# terms in Los Angeles's systems at zero and the longest well under this; a figure beyond it is a
# keying error or a date in the wrong field, and a label measured against it means nothing.
TERMS_BOUNDS = (0, 180)


def _r(x: Any, n: int = 4) -> Any:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return None
    return round(float(x), n) if isinstance(x, (int, float, np.floating)) else x


def _observation_end(frame: pd.DataFrame) -> pd.Timestamp:
    """The day the extract was taken, as far as the file can tell: its latest date of any kind."""
    return pd.to_datetime(pd.Series([frame.pay_dt.max(), frame.inv_dt.max()])).max()


def bound_terms(
    frame: pd.DataFrame,
    lo: int = TERMS_BOUNDS[0],
    hi: int = TERMS_BOUNDS[1],
    *,
    net_terms_default: float | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Take the due date away from terms no contract could carry.

    Terms of minus five days or four thousand are not terms; they are a date keyed into the wrong
    field. Lateness measured against them is a fact about the typo. Such a row's due date is
    re-derived from the default the team declared, if it declared one, and otherwise removed --
    the invoice stays in its payer's history and exposure, and only its label goes.
    """
    terms = (frame.due_dt - frame.inv_dt).dt.days.astype(float)
    bad = terms.notna() & ((terms < lo) | (terms > hi))
    out = frame.copy()
    note: dict[str, Any] = {
        "bounds_days": [lo, hi],
        "rows_out_of_bounds": int(bad.sum()),
        "shortest": _r(float(terms[bad].min())) if bad.any() else None,
        "longest": _r(float(terms[bad].max())) if bad.any() else None,
    }
    if not bad.any():
        note["verdict"] = "every term is one a contract could carry"
        return out, note
    if net_terms_default is not None:
        out.loc[bad, "terms"] = float(net_terms_default)
        out.loc[bad, "due_dt"] = out.loc[bad, "inv_dt"] + pd.to_timedelta(
            float(net_terms_default), unit="D"
        )
        settled = bad & out.pay_dt.notna()
        out.loc[settled, "days_late"] = (
            (out.loc[settled, "pay_dt"] - out.loc[settled, "due_dt"])
            .dt.days.clip(lower=0)
            .astype(float)
        )
        out.loc[settled, "late"] = (
            (out.loc[settled, "days_late"] > 0) | (out.loc[settled, "written_off"] == 1)
        ).astype(float)
        note["treatment"] = (
            f"due date re-derived from the declared default of {net_terms_default:g} days"
        )
    else:
        out.loc[bad, ["terms", "days_late", "late"]] = np.nan
        out.loc[bad, "due_dt"] = pd.NaT
        note["treatment"] = (
            "due date removed and the invoice left unlabelled; it stays in its payer's history and exposure"
        )
    if "due_source" in out.columns:
        out.loc[bad, "due_source"] = "terms out of bounds"
    note["verdict"] = (
        f"{int(bad.sum()):,} invoices carried terms outside {lo} to {hi} days, which no contract "
        "says; " + note["treatment"]
    )
    return out, note


def drop_payment_selected_head(
    frame: pd.DataFrame,
    *,
    min_share: float = 0.005,
    min_head_rate: float = 0.5,
    odds_ratio: float = 3.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Remove the invoices a payment extract contains only because they were paid late.

    The mirror of mask_immature, and the defect that cost the 15 October finding. An export of
    *payments made* in a period, rather than of invoices issued in it, contains an old invoice
    only if it was settled inside the window -- so the older it is, the later it must have been
    paid. On Oklahoma's FY2019 file every invoice issued from 2017 Q3 to 2018 Q1 is late, a rate
    of exactly 1.000, and a model fitted with that head learns that an early position in the file
    means lateness. That alone took the published feature set from 0.746 to 0.485.

    Removed rather than unlabelled, unlike the tail. An immature invoice is a real invoice whose
    outcome is not yet known; a head invoice is present *because* of its outcome, so keeping it
    as history would bias its payer's record toward the late payments that happened to survive
    the window.

    The rule is deliberately conservative, because an invoice-complete ledger also has invoices
    issued before its first settlement -- the first month's, paid a few weeks later -- and those
    are not selected. It fires only when the head is a material share of the file *and* far
    later-paying than the rest. IBM's sample has 28 such invoices at an ordinary rate and is left
    alone; the FY2019 file has 55,397 at 0.640 against 0.213 and is not.

    "Far later-paying" is an odds ratio, not a rate ratio. The first version asked for the head's
    late rate to be twice the rest's, which cannot happen on a ledger that already pays late on
    average: Fulton County's base rate is 0.58, so even a head that was entirely late could reach
    only 1.7 times it, and its real head -- 4,576 invoices at 0.912 -- went undetected on the first
    new ledger the rule ever met (Feasibility 02, 19 October). Odds do not saturate: Fulton's head
    has 7.5 times the odds of the rest and Oklahoma's 6.6, while IBM's first invoices have 1.6.
    """
    settled = frame.pay_dt.notna()
    if not settled.any():
        return frame, {"dropped": False, "verdict": "no settlements, so no selection to test"}
    first = frame.loc[settled, "pay_dt"].min()
    head = (frame.inv_dt < first) & frame.late.notna()
    body = (~head) & frame.late.notna()
    share = float(head.mean())
    hr = float(frame.loc[head, "late"].mean()) if head.any() else 0.0
    br = float(frame.loc[body, "late"].mean()) if body.any() else 0.0

    def odds(p: float) -> float:
        return p / max(1.0 - p, 1e-9)

    fires = share >= min_share and hr >= min_head_rate and odds(hr) >= odds_ratio * odds(br)
    note = {
        "first_settlement": str(pd.Timestamp(first).date()),
        "head_rows": int(head.sum()),
        "head_share": _r(share),
        "head_late_rate": _r(hr),
        "body_late_rate": _r(br),
        "head_odds_ratio": _r(odds(hr) / max(odds(br), 1e-9)),
        "rule": f"head at least {min_share:.1%} of rows, late rate at least {min_head_rate:.0%} "
        f"and odds of lateness at least {odds_ratio:g} times the rest's",
        "dropped": bool(fires),
        "verdict": (
            "this looks like a payment extract, not an invoice ledger -- the invoices issued "
            "before its first settlement are there because they were paid late, and are removed"
            if fires
            else "no payment-date selection detected at the head of the file"
        ),
    }
    if not fires:
        return frame, note
    return frame[~(frame.inv_dt < first)].copy(), note


def _km_quantile(durations: np.ndarray, observed: np.ndarray, q: float) -> float:
    """The time by which a share ``q`` of events has happened, by Kaplan-Meier; inf if never."""
    import warnings

    from lifelines import KaplanMeierFitter

    kmf = KaplanMeierFitter().fit(durations, event_observed=observed)
    with warnings.catch_warnings():
        # lifelines reads the percentile off the step function and says so; at whole days that
        # is exact enough, and the warning would print on every cycle
        warnings.simplefilter("ignore")
        return float(kmf.percentile(1.0 - q))


def maturity_days(
    frame: pd.DataFrame,
    cap: int = WRITE_OFF_HORIZON_DAYS,
    *,
    as_of: pd.Timestamp | None = None,
) -> tuple[int, str]:
    """How long after its due date an invoice's outcome is safely observable, from the data.

    Derived rather than assumed: the 95th percentile of days late among late invoices is how long
    one must wait for nearly every late payment to have appeared, floored at 30 days and capped at
    the write-off horizon.

    Estimated by Kaplan-Meier (flaw FL-7). The first version took the percentile over the
    invoices that had settled, and on a young book only the quick late payers have settled -- the
    slow ones are still open, so the percentile came out short exactly where it mattered. An
    overdue invoice that is still open now counts as censored at its current age: it has been
    late at least that long. When the curve does not reach 95 % within the history, the cap
    applies. When nothing is censored Kaplan-Meier is the empirical distribution, and the
    interpolated percentile the published figures were computed with is kept, so they do not move.
    """
    late = frame.loc[frame.late == 1, "days_late"].dropna()
    end = pd.Timestamp(as_of) if as_of is not None else _observation_end(frame)
    still_open = (
        frame.pay_dt.isna() & frame.late.isna() & frame.due_dt.notna() & (frame.due_dt < end)
    )
    age = (end - frame.loc[still_open, "due_dt"]).dt.days.astype(float)
    written_off = (
        frame.written_off == 1
        if "written_off" in frame.columns
        else pd.Series(False, index=frame.index)
    )
    n = len(late) + len(age)
    if n < 50:
        return cap, f"too few late invoices to estimate; using the write-off horizon of {cap} days"
    censored = int(len(age) + (written_off & (frame.late == 1)).sum())
    if not censored:
        q95 = float(late.quantile(0.95))
        method = "the 95th percentile of days late on this book"
    else:
        # a write-off never settles: it is censored at the horizon it was written off at
        settled_late = frame.loc[(frame.late == 1) & ~written_off, "days_late"].dropna()
        wo_late = frame.loc[(frame.late == 1) & written_off, "days_late"].dropna()
        durations = np.concatenate([settled_late, wo_late, age]).astype(float)
        observed = np.concatenate(
            [np.ones(len(settled_late)), np.zeros(len(wo_late)), np.zeros(len(age))]
        ).astype(bool)
        q95 = _km_quantile(durations, observed, 0.95)
        method = (
            f"the 95th percentile of days late by Kaplan-Meier, counting {censored:,} overdue "
            "invoices still open or written off as censored"
        )
    if not np.isfinite(q95):
        return cap, f"{method} is not reached within the history; using the cap of {cap} days"
    q = int(min(cap, max(30, round(q95))))
    return q, f"{method} ({q} days), capped at {cap}"


def mask_immature(
    frame: pd.DataFrame, days: int, *, as_of: pd.Timestamp | None = None
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Unlabel invoices whose outcome window has not closed by the end of the extract.

    This is not tidying, it is the difference between a label and an artefact. A settled-only
    export ends on the day it was taken, so an invoice issued near the end that *would* have
    paid late is simply absent -- it had not been paid yet. Splitting by invoice date puts that
    censored tail in the test set, where it looks like a collapse in the late rate and makes any
    model appear to fail. On Oklahoma the final month of the extract carries 34,472 invoices and
    a late rate of exactly zero, which is impossible and entirely an artefact of when the file
    was cut.

    Unlabelled rather than removed, which matters and cost a wrong answer to find. Those
    invoices were issued and they are part of their payer's history and open exposure; it is
    only their outcome that is unobservable. Deleting the rows truncates every history feature
    for the payers who appear in the tail. Setting ``late`` to null keeps them in the feature
    build and out of the label, which is the same treatment open invoices already get.
    """
    obs_end = pd.Timestamp(as_of) if as_of is not None else _observation_end(frame)
    immature = (frame.due_dt + pd.to_timedelta(days, unit="D") > obs_end) & frame.late.notna()
    out = frame.copy()
    rate_immature = _r(out.loc[immature, "late"].mean()) if immature.any() else None
    out.loc[immature, "late"] = np.nan
    note = {
        "observation_end": str(pd.Timestamp(obs_end).date()),
        "maturity_days": days,
        "rows_unlabelled": int(immature.sum()),
        "late_rate_unlabelled": rate_immature,
        "late_rate_remaining": _r(out.loc[out.late.notna(), "late"].mean()),
        "kept_in_feature_build": True,
        "why": "their outcome window had not closed when the extract was taken, so a late "
        "payment would not yet appear in the file. They still count toward their payer's "
        "history and open exposure",
    }
    return out, note


def as_of_view(
    frame: pd.DataFrame, as_of: pd.Timestamp, *, write_off_horizon: int = WRITE_OFF_HORIZON_DAYS
) -> pd.DataFrame:
    """The canonical ledger as an export taken on ``as_of`` would have carried it.

    Invoices raised after the day are absent. A payment made after it had not happened, so its
    invoice was open. A write-off was known only once its horizon had passed. A cycle run with an
    as-of date earlier than its export's sees exactly this, so nothing it decides reads the future.
    """
    as_of = pd.Timestamp(as_of)
    out = frame[frame.inv_dt <= as_of].copy()
    later = out.pay_dt.notna() & (out.pay_dt > as_of)
    out.loc[later, "pay_dt"] = pd.NaT
    if "written_off" in out.columns:
        unknown = (out.written_off == 1) & (
            out.due_dt + pd.to_timedelta(write_off_horizon, unit="D") > as_of
        )
        out.loc[unknown, "written_off"] = 0
        open_ = out.pay_dt.isna() & (out.written_off == 0)
    else:
        open_ = out.pay_dt.isna()
    out.loc[open_, ["days_late", "late"]] = np.nan
    return out


def matured_outcomes(frame: pd.DataFrame, as_of: pd.Timestamp, days: int) -> pd.DataFrame:
    """Every invoice whose outcome is known by ``as_of``, with that outcome.

    The one definition of a known outcome that the cycle trains, monitors, recalibrates and joins
    past lists on. An invoice's outcome is known once it is ``days`` past its due date -- the
    book's own maturity horizon -- and not before, even if it has already been paid on time:
    taking outcomes as they arrive would over-represent the quick payers in every recent cohort,
    which is the bias the model's recalibrate() warns about. Past the horizon, an invoice still
    unpaid is late; that it has not paid is itself the outcome.
    """
    as_of = pd.Timestamp(as_of)
    due = frame.due_dt
    known = due.notna() & (due + pd.to_timedelta(days, unit="D") <= as_of)
    paid = frame.pay_dt.notna() & (frame.pay_dt <= as_of)
    out = frame.loc[known].copy()
    p = paid[known]
    settled_days = (out.pay_dt - out.due_dt).dt.days.clip(lower=0).astype(float)
    open_days = (as_of - out.due_dt).dt.days.astype(float)
    wo = out.written_off == 1 if "written_off" in out.columns else pd.Series(False, index=out.index)
    out["days_late"] = np.where(p & ~wo, settled_days, open_days)
    out["late"] = ((~p) | wo | (settled_days > 0)).astype(float)
    return out


@dataclass
class GuardReport:
    """What the guards found and did, in the order they ran."""

    rows_in: int = 0
    rows_out: int = 0
    maturity_days: int | None = None
    maturity_why: str = ""
    steps: list[dict[str, Any]] = field(default_factory=list)

    def step(self, name: str) -> dict[str, Any]:
        return next(s for s in self.steps if s["step"] == name)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rows_in": self.rows_in,
            "rows_out": self.rows_out,
            "order": [s["step"] for s in self.steps],
            "maturity_days": self.maturity_days,
            "maturity_why": self.maturity_why,
            "steps": self.steps,
        }

    def summary_lines(self) -> list[str]:
        out = [f"guards: {self.rows_out:,} of {self.rows_in:,} rows kept"]
        for s in self.steps:
            out.append(f"  {s['step']}: {s.get('verdict', '')}".rstrip())
        return out


GUARD_ORDER = ("terms", "payment_selection", "maturity")


def guard(
    frame: pd.DataFrame,
    *,
    as_of: pd.Timestamp | None = None,
    net_terms_default: float | None = None,
    maturity: int | None = None,
) -> tuple[pd.DataFrame, GuardReport]:
    """Run the four guards in their fixed order and return one report.

    ``maturity`` overrides the horizon the book's own settlement lag gives, for a reader who
    knows better and says so; the report records which it was.
    """
    rep = GuardReport(rows_in=len(frame))
    out, note = bound_terms(frame, net_terms_default=net_terms_default)
    rep.steps.append({"step": "terms", **note})
    out, note = drop_payment_selected_head(out)
    rep.steps.append({"step": "payment_selection", **note})
    if maturity is not None:
        days, why = int(maturity), "declared by the team"
    else:
        days, why = maturity_days(out, as_of=as_of)
    out, note = mask_immature(out, days, as_of=as_of)
    rep.steps.append({"step": "maturity", **note, "chosen_because": why, "verdict": why})
    rep.maturity_days, rep.maturity_why = days, why
    rep.rows_out = len(out)
    return out, rep


__all__ = [
    "GUARD_ORDER",
    "GuardReport",
    "TERMS_BOUNDS",
    "as_of_view",
    "bound_terms",
    "drop_payment_selected_head",
    "guard",
    "mask_immature",
    "matured_outcomes",
    "maturity_days",
]
