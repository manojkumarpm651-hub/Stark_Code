"""BM25 over the corpus: lexical retrieval, because the record is full of exact names.

A question about FL-8, D-2 or the 0.811 AUC has to find the passage that says FL-8, D-2 or 0.811.
Ranking on the words themselves does that; an embedding model would have to learn that "FL-8"
and "FL-9" are different things, and would be one more dependency for the project to carry.
Retrieval runs offline, on this machine, every time.

Each passage's weight for each term is computed once, when the index is built, so a search is one
sparse product -- and many searches are one matrix product, which is how the assistant's training
scores thousands of its own questions under each setting it tries. A single search and the batch
add the same weights in the same order, so they rank identically; a test holds them to it.

    from shironeko.assistant.index import BM25Index
    hits = BM25Index(passages).search("why does the product rank on probability?", k=8)
"""

from __future__ import annotations

import math
from functools import partial
from itertools import chain

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer

from shironeko.assistant.corpus import Passage, tokenize

# question words carry no information about which passage answers
STOP = frozenset(ENGLISH_STOP_WORDS) | {"does", "did", "project", "shironeko"}
# how a text becomes terms: "plain" is the words as written; "rich" also stems them lightly and
# splits the name out of a document id, so 'retrained' finds 'retrain' and 'behaviour' finds
# 'Behaviour-01'. Ids such as FL-8 keep their whole form either way.
ANALYZERS = ("plain", "rich")


def stem(word: str) -> str:
    """A light, conservative stemmer: plural and verb endings and a trailing -al, nothing more.
    Numbers, ids and short words are left as they are."""
    w = word
    if len(w) < 5 or not w.isalpha():
        return w
    if w.endswith(("ies", "ied")) and len(w) > 5:
        return w[:-3] + "y"
    if w.endswith("ing") and len(w) > 6:
        return w[:-3]
    if w.endswith("ed") and len(w) > 5 and not w.endswith("eed"):
        return w[:-2]
    if w.endswith("al") and len(w) > 7:
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def analyse(text: str, analyzer: str = "plain") -> list[str]:
    """A text's terms under an analyzer, stop words removed."""
    out: list[str] = []
    for t in tokenize(text):
        if t in STOP:
            continue
        if analyzer == "plain":
            out.append(t)
        elif "-" in t:
            out.append(t)
            head = t.split("-", 1)[0]
            if len(head) >= 4 and head.isalpha() and head not in STOP:
                out.append(stem(head))
        else:
            out.append(stem(t))
    return out


def _terms(text: str) -> list[str]:
    return analyse(text, "plain")


def terms(text: str, analyzer: str = "plain") -> list[str]:
    """The distinct searchable terms of a text, in a fixed order."""
    return sorted(set(analyse(text, analyzer)))


class Counts:
    """Every passage's words counted once, title and text apart, over one vocabulary -- so indexes
    that differ only in their constants or title weight share the counting."""

    def __init__(self, passages: list[Passage], analyzer: str = "plain"):
        self.analyzer = analyzer
        vec = CountVectorizer(
            tokenizer=partial(analyse, analyzer=analyzer), lowercase=False, token_pattern=None
        )
        # one vocabulary over titles and texts, so a title's weight multiplies counts already made
        vec.fit(chain((p.title for p in passages), (p.text for p in passages)))
        self.vocab: dict[str, int] = vec.vocabulary_
        self.title = vec.transform(p.title for p in passages).tocsr()
        self.text = vec.transform(p.text for p in passages).tocsr()


class BM25Index:
    """Okapi BM25 over passage title and text.

    ``title_weight`` is how many times a passage's title counts: 1, the default, is the title once
    beside the text, which already opens with its heading; 0 is the text alone.
    """

    def __init__(
        self,
        passages: list[Passage],
        *,
        k1: float = 1.5,
        b: float = 0.75,
        title_weight: int = 1,
        counts: Counts | None = None,
        analyzer: str = "plain",
    ):
        self.passages = passages
        self.k1, self.b, self.title_weight = k1, b, title_weight
        counts = counts if counts is not None else Counts(passages, analyzer)
        # a query is read the way the passages were
        self.analyzer = counts.analyzer
        self.vocab = counts.vocab
        self.title_tf = counts.title
        tf = (counts.text + counts.title * title_weight).tocsr()
        tf.eliminate_zeros()
        self.tf = tf
        n = tf.shape[0]
        self.n = n
        df = np.bincount(tf.indices, minlength=tf.shape[1])
        self.idf = np.log(1.0 + (n - df + 0.5) / (df + 0.5))
        # a word no passage contains is as rare as a word can be: it carries the most information
        self.unknown_idf = math.log(1.0 + (n + 0.5) / 0.5)
        self.length = np.asarray(tf.sum(axis=1)).ravel()
        self.avg = float(self.length.mean()) if n else 0.0
        norm = k1 * (1 - b + b * self.length / max(self.avg, 1e-9))
        w = tf.astype(float)
        rows = np.repeat(np.arange(n), np.diff(w.indptr))
        w.data = self.idf[w.indices] * w.data * (k1 + 1) / (w.data + norm[rows])
        # term by passage: a query's row times this is every passage's score
        self.term_weights = w.T.tocsr()

    # ------------------------------------------------------------------ queries
    def query_terms(self, query: str) -> set[str]:
        return set(analyse(query, self.analyzer))

    def query_ids(self, query: str) -> list[int]:
        """The query's terms the index knows, as column ids, ascending."""
        known = (self.vocab.get(t) for t in self.query_terms(query))
        return sorted(j for j in known if j is not None)

    def query_matrix(self, queries: list[str]) -> sparse.csr_matrix:
        """One row per query, 1 in each column the query uses."""
        rows, cols = [], []
        for i, q in enumerate(queries):
            ids = self.query_ids(q)
            rows.extend([i] * len(ids))
            cols.extend(ids)
        data = np.ones(len(cols))
        return sparse.csr_matrix((data, (rows, cols)), shape=(len(queries), len(self.vocab)))

    def scores(self, q: sparse.csr_matrix) -> np.ndarray:
        """Every passage's score for every query row: the rows of ``q`` may carry weights."""
        q = q.tocsr()
        q.sort_indices()
        return (q @ self.term_weights).toarray()

    def rank(self, scores: np.ndarray, k: int) -> list[int]:
        """The first ``k`` passages by score, ties in corpus order, none that scored nothing.

        Only the passages that can be among the first k are sorted: those scoring at least the
        k-th best score, every tie at it included, so the order is the one a full stable sort of
        the corpus would give."""
        if k <= 0:
            return []
        pos = np.flatnonzero(scores > 0)
        s = scores[pos]
        if len(pos) > k:
            kth = np.partition(s, len(s) - k)[len(s) - k]
            keep = s >= kth
            pos, s = pos[keep], s[keep]
        return [int(i) for i in pos[np.argsort(-s, kind="stable")][:k]]

    def search(self, query: str, k: int = 8) -> list[tuple[Passage, float]]:
        scores = self.scores(self.query_matrix([query]))[0]
        return [(self.passages[i], float(scores[i])) for i in self.rank(scores, k)]

    # ------------------------------------------------------------------ coverage
    def coverage(self, query: str, rows: list[int], *, title: bool = False) -> np.ndarray:
        """How much of the query each passage holds: the information (idf) of the query's words
        found in the passage, over the information of all of them. A word the record never uses
        counts at its full weight in the denominator -- the part of a question nothing answers."""
        words = self.query_terms(query)
        ids = sorted(j for j in (self.vocab.get(t) for t in words) if j is not None)
        unknown = len(words) - len(ids)
        total = float(self.idf[ids].sum()) + unknown * self.unknown_idf
        if not rows or total <= 0:
            return np.zeros(len(rows))
        m = (self.title_tf if title else self.tf)[rows][:, ids]
        held = np.asarray((m > 0).astype(float) @ self.idf[ids]).ravel()
        return held / total


__all__ = ["ANALYZERS", "BM25Index", "Counts", "STOP", "analyse", "stem", "terms"]
