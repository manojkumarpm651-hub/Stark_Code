"""The knowledge assistant (step 28): what it indexes, what it sends, and how it cites.

Everything here runs offline. Claude is replaced by a stand-in client that records the request it
was given and returns a response shaped like the API's, so the tests can assert exactly what would
leave the machine and how the answer's citations become sources -- without a key or a network.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from shironeko.assistant import corpus as corpus_mod
from shironeko.assistant import rag
from shironeko.assistant.corpus import (
    EXCLUDED,
    Passage,
    build_corpus,
    is_published,
    register_facts,
    tokenize,
)
from shironeko.assistant.index import BM25Index
from shironeko.paths import PROJECT_ROOT, REPORTS


@pytest.fixture(scope="module")
def corpus():
    return build_corpus()


def _passages() -> list[Passage]:
    texts = {
        "FL-8": "FL-8 putting the largest invoices first contradicts ranking by probability",
        "FL-9": "FL-9 exposure is measured on the original amount, not on what is still owed",
        "D-2": "D-2 the product ranks on probability because the case is collector time",
        "trial": "the trial needs at least 3 cycles; 11 to rule out the pessimistic effect",
    }
    return [
        Passage(f"x#{i}", f"docs/x{i}.docx", "document", k, v, ())
        for i, (k, v) in enumerate(texts.items())
    ]


class StandIn:
    """A client shaped like anthropic.Anthropic: records each request, returns a set response."""

    def __init__(self, response=None, error: Exception | None = None):
        self.requests: list[dict] = []
        self._response, self._error = response, error
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        if self._error is not None:
            raise self._error
        return self._response


def _cited(text: str, index: int, cited_text: str):
    cite = SimpleNamespace(
        type="char_location", document_index=index, cited_text=cited_text, document_title="t"
    )
    return SimpleNamespace(type="text", text=text, citations=[cite])


def _response(blocks, stop_reason="end_turn"):
    return SimpleNamespace(
        content=blocks, stop_reason=stop_reason, model=rag.MODEL, stop_details=None
    )


# ------------------------------------------------------------------ the corpus
def test_the_corpus_is_only_the_projects_published_material(corpus):
    used = {p.source for p in corpus}
    assert used, "the corpus is empty"
    for s in used:
        # the README is the one published file outside docs/ and reports/: indexed beside the
        # documents so the assistant can say how to use the tool (FL-25)
        assert s.startswith(("docs/", "reports/b2b7/")) or s == corpus_mod.README_SOURCE, s
        assert not s.startswith("data/") and is_published(PROJECT_ROOT / s), s
    for ex in EXCLUDED:
        assert f"reports/b2b7/{ex}" not in used, f"{ex} is excluded and was indexed"
    assert not any(s.startswith("docs/assistant/") for s in used), (
        "the assistant's own document prints its test questions and must not be indexed"
    )
    assert not any(s.endswith((".csv", ".parquet", ".jsonl")) for s in used)
    docs = {s for s in used if s.endswith(".docx")}
    assert len(docs) >= len(list((PROJECT_ROOT / "docs").rglob("*.docx"))) - 1


def test_the_cached_corpus_is_the_built_one_and_any_mismatch_rebuilds_it(tmp_path, monkeypatch):
    """load_corpus reads a local copy when nothing it was built from has changed (23 October
    2026). The copy must be the corpus exactly, and anything unexpected must rebuild it, never
    be served."""
    cache = tmp_path / "corpus.json"
    first = corpus_mod.load_corpus(cache=cache)
    assert cache.exists()

    def rebuild(*_a, **_k):
        raise AssertionError("rebuilt")

    monkeypatch.setattr(corpus_mod, "_build", rebuild)
    assert corpus_mod.load_corpus(cache=cache) == first, "read back exactly as built"
    with pytest.raises(AssertionError, match="rebuilt"):
        corpus_mod.load_corpus(cache=cache, facts=4)  # another cut is another corpus
    doc = json.loads(cache.read_text(encoding="utf-8"))
    cache.write_text(json.dumps({**doc, "fingerprint": "0" * 64}), encoding="utf-8")
    with pytest.raises(AssertionError, match="rebuilt"):
        corpus_mod.load_corpus(cache=cache)
    cache.write_text("{not json", encoding="utf-8")
    with pytest.raises(AssertionError, match="rebuilt"):
        corpus_mod.load_corpus(cache=cache)


def test_register_facts_carry_the_addresses_the_design_resolves():
    facts = dict(register_facts(REPORTS / "b2b7" / "plans" / "trial.json"))
    assert facts["plans/trial.json: protocol.duration.minimum_cycles"] == "3"
    assert (
        facts["plans/trial.json: protocol.unit_of_assignment"] == "the invoice, stratified by payer"
    )


def test_retrieval_finds_exact_names():
    """FL-8 and FL-9 differ by one digit; a list of exact names is why retrieval is lexical."""
    assert "fl-8" in tokenize("What is FL-8?") and "0.811" in tokenize("AUC 0.811")
    idx = BM25Index(_passages())
    assert idx.search("What is FL-8?", k=1)[0][0].title == "FL-8"
    assert idx.search("what does FL-9 say about the amount still owed", k=1)[0][0].title == "FL-9"
    assert idx.search("how many cycles does the trial need", k=1)[0][0].title == "trial"


# ------------------------------------------------------------------ without Claude
def test_without_a_key_the_answer_is_the_retrieved_passages(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    a = rag.Assistant(_passages())
    ans = a.answer("why does the product rank on probability?")
    assert ans.mode == "retrieval" and "no ANTHROPIC_API_KEY" in ans.note
    assert ans.sources[0].title == "D-2"
    assert "Sources:" in ans.render()


def test_without_a_key_the_assistant_gives_its_own_answer_first(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    a = rag.Assistant(_passages())
    ans = a.answer("how many cycles does the trial need at least?")
    assert ans.text.startswith("3 -- from trial"), ans.text[:80]
    assert ans.extracted["answer"] == "3" and ans.sources[0].title == "trial"
    off = rag.Assistant(_passages(), answerer=rag.Answerer(decline_coverage=0.7)).answer(
        "what is the boiling point of nitrogen at sea level?"
    )
    assert off.text.startswith("The record does not say") and off.extracted["declined"]


# ------------------------------------------------------------------ with Claude
def test_claude_is_asked_to_lead_with_the_answer_or_to_say_the_record_does_not():
    assert "Lead with the answer" in rag.SYSTEM and "The record does not say" in rag.SYSTEM


def test_the_assistants_own_answer_is_recorded_beside_claudes():
    client = StandIn(_response([_cited("Three cycles.", 0, "the trial needs at least 3 cycles")]))
    ans = rag.Assistant(_passages(), client=client, k=2).answer(
        "how many cycles does the trial need?"
    )
    assert ans.mode == "claude" and ans.text.startswith("Three cycles.")
    assert ans.extracted["answer"] == "3" and "read offline" in ans.render()


def test_only_the_question_and_the_retrieved_passages_are_sent():
    client = StandIn(
        _response([SimpleNamespace(type="text", text="Collector time.", citations=None)])
    )
    a = rag.Assistant(_passages(), client=client, k=2)
    q = "why does the product rank on probability?"
    a.answer(q)
    (req,) = client.requests
    assert req["model"] == "claude-opus-5-5"
    assert req["fallbacks"] == "default" and rag.FALLBACK_BETA in req["betas"]
    assert req["output_config"] == {"effort": rag.EFFORT}
    (msg,) = req["messages"]
    docs = [b for b in msg["content"] if b["type"] == "document"]
    texts = [b for b in msg["content"] if b["type"] == "text"]
    retrieved = [p.text for p, _ in a.retrieve(q, 2)]
    assert [d["source"]["data"] for d in docs] == retrieved
    assert all(d["citations"] == {"enabled": True} for d in docs), "citations on all or none"
    assert [t["text"] for t in texts] == [q]
    assert json.loads(docs[0]["context"])["source"].startswith("docs/")


def test_claudes_citations_become_the_answers_sources():
    p = _passages()
    client = StandIn(
        _response(
            [
                _cited("It ranks on probability", 0, "D-2 the product ranks on probability"),
                SimpleNamespace(type="text", text=" because ", citations=None),
                _cited("the case is collector time.", 0, "because the case is collector time"),
            ]
        )
    )
    a = rag.Assistant(p, client=client, k=3)
    ans = a.answer("why does the product rank on probability?")
    assert ans.mode == "claude" and ans.model == rag.MODEL
    assert [s.title for s in ans.sources] == ["D-2"], "one source, cited twice, listed once"
    assert ans.sources[0].cited_text.startswith("D-2")
    assert ans.text.count("[1]") == 2


def test_a_refusal_after_the_fallback_returns_the_passages_and_says_so():
    resp = _response([], stop_reason="refusal")
    resp.stop_details = SimpleNamespace(category="cyber")
    a = rag.Assistant(_passages(), client=StandIn(resp))
    ans = a.answer("what is FL-8?")
    assert ans.mode == "retrieval" and "declined" in ans.note and "cyber" in ans.note
    assert ans.sources, "the passages are still the answer"


def test_an_api_failure_is_named_and_answered_from_retrieval():
    anthropic = pytest.importorskip("anthropic")
    import httpx2

    err = anthropic.APIConnectionError(
        request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    )
    ans = rag.Assistant(_passages(), client=StandIn(error=err)).answer("what is FL-9?")
    assert ans.mode == "retrieval" and "no connection" in ans.note
    with pytest.raises(TypeError):
        rag.Assistant(_passages(), client=StandIn(error=TypeError("a bug"))).answer("what is FL-9?")


def test_the_command_answers_offline(capsys, monkeypatch):
    from shironeko.assistant.__main__ import main

    monkeypatch.setattr(corpus_mod, "build_corpus", _passages)
    monkeypatch.setattr(rag, "load_corpus", lambda **_: _passages())
    assert main(["--retrieval-only", "how", "many", "cycles", "does", "the", "trial", "need"]) == 0
    out = capsys.readouterr().out
    assert "Sources:" in out and "trial" in out


def test_the_readme_is_indexed_section_by_section():
    """Every README heading is a passage titled by its heading, the README is published material,
    and 'how do I open the window' retrieves 'Using the window' first (FL-25)."""
    from shironeko.assistant.retrieval import DEFAULT, Retriever

    name, src, sections = corpus_mod.readme_sections()
    passages = corpus_mod.readme_passages(name, src, sections)
    titles = {p.title for p in passages}
    headings = [h for h, paras in sections]
    assert headings and all(f"README: {h}"[:160] in titles for h in headings)
    found = corpus_mod.sources()
    assert found["readme"] == [corpus_mod.README] and corpus_mod.is_published(PROJECT_ROOT / src)
    material = corpus_mod.read_material(found)
    r = Retriever(material.passages(), DEFAULT)
    first = r.search("how do I open the window", 1)[0][0]
    assert first.title == "README: Using the window", first.title
