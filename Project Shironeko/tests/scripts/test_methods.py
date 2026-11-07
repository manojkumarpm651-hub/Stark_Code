"""Methods 01's register holds (phase A12, step 62): every gap the problem check left has methods,
every method's evidence is a named source of a stated kind, nothing that rests on a vendor's claim
alone is put forward as ready to start, and the figures it recomputes are the cost model's own.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest
from shironeko.economics import Assumptions, breakeven_invoice_count, breakeven_invoice_value
from shironeko.paths import PROJECT_ROOT, REPORTS

METHODS = REPORTS / "b2b7" / "plans" / "methods.json"
COST = REPORTS / "b2b7" / "studies" / "cost.json"


@pytest.fixture(scope="module")
def mod():
    path = PROJECT_ROOT / "scripts" / "plans" / "b2b7_methods.py"
    spec = importlib.util.spec_from_file_location("b2b7_methods", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_methods"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def m():
    if not METHODS.exists():
        pytest.skip("methods.json has not been generated")
    return json.loads(METHODS.read_text(encoding="utf-8"))


def test_every_gap_has_methods_and_every_method_names_its_evidence(mod, m):
    """Each of the three gaps has methods; each method bears on known gaps, needs one of the stated
    things, and cites only sources the register names -- each with an address and a kind -- and the
    order of work names every method once."""
    gaps = {g["id"] for g in m["gaps"]}
    assert gaps == {"G-1", "G-2", "G-3"}
    assert all(m["methods_by_gap"][g] for g in gaps)
    for x in m["methods"]:
        assert x["gaps"] and set(x["gaps"]) <= gaps, x["id"]
        assert x["needs"] in mod.NEEDS, x["id"]
        assert set(x["evidence"]) <= set(m["sources"]), x["id"]
        assert x["how"] and x["changes"], x["id"]
    for k, s in m["sources"].items():
        assert s["url"].startswith("https://"), k
        assert s["kind"] in mod.EVIDENCE, k
    ids = [x["id"] for x in m["methods"]]
    assert sorted(m["order_of_work"]) == sorted(ids) and len(set(ids)) == len(ids)
    assert m["sources_read_on"] == mod.READ_ON


def test_no_method_resting_on_a_vendors_claim_alone_is_ready_to_start(m):
    """A vendor's claim is recorded as one: a method whose only evidence is a vendor's claim is not
    put forward as startable today, and says it is unproven."""
    for x in m["methods"]:
        kinds = {m["sources"][s]["kind"] for s in x["evidence"]}
        if kinds and kinds <= {"vendor claim"}:
            assert not x["startable_today"], x["id"]
            assert "unproven" in x["how"], x["id"]
    assert m["counts"]["vendor_claims"] >= 1


def test_the_trials_elsewhere_are_named_and_the_chase_effect_method_cites_them(m):
    """Every trial or study of reminders the register reports cites a named source of a trial's or
    a regulator's kind, and the method that takes the effect from them cites every one."""
    cited = set()
    for e in m["trials_elsewhere"]:
        kind = m["sources"][e["source"]]["kind"]
        assert kind in ("randomised trial", "regulator's study"), e["setting"]
        assert e["effect"] and e["design"]
        cited.add(e["source"])
    prior = next(x for x in m["methods"] if x["id"] == "M-1")
    assert cited <= set(prior["evidence"])
    assert m["counts"]["randomised_trials"] >= 3


def test_the_recomputed_breakevens_are_the_cost_models_own(m):
    """The cash break-even for a person's chase is the cost case's own; for a text and an email it
    is the frozen cost model's at those costs; and the capacity thresholds fall in proportion with
    what owning the model costs, the first of them the cost case's own."""
    if not COST.exists():
        pytest.skip("cost.json has not been generated")
    cost = json.loads(COST.read_text(encoding="utf-8"))
    a = Assumptions.central()
    rows = m["numbers"]["cash_breakeven_by_chase"]
    assert rows[0]["breakeven_invoice_gbp"] == pytest.approx(
        cost["gate_g2"]["breakeven_invoice_for_one_chase_gbp"], abs=0.01
    )
    for r in rows:
        assert r["breakeven_invoice_gbp"] == pytest.approx(
            breakeven_invoice_value(a.with_(cost_per_chase=r["cost_per_chase_gbp"])), rel=1e-3
        ), r["chase"]
    costs = [r["breakeven_invoice_gbp"] for r in rows]
    assert costs == sorted(costs, reverse=True), "cheaper chases break even on smaller invoices"
    depth = m["numbers"]["depth_saved_per_invoice"]
    owning = m["numbers"]["capacity_breakeven_by_cost_of_owning"]
    assert owning[0]["breakeven_invoices_a_year"] == round(
        cost["cases"]["oklahoma"]["breakeven_invoice_count_cross_year"]
    )
    for r in owning:
        assert r["breakeven_invoices_a_year"] == round(
            breakeven_invoice_count(
                a.with_(model_annual_cost=r["model_annual_cost_gbp"]), depth_saved=depth
            )
        )
