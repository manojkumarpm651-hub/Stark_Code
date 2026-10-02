"""Smoke-test the stack: import every package the project uses and run a real computation.

Run:  Dependencies/.venv/Scripts/python.exe Dependencies/verify_install.py
Exits non-zero if any check fails.

The probes for torch, torchvision, transformers, tokenizers, datasets,
sentence-transformers, nltk, xgboost and catboost were removed on 2 October 2026 along with
the packages themselves: no line of the project imported any of them. A verifier that
blesses dependencies nothing uses is a verifier that will one day pass while the thing you
actually depend on is broken.
"""

from __future__ import annotations

import platform
import sys
import warnings

warnings.filterwarnings("ignore")

results: list[tuple[str, str, str]] = []


def check(layer: str, name: str):
    """Decorator: run a probe, record its version string or the failure."""

    def wrap(fn):
        try:
            results.append((layer, name, fn()))
        except Exception as exc:  # noqa: BLE001 - we want every failure, not the first
            results.append((layer, name, f"FAIL: {type(exc).__name__}: {exc}"))
        return fn

    return wrap


# --- core -------------------------------------------------------------------
@check("core", "numpy")
def _numpy():
    import numpy as np

    a = np.arange(12).reshape(3, 4)
    assert a.sum() == 66
    return np.__version__


@check("core", "scipy")
def _scipy():
    import scipy
    from scipy import stats

    assert 0.0 <= stats.norm.cdf(0.0) <= 1.0
    return scipy.__version__


@check("core", "pandas")
def _pandas():
    import pandas as pd

    df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
    assert int(df["a"].sum()) == 6
    return pd.__version__


@check("core", "scikit-learn")
def _sklearn():
    import sklearn
    from sklearn.datasets import make_classification
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import cross_val_score

    X, y = make_classification(n_samples=200, n_features=8, random_state=0)
    score = cross_val_score(
        RandomForestClassifier(n_estimators=25, random_state=0), X, y, cv=3
    ).mean()
    assert score > 0.5, f"suspiciously low CV score: {score}"
    return f"{sklearn.__version__} (cv acc {score:.3f})"


@check("core", "statsmodels")
def _statsmodels():
    import numpy as np
    import statsmodels
    import statsmodels.api as sm

    x = np.arange(50.0)
    fit = sm.OLS(2.0 * x + 1.0, sm.add_constant(x)).fit()
    assert abs(fit.params[1] - 2.0) < 1e-6
    return statsmodels.__version__


@check("core", "matplotlib")
def _matplotlib():
    import matplotlib

    matplotlib.use("Agg")  # headless
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    plt.close(fig)
    return matplotlib.__version__


# --- boosting ---------------------------------------------------------------
@check("boosting", "lightgbm")
def _lightgbm():
    import lightgbm as lgb
    import numpy as np

    X = np.random.default_rng(0).normal(size=(300, 5))
    y = (X[:, 0] > 0).astype(int)
    m = lgb.LGBMClassifier(n_estimators=15, verbosity=-1, min_child_samples=5).fit(X, y)
    assert m.predict(X).shape == (300,)
    return lgb.__version__


# --- the packages the project leans on that had no probe at all ------------
@check("data", "pyarrow")
def _pyarrow():
    import io

    import pandas as pd

    df = pd.DataFrame({"a": [1, 2], "d": pd.to_datetime(["2026-01-01", "2026-06-30"])})
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    buf.seek(0)
    assert pd.read_parquet(buf).equals(df)
    import pyarrow

    return f"{pyarrow.__version__} (parquet round-trip ok)"


@check("data", "pandera")
def _pandera():
    import pandas as pd
    import pandera.pandas as pa

    schema = pa.DataFrameSchema({"n": pa.Column(int, pa.Check.ge(0))})
    schema.validate(pd.DataFrame({"n": [0, 1]}))
    rejected = False
    try:
        schema.validate(pd.DataFrame({"n": [-1]}))
    except pa.errors.SchemaError:
        rejected = True
    assert rejected, "pandera accepted a frame it should have rejected"
    import pandera

    return f"{pandera.__version__} (rejects bad frames)"


@check("stats", "lifelines")
def _lifelines():
    import numpy as np
    from lifelines import KaplanMeierFitter

    t = np.random.default_rng(0).exponential(30, 300)
    km = KaplanMeierFitter().fit(t, event_observed=np.ones(300))
    s30 = float(km.predict(30))
    assert 0 < s30 < 1
    import lifelines

    return f"{lifelines.__version__} (S(30)={s30:.2f})"


@check("io", "openpyxl")
def _openpyxl():
    import openpyxl

    wb = openpyxl.Workbook()
    wb.active["A1"] = "x"
    return openpyxl.__version__


@check("io", "joblib")
def _joblib():
    import io

    import joblib

    buf = io.BytesIO()
    joblib.dump({"a": 1}, buf)
    buf.seek(0)
    assert joblib.load(buf) == {"a": 1}
    return joblib.__version__


@check("docs", "python-docx")
def _docx():
    import io

    import docx

    d = docx.Document()
    d.add_heading("x", level=1)
    buf = io.BytesIO()
    d.save(buf)
    assert buf.getbuffer().nbytes > 1000
    return docx.__version__


def main() -> int:
    print(f"Python {platform.python_version()}  ({sys.executable})")
    print("=" * 68)

    failures = 0
    current = None
    for layer, name, detail in results:
        if layer != current:
            print(f"\n[{layer}]")
            current = layer
        bad = detail.startswith("FAIL")
        failures += bad
        print(f"  {'X' if bad else 'OK'}  {name:<22} {detail}")

    print("\n" + "=" * 68)
    total = len(results)
    print(f"{total - failures}/{total} packages verified")
    if failures:
        print(f"{failures} FAILED -- see above")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
