"""The local batch tool end to end (C-6, D-1): two cycles of the command on a generated ledger."""

from __future__ import annotations

import json
import subprocess
import sys

from shironeko.cycle import main
from shironeko.cycles import CycleStore
from shironeko.paths import PROJECT_ROOT
from shironeko.synth.ledger import LedgerParams, as_exported, generate_ledger

NAMES = {
    "invoice_id": "Invoice Number",
    "customer_id": "Customer No",
    "inv_dt": "Invoice Date",
    "due_dt": "Due Date",
    "amount": "Amount",
    "pay_dt": "Paid Date",
    "written_off": "Bad Debt",
}


def test_the_cycle_command_runs_end_to_end_on_the_synthetic_ledger(tmp_path):
    inv, _, _ = generate_ledger(LedgerParams(n_customers=90, months=16, seed=5))
    exports = []
    for day in ("2024-11-30", "2024-12-31"):
        f = tmp_path / f"ar_{day}.csv"
        as_exported(inv, day).rename(columns=NAMES)[list(NAMES.values())].to_csv(f, index=False)
        exports.append(f)

    template = tmp_path / "mapping.json"
    assert main(["template", "--export", str(exports[0]), "--out", str(template)]) == 0
    doc = json.loads(template.read_text(encoding="utf-8"))
    assert doc["mapping"]["Invoice Number"] == "invoice_id", (
        "the template guesses, for a human to check"
    )
    doc["mapping"] = {v: k for k, v in NAMES.items()}  # the human's corrections
    template.write_text(json.dumps(doc), encoding="utf-8")

    store = tmp_path / "store"
    for f in exports:
        assert (
            main(["run", "--export", str(f), "--mapping", str(template), "--store", str(store)])
            == 0
        )

    records = CycleStore(store).cycles()
    assert len(records) == 2 and all(r["sealed"] for r in records)
    for r in records:
        out = store / "outputs" / r["cycle_id"]
        assert {p.name for p in out.iterdir()} == {
            "worklist.csv",
            "worklist.xlsx",
            "run_report.txt",
            "run_report.json",
        }
    assert [r["decision"]["action"] for r in records][0] == "train"

    # the same export again is not a third cycle; its outputs are written again
    assert (
        main(
            ["run", "--export", str(exports[1]), "--mapping", str(template), "--store", str(store)]
        )
        == 0
    )
    assert len(CycleStore(store).cycles()) == 2

    # and the command is reachable the way the design says a team runs it
    help_ = subprocess.run(
        [sys.executable, "-m", "shironeko.cycle", "--help"],
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT,
        timeout=120,
    )
    assert help_.returncode == 0 and "run" in help_.stdout and "template" in help_.stdout
