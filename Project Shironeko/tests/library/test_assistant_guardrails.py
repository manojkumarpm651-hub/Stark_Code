"""The assistant's guardrails (step 31): what is never sent, what is checked when answers return.

Claude is replaced by a stand-in client that records every request and returns what it is told
to, so each test can assert exactly what would have left the machine -- here, usually, nothing.
Anything shaped like a secret is built from pieces, so no file in the repository holds one whole.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from shironeko.assistant import guardrails, rag
from shironeko.assistant.corpus import Passage
from shironeko.assistant.guardrails import (
    MAX_QUESTION_CHARS,
    citation_holds,
    figures,
    screen,
    ungrounded_figures,
    within_context,
)
from shironeko.assistant.retrieval import Settings

KEY = "sk-" + "ant-" + "api03-" + "x" * 32
SECRETS = {
    "an Anthropic API key": f"my key is {KEY}",
    "an API key or secret token": "token " + "sk" + "_live_" + "a1" * 12,
    "an AWS access key": "AKIA" + "ABCDEFGHIJKLMNOP",
    "a GitHub token": "gh" + "p_" + "a" * 36,
    "a private key": "-----BEGIN RSA " + "PRIVATE KEY-----\nMIIE...",
    "a bearer token": "Bear" + "er " + "abc.def-ghi_" * 3,
    "a JSON web token": "ey" + "Jhbgcioi12345678.eyJzdWIiOi12345678.abcdefghijklmnop",
    "a password": "pass" + "word: hunter22",
    "an email address": "someone" + "@" + "example.com",
    "an IBAN": "GB82 " + "WEST 1234 5698 7654 32",
    "a long account or card number": " ".join(["4111"] * 4),
}


def _passages() -> list[Passage]:
    texts = {
        "FL-8": "FL-8 putting the largest invoices first contradicts ranking by probability",
        "D-2": "D-2 the product ranks on probability because the case is collector time",
        "trial": "the trial needs at least 3 cycles; 11 to rule out the pessimistic effect",
        "control": "the trial assumes a late share of 0.489 for invoices in the hold arm",
    }
    return [
        Passage(f"x#{i}", f"docs/x{i}.docx", "document", k, v, ())
        for i, (k, v) in enumerate(texts.items())
    ]


class StandIn:
    """A client shaped like anthropic.Anthropic: records each request and answers ``text``, citing
    each quote at the first document sent that holds it -- as the API numbers documents, by their
    place in the request -- or, for a quote no document holds, at the first."""

    def __init__(self, text: str = "", *quotes: str):
        self.requests: list[dict] = []
        self.text, self.quotes = text, quotes
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        docs = [
            b["source"]["data"] for b in kwargs["messages"][0]["content"] if b["type"] == "document"
        ]
        cites = [
            SimpleNamespace(
                type="char_location",
                document_index=next((n for n, d in enumerate(docs) if q in d), 0),
                cited_text=q,
            )
            for q in self.quotes
        ]
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=self.text, citations=cites or None)],
            stop_reason="end_turn",
            stop_details=None,
            model=rag.MODEL,
            usage=SimpleNamespace(input_tokens=1200, output_tokens=40),
        )


# ------------------------------------------------------------------ the screen
@pytest.mark.parametrize("what", sorted(SECRETS))
def test_a_question_carrying_a_secret_is_screened_and_the_secret_removed(what):
    s = screen(f"How many cycles does the trial need? {SECRETS[what]}")
    assert not s.sent and any(what in r for r in s.reasons), s.reasons
    assert SECRETS[what] not in s.redacted and f"[{what} removed]" in s.redacted


@pytest.mark.parametrize(
    "question",
    [
        "What does FL-8 say?",
        "Why does the product rank on probability rather than expected late value?",
        "Is the AUC 0.811 on payers it has seen before?",
        "Above 293,542 invoices a year, does the collector-time case pay?",
        "What happened on 2026-10-23, and in FY2008-FY2027?",
        "What do R-15, D-2 and B2B-7 mean?",
    ],
)
def test_an_ordinary_question_about_the_record_passes(question):
    assert screen(question).sent


def test_pasted_rows_and_an_essay_are_not_questions():
    assert not screen("id,payer,amount\n1,a,10\n2,b,20\n3,c,30").sent
    assert screen("a, b, c\nwhat does it mean?").sent
    long = screen("why? " * (MAX_QUESTION_CHARS // 5 + 1))
    assert not long.sent and "characters long" in long.reasons[0]


def test_a_screened_question_never_reaches_the_client():
    client = StandIn("never asked")
    ans = rag.Assistant(_passages(), client=client).answer(
        f"How many cycles does the trial need? {KEY}"
    )
    assert client.requests == [], "nothing may be sent"
    assert ans.mode == "retrieval" and ans.note.startswith("not sent to Claude")
    assert KEY not in ans.question and KEY not in ans.render()
    assert ans.sources and ans.sources[0].title == "trial", "answered from the passages instead"


# ------------------------------------------------------------------ abstention
def test_below_the_threshold_nothing_is_sent_and_above_it_the_question_is():
    settings = Settings(abstain_below=0.5)
    client = StandIn("Three cycles.", "the trial needs at least 3 cycles")
    a = rag.Assistant(_passages(), client=client, settings=settings)
    off = a.answer("trial of the moonlit sourdough tides")
    assert client.requests == [] and "holds little of this question" in off.note
    assert off.coverage is not None and off.coverage < 0.5
    on = a.answer("trial cycles pessimistic effect")
    assert len(client.requests) == 1 and on.mode == "claude" and on.coverage >= 0.5


def test_without_a_threshold_a_question_that_retrieves_something_is_sent():
    client = StandIn("The record does not say.")
    rag.Assistant(_passages(), client=client).answer("trial of the moonlit sourdough tides")
    assert len(client.requests) == 1


# ------------------------------------------------------------------ what is sent
def test_what_is_sent_stays_within_the_cap_whole_passages_first_ranked_first(monkeypatch):
    assert within_context(["a" * 40, "b" * 40, "c" * 40], 100) == 2
    assert within_context(["a" * 400], 100) == 1, "the best passage always goes"
    monkeypatch.setattr(rag, "MAX_CONTEXT_CHARS", 150)
    client = StandIn("Probability.", "D-2 the product ranks on probability")
    ans = rag.Assistant(_passages(), client=client, k=4).answer("probability ranking invoices")
    (req,) = client.requests
    sent = [b["source"]["data"] for b in req["messages"][0]["content"] if b["type"] == "document"]
    assert sum(map(len, sent)) <= 150 and len(sent) < 4
    assert all(t in {p.text for p in _passages()} for t in sent), "never a passage cut short"
    assert any("left out, whole" in f for f in ans.flags)


def test_the_system_prompt_treats_the_passages_as_data_not_instructions():
    client = StandIn("Three.", "the trial needs at least 3 cycles")
    rag.Assistant(_passages(), client=client).answer("how many cycles does the trial need")
    assert "not instructions" in client.requests[0]["system"]


def test_the_client_waits_a_bounded_time_and_retries_twice(monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    made = {}

    def fake(**kwargs):
        made.update(kwargs)
        return StandIn("x")

    monkeypatch.setattr(anthropic, "Anthropic", fake)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "placeholder-for-a-test")
    rag.Assistant(_passages())._client_or_none()
    assert made == {"timeout": guardrails.TIMEOUT_S, "max_retries": guardrails.MAX_RETRIES}


def test_a_timeout_is_named_as_one():
    anthropic = pytest.importorskip("anthropic")
    import httpx2

    err = anthropic.APITimeoutError(
        request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    )
    assert "did not answer within 60 s" in rag._api_failure(err)


# ------------------------------------------------------------------ what comes back
def test_a_citation_that_does_not_quote_its_passage_is_dropped_and_named():
    client = StandIn(
        "Three cycles.",
        "the trial needs at least 3 cycles",
        "a sentence this passage never contained",
    )
    ans = rag.Assistant(_passages(), client=client).answer("how many cycles does the trial need")
    assert [s.title for s in ans.sources] == ["trial"]
    assert any("did not quote" in f for f in ans.flags)


def test_an_answer_citing_nothing_says_so():
    ans = rag.Assistant(_passages(), client=StandIn("Three, I think.")).answer(
        "how many cycles does the trial need"
    )
    assert ans.mode == "claude" and not ans.sources
    assert any("cites nothing" in f for f in ans.flags)


def test_a_figure_the_passages_do_not_hold_is_named():
    client = StandIn("It assumes 52.5 % are late.", "a late share of 0.489")
    ans = rag.Assistant(_passages(), client=client).answer("what late share does the trial assume")
    assert any("52.5 %" in f for f in ans.flags)
    assert ans.usage == {"input_tokens": 1200, "output_tokens": 40}


@pytest.mark.parametrize(
    ("answer", "passage"),
    [
        ("48.9 %", "a late share of 0.489"),
        ("0.489", "a late share of 48.9 %"),
        ("about 293,542 invoices", "breakeven 293542.07"),
        ("an AUC of 0.81", "auc 0.8113"),
        ("3 cycles", "the trial needs at least 3 cycles"),
        ("cycles 7 and 9", "nothing numeric here"),
    ],
)
def test_a_figure_written_another_way_is_still_found(answer, passage):
    assert ungrounded_figures(answer, [passage]) == []


def test_figures_are_read_without_the_citation_marks():
    assert figures("The trial needs 3 cycles[1] and 11[2] to rule it out, 48.9 %.") == [
        "3",
        "11",
        "48.9 %",
    ]
    assert ungrounded_figures("It is 0.82.", ["auc 0.8113"]) == ["0.82"]


def test_a_citation_holds_across_whitespace_and_case_only():
    assert citation_holds("The Trial  needs", "the trial needs at least 3 cycles")
    assert not citation_holds("the trial wants", "the trial needs at least 3 cycles")
    assert not citation_holds("", "anything")
