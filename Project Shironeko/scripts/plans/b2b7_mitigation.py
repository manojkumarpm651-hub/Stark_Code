# ruff: noqa: E501
"""Mitigation 01: how each of Audit 04's disadvantages could be reduced (step 41).

Audit 04 recorded nineteen disadvantages with one line each on what would mitigate them. This
takes each in turn and sets out the methods that could reduce it -- what each does, what it needs
(what the project already has, a build, the owner, a partner, or an API key), whether it can start
today, and its effect, sized from the registers or the committed real-data fixture wherever they
allow and marked unmeasured where they do not. Then an order of work: what can start today, most
severe first, sized effects before unsized ones.

Three effects are measured here for the first time:

    the cash case on the invoices large enough for it   -- from the committed Oklahoma sample
    the trial a larger partner could run in three cycles -- from the trial's own power table
    what a cycle costs in computing                      -- from the simulation's own run times

Writes reports/b2b7/plans/mitigation.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_mitigation.py"
"""

from __future__ import annotations

import json
import time
from datetime import date

import pandas as pd
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.runs import record as log_run

B = REPORTS / "b2b7"
OUT = B / "plans" / "mitigation.json"
FIXTURE = PROJECT_ROOT / "tests" / "fixtures" / "ok_fy2019_sample.parquet"
NEEDS = ("have", "a build", "the owner", "a partner", "a key")
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def j(path: str) -> dict:
    return json.loads((B / path).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- the three new sizes


def cash_segment() -> dict:
    """W-3: the cash case fails at the median invoice -- but does it hold on the large ones?"""
    cost = j("studies/cost.json")
    usd = cost["usd_per_gbp"]
    gbp = cost["gate_g2"]["breakeven_invoice_for_one_chase_gbp"]
    d = pd.read_parquet(FIXTURE)
    big = d["amt"] >= gbp * usd
    late = d["late45"] == 1
    return {
        "breakeven_invoice_gbp": round(gbp, 2),
        "breakeven_invoice_usd": round(gbp * usd, 2),
        "invoices": len(d),
        "share_of_invoices_above_it": round(float(big.mean()), 4),
        "share_of_invoiced_value_above_it": round(
            float(d.loc[big, "amt"].sum() / d["amt"].sum()), 4
        ),
        "share_of_late_value_above_it": round(
            float(d.loc[big & late, "amt"].sum() / d.loc[late, "amt"].sum()), 4
        ),
        "source": "tests/fixtures/ok_fy2019_sample.parquet, a committed sample of Oklahoma FY2019",
        "reading": "the cash case is per invoice: below the break-even a chase cannot pay through earlier cash, above it it can -- so the framing that fails at the median can hold on the few large invoices, which the work list already lists in a section of their own",
    }


def trial_size() -> dict:
    """W-15: how many invoices a cycle a partner would need to rule out the pessimistic effect in
    three cycles. The minimum detectable effect falls with the square root of the sample."""
    t = j("plans/trial.json")
    sim = j("solution/simulation.json")["trial"]["assumptions"]
    three = next(r for r in t["mde_by_cycles"] if r["cycles"] == 3)
    want = sim["pessimistic_effect"]
    per_arm = three["n_per_arm"] * (three["mde_pts"] / want) ** 2
    return {
        "per_arm_per_cycle_now": sim["per_arm_per_cycle"],
        "detectable_in_three_cycles_now": three["mde_pts"],
        "pessimistic_effect": want,
        "per_arm_per_cycle_needed": round(per_arm / 3),
        "times_larger": round(per_arm / 3 / sim["per_arm_per_cycle"], 2),
        "cycles_needed_at_todays_size": sim["pessimistic_cycles"],
        "rule": "minimum detectable effect proportional to one over the square root of the invoices per arm, from the trial's own table",
    }


def cycle_compute() -> dict:
    """W-2: the cost of owning the model is assumed at GBP 15,000 a year. How much of a cycle is
    the machine's? The simulation timed its own cycles."""
    sim = j("solution/simulation.json")
    replay = sim["replay"]
    return {
        "replay_seconds": replay["runtime_s"],
        "replay_cycles": replay["rules"]["cycles"],
        "seconds_per_cycle": round(replay["runtime_s"] / replay["rules"]["cycles"], 1),
        "invoices_in_the_replayed_book": replay["source"]["invoices"],
        "reading": "a cycle of a book of this size, retrains and recalibrations included, takes seconds of an ordinary CPU; what owning the model costs is people's time -- deciding when to refit, checking alarms, answering questions -- which is what the scheduler, the monitor and the window take over",
    }


# --------------------------------------------------------------------------- the methods
#
# By disadvantage. 'needs' is one of NEEDS; 'effect' is a sentence, sized where a figure exists.


def methods(cash: dict, trial: dict, compute: dict, a4: dict) -> dict[str, list[dict]]:
    copies = j("data/provenance.json").get("retention", {}).get("second_copy") or []
    be = a4["growth"]["the_threshold_is_an_assumption"]["breakeven"]
    sim = j("solution/simulation.json")["replay"]
    rk = j("studies/ranking.json")
    return {
        "W-1": [
            {
                "method": "run the partner trial Trial 01 specifies",
                "needs": "a partner",
                "startable_now": False,
                "effort": "three to eleven collections cycles",
                "effect": "the only measurement of whether chasing moves a payment; settles the case either way",
            },
            {
                "method": "set gate G3's horizon, so recruiting a partner has a date",
                "needs": "have",
                "startable_now": True,
                "effort": "minutes",
                "effect": "already in place, and answered: the owner set it on 30 October 2026 -- 31 March 2027 -- and on 2 November judged no partner in prospect, so the methods here that need one will not happen",
            },
            {
                "method": "build contact logging into the window (step 39)",
                "needs": "a build",
                "startable_now": True,
                "effort": "part of step 39",
                "effect": "a partner can run the trial from the window, not a spreadsheet beside it",
            },
        ],
        "W-2": [
            {
                "method": "lower what owning the model costs, and measure it",
                "needs": "a build",
                "startable_now": True,
                "effort": "days, within step 39",
                "effect": f"the break-even scales with that cost: at the low end of its range it falls from {be['central']:,} to {be['if_owning_the_model_cost_its_low_end']:,} invoices a year, and three of the four real books clear it. A cycle takes about {compute['seconds_per_cycle']} seconds of computing, so the cost is people's time -- which the scheduler, monitor and window exist to take over; log the minutes a cycle takes a person, so the assumption becomes a measurement",
            },
            {
                "method": "sell through firms that run many books -- collection agencies, outsourced accounts receivable",
                "needs": "a partner",
                "startable_now": False,
                "effort": "commercial",
                "effect": "the threshold is per operator, not per book, so many small books under one operator can clear it; unmeasured",
            },
        ],
        "W-3": [
            {
                "method": "split the policy at the cash break-even: chase every invoice above it as a rule, and rank the rest by the model",
                "needs": "a build",
                "startable_now": True,
                "effort": "a day",
                "effect": f"one chase pays through earlier cash above about GBP {cash['breakeven_invoice_gbp']:,.0f}; on the Oklahoma sample that is {cash['share_of_invoices_above_it']:.1%} of invoices, holding {cash['share_of_invoiced_value_above_it']:.0%} of invoiced value and {cash['share_of_late_value_above_it']:.0%} of late value. The cash case holds there -- but there, sorting by size already does the work and needs no model; the model earns its place on the other {1 - cash['share_of_invoices_above_it']:.0%} of invoices, in collector time. Said that way, the pitch is true on both halves",
            },
            {
                "method": "keep selling collector time saved (decision D-2)",
                "needs": "have",
                "startable_now": True,
                "effort": "none",
                "effect": "already the product's position",
            },
        ],
        "W-4": [
            {
                "method": "count chases saved in every run report",
                "needs": "a build",
                "startable_now": True,
                "effort": "hours",
                "effect": "makes the saving visible each cycle, so a team can see whether it is being used",
            },
            {
                "method": "ask the partner's collections manager what the time went on",
                "needs": "a partner",
                "startable_now": False,
                "effort": "during the trial",
                "effect": f"measures the redeploy share the case assumes is one; at a half the break-even doubles to {be['if_half_the_freed_time_were_used']:,}",
            },
        ],
        "W-5": [
            {
                "method": "split the list into overdue and not yet due, and report the edge of each",
                "needs": "a build",
                "startable_now": True,
                "effort": "a day",
                "effect": f"shows a team where the list earns its place: out of time -- the not-yet-due invoices -- the model beat sorting by size by {sim['edge']['edge_late_found_mean'] * 100:.1f} points of late invoices found, against {sim['realised']['edge_on_the_lists_as_given_mean'] * 100:.1f} on the lists as given; overdue invoices can go to the team's ordinary dunning",
            },
        ],
        "W-6": [
            {
                "method": "let the buyer choose the objective, as D-2 allows, and say which in the report",
                "needs": "have",
                "startable_now": True,
                "effort": "none",
                "effect": rk["the_trade_in_one_line"],
            },
            {
                "method": "test a blended ordering: probability within the large-invoice section, value across sections",
                "needs": "a build",
                "startable_now": True,
                "effort": "a day",
                "effect": "unmeasured; the ranking study measured the two pure orderings only",
            },
        ],
        "W-7": [
            {
                "method": "the scheduler's quarterly refit and annual retrain (C-10)",
                "needs": "have",
                "startable_now": True,
                "effort": "none",
                "effect": "already in place; the year-old edge is positive only because of it",
            },
        ],
        "W-8": [
            {
                "method": "a starting model trained on public ledgers, for a book too young to train its own",
                "needs": "a build",
                "startable_now": True,
                "effort": "two days",
                "effect": "unmeasured; what would measure it: train on Oklahoma, score Baton Rouge's first year with no history of its own, and compare with Baton Rouge's own model",
            },
            {
                "method": "the credit-control rule for payers without history (D-7)",
                "needs": "have",
                "startable_now": True,
                "effort": "none",
                "effect": "already in place",
            },
        ],
        "W-9": [
            {
                "method": "a partner's ledger (step 1)",
                "needs": "a partner",
                "startable_now": False,
                "effort": "weeks, mostly not engineering",
                "effect": "the first commercial evidence",
            },
            {
                "method": "the evaluator: any supplier can judge the model on its own book without sending it anywhere",
                "needs": "have",
                "startable_now": True,
                "effort": "none",
                "effect": "the cheapest route to a first commercial book",
            },
        ],
        "W-10": [
            {
                "method": "make the second copy (step 17)",
                "needs": "have" if copies else "the owner",
                "startable_now": True,
                "effort": "done" if copies else "an hour",
                "effect": (
                    f"already in place: the {len(copies)} files that cannot be fetched again were copied to the owner's drive on {copies[0]['date']} and verified there"
                    if copies
                    else "closes the exposure: two files that cannot be fetched again get a verified second home"
                ),
            },
        ],
        "W-11": [
            {
                "method": "share a model's parameters, never its data, between consenting teams",
                "needs": "a partner",
                "startable_now": False,
                "effort": "weeks",
                "effect": "pooled learning without a data-sharing agreement; unmeasured, and a reversal of D-1's premise to weigh first",
            },
            {
                "method": "the public-ledger starting model (W-8)",
                "needs": "a build",
                "startable_now": True,
                "effort": "two days",
                "effect": "some pooled learning from data that is already public",
            },
        ],
        "W-12": [
            {
                "method": "run the cycle when an export lands in a watched folder",
                "needs": "a build",
                "startable_now": True,
                "effort": "a day",
                "effect": "no one has to remember to run it; the list is waiting when the team arrives",
            },
            {
                "method": "the list inside the accounts-receivable system",
                "needs": "a partner",
                "startable_now": False,
                "effort": "weeks",
                "effect": "D-1's reversal condition: only when a partner asks for it",
            },
        ],
        "W-13": [
            {
                "method": "keep the window free of logic, and test its model headless (D-14)",
                "needs": "have",
                "startable_now": True,
                "effort": "none",
                "effect": "already the rule; the views stay thin",
            },
        ],
        "W-14": [
            {
                "method": "decide the sealed gate once a round, and say why figures move (FL-27, FL-17)",
                "needs": "a build",
                "startable_now": True,
                "effort": "part of step 39",
                "effect": "stops a growing record changing what the assistant runs",
            },
            {
                "method": "index the README, so 'how do I' has an answer (FL-25)",
                "needs": "a build",
                "startable_now": True,
                "effort": "part of step 39",
                "effect": "the commonest question the navigator will pass on",
            },
            {
                "method": "measure Claude's answers by the same definition",
                "needs": "a key",
                "startable_now": False,
                "effort": "an hour, and the cost of the calls",
                "effect": "says whether Claude's answers are better than the assistant's own; b2b7_assistant.py --live",
            },
        ],
        "W-15": [
            {
                "method": "a partner large enough to run it in three cycles",
                "needs": "a partner",
                "startable_now": False,
                "effort": "three cycles",
                "effect": f"the pessimistic effect ({trial['pessimistic_effect'] * 100:.1f} points) can be ruled out in three cycles with about {trial['per_arm_per_cycle_needed']:,} invoices per arm per cycle -- {trial['times_larger']:.1f} times today's {trial['per_arm_per_cycle_now']} -- instead of {trial['cycles_needed_at_todays_size']} cycles at today's size",
            },
            {
                "method": "log contacts from the window (step 39)",
                "needs": "a build",
                "startable_now": True,
                "effort": "part of step 39",
                "effect": "the trial's records are kept where the team works",
            },
        ],
        "W-16": [
            {
                "method": "prefer agreed due dates and name the basis (D-9)",
                "needs": "have",
                "startable_now": True,
                "effort": "none",
                "effect": "already in place",
            },
            {
                "method": "ask a partner for their terms",
                "needs": "a partner",
                "startable_now": False,
                "effort": "hours",
                "effect": "turns a declared convention into a measured label",
            },
        ],
        "W-17": [
            {
                "method": "ship the package and the window without the research record",
                "needs": "a build",
                "startable_now": True,
                "effort": "a day",
                "effect": "a team installs the product, not the forty registers that evidence it",
            },
        ],
        "W-18": [
            {
                "method": "set gate G3's horizon",
                "needs": "have",
                "startable_now": True,
                "effort": "minutes",
                "effect": "already in place: 31 March 2027, set by the owner on 30 October 2026"
                + (
                    f"; the second copy was made on {copies[0]['date']}"
                    if copies
                    else "; the second copy is to be made of everything at once, when the work is done"
                ),
            },
        ],
        "W-19": [
            {
                "method": "compare the list with an accounts-receivable product's own prediction, on one partner book",
                "needs": "a partner",
                "startable_now": False,
                "effort": "a cycle",
                "effect": "the comparison a buyer will make anyway; unmeasured until then",
            },
        ],
    }


def main() -> None:
    t0 = time.time()
    a4 = j("audits/audit4.json")
    cash, trial, compute = cash_segment(), trial_size(), cycle_compute()
    by_w = methods(cash, trial, compute, a4)
    rows = []
    for w in a4["disadvantages"]:
        ms = by_w[w["id"]]
        for m in ms:
            assert m["needs"] in NEEDS, (w["id"], m["method"])
        rows.append(
            {
                "id": w["id"],
                "title": w["title"],
                "severity": w["severity"],
                "status": w["status"],
                "methods": ms,
            }
        )
    # The order of work: what can start today, most severe first; a sized effect before an unsized one.
    today = [
        {"disadvantage": r["id"], "severity": r["severity"], **m}
        for r in rows
        for m in r["methods"]
        if m["startable_now"] and m["needs"] != "have"
    ]
    today.sort(
        key=lambda x: (
            SEVERITY_ORDER[x["severity"]],
            "unmeasured" in x["effect"],
            x["disadvantage"],
        )
    )
    waiting = [
        {"disadvantage": r["id"], "severity": r["severity"], **m}
        for r in rows
        for m in r["methods"]
        if not m["startable_now"]
    ]
    doc = {
        "what": "Mitigation 01: the methods that could reduce each of Audit 04's disadvantages, what each needs, and the order to take them in",
        "why": "The owner, 27 October 2026: 'check for methods to mitigate the disadvantages'.",
        "generated": str(date.today()),
        "sizes": {
            "cash_on_large_invoices": cash,
            "a_trial_in_three_cycles": trial,
            "what_a_cycle_costs_in_computing": compute,
        },
        "disadvantages": rows,
        "order_of_work": {"startable_today": today, "waiting_on_someone": waiting},
        "counts": {
            "disadvantages": len(rows),
            "methods": sum(len(r["methods"]) for r in rows),
            "startable_today": len(today),
            "already_in_place": sum(m["needs"] == "have" for r in rows for m in r["methods"]),
            "waiting": {
                n: sum(m["needs"] == n for m in waiting)
                for n in NEEDS
                if any(m["needs"] == n for m in waiting)
            },
            "every_disadvantage_has_a_method": all(r["methods"] for r in rows),
            # the owner answered gate G3 on 2 November 2026: no partner, so these will not happen
            "needing_a_partner_that_will_not_come": sum(m["needs"] == "a partner" for m in waiting),
        },
        "in_one_line": (
            f"Of {len(rows)} disadvantages, every one has a method; {len(today)} methods can start today"
            + (
                f" -- {sum(m['needs'] == 'the owner' for m in today)} of them the owner's in minutes --"
                if any(m["needs"] == "the owner" for m in today)
                else ", none of them waiting on the owner,"
            )
            + " and the four high ones split: the cash case can be made where it holds, "
            "on the large invoices, and the volume threshold falls with what owning the model costs, while whether chasing works "
            "and how a commercial book behaves needed a partner -- and on 2 November 2026 the owner judged none in prospect, so "
            "those two stay open and labelled, and the methods that needed one will not happen."
        ),
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
    print(
        f"cash on large invoices: {cash['share_of_invoices_above_it']:.1%} of invoices, {cash['share_of_invoiced_value_above_it']:.0%} of value, {cash['share_of_late_value_above_it']:.0%} of late value"
    )
    print(
        f"trial in three cycles: {trial['per_arm_per_cycle_needed']} per arm per cycle ({trial['times_larger']}x)"
    )
    print(f"a cycle: {compute['seconds_per_cycle']} s of computing")
    print(f"methods: {doc['counts']}")
    print(f"wrote {OUT} in {doc['runtime_s']}s")
    log_run("mitigation", {"methods": doc["counts"]["methods"], "startable_today": len(today)})


if __name__ == "__main__":
    main()
