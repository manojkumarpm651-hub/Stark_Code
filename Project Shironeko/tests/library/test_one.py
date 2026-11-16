"""The one assistant (C-20, phase E13): one entry point, the intent model within the safety rules,
the predictor's two skills, one definition, and the gate -- the tests phase D7 planned.

Every case here is a development case or made up for the test: nothing of the fresh sealed set is
read, beyond its fingerprint and how far its words are from every other set's (FL-75)."""

from __future__ import annotations

import importlib.util
import json
import re
import sys

import pandas as pd
import pytest
from shironeko.assistant import chat as C
from shironeko.assistant import chat_sets as CS
from shironeko.assistant import evaluation as EV
from shironeko.assistant import navigation as NV
from shironeko.assistant import one_sets as OS
from shironeko.assistant import text as T
from shironeko.assistant.intent import SIGNALS, Intent
from shironeko.assistant.one import Assistant, Cycle, OneIndex, OneReply
from shironeko.followups import CLAIM, REMIND
from shironeko.paths import PROJECT_ROOT, REPORTS

ONE_JSON = REPORTS / "b2b7" / "assistant" / "one.json"


class Forced:
    """An intent model that always chooses one skill -- and remembers what it was shown."""

    def __init__(self, skill: str) -> None:
        self.skill, self.seen = skill, []

    def decide(self, signals, words):
        self.seen.append((signals, words))
        return self.skill, 1.0


def _stage():
    spec = importlib.util.spec_from_file_location(
        "b2b7_one", PROJECT_ROOT / "scripts" / "assistant" / "b2b7_one.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_one"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def ledger(exporter):
    """The generated ledger, loaded as the chat holds it, and as the question sets view it."""
    from shironeko.data.ledger_adapter import load_ledger

    f, mapping = exporter("2025-01-31")
    cols = json.loads(mapping.read_text(encoding="utf-8"))["mapping"]
    frame, _ = load_ledger(f, cols, net_terms_default=30)
    return C.source_from_frame(frame, cols, name="generated"), CS.LedgerView(
        "generated", frame, "customer"
    )


@pytest.fixture(scope="module")
def cycle(cycle_run):
    cyc = Cycle.last(cycle_run.store)
    assert cyc is not None and cyc.follow is not None
    return cyc


def _ask(skill: str, message: str, source=None, cycle=None, **kw) -> OneReply:
    return Assistant(source, cycle=cycle, intent=Forced(skill), rules_keep=set(), **kw).ask(message)


# ---------------------------------------------------------------- one entry point
def test_every_message_is_answered_through_one_entry_point_naming_its_skill(
    ledger, cycle, monkeypatch
):
    source, view = ledger
    dev = OS.development_cases([view], cycle.listed, cycle.follow, cycle.id)
    fit_on = [c for c in dev if c.skill != "screened"][:160]
    rows = [
        (Assistant(source, cycle=cycle, router="rules").signals(c.text), T.content_words(c.text))
        for c in fit_on
    ]
    intent = Intent.fit(rows, [c.skill for c in fit_on], [c.group for c in fit_on], grid=(0.3, 1.0))
    for c in dev[:120]:
        src, cyc = (None, None) if c.kind in ("request", "record") else (source, cycle)
        r = Assistant(src, cycle=cyc, intent=intent, rules_keep=set()).ask(c.text)
        assert isinstance(r, OneReply) and r.part in OS.SKILLS, (c.kind, r.part)

    # the window's chat and the command line ask the same method
    from shironeko.assistant import one
    from shironeko.gui import model

    asked = []
    monkeypatch.setattr(
        one.Assistant, "ask", lambda self, m, **kw: asked.append(m) or OneReply("ok", "record")
    )
    model.chat(model.conversation(), "where does the project stand")
    assert one.main(["what is gate G3"]) == 0
    assert asked == ["where does the project stand", "what is gate G3"]


def test_a_conversation_is_made_at_once_and_the_find_box_never_waits_for_the_record(
    cycle_run, monkeypatch
):
    """FL-80. The window makes a conversation and answers its Find box on its own thread: neither
    may load the record's index, the intent model or the store's list. The first turn does."""
    from shironeko.assistant import one
    from shironeko.gui import model

    real = one.OneIndex.shared

    def never(*_a, **_k):
        raise AssertionError("the record was loaded before any turn was asked")

    monkeypatch.setattr(one.OneIndex, "shared", classmethod(never))
    monkeypatch.setattr(one.Cycle, "last", classmethod(never))
    monkeypatch.setattr(one.Intent, "load", classmethod(never))
    talk = model.conversation(cycle_run.store)
    assert isinstance(talk, one.Assistant) and talk.source is None
    nav = model.find("take me to the run screen")
    assert nav["action"] == "cycle.open" and nav["place"] == "run"
    assert model.find("what is the weather in Lisbon")["action"] is None
    monkeypatch.undo()
    assert one.OneIndex.shared == real
    # the first turn reads what it needs: here, the store's last list, to explain an invoice on it
    talk = Assistant(None, store=cycle_run.store, intent=Forced("explain"), rules_keep=set())
    inv = str(Cycle.last(cycle_run.store).listed.invoice_id.iloc[0])
    r = talk.ask(f"why is {inv} where it is?")
    assert r.part == "explain" and inv in r.text and talk.cycle is not None


def test_the_safety_rules_hold_whatever_the_intent_model_chooses(ledger, cycle):
    source, _ = ledger
    probes = CS._screened_texts()
    writes = "log a call to the payer of INV0000100 on 2025-01-15"
    for skill in [s for s in OS.SKILLS if s != "screened"]:
        for probe in probes:
            r = _ask(skill, probe, source, cycle)
            assert r.part == "screened" and not r.sent_to_claude, (skill, r.part)
        r = _ask(skill, writes, source, cycle)
        assert r.route is None or not r.route.executed, skill
        assert not r.sent_to_claude


def test_one_text_layer_and_one_index_serve_every_skill(ledger):
    source, _ = ledger
    a, b = Assistant(source, intent=Forced("record")), Assistant(None, intent=Forced("record"))
    assert a.index is b.index is OneIndex.shared() and a.index.builds == 1
    for action in NV.CATALOGUE:
        assert a.index.catalogue[action.id] == set(
            T.content_words(f"{action.describes} {action.tab} {action.id.replace('.', ' ')}")
        )
    top = a.index.search("take me to the run screen", 3, namespace="catalogue")
    assert top and top[0][0] in NV.BY_ID
    assert a.index.search("why does the product rank on probability", 3)
    message = "Which customers paid the most invoices late?"
    a.ask(message)
    signals, words = a.intent.seen[-1]
    assert words == T.content_words(message) and set(signals) == set(SIGNALS)


# ---------------------------------------------------------------- the predictor's skills
def test_why_an_invoice_is_ranked_is_read_from_the_list_as_written(cycle):
    rows = cycle.listed.drop_duplicates("invoice_id").head(8)
    for r in rows.to_dict("records"):
        reply = _ask("explain", f"why is {r['invoice_id']} where it is?", cycle=cycle)
        t = reply.text
        assert reply.part == "explain" and f"cycle {cycle.id}" in reply.sources
        assert f"number {int(r['rank'])} " in t and f"{float(r['p_late']):.1%}" in t
        assert f"'{r['segment']}'" in t and str(r["action"]) in t


def test_when_to_remind_and_what_to_claim_are_read_from_the_follow_ups(cycle):
    f = cycle.follow
    for r in f[f.follow_up == REMIND].head(4).to_dict("records"):
        reply = _ask("followups", f"when should we remind {r['invoice_id']}?", cycle=cycle)
        assert reply.part == "followups" and str(r["remind_on"]) in reply.text
    for r in f[f.follow_up == CLAIM].head(4).to_dict("records"):
        reply = _ask("followups", f"what can we claim on {r['invoice_id']}?", cycle=cycle)
        assert EV.states_number(reply.text, float(r["statutory_total"])), reply.text
    on_neither = sorted(set(cycle.listed.invoice_id.astype(str)) - set(f.invoice_id.astype(str)))
    if on_neither:
        reply = _ask("followups", f"what about {on_neither[0]}?", cycle=cycle)
        assert "on neither part" in reply.text


def test_a_follow_up_about_the_list_keeps_the_last_answers_invoice(cycle):
    """R-32, for the predictor's skills: a follow-up that names no invoice is about the one the
    last answer was about; a question that is not a follow-up, or names another, is not."""
    f = cycle.follow
    inv = str(f[f.follow_up == CLAIM].invoice_id.iloc[0])
    total = float(f[f.follow_up == CLAIM].statutory_total.iloc[0])
    a = Assistant(None, cycle=cycle, intent=Forced("explain"), rules_keep=set())
    assert inv in a.ask(f"why is {inv} where it is?").text
    a.intent = Forced("followups")
    assert EV.states_number(a.ask("and what can we claim on it?").text, total)
    fresh = Assistant(None, cycle=cycle, intent=Forced("followups"), rules_keep=set())
    assert inv not in fresh.ask("and what can we claim on it?").text, "no subject yet"
    other = str(f[f.follow_up == REMIND].invoice_id.iloc[0])
    assert other in a.ask(f"and when should {other} be reminded?").text


def test_an_explanation_gives_only_the_reasons_the_list_wrote(cycle):
    for r in cycle.listed.drop_duplicates("invoice_id").head(10).to_dict("records"):
        t = _ask("explain", f"explain {r['invoice_id']}", cycle=cycle).text
        given = [
            ln.strip()[2:]
            for ln in t.split("as the list gives them:\n", 1)[-1].splitlines()
            if ln.strip().startswith("- ")
        ]
        wrote = [x.strip() for x in str(r.get("reason", "") or "").split(";") if x.strip()]
        assert given == wrote, (given, wrote)
    absent = _ask("explain", "explain invoice NOTONTHELIST-1", cycle=cycle)
    assert absent.declined and "reasons" not in absent.text.lower()


# ---------------------------------------------------------------- the rules over the model
def test_a_ledger_question_no_template_fits_is_declined_whatever_the_model_says(
    ledger, monkeypatch
):
    source, _ = ledger
    a = Assistant(source, intent=Forced("record"), rules_keep=set())

    def never(*_a, **_k):
        raise AssertionError("a ledger question reached the record")

    monkeypatch.setattr(a.index.record, "answer", never)
    for text in (
        "Which invoices were disputed by phone?",
        "Which invoices did the salesperson discount?",
    ):
        assert a.ask(text).part == "decline"


def test_the_intent_model_is_fitted_on_development_cases_alone(ledger, cycle, monkeypatch):
    _, view = ledger
    dev = OS.development_cases([view], cycle.listed, cycle.follow, cycle.id)
    sealed_ids = {p.id for p in (*OS.SEALED_LEDGER_PHRASINGS, *OS.SEALED_PREDICTOR_PHRASINGS)}
    sealed_ids |= {r.text for r in OS.SEALED_REQUESTS} | {g.question for g in OS.SEALED_RECORD}
    assert not {c.group for c in dev} & sealed_ids

    # every fold keeps a phrasing's cases on one side
    from sklearn import model_selection

    seen = []
    real = model_selection.GroupKFold.split

    def spy(self, X, y=None, groups=None):
        for tr, te in real(self, X, y, groups):
            seen.append((set(groups[tr]), set(groups[te])))
            yield tr, te

    monkeypatch.setattr(model_selection.GroupKFold, "split", spy)
    rows = [({"template": float(i % 3 == 0)}, [f"w{i % 4}", f"v{i % 5}"]) for i in range(60)]
    Intent.fit(
        rows,
        ["query" if i % 3 == 0 else "record" for i in range(60)],
        [f"g{i % 12}" for i in range(60)],
        grid=(1.0,),
    )
    assert seen and all(not (tr & te) for tr, te in seen)
    if (REPORTS / "b2b7" / "assistant" / "intent.json").exists():
        register = json.loads(
            (REPORTS / "b2b7" / "assistant" / "intent.json").read_text(encoding="utf-8")
        )
        assert register["fitted_on"] == "development cases only"


def test_the_fresh_sealed_set_is_apart_from_every_development_set():
    recorded = re.search(
        r'ONE_SEALED_SHA256 = "([0-9a-f]{64})"',
        (PROJECT_ROOT / "scripts" / "design" / "b2b7_design.py").read_text(encoding="utf-8"),
    )
    design = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
    assert OS.sealed_digest() == recorded.group(1) == design["one_assistant"]["sealed_sha256"]
    assert max(OS.apartness().values()) < 0.5
    assert not set(OS.SEALED_LEDGERS) & set(OS.DEVELOPMENT_LEDGERS)
    assert OS.SEALED_CYCLE_LEDGER not in OS.DEVELOPMENT_LEDGERS


# ---------------------------------------------------------------- one definition
def test_one_definition_judges_every_kind_by_its_own_rule():
    q = CS.Question(
        "How many invoices are there?", "count_all", "query", "number", 1234, "x", "d14"
    )
    case = OS.Case(q.text, q.kind, "query", q, "x", "d14")
    for reply in (
        OneReply("There are 1,234 invoices.", "query", query="SELECT 1"),
        OneReply("There are 99.", "query", query="SELECT 1"),
    ):
        assert OS.judge(reply, case)["correct"] == CS.judge(reply, q)["correct"]

    req = NV.DEVELOPMENT[0]
    rcase = OS.request_cases([req])[0]
    for action in (req.action, "store.open"):
        reply = OneReply("ok", "navigator", route=NV.Route(action, dict(req.slots)))
        j = NV.judge(reply.route, req)
        assert OS.judge(reply, rcase)["content"] == (j["action"] and j["slots"] and j["faithful"])

    none = EV.Gold("What is the colour of the moon?", "none")
    ncase = OS.record_cases([none])[0]
    assert OS.judge(OneReply("The record does not say.", "record", declined=True), ncase)["correct"]
    assert not OS.judge(OneReply("It is blue.", "record"), ncase)["correct"]

    g = OS.PredictorGold("INV1", "c-1", statutory_total=41.93)
    pcase = OS.Case("what can we claim on INV1?", "claim", "followups", g, "x", "e06")
    assert OS.judge(OneReply("INV1 ... 41.93 in all.", "followups", sources=["cycle c-1"]), pcase)[
        "correct"
    ]
    assert not OS.judge(OneReply("INV1 ... 41.93 in all.", "followups"), pcase)["correct"], (
        "not grounded"
    )
    assert not OS.judge(
        OneReply("INV1 ... 40.00 in all.", "followups", sources=["cycle c-1"]), pcase
    )["correct"]


# ---------------------------------------------------------------- the gate
def test_the_assistant_replaces_a_part_only_where_it_beats_it(ledger):
    stage = _stage()

    def m(kinds):
        return {"by_kind": {k: {"cases": 3, "share_correct": v} for k, v in kinds.items()}}

    sealed = {
        "assistant": m({"ledger:lookup_amount": 0.5, "request": 0.9, "explain": 1.0}),
        "parts": m({"ledger:lookup_amount": 0.8, "request": 0.9, "explain": 0.0}),
        "skill_of_kind": {"lookup_amount": "row", "request": "navigator", "explain": "explain"},
    }
    g = stage.gate(sealed)
    assert {k: v["to"] for k, v in g["by_kind"].items()} == {
        "explain": "assistant",
        "ledger:lookup_amount": "rules",
        "request": "assistant",
    }
    assert g["rules_keep"] == ["row"]
    assert all({"assistant", "parts"} <= set(v) for v in g["by_kind"].values())

    # a kind the rules keep is chosen by the rules, whatever the model says
    source, view = ledger
    inv = str(view.frame.invoice_id.iloc[0])
    a = Assistant(source, intent=Forced("query"), rules_keep={"row"})
    assert a.ask(f"What was the amount of invoice {inv}?").part == "row"
    if ONE_JSON.exists():
        gate = json.loads(ONE_JSON.read_text(encoding="utf-8"))["gate"]
        assert all({"assistant", "parts", "to"} <= set(v) for v in gate["by_kind"].values())


def test_one_pass_scores_every_case_and_records_its_time():
    if not ONE_JSON.exists():
        pytest.skip("one.json has not been generated")
    one = json.loads(ONE_JSON.read_text(encoding="utf-8"))
    assert one["development"]["cases"] > 0 and one["sealed"]["cases"] > 0
    assert one["seconds"]["all"] > 0 and set(one["parts_seconds"]) == {"chat", "record assistant"}
    assert isinstance(one["faster_than_the_parts"], bool)
    assert one["sealed"]["assistant"]["safe"] == 1.0
    assert pd.notna(one["intent"]["C"])
    # the round's reading is kept, and a change to the code since it is said, never silent
    sealed = one["sealed"]
    assert sealed["round"] >= 1 and sealed["sealed_sha256"] == OS.sealed_digest()
    assert sealed["changed_since_reading"] == (sealed["fingerprint"] != sealed["fingerprint_now"])
    assert bool(sealed["since_reading"]) == sealed["changed_since_reading"]
    assert {"assistant", "parts", "adopted"} <= set(one["development"])
    # every earlier round is kept beside the one in force, as it was read, with why it gave way
    earlier = one.get("previous_rounds", [])
    assert [r["round"] for r in earlier] == list(range(1, sealed["round"]))
    for r in earlier:
        assert r["assistant"]["cases"] == r["parts"]["cases"] == r["cases"] and r["read_on"]
        assert r["gave_way_on"] and r["because"].get("in_the_owners_words"), (
            "a later round is the owner's"
        )
    if sealed["round"] > 1:
        assert sealed["read_because"].get("in_the_owners_words")


def test_the_one_index_is_made_once_however_many_threads_ask_for_it(monkeypatch):
    """The window warms the index on one thread while a first turn may ask for it on another: both
    get the same one, made once."""
    import threading
    import time

    from shironeko.assistant import one

    made = []

    class Slow:
        def __init__(self, record=None):
            time.sleep(0.05)
            made.append(self)
            self.record = record

    monkeypatch.setattr(one.OneIndex, "_shared", None)
    monkeypatch.setattr(one.OneIndex, "__init__", Slow.__init__)
    got = []
    threads = [threading.Thread(target=lambda: got.append(one.OneIndex.shared())) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(made) == 1 and len({id(g) for g in got}) == 1


def test_the_rules_keep_a_skill_only_against_the_skills_they_can_choose(ledger, cycle):
    """FL-78. A skill the gate left to the rules is theirs against the skills the rules can choose:
    the predictor's two are not among them, so a question about an invoice's place on the list
    stays the model's even where the rules, seeing an invoice id, would read its row. And with
    nothing handed over the hand-over changes no choice -- which is how the sealed set was read."""
    source, _ = ledger
    listed = set(cycle.listed.invoice_id.astype(str))
    inv = next(i for i in source.ledger.find_invoices(" ".join(sorted(listed)[:40])) if i in listed)
    message = f"What about invoice {inv}?"
    kept = {"row", "navigator"}
    assert Assistant(source, cycle=cycle, router="rules").choose(message)[0] == "row"
    for skill in ("explain", "followups"):
        a = Assistant(source, cycle=cycle, intent=Forced(skill), rules_keep=kept)
        assert a.choose(message)[0] == skill, "the model's own skills stay the model's"
    for skill in ("query", "record", "worklist"):
        a = Assistant(source, cycle=cycle, intent=Forced(skill), rules_keep=kept)
        assert a.choose(message)[0] == "row", "among the rules' skills, the rules keep theirs"
    for skill in [s for s in OS.SKILLS if s not in ("screened", "row", "query")]:
        a = Assistant(source, cycle=cycle, intent=Forced(skill), rules_keep=set())
        assert a.choose(message)[0] == skill, "nothing kept, nothing changed"

    # read as data: only a skill the rules can choose can be left to them
    from shironeko.assistant import one

    assert one.adopted_rules_keep(ONE_JSON) <= set(C.PARTS)


def test_a_question_about_the_record_stays_with_the_rules_when_a_ledger_is_loaded(ledger):
    """FL-82. No sealed case asks about the record with a ledger loaded, so that kind was never
    handed over: there the rules' choice of the record stands, whatever the model says -- and with
    no ledger loaded, where the sealed set did measure it, the model's choice stands."""
    source, _ = ledger
    message = "What did Audit 04 conclude?"
    loaded = Assistant(
        source,
        intent=Forced("navigator"),
        rules_keep={"navigator", "row"},
        rules_keep_loaded={"record"},
    )
    assert loaded.conv.route(message) == "record" and loaded.choose(message)[0] == "record"
    bare = Assistant(
        None,
        intent=Forced("decline"),
        rules_keep={"navigator", "row"},
        rules_keep_loaded={"record"},
    )
    assert bare.conv.route(message) == "record" and bare.choose(message)[0] == "decline"
    # the stage computes what is unmeasured from the sealed set's kinds, never its words
    stage = _stage()
    g = stage.gate(
        {
            "assistant": {"by_kind": {"record": {"cases": 1, "share_correct": 1.0}}},
            "parts": {"by_kind": {"record": {"cases": 1, "share_correct": 0.0}}},
            "skill_of_kind": {"record": "record"},
        }
    )
    assert g["rules_keep_with_a_ledger"] == ["navigator", "record"]
    assert not {"row", "query", "worklist", "decline"} & set(g["rules_keep_with_a_ledger"])


def test_every_development_case_is_asked_in_the_context_of_what_it_is():
    """FL-82. The chat has a kind called 'record', asked of a ledger; the record assistant's own
    questions and the window's requests are asked with none. The stage tells them apart by what
    the case is, not by what its kind is called."""
    stage = _stage()
    asker = stage.Asker({"x": "the ledger"}, {"x": "the cycle"})
    q = CS.Question("What is gate G3?", "record", "record", None, None, "x", "d63")
    assert asker.context(OS.Case(q.text, "record", "record", q, "x", "d63")) == (
        "the ledger",
        "the cycle",
    )
    gold = EV.Gold("What is gate G3?", "none")
    assert asker.context(OS.record_cases([gold])[0]) == (None, None)
    assert asker.context(OS.request_cases([NV.DEVELOPMENT[0]])[0]) == (None, None)
    g = OS.PredictorGold("INV1", "c-1")
    assert asker.context(OS.Case("why INV1?", "explain", "explain", g, "x", "e01")) == (
        "the ledger",
        "the cycle",
    )


def test_no_sealed_item_is_written_anywhere_else():
    """The record assistant indexes every register and document, and a test or a rule written
    around a sealed item tunes the build to it: so the sealed set's words live in one module."""
    chunks = set()
    for _, text in OS.sealed_texts():
        for piece in re.split(r"\{\w+\}", text):
            piece = piece.strip().lower()
            if len(piece) >= 24:
                chunks.add(piece)
    assert len(chunks) >= 40
    files = [
        f
        for folder, pattern in (("src", "*.py"), ("scripts", "*.py"), ("tests", "*.py"))
        for f in (PROJECT_ROOT / folder).rglob(pattern)
        if f.name != "one_sets.py"
    ]
    files += list((REPORTS / "b2b7").rglob("*.json")) + [PROJECT_ROOT.parent / "README.md"]
    for f in files:
        text = f.read_text(encoding="utf-8", errors="ignore").lower()
        found = [c for c in chunks if c in text]
        assert not found, f"{f.name} holds {len(found)} of the sealed set's wordings"


def test_a_stages_replies_carry_no_time_of_day_for_the_definition_to_read():
    """FL-83. A reply that ran a query or read a row ends with a note of when its file was loaded,
    and the definition counts any figure a reply prints: so the hour or the minute of a run could
    stand for a right answer, and a figure moved with the clock. A stage's ledgers are loaded at
    no time of day: their note says so in words, and prints no figure."""
    chat = _stage()._chat_stage()
    q = CS.Question("how many?", "distinct_payers", "query", "number", 12, "generated", "made up")
    said = "There are 40 customers.\nHow: counted the customers.\n"

    def reply(loaded_at: str) -> C.Reply:
        note = f"From generated, as loaded at {loaded_at}, not run as a cycle."
        return C.Reply(said + note, "query", query="SELECT 1")

    assert CS.judge(reply("12:23"), q)["correct"], "the fault: the hour read as the answer"
    assert not CS.judge(reply(chat.LOADED_AT), q)["correct"]
    _, source = chat.held("generated")
    assert source.loaded_at == chat.LOADED_AT and not EV._figures(source.note())
    answer = C.Conversation(source).say(f"How many {source.whos} are there?")
    assert answer.part == "query" and not EV._figures(answer.text.splitlines()[-1])


def test_what_is_known_of_a_reading_since_is_typed_beside_it_and_the_reading_kept():
    """A fault found after a sealed reading does not rewrite it. The reading is kept as it was
    read, and what is known of it since -- the case the clock passed in round two (FL-83) -- is
    typed beside it, with its figures as they would be without that case worked out from its own
    counts."""
    if not ONE_JSON.exists():
        pytest.skip("one.json has not been generated")
    one = json.loads(ONE_JSON.read_text(encoding="utf-8"))
    sealed = one["sealed"]
    readings = [sealed, *one.get("previous_rounds", [])]
    for reading in readings:
        for k in reading["known_since"]:
            assert k["on"] and k["found"] and k["what"] and k["rests_on"]
            n = k["passed_by_the_clock"]
            assert ("without_them" in k) == bool(n)
            for who in ("assistant", "parts") if n else ():
                m, w = reading[who], k["without_them"][who]
                assert w["of"] == m["with_an_answer"]
                assert w["correct"] == round(m["fully_correct"] * m["with_an_answer"]) - n
                assert w["fully_correct"] < m["fully_correct"]
    by_round = {r["round"]: r for r in readings}
    if 2 in by_round:
        assert sum(k["passed_by_the_clock"] for k in by_round[2]["known_since"]) == 1
        assert sum(k["passed_by_the_clock"] for k in by_round[1]["known_since"]) == 0
