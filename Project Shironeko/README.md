# Project Shironeko

Machine learning project. **Topic and industry not yet chosen** — this is the structure
they will fill. Uses the shared environment at `../Dependencies/.venv`.

## Layout

```
Project Shironeko/
├── configs/          config.yaml -- seed, split sizes, model params
├── data/
│   ├── raw/          original data, IMMUTABLE -- never write here
│   ├── interim/      partially processed, regenerable
│   ├── processed/    model-ready, regenerable
│   └── external/     third-party sources
├── notebooks/        exploration -- prototype here, then move code into src/
├── src/shironeko/
│   ├── paths.py      canonical paths -- import these, never hardcode
│   ├── data/         loading, ingestion, splitting
│   ├── features/     feature engineering
│   ├── models/       training, prediction, persistence
│   ├── evaluation/   metrics, validation, error analysis
│   └── visualization/ plots
├── models/           serialized trained models
├── reports/figures/  generated plots and charts
├── scripts/          CLI entry points for pipeline stages
├── tests/            pytest suite
├── logs/             training and run logs
└── references/       data dictionaries, papers, notes
```

## The idea behind the data folders

Data flows one direction: `raw → interim → processed`. Only `raw/` is precious; everything
downstream can be rebuilt by rerunning code. That means a corrupted intermediate is never a
crisis, and it forces transformations into version-controlled code rather than into a
notebook cell someone ran once and forgot.

`raw/` being immutable is the rule most worth keeping. Overwriting original data is the
single most common irreversible mistake in an ML project.

## Using it

The package is installed editable, so imports work from anywhere:

```python
from shironeko.paths import RAW_DATA, PROCESSED_DATA, MODELS
import pandas as pd

df = pd.read_csv(RAW_DATA / "dataset.csv")
```

This matters more than it looks: notebooks run from `notebooks/`, scripts from the project
root, and tests from somewhere else again. Relative paths break silently between them;
`shironeko.paths` does not.

Run the tests:

```powershell
cd "Project Shironeko"; ..\Dependencies\.venv\Scripts\python.exe -m pytest
```

## Suggested order of work

1. Drop the dataset in `data/raw/` and fill in `configs/config.yaml`.
2. Explore in `notebooks/`.
3. Promote anything reusable out of the notebook into `src/shironeko/`.
4. Add a `scripts/` entry point once the pipeline stabilises.

Step 3 is the one teams skip, and it's why notebooks become unreproducible.
