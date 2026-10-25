# ruff: noqa: E501
"""Retrieval as the assistant runs it: BM25, optionally widened and reordered, with its settings.

Every choice that shapes what is retrieved is a field of ``Settings`` -- the BM25 constants, how
much a title counts, how the corpus is cut into passages, whether the query is widened by the
words of the passages it first finds (pseudo-relevance feedback), whether a learned model reorders
the first thirty, and how little of a question the record may hold before nothing is sent to
Claude. The defaults are the assistant as step 28 built it. shironeko.assistant.train chooses
others on questions the assistant writes for itself, and adopts them only under the gates it
records; the adopted ones live in the assistant's register, which ``adopted_settings`` reads back.

A settings file is data, and is checked as data: a value outside the grid the training searches
is replaced by its default and named, never used, so a damaged or edited register cannot make the
assistant do something it was never tested doing.

    from shironeko.assistant.retrieval import Retriever, adopted_settings
    hits = Retriever(passages, adopted_settings()[0]).search("why rank on probability?", 8)
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

from shironeko.assistant.corpus import FACTS_PER_PASSAGE, WORDS_PER_PASSAGE, Passage
from shironeko.assistant.index import BM25Index, Counts
from shironeko.paths import REPORTS

REGISTER = REPORTS / "b2b7" / "assistant" / "assistant.json"
# the passages Claude reads for a question, and the most a caller may ask for
TOP_K = 8
MAX_K = 20
# how many passages the reranker reorders; the rest keep their BM25 order behind them
CANDIDATES = 30
# questions scored together, so the score matrix stays a few megabytes
BLOCK = 400
# what the reranker reads about each candidate, in this order
FEATURES = ("score", "reciprocal_rank", "coverage", "title_coverage", "register", "length")
MAX_WEIGHT = 50.0

# The values training may choose between. A setting outside these was never tested.
GRID: dict[str, tuple] = {
    "k1": (1.5, 0.9, 1.2, 2.0),
    "b": (0.75, 0.3, 0.5, 0.9),
    "title_weight": (1, 0, 2, 3),
    "facts": (FACTS_PER_PASSAGE, 4, 16),
    "words": (WORDS_PER_PASSAGE, 150, 300),
    "feedback_passages": (3, 5),
    "feedback_terms": (5, 10),
    "feedback_weight": (0.2, 0.4),
    # never higher than a half: a question whose best passage holds half its information is asked
    "abstain_below": (0.0, 0.2, 0.3, 0.4, 0.5),
    # how text becomes terms (shironeko.assistant.index.ANALYZERS), and whether a document
    # passage's title carries the document's whole name
    "analyzer": ("plain", "rich"),
    "full_titles": (False, True),
}


@dataclass(frozen=True)
class Settings:
    """Everything that decides what the assistant retrieves. Each default is listed first in GRID."""

    k1: float = 1.5
    b: float = 0.75
    title_weight: int = 1
    facts: int = FACTS_PER_PASSAGE
    words: int = WORDS_PER_PASSAGE
    # (passages read, terms added, weight of the strongest added term), or none
    feedback: tuple[int, int, float] | None = None
    # one weight per FEATURE, then the intercept, or none
    reranker: tuple[float, ...] | None = None
    # the share of a question's information the best passage must hold before Claude is asked
    abstain_below: float = 0.0
    analyzer: str = "plain"
    full_titles: bool = False

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["feedback"] = list(self.feedback) if self.feedback else None
        d["reranker"] = (
            dict(zip((*FEATURES, "intercept"), self.reranker, strict=True))
            if self.reranker
            else None
        )
        return d

    def label(self) -> str:
        parts = [
            f"k1 {self.k1}",
            f"b {self.b}",
            f"title x{self.title_weight}",
            f"{self.facts} facts",
            f"{self.words} words",
        ]
        if self.analyzer != "plain":
            parts.append(f"{self.analyzer} terms")
        if self.full_titles:
            parts.append("full titles")
        if self.feedback:
            parts.append("feedback {}/{}/{}".format(*self.feedback))
        if self.reranker:
            parts.append("reranked")
        return ", ".join(parts)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> tuple[Settings, list[str]]:
        """Settings from a register, each value checked against the grid. Returns the settings and
        what was refused; a refused value is replaced by its default."""
        problems: list[str] = []
        out: dict[str, Any] = {}

        def pick(name: str, value: Any, allowed: tuple) -> Any:
            if isinstance(allowed[0], (bool, str)):
                ok = type(value) is type(allowed[0]) and value in allowed
            else:
                ok = (
                    not isinstance(value, bool)
                    and isinstance(value, (int, float))
                    and any(math.isclose(value, a) for a in allowed)
                )
            if ok:
                return type(allowed[0])(value)
            problems.append(f"{name}={value!r} is outside what training tests; the default is used")
            return allowed[0]

        for name in (
            "k1",
            "b",
            "title_weight",
            "facts",
            "words",
            "abstain_below",
            "analyzer",
            "full_titles",
        ):
            if name in d:
                out[name] = pick(name, d[name], GRID[name])
        fb = d.get("feedback")
        if fb is not None:
            if isinstance(fb, (list, tuple)) and len(fb) == 3:
                m = pick("feedback passages", fb[0], GRID["feedback_passages"])
                n = pick("feedback terms", fb[1], GRID["feedback_terms"])
                w = pick("feedback weight", fb[2], GRID["feedback_weight"])
                out["feedback"] = (m, n, w)
            else:
                problems.append("feedback is malformed; none is used")
        rr = d.get("reranker")
        if rr is not None:
            names = (*FEATURES, "intercept")
            if isinstance(rr, dict) and set(rr) == set(names):
                values = [rr[k] for k in names]
                if all(
                    isinstance(v, (int, float))
                    and not isinstance(v, bool)
                    and math.isfinite(v)
                    and abs(v) <= MAX_WEIGHT
                    for v in values
                ):
                    out["reranker"] = tuple(float(v) for v in values)
                else:
                    problems.append(
                        "a reranker weight is not a finite number within bounds; no reranker is used"
                    )
            else:
                problems.append(
                    "the reranker does not name exactly the features this code computes; no reranker is used"
                )
        return cls(**out), problems


DEFAULT = Settings()


def adopted_settings(register: Path = REGISTER) -> tuple[Settings, str | None]:
    """The settings training adopted, from the assistant's register, or the defaults -- with a note
    saying which, and why, whenever it is not simply the adopted ones."""
    try:
        doc = json.loads(register.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return DEFAULT, "no assistant register to read; default retrieval settings"
    adopted = (doc.get("training") or {}).get("adopted")
    if not isinstance(adopted, dict) or not isinstance(adopted.get("settings"), dict):
        return DEFAULT, None
    settings, problems = Settings.from_dict(adopted["settings"])
    return settings, ("; ".join(problems) if problems else None)


# ---------------------------------------------------------------------- the reranker's view
def features(
    index: BM25Index,
    question: str,
    top: list[int],
    scores: np.ndarray,
    register: np.ndarray,
    log_length: np.ndarray,
) -> np.ndarray:
    """What the reranker reads about each candidate: one row per passage in ``top``, one column
    per FEATURE. Training and answering both call this, so the model sees the same thing in both."""
    if not top:
        return np.zeros((0, len(FEATURES)))
    s = scores[top]
    best = s[0] if s[0] > 0 else 1.0
    return np.column_stack(
        [
            s / best,
            1.0 / np.arange(1, len(top) + 1),
            index.coverage(question, top),
            index.coverage(question, top, title=True),
            register[top],
            log_length[top],
        ]
    )


class Retriever:
    """The passages for a question, under one set of settings."""

    def __init__(
        self, passages: list[Passage], settings: Settings = DEFAULT, *, counts: Counts | None = None
    ):
        self.passages = passages
        self.settings = settings
        if counts is not None and counts.analyzer != settings.analyzer:
            raise ValueError(
                f"counts made with the {counts.analyzer} analyzer for {settings.analyzer} settings"
            )
        self.index = BM25Index(
            passages,
            k1=settings.k1,
            b=settings.b,
            title_weight=settings.title_weight,
            counts=counts,
            analyzer=settings.analyzer,
        )
        self.register = np.array([p.kind == "register" for p in passages], dtype=float)
        ll = np.log1p(self.index.length)
        self.log_length = ll / max(float(ll.max()) if len(ll) else 0.0, 1e-9)
        self._normalised: sparse.csr_matrix | None = None

    # ------------------------------------------------------------------ widening the query
    def _passage_terms(self) -> sparse.csr_matrix:
        """Each passage's term weights scaled to sum to one: what it says, in proportion."""
        if self._normalised is None:
            w = self.index.term_weights.T.tocsr()
            sums = np.asarray(w.sum(axis=1)).ravel()
            sums[sums == 0] = 1.0
            self._normalised = sparse.diags(1.0 / sums) @ w
        return self._normalised

    def _widen(self, q: sparse.csr_matrix, scores: np.ndarray) -> sparse.csr_matrix:
        """Pseudo-relevance feedback: add to each query the words its first passages lean on most.
        No added word weighs more than ``weight`` against an original word's 1."""
        m, n_terms, weight = self.settings.feedback
        rows, cols = [], []
        for i in range(scores.shape[0]):
            for j in self.index.rank(scores[i], m):
                rows.append(i)
                cols.append(j)
        pick = sparse.csr_matrix(
            (np.ones(len(cols)), (rows, cols)), shape=(scores.shape[0], len(self.passages))
        )
        mass = (pick @ self._passage_terms()).tocsr()
        q = q.tocsr()
        out_r: list[int] = []
        out_c: list[int] = []
        out_v: list[float] = []
        for i in range(mass.shape[0]):
            lo, hi = mass.indptr[i], mass.indptr[i + 1]
            c, v = mass.indices[lo:hi], mass.data[lo:hi]
            keep = ~np.isin(c, q.indices[q.indptr[i] : q.indptr[i + 1]]) & (v > 0)
            c, v = c[keep], v[keep]
            if not len(c):
                continue
            order = np.lexsort((c, -v))[:n_terms]  # heaviest first, ties to the earlier term
            c, v = c[order], v[order]
            out_r.extend([i] * len(c))
            out_c.extend(c.tolist())
            out_v.extend((weight * v / v[0]).tolist())
        extra = sparse.csr_matrix((out_v, (out_r, out_c)), shape=q.shape)
        return (q + extra).tocsr()

    # ------------------------------------------------------------------ ranking
    def candidates(self, questions: list[str], n: int = CANDIDATES):
        """For each question: the question, its first ``n`` passages by BM25 (after feedback, if
        on), and every passage's score -- what the reranker reorders, and what it reads."""
        for start in range(0, len(questions), BLOCK):
            block = questions[start : start + BLOCK]
            q = self.index.query_matrix(block)
            scores = self.index.scores(q)
            if self.settings.feedback:
                scores = self.index.scores(self._widen(q, scores))
            for i, question in enumerate(block):
                yield question, self.index.rank(scores[i], n), scores[i]

    def ranked(self, questions: list[str], n: int) -> list[list[tuple[int, float]]]:
        """For each question, its first ``n`` passages as (corpus position, score), best first."""
        out: list[list[tuple[int, float]]] = []
        rr = self.settings.reranker
        for question, top, row in self.candidates(questions, max(n, CANDIDATES)):
            if rr and top:
                z = (
                    features(self.index, question, top, row, self.register, self.log_length)
                    @ np.asarray(rr[:-1])
                    + rr[-1]
                )
                order = sorted(range(len(top)), key=lambda j: (-z[j], j))
                out.append([(top[j], float(z[j])) for j in order][:n])
            else:
                out.append([(t, float(row[t])) for t in top][:n])
        return out

    def search(self, question: str, k: int) -> list[tuple[Passage, float]]:
        return [(self.passages[i], s) for i, s in self.ranked([question], k)[0]]

    def coverage(self, question: str, hits: list[int]) -> float:
        """How much of the question the best of these passages holds (see BM25Index.coverage)."""
        return float(self.index.coverage(question, hits).max()) if hits else 0.0


__all__ = [
    "BLOCK",
    "CANDIDATES",
    "DEFAULT",
    "FEATURES",
    "GRID",
    "MAX_K",
    "TOP_K",
    "Retriever",
    "Settings",
    "adopted_settings",
    "features",
]
