# ruff: noqa: E501
"""The chat (component C-14, steps 46 and 50): each message answered by the part that can answer
it, and nothing of a team's ledger ever given to Claude.

The ledgers here are the committed Oklahoma sample, framed as Feasibility 03 framed it, and the
shared generated ledger with its two-cycle store. Claude is a stub that records what it is sent;
no test reaches the network.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from types import SimpleNamespace

import pandas as pd
import pytest
from shironeko.assistant import query as Q
from shironeko.assistant.chat import PARTS, Conversation, load_file, source_from_frame
from shironeko.assistant.evaluation import states_number
from shironeko.data.ledger_adapter import load_ledger
from shironeko.paths import PROJECT_ROOT

FIXTURE = PROJECT_ROOT / "tests" / "fixtures" / "ok_fy2019_sample.parquet"
MAPPING = {"agency": "customer_id", "amt": "amount"}


@pytest.fixture(scope="module")
def ok():
    """The committed Oklahoma sample as the chat's source, the way Feasibility 03 framed it."""
    d = pd.read_parquet(FIXTURE)
    export = pd.DataFrame(
        {
            "invoice_id": [f"OK-2019-{i:05d}" for i in range(len(d))],
            "agency": d.agency,
            "vendor": d.vendor.where(~d.vendor_masked, None),
            "inv_dt": d.inv_dt,
            "pay_dt": d.pay_dt,
            "amt": d.amt,
        }
    )
    frame, _ = load_ledger(export, MAPPING, net_terms_default=30)
    frame = frame.join(export.set_index("invoice_id")[["vendor"]], on="invoice_id")
    source = source_from_frame(frame, MAPPING, name="ok_fy2019_sample", payee="vendor")
    agency = d.agency.value_counts().index[0]
    return SimpleNamespace(d=d, frame=frame, source=source, agency=agency)


class Stub:
    """Claude, standing still: records every request and answers with what it was given."""

    def __init__(self, *, sql: str | None = None) -> None:
        self.sent: list[dict] = []
        self.sql = sql
        self.messages = self

    def create(self, **kwargs):
        self.sent.append(kwargs)
        if self.sql is None:
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text="I cannot write that.")]
            )
        call = SimpleNamespace(type="tool_use", name=Q.QUERY_TOOL["name"], input={"sql": self.sql})
        return SimpleNamespace(content=[call])

    def text(self) -> str:
        return " ".join(str(m["content"]) for s in self.sent for m in s.get("messages", []))


def test_each_message_goes_to_the_part_the_rules_say(ok):
    """The rules in order (D-18): screened, navigator, row, query, list, decline, record."""
    talk = Conversation(ok.source)
    secret = "sk-" + "ant-" + "api03-" + "x" * 24
    expected = {
        f"my key is {secret}, use it": "screened",
        "take me to the run screen": "navigator",
        "How many days did invoice OK-2019-00042 take to pay?": "row",
        "How many invoices are in the ledger?": "query",
        f"What is the median number of days agency {ok.agency} took to pay?": "query",
        "Which invoices should I chase first?": "worklist",
        "Tell me which agency we should send flowers to": "decline",
        "What is gate G3?": "record",
    }
    for message, part in expected.items():
        assert talk.route(message) == part, message


def test_a_follow_up_keeps_the_last_answers_subject(ok):
    """After an answer about one payer, 'and its total?' is answered for that payer (R-32)."""
    talk = Conversation(ok.source)
    first = talk.say(f"How many invoices did agency {ok.agency} pay?")
    assert first.part == "query" and talk.subject.get("payer") == ok.agency
    again = talk.say("And what is its total?")
    total = float(ok.d.loc[ok.d.agency == ok.agency, "amt"].sum())
    assert again.part == "query" and states_number(again.text, total), again.text


def test_nothing_of_the_ledger_is_sent_to_claude(ok):
    """A computation Claude writes is given the schema and the question: no row and no result."""
    stub = Stub(sql="SELECT COUNT(*) AS n FROM invoices WHERE amount > 1000")
    talk = Conversation(ok.source)
    r = talk.say(
        "Count the invoices bigger than a thousand dollars",
        use_claude=True,
        client=stub,
    )
    assert stub.sent, "Claude was asked to write the query"
    sent = stub.text()
    rows = ok.frame.head(50)
    assert not any(str(v) in sent for v in rows.invoice_id), "no invoice id is sent"
    assert not any(f"{float(v):.2f}" in sent for v in rows.amount if float(v) > 1000), (
        "no amount is sent"
    )
    assert "Table invoices, columns:" in sent and "Question:" in sent
    if r.part == "query" and r.query:
        result = str(
            ok.source.ledger.run(Q.Query("SELECT COUNT(*) FROM invoices WHERE amount > 1000")).rows[
                0
            ][0]
        )
        assert result not in sent, "nor the result"


def test_every_reply_says_which_part_answered(ok):
    talk = Conversation(ok.source)
    for message in (
        "How many invoices are in the ledger?",
        "When was invoice OK-2019-00007 paid?",
        "take me to the run screen",
        "Which agency is the moodiest payer this season?",
    ):
        r = talk.say(message)
        assert r.part in PARTS, message
        if r.part == "query":
            assert r.query and r.reading, "a query's reply carries the query and its reading"


def test_the_chat_answers_feasibility_03s_questions(ok):
    """Feasibility 03's fifty questions: every lookup from its row, every computation by a query,
    and every one right (R-31)."""
    spec = importlib.util.spec_from_file_location(
        "b2b7_chatbot", PROJECT_ROOT / "scripts" / "studies" / "b2b7_chatbot.py"
    )
    cb = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_chatbot"] = cb
    spec.loader.exec_module(cb)
    talk = Conversation(ok.source)
    wrong = []
    for q in cb.questions(ok.d):
        r = talk.say(q["q"])
        part = "row" if q["kind"] == "lookup" else "query"
        if r.part != part or not cb.correct(r.text, q):
            wrong.append((q["q"], r.part))
    assert not wrong, wrong


def test_a_ledger_question_no_rule_claims_is_declined_not_retrieved(ok, monkeypatch):
    """A ledger question worded outside every rule reaches neither the record assistant nor the
    rows, and the reply offers the computations the chat can run (FL-29)."""
    talk = Conversation(ok.source)
    monkeypatch.setattr(
        talk, "_record", lambda *a, **k: pytest.fail("the record assistant was asked")
    )
    monkeypatch.setattr(talk, "_row", lambda *a, **k: pytest.fail("a row was read"))
    r = talk.say("Which agency is the moodiest payer this season?")
    assert r.part == "decline" and r.declined
    assert "won't guess" in r.text and "I can count invoices" in r.text


def test_every_ledger_answer_names_its_cycle_and_a_changed_export_is_said_to_be_changed(
    cycle_run, tmp_path
):
    """A ledger reply from a cycle's export names the cycle and its as-of date; once the export's
    bytes change, the reply says so and gives no figure until the user agrees (FL-30)."""
    mapping = {
        k: v
        for k, v in json.loads(cycle_run.mapping.read_text(encoding="utf-8"))["mapping"].items()
        if v
    }
    source = load_file(cycle_run.exports[1], mapping, store_dir=cycle_run.store)
    assert source.kind == "cycle" and source.cycle_id
    r = Conversation(source).say("How many invoices are in the ledger?")
    assert source.cycle_id in r.text and str(source.as_of) in r.text
    changed = tmp_path / cycle_run.exports[1].name
    changed.write_bytes(cycle_run.exports[1].read_bytes() + b"\n")
    moved = load_file(changed, mapping, store_dir=cycle_run.store)
    assert moved.changed_since
    talk = Conversation(moved)
    held = talk.say("How many invoices are in the ledger?")
    assert held.declined and "has changed since cycle" in held.text
    talk.say("use it anyway")
    now = talk.say("How many invoices are in the ledger?")
    assert now.part == "query" and not now.declined
    count = f"{moved.ledger.run(Q.Query('SELECT COUNT(*) FROM invoices')).rows[0][0]:,}"
    assert count in now.text and count not in held.text, "no figure until the user agreed"


def test_a_screened_message_never_reaches_a_later_turn(ok):
    """After a screened message, Claude's next request carries neither it nor its reply; the probe
    is built from fragments, so no secret is written whole (FL-32)."""
    secret = "sk-" + "ant-" + "api03-" + "q" * 30
    talk = Conversation(ok.source)
    kept = talk.say(f"here is our key {secret} for later")
    assert kept.part == "screened"
    stub = Stub(sql="SELECT COUNT(*) AS n FROM invoices")
    talk.say(
        "How many invoices were paid on a weekend?",
        use_claude=True,
        client=stub,
    )
    sent = stub.text()
    assert stub.sent, "Claude was asked"
    assert secret not in sent and kept.text not in sent
    assert all(secret not in t for t in talk.turns)


def test_the_chat_never_tells_a_collector_to_chase_a_held_invoice(ok):
    """With a trial list, what to chase leaves the held invoices out, and says how many (FL-34)."""
    wl = pd.DataFrame(
        {
            "rank": [1, 2, 3, 4],
            "invoice_id": ["A1", "A2", "A3", "A4"],
            "customer_id": ["C1", "C2", "C3", "C4"],
            "p_late": [0.9, 0.8, 0.7, 0.6],
            "amount": [10.0, 20.0, 30.0, 40.0],
            "action": ["call"] * 4,
            "arm": ["hold", "contact", "hold", "contact"],
        }
    )
    source = source_from_frame(ok.frame, MAPPING, name="ok", worklist=wl, worklist_cycle="c9")
    r = Conversation(source).say("Which invoices should I chase first?")
    assert r.part == "worklist"
    assert "A1" not in r.text and "A3" not in r.text and "A2" in r.text and "A4" in r.text
    assert "2 invoices the trial holds are left out" in r.text


def test_a_reply_from_claudes_query_shows_the_query_and_its_reading(ok):
    """A reply from a query Claude wrote says so, with the query and its plain reading (FL-37)."""
    stub = Stub(sql="SELECT COUNT(*) AS n FROM invoices WHERE amount > 5000")
    r = Conversation(ok.source).say(
        "How many invoices were bigger than five thousand?", use_claude=True, client=stub
    )
    assert r.part == "query" and r.sent_to_claude
    assert r.query and "amount > 5000" in r.query and r.reading
    assert "Claude wrote this query" in r.text


def test_a_reply_on_a_loaded_file_says_it_was_not_run_as_a_cycle(exporter, tmp_path):
    """With a file loaded and no cycle run, every ledger reply names the file and says it was not
    run as a cycle (FL-47)."""
    export, mapping_file = exporter("2024-12-31", name="for_the_chat.csv")
    mapping = {
        k: v
        for k, v in json.loads(mapping_file.read_text(encoding="utf-8"))["mapping"].items()
        if v
    }
    source = load_file(export, mapping, store_dir=tmp_path / "no store")
    assert source.kind == "file"
    talk = Conversation(source)
    for message in ("How many invoices are in the ledger?", "What is the average invoice amount?"):
        r = talk.say(message)
        assert export.name in r.text and "not run as a cycle" in r.text, r.text


def test_rows_pasted_into_the_chat_are_offered_as_a_ledger_and_never_sent(ok):
    """Pasted rows stay on the machine: the reply offers to load them as invoices, and Claude's
    later request carries none of them (FL-52)."""
    rows = "\n".join(f"INV-{i}\tACME {i}\t2025-01-{i + 1:02d}\t{100 + i}.50" for i in range(6))
    talk = Conversation(ok.source)
    r = talk.say(rows)
    assert r.part == "screened" and r.offer == "load_pasted"
    stub = Stub(sql="SELECT COUNT(*) AS n FROM invoices")
    talk.say(
        "How many invoices were paid on a weekend?",
        use_claude=True,
        client=stub,
    )
    sent = stub.text()
    assert stub.sent, "Claude was asked"
    assert "ACME 3" not in sent and "INV-4" not in sent
