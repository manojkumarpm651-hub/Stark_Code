"""Design 01's registers hold: every address resolves, every requirement is served and traced,
the contracts are the code's, and the cycle reaches no network.

design.json resolves each address when it is generated. These tests resolve them again against
the reports as they stand, so a measurement that moves without the design being regenerated
fails here instead of sitting in print -- the same contract Closure 01's claims are held to.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest
from shironeko.data.ledger_schema import required_names
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import step_status

DESIGN = REPORTS / "b2b7" / "design" / "design.json"


@pytest.fixture(scope="module")
def mod():
    """Import scripts/design/b2b7_design.py by path; it is a script, not a package module."""
    path = PROJECT_ROOT / "scripts" / "design" / "b2b7_design.py"
    spec = importlib.util.spec_from_file_location("b2b7_design", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_design"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def d():
    if not DESIGN.exists():
        pytest.skip("design.json has not been generated")
    return json.loads(DESIGN.read_text(encoding="utf-8"))


def _evidence(d):
    for group in ("requirements", "decisions", "cycle", "open", "baseline", "flaws"):
        for item in d[group]:
            yield from item["evidence"]


def test_every_address_still_resolves_to_what_the_design_says(mod, d):
    for e in _evidence(d):
        live = mod._brief(mod.at(e["address"]))
        assert live == e["value"], (
            f"{e['address']}: design.json says {e['value']!r} but the register now holds {live!r}"
        )


def test_every_test_a_requirement_cites_exists(mod, d):
    for r in d["requirements"]:
        for p in r["proven_by"]:
            assert mod.at(p["address"]) is True, f"{r['id']} cites a test that does not exist: {p}"


def test_every_requirement_is_served_and_every_component_serves_a_real_one(d):
    ids = {r["id"] for r in d["requirements"]}
    for r in d["requirements"]:
        assert r["served_by"], f"{r['id']} is served by no component"
    for c in d["components"]:
        assert c["serves"], f"{c['id']} serves no requirement"
        assert set(c["serves"]) <= ids, f"{c['id']} serves a requirement that does not exist"


def test_every_module_a_component_or_requirement_names_exists(d):
    for c in d["components"]:
        for p in c["implemented_by"]:
            assert (PROJECT_ROOT / p).exists(), f"{c['id']}: {p}"
        assert c["implemented_by"] or c["state"] == "new", f"{c['id']} names no module"
    for r in d["requirements"]:
        for p in r["met_by"]:
            assert (PROJECT_ROOT / p).exists(), f"{r['id']}: {p}"


def test_the_input_contract_is_the_schemas(d):
    """The design cannot promise a contract the code does not enforce."""
    assert d["contracts"]["input"]["required"] == sorted(required_names())


def test_the_output_contract_is_the_work_lists(mod, d):
    assert d["contracts"]["output"]["columns"] == mod.worklist_columns()


def test_every_decision_weighs_options_and_names_its_reversal(d):
    for dec in d["decisions"]:
        assert len(dec["options"]) >= 2, dec["id"]
        assert all(o["for"] and o["against"] for o in dec["options"]), dec["id"]
        assert dec["evidence"], f"{dec['id']} rests on no measurement"
        assert dec["reverse_if"], f"{dec['id']} says nothing would reverse it"


def test_every_owner_decision_is_a_step_that_waits_on_the_owner(d):
    """D-1 (step 21) and, since phase D2, D-14 (step 35): each step reads done exactly when the
    owner's choice is recorded, in their own words."""
    owner = [x for x in d["decisions"] if x["owner"]]
    assert [x["id"] for x in owner] == d["owner_decisions"]
    assert d["owner_choices"]["D-1"] == d["delivery"]["owner_choice"]
    for x in owner:
        s = step_status()[x["step"]]
        choice = d["owner_choices"].get(x["id"])
        chosen = bool(choice)
        assert (s["status"] == "done") == chosen, (
            f"{x['id']}: the register and the decision disagree"
        )
        if chosen:
            assert choice["in_their_words"] and choice["step"] == x["step"], x["id"]
        else:
            assert s["blocked"], "an owner decision not yet taken must read as waiting on the owner"


def test_the_navigators_sealed_requests_are_the_ones_the_design_recorded(mod, d):
    """Phase D2 wrote the navigator's sealed requests before the navigator. The register types
    their digest, so changing the set means changing the design, and the design check fails."""
    from shironeko.assistant.navigation import sealed_digest

    assert (
        sealed_digest() == mod.NAVIGATION_SEALED_SHA256 == d["navigator"]["sets"]["sealed_sha256"]
    )


def test_a_test_the_revision_plans_for_a_built_part_is_not_counted_as_written(mod, d):
    """A built component's planned tests must be written -- except the ones a revision plans for
    its build (step 39 for D2, step 46 for D3). Those are counted apart, each with its own
    revision, so no check can pass on another's tests."""
    assert d["revision"] == d["revisions"][0] and d["revision"]["id"] == "D2"
    for rev in d["revisions"]:
        pending = [
            t["name"]
            for c in d["components"]
            for t in c.get("tests", [])
            if t.get("revision") == rev["id"] and mod.pending(t)
        ]
        assert rev["planned_tests"] >= len(pending) > 0 or rev["built_in_step"]
        assert rev["planned_tests_written"] <= rev["planned_tests"]
        assert set(rev["flaws"]) == {f["id"] for f in d["flaws"] if f.get("revision") == rev["id"]}
    # no requirement, decision or flaw belongs to two revisions
    for key in ("requirements", "decisions", "flaws", "new"):
        ids = [x for rev in d["revisions"] for x in rev[key]]
        assert len(ids) == len(set(ids)), key


def test_the_cycle_opens_no_network_connection(mod):
    """R-12. The scan is only worth something if it would catch an import, so check that too."""
    assert mod.network_scan() == []
    assert mod.NETWORK.search("import requests\n")
    assert mod.NETWORK.search("from urllib import request\n")
    assert mod.NETWORK.search("    import anthropic\n"), (
        "the assistant's SDK, imported by cycle code"
    )
    assert not mod.NETWORK.search("from shironeko.paths import REPORTS\n")
    # the assistant talks to Claude by design and is named as outside the cycle, not hidden
    assert mod.NOT_THE_CYCLE == ("src/shironeko/assistant/",)


def test_statuses_are_the_three_allowed_and_the_counts_agree(d):
    allowed = ("met", "to design", "waits on a partner")
    assert all(r["status"] in allowed for r in d["requirements"])
    for s in allowed:
        assert d["requirement_counts"][s] == sum(r["status"] == s for r in d["requirements"])


def test_traceability_says_what_its_rows_say(d):
    tr = d["traceability"]
    missing = [
        x["requirement"]
        for x in tr["rows"]
        if not x["components"] or not (x["tests_written"] or x["tests_planned"])
    ]
    assert tr["without_a_test"] == missing
    assert tr["complete"] == (not missing)


def test_every_component_that_changes_is_specified(d):
    """Step 22: nothing new, moved or extended is built before its interface and tests exist."""
    for c in d["components"]:
        if c["state"] != "exists":
            assert c.get("interface"), f"{c['id']} has no interface"
            assert c.get("tests"), f"{c['id']} has no planned tests"


def test_every_planned_test_proves_a_requirement_its_component_serves(d):
    ids = {r["id"] for r in d["requirements"]}
    for c in d["components"]:
        for t in c.get("tests", []):
            assert t["proves"] and set(t["proves"]) <= ids, (c["id"], t["name"])
            assert set(t["proves"]) & set(c["serves"]), (
                f"{c['id']}'s {t['name']} proves nothing {c['id']} serves"
            )


def test_the_review_says_what_its_checks_say(d):
    """Step 23. A review whose summary and checks could disagree would be the typed status again."""
    rv = d["review"]
    assert rv["findings"] == sum(c["verdict"] == "FINDING" for c in rv["checks"])
    for c in rv["checks"]:
        assert (c["verdict"] == "PASS") == (not c["offenders"]), c["id"]
    rv1 = next(c for c in rv["checks"] if c["id"] == "RV-1")
    assert rv1["offenders"] == rv["untraced"] == d["traceability"]["without_a_test"]


def test_every_decision_constrains_a_component_or_says_it_concerns_the_project(mod, d):
    ids = {c["id"] for c in d["components"]}
    for x in d["decisions"]:
        assert set(x["governs"]) <= ids, x["id"]
        assert x["governs"] or x["id"] in mod.PROJECT_SCOPED, f"{x['id']} constrains nothing"


def test_every_check_the_design_ran_passed_and_its_figure_exists(d):
    failed = [k for k, v in d["checks"].items() if isinstance(v, bool) and not v]
    assert not failed, failed
    assert (PROJECT_ROOT / d["figure"]).exists()
    assert (PROJECT_ROOT / d["figure_schedule"]).exists()


def test_every_setting_still_holds_the_value_its_source_gave_it(mod, d):
    """A default is only as good as its source: if the register it came from moves, this fails."""
    for c in d["config"]:
        live = mod._brief(mod.at(c["source"]))
        assert live == c["source_value"], f"{c['setting']}: {c['source']} now holds {live!r}"


def test_every_flaw_is_answered_by_the_components_it_lives_in(mod, d):
    ids = {c["id"] for c in d["components"]}
    planned = {(c["id"], t["name"]) for c in d["components"] for t in c.get("tests", [])}
    assert not mod.flaws_answered(d["components"])
    for f in d["flaws"]:
        assert f["where"] and set(f["where"]) <= ids, f["id"]
        assert {r["component"] for r in f["rules"]} <= set(f["where"]), f["id"]
        for t in f["tests"]:
            assert (t["component"], t["name"]) in planned, f"{f['id']}: {t['name']} is not planned"
        if f["answer"] == "accepted":
            assert f.get("reason") and not f["rules"], f["id"]


def test_the_flaw_counts_say_what_the_flaws_say(d):
    fc = d["flaw_counts"]
    assert sum(fc["by_answer"].values()) == sum(fc["by_severity"].values()) == len(d["flaws"])
    for answer, n in fc["by_answer"].items():
        assert n == sum(f["answer"] == answer for f in d["flaws"]), answer
