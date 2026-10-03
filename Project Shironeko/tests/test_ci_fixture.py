"""Real-data tests that actually run in continuous integration.

Roadmap 02 phase A3, step 8. Audit 02 (S-3): every real-data test in this project is guarded
by skipif because the raw data is git-ignored, so none of them runs in CI and the green badge
covers synthetic and document tests only. A loader regression on real data was invisible until
someone ran the pipeline by hand.

These tests have no skip guard. They run on a committed 1 MB fixture cut from the real Oklahoma
ledger through the real loader, with payee and agency identifiers hashed. What they protect is
the path from a real frame to a scored model: the loader's contract, the known-at-time
guarantee, and a metric floor.

The metric check is deliberately two-sided. A floor catches a regression -- dates mis-parsed,
rows dropped, a feature broken. A ceiling catches the opposite failure, which is worse and
easier to introduce: leak the label and AUC jumps to nearly 1.0, which no floor would ever
notice.
"""

from __future__ import annotations

import hashlib
import json
import warnings

import numpy as np
import pandas as pd
import pytest
from shironeko.paths import PROJECT_ROOT

warnings.filterwarnings("ignore")

FIXTURES = PROJECT_ROOT / "tests" / "fixtures"
PARQUET = FIXTURES / "ok_fy2019_sample.parquet"
META = FIXTURES / "ok_fy2019_sample.json"

# One fixed cut, so the floor means the same thing on every run. AUC on this fixture measures
# 0.739 at this cut and is identical across seeds; the bounds leave four points of headroom
# below for a library upgrade and stop well short of the ~0.99 that a leaked label produces.
SPLIT = "2019-01-15"
AUC_FLOOR = 0.70
AUC_CEILING = 0.90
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


@pytest.fixture(scope="module")
def fx() -> pd.DataFrame:
    return pd.read_parquet(PARQUET)


@pytest.fixture(scope="module")
def meta() -> dict:
    return json.loads(META.read_text(encoding="utf-8"))


def test_fixture_is_present_and_unchanged(meta):
    """If the fixture moves, the metric floor stops meaning what it meant."""
    assert PARQUET.exists(), "the committed fixture is missing; CI would test nothing real"
    assert hashlib.sha256(PARQUET.read_bytes()).hexdigest() == meta["sha256"]
    assert PARQUET.stat().st_size == meta["bytes"]
    assert meta["attribution"].startswith("State of Oklahoma")


def test_fixture_commits_no_payee_names(fx):
    """Hashed identifiers, by design: the fixture needs the grouping, not the names."""
    assert fx.vendor.str.match(r"^V[0-9a-f]{10}$").all()
    assert fx.agency.str.match(r"^A[0-9a-f]{10}$").all()
    assert not {"bu", "voucher"} & set(fx.columns)


def test_fixture_honours_the_loader_contract(fx, meta):
    required = {
        "agency",
        "vendor",
        "vendor_masked",
        "inv_dt",
        "pay_dt",
        "amt",
        "days",
        "late30",
        "late45",
        "n_lines",
    }
    assert required <= set(fx.columns)
    assert len(fx) == meta["rows"]
    assert fx.inv_dt.notna().all() and fx.pay_dt.notna().all()
    assert (fx.pay_dt >= fx.inv_dt).all()
    assert fx.days.between(0, 365).all()
    assert ((fx.pay_dt - fx.inv_dt).dt.days == fx.days).all()
    assert (fx.amt > 0).all()
    assert fx.late45.isin([0, 1]).all()
    assert ((fx.days > 45).astype(int) == fx.late45).all()


def test_fixture_is_representative_of_the_real_year(meta):
    """A fixture that drifts from the population it stands for is a false reassurance.
    Real FY2019: late45 0.1291, late30 0.2406, withheld 0.313, days median 14."""
    assert abs(meta["late45_rate"] - 0.1291) < 0.02
    assert abs(meta["late30_rate"] - 0.2406) < 0.03
    assert abs(meta["withheld_payee_share"] - 0.313) < 0.05
    assert meta["days_median"] == 14.0


def test_withheld_payees_do_not_fuse_in_the_fixture(fx):
    """The D-1 invariant, held in the data CI actually sees."""
    masked = fx[fx.vendor_masked]
    assert len(masked) > 0
    assert masked.vendor.nunique() == len(masked)
    assert fx.vendor.value_counts().iloc[0] / len(fx) < 0.05


def test_history_features_are_known_at_time_on_real_data(fx):
    """Property test on the real shape: move a payment later and no earlier row may change."""
    from shironeko.features.history import attach_history

    base = attach_history(fx, window_months=None, shrink_k=None)
    settled = fx.sort_values("pay_dt")
    target = settled.iloc[len(settled) // 2]
    tampered = fx.copy()
    tampered.loc[target.name, "pay_dt"] = target.pay_dt + pd.to_timedelta(90, unit="D")
    tampered.loc[target.name, "days"] = int(target.days) + 90
    tampered.loc[target.name, "late45"] = 1
    after = attach_history(tampered, window_months=None, shrink_k=None)

    before_cut = base.inv_dt <= target.pay_dt
    assert before_cut.sum() > 100
    for col in ("ve_n", "ve_late_rate", "ve_mean_days", "ag_n", "ag_late_rate"):
        np.testing.assert_allclose(
            base.loc[before_cut, col].to_numpy(dtype=float),
            after.loc[before_cut, col].to_numpy(dtype=float),
            rtol=1e-9,
            equal_nan=True,
            err_msg=f"{col} changed in the past when a future payment moved",
        )


def test_metric_floor_and_leakage_ceiling(fx):
    """The regression guard S-3 said CI did not have. Two-sided on purpose."""
    import lightgbm as lgb
    from shironeko.features.history import attach_history
    from sklearn.metrics import roc_auc_score

    X = attach_history(fx, window_months=None, shrink_k=None)
    X["month"] = X.inv_dt.dt.month
    X["dow"] = X.inv_dt.dt.dayofweek
    X["log_amt"] = np.log1p(X.amt)
    tr, te = X[X.inv_dt < SPLIT], X[X.inv_dt >= SPLIT]
    assert len(tr) > 10_000 and len(te) > 10_000

    m = lgb.LGBMClassifier(
        n_estimators=200,
        learning_rate=0.05,
        num_leaves=31,
        min_child_samples=50,
        random_state=42,
        verbose=-1,
    ).fit(tr[FEATS], tr.late45)
    auc = roc_auc_score(te.late45, m.predict_proba(te[FEATS])[:, 1])

    assert auc >= AUC_FLOOR, (
        f"AUC {auc:.3f} below the floor {AUC_FLOOR}: the real-data path has regressed"
    )
    assert auc <= AUC_CEILING, (
        f"AUC {auc:.3f} above the ceiling {AUC_CEILING}: a label has probably leaked into the "
        "features, which no floor would catch"
    )
