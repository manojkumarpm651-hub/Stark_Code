# ruff: noqa: E501
"""The assistant trains itself, on questions it writes from its own record -- in two rounds.

No person labels anything, nothing leaves the machine, and every choice is made on questions the
sealed set (shironeko.assistant.evaluation) never contributed to.

Round two (step 33), what the pipeline runs: ``train_round_two`` and ``adopt_round_two``.

  retrieval   the defaults and each other way of reading terms and titles -- light stemming, a
              document's whole name in its passages' titles -- measured on the development set by
              the precise definition; the most questions with their evidence in the first eight
              passages wins, then the highest mean reciprocal rank. Round one's written questions
              are scored beside them and reported, not used: round one found they do not track a
              person's.
  questions   for the answer step, two kinds: from a register field's address, worded by its
              value ('How many minimum cycles does the trial protocol duration record?'), and from
              prose -- a document sentence that prints a figure a register holds, asked in its own
              words with the figure taken out and its own section out of reach, so the answer is
              the field whose name the sentence seldom uses. Each sealed: none answered by a field,
              register section or passage a development or sealed question is answered by, none
              written from such a section, none close to one's words; and no unit of a protected
              passage enters training, as an answer or as a distractor.
  model       linear over the answer step's unit features, fitted to put an answering unit first
              -- a softmax over each question's units, both kinds weighing alike -- under three
              penalties, chosen on a quarter of the files held out; then the fitted model against
              the hand-written prior on the development set, each under the coverage floor that
              serves it best, the prior keeping its place unless beaten.
  gate        ``adopt_round_two`` reads the sealed set once: the selected configuration, whole,
              against the default one -- default retrieval, the prior, the floor the development
              set gives them -- adopted only if no worse on the evidence in the first eight
              passages and on correct results.

Round one (step 31), kept for its record (reports/b2b7/assistant/round_one.json): ``train`` and
``adopt``, which trained retrieval alone and were gated on the 25 questions that are now the
development set.

  questions   written from the record itself, three kinds, each with its answer known because
              of how it was written: from a register field's address ("trial protocol duration
              minimum cycles" -- answered by that field), from five words of a register value
              written in prose (answered by the field, or by any passage that restates it), and
              from five words of a sentence of a document (answered by the passages holding that
              sentence). Numbers are never among the words: a question asks for a figure, it
              does not quote it.
  split       by source file -- a quarter of the registers and a quarter of the documents held
              out -- so a setting is chosen on questions about three quarters of the record and
              confirmed on questions about files it never saw.
  search      in a fixed order, each step keeping a candidate only if it scores better than the
              one before on the training questions: BM25's constants and title weight; how the
              corpus is cut into passages; the constants again on the new cut; pseudo-relevance
              feedback; and a reranker, a logistic regression over six features of each of the
              first thirty candidates, fitted on the training questions. The score is mean
              reciprocal rank within the first eight passages -- what Claude reads -- averaged
              over the three kinds, so no kind outvotes the others.
  held out    every step the search kept is applied again, in order, on the held-out questions,
              and stays only if it raises their score there; what remains is selected only if it
              beats the defaults on them by at least 0.01.
  abstention  the share of a question's information the best passage must hold before Claude is
              asked: the largest threshold, at most a half, that would turn away no more than 1%
              of the held-out questions -- each given one word its answer does not use, since a
              real question is never phrased entirely in its answer's words.

The sealed questions never enter any of it. No question is written from a register section or a
document that one of them is answered from, none is kept whose answer is a passage one of theirs
is answered by, none whose words are close to one of theirs, and ``train`` never scores them.
``adopt`` reads them once, after every choice is made: the selected settings are adopted only if
they do no worse than the defaults on every headline measure of the sealed test, and the
abstention threshold only if it turns none of the sealed questions away. Otherwise the defaults
stand, and the register says so.

Deterministic: one seed, sorted inputs, and ties to the earlier candidate -- with the defaults
always first, so a tie keeps them.

    from shironeko.assistant.corpus import read_material
    from shironeko.assistant.train import adopt_round_two, train_round_two
    material = read_material()
    record = train_round_two(material)
    decision = adopt_round_two(record, material)
"""

from __future__ import annotations

import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import numpy as np

from shironeko.assistant import evaluation

# the answer step's own readers, shared so training reads a unit exactly as answering does
from shironeko.assistant.answer import (
    _AUX,
    _ENDS,
    _GENERIC,
    _SENTENCE,
    COVERAGE_GRID,
    POOL,
    PRIOR,
    TRIES,
    UNIT_FEATURES,
    Answerer,
    Asked,
    Found,
    _figures,
    _key_parts,
    _leaf_words,
    _number,
    _terms,
    _wordy,
    asked,
    read,
)
from shironeko.assistant.corpus import Material, Passage, _group, tokenize
from shironeko.assistant.index import STOP, Counts
from shironeko.assistant.retrieval import (
    DEFAULT,
    FEATURES,
    GRID,
    MAX_WEIGHT,
    TOP_K,
    Retriever,
    Settings,
    features,
)

SEED = 20261023
KINDS = ("address", "value", "document")
PER_SOURCE = 40  # questions of one kind written from one file, at most
SENTENCES_PER_SECTION = 2
SAMPLE = 5  # words drawn from a value or a sentence
KEY = 8  # opening words that identify the sentence answering a question
HELD_OUT = 0.25
MIN_GAIN = 0.01
FALSE_DECLINES = 0.01
NEAR = 0.5  # word overlap with a sealed question at which a written question is dropped


@dataclass(frozen=True)
class Question:
    """A question the assistant wrote for itself, and what answers it."""

    text: str
    kind: str  # "address", "value" or "document"
    source: str  # the file it was written from
    address: str = ""  # the register field that answers it
    sentence: tuple[str, ...] = ()  # the opening words of the sentence that answers it


def _words(text: str) -> list[str]:
    """The words a question could be asked in: no stop words, no numbers, each once, in order."""
    seen: set[str] = set()
    out: list[str] = []
    for t in tokenize(text):
        if t in STOP or t in seen or t[0].isdigit() or len(t) < 3:
            continue
        seen.add(t)
        out.append(t)
    return out


# ---------------------------------------------------------------------- writing questions
def write_questions(material: Material) -> list[Question]:
    """Every question the record yields, before any is dropped."""
    rng = np.random.default_rng([SEED, 1])
    out: list[Question] = []
    for src, facts in material.registers:
        stem = _words(Path(src).stem.replace("_", " "))
        for address, value in facts:
            key = address.partition(": ")[2]
            parts = [x for x in key.split(".") if not x.isdigit()][-2:]
            words = [w for w in _words(" ".join(parts).replace("_", " ")) if w not in stem]
            if len(words) >= 2:
                out.append(Question(" ".join(stem + words), "address", src, address=address))
            said = _words(value)
            if len(said) >= KEY and not value.lstrip().startswith(("[", "{")):
                pick = sorted(rng.choice(len(said), SAMPLE, replace=False))
                out.append(
                    Question(
                        " ".join(stem + [said[i] for i in pick]),
                        "value",
                        src,
                        address=address,
                        sentence=tuple(value.split()[:KEY]),
                    )
                )
    for _name, src, sections in material.documents:
        for _head, paras in sections:
            text = " ".join(" ".join(paras).split())
            sentences = [s for s in re.split(r"(?<=[.;:!?])\s+", text) if len(_words(s)) >= KEY]
            if not sentences:
                continue
            n = min(SENTENCES_PER_SECTION, len(sentences))
            for j in sorted(rng.choice(len(sentences), n, replace=False)):
                said = _words(sentences[j])
                pick = sorted(rng.choice(len(said), SAMPLE, replace=False))
                out.append(
                    Question(
                        " ".join(said[i] for i in pick),
                        "document",
                        src,
                        sentence=tuple(sentences[j].split()[:KEY]),
                    )
                )
    return out


def answers(passages: list[Passage], questions: list[Question]) -> list[set[int]]:
    """For each question, the passages that answer it under this cut of the corpus: those that
    hold its field, and those that hold its sentence."""
    by_address: dict[str, set[int]] = defaultdict(set)
    for i, p in enumerate(passages):
        for a in p.addresses:
            by_address[a].add(i)
    wanted = {q.sentence for q in questions if q.sentence}
    by_sentence: dict[tuple[str, ...], set[int]] = defaultdict(set)
    for i, p in enumerate(passages):
        w = p.text.split()
        for j in range(len(w) - KEY + 1):
            key = tuple(w[j : j + KEY])
            if key in wanted:
                by_sentence[key].add(i)
    out = []
    for q in questions:
        t: set[int] = set()
        if q.kind != "document":
            t |= by_address.get(q.address, set())
        if q.kind != "address":
            t |= by_sentence.get(q.sentence, set())
        out.append(t)
    return out


def seal(
    questions: list[Question], passages: list[Passage]
) -> tuple[list[Question], dict[str, int]]:
    """The questions that may be used: none that the sealed test could have contributed to."""
    addresses, documents = evaluation.sealed_targets()
    groups = {_group(a) for a in addresses}
    sealed_words = [set(_words(q)) for q in evaluation.sealed_questions()]
    counts = Counter(frozenset(q.text.split()) for q in questions if q.kind == "address")
    targets = answers(passages, questions)
    kept: list[Question] = []
    dropped: Counter[str] = Counter()
    for q, t in zip(questions, targets, strict=True):
        words = set(_words(q.text))
        if q.kind == "address" and counts[frozenset(q.text.split())] > 1:
            dropped["asks what another field's question asks"] += 1
        elif q.address and _group(q.address) in groups:
            dropped["written from a register section a sealed question is answered from"] += 1
        elif q.source in documents:
            dropped["written from a document a sealed question is answered by"] += 1
        elif not t:
            dropped["no passage holds its answer"] += 1
        elif any(
            passages[i].source in documents or addresses & set(passages[i].addresses) for i in t
        ):
            dropped["answered by a passage a sealed question is answered by"] += 1
        elif any(len(words & s) / max(len(words | s), 1) >= NEAR for s in sealed_words):
            dropped["too close to a sealed question's words"] += 1
        else:
            kept.append(q)
    return kept, dict(sorted(dropped.items()))


def cap(questions: list[Question]) -> list[Question]:
    """At most PER_SOURCE questions of each kind from one file, so no file outvotes the rest."""
    rng = np.random.default_rng([SEED, 2])
    groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, q in enumerate(questions):
        groups[(q.source, q.kind)].append(i)
    keep: set[int] = set()
    for key in sorted(groups):
        idx = groups[key]
        keep |= set(idx if len(idx) <= PER_SOURCE else rng.permutation(idx)[:PER_SOURCE].tolist())
    return [q for i, q in enumerate(questions) if i in keep]


def held_out_sources(questions: list[Question]) -> set[str]:
    """A quarter of the registers and a quarter of the documents, drawn once."""
    rng = np.random.default_rng([SEED, 3])
    held: set[str] = set()
    for docs in (False, True):
        group = sorted({q.source for q in questions if (q.kind == "document") == docs})
        n = max(1, round(len(group) * HELD_OUT)) if group else 0
        held |= {group[i] for i in rng.permutation(len(group))[:n]}
    return held


# ---------------------------------------------------------------------- scoring
class _Bench:
    """The questions, and each cut of the corpus they are scored on, built once."""

    def __init__(self, material: Material, questions: list[Question]):
        self.material = material
        self.questions = questions
        self.texts = [q.text for q in questions]
        self.kinds = np.array([q.kind for q in questions])
        self._cuts: dict[tuple, tuple[list[Passage], dict[str, Counts], list[set[int]]]] = {}

    def cut(
        self, facts: int, words: int, full_titles: bool = False
    ) -> tuple[list[Passage], dict[str, Counts], list[set[int]]]:
        key = (facts, words, full_titles)
        if key not in self._cuts:
            passages = self.material.passages(facts=facts, words=words, full_titles=full_titles)
            self._cuts[key] = (passages, {}, answers(passages, self.questions))
        return self._cuts[key]

    def retriever(self, s: Settings) -> Retriever:
        passages, counts, _ = self.cut(s.facts, s.words, s.full_titles)
        if s.analyzer not in counts:
            counts[s.analyzer] = Counts(passages, s.analyzer)
        return Retriever(passages, s, counts=counts[s.analyzer])

    def score(self, s: Settings, rows: np.ndarray) -> dict[str, Any]:
        targets = self.cut(s.facts, s.words, s.full_titles)[2]
        ranked = self.retriever(s).ranked([self.texts[i] for i in rows], TOP_K)
        rr = np.array(
            [
                next((1.0 / (n + 1) for n, (j, _) in enumerate(hits) if j in targets[i]), 0.0)
                for i, hits in zip(rows, ranked, strict=True)
            ]
        )
        kinds = self.kinds[rows]
        by_kind = {k: float(rr[kinds == k].mean()) for k in KINDS if (kinds == k).any()}
        return {
            "score": float(np.mean(list(by_kind.values()))) if by_kind else 0.0,
            "by_kind": {k: round(v, 4) for k, v in by_kind.items()},
            "found_in_first_8": round(float((rr > 0).mean()), 4) if len(rr) else 0.0,
            "n": len(rr),
        }


def _search(bench: _Bench, stage: str, candidates: list[Settings], rows, log: list) -> Settings:
    """The candidate that scores best on these questions; a tie keeps the earlier one."""
    best, top = candidates[0], -1.0
    for s in candidates:
        r = bench.score(s, rows)
        log.append(
            {
                "stage": stage,
                "settings": s.label(),
                "score": round(r["score"], 4),
                "by_kind": r["by_kind"],
            }
        )
        if r["score"] > top + 1e-12:
            best, top = s, r["score"]
    return best


def _constants(base: Settings) -> list[Settings]:
    return [
        replace(base, k1=k1, b=b, title_weight=tw)
        for tw in (base.title_weight, *[t for t in GRID["title_weight"] if t != base.title_weight])
        for k1 in (base.k1, *[x for x in GRID["k1"] if x != base.k1])
        for b in (base.b, *[x for x in GRID["b"] if x != base.b])
    ]


def fit_reranker(bench: _Bench, s: Settings, rows) -> tuple[float, ...] | None:
    """A logistic regression over FEATURES of each question's first thirty candidates: does this
    passage answer it. Fitted on the training questions whose answer is among their candidates."""
    from sklearn.linear_model import LogisticRegression

    plain = replace(s, reranker=None)
    retriever = bench.retriever(plain)
    targets = bench.cut(s.facts, s.words, s.full_titles)[2]
    xs, ys = [], []
    for i, (question, top, row) in zip(
        rows, retriever.candidates([bench.texts[i] for i in rows]), strict=True
    ):
        hit = [j in targets[i] for j in top]
        if not any(hit):
            continue  # a reranker can only reorder what was found
        xs.append(
            features(retriever.index, question, top, row, retriever.register, retriever.log_length)
        )
        ys.extend(hit)
    if not xs or len(set(ys)) < 2:
        return None
    model = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000)
    model.fit(np.vstack(xs), np.asarray(ys, dtype=int))
    weights = tuple(round(float(w), 6) for w in (*model.coef_[0], model.intercept_[0]))
    return weights if all(abs(w) <= MAX_WEIGHT for w in weights) else None


def _with_foreign_word(bench: _Bench, rows) -> list[str]:
    """Each question with one word added that its answer does not use: no real question is
    phrased entirely in its answer's words, and the threshold must not assume one is."""
    rng = np.random.default_rng([SEED, 4])
    passages = bench.cut(DEFAULT.facts, DEFAULT.words)[0]
    out = []
    for i in rows:
        own = set(bench.texts[i].split())
        for _ in range(20):
            pool = [
                w for w in _words(passages[int(rng.integers(len(passages)))].text) if w not in own
            ]
            if pool:
                out.append(f"{bench.texts[i]} {pool[int(rng.integers(len(pool)))]}")
                break
        else:
            out.append(bench.texts[i])
    return out


def threshold(bench: _Bench, s: Settings, rows) -> dict[str, Any]:
    """The largest abstention threshold that turns away at most FALSE_DECLINES of the held-out
    questions, each carrying one word its answer does not use."""
    retriever = bench.retriever(s)
    questions = _with_foreign_word(bench, rows)
    ranked = retriever.ranked(questions, TOP_K)
    cov = np.array(
        [retriever.coverage(q, [j for j, _ in h]) for q, h in zip(questions, ranked, strict=True)]
    )
    chosen = 0.0
    for t in GRID["abstain_below"]:
        if t > 0 and (cov < t).mean() <= FALSE_DECLINES:
            chosen = t
    return {
        "threshold": chosen,
        "held_out_turned_away": round(float((cov < chosen).mean()), 4) if chosen else 0.0,
        "coverage_quantiles": {
            f"p{q}": round(float(np.quantile(cov, q / 100)), 4) for q in (1, 5, 25, 50)
        }
        if len(cov)
        else {},
    }


# ---------------------------------------------------------------------- training
def train(material: Material) -> dict[str, Any]:
    """Write questions, choose settings on three quarters of the record, confirm them on the
    rest. Never reads the sealed test's answers or scores its questions."""
    t0 = time.time()
    written = write_questions(material)
    default_cut = material.passages()
    usable, dropped = seal(written, default_cut)
    questions = cap(usable)
    held = held_out_sources(questions)
    bench = _Bench(material, questions)
    train_rows = np.array([i for i, q in enumerate(questions) if q.source not in held])
    held_rows = np.array([i for i, q in enumerate(questions) if q.source in held])
    log: list[dict[str, Any]] = []

    # on the training questions, one step at a time, each kept only if it scores better
    s = _search(bench, "BM25 constants and title weight", _constants(DEFAULT), train_rows, log)
    cut = _search(
        bench,
        "how the corpus is cut",
        [replace(s, facts=f, words=w) for f in GRID["facts"] for w in GRID["words"]],
        train_rows,
        log,
    )
    if (cut.facts, cut.words) != (s.facts, s.words):
        cut = _search(bench, "BM25 constants on the new cut", _constants(cut), train_rows, log)
    s = cut
    s = _search(
        bench,
        "pseudo-relevance feedback",
        [s]
        + [
            replace(s, feedback=(m, n, w))
            for m in GRID["feedback_passages"]
            for n in GRID["feedback_terms"]
            for w in GRID["feedback_weight"]
        ],
        train_rows,
        log,
    )
    weights = fit_reranker(bench, s, train_rows)
    if weights is not None:
        s = _search(bench, "reranker", [s, replace(s, reranker=weights)], train_rows, log)
    searched = s

    # on the held-out questions, each step the search kept must earn its place again
    scored: dict[Settings, dict[str, Any]] = {}

    def held_score(x: Settings) -> dict[str, Any]:
        if x not in scored:
            r = bench.score(x, held_rows)
            scored[x] = {
                "score": r["score"],
                "by_kind": r["by_kind"],
                "found_in_first_8": r["found_in_first_8"],
            }
        return scored[x]

    def shown(x: Settings) -> dict[str, Any]:
        r = held_score(x)
        return {**r, "score": round(r["score"], 4)}

    kept = DEFAULT
    chain = [{"step": "defaults", "settings": kept.label(), **shown(kept)}]
    steps = [
        (
            "BM25 constants and title weight",
            lambda x: replace(x, k1=searched.k1, b=searched.b, title_weight=searched.title_weight),
        ),
        ("how the corpus is cut", lambda x: replace(x, facts=searched.facts, words=searched.words)),
        ("pseudo-relevance feedback", lambda x: replace(x, feedback=searched.feedback)),
        (
            "reranker",
            lambda x: (
                replace(x, reranker=fit_reranker(bench, x, train_rows)) if searched.reranker else x
            ),
        ),
    ]
    for name, step in steps:
        candidate = step(kept)
        if candidate == kept:
            chain.append({"step": name, "outcome": "not chosen on the training questions"})
            continue
        better = held_score(candidate)["score"] > held_score(kept)["score"] + 1e-12
        chain.append(
            {
                "step": name,
                "settings": candidate.label(),
                **shown(candidate),
                "outcome": "kept" if better else "dropped: no better on the held-out questions",
            }
        )
        if better:
            kept = candidate
    gain = held_score(kept)["score"] - held_score(DEFAULT)["score"]
    selected = kept if gain >= MIN_GAIN else DEFAULT

    def kind_counts(rows) -> dict[str, int]:
        c = Counter(questions[i].kind for i in rows)
        return {k: c.get(k, 0) for k in KINDS}

    examples = []
    for kind in KINDS:
        for i in [i for i in train_rows if questions[i].kind == kind][:2]:
            q = questions[i]
            examples.append(
                {
                    "kind": kind,
                    "question": q.text,
                    "answered_by": q.address or " ".join(q.sentence) + " ...",
                }
            )
    return {
        "seed": SEED,
        "questions": {
            "written": len(written),
            "dropped": dropped,
            "usable": len(usable),
            "used": len(questions),
            "training": kind_counts(train_rows),
            "held_out": kind_counts(held_rows),
            "held_out_sources": sorted(held),
            "per_source_cap": PER_SOURCE,
        },
        "examples": examples,
        "candidates": log,
        "searched": searched.to_dict(),
        "held_out": {
            "chain": chain,
            "gain_over_defaults": round(gain, 4),
            "min_gain": MIN_GAIN,
            "selected_is_the_defaults": selected == DEFAULT,
        },
        "selected": selected.to_dict(),
        "selected_label": selected.label(),
        "abstention": {
            "rule": f"the largest threshold of {', '.join(str(t) for t in GRID['abstain_below'] if t)} that turns away at most {FALSE_DECLINES:.0%} of the held-out questions, each given one word its answer does not use",
            "for_selected": threshold(bench, selected, held_rows),
            "for_defaults": threshold(bench, DEFAULT, held_rows),
        },
        "seconds": round(time.time() - t0, 1),
    }


# ---------------------------------------------------------------------- the sealed gate
def _headline(m: dict[str, Any]) -> dict[str, float]:
    return {
        "field_found_in_first_8": m["found_at_k"],
        "field_mean_reciprocal_rank": m["mean_reciprocal_rank"],
        "answer_found_in_first_8": m["answer_in_context"]["found_at_k"],
        "answer_mean_reciprocal_rank": m["answer_in_context"]["mean_reciprocal_rank"],
    }


def adopt(record: dict[str, Any], material: Material) -> dict[str, Any]:
    """Read the sealed test once, after every choice is made, and decide what the assistant runs.

    The selected settings are adopted only if they do no worse than the defaults on every headline
    measure of the sealed questions; the abstention threshold only if it turns none of them away.
    """
    selected, problems = Settings.from_dict(record["selected"])
    if problems:
        raise ValueError(f"training selected settings it cannot have tested: {problems}")

    def run(s: Settings) -> tuple[Retriever, dict[str, Any]]:
        r = Retriever(material.passages(facts=s.facts, words=s.words), s)
        return r, evaluation.measure(r.search, TOP_K)

    base_r, base_m = run(DEFAULT)
    sel_r, sel_m = (base_r, base_m) if selected == DEFAULT else run(selected)
    h0, h1 = _headline(base_m), _headline(sel_m)
    no_worse = {k: h1[k] >= h0[k] for k in h0}
    take = selected != DEFAULT and all(no_worse.values())
    settings, retriever, measured = (selected, sel_r, sel_m) if take else (DEFAULT, base_r, base_m)
    if selected == DEFAULT:
        verdict = "training found nothing that beat the defaults on the held-out questions; the defaults stand"
    elif take:
        verdict = "adopted: better on the held-out questions, and no worse than the defaults on any sealed measure"
    else:
        worse = [k for k, ok in no_worse.items() if not ok]
        verdict = f"not adopted: worse than the defaults on the sealed questions' {', '.join(worse)}; the defaults stand"

    tau = record["abstention"]["for_selected" if take else "for_defaults"]["threshold"]

    def coverage(questions: list[str]) -> list[float]:
        ranked = retriever.ranked(questions, TOP_K)
        return [
            round(retriever.coverage(q, [j for j, _ in h]), 4)
            for q, h in zip(questions, ranked, strict=True)
        ]

    on_topic = evaluation.sealed_questions()
    on_cov, off_cov = coverage(on_topic), coverage(evaluation.OFF_TOPIC_QUESTIONS)
    turned_away = [q for q, c in zip(on_topic, on_cov, strict=True) if c < tau]
    abstain = tau > 0 and not turned_away
    adopted = replace(settings, abstain_below=tau if abstain else 0.0)
    off_declined = [
        q
        for q, c in zip(evaluation.OFF_TOPIC_QUESTIONS, off_cov, strict=True)
        if c < adopted.abstain_below
    ]
    return {
        "sealed": {
            "defaults": h0,
            "selected": h1,
            "no_worse_on": no_worse,
            "verdict": verdict,
        },
        "abstention": {
            "threshold": tau,
            "adopted": abstain,
            "sealed_questions_turned_away": turned_away,
            "why": (
                "no threshold met the rule on the held-out questions"
                if tau == 0
                else "adopted: it turns none of the sealed questions away"
                if abstain
                else f"not adopted: it would turn away {len(turned_away)} sealed question(s)"
            ),
            "off_topic_declined": len(off_declined),
            "off_topic_asked": len(evaluation.OFF_TOPIC_QUESTIONS),
            "off_topic": [
                {"question": q, "coverage": c, "declined": c < adopted.abstain_below}
                for q, c in zip(evaluation.OFF_TOPIC_QUESTIONS, off_cov, strict=True)
            ],
            "sealed_coverage_lowest": min(on_cov) if on_cov else None,
        },
        "adopted": {
            "settings": adopted.to_dict(),
            "label": adopted.label(),
            "is_default_retrieval": not take,
        },
        "measured": measured,
        "measured_defaults": base_m,
    }


# ====================================================================== round two
ASKING_CAP = 120  # questions of one origin written from one file, at most
L2 = (1e-3, 1e-2, 1e-1)  # the answer model's penalties tried; held-out files choose
# a word after a figure that names the thing it counts is none of these
_NOT_A_NOUN = _ENDS | _AUX | _GENERIC
_SHARE_WORDS = {"share", "rate", "fraction", "pct", "percent", "proportion"}


@dataclass(frozen=True)
class Asking:
    """A question the assistant wrote for its answer step, and the fields whose value answers it."""

    text: str
    kind: str  # "number", "share", "bool" or "text": what it asks for
    source: str  # the file it was written from
    addresses: tuple[str, ...]  # the register fields that answer it
    value: str  # the answer, as the register holds it or as the sentence printed it
    origin: str  # "address": from a field's address; "prose": from a sentence printing a value
    head: str = ""  # prose: the word after the figure -- the thing it counts
    section: tuple[str, str] | None = None  # prose: (document, heading) it was written from


def _printed_forms(v: float) -> list[str]:
    """How a document may print a register's figure, specifically enough to find it by."""
    if float(v).is_integer():
        return [f"{int(v):,}", str(int(v))] if abs(v) >= 100 else []
    if abs(v) < 1:
        return [f"{v:.4f}", f"{v:.3f}", f"{v * 100:.1f}%"]
    if abs(v) < 100:
        return [f"{v:.2f}", f"{v:.1f}"]
    return [f"{round(v):,}", f"{round(v)}"]


def _canon(shown: str) -> str:
    return shown.replace(" ", "").replace("−", "-").lstrip("+")


def _digits(shown: str) -> int:
    return len("".join(c for c in shown if c.isdigit()).lstrip("0"))


def _section_key(src: str, head: str) -> tuple[str, str]:
    return src, head[:100]  # a passage's title may cut a long heading short


def write_askings(material: Material) -> list[Asking]:
    """Every question the answer step's training can use, before any is dropped.

    From an address: a field's last key and the two above it, worded by its value -- 'How many
    minimum cycles does the trial protocol duration record?'. From prose: a document sentence that
    prints a figure a register holds, to three or more significant digits, asked in the sentence's
    own words with the figure taken out. Its answer is the register field, whose name the
    sentence's words seldom use -- the gap a person's question has to cross too."""
    rng = np.random.default_rng([SEED, 5])
    out: list[Asking] = []
    for src, facts in material.registers:
        stem = Path(src).stem.replace("_", " ")
        for address, value in facts:
            parts = _key_parts(address)
            v = value.strip()
            if not parts or not v or v.startswith(("[", "{")) or v.endswith("..."):
                continue
            leaf = parts[-1].replace("_", " ")
            context = [w for p in parts[-3:-1] for w in p.replace("_", " ").split()]
            if len(context) > 1 and rng.random() < 0.4:
                context.pop(int(rng.integers(len(context))))
            where = " ".join(([stem] if rng.random() >= 0.4 else []) + context) or stem
            num = _number(v)
            if v.lower() in ("true", "false"):
                kind, text = "bool", f"Does the {where} hold that {leaf}?"
            elif num is not None:
                if float(num).is_integer() and num >= 0 and not 1990 <= num <= 2035:
                    kind, text = "number", f"How many {leaf} does the {where} record?"
                elif set(leaf.split()) & _SHARE_WORDS:
                    kind, text = "share", f"What share is the {leaf} of the {where}?"
                else:
                    kind, text = "number", f"What {leaf} value does the {where} give?"
            elif _wordy(v) and len(v.split()) <= 40:
                kind, text = "text", f"What is the {leaf} of the {where}?"
            else:
                continue
            out.append(Asking(text, kind, src, (address,), v, "address"))
    printed: dict[str, set[str]] = defaultdict(set)
    for _src, facts in material.registers:
        for address, value in facts:
            n = _number(value)
            if n is not None:
                for f in _printed_forms(n):
                    printed[f].add(address)
    for _name, src, sections in material.documents:
        for head, paras in sections:
            for sentence in _SENTENCE.split(" ".join(" ".join(paras).split())):
                words = sentence.split()
                if len(words) < KEY:
                    continue
                for _v, shown, at, pct in _figures(sentence):
                    addresses = printed.get(_canon(shown))
                    if _digits(shown) < 3 or at >= len(words) or not addresses:
                        continue
                    if len({_leaf_words(a) for a in addresses}) > 2:
                        continue  # too many fields print it to know which the sentence means
                    after = words[at + 1].strip(",.;:()").lower() if at + 1 < len(words) else ""
                    noun = after if after.isalpha() and after not in _NOT_A_NOUN else ""
                    kept = words[max(0, at - 14) : at] + words[at + 1 : at + 15]
                    # a sentence that prints its figure twice keeps the answer in the question
                    # however one of them is blanked -- Audit 03's "'505 MB' ... 505 was MiB",
                    # which the record reached on 27 October and a test caught
                    if any(
                        _canon(s) == _canon(shown) for _x, s, _i, _p in _figures(" ".join(kept))
                    ):
                        continue
                    text = " ".join(
                        words[max(0, at - 14) : at] + ["what"] + words[at + 1 : at + 15]
                    )
                    out.append(
                        Asking(
                            text,
                            "share" if pct else "number",
                            src,
                            tuple(sorted(addresses)),
                            shown,
                            "prose",
                            noun,
                            (src, head),
                        )
                    )
    return out


@dataclass
class Protection:
    """What training keeps away from: every protected question's answer, wherever the record
    holds it -- its fields, the register sections they sit in, and every passage carrying it."""

    fields: set[str]
    patterns: list[str]
    groups: set[str]
    passages: set[int]  # corpus positions, in the cut it was worked out on
    holding: dict[str, set[int]]
    sections: dict[tuple[str, str], set[int]]
    words: list[set[str]]

    def guards(self, address: str) -> str | None:
        """Why a field may not be trained on, or None."""
        if address in self.fields or any(fnmatchcase(address, p) for p in self.patterns):
            return "is a protected question's answer"
        if _group(address) in self.groups:
            return "written from a register section a protected question is answered from"
        if self.holding.get(address, set()) & self.passages:
            return "held in a passage a protected question is answered by"
        return None

    def too_close(self, text: str) -> bool:
        w = set(_words(text))
        return any(len(w & s) / max(len(w | s), 1) >= NEAR for s in self.words)


def protection(passages: list[Passage]) -> Protection:
    """What the development and sealed questions are answered by, in this cut of the corpus."""
    golds = [g for g in evaluation.protected() if g.kind != "none"]
    fields = {g.field for g in golds if g.field}
    patterns = [p for g in golds for p in g.also]
    addresses = {a for p in passages for a in p.addresses}
    groups = {_group(f) for f in fields} | {
        _group(a) for a in addresses if any(fnmatchcase(a, p) for p in patterns)
    }
    holding: dict[str, set[int]] = defaultdict(set)
    sections: dict[tuple[str, str], set[int]] = defaultdict(set)
    for i, p in enumerate(passages):
        for a in p.addresses:
            holding[a].add(i)
        if p.kind == "document":
            sections[_section_key(p.source, evaluation.heading(p))].add(i)
    carried = {i for i, p in enumerate(passages) if any(evaluation.carries(p, g) for g in golds)}
    return Protection(
        fields,
        patterns,
        groups,
        carried,
        dict(holding),
        dict(sections),
        [set(_words(g.question)) for g in evaluation.protected()],
    )


def seal_askings(askings: list[Asking], protect: Protection) -> tuple[list[Asking], dict[str, int]]:
    """The askings that may be used: none answered by a field, section or passage a protected
    question is answered by, none written from such a section, none close to one's words."""
    kept: list[Asking] = []
    dropped: Counter[str] = Counter()
    for a in askings:
        why = next((r for r in (protect.guards(x) for x in a.addresses) if r), None)
        if why is None and a.section:
            own = protect.sections.get(_section_key(*a.section), set())
            if own & protect.passages:
                why = "written from a section a protected question is answered by"
        if why is None and protect.too_close(a.text):
            why = "too close to a protected question's words"
        if why:
            dropped[why] += 1
        else:
            kept.append(a)
    return kept, dict(sorted(dropped.items()))


def seal_questions(
    questions: list[Question], passages: list[Passage], protect: Protection
) -> tuple[list[Question], dict[str, int]]:
    """Round one's retrieval questions, sealed as round two seals its own."""
    counts = Counter(frozenset(q.text.split()) for q in questions if q.kind == "address")
    kept: list[Question] = []
    dropped: Counter[str] = Counter()
    for q, t in zip(questions, answers(passages, questions), strict=True):
        why = None
        if q.kind == "address" and counts[frozenset(q.text.split())] > 1:
            why = "asks what another field's question asks"
        elif q.address and (why := protect.guards(q.address)):
            pass
        elif not t:
            why = "no passage holds its answer"
        elif t & protect.passages:
            why = "answered by a passage a protected question is answered by"
        elif protect.too_close(q.text):
            why = "too close to a protected question's words"
        if why:
            dropped[why] += 1
        else:
            kept.append(q)
    return kept, dict(sorted(dropped.items()))


def cap_askings(askings: list[Asking]) -> list[Asking]:
    """At most ASKING_CAP askings of each origin from one file, so no file outvotes the rest."""
    rng = np.random.default_rng([SEED, 6])
    groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, a in enumerate(askings):
        groups[(a.source, a.origin)].append(i)
    keep: set[int] = set()
    for key in sorted(groups):
        idx = groups[key]
        keep |= set(idx if len(idx) <= ASKING_CAP else rng.permutation(idx)[:ASKING_CAP].tolist())
    return [a for i, a in enumerate(askings) if i in keep]


def held_out_files(askings: list[Asking]) -> set[str]:
    """A quarter of the registers and a quarter of the documents, drawn once."""
    rng = np.random.default_rng([SEED, 7])
    held: set[str] = set()
    for registers in (True, False):
        group = sorted({a.source for a in askings if a.source.endswith(".json") == registers})
        n = max(1, round(len(group) * HELD_OUT)) if group else 0
        held |= {group[i] for i in rng.permutation(len(group))[:n]}
    return held


def _value(a: Asking) -> Any:
    """An asking's answer as a value: a flag, a number (a printed percentage as its share), or words."""
    v = a.value.strip()
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    n = _number(v.rstrip("%"))
    if n is not None:
        if v.endswith("%"):
            return n / 100
        return int(n) if float(n).is_integer() and "." not in v else n
    return v


def _answers_it(units: list, a: Asking) -> np.ndarray:
    """Which units answer an asking: its own fields; a field of the same name elsewhere holding
    the same value (the design register's copy of a cost figure); a sentence printing it."""
    v = _value(a)
    forms = [evaluation._norm(f) for f in evaluation.answer_forms(v)]
    leaves = {_leaf_words(x) for x in a.addresses}
    out = []
    for u in units:
        if u.kind == "fact":
            if u.address in a.addresses:
                out.append(True)
            elif _leaf_words(u.address) not in leaves or isinstance(v, bool):
                out.append(False)
            elif isinstance(v, (int, float)):
                out.append(_number(u.value) is not None and evaluation.states_number(u.value, v))
            else:
                nv = evaluation._norm(a.value)
                out.append(len(nv) >= 4 and evaluation._norm(u.value) == nv)
        else:
            t = evaluation._norm(u.text)
            out.append(bool(forms) and any(evaluation._has(t, f) for f in forms))
    return np.asarray(out, dtype=bool)


def _right(statement: str | None, a: Asking) -> bool:
    if statement is None:
        return False
    v = _value(a)
    if isinstance(v, bool):
        return evaluation._polarity(statement) is v
    if isinstance(v, (int, float)):
        return evaluation.states_number(statement, v)
    nv = evaluation._norm(v)
    return evaluation._has(
        evaluation._norm(statement), nv[:80].rsplit(" ", 1)[0] if len(nv) > 80 else nv
    )


def _asked(a: Asking, analyzer: str) -> Asked:
    """What an asking asks: as written, with its kind; prose counts the word after its figure."""
    base = asked(a.text, analyzer, a.kind)
    if a.origin != "prose":
        return base
    head = _terms(a.head, analyzer) if a.head else ()
    whole = isinstance(_value(a), int) and bool(head)
    return Asked(a.kind, base.terms, head[0] if head else "", whole, False)


def asking_rows(retriever: Retriever, askings: list[Asking], protect: Protection) -> list[tuple]:
    """Each asking's units from its first POOL passages -- none carrying a protected answer, and
    for prose none from its own section -- with their features and which of them answer it."""
    rows = []
    ranked = retriever.ranked([a.text for a in askings], POOL + 10)
    for i, (a, hits) in enumerate(zip(askings, ranked, strict=True)):
        own = protect.sections.get(_section_key(*a.section), set()) if a.section else set()
        hits = [(j, s) for j, s in hits if j not in protect.passages and j not in own][:POOL]
        units, scores = Answerer().gather(retriever, hits)
        if units:
            ask = _asked(a, retriever.index.analyzer)
            x = Answerer.features(a.text, units, retriever.index, scores, ask)
            rows.append((i, units, x, _answers_it(units, a), ask))
    return rows


def fit_answerer(rows: list[tuple], askings: list[Asking], l2: float) -> tuple[float, ...]:
    """The answer model fitted to put a unit that answers each question first: a softmax over each
    question's units, both origins weighing alike, penalised by l2. No intercept: it ranks nothing."""
    from scipy.optimize import minimize

    rs = [r for r in rows if r[3].any()]
    x = np.vstack([r[2] for r in rs])
    y = np.concatenate([r[3] for r in rs]).astype(float)
    sizes = np.array([len(r[3]) for r in rs])
    offsets = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    gid = np.repeat(np.arange(len(rs)), sizes)
    origin = np.array([askings[r[0]].origin for r in rs])
    share = {o: (origin == o).mean() for o in set(origin)}
    qw = np.array([0.5 / share[o] for o in origin]) if len(share) > 1 else np.ones(len(rs))
    n = len(rs)

    def loss(w: np.ndarray) -> tuple[float, np.ndarray]:
        s = x @ w
        e = np.exp(s - np.maximum.reduceat(s, offsets)[gid])
        z_all = np.add.reduceat(e, offsets)
        z_pos = np.add.reduceat(e * y, offsets)
        value = -np.sum(qw * (np.log(z_pos) - np.log(z_all))) / n + 0.5 * l2 * w @ w
        grad = -(x.T @ (qw[gid] * (e * y / z_pos[gid] - e / z_all[gid]))) / n + l2 * w
        return float(value), grad

    w = minimize(loss, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B").x
    return tuple(round(float(v), 6) for v in w) + (0.0,)


def asking_accuracy(
    rows: list[tuple], askings: list[Asking], weights, analyzer: str
) -> dict[str, float]:
    """The share of the askings, by origin, whose answer these weights read right."""
    scorer = Answerer(weights)
    out: dict[str, float] = {}
    for origin in ("address", "prose"):
        sub = [r for r in rows if askings[r[0]].origin == origin]
        right = 0
        for i, units, x, _y, ask in sub:
            z = scorer.scores(x)
            said = None
            for j in np.argsort(-z, kind="stable")[:TRIES]:
                said = read(ask, units[j], analyzer, units)
                if said is not None:
                    break
            right += _right(said, askings[i])
        out[origin] = round(right / len(sub), 4) if sub else 0.0
    return out


def _found(retriever: Retriever, golds: list, answerer: Answerer) -> dict[str, Found]:
    ranked = retriever.ranked([g.question for g in golds], POOL)
    return {
        g.question: answerer.answer(g.question, retriever, h)
        for g, h in zip(golds, ranked, strict=True)
    }


def judged(
    found: dict[str, Found], retriever: Retriever, golds: list, floor: float
) -> dict[str, Any]:
    """Every question judged by the precise definition, as if the floor were ``floor``: one whose
    passages hold less of it than that is declined."""

    def answer(q: str):
        f = found[q]
        if f.declined or f.coverage < floor:
            return None, []
        return f.statement, [retriever.passages[f.unit.position]]

    return evaluation.measure_answers(answer, golds)


_HEADLINE = (
    "correct_results",
    "fully_correct",
    "correct",
    "supported",
    "faithful",
    "declined_when_answerable",
    "declined_when_unanswerable",
    "by_kind",
)


def choose_floor(
    found: dict[str, Found], retriever: Retriever, golds: list
) -> tuple[float, list[dict]]:
    """The floor of COVERAGE_GRID that gives the most correct results; a tie keeps the lower --
    decline as little as the questions allow."""
    table = []
    for c in COVERAGE_GRID:
        m = judged(found, retriever, golds, c)
        table.append({"decline_coverage": c, **{k: m[k] for k in _HEADLINE}})
    best = max(table, key=lambda r: (r["correct_results"], -r["decline_coverage"]))
    return best["decline_coverage"], table


def retrieval_candidates() -> list[Settings]:
    """The defaults, then each other way of reading terms and titles -- the defaults first, so a
    tie keeps them."""
    return [
        replace(DEFAULT, analyzer=a, full_titles=t)
        for a in GRID["analyzer"]
        for t in GRID["full_titles"]
    ]


_RETRIEVAL = ("evidence_at_1", "evidence_at_3", "evidence_at_k", "evidence_mrr", "field_at_k")


def _examples(askings: list[Asking], held: set[str]) -> list[dict[str, Any]]:
    """One asking of each common kind and origin from the files fitted on, to show what they are
    like: an address question whose field has a name of two words or more, a prose one whose
    figure counts something."""
    out = []
    for origin, kinds in (("address", ("number", "text")), ("prose", ("number", "share"))):
        for kind in kinds:
            a = next(
                (
                    x
                    for x in askings
                    if x.origin == origin
                    and x.kind == kind
                    and x.source not in held
                    and (
                        x.head
                        if origin == "prose"
                        else len(_leaf_words(x.addresses[0]).split()) >= 3
                    )
                ),
                None,
            )
            if a is not None:
                out.append(
                    {
                        "origin": a.origin,
                        "kind": a.kind,
                        "question": a.text,
                        "answered_by": list(a.addresses),
                        "value": a.value,
                    }
                )
    return out


def train_round_two(material: Material) -> dict[str, Any]:
    """Round two: retrieval and the answer step chosen on the development set by the precise
    definition, the answer model fitted on questions the assistant writes. Never reads the sealed
    set's answers or scores its questions; ``adopt_round_two`` does that, once."""
    t0 = time.time()
    dev = evaluation.DEVELOPMENT

    # retrieval: each candidate on the development set; and, reported beside it, on round one's
    # written questions, resealed against every protected question. Round one found that what
    # ranks those best is not what ranks a person's questions best, so they inform and do not decide.
    default_cut = material.passages()
    written = write_questions(material)
    usable, dropped = seal_questions(written, default_cut, protection(default_cut))
    questions = cap(usable)
    bench = _Bench(material, questions)
    every = np.arange(len(questions))
    candidates = []
    for s in retrieval_candidates():
        m = evaluation.measure_retrieval(bench.retriever(s).search, dev, TOP_K)
        candidates.append(
            {
                "settings": s.to_dict(),
                "label": s.label(),
                "development": {k: m[k] for k in _RETRIEVAL},
                "development_missed": m["missed"],
                "written_questions": round(bench.score(s, every)["score"], 4),
            }
        )
    chosen = max(
        candidates,
        key=lambda c: (c["development"]["evidence_at_k"], c["development"]["evidence_mrr"]),
    )
    settings, _ = Settings.from_dict(chosen["settings"])

    # the answer step: questions written for it, sealed, a model fitted on three quarters of the
    # files and confirmed on the rest; then the prior and the fitted model on the development set
    retriever = bench.retriever(settings)
    analyzer = retriever.index.analyzer
    protect = protection(retriever.passages)
    written_a = write_askings(material)
    kept, dropped_a = seal_askings(written_a, protect)
    askings = cap_askings(kept)
    held = held_out_files(askings)
    rows = asking_rows(retriever, askings, protect)
    fit_rows = [r for r in rows if askings[r[0]].source not in held and r[3].any()]
    held_rows = [r for r in rows if askings[r[0]].source in held]
    fits = []
    for l2 in L2:
        w = fit_answerer(fit_rows, askings, l2)
        acc = asking_accuracy(held_rows, askings, w, analyzer)
        fits.append(
            {
                "l2": l2,
                "weights": w,
                "held_out": acc,
                "mean": round(float(np.mean(list(acc.values()))), 4),
            }
        )
    fitted = max(fits, key=lambda f: (f["mean"], f["l2"]))  # a tie takes the larger penalty
    prior_acc = asking_accuracy(held_rows, askings, PRIOR, analyzer)
    models = {}
    for name, w in (("prior", PRIOR), ("fitted", fitted["weights"])):
        found = _found(retriever, dev, Answerer(w))
        floor, table = choose_floor(found, retriever, dev)
        best = next(r for r in table if r["decline_coverage"] == floor)
        models[name] = {
            "weights": w,
            "decline_coverage": floor,
            "development": best,
            "floors": table,
        }
    model = (
        "fitted"
        if models["fitted"]["development"]["correct_results"]
        > models["prior"]["development"]["correct_results"]
        else "prior"
    )
    selected_answer = Answerer(models[model]["weights"], models[model]["decline_coverage"])

    # the configuration it is gated against: default retrieval, the prior, the floor that serves them
    base = bench.retriever(DEFAULT)
    found0 = _found(base, dev, Answerer(PRIOR))
    floor0, table0 = choose_floor(found0, base, dev)
    default_answer = Answerer(PRIOR, floor0)

    def kinds(sub: list[Asking]) -> dict[str, int]:
        c = Counter(f"{a.origin}: {a.kind}" for a in sub)
        return dict(sorted(c.items()))

    return {
        "round": 2,
        "seed": SEED,
        "retrieval": {
            "rule": (
                "of the defaults and each other way of reading terms and titles, the one with the most "
                "development questions whose evidence is in the first eight passages, then the highest "
                "mean reciprocal rank; a tie keeps the earlier, and the defaults are first. The score on "
                "round one's written questions is reported, not used: round one found it does not track "
                "a person's questions"
            ),
            "written_questions": {
                "written": len(written),
                "dropped": dropped,
                "used": len(questions),
            },
            "candidates": candidates,
            "selected": chosen["settings"],
            "selected_label": chosen["label"],
        },
        "answer": {
            "questions": {
                "written": kinds(written_a),
                "dropped": dropped_a,
                "used": len(askings),
                "fitted_on": len(fit_rows),
                "held_out": len(held_rows),
                "held_out_files": sorted(held),
                "answer_among_the_passages": round(
                    sum(r[3].any() for r in rows) / max(len(rows), 1), 4
                ),
                "per_file_cap": ASKING_CAP,
            },
            "examples": _examples(askings, held),
            "fits": [{"l2": f["l2"], "held_out": f["held_out"], "mean": f["mean"]} for f in fits],
            "fitted": {
                "l2": fitted["l2"],
                "weights": dict(zip((*UNIT_FEATURES, "intercept"), fitted["weights"], strict=True)),
            },
            "held_out": {"prior": prior_acc, "fitted": fitted["held_out"]},
            "development": {
                k: {kk: v for kk, v in m.items() if kk != "weights"} for k, m in models.items()
            },
            "rule": (
                "the fitted model only if it gives more correct results on the development set than the prior, "
                "each under the floor of the grid that serves it best; the floor that gives the most correct "
                "results, a tie keeping the lower"
            ),
            "selected_model": model,
        },
        "selected": {
            "settings": chosen["settings"],
            "label": chosen["label"],
            "answer": selected_answer.to_dict(),
        },
        "default": {
            "settings": DEFAULT.to_dict(),
            "label": DEFAULT.label(),
            "answer": default_answer.to_dict(),
            "development": next(r for r in table0 if r["decline_coverage"] == floor0),
            "floors": table0,
        },
        "seconds": round(time.time() - t0, 1),
    }


def adopt_round_two(record: dict[str, Any], material: Material) -> dict[str, Any]:
    """Read the sealed set once, after every choice is made, and decide what the assistant runs.

    The selected configuration -- retrieval settings, answer model and floor -- is adopted whole
    only if it does no worse than the default one on the sealed questions' evidence in the first
    eight passages and on their correct results; otherwise the default configuration stands."""
    problems: list[str] = []
    configs = {}
    for name in ("selected", "default"):
        s, p1 = Settings.from_dict(record[name]["settings"])
        a, p2 = Answerer.from_dict(record[name]["answer"])
        problems += p1 + p2
        configs[name] = (s, a)
    if problems:
        raise ValueError(f"training recorded a configuration it cannot have tested: {problems}")
    sealed = evaluation.SEALED
    measured: dict[str, dict[str, Any]] = {}
    for name, (s, a) in configs.items():
        if (
            name == "default"
            and configs["default"][0] == configs["selected"][0]
            and configs["default"][1].to_dict() == configs["selected"][1].to_dict()
        ):
            measured["default"] = measured["selected"]
            continue
        r = Retriever(material.passages(facts=s.facts, words=s.words, full_titles=s.full_titles), s)
        ret = evaluation.measure_retrieval(r.search, sealed, TOP_K)
        ans = judged(_found(r, sealed, a), r, sealed, a.decline_coverage)
        measured[name] = {"retrieval": ret, "answers": ans}
    same = measured["default"] is measured["selected"]
    sel, base = measured["selected"], measured["default"]
    no_worse = {
        "evidence_in_the_first_8": sel["retrieval"]["evidence_at_k"]
        >= base["retrieval"]["evidence_at_k"],
        "correct_results": sel["answers"]["correct_results"] >= base["answers"]["correct_results"],
    }
    take = not same and all(no_worse.values())
    if same:
        verdict = "training selected the default configuration; it stands"
    elif take:
        verdict = "adopted: no worse than the default configuration on the sealed questions' evidence in the first eight or their correct results"
    else:
        worse = [k.replace("_", " ") for k, ok in no_worse.items() if not ok]
        verdict = f"not adopted: worse than the default configuration on the sealed questions' {' and '.join(worse)}; the default configuration stands"
    name = "selected" if take else "default"
    s, a = configs[name]

    def headline(m: dict[str, Any]) -> dict[str, Any]:
        return {
            **{k: m["retrieval"][k] for k in _RETRIEVAL},
            **{k: m["answers"][k] for k in _HEADLINE},
        }

    return {
        "sealed": {
            "questions": len(sealed),
            "selected": headline(sel),
            "default": headline(base),
            "no_worse_on": no_worse,
            "verdict": verdict,
        },
        "adopted": {
            "settings": s.to_dict(),
            "label": s.label(),
            "answer": a.to_dict(),
            "is_default": not take,
        },
        "measured": measured[name],
    }


def keep_round_two(recorded: dict[str, Any], material: Material) -> dict[str, Any]:
    """A later run of a decided round (FL-27): the configuration the gate adopted, measured on the
    sealed set as the record stands now, beside the decision -- which is not taken again. Its
    verdict, its round and its date stay as they were; a new decision is a new round, with a fresh
    sealed set."""
    s, p1 = Settings.from_dict(recorded["adopted"]["settings"])
    a, p2 = Answerer.from_dict(recorded["adopted"]["answer"])
    if p1 or p2:
        raise ValueError(f"the decision recorded a configuration this code cannot run: {p1 + p2}")
    sealed = evaluation.SEALED
    r = Retriever(material.passages(facts=s.facts, words=s.words, full_titles=s.full_titles), s)
    measured = {
        "retrieval": evaluation.measure_retrieval(r.search, sealed, TOP_K),
        "answers": judged(_found(r, sealed, a), r, sealed, a.decline_coverage),
    }
    return {**recorded, "measured": measured}


# The causes a sealed figure can move for, in the order they are looked for: the code that runs,
# then the passages that state the answers, then the rest of the record (FL-17).
MOVEMENT_CAUSES = (
    "the code changed",
    "the gold's copies changed",
    "the record grew while the code did not",
)


def movement(
    before: dict[str, Any] | None, figures: dict[str, Any], fingerprints: dict[str, str]
) -> dict[str, Any]:
    """Every sealed figure beside the last run's, and the cause of any that moved (FL-17):
    ``before`` is what the last run recorded -- its figures and its fingerprints of the code, the
    gold's copies and the record."""
    if not before or not before.get("figures"):
        return {"compared_with": None, "moved": {}, "cause": None}
    was, prints = before["figures"], before.get("fingerprints", {})
    moved = {
        k: {"before": was[k], "now": v} for k, v in figures.items() if k in was and was[k] != v
    }
    changed = [k for k in ("code", "copies", "record") if fingerprints.get(k) != prints.get(k)]
    cause = None
    if moved:
        if "code" in changed:
            cause = MOVEMENT_CAUSES[0]
        elif "copies" in changed:
            cause = MOVEMENT_CAUSES[1]
        elif "record" in changed:
            cause = MOVEMENT_CAUSES[2]
        else:
            cause = "nothing it reads changed, so the measurement itself did"
    return {
        "compared_with": before.get("generated"),
        "moved": moved,
        "changed": changed,
        "cause": cause,
    }


__all__ = [
    "FEATURES",
    "MOVEMENT_CAUSES",
    "KINDS",
    "Asking",
    "Protection",
    "Question",
    "adopt",
    "adopt_round_two",
    "answers",
    "asking_accuracy",
    "asking_rows",
    "cap",
    "cap_askings",
    "choose_floor",
    "fit_answerer",
    "fit_reranker",
    "held_out_files",
    "held_out_sources",
    "judged",
    "keep_round_two",
    "movement",
    "protection",
    "retrieval_candidates",
    "seal",
    "seal_askings",
    "seal_questions",
    "threshold",
    "train",
    "train_round_two",
    "write_askings",
    "write_questions",
]
