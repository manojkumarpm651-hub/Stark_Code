"""Guardrail tests for the environment itself.

These catch the failure mode where someone rebuilds the venv against the wrong Python, or a
dependency the project actually uses silently goes missing.

The list below is every third-party package the project imports, and nothing else. It used to
include torch, torchvision, transformers, tokenizers, datasets, sentence-transformers, nltk,
xgboost and catboost, which made the suite assert the presence of about 1.5 GiB of
dependencies no line of the project ever imported. Removed 2 October 2026. The second half of
the file is the point of the first: an import test only proves a package resolves, so each
layer the project leans on gets one small end-to-end exercise as well.
"""

from __future__ import annotations

import sys

import pytest

# every third-party import in src/, scripts/ and tests/
USED = [
    "numpy",
    "scipy",
    "pandas",
    "pyarrow",
    "sklearn",
    "joblib",
    "statsmodels",
    "lifelines",
    "pandera",
    "matplotlib",
    "openpyxl",
    "lightgbm",
    "docx",
    "pytest",
    # the knowledge assistant's client for Claude (step 28); the only one that reaches the network
    "anthropic",
]

# the layers removed in the October 2026 prune. `pip uninstall` leaves a package's own
# dependencies behind and can leave an empty directory that still imports as a namespace
# package, which is how an importable-but-empty torch survived the first attempt.
PRUNED = ["torch", "torchvision", "transformers", "tokenizers", "xgboost", "catboost", "seaborn"]


def test_python_is_313() -> None:
    """pyproject pins >=3.13,<3.14 -- ML wheel coverage on 3.14 is still patchy."""
    assert sys.version_info[:2] == (3, 13)


@pytest.mark.parametrize("module", USED)
def test_used_package_imports(module: str) -> None:
    __import__(module)


@pytest.mark.parametrize("module", PRUNED)
def test_pruned_package_is_really_gone(module: str) -> None:
    """A half-removed package is worse than a present one: it imports and does nothing."""
    try:
        mod = __import__(module)
    except ImportError:
        return
    pytest.fail(f"{module} was pruned but still imports from {getattr(mod, '__file__', '?')}")


def test_sklearn_end_to_end() -> None:
    """A trivial fit/predict -- proves the numeric stack is actually wired up."""
    from sklearn.datasets import make_regression
    from sklearn.linear_model import LinearRegression

    X, y = make_regression(n_samples=100, n_features=4, noise=0.0, random_state=0)
    model = LinearRegression().fit(X, y)
    assert model.score(X, y) > 0.99


def test_lightgbm_learns_something() -> None:
    """The project's only model family. An import proves nothing; a fit proves the wheel."""
    import lightgbm as lgb
    import numpy as np
    from sklearn.metrics import roc_auc_score

    rng = np.random.default_rng(0)
    X = rng.normal(size=(600, 4))
    y = (X[:, 0] + 0.5 * X[:, 1] + rng.normal(scale=0.3, size=600) > 0).astype(int)
    m = lgb.LGBMClassifier(n_estimators=40, verbose=-1, random_state=0).fit(X[:400], y[:400])
    assert roc_auc_score(y[400:], m.predict_proba(X[400:])[:, 1]) > 0.85


def test_pyarrow_round_trips_a_frame() -> None:
    """Every validated loader caches to parquet; a broken pyarrow breaks all of them."""
    import pandas as pd

    df = pd.DataFrame({"a": [1, 2, 3], "b": pd.to_datetime(["2026-01-01"] * 3)})
    import io

    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    buf.seek(0)
    pd.testing.assert_frame_equal(df, pd.read_parquet(buf))


def test_statsmodels_fits_with_clustered_errors() -> None:
    """The difference-in-differences and fixed-effects results depend on this path."""
    import numpy as np
    import statsmodels.api as sm

    rng = np.random.default_rng(1)
    g = np.repeat(np.arange(20), 25)
    x = rng.normal(size=500)
    y = 2.0 * x + rng.normal(size=500)
    res = sm.OLS(y, sm.add_constant(x)).fit(cov_type="cluster", cov_kwds={"groups": g})
    assert abs(res.params[1] - 2.0) < 0.2
    assert res.bse[1] > 0


def test_lifelines_fits_a_survival_curve() -> None:
    """Kaplan-Meier on the censored payment tail (Audit 01, H5)."""
    import numpy as np
    from lifelines import KaplanMeierFitter

    rng = np.random.default_rng(2)
    t = rng.exponential(30, 400)
    km = KaplanMeierFitter().fit(t, event_observed=np.ones(400))
    assert 0 < km.predict(30) < 1


def test_pandera_rejects_a_bad_frame() -> None:
    """Validation that does not reject anything is decoration, not validation."""
    import pandas as pd
    import pandera.pandas as pa

    schema = pa.DataFrameSchema({"n": pa.Column(int, pa.Check.ge(0))})
    schema.validate(pd.DataFrame({"n": [0, 1, 2]}))
    with pytest.raises(pa.errors.SchemaError):
        schema.validate(pd.DataFrame({"n": [-1]}))


def test_matplotlib_renders_headless() -> None:
    """Every figure is written by a script with no display attached."""
    import matplotlib

    matplotlib.use("Agg")
    import io

    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    assert buf.getbuffer().nbytes > 1000


def test_python_docx_writes_a_document() -> None:
    """All eight documents are generated by this package."""
    import io

    from docx import Document

    d = Document()
    d.add_heading("x", level=1)
    buf = io.BytesIO()
    d.save(buf)
    assert buf.getbuffer().nbytes > 1000


def test_the_assistant_sdk_takes_the_request_the_assistant_sends() -> None:
    """The knowledge assistant's layer. Offline: a client builds without a network call, and its
    beta messages endpoint takes every parameter the assistant sends -- the server-side fallback
    in its "default" form among them -- so an SDK upgrade that drops one fails here, not on a
    team's first question."""
    import inspect
    import typing

    import anthropic

    client = anthropic.Anthropic(api_key="placeholder, never sent")
    params = inspect.signature(client.beta.messages.create).parameters
    assert {
        "model",
        "max_tokens",
        "system",
        "messages",
        "betas",
        "fallbacks",
        "output_config",
    } <= set(params)
    from anthropic.types.beta.beta_fallbacks_param import BetaFallbacksParam

    assert "default" in str(typing.get_args(BetaFallbacksParam))
