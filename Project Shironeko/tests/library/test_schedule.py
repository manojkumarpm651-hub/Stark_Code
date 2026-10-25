"""What a cycle does before it scores (C-10): Runbook 01's responses, applied in code.

Each test builds the monitor's readings directly, so every rule is tested on the reading that
should trigger it and on nothing else.
"""

from __future__ import annotations

import pandas as pd
import pytest
from shironeko.cycles import CycleStore
from shironeko.monitoring import Check, MonitorReport
from shironeko.schedule import decide

T = pd.Timestamp("2025-06-30")


def _monitor(c1=0.0, c3=0.0, *, se1=0.01, se3=0.01, psi=None, feature_psi=None) -> MonitorReport:
    checks = [
        Check("base_rate_vs_calibration", c1, 0.119, "ok", "", sampling_error=se1),
        Check("top_decile_calibration", c3, 0.047, "ok", "", sampling_error=se3),
    ]
    if psi is not None:
        checks.append(Check("prediction_psi", psi, 0.25, "ok", ""))
    if feature_psi is not None:
        checks.append(
            Check(
                "feature_psi[agency]:h_late_rate", feature_psi, 0.25, "ok", "", informational=True
            )
        )
    return MonitorReport(checks=checks)


def _young(**k):
    """A model trained a month ago with a calibrator fitted a month ago."""
    return decide(
        model_trained_on=T - pd.Timedelta(30, unit="D"),
        calibrator_fitted_on=T - pd.Timedelta(30, unit="D"),
        as_of=T,
        **k,
    )


def test_a_year_old_model_is_retrained():
    d = decide(
        monitor=_monitor(),
        model_trained_on=T - pd.Timedelta(365, unit="D"),
        calibrator_fitted_on=T - pd.Timedelta(10, unit="D"),
        as_of=T,
    )
    assert d.action == "retrain" and d.because == ["model_age_days"]
    assert d.fits_trees


def test_a_quarter_old_calibrator_is_refitted():
    d = decide(
        monitor=_monitor(),
        model_trained_on=T - pd.Timedelta(120, unit="D"),
        calibrator_fitted_on=T - pd.Timedelta(91, unit="D"),
        as_of=T,
    )
    assert d.action == "recalibrate" and d.because == ["calibrator_age"]


def test_a_base_rate_alarm_refits_the_calibrator_not_the_trees():
    d = _young(monitor=_monitor(c1=0.20))
    assert d.action == "recalibrate"
    assert not d.fits_trees, "a base-rate shift is a calibration problem; the trees stay"
    assert "base_rate_vs_calibration" in d.because


def test_a_top_decile_gap_that_survives_a_fresh_calibrator_retrains():
    last = {"action": "recalibrate", "because": ["top_decile_calibration"]}
    d = _young(monitor=_monitor(c3=0.08), last=last)
    assert d.action == "retrain"
    # the same gap without that history is a calibration problem first
    assert _young(monitor=_monitor(c3=0.08)).action == "recalibrate"


def test_score_movement_alone_changes_nothing():
    d = _young(monitor=_monitor(psi=0.9, feature_psi=1.2))
    assert d.action == "score"
    assert d.checks["prediction_psi"]["alarm"] and not d.checks["prediction_psi"]["acts"]
    assert any("never acts alone" in r for r in d.reasons)


def test_a_quiet_monitor_and_a_fresh_model_just_score():
    d = _young(monitor=_monitor())
    assert d.action == "score" and d.because == [] and not d.unconfirmed


def test_the_first_cycle_trains():
    d = decide(
        monitor=None, model_trained_on=None, calibrator_fitted_on=None, as_of=T, matured=(5000, 900)
    )
    assert d.action == "train" and d.fits_trees


@pytest.mark.parametrize(
    ("matured", "short"),
    [
        ((999, 500), {"matured_invoices": 1, "late_invoices": 0}),
        ((2000, 99), {"matured_invoices": 0, "late_invoices": 1}),
    ],
)
def test_a_book_without_enough_matured_history_cannot_train_yet(matured, short):
    d = decide(
        monitor=None, model_trained_on=None, calibrator_fitted_on=None, as_of=T, matured=matured
    )
    assert d.action == "cannot train yet"
    assert d.shortfall == short
    assert "No list this cycle" in d.reasons[0]


def test_a_gap_within_sampling_noise_does_not_act():
    """FL-3: 0.06 is above the 0.047 threshold, but inside two sampling errors of 0.04."""
    d = _young(monitor=_monitor(c3=0.06, se3=0.04))
    assert d.action == "score"
    assert d.unconfirmed == ["top_decile_calibration"]
    assert any("unconfirmed" in r for r in d.reasons)
    # the same gap measured on enough rows to be sure of it acts
    assert _young(monitor=_monitor(c3=0.06, se3=0.01)).action == "recalibrate"


def test_a_threshold_override_is_recorded_with_the_cycle(tmp_path):
    """FL-4: a team may override a threshold; the decision uses it and the cycle records it."""
    store = CycleStore(tmp_path / "store", settings={"base_rate_relative": 0.08})
    s = store.settings
    assert s["base_rate_relative"]["value"] == 0.08
    assert s["base_rate_relative"]["source"].startswith("overridden in store.json")
    in_force = {
        k: {"value": s[k]["value"], "source": s[k]["source"]}
        for k in ("base_rate_relative", "top_decile_gap", "prediction_psi")
    }
    m = _monitor(c1=0.10)
    assert _young(monitor=m).action == "score", "0.10 is inside the measured default of 0.119"
    d = _young(monitor=m, thresholds_in_force=in_force)
    assert d.action == "recalibrate", "and outside the team's 0.08"
    assert d.thresholds["base_rate_relative"]["value"] == 0.08

    export = tmp_path / "export.csv"
    export.write_text("invoice,amount\nA,1\n", encoding="utf-8")
    cycle = store.begin(T, export)
    cycle.record(d.to_dict(), m.to_dict(), "model", None)
    cycle.close()
    rec = store.cycles()[0]
    assert rec["decision"]["thresholds"]["base_rate_relative"]["value"] == 0.08
    assert rec["decision"]["checks"]["base_rate_vs_calibration"]["threshold"] == 0.08
