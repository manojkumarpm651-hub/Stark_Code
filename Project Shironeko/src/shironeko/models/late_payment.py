# ruff: noqa: E501
"""Late-payment model (Milestone 3): probability of paying late, expected days late, and a
plain-language reason per invoice.

Two gradient-boosted models on the known-at-time ledger features:
  classifier  P(paid after the due date), calibrated on a held-out validation slice
  regressor   days late, trained on late invoices only (clipped at 120)

Explanations come from LightGBM's own per-feature contributions (``pred_contrib``), so no
extra dependency is needed and the reason shown to a collector is exactly what moved the
score. The model is saved and loaded with joblib.

Calibration is kept separable from the trees, because Audit 02 (F-1) found that it has to
be. A calibrator fitted during ``fit`` carries the base rate of the training period; when
that rate moves -- it fell by a fifth over one quarter in the Oklahoma ledger -- the frozen
calibrator pushes scores further in the wrong direction, and the top decile of the work list
was over-stated by 12.9 points rather than corrected. ``recalibrate`` refits it on freshly
settled invoices (12.9 points to 3.0); ``set_prior`` corrects for a known base rate when
nothing has settled yet (12.9 to 6.5). Both are monotone, so neither changes the order of a
work list -- only the numbers a human reads.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

from shironeko.features.ledger import FEATURES

DAYS_LATE_CAP = 120

# how each feature is described to a collector; {v} is the feature value
PHRASES = {
    "h_late_rate": ("paid {pct} of past invoices late", "pct"),
    "h_dbt_mean": ("typically settles {v:.0f} days beyond terms", "num"),
    "h_dbt_std": ("lateness varies by about {v:.0f} days", "num"),
    "h_n": ("{v:.0f} settled invoices of history", "num"),
    "h_dispute_rate": ("disputed {pct} of past invoices", "pct"),
    "h_last_late": ("last invoice was {late}", "late"),
    "h_days_since_last_settle": ("last settlement {v:.0f} days ago", "num"),
    "t_late_rate": ("{pct} late in the last 90 days", "pct"),
    "t_dbt_mean": ("{v:.0f} days beyond terms recently", "num"),
    "trend_late": ("recent lateness is {trend}", "trend"),
    "open_n": ("{v:.0f} invoices already open", "num"),
    "open_amt": ("{money} already outstanding", "money"),
    "rel_age_days": ("customer for {v:.0f} days", "num"),
    "amount": ("invoice of {money}", "money"),
    "log_amount": ("invoice of {money_exp}", "money_exp"),
    "amount_rel": ("{v:.1f}x this customer's usual invoice", "num"),
    "terms": ("{v:.0f}-day terms", "num"),
    "disputed": ("invoice is disputed|invoice is not disputed", "flag"),
    "month": ("raised in month {v:.0f}", "num"),
    "due_dow": ("due on weekday {v:.0f}", "num"),
    "dec_jan": ("raised in December or January|not raised in December or January", "flag"),
    "t_n": ("{v:.0f} settled in the last 90 days", "num"),
    "h_last_pay_weekday": ("usually pays on weekday {v:.0f}", "num"),
}


def _shift_prior(p: np.ndarray, from_rate: float, to_rate: float) -> np.ndarray:
    """Move calibrated probabilities from the base rate they were fitted at to another one.

    The standard prior correction: multiply the odds by the ratio of the target prior odds to
    the prior odds the probabilities carry. Strictly monotone in ``p``, so a work list ordered
    by score, or by score times amount, keeps exactly the order it had.
    """
    if not (0.0 < from_rate < 1.0) or not (0.0 < to_rate < 1.0):
        return p
    q = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    ratio = (to_rate / (1 - to_rate)) / (from_rate / (1 - from_rate))
    with np.errstate(divide="ignore", invalid="ignore"):
        odds = np.where(q >= 1.0, np.inf, q / (1.0 - q)) * ratio
        out = np.where(np.isinf(odds), 1.0, odds / (1.0 + odds))
    # certainty is preserved exactly: zero odds stay zero whatever the prior
    return np.where(q <= 0.0, 0.0, out)


def _phrase(feature: str, value: float) -> str:
    tmpl, kind = PHRASES.get(feature, (f"{feature} = {{v:.2f}}", "num"))
    if pd.isna(value):
        return f"no {feature.replace('_', ' ')} yet"
    if kind == "pct":
        return tmpl.format(pct=f"{value:.0%}")
    if kind == "money":
        return tmpl.format(money=f"{value:,.0f}")
    if kind == "money_exp":
        return tmpl.format(money_exp=f"{np.expm1(value):,.0f}")
    if kind == "late":
        return tmpl.format(late="late" if value >= 0.5 else "on time")
    if kind == "trend":
        return tmpl.format(
            trend="rising" if value > 0.05 else ("falling" if value < -0.05 else "flat")
        )
    if kind == "flag":
        yes, no = tmpl.split("|")
        return yes if value >= 0.5 else no
    return tmpl.format(v=value)


@dataclass
class LatePaymentModel:
    features: list[str] = field(default_factory=lambda: list(FEATURES))
    seed: int = 42
    clf: lgb.LGBMClassifier | None = None
    reg: lgb.LGBMRegressor | None = None
    calibrator: IsotonicRegression | None = None
    calibration_rate: float | None = None  # the base rate the calibrator was fitted at
    prior_rate: float | None = None  # the base rate to correct predictions to, if known
    meta: dict = field(default_factory=dict)

    # ---- training
    def fit(
        self,
        X: pd.DataFrame,
        late: pd.Series,
        days_late: pd.Series,
        dates: pd.Series,
        calib_frac: float = 0.15,
    ) -> LatePaymentModel:
        """Fit on rows ordered by ``dates``; the last ``calib_frac`` of them calibrate the probabilities."""
        order = np.argsort(dates.values, kind="stable")
        n_cal = int(calib_frac * len(order))
        fit_idx, cal_idx = order[:-n_cal], order[-n_cal:]
        Xf = X[self.features]
        self.clf = lgb.LGBMClassifier(
            n_estimators=500,
            learning_rate=0.03,
            num_leaves=31,
            min_child_samples=40,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            reg_lambda=2.0,
            random_state=self.seed,
            verbose=-1,
        )
        self.clf.fit(Xf.iloc[fit_idx], late.iloc[fit_idx])
        raw_cal = self.clf.predict_proba(Xf.iloc[cal_idx])[:, 1]
        self.calibrator = IsotonicRegression(out_of_bounds="clip").fit(raw_cal, late.iloc[cal_idx])
        self.calibration_rate = float(late.iloc[cal_idx].mean())
        self.prior_rate = None
        late_rows = late.values == 1
        self.reg = lgb.LGBMRegressor(
            n_estimators=400,
            learning_rate=0.03,
            num_leaves=15,
            min_child_samples=40,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            random_state=self.seed,
            verbose=-1,
        )
        self.reg.fit(Xf[late_rows], days_late[late_rows].clip(upper=DAYS_LATE_CAP))
        self.meta = {
            "n_fit": int(len(fit_idx)),
            "n_calibration": int(n_cal),
            "n_late_for_regressor": int(late_rows.sum()),
            "train_late_rate": float(late.mean()),
            "calibration_rate": round(self.calibration_rate, 4),
        }
        return self

    # ---- calibration maintenance (Audit 02, F-1)
    def recalibrate(
        self,
        X: pd.DataFrame,
        late: pd.Series,
        *,
        as_of: pd.Timestamp | None = None,
        min_rows: int = 300,
        horizon_days: int | None = None,
    ) -> LatePaymentModel:
        """Refit the probability calibrator on recent invoices; leave the trees alone.

        Call this before scoring, with the most recent invoices whose outcome is settled. Passing
        ``as_of`` makes misuse loud in both directions it can go wrong.

        A label counts as knowable if the invoice settled on or before ``as_of``, or -- when
        ``horizon_days`` is given -- if it fell due that many days earlier, so that still being
        unpaid is itself the outcome. Give ``horizon_days`` wherever the cohort can be aged,
        because recalibrating on settled invoices alone conditions on the outcome: the slow
        payers are still open, so the observed late rate comes out biased low. On the generated
        ledger that bias moved the measured rate from 0.295 to 0.209.
        """
        if len(X) < min_rows:
            raise ValueError(f"recalibration needs at least {min_rows} invoices, got {len(X)}")
        if as_of is not None and "pay_dt" in X.columns:
            known = X.pay_dt.notna() & (X.pay_dt <= as_of)
            if horizon_days is not None and "due_dt" in X.columns:
                known |= X.due_dt <= as_of - pd.to_timedelta(horizon_days, unit="D")
            if (~known).any():
                raise ValueError(
                    f"{int((~known).sum())} of {len(X)} recalibration rows have no knowable "
                    f"outcome at {as_of:%Y-%m-%d}: they had not settled, and "
                    + (
                        f"were not yet {horizon_days} days past due"
                        if horizon_days is not None
                        else "no maturity horizon was given"
                    )
                )
        y = np.asarray(late, dtype=float)
        raw = self.predict_proba(X, calibrated=False)
        self.calibrator = IsotonicRegression(out_of_bounds="clip").fit(raw, y)
        self.calibration_rate = float(y.mean())
        self.prior_rate = None  # a fresh calibrator supersedes any standing prior correction
        self.meta |= {
            "recalibrated_as_of": None if as_of is None else f"{as_of:%Y-%m-%d}",
            "n_recalibration": int(len(X)),
            "recalibration_horizon_days": horizon_days,
            "calibration_rate": round(self.calibration_rate, 4),
        }
        return self

    def set_prior(self, rate: float | None) -> LatePaymentModel:
        """Correct the probabilities to a known base rate, without any labelled data.

        The fallback when nothing has settled since training. ``None`` clears the correction.
        """
        if rate is not None and not 0.0 < float(rate) < 1.0:
            raise ValueError(f"prior rate must be between 0 and 1, got {rate}")
        self.prior_rate = None if rate is None else float(rate)
        return self

    # ---- inference
    def predict_proba(self, X: pd.DataFrame, calibrated: bool = True) -> np.ndarray:
        raw = self.clf.predict_proba(X[self.features])[:, 1]
        if not calibrated:
            return raw
        p = self.calibrator.predict(raw) if self.calibrator is not None else raw
        if self.prior_rate is not None and self.calibration_rate:
            p = _shift_prior(p, self.calibration_rate, self.prior_rate)
        return p

    def predict_days_late(self, X: pd.DataFrame) -> np.ndarray:
        return np.clip(self.reg.predict(X[self.features]), 0, DAYS_LATE_CAP)

    def explain(self, X: pd.DataFrame, top: int = 3) -> list[str]:
        """One sentence per row: the top contributions to the late-payment score."""
        contrib = self.clf.booster_.predict(X[self.features], pred_contrib=True)[:, :-1]
        vals = X[self.features].values
        # one sort over the whole matrix rather than one per row: numpy sorts each row with the
        # same algorithm either way, so the order -- ties included -- is the one it always was
        order = np.argsort(-np.abs(contrib), axis=1)[:, :top]
        out = []
        for i in range(len(X)):
            parts = []
            for j in order[i]:
                c = contrib[i, j]
                if abs(c) < 1e-6:
                    continue
                direction = "raises" if c > 0 else "lowers"
                parts.append(f"{_phrase(self.features[j], vals[i, j])} ({direction} risk)")
            out.append("; ".join(parts) if parts else "no strong signal")
        return out

    def feature_importance(self) -> pd.Series:
        return pd.Series(self.clf.feature_importances_, index=self.features).sort_values(
            ascending=False
        )

    # ---- persistence
    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        # compressed: the boosters pickle as text, and level 3 takes a model from 2.3 MB to 1.0
        # with identical predictions on loading, for a tenth of a second (23 October 2026)
        joblib.dump(self, path, compress=3)
        return path

    @staticmethod
    def load(path: Path) -> LatePaymentModel:
        return joblib.load(path)


__all__ = ["LatePaymentModel", "DAYS_LATE_CAP", "PHRASES"]
