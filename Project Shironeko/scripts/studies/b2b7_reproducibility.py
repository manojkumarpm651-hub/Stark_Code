# ruff: noqa: E501
"""Phase A5, step 10: the four capabilities, and whether the four named tools are how to get them.

Step 10 is titled "DVC, MLflow, Optuna, group k-fold in the pipeline". Its done_when names
something different and more useful: raw data versioned, runs tracked, the hyperparameter search
using the rolling-origin objective, and payer-disjoint evaluation as a pipeline stage. The title
names tools; the done_when names capabilities. This project has deleted a roadmap item after
measuring it (Audit 02, S-1 built recency-weighted history and then removed it), and a tool is no
different: the capability is the requirement, the tool is a hypothesis about how to meet it.

So each tool was given the chance to earn its place against a measurement:

  Optuna   run against a random search over the identical space with the identical budget. If a
           smarter sampler cannot beat random sampling here, it is a dependency that buys nothing.
  DVC      assessed against what the manifest already does, by testing per file whether the exact
           bytes can be fetched again. Verification and versioning are not the same thing, and the
           gap between them is the only thing DVC would close.
  MLflow   assessed against an append-only ledger that answers the one question the project could
           not answer -- what a number has done across runs -- in a file that commits.

The environment is part of the evidence. The repository prune on 2 October cut the stack from
1.98 GiB and 181 packages to 0.58 GiB and 53, on the principle that a dependency nothing imports
is a liability. A tool adopted here has to be worth what it adds back.

Writes reports/b2b7/studies/reproducibility.json.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_reproducibility.py"
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import date

from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.runs import LEDGER
from shironeko.runs import summary as ledger_summary

OUT = REPORTS / "b2b7"
REPO_ROOT = PROJECT_ROOT.parent
VENV = REPO_ROOT / "Dependencies" / ".venv"


def rd(name: str) -> dict:
    p = OUT / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def env_cost() -> dict:
    """What the environment currently weighs, so an adoption can be priced."""
    total = 0
    files = 0
    if VENV.exists():
        for p in VENV.rglob("*"):
            if p.is_file():
                total += p.stat().st_size
                files += 1
    try:
        listed = subprocess.run(
            [sys.executable, "-m", "pip", "list", "--format=json"],
            capture_output=True,
            text=True,
            timeout=120,
        ).stdout
        packages = json.loads(listed) if listed.strip().startswith("[") else []
    except (OSError, subprocess.SubprocessError, ValueError):
        packages = []
    return {
        "bytes": total,
        "gib": round(total / 1024**3, 3),
        "files": files,
        "packages": len(packages),
        "after_the_prune": {"gib": 0.579, "packages": 57, "when": "2026-10-02"},
        "before_the_prune": {"gib": 1.98, "packages": 181},
    }


def main() -> None:
    t0 = time.time()
    val, prov = rd("studies/validation.json"), rd("data/provenance.json")
    env = env_cost()
    ledger = ledger_summary()

    search = val.get("search", {})
    sampler = val.get("sampler_comparison", {})
    survival = val.get("gain_survival", {})
    states = prov.get("states", {})
    retrievable = states.get("retrievable", 0)
    checked = prov.get("files_checked", 0)

    capabilities = [
        {
            "asked_for": "raw data versioned",
            "status": "partly, and now measured rather than assumed",
            "what_exists": "a manifest with a sha256 for all 35 raw files, re-hashed by the evidence stage on every run, plus a per-file source URL for the 28-file fiscal-year series.",
            "evidence": f"{retrievable} of {checked} files sampled could actually be fetched again: {json.dumps(states)}.",
            "the_gap": "a sha256 proves a file has not changed. It does not get the file back. The four datasets acquired in September record a dataset landing page rather than a file URL, and one of them -- the Australian register -- is gone from the publisher outright.",
            "decision": "close the recoverable part by recording a per-file URL where one exists, and accept the rest as a known exposure rather than adding a tool that does not fix it.",
        },
        {
            "asked_for": "runs tracked",
            "status": "done",
            "what_exists": "an append-only ledger at reports/b2b7/records/runs.jsonl: one JSON object per stage per run, carrying the commit, whether the tree was dirty, the runtime and the scalar metrics.",
            "evidence": f"the ledger holds {ledger['records']} records over {len(ledger['stages'])} stages.",
            "the_gap": "it stores no artefacts and has no UI. Both are deliberate and recorded below.",
            "decision": "keep the ledger; do not adopt MLflow.",
        },
        {
            "asked_for": "the hyperparameter search uses the rolling-origin objective",
            "status": "done, and the result was not the one expected",
            "what_exists": "a search over seven hyperparameters scored by mean AUC across rolling-origin cutoffs inside the tuning year, with the winner then checked a year on.",
            "evidence": (
                f"gain on its own objective {search.get('gain_over_baseline')}. Against the "
                f"hand-set configuration the tuned one is {survival.get('mean_in_year_gain')} in "
                f"its own year and {survival.get('mean_next_year_gain')} a year later, recovering "
                f"{survival.get('next_year_gain_as_share_of_decay')} of a cross-year decay of "
                f"{survival.get('mean_cross_year_decay')}."
            ),
            "the_gap": "one search, one seed, one tuning year. The direction is clear; the size is not established.",
            "decision": (
                "keep the objective, the search and the stage. The expectation going in was that "
                "tuning would buy nothing worth having, and that was refuted -- but not by making "
                "the model better. It is worse in its own year and better a year out, because an "
                "objective that trains on the past and scores on the future selects for transfer "
                "rather than fit, and the configuration it picks is smaller and more regularised "
                "on every parameter."
            ),
        },
        {
            "asked_for": "payer-disjoint evaluation is a pipeline stage rather than an audit script",
            "status": "done",
            "what_exists": "b2b7_validate.py runs grouped k-fold by payer on every pipeline run and reports the gap against a random split of the same rows.",
            "evidence": "Audit 02 (F-2) measured the cost of an unseen payer once, inside an audit, which made it a finding rather than a guard. It is now a number that can regress.",
            "the_gap": "none.",
            "decision": "done as asked.",
        },
    ]

    tools = [
        {
            "tool": "Optuna",
            "question": "does a TPE sampler beat a random search over the same space on the same budget?",
            "measured": sampler,
            "verdict": None,  # filled below
            "cost": "about 25 MiB and eight packages on top of a 0.58 GiB environment.",
            "gives_up_if_declined": "pruning of unpromising trials, multi-objective search, and a study database that survives between runs. None of these matter at a budget of twenty trials on one model.",
        },
        {
            "tool": "MLflow",
            "question": "what would it give that the reports and the ledger do not?",
            "measured": {
                "ledger_records": ledger["records"],
                "ledger_stages": list(ledger["stages"]),
                "ledger_bytes": LEDGER.stat().st_size if LEDGER.exists() else 0,
            },
            "verdict": "declined",
            "cost": "roughly 200 MiB with its dependencies, plus a server or a local store that does not commit.",
            "gives_up_if_declined": "a comparison UI, an artefact store, a model registry with staging, and nested runs. The project has one model, deterministic stages, and reports that already commit -- so what MLflow adds here is mostly the parts it does not need, and what it would replace is a file that diffs in a pull request.",
            "would_change_the_answer": "more than one model in production, or more than one person running the pipeline.",
        },
        {
            "tool": "DVC",
            "question": "does it close the gap between verifying the data and being able to get it back?",
            "measured": {"states": states, "retrievable_share": prov.get("retrievable_share")},
            "verdict": "declined for now, with the exposure recorded",
            "cost": "roughly 150 MiB, plus a remote. Without a remote it is a second copy of 2.70 GB on the same disk, which is not a backup.",
            "gives_up_if_declined": "a content-addressed remote cache that would make the irretrievable files recoverable, and `dvc repro` as a dependency graph over the stages.",
            "would_change_the_answer": "a second machine, a collaborator, or anything that makes losing this disk plausible. The Australian register file is already unobtainable from its publisher, so the exposure is real rather than hypothetical -- it is accepted here because the mitigation is a remote, and the project has none to put one on.",
        },
    ]

    if sampler.get("difference") is not None:
        d = sampler["difference"]
        tools[0]["verdict"] = (
            "kept" if d > 0.001 else "declined: it did not beat random search by enough to matter"
        )
    else:
        tools[0]["verdict"] = "not measured"

    doc = {
        "generated": str(date.today()),
        "what": "Phase A5: the four capabilities step 10 asks for, and whether the four tools in its title are how to get them.",
        "reading": "the done_when names capabilities and the title names tools. The capabilities are the requirement; each tool had to earn its place against a measurement.",
        "capabilities": capabilities,
        "tools": tools,
        "environment": env,
        "run_ledger": ledger,
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "studies" / "reproducibility.json").write_text(
        json.dumps(doc, indent=2), encoding="utf-8"
    )

    for c in capabilities:
        print(f"  {c['status']:48s} {c['asked_for']}")
    print()
    for tl in tools:
        print(f"  {tl['tool']:8s} {tl['verdict']}")
    print(f"\nenvironment: {env['gib']} GiB, {env['packages']} packages")
    print(f"wrote {OUT / 'studies' / 'reproducibility.json'} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
