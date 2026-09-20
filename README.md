# Stark_Code

Python machine-learning project. **Topic and industry are not yet chosen** — the language and
the full ML toolchain are locked in so that decision isn't blocked by setup.

## Status

- **Language:** Python 3.13.9 (pinned in `pyproject.toml` and `.python-version`)
- **Environment:** ready — 166 packages installed, 16/16 verified
- **Topic:** chosen 2026-09-18 — B2B-7, invoice-overdue prediction and collections prioritisation (see `Project Shironeko/docs/`)

## Layout

```
Stark_Code/
├── Dependencies/         shared venv + layered requirements + lockfile (see its README)
├── Project Shironeko/    the ML project -- package `shironeko`, installed editable (see its README)
├── tests/                environment guardrails (right Python, all layers importable)
└── pyproject.toml        language pin + shared ruff/black/mypy/pytest config
```

`Dependencies/` is the one environment; `Project Shironeko/` is the first project that uses
it. Further projects can sit alongside Shironeko and share the same venv.

## Quick start

```powershell
.\Dependencies\.venv\Scripts\Activate.ps1
python .\Dependencies\verify_install.py
```

## What's installed

| Layer | Packages |
|---|---|
| Core | numpy 2.5.3, scipy 1.18.1, pandas 3.0.5, scikit-learn 1.9.0, statsmodels 0.15.0, matplotlib 3.11.1, seaborn, pyarrow, joblib, tqdm |
| Boosting | xgboost 3.4.1, lightgbm 4.7.0, catboost 1.2.10 |
| Deep learning | torch 2.14.0+cpu, torchvision 0.29.0+cpu |
| NLP | transformers 5.17.0, tokenizers 0.23.2, datasets 5.0.1, sentence-transformers 6.0.1, nltk 3.10.3 |
| Dev | pytest 9.1.1, ruff 0.16.6, black 26.5.1, mypy 2.3.1, JupyterLab 4.6.3 |

This covers regression, classification, clustering, dimensionality reduction, tree ensembles,
gradient boosting, neural networks, and transformer-based NLP — enough to start on essentially
any topic without another install round.

## Tooling

```powershell
ruff check .        # lint
black .             # format
mypy "Project Shironeko/src"   # type-check
pytest              # tests
```
