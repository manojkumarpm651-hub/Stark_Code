"""The one intent model (C-20, step 66): which skill answers a message.

One regularised multinomial model over two kinds of input: the signals the parts already read --
whether the navigator's rules route the message, how near the window's catalogue it comes, whether
it names an invoice the ledger or the list holds, whether a query template understands it, the
list's and the ledger's words, the predictor's words, how much of it the record holds -- and the
message's own content words, read through the one text layer. It is fitted on development cases
alone (FL-73): its words are the ones found in at least two of the development phrasings, so no one
phrasing's wording carries a skill, and its regularisation is chosen by cross-validation in which
each phrasing's cases sit on one side of every fold.

It is kept as data, in the assistant's register: the skills, the signals, the words and the
weights. Read back, the data is checked as data -- a register that is damaged, edited, or fitted for
other skills is refused, and the assistant falls back to the chat's rules, saying so.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from shironeko.paths import REPORTS

REGISTER = REPORTS / "b2b7" / "assistant" / "intent.json"
SIGNALS = (
    "navigator_rule",
    "navigator_score",
    "invoice_in_ledger",
    "invoice_on_list",
    "template",
    "list_words",
    "ledger_words",
    "followup_words",
    "explain_words",
    "record_score",
    "has_ledger",
    "has_list",
)
GRID = (0.01, 0.03, 0.1, 0.3, 1.0, 3.0)
FOLDS = 5
MIN_GROUPS = 2  # a word joins the model only if at least this many phrasings use it


@dataclass
class Intent:
    """A fitted intent model: its skills, its inputs and its weights."""

    skills: list[str]
    words: list[str]
    coef: np.ndarray
    intercept: np.ndarray
    C: float = 1.0
    cv: dict[str, float] = field(default_factory=dict)
    cases: int = 0
    groups: int = 0

    # ---------------------------------------------------------------- reading a message
    def vector(self, signals: dict[str, float], words: list[str]) -> np.ndarray:
        index = {w: i for i, w in enumerate(self.words)}
        v = np.zeros(len(SIGNALS) + len(self.words))
        for i, s in enumerate(SIGNALS):
            v[i] = float(signals.get(s, 0.0))
        for w in set(words):
            j = index.get(w)
            if j is not None:
                v[len(SIGNALS) + j] = 1.0
        return v

    def probabilities(self, signals: dict[str, float], words: list[str]) -> dict[str, float]:
        z = self.coef @ self.vector(signals, words) + self.intercept
        z = np.exp(z - z.max())
        p = z / z.sum()
        return {s: float(x) for s, x in zip(self.skills, p, strict=True)}

    def decide(self, signals: dict[str, float], words: list[str]) -> tuple[str, float]:
        p = self.probabilities(signals, words)
        skill = max(p, key=p.get)
        return skill, p[skill]

    # ---------------------------------------------------------------- fitting
    @classmethod
    def fit(
        cls,
        rows: list[tuple[dict[str, float], list[str]]],
        skills: list[str],
        groups: list[str],
        *,
        grid: tuple[float, ...] = GRID,
    ) -> Intent:
        """Fitted on ``rows`` -- each case's signals and content words -- and the skill each needs.
        The regularisation is the one whose grouped cross-validation recalls every skill best."""
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import balanced_accuracy_score
        from sklearn.model_selection import GroupKFold

        by_word: dict[str, set[str]] = {}
        for (_, words), g in zip(rows, groups, strict=True):
            for w in set(words):
                by_word.setdefault(w, set()).add(g)
        vocab = sorted(w for w, gs in by_word.items() if len(gs) >= MIN_GROUPS)
        shell = cls(sorted(set(skills)), vocab, np.zeros((1, 1)), np.zeros(1))
        X = np.vstack([shell.vector(s, w) for s, w in rows])
        y = np.array(skills)
        g = np.array(groups)
        folds = list(GroupKFold(n_splits=min(FOLDS, len(set(groups)))).split(X, y, g))
        cv: dict[str, float] = {}
        for C in grid:
            hits = np.empty(len(y), dtype=object)
            for tr, te in folds:
                m = LogisticRegression(C=C, class_weight="balanced", max_iter=5000)
                m.fit(X[tr], y[tr])
                hits[te] = m.predict(X[te])
            cv[str(C)] = round(float(balanced_accuracy_score(y, hits.astype(str))), 4)
        best = max(grid, key=lambda c: (cv[str(c)], -c))
        m = LogisticRegression(C=best, class_weight="balanced", max_iter=5000).fit(X, y)
        return cls(
            [str(c) for c in m.classes_],
            vocab,
            m.coef_.copy(),
            m.intercept_.copy(),
            C=best,
            cv=cv,
            cases=len(y),
            groups=len(set(groups)),
        )

    # ---------------------------------------------------------------- the register
    def to_dict(self) -> dict[str, Any]:
        return {
            "skills": self.skills,
            "signals": list(SIGNALS),
            "words": self.words,
            "coef": [[round(float(x), 6) for x in row] for row in self.coef],
            "intercept": [round(float(x), 6) for x in self.intercept],
            "C": self.C,
            "cv_balanced_accuracy": self.cv,
            "cases": self.cases,
            "groups": self.groups,
            "fitted_on": "development cases only",
        }

    def save(self, path: Path | str = REGISTER) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=1), encoding="utf-8")
        return path

    @classmethod
    def from_dict(cls, d: dict[str, Any], *, allowed: set[str] | None = None) -> Intent:
        """The model as its register holds it, checked as data first."""
        skills, words = list(d["skills"]), list(d["words"])
        coef = np.array(d["coef"], dtype=float)
        intercept = np.array(d["intercept"], dtype=float)
        problems = []
        if list(d.get("signals", [])) != list(SIGNALS):
            problems.append("its signals are not the ones this code reads")
        if coef.shape != (len(skills), len(SIGNALS) + len(words)) or intercept.shape != (
            len(skills),
        ):
            problems.append("its weights do not fit its skills and inputs")
        if not np.isfinite(coef).all() or not np.isfinite(intercept).all():
            problems.append("a weight is not a number")
        if allowed is not None and not set(skills) <= allowed:
            problems.append(
                f"it chooses skills the assistant does not have: {sorted(set(skills) - allowed)}"
            )
        if problems:
            raise ValueError("; ".join(problems))
        return cls(
            skills,
            words,
            coef,
            intercept,
            C=float(d.get("C", math.nan)),
            cv=dict(d.get("cv_balanced_accuracy", {})),
            cases=int(d.get("cases", 0)),
            groups=int(d.get("groups", 0)),
        )

    @classmethod
    def load(cls, path: Path | str = REGISTER, *, allowed: set[str] | None = None) -> Intent | None:
        """The fitted model, or None where there is none or its register fails the check."""
        try:
            return cls.from_dict(
                json.loads(Path(path).read_text(encoding="utf-8")), allowed=allowed
            )
        except (OSError, ValueError, KeyError, TypeError):
            return None


def counts(skills: list[str]) -> dict[str, int]:
    return dict(sorted(Counter(skills).items()))


__all__ = ["FOLDS", "GRID", "MIN_GROUPS", "REGISTER", "SIGNALS", "Intent", "counts"]
