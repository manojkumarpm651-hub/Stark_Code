# ruff: noqa: E501
"""The answer itself: the figure, the yes or no, the date, or the sentence that says it -- or nothing.

Retrieval returns passages, and a question wants an answer. This reads the passages retrieval
returned as units -- each register fact on a line of its own, each register value a document
cites as 'address = value', each document sentence -- scores every unit against the question, and
takes the answer from the best one the question's kind can be read from:

  a figure     a fact's value, or the figure in a sentence nearest the thing the question counts
               ('how many cycles' looks beside 'cycles'); a share prefers a percentage or a
               fraction, a count a whole number, and neither takes a year or a day of the month
  yes or no    a register's true or false
  a date       a date the unit prints
  a finding    a fact written in words, or the sentence and what follows it, to a short paragraph

A unit's score is a linear model over UNIT_FEATURES. PRIOR is the model as written by hand, from
what the development questions got wrong; shironeko.assistant.train fits another on questions the
assistant writes for itself, and the register records which one the sealed gate let through.

It declines -- 'The record does not say' -- when the passages retrieved hold too little of the
question (the best of the first eight holds less of its information than the adopted floor), or
when none of the best units states anything of the kind asked for. A question the record does not
answer has no correct answer but that, however near a passage comes.

Offline, and the same whether or not Claude is asked: with a key, Claude writes the answer and
this one is recorded beside it.

    from shironeko.assistant.answer import adopted_answerer
    answerer, note = adopted_answerer()
    found = answerer.answer(question, retriever, retriever.ranked([question], POOL)[0])
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np

from shironeko.assistant.corpus import Passage
from shironeko.assistant.index import analyse
from shironeko.assistant.retrieval import REGISTER, TOP_K

KINDS = ("number", "share", "bool", "date", "text")
UNIT_FEATURES = (
    "coverage",  # the question's information, by idf, that the unit holds
    "heading_coverage",  # ... that its passage's title holds
    "reciprocal_rank",  # one over its passage's place in what retrieval returned
    "fact",  # a register fact rather than a sentence
    "typed",  # it holds something of the kind asked for
    "near",  # that thing sits close to the question's words
    "bigrams",  # the question's adjacent word pairs it keeps together
    "key_coverage",  # a fact's question information held in its address
    "length",  # its length, on a log scale
    "passage_score",  # its passage's retrieval score, over the best one's
    "target",  # the thing the question asks for -- 'how many cycles' -- is what it gives
    "echo",  # the share of what it says that only repeats the question
)
# The model as written by hand: coverage, type and target first, an echo of the question against.
# One weight per feature, then the intercept -- which moves every score alike, so ranks no unit.
PRIOR = (4.0, 1.0, 1.0, 0.3, 2.0, 1.0, 1.0, 1.0, 0.0, 1.0, 1.5, -2.0, 0.0)
MAX_WEIGHT = 50.0  # a register weight beyond this was never fitted, and is refused
# The floors training may choose between: the share of a question's information the best of the
# first eight passages must hold before an answer is read. A floor outside these was never tested.
COVERAGE_GRID = (0.0, 0.3, 0.4, 0.5, 0.6, 0.7)
DEFAULT_COVERAGE = 0.0
POOL = 20  # passages the answer is looked for in
MAX_WORDS = 70  # a longer unit is cut into windows
PARAGRAPH = (45, 90)  # a finding read from sentences runs on to the first, and stops by the second
TRIES = 5  # units tried, best first, before declining for want of a readable answer
DECLINE = "The record does not say"

_BOOL_START = {
    "is",
    "are",
    "was",
    "were",
    "do",
    "does",
    "did",
    "can",
    "could",
    "should",
    "has",
    "have",
    "will",
    "would",
}
_SHARE = re.compile(
    r"\b(share|proportion|percentage|fraction|per ?cent|how often|what part|rate of)\b"
)
# a figure's noun may come a few words after 'what': 'what relative change', 'what top-decile gap'
_NUMBER_CUE = re.compile(
    r"\b(how (many|much|large|long|big|high|low|old|far)|by how|within how|above how|below how|"
    r"what (\w+ ){0,3}(number|count|total|amount|size|value|figure|score|auc|gap|threshold|change|ratio|level|mean|median|average|slope|effect)|"
    r"what is the (\w+ ){0,2}(number|count|total|amount|size|value|figure|score|auc|gap|threshold|smallest|largest|mean|median|average))\b"
)
_DATE_CUE = re.compile(
    r"^(on what date|what date|which date|when did|when was|when were|on which day)\b"
)
_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
_DATE = re.compile(
    rf"\b\d{{1,2}} ({_MONTHS}) \d{{4}}\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b({_MONTHS}) \d{{1,2}},? \d{{4}}\b|\b\d{{1,2}} ({_MONTHS})\b",
    re.I,
)
_FIGURE = re.compile(r"(?<![\w.\-])[-−]?\d[\d,]*(?:\.\d+)?(?:\s?%)?")
_SENTENCE = re.compile(r"(?<=[.!?;])\s+(?=[A-Z0-9(])")
# a number after one of these names a thing -- step 15, phase 3, table 2 -- rather than counting
_LABELS = {
    "step",
    "steps",
    "phase",
    "stage",
    "track",
    "section",
    "table",
    "figure",
    "round",
    "draw",
    "seed",
    "version",
    "fy",
    "cycle",
    "run",
    "part",
    "row",
    "check",
    "gate",
}
# what a question asks for ends at its verb or its first preposition: 'what relative change | in'
_AUX = frozenset(
    {
        "is",
        "are",
        "was",
        "were",
        "do",
        "does",
        "did",
        "can",
        "could",
        "should",
        "must",
        "will",
        "would",
        "may",
        "might",
        "has",
        "have",
        "had",
        "makes",
        "make",
        "made",
        "gives",
        "give",
        "needs",
        "need",
    }
)
_ENDS = frozenset(
    {
        "of",
        "in",
        "on",
        "for",
        "to",
        "at",
        "by",
        "from",
        "with",
        "a",
        "an",
        "the",
        "that",
        "which",
        "who",
        "per",
        "before",
        "after",
        "than",
        "as",
    }
)
# words that name the kind of answer, not the thing: 'what share of invoices' asks for a share of something
_GENERIC = frozenset(
    {
        "share",
        "proportion",
        "percentage",
        "fraction",
        "number",
        "count",
        "total",
        "amount",
        "value",
        "figure",
        "rate",
        "level",
        "size",
        "times",
        "fold",
        "date",
        "day",
        "month",
        "year",
    }
)
# a register value a document cites: 'studies/cost.json: gate_g2.verdict = Split. ...'
_ADDRESS = r"(?:[a-z0-9_]+/)*[a-z0-9_]+\.json: [A-Za-z0-9_.\-]+"
_CITED = re.compile(
    rf"({_ADDRESS}) = (.*?)(?=; (?:{_ADDRESS}|module: )| [A-Z]{{1,3}}-\d+ \| | [A-Z][a-z]+(?: [a-z/]+){{0,3}} \| |$)"
)
_PAIR = re.compile(r"'([A-Za-z0-9_]+)': ([^,{}]+)")


def _norm(text: str) -> str:
    return " ".join(text.replace("-", " ").replace("’", "'").lower().split())


@cache
def _terms(text: str, analyzer: str) -> tuple[str, ...]:
    """A text's terms, worked out once: the same units are scored for many questions."""
    return tuple(analyse(text, analyzer))


def question_kind(question: str) -> str:
    """What the question wants: a figure, a share, yes or no, a date, or a finding."""
    s = _norm(question)
    words = s.split()
    # 'Is the list worth more as A or as B?' asks which, not whether
    if words and words[0] in _BOOL_START and not re.search(r"\b\w+ or (as |the |a )?\w+", s):
        return "bool"
    if _DATE_CUE.search(s):
        return "date"
    if _SHARE.search(s) and not s.startswith(("why", "which", "what does", "what did")):
        return "share"
    if _NUMBER_CUE.search(s):
        return "number"
    return "text"


def target(question: str) -> tuple[str, ...]:
    """The thing a question asks for, as written: 'how many cycles must ...' asks for cycles,
    'what top-decile calibration gap makes ...' for a decile calibration gap. Empty when the
    question asks what something does or says, why, or when."""
    s = _norm(question).rstrip("?.! ")
    m = re.search(r"\b(how many|how much|what|which)\s+(.*)$", s)
    if not m:
        return ()
    rest = [w.removesuffix("'s").strip(",;:'\"") for w in m.group(2).split()]
    if m.group(1) in ("what", "which") and rest[:1] and rest[0] in ("is", "are", "was", "were"):
        if not rest[1:2] or rest[1] not in ("the", "a", "an"):
            return ()
        rest = rest[2:]
    out: list[str] = []
    for w in rest:
        if w in _AUX or w in _ENDS or (not out and w.endswith("ed")):
            break
        out.append(w)
    while out and out[-1] in _GENERIC:
        out.pop()
    return tuple(out[-3:])


@dataclass(frozen=True)
class Unit:
    """One answerable piece of a passage: a register fact, or a document sentence."""

    text: str  # what is shown and quoted
    match: str  # what is matched against the question
    position: int  # the passage's place in the corpus
    rank: int  # the passage's place in what retrieval returned, from 1
    kind: str  # "fact" or "sentence"
    address: str = ""  # a fact's register address
    value: str = ""  # a fact's value
    order: int = 0  # the unit's place within its passage


def _key_parts(address: str) -> list[str]:
    return [k for k in address.partition(": ")[2].split(".") if k and not k.isdigit()]


def _key_words(address: str) -> str:
    name = address.partition(": ")[0]
    stem = name.rsplit("/", 1)[-1].removesuffix(".json")
    return f"{stem} " + " ".join(k.replace("_", " ") for k in _key_parts(address))


def _leaf_words(address: str) -> str:
    """The last two parts of a fact's address: what the fact is a value of."""
    return " ".join(k.replace("_", " ") for k in _key_parts(address)[-2:])


def cited(text: str) -> list[tuple[str, str]]:
    """The register values a document's text cites as 'address = value' -- Design 01's table of
    what set each requirement, a decision's evidence line -- with a cited dictionary's entries
    as values of their own."""
    out: list[tuple[str, str]] = []
    for address, value in _CITED.findall(text):
        value = value.strip().rstrip(";").strip()
        if value.startswith("{"):
            out.extend(
                (f"{address}.{k}", v.strip().rstrip("}").strip()) for k, v in _PAIR.findall(value)
            )
        elif value:
            out.append((address, value))
    return out


def units_of(p: Passage, position: int, rank: int) -> list[Unit]:
    """A passage's units: each fact on a line of its own, or each sentence of a document's text
    and each register value it cites."""
    lines = p.text.split("\n")
    out: list[Unit] = []
    if p.kind == "register":
        for i, (address, line) in enumerate(
            zip(p.addresses, lines[1 : 1 + len(p.addresses)], strict=False)
        ):
            value = line.partition(": ")[2]
            words = _key_words(address)
            out.append(
                Unit(
                    f"{words}: {value}",
                    f"{p.title} {words} {value}",
                    position,
                    rank,
                    "fact",
                    address,
                    value,
                    i,
                )
            )
        return out
    # a document passage opens with its heading on a line of its own; one with a single line has none
    body = " ".join(" ".join(lines[1:] if len(lines) > 1 else lines).split())
    order = 0
    for sentence in _SENTENCE.split(body):
        words = sentence.split()
        for start in range(0, max(len(words), 1), MAX_WORDS):
            piece = " ".join(words[start : start + MAX_WORDS])
            if piece:
                out.append(Unit(piece, piece, position, rank, "sentence", order=order))
                order += 1
    for address, value in cited(body):
        words = _key_words(address)
        out.append(
            Unit(
                f"{words}: {value}",
                f"{p.title} {words} {value}",
                position,
                rank,
                "fact",
                address,
                value,
                order,
            )
        )
        order += 1
    return out


@cache
def _figures(text: str) -> tuple[tuple[float, str, int, bool], ...]:
    """Each figure a text prints that could be an answer: its value, as printed, its word
    position, and whether it is a share. Left out: ids (FL-8, R-8), a document's number
    (Trial 01), labels (step 15), years, and the day of a date."""
    dates = [m.span() for m in _DATE.finditer(text)]
    out = []
    for m in _FIGURE.finditer(text):
        tok = m.group(0)
        num = tok.rstrip("% ").replace(",", "").replace("−", "-")
        try:
            v = float(num)
        except ValueError:
            continue
        if "." not in num and "," not in tok and 1900 <= abs(v) <= 2100 and not tok.endswith("%"):
            continue  # a year
        if re.fullmatch(r"0\d", num):
            continue  # a document's number: Trial 01, Design 03
        if any(a <= m.start() < b for a, b in dates):
            continue  # the day of a date
        head = text[: m.start()]
        before = head.split()
        # '(9.0%)': the figure is in the word its bracket opens, not in a word of its own
        joined = bool(head) and not head[-1].isspace()
        at = len(before) - 1 if joined else len(before)
        previous = before[at - 1] if at >= 1 else ""
        if previous.lower().strip("(,;:") in _LABELS:
            continue
        pct = tok.rstrip().endswith("%")
        out.append((v, tok.strip(), at, pct or 0 < abs(v) < 1))
    return tuple(out)


def _fmt(v: float) -> str:
    if float(v).is_integer():
        return f"{int(v):,}"
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 100:
        return f"{v:,.1f}"
    return f"{v:.4g}"


def _number(value: str) -> float | None:
    try:
        return float(value.replace(",", "").strip())
    except ValueError:
        return None


def _wordy(value: str) -> bool:
    """A value written in words, not a flag or a bare number."""
    v = value.strip()
    return (
        any(c.isalpha() for c in v)
        and v.lower() not in ("true", "false", "none", "null")
        and _number(v) is None
    )


@dataclass(frozen=True)
class Asked:
    """What a question asks, worked out once: its kind, its terms, and the thing it counts."""

    kind: str
    terms: tuple[str, ...]
    head: str  # the analysed last word of the target, or ""
    counts: bool  # 'how many X' wants a whole number ('how many times' does not)
    year: bool  # the question asks for a year


def asked(question: str, analyzer: str, kind: str | None = None) -> Asked:
    k = kind or question_kind(question)
    q = tuple(dict.fromkeys(_terms(question, analyzer)))
    t = target(question)
    head = _terms(t[-1], analyzer) if t else ()
    s = _norm(question)
    counts = bool(re.search(r"\bhow many\b", s)) and not re.search(r"\bhow many (times|fold)\b", s)
    return Asked(
        k,
        q,
        head[0] if head else "",
        counts,
        bool(re.search(r"\b(what|which) (fiscal )?year\b", s)),
    )


@dataclass
class Found:
    """What the answerer found: the answer -- or None, declining -- the unit it rests on, and,
    when it declines, why: 'nothing retrieved', 'too little of the question', 'nothing readable'."""

    statement: str | None
    unit: Unit | None
    score: float
    kind: str
    tried: int = 0
    scores: list[float] = field(default_factory=list)
    coverage: float = 0.0  # of the question, by the best of the first eight passages
    why: str = ""

    @property
    def declined(self) -> bool:
        return self.statement is None


class Answerer:
    """Scores units and reads the answer from the best one, or declines."""

    def __init__(
        self, weights: tuple[float, ...] | None = None, decline_coverage: float = DEFAULT_COVERAGE
    ):
        self.weights = tuple(float(w) for w in weights) if weights is not None else PRIOR
        if len(self.weights) != len(UNIT_FEATURES) + 1:
            raise ValueError(
                f"{len(self.weights)} weights for {len(UNIT_FEATURES)} features and an intercept"
            )
        self.decline_coverage = float(decline_coverage)

    def to_dict(self) -> dict[str, Any]:
        return {
            "weights": dict(
                zip((*UNIT_FEATURES, "intercept"), (round(w, 6) for w in self.weights), strict=True)
            ),
            "decline_coverage": self.decline_coverage,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> tuple[Answerer, list[str]]:
        """An answerer from a register, checked as data: weights for exactly these features, each
        finite and within MAX_WEIGHT, and a floor from COVERAGE_GRID. What fails is replaced by
        the prior or the default, and named."""
        problems: list[str] = []
        weights: tuple[float, ...] | None = None
        w = d.get("weights") if isinstance(d, dict) else None
        names = (*UNIT_FEATURES, "intercept")
        if w is not None:
            if not isinstance(w, dict) or sorted(w) != sorted(names):
                problems.append(
                    "answer weights name other features than the answerer reads; the prior stands"
                )
            elif not all(
                isinstance(w[k], (int, float))
                and not isinstance(w[k], bool)
                and math.isfinite(w[k])
                and abs(w[k]) <= MAX_WEIGHT
                for k in names
            ):
                problems.append(
                    f"an answer weight is not a number within {MAX_WEIGHT:g}; the prior stands"
                )
            else:
                weights = tuple(float(w[k]) for k in names)
        c = d.get("decline_coverage", DEFAULT_COVERAGE) if isinstance(d, dict) else DEFAULT_COVERAGE
        if c not in COVERAGE_GRID or isinstance(c, bool):
            problems.append(f"decline_coverage {c!r} was never tested; {DEFAULT_COVERAGE} stands")
            c = DEFAULT_COVERAGE
        return cls(weights, c), problems

    # ------------------------------------------------------------------ the units' view
    @staticmethod
    def features(
        question: str,
        units: list[Unit],
        index,
        passage_scores: dict[int, float],
        ask: Asked | None = None,
    ) -> np.ndarray:
        """One row per unit, one column per UNIT_FEATURES. Training and answering both call this;
        training passes what its question was written to ask."""
        if not units:
            return np.zeros((0, len(UNIT_FEATURES)))
        analyzer = index.analyzer
        a = ask or asked(question, analyzer)
        q = list(a.terms)
        qs = set(q)
        idf = {
            t: (float(index.idf[index.vocab[t]]) if t in index.vocab else index.unknown_idf)
            for t in q
        }
        total = sum(idf.values()) or 1.0
        pairs = list(zip(q, q[1:], strict=False))
        best_passage = max(passage_scores.values()) if passage_scores else 1.0
        heads: dict[int, set[str]] = {}
        rows = []
        for u in units:
            toks = _terms(u.match, analyzer)
            have = set(toks)
            if u.position not in heads:
                heads[u.position] = set(_terms(index.passages[u.position].title, analyzer))
            head = heads[u.position]
            key = set(_terms(_key_words(u.address), analyzer)) if u.kind == "fact" else set()
            cov = sum(idf[t] for t in q if t in have) / total
            hcov = sum(idf[t] for t in q if t in head) / total
            kcov = sum(idf[t] for t in q if t in key) / total if key else 0.0
            adjacent = set(zip(toks, toks[1:], strict=False))
            bigrams = sum(1 for x, y in pairs if (x, y) in adjacent) / len(pairs) if pairs else 0.0
            typed, near = _typed(a, u, analyzer)
            said = set(_terms(u.value if u.kind == "fact" else u.text, analyzer))
            echo = len(said & qs) / len(said) if said else 0.0
            rows.append(
                [
                    cov,
                    hcov,
                    1.0 / u.rank,
                    1.0 if u.kind == "fact" else 0.0,
                    typed,
                    near,
                    bigrams,
                    kcov,
                    math.log1p(len(u.text.split())) / math.log(MAX_WORDS + 1),
                    passage_scores.get(u.position, 0.0) / (best_passage or 1.0),
                    _on_target(a, u, analyzer),
                    echo,
                ]
            )
        return np.asarray(rows, dtype=float)

    def scores(self, x: np.ndarray) -> np.ndarray:
        w = np.asarray(self.weights[:-1])
        return x @ w + self.weights[-1] if len(x) else np.zeros(0)

    # ------------------------------------------------------------------ answering
    def gather(
        self, retriever, ranked: list[tuple[int, float]]
    ) -> tuple[list[Unit], dict[int, float]]:
        units: list[Unit] = []
        scores: dict[int, float] = {}
        for rank, (pos, score) in enumerate(ranked[:POOL], 1):
            units.extend(units_of(retriever.passages[pos], pos, rank))
            scores[pos] = max(float(score), 0.0)
        return units, scores

    def answer(self, question: str, retriever, ranked: list[tuple[int, float]]) -> Found:
        """The answer to a question from the passages retrieval ranked for it, or a decline."""
        analyzer = retriever.index.analyzer
        a = asked(question, analyzer)
        if not ranked:
            return Found(None, None, float("-inf"), a.kind, why="nothing retrieved")
        coverage = round(retriever.coverage(question, [i for i, _ in ranked[:TOP_K]]), 4)
        if coverage < self.decline_coverage:
            return Found(
                None,
                None,
                float("-inf"),
                a.kind,
                coverage=coverage,
                why="too little of the question",
            )
        units, pscores = self.gather(retriever, ranked)
        if not units:
            return Found(
                None, None, float("-inf"), a.kind, coverage=coverage, why="nothing retrieved"
            )
        z = self.scores(self.features(question, units, retriever.index, pscores, a))
        order = sorted(range(len(units)), key=lambda i: (-z[i], i))
        top = [float(z[i]) for i in order[:TRIES]]
        for tried, i in enumerate(order[:TRIES], 1):
            statement = read(a, units[i], analyzer, units)
            if statement is not None:
                return Found(statement, units[i], float(z[i]), a.kind, tried, top, coverage)
        return Found(None, None, top[0], a.kind, TRIES, top, coverage, "nothing readable")


def _typed(a: Asked, u: Unit, analyzer: str) -> tuple[float, float]:
    """Whether the unit holds something of the kind asked for, and how near the question's words."""
    if a.kind == "bool":
        return (
            1.0 if u.kind == "fact" and u.value.strip().lower() in ("true", "false") else 0.0
        ), 0.0
    if a.kind == "date":
        return (1.0 if _DATE.search(u.text) else 0.0), 0.0
    if a.kind == "text":
        return (1.0 if _wordy(u.value if u.kind == "fact" else u.text) else 0.0), 0.0
    if u.kind == "fact":
        v = _number(u.value)
        if v is None:
            return 0.0, 0.0
        return _fits(a, v, u.value.strip().endswith("%")), 1.0
    figures = _usable(a, _figures(u.text))
    if not figures:
        return 0.0, 0.0
    positions = _positions(u.text, a, analyzer)
    best = max(_fits(a, f[0], f[3]) for f in figures)
    if not positions:
        return best, 0.0
    nearest = min(abs(f[2] - p) for f in figures for p in positions)
    return best, 1.0 / (1.0 + nearest)


def _fits(a: Asked, v: float, pct: bool) -> float:
    """How well a figure fits what is asked: a count wants a whole number, a share a fraction or
    a percentage, and only a question about a year wants one."""
    whole = float(v).is_integer()
    if whole and 1990 <= abs(v) <= 2035 and not a.year and not pct:
        return 0.2
    if a.kind == "share":
        return 1.0 if pct or 0 < abs(v) < 1 else 0.5
    if a.counts:
        return 1.0 if whole else 0.3
    return 1.0


def _usable(a: Asked, figures: tuple) -> list:
    if a.kind == "share":
        return [f for f in figures if f[3]] or list(figures)
    return list(figures)


def _positions(text: str, a: Asked, analyzer: str) -> list[int]:
    """Where in the text, by word, the thing asked for falls -- or, failing that, the question's terms."""
    words = text.split()
    if a.head:
        at = [i for i, w in enumerate(words) if a.head in _terms(w, analyzer)]
        if at:
            return at
    qs = set(a.terms)
    return [i for i, w in enumerate(words) if qs & set(_terms(w, analyzer))]


def _on_target(a: Asked, u: Unit, analyzer: str) -> float:
    """Whether the unit gives the thing asked for: a fact whose address ends in it, a figure
    printed beside it, or, for a finding, a sentence that names it."""
    if not a.head:
        return 0.0
    if u.kind == "fact":
        return 1.0 if a.head in _terms(_leaf_words(u.address), analyzer) else 0.0
    words = u.text.split()
    at = [i for i, w in enumerate(words) if a.head in _terms(w, analyzer)]
    if not at:
        return 0.0
    if a.kind in ("number", "share"):
        return 1.0 if any(-3 <= p - f[2] <= 3 for f in _figures(u.text) for p in at) else 0.0
    return 1.0


def read(a: Asked, u: Unit, analyzer: str, units: list[Unit] | None = None) -> str | None:
    """The answer a unit gives to a question, or None if it gives none."""
    if a.kind == "bool":
        v = u.value.strip().lower() if u.kind == "fact" else ""
        return {"true": "Yes.", "false": "No."}.get(v)
    if a.kind == "date":
        m = _DATE.search(u.text)
        return m.group(0) if m else None
    if a.kind == "text":
        if u.kind == "fact":
            return u.value.strip() if _wordy(u.value) else None
        if not _wordy(u.text):
            return None
        said = u.text.split()
        for x in sorted(
            (
                x
                for x in units or []
                if x.position == u.position and x.kind == "sentence" and x.order > u.order
            ),
            key=lambda x: x.order,
        ):
            if len(said) >= PARAGRAPH[0] or len(said) + len(x.text.split()) > PARAGRAPH[1]:
                break
            said += x.text.split()
        return " ".join(said)
    if u.kind == "fact":
        v = _number(u.value)
        return None if v is None or _fits(a, v, u.value.strip().endswith("%")) < 0.5 else _fmt(v)
    figures = [f for f in _usable(a, _figures(u.text)) if _fits(a, f[0], f[3]) >= 0.5]
    if not figures:
        return None
    positions = _positions(u.text, a, analyzer) or [0]
    v, printed, at, _ = min(figures, key=lambda f: (min(abs(f[2] - p) for p in positions), f[2]))
    return printed


_WHY = {
    "nothing retrieved": "nothing in the record matches the question",
    "too little of the question": "the passages retrieved hold {coverage:.0%} of what the question asks about, under the {floor:.0%} an answer needs",
    "nothing readable": "the passages nearest the question do not state {what}",
}
_WHAT = {
    "number": "a figure",
    "share": "a share",
    "bool": "a yes or no",
    "date": "a date",
    "text": "it",
}


def render(found: Found, passage: Passage | None, floor: float = 0.0) -> str:
    """The answer as a reader sees it -- the answer, then the passage and the words it rests on --
    or the decline and its reason."""
    if found.declined:
        why = _WHY.get(found.why, "nothing retrieved answers it closely enough")
        return (
            f"{DECLINE}: "
            + why.format(coverage=found.coverage, floor=floor, what=_WHAT.get(found.kind, "it"))
            + "."
        )
    where = passage.title if passage is not None else ""
    return f'{found.statement} -- from {where}: "{found.unit.text[:300]}"'


def to_dict(found: Found, passages: list[Passage]) -> dict[str, Any]:
    u = found.unit
    return {
        "answer": found.statement,
        "declined": found.declined,
        "why": found.why or None,
        "kind": found.kind,
        "coverage": found.coverage,
        "score": None if not math.isfinite(found.score) else round(found.score, 4),
        "source": None if u is None else passages[u.position].pid,
        "address": None if u is None or not u.address else u.address,
        "quote": None if u is None else u.text[:300],
    }


def adopted_answerer(register: Path = REGISTER) -> tuple[Answerer, str | None]:
    """The answer step training adopted, from the assistant's register, or the prior with the
    default floor -- with a note whenever it is not simply the adopted one."""
    try:
        doc = json.loads(register.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Answerer(), "no assistant register to read; the prior answer step"
    adopted = ((doc.get("training") or {}).get("adopted") or {}).get("answer")
    if not isinstance(adopted, dict):
        return Answerer(), None
    answerer, problems = Answerer.from_dict(adopted)
    return answerer, ("; ".join(problems) if problems else None)


__all__ = [
    "COVERAGE_GRID",
    "DECLINE",
    "DEFAULT_COVERAGE",
    "KINDS",
    "MAX_WEIGHT",
    "POOL",
    "PRIOR",
    "UNIT_FEATURES",
    "Answerer",
    "Asked",
    "Found",
    "Unit",
    "adopted_answerer",
    "asked",
    "cited",
    "question_kind",
    "read",
    "render",
    "target",
    "to_dict",
    "units_of",
]
