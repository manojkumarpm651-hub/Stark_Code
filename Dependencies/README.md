# Dependencies

Everything dependency-related for this project lives here, including the virtualenv itself.

## Layout

| Path | What it is |
|---|---|
| `.venv/` | The virtualenv (Python 3.13.9). Git-ignored. |
| `requirements-core.txt` | numpy, scipy, pandas, scikit-learn, statsmodels, matplotlib, seaborn |
| `requirements-boosting.txt` | XGBoost, LightGBM, CatBoost |
| `requirements-dl.txt` | PyTorch + torchvision |
| `requirements-nlp.txt` | transformers, tokenizers, datasets, sentence-transformers, nltk |
| `requirements-dev.txt` | pytest, ruff, black, mypy, JupyterLab |
| `requirements.txt` | Aggregates all of the above |
| `requirements-lock.txt` | Exact pinned versions (166 packages) for reproducible rebuilds |
| `install.ps1` | Rebuilds the environment from scratch |
| `verify_install.py` | Imports every layer and runs a real computation in each |

The layers use `-r` includes, so each one pulls in what it needs. Installing
`requirements-nlp.txt` alone also gets you deep learning and core.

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

Rebuild from scratch (add `-Lock` for exact pinned versions):

```powershell
powershell -ExecutionPolicy Bypass -File Dependencies\install.ps1
```

## Two decisions worth knowing

**Python 3.13.9, not 3.14.** Both are installed on this machine (`py -0p`), and 3.14 is the
default for the `py` launcher. The venv deliberately uses 3.13 because ML wheel coverage —
PyTorch especially — is still reliable there; on 3.14 you risk pip falling back to building
from source. `pyproject.toml` pins `requires-python = ">=3.13,<3.14"` to enforce this.

**PyTorch is the CPU build.** This machine has Intel integrated graphics and no NVIDIA GPU,
so `torch` and `torchvision` come from `https://download.pytorch.org/whl/cpu`. That keeps the
download at ~250 MB instead of ~2.5 GB and avoids unusable CUDA binaries. If you later move to
a CUDA machine, reinstall those two from the matching `cuXXX` index — nothing else changes.

## Adding a package

Add it to the layer it belongs to, install, then refresh the lockfile:

```powershell
.\Dependencies\.venv\Scripts\python.exe -m pip install <pkg>
.\Dependencies\.venv\Scripts\python.exe -m pip freeze > Dependencies\requirements-lock.txt
```
