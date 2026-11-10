"""The window's model (steps 34 and 50): what each place shows, worked out without a display.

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
from types import SimpleNamespace

import pandas as pd
import pytest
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


# ---------------------------------------------------------------------- phases D3 and D4 (step 50)
@pytest.fixture(scope="module")
def trial_run(exporter, tmp_path_factory):
    """One cycle with the trial on, in a store of its own: a list with held invoices."""
    export, mapping = exporter("2025-01-31", name="for_the_trial.csv")
    store = tmp_path_factory.mktemp("trial_run") / "store"
    result = model.run(export, mapping, store, trial_top_k=40)
    return SimpleNamespace(store=store, result=result, export=export, mapping=mapping)


def test_a_trials_held_invoices_are_shown_as_held(trial_run):
    """A list written with a trial on reaches the window with its arm column, and every held
    invoice is marked held, in words (FL-21)."""
    result = trial_run.result
    assert result.status == "list written" and result.report["trial"]["hold"] > 0
    assert "arm" in result.rows.columns
    held = result.rows[result.rows.arm == "hold"]
    if result.list_rows <= model.ROWS_SHOWN:
        assert len(held) == result.report["trial"]["hold"]
    assert len(held) and all(model.cell("arm", a) == model.ARM_WORDS["hold"] for a in held.arm)
    assert model.ARM_WORDS["hold"].startswith("Held")


def test_a_contact_logged_in_the_window_is_one_the_trial_reads(trial_run):
    from shironeko.measure import read_contact_log

    r = trial_run.result
    invoice = str(r.rows[r.rows.arm == "contact"].invoice_id.iloc[0])
    path = model.log_contact(trial_run.store, r.cycle_id, invoice, "call", on="2025-02-03")
    model.log_contact(trial_run.store, r.cycle_id, invoice, "promise to pay", on="2025-02-04")
    log = read_contact_log(path, held=set(r.rows.invoice_id.astype(str)))
    assert list(log.invoice_id) == [invoice, invoice]
    assert list(log.event) == ["call", "promise_to_pay"] and set(log.arm) == {"contact"}
    with pytest.raises(ValueError, match="not on cycle"):
        model.log_contact(trial_run.store, r.cycle_id, "NOT-ON-THE-LIST", "call")
    with pytest.raises(ValueError, match="contacts the trial counts"):
        model.log_contact(trial_run.store, r.cycle_id, invoice, "lunch")


def test_a_mapping_made_in_the_window_is_the_one_the_adapter_reads(exporter, tmp_path):
    """The match the team confirms -- the adapter's suggestions, one of them changed -- is written
    as the file the command reads, and the adapter loads the export with it exactly as with the
    same mapping given directly (R-35)."""
    from shironeko.data.ledger_adapter import load_ledger

    export, _ = exporter("2024-12-31", name="for_the_mapping.csv")
    columns = model.export_preview(export).columns
    choices = {s["column"]: s["suggested"] for s in model.suggested_mapping(columns)}
    choices["Written Off"] = None  # the team's own change: ignore it
    saved = model.save_mapping(choices, columns, tmp_path / "window.json")
    chosen = {c: v for c, v in choices.items() if v}
    assert model.read_mapping(saved) == chosen
    frame, _ = load_ledger(export, model.read_mapping(saved))
    direct, _ = load_ledger(export, chosen)
    pd.testing.assert_frame_equal(frame, direct)


def test_every_card_shows_a_field_of_the_run_report(trial_run):
    """Each card is one field of the run report as the cycle wrote it, formatted -- never a figure
    worked out from the list (R-36, R-38)."""
    report = trial_run.result.report
    cards = model.summary_cards(report)
    assert len(cards) >= 5 and {c["field"] for c in cards} <= set(report)
    assert all(c["label"] and c["value"] for c in cards)
    by = {c["field"]: c for c in cards}
    assert by["rows"]["value"] == f"{report['rows']:,} invoices"
    assert by["as_of"]["value"] == report["as_of"]
    assert by["trial"]["value"] == f"{report['trial']['hold']:,} held"
    edge = report["edge_over_size"]
    if edge.get("measured"):
        assert by["edge_over_size"]["share"] == edge["late_found_model"]
    # a report alone is enough: no list is read to make a card
    assert model.summary_cards({"rows": 7})[0]["value"] == "7 invoices"


def test_the_window_reads_every_supported_type_and_says_what_to_export_instead():
    types = model.file_types()
    read = [t for t in types if t["read"]]
    assert len(read) >= 10 and all(not t["why"] for t in read)
    assert all(t["why"] for t in types if not t["read"]), "a declined type says what to do"
    label, patterns = model.picker_types()[0]
    assert label == "Invoice data" and "*.csv" in patterns and "*.xlsx" in patterns


def test_pasted_rows_become_an_export_the_cycle_can_run_on(tmp_path):
    text = "Invoice\tCustomer\tDate\tAmount\nA1\tC1\t2025-01-02\t10.5\nA2\tC2\t2025-01-03\t20\n"
    preview = model.paste_preview(text)
    assert preview.columns == ["Invoice", "Customer", "Date", "Amount"] and len(preview.rows) == 2
    saved = model.save_pasted(text, tmp_path / "store")
    assert saved.parent.name == "inputs" and model.export_preview(saved).columns == preview.columns
    assert model.save_pasted(text, tmp_path / "store") == saved, "the same rows, the same file"


def test_the_store_lock_and_a_past_report_are_read_without_making_a_store(cycle_run, tmp_path):
    from shironeko.cycles import CycleStore

    elsewhere = tmp_path / "not a store"
    elsewhere.mkdir()
    assert model.store_lock(elsewhere) is None and model.cycle_report(elsewhere, "x") is None
    assert model.last_cycle(elsewhere) is None and not any(elsewhere.iterdir())
    assert model.store_lock(cycle_run.store) is None
    with CycleStore(cycle_run.store).lock("a cycle elsewhere"):
        assert model.store_lock(cycle_run.store)["cycle"] == "a cycle elsewhere"
    last = model.last_cycle(cycle_run.store)
    report = model.cycle_report(cycle_run.store, last["cycle"])
    assert report["cycle_id"] == last["cycle"] and report["as_of"] == last["as_of"]


def test_find_routes_a_request_and_runs_nothing():
    nav = model.find("score the book as of 2025-01-15")
    assert nav["action"] == "cycle.as_of" and nav["place"] == "run"
    assert nav["slots"] == {"date": "2025-01-15"} and not nav["writes"]
    assert model.find("run the cycle")["writes"], "a route that writes is proposed, not run"
    declined = model.find("what's the weather in Lisbon")
    assert declined["action"] is None and declined["nearest"]


def test_a_chat_turn_says_which_part_answered_and_what_it_rests_on():
    talk = model.conversation()
    out = model.chat(talk, "What is gate G3?")
    assert out["part"] == "record" and out["part_label"] == model.PART_LABELS["record"]
    assert not out["sent"] and out["sources"]
    assert all(Path(s["path"]).exists() for s in out["sources"])
    moved = model.chat(talk, "take me to the run screen")
    assert moved["route"]["action"] == "cycle.open" and moved["route"]["place"] == "run"


def test_last_times_choices_are_kept_beside_the_log_and_name_no_invoice(tmp_path, monkeypatch):
    monkeypatch.setenv("SHIRONEKO_LOG_DIR", str(tmp_path))
    assert model.last_choices() is None
    kept = {"store": "S", "export": "E.csv", "mapping": "M.json", "options": {"day_first": True}}
    path = model.keep_choices(kept)
    assert path.parent == tmp_path and model.last_choices() == kept


def test_the_theme_choice_is_remembered(tmp_path, monkeypatch):
    """R-51, C-11: keep_theme('Dark') is read back by chosen_theme(); with nothing kept, or what
    was kept unreadable or no theme the window knows, it is System; keeping a cycle's choices
    leaves it as it was; and a choice the window does not offer is refused, not kept."""
    monkeypatch.setenv("SHIRONEKO_LOG_DIR", str(tmp_path))
    assert model.chosen_theme() == "System"
    path = model.keep_theme("Dark")
    assert path.parent == tmp_path and model.chosen_theme() == "Dark"
    model.keep_choices({"store": "S", "export": "E.csv"})
    assert model.chosen_theme() == "Dark"
    model.keep_theme("Light")
    assert model.chosen_theme() == "Light"
    path.write_text("not json", encoding="utf-8")
    assert model.chosen_theme() == "System"
    path.write_text(json.dumps({"theme": "Purple"}), encoding="utf-8")
    assert model.chosen_theme() == "System"
    with pytest.raises(ValueError):
        model.keep_theme("Purple")
    assert json.loads(path.read_text(encoding="utf-8")) == {"theme": "Purple"}, "nothing kept"


def test_a_chat_reply_carries_its_computed_table_to_the_view():
    """The model's chat hands a computed answer's table on with its words -- the rows the query tool
    returned, unchanged -- for the chat to draw as bars (V-10, R-50); a reply without one hands on
    none."""
    from shironeko.assistant.chat import Reply

    table = [["P-1", 41], ["P-2", 33], ["P-3", 30]]
    computed = SimpleNamespace(
        say=lambda message, use_claude=False: Reply(
            "P-1, with 41 invoices.", "query", table=table, query="SELECT 1"
        ),
        source=None,
    )
    out = model.chat(computed, "x")
    assert out["table"] is table and out["table"] == [["P-1", 41], ["P-2", 33], ["P-3", 30]]
    assert out["text"] == "P-1, with 41 invoices." and out["part"] == "query"
    said = SimpleNamespace(say=lambda message, use_claude=False: Reply("x", "record"), source=None)
    assert model.chat(said, "x")["table"] is None


def test_a_cycle_hands_on_its_follow_ups_as_written(cycle_run):
    """Step 63: the follow-ups beside the list, read from the file as the cycle wrote it, with what
    they add up to as its sealed record keeps it -- every figure of the line the record's own."""
    from shironeko.cycles import CycleStore
    from shironeko.followups import FILE, read_followups

    result = model.run(cycle_run.exports[1], cycle_run.mapping, cycle_run.store)
    assert result.followups_file is not None and result.followups_file.name == FILE
    assert result.workbook is not None and result.workbook.suffix == ".xlsx"
    written = read_followups(result.followups_file)
    pd.testing.assert_frame_equal(result.followups, written.head(model.ROWS_SHOWN))
    record = CycleStore(cycle_run.store).record_of(result.cycle_id)
    assert result.followup_summary == record["followups"]
    s = result.followup_summary
    line = model.followup_line(s)
    assert f"{s['to_remind']:,} to remind" in line and f"{s['remind_within_days']} days" in line
    assert f"£{s['fixed_sums']:,.2f}" in line and f"£{s['interest']:,.2f}" in line
    assert model.followup_line(None).startswith("No follow-ups were written")
    from shironeko.followups import FOLLOW_UPS

    assert set(model.FOLLOWUP_WORDS) == set(FOLLOW_UPS), "every follow-up has its word"
