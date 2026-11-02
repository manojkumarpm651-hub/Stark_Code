"""Contract tests for Closure 01, the no-partner branch.

The register's whole design is that a claim carries the address of the figure that evidences it
rather than a copy of the figure, so the main job here is to re-resolve every address
independently and check it still agrees. That is the guard the project keeps rediscovering it
needs: a document whose numbers were right when it was written and wrong by the time anyone
read it.

The second job is the gate finding. Until 30 October 2026 it asserted that G3 had no closeable
condition -- a claim about the repository, written to fail loudly if the repository changed,
including if somebody fixed it, which was the outcome the document asked for. The owner fixed it
that day, setting the horizon to 31 March 2027, and those tests failed as they said they would.
They now guard what replaced the finding: the gate's own field holds the owner's date, the
register reads it from there, and the branch stays documented, not executed, until the date
passes without a partner.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, timedelta

import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

CLOSURE = REPORTS / "b2b7" / "plans" / "closure.json"


def _load_closure_script():
    path = PROJECT_ROOT / "scripts" / "plans" / "b2b7_closure.py"
    spec = importlib.util.spec_from_file_location("b2b7_closure", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_closure"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def mod():
    return _load_closure_script()


@pytest.fixture(scope="module")
def c():
    if not CLOSURE.exists():
        pytest.skip("closure.json not present")
    return json.loads(CLOSURE.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ the addresses resolve
def test_every_claim_resolves_to_the_figure_it_names(mod, c):
    """Re-resolve each address against the registers and compare. This is the one test that
    would catch the document drifting from its evidence, which has happened seven times."""
    for claim in c["claim_register"]:
        live = mod.at(claim["source"])
        assert live == claim["figure"], (
            f"{claim['ref']}: closure.json says {claim['figure']!r} but "
            f"{claim['source']} now holds {live!r}"
        )


def test_every_source_names_a_register_that_exists(c):
    for claim in c["claim_register"]:
        fname = claim["source"].split(":")[0].strip()
        assert (REPORTS / "b2b7" / fname).exists(), f"{claim['ref']} cites missing {fname}"


def test_survival_counts_match_the_register(c):
    survive = [x for x in c["claim_register"] if x["survives_closure"]]
    assert c["survival"]["claims"] == len(c["claim_register"])
    assert c["survival"]["survive"] == len(survive)
    assert c["survival"]["retired"] == len(c["claim_register"]) - len(survive)
    assert f"{len(survive)} of {len(c['claim_register'])}" in c["survival"]["in_one_line"]


def test_survival_follows_from_the_evidence_class_not_from_opinion(c):
    """Whether a claim outlives the gate is decided by what it rests on, uniformly. A row that
    disagreed with its own class would mean the classification was being applied selectively."""
    classes = c["evidence_classes"]
    for claim in c["claim_register"]:
        assert claim["survives_closure"] == classes[claim["evidence"]]["survives"], claim["ref"]
        assert claim["evidence_means"] == classes[claim["evidence"]]["label"], claim["ref"]


def test_the_register_is_not_all_good_news(c):
    """A closure assessment where everything survives has assessed nothing. The synthetic
    headline and the commercial case in particular have to be on the retired side."""
    retired = {x["ref"] for x in c["claim_register"] if not x["survives_closure"]}
    assert len(retired) >= 3
    by_ref = {x["ref"]: x for x in c["claim_register"]}
    assert by_ref["C-8"]["evidence"] == "generated"
    assert not by_ref["C-8"]["survives_closure"], "the synthetic headline must not survive"
    assert not by_ref["C-9"]["survives_closure"], "the commercial case must not survive"


# ------------------------------------------------------------------ the gate finding
def test_the_gate_has_the_closeable_condition_the_owner_set(c):
    """The finding this document led on, as the repository now states it.

    Until 30 October 2026 this asserted that G3 had no closeable condition, and said it would fail
    when somebody set a horizon. The owner set one that day; it failed, and the document was
    rewritten. What it asserts now is the state that replaced the finding: the gate's own field
    holds the owner's date, so the gate can close -- and if the date is changed or removed, this
    fails just as loudly.
    """
    checked = c["the_gate_cannot_close_as_written"]["checked"]
    assert checked["gate_has_a_field_holding_a_horizon"] is True
    assert checked["horizon"] == "2027-03-31"  # the owner's date, set on 30 October 2026
    assert checked["verdict"] == "the gate names a horizon and can close"
    assert checked["gate_when_is_a_phase_reference_not_a_date"] is False
    assert checked["gate_fields_that_invoke_a_horizon"] == ["G3.question"]


def test_the_verdict_does_not_depend_on_parsing_prose(mod):
    """An earlier version decided the verdict by string-matching the risk register for the
    phrase it used to assert, and then fired on the corrected text that disclaims it. The
    verdict must follow from the gate's own fields."""
    gate = next(g for g in mod.at("plans/plan.json: gates") if g["gate"] == "G3")
    # the horizon is a field of the gate, an ISO date with who set it, not a phrase in its text
    assert date.fromisoformat(gate["horizon"]) and gate["horizon_set"]["by"] == "the owner"
    assert mod._gate_horizon() == gate["horizon"]
    # and the date written in the gate's prose is not where the verdict comes from
    assert gate["horizon"] not in gate["when"] and gate["horizon"] not in gate["question"]


def test_candidate_horizons_are_dated_and_argued(c):
    hs = c["the_gate_cannot_close_as_written"]["candidate_horizons"]
    assert len(hs) >= 3
    written, generated = date.fromisoformat(c["written"]), date.fromisoformat(c["generated"])
    for h in hs:
        assert len(h["expires"]) == 10 and h["expires"].count("-") == 2
        assert len(h["argument"]) > 40, h["horizon"]
        # dated from when the analysis was written, and from the day it is read: a horizon runs
        # from the day it is set, and none has been
        span = timedelta(days=h["days"])
        assert date.fromisoformat(h["expires"]) == written + span
        assert date.fromisoformat(h["expires_if_set_today"]) == generated + span
        assert h["lapsed_unset"] is (date.fromisoformat(h["expires"]) < generated)


def test_the_register_is_dated_the_day_it_was_generated(c):
    """Pinned to 7 October until 26 October, every regeneration claimed a date it was not."""
    assert c["written"] == "2026-10-07"
    assert c["generated"] >= c["written"]


def test_the_horizon_is_the_owners_and_not_derived(mod, c):
    """The project's standing rule: a decision about what the work is worth is not derived from
    a register. The document stated the options and declined to pick; the owner picked, and the
    register records the owner's words and date rather than any figure of its own."""
    g = c["the_gate_cannot_close_as_written"]
    gate = next(x for x in mod.at("plans/plan.json: gates") if x["gate"] == "G3")
    assert g["whose_decision"].lower().startswith("the owner's")
    assert gate["horizon"] in g["whose_decision"]
    assert gate["horizon_set"]["on"] in g["whose_decision"]
    assert gate["horizon_set"]["in_their_words"].strip()
    # the options it offered are still there, argued, beside the one the owner chose
    assert len(g["candidate_horizons"]) >= 3


# ------------------------------------------------------------------ the loss
def test_the_loss_is_read_from_the_roadmap_not_typed(c):
    """Steps 1 and 7 are the partner steps, and the findings they would have closed are the ones
    that stay open. Both are derived, so neither can be quietly understated."""
    cost = c["what_closure_costs"]
    assert {s["id"] for s in cost["steps_abandoned"]} == {1, 7}
    assert set(cost["findings_that_stay_open"]) == {"F-3", "F-6", "S-7"}
    assert set(cost["findings_meaning"]) == set(cost["findings_that_stay_open"])


def test_the_unmeasured_cost_inputs_are_the_ones_the_cost_model_flags(mod, c):
    register = mod.at("studies/cost.json: assumption_register")
    expected = {k for k, v in register.items() if v.get("standing") == "unmeasured"}
    assert set(c["what_closure_costs"]["unmeasured_cost_inputs"]) == expected
    assert "chase_success_prob" in expected, "the input the benefit term is proportional to"


def test_the_oklahoma_scale_is_summed_from_the_series(mod, c):
    years = mod.at("studies/drift.json: per_year")
    scale = c["what_the_project_becomes"]["scale"]
    assert scale["invoices"] == sum(y["invoices"] for y in years)
    assert scale["fiscal_years"] == len(years)


# ------------------------------------------------------------------ the forward work
def test_the_startable_work_is_separated_from_the_writing(c):
    """The useful distinction in this document: three of the four branch actions are publishing
    and one is engineering that G3 does not block."""
    now = c["startable_now"]
    assert len(now["what_exists"]) >= 3
    pieces = now["the_four_pieces"]
    assert len(pieces) == 4
    # Measured from the repository, so the register cannot claim a piece exists that does not.
    for x in pieces:
        assert isinstance(x["built"], bool)
        assert (REPORTS.parent / x["path"]).exists() == x["built"], x["path"]
    fp = now["the_field_problem"]
    assert 0 < fp["groups_missing_from_every_public_source"] < fp["groups_specified"]


def test_re_entry_names_what_expires(c):
    """Closure must not read as permanent, and the things that would be wrong to quote after a
    partner arrives have to be listed with where that is already written down."""
    back = c["re_entry"]
    assert len(back["must_be_re_run_before_being_quoted"]) >= 3
    for item in back["must_be_re_run_before_being_quoted"]:
        assert ":" in item["source"], item["item"]
    assert "does not delete" in back["what_closure_does_not_do"]


def test_the_gate_is_answered_by_the_owner_and_the_branch_taken(c):
    """Until 2 November 2026 the branch was written against the possibility, and recording it as
    executed would have claimed a decision the owner had not made. The owner made it then -- no
    partner in prospect -- so the register says so, in the owner's words, and no longer calls the
    gate open."""
    status = c["status_of_the_gate"].lower()
    assert status.startswith("closed on 2026-11-02 by the owner")
    assert "the no-partner branch is taken" in status and "retired" in status
    answered = c["the_gate_cannot_close_as_written"]["checked"]["answered"]
    assert answered["by"] == "the owner" and answered["in_their_words"].strip()
    assert answered["in_their_words"] in c["status_of_the_gate"]
