# ruff: noqa: E501
"""Phase B2, step 6: a partner trial that could detect the effect it is meant to measure.

Audit 02 (S-4) found the trial as originally sketched could not. With one collections cycle and
158 invoices per arm, the smallest late-rate difference it could distinguish from noise was 15.8
points -- larger than any plausible effect of chasing an invoice. Using value as the primary
endpoint was worse: invoice amounts have a coefficient of variation of 7.95 on this ledger, so a
10 % shift in value would need 99,227 invoices per arm. A trial that cannot reject anything is
not evidence, it is a budget.

This is the redesign, and it is a document rather than a run. Everything in it can be written
before a partner exists, which is why phase A6 found step 6 mis-gated: only executing it needs
one, and that is step 7.

Four things the roadmap's done_when asks for, each computed here rather than asserted:

  a rate primary endpoint              because value needs 25 times the sample for the same power
  value capped at p95, as an           because capping cuts the required sample from 99,227 to
    underpowered secondary               3,931, which is still more than a cycle will provide
  randomisation within payer            because payers differ far more than invoices within a
    rather than between collectors        payer do, and between-collector assignment confounds
                                          the collector with the treatment
  at least three collections cycles     because that is what it takes to reach a 10-point effect

And one thing it does not ask for, added because leaving it out would repeat S-4's mistake in a
new place: within-payer randomisation buys power by removing payer variance and pays for it in
spillover. Chase one invoice and the payer may settle another. That dilutes the measured effect
toward zero, so the design has to say how much dilution it can absorb and how it would be
detected.

Writes reports/b2b7/plans/trial.json.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_trial.py"
"""

from __future__ import annotations

import json
import time
from datetime import date

import numpy as np
from scipy import stats
from shironeko.paths import REPORTS
from shironeko.runs import record

OUT = REPORTS / "b2b7"
ALPHA = 0.05
POWER = 0.80
Z_A = stats.norm.ppf(1 - ALPHA / 2)
Z_B = stats.norm.ppf(POWER)


def n_per_arm_rate(p_control: float, effect_pts: float) -> float:
    """Invoices per arm for a two-proportion test at the stated alpha and power.

    ``effect_pts`` is an absolute reduction in the share going late, so an effect of 0.05 against
    a control rate of 0.49 means 49 % falling to 44 %.
    """
    p1 = p_control
    p2 = max(1e-6, min(1 - 1e-6, p_control - effect_pts))
    if p1 == p2:
        return float("inf")
    return float((Z_A + Z_B) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p1 - p2) ** 2)


def mde_rate(p_control: float, n_per_arm: float) -> float:
    """The smallest absolute rate difference this many invoices could detect. Solved numerically
    because the variance term depends on the effect being solved for."""
    lo, hi = 1e-5, p_control - 1e-5
    for _ in range(200):
        mid = (lo + hi) / 2
        if n_per_arm_rate(p_control, mid) > n_per_arm:
            lo = mid
        else:
            hi = mid
    return float((lo + hi) / 2)


def n_per_arm_value(cv: float, relative_shift: float) -> float:
    """Invoices per arm to detect a relative shift in mean value, given its coefficient of variation.

    This is the number that disqualifies value as a primary endpoint. A heavy-tailed amount
    distribution puts the variance term in the numerator, and on this ledger it is large.
    """
    return float(2 * (Z_A + Z_B) ** 2 * cv**2 / relative_shift**2)


def spillover_penalty(fraction: float) -> float:
    """How much more sample a given amount of leakage costs.

    If a share ``fraction`` of the treatment effect reaches the control invoices of the same
    payer, the measured contrast is (1 - fraction) of the true one, and sample size scales with
    the inverse square of the effect. Twenty per cent leakage costs 56 % more invoices; half
    leakage costs four times as many.
    """
    if fraction >= 1:
        return float("inf")
    return float(1 / (1 - fraction) ** 2)


def main() -> None:
    t0 = time.time()
    audit = json.loads((OUT / "audits" / "audit2.json").read_text(encoding="utf-8"))
    s4 = audit["s4"]
    p_control = s4["list_precision"]  # share of chased invoices that would go late untreated
    per_arm_per_cycle = s4["chased_per_arm"]
    cv = s4["value_coefficient_of_variation"]

    # --- what one cycle can and cannot see
    effects = [0.03, 0.05, 0.075, 0.10, 0.15]
    rate_table = [
        {
            "effect_pts": e,
            "control_rate": p_control,
            "treated_rate": round(p_control - e, 4),
            "n_per_arm": int(np.ceil(n_per_arm_rate(p_control, e))),
            "cycles_at_this_list_size": int(
                np.ceil(n_per_arm_rate(p_control, e) / per_arm_per_cycle)
            ),
        }
        for e in effects
    ]
    mde_by_cycles = [
        {
            "cycles": c,
            "n_per_arm": per_arm_per_cycle * c,
            "mde_pts": round(mde_rate(p_control, per_arm_per_cycle * c), 4),
        }
        for c in (1, 2, 3, 4, 6, 8, 12)
    ]
    min_cycles = next((r["cycles"] for r in mde_by_cycles if r["mde_pts"] <= 0.10), None)

    # --- why value cannot be the primary endpoint
    value_shifts = [0.05, 0.10, 0.20]
    value_table = [
        {
            "relative_shift": s,
            "n_per_arm_uncapped": int(np.ceil(n_per_arm_value(cv, s))),
            "n_per_arm_capped_p95": int(
                np.ceil(
                    n_per_arm_value(cv, s)
                    * s4["n_per_arm_for_10pct_value_shift_capped_p95"]
                    / s4["n_per_arm_for_10pct_value_shift"]
                )
            ),
        }
        for s in value_shifts
    ]
    capped_cycles_for_10pct = int(
        np.ceil(s4["n_per_arm_for_10pct_value_shift_capped_p95"] / per_arm_per_cycle)
    )

    # --- what spillover costs, which the done_when does not ask about
    spill = [
        {
            "leakage": f,
            "sample_multiplier": round(spillover_penalty(f), 4),
            "cycles_for_a_10pt_effect": int(
                np.ceil(n_per_arm_rate(p_control, 0.10) * spillover_penalty(f) / per_arm_per_cycle)
            ),
        }
        for f in (0.0, 0.1, 0.2, 0.3, 0.5)
    ]

    # --- the question this trial exists to answer, in the terms phase A4 left it in
    # A4's cost model turns on chase_success_prob, which nothing has measured (Audit 02, S-7) and
    # which it varied from 0 to 0.6 around a central 0.25. On the chased population a chase that
    # works moves an invoice out of the late class, so a success probability translates into a
    # rate effect: the control rate times the probability. That makes A4's assumption testable by
    # this design, and says which of its scenarios the trial could tell apart.
    cost = json.loads((OUT / "studies" / "cost.json").read_text(encoding="utf-8"))
    reg = cost["assumption_register"]["chase_success_prob"]
    scenarios = {
        "pessimistic": 0.10,
        "central": float(reg["central"]),
        "optimistic": 0.45,
        "lower_bound_of_the_stated_range": float(reg["range"][0]),
    }
    answerable = []
    for name, prob in scenarios.items():
        implied = p_control * prob
        need = n_per_arm_rate(p_control, implied) if implied > 0 else float("inf")
        cycles = None if need == float("inf") else int(np.ceil(need / per_arm_per_cycle))
        answerable.append(
            {
                "scenario": name,
                "chase_success_prob": prob,
                "implied_rate_effect_pts": round(implied, 4),
                "n_per_arm": None if need == float("inf") else int(np.ceil(need)),
                "cycles_needed": cycles,
                "within_a_three_cycle_trial": bool(cycles is not None and cycles <= 3),
            }
        )

    protocol = {
        "estimand": (
            "the effect of a collections contact on whether an invoice is paid late, among "
            "invoices the work list ranks highly enough to be worth contacting. Not the effect of "
            "the model, and not the effect of chasing in general: the effect of chasing the "
            "invoices this list selects, which is the only quantity that bears on whether the list "
            "is worth having."
        ),
        "unit_of_assignment": "the invoice, stratified by payer",
        "why_within_payer": (
            "payers differ from each other far more than the invoices of one payer differ among "
            "themselves, so assigning within payer removes the larger source of variance and the "
            "contrast is read inside a stratum. Assigning by collector instead would confound the "
            "treatment with the person applying it, and collectors are few, so their differences "
            "would not average out."
        ),
        "primary_endpoint": {
            "measure": "share of selected invoices paid later than terms plus the partner's own grace period",
            "test": "two-proportion, two-sided",
            "alpha": ALPHA,
            "power": POWER,
            "control_rate_assumed": p_control,
            "where_that_came_from": "the realised precision of the top of the work list, so it is what a collector would actually meet rather than the ledger's base rate",
        },
        "secondary_endpoint": {
            "measure": "mean invoice value paid on time, amounts capped at the 95th percentile",
            "status": "declared underpowered in advance",
            "why_capped": f"uncapped amounts have a coefficient of variation of {cv}, which puts the required sample beyond any trial. Capping cuts it by a factor of {s4['n_per_arm_for_10pct_value_shift'] / s4['n_per_arm_for_10pct_value_shift_capped_p95']:.0f}, and it is still too large.",
            "n_per_arm_for_a_10pct_shift_capped": s4["n_per_arm_for_10pct_value_shift_capped_p95"],
            "cycles_that_would_need": capped_cycles_for_10pct,
            "why_report_it_at_all": (
                "because the commercial question is about money and refusing to measure it would "
                "look like avoidance. It is reported with its own power stated so that a null "
                "result cannot be read as evidence of no effect, which is the specific way an "
                "underpowered secondary endpoint misleads."
            ),
        },
        "duration": {
            "minimum_cycles": min_cycles,
            "basis": f"at {per_arm_per_cycle} invoices per arm per cycle, {min_cycles} cycles bring the minimum detectable rate effect to {next(r['mde_pts'] for r in mde_by_cycles if r['cycles'] == min_cycles):.3f}",
            "note": "a cycle is whatever the partner already runs, not something invented for the trial. Changing their cadence would change the thing being measured.",
            "what_three_cycles_is_sized_for": (
                "the effect phase A4 hoped for, not the one that would change the decision. Three "
                f"cycles detect A4's central case ({next(a['implied_rate_effect_pts'] for a in answerable if a['scenario'] == 'central'):.1%} "
                "on the chased population) and cannot distinguish its pessimistic case "
                f"({next(a['implied_rate_effect_pts'] for a in answerable if a['scenario'] == 'pessimistic'):.1%}) "
                f"from no effect, which would take {next(a['cycles_needed'] for a in answerable if a['scenario'] == 'pessimistic')}."
            ),
            "cycles_to_rule_out_the_case_that_kills_the_business": next(
                a["cycles_needed"] for a in answerable if a["scenario"] == "pessimistic"
            ),
            "the_decision_this_forces": (
                "three cycles is enough to find an effect worth having and not enough to conclude "
                "there is none. Whoever commissions this has to choose: run three and accept that "
                "a null is ambiguous in the direction that matters, or run the longer trial and "
                "learn something either way. The roadmap's 'at least three cycles' is a floor and "
                "was being read as a target."
            ),
            "spillover_adjusted": {str(s["leakage"]): s["cycles_for_a_10pt_effect"] for s in spill},
        },
        "principal_threat": {
            "threat": "spillover within payer",
            "why": (
                "the design removes payer variance by splitting a payer's invoices across arms, "
                "and the same property makes leakage likely: a payer contacted about one invoice "
                "may settle another. The measured contrast is then smaller than the true effect."
            ),
            "direction_of_bias": "toward zero, so a positive result survives it and a null one is ambiguous",
            "how_it_would_be_detected": (
                "hold a random tenth of payers entirely out of the chasing list. Their invoices "
                "give an untreated comparison that no leakage can reach, so the difference between "
                "control invoices of treated payers and invoices of held-out payers is an estimate "
                "of the spillover itself."
            ),
            "cost": "the held-out tenth does not contribute to the primary contrast, so the trial runs about a tenth longer",
        },
        "analysis_plan_fixed_in_advance": [
            "the primary test is the two-proportion comparison above, stratified by payer, and nothing else is promoted to primary afterwards",
            "the secondary is reported with its power, whatever it shows",
            "invoices disputed or credited before the contact window are excluded, and the exclusion rule is written before the data arrives",
            "no subgroup is tested unless it was named here: segment, size band and payer tenure are the three that may be, and they are exploratory",
            "the analysis is run once, at the end of the final cycle, with no interim look that could stop it early",
        ],
        "what_this_trial_cannot_answer": [
            "whether chasing works in general, as opposed to chasing the invoices this list selects",
            "whether a different contact method would do better, since only one is being tested",
            "anything about payers the partner does not already have, which is the unseen-payer question and needs a different design",
            "whether the freed collector time is redeployed, which phase A4 found the capacity case depends on and which is a question for the partner's managers rather than for a trial",
        ],
    }

    doc = {
        "generated": str(date.today()),
        "what": "Phase B2, step 6: the partner trial redesigned so that it could detect the effect it is meant to measure. A protocol, written before a partner exists.",
        "why": s4["claim"],
        "what_the_original_could_detect": {
            "cycles": 1,
            "n_per_arm": per_arm_per_cycle,
            "mde_pts": s4["mde_rate_one_cycle"],
            "reading": "a 15.8-point effect, which is larger than chasing plausibly achieves, so the trial would have returned a null result whatever was true",
        },
        "assumptions": {
            "alpha": ALPHA,
            "power": POWER,
            "control_rate": p_control,
            "invoices_per_arm_per_cycle": per_arm_per_cycle,
            "value_coefficient_of_variation": cv,
            "source": "Audit 02, S-4, measured on the generated ledger at the scale the work list runs at",
            "caveat": "the generated ledger sets the scale. A partner's book will differ, and the first thing to do with one is re-run this file against their numbers rather than inherit these.",
        },
        "rate_endpoint_power": rate_table,
        "mde_by_cycles": mde_by_cycles,
        "value_endpoint_power": value_table,
        "spillover": spill,
        "would_it_settle_a4s_question": {
            "the_question": "whether a chase moves a payment date at all, which Audit 02 (S-7) found nothing measures and phase A4 found is the only input that could rescue the cash framing",
            "how_a_success_probability_becomes_a_rate_effect": "on the chased population a chase that works moves an invoice out of the late class, so the effect on the late rate is the control rate times the success probability",
            "scenarios": answerable,
            "reading": (
                "a three-cycle trial can tell phase A4's central assumption apart from no effect. "
                "It cannot tell the pessimistic case apart from no effect, and that is the case "
                "that matters, because it is the one under which the commercial argument fails. A "
                "null result from three cycles would mean the effect is smaller than A4 assumed "
                "and would not establish that it is near zero. Sizing on the effect that would "
                "change the decision rather than on the one that is hoped for is the fix, and it "
                "costs cycles."
            ),
        },
        "protocol": protocol,
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "plans" / "trial.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    record(
        "b2b7_trial",
        {
            "minimum_cycles": min_cycles,
            "mde_one_cycle": s4["mde_rate_one_cycle"],
            "mde_at_minimum_cycles": next(
                r["mde_pts"] for r in mde_by_cycles if r["cycles"] == min_cycles
            ),
            "control_rate": p_control,
        },
        seconds=time.time() - t0,
    )

    print(
        f"original design: {per_arm_per_cycle} per arm, one cycle, MDE {s4['mde_rate_one_cycle']:.3f} -- could reject nothing"
    )
    print(f"\nminimum detectable rate effect, control rate {p_control:.3f}:")
    for r in mde_by_cycles:
        mark = "  <- minimum" if r["cycles"] == min_cycles else ""
        print(
            f"  {r['cycles']:2d} cycles  {r['n_per_arm']:>5,} per arm  MDE {r['mde_pts']:.3f}{mark}"
        )
    print("\nvalue endpoint, why it is secondary:")
    for v in value_table:
        print(
            f"  {v['relative_shift']:.0%} shift: {v['n_per_arm_uncapped']:>8,} per arm uncapped, {v['n_per_arm_capped_p95']:>6,} capped at p95"
        )
    print("\nwould it settle the question phase A4 left open?")
    for a in answerable:
        cyc = f"{a['cycles_needed']} cycles" if a["cycles_needed"] else "no effect to detect"
        verdict = (
            "yes" if a["within_a_three_cycle_trial"] else ("no" if a["cycles_needed"] else "n/a")
        )
        print(
            f"  {a['scenario']:32s} p={a['chase_success_prob']:.2f} -> "
            f"{a['implied_rate_effect_pts']:.3f} pts, {cyc:20s} within three: {verdict}"
        )

    print("\nwhat spillover costs:")
    for s in spill:
        print(
            f"  {s['leakage']:.0%} leakage: {s['sample_multiplier']:>5.2f}x sample, {s['cycles_for_a_10pt_effect']} cycles for a 10-point effect"
        )
    print(
        f"\nprotocol: {min_cycles} cycles minimum, within-payer assignment, rate primary, capped value secondary declared underpowered"
    )
    print(f"wrote {OUT / 'plans' / 'trial.json'} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
