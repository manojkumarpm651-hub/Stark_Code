"""Tests for the measured progress register (Audit 03, V-2 and V-3).

A status that is measured instead of typed moves the failure mode rather than removing it: a
predicate can be wrong, or can drift from the done_when it is supposed to answer. So the tests
here check the shape of the measurement, not the values -- which steps are done is the
repository's business and changes as work lands.
"""

from __future__ import annotations

import json

import pytest
from shironeko.paths import REPORTS
from shironeko.progress import (
    BLOCKED,
    DEFERRED,
    OWN_STAGE_PHASES,
    PHASE_OF_STEP,
    RETIRED,
    STAGES,
    carried_forward,
    clauses,
    phase_status,
    stage_status,
    step_status,
    summary,
)

ROADMAP = REPORTS / "b2b7" / "plans" / "roadmap.json"


def test_every_roadmap_step_has_a_predicate():
    """A step with no predicate would silently read as not done for ever."""
    if not ROADMAP.exists():
        pytest.skip("roadmap.json not present")
    ids = {s["id"] for s in json.loads(ROADMAP.read_text(encoding="utf-8"))["steps"]}
    assert ids == set(clauses()), "a roadmap step has no measurable clause, or vice versa"
    assert ids == set(PHASE_OF_STEP), "a step is not assigned to a phase"


def test_status_is_one_of_three_and_follows_from_the_clauses():
    for sid, s in step_status().items():
        assert s["status"] in {"done", "part done", "not done"}, sid
        met = list(s["clauses"].values())
        assert (s["status"] == "done") == all(met), sid
        assert (s["status"] == "not done") == (not any(met)), sid
        assert s["unmet"] == [k for k, v in s["clauses"].items() if not v]


def test_a_phase_is_done_only_when_all_its_steps_are():
    steps, phases = step_status(), phase_status()
    for ph, rec in phases.items():
        members = [steps[s]["status"] for s in rec["steps"]]
        assert (rec["status"] == "done") == all(m == "done" for m in members), ph
    assert set(phases) == set(PHASE_OF_STEP.values())


def test_the_measured_status_agrees_with_the_roadmap_the_pipeline_wrote():
    """The register and the measurement must not be two answers to one question."""
    if not ROADMAP.exists():
        pytest.skip("roadmap.json not present")
    recorded = {s["id"]: s for s in json.loads(ROADMAP.read_text(encoding="utf-8"))["steps"]}
    measured = step_status()
    for sid, s in recorded.items():
        assert "disposition" in s, "the typed field should be a disposition, not a status"
        assert s["status"] == measured[sid]["status"], (
            f"step {sid}: roadmap.json says {s['status']}, the repository says "
            f"{measured[sid]['status']} -- regenerate roadmap.json"
        )


def test_a_blocked_step_says_why_and_is_not_merely_deferred():
    """Blocked means it cannot start; deferred means it could and was put off. Conflating the
    two left the register reporting no next phase at all once phase A4 closed."""
    for sid, s in step_status().items():
        if s["status"] == "not done" and sid in BLOCKED:
            assert s["blocked"], sid
        if sid in DEFERRED:
            assert s["deferred"] and not s["blocked"], sid
    assert set(BLOCKED) <= set(clauses())
    assert set(DEFERRED) <= set(clauses())
    assert not (set(BLOCKED) & set(DEFERRED)), "a step cannot be both"


def test_a_retired_step_is_the_owners_decision_and_nothing_else():
    """Retired means the owner decided it will not be done: not blocked, because nothing is
    awaited, and not deferred, because nothing will pick it up. Steps 1 and 7 were retired on
    2 November 2026, when the owner answered gate G3 with no partner in prospect."""
    steps = step_status()
    assert set(RETIRED) <= set(clauses())
    assert not (set(RETIRED) & (set(BLOCKED) | set(DEFERRED))), "a retired step is neither"
    for sid, why in RETIRED.items():
        assert steps[sid]["retired"] == why and "by the owner" in why, sid
    s = summary()
    assert s["next_phase"] not in s.get("phases_retired", []), "a retired phase is never next"


def test_a_deferred_phase_is_still_offered_as_next():
    """A5 is a decision, not a blockage, so it must still be reachable as the next phase."""
    s = summary()
    if s["phases_deferred"] and s["next_phase"]:
        assert s["next_phase"] not in s["phases_blocked"]


def test_summary_names_a_next_phase_that_is_not_blocked():
    s = summary()
    nxt = s["next_phase"]
    if nxt is None:
        # Track A finishing is exactly this case: phases remain, and every one of them is waiting
        # on a partner. "No next phase" must mean "nothing startable", not "nothing left".
        assert all(
            p in s["phases_blocked"] or p in s.get("phases_retired", []) for p in s["phases_open"]
        ), "no next phase was named but something open is not blocked"
        return
    assert nxt in s["phases_open"]
    assert not phase_status()[nxt]["blocked"], "the next phase must not be one that is gated"


# --------------------------------------------------------------------------- the lifecycle

STAGE_STATES = {
    "closed",
    "closed, but a clause no longer holds",
    "done",
    "open",
    "waits on a partner",
    "retired: no partner",
    "not started",
}


def test_every_stage_reads_a_defined_state_and_a_closed_one_shows_its_clauses():
    """Closing a stage is a decision; whether its exit clauses hold stays a measurement. A stage
    closed with nothing measured would be the typed status Audit 03 removed, one level up."""
    st = stage_status()
    assert [s["stage"] for s in st] == [s["stage"] for s in STAGES]
    for s in st:
        assert s["status"] in STAGE_STATES, s["stage"]
        if s["closed"]:
            assert s["clauses"], f"{s['stage']} was closed with nothing measured"
            assert (s["status"] == "closed") == all(s["clauses"].values()), s["stage"]


def test_carried_forward_is_every_unfinished_step_outside_the_stages_under_way():
    """Design and build steps are those stages' own work; only earlier stages hand work on."""
    steps = step_status()
    expected = sorted(
        sid
        for sid, s in steps.items()
        if s["status"] != "done" and s["phase"] not in OWN_STAGE_PHASES
    )
    assert [c["step"] for c in carried_forward()] == expected


def test_the_next_phase_is_not_one_left_only_with_work_put_off_by_choice():
    """Once the owner deferred step 17, phase A7 kept reading as next while design was under way."""
    phases = phase_status()
    nxt = summary()["next_phase"]
    startable = [
        p
        for p, v in phases.items()
        if v["status"] != "done" and not v["blocked"] and not v.get("retired")
    ]
    if nxt and any(not phases[p]["deferred"] for p in startable):
        assert not phases[nxt]["deferred"], f"{nxt} offered next with only deferred work left"
