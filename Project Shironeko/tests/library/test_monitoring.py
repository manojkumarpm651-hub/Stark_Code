"""Tests for the per-retrain monitor (Roadmap 02 phase A3, step 5).

A monitor is only worth having if it fires when it should and stays quiet when it should not,
so each check is tested in both directions. The quiet direction matters as much as the loud
one: Audit 02 (S-2) found that a monitor built on raw feature PSI would have alarmed
permanently on an artefact, which is the failure mode that trains people to ignore alarms.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from shironeko.monitoring import (
    DEFAULTS,
    MEASURED,
    PROVENANCE,
    monitor,
    psi,
    thresholds,
    top_decile_gap,
)
from shironeko.paths import REPORTS

RNG = np.random.default_rng(0)


def scored_frame(n=4000, base=0.12, skill=1.6, seed=0):
    """A frame of labels and calibrated-ish scores with a controllable base rate."""
    rng = np.random.default_rng(seed)
    z = rng.normal(size=n)
    p = 1 / (1 + np.exp(-(skill * z + np.log(base / (1 - base)))))
    y = rng.binomial(1, p)
    return pd.DataFrame({"late": y, "p": p})


def test_every_threshold_has_a_stated_provenance():
    """A threshold without a reason is a number someone made up."""
    assert set(DEFAULTS) == set(PROVENANCE)
    for k, text in PROVENANCE.items():
        assert len(text) > 30, k
        assert any(w in text for w in ("drift.json", "audit2.json")), f"{k} cites no measurement"


def test_thresholds_load_from_the_drift_analysis_and_fall_back_cleanly(tmp_path):
    assert thresholds()["base_rate_relative"] == pytest.approx(0.119, abs=0.02)
    missing = thresholds(tmp_path / "nope.json")
    assert missing == DEFAULTS, "absence of the analysis must not change the numbers silently"
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert thresholds(bad) == DEFAULTS


def test_psi_is_zero_for_the_same_distribution_and_large_for_a_shifted_one():
    a = RNG.normal(size=5000)
    assert abs(psi(a, RNG.normal(size=5000))) < 0.05
    assert psi(a, RNG.normal(loc=1.5, size=5000)) > 0.25
    assert np.isnan(psi([1.0, 2.0], [1.0]))


def test_top_decile_gap_signs_the_right_way():
    y = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 1])
    over = np.linspace(0.1, 0.9, 10)
    assert top_decile_gap(y, over[::-1]) > 0  # highest score on a zero -> over-stated
    assert top_decile_gap(np.ones(10), over) < 0  # all late -> under-stated


def test_quiet_when_nothing_has_moved():
    """The direction that keeps a monitor trusted."""
    df = scored_frame(base=0.12, seed=1)
    rep = monitor(
        scored=df,
        label="late",
        prediction="p",
        reference_predictions=scored_frame(base=0.12, seed=2).p.to_numpy(),
        calibration_rate=float(df.late.mean()),
        model_trained_on=pd.Timestamp("2026-09-01"),
        as_of=pd.Timestamp("2026-10-01"),
    )
    assert rep.status == "ok", rep.summary()
    assert rep.alarms == []


def test_base_rate_check_fires_on_the_shift_that_caused_f1():
    """FY2019 fell 23 % relative in a quarter and nothing was watching (Audit 02, F-1).

    The shift is stated against the frame's REALISED rate rather than the generator's logit
    intercept, which is not the same number once the scores carry any skill."""
    df = scored_frame(base=0.12, seed=3)
    realised = float(df.late.mean())
    # the model was calibrated when lateness was a quarter higher than it is now
    calibrated_at = realised * 1.25
    rep = monitor(scored=df, label="late", prediction="p", calibration_rate=calibrated_at)
    c = next(c for c in rep.checks if c.name == "base_rate_vs_calibration")
    assert c.status == "alarm", c.reading
    assert c.value == pytest.approx(-0.2, abs=0.01), "the rate fell, so the change is negative"
    assert rep.status == "alarm"

    # and the same magnitude the other way round still alarms
    up = monitor(scored=df, label="late", prediction="p", calibration_rate=realised / 1.25)
    assert next(c for c in up.checks if c.name == "base_rate_vs_calibration").value > 0.119


def test_a_missing_calibration_rate_is_itself_a_warning():
    """Silence is not success: a model with no recorded calibration rate cannot be checked."""
    rep = monitor(scored=scored_frame(seed=4), label="late", prediction="p")
    c = next(c for c in rep.checks if c.name == "base_rate_vs_calibration")
    assert c.status == "warn" and c.value is None
    assert rep.status == "warn"


def test_calibration_check_fires_when_the_top_decile_is_overstated():
    df = scored_frame(base=0.12, seed=5)
    df["p"] = np.clip(df.p * 2.2, 0, 0.999)  # inflate scores without reordering them
    rep = monitor(scored=df, label="late", prediction="p", calibration_rate=float(df.late.mean()))
    c = next(c for c in rep.checks if c.name == "top_decile_calibration")
    assert c.status == "alarm", c.reading
    assert c.value > 0.047


def test_staleness_fires_at_a_year_and_not_before():
    df = scored_frame(seed=6)
    kw = {
        "scored": df,
        "label": "late",
        "prediction": "p",
        "calibration_rate": float(df.late.mean()),
        "as_of": pd.Timestamp("2026-10-01"),
    }
    fresh = monitor(**kw, model_trained_on=pd.Timestamp("2026-08-01"))
    stale = monitor(**kw, model_trained_on=pd.Timestamp("2025-06-01"))
    assert next(c for c in fresh.checks if c.name == "model_age_days").status == "ok"
    assert next(c for c in stale.checks if c.name == "model_age_days").status == "alarm"


def test_feature_psi_is_informational_and_never_raises_the_status():
    """S-2's lesson, encoded: agency PSI reads 1.18 while nothing is wrong, so it reports."""
    df = scored_frame(base=0.12, seed=7)
    ref = RNG.normal(size=3000)
    rep = monitor(
        scored=df,
        label="late",
        prediction="p",
        calibration_rate=float(df.late.mean()),
        agency_features={"ag_late_rate": (ref, RNG.normal(loc=3.0, size=3000))},
        payee_features={"ve_late_rate": (ref, RNG.normal(size=3000))},
    )
    agency = next(c for c in rep.checks if c.name.endswith("ag_late_rate"))
    assert agency.status == "alarm" and agency.informational
    assert rep.status == "ok", "an informational check must not page anyone"
    assert agency not in rep.actionable


def test_report_serialises_with_thresholds_and_provenance():
    df = scored_frame(seed=8)
    d = monitor(
        scored=df, label="late", prediction="p", calibration_rate=float(df.late.mean())
    ).to_dict()
    assert d["status"] in {"ok", "warn", "alarm"}
    assert d["n_scored"] == len(df)
    for c in d["checks"]:
        assert {"name", "value", "threshold", "status", "reading", "informational"} <= set(c)
    actionable = [c for c in d["checks"] if not c["informational"]]
    assert all(c["provenance"] for c in actionable), "an actionable check must cite its evidence"


def test_every_measured_threshold_responds_to_a_changed_measurement(tmp_path):
    """Audit 03 (X-2): the module claimed four thresholds loaded from the drift analysis and two
    were pinned constants. They agreed with the evidence, so nothing noticed -- which is the
    point. A citation is only honest if changing the cited measurement changes the number."""
    live = REPORTS / "b2b7" / "studies" / "drift.json"
    if not live.exists():
        pytest.skip("drift.json not present")
    doc = json.loads(live.read_text(encoding="utf-8"))
    doc["recommendations"]["base_rate_alert_relative"] = 0.5
    doc["recommendations"]["retrain_interval_years"] = 2
    doc["decay_by_model_age_years"]["top_decile_gap"]["1"]["mean_gap"] = 0.2
    probe = tmp_path / "drift.json"
    probe.write_text(json.dumps(doc), encoding="utf-8")

    moved = thresholds(probe)
    for name in MEASURED:
        assert moved[name] != DEFAULTS[name], f"{name} claims a measurement it does not read"
    assert moved["prediction_psi"] == DEFAULTS["prediction_psi"], (
        "prediction PSI is a convention, not a measurement, and must not pretend otherwise"
    )


def test_the_pinned_fallbacks_match_what_the_evidence_says():
    """The fallbacks exist for a machine without the raw data. They must be the same numbers."""
    live = REPORTS / "b2b7" / "studies" / "drift.json"
    if not live.exists():
        pytest.skip("drift.json not present")
    doc = json.loads(live.read_text(encoding="utf-8"))
    assert DEFAULTS["base_rate_relative"] == pytest.approx(
        doc["recommendations"]["base_rate_alert_relative"]
    )
    assert DEFAULTS["model_age_days"] == round(
        float(doc["recommendations"]["retrain_interval_years"]) * 365
    )
    assert DEFAULTS["top_decile_gap"] == pytest.approx(
        abs(doc["decay_by_model_age_years"]["top_decile_gap"]["1"]["mean_gap"])
    )
    assert set(MEASURED) <= set(DEFAULTS)
