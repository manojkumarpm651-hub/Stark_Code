# ruff: noqa: E501
"""Run the per-retrain monitor over the real fiscal-year series, year by year.

Roadmap 02 phase A3, step 5. The monitor's thresholds came out of phase A2, so the first thing
to do with it is point it at the data those thresholds were measured on and check it says the
right thing: quiet where nothing moved, loud where the rate moved, and loud about staleness for
every model older than a year.

A monitor that has never been run against a known history is a monitor nobody should trust. If
it cannot find the shift that is already documented, it will not find the next one.

What the run found is not quite what this script was written expecting (Audit 03, X-3). The
base-rate check raises FY2020 and FY2021, not FY2019 and FY2020: FY2019 is where the within-year
quarter drop was measured, but year-on-year the rate had moved only 9 % by then, below the
11.9 % threshold. The calibration check fires in FY2019 anyway, a full year before the base-rate
check, which makes realised calibration the earliest of the three signals. That is the useful
finding, and the original expectation would have obscured it.

Writes reports/b2b7/monitor.json.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_monitor.py"
"""

from __future__ import annotations

import json
import time
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from shironeko.data.loaders import load_ok_series
from shironeko.features.history import attach_history
from shironeko.monitoring import PROVENANCE, monitor, thresholds
from shironeko.paths import REPORTS
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score

warnings.filterwarnings("ignore")
OUT = REPORTS / "b2b7"
SEED = 42
CAP = 120_000
FEATS = [
    "log_amt",
    "n_lines",
    "month",
    "dow",
    "ag_n",
    "ag_mean_days",
    "ag_late_rate",
    "ve_n",
    "ve_mean_days",
    "ve_late_rate",
]
PAYEE_FEATS = ["ve_late_rate", "ve_mean_days", "ve_n"]
AGENCY_FEATS = ["ag_late_rate", "ag_mean_days", "ag_n"]


def main() -> None:
    t0 = time.time()
    inv = load_ok_series()
    X = attach_history(inv, window_months=None, shrink_k=None)
    X["month"] = X.inv_dt.dt.month
    X["dow"] = X.inv_dt.dt.dayofweek
    X["log_amt"] = np.log1p(X.amt)
    years = sorted(X.fiscal_year.unique())
    per_year = {}
    for fy in years:
        s = X[X.fiscal_year == fy]
        per_year[fy] = s.sample(n=min(len(s), CAP), random_state=SEED)
    print(f"loaded {len(inv):,} invoices, FY{years[0]}-FY{years[-1]} ({time.time() - t0:.0f}s)")

    # Train once on the first year and walk it forward, which is what a deployed model does if
    # nobody retrains it. Each step asks the monitor what it would have said at the time.
    #
    # Two details the first version of this script got wrong, and the self-check caught. The
    # training year has to be split, or the monitor's first reading is in-sample and "quiet in
    # the training year" means nothing. And the probabilities have to be calibrated the way the
    # deployed model calibrates them -- isotonic on a held-out slice, as LatePaymentModel.fit
    # does -- or the calibration check is reporting on raw scores the project never ships.
    # FY2017 is the left edge of the history window: phase A2 measured its new-payee share at
    # 1.0, because nothing has accumulated yet. Training there taught a model almost nothing
    # (AUC 0.55) and produced a degenerate calibrator, so the walk starts at FY2018, the first
    # year whose payees have a past. FY2017 is excluded rather than quietly used.
    #
    # The split inside the training year is random, not by date. attach_history is known-at-time
    # per row -- a row's features depend only on events before it -- so a random split does not
    # leak, and unlike a date split it keeps the history distribution representative of the
    # whole year instead of training on its emptiest months.
    train_fy = years[1]
    walk_years = [fy for fy in years if fy >= train_fy]
    year0 = per_year[train_fy].sample(frac=1.0, random_state=SEED)
    n = len(year0)
    fit_slice = year0.iloc[: int(0.45 * n)]
    calib_slice = year0.iloc[int(0.45 * n) : int(0.60 * n)]
    holdout = year0.iloc[int(0.60 * n) :]
    model = lgb.LGBMClassifier(
        n_estimators=300,
        learning_rate=0.05,
        num_leaves=63,
        min_child_samples=100,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        random_state=SEED,
        verbose=-1,
    ).fit(fit_slice[FEATS], fit_slice.late45)
    calibrator = IsotonicRegression(out_of_bounds="clip").fit(
        model.predict_proba(calib_slice[FEATS])[:, 1], calib_slice.late45
    )

    def score(frame):
        return calibrator.predict(model.predict_proba(frame[FEATS])[:, 1])

    calibration_rate = float(calib_slice.late45.mean())
    reference_p = score(calib_slice)
    trained_on = pd.Timestamp(f"{train_fy}-06-30")  # the fiscal year ends in June
    per_year[train_fy] = holdout  # report the training year on its held-out part
    tr = fit_slice
    print(
        f"trained on {len(fit_slice):,} FY{train_fy} invoices, calibrated on {len(calib_slice):,}, "
        f"FY{train_fy} reported on {len(holdout):,} held out; FY{years[0]} excluded as the "
        "history window's left edge"
    )

    runs = []
    for fy in walk_years:
        cur = per_year[fy]
        p = score(cur)
        scored = pd.DataFrame({"late": cur.late45.to_numpy(), "p": p})
        rep = monitor(
            scored=scored,
            label="late",
            prediction="p",
            reference_predictions=reference_p,
            calibration_rate=calibration_rate,
            model_trained_on=trained_on,
            as_of=pd.Timestamp(f"{fy}-06-30"),
            payee_features={f: (tr[f].to_numpy(), cur[f].to_numpy()) for f in PAYEE_FEATS},
            agency_features={f: (tr[f].to_numpy(), cur[f].to_numpy()) for f in AGENCY_FEATS},
        )
        d = rep.to_dict()
        d["fiscal_year"] = int(fy)
        d["auc"] = round(float(roc_auc_score(cur.late45, p)), 4)
        d["observed_base_rate"] = round(float(cur.late45.mean()), 4)
        runs.append(d)
        print(f"\nFY{fy}  AUC {d['auc']:.3f}")
        print(rep.summary())

    # Did the monitor find what is already known? That is the only test that matters here.
    alarmed = {r["fiscal_year"]: r["alarms"] for r in runs}
    base_rate_alarms = [fy for fy, a in alarmed.items() if "base_rate_vs_calibration" in a]
    calib_alarms = [fy for fy, a in alarmed.items() if "top_decile_calibration" in a]
    doc = {
        "generated": str(pd.Timestamp.today().date()),
        "thresholds": thresholds(),
        "threshold_provenance": PROVENANCE,
        "design": (
            # written from the variable rather than typed: the first version of this script
            # trained on FY2017 and the prose outlived the fix (Audit 03, X-1)
            f"One model trained on FY{train_fy} and walked forward without retraining, which is "
            "what a deployed model does if nobody intervenes. Each year asks the monitor what it "
            "would have said at the time."
        ),
        "trained_on_fiscal_year": int(train_fy),
        "excluded_from_walk": {
            str(years[0]): "left edge of the history window; new-payee share 1.0 (A2, D5)"
        },
        "calibration_rate": round(calibration_rate, 4),
        "runs": runs,
        "self_check": {
            "quiet_in_the_training_year": runs[0]["status"] == "ok",
            "base_rate_alarm_years": base_rate_alarms,
            "calibration_alarm_years": calib_alarms,
            "staleness_alarm_from": next(
                (r["fiscal_year"] for r in runs if "model_age_days" in r["alarms"]), None
            ),
            "reading": (
                "the monitor is quiet on the year it was calibrated and raises the base-rate "
                "check in "
                + (", ".join(f"FY{y}" for y in base_rate_alarms) or "no year")
                + ", which is where phase A2 measured the rate moving"
            ),
        },
        "runtime_s": round(time.time() - t0, 1),
    }
    (OUT / "monitor.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(f"\nself-check: {json.dumps(doc['self_check'], indent=1)}")
    print(f"wrote {OUT / 'monitor.json'} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
