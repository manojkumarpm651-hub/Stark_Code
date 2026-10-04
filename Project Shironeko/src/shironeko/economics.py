# ruff: noqa: E501
"""The cost model: what the work list is worth, under assumptions that are named and varied.

Roadmap 02 phase A4, step 4, and gate G2. The project can say the top fifth of the list reaches
85 % of the value that will go late, and 5.5 points more of it than ordering by invoice size. It
has never said what that is worth, so the business case has been a capture percentage with no
monetary interpretation -- which is not a business case, and Audit 02 (F-5) said so.

This module is deliberately separate from the script that measures the capture curves, because
the two have different epistemic status and should not be allowed to blur. The curves are
measurements on 4.19 million real invoices. Everything here is an assumption. Keeping them apart
means a reader can replace every number in ``Assumptions`` and keep the measurements.

Two framings, because they give different answers and the difference is the finding:

  value    At a fixed chasing capacity, the model changes which invoices get chased, not how
           many, so the cost of chasing cancels and the model's benefit is the extra late value
           it reaches. This framing has to clear the cost of owning a model.

  capacity The model reaches the same late value at a shallower depth, so the same result needs
           fewer chases. This framing pays in collector hours and scales with invoice count
           rather than invoice value -- and it only pays at all if the freed time is actually
           redeployed, which is a claim about an organisation and not about a model.

The benefit of reaching a late invoice has two channels, and they are not the same size:

  carry    The invoice is paid some days earlier, which is worth the cost of capital on its
           value for those days. This is small: at 8 % a year, ten days on a GBP 2,500 invoice
           is GBP 5.48, and a quarter of chases working makes it GBP 1.37.

  writeoff Some share of late value would never have arrived and does because somebody chased.
           This channel is unmeasured -- it is what Audit 02 (S-7) found nothing tests -- and it
           defaults to zero here so that no headline rests on it. The sensitivity shows it is
           the channel that decides the answer, which is itself the useful output.

    from shironeko.economics import Assumptions, value_case, breakeven_annual_late_value
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace

# Every assumption, its central value, the range it is varied over, and its standing. "measured"
# means a number this project measured; "market" means an observable rate; "assumed" means a
# plausible figure nobody here has checked; "unmeasured" means the project has established that
# it does not know and that this is the gap.
ASSUMPTION_REGISTER = {
    "cost_per_chase": {
        "central": 3.50,
        "range": (1.00, 12.00),
        "unit": "GBP per chase",
        "standing": "assumed",
        "basis": "a loaded credit-control cost around GBP 30 an hour and about seven minutes per chase, including the ones that reach nobody. Varied over a factor of twelve because neither figure is observed here.",
    },
    "chase_success_prob": {
        "central": 0.25,
        "range": (0.0, 0.60),
        "unit": "probability",
        "standing": "unmeasured",
        "basis": "the probability that a chase changes the payment date at all. Audit 02 (S-7) found nothing in this project tests it, and no public source measures it per invoice. The lower bound is zero because zero is possible.",
    },
    "days_saved_when_it_works": {
        "central": 10.0,
        "range": (2.0, 30.0),
        "unit": "days",
        "standing": "unmeasured",
        "basis": "how much earlier a successful chase brings payment. The Oklahoma ledger's own median invoice-to-payment is 14 days and its 90th percentile 53, so ten days is of the right order and is not evidence.",
    },
    "cost_of_capital_annual": {
        "central": 0.08,
        "range": (0.02, 0.20),
        "unit": "per year",
        "standing": "market",
        "basis": "the rate at which money arriving earlier is worth more. The range spans a cash-rich company's deposit rate to a stretched one's invoice-finance rate.",
    },
    "writeoff_recovery_share": {
        "central": 0.0,
        "range": (0.0, 0.010),
        "unit": "share of late value reached",
        "standing": "unmeasured",
        "basis": "late value that arrives only because somebody chased, which would otherwise have been written off. Defaults to zero so that no headline depends on it. The synthetic ledger generates write-offs at 5 % of long-overdue invoices, which is a generator parameter and not evidence.",
    },
    "goodwill_cost_per_wasted_chase": {
        "central": 0.0,
        "range": (0.0, 25.00),
        "unit": "GBP per chase that was not needed",
        "standing": "unmeasured",
        "basis": "the cost of chasing a customer who would have paid anyway. Defaults to zero, which is the assumption least favourable to the model, because the model is the more precise ordering and so gains from this term.",
    },
    "model_annual_cost": {
        "central": 15_000.0,
        "range": (3_000.0, 60_000.0),
        "unit": "GBP per year",
        "standing": "assumed",
        "basis": "owning the model once it exists: the annual retrain and quarterly recalibration phase A3 established as necessary, the monitoring, and the analyst time to act on an alarm. Excludes the build, which is sunk.",
    },
    "cycles_per_year": {
        "central": 12,
        "range": (4, 52),
        "unit": "work-list refreshes per year",
        "standing": "assumed",
        "basis": "how often the list is rebuilt and worked. It cancels out of the value framing and does not out of the capacity framing.",
    },
    "capacity_share": {
        "central": 0.20,
        "range": (0.05, 0.50),
        "unit": "share of open invoices chased per cycle",
        "standing": "assumed",
        "basis": "the depth of the list a team gets through. Set at a fifth to match the depth every published capture figure in this project uses.",
    },
}


@dataclass(frozen=True)
class Assumptions:
    cost_per_chase: float = 3.50
    chase_success_prob: float = 0.25
    days_saved_when_it_works: float = 10.0
    cost_of_capital_annual: float = 0.08
    writeoff_recovery_share: float = 0.0
    goodwill_cost_per_wasted_chase: float = 0.0
    model_annual_cost: float = 15_000.0
    cycles_per_year: int = 12
    capacity_share: float = 0.20

    @classmethod
    def central(cls) -> Assumptions:
        return cls(**{k: v["central"] for k, v in ASSUMPTION_REGISTER.items()})

    def with_(self, **kw) -> Assumptions:
        return replace(self, **kw)

    def to_dict(self) -> dict:
        return asdict(self)


def carry_rate(a: Assumptions) -> float:
    """Benefit per unit of late value reached, through earlier payment alone."""
    return a.chase_success_prob * a.days_saved_when_it_works * a.cost_of_capital_annual / 365.0


def benefit_rate(a: Assumptions) -> float:
    """Benefit per unit of late value reached, both channels."""
    return carry_rate(a) + a.writeoff_recovery_share


def breakeven_invoice_value(a: Assumptions) -> float:
    """The invoice value at which one chase pays for itself.

    Not a statement about the model -- a statement about chasing. It is here because it sets the
    scale of everything else, and because it is the number that explains why collections teams
    are not justified by the cost of capital.
    """
    rate = benefit_rate(a)
    return float("inf") if rate <= 0 else a.cost_per_chase / rate


def value_case(
    a: Assumptions,
    *,
    annual_late_value: float,
    edge: float,
    annual_invoices: float = 0.0,
    precision_gain: float = 0.0,
) -> dict:
    """The model against the obvious heuristic at fixed chasing capacity.

    ``annual_late_value`` is the value going late in a year, measured with amounts capped the way
    every capture figure in this project caps them. ``edge`` is the extra share of that value the
    model's ordering reaches at ``capacity_share`` depth. ``precision_gain`` is how much more
    often a chased invoice is actually late under the model, which only matters if a wasted chase
    has a goodwill cost.

    The number of chases is the same under both orderings, so cost per chase cancels and the
    cycles per year cancel with the late value per cycle. What is left is an annual benefit that
    has to clear the annual cost of owning the model.
    """
    carried = edge * annual_late_value * benefit_rate(a)
    chases = annual_invoices * a.capacity_share
    goodwill = chases * precision_gain * a.goodwill_cost_per_wasted_chase
    benefit = carried + goodwill
    return {
        "annual_benefit": benefit,
        "from_reaching_more_late_value": carried,
        "from_wasting_fewer_chases": goodwill,
        "annual_cost_of_owning_the_model": a.model_annual_cost,
        "annual_net": benefit - a.model_annual_cost,
        "pays_for_itself": benefit > a.model_annual_cost,
        "benefit_rate_per_unit_reached": benefit_rate(a),
        "carry_share_of_benefit_rate": (carry_rate(a) / benefit_rate(a))
        if benefit_rate(a) > 0
        else None,
    }


def capacity_case(
    a: Assumptions,
    *,
    annual_invoices: float,
    depth_saved: float,
    redeploy_share: float = 1.0,
) -> dict:
    """The same result from fewer chases.

    ``depth_saved`` is how much shallower the model's list can be worked to reach what the
    heuristic reaches at ``capacity_share``. The saving is collector time, so it scales with the
    number of invoices rather than their value. ``redeploy_share`` is the fraction of freed time
    that becomes something: time saved and then not used is not a saving, and this is a claim
    about an organisation rather than about a model.
    """
    chases_saved = annual_invoices * depth_saved
    benefit = chases_saved * a.cost_per_chase * redeploy_share
    return {
        "chases_saved_per_year": chases_saved,
        "annual_benefit": benefit,
        "annual_cost_of_owning_the_model": a.model_annual_cost,
        "annual_net": benefit - a.model_annual_cost,
        "pays_for_itself": benefit > a.model_annual_cost,
        "redeploy_share": redeploy_share,
        "depends_on": "the freed time being redeployed or the headcount falling; otherwise the saving is notional",
    }


def breakeven_annual_late_value(a: Assumptions, *, edge: float) -> float:
    """The annual late value at which the model's edge pays for owning the model."""
    denom = edge * benefit_rate(a)
    return float("inf") if denom <= 0 else a.model_annual_cost / denom


def breakeven_writeoff_share(a: Assumptions, *, annual_late_value: float, edge: float) -> float:
    """The write-off recovery share at which the model pays for itself on a given book.

    Solved rather than assumed, because this is the channel the answer turns on and the one
    nobody has measured. A number here is a thing a partner could check.
    """
    if annual_late_value <= 0 or edge <= 0:
        return float("inf")
    needed_rate = a.model_annual_cost / (edge * annual_late_value)
    return max(0.0, needed_rate - carry_rate(a))


def breakeven_invoice_count(
    a: Assumptions, *, depth_saved: float, redeploy_share: float = 1.0
) -> float:
    """Invoices a year at which the capacity saving pays for owning the model.

    The most decision-ready number in the model, because it is the one a buyer can check against
    their own ledger in a second. The capacity saving is collector hours, so it scales with how
    many invoices there are and not with what they are worth -- which is why this case and the
    cash case give such different answers on the same two books.
    """
    per_invoice = depth_saved * a.cost_per_chase * redeploy_share
    return float("inf") if per_invoice <= 0 else a.model_annual_cost / per_invoice


def breakeven_chase_effectiveness(
    a: Assumptions, *, annual_late_value: float, edge: float
) -> float:
    """Days saved per chase attempted -- success probability times days -- to break even.

    Expressed as the product because the two are not separately identified by anything the
    project can observe, and a partner measuring one would measure them together.
    """
    if annual_late_value <= 0 or edge <= 0 or a.cost_of_capital_annual <= 0:
        return float("inf")
    needed_rate = a.model_annual_cost / (edge * annual_late_value) - a.writeoff_recovery_share
    if needed_rate <= 0:
        return 0.0
    return needed_rate * 365.0 / a.cost_of_capital_annual


def sensitivity(
    a: Assumptions,
    *,
    annual_late_value: float,
    edge: float,
    annual_invoices: float,
    precision_gain: float,
) -> list[dict]:
    """One assumption at a time, each to both ends of its stated range."""
    base = value_case(
        a,
        annual_late_value=annual_late_value,
        edge=edge,
        annual_invoices=annual_invoices,
        precision_gain=precision_gain,
    )
    rows = []
    for name, spec in ASSUMPTION_REGISTER.items():
        if not hasattr(a, name):
            continue
        lo, hi = spec["range"]
        out = {}
        for label, v in (("low", lo), ("high", hi)):
            c = value_case(
                a.with_(**{name: v}),
                annual_late_value=annual_late_value,
                edge=edge,
                annual_invoices=annual_invoices,
                precision_gain=precision_gain,
            )
            out[label] = {"value": v, "annual_net": c["annual_net"], "pays": c["pays_for_itself"]}
        rows.append(
            {
                "assumption": name,
                "standing": spec["standing"],
                "central": getattr(a, name),
                "swing": abs(out["high"]["annual_net"] - out["low"]["annual_net"]),
                "changes_the_verdict": out["low"]["pays"] != out["high"]["pays"],
                **out,
            }
        )
    rows.sort(key=lambda r: -r["swing"])
    return [{"base_annual_net": base["annual_net"]}] + rows


__all__ = [
    "ASSUMPTION_REGISTER",
    "Assumptions",
    "benefit_rate",
    "breakeven_annual_late_value",
    "breakeven_chase_effectiveness",
    "breakeven_invoice_count",
    "breakeven_invoice_value",
    "breakeven_writeoff_share",
    "capacity_case",
    "carry_rate",
    "sensitivity",
    "value_case",
]
