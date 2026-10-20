"""Contract tests for Audit 02.

Two jobs. First, guard the register: every claim carries a verdict from a fixed vocabulary,
and the quantitative findings the document asserts are actually what the JSON says, so the
prose can never drift from the evidence. Second, test the experimental feature the audit
built -- the exponentially-weighted history behind S-1 -- for leakage, because a negative
result is only worth reporting if the thing that produced it was implemented correctly.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import numpy as np
import pandas as pd
import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.synth.ledger import LedgerParams, generate_ledger

AUDIT2 = REPORTS / "b2b7" / "audits" / "audit2.json"
VERDICTS = {"CONFIRMED", "PARTLY", "NOT CONFIRMED"}


def _load_audit_script():
    """Import scripts/audits/b2b7_audit2.py by path; it is a script, not a package module."""
    path = PROJECT_ROOT / "scripts" / "audits" / "b2b7_audit2.py"
    spec = importlib.util.spec_from_file_location("b2b7_audit2", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_audit2"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def audit():
    if not AUDIT2.exists():
        pytest.skip("audit2.json not present")
    return json.loads(AUDIT2.read_text(encoding="utf-8"))


def test_every_claim_has_a_verdict(audit):
    reg = audit["register"]
    assert len(reg) >= 14
    for ref, item in reg.items():
        assert item["verdict"] in VERDICTS, f"{ref}: {item['verdict']}"
        assert item["claim"] and len(item["claim"]) > 20, ref
    # an audit that confirms everything has tested nothing
    assert any(v["verdict"] == "NOT CONFIRMED" for v in reg.values())


def test_f1_the_identified_calibration_fix_actually_helps(audit):
    f1 = audit["f1"]
    raw = abs(f1["top_decile_gap"])
    fresh = abs(f1["repair_isotonic_fresh_window"]["top_decile_gap"])
    tail = abs(f1["repair_isotonic_train_tail"]["top_decile_gap"])
    assert raw > 0.05, "F-1 claims a material over-statement"
    assert fresh < raw / 2, "the fix the document recommends must at least halve the gap"
    assert tail > raw, "the document says the shipped calibration step makes it worse"


def test_f4_the_worklist_edge_interval_excludes_zero(audit):
    for dataset in ("real", "synthetic"):
        d = audit["f4"][dataset]
        assert d["lo"] > 0, f"{dataset}: interval must exclude zero for F-4 to be NOT CONFIRMED"
    assert audit["f4"]["verdict"] == "NOT CONFIRMED"


def test_s1_records_that_neither_fix_worked(audit):
    s1 = audit["s1"]
    assert s1["recency_weighting_works"] is False
    assert s1["trend_stratified_calibration_works"] is False
    assert s1["dominant_gap_survives_both_fixes"] is True


def test_s4_power_numbers_are_internally_consistent(audit):
    s4 = audit["s4"]
    # smaller effects need more invoices
    assert s4["n_per_arm_for_5pt_effect"] > s4["n_per_arm_for_10pt_effect"]
    assert s4["n_per_arm_for_10pt_effect"] > s4["n_per_arm_for_15pt_effect"]
    # capping the tail reduces the sample a value endpoint needs
    assert s4["n_per_arm_for_10pct_value_shift_capped_p95"] < s4["n_per_arm_for_10pct_value_shift"]
    assert s4["mde_rate_one_cycle"] > 0.10, "S-4's verdict rests on the MDE exceeding 10 points"


def test_exponentially_weighted_history_is_leak_free():
    """Change an invoice's payment date; features dated before that event must not move."""
    mod = _load_audit_script()
    inv, _, _ = generate_ledger(LedgerParams(n_customers=40, months=10, seed=11))
    base = mod.ew_history(inv)

    settled = inv[inv.pay_dt.notna()].sort_values("pay_dt")
    target = settled.iloc[len(settled) // 2]
    cutoff = target.pay_dt

    tampered = inv.copy()
    i = target.name
    tampered.loc[i, "pay_dt"] = target.pay_dt + pd.to_timedelta(60, unit="D")
    tampered.loc[i, "days_late"] = float(target.days_late) + 60.0
    after = mod.ew_history(tampered)

    before_mask = (inv.inv_dt <= cutoff) & (inv.customer_id == target.customer_id)
    assert before_mask.sum() > 0
    for col in ("ew_late_rate", "ew_dbt_mean", "ew_n_eff"):
        a = base.loc[before_mask, col].to_numpy()
        b = after.loc[before_mask, col].to_numpy()
        np.testing.assert_allclose(a, b, rtol=1e-9, atol=1e-12, err_msg=f"{col} leaked")


def test_exponentially_weighted_history_decays_the_past():
    """A short half-life must weight recent invoices more than a long one does."""
    mod = _load_audit_script()
    inv, _, _ = generate_ledger(LedgerParams(n_customers=40, months=14, seed=5))
    short = mod.ew_history(inv, halflife_days=30.0)
    long = mod.ew_history(inv, halflife_days=3650.0)
    both = short.ew_n_eff.notna() & long.ew_n_eff.notna()
    assert both.sum() > 100
    # effective history count is smaller when the past is discounted harder
    assert short.loc[both, "ew_n_eff"].mean() < long.loc[both, "ew_n_eff"].mean()
    # and the two rates must actually differ, or the weighting does nothing
    d = (short.loc[both, "ew_late_rate"] - long.loc[both, "ew_late_rate"]).abs()
    assert d.mean() > 1e-4
