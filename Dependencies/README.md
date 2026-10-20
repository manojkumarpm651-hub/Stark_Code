# Dependencies

Everything dependency-related for this project lives here, including the virtualenv itself.

## Layout

| Path | What it is |
|---|---|
| `.venv/` | The virtualenv (Python 3.13.9). Git-ignored. |
| `requirements-core.txt` | numpy, scipy, pandas, pyarrow, scikit-learn, joblib, statsmodels, matplotlib, pandera, lifelines, openpyxl |
| `requirements-boosting.txt` | LightGBM |
| `requirements-dev.txt` | pytest, pytest-cov, ruff, python-docx |
| `requirements.txt` | Aggregates all of the above |
| `requirements-lock.txt` | Exact pinned versions (53 packages) for reproducible rebuilds |
| `install.ps1` | Rebuilds the environment from scratch (`-Fresh` to delete it first) |
| `verify_install.py` | Imports every package the project uses and runs a real computation in each |

The layers use `-r` includes, so each one pulls in what it needs. Installing
`requirements-boosting.txt` alone also gets you core.

## Using it

The interpreter to point your editor and terminal at:

```
D:\Stark_Code\Dependencies\.venv\Scripts\python.exe
```

Activate it in PowerShell:

```powershell
.\Dependencies\.venv\Scripts\Activate.ps1
```

Verify at any time:

```powershell
.\Dependencies\.venv\Scripts\python.exe .\Dependencies\verify_install.py
```

Rebuild from scratch (add `-Lock` for exact pinned versions, `-Fresh` to delete the
existing virtualenv first):

```powershell
powershell -ExecutionPolicy Bypass -File Dependencies\install.ps1 -Fresh
```

## Two decisions worth knowing

**Python 3.13.9, not 3.14.** Both are installed on this machine (`py -0p`), and 3.14 is the
default for the `py` launcher. The venv deliberately uses 3.13 because ML wheel coverage is
still more reliable there; on 3.14 you risk pip falling back to building from source.
`pyproject.toml` pins `requires-python = ">=3.13,<3.14"` to enforce this.

**The stack was pruned to what the project imports (2 October 2026).** It began as the full
ML stack — deep learning and NLP included — because the topic had not been chosen. The topic
turned out to be a tabular one: gradient boosting, isotonic calibration, panel regression and
survival analysis. An audit of every `import` in `src/`, `scripts/`, `docs/` and `tests/`
found that torch, torchvision, transformers, tokenizers, datasets, sentence-transformers,
nltk, xgboost, catboost, seaborn, tqdm, black, mypy and the whole Jupyter stack were never
used. Removing them took the environment from **1.98 GiB and 181 packages to 0.58 GiB and 53**,
and let CI drop its separate PyTorch CPU-index step.

Two things that prune taught, both now encoded here. `pip uninstall` does not remove a
package's own dependencies, and it left an empty `torch/` directory that Python still imported
as a namespace package — so `import torch` succeeded and returned a module with no
`__version__`. Hence `install.ps1 -Fresh`, and hence the test in `Dependencies/tests/test_environment.py`
that asserts each pruned package does *not* import. A half-removed dependency is worse than a
present one.

If deep learning or NLP is ever needed, add the layer back as its own file, import it
somewhere, and give it a probe in `verify_install.py`.

## Adding a package

Add it to the layer it belongs to, install, then refresh the lockfile:

```powershell
.\Dependencies\.venv\Scripts\python.exe -m pip install <pkg>
.\Dependencies\.venv\Scripts\python.exe -m pip freeze --exclude-editable > Dependencies\requirements-lock.txt
```

Then use it. A package in a manifest that nothing imports is the thing this directory was
audited for, and the audit found 1.4 GiB of them.
