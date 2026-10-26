"""The window itself (step 34): built, its four tabs present, filled from the model, closed.

Skipped where there is no display to open it on -- CI's Linux runner has none. What the window
shows is the model's, tested headless beside this; here the question is only whether the views
take what the model gives them.
"""

from __future__ import annotations

import pytest

tk = pytest.importorskip("tkinter")


@pytest.fixture
def app():
    from shironeko.gui.app import App

    try:
        window = App(load=False)
    except tk.TclError as e:
        pytest.skip(f"no display to open a window on: {e}")
    window.withdraw()
    yield window
    window.destroy()


def test_the_window_has_its_four_tabs(app):
    tabs = [app.notebook.tab(t, "text") for t in app.notebook.tabs()]
    assert tabs == ["Run a cycle", "Store", "Ask the record", "Project"]


def test_a_cycle_with_no_export_is_not_started(app, monkeypatch):
    from shironeko.gui import app as gui

    warned: list[str] = []
    monkeypatch.setattr(gui.messagebox, "showwarning", lambda _title, text: warned.append(text))
    app.cycle_tab._run()
    assert warned and "export" in warned[0] and app._busy == 0


def test_a_finished_cycle_fills_the_report_and_the_list(app, cycle_run):
    from shironeko.gui import model

    result = model.run(cycle_run.exports[1], cycle_run.mapping, cycle_run.store)
    app.cycle_tab._ran(result, None)
    assert app.cycle_tab.report.get("1.0", "end").startswith("SHIRONEKO WORK LIST")
    assert len(app.cycle_tab.list_view.get_children()) == len(result.rows)
    assert result.cannot_answer in app.cycle_tab.cannot.cget("text")
    assert str(app.cycle_tab.open_list.cget("state")) == "normal"


def test_a_selected_invoice_is_shown_in_full_as_written(app, tmp_path):
    """The table cuts a long action short and reads '0042' back as 42; the line beneath it shows
    the selected invoice from the rows as they were written."""
    import pandas as pd
    from shironeko.gui import model

    row = {
        "rank": 1,
        "invoice_id": "0042",
        "customer_id": "007",
        "amount": 10.0,
        "due_dt": pd.Timestamp("2026-11-30"),
        "p_late": 0.5,
        "expected_late_value": 5.0,
        "segment": "chronic, erratic",
        "action": "Chase early. " * 12,
        "reason": "paid late before",
    }
    rows = pd.DataFrame([row])
    app.cycle_tab._ran(model.CycleResult("list written", "c1", "", "x", rows, 1, tmp_path), None)
    app.cycle_tab.list_view.selection_set(app.cycle_tab.list_view.get_children()[0])
    app.update()
    shown = app.cycle_tab.detail.get()
    assert shown.startswith("0042 (007), 50% likely")
    assert row["action"].strip() in shown and "paid late before" in shown


def test_the_store_and_project_tabs_take_what_the_model_gives(app, cycle_run):
    from shironeko.gui import model

    app.store_tab._shown(model.store_summary(cycle_run.store), None)
    assert len(app.store_tab.cycles.get_children()) >= 2
    app.project_tab._shown((model.project_status(), model.documents()), None)
    assert len(app.project_tab.documents.get_children()) >= 25
    assert "steps done" in app.project_tab.headline.get()
