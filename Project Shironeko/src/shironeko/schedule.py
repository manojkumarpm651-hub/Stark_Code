# ruff: noqa: E501
"""What a cycle does before it scores, and why (component C-10).

Runbook 01 wrote down what to do when each health check fires, and until the design stage nothing
did it: a calibrator that drifted stayed drifted until somebody read the monitor. ``decide`` applies
those responses in code, before every cycle scores, in this order:

  no model in the store                  train, if the book has enough matured history (FL-2)
  the model is a year old (C4)           retrain: staleness has no partial remedy
  a top-decile gap that survived a       retrain: the ranking has degraded, not just the scale
    fresh calibrator (C3 after C3)
  the base-rate (C1) or top-decile (C3)  recalibrate: refit the calibrator, leave the trees
    check alarms beyond twice its own
    sampling error
  the calibrator is a quarter old        recalibrate: the quarterly refresh
  otherwise                              score with the model as it is

Prediction PSI (C2) and feature movement (C5) never act alone. An alarm inside its own sampling
error is reported as unconfirmed and changes nothing (FL-3): the thresholds were measured on
Oklahoma years of about 800,000 invoices, and on a book of 2,000 open invoices the top decile is
200 rows whose observed late rate moves by more than the threshold on noise alone.

Every threshold is a setting whose default is the measured value and whose source is named. A team
may override one in its store; the value in force, and where it came from, is recorded with every
cycle (FL-4), because every threshold here was measured on one state government's payments.

    from shironeko.schedule import decide
    d = decide(monitor=report, model_trained_on=t0, calibrator_fitted_on=t1, as_of=today)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import pandas as pd

from shironeko.monitoring import PROVENANCE, MonitorReport, thresholds

ACTIONS = ("train", "cannot train yet", "score", "recalibrate", "retrain")

# Training needs this much matured history (FL-2). With 100 late invoices a model's AUC is known
# to about plus or minus 0.05 -- the width that separates a list worth working from a coin.
MIN_TRAIN_INVOICES = 1000
MIN_TRAIN_LATE = 100
# An alarm acts only when its gap exceeds this many of its own sampling errors (FL-3).
CONFIRM_SIGMAS = 2.0

# The checks that may act, and the ones that are only ever reported.
ACTING = ("base_rate_vs_calibration", "top_decile_calibration")
THRESHOLD_OF = {
    "base_rate_vs_calibration": "base_rate_relative",
    "top_decile_calibration": "top_decile_gap",
    "prediction_psi": "prediction_psi",
}


def default_settings() -> dict[str, dict[str, Any]]:
    """Every setting a store holds, with its default and where that default came from.

    The monitor thresholds come from the drift analysis where this machine has it, and are the
    same pinned numbers where it does not (monitoring.DEFAULTS).
    """
    th = thresholds()
    return {
        "objective": {
            "value": "probability",
            "source": "decision D-2: studies/ranking.json, decision.when_to_switch -- the buyer's case is collector time",
            "changed_by": "team lead",
        },
        "recalibrate_every_days": {
            "value": 91,
            "source": "studies/drift.json, recommendations.recalibration_interval -- a 23 % relative drop in one quarter of FY2019",
            "changed_by": "team lead",
        },
        "retrain_every_days": {
            "value": int(th["model_age_days"]),
            "source": PROVENANCE["model_age_days"],
            "changed_by": "team lead",
        },
        "base_rate_relative": {
            "value": float(th["base_rate_relative"]),
            "source": PROVENANCE["base_rate_relative"],
            "changed_by": "team lead",
        },
        "top_decile_gap": {
            "value": float(th["top_decile_gap"]),
            "source": PROVENANCE["top_decile_gap"],
            "changed_by": "team lead",
        },
        "prediction_psi": {
            "value": float(th["prediction_psi"]),
            "source": PROVENANCE["prediction_psi"],
            "changed_by": "team lead",
        },
        "confirm_sigmas": {
            "value": CONFIRM_SIGMAS,
            "source": "flaw FL-3: an alarm acts only beyond twice its own sampling error",
            "changed_by": "fixed",
        },
        "min_train_invoices": {
            "value": MIN_TRAIN_INVOICES,
            "source": "flaw FL-2: with 100 late invoices the model's AUC is known to about plus or minus 0.05",
            "changed_by": "fixed",
        },
        "min_train_late": {
            "value": MIN_TRAIN_LATE,
            "source": "flaw FL-2: with 100 late invoices the model's AUC is known to about plus or minus 0.05",
            "changed_by": "fixed",
        },
        "trial_top_k": {
            "value": 0,
            "source": "plans/trial.json, protocol.unit_of_assignment -- the invoice, stratified by payer; 0 is off",
            "changed_by": "team lead",
        },
        "trial_grace_days": {
            "value": 0,
            "source": "plans/trial.json, protocol.primary_endpoint -- terms plus the team's own grace period",
            "changed_by": "team lead",
        },
        "trial_min_cycles": {
            "value": 3,
            "source": "plans/trial.json, protocol.duration.minimum_cycles",
            "changed_by": "fixed",
        },
        "retention_days": {
            "value": 730,
            "source": "flaw FL-10: two years, long enough for the slowest trial",
            "changed_by": "administrator",
        },
    }


def settings_in_force(stored: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    """The defaults with a store's overrides applied, each saying where its value came from.

    ``stored`` maps a setting to a value, or to {"value": ...}. A fixed setting cannot be
    overridden; asking to is refused rather than ignored, so nobody believes they changed it.
    """
    out = default_settings()
    for name, v in (stored or {}).items():
        if name not in out:
            raise ValueError(f"no setting called {name!r}; settings are {sorted(out)}")
        value = v.get("value") if isinstance(v, dict) else v
        if value == out[name]["value"]:
            continue
        if out[name]["changed_by"] == "fixed":
            raise ValueError(f"{name} is fixed by the design and cannot be overridden")
        default = out[name]["value"]
        out[name] = {
            **out[name],
            "value": value,
            "source": f"overridden in store.json (the default of {default} came from: {out[name]['source']})",
            "overridden": True,
        }
    return out


@dataclass
class Decision:
    """What this cycle does before scoring, why, and the readings and thresholds it used."""

    action: str
    reasons: list[str]
    checks: dict[str, dict[str, Any]] = field(default_factory=dict)
    thresholds: dict[str, dict[str, Any]] = field(default_factory=dict)
    because: list[str] = field(default_factory=list)
    unconfirmed: list[str] = field(default_factory=list)
    shortfall: dict[str, int] | None = None
    # what the decision was taken on: the ages, the last cycle's decision, the matured history
    inputs: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.action not in ACTIONS:
            raise ValueError(f"action must be one of {ACTIONS}, got {self.action!r}")

    @property
    def fits_trees(self) -> bool:
        return self.action in ("train", "retrain")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _thresholds(given: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    s = settings_in_force()
    out = {k: {"value": s[k]["value"], "source": s[k]["source"]} for k in THRESHOLD_OF.values()}
    for k, v in (given or {}).items():
        out[k] = v if isinstance(v, dict) else {"value": v, "source": "given to decide()"}
    return out


def decide(
    *,
    monitor: MonitorReport | None,
    model_trained_on: pd.Timestamp | None,
    calibrator_fitted_on: pd.Timestamp | None,
    as_of: pd.Timestamp,
    last: dict[str, Any] | None = None,
    recalibrate_every_days: int = 91,
    retrain_every_days: int = 365,
    matured: tuple[int, int] | None = None,
    thresholds_in_force: dict[str, Any] | None = None,
    confirm_sigmas: float = CONFIRM_SIGMAS,
    min_train: tuple[int, int] = (MIN_TRAIN_INVOICES, MIN_TRAIN_LATE),
) -> Decision:
    """Runbook 01's responses, applied in code.

    ``monitor`` is this cycle's health report on the invoices matured since the model was
    trained, or None when there is nothing to check yet. ``last`` is the previous cycle's
    decision as a dict. ``matured`` is (matured invoices, of which late), needed only when the
    store has no model. ``thresholds_in_force`` maps a threshold to its value, or to
    {"value", "source"}, and defaults to the measured values.
    """
    as_of = pd.Timestamp(as_of)
    th = _thresholds(thresholds_in_force)
    reasons: list[str] = []
    inputs = {
        "model_age_days": None
        if model_trained_on is None
        else (as_of - pd.Timestamp(model_trained_on)).days,
        "calibrator_age_days": None
        if calibrator_fitted_on is None
        else (as_of - pd.Timestamp(calibrator_fitted_on)).days,
        "last_action": (last or {}).get("action"),
        "last_because": (last or {}).get("because", []),
        "matured": list(matured) if matured else None,
        "retrain_every_days": retrain_every_days,
        "recalibrate_every_days": recalibrate_every_days,
        "confirm_sigmas": confirm_sigmas,
        "min_train": list(min_train),
    }

    # ---------------------------------------------------------------- no model (FL-2)
    if model_trained_on is None:
        n, late = matured or (0, 0)
        need_n, need_late = min_train
        short = {"matured_invoices": max(0, need_n - n), "late_invoices": max(0, need_late - late)}
        if not any(short.values()):
            return Decision(
                "train",
                [
                    f"no model in the store; {n:,} matured invoices, {late:,} of them late, are enough to train on"
                ],
                thresholds=th,
                because=["no_model"],
                inputs=inputs,
            )
        return Decision(
            "cannot train yet",
            [
                f"no model in the store, and {n:,} matured invoices with {late:,} late is short of "
                f"the {need_n:,} and {need_late:,} training needs: {short['matured_invoices']:,} more "
                f"matured invoices and {short['late_invoices']:,} more late ones. No list this cycle."
            ],
            thresholds=th,
            because=["no_model"],
            shortfall=short,
            inputs=inputs,
        )

    # ---------------------------------------------------------------- read the checks
    checks: dict[str, dict[str, Any]] = {}
    confirmed: list[str] = []
    unconfirmed: list[str] = []
    for c in monitor.checks if monitor is not None else []:
        key = THRESHOLD_OF.get(c.name)
        limit = th[key]["value"] if key else c.threshold
        entry = {
            "value": c.value,
            "threshold": limit,
            "threshold_source": th[key]["source"] if key else c.provenance,
            "sampling_error": c.sampling_error,
            "informational": c.informational,
            "alarm": c.value is not None and limit is not None and abs(c.value) >= limit,
            "acts": False,
        }
        if c.name in ACTING and entry["alarm"]:
            se = c.sampling_error
            if se is None or abs(c.value) > confirm_sigmas * se:
                entry["acts"] = True
                confirmed.append(c.name)
            else:
                unconfirmed.append(c.name)
                reasons.append(
                    f"{c.name} reads {c.value:+.4f} against a threshold of {limit:g}, but that is "
                    f"inside {confirm_sigmas:g} sampling errors ({confirm_sigmas * se:.4f}) on the "
                    "rows it was measured on: unconfirmed, nothing done"
                )
        checks[c.name] = entry
    for name in ("prediction_psi",):
        if checks.get(name, {}).get("alarm"):
            reasons.append(f"{name} alarms, and never acts alone: reported, nothing done")
    if any(k.startswith("feature_psi") and v["alarm"] for k, v in checks.items()):
        reasons.append("feature movement is reported and never acts alone")

    def done(action: str, why: str, because: list[str]) -> Decision:
        return Decision(action, [why, *reasons], checks, th, because, unconfirmed, None, inputs)

    # ---------------------------------------------------------------- the runbook, in order
    age = (as_of - pd.Timestamp(model_trained_on)).days
    if age >= retrain_every_days:
        return done(
            "retrain",
            f"the model is {age} days old, at or past the {retrain_every_days} at which it is "
            "retrained (C4): staleness has no partial remedy",
            ["model_age_days"],
        )
    if (
        last
        and last.get("action") == "recalibrate"
        and "top_decile_calibration" in last.get("because", [])
        and "top_decile_calibration" in confirmed
    ):
        return done(
            "retrain",
            "the top-decile gap survived the fresh calibrator the last cycle fitted for it (C3), "
            "so the ranking has degraded and not only the scale",
            ["top_decile_calibration"],
        )
    if confirmed:
        return done(
            "recalibrate",
            "confirmed alarm on " + " and ".join(confirmed) + ": refit the calibrator on the "
            "latest matured invoices and leave the trees (C1, C3)",
            confirmed,
        )
    if calibrator_fitted_on is not None:
        cal_age = (as_of - pd.Timestamp(calibrator_fitted_on)).days
        if cal_age >= recalibrate_every_days:
            return done(
                "recalibrate",
                f"the calibrator is {cal_age} days old, at or past the {recalibrate_every_days} at "
                "which it is refreshed",
                ["calibrator_age"],
            )
    return done(
        "score", "nothing confirmed alarming and nothing due: score with the model as it is", []
    )


__all__ = [
    "ACTIONS",
    "CONFIRM_SIGMAS",
    "Decision",
    "MIN_TRAIN_INVOICES",
    "MIN_TRAIN_LATE",
    "decide",
    "default_settings",
    "settings_in_force",
]
