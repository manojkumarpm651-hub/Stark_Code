# ruff: noqa: E501
"""Late-payment model (Milestone 3): probability of paying late, expected days late, and a
plain-language reason per invoice.

Two gradient-boosted models on the known-at-time ledger features:
  classifier  P(paid after the due date), calibrated on a held-out validation slice
  regressor   days late, trained on late invoices only (clipped at 120)

Explanations come from LightGBM's own per-feature contributions (``pred_contrib``), so no
extra dependency is needed and the reason shown to a collector is exactly what moved the
score. The model is saved and loaded with joblib.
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
        }
        return self

    # ---- inference
    def predict_proba(self, X: pd.DataFrame, calibrated: bool = True) -> np.ndarray:
        raw = self.clf.predict_proba(X[self.features])[:, 1]
        return self.calibrator.predict(raw) if (calibrated and self.calibrator is not None) else raw

    def predict_days_late(self, X: pd.DataFrame) -> np.ndarray:
        return np.clip(self.reg.predict(X[self.features]), 0, DAYS_LATE_CAP)

    def explain(self, X: pd.DataFrame, top: int = 3) -> list[str]:
        """One sentence per row: the top contributions to the late-payment score."""
        contrib = self.clf.booster_.predict(X[self.features], pred_contrib=True)[:, :-1]
        out = []
        vals = X[self.features].values
        for i in range(len(X)):
            order = np.argsort(-np.abs(contrib[i]))[:top]
            parts = []
            for j in order:
                if abs(contrib[i, j]) < 1e-6:
                    continue
                direction = "raises" if contrib[i, j] > 0 else "lowers"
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
        joblib.dump(self, path)
        return path

    @staticmethod
    def load(path: Path) -> LatePaymentModel:
        return joblib.load(path)


__all__ = ["LatePaymentModel", "DAYS_LATE_CAP", "PHRASES"]
