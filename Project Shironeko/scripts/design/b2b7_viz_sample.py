# ruff: noqa: E501
"""The figures Design 07's wireframes are drawn from: three real cycles, kept as a small sample.

Phase D5, step 56. A wireframe drawn from invented numbers shows what a designer hoped a chart
would look like; one drawn from a real run report shows what it will. So the cycle the window
runs is run three times on the public Oklahoma FY2019 example -- each export cut at a date, as a
team's export taken that day would look: the invoices raised by then, and a payment only if made
by then -- and what the wireframes need is kept:

  * the three run reports, as the cycle wrote them, without the store's location on this machine
  * from the newest list, a thinned set of its own rows -- rank, amount, the chance of being late
    and the late value expected -- every one of the first fifty and an even spread of the rest,
    without an invoice or a payer id. One mark per row: nothing summed or counted.

Writes data/interim/b2b7/viz_sample.json, which git ignores: the run reports' largest invoices
carry invoice ids and payers, and a ledger's rows are kept out of the repository and out of the
record the assistant indexes. viz.json records what was drawn from it by cycle and by count, never
by row. Runs the three cycles in a temporary store (a few minutes), or reads a store already made
with --store.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_viz_sample.py"
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd
from shironeko.paths import INTERIM_DATA, PROJECT_ROOT

OUT = INTERIM_DATA / "b2b7" / "viz_sample.json"  # ignored by git: it holds ledger rows
CUTS = ["2019-01-31", "2019-03-31", "2019-05-31"]  # each with invoices still open on its date
TOP = 50
SPREAD = 350
KEPT = ["rank", "amount", "p_late", "expected_late_value"]


def _demo() -> pd.DataFrame:
    spec = importlib.util.spec_from_file_location(
        "b2b7_evaluate_ledger", PROJECT_ROOT / "scripts" / "solution" / "b2b7_evaluate_ledger.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_evaluate_ledger"] = mod
    spec.loader.exec_module(mod)
    ex, _, _ = mod.oklahoma_demo()
    ex["Invoice Date"] = pd.to_datetime(ex["Invoice Date"])
    ex["Paid Date"] = pd.to_datetime(ex["Paid Date"])
    return ex


def run_cycles(store: Path, work: Path) -> None:
    """The three cycles, each on the export as it would have looked on its date."""
    ex = _demo()
    mapping = work / "mapping.json"
    mapping.write_text(
        json.dumps(
            {
                "mapping": {
                    "Doc No": "invoice_id",
                    "Supplier ID": "customer_id",
                    "Invoice Date": "inv_dt",
                    "Paid Date": "pay_dt",
                    "Amount": "amount",
                }
            }
        ),
        encoding="utf-8",
    )
    for i, cut in enumerate(CUTS, 1):
        c = pd.Timestamp(cut)
        part = ex[ex["Invoice Date"] <= c].copy()
        part.loc[part["Paid Date"] > c, "Paid Date"] = pd.NaT
        export = work / f"export_{i}.csv"
        part.to_csv(export, index=False, date_format="%Y-%m-%d")
        r = subprocess.run(
            [sys.executable, "-m", "shironeko.cycle", "run", "--export", str(export), "--mapping",
             str(mapping), "--store", str(store), "--as-of", cut, "--net-terms", "30"],
            capture_output=True, text=True, cwd=PROJECT_ROOT,
        )  # fmt: skip
        print(
            f"cycle {i} ({cut}): exit {r.returncode} {r.stdout.strip().splitlines()[:1]}",
            flush=True,
        )


def sample(store: Path) -> dict:
    cycles = []
    for d in sorted((store / "outputs").iterdir()):
        p = d / "run_report.json"
        if not p.exists() or d.name.startswith("refused"):
            continue
        rep = json.loads(p.read_text(encoding="utf-8"))
        rep.get("store", {}).pop("location", None)  # a path on this machine, not a figure
        rep.pop("list_files", None)
        cycles.append(rep)
    cycles.sort(key=lambda r: str(r.get("as_of")))
    newest = cycles[-1]["cycle_id"]
    wl = pd.read_csv(store / "outputs" / newest / "worklist.csv")
    wl = wl.sort_values("rank")
    rest = wl.iloc[TOP:]
    step = max(1, len(rest) // SPREAD)
    rows = pd.concat([wl.iloc[:TOP], rest.iloc[::step]])[KEPT]
    return {
        "what": "Three real cycles on the public Oklahoma FY2019 example, for Design 07's wireframes: their run reports, and a thinned set of the newest list's own rows",
        "generated": str(date.today()),
        "how": f"the cycle run on the export as it would have looked on {', '.join(CUTS)} -- invoices raised by each date, a payment only if made by it -- with 30-day terms declared; scripts/design/b2b7_viz_sample.py",
        "cycles": cycles,
        "list": {
            "cycle_id": newest,
            "rows_on_the_list": int(len(wl)),
            "kept": KEPT,
            "rows": [
                {k: (int(v) if k == "rank" else round(float(v), 6)) for k, v in r.items()}
                for r in rows.to_dict("records")
            ],
            "which": f"the first {TOP} by rank, then one row in every {step}: one mark per row, nothing summed",
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--store", type=Path, help="read a store already made instead of running the cycles"
    )
    a = ap.parse_args()
    if a.store:
        doc = sample(a.store)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            run_cycles(tmp / "store", tmp)
            doc = sample(tmp / "store")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=1, default=str), encoding="utf-8")
    print(f"{len(doc['cycles'])} cycles, {len(doc['list']['rows'])} list rows kept; wrote {OUT}")


if __name__ == "__main__":
    main()
