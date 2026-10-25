"""The answer step (step 33): reading the answer itself from the passages, or declining.

On made-up passages, so every answer is known: what a question asks for, how a figure, a yes or
no and a finding are read, what is never taken for a figure, and when the step declines. Then the
model as data: a register's weights and floor are checked before they are used, as retrieval's
settings are.
"""

from __future__ import annotations

import json
import math

import pytest
from shironeko.assistant import answer as A
from shironeko.assistant.corpus import Passage
from shironeko.assistant.retrieval import Retriever


def _doc(i: int, title: str, text: str) -> Passage:
    return Passage(
        f"docs/d{i}.docx#0", f"docs/d{i}.docx", "document", title, f"{title}\n{text}", ()
    )


def _register(i: int, group: str, facts: list[tuple[str, str]]) -> Passage:
    name = f"plans/r{i}.json"
    lines = [f"{k}: {v}" for k, v in facts]
    readable = " ".join(k.replace("_", " ").replace(".", " ") for k, _ in facts)
    return Passage(
        f"reports/b2b7/{name}#0",
        f"reports/b2b7/{name}",
        "register",
        f"{name}: {group}",
        f"{name}: {group}\n" + "\n".join(lines) + f"\n({readable})",
        tuple(f"{name}: {k}" for k, _ in facts),
    )


def _corpus() -> list[Passage]:
    return [
        _register(
            1,
            "protocol.duration",
            [
                ("protocol.duration.minimum_cycles", "3"),
                ("protocol.duration.cycles_to_rule_out", "11"),
            ],
        ),
        _register(
            2,
            "assumptions",
            [
                ("assumptions.control_rate", "0.489"),
                ("assumptions.unit_of_assignment", "the invoice, stratified by payer"),
            ],
        ),
        _register(
            3,
            "simulation",
            [("simulation.decisions_follow_the_rules", "true"), ("simulation.started", "2019")],
        ),
        _doc(
            4,
            "Trial-01: 1. What is measured",
            "Trial 01 was written on 6 October 2026. The trial assumes a hold-arm late share of "
            "48.9% across 158 invoices per arm.",
        ),
        _doc(
            5,
            "Design-01: What set each one",
            "R-4 | Labels disagree. | studies/f.json: what_changes.labels_disagree = 0.2911; "
            "studies/f.json: what_changes.terms_overstatement = 4.66 R-5 | Next row.",
        ),
        _doc(
            6,
            "Runbook-01: C3",
            "When the calibration check fires, refit the calibrator on recent matured invoices. "
            "Retraining waits for the annual retrain.",
        ),
    ]


@pytest.fixture(scope="module")
def retriever():
    return Retriever(_corpus())


# ------------------------------------------------------------------ what a question asks for
@pytest.mark.parametrize(
    ("question", "kind", "target"),
    [
        ("How many cycles must the partner trial run before it can report?", "number", ("cycles",)),
        ("What late share does the trial assume for the hold arm?", "share", ("late",)),
        ("On what share of invoices do the two labels disagree?", "share", ()),
        (
            "What top-decile calibration gap makes the monitor raise an alarm?",
            "number",
            ("decile", "calibration", "gap"),
        ),
        ("What is the trial's unit of assignment?", "text", ("trial", "unit")),
        ("Did the scheduler follow the runbook's rules?", "bool", ()),
        ("Is the list worth more as collector time or as cash?", "text", ()),
        ("Why are the trees retrained once a year?", "text", ()),
        ("What happened to the transfer finding?", "text", ()),
        ("On what date did the owner close the analysis stages?", "date", ()),
        ("By how many times does the convention overstate lateness?", "number", ()),
    ],
)
def test_a_question_is_read_for_its_kind_and_the_thing_it_asks_for(question, kind, target):
    assert A.question_kind(question) == kind
    assert A.target(question) == target
    counts = A.asked(question, "plain").counts
    assert counts is (
        kind == "number" and "how many" in question.lower() and "times" not in question
    )


# ------------------------------------------------------------------ what is never a figure
def test_ids_labels_years_document_numbers_and_days_are_not_figures():
    text = (
        "FL-8 and R-12 at step 15 of Trial 01, on 6 October 2026 in FY2019, "
        "found 48.9% (9.0%) and 2,019 rows."
    )
    shown = [f[1] for f in A._figures(text)]
    assert shown == ["48.9%", "9.0%", "2,019"]
    words = text.split()
    for _v, printed, at, _pct in A._figures(text):
        assert printed in words[at], "a figure's position is the word that holds it"


def test_a_cited_register_value_is_a_fact_of_its_own():
    text = (
        "R-4 | x | studies/f.json: a.b = 0.2911; studies/f.json: a.c = Split. Worth time "
        "R-5 | y | solution/m.json: thresholds = {'gap': 0.047, 'age_days': 365}; "
        "module: m.X = <dict>"
    )
    assert A.cited(text) == [
        ("studies/f.json: a.b", "0.2911"),
        ("studies/f.json: a.c", "Split. Worth time"),
        ("solution/m.json: thresholds.gap", "0.047"),
        ("solution/m.json: thresholds.age_days", "365"),
    ]


def test_a_passage_is_cut_into_facts_sentences_and_the_values_it_cites():
    reg, *_rest, design, _runbook = _corpus()
    facts = A.units_of(reg, 0, 1)
    assert [(u.kind, u.address, u.value) for u in facts] == [
        ("fact", "plans/r1.json: protocol.duration.minimum_cycles", "3"),
        ("fact", "plans/r1.json: protocol.duration.cycles_to_rule_out", "11"),
    ]
    units = A.units_of(design, 4, 2)
    assert {u.address for u in units if u.kind == "fact"} == {
        "studies/f.json: what_changes.labels_disagree",
        "studies/f.json: what_changes.terms_overstatement",
    }
    assert any(u.kind == "sentence" for u in units)


# ------------------------------------------------------------------ reading the answer
@pytest.mark.parametrize(
    ("question", "answer"),
    [
        ("How many cycles must the trial run at the minimum?", "3"),
        ("What late share does the trial assume for invoices in the hold arm?", "48.9%"),
        ("What is the trial's unit of assignment?", "the invoice, stratified by payer"),
        ("Did the simulation's decisions follow the rules?", "Yes."),
        ("On what share of invoices do the labels disagree?", "0.2911"),
        ("By how many times does the convention's terms overstatement run?", "4.66"),
    ],
)
def test_the_answer_is_read_from_the_unit_that_states_it(retriever, question, answer):
    found = A.Answerer().answer(question, retriever, retriever.ranked([question], A.POOL)[0])
    assert found.statement == answer, (found.statement, found.unit)
    assert not found.declined and found.unit is not None


def test_a_count_is_never_read_from_a_year_or_a_share():
    a = A.asked("How many cycles must the trial run?", "plain")
    year = A.Unit(
        "simulation started: 2019",
        "simulation started 2019",
        0,
        1,
        "fact",
        "x: simulation.started",
        "2019",
    )
    share = A.Unit("rate: 0.8", "rate 0.8", 0, 1, "fact", "x: rate", "0.8")
    assert A.read(a, year, "plain") is None and A.read(a, share, "plain") is None
    whole = A.Unit("cycles: 11", "cycles 11", 0, 1, "fact", "x: cycles", "11")
    assert A.read(a, whole, "plain") == "11"


def test_a_finding_runs_on_to_a_short_paragraph_and_a_flag_is_not_one():
    a = A.asked("What does the runbook say to do when the calibration check fires?", "plain")
    runbook = _corpus()[5]
    units = A.units_of(runbook, 5, 1)
    said = A.read(a, units[0], "plain", units)
    assert said.startswith("When the calibration check fires") and "Retraining waits" in said
    flag = A.Unit("x: true", "x true", 0, 1, "fact", "r: x", "true")
    assert A.read(a, flag, "plain") is None


# ------------------------------------------------------------------ declining
def test_it_declines_when_the_passages_hold_too_little_of_the_question(retriever):
    q = "What is the boiling point of nitrogen at the trial?"
    hits = retriever.ranked([q], A.POOL)[0]
    found = A.Answerer(decline_coverage=0.7).answer(q, retriever, hits)
    assert found.declined and found.why == "too little of the question" and found.coverage < 0.7
    text = A.render(found, None, 0.7)
    assert text.startswith(A.DECLINE) and "70%" in text
    assert A.Answerer(decline_coverage=0.0).answer(q, retriever, hits).coverage == found.coverage


def test_it_declines_when_nothing_is_retrieved(retriever):
    found = A.Answerer().answer("zzzz qqqq", retriever, [])
    assert found.declined and found.why == "nothing retrieved"
    assert A.to_dict(found, retriever.passages)["answer"] is None


def test_an_answer_names_the_passage_and_the_words_it_rests_on(retriever):
    q = "What late share does the trial assume for invoices in the hold arm?"
    found = A.Answerer().answer(q, retriever, retriever.ranked([q], A.POOL)[0])
    p = retriever.passages[found.unit.position]
    out = A.render(found, p)
    assert out.startswith(found.statement) and p.title in out and found.unit.text[:40] in out
    d = A.to_dict(found, retriever.passages)
    assert d["source"] == p.pid and d["quote"] == found.unit.text[:300] and not d["declined"]


# ------------------------------------------------------------------ the model, read back as data
def test_an_answerer_survives_the_register_and_a_bad_one_is_refused():
    good = A.Answerer(tuple(range(len(A.UNIT_FEATURES))) + (0.0,), 0.5)
    again, problems = A.Answerer.from_dict(json.loads(json.dumps(good.to_dict())))
    assert not problems and again.weights == good.weights and again.decline_coverage == 0.5
    names = (*A.UNIT_FEATURES, "intercept")
    for bad, why in [
        ({"weights": {"coverage": 1.0}}, "other features"),
        ({"weights": dict.fromkeys(names, math.nan)}, "within"),
        ({"weights": dict.fromkeys(names, 1e6)}, "within"),
        ({"weights": dict.fromkeys(names, True)}, "within"),
        ({"decline_coverage": 0.95}, "never tested"),
    ]:
        answerer, problems = A.Answerer.from_dict(bad)
        assert problems and why in problems[0], (bad, problems)
        assert answerer.weights in (A.PRIOR, tuple(1.0 for _ in names))
    with pytest.raises(ValueError):
        A.Answerer((1.0, 2.0))


def test_without_a_trained_register_the_prior_answers(tmp_path):
    answerer, note = A.adopted_answerer(tmp_path / "missing.json")
    assert answerer.weights == A.PRIOR and answerer.decline_coverage == A.DEFAULT_COVERAGE and note
    reg = tmp_path / "assistant.json"
    reg.write_text(json.dumps({"training": {"adopted": {}}}), encoding="utf-8")
    assert A.adopted_answerer(reg)[0].weights == A.PRIOR
    adopted = A.Answerer(A.PRIOR, 0.6).to_dict()
    reg.write_text(json.dumps({"training": {"adopted": {"answer": adopted}}}), encoding="utf-8")
    answerer, note = A.adopted_answerer(reg)
    assert answerer.decline_coverage == 0.6 and note is None
