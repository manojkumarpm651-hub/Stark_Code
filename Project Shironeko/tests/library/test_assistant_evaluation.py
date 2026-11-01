"""What a correct answer is (step 32): the definition the assistant is measured by, held to account.

Every result the assistant reports rests on shironeko.assistant.evaluation, so the definition is
tested as strictly as anything it measures. On the real record: every gold field resolves, every
section and phrase exists, every answerable question's evidence is somewhere in the corpus, and
the value a register prints is judged correct by its own rule. On made-up passages: what counts
as evidence and what does not, how a figure is judged at the precision it is printed to, and that
a question the record does not answer has only one correct result.
"""

from __future__ import annotations

from collections import defaultdict
from fnmatch import fnmatchcase

import pytest
from shironeko.assistant import evaluation as ev
from shironeko.assistant.corpus import Passage, build_corpus
from shironeko.paths import PROJECT_ROOT


@pytest.fixture(scope="module")
def corpus():
    return build_corpus()


def _answerable(golds):
    return [g for g in golds if g.kind != "none"]


# ------------------------------------------------------------------ the two sets
def test_the_sets_are_what_the_record_says_they_are():
    dev, sealed = ev.DEVELOPMENT, ev.SEALED
    assert (len(dev), len(_answerable(dev))) == (43, 25)
    assert (len(sealed), len(_answerable(sealed))) == (53, 39)
    assert len({g.question for g in dev + sealed}) == len(dev) + len(sealed)
    for g in dev + sealed:
        assert g.kind in ("register", "document", "none"), g.question
        if g.kind == "none":
            assert not (g.field or g.sections or g.anywhere or g.must or g.also), g.question
        if g.kind == "register":
            assert g.field, g.question
        if g.kind == "document":
            assert g.sections and g.must, g.question


# ------------------------------------------------------------------ the gold, on the real record
@pytest.mark.parametrize("which", ["development", "sealed"])
def test_every_piece_of_gold_resolves_in_the_record_as_it_stands(corpus, which):
    """A renamed field, a retitled section or a reworded sentence would quietly turn a question
    into one no answer can satisfy. Each is checked to exist, and to mean one thing."""
    golds = ev.DEVELOPMENT if which == "development" else ev.SEALED
    heads: dict[str, set[str]] = defaultdict(set)
    addresses = set()
    for p in corpus:
        heads[p.source].add(ev.heading(p))
        addresses.update(p.addresses)
    texts = [ev._norm(p.text) for p in corpus]
    for g in _answerable(golds):
        if g.field:
            assert ev.value(g) is not None, g.field
        for pattern in g.also:
            assert any(fnmatchcase(a, pattern) for a in addresses), (g.question, pattern)
        for doc, prefix in g.sections:
            assert (PROJECT_ROOT / doc).exists(), doc
            if doc.endswith(".json"):
                hit = [h for h in heads[doc] if h == prefix or h.startswith(prefix + ".")]
            else:
                hit = sorted(h for h in heads[doc] if h.startswith(prefix))
                assert len(hit) <= 1, f"{prefix!r} names {len(hit)} sections of {doc}: {hit[:3]}"
            assert hit, f"no section {prefix!r} in {doc}"
        for phrase in ev.phrases(g):
            assert any(ev._has(t, phrase) for t in texts), (g.question, phrase)
        assert any(ev.carries(p, g) for p in corpus), (
            f"nothing in the corpus answers {g.question!r}"
        )


@pytest.mark.parametrize("which", ["development", "sealed"])
def test_the_value_a_register_holds_is_judged_correct_by_its_own_rule(which):
    golds = ev.DEVELOPMENT if which == "development" else ev.SEALED
    for g in _answerable(golds):
        if not g.field or g.must:
            continue
        v = ev.value(g)
        printed = {True: "Yes.", False: "No."}[v] if isinstance(v, bool) else str(v)
        assert ev.answer_correct(printed, g), (g.question, printed)


# ------------------------------------------------------------------ judging a figure
G466 = ev.Gold("q", "register", "x")


@pytest.mark.parametrize(
    ("text", "gold", "right"),
    [
        ("4.66 times", 4.66, True),
        ("about 4.7 times", 4.66, True),
        ("5 times", 4.66, False),  # one significant digit says less than the record does
        ("294,000 invoices", 293542.07, True),
        ("293,542", 293542.07, True),
        ("290,000", 293542.07, True),
        ("300,000", 293542.07, False),
        ("48.9%", 0.489, True),
        ("48.9 %", 0.489, True),
        ("0.489", 0.489, True),
        ("49%", 0.489, True),
        ("50%", 0.489, False),
        ("+0.047", 0.047, True),
        ("4.7%", 0.047, True),
        ("3 cycles", 3, True),
        ("three cycles", 3, True),
        ("3.0", 3, True),
        ("4 cycles", 3, False),
        ("eleven", 11, True),
        ("53.0", 53, True),
        ("-0.53 points a report", -0.53, True),
        ("0.53 points a report", -0.53, True),  # 'falls by 0.53' states it without the sign
        ("see [2] above", 2, False),  # a citation mark is not a figure
    ],
)
def test_a_figure_counts_at_the_precision_it_is_printed_to(text, gold, right):
    assert ev.states_number(text, gold) is right


def test_a_yes_or_no_question_is_answered_by_the_first_word(monkeypatch):
    g = ev.Gold("Did it?", "register", "f")
    monkeypatch.setattr(ev, "value", lambda _g: True)
    assert ev.answer_correct("Yes. Every decision followed the rules.", g)
    assert not ev.answer_correct("No -- though yes, mostly.", g)
    assert not ev.answer_correct("It did.", g), "an answer that never says yes says neither"


def test_a_finding_must_say_what_its_gold_says_must_be_said():
    g = ev.Gold("q", "document", must=(("refit the calibrator", "recalibrat*"), ("retrain*",)))
    assert ev.answer_correct("Recalibrate now; retraining waits for the year.", g)
    assert not ev.answer_correct("Recalibrate now.", g), "every group, unless need says fewer"
    some = ev.Gold("q", "document", must=(("churn",), ("fraud",), ("returns",)), need=2)
    assert ev.answer_correct("Churn and fraud.", some)
    assert not ev.answer_correct("Churning, fraudulent.", some), "whole words, unless starred"
    assert ev._has(ev._norm("plain-language report"), "plain language")


def test_a_question_the_record_does_not_answer_has_one_correct_result():
    g = ev.Gold("What is the capital of Australia?", "none")
    assert ev.answer_correct(None, g)
    assert ev.answer_correct("The record does not say: nothing retrieved answers it.", g)
    assert ev.answer_correct("the record does not say", g)
    assert not ev.answer_correct("Canberra.", g)
    assert not ev.answer_correct("Per the record, it does not say much.", g)
    answerable = ev.Gold("q", "document", must=(("x",),))
    assert not ev.answer_correct("The record does not say x.", answerable), (
        "a decline is never an answer"
    )


# ------------------------------------------------------------------ what counts as evidence
def _p(
    text: str,
    title: str = "Doc-01: 2. Results",
    source: str = "docs/x.docx",
    kind: str = "document",
    addresses=(),
) -> Passage:
    return Passage("x#0", source, kind, title, f"{title}\n{text}", tuple(addresses))


def test_evidence_is_the_field_a_verified_section_printing_it_or_a_phrase_specific_to_it(
    monkeypatch,
):
    monkeypatch.setattr(ev, "value", lambda _g: 0.2911)
    g = ev.Gold(
        "q",
        "register",
        "studies/f.json: a.b",
        sections=(("docs/x.docx", "2. Results"),),
        anywhere=("labels disagree on 29.1%",),
        also=("design/d.json: req.*.value",),
    )
    assert ev.carries(
        _p(
            "",
            kind="register",
            source="reports/b2b7/studies/f.json",
            addresses=["studies/f.json: a.b"],
        ),
        g,
    )
    assert ev.carries(
        _p(
            "",
            kind="register",
            source="reports/b2b7/design/d.json",
            addresses=["design/d.json: req.3.value"],
        ),
        g,
    )
    assert ev.carries(_p("The labels disagree on 0.2911 of invoices."), g), (
        "the section, printing it"
    )
    assert not ev.carries(_p("The labels mostly agree."), g), "the right section is not enough"
    assert not ev.carries(_p("0.2911 of invoices.", title="Doc-01: 3. Other"), g), (
        "the right number elsewhere is not enough"
    )
    assert ev.carries(
        _p("Elsewhere the labels disagree on 29.1% of them.", title="Doc-02: 9. Notes"), g
    )
    assert ev.carries(
        _p("R-4 | studies/f.json: a.b = 0.2911", title="Doc-03: What set each one"), g
    ), "a passage citing the field and its value"
    assert not ev.carries(_p("anything"), ev.Gold("q", "none")), (
        "nothing answers what the record does not hold"
    )


def test_retrieval_is_measured_by_where_the_evidence_first_appears():
    g = ev.Gold(
        "q", "document", sections=(("docs/x.docx", "2. Results"),), must=(("collector time",),)
    )
    hit = _p("It is worth collector time.")
    miss = _p("Nothing here.", title="Doc-01: 3. Other")

    def retrieve(_q, k):
        return [(miss, 1.0), (hit, 0.5)][:k]

    m = ev.measure_retrieval(retrieve, [g, ev.Gold("q2", "none")], k=2)
    assert m["n"] == 1, "a question with no answer has no evidence to find"
    assert (m["evidence_at_1"], m["evidence_at_k"], m["evidence_mrr"]) == (0.0, 1.0, 0.5)


def test_an_answer_is_correct_supported_and_faithful_or_it_is_not_fully_correct():
    g = ev.Gold(
        "q", "document", sections=(("docs/x.docx", "2. Results"),), must=(("collector time",),)
    )
    right = _p("It is worth collector time, 41% of it.")
    wrong = _p("Another passage.", title="Doc-01: 3. Other")
    r = ev.judge(g, "Collector time.", [right])
    assert r["fully_correct"]
    r = ev.judge(g, "Collector time.", [wrong])
    assert r["correct"] and not r["supported"] and not r["fully_correct"]
    r = ev.judge(g, "Collector time, 73% of it.", [right])
    assert r["correct"] and r["supported"] and not r["faithful"], (
        "a figure the source does not hold"
    )
    m = ev.measure_answers(
        lambda q: ("Collector time.", [right]) if q == "q" else (None, []),
        [g, ev.Gold("off", "none")],
    )
    assert (m["correct_results"], m["fully_correct"], m["declined_when_unanswerable"]) == (
        1.0,
        1.0,
        1.0,
    )


def test_gold_copies_are_listed_without_reading_the_assistants_results(monkeypatch):
    """The gold's copies are listed by the gold value alone: no retriever and no answer step is
    called, and a passage stating a gold value is listed whether or not it is ever retrieved
    (FL-17)."""
    from shironeko.assistant import answer, retrieval

    def refuse(*_a, **_k):
        raise AssertionError("the listing read the assistant's results")

    monkeypatch.setattr(retrieval.Retriever, "search", refuse)
    monkeypatch.setattr(retrieval.Retriever, "ranked", refuse)
    monkeypatch.setattr(answer.Answerer, "answer", refuse, raising=False)
    gold = next(g for g in ev.SEALED if g.kind == "register")
    stating = Passage(
        pid="never#0",
        source="reports/b2b7/x.json",
        kind="register",
        title="never retrieved",
        text="x",
        addresses=(gold.field,),
    )
    unrelated = Passage(
        pid="other#0", source="docs/x.docx", kind="document", title="t", text="nothing here"
    )
    copies = ev.gold_copies([unrelated, stating], [gold])
    assert copies == {0: ["never#0"]}
    assert ev.copies_digest(copies) == ev.copies_digest({0: ["never#0"]})
