"""Run the whole B2B-7 pipeline in the right order, stopping at the first failure.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_pipeline.py" [--docs]

Each stage sits in the folder for its kind of work and writes its report to the folder of the
same name under reports/b2b7/ -- studies/b2b7_drift.py writes reports/b2b7/studies/drift.json --
so the script that computed a number and the JSON that holds it are found the same way. Each is
its own script and can be run alone once its inputs exist. In order:

  1.  data/b2b7_data_manifest       data/raw/b2b7/README.md + MANIFEST.json
  2.  studies/b2b7_feasibility      results.json + fig*.png (also builds interim caches)
  2b. studies/b2b7_drift            drift.json + drift*.png (FY2017-FY2021 series, ~9 min)
  2c. solution/b2b7_monitor         monitor.json (walks the monitor over the series)
  2d. data/build_ci_fixture         tests/fixtures/ -- the committed real-data fixture for CI
  3.  studies/b2b7_behaviour        behaviour.json + beh*.png
  4.  studies/b2b7_au               au.json + au1_register.png
  5.  audits/b2b7_hardening         hardening.json + hard*.png
  6.  solution/solution_run         synthetic ledger -> model -> work list (solution.json, csv)
  7.  audits/b2b7_audit2            audit2.json + aud*.png (needs solution.json)
  8.  plans/b2b7_roadmap            roadmap.json (needs all of the above)
  9.  records/b2b7_timeline         timeline.json (dates checked against git)
  10. plans/b2b7_plan               plan.json (schedules roadmap.json's steps)
  10b. audits/b2b7_audit3           audit3.json (audits the registers, ~10 min)
  10c. studies/b2b7_cost            cost.json + cost1*.png (the cost model, gate G2)
  10d. studies/b2b7_validate        validation.json (OPT-IN: --search, hours)
  10k. studies/b2b7_transfer        transfer.json (OPT-IN: --retest, ~12 min)
  10e. data/b2b7_provenance         provenance.json (can the raw data be re-fetched?)
  10f. studies/b2b7_reproducibility reproducibility.json (the A5 tool decisions)
  10g. studies/b2b7_ranking         ranking.json (the ranking objective)
  10h. plans/b2b7_trial             trial.json (the partner trial protocol)
  10h2. studies/b2b7_feasibility2   feasibility2.json (municipal ledgers; data/fs2_acquire.py)
  10i. plans/b2b7_closure           closure.json (the no-partner branch, gate G3)
  10j. solution/b2b7_evaluate_ledger --demo  ledger_demo.json (the generic schema, ~3 min)
  10l. design/b2b7_ui               ui.json + ui_*.png (Design 05's: the chat and the window)
  10m. design/b2b7_design           design.json + design1_architecture.png (Design 01's register)
  11. data/b2b7_evidence            evidence/ -- checksums, profiles, extracts (re-hashes 2.70 GB)
  12. data/b2b7_evidence_readme     evidence/README.md + VERIFICATION.md
  13. records/b2b7_record           record.json (every material, dated and audited)
  13b. assistant/b2b7_assistant     assistant.json (its own answer, chosen and gated precisely)
  13d. records/b2b7_files           files.json (every committable file opened; compression measured)
  13c. solution/b2b7_simulate       simulation.json + simulation*.png (OPT-IN: --simulate, ~25 min)
  13e. studies/b2b7_public_ledgers  public_ledgers.json (OPT-IN: --public, ~6 min)
  13f. studies/b2b7_long_series     long_series.json + long1*.png (OPT-IN: --public, ~10 min)
  14. documents/build_*             the .docx documents, into docs/<kind>/ (only with --docs)
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from shironeko.paths import REPORTS
from shironeko.runs import record, summary

HERE = Path(__file__).resolve().parent
BUILDERS = HERE / "documents"

STAGES = [
    HERE / "data" / "b2b7_data_manifest.py",
    HERE / "studies" / "b2b7_feasibility.py",
    HERE / "studies" / "b2b7_drift.py",
    HERE / "solution" / "b2b7_monitor.py",
    HERE / "data" / "build_ci_fixture.py",
    HERE / "studies" / "b2b7_behaviour.py",
    HERE / "studies" / "b2b7_au.py",
    HERE / "audits" / "b2b7_hardening.py",
    HERE / "solution" / "solution_run.py",
    HERE / "audits" / "b2b7_audit2.py",
    HERE / "plans" / "b2b7_roadmap.py",
    HERE / "records" / "b2b7_timeline.py",
    HERE / "plans" / "b2b7_plan.py",
    HERE / "audits" / "b2b7_audit3.py",
    HERE / "studies" / "b2b7_cost.py",
    HERE / "data" / "b2b7_provenance.py",
    HERE / "studies" / "b2b7_reproducibility.py",
    HERE / "studies" / "b2b7_ranking.py",
    HERE / "plans" / "b2b7_trial.py",
    HERE / "studies" / "b2b7_feasibility2.py",
    HERE / "plans" / "b2b7_closure.py",
    HERE / "solution" / "b2b7_evaluate_ledger.py",
    # The design stage cites the registers above it, so it runs after the last of them -- the
    # closure and the ledger demo. The roadmap and plan stages measure steps 18 to 20 from the
    # design.json the previous run left, so a change to the design reaches them one run later.
    # The window's register first: the design cites it, and it reads nothing the design writes.
    HERE / "design" / "b2b7_ui.py",
    # Phase D5's register of the window's charts: the design cites it, and it reads nothing the
    # design writes. It draws its wireframes from a sample of three real cycles kept out of git,
    # and makes the sample first on a machine that has none (a few minutes).
    HERE / "design" / "b2b7_viz.py",
    HERE / "design" / "b2b7_design.py",
    HERE / "data" / "b2b7_evidence.py",
    HERE / "data" / "b2b7_evidence_readme.py",
    HERE / "records" / "b2b7_record.py",
    # Step 28's register: the corpus indexed and retrieval measured, offline. It indexes the
    # documents as the previous --docs run left them, which is the published state -- and since
    # step 33 it chooses its retrieval and its answer step on the development questions and is
    # gated once on the sealed ones, every result judged by the precise definition (a minute).
    HERE / "assistant" / "b2b7_assistant.py",
    # Step 51 (and step 39's sealed reading): the chat measured on its development and sealed sets
    # over every ledger held, its router's one setting gated, and the navigator's own sealed set
    # read once a round. After the assistant, whose record it asks; a few minutes.
    HERE / "assistant" / "b2b7_chat.py",
    HERE / "assistant" / "b2b7_one.py",
    # Step 40: feasibility, growth and disadvantages rechecked against every register above,
    # the assistant's measures included -- so it runs after them, and before the file check.
    HERE / "audits" / "b2b7_audit4.py",
    # Steps 41 and 42: methods for Audit 04's disadvantages, and the chatbot question answered
    # by pointing the RAG pipeline at the committed open ledger. After the audit they read.
    HERE / "plans" / "b2b7_mitigation.py",
    HERE / "plans" / "b2b7_methods.py",
    HERE / "studies" / "b2b7_chatbot.py",
    # Step 29: every file a commit would hold opened as its kind, and compression re-measured.
    # Last, so it opens what every stage above wrote; it reads the evidence stage's checksums
    # rather than hash the raw data twice.
    HERE / "records" / "b2b7_files.py",
]
# Opt-in, behind --search. b2b7_validate runs six Optuna searches over the five-year series,
# each trial fitting a model on real data, and it had always been run on its own before. Inside a
# full run on 16 October 2026 it passed eighteen hours without finishing while the fifteen stages
# before it took twenty minutes between them. A pipeline that cannot complete is a pipeline
# nobody runs, and the stage it blocks hardest is the audit at the end of the queue -- so the
# expensive search is now something asked for deliberately rather than something inherited.
OPT_IN = {
    "--search": [HERE / "studies" / "b2b7_validate.py"],
    # Step 15's re-test: four designs on Oklahoma and IBM, a feature build on the whole five-year
    # series, and since 19 October design E's twelve municipal year pairs -- 740 s on its last
    # run. Opt-in for the same reason as the search -- it re-derives a conclusion by repeated
    # fitting, and its result changes only when its inputs do.
    "--retest": [HERE / "studies" / "b2b7_transfer.py"],
    # Step 27: the operating cycle run month after month -- two years on a generated ledger, the
    # end-to-end trial, and forty-three months of Oklahoma replayed. Opt-in for the same reason:
    # it re-derives its findings by fitting dozens of models, and they change only with the code.
    "--simulate": [HERE / "solution" / "b2b7_simulate.py"],
    # Steps 53 and 54, phase A11: the reader's own evaluation run on every public ledger held, and
    # the Oklahoma long series. Opt-in for the same reason as the others -- each re-derives its
    # findings by fitting models over data that does not change -- and the registers that read
    # them (the roadmap, the plan, the record) read the copies the last run committed.
    "--public": [
        HERE / "studies" / "b2b7_public_ledgers.py",
        HERE / "studies" / "b2b7_long_series.py",
    ],
}

DOC_STAGES = [
    BUILDERS / "build_brainstorm_01.py",
    BUILDERS / "build_analysis_01.py",
    BUILDERS / "build_feasibility_01.py",
    BUILDERS / "build_behaviour_01.py",
    BUILDERS / "build_summary_01.py",
    BUILDERS / "build_audit_01.py",
    BUILDERS / "build_audit_02.py",
    BUILDERS / "build_roadmap_01.py",
    BUILDERS / "build_timeline_01.py",
    BUILDERS / "build_roadmap_02.py",
    BUILDERS / "build_runbook_01.py",
    BUILDERS / "build_audit_03.py",
    BUILDERS / "build_audit_04.py",
    BUILDERS / "build_costcase_01.py",
    BUILDERS / "build_reproducibility_01.py",
    BUILDERS / "build_trial_01.py",
    BUILDERS / "build_closure_01.py",
    BUILDERS / "build_mitigation_01.py",
    BUILDERS / "build_methods_01.py",
    BUILDERS / "build_record_01.py",
    BUILDERS / "build_okseries_01.py",
    BUILDERS / "build_feasibility_02.py",
    BUILDERS / "build_feasibility_03.py",
    BUILDERS / "build_feasibility_04.py",
    BUILDERS / "build_okseries_02.py",
    BUILDERS / "build_design_01.py",
    BUILDERS / "build_design_02.py",
    BUILDERS / "build_design_03.py",
    BUILDERS / "build_design_04.py",
    BUILDERS / "build_design_05.py",
    BUILDERS / "build_design_06.py",
    BUILDERS / "build_design_07.py",
    BUILDERS / "build_design_08.py",
    BUILDERS / "build_design_09.py",
    BUILDERS / "build_simulation_01.py",
    BUILDERS / "build_assistant_01.py",
    BUILDERS / "build_summary_02.py",
    BUILDERS / "build_summary_03.py",
]


# A stage that needs arguments. Only the ledger evaluator does: it is a tool a reader points at
# their own file, and the pipeline runs it against the public worked example so that the output
# committed as the reference stays regenerable.
STAGE_ARGS: dict[str, list[str]] = {
    "b2b7_evaluate_ledger": [
        "--demo",
        "--out",
        str(REPORTS / "b2b7" / "solution" / "ledger_demo.json"),
    ],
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
