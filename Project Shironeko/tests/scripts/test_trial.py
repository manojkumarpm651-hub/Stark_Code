"""Contract tests for step 6, the partner trial protocol.

Two jobs, the same two as the Audit 02 tests. First, check the power arithmetic against an
independent implementation, because these four functions produce the number of collections
cycles the engagement is sized for and nothing else in the repository would catch them being
wrong -- a plausible-looking sample size is indistinguishable from a correct one by eye.
Second, guard the register: the figures Trial 01 puts in front of a reader have to be the
figures the code computes, so the prose cannot drift from the evidence.

The independent check is statsmodels' ``power_proportions_2indep``, which solves the opposite
direction of the same problem. If ``n_per_arm_rate`` is right, then at the sample size it
returns the achieved power should come back at the 0.80 it was asked for.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

TRIAL = REPORTS / "b2b7" / "plans" / "trial.json"


def _load_trial_script():
    """Import scripts/plans/b2b7_trial.py by path; it is a script, not a package module."""
    path = PROJECT_ROOT / "scripts" / "plans" / "b2b7_trial.py"
    spec = importlib.util.spec_from_file_location("b2b7_trial", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_trial"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def t():
    return _load_trial_script()


@pytest.fixture(scope="module")
def trial():
    if not TRIAL.exists():
        pytest.skip("trial.json not present")
    return json.loads(TRIAL.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ the rate endpoint
@pytest.mark.parametrize("effect", [0.049, 0.090, 0.123, 0.158])
def test_rate_sample_size_delivers_the_power_it_claims(t, effect):
    """An independent solver should agree that these sample sizes buy 80 % power.

    The tolerance is wide enough to absorb the difference between this closed form, which uses
    unpooled variance, and statsmodels' pooled test statistic, and tight enough that a wrong
    formula -- a missing factor of two, a one-sided z, a squared term in the wrong place --
    would not survive it.
    """
    from statsmodels.stats.proportion import power_proportions_2indep

    p0 = 0.494
    n = t.n_per_arm_rate(p0, effect)
    achieved = power_proportions_2indep(
        diff=-effect, prop2=p0, nobs1=n, ratio=1.0, alternative="two-sided"
    ).power
    assert 0.77 <= achieved <= 0.83, f"effect {effect}: n={n:.0f} gives power {achieved:.3f}"


def test_mde_inverts_the_sample_size(t):
    """The two directions have to be consistent, since the document quotes both."""
    p0 = 0.494
    for effect in (0.02, 0.05, 0.10, 0.20):
        n = t.n_per_arm_rate(p0, effect)
        assert t.mde_rate(p0, n) == pytest.approx(effect, abs=1e-4)


def test_more_sample_detects_less_and_bigger_effects_cost_less(t):
    p0 = 0.494
    mdes = [t.mde_rate(p0, n) for n in (158, 316, 474, 1000, 5000)]
    assert mdes == sorted(mdes, reverse=True), mdes
    sizes = [t.n_per_arm_rate(p0, e) for e in (0.02, 0.05, 0.10, 0.20)]
    assert sizes == sorted(sizes, reverse=True), sizes


def test_a_zero_effect_needs_an_infinite_sample(t):
    assert t.n_per_arm_rate(0.494, 0.0) == float("inf")


# ------------------------------------------------------------------ the value endpoint
def test_value_sample_size_scales_as_the_theory_says(t):
    """Quadratic in the coefficient of variation, inverse-quadratic in the shift.

    This is the whole argument for value being secondary rather than primary, so the scaling
    is worth asserting rather than trusting.
    """
    base = t.n_per_arm_value(cv=8.0, relative_shift=0.10)
    assert t.n_per_arm_value(cv=16.0, relative_shift=0.10) == pytest.approx(4 * base)
    assert t.n_per_arm_value(cv=8.0, relative_shift=0.20) == pytest.approx(base / 4)


def test_value_needs_far_more_sample_than_the_rate(t):
    """The claim the protocol rests on: roughly twenty-five times, at this ledger's dispersion."""
    n_value = t.n_per_arm_value(cv=7.95, relative_shift=0.10)
    n_rate = t.n_per_arm_rate(0.494, 0.10)
    assert n_value / n_rate > 20


# ------------------------------------------------------------------ spillover
def test_spillover_penalty_closed_forms(t):
    assert t.spillover_penalty(0.0) == pytest.approx(1.0)
    assert t.spillover_penalty(0.2) == pytest.approx(1.5625)
    assert t.spillover_penalty(0.5) == pytest.approx(4.0)
    assert t.spillover_penalty(1.0) == float("inf")


def test_total_leakage_makes_the_trial_unmeasurable(t):
    """Not a pathological input to guard against -- it is the honest answer. If every chase
    reaches the control invoices of the same payer, within-payer assignment measures nothing."""
    assert t.spillover_penalty(0.95) > 100


# ------------------------------------------------------------------ the register
def test_the_documents_numbers_are_the_codes_numbers(t, trial):
    """Recompute what Trial 01 prints. Every row of the cycles table and the value table has to
    come back from the functions, or the prose has drifted from the evidence."""
    a = trial["assumptions"]
    p0, per_cycle = a["control_rate"], a["invoices_per_arm_per_cycle"]

    for row in trial["mde_by_cycles"]:
        assert row["n_per_arm"] == per_cycle * row["cycles"]
        assert row["mde_pts"] == pytest.approx(t.mde_rate(p0, row["n_per_arm"]), abs=1e-4)

    cv = a["value_coefficient_of_variation"]
    for row in trial["value_endpoint_power"]:
        assert row["n_per_arm_uncapped"] == pytest.approx(
            t.n_per_arm_value(cv, row["relative_shift"]), rel=0.01
        )

    for row in trial["spillover"]:
        assert row["sample_multiplier"] == pytest.approx(
            t.spillover_penalty(row["leakage"]), abs=1e-4
        )


def test_the_original_design_could_not_detect_what_it_was_for(trial):
    """Audit 02's S-4 finding, which is the reason step 6 exists. If this ever stops holding,
    the protocol is answering a question nobody asked."""
    orig = trial["what_the_original_could_detect"]
    assert orig["mde_pts"] > 0.10


def test_three_cycles_cannot_rule_out_a4s_pessimistic_case(trial):
    """The finding the document leads on, and the one most likely to be quietly lost in a later
    edit: the floor is sized on the effect hoped for, not on the effect that would end the case.
    """
    scenarios = {s["scenario"]: s for s in trial["would_it_settle_a4s_question"]["scenarios"]}
    assert scenarios["central"]["within_a_three_cycle_trial"] is True
    assert scenarios["pessimistic"]["within_a_three_cycle_trial"] is False
    assert (
        scenarios["pessimistic"]["cycles_needed"]
        > trial["protocol"]["duration"]["minimum_cycles"] * 3
    )


def test_the_protocol_states_its_own_limits(trial):
    """A protocol that lists nothing it cannot answer has not been thought about."""
    p = trial["protocol"]
    assert len(p["what_this_trial_cannot_answer"]) >= 3
    assert len(p["analysis_plan_fixed_in_advance"]) >= 3
    assert "underpowered" in json.dumps(p["secondary_endpoint"]).lower()
