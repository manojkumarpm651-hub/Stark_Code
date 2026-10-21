# ruff: noqa: E501
"""What is done, measured from the repository rather than recorded by hand.

Audit 03 (V-2) found five of the roadmap's ten steps complete and all five still marked open.
Nothing had gone wrong in the work; the status was a string somebody had to remember to change,
and nobody did. A green register is worse than no register, because it answers.

So status stops being a field and becomes a measurement. Each step's ``done_when`` from the
roadmap is split into clauses a file can answer -- does the loader carry both layouts, does the
work list have a basis column, does a test assert an AUC floor -- and the status is whether they
all hold. The clause text is quoted from the roadmap so the predicate is tested against the
project's own definition of done and not against a later, more convenient one.

This is the same move the monitor's thresholds made: a number that cites a measurement is only
honest if changing the measurement changes the number.

    from shironeko.progress import step_status, phase_status
    step_status()[5]["status"]   # 'done', 'part done' or 'not done'

Some steps are not answerable this way and say so. Steps 1 and 7 need a partner's ledger, so their
predicate is the absence of partner data, which is a gate question rather than a defect; step 21
waits on a decision that is the owner's. Step 17 is deferred by the owner, and a deferred step
measured as not done is agreement, not a finding.

The same measurement runs one level up. ``stage_status`` reads the lifecycle in the owner's terms
-- problem statement, data planning, requirement analysis, design, build, validation, operation --
with each closed stage's exit clauses measured like a step's, so a stage closed by decision and
then contradicted by the repository says so instead of staying closed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from shironeko.paths import PROJECT_ROOT, REPORTS

REPO_ROOT = PROJECT_ROOT.parent
B = REPORTS / "b2b7"
SRC = PROJECT_ROOT / "src" / "shironeko"
SCRIPTS = PROJECT_ROOT / "scripts"
DOCS = PROJECT_ROOT / "docs"
BUILDERS = SCRIPTS / "documents"
TESTS = PROJECT_ROOT / "tests"
SERIES_MANIFEST = PROJECT_ROOT / "data" / "raw" / "b2b7" / "us_ap_series" / "MANIFEST.json"

# which phase of the execution plan each step belongs to, from plan.json
PHASE_OF_STEP = {
    9: "A1",
    3: "A1",
    2: "A2",
    5: "A3",
    8: "A3",
    4: "A4",
    # A6 is what phases A4 and A5 generated. Track A read as complete with all four of these
    # outstanding, because a finding does not become a step by itself and nothing in the process
    # made it one.
    11: "A6",
    12: "A6",
    13: "A6",
    14: "A6",
    10: "A5",
    # A7 is what building the generic ledger tool generated on 16 October -- the same shape as
    # A6, where finishing a piece of work produced findings and nothing in the process turned
    # them into steps. None of the three needs a partner.
    15: "A7",
    16: "A7",
    17: "A7",
    1: "B1",
    6: "B2",
    7: "B2",
    # D1 is the design stage, opened on 20 October 2026 when the owner closed problem statement,
    # data planning and requirement analysis. Track D, because it is neither the no-partner
    # analysis of Track A nor the partner-gated work of Track B.
    18: "D1",
    19: "D1",
    20: "D1",
    21: "D1",
    22: "D1",
    23: "D1",
}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _partner_data() -> list[str]:
    root = PROJECT_ROOT / "data" / "raw"
    if not root.exists():
        return []
    return [p.name for p in root.rglob("*") if p.is_file() and "partner" in p.name.lower()]


def _worklist_columns() -> list[str]:
    folder = B / "solution"
    csvs = sorted(folder.glob("worklist_*.csv")) if folder.exists() else []
    if csvs:
        return csvs[0].read_text(encoding="utf-8").splitlines()[0].split(",")
    # the work lists are regenerable and were pruned from git; fall back to what builds them
    return re.findall(r'"([a-z_]+)",', _read(SRC / "models" / "worklist.py"))


def _mentions(pattern: str) -> list[str]:
    """Source files matching ``pattern``, excluding the scripts that only describe the project."""
    meta = {
        "b2b7_audit2.py",
        "b2b7_audit3.py",
        "b2b7_roadmap.py",
        "b2b7_plan.py",
        "b2b7_timeline.py",
    }
    hits = []
    for d in (SCRIPTS, SRC):
        for f in d.rglob("*.py"):
            if "__pycache__" in str(f) or f.name in meta or f.name == "progress.py":
                continue
            if BUILDERS in f.parents:  # a document describing a thing is not the thing
                continue
            if re.search(pattern, f.read_text(encoding="utf-8"), re.I):
                hits.append(f.name)
    return sorted(hits)


def clauses() -> dict[int, dict[str, bool]]:
    """Each step's done_when, split into clauses the repository can answer."""
    loaders = _read(SRC / "data" / "loaders.py")
    worklist = _read(SRC / "models" / "worklist.py")
    behaviour = _read(BUILDERS / "build_behaviour_01.py")
    fixture_test = _read(TESTS / "library" / "test_ci_fixture.py")
    workflow = next((REPO_ROOT / ".github" / "workflows").glob("*.yml"), None)
    ci = _read(workflow) if workflow else ""
    series = _json(SERIES_MANIFEST)
    drift_rec = _json(B / "studies" / "drift.json").get("recommendations", {})
    monitor = _json(B / "solution" / "monitor.json")
    cols = _worklist_columns()
    design = _json(B / "design" / "design.json")
    design_checks = design.get("checks", {})
    reqs, comps, decisions = (
        design.get(k, []) for k in ("requirements", "components", "decisions")
    )
    changed = [c for c in comps if c.get("state") != "exists"]

    return {
        1: {
            "a partner accounts-receivable export loads through a validated schema": bool(
                _partner_data()
            ),
        },
        2: {
            "a harmonising loader reads both published layouts": "OK_SERIES_LAYOUTS" in loaders,
            "the series spans at least five fiscal years": len(series.get("comparable_years", []))
            >= 5,
            "the thresholds and the retraining interval are set from the measured movement": bool(
                drift_rec.get("base_rate_alert_relative")
            )
            and bool(drift_rec.get("retrain_interval_years")),
        },
        3: {
            "the work list carries a known-payer and an unseen-payer figure": "basis" in cols
            and "known_payer" in cols,
            "low-history payers route to a credit-control rule": "MIN_HISTORY" in worklist
            and "new customer" in worklist,
        },
        4: {
            "cost per chase, uplift per chase, cost of capital and the cost of a wasted chase are named": bool(
                _mentions(r"cost_per_chase|uplift_per_chase|cost of capital")
            ),
            "the assumptions are varied and the break-even is explicit": bool(
                _mentions(r"break_?even")
            ),
        },
        5: {
            "each retrain reports PSI, the base rate against the calibration rate, and top-decile calibration": (
                SRC / "monitoring.py"
            ).exists(),
            "with thresholds set from the drift measured in step 2": bool(monitor.get("thresholds"))
            and bool(monitor.get("threshold_provenance")),
        },
        6: {
            # Four clauses, one per thing the done_when names, because a single flag could be
            # satisfied by a protocol that had three of the four. Hardcoded False until phase A6
            # found the step mis-gated: the protocol is a document and needed no partner.
            "a rate primary endpoint": _json(B / "plans" / "trial.json")
            .get("protocol", {})
            .get("primary_endpoint", {})
            .get("measure", "")
            .startswith("share"),
            "value capped at the 95th percentile as an underpowered secondary": "underpowered"
            in _json(B / "plans" / "trial.json")
            .get("protocol", {})
            .get("secondary_endpoint", {})
            .get("status", ""),
            "randomisation within payer rather than between collectors": "payer"
            in _json(B / "plans" / "trial.json").get("protocol", {}).get("unit_of_assignment", ""),
            "at least three collections cycles": (
                _json(B / "plans" / "trial.json")
                .get("protocol", {})
                .get("duration", {})
                .get("minimum_cycles")
                or 0
            )
            >= 3,
        },
        7: {
            "the partner records contact events against invoices": False,
        },
        8: {
            "a small committed fixture derived from the real loaders": any(
                (TESTS / "fixtures").glob("*.parquet")
            ),
            "plus a minimum-AUC test": "AUC_FLOOR" in fixture_test,
            "run on every push": "pytest" in ci and "push" in ci,
        },
        9: {
            "Section 3.5 and the scorecard are rebuilt from hardening.json": "hardening.json"
            in behaviour,
            "M10 is reclassified as selection-dominated": "selection" in behaviour.lower(),
        },
        11: {
            "the work list can be built on either ordering": "ORDERINGS" in worklist
            or "rank_by" in worklist,
            "each ordering carries its cross-year evidence and the choice is recorded": bool(
                _json(B / "studies" / "ranking.json").get("decision")
            ),
        },
        12: {
            "the search is repeated over at least three seeds and two tuning years": (
                len(
                    _json(B / "studies" / "validation.json")
                    .get("search_repeats", {})
                    .get("seeds", [])
                )
                >= 3
                and len(
                    _json(B / "studies" / "validation.json")
                    .get("search_repeats", {})
                    .get("tuning_years", [])
                )
                >= 2
            ),
            "the effects are reported as spreads with a stated adoption decision": bool(
                _json(B / "studies" / "validation.json").get("adoption_decision")
            )
            and "min"
            in _json(B / "studies" / "validation.json")
            .get("search_repeats", {})
            .get("next_year_gain", {}),
        },
        13: {
            "a second copy exists off this machine, or the limit is stated in print": bool(
                _json(B / "data" / "provenance.json").get("retention")
            ),
        },
        14: {
            "the guard runs across every year of the series with intervals": len(
                _json(B / "studies" / "validation.json").get("payer_disjoint", {})
            )
            >= 5,
            "the trend is confirmed or dismissed in writing": bool(
                _json(B / "studies" / "validation.json").get("payer_identity_verdict")
            ),
        },
        15: {
            # Deliberately keyed to the *spread*, not to the existence of a second run. A single
            # extra draw reported as a point estimate would satisfy a laxer predicate while
            # repeating the mistake the step exists to correct.
            # Counts *real* ledgers, not ledger names. The first version counted distinct names,
            # and IBM's accounts-receivable sample would have ticked it -- but the project's own
            # manifest records IBM as demonstration data, "fine for feasibility, not for ...
            # commercial claims". The step was written on 16 October believing IBM qualified;
            # it does not, and the predicate was corrected on the 18th before any result existed
            # so that the correction could not be shaped by what the result turned out to be.
            "run on a second real invoice-level ledger": len(
                {
                    r.get("ledger")
                    for r in _json(B / "studies" / "transfer.json").get("draws", [])
                    if r.get("ledger") and r.get("real") is True
                }
            )
            >= 2,
            # Oklahoma's, by name. Design E added municipal cohort pairs on 19 October; counting
            # any draw with a year pair would let another ledger's years satisfy a clause about
            # Oklahoma's.
            "run across at least three Oklahoma year pairs": sum(
                1
                for r in _json(B / "studies" / "transfer.json").get("draws", [])
                if r.get("year_pair") and str(r.get("ledger", "")).startswith("Oklahoma")
            )
            >= 3,
            "the spread is reported rather than a single number": bool(
                _json(B / "studies" / "transfer.json").get("spread")
            ),
            "the direction is confirmed or withdrawn in writing": bool(
                _json(B / "studies" / "transfer.json").get("verdict")
            ),
        },
        16: {
            # The built document, not merely its generator. The first version of this predicate
            # checked that build_okseries_01.py existed, and read the step as done the moment the
            # source was written and before it had ever run -- a generator that crashed would
            # still have counted.
            "a document reports the series as its own result": any(
                DOCS.rglob("OKSeries-01-*.docx")
            ),
            "it is generated from drift.json and results.json": all(
                s in _read(BUILDERS / "build_okseries_01.py")
                for s in ("drift.json", "results.json")
            ),
            "F-6 is stated beside the numbers": "F-6" in _read(BUILDERS / "build_okseries_01.py"),
        },
        17: {
            # Either branch satisfies it: a copy made, or a decision recorded. What is not
            # allowed is neither, which is the state step 13 left behind.
            "the exposure is closed or formally accepted": bool(
                _json(B / "data" / "provenance.json").get("retention", {}).get("second_copy")
                or _json(B / "data" / "provenance.json")
                .get("retention", {})
                .get("decision_not_to_copy")
            ),
        },
        10: {
            # Four clauses, because the done_when names four capabilities. The first version was
            # one clause matching any of dvc, mlflow or optuna, which an unused import would have
            # satisfied -- and phase A5 declined two of those three on evidence, so a predicate
            # keyed to the tools would have read as failure where the capability was delivered.
            "raw data versioned": bool(_json(B / "data" / "provenance.json").get("files_checked")),
            "runs tracked": (SRC / "runs.py").exists() and (B / "records" / "runs.jsonl").exists(),
            "the hyperparameter search uses the rolling-origin objective": bool(
                _json(B / "studies" / "validation.json").get("search", {}).get("objective")
            ),
            "payer-disjoint evaluation is a pipeline stage rather than an audit script": (
                "b2b7_validate.py" in _read(SCRIPTS / "b2b7_pipeline.py")
                and bool(_json(B / "studies" / "validation.json").get("payer_disjoint"))
            ),
        },
        # The design stage. design.json resolves every address it carries and records its own
        # checks; tests/scripts/test_design.py resolves them again, so a predicate reading a
        # check here is reading something that is itself checked.
        18: {
            "every requirement cites the field, constant or test that set it, and every citation resolves": bool(
                reqs
            )
            and bool(design_checks.get("every_address_resolves"))
            and bool(design_checks.get("every_cited_test_exists")),
            "each is marked met, to be designed, or waiting on a partner": bool(reqs)
            and all(r.get("status") in ("met", "to design", "waits on a partner") for r in reqs),
        },
        19: {
            "every component names what it takes, what it gives, and what implements it or that it is new": bool(
                comps
            )
            and all(
                c.get("inputs")
                and c.get("outputs")
                and (c.get("implemented_by") or c.get("state") == "new")
                for c in comps
            ),
            "every implementing module exists": bool(
                design_checks.get("every_implementing_path_exists")
            ),
            "every requirement is served by at least one component": bool(
                design_checks.get("every_requirement_is_served")
            ),
            "Design 01 publishes the architecture with its data flow": any(
                DOCS.rglob("Design-01-*.docx")
            )
            and (REPORTS / "figures" / "b2b7" / "design" / "design1_architecture.png").exists(),
        },
        20: {
            "each decision states the options weighed, the measurement that chose and what would reverse it": bool(
                decisions
            )
            and bool(design_checks.get("every_decision_weighs_options")),
            "every measurement a decision cites resolves": bool(decisions)
            and bool(design_checks.get("every_address_resolves")),
        },
        21: {
            "the owner's choice of delivery surface is recorded in design.json": bool(
                design.get("delivery", {}).get("owner_choice")
            ),
        },
        22: {
            "each component that is new, moves or extends has an interface, the tests that will prove it and the requirement it serves": bool(
                changed
            )
            and all(c.get("interface") and c.get("tests") and c.get("serves") for c in changed),
        },
        23: {
            "every requirement traces to a component and to a test, written or planned": bool(
                design.get("traceability", {}).get("complete")
            ),
            "a review of the design against the requirements finds nothing untraced": design.get(
                "review", {}
            ).get("untraced")
            == [],
        },
    }


# Why a step cannot start. Kept apart from a step that could start and has been put off, because
# the two answer different questions and conflating them made the register report no next phase
# at all once phase A4 closed: A5 is a choice, not a blockage.
BLOCKED = {
    1: "needs a partner ledger (gate G3), so the predicate is the absence of partner data",
    # 6 is not here any more: its done_when is a protocol document -- a rate primary endpoint, a
    # capped value secondary, within-payer randomisation, three cycles -- and that can be written
    # and reviewed before a partner exists. Only running it needs one, which is step 7.
    7: "needs the partner to record contact events (gate G3)",
    # Step 15 is no longer here. On 18 October its last clause -- a second *real* invoice-level
    # ledger -- was recorded as waiting on the partner, because IBM's sample is demonstration
    # data and nothing else was held. On 19 October Feasibility 02 found three real municipal
    # ledgers and design E met the clause on them, without the clause being rewritten: the bar
    # stayed where it was and new evidence cleared it. The predicate is unchanged.
    # 21 is not here any more: on 21 October the owner chose the local batch tool, and the choice
    # is recorded in design.json, which is what the step's predicate reads.
}
# Startable today, and deliberately not started.
DEFERRED = {
    10: "deferred by Audit 02 (S-5): hygiene, ranked below the items that carry risk",
    # Recorded here on 20 October. The decision was made on 19 October and lived only in the
    # README and a timeline event, so the register still offered step 17 as the next thing to do.
    17: "deferred by the owner on 19 October 2026: the project is to be copied to an external drive, where b2b7_retention.py --copy-to records and verifies the copy",
}


def step_status() -> dict[int, dict]:
    """Measured status per roadmap step: done, part done or not done, with the clauses."""
    out = {}
    for sid, parts in clauses().items():
        status = (
            "done" if all(parts.values()) else ("part done" if any(parts.values()) else "not done")
        )
        out[sid] = {
            "status": status,
            "clauses": parts,
            "unmet": [k for k, v in parts.items() if not v],
            "phase": PHASE_OF_STEP.get(sid),
            "blocked": BLOCKED.get(sid, ""),
            "deferred": DEFERRED.get(sid, ""),
        }
    return out


def phase_status() -> dict[str, dict]:
    """A phase is done when every step in it is. Derived, so it cannot disagree with the steps."""
    steps = step_status()
    phases: dict[str, dict] = {}
    for sid, s in steps.items():
        ph = s["phase"]
        if not ph:
            continue
        phases.setdefault(ph, {"steps": [], "statuses": []})
        phases[ph]["steps"].append(sid)
        phases[ph]["statuses"].append(s["status"])
    for rec in phases.values():
        st = rec.pop("statuses")
        # Blocked and deferred are judged on the steps that remain, not on all of them. The first
        # version asked whether *every* step in a phase was blocked, so a phase with one step done
        # and the rest waiting on a partner read as startable: B2 carried step 6 done and step 7
        # partner-gated, and the summary named B2 as the next phase for days while nothing in it
        # could be advanced. Found on 18 October by reasoning about step 15, whose last clause
        # needs a second real ledger -- which is to say a partner -- and which would have made
        # phase A7 read as startable for ever once its other two steps were done.
        remaining = [sid for sid, s in zip(rec["steps"], st, strict=True) if s != "done"]
        rec["steps"] = sorted(rec["steps"])
        rec["status"] = (
            "done"
            if all(s == "done" for s in st)
            else ("part done" if any(s != "not done" for s in st) else "not done")
        )
        rec["remaining"] = sorted(remaining)
        rec["blocked"] = bool(remaining) and all(BLOCKED.get(s) for s in remaining)
        rec["deferred"] = bool(remaining) and all(DEFERRED.get(s) for s in remaining)
    return dict(sorted(phases.items()))


def summary() -> dict:
    steps, phases = step_status(), phase_status()
    return {
        "measured": str(__import__("datetime").date.today()),
        "steps_done": sorted(s for s, v in steps.items() if v["status"] == "done"),
        "steps_part_done": sorted(s for s, v in steps.items() if v["status"] == "part done"),
        "steps_not_done": sorted(s for s, v in steps.items() if v["status"] == "not done"),
        "phases_done": [p for p, v in phases.items() if v["status"] == "done"],
        "phases_open": [p for p, v in phases.items() if v["status"] != "done"],
        "phases_blocked": [p for p, v in phases.items() if v["blocked"]],
        "phases_deferred": [
            p for p, v in phases.items() if v.get("deferred") and v["status"] != "done"
        ],
        # The next phase that could actually be started: open, and not waiting on anybody. One
        # whose remaining steps were all put off by choice comes last rather than first -- once
        # the owner deferred step 17, phase A7 kept reading as next while the design stage was
        # the work actually under way.
        "next_phase": next(
            (
                p
                for p, v in sorted(phases.items(), key=lambda kv: bool(kv[1].get("deferred")))
                if v["status"] != "done" and not v["blocked"]
            ),
            None,
        ),
    }


# --------------------------------------------------------------------------- the lifecycle
#
# The phases above are how the work was scheduled; the stages are what it answered, in the
# owner's terms. They do not line up one to one, because the project did not run as a waterfall:
# a prototype was built on 20 September before most of the requirements existed, and Track A's
# phases answered data, requirement and validation questions in whatever order the evidence
# arrived. So a stage is defined by what it answers and by documents and clauses, not by phases.
#
# Closing a stage is a decision, recorded here with its date. Whether the stage's exit clauses
# hold is a measurement, made every time -- so a stage that was closed and is then contradicted
# by the repository reads as exactly that.

STAGES = [
    {
        "stage": "problem statement",
        "answers": "what problem, for whom, whether it can be solved, and whether solving it pays",
        "documents": ["Brainstorm-01", "Analysis-01", "Feasibility-01", "Costcase-01"],
        "closed": "2026-10-20, by the owner",
    },
    {
        "stage": "data planning",
        "answers": "what data exists, what of it is usable, what was acquired and verified, and what only a partner can supply",
        "documents": [
            "Feasibility-01",
            "Roadmap-01",
            "OKSeries-01",
            "Feasibility-02",
            "Reproducibility-01",
        ],
        "closed": "2026-10-20, by the owner",
    },
    {
        "stage": "requirement analysis",
        "answers": "what the solution must satisfy, which data each requirement needs, and what holds without a partner",
        "documents": ["Roadmap-01", "Audit-02", "Audit-03", "Trial-01", "Closure-01"],
        "closed": "2026-10-20, by the owner",
    },
    {
        "stage": "design",
        "answers": "the solution the first three hand over to: its requirements, architecture, contracts and decisions",
        "documents": ["Design-01"],
        "phases": ["D1"],
        "closed": "",
    },
    {
        "stage": "build",
        "answers": "the product the design specifies, built and tested",
        "documents": [],
        "closed": "",
    },
    {
        "stage": "validation with a partner",
        "answers": "whether the list holds on a commercial book, and whether chasing it changes when invoices are paid",
        "documents": ["Trial-01"],
        "phases": ["B1", "B2"],
        "closed": "",
    },
    {
        "stage": "operation",
        "answers": "the cycle running on a live book",
        "documents": ["Runbook-01"],
        "closed": "",
    },
]


def _built(stem: str) -> bool:
    return any(DOCS.rglob(f"{stem}-*.docx"))


def stage_clauses() -> dict[str, dict[str, bool]]:
    """The exit clauses of each closed stage, measured from the repository."""
    road = _json(B / "plans" / "roadmap.json")
    audit2 = _json(B / "audits" / "audit2.json")
    verification = _json(PROJECT_ROOT / "evidence" / "verification.json")
    steps = clauses()
    return {
        "problem statement": {
            "the topic was chosen from evidenced alternatives": _built("Brainstorm-01")
            and _built("Analysis-01"),
            # Audit 02's register is keyed by claim: {"f1": {"claim": ..., "verdict": ...}, ...}
            "the feasibility verdict was re-tested as falsifiable claims, each with a verdict": len(
                audit2.get("register", {})
            )
            >= 10
            and all(c.get("verdict") for c in audit2.get("register", {}).values()),
            "gate G2 answered what the product is worth": bool(
                _json(B / "studies" / "cost.json").get("gate_g2", {}).get("verdict")
            ),
        },
        "data planning": {
            "every candidate source was assessed": bool(road.get("data_candidates"))
            and all(c.get("status") for c in road.get("data_candidates", [])),
            "the raw data the results rest on is verified by checksum": bool(
                verification.get("all_files_verified")
            )
            and bool(verification.get("series", {}).get("all_files_verified")),
            "a second real invoice-level ledger was found and tested": (
                _json(B / "studies" / "feasibility2.json")
                .get("what_changes", {})
                .get("headline", {})
                .get("new_real_ledgers", 0)
                >= 1
            ),
            "whether each file can be fetched again is measured": bool(
                _json(B / "data" / "provenance.json").get("files_checked")
            ),
        },
        "requirement analysis": {
            "every field group a partner ledger must carry says where it exists": bool(
                road.get("partner_fields")
            )
            and all(f.get("availability") for f in road.get("partner_fields", [])),
            "the input contract is fixed in code": (SRC / "data" / "ledger_schema.py").exists(),
            "every step's definition of done is measured from the repository": bool(
                road.get("steps")
            )
            and all(s["id"] in steps and s.get("done_when") for s in road.get("steps", [])),
            "the measurement the commercial claim needs is specified": bool(
                _json(B / "plans" / "trial.json").get("protocol", {}).get("estimand")
            ),
            "what holds without a partner is resolved": bool(
                _json(B / "plans" / "closure.json").get("survival")
            ),
        },
    }


def carried_forward() -> list[dict]:
    """Every unfinished step outside the design stage: what the closed stages hand on unfinished."""
    return [
        {
            "step": sid,
            "phase": s["phase"],
            "status": s["status"],
            "why": s["blocked"] or s["deferred"] or "open",
        }
        for sid, s in sorted(step_status().items())
        if s["status"] != "done" and s["phase"] != "D1"
    ]


def stage_status() -> list[dict]:
    """The lifecycle, each stage with its status: closed, open, waiting, or not started."""
    measured = stage_clauses()
    phases = phase_status()
    out = []
    for st in STAGES:
        parts = measured.get(st["stage"], {})
        ph = [phases[p] for p in st.get("phases", []) if p in phases]
        if st["closed"]:
            status = (
                "closed"
                if parts and all(parts.values())
                else "closed, but a clause no longer holds"
            )
        elif ph and all(p["status"] == "done" for p in ph):
            status = "done"
        elif ph and all(p["blocked"] for p in ph if p["status"] != "done"):
            status = "waits on a partner"
        elif ph and any(p["status"] != "not done" for p in ph):
            status = "open"
        else:
            status = "not started"
        out.append(
            {
                **st,
                "status": status,
                "clauses": parts,
                "unmet": [k for k, v in parts.items() if not v],
                "documents_built": [d for d in st["documents"] if _built(d)],
            }
        )
    return out


__all__ = [
    "clauses",
    "step_status",
    "phase_status",
    "summary",
    "stage_clauses",
    "stage_status",
    "carried_forward",
    "STAGES",
    "BLOCKED",
    "DEFERRED",
    "PHASE_OF_STEP",
]
