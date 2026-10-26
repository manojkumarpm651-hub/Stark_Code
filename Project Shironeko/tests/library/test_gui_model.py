"""The window's model (step 34): what each tab shows, worked out without a display.

The window decides nothing the tool does not: a cycle runs through the run_cycle the command line
calls, a template is the one the command writes, the store is read through CycleStore, and a
question goes through the assistant and its guardrails. These tests hold the model to that on
the shared generated ledger and its two-cycle store, so they run anywhere CI does -- a display or
not.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from shironeko.gui import model


def test_the_model_needs_no_window_and_loads_no_network_library():
    """Importing it loads neither Tk nor the Anthropic SDK: the window's logic runs headless, and
    nothing that can reach the network is loaded until Claude is asked."""
    code = (
        "import sys, shironeko.gui.model; "
        "print('tkinter' in sys.modules, 'anthropic' in sys.modules)"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.split() == ["False", "False"]


def test_a_cycle_runs_through_the_function_the_command_line_calls():
    source = Path(model.__file__).read_text(encoding="utf-8")
    assert "from shironeko.cycle import run_cycle" in source
    assert "from shironeko.cycle import export_columns" in source


def test_the_project_tab_shows_what_progress_measures():
    from shironeko import progress

    status = model.project_status()
    steps = progress.step_status()
    assert status["steps"] == len(steps)
    assert status["steps_done"] == sum(v["status"] == "done" for v in steps.values())
    assert [s["stage"] for s in status["stages"]] == [s["stage"] for s in progress.stage_status()]
    assert all(o["why"] for o in status["open"]), "every open step says what it waits on"


def test_every_document_is_listed_and_named():
    docs = model.documents()
    assert len(docs) == len(list(model.DOCS.rglob("*.docx"))) >= 25
    audit = next(d for d in docs if d["name"] == "Audit 03")
    assert audit["kind"] == "audits" and Path(audit["path"]).exists()


def test_a_template_is_the_one_the_command_writes(exporter, tmp_path):
    from shironeko.cycle import main

    export, _ = exporter("2024-12-31", name="for_the_template.csv")
    window = model.write_template(export, tmp_path / "window.json")
    assert main(["template", "--export", str(export), "--out", str(tmp_path / "command.json")]) == 0
    command = json.loads((tmp_path / "command.json").read_text(encoding="utf-8"))
    assert json.loads(window.read_text(encoding="utf-8")) == command


def test_a_cycle_shows_its_report_with_what_it_cannot_answer_and_its_list(cycle_run):
    result = model.run(cycle_run.exports[1], cycle_run.mapping, cycle_run.store)
    assert result.status == "already run", "the same export twice is not a second cycle (FL-6)"
    assert result.cannot_answer and result.cannot_answer in result.text
    assert result.text.index("CANNOT ANSWER") < result.text.index("ASSUMED")
    assert result.rows is not None and 0 < len(result.rows) <= model.ROWS_SHOWN
    assert list(result.rows.columns) == [c for c, _ in model.LIST_VIEW]
    assert result.workbook is not None and result.workbook.exists()
    assert result.folder.is_dir()


def test_a_refused_export_says_why_and_shows_no_list(tmp_path):
    export = tmp_path / "export.csv"
    rows = pd.DataFrame({"Document No": ["1", "2"], "Gross Amount": [10.0, 20.0]})
    rows.to_csv(export, index=False)
    result = model.run(export, None, tmp_path / "store")
    assert result.status == "refused" and result.rows is None and result.workbook is None
    assert "REFUSED" in result.text


def test_the_store_tab_reads_a_store_and_never_makes_one(cycle_run, tmp_path):
    summary = model.store_summary(cycle_run.store)
    assert summary["cycles"] == len(summary["sealed"]) >= 2
    assert summary["sealed"][0]["as_of"] >= summary["sealed"][-1]["as_of"], "newest first"
    assert all(c["decision"] for c in summary["sealed"])
    stamp = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d")
    assert all(stamp.fullmatch(c["sealed_at"]) for c in summary["sealed"]), "local, to the minute"
    elsewhere = tmp_path / "not a store"
    elsewhere.mkdir()
    assert model.store_summary(elsewhere) is None
    assert not any(elsewhere.iterdir()), "looking at a folder does not make a store in it"


def test_a_sealed_time_is_shown_as_this_machines_clock_reads_it():
    """The store keeps UTC; the window shows local time, said so in its heading."""
    utc = datetime(2026, 10, 26, 8, 37, 19, tzinfo=UTC)
    assert model.local_time(utc.isoformat()) == utc.astimezone().strftime("%Y-%m-%d %H:%M")
    assert model.local_time("not a time") == "not a time" and model.local_time("") == ""


def test_list_values_print_as_the_house_prints_them():
    assert model.cell("p_late", 0.4891) == "49%"
    assert model.cell("amount", 1234.5) == "1,234.50"
    assert model.cell("due_dt", pd.Timestamp("2026-10-26")) == "2026-10-26"
    assert model.cell("reason", None) == "" and model.cell("p_late", float("nan")) == ""


def test_a_question_goes_through_the_assistant_and_names_its_sources():
    out = model.ask("How many cycles must the partner trial run before it can report a result?")
    assert out["mode"] == "retrieval", "without a key, and unless asked, nothing goes to Claude"
    assert out["sources"] and all(Path(s["path"]).exists() for s in out["sources"])
    assert "Sources:" in out["text"]
