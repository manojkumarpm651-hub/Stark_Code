"""Audit 04 (step 40): feasibility, growth and disadvantages rechecked against the registers.

audit4.json resolves every figure from the register that measured it and decides every verdict by
a rule fixed in the script. These tests resolve and decide again against the registers as they
stand, so a measurement that moves without the audit being regenerated fails here -- the contract
Design 01's evidence is held to.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

AUDIT = REPORTS / "b2b7" / "audits" / "audit4.json"


@pytest.fixture(scope="module")
def mod():
    path = PROJECT_ROOT / "scripts" / "audits" / "b2b7_audit4.py"
    spec = importlib.util.spec_from_file_location("b2b7_audit4", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_audit4"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def a():
    if not AUDIT.exists():
        pytest.skip("audit4.json has not been generated")
    return json.loads(AUDIT.read_text(encoding="utf-8"))


def test_every_verdict_is_the_one_its_rule_gives_on_the_registers_as_they_stand(mod, a):
    stored = {f["id"]: f["verdict"] for f in a["feasibility"]}
    for f in mod.FEASIBILITY:
        verdict = f["judge"]([mod.at(x) for x in f["evidence"]])
        assert verdict in mod.VERDICTS, f["id"]
        assert verdict == stored[f["id"]], f"{f['id']}: the registers now say {verdict!r}"


def test_every_figure_still_resolves_to_what_the_audit_says(mod, a):
    for item in [*a["feasibility"], *a["disadvantages"]]:
        for e in item["evidence"]:
            live = mod.brief(mod.at(e["address"]))
            assert live == e["value"], (
                f"{e['address']}: audit4.json says {e['value']!r}, now {live!r}"
            )


def test_the_breakeven_is_the_cost_models_own_scaled_to_its_ranges(mod, a):
    be = a["growth"]["the_threshold_is_an_assumption"]["breakeven"]
    central = mod.at("studies/cost.json: gate_g2.breakeven_invoice_count_cross_year")
    assert be["central"] == round(central)
    assert be["lowest"] < be["if_owning_the_model_cost_its_low_end"] < be["central"] < be["highest"]
    assert be["if_half_the_freed_time_were_used"] == pytest.approx(2 * central, abs=1)
    reg = mod.at("studies/cost.json: assumption_register")
    lo = reg["model_annual_cost"]["range"][0] / reg["model_annual_cost"]["central"]
    assert be["if_owning_the_model_cost_its_low_end"] == pytest.approx(central * lo, abs=1)


def test_a_book_clears_the_breakeven_exactly_when_its_volume_reaches_it(a):
    be = a["growth"]["the_threshold_is_an_assumption"]["breakeven"]
    books = a["growth"]["the_market_is_volume"]["books"]
    assert len(books) == 4, "the four real invoice ledgers the project holds"
    for b in books:
        assert b["clears_at_central"] == (b["invoices_per_year"] >= be["central"]), b["book"]
        assert b["clears_if_owning_the_model_cost_its_low_end"] == (
            b["invoices_per_year"] >= be["if_owning_the_model_cost_its_low_end"]
        ), b["book"]


def test_every_disadvantage_says_how_bad_why_and_what_would_mitigate_it(mod, a):
    ids = [w["id"] for w in a["disadvantages"]]
    assert len(ids) == len(set(ids))
    for w in a["disadvantages"]:
        assert w["severity"] in mod.SEVERITIES, w["id"]
        assert w["evidence"] and w["consequence"] and w["mitigation"] and w["status"], w["id"]


def test_what_cannot_be_measured_says_what_would_measure_it(a):
    for u in a["growth"]["unmeasured"]:
        assert u["what"] and u["would_be_measured_by"], u
    for f in a["feasibility"]:
        if f["verdict"] == "unmeasured":
            assert "unmeasured" in f["rule"] or "measures" in f["rule"], f["id"]


def test_the_counts_say_what_the_entries_say(mod, a):
    for verdict in mod.VERDICTS:
        assert a["feasibility_counts"][verdict] == sum(
            f["verdict"] == verdict for f in a["feasibility"]
        )
    by = a["disadvantage_counts"]["by_severity"]
    assert sum(by.values()) == len(a["disadvantages"])
    assert (PROJECT_ROOT / a["figure"]).exists()
