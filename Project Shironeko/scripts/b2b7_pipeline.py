"""Run the whole B2B-7 pipeline in the right order, stopping at the first failure.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_pipeline.py" [--docs]

Stages (each is its own script and can be run alone once its inputs exist):
  1. b2b7_data_manifest   data/raw/b2b7/README.md + MANIFEST.json
  2. b2b7_feasibility     reports/b2b7/results.json + fig*.png   (also builds interim caches)
  2b. b2b7_drift          reports/b2b7/drift.json + drift*.png   (FY2017-FY2021 series, ~9 min)
  2c. b2b7_monitor        reports/b2b7/monitor.json              (walks the monitor over the series)
  2d. build_ci_fixture    tests/fixtures/ -- the committed real-data fixture for CI
  3. b2b7_behaviour       reports/b2b7/behaviour.json + beh*.png
  4. b2b7_au              reports/b2b7/au.json + au1_register.png
  5. b2b7_hardening       reports/b2b7/hardening.json + hard*.png
  6. solution_run         synthetic ledger -> model -> work list (solution.json, model, csv)
  7. b2b7_audit2          reports/b2b7/audit2.json + aud*.png   (needs solution.json)
  8. b2b7_roadmap         reports/b2b7/roadmap.json             (needs all of the above)
  9. b2b7_timeline        reports/b2b7/timeline.json            (dates checked against git)
 10. b2b7_plan           reports/b2b7/plan.json                (schedules roadmap.json's steps)
 10b. b2b7_audit3        reports/b2b7/audit3.json              (audits the registers, ~10 min)
 10c. b2b7_cost          reports/b2b7/cost.json + cost1*.png   (the cost model, gate G2)
 10d. b2b7_validate      reports/b2b7/validation.json          (OPT-IN: --search, hours)
 10k. b2b7_transfer      reports/b2b7/transfer.json            (OPT-IN: --retest, ~4 min)
 10e. b2b7_provenance    reports/b2b7/provenance.json          (can the raw data be re-fetched?)
 10f. b2b7_reproducibility reports/b2b7/reproducibility.json   (the A5 tool decisions)
 10g. b2b7_ranking       reports/b2b7/ranking.json             (the ranking objective)
 10h. b2b7_trial         reports/b2b7/trial.json               (the partner trial protocol)
 10h2. b2b7_feasibility2 reports/b2b7/feasibility2.json        (municipal ledgers; fs2_acquire.py)
 10i. b2b7_closure       reports/b2b7/closure.json             (the no-partner branch, gate G3)
 10j. b2b7_evaluate_ledger --demo  reports/b2b7/ledger_demo.json  (the generic schema, ~3 min)
 11. b2b7_evidence       evidence/ -- checksums, profiles, extracts (re-hashes 2.70 GB)
 12. b2b7_evidence_readme evidence/README.md + VERIFICATION.md
 13. b2b7_record         reports/b2b7/record.json              (every material, dated and audited)
 14. docs/build_*         the .docx documents (only with --docs)
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from shironeko.paths import REPORTS
from shironeko.runs import record, summary

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"

STAGES = [
    HERE / "b2b7_data_manifest.py",
    HERE / "b2b7_feasibility.py",
    HERE / "b2b7_drift.py",
    HERE / "b2b7_monitor.py",
    HERE / "build_ci_fixture.py",
    HERE / "b2b7_behaviour.py",
    HERE / "b2b7_au.py",
    HERE / "b2b7_hardening.py",
    HERE / "solution_run.py",
    HERE / "b2b7_audit2.py",
    HERE / "b2b7_roadmap.py",
    HERE / "b2b7_timeline.py",
    HERE / "b2b7_plan.py",
    HERE / "b2b7_audit3.py",
    HERE / "b2b7_cost.py",
    HERE / "b2b7_provenance.py",
    HERE / "b2b7_reproducibility.py",
    HERE / "b2b7_ranking.py",
    HERE / "b2b7_trial.py",
    HERE / "b2b7_feasibility2.py",
    HERE / "b2b7_closure.py",
    HERE / "b2b7_evaluate_ledger.py",
    HERE / "b2b7_evidence.py",
    HERE / "b2b7_evidence_readme.py",
    HERE / "b2b7_record.py",
]
# Opt-in, behind --search. b2b7_validate runs six Optuna searches over the five-year series,
# each trial fitting a model on real data, and it had always been run on its own before. Inside a
# full run on 16 October 2026 it passed eighteen hours without finishing while the fifteen stages
# before it took twenty minutes between them. A pipeline that cannot complete is a pipeline
# nobody runs, and the stage it blocks hardest is the audit at the end of the queue -- so the
# expensive search is now something asked for deliberately rather than something inherited.
OPT_IN = {
    "--search": [HERE / "b2b7_validate.py"],
    # Step 15's re-test: 26 model fits over four designs, a feature build on the whole five-year
    # series, about four minutes. Opt-in for the same reason as the search -- it re-derives a
    # conclusion by repeated fitting, and its result changes only when its inputs do.
    "--retest": [HERE / "b2b7_transfer.py"],
}

DOC_STAGES = [
    DOCS / "build_brainstorm_01.py",
    DOCS / "build_analysis_01.py",
    DOCS / "build_feasibility_01.py",
    DOCS / "build_behaviour_01.py",
    DOCS / "build_summary_01.py",
    DOCS / "build_audit_01.py",
    DOCS / "build_audit_02.py",
    DOCS / "build_roadmap_01.py",
    DOCS / "build_timeline_01.py",
    DOCS / "build_roadmap_02.py",
    DOCS / "build_runbook_01.py",
    DOCS / "build_audit_03.py",
    DOCS / "build_costcase_01.py",
    DOCS / "build_reproducibility_01.py",
    DOCS / "build_trial_01.py",
    DOCS / "build_closure_01.py",
    DOCS / "build_record_01.py",
    DOCS / "build_okseries_01.py",
    DOCS / "build_feasibility_02.py",
    DOCS / "build_summary_02.py",
]


# A stage that needs arguments. Only the ledger evaluator does: it is a tool a reader points at
# their own file, and the pipeline runs it against the public worked example so that the output
# committed as the reference stays regenerable.
STAGE_ARGS: dict[str, list[str]] = {
    "b2b7_evaluate_ledger": ["--demo", "--out", str(REPORTS / "b2b7" / "ledger_demo.json")],
}


def run(script: Path) -> None:
    t0 = time.time()
    print(f"--- {script.name}")
    cmd = [sys.executable, str(script), *STAGE_ARGS.get(script.stem, [])]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = time.time() - t0
    tail = "\n".join(proc.stdout.strip().splitlines()[-3:])
    # One ledger line per stage per run (phase A5). The reports say what a run produced; until
    # this existed nothing said what the run before it produced, because each report overwrites
    # the last. Failures are recorded too -- a stage that has started failing is exactly what a
    # history is for.
    record(
        script.stem, {"ok": proc.returncode == 0, "returncode": proc.returncode}, seconds=elapsed
    )
    if proc.returncode != 0:
        print(proc.stdout[-2000:])
        print(proc.stderr[-4000:])
        raise SystemExit(f"{script.name} failed with exit code {proc.returncode}")
    print(f"{tail}\n    ok in {elapsed:.0f}s")


def main() -> None:
    stages = list(STAGES)
    for flag, extra in OPT_IN.items():
        if flag in sys.argv:
            stages += extra
    stages += DOC_STAGES if "--docs" in sys.argv else []
    for s in stages:
        if s.exists():
            run(s)
        else:
            print(f"--- {s.name}: not present, skipped")
    s = summary()
    print(
        f"pipeline complete; the run ledger holds {s['records']} records "
        f"over {len(s['stages'])} stages"
    )


if __name__ == "__main__":
    main()
