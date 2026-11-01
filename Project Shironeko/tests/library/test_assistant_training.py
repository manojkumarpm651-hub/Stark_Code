"""The assistant's training (step 31): what it learns from, what it must never touch, what it keeps.

The sealed test is the point of the design, so most of what is tested here is the seal: no question
the assistant writes for itself may be answered by anything a sealed question is answered by, the
training never scores a sealed question, and nothing it selects is adopted unless the sealed test
says it does no worse. Training itself runs on a small generated record, so it is quick and its
answers are known.
"""

from __future__ import annotations

import json

import numpy as np
import pytest
from shironeko.assistant import evaluation
from shironeko.assistant import train as train_mod
from shironeko.assistant.corpus import Material, Passage, _group, read_material
from shironeko.assistant.retrieval import (
    DEFAULT,
    FEATURES,
    GRID,
    Retriever,
    Settings,
    adopted_settings,
)
from shironeko.assistant.train import (
    NEAR,
    Question,
    _words,
    adopt,
    answers,
    held_out_sources,
    seal,
    train,
    write_questions,
)

SYLLABLES = ["ka", "lo", "mi", "ta", "re", "su", "no", "vi", "da", "pe", "go", "ru"]


def _material(seed: int = 0) -> Material:
    """A small record of made-up words: six registers and four documents."""
    rng = np.random.default_rng(seed)
    vocab: set[str] = set()
    while len(vocab) < 500:
        vocab.add("".join(rng.choice(SYLLABLES, 3)))
    words = sorted(vocab)

    def sentence(n: int) -> str:
        return " ".join(rng.choice(words, n)) + "."

    registers = []
    for r in range(6):
        facts = []
        for s in range(5):
            section = f"{rng.choice(words)}{s}"
            for f in range(6):
                key = f"{rng.choice(words)}_{rng.choice(words)}"
                value = sentence(12) if f % 2 == 0 else str(round(float(rng.random()), 4))
                facts.append((f"syn/r{r}.json: {section}.{key}", value))
        registers.append((f"reports/b2b7/syn/r{r}.json", facts))
    documents = []
    for d in range(4):
        sections = [
            (
                f"heading {rng.choice(words)}",
                [sentence(int(rng.integers(10, 16))) for _ in range(6)],
            )
            for _ in range(3)
        ]
        documents.append((f"Syn-0{d}", f"docs/syn/Syn-0{d}-Document.docx", sections))
    return Material(documents, registers)


@pytest.fixture(scope="module")
def small():
    return _material()


@pytest.fixture(scope="module")
def record_and_material(small):
    return train(small), small


@pytest.fixture(scope="module")
def real():
    material = read_material()
    return material, material.passages(), write_questions(material)


# ------------------------------------------------------------------ the protected questions
def test_round_ones_sealed_questions_are_the_development_set_now():
    """Step 28's 25 questions informed round one's design, so round two develops on them; every
    question either set holds is protected from training, and none is asked twice."""
    assert len(evaluation.REGISTER_QUESTIONS) + len(evaluation.DOCUMENT_QUESTIONS) == 25
    for _, address in evaluation.REGISTER_QUESTIONS:
        assert evaluation.at(address) is not None, address
    for _, doc in evaluation.DOCUMENT_QUESTIONS:
        assert (evaluation.REPORTS.parent / doc).exists(), doc
    protected = evaluation.sealed_questions()
    assert (
        len(protected)
        == len(set(protected))
        == len(evaluation.DEVELOPMENT) + len(evaluation.SEALED)
    )
    assert set(evaluation.OFF_TOPIC_QUESTIONS) <= set(protected)
    assert not {g.question for g in evaluation.DEVELOPMENT} & {
        g.question for g in evaluation.SEALED
    }


# ------------------------------------------------------------------ the seal, on the real record
def test_no_question_kept_is_answered_by_anything_a_sealed_question_is(real):
    _, passages, written = real
    kept, dropped = seal(written, passages)
    assert kept and sum(dropped.values()) == len(written) - len(kept)
    addresses, documents = evaluation.sealed_targets()
    groups = {_group(a) for a in addresses}
    sealed_words = [set(_words(q)) for q in evaluation.sealed_questions()]
    for q, t in zip(kept, answers(passages, kept), strict=True):
        assert not (q.address and _group(q.address) in groups), q
        assert q.source not in documents, q
        assert t, f"{q} has no answer"
        for i in t:
            assert passages[i].source not in documents, (q, passages[i].pid)
            assert not addresses & set(passages[i].addresses), (q, passages[i].pid)
        words = set(_words(q.text))
        assert all(len(words & s) / len(words | s) < NEAR for s in sealed_words), q


def test_a_written_question_is_answered_by_what_it_was_written_from(real):
    _, passages, written = real
    by_kind = {k: next(q for q in written if q.kind == k) for k in ("address", "value", "document")}
    t = answers(passages, list(by_kind.values()))
    address, value, document = by_kind.values()
    assert all(address.address in passages[i].addresses for i in t[0])
    assert any(value.address in passages[i].addresses for i in t[1])
    assert any(" ".join(document.sentence) in " ".join(passages[i].text.split()) for i in t[2])
    assert all(not w[0].isdigit() for q in written for w in q.text.split()), (
        "a question asks for a figure; it never quotes one"
    )


# ------------------------------------------------------------------ training
def test_training_never_scores_a_sealed_question(small, monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError("training read the sealed test")

    monkeypatch.setattr(evaluation, "measure", refuse)
    monkeypatch.setattr(train_mod.evaluation, "measure", refuse)
    record = train(small)
    assert record["questions"]["used"] > 0


def test_training_splits_by_file_and_holds_a_quarter_out(record_and_material):
    record, material = record_and_material
    q = record["questions"]
    assert sum(q["training"].values()) > 0 and sum(q["held_out"].values()) > 0
    held = set(q["held_out_sources"])
    registers = {src for src, _ in material.registers}
    documents = {src for _, src, _ in material.documents}
    assert len(held & registers) == round(len(registers) * 0.25)
    assert len(held & documents) == max(1, round(len(documents) * 0.25))
    questions = [Question("a b", "address", src) for src in sorted(registers)] + [
        Question("a b", "document", src) for src in sorted(documents)
    ]
    assert held_out_sources(questions) == held_out_sources(list(reversed(questions))) == held


def test_training_is_deterministic(record_and_material):
    record, material = record_and_material
    again = train(material)
    assert {k: v for k, v in again.items() if k != "seconds"} == {
        k: v for k, v in record.items() if k != "seconds"
    }


def test_every_candidate_is_recorded_and_the_defaults_come_first(record_and_material):
    record, _ = record_and_material
    first = record["candidates"][0]
    assert first["stage"] == "BM25 constants and title weight"
    assert first["settings"] == DEFAULT.label()
    stages = {c["stage"] for c in record["candidates"]}
    assert {
        "BM25 constants and title weight",
        "how the corpus is cut",
        "pseudo-relevance feedback",
    } <= stages
    assert sum(c["stage"] == "BM25 constants and title weight" for c in record["candidates"]) == 64
    chain = record["held_out"]["chain"]
    assert chain[0]["step"] == "defaults"
    assert all("outcome" in s for s in chain[1:])


def test_what_training_selects_lies_inside_the_grid_it_searched(record_and_material):
    record, _ = record_and_material
    selected, problems = Settings.from_dict(record["selected"])
    assert not problems
    assert record["abstention"]["for_selected"]["threshold"] in GRID["abstain_below"]
    if record["held_out"]["gain_over_defaults"] < train_mod.MIN_GAIN:
        assert selected == DEFAULT


# ------------------------------------------------------------------ adopting
def _fake_measure(better: dict[str, float]):
    """A sealed measure that scores the defaults at 0.5 everywhere and anything else as told."""

    def measure(retrieve, k):
        s = retrieve.__self__.settings
        v = 0.5 if s == DEFAULT else better
        get = (lambda key: v) if isinstance(v, float) else (lambda key: v[key])
        return {
            "questions": [],
            "n": 0,
            "k": k,
            "found_at_k": get("field_found_in_first_8"),
            "mean_reciprocal_rank": get("field_mean_reciprocal_rank"),
            "answer_in_context": {
                "found_at_k": get("answer_found_in_first_8"),
                "mean_reciprocal_rank": get("answer_mean_reciprocal_rank"),
            },
        }

    return measure


def _record(selected: Settings, tau: float = 0.0) -> dict:
    return {
        "selected": selected.to_dict(),
        "abstention": {"for_selected": {"threshold": tau}, "for_defaults": {"threshold": tau}},
    }


ALL = (
    "field_found_in_first_8",
    "field_mean_reciprocal_rank",
    "answer_found_in_first_8",
    "answer_mean_reciprocal_rank",
)


def test_a_selection_no_worse_on_every_sealed_measure_is_adopted(small, monkeypatch):
    tuned = Settings(k1=0.9, b=0.3)
    monkeypatch.setattr(train_mod.evaluation, "measure", _fake_measure(dict.fromkeys(ALL, 0.6)))
    d = adopt(_record(tuned), small)
    assert d["adopted"]["settings"]["k1"] == 0.9 and not d["adopted"]["is_default_retrieval"]
    assert all(d["sealed"]["no_worse_on"].values())


@pytest.mark.parametrize("worse", ALL)
def test_a_selection_worse_on_any_sealed_measure_is_not(small, monkeypatch, worse):
    tuned = Settings(k1=0.9, b=0.3)
    scores = dict.fromkeys(ALL, 0.6) | {worse: 0.49}
    monkeypatch.setattr(train_mod.evaluation, "measure", _fake_measure(scores))
    d = adopt(_record(tuned), small)
    assert d["adopted"]["is_default_retrieval"] and d["adopted"]["settings"]["k1"] == 1.5
    assert not d["sealed"]["no_worse_on"][worse] and worse in d["sealed"]["verdict"]


def test_an_abstention_threshold_that_turns_a_sealed_question_away_is_not_adopted(
    small, monkeypatch
):
    passages = small.passages()
    covered = [" ".join(passages[0].text.split()[3:9]), " ".join(passages[5].text.split()[3:9])]
    off = ["entirely unrelated words nowhere", "zzz qqq"]
    monkeypatch.setattr(train_mod.evaluation, "measure", _fake_measure(0.5))
    monkeypatch.setattr(train_mod.evaluation, "OFF_TOPIC_QUESTIONS", off)
    monkeypatch.setattr(train_mod.evaluation, "sealed_questions", lambda: covered)
    d = adopt(_record(DEFAULT, tau=0.4), small)
    assert d["abstention"]["adopted"] and d["adopted"]["settings"]["abstain_below"] == 0.4
    assert d["abstention"]["off_topic_declined"] == len(off)
    monkeypatch.setattr(train_mod.evaluation, "sealed_questions", lambda: [*covered, "qqqq zzzz"])
    d = adopt(_record(DEFAULT, tau=0.4), small)
    assert not d["abstention"]["adopted"] and d["adopted"]["settings"]["abstain_below"] == 0.0
    assert d["abstention"]["sealed_questions_turned_away"] == ["qqqq zzzz"]


# ------------------------------------------------------------------ settings, read back as data
def test_settings_outside_the_grid_are_refused_and_named():
    s, problems = Settings.from_dict(
        {
            "k1": 7.0,
            "b": 0.3,
            "title_weight": True,
            "abstain_below": 0.95,
            "feedback": [3, 5],
            "reranker": dict.fromkeys((*FEATURES, "intercept"), float("nan")),
        }
    )
    assert s == Settings(b=0.3) and len(problems) == 5
    s, problems = Settings.from_dict({"reranker": {"score": 1.0}})
    assert s.reranker is None and problems
    good = Settings(k1=0.9, feedback=(3, 5, 0.2), reranker=tuple(range(len(FEATURES) + 1)))
    assert Settings.from_dict(good.to_dict()) == (good, [])


def test_without_a_trained_register_the_defaults_are_used(tmp_path):
    assert adopted_settings(tmp_path / "missing.json") == (
        DEFAULT,
        "no assistant register to read; default retrieval settings",
    )
    reg = tmp_path / "assistant.json"
    reg.write_text(json.dumps({"index": {}}), encoding="utf-8")
    assert adopted_settings(reg) == (DEFAULT, None)
    reg.write_text(
        json.dumps({"training": {"adopted": {"settings": {"k1": 0.9, "facts": 5}}}}),
        encoding="utf-8",
    )
    s, note = adopted_settings(reg)
    assert s == Settings(k1=0.9) and "facts=5" in note


# ------------------------------------------------------------------ the retriever
def _passages() -> list[Passage]:
    texts = [
        "FL-8 putting the largest invoices first contradicts ranking by probability",
        "FL-9 exposure is measured on the original amount, not on what is still owed",
        "D-2 the product ranks on probability because the case is collector time",
        "the trial needs at least 3 cycles; 11 to rule out the pessimistic effect",
        "the monitor raises an alarm when the base rate moves by a fifth",
        "collector time is the case: a list worth more as time saved than as cash",
    ]
    return [
        Passage(f"x#{i}", f"docs/x{i}.docx", "document", t.split()[0], t, ())
        for i, t in enumerate(texts)
    ]


@pytest.mark.parametrize(
    "settings",
    [
        DEFAULT,
        Settings(k1=0.9, b=0.3, title_weight=0),
        Settings(feedback=(3, 5, 0.4)),
        Settings(feedback=(3, 10, 0.2), reranker=(1.0, 0.5, 2.0, 0.3, -0.2, 0.1, -1.0)),
    ],
)
def test_a_batch_ranks_each_question_as_it_ranks_alone(settings):
    r = Retriever(_passages(), settings)
    qs = [
        "why rank on probability",
        "how many cycles does the trial need",
        "what is FL-9",
        "cash or time",
    ]
    batch = r.ranked(qs, 5)
    assert batch == [r.ranked([q], 5)[0] for q in qs]
    assert [p.pid for p, _ in r.search(qs[0], 5)] == [r.passages[i].pid for i, _ in batch[0]]


def test_coverage_counts_what_the_record_never_says_against_the_question():
    r = Retriever(_passages())
    hits = [i for i, _ in r.ranked(["trial cycles"], 3)[0]]
    assert r.coverage("trial cycles", hits) == pytest.approx(1.0)
    half = r.coverage("trial moonlight", [i for i, _ in r.ranked(["trial moonlight"], 3)[0]])
    assert 0 < half < 0.5, "a word no passage holds weighs more than any word one does"
    assert r.coverage("anything", []) == 0.0


# ------------------------------------------------------------------ round two: what it trains on
@pytest.fixture(scope="module")
def protected_real(real):
    material, passages, _ = real
    return material, passages, train_mod.protection(passages)


def test_every_protected_answer_is_out_of_trainings_reach(protected_real):
    """Each answerable development and sealed question's evidence is in the protected passages."""
    _, passages, protect = protected_real
    for g in evaluation.protected():
        if g.kind == "none":
            continue
        carrying = {i for i, p in enumerate(passages) if evaluation.carries(p, g)}
        assert carrying and carrying <= protect.passages, g.question


def test_round_two_keeps_no_asking_a_protected_question_is_answered_by(protected_real):
    material, _, protect = protected_real
    written = train_mod.write_askings(material)
    kept, dropped = train_mod.seal_askings(written, protect)
    assert kept and sum(dropped.values()) == len(written) - len(kept)
    assert {a.origin for a in kept} == {"address", "prose"}
    for a in kept:
        assert all(protect.guards(x) is None for x in a.addresses), a
        if a.section:
            own = protect.sections.get(train_mod._section_key(*a.section), set())
            assert not own & protect.passages, a
        assert not protect.too_close(a.text), a


def test_an_askings_units_never_come_from_a_protected_passage_or_its_own_section(protected_real):
    material, passages, protect = protected_real
    kept, _ = train_mod.seal_askings(train_mod.write_askings(material), protect)
    sample = train_mod.cap_askings(kept)[::40]
    rows = train_mod.asking_rows(Retriever(passages), sample, protect)
    assert rows and any(r[3].any() for r in rows)
    for i, units, x, y, _ask in rows:
        a = sample[i]
        own = (
            protect.sections.get(train_mod._section_key(*a.section), set()) if a.section else set()
        )
        assert x.shape == (len(units), len(train_mod.UNIT_FEATURES)) and len(y) == len(units)
        assert all(u.position not in protect.passages and u.position not in own for u in units)


def test_a_prose_asking_is_the_sentence_with_its_figure_taken_out(protected_real):
    material, _, _ = protected_real
    prose = [a for a in train_mod.write_askings(material) if a.origin == "prose"]
    assert prose
    for a in prose[:200]:
        assert " what " in f" {a.text} " and a.value not in a.text.split(), a
        assert a.addresses and all(": " in x for x in a.addresses)


# ------------------------------------------------------------------ round two: training
@pytest.fixture(scope="module")
def round_two(small):
    return train_mod.train_round_two(small), small


def test_round_two_never_scores_a_sealed_question(small, monkeypatch):
    sealed = {g.question for g in evaluation.SEALED}

    def guarded(measure):
        def run(fn, golds, *args, **kwargs):
            assert not sealed & {g.question for g in golds}, "training scored a sealed question"
            return measure(fn, golds, *args, **kwargs)

        return run

    monkeypatch.setattr(evaluation, "measure_retrieval", guarded(evaluation.measure_retrieval))
    monkeypatch.setattr(evaluation, "measure_answers", guarded(evaluation.measure_answers))
    record = train_mod.train_round_two(small)
    assert record["round"] == 2 and record["answer"]["questions"]["used"] > 0


def test_round_two_is_deterministic_and_chooses_inside_its_grids(round_two):
    record, material = round_two
    again = train_mod.train_round_two(material)
    assert {k: v for k, v in again.items() if k != "seconds"} == {
        k: v for k, v in record.items() if k != "seconds"
    }
    labels = [c["label"] for c in record["retrieval"]["candidates"]]
    assert labels[0] == DEFAULT.label() and len(labels) == 4
    for name in ("selected", "default"):
        _, problems = Settings.from_dict(record[name]["settings"])
        _, more = train_mod.Answerer.from_dict(record[name]["answer"])
        assert not problems and not more
    assert record["default"]["settings"] == DEFAULT.to_dict()
    assert record["answer"]["selected_model"] in ("prior", "fitted")


def test_the_fitted_answer_model_puts_an_answering_unit_first():
    """On made-up units where one feature marks the answer, the fit learns that feature."""
    rng = np.random.default_rng(3)
    askings, rows = [], []
    for i in range(60):
        x = rng.random((12, len(train_mod.UNIT_FEATURES)))
        y = np.zeros(12, dtype=bool)
        y[int(rng.integers(12))] = True
        x[y, 0] += 2.0  # the answer always has more coverage
        origin = "address" if i % 2 else "prose"
        askings.append(train_mod.Asking("q", "number", "f", ("a: b",), "1", origin))
        rows.append((i, [None] * 12, x, y, None))
    w = train_mod.fit_answerer(rows, askings, 1e-3)
    assert len(w) == len(train_mod.UNIT_FEATURES) + 1 and w[-1] == 0.0
    assert w[0] == max(w[:-1]) and all(np.isfinite(w))
    assert w == train_mod.fit_answerer(rows, askings, 1e-3), "the fit is deterministic"


# ------------------------------------------------------------------ round two: the sealed gate
def _two(selected: Settings, floor: float = 0.5) -> dict:
    return {
        "selected": {
            "settings": selected.to_dict(),
            "answer": train_mod.Answerer(None, floor).to_dict(),
        },
        "default": {
            "settings": DEFAULT.to_dict(),
            "answer": train_mod.Answerer(None, 0.6).to_dict(),
        },
    }


def _sealed_scores(monkeypatch, evidence: float, correct: float):
    """The default configuration scores 0.5 on the sealed set; anything else as told."""

    def retrieval(search, golds, k):
        v = 0.5 if search.__self__.settings == DEFAULT else evidence
        return dict.fromkeys(train_mod._RETRIEVAL, v) | {"questions": [], "missed": [], "n": 0}

    def judged(found, retriever, golds, floor):
        v = 0.5 if retriever.settings == DEFAULT else correct
        return dict.fromkeys(train_mod._HEADLINE, v) | {"by_kind": {}, "questions": []}

    monkeypatch.setattr(train_mod.evaluation, "measure_retrieval", retrieval)
    monkeypatch.setattr(train_mod, "judged", judged)
    monkeypatch.setattr(train_mod, "_found", lambda *_a, **_k: {})


def test_a_configuration_no_worse_on_the_sealed_set_is_adopted_whole(small, monkeypatch):
    _sealed_scores(monkeypatch, 0.6, 0.6)
    d = train_mod.adopt_round_two(_two(Settings(analyzer="rich", full_titles=True)), small)
    assert not d["adopted"]["is_default"] and d["adopted"]["settings"]["analyzer"] == "rich"
    assert d["adopted"]["answer"]["decline_coverage"] == 0.5
    assert all(d["sealed"]["no_worse_on"].values())


@pytest.mark.parametrize(
    ("evidence", "correct", "worse"),
    [(0.49, 0.6, "evidence"), (0.6, 0.49, "correct results")],
)
def test_a_configuration_worse_on_either_sealed_measure_is_not(
    small, monkeypatch, evidence, correct, worse
):
    _sealed_scores(monkeypatch, evidence, correct)
    d = train_mod.adopt_round_two(_two(Settings(analyzer="rich")), small)
    assert d["adopted"]["is_default"] and d["adopted"]["settings"] == DEFAULT.to_dict()
    assert d["adopted"]["answer"]["decline_coverage"] == 0.6, "the default configuration, whole"
    assert worse in d["sealed"]["verdict"]


def test_when_training_selects_the_defaults_the_sealed_set_is_read_once(small, monkeypatch):
    calls = []
    _sealed_scores(monkeypatch, 0.5, 0.5)
    measure = train_mod.evaluation.measure_retrieval

    def counted(*a, **k):
        calls.append(1)
        return measure(*a, **k)

    monkeypatch.setattr(train_mod.evaluation, "measure_retrieval", counted)
    record = _two(DEFAULT, 0.6)
    d = train_mod.adopt_round_two(record, small)
    assert len(calls) == 1 and d["adopted"]["is_default"]
    assert "selected the default" in d["sealed"]["verdict"]
    record["selected"]["answer"]["decline_coverage"] = 0.95
    with pytest.raises(ValueError):
        train_mod.adopt_round_two(record, small)


# ------------------------------------------------------------------ rounds and movement (step 39)
def _decision() -> dict:
    """A recorded decision of the round: the default configuration, as the gate wrote it."""
    from shironeko.assistant.answer import Answerer
    from shironeko.assistant.retrieval import DEFAULT

    return {
        "round": 2,
        "decided": "2026-10-25",
        "record": "the record it was taken on",
        "sealed_set": "the sealed set it read",
        "sealed": {
            "questions": 53,
            "verdict": "training selected the default configuration; it stands",
        },
        "adopted": {
            "settings": DEFAULT.to_dict(),
            "label": DEFAULT.label(),
            "answer": Answerer().to_dict(),
            "is_default": True,
        },
    }


def test_a_later_run_measures_the_adopted_configuration_and_does_not_decide_again(
    small, monkeypatch
):
    """With a decision recorded, a run on a grown record re-measures the recorded configuration and
    leaves the decision, its round and its date as they were (FL-27)."""
    recorded = _decision()
    monkeypatch.setattr(
        train_mod, "adopt_round_two", lambda *a, **k: pytest.fail("the gate decided again")
    )
    grown = Material(
        [
            *small.documents,
            (
                "Syn-09",
                "docs/syn/Syn-09-Grown.docx",
                [("heading grown", ["a page added since the decision."])],
            ),
        ],
        small.registers,
    )
    kept = train_mod.keep_round_two(recorded, grown)
    for key in ("round", "decided", "record", "sealed_set", "sealed", "adopted"):
        assert kept[key] == recorded[key], key
    m = kept["measured"]
    assert "evidence_at_k" in m["retrieval"] and "correct_results" in m["answers"]


def test_sealed_movement_is_reported_with_its_cause():
    """A record grown by passages holding no gold value moves the figures under 'the record grew',
    and a code change under 'the code changed' (FL-17)."""
    gold = next(g for g in evaluation.DEVELOPMENT if g.kind == "register")
    states = Passage(
        pid="r#0",
        source="reports/b2b7/x.json",
        kind="register",
        title="x",
        text="x",
        addresses=(gold.field,),
    )
    others = [
        Passage(
            pid=f"d#{i}",
            source="docs/x.docx",
            kind="document",
            title="t",
            text=f"nothing of the answer {i}",
        )
        for i in range(3)
    ]
    before = evaluation.copies_digest(evaluation.gold_copies([states], [gold]))
    after = evaluation.copies_digest(evaluation.gold_copies([states, *others], [gold]))
    assert before == after, "passages holding no gold value leave the gold's copies as they were"
    basis = {
        "generated": "2026-10-30",
        "figures": {"answers.correct_results": 0.5},
        "fingerprints": {"code": "c1", "copies": before, "record": "r1"},
    }
    grew = train_mod.movement(
        basis, {"answers.correct_results": 0.45}, {"code": "c1", "copies": after, "record": "r2"}
    )
    assert grew["cause"] == "the record grew while the code did not"
    assert grew["moved"] == {"answers.correct_results": {"before": 0.5, "now": 0.45}}
    coded = train_mod.movement(
        basis, {"answers.correct_results": 0.45}, {"code": "c2", "copies": after, "record": "r2"}
    )
    assert coded["cause"] == "the code changed"
    still = train_mod.movement(
        basis, {"answers.correct_results": 0.5}, {"code": "c1", "copies": after, "record": "r2"}
    )
    assert still["moved"] == {} and still["cause"] is None
