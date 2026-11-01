# ruff: noqa: E501
"""The window itself (steps 34, 39, 46 and 50): its five places, filled from the model, moved
through, and held to the design's rules while it moves.

Skipped where there is no display to open it on -- CI's Linux runner has none. What the window
shows is the model's, tested headless beside this; here the question is whether the views take
what the model gives them, keep every figure as the model gave it, and never let motion hold a
click or run against a request for stillness.
"""

from __future__ import annotations

import ast
import re
import time
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

tk = pytest.importorskip("tkinter")
from tkinter import ttk  # noqa: E402

ROW = {
    "rank": 1,
    "invoice_id": "0042",
    "customer_id": "007",
    "amount": 10.0,
    "due_dt": pd.Timestamp("2026-11-30"),
    "p_late": 0.5,
    "expected_late_value": 5.0,
    "segment": "chronic, erratic",
    "action": "Chase early. " * 12,
    "reason": "paid late before; a disputed invoice",
    "arm": "hold",
}
# a run report with a figure on every card, none of them round
REPORT = {
    "status": "list written",
    "rows": 7531,
    "as_of": "2031-02-03",
    "decision": {"action": "keep", "reasons": ["the model is 12 days old"]},
    "edge_over_size": {"measured": True, "late_found_model": 0.417, "late_found_size": 0.193},
    "trial": {"contact": 23, "hold": 19},
    "largest_invoices": [{"invoice_id": "INV-9", "amount": 98765.43}],
}


@pytest.fixture(autouse=True)
def _own_folder(tmp_path, monkeypatch):
    """Last time's choices are kept beside the launcher's log: never the user's own, here."""
    monkeypatch.setenv("SHIRONEKO_LOG_DIR", str(tmp_path / "log"))
    monkeypatch.delenv("SHIRONEKO_REDUCED_MOTION", raising=False)


def _open(**kw):
    from shironeko.gui.app import App

    try:
        window = App(load=False, **kw)
    except tk.TclError as e:
        pytest.skip(f"no display to open a window on: {e}")
    window.withdraw()
    return window


@pytest.fixture
def app():
    window = _open(reduced_motion=False)
    yield window
    window.destroy()


@pytest.fixture
def still():
    window = _open(reduced_motion=True)
    yield window
    window.destroy()


def _pump(window, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        window.update()
        time.sleep(0.01)


def _descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from _descendants(child)


def _result(tmp_path, rows=None, report=None):
    from shironeko.gui import model

    rows = pd.DataFrame([ROW]) if rows is None else rows
    return model.CycleResult(
        "list written",
        "c1",
        "SHIRONEKO WORK LIST -- cycle c1",
        "x",
        rows,
        len(rows),
        tmp_path,
        [],
        report or REPORT,
    )


def _ready(window, export, store):
    """The guided cycle brought to step 4 on an export, its suggestions not yet confirmed."""
    from shironeko.gui import model

    run = window.places["run"]
    window.store.set(str(store))
    window.show("run", animate=False)
    run.source = Path(export)
    run.previewed(model.export_preview(export), None)
    return run


# ---------------------------------------------------------------------- the places
def test_the_window_has_its_five_places(app):
    from shironeko.gui.app import PLACES

    assert list(app.places) == [p[0] for p in PLACES] == ["home", "run", "chat", "past", "project"]
    for key in app.places:
        app.show(key, animate=False)
        assert app.current == key and app.places[key].winfo_manager() == "place"
        assert all(p.winfo_manager() == "" for k, p in app.places.items() if k != key)


def test_a_cycle_with_no_invoices_is_not_started(app, monkeypatch):
    from shironeko.gui import model
    from shironeko.gui.app import say

    ran: list = []
    monkeypatch.setattr(model, "run", lambda *a, **k: ran.append(a))
    run = app.places["run"]
    app.show("run", animate=False)
    run.run()
    assert not ran and app._busy == 0
    assert run.note.get() == say("no_data")
    assert str(run.run_button.cget("state")) == "disabled"


def test_a_finished_cycle_fills_the_report_and_the_list(app, cycle_run):
    from shironeko.gui import model

    app.store.set(str(cycle_run.store))
    result = model.run(cycle_run.exports[1], cycle_run.mapping, cycle_run.store)
    run = app.places["run"]
    run.ran(result, None)
    assert run.on_result and run.result is result
    assert len(run.list_view.get_children()) == len(result.rows)
    assert result.cannot_answer in run.cannot.cget("text")
    assert str(run.open_list.cget("state")) == "normal"
    assert [c.label for c in run.cards] == [c["label"] for c in model.summary_cards(result.report)]


def test_a_selected_invoice_is_shown_in_full_as_written(app, tmp_path):
    """The table cuts a long action short and reads '0042' back as 42; the line beneath it shows
    the selected invoice from the rows as they were written -- its reasons as a list, and that the
    trial holds it."""
    run = app.places["run"]
    run.show_result(_result(tmp_path))
    run.list_view.selection_set(run.list_view.get_children()[0])
    app.update()
    shown = run.detail.get()
    assert shown.startswith("0042 (007), 50% likely")
    assert ROW["action"].strip() in shown
    assert "• paid late before" in shown and "• a disputed invoice" in shown
    assert "held by the trial" in shown


def test_the_past_cycles_and_project_places_take_what_the_model_gives(app, cycle_run):
    from shironeko.gui import model

    app.store.set(str(cycle_run.store))
    past = app.places["past"]
    past.shown(model.store_summary(cycle_run.store), None)
    assert len(past.cycles.get_children()) >= 2
    past.show_cards(past.sealed[0]["cycle"])
    assert past.cards and past.cards[0].label == "This cycle"
    project = app.places["project"]
    project.shown((model.project_status(), model.documents()), None)
    assert len(project.doc_cards) == len(model.documents()) >= 25
    assert "steps done" in project.headline.get()


# ---------------------------------------------------------------------- the design's rules
def test_every_action_has_a_keyboard_route(app):
    """Every button has an underlined key no other button of its place takes, every table answers
    Enter, a card that can be clicked takes the focus and Enter, and Ctrl+1 to Ctrl+5 go to the
    five places (FL-20)."""
    from shironeko.gui.app import Card

    for key, place in app.places.items():
        widgets = list(_descendants(place))
        buttons = [w for w in widgets if isinstance(w, ttk.Button)]
        cards = [w for w in widgets if isinstance(w, Card) and w.command]
        assert buttons or cards, f"{key} has no action"
        for b in buttons:
            at = int(b.cget("underline"))
            assert at >= 0, f"{key}: '{b.cget('text')}' has no underlined key"
            assert place.keys[b.cget("text")[at].lower()] is b
        for t in (w for w in widgets if isinstance(w, ttk.Treeview)):
            assert t.bind("<Return>"), f"{key}: a table that does not answer Enter"
        for c in cards:
            assert int(c.cget("takefocus")) and c.bind("<Return>")
    for i in range(1, 6):
        assert app.bind_all(f"<Control-Key-{i}>")
    assert app.bind_all("<Control-f>")
    for row in app.sidebar.rows.values():
        assert row.bind("<Return>") and int(row.cget("takefocus"))
    # Alt and the letter presses the button: Next, on a first step with nothing to go on
    from shironeko.gui.app import say

    app.deiconify()
    app.show("run", animate=False)
    app.update()
    app._alt(SimpleNamespace(char="n"))
    assert app.places["run"].note.get() == say("no_data")


def test_every_colour_that_means_something_has_a_word(app, tmp_path):
    """Every status chip says its status in a word and a symbol; every card carries its label;
    every stage bar has its status written beside it; every held row says so in words; and every
    pair of text and background the window writes in passes 4.5 to 1 (FL-33)."""
    from shironeko.gui import model
    from shironeko.gui.app import STATUS, TEXT_PAIRS, Chip

    def luminance(colour: str) -> float:
        def channel(v: int) -> float:
            c = v / 255
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

        r, g, b = (channel(int(colour[i : i + 2], 16)) for i in (1, 3, 5))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    def ratio(a: str, b: str) -> float:
        hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    failing = [(a, b, round(ratio(a, b), 2)) for a, b in TEXT_PAIRS if ratio(a, b) < 4.5]
    assert not failing, failing
    pairs = {(a.upper(), b.upper()) for a, b in TEXT_PAIRS}
    for w in _descendants(app):
        if isinstance(w, tk.Label | tk.Checkbutton):
            fg, bg = str(w.cget("fg")).upper(), str(w.cget("bg")).upper()
            if fg.startswith("#") and bg.startswith("#"):
                assert (fg, bg) in pairs, (w.cget("text"), fg, bg)
    for status, (symbol, word, _colour) in STATUS.items():
        chip = Chip(app, app, status)
        texts = [chip.itemcget(i, "text") for i in chip.find_all() if chip.type(i) == "text"]
        assert any(symbol in t and word in t for t in texts), status
    run = app.places["run"]
    run.show_result(_result(tmp_path))
    assert all(c.label in c.texts() for c in run.cards)
    held = run.list_view.item(run.list_view.get_children()[0])["values"][-1]
    assert held == model.ARM_WORDS["hold"]
    project = app.places["project"]
    project.stages = [{"stage": "design", "status": "closed"}, {"stage": "build", "status": "open"}]
    project.draw_bars(animate=False)
    words = [
        project.bars.itemcget(i, "text")
        for i in project.bars.find_all()
        if project.bars.type(i) == "text"
    ]
    assert "closed" in words and "open" in words


def test_every_figure_a_screen_shows_comes_from_the_model(app, monkeypatch, tmp_path):
    """With a model whose figures are sentinels, every screen shows each one unchanged, and no
    figure the model did not give (FL-35)."""
    from shironeko.gui import model

    numbers = re.compile(r"\d[\d,.]*%?")
    given = [c["value"] for c in model.summary_cards(REPORT)] + [
        c["note"] for c in model.summary_cards(REPORT)
    ]
    allowed = {n for text in given for n in numbers.findall(text)}
    run = app.places["run"]
    run.show_result(_result(tmp_path))
    shown = [t for c in run.cards for t in c.texts()]
    for card in model.summary_cards(REPORT):
        assert card["value"] in shown, card
    stray = {n for t in shown for n in numbers.findall(t)} - allowed
    assert not stray, stray
    values = [str(v) for v in run.list_view.item(run.list_view.get_children()[0])["values"]]
    for column, _ in model.LIST_VIEW:
        expected = model.cell(column, ROW[column])
        assert any(
            v == expected or v.endswith(" " + expected) or v == expected.lstrip("0") for v in values
        ), column
    # the home screen's last cycle, a past cycle's cards, the project's headline
    last = {
        "cycle": "c9",
        "as_of": "2031-02-03",
        "decision": "retrain",
        "rows": 7531,
        "export": "ar.csv",
        "sealed_at": "2031-02-03 09:41",
    }
    home = app.places["home"]
    home.shown(last, None)
    home_texts = [t for c in home.last_cards for t in c.texts()]
    assert "2031-02-03" in home_texts and "7,531 invoices" in home_texts
    monkeypatch.setattr(model, "cycle_report", lambda *_: REPORT)
    past = app.places["past"]
    past.show_cards("c9")
    assert [c.value for c in past.cards] == [c["value"] for c in model.summary_cards(REPORT)][:5]
    project = app.places["project"]
    project.shown(
        ({"steps": 61, "steps_done": 17, "measured": "2031-02-03", "stages": [], "open": []}, []),
        None,
    )
    assert project.headline.get().startswith("17 of 61 steps done")


def test_the_guided_cycle_cannot_run_on_an_unconfirmed_suggestion(
    app, exporter, monkeypatch, tmp_path
):
    """With a required field still only suggested, Run is disabled; once every one is confirmed,
    the mapping saved is the one confirmed (FL-31)."""
    from shironeko.gui import model

    calls: list = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return model.CycleResult("refused", "c0", "", "x", None, 0, tmp_path)

    monkeypatch.setattr(model, "run", fake_run)
    export, _ = exporter("2024-12-31", name="for_the_guide.csv")
    run = _ready(app, export, tmp_path / "store")
    assert run.choices and not run.confirmed
    assert str(run.run_button.cget("state")) == "disabled"
    assert run.run_state()[1][0] == "unconfirmed"
    first = next(c for c, v in run.choices.items() if v)
    run.confirmed.add(first)
    run.show_columns()
    assert str(run.run_button.cget("state")) == "disabled", "one confirmed is not all of them"
    run.confirm_all()
    assert str(run.run_button.cget("state")) == "normal"
    run.run()
    _pump(app, 1.0)
    assert len(calls) == 1
    (_export, mapping, _store), _kwargs = calls[0]
    assert model.read_mapping(mapping) == {c: v for c, v in run.choices.items() if v}


def test_the_window_keeps_run_disabled_on_a_busy_store(app, cycle_run):
    """With the store locked by another cycle, Run is disabled and the lock's holder is shown."""
    from shironeko.cycles import CycleStore

    run = _ready(app, cycle_run.exports[0], cycle_run.store)
    run.confirm_all()
    run.go(3, animate=False, check=False)
    assert str(run.run_button.cget("state")) == "normal"
    with CycleStore(cycle_run.store).lock("the command line's cycle"):
        run.check_lock()
        assert str(run.run_button.cget("state")) == "disabled"
        assert "the command line's cycle" in run.lock_line.get()
        assert "the command line's cycle" in run.ready.get()
    run.check_lock()
    assert str(run.run_button.cget("state")) == "normal"


def test_a_route_moves_selects_and_fills_and_never_presses_a_button(app, monkeypatch):
    """A route moves to its place, fills what it was given and highlights the button it needs --
    and nothing runs, opens or writes (R-25, R-26)."""
    from shironeko.gui import model

    pressed: list = []
    monkeypatch.setattr(model, "run", lambda *a, **k: pressed.append("run"))
    monkeypatch.setattr(model, "open_path", lambda p: pressed.append(("open", p)))
    monkeypatch.setattr(model, "log_contact", lambda *a, **k: pressed.append("contact"))
    monkeypatch.setattr(model, "chat", lambda *a, **k: pressed.append("chat"))
    run = app.places["run"]
    app.apply_route(model.route("cycle.as_of", {"date": "2025-01-15"}))
    assert app.current == "run" and run.step == 3 and run.as_of.get() == "2025-01-15"
    app.apply_route(model.route("cycle.run", {"number": "40"}))
    assert run.trial.get() == "40" and str(run.run_button.cget("style")) == "Proposed.TButton"
    app.apply_route(model.route("store.folder"))
    assert app.current == "past"
    app.apply_route(model.route("ask.ask", {"question": "What is gate G3?"}))
    chat = app.places["chat"]
    assert app.current == "chat" and chat.entry.get() == "What is gate G3?"
    _pump(app, 0.3)
    assert not pressed and app._busy == 0 and not chat.waiting


def test_every_catalogue_action_reaches_a_place_in_the_window(app):
    """Every action in the navigator's catalogue resolves to a place the window has, and showing
    it selects that place (FL-48)."""
    from shironeko.assistant.navigation import CATALOGUE
    from shironeko.gui import model

    for a in CATALOGUE:
        nav = model.route(a.id)
        assert nav["place"] in app.places, a.id
        if nav["control"]:
            assert getattr(app.places[nav["place"]], nav["control"], None) is not None, a.id
        app.apply_route(nav)
        assert app.current == nav["place"], a.id


def test_every_error_says_what_to_do_next(app):
    """Every message the window can show says what happened and then what to do; the window says
    them where they happen (R-37)."""
    from shironeko.gui.app import MESSAGES, say

    for key, (what, then) in MESSAGES.items():
        assert what.strip() and then.strip(), key
        assert then.rstrip().endswith(".") and not then.rstrip().endswith("?"), key
        fields = re.findall(r"{(\w+)}", what + then)
        assert say(key, **dict.fromkeys(fields, "x")).count("\n\n") == 1, key
    run = app.places["run"]
    app.show("run", animate=False)
    run.go(1)
    assert run.note.get() == say("no_data") and app.errors[-1] == say("no_data")
    app.find_text.set("zxqv plover wibble")
    app.find()
    assert app.errors[-1].startswith(MESSAGES["find_nothing"][0])


def test_the_views_import_only_the_window_model_and_the_house_style():
    """The views reach the logic only through the window's model (R-38): of the project's own
    modules they import the model, their own motion and the house style -- nothing else."""
    from shironeko.gui import app as gui

    ours = set()
    for n in ast.walk(ast.parse(Path(gui.__file__).read_text(encoding="utf-8"))):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("shironeko"):
            # 'from shironeko.gui import model' names the module it imports
            ours |= (
                {f"{n.module}.{a.name}" for a in n.names}
                if n.module == "shironeko.gui"
                else {n.module}
            )
        elif isinstance(n, ast.Import):
            ours |= {a.name for a in n.names if a.name.startswith("shironeko")}
    assert ours == {"shironeko.gui.model", "shironeko.gui.motion", "shironeko.docstyle"}, ours


def test_the_windows_sizes_follow_its_font():
    """A table's rows are at least the font's line high and its columns whole numbers of character
    widths, at two font sizes (FL-18)."""
    heights = []
    for size in (9, 14):
        window = _open(font_size=size, reduced_motion=True)
        try:
            lh = window.base.metrics("linespace")
            assert int(ttk.Style(window).lookup("Treeview", "rowheight")) >= lh
            for place in window.places.values():
                for t in (w for w in _descendants(place) if isinstance(w, ttk.Treeview)):
                    for c in t["columns"]:
                        assert int(t.column(c, "width")) % window.char == 0, (size, c)
            heights.append(lh)
        finally:
            window.destroy()
    assert heights[1] > heights[0]


def test_a_later_cycle_opens_at_step_four_with_last_times_choices(app, exporter, tmp_path):
    """Every cycle after the first opens at the fourth step, with the export, the confirmed match,
    the store and the options it ran with last time (S-2)."""
    from shironeko.gui import model

    export, mapping = exporter("2024-12-31", name="for_the_next_cycle.csv")
    model.keep_choices(
        {
            "store": str(tmp_path / "store"),
            "export": str(export),
            "mapping": str(mapping),
            "options": {},
            "trial": "40",
            "terms": "",
        }
    )
    run = app.places["run"]
    run.refresh()
    deadline = time.monotonic() + 30
    while run.preview is None and time.monotonic() < deadline:
        app.update()
        time.sleep(0.02)
    assert (
        run.step == 3 and run.source == Path(export) and app.store.get() == str(tmp_path / "store")
    )
    assert run.trial.get() == "40"
    assert run.choices == {c: model.read_mapping(mapping).get(c) for c in run.preview.columns}
    assert not model.unconfirmed(run.choices, run.confirmed), "the team's own match is confirmed"
    assert str(run.run_button.cget("state")) == "normal"


# ---------------------------------------------------------------------- motion
def test_an_animation_never_delays_a_click_and_stops_when_its_screen_is_left(app):
    """A click during a place's animation acts at once; leaving the place cancels its animations,
    and none is left scheduled; every animation ends within its duration (FL-54)."""
    from shironeko.gui.motion import FRAME_MS, LONGEST_MS, STAGGER_MS

    assert 1000 / FRAME_MS <= 60, "no more than 60 frames a second"
    home = app.places["home"]
    app.show("project", animate=False)
    app.show("home")
    rising = {k: v for k, v in app.motion._jobs.items() if k.startswith("home.")}
    assert rising, "the cards are rising"
    home.task_cards[0].command()
    assert app.current == "run", "the click acted at once"
    assert not app.motion.running("home."), "leaving the place cancelled what it started"
    scheduled = set(app.tk.splitlist(app.tk.call("after", "info")))
    assert not scheduled & set(rising.values()), "and none of it is left scheduled"
    _pump(app, (LONGEST_MS + 8 * STAGGER_MS) / 1000 + 0.3)
    assert not app.motion.running(), app.motion.running()


def test_with_reduced_motion_every_animation_shows_its_end_state_at_once(
    still, tmp_path, monkeypatch
):
    """With the system's setting or the window's switch, every animation draws its last frame at
    once, a loop its still form; at no frame does a figure differ from the model's (FL-55)."""
    app = still
    run = app.places["run"]
    app.show("run")
    run.show_result(_result(tmp_path))
    assert app.motion.frames == 0 and not app.motion.running()
    for c in run.cards:
        assert c.offset == 0.0
        if c.share is not None:
            assert c.ring_extent() == pytest.approx(-359.9 * c.share, abs=0.01)
    run.shimmer.start("run.shimmer")
    run.pulse.start("run.pulse")
    assert not app.motion.running() and app.motion.frames == 0
    # the window's own switch, turned off while cards rise, lands them where they would end
    app.motion.set_reduced(False)
    app.sidebar.motion_on.set(True)
    run.show_result(_result(tmp_path))
    figures = {id(c): c.value for c in run.cards}
    for _ in range(5):
        app.update()
        time.sleep(0.02)
        assert all(c.itemcget(c.figure, "text") == figures[id(c)] for c in run.cards)
    assert app.motion.running("run.card")
    app.sidebar.switch.invoke()
    assert app.motion.reduced and not app.motion.running()
    assert all(c.offset == 0.0 for c in run.cards)
    # and the system's own setting, read as the window opens
    monkeypatch.setenv("SHIRONEKO_REDUCED_MOTION", "1")
    again = _open()
    try:
        assert again.motion.reduced and not again.sidebar.motion_on.get()
    finally:
        again.destroy()
