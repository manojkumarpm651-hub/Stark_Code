"""Guardrail tests for the environment itself.

These catch the failure mode where someone rebuilds the venv against the wrong
Python, or a dependency layer silently goes missing.
"""

from __future__ import annotations

import sys

import pytest


def test_python_is_313() -> None:
    """pyproject pins >=3.13,<3.14 -- ML wheel coverage on 3.14 is still patchy."""
    assert sys.version_info[:2] == (3, 13)


@pytest.mark.parametrize(
    "module",
    [
        "numpy",
        "scipy",
        "pandas",
        "sklearn",
        "statsmodels",
        "matplotlib",
        "xgboost",
        "lightgbm",
        "catboost",
        "torch",
        "torchvision",
        "transformers",
        "tokenizers",
        "datasets",
        "sentence_transformers",
        "nltk",
    ],
)
def test_layer_imports(module: str) -> None:
    __import__(module)


def test_sklearn_end_to_end() -> None:
    """A trivial fit/predict -- proves the numeric stack is actually wired up."""
    from sklearn.datasets import make_regression
    from sklearn.linear_model import LinearRegression

    X, y = make_regression(n_samples=100, n_features=4, noise=0.0, random_state=0)
    model = LinearRegression().fit(X, y)
    assert model.score(X, y) > 0.99


def test_torch_autograd() -> None:
    """Gradients flow -- the most common sign of a broken torch install is here."""
    import torch

    x = torch.tensor([2.0], requires_grad=True)
    (x**3).backward()
    assert torch.allclose(x.grad, torch.tensor([12.0]))
