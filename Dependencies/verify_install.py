"""Smoke-test the ML stack: import every layer and run a real computation in each.

Run:  Dependencies/.venv/Scripts/python.exe Dependencies/verify_install.py
Exits non-zero if any layer fails.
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
@check("boosting", "xgboost")
def _xgboost():
    import numpy as np
    import xgboost as xgb

    X = np.random.default_rng(0).normal(size=(120, 5))
    y = (X[:, 0] > 0).astype(int)
    m = xgb.XGBClassifier(n_estimators=15, max_depth=3, verbosity=0).fit(X, y)
    assert m.predict(X).shape == (120,)
    return xgb.__version__


@check("boosting", "lightgbm")
def _lightgbm():
    import lightgbm as lgb
    import numpy as np

    X = np.random.default_rng(0).normal(size=(300, 5))
    y = (X[:, 0] > 0).astype(int)
    m = lgb.LGBMClassifier(n_estimators=15, verbosity=-1, min_child_samples=5).fit(X, y)
    assert m.predict(X).shape == (300,)
    return lgb.__version__


@check("boosting", "catboost")
def _catboost():
    import catboost as cb
    import numpy as np

    X = np.random.default_rng(0).normal(size=(120, 5))
    y = (X[:, 0] > 0).astype(int)
    cb.CatBoostClassifier(iterations=15, verbose=False).fit(X, y)
    return cb.__version__


# --- deep learning ----------------------------------------------------------
@check("deep-learning", "torch")
def _torch():
    import torch

    net = torch.nn.Linear(4, 2)
    out = net(torch.randn(8, 4))
    out.sum().backward()  # exercise autograd
    assert out.shape == (8, 2)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    return f"{torch.__version__} (device: {dev})"


@check("deep-learning", "torchvision")
def _torchvision():
    import torchvision
    from torchvision import transforms

    transforms.Compose([transforms.ToTensor()])
    return torchvision.__version__


# --- nlp --------------------------------------------------------------------
@check("nlp", "transformers")
def _transformers():
    import transformers

    return transformers.__version__


@check("nlp", "tokenizers")
def _tokenizers():
    import tokenizers

    return tokenizers.__version__


@check("nlp", "datasets")
def _datasets():
    import datasets

    ds = datasets.Dataset.from_dict({"text": ["a", "b"], "label": [0, 1]})
    assert len(ds) == 2
    return datasets.__version__


@check("nlp", "sentence-transformers")
def _sentence_transformers():
    import sentence_transformers

    return sentence_transformers.__version__


@check("nlp", "nltk")
def _nltk():
    import nltk

    return nltk.__version__


# --- report -----------------------------------------------------------------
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
