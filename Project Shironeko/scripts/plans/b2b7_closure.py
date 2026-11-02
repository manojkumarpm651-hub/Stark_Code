# ruff: noqa: E501
"""The no-partner branch, made specific: what the project becomes if gate G3 closes.

Plan 01 (Roadmap 02) carries a four-bullet no-partner branch, written on 2 October before the
answer was known. Those bullets are directions rather than a plan, and this file turns them into
one by reading the registers instead of restating them.

Three things it does that the bullets do not. It checks whether the gate can close at all, and
finds it cannot as written -- G3 asks whether a partner is available "within the horizon the
project is willing to wait" and no horizon is defined anywhere, while the risk register claims
the gate "forces the decision at a date". It classifies every headline claim by the evidence
under it, so "publish what is evidenced and say exactly what is not" becomes a list rather than
an intention. And it separates the part of the branch that is writing from the part that is
buildable work nobody is blocked from starting.

Every figure is resolved from another register by a path string that the tests re-resolve
independently, so a claim and its evidence cannot drift apart.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_closure.py"
"""

from __future__ import annotations

import json
import re
import time
from datetime import date, timedelta
from typing import Any

from shironeko.paths import REPORTS
from shironeko.runs import record

OUT = REPORTS / "b2b7"
# Two dates, which until 26 October were one. The analysis was written on 7 October, and its
# candidate horizons are dated from then. The register is generated whenever the stage runs:
# pinned to the 7th, every regeneration was stamped with a date it was not generated on --
# the defect Record 01's A-6 exists to catch -- and a horizon read as expiring on a date that
# would only hold had it been set on the 7th.
WRITTEN = date(2026, 10, 7)
TODAY = date.today()

_CACHE: dict[str, Any] = {}


def _expiry(days: int) -> dict[str, Any]:
    """When a horizon of this many calendar days ends: had it been set when the analysis was
    written, and if it is set today -- a horizon runs from the day it is set."""
    written = WRITTEN + timedelta(days=days)
    return {
        "days": days,
        "expires": str(written),
        "expires_if_set_today": str(TODAY + timedelta(days=days)),
        "lapsed_unset": written < TODAY,
    }


def at(path: str) -> Any:
    """Resolve "file.json: a.b.c" against the reports directory.

    The point of addressing figures this way rather than copying them is that the address is
    checkable. A test can re-resolve every path in the register and compare, so a number that
    changes upstream either updates here or fails there; it cannot quietly disagree.
    """
    fname, _, dotted = path.partition(":")
    fname, dotted = fname.strip(), dotted.strip()
    if fname not in _CACHE:
        _CACHE[fname] = json.loads((OUT / fname).read_text(encoding="utf-8"))
    node = _CACHE[fname]
    for part in dotted.split("."):
        if part == "":
            continue
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


# --------------------------------------------------------------------------- evidence classes
#
# What a claim rests on decides whether it survives the gate closing. The distinction that
# matters is not quality but subject: a figure measured on real public data is a fact about the
# world and stays true whether or not a partner ever appears, while a figure measured on the
# generated ledger is a fact about the generator. Audit 02 (F-3) established that the second
# kind cannot be repaired by more work of the same kind.
CLASSES = {
    "public": {
        "label": "measured on real public data",
        "survives": True,
        "because": "a fact about the world, true whether or not a partner appears",
    },
    "public_government": {
        "label": "measured on real public data from a government payer",
        "survives": True,
        "because": "true as measured, and generalises to commercial B2B only by assumption -- "
        "the gap F-6 names",
    },
    "generated": {
        "label": "measured on the generated ledger",
        "survives": False,
        "because": "a fact about the generator, not about invoices. F-3: the ledger cannot "
        "exhibit the defect real data shows, so agreement with it is not evidence",
    },
    "assumed": {
        "label": "computed from assumptions, not measured",
        "survives": False,
        "because": "stands as arithmetic and not as a finding. The inputs a partner would "
        "measure are the ones the conclusion is most sensitive to",
    },
    "design": {
        "label": "a design, not a measurement",
        "survives": True,
        "because": "publishable as a protocol. It simply never runs",
    },
}


def claim_register() -> list[dict[str, Any]]:
    """Every headline claim, what it rests on, and whether it outlives the gate."""
    # C-7's words are the provenance register's counts, like its figure: typed, they said 'ten of
    # twelve' while the figure beside them said a half, and both went stale as files were added.
    states = at("data/provenance.json: states")
    cannot = at("data/provenance.json: retention.files_that_cannot_be_refetched")
    copies = at("data/provenance.json: retention").get("second_copy") or []
    c7 = (
        f"{states.get('retrievable', 0)} of the {at('data/provenance.json: files_checked')} acquired files "
        f"checked can still be fetched from their publishers and {states.get('landing page only', 0)} more "
        f"by hand from a landing page; {len(cannot)} cannot"
        + (
            f", and both have had a verified second copy on the owner's drive since {copies[0]['date']}."
            if copies and len(copies) >= len(cannot)
            else "."
        )
    )
    rows = [
        # ---------------------------------------------------------------- survives
        (
            "C-1",
            "Payers persist: how late a company paid last period predicts how late it pays next.",
            "studies/results.json: uk.persistence_corr_late",
            "public",
            "The strongest single result in the project, on 105,445 usable reports from 9,546 "
            "companies in the UK register. Nothing about a partner changes it.",
        ),
        (
            "C-2",
            "The same persistence appears in a second national register, collected under "
            "different law.",
            "studies/au.json: persistence_corr_pct30",
            "public",
            "0.872 across 55,107 consecutive report pairs in the Australian register, against "
            "0.859 in the UK one. Two independent registers under different law agreeing is the "
            "premise the whole project rests on, and the reason it was judged feasible at all.",
        ),
        (
            "C-3",
            "A payment-terms reform moved reported lateness by a measurable amount.",
            "audits/hardening.json: uk.did.fe_did_coef",
            "public",
            "A natural experiment already in hand. The one causal estimate the project owns, and "
            "it is about disclosure rules rather than about chasing.",
        ),
        (
            "C-4",
            "Invoice-level lateness is predictable a year ahead of time on a real ledger: AUC "
            "0.833 in-year, 0.698 one year later.",
            "studies/drift.json: decay_by_model_age_years.auc.1.mean_auc",
            "public_government",
            "Five fiscal years, 4.19 million invoices. The headline result of the project if the "
            "gate closes, and the version a reader can check.",
        ),
        (
            "C-5",
            "What decays is the payer-side history, not the model: agency history loses 0.195 "
            "AUC across a year while payee history loses 0.054.",
            "studies/drift.json: what_decays.by_feature_set.exogenous_plus_agency.auc_lost",
            "public_government",
            "The finding that explains the decay rather than reporting it, and it is what makes "
            "the recalibration cadence an engineering decision instead of a guess.",
        ),
        (
            "C-6",
            "The ranking beats sorting by size on real data, and the two orderings trade against "
            "each other rather than one dominating.",
            "studies/ranking.json: the_trade_in_one_line",
            "public_government",
            "Step 11 took back A4's cleaner claim. The trade is the honest form and it survives "
            "intact, because it was measured on Oklahoma rather than on the generator.",
        ),
        (
            "C-7",
            c7,
            "data/provenance.json: retrievable_share",
            "public",
            "A fact about the sources, and the most time-sensitive item in this file. It gets "
            "worse while the project waits, not better.",
        ),
        # ---------------------------------------------------------------- does not survive
        (
            "C-8",
            "The work list's headline performance on a B2B ledger.",
            "solution/solution.json: test.auc",
            "generated",
            "Audit 02 (F-3) found this circular and it has been reported as such since. It is in "
            "this register to be retired explicitly, not to be defended.",
        ),
        (
            "C-9",
            "The product pays for itself as collector time saved above roughly 293,500 invoices "
            "a year.",
            "studies/cost.json: cases.oklahoma.breakeven_invoice_count_cross_year",
            "assumed",
            "Gate G2's answer, and the reason the project is a collector-time product rather "
            "than a working-capital one. It rests on four unmeasured inputs; see the loss below.",
        ),
        (
            "C-10",
            "Chasing an invoice changes when it is paid.",
            "plans/trial.json: protocol.estimand",
            "assumed",
            "S-7. Never claimed and still not claimed. The only reason the cost model has a "
            "benefit term at all, and the thing step 7 existed to measure.",
        ),
        (
            "C-11",
            "A trial that could detect the effect, if anyone ran it.",
            "plans/trial.json: protocol.duration.minimum_cycles",
            "design",
            "Step 6, finished 6 October. Publishable as a protocol with its power analysis, and "
            "more useful to a reader than a result would have been from the trial as first drawn.",
        ),
        # ---------------------------------------------------------------- added 19 October
        # Feasibility 02 found three more real invoice ledgers. Each claim below cites the weakest
        # ledger's figure, so the claim is as strong as its worst case rather than its best.
        (
            "C-12",
            "Payers persist at invoice level in every real ledger tested, not only Oklahoma's.",
            "studies/feasibility2.json: what_changes.headline.persistence_min",
            "public_government",
            "The premise had invoice-level evidence from one state government. It now has it from a "
            "city, a county and a city-parish too, each by the same rule; the figure is the weakest.",
        ),
        (
            "C-13",
            "The work list finds more late invoices than sorting by size on every real ledger tested.",
            "studies/feasibility2.json: what_changes.headline.auc_min",
            "public_government",
            "Four public payers of different kinds. On some, sorting by size points the wrong way, "
            "because those payers settle their large invoices first.",
        ),
        (
            "C-14",
            "On Los Angeles, where agreed terms are known, the 30-day convention overstates lateness several-fold.",
            "studies/feasibility2.json: what_changes.headline.terms_overstatement",
            "public_government",
            "The first lateness in the project measured against terms someone agreed. It shows the "
            "convention every Oklahoma figure uses can be badly wrong; how wrong it is for Oklahoma "
            "depends on Oklahoma's real terms, which are not published.",
        ),
    ]
    out = []
    for ref, claim, source, cls, note in rows:
        out.append(
            {
                "ref": ref,
                "claim": claim,
                "figure": at(source),
                "source": source,
                "evidence": cls,
                "evidence_means": CLASSES[cls]["label"],
                "survives_closure": CLASSES[cls]["survives"],
                "note": note,
            }
        )
    return out


def what_closure_costs() -> dict[str, Any]:
    """The loss, named precisely rather than regretted in general."""
    assumptions = at("studies/cost.json: assumption_register")
    unmeasured = {
        k: v["basis"] for k, v in assumptions.items() if v.get("standing") == "unmeasured"
    }
    steps = [s for s in at("plans/roadmap.json: steps") if s.get("needs_data") == "partner"]
    abandoned = [s for s in steps if s["status"] != "done"]
    findings = sorted({f for s in abandoned for f in s.get("closes", [])})
    return {
        "steps_abandoned": [
            {
                "id": s["id"],
                "title": s["title"],
                "effort": s["effort"],
                "risk_if_skipped": s["risk_if_skipped"],
            }
            for s in abandoned
        ],
        "findings_that_stay_open": findings,
        "findings_meaning": {
            "F-3": "the generated headline is circular -- the ledger cannot show the defect real "
            "data shows",
            "F-6": "no source is an invoice-level commercial B2B ledger, and the sources disagree "
            "on the base rate",
            "S-7": "nothing tests whether chasing an invoice changes when it is paid",
        },
        "unmeasured_cost_inputs": unmeasured,
        "why_that_matters": (
            f"The cost model has {len(assumptions)} inputs and {len(unmeasured)} of them are "
            "unmeasured, including the one the whole benefit term is proportional to. Gate G2's "
            "verdict -- sell collector time, not released cash -- is arithmetic on numbers only a "
            "partner can supply. It is not wrong; it is conditional, and closure makes the "
            "condition permanent."
        ),
        "the_honest_summary": (
            "Closure costs the project its commercial claim and none of its findings. What is "
            "lost is the ability to say the product is worth money. What is kept is everything "
            "about how B2B payment lateness behaves, which is the larger part of the work and "
            "the part a reader can verify."
        ),
    }


def the_gate_cannot_close_as_written() -> dict[str, Any]:
    """A defect in the gate, of the kind Audit 03 exists to find.

    G3's condition contains an undefined term, and the risk register asserts a mechanism that
    the condition's vagueness prevents. Both are checked here rather than asserted, because a
    claim about the project's own account of itself is exactly the class that was found rotting
    the registers in Audit 03.
    """
    gate = next(g for g in at("plans/plan.json: gates") if g["gate"] == "G3")

    # Checking for a digit is not good enough: "Entry to Phase B1" contains one, and the first
    # version of this check passed because of it. A horizon is a date or a duration the gate can
    # be measured against, so look for an ISO date in the gate and for a field that holds one.
    has_date = bool(re.search(r"\d{4}-\d{2}-\d{2}", json.dumps(gate)))
    has_horizon_field = [k for k in gate if re.search(r"horizon|deadline|expires|by_date", k, re.I)]
    # Where the word appears, not how often. A count is self-referential here: correcting the
    # risk register's wording added a mention, which immediately made a typed "once" wrong.
    horizon_mentions = sorted(
        f"{g['gate']}.{k}"
        for g in at("plans/plan.json: gates")
        for k, v in g.items()
        if isinstance(v, str) and re.search(r"horizon", v, re.I)
    )

    # The verdict rests on the gate alone. An earlier version of this check also string-matched
    # the risk register's mitigation for the phrase it used to assert, and then fired on the
    # corrected text that disclaims it -- a check that cannot tell a claim from a retraction is
    # measuring the wrong thing. Whether the gate specifies a horizon is a fact about the gate.
    gate_can_close = has_date or bool(has_horizon_field)
    span = at("records/timeline.json: span_days")
    track_a_days = at("plans/plan.json: track_a_work_days")
    horizon = gate.get("horizon")
    set_by = gate.get("horizon_set") or {}
    answered = gate.get("answered") or {}
    if horizon:
        set_on = date.fromisoformat(set_by.get("on", str(TODAY)))
        days = (date.fromisoformat(horizon) - set_on).days
        problem = (
            "G3 asks whether a partner is available 'within the horizon the project is willing to "
            "wait'. From the plan's writing until 30 October 2026 the horizon was never given a value, "
            "so the gate had no condition that could be met or missed. The owner set it then: "
            f"{horizon}, {days} days on. The gate can now close -- with a signed agreement by that "
            "date, or without one, when the no-partner branch is taken."
        )
    else:
        problem = (
            "G3 asks whether a partner is available 'within the horizon the project is willing "
            "to wait'. The horizon is never given a value, so the gate has no condition that can "
            "be met or missed. It cannot close; it can only stay open."
        )
    return {
        "problem": problem,
        "checked": {
            "gate_when": gate["when"],
            "gate_when_is_a_phase_reference_not_a_date": not has_date,
            "gate_has_a_field_holding_a_horizon": bool(has_horizon_field),
            "gate_fields_that_invoke_a_horizon": horizon_mentions,
            "where_it_is_given_a_value": (
                f"the gate's own horizon field: {horizon}, set by {set_by.get('by', 'the owner')} on "
                f"{set_by.get('on')} -- '{set_by.get('in_their_words', '')}'"
                if horizon
                else "nowhere. The condition is invoked and never set."
            ),
            "horizon": horizon,
            "answered": answered or None,
            "verdict": "the gate has no closeable condition"
            if not gate_can_close
            else "the gate names a horizon and can close",
            "risk_register_corrected": (
                "Until 7 October 2026 the mitigation for 'no partner ever materialises' read "
                "that G3 'forces the decision at a date instead of letting it drift'. No date "
                "existed. The wording now says so, which was a repair rather than a decision."
            ),
        },
        "consequence": (
            "The risk register's mitigation for 'no partner ever materialises' is that G3 forces "
            "the decision at a date instead of letting it drift. For as long as no date existed the "
            "mitigation was the drift it was written to prevent -- the shape of the defects Audit 03 "
            "found. With the owner's date it is true: on that day the project takes the no-partner "
            "branch unless a partner has signed."
            if horizon
            else "The risk register's mitigation for 'no partner ever materialises' is that G3 "
            "'forces the decision at a date instead of letting it drift'. With no date, the "
            "mitigation is the drift it was written to prevent. This is the same shape as the "
            "defects Audit 03 found: the project's account of itself describing a control that "
            "the repository does not contain."
        ),
        "candidate_horizons": [
            {
                "horizon": "one Track A again",
                "working_days": track_a_days,
                **_expiry(round(track_a_days * 7 / 5)),
                "argument": "the time it took to build everything the gate is waiting to use. "
                "Symmetrical, and short enough that the answer is still about this project.",
            },
            {
                "horizon": "the project's own span so far",
                "working_days": None,
                **_expiry(span),
                "argument": f"{span} calendar days from first acquisition to Track A complete. "
                "Doubling the elapsed project to wait for one input is already generous.",
            },
            {
                "horizon": "one quarter",
                "working_days": None,
                **_expiry(90),
                "argument": "the conventional review cadence, and long enough for an "
                "introduction to turn into an agreement. The cost is in the retention risk "
                "below, which is the only thing that decays while waiting.",
            },
        ],
        "where_the_anchors_agree": _horizon_convergence(track_a_days, span),
        "recommendation": (
            "The date is written into the gate. Which date was a judgement about how much a partner "
            "is worth waiting for, and the owner made it, later than any candidate below: the "
            "registers can say what waiting costs -- the retention risk, step 17's copy -- and not "
            "what a partner is worth."
            if horizon
            else "Set a date and write it into the gate. Which date is a judgement about how much a "
            "partner is worth waiting for, which is the owner's to make and not a thing to "
            "derive from a register. What is not a judgement is that the field should hold a "
            "value: an open-ended gate is indistinguishable from an abandoned one, and the "
            "difference matters only if it is written down."
        ),
        "whose_decision": (
            f"the owner's, taken on {set_by.get('on')}: {horizon}."
            + (
                f" On {answered['on']} the owner answered the gate before it: {answered['answer']}, "
                f"so {answered['taken']} is taken."
                if answered
                else ""
            )
            if horizon
            else "the owner's. This file states the defect and the options, and does not pick one."
        ),
        "fixed_meanwhile": (
            "The risk register's mitigation no longer claims a date the gate does not set. That "
            "much was a false statement about the repository rather than a decision, so it was "
            "corrected."
        ),
    }


def _gate_answered() -> dict | None:
    gate = next(g for g in at("plans/plan.json: gates") if g["gate"] == "G3")
    return gate.get("answered")


def _gate_horizon() -> str | None:
    gate = next(g for g in at("plans/plan.json: gates") if g["gate"] == "G3")
    return gate.get("horizon")


def _horizon_convergence(track_a_days: int, span: int) -> str:
    """Two of the three anchors land on the same date, so say so.

    The time Track A took to build and the project's whole elapsed span come out equal, which
    looks like a duplicated row unless it is pointed at. Computed rather than asserted, because
    if either number moves the sentence should stop claiming they agree.
    """
    as_calendar = round(track_a_days * 7 / 5)
    if as_calendar != span:
        return (
            f"The anchors disagree: Track A's {track_a_days} working days is about "
            f"{as_calendar} calendar days against the project's {span}."
        )
    return (
        f"Two of the three arrive at the same date by different routes. Track A's "
        f"{track_a_days} working days is about {as_calendar} calendar days, and the project's "
        f"entire span from first acquisition to Track A complete is {span}. The build time and "
        f"the elapsed time agree, which is a mild argument for that date: it is both as long as "
        f"the work took and as long as the project has existed."
    )


def what_the_project_becomes() -> dict[str, Any]:
    """The Oklahoma series promoted from supporting evidence to the headline."""
    years = at("studies/drift.json: per_year")
    span = at("studies/drift.json: span")
    return {
        "headline": (
            "A multi-year, invoice-level study of payment lateness on a real ledger, with a "
            "ranking that beats the obvious heuristic and a measured account of what decays and "
            "why."
        ),
        "scale": {
            "fiscal_years": span["years"],
            "first": span["first"],
            "last": span["last"],
            "invoices": sum(y["invoices"] for y in years),
            "value_total_usd": sum(y["value_total"] for y in years),
        },
        "why_this_is_the_headline": (
            "After Phase A2 the project had a real-data study it did not need a partner for, and "
            "it kept presenting that study as scaffolding for a synthetic headline that Audit 02 "
            "then found circular. Closure removes the circular one and promotes what was always "
            "the stronger claim. A reader can download the same files and check it."
        ),
        "what_it_is_not": (
            "A study of commercial B2B trade credit. The payer is a US state government, its "
            "terms are statutory rather than negotiated, and its median invoice is small. F-6 "
            "stays open and the generalisation stays an assumption, stated next to the number "
            "rather than in a footnote."
        ),
        "claims_retired": [
            c["ref"] for c in claim_register() if not c["survives_closure"] and c["ref"] == "C-8"
        ],
    }


def _pieces() -> list[dict[str, Any]]:
    """The four pieces the branch's engineering action needs, each tested against the repository."""
    from shironeko.paths import PROJECT_ROOT

    spec = [
        (
            "a generic ledger schema",
            "src/shironeko/data/ledger_schema.py",
            "the four that exist are shaped to IBM, the UK register, Oklahoma and the Australian "
            "register; none is the shape an accounts-receivable export arrives in",
        ),
        (
            "a loader that takes the schema rather than a named source",
            "src/shironeko/data/ledger_adapter.py",
            "maps a reader's columns, derives what it can, and reports what it had to assume",
        ),
        (
            "one entry point from file to answer",
            "scripts/solution/b2b7_evaluate_ledger.py",
            "loader, leakage check on their own data, features, model, and the comparison against "
            "sorting by size that a supplier actually wants",
        ),
        (
            "a worked example on public data",
            "reports/b2b7/solution/ledger_demo.json",
            "so the output can be read before anybody trusts it on their own ledger",
        ),
    ]
    out = []
    for what, path, why in spec:
        p = PROJECT_ROOT / path
        out.append(
            {
                "piece": what,
                "path": path,
                "built": p.exists(),
                "why": why,
            }
        )
    return out


def startable_now() -> dict[str, Any]:
    """The part of the branch that is work rather than writing.

    Of the four bullets in the no-partner branch, three are publishing and one is engineering.
    The engineering one is not blocked by G3 at all -- which means it is startable today, and
    the branch's own argument is that it is the most likely route to the partner the gate is
    waiting for.
    """
    fields = at("plans/roadmap.json: partner_fields")
    missing = [f for f in fields if "MISSING" in f["availability"]]
    return {
        "the_observation": (
            "Three of the four no-partner actions are writing. The fourth -- make the work list "
            "runnable on a reader's own ledger -- is engineering, and nothing about it needs a "
            "partner. It could have been started at any point in Track A."
        ),
        "what_exists": [
            "four source-specific pandera schemas and their loaders, validated",
            "the leakage tests, the payer-disjoint guard and the rolling-origin evaluation",
            "calibration maintenance with thresholds that cite measurements (Runbook 01)",
            "a run ledger, a pinned environment and a lockfile",
        ],
        # Measured, not listed. The four pieces were specified here on 7 October and built on
        # 15 October, and a hand-written "still missing" list would have gone stale the moment
        # they landed -- which is the defect Audit 03 exists to catch, in this very file.
        "the_four_pieces": _pieces(),
        "the_field_problem": {
            "groups_specified": len(fields),
            "groups_missing_from_every_public_source": len(missing),
            "detail": missing,
            "why_it_matters": "a generic schema has to decide what is required and what is "
            "optional, and the fields that are missing everywhere are the ones the model would "
            "most like to have. Making them optional is the difference between a schema a "
            "supplier can satisfy and one that rejects their export.",
        },
        "why_it_is_the_best_move_under_closure": (
            "It converts the project from something that needs a partner into something a "
            "partner could try without an agreement, which is both the useful outcome and, as "
            "the branch itself argues, the most likely way of eventually getting one. It is also "
            "the only item here whose completion is measurable."
        ),
    }


def cost_of_waiting() -> dict[str, Any]:
    """What degrades while the gate stays open, which is the argument for setting a date."""
    ret = at("data/provenance.json: retention")
    files = ret["files_that_cannot_be_refetched"]
    return {
        "the_only_thing_that_decays": (
            "Not the findings -- they are measurements and they keep. What decays is the ability "
            "to re-obtain the inputs."
        ),
        "files_that_cannot_be_refetched": len(files),
        "copies_known_to_exist": [f.get("copies_known_to_exist") for f in files],
        "bytes_held_in_one_place": at("data/provenance.json: bytes_held.total"),
        "what_rests_on_them": [c for f in files for c in f.get("what_rests_on_it", [])],
        "position": ret["position"],
        "the_argument_for_a_date": (
            "An open gate costs nothing per day except the standing risk that the two "
            "unretrievable datasets are lost from the one machine holding them, taking the "
            "persistence correlations and the reform effect with them. That risk is flat in "
            "time, so waiting is cheap and waiting indefinitely is not. It is a reason to set a "
            "horizon rather than a reason to make it short."
        ),
    }


def re_entry() -> dict[str, Any]:
    """Closure should not be a one-way door, and some of it expires."""
    return {
        "principle": (
            "If a partner appears after closure, most of the work is still good and a specific "
            "part of it is not. Writing down which is which now is cheaper than deciding it "
            "under the enthusiasm of a signed agreement."
        ),
        "still_valid_without_rework": [
            "every public-data finding in the claim register, C-1 to C-7",
            "the loaders, schemas, leakage tests and the payer-disjoint guard",
            "the trial protocol's structure: rate primary, within-payer assignment, value "
            "secondary and underpowered, spillover held out",
        ],
        "must_be_re_run_before_being_quoted": [
            {
                "item": "every number in the trial protocol",
                "why": "all of them are sized on the generated ledger's dispersion. The caveat "
                "is already in trial.json: the first thing to do with a partner's book is "
                "re-run that file against their numbers rather than inherit these.",
                "source": "plans/trial.json: assumptions.caveat",
            },
            {
                "item": "the cost model's break-even",
                "why": "the four unmeasured inputs become measurable, and the capacity case is "
                "the one G2 answered on. A partner's own chase cost and success rate replace "
                "assumptions, and the verdict can move either way.",
                "source": "studies/cost.json: gate_g2.verdict",
            },
            {
                "item": "the calibration cadence",
                "why": "measured on a government payer whose base rate moved with a statutory "
                "regime. A commercial book's drift has no reason to match it.",
                "source": "studies/drift.json: recommendations",
            },
        ],
        "what_closure_does_not_do": (
            "It does not delete the partner steps or the trial protocol. Steps 1 and 7 stay in "
            "the roadmap as not done with the reason recorded, which is what makes re-entry a "
            "resumption rather than a restart."
        ),
    }


def executed() -> list[dict[str, Any]]:
    """Each of the branch's four actions, and whether the repository shows it carried out.

    Once the owner answered the gate the branch stopped being a plan, and a plan said to be
    executed has to say where -- so each action is measured, the way a step's definition of done
    is, rather than declared."""
    from shironeko.paths import PROJECT_ROOT

    readme_path = PROJECT_ROOT.parent / "README.md"
    readme = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""
    headline = next((ln for ln in readme.splitlines() if ln.startswith("| **Headline** |")), "")

    def built(stem: str) -> bool:
        return any((PROJECT_ROOT / "docs").rglob(f"{stem}-*.docx"))

    return [
        {
            "action": "publish what is evidenced, and say exactly what is not",
            "done": built("Feasibility-04") and built("OKSeries-02"),
            "evidence": "Feasibility 04, the ranking on every public ledger held, and OKSeries 02, the long series -- each with its limits beside its numbers",
        },
        {
            "action": "make the Oklahoma series the headline",
            "done": "Oklahoma" in headline,
            "evidence": "README.md, its Headline row",
        },
        {
            "action": "make the work list something a reader can run on their own ledger",
            "done": (PROJECT_ROOT / "scripts" / "solution" / "b2b7_evaluate_ledger.py").exists()
            and (PROJECT_ROOT / "src" / "shironeko" / "data" / "ledger_schema.py").exists()
            and (OUT / "studies" / "public_ledgers.json").exists(),
            "evidence": "scripts/solution/b2b7_evaluate_ledger.py over the schema in src/shironeko/data/ledger_schema.py, run as a reader would on every public ledger held (studies/public_ledgers.json)",
        },
        {
            "action": "leave the intervention question open and labelled",
            "done": "the one claim the project does not make" in readme,
            "evidence": "README.md: whether chasing changes a payment date (S-7) is named as the one claim the project does not make",
        },
    ]


def main() -> None:
    t0 = time.time()
    claims = claim_register()
    survives = [c for c in claims if c["survives_closure"]]
    doc = {
        "what": "the no-partner branch made specific: what the project becomes if gate G3 closes",
        "why": (
            "The branch was written before the answer was known, which is the right time to "
            "write it and the wrong time to leave it as four bullets. Asked on 7 October 2026 "
            "with no partner available, this resolves it against the registers."
        ),
        "generated": str(TODAY),
        "written": str(WRITTEN),
        "status_of_the_gate": (
            f"closed on {_gate_answered()['on']} by the owner: {_gate_answered()['answer']} -- "
            f"'{_gate_answered()['in_their_words']}' -- so the no-partner branch is taken, executed "
            "now rather than documented against a possibility. Steps 1 and 7 are retired with the gate."
            if _gate_answered()
            else f"open until {_gate_horizon()}: no partner is available yet. Without a signed agreement "
            "by then, the no-partner branch is taken; until then it is documented, not executed."
            if _gate_horizon()
            else "open and unanswered, not closed. No partner is available yet; the branch is "
            "documented against the possibility, not executed."
        ),
        "the_gate_cannot_close_as_written": the_gate_cannot_close_as_written(),
        "claim_register": claims,
        "evidence_classes": CLASSES,
        "survival": {
            "claims": len(claims),
            "survive": len(survives),
            "retired": len(claims) - len(survives),
            "in_one_line": (
                f"{len(survives)} of {len(claims)} headline claims outlive the gate closing. The "
                "ones that do not are the synthetic headline and the commercial case -- which is "
                "to say the project keeps what it measured and loses what it hoped."
            ),
        },
        "what_closure_costs": what_closure_costs(),
        "what_the_project_becomes": what_the_project_becomes(),
        "startable_now": startable_now(),
        "cost_of_waiting": cost_of_waiting(),
        "re_entry": re_entry(),
        "do": at("plans/plan.json: no_partner_branch.do"),
        "executed": executed() if _gate_answered() else [],
        "principle": at("plans/plan.json: no_partner_branch.principle"),
        "runtime_s": round(time.time() - t0, 1),
    }
    path = OUT / "plans" / "closure.json"
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    g = doc["the_gate_cannot_close_as_written"]["checked"]
    print(
        f"G3: horizon invoked at {g['gate_fields_that_invoke_a_horizon']}, never set -> {g['verdict']}"
    )
    print(doc["survival"]["in_one_line"])
    print(
        f"abandoned: steps {[s['id'] for s in doc['what_closure_costs']['steps_abandoned']]}, "
        f"findings {doc['what_closure_costs']['findings_that_stay_open']} stay open"
    )
    print(f"wrote {path} in {doc['runtime_s']}s")
    record(
        "closure",
        {
            "claims": len(claims),
            "survive": len(survives),
            "gate_has_a_horizon": bool(g["gate_has_a_field_holding_a_horizon"]),
        },
    )


if __name__ == "__main__":
    main()
