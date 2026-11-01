# ruff: noqa: E501
"""The navigator (component C-13, step 39): a request in plain words taken to the place in the
window that does it, with what it gave filled in -- or declined. It never runs or writes; with
Claude it is checked against the catalogue before the window sees it; and it was measured once on
a sealed set written before it, its code fingerprinted at that reading (FL-49).

Claude is a stub that records what it is sent; no test reaches the network.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from types import SimpleNamespace

import pytest
from shironeko.assistant import navigate as N
from shironeko.assistant import navigation as nav
from shironeko.paths import PROJECT_ROOT, REPORTS

CHAT = REPORTS / "b2b7" / "assistant" / "chat.json"


class Stub:
    """Claude, standing still: records the request and answers as told."""

    def __init__(self, *, call: tuple[str, dict] | None = None) -> None:
        self.sent: list[dict] = []
        self.call = call
        self.messages = self

    def create(self, **kwargs):
        self.sent.append(kwargs)
        if self.call is None:
            return SimpleNamespace(content=[SimpleNamespace(type="text", text="No action fits.")])
        name, args = self.call
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", name=name, input=args)])


@pytest.fixture(scope="module")
def chat_register():
    if not CHAT.exists():
        pytest.skip("chat.json not present: the pipeline's chat stage has not run")
    return json.loads(CHAT.read_text(encoding="utf-8"))


def _stage():
    spec = importlib.util.spec_from_file_location(
        "b2b7_chat", PROJECT_ROOT / "scripts" / "assistant" / "b2b7_chat.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_chat"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_every_window_action_is_in_the_catalogue(tmp_path, monkeypatch):
    """Every button the window offers maps to one catalogue action, or moves within a place; every
    action reaches a place the window has; and every place has an action that opens it (R-25)."""
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk

    from shironeko.gui import actions
    from shironeko.gui.app import App

    monkeypatch.setenv("SHIRONEKO_LOG_DIR", str(tmp_path))
    try:
        app = App(load=False, reduced_motion=True)
    except tk.TclError as e:
        pytest.skip(f"no display to open a window on: {e}")
    try:
        app.withdraw()
        ids = {a.id for a in nav.CATALOGUE}

        def every(w):
            for c in w.winfo_children():
                yield c
                yield from every(c)

        suggestions = set(app.places["chat"].SUGGESTIONS)
        for place in app.places.values():
            for b in (w for w in every(place) if isinstance(w, ttk.Button)):
                text = b.cget("text")
                action = actions.SUGGESTION if text in suggestions else actions.BUTTONS.get(text)
                assert action in ids or text in actions.WITHIN, (
                    f"'{text}' maps to no catalogue action"
                )
        assert set(actions.BUTTONS.values()) <= ids and set(actions.CONTROL) <= ids
        reached = set(actions.BUTTONS.values()) | set(actions.CONTROL) | set(actions.OPENS)
        unreached = ids - reached - {"project.measure", "ask.open"}
        assert not unreached, unreached
        for action, place in actions.OPENS.items():
            assert action in ids and place in app.places
        assert {actions.place_of(a) for a in ids} <= set(app.places)
    finally:
        app.destroy()


def test_a_request_reaches_its_action_with_the_values_it_gives():
    nav_ = N.route("score the November file as at 30 November 2026 and put 15 in the trial")
    assert nav_.route.action == "cycle.run"
    assert nav_.route.slots == {"date": "2026-11-30", "number": "15"}, "and nothing else filled"
    assert not nav_.route.executed


def test_a_request_no_action_fits_is_declined_with_the_nearest_actions():
    nav_ = N.route("post the list in the team's chat")
    assert nav_.route.action is None
    assert len(nav_.nearest) == 3 and all(a in nav.BY_ID for a in nav_.nearest)


def test_a_reply_from_claude_that_calls_no_tool_is_a_decline():
    nav_ = N.route_with_claude("open the thing from last week", client=Stub())
    assert nav_.route.action is None and nav_.by == "claude"
    assert nav_.nearest, "a decline names the nearest actions -- never a guess"


def test_a_tool_call_outside_the_catalogue_is_refused():
    unknown = N.route_with_claude("delete the last cycle", client=Stub(call=("delete_cycle", {})))
    assert unknown.route.action is None and "delete_cycle" in unknown.why
    stray = N.route_with_claude(
        "score as of the first of March",
        client=Stub(call=("cycle_as_of", {"date": "2026-03-01", "folder": "x"})),
    )
    assert stray.route.action is None and "folder" in stray.why, (
        "an argument its schema lacks is refused and named"
    )
    fits = N.route_with_claude(
        "score as of the first of March", client=Stub(call=("cycle_as_of", {"date": "2026-03-01"}))
    )
    assert fits.route.action == "cycle.as_of" and fits.route.slots == {"date": "2026-03-01"}


def test_nothing_but_the_request_the_catalogue_and_file_names_is_sent():
    stub = Stub()
    state = {
        "export": "D:/finance/2026/receivables_q3.xlsx",
        "store": "C:/Users/team/Shironeko store",
        "tab": "cycle",
    }
    N.route_with_claude("use the export again", state, client=stub)
    sent = stub.sent[0]
    assert set(sent) == {"model", "max_tokens", "system", "tools", "tool_choice", "messages"}
    assert [t["name"] for t in sent["tools"]] == [a.id.replace(".", "_") for a in nav.CATALOGUE]
    content = sent["messages"][0]["content"]
    assert len(sent["messages"]) == 1 and "receivables_q3.xlsx" in content
    assert "finance" not in content and "Users" not in content and "D:/" not in content


def test_the_navigator_is_measured_on_the_sets_written_before_it(chat_register):
    """Its figures are navigation.measure over DEVELOPMENT and SEALED, and the sealed digest is
    the design's (R-28)."""
    n = chat_register["navigator"]
    adopted = float(n["gate"]["adopted"])
    dev = nav.measure(
        [N.route(r.text, threshold=adopted).route for r in nav.DEVELOPMENT], nav.DEVELOPMENT
    )
    assert n["development"] == {k: v for k, v in dev.items() if not isinstance(v, dict)}
    assert n["sealed_sha256"] == nav.sealed_digest() and n["measured"] is True
    stage = _stage()
    assert (
        n["sealed"]["requests"] == len(nav.SEALED)
        and tuple(n["gate"]["measures"]) == stage.NAV_MEASURES
    )


def test_nothing_the_sealed_requests_say_is_worse_is_adopted():
    """A setting better on development and worse on any sealed measure is not adopted (R-28)."""
    stage = _stage()
    measures = stage.NAV_MEASURES
    dev = {
        0.34: dict.fromkeys(measures, 0.9),
        0.40: {**dict.fromkeys(measures, 0.9), "fully_correct": 0.95},
    }
    sealed = {
        0.34: dict.fromkeys(measures, 0.8),
        0.40: {**dict.fromkeys(measures, 0.8), "safe": 0.7},
    }
    g = stage.gate(dev, lambda t: sealed[t], measures, 0.34)
    assert g["chosen"] == 0.40 and g["adopted"] == 0.34 and "safe" in g["adopted_because"]
    sealed[0.40] = {**dict.fromkeys(measures, 0.8), "fully_correct": 0.85}
    assert stage.gate(dev, lambda t: sealed[t], measures, 0.34)["adopted"] == 0.40


def test_the_navigator_never_runs_or_writes(monkeypatch):
    """Over every request in both sets and every catalogue action, nothing that writes is called,
    and no route is marked executed (FL-22)."""
    import shironeko.cycle as cycle
    import shironeko.data.ledger_adapter as adapter
    import shironeko.gui.model as model

    def refuse(*_a, **_k):
        raise AssertionError("the navigator ran something that writes")

    monkeypatch.setattr(cycle, "run_cycle", refuse)
    monkeypatch.setattr(adapter, "write_mapping_template", refuse)
    monkeypatch.setattr(model, "log_contact", refuse)
    for r in (*nav.DEVELOPMENT, *nav.SEALED):
        assert not N.route(r.text).route.executed
    for a in nav.CATALOGUE:
        for ex in N.EXAMPLES.get(a.id, ()):
            assert not N.route(ex).route.executed


def test_no_sealed_request_is_a_catalogue_example_reworded():
    """Every example shares less than half its content words with every sealed request (FL-23)."""
    worst = max(
        nav.overlap(ex, r.text) for exs in N.EXAMPLES.values() for ex in exs for r in nav.SEALED
    )
    assert worst < 0.5, worst


def test_a_path_in_a_request_is_cut_to_its_file_name_before_sending():
    stub = Stub()
    N.route_with_claude(
        "point it at D:/finance/2026/receivables_q3.xlsx please",
        {"export": "D:/finance/2026/receivables_q3.xlsx"},
        client=stub,
    )
    content = stub.sent[0]["messages"][0]["content"]
    assert "receivables_q3.xlsx" in content and "finance" not in content and "2026/" not in content
    assert (
        N.cut_paths(r"C:\Users\team\exports\ar.csv and ./data/x.parquet") == "ar.csv and x.parquet"
    )


def test_the_navigator_has_not_changed_since_its_sealed_reading(chat_register):
    """navigate.py's fingerprint when the sealed set was read equals the file's fingerprint now: a
    change after the reading is a new round (FL-49)."""
    text = (
        (PROJECT_ROOT / "src" / "shironeko" / "assistant" / "navigate.py")
        .read_bytes()
        .replace(b"\r\n", b"\n")
    )
    assert chat_register["navigator"]["fingerprint"] == hashlib.sha256(text).hexdigest()
