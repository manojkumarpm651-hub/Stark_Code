# ruff: noqa: E501
"""Phase A6, step 11: which objective the work list is ranked on, and why that is a choice.

Phase A4 measured something the project had not noticed it was assuming. The work list ranks by
expected late value -- probability times amount -- and that is one of at least two defensible
objectives. A year after training, at a fifth of the list, on real invoices:

    expected late value   reaches 0.890 of late value and finds 0.285 of late invoices
    probability alone     reaches 0.500 of late value and finds 0.430 of late invoices
    largest first         reaches 0.874 of late value and finds 0.239 of late invoices

Neither of the model's two orderings dominates the other. Thirty-nine points of value against
fourteen points of invoices is a trade, and which side to take is a question about what a
collections team is for rather than one a model can answer. The project had been answering it
by default, in a sort key, without the trade ever being stated.

This records the trade and the default, both read from phase A4's measurements so neither can
drift from them. The decision is argued rather than asserted, because the argument is the part
that would have to change if the commercial framing changed.

Writes reports/b2b7/studies/ranking.json.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_ranking.py"
"""

from __future__ import annotations

import json
import time
from datetime import date

import numpy as np
from shironeko.models.worklist import DEFAULT_ORDERING, ORDERINGS
from shironeko.paths import REPORTS
from shironeko.runs import record

OUT = REPORTS / "b2b7"
DEPTH = 0.20
LABELS = {
    "model": "expected_late_value",
    "model_p": "probability",
    "amount": "largest_first",
    "random": "random",
}


def at_depth(curve: dict, name: str, field: str, depth: float) -> float:
    i = min(range(len(curve["x"])), key=lambda j: abs(curve["x"][j] - depth))
    return float(curve[name][field][i])


def measured_trade() -> dict:
    """The cross-year trade between the orderings, averaged over phase A4's year pairs.

    Cross-year and recalibrated, because that is the state a deployed list is in for most of its
    life: a model is a year old most of the time, and Runbook 01 requires the calibrator refit
    that phase A4 showed the edge depends on.
    """
    cost = json.loads((OUT / "studies" / "cost.json").read_text(encoding="utf-8"))
    cells = [
        c for c in cost["measurement"]["cells"] if c["age"] == 1 and "recalibrated_curves" in c
    ]
    if not cells:
        raise SystemExit("cost.json has no recalibrated cross-year curves; run b2b7_cost.py first")
    out = {}
    for key, label in LABELS.items():
        out[label] = {
            field: round(
                float(
                    np.mean([at_depth(c["recalibrated_curves"], key, field, DEPTH) for c in cells])
                ),
                4,
            )
            for field in ("capture", "recall", "precision")
        }
    return {
        "depth": DEPTH,
        "condition": "a year after training, recalibrated, mean over the year pairs phase A4 measured",
        "n_year_pairs": len(cells),
        "by_ordering": out,
        "source": "reports/b2b7/studies/cost.json",
    }


def main() -> None:
    t0 = time.time()
    trade = measured_trade()
    by = trade["by_ordering"]
    elv, prob, amt = by["expected_late_value"], by["probability"], by["largest_first"]

    value_cost = round(elv["capture"] - prob["capture"], 4)
    invoice_gain = round(prob["recall"] - elv["recall"], 4)

    cost = json.loads((OUT / "studies" / "cost.json").read_text(encoding="utf-8"))
    g2 = cost["gate_g2"]

    doc = {
        "generated": str(date.today()),
        "what": "Which objective the collections work list is ranked on, the trade between the alternatives, and why the default is the default.",
        "orderings_available": ORDERINGS,
        "default": DEFAULT_ORDERING,
        "trade": trade,
        "the_trade_in_one_line": (
            f"ranking by probability instead of expected late value costs {value_cost:.1%} of the "
            f"late value reached and gains {invoice_gain:.1%} of the late invoices found, at a "
            f"fifth of the list, a year after training"
        ),
        "neither_dominates": elv["capture"] > prob["capture"] and prob["recall"] > elv["recall"],
        "both_beat_the_heuristic_on_their_own_objective": {
            "expected_late_value_on_value": round(elv["capture"] - amt["capture"], 4),
            "probability_on_invoices": round(prob["recall"] - amt["recall"], 4),
        },
        "decision": {
            "default_is": DEFAULT_ORDERING,
            "why": (
                "it is what every published figure in this project was computed on, and changing "
                "the default would silently re-scope results that are already in print. The "
                "alternative is now available and documented rather than absent, which is what "
                "step 11 asked for."
            ),
            "when_to_switch": (
                "when the buyer's case is collector time rather than working capital. Phase A4 "
                "found the cash framing fails on both books by one to two orders of magnitude "
                "while the capacity framing pays above roughly 290,000 invoices a year -- and the "
                "capacity framing is about invoices worked, not value reached. For that buyer, "
                "ranking by probability is the better list by the measure that pays them: it "
                f"finds {prob['recall']:.1%} of late invoices against {elv['recall']:.1%}, at "
                f"{prob['precision']:.1%} precision against {elv['precision']:.1%}."
            ),
            "what_would_change_it": (
                "a partner whose collections team is paid for cash released rather than for "
                "accounts worked, or a book of large enough invoices that the carry channel stops "
                "being two orders of magnitude short. Both are measurable and neither is known."
            ),
            "not_decided_here": (
                "which to ship to a given customer. That needs the customer, and it is step 1."
            ),
        },
        "why_this_was_not_obvious": (
            "the two objectives agree in the year the model is trained and come apart afterwards. "
            "In its own year the expected-late-value ordering beats the heuristic by 4.5 points of "
            "value capture and the question of what else it might be ranked on does not arise. It "
            "only arises once the cross-year number is in hand, which is why phase A4 produced it "
            "and the three phases before it did not."
        ),
        "g2_context": g2["what_still_transfers"]["reading"],
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "studies" / "ranking.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    record(
        "b2b7_ranking",
        {
            "value_cost_of_switching": value_cost,
            "invoice_gain_of_switching": invoice_gain,
            "default": DEFAULT_ORDERING,
        },
        seconds=time.time() - t0,
    )

    print(
        f"at {DEPTH:.0%} depth, a year after training, mean over {trade['n_year_pairs']} year pairs:"
    )
    print(f"  {'ordering':22s} {'late value':>11s} {'late invoices':>14s} {'precision':>10s}")
    for label, v in by.items():
        print(f"  {label:22s} {v['capture']:>11.4f} {v['recall']:>14.4f} {v['precision']:>10.4f}")
    print(f"\n{doc['the_trade_in_one_line']}")
    print(f"default: {DEFAULT_ORDERING}; switch when the case is collector time rather than cash")
    print(f"wrote {OUT / 'studies' / 'ranking.json'} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
