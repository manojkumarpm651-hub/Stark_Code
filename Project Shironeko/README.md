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
| Timeline-01-What-Happened-When.docx | `docs/build_timeline_01.py` | `reports/b2b7/timeline.json`; 21 dated events, dates checked against git |
| Roadmap-02-Execution-Plan.docx | `docs/build_roadmap_02.py` | `reports/b2b7/plan.json`; schedules roadmap.json's steps — 2 tracks, 3 gates, a no-partner branch |
| Runbook-01-Monitoring-and-Retraining.docx | `docs/build_runbook_01.py` | `reports/b2b7/monitor.json`; the five checks, what to do when each fires, and the CI guard |

One command runs every stage in order and stops at the first failure (about 10 minutes):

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

Outputs: `reports/b2b7/solution.json`, `reports/b2b7/solution/worklist_<date>.csv` (regenerated, not committed),
`models/late_payment_v0.1.joblib`, `reports/figures/b2b7/sol1_*.png`.

## Tests

```powershell
../Dependencies/.venv/Scripts/python.exe -m pytest -q
```

75 test functions, 105 collected.

| Suite | Collected | What it guards |
|---|---|---|
| `tests/test_environment.py` (root) | 30 | Python 3.13, every package the project imports, each exercised end to end — and that each **pruned** package does *not* import, because a half-removed dependency is worse than a present one |
| `test_paths.py` | 4 | The canonical paths resolve and none escapes the project root |
| `test_leakage.py`, `test_ledger_features.py` | 10 | Property-based: change a future payment, assert no past feature moves |
| `test_data_contracts.py` | 5 | The real files load and validate — including that no payer key holds over 5 % of invoices, which is how the withheld-payee defect stays fixed. Skipped without the raw data |
| `test_solution.py` | 11 | Model, work-list and calibration invariants, including the regression test for Audit 02's F-1: induce a base-rate shift, assert both repairs shrink the over-statement |
| `test_audit2.py` | 7 | Audit 02's register is internally consistent, and the experimental feature behind S-1 is leak-free — a negative result is only worth reporting if the thing that produced it was built correctly |
| `test_ci_fixture.py` | 7 | **Runs in CI** — the real-data path on a committed 1 MB fixture: loader contract, known-at-time property, withheld-payee invariant, and a two-sided metric band (a floor catches regression, a ceiling catches a leaked label) |
| `test_monitoring.py` | 11 | Each monitor check fires when it should *and stays quiet when it should not*; every actionable threshold must cite a measurement |
| `test_ok_series.py` | 9 | The FY2017–FY2021 harmonisation. Skipped without the series CSVs |
| `test_docs_build.py` | 11 | Every document builds from the current JSON. Skipped without the reports |

`.github/workflows/ci.yml` runs lint, format and both suites on Ubuntu and Windows — but note
Audit 02, S-3: none of the five real-data contract tests runs there, because the raw data is
git-ignored, so the green badge covers synthetic and document tests only.

## Layout

```
Project Shironeko/
├── docs/             the documents, and the script that generates each one
├── data/
│   ├── raw/          original data, IMMUTABLE -- never write here; only the manifest is committed
│   ├── interim/      validated, cached loader output, regenerable
│   ├── processed/    model-ready, regenerable
│   └── external/     third-party sources
├── src/shironeko/
│   ├── paths.py      canonical paths -- import these, never hardcode
│   ├── data/         loaders.py (validated, cached) and schemas.py (pandera)
│   ├── features/     history.py (register-style) and ledger.py (due-date ledgers): known-at-time features
│   ├── models/       late_payment.py (calibrated classifier + days-late regressor + explanations), worklist.py
│   ├── monitoring.py five per-retrain checks, thresholds loaded from the drift analysis
│   └── synth/        ledger.py: calibrated synthetic B2B ledger
├── evidence/         proof of the data: checksums, column profiles, licensed extracts
├── models/           serialised models, regenerable
├── reports/
│   ├── b2b7/         the JSON every document is built from
│   └── figures/b2b7/ the figures the documents embed, versioned so a clean checkout builds
├── scripts/          one CLI entry point per pipeline stage
└── tests/            pytest suite

Nothing here is scaffolding. Directories that nothing wrote to -- configs, logs, notebooks,
references -- and the two empty packages (evaluation, visualization) were removed rather than
left in place, along with their entries in `paths.py`.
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

This matters more than it looks: a pipeline script runs from the project root, a document
builder from `docs/`, and a test from somewhere else again. Relative paths break silently
between them; `shironeko.paths` does not.

Run the tests:

```powershell
cd "Project Shironeko"; ..\Dependencies\.venv\Scripts\python.exe -m pytest
```

## Adding a dataset

1. Download it into `data/raw/<source>/` and record it in `MANIFEST.json` with its licence,
   grain, row count and SHA-256 — the manifest is committed, the data never is.
2. Give it a `pandera` schema in `data/schemas.py`, including the cross-field checks (a
   payment date before its invoice date is the one that has caught real defects twice).
3. Write a loader in `data/loaders.py` that validates **before** it writes its cache, and
   records what it dropped in `.attrs["cleaning"]`.
4. Add a contract test in `tests/test_data_contracts.py`, guarded by `skipif` so a checkout
   without the raw data still passes.
5. Add a pipeline stage in `scripts/` that writes a JSON into `reports/b2b7/`, and build any
   document from that JSON rather than from numbers typed by hand.

Step 3 is the one to get right. Both of this project's worst data defects — a frame cached
before validation, and 31 % of a ledger sharing one payer key — were loader bugs, and both
were invisible in every downstream metric that mattered.
