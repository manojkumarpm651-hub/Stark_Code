# ruff: noqa: E501
"""Per-retrain monitoring: what to watch, and what each threshold is allowed to be.

Roadmap 02 phase A3, step 5. Audit 02 (S-2) found that a monitor built the obvious way --
population stability index on the raw history features -- would have alarmed permanently on an
artefact while staying silent about the shift that actually broke calibration. Phase A2 then
measured the shifts that are real. This module is what those two findings add up to.

Three of the four actionable thresholds come from a measurement and are loaded from
reports/b2b7/studies/drift.json, so a changed measurement moves them. ``MEASURED`` names them and a
test asserts each one actually responds, because Audit 03 (X-2) found an earlier version of
this docstring claiming all four were loaded while two were pinned constants. They agreed with
the evidence at the time, which is exactly why nothing noticed: agreement today is not a
mechanism.

The fourth, prediction PSI, is not a measurement and is not pretended to be. It is the field's
conventional 0.25. What justifies using it here is that the quiet case was measured first and
read 0.003 -- a convention is only safe once you know what it says when nothing is wrong.

The pinned fallbacks exist so the module works on a machine without the raw data; they are the
same numbers, and a test asserts they match what drift.json carries.

  C1  base rate against the rate the model was calibrated at
      Alarms at 11.9 % relative: the 90th percentile of year-on-year change over FY2017-FY2021.
      This is the check that was missing. The late rate fell 23 % relative inside one quarter of
      FY2019, and nothing was watching, which is how the top decile came to over-state lateness
      by 12.6 points (Audit 02, F-1).

  C2  prediction PSI
      Alarms at the conventional 0.25. Safe to use here precisely because it was measured while
      nothing was wrong and read 0.003 -- a threshold is only trustworthy once you know what
      the quiet case looks like.

  C3  realised top-decile calibration, where the work list is actually read
      Alarms at 0.047, which is what one year of staleness costs. Aggregate calibration error
      is the wrong statistic: on real data it read a reassuring 0.026 while the top decile was
      out by 12.6 points, because the large low-risk majority dominates the average.

  C4  model age
      Alarms at one year. A model scored on its own year reaches 0.833 AUC and 0.698 a year
      later, and then stops falling. A step, not a slope -- so age is a real alarm, not a
      reminder.

  C5  feature PSI, reported and never the sole alarm
      Split payee from agency, because they are no longer the same story. Before the withheld-
      payee fix (Audit 02, D-1) payee PSI read 1.066 and was an artefact of a third of the
      ledger sharing one key; it now reads 0.013. Agency PSI reads 1.183 and is real -- phase
      A2 found agency history loses 0.195 AUC across a year against payee history's 0.054. So
      agency instability is information, and still not a reason to page anyone on its own.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd

from shironeko.paths import REPORTS

Status = Literal["ok", "warn", "alarm"]

# Pinned fallbacks, identical to what drift.json carries. Used when the drift analysis has not
# been run on this machine, which is the normal case in CI.
DEFAULTS = {
    "base_rate_relative": 0.119,
    "prediction_psi": 0.25,
    "top_decile_gap": 0.047,
    "model_age_days": 365,
}
# which thresholds a changed drift.json moves. prediction_psi is deliberately absent: it is a
# convention, not a measurement, and saying so is the honest version of the claim (Audit 03, X-2)
MEASURED = ("base_rate_relative", "top_decile_gap", "model_age_days")
PROVENANCE = {
    "base_rate_relative": "90th percentile of year-on-year relative change, Oklahoma FY2017-FY2021 (drift.json D1)",
    "prediction_psi": "conventional 0.25; measured at 0.003 with nothing wrong (audit2.json S-2)",
    "top_decile_gap": "the over-statement one year of staleness produces (drift.json, decay by model age)",
    "model_age_days": "AUC falls 0.833 to 0.698 over one year and then flattens (drift.json D3)",
}
# a warn fires at this fraction of the alarm threshold, so a monitor has a middle gear
WARN_FRACTION = 0.6


def thresholds(path=None) -> dict:
    """Alarm thresholds, read from the drift analysis where it exists."""
    out = dict(DEFAULTS)
    p = path or (REPORTS / "b2b7" / "studies" / "drift.json")
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        rec = doc["recommendations"]
        if (v := rec.get("base_rate_alert_relative")) is not None:
            out["base_rate_relative"] = float(v)
        if (v := rec.get("retrain_interval_years")) is not None:
            out["model_age_days"] = int(round(float(v) * 365))
        # the over-statement a one-year-old model produces, which is what the check is for
        gap = doc.get("decay_by_model_age_years", {}).get("top_decile_gap", {}).get("1", {})
        if (v := gap.get("mean_gap")) is not None:
            out["top_decile_gap"] = abs(float(v))
    except (OSError, KeyError, ValueError, TypeError):
        pass  # the pinned defaults are the same numbers; absence is not an error
    return out


def psi(reference, current, bins: int = 10) -> float:
    """Population stability index. Quantile bins from the reference, as is conventional."""
    a = np.asarray(reference, dtype=float)
    b = np.asarray(current, dtype=float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < bins or len(b) < bins:
        return float("nan")
    edges = np.quantile(a, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    pa = np.clip(np.histogram(a, edges)[0] / len(a), 1e-6, None)
    pb = np.clip(np.histogram(b, edges)[0] / len(b), 1e-6, None)
    return float(np.sum((pb - pa) * np.log(pb / pa)))


def top_decile_gap(y, p, frac: float = 0.1) -> float:
    """Predicted minus observed in the top-scoring slice -- where the list is worked."""
    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    k = max(1, int(frac * len(y)))
    top = np.argsort(-p)[:k]
    return float(p[top].mean() - y[top].mean())


def top_decile_sampling_error(p, frac: float = 0.1) -> float:
    """The standard error of the top-decile gap if the model were exactly calibrated there.

    Each of the k top rows is late with its own predicted probability, so the observed share
    varies by sqrt(sum p(1-p)) / k around the predicted one on noise alone.
    """
    p = np.asarray(p, dtype=float)
    k = max(1, int(frac * len(p)))
    top = np.sort(p)[::-1][:k]
    return float(np.sqrt(np.sum(top * (1 - top))) / k)


def base_rate_sampling_error(rate: float, n: int) -> float | None:
    """The standard error of a relative change in the base rate, measured on ``n`` invoices."""
    if not (0.0 < rate < 1.0) or n <= 0:
        return None
    return float(np.sqrt(rate * (1 - rate) / n) / rate)


@dataclass
class Check:
    name: str
    value: float | None
    threshold: float | None
    status: Status
    reading: str
    provenance: str = ""
    informational: bool = False
    # How far the value could move on noise alone, from the rows it was measured on. The
    # thresholds were measured on years of ~800,000 invoices; a small book's top decile is a few
    # hundred rows, and the scheduler acts only beyond twice this (flaw FL-3).
    sampling_error: float | None = None


@dataclass
class MonitorReport:
    checks: list[Check] = field(default_factory=list)
    as_of: str | None = None
    n_scored: int = 0

    @property
    def actionable(self) -> list[Check]:
        return [c for c in self.checks if not c.informational]

    @property
    def status(self) -> Status:
        """The worst actionable status. An informational check never sets it."""
        order = {"ok": 0, "warn": 1, "alarm": 2}
        worst = max((order[c.status] for c in self.actionable), default=0)
        return ("ok", "warn", "alarm")[worst]

    @property
    def alarms(self) -> list[Check]:
        return [c for c in self.actionable if c.status == "alarm"]

    def to_dict(self) -> dict:
        return {
            "as_of": self.as_of,
            "n_scored": self.n_scored,
            "status": self.status,
            "alarms": [c.name for c in self.alarms],
            "checks": [
                {
                    "name": c.name,
                    "value": None if c.value is None else round(float(c.value), 4),
                    "threshold": None if c.threshold is None else round(float(c.threshold), 4),
                    "status": c.status,
                    "reading": c.reading,
                    "provenance": c.provenance,
                    "informational": c.informational,
                    "sampling_error": None
                    if c.sampling_error is None
                    else round(float(c.sampling_error), 4),
                }
                for c in self.checks
            ],
        }

    def summary(self) -> str:
        lines = [f"monitor: {self.status.upper()}  ({self.n_scored:,} invoices scored)"]
        for c in self.checks:
            mark = {"ok": " ok ", "warn": "warn", "alarm": "ALRM"}[c.status]
            tag = " (informational)" if c.informational else ""
            val = "n/a" if c.value is None else f"{c.value:+.4f}"
            lines.append(f"  [{mark}] {c.name:28s} {val:>10s}  {c.reading}{tag}")
        return "\n".join(lines)


def _grade(value: float, limit: float) -> Status:
    if abs(value) >= limit:
        return "alarm"
    return "warn" if abs(value) >= WARN_FRACTION * limit else "ok"


def monitor(
    *,
    scored: pd.DataFrame,
    label: str,
    prediction: str,
    reference_predictions=None,
    current_predictions=None,
    calibration_rate: float | None = None,
    model_trained_on: pd.Timestamp | None = None,
    as_of: pd.Timestamp | None = None,
    payee_features: dict[str, tuple] | None = None,
    agency_features: dict[str, tuple] | None = None,
    limits: dict | None = None,
) -> MonitorReport:
    """Run the per-retrain checks over a scored frame.

    ``scored`` carries the labels and the model's probabilities for a period that has matured
    enough to have outcomes. ``calibration_rate`` is the base rate the model's calibrator was
    fitted at -- the thing C1 compares against, and the reason the F-1 failure was invisible.
    ``payee_features`` and ``agency_features`` map a feature name to (reference, current) arrays
    and are reported without ever raising the overall status on their own.

    ``current_predictions`` is what C2 compares with ``reference_predictions`` when the two should
    be read on a different population from the matured one -- the operating cycle compares the
    open list's scores now with the open list's when the model was fitted, because matured
    invoices and open ones are not the same population and their scores differ on that alone.
    """
    lim = {**thresholds(), **(limits or {})}
    y = scored[label].to_numpy(dtype=float)
    p = scored[prediction].to_numpy(dtype=float)
    rep = MonitorReport(as_of=None if as_of is None else str(as_of.date()), n_scored=len(scored))

    # C1 -- base rate against what the model was calibrated at
    observed = float(y.mean())
    if calibration_rate:
        rel = (observed - calibration_rate) / calibration_rate
        rep.checks.append(
            Check(
                "base_rate_vs_calibration",
                rel,
                lim["base_rate_relative"],
                _grade(rel, lim["base_rate_relative"]),
                f"observed {observed:.3f} against {calibration_rate:.3f} calibrated"
                f" ({rel:+.1%} relative)",
                PROVENANCE["base_rate_relative"],
                sampling_error=base_rate_sampling_error(calibration_rate, len(y)),
            )
        )
    else:
        rep.checks.append(
            Check(
                "base_rate_vs_calibration",
                None,
                lim["base_rate_relative"],
                "warn",
                "no calibration rate recorded on the model, so the check that would have caught"
                " F-1 cannot run",
                PROVENANCE["base_rate_relative"],
            )
        )

    # C2 -- prediction PSI
    if reference_predictions is not None:
        v = psi(reference_predictions, p if current_predictions is None else current_predictions)
        rep.checks.append(
            Check(
                "prediction_psi",
                v,
                lim["prediction_psi"],
                "warn" if np.isnan(v) else _grade(v, lim["prediction_psi"]),
                "the score distribution has moved"
                if v >= lim["prediction_psi"]
                else "scores sit where they did",
                PROVENANCE["prediction_psi"],
            )
        )

    # C3 -- realised calibration where the list is read
    gap = top_decile_gap(y, p)
    rep.checks.append(
        Check(
            "top_decile_calibration",
            gap,
            lim["top_decile_gap"],
            _grade(gap, lim["top_decile_gap"]),
            f"top decile predicts {p[np.argsort(-p)[: max(1, len(p) // 10)]].mean():.3f},"
            f" observes {y[np.argsort(-p)[: max(1, len(p) // 10)]].mean():.3f}",
            PROVENANCE["top_decile_gap"],
            sampling_error=top_decile_sampling_error(p),
        )
    )

    # C4 -- staleness
    if model_trained_on is not None and as_of is not None:
        age = float((as_of - model_trained_on).days)
        rep.checks.append(
            Check(
                "model_age_days",
                age,
                float(lim["model_age_days"]),
                _grade(age, float(lim["model_age_days"])),
                f"trained {model_trained_on:%Y-%m-%d}, {age:.0f} days old",
                PROVENANCE["model_age_days"],
            )
        )

    # C5 -- feature PSI, informational, payee and agency kept apart
    for group, feats in (("payee", payee_features or {}), ("agency", agency_features or {})):
        for name, (ref, cur) in feats.items():
            v = psi(ref, cur)
            rep.checks.append(
                Check(
                    f"feature_psi[{group}]:{name}",
                    v,
                    lim["prediction_psi"],
                    _grade(v, lim["prediction_psi"]),
                    "expected to move: agency late rates are year-specific (A2, D8)"
                    if group == "agency"
                    else "payee features are a real check since the withheld-payee fix (D-1)",
                    informational=True,
                )
            )
    return rep


__all__ = [
    "MEASURED",
    "monitor",
    "MonitorReport",
    "Check",
    "thresholds",
    "psi",
    "top_decile_gap",
    "top_decile_sampling_error",
    "base_rate_sampling_error",
    "DEFAULTS",
    "PROVENANCE",
    "WARN_FRACTION",
]
