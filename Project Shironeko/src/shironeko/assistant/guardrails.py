# ruff: noqa: E501
"""What the assistant checks before it sends a question to Claude, and after the answer comes back.

Before:
  screen      a question that carries what looks like a secret or someone's data -- an API key or
              token, a private key, a password, an email address, a long account or card number,
              or rows of pasted data -- is never sent. It is answered from the local passages
              alone, and the matched text is removed from the question the answer records.
  length      a question over MAX_QUESTION_CHARS is not sent either: the assistant answers
              questions, it does not read documents pasted into one.
  context     at most MAX_CONTEXT_CHARS of passages are sent, the lowest-ranked left out first --
              whole passages, never a passage cut short -- and the answer says how many were.

After:
  citations   each citation's quoted text must be found in the passage it points at; one that is
              not is dropped from the answer's sources and named.
  figures     each figure in the answer must appear in the passages sent, as printed or as the
              same value written another way (48.9 % for 0.489); one that does not is named, so a
              reader checks it. Whole numbers under ten are not checked: they occur everywhere.
  uncited     an answer that cites nothing is marked as resting on nothing the record shows.

The checks after the answer flag rather than rewrite: the reader sees Claude's answer and, beside
it, exactly what could not be traced to the record.

    from shironeko.assistant.guardrails import screen
    screen("what does FL-8 say?").sent   # True
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

MAX_QUESTION_CHARS = 2000
MAX_CONTEXT_CHARS = 60_000
TIMEOUT_S = 60.0
MAX_RETRIES = 2

# What a question must not carry to Claude. Each is (what it is, pattern). The patterns aim wide:
# a question about the record has no reason to contain any of these, so a false match costs a
# local answer instead of a written one, and a missed one would send someone's secret away.
SENSITIVE: list[tuple[str, re.Pattern[str]]] = [
    ("an Anthropic API key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}")),
    (
        "an API key or secret token",
        re.compile(r"\b(?:sk|pk|rk)[-_](?:live[-_]|test[-_])?[A-Za-z0-9_\-]{16,}"),
    ),
    ("an AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    (
        "a GitHub token",
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    ),
    ("a Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("a bearer token", re.compile(r"\b[Bb]earer\s+[A-Za-z0-9\-._~+/]{20,}=*")),
    (
        "a JSON web token",
        re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),
    ),
    ("a password", re.compile(r"(?i)\b(?:password|passwd|pwd|passcode)\s*[:=]\s*\S+")),
    (
        "an email address",
        re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"),
    ),
    ("an IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")),
    # nine digits or more, spaces or dashes allowed between them: a card, account or phone number
    ("a long account or card number", re.compile(r"(?<![\d.,])\d(?:[ \-]?\d){8,}(?![\d.,])")),
]

_DELIMITED = re.compile(r"[,\t|;]")


@dataclass
class Screen:
    """Whether a question may be sent, why not, and the question with what was found removed."""

    sent: bool
    reasons: list[str] = field(default_factory=list)
    redacted: str = ""


def _pasted_rows(question: str) -> bool:
    """Three or more lines that each split into several fields: a table, not a question."""
    rows = [line for line in question.splitlines() if len(_DELIMITED.findall(line)) >= 2]
    return len(rows) >= 3


def screen(question: str) -> Screen:
    reasons: list[str] = []
    redacted = question
    for what, pattern in SENSITIVE:
        if pattern.search(redacted):
            reasons.append(f"it contains what looks like {what}")
            redacted = pattern.sub(f"[{what} removed]", redacted)
    if _pasted_rows(question):
        reasons.append("it contains rows of pasted data")
    if len(question) > MAX_QUESTION_CHARS:
        reasons.append(
            f"it is {len(question):,} characters long, over the {MAX_QUESTION_CHARS:,} a question may be"
        )
    return Screen(not reasons, reasons, redacted)


# ---------------------------------------------------------------------- what is sent
def within_context(texts: list[str], cap: int = MAX_CONTEXT_CHARS) -> int:
    """How many of these passages, taken best first, fit in the cap -- whole, and at least one."""
    total, n = 0, 0
    for t in texts:
        if n and total + len(t) > cap:
            break
        total += len(t)
        n += 1
    return n


# ---------------------------------------------------------------------- what comes back
def _squash(text: str) -> str:
    return " ".join(text.split()).lower()


def citation_holds(cited_text: str, passage_text: str) -> bool:
    """The quoted text is in the passage, allowing only for differences of whitespace and case."""
    quoted = _squash(cited_text)
    return bool(quoted) and quoted in _squash(passage_text)


_FIGURE = re.compile(r"(?<![\w.\[])[-+]?\d[\d,]*(?:\.\d+)?(?:\s?%)?")
_MARK = re.compile(r"\[\d+\]")


def _value(token: str) -> tuple[float, int, bool] | None:
    """A printed figure's value, its number of decimals, and whether it was a percentage."""
    t = token.strip()
    pct = t.endswith("%")
    t = t.rstrip("%").strip().replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None
    decimals = len(t.split(".")[1]) if "." in t else 0
    return v, decimals, pct


def figures(text: str) -> list[str]:
    """The figures an answer states, citation marks such as [2] left out."""
    return [m.group(0).strip() for m in _FIGURE.finditer(_MARK.sub(" ", text))]


def ungrounded_figures(answer: str, passages: list[str]) -> list[str]:
    """Figures in the answer that appear in none of the passages, as printed or as the same value
    written another way: rounded to the digits the answer prints, or as a share where the passage
    has a percentage (0.489 for 48.9 %), or the other way round."""
    known = np.array(
        [parsed[0] for p in passages for tok in figures(p) if (parsed := _value(tok))], dtype=float
    )
    missing: list[str] = []
    for tok in figures(answer):
        parsed = _value(tok)
        if not parsed:
            continue
        v, decimals, _pct = parsed
        if decimals == 0 and abs(v) < 10:
            continue  # small whole numbers are everywhere; checking them would prove nothing
        half = 0.5 * 10 ** (-decimals)  # what rounding to the printed digits can hide
        if not any(
            len(known) and bool((np.abs(known - f) <= tol * (1 + 1e-9)).any())
            for f, tol in ((v, half), (v / 100, half / 100), (v * 100, half * 100))
        ):
            missing.append(tok)
    return list(dict.fromkeys(missing))


__all__ = [
    "MAX_CONTEXT_CHARS",
    "MAX_QUESTION_CHARS",
    "MAX_RETRIES",
    "SENSITIVE",
    "Screen",
    "TIMEOUT_S",
    "citation_holds",
    "figures",
    "screen",
    "ungrounded_figures",
    "within_context",
]
