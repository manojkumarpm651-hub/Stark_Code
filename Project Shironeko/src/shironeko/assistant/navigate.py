# ruff: noqa: E501
"""The navigator (component C-13, step 39): a request in the team's own words, taken to the place in
the window that does it, with what the request gave filled in -- or declined.

Judged by shironeko.assistant.navigation, written before it (step 36): an action is right, every
value the request gives is filled, nothing is filled that it does not give, and nothing that writes
is run. A route to an action that writes is a proposal: the window fills the fields, highlights the
button, and waits for the user's click (D-17). Nothing here runs a cycle, writes a template or logs
a contact; the window's own controls do, when clicked.

Its rules and examples are written from the catalogue's own words and the development requests
only (FL-49): the sealed requests sit in navigation.py beside the definition, so the builder has
read them, and nothing here borrows their wording -- FL-23's overlap check holds every example
under half the content words of any sealed request. The sealed set is measured once, after the
build, by the pipeline's chat stage, which records this file's fingerprint at that reading.

With Claude, when asked and a key is set, the catalogue is offered as tools, the choice left to
Claude: a reply that calls no tool is a decline, and a call is checked against the catalogue
before the window sees it. Every path in the request is cut to its file name first (FL-24), and a
request the guardrails screen out is answered on this machine.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from shironeko.assistant.guardrails import screen
from shironeko.assistant.navigation import BY_ID, CATALOGUE, CONTACT_EVENTS, WRITES, Route, words

# Written at build time from the development requests and the catalogue, in their words (FL-23).
EXAMPLES: dict[str, tuple[str, ...]] = {
    "cycle.open": ("take me to the run screen", "show the run a cycle screen"),
    "cycle.export": ("point it at this week's ar file", "choose the ledger export"),
    "cycle.mapping": ("use this mapping for the columns", "choose the column mapping"),
    "cycle.store": ("choose the store folder for the record",),
    "cycle.as_of": ("score everything as of a date",),
    "cycle.trial": ("put invoices into the experiment this time",),
    "cycle.terms": ("our ledger has no terms, assume days",),
    "cycle.template": ("make me a starter column mapping from the export",),
    "cycle.run": ("go ahead and produce this period's chase list",),
    "cycle.list": ("show the work list the cycle wrote",),
    "cycle.report": ("what did the run say it could not answer",),
    "cycle.invoice": ("why is this invoice so high up",),
    "cycle.workbook": ("open the spreadsheet with the list in it",),
    "cycle.outputs": ("open the outputs folder of the cycle",),
    "cycle.contact": ("i called the customer about an invoice today",),
    "store.open": ("which runs have we done so far",),
    "store.look": ("look at a store in another folder",),
    "store.cycle": ("show the one from a date",),
    "store.folder": ("where on disk is everything kept",),
    "ask.open": ("where can i type a question about the project",),
    "ask.ask": ("how many cycles must the partner trial run before it reports",),
    "project.open": ("what is still waiting on a partner",),
    "project.document": ("open the complete design",),
    "project.measure": ("measure the project's progress again",),
    "help.how": ("how do i set up the column mapping the first time",),
}

# Things the window cannot do, in the development requests' words and their plain synonyms: each
# is declined, with the nearest things it can do.
DECLINE = re.compile(
    r"\b(?:delete|remove|erase)\b|\b(?:e-?mail|send|mail|forward)\b.*\b(?:list|ledger|cycle|file|report|collectors?)\b|"
    r"\balarms?\b.*\b(?:less|more|sensitive|change|turn)\b|\bweather\b|\b(?:train|retrain)\b.*\b(?:new|now|brand)\b"
)
FILE = re.compile(
    r"[\w\-. ]*?[\w\-]+\.(?:csv|tsv|txt|xlsx|xlsm|xls|json|jsonl|xml|parquet|zip|gz|db|sqlite)\b",
    re.I,
)
INVOICE = re.compile(r"\b(?:INV[\-_]?\d+|[A-Z]{2,}-\d{4}-\d+|\d{6,})\b", re.I)
DOCUMENT = re.compile(
    r"\b(design|audit|runbook|roadmap|timeline|record|trial|closure|feasibility|costcase|okseries|reproducibility|simulation|assistant|mitigation|summary|behaviour|analysis|brainstorm)\s*(\d{1,2})\b",
    re.I,
)
MONTHS = {
    m: i + 1
    for i, m in enumerate(
        (
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        )
    )
}
EVENTS = {
    "call": re.compile(r"\b(?:call|called|calling|phoned|rang)\b"),
    "reminder": re.compile(r"\breminder|\breminded\b"),
    "escalation": re.compile(r"\bescalat"),
    "promise_to_pay": re.compile(r"\bpromis"),
}
# The documents by the words of their titles, so 'the complete design' is Design 03.
DOCUMENT_TITLES = {
    "complete design": "Design 03",
    "design": "Design 01",
    "runbook": "Runbook 01",
    "roadmap": "Roadmap 01",
    "trial protocol": "Trial 01",
}


@dataclass
class Navigation:
    """A route, and what the window shows beside it: the nearest actions, when it declined."""

    route: Route
    why: str = ""
    nearest: list[str] = field(default_factory=list)
    by: str = "rules"  # 'rules', 'scores', 'claude', 'screened'
    sent: dict[str, Any] | None = None


def _date(text: str) -> str | None:
    t = text.lower()
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        return _iso(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]+)\s*,?\s+(\d{4})\b", t)
    if m and m.group(2) in MONTHS:
        return _iso(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r"\b([a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", t)
    if m and m.group(1) in MONTHS:
        return _iso(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))
    m = re.search(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", t)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # the project's convention is the UK's: day first, unless the first part cannot be a day
        return _iso(y, a, b) if b > 12 else _iso(y, b, a)
    return None


def _iso(y: int, m: int, d: int) -> str | None:
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return None


# Every way a date is written, so a number is never read out of one: '30 November 2026' gives a
# date, not the number 30.
_DATES = re.compile(
    r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}[/.]\d{1,2}[/.]\d{4}\b|"
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?[a-z]+\s*,?\s+\d{4}\b|\b[a-z]+\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b",
    re.I,
)


def _number(text: str) -> str | None:
    bare = _DATES.sub(lambda m: m.group(0) if not _date(m.group(0)) else " ", text)
    m = re.search(r"(?<![\w./-])(\d{1,5})(?![\w./-])", bare)
    return m.group(1) if m else None


def _file(text: str) -> str | None:
    m = FILE.search(text)
    if not m:
        return None
    return re.split(r"[\\/\s]", m.group(0).strip())[-1]


def _folder(text: str) -> str | None:
    m = re.search(r"(?:[A-Za-z]:)?[\\/][\w\- .\\/]+|[\w\-]+[\\/][\w\- .\\/]+", text)
    if m:
        return re.split(r"[\\/]", m.group(0).rstrip("\\/ "))[-1].strip()
    m = re.search(r"\b(?:called|named)\s+([\w\-]+)", text)
    return m.group(1) if m else None


def _invoice(text: str) -> str | None:
    m = INVOICE.search(text)
    return m.group(0) if m else None


def _event(text: str) -> str | None:
    t = text.lower()
    for name, rx in EVENTS.items():
        if rx.search(t):
            return name
    return None


def _document(text: str) -> str | None:
    m = DOCUMENT.search(text)
    if m:
        return f"{m.group(1).capitalize()} {int(m.group(2)):02d}"
    t = text.lower()
    for words_, doc in DOCUMENT_TITLES.items():
        if words_ in t:
            return doc
    return None


def _route(action: str, **slots: str | None) -> Route:
    """A route with only the slots the action takes and the request gave (faithful, by design)."""
    takes = set(BY_ID[action].slots)
    return Route(action, {k: v for k, v in slots.items() if v and k in takes})


def rules(request: str) -> Navigation | None:
    """The rules, in order. None when no rule claims the request."""
    t = " " + request.lower().strip() + " "
    f, inv, ev, d, n = (
        _file(request),
        _invoice(request),
        _event(request),
        _date(request),
        _number(request),
    )
    if DECLINE.search(t):
        return Navigation(Route(None), "the window cannot do that", _nearest(request))
    if ev and inv:
        return Navigation(
            _route("cycle.contact", invoice=inv, event=ev, date=d),
            "a contact with a payer, for the trial's log",
        )
    if f:
        if re.search(r"\b(?:map|mapping|columns?)\b", t) and f.lower().endswith(".json"):
            return Navigation(_route("cycle.mapping", file=f), "the column mapping")
        return Navigation(_route("cycle.export", file=f), "the ledger export")
    if re.search(
        r"\b(?:starter|template|draft|make|create|generate)\b.*\b(?:mapping|map|columns?)\b", t
    ):
        return Navigation(_route("cycle.template"), "a mapping template from the export's headers")
    if re.search(r"\bhow (?:do|can|should) i\b|\bhow to\b", t):
        return Navigation(_route("help.how", question=request), "how, from the record")
    if (
        d
        and n
        and re.search(r"\b(?:trial|experiment)\b", t)
        and re.search(r"\b(?:as of|as at|score|scoring|scored)\b", t)
    ):
        # a run's date and its trial in one request: the run, with both filled
        return Navigation(
            _route("cycle.run", date=d, number=n),
            "run the cycle, its date and its trial filled -- proposed, for your click",
        )
    if (
        re.search(r"\b(?:trial|experiment)\b", t)
        and n
        and not re.search(r"\bcycles?\b.*\btrial\b.*\b(?:run|report)", t)
    ):
        return Navigation(
            _route("cycle.trial", number=n), "Trial 01: how many top invoices are assigned"
        )
    if re.search(r"\bterms?\b", t) and n:
        return Navigation(_route("cycle.terms", number=n), "default payment terms")
    if (
        d
        and re.search(r"\b(?:as of|as at|score|scoring|scored)\b", t)
        and not re.search(r"\brun\b", t)
    ):
        return Navigation(_route("cycle.as_of", date=d), "the date to score as of")
    if (
        d
        and re.search(r"\b(?:one|run|cycle)\b", t)
        and not re.search(r"\bproduce\b|\bgo ahead\b", t)
    ):
        return Navigation(_route("store.cycle", cycle=d), "a sealed cycle, by its date")
    if inv:
        return Navigation(_route("cycle.invoice", invoice=inv), "an invoice on the list")
    if re.search(r"\bspreadsheet\b|\bworkbook\b", t):
        return Navigation(_route("cycle.workbook"), "the list's workbook")
    if re.search(r"\bcould not answer\b|\bcannot answer\b|\bcan't answer\b|\brun report\b", t):
        return Navigation(_route("cycle.report"), "the run report")
    if re.search(r"\bwhere on disk\b|\bfile manager\b|\bstore folder\b", t):
        return Navigation(_route("store.folder"), "the store's folder")
    if (
        re.search(r"\bruns\b|\bcycles\b", t)
        and re.search(r"\b(?:which|done|so far|sealed|list|show)\b", t)
        and not re.search(r"\bmust\b|\bhow many\b", t)
    ):
        return Navigation(_route("store.open"), "the sealed cycles")
    if re.search(r"\bwaiting on\b|\bstill open\b|\bsteps?\b|\bprogress\b", t) and not re.search(
        r"\bmeasure\b", t
    ):
        return Navigation(_route("project.open"), "where the project stands")
    if re.search(r"\bmeasure\b.*\b(?:again|progress|project)\b", t):
        return Navigation(_route("project.measure"), "measure the project again")
    doc = _document(request)
    if doc and re.search(r"\bopen\b|\bshow\b", t):
        return Navigation(_route("project.document", document=doc), "a document")
    if re.search(r"\bwhere can i\b.*\b(?:type|ask)\b|\bask the record\b", t):
        return Navigation(_route("ask.open"), "where questions are asked")
    if re.search(r"\b(?:take me to|go to)\b.*\b(?:run|cycle)\b", t):
        return Navigation(_route("cycle.open"), "the Run a cycle screen")
    if re.search(r"\bproduce\b|\bgo ahead\b|\brun (?:it|the cycle|this|now)\b|^\s*run\b", t):
        return Navigation(
            _route("cycle.run", date=d, number=n if re.search(r"\btrial\b", t) else None),
            "run the cycle -- proposed, for your click",
        )
    if re.search(r"\?\s*$", request) and re.search(
        r"^\s*(?:how|what|why|when|which|who|does|is|are|can)\b", t
    ):
        return Navigation(_route("ask.ask", question=request), "a question for the record")
    return None


# --------------------------------------------------------------------------- scores, when no rule claims it


def _profile(action: str) -> set[str]:
    a = BY_ID[action]
    out = set(words(a.describes))
    for ex in EXAMPLES.get(action, ()):
        out |= words(ex)
    return out


PROFILES = {a.id: _profile(a.id) for a in CATALOGUE}
_DF: dict[str, int] = {}
for _ws in PROFILES.values():
    for _w in _ws:
        _DF[_w] = _DF.get(_w, 0) + 1
THRESHOLD = 0.34


def _idf(w: str) -> float:
    return math.log(1 + len(PROFILES) / _DF.get(w, 0.5))


def scores(request: str) -> list[tuple[float, str]]:
    req = words(request)
    if not req:
        return []
    total = sum(_idf(w) for w in req)
    out = [(round(sum(_idf(w) for w in req & prof) / total, 4), a) for a, prof in PROFILES.items()]
    return sorted(out, reverse=True)


def _nearest(request: str, k: int = 3) -> list[str]:
    return [a for s, a in scores(request)[:k] if s > 0] or [
        "cycle.open",
        "project.open",
        "ask.open",
    ]


def route(request: str, *, threshold: float = THRESHOLD) -> Navigation:
    """A request to a route: the rules first, then the closest action if close enough, else a
    decline that names the nearest actions. Never runs anything."""
    check = screen(request)
    if not check.sent:
        return Navigation(
            Route(None), "kept on this machine: " + "; ".join(check.reasons), by="screened"
        )
    hit = rules(request)
    if hit is not None:
        return hit
    ranked = scores(request)
    if ranked and ranked[0][0] >= threshold:
        a = ranked[0][1]
        slots = {
            "file": _file(request),
            "date": _date(request),
            "number": _number(request),
            "invoice": _invoice(request),
            "document": _document(request),
        }
        if a in ("ask.ask", "help.how"):
            slots["question"] = request
        return Navigation(_route(a, **slots), "the closest action", by="scores")
    return Navigation(Route(None), "nothing the window does fits", _nearest(request), by="scores")


# --------------------------------------------------------------------------- Claude, when asked

_SLOT_SCHEMA = {
    "file": {"type": "string", "description": "a file's name"},
    "folder": {"type": "string", "description": "a folder's name"},
    "date": {"type": "string", "description": "a date, YYYY-MM-DD"},
    "number": {"type": "string", "description": "a whole number"},
    "invoice": {"type": "string", "description": "an invoice id as the list prints it"},
    "cycle": {"type": "string", "description": "a sealed cycle's date, YYYY-MM-DD"},
    "document": {"type": "string", "description": "a document's short name, such as 'Design 03'"},
    "event": {
        "type": "string",
        "enum": list(CONTACT_EVENTS)
        if not isinstance(CONTACT_EVENTS, dict)
        else list(CONTACT_EVENTS),
    },
    "question": {"type": "string", "description": "the request itself"},
}


def tools() -> list[dict[str, Any]]:
    """The catalogue as tools, one per action, each schema strict."""
    out = []
    for a in CATALOGUE:
        props = {s: _SLOT_SCHEMA[s] for s in a.slots}
        out.append(
            {
                "name": a.id.replace(".", "_"),
                "description": a.describes
                + (
                    " -- it writes, so it is only proposed for the user's click"
                    if a.kind in WRITES
                    else ""
                ),
                "strict": True,
                "input_schema": {
                    "type": "object",
                    "properties": props,
                    "required": [],
                    "additionalProperties": False,
                },
            }
        )
    return out


def cut_paths(text: str) -> str:
    """Every path cut to its last part, so no folder reaches Claude (FL-24)."""
    return re.sub(
        r"(?:[A-Za-z]:)?(?:[\\/][^\\/\s]+)+[\\/]?|(?:[^\\/\s]+[\\/])+[^\\/\s]+",
        lambda m: re.split(r"[\\/]", m.group(0).rstrip("\\/"))[-1],
        text,
    )


SYSTEM = (
    "You take a request from someone using a desktop window for a collections work list to the one "
    "action of the window that does it, filling only values the request itself gives. If no action "
    "fits, call no tool."
)


def route_with_claude(
    request: str, state: dict[str, Any] | None = None, *, client: Any = None
) -> Navigation:
    """Claude chooses from the catalogue, when asked. What is sent: the request and the window's
    state, every path cut to its file name, and the catalogue -- nothing else."""
    check = screen(request)
    if not check.sent:
        return Navigation(
            Route(None), "kept on this machine: " + "; ".join(check.reasons), by="screened"
        )
    if client is None:
        import anthropic

        from shironeko.assistant.guardrails import MAX_RETRIES, TIMEOUT_S

        client = anthropic.Anthropic(timeout=TIMEOUT_S, max_retries=MAX_RETRIES)
    from shironeko.assistant.rag import MODEL

    said = cut_paths(request)
    shown = {k: cut_paths(str(v)) for k, v in (state or {}).items() if v not in (None, "")}
    content = said + (
        "\n\nThe window now: " + "; ".join(f"{k}: {v}" for k, v in shown.items()) if shown else ""
    )
    sent = {
        "model": MODEL,
        "max_tokens": 1000,
        "system": SYSTEM,
        "tools": tools(),
        "tool_choice": {"type": "auto", "disable_parallel_tool_use": True},
        "messages": [{"role": "user", "content": content}],
    }
    response = client.messages.create(**sent)
    calls = [b for b in response.content if getattr(b, "type", None) == "tool_use"]
    if not calls:
        return Navigation(
            Route(None),
            "Claude found no action that fits",
            _nearest(request),
            by="claude",
            sent=sent,
        )
    name = calls[0].name.replace("_", ".", 1)
    if name not in BY_ID:
        return Navigation(
            Route(None),
            f"Claude named '{calls[0].name}', which the window does not have",
            _nearest(request),
            by="claude",
            sent=sent,
        )
    given = calls[0].input or {}
    extra = sorted(k for k in given if k not in BY_ID[name].slots)
    if extra:
        # a value the action does not take is a call outside the catalogue: refused, not trimmed
        return Navigation(
            Route(None),
            f"Claude gave '{calls[0].name}' {', '.join(extra)}, which it does not take",
            _nearest(request),
            by="claude",
            sent=sent,
        )
    args = {k: str(v) for k, v in given.items() if v not in (None, "")}
    return Navigation(
        Route(name, args), "Claude's choice from the catalogue", by="claude", sent=sent
    )


__all__ = [
    "DECLINE",
    "EXAMPLES",
    "THRESHOLD",
    "Navigation",
    "cut_paths",
    "route",
    "route_with_claude",
    "rules",
    "scores",
    "tools",
]
