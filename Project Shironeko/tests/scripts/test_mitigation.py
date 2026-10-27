"""Mitigation 01 (step 41): methods for every disadvantage Audit 04 recorded, and the order of work.

mitigation.json sizes three effects from their sources; these tests size them again, and hold the
register to Audit 04 -- a disadvantage added there without a method here fails.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

PLAN = REPORTS / "b2b7" / "plans" / "mitigation.json"
AUDIT = REPORTS / "b2b7" / "audits" / "audit4.json"


@pytest.fixture(scope="module")
def mod():
    path = PROJECT_ROOT / "scripts" / "plans" / "b2b7_mitigation.py"
    spec = importlib.util.spec_from_file_location("b2b7_mitigation", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_mitigation"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def m():
    if not PLAN.exists():
        pytest.skip("mitigation.json has not been generated")
    return json.loads(PLAN.read_text(encoding="utf-8"))


def test_every_disadvantage_audit_04_records_has_a_method(m):
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    assert [w["id"] for w in m["disadvantages"]] == [w["id"] for w in audit["disadvantages"]]
    assert all(w["methods"] for w in m["disadvantages"])


def test_every_method_says_what_it_needs_and_what_it_would_do(mod, m):
    for w in m["disadvantages"]:
        for x in w["methods"]:
            assert x["needs"] in mod.NEEDS, (w["id"], x["method"])
            assert x["method"] and x["effect"] and x["effort"], (w["id"], x)


def test_the_order_of_work_is_what_can_start_today_most_severe_first(mod, m):
    today = m["order_of_work"]["startable_today"]
    assert all(x["startable_now"] and x["needs"] != "have" for x in today)
    ranks = [mod.SEVERITY_ORDER[x["severity"]] for x in today]
    assert ranks == sorted(ranks)
    assert all(not x["startable_now"] for x in m["order_of_work"]["waiting_on_someone"])


def test_the_three_sizes_follow_from_their_sources(mod, m):
    s = m["sizes"]
    assert mod.cash_segment() == s["cash_on_large_invoices"]
    assert mod.trial_size() == s["a_trial_in_three_cycles"]
    assert mod.cycle_compute() == s["what_a_cycle_costs_in_computing"]
    cash = s["cash_on_large_invoices"]
    assert 0 < cash["share_of_invoices_above_it"] < cash["share_of_invoiced_value_above_it"] <= 1
