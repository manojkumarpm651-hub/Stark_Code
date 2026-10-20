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

# settled invoices a payer needs before its score is treated as a prediction rather than a prior
MIN_HISTORY = 3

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


def build_worklist(
    open_inv: pd.DataFrame,
    model: LatePaymentModel,
    as_of: pd.Timestamp,
    giant_quantile: float = 0.99,
    rank_by: str = DEFAULT_ORDERING,
) -> pd.DataFrame:
    """Rank open invoices as of ``as_of``.

    ``open_inv`` must carry the ledger features. Returns one row per invoice with rank,
    status, scores, segment, action and reason; giants (amount above ``giant_quantile`` of
    open amounts) come first by amount, then the rest by ``rank_by``.

    ``rank_by`` selects the objective: ``expected_late_value`` reaches the money and
    ``probability`` reaches the problems. See ORDERINGS for what each costs the other.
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
    w["segment"] = w.apply(segment_of, axis=1)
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
    cut = w.amount.quantile(giant_quantile) if len(w) > 20 else np.inf
    w["giant"] = w.amount >= cut
    w["ranked_by"] = rank_by
    key = ORDERINGS[rank_by]["by"]
    w = w.sort_values(["giant", "amount", key], ascending=[False, False, False])
    # within non-giants, order by whichever objective was chosen
    non = w[~w.giant].sort_values([key], ascending=False)
    w = pd.concat([w[w.giant], non])
    w.insert(0, "rank", np.arange(1, len(w) + 1))
    cols = [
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
        "reason",
    ]
    return w[cols].reset_index(drop=True)


__all__ = ["build_worklist", "segment_of", "SEGMENT_ACTIONS", "MIN_HISTORY"]
