# Project Shironeko

Machine learning project: **invoice-overdue prediction and collections prioritisation**
(pain point B2B-7, chosen 18 Sep 2026 after Brainstorm 01 and Analysis 01). Uses the shared
environment at `../Dependencies/.venv`.

## Documents and how to reproduce them

| Document (`docs/`) | Generator | Inputs |
|---|---|---|
| Brainstorm-01-Pain-Points-and-ML-Ideas.docx | `docs/build_brainstorm_01.py` | web research (sources inside) |
| Analysis-01-Pain-Point-Prioritisation.docx | `docs/build_analysis_01.py` | imports Brainstorm 01 data |
| Feasibility-01-B2B7-Invoice-Overdue-Prediction.docx | `docs/build_feasibility_01.py` | `reports/b2b7/results.json` + figures |
| Behaviour-01-Payer-Psychology-Matrix.docx | `docs/build_behaviour_01.py` | `reports/b2b7/behaviour.json` + figures |
| Summary-01-Project-Record-in-Plain-Terms.docx | `docs/build_summary_01.py` | results + figures; plain-language record |
| Audit-01-Data-Issues-and-Loopholes.docx | `docs/build_audit_01.py` | `reports/b2b7/hardening.json`; issue and loophole registers |
| Audit-02-Feasibility-and-Further-Steps.docx | `docs/build_audit_02.py` | `reports/b2b7/audit2.json`; 15 tested claims, revised verdict and roadmap |
| Roadmap-01-Change-Record-Next-Steps-and-Data-Audit.docx | `docs/build_roadmap_01.py` | `reports/b2b7/roadmap.json`; change record from git, 10 steps, data audit |

One command runs every stage in order and stops at the first failure (about 9 minutes):

```powershell
../Dependencies/.venv/Scripts/python.exe scripts/b2b7_pipeline.py --docs
```

Stages: `b2b7_data_manifest` (data README + checksums) -> `b2b7_feasibility` (results.json, fig*.png)
-> `b2b7_behaviour` (behaviour.json, beh*.png) -> `b2b7_au` (au.json) -> `b2b7_hardening`
(hardening.json, hard*.png) -> `solution_run` (solution.json, work list, model) -> the six
document builders. Each stage can also be run on its own.

Raw data (505 MB) is git-ignored; `data/raw/b2b7/README.md` lists every source, licence and
checksum so it can be re-acquired. Loaders in `src/shironeko/data/` validate every frame
against a pandera schema and record what they drop; `data/interim/` holds their caches.

## The solution (v0.1)

`scripts/solution_run.py` runs the first end-to-end version in about ten seconds:

1. `shironeko.synth.ledger` generates a B2B invoice ledger calibrated to the measured
   distributions (UK/AU persistence and lateness quartiles, terms mix, dispute effect, size
   effect, weekly payment runs, credit notes, write-offs); `calibration_report` measures the
   ledger against every target.
2. `shironeko.features.ledger` builds known-at-time features for due-date ledgers
   (expanding and 90-day trailing customer history, trend, open exposure, invoice-level
   signals), proven leak-free by property tests.
3. `shironeko.models.late_payment` fits a calibrated late-payment classifier and a days-late
   regressor, and explains each score from LightGBM's own per-feature contributions.
4. `shironeko.models.worklist` produces the ranked collections list: giants by amount, the
   rest by expected late value, each row with status, payer segment, recommended action and
   a one-line reason.

Outputs: `reports/b2b7/solution.json`, `reports/b2b7/solution/worklist_<date>.csv`,
`models/late_payment_v0.1.joblib`, `reports/figures/b2b7/sol1_*.png`.

## Tests

```powershell
../Dependencies/.venv/Scripts/python.exe -m pytest -q
```

43 test functions, 62 collected: canonical paths (3), leakage property tests on the feature
builders (10), data contracts on the real files (5, skipped without the data — one of them
forbids any payer key from holding over 5 % of invoices, which is how the withheld-payee
defect is kept fixed), model, work-list and calibration invariants (10, including the
regression test for Audit 02's F-1, which induces a base-rate shift and asserts both repairs
reduce the over-statement), a smoke build of every document (8, skipped without the reports),
and Audit 02's register and experimental-feature contracts (7). The root `tests/` folder holds the
environment guardrails. `.github/workflows/ci.yml` runs lint and both suites on Ubuntu and
Windows — but note Audit 02, S-3: none of the four real-data contract tests runs there,
because the raw data is git-ignored.

## Layout

```
Project Shironeko/
├── configs/          config.yaml -- seed, split sizes, model params
├── docs/             project documents (brainstorms, specs) and the scripts that generate them
├── data/
│   ├── raw/          original data, IMMUTABLE -- never write here
│   ├── interim/      partially processed, regenerable
│   ├── processed/    model-ready, regenerable
│   └── external/     third-party sources
├── notebooks/        exploration -- prototype here, then move code into src/
├── src/shironeko/
│   ├── paths.py      canonical paths -- import these, never hardcode
│   ├── data/         loaders.py (validated, cached) and schemas.py (pandera)
│   ├── features/     history.py (Oklahoma-style) and ledger.py (due-date ledgers): known-at-time features
│   ├── models/       late_payment.py (calibrated classifier + days-late regressor + explanations), worklist.py
│   ├── synth/        ledger.py: calibrated synthetic B2B ledger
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
