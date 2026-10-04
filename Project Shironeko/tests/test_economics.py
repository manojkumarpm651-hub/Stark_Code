"""Tests for the cost model (Roadmap 02 phase A4, step 4, gate G2).

A cost model is a chain of arithmetic over numbers nobody has measured, which makes it the
easiest thing in the project to get quietly wrong: there is no data to contradict it. So the
tests here check the properties the conclusions rest on -- that the channels add, that the
break-evens invert the cases they come from, that a zero edge cannot be rescued by generosity
elsewhere -- rather than the values, which are assumptions and are meant to be replaced.
"""

from __future__ import annotations

import math

import pytest
from shironeko.economics import (
    ASSUMPTION_REGISTER,
    Assumptions,
    benefit_rate,
    breakeven_annual_late_value,
    breakeven_chase_effectiveness,
    breakeven_invoice_count,
    breakeven_invoice_value,
    breakeven_writeoff_share,
    capacity_case,
    carry_rate,
    sensitivity,
    value_case,
)

BOOK = {"annual_late_value": 200_000_000.0, "edge": 0.0144, "annual_invoices": 800_000.0}


def test_every_assumption_is_named_ranged_and_has_its_standing_declared():
    """An assumption without a stated standing is a number pretending to be evidence."""
    central = Assumptions.central()
    for name, spec in ASSUMPTION_REGISTER.items():
        assert hasattr(central, name), name
        assert spec["standing"] in {"measured", "market", "assumed", "unmeasured"}, name
        lo, hi = spec["range"]
        assert lo <= spec["central"] <= hi, name
        assert len(spec["basis"]) > 40, name
        assert spec["unit"], name


def test_the_two_benefit_channels_add_and_neither_is_hidden():
    a = Assumptions.central()
    assert carry_rate(a) == pytest.approx(benefit_rate(a)), "write-off defaults to zero"
    b = a.with_(writeoff_recovery_share=0.003)
    assert benefit_rate(b) == pytest.approx(carry_rate(a) + 0.003)
    assert carry_rate(a.with_(chase_success_prob=0.0)) == 0.0


def test_a_chase_that_never_works_is_worth_nothing():
    a = Assumptions.central().with_(chase_success_prob=0.0)
    assert benefit_rate(a) == 0.0
    assert math.isinf(breakeven_invoice_value(a))
    assert math.isinf(breakeven_annual_late_value(a, edge=0.05))


def test_break_even_invoice_value_inverts_the_benefit_rate():
    a = Assumptions.central().with_(writeoff_recovery_share=0.002)
    v = breakeven_invoice_value(a)
    assert v * benefit_rate(a) == pytest.approx(a.cost_per_chase)


def test_break_even_annual_late_value_inverts_the_value_case():
    a = Assumptions.central()
    need = breakeven_annual_late_value(a, edge=BOOK["edge"])
    c = value_case(a, annual_late_value=need, edge=BOOK["edge"], annual_invoices=0.0)
    assert c["annual_net"] == pytest.approx(0.0, abs=1e-6)


def test_break_even_invoice_count_inverts_the_capacity_case():
    a = Assumptions.central()
    need = breakeven_invoice_count(a, depth_saved=0.0067)
    c = capacity_case(a, annual_invoices=need, depth_saved=0.0067)
    assert c["annual_net"] == pytest.approx(0.0, abs=1e-6)


def test_a_non_positive_edge_cannot_be_rescued_by_any_assumption():
    """The finding that decides G2's cash framing. The edge multiplies every benefit, so if it
    is zero or negative there is no write-off share and no chase effectiveness that helps."""
    a = Assumptions.central()
    for edge in (0.0, -0.01):
        assert math.isinf(breakeven_annual_late_value(a, edge=edge))
        assert math.isinf(breakeven_writeoff_share(a, annual_late_value=1e9, edge=edge))
        assert math.isinf(breakeven_chase_effectiveness(a, annual_late_value=1e9, edge=edge))
        c = value_case(a, annual_late_value=1e9, edge=edge, annual_invoices=1e6)
        assert c["annual_benefit"] <= 0


def test_the_solved_write_off_share_makes_the_case_break_even():
    a = Assumptions.central()
    w = breakeven_writeoff_share(a, annual_late_value=BOOK["annual_late_value"], edge=BOOK["edge"])
    c = value_case(
        a.with_(writeoff_recovery_share=w),
        annual_late_value=BOOK["annual_late_value"],
        edge=BOOK["edge"],
        annual_invoices=0.0,
    )
    assert c["annual_net"] == pytest.approx(0.0, abs=1.0)


def test_cost_per_chase_cancels_out_of_the_value_framing_and_not_the_capacity_one():
    """The structural claim the two framings rest on: at fixed capacity the model changes which
    invoices are chased, not how many, so the cost of a chase is not part of its benefit."""
    a = Assumptions.central()
    kw = {
        "annual_late_value": BOOK["annual_late_value"],
        "edge": BOOK["edge"],
        "annual_invoices": 0.0,
    }
    assert value_case(a.with_(cost_per_chase=1.0), **kw)["annual_benefit"] == pytest.approx(
        value_case(a.with_(cost_per_chase=12.0), **kw)["annual_benefit"]
    )
    cheap = capacity_case(a.with_(cost_per_chase=1.0), annual_invoices=1e6, depth_saved=0.01)
    dear = capacity_case(a.with_(cost_per_chase=12.0), annual_invoices=1e6, depth_saved=0.01)
    assert dear["annual_benefit"] > cheap["annual_benefit"] * 10


def test_cycles_per_year_cancels_out_of_the_value_framing():
    a = Assumptions.central()
    kw = {
        "annual_late_value": BOOK["annual_late_value"],
        "edge": BOOK["edge"],
        "annual_invoices": 0.0,
    }
    assert value_case(a.with_(cycles_per_year=4), **kw)["annual_net"] == pytest.approx(
        value_case(a.with_(cycles_per_year=52), **kw)["annual_net"]
    )


def test_unredeployed_time_is_not_a_saving():
    a = Assumptions.central()
    c = capacity_case(a, annual_invoices=1e6, depth_saved=0.01, redeploy_share=0.0)
    assert c["annual_benefit"] == 0.0
    assert not c["pays_for_itself"]
    assert "redeployed" in c["depends_on"]


def test_sensitivity_ranks_by_swing_and_flags_what_changes_the_verdict():
    a = Assumptions.central()
    rows = sensitivity(
        a,
        annual_late_value=BOOK["annual_late_value"],
        edge=BOOK["edge"],
        annual_invoices=BOOK["annual_invoices"],
        precision_gain=0.02,
    )
    assert "base_annual_net" in rows[0]
    body = [r for r in rows if "assumption" in r]
    assert body, "no assumptions varied"
    assert body == sorted(body, key=lambda r: -r["swing"]), "not ranked by swing"
    for r in body:
        assert (
            r["low"]["value"] <= r["central"] <= r["high"]["value"] or r["standing"] == "unmeasured"
        )
        assert isinstance(r["changes_the_verdict"], bool)


def test_assumptions_are_immutable_so_a_scenario_cannot_leak_into_the_base_case():
    a = Assumptions.central()
    b = a.with_(cost_per_chase=99.0)
    assert a.cost_per_chase != 99.0 and b.cost_per_chase == 99.0
    with pytest.raises(AttributeError):
        a.cost_per_chase = 1.0  # type: ignore[misc]
