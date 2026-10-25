# ruff: noqa: E501
"""The collections work list (Milestone 3).

Turns scores into an ordered list a collections team can work top-down. Design follows the
evidence: giants by amount (a few huge invoices hold most of the value; Behaviour 01, C-10),
everything else by expected late value (probability x amount), with the payer's behavioural
segment and the action that fits it (Behaviour 01, Section 4) and the model's reason.

One row of a work list is not like another, and Audit 02 (F-2) measured how much. A payer with
fewer than ``MIN_HISTORY`` settled invoices has no history for the history features to read, so
its score is closer to a prior than to a prediction: on real data the model scores 0.775 AUC on
payers it has never seen against 0.826 on payers it knows. The ``basis`` column says which kind
of number each row carries, so a collections team is never handed one figure covering two
populations, and a payer below the threshold routes to a credit-control rule rather than to a
prediction it cannot support.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from shironeko.models.late_payment import LatePaymentModel

# The two objectives a collections list can be ranked on, and they are not the same list.
# Measured cross-year on real invoices at a fifth of the list (phase A4, reports/b2b7/studies/cost.json),
# a year after training and recalibrated:
#
#                              late value reached   late invoices found   precision
#   expected_late_value              0.890                 0.285            0.183
#   probability                      0.500                 0.430            0.276
#   amount (the heuristic)           0.874                 0.239            0.153
#
# Neither dominates. Ordering by expected late value reaches the money; ordering by probability
# reaches the problems, nearly twice as many of them, and is half again as precise. Thirty-nine
# points of value against fourteen of invoices is a trade, not an improvement, and which side of
# it to take is a question about what a collections team is for -- which is why the default is
# recorded in reports/b2b7/studies/ranking.json with its evidence rather than left implicit here.
ORDERINGS = {
    "expected_late_value": {
        "by": "expected_late_value",
        "reaches": "the money: the invoices carrying the most late value",
        "use_when": "the aim is working capital, and a collector's time is not the binding cost",
    },
    "probability": {
        "by": "p_late",
        "reaches": "the problems: the most invoices that will actually go late",
        "use_when": "the aim is collector time or resolving disputes, which phase A4 found is the framing that pays",
    },
}
DEFAULT_ORDERING = "expected_late_value"
# The product's ordering (decision D-2). The research figures already in print were computed on
# DEFAULT_ORDERING, which stays as it is; the operating cycle ranks on this. Phase A4 found the
# product pays as collector time, and the ranking study's own switching condition says that
# buyer is served by reaching the problems rather than the money.
PRODUCT_ORDERING = "probability"

# settled invoices a payer needs before its score is treated as a prediction rather than a prior
MIN_HISTORY = 3

# The output contract: every list the tool writes has exactly these columns, in this order.
OUTPUT_COLUMNS = (
    "rank",
    "invoice_id",
    "customer_id",
    "amount",
    "due_dt",
    "days_to_due",
    "status",
    "p_late",
    "expected_days_late",
    "expected_late_value",
    "segment",
    "giant",
    "basis",
    "ranked_by",
    "payer_history_n",
    "known_payer",
    "action",
    "credit_action",
    "reason",
)

# What the credit fields make available (R-17). A held or blocked account is marked rather than
# escalated: holding the next order is the escalation, and it has already happened.
CREDIT_ACTIONS = {
    "on hold": "on hold -- confirm the hold is still wanted before chasing",
    "over limit": "over limit -- hold the next order until this is paid",
}
CREDIT_FIELDS = ("credit_limit", "credit_hold", "order_block")

SEGMENT_ACTIONS = {
    "new customer": "No history yet: standard reminder at due date; set a credit limit until three invoices have settled.",
    "reliable": "Do nothing unless the score is high; a late invoice here usually means a lost or disputed invoice, so check it was received.",
    "occasional": "Reminder timed to land before the customer's payment run; confirm PO number and invoice accuracy.",
    "chronic, consistent lag": "Expect payment at terms plus the habitual lag; chase on that day, not before. Commercial fix: shorter terms or interest actually charged.",
    "chronic, erratic": "Highest non-payment risk: chase early, escalate at due date, review credit limit and consider deposits.",
    "worsening": "Trend is the signal: treat as early warning of distress; call before due date and review exposure.",
}


def segment_of(row: pd.Series) -> str:
    if pd.isna(row.h_n) or row.h_n < MIN_HISTORY:
        return "new customer"
    if not pd.isna(row.trend_late) and row.trend_late > 0.15 and row.h_late_rate >= 0.15:
        return "worsening"
    if row.h_late_rate < 0.15:
        return "reliable"
    if row.h_late_rate < 0.5:
        return "occasional"
    return (
        "chronic, consistent lag"
        if (not pd.isna(row.h_dbt_std) and row.h_dbt_std <= 8)
        else "chronic, erratic"
    )


def segments(frame: pd.DataFrame) -> np.ndarray:
    """segment_of for every row at once: the same rules, in the same order, as whole columns.

    segment_of is the definition and stays the reference; this is the form build_worklist uses,
    because applying a function row by row cost a quarter of a second per 4,000 invoices and a
    test holds the two to identical output.
    """
    h_n = frame.h_n.to_numpy(float)
    rate = frame.h_late_rate.to_numpy(float)
    trend = frame.trend_late.to_numpy(float)
    std = frame.h_dbt_std.to_numpy(float)
    return np.select(
        [
            np.isnan(h_n) | (h_n < MIN_HISTORY),
            ~np.isnan(trend) & (trend > 0.15) & (rate >= 0.15),
            rate < 0.15,
            rate < 0.5,
            ~np.isnan(std) & (std <= 8),
        ],
        ["new customer", "worsening", "reliable", "occasional", "chronic, consistent lag"],
        default="chronic, erratic",
    )


def credit_actions(frame: pd.DataFrame) -> np.ndarray:
    """credit_action for every row at once, held to identical output by a test."""
    n = len(frame)
    held = np.zeros(n, dtype=bool)
    for col in ("credit_hold", "order_block"):
        if col in frame.columns:
            held |= frame[col].map(_flag).to_numpy(dtype=bool)
    limit = (
        frame.credit_limit.to_numpy(float)
        if "credit_limit" in frame.columns
        else np.full(n, np.nan)
    )
    exposure = frame.payer_exposure.to_numpy(float)
    over = ~np.isnan(limit) & (exposure > limit)
    return np.where(
        held, CREDIT_ACTIONS["on hold"], np.where(over, CREDIT_ACTIONS["over limit"], "")
    ).astype(object)


def _flag(v) -> bool:
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    return bool(v) if v is not None and not pd.isna(v) else False


def credit_action(row: pd.Series) -> str:
    """The action the credit fields make available for this row's payer; empty when there is none.

    Reads ``credit_hold``, ``order_block``, ``credit_limit`` and the payer's open exposure, which
    build_worklist adds as ``payer_exposure``. Any of them may be absent.
    """
    if _flag(row.get("credit_hold")) or _flag(row.get("order_block")):
        return CREDIT_ACTIONS["on hold"]
    limit, exposure = row.get("credit_limit"), row.get("payer_exposure")
    if limit is not None and not pd.isna(limit) and exposure is not None and exposure > limit:
        return CREDIT_ACTIONS["over limit"]
    return ""


def build_worklist(
    open_inv: pd.DataFrame,
    model: LatePaymentModel,
    as_of: pd.Timestamp,
    giant_quantile: float = 0.99,
    rank_by: str = DEFAULT_ORDERING,
) -> pd.DataFrame:
    """Rank open invoices as of ``as_of``.

    ``open_inv`` must carry the ledger features. Returns one row per invoice with rank,
    status, scores, segment, action and reason. Giants are the invoices above
    ``giant_quantile`` of open amounts. Under the research ordering they come first by amount,
    then the rest by ``rank_by``; under the product's ordering the list is ranked by probability
    alone and giants keep their flag, to be listed in a section of their own (flaw FL-8).

    ``rank_by`` selects the objective: ``expected_late_value`` reaches the money and
    ``probability`` reaches the problems. See ORDERINGS for what each costs the other.

    Where the ledger carries an outstanding balance (``open_amount``), exposure, the
    credit-limit check and the giant flag use it, so a part-paid invoice counts at what is still
    owed (FL-9). Where it carries credit fields, ``credit_action`` says what they make available.
    """
    if rank_by not in ORDERINGS:
        raise ValueError(f"rank_by must be one of {sorted(ORDERINGS)}, got {rank_by!r}")
    w = open_inv.copy()
    w["p_late"] = model.predict_proba(w)
    w["expected_days_late"] = model.predict_days_late(w)
    w["expected_late_value"] = w.p_late * w.amount
    w["days_to_due"] = (w.due_dt - as_of).dt.days
    w["status"] = np.where(
        w.days_to_due < 0, "overdue", np.where(w.days_to_due <= 7, "due this week", "not yet due")
    )
    # an invoice whose terms no contract could carry has had its due date removed (C-2)
    w.loc[w.due_dt.isna(), "status"] = "no due date"
    w["segment"] = segments(w)
    w["action"] = w.segment.map(SEGMENT_ACTIONS)
    w["reason"] = model.explain(w)
    # what kind of number this row's score is (Audit 02, F-2)
    w["payer_history_n"] = w.h_n.fillna(0).astype(int)
    w["known_payer"] = w.payer_history_n >= MIN_HISTORY
    w["basis"] = np.where(
        w.known_payer,
        "prediction",
        f"prior: fewer than {MIN_HISTORY} settled invoices",
    )
    owed = w.open_amount if "open_amount" in w.columns else w.amount
    w["payer_exposure"] = owed.groupby(w.customer_id).transform("sum")
    has_credit = any(c in w.columns for c in CREDIT_FIELDS)
    w["credit_action"] = credit_actions(w) if has_credit and len(w) else ""
    cut = owed.quantile(giant_quantile) if len(w) > 20 else np.inf
    w["giant"] = owed >= cut
    w["ranked_by"] = rank_by
    key = ORDERINGS[rank_by]["by"]
    if rank_by == PRODUCT_ORDERING:
        # FL-8: putting the largest invoices first pushed down the very invoices a collector-time
        # list exists to reach. The product ranks on probability alone; giants keep their flag.
        w = w.sort_values([key], ascending=False, kind="stable")
    else:
        w = w.sort_values(["giant", "amount", key], ascending=[False, False, False])
        # within non-giants, order by whichever objective was chosen
        non = w[~w.giant].sort_values([key], ascending=False)
        w = pd.concat([w[w.giant], non])
    w.insert(0, "rank", np.arange(1, len(w) + 1))
    return w[list(OUTPUT_COLUMNS)].reset_index(drop=True)


__all__ = [
    "build_worklist",
    "credit_action",
    "credit_actions",
    "segment_of",
    "segments",
    "CREDIT_ACTIONS",
    "CREDIT_FIELDS",
    "DEFAULT_ORDERING",
    "MIN_HISTORY",
    "ORDERINGS",
    "OUTPUT_COLUMNS",
    "PRODUCT_ORDERING",
    "SEGMENT_ACTIONS",
]
