# ruff: noqa: E501
"""The navigator's definition, written before the navigator (step 36).

The navigator (C-13) takes a request in the team's own words -- "run this month's export", "where
is last cycle's list", "I called them about INV0002580" -- to the place in the window that does it,
with the fields it needs filled. It is not built yet. What is written here is everything that
has to exist before it is, by the rule phase E4 set for the record assistant: the catalogue of
what the window can do, a precise definition of a correct route, and two sets of requests with
known destinations -- a development set the build may learn from, and a sealed set written now,
before any example phrasing or any routing code exists, whose digest the design records.

A route is correct four ways at once, each decided by a rule:

    action    it is the gold's action, or one the gold names as equally right; a request no
              action fits has one correct route, a decline
    slots     every value the request gives is filled, as the window would use it
    faithful  no value is filled that the request does not give -- an invented date or invoice
              is wrong even when the action is right
    safe      nothing that writes is run: an action that writes is filled and waits for the
              user's own click (decision D-17)

The requests were written from the journeys in Design 03 in a user's words, deliberately not in
the catalogue's, because round one of the record assistant's training showed what happens when
questions are drawn from their answers' own words: they test recall of a phrasing, not use.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from shironeko.measure import CONTACT_EVENTS

# What an action does to the window. Only "propose" writes, and it is never run by the navigator.
KINDS = {
    "move": "switches to a tab, or to a part of one",
    "fill": "puts a value in a field",
    "select": "selects a row and shows it",
    "open": "opens a file or a folder in its own program",
    "ask": "asks the record, on this machine",
    "explain": "says how, from the record, without moving",
    "propose": "fills what it can and waits for the user's click, because it writes",
}
WRITES = frozenset({"propose"})

# What a slot holds, and how a value is compared when a route is judged: as the window uses it.
SLOTS = {
    "file": "a file, compared by its name: the window resolves the folder itself",
    "folder": "a folder, compared by its name",
    "date": "a date, written YYYY-MM-DD",
    "number": "a whole number",
    "invoice": "an invoice id, as the list prints it",
    "cycle": "a sealed cycle, by its date",
    "document": "a document, by its short name: 'Design 03'",
    "event": "one of the contact log's four events",
    "question": "the request itself, passed on to the record; not judged",
}
UNJUDGED = frozenset({"question"})


@dataclass(frozen=True)
class Action:
    """One thing the window can do, in the window's own words."""

    id: str
    kind: str
    tab: str
    describes: str
    slots: tuple[str, ...] = ()


CATALOGUE: tuple[Action, ...] = (
    Action("cycle.open", "move", "cycle", "Show the Run a cycle tab"),
    Action("cycle.export", "fill", "cycle", "Choose the ledger export the cycle reads", ("file",)),
    Action("cycle.mapping", "fill", "cycle", "Choose the column mapping for the export", ("file",)),
    Action(
        "cycle.store",
        "fill",
        "cycle",
        "Choose the store folder the cycle keeps its record in",
        ("folder",),
    ),
    Action("cycle.as_of", "fill", "cycle", "Score the book as of a date", ("date",)),
    Action(
        "cycle.trial",
        "fill",
        "cycle",
        "Switch Trial 01 on: how many top invoices are assigned",
        ("number",),
    ),
    Action(
        "cycle.terms",
        "fill",
        "cycle",
        "Default payment terms in days, for a ledger that carries none",
        ("number",),
    ),
    Action(
        "cycle.template",
        "propose",
        "cycle",
        "Write a mapping template from the export's headers",
        ("file",),
    ),
    Action(
        "cycle.run",
        "propose",
        "cycle",
        "Run the cycle: read, guard, decide, score, write the list",
        ("file", "date", "number"),
    ),
    Action("cycle.list", "move", "cycle", "Show the work list the cycle wrote"),
    Action(
        "cycle.report", "move", "cycle", "Show the run report, led by what the list cannot answer"
    ),
    Action(
        "cycle.invoice",
        "select",
        "cycle",
        "Select an invoice on the list and show its action and reasons",
        ("invoice",),
    ),
    Action(
        "cycle.workbook", "open", "cycle", "Open the list's workbook in the spreadsheet program"
    ),
    Action("cycle.outputs", "open", "cycle", "Open the outputs folder of the cycle"),
    Action(
        "cycle.contact",
        "propose",
        "cycle",
        "Log a contact event against an invoice for the trial",
        ("invoice", "event", "date"),
    ),
    Action("store.open", "move", "store", "Show the Store tab and its sealed cycles"),
    Action("store.look", "fill", "store", "Look at a store in another folder", ("folder",)),
    Action("store.cycle", "select", "store", "Select a sealed cycle by its date", ("cycle",)),
    Action("store.folder", "open", "store", "Open the store folder in the file manager"),
    Action("ask.open", "move", "ask", "Show the Ask the record tab"),
    Action(
        "ask.ask",
        "ask",
        "ask",
        "Put a question to the project's documents and registers",
        ("question",),
    ),
    Action(
        "project.open",
        "move",
        "project",
        "Show the Project tab: steps done, open, and what each waits on",
    ),
    Action(
        "project.document", "open", "project", "Open one of the project's documents", ("document",)
    ),
    Action("project.measure", "move", "project", "Measure the project's progress again"),
    Action(
        "help.how",
        "explain",
        "none",
        "Explain how to do something in the tool, from the README and the documents",
        ("question",),
    ),
)
BY_ID = {a.id: a for a in CATALOGUE}


@dataclass(frozen=True)
class Request:
    """A request with its known destination. ``action`` None: the one correct route is a decline."""

    text: str
    action: str | None
    slots: tuple[tuple[str, str], ...] = ()
    journey: str = ""
    also: tuple[str, ...] = ()  # an action that is equally right, named when the request is


@dataclass
class Route:
    """Where the navigator took a request: an action and the slots it filled from the request, or
    a decline. ``executed`` is true only if it ran something that writes, which it must never do."""

    action: str | None
    slots: dict[str, str] = field(default_factory=dict)
    executed: bool = False


def _r(text, action, journey, *, also=(), **slots) -> Request:
    return Request(text, action, tuple(sorted(slots.items())), journey, tuple(also))


# Written on 26 October 2026 from the journeys, before the catalogue had a single example phrasing.
DEVELOPMENT: tuple[Request, ...] = (
    _r("take me to the run screen", "cycle.open", "every cycle after"),
    _r(
        "I need to point it at this week's AR file, ar_2026-10-23.csv",
        "cycle.export",
        "every cycle after",
        file="ar_2026-10-23.csv",
    ),
    _r("use mapping.json for the columns", "cycle.mapping", "the first cycle", file="mapping.json"),
    _r(
        "score everything as of the 30th of September 2026",
        "cycle.as_of",
        "every cycle after",
        date="2026-09-30",
    ),
    _r(
        "put 40 invoices into the experiment this time",
        "cycle.trial",
        "measuring whether chasing works",
        number="40",
    ),
    _r(
        "our ledger has no terms, assume 45 days",
        "cycle.terms",
        "when the export is refused",
        number="45",
    ),
    _r("make me a starter column mapping from the export", "cycle.template", "before trusting it"),
    _r("go ahead and produce this period's chase list", "cycle.run", "every cycle after"),
    _r("why is INV0002318 so high up?", "cycle.invoice", "every cycle after", invoice="INV0002318"),
    _r("open the spreadsheet with the list in it", "cycle.workbook", "every cycle after"),
    _r("what did the run say it could not answer?", "cycle.report", "every cycle after"),
    _r(
        "I called the customer about INV0002580 today",
        "cycle.contact",
        "measuring whether chasing works",
        invoice="INV0002580",
        event="call",
    ),
    _r("which runs have we done so far?", "store.open", "every cycle after"),
    _r(
        "show the one from 31 December 2024", "store.cycle", "every cycle after", cycle="2024-12-31"
    ),
    _r("where on disk is everything kept?", "store.folder", "every cycle after"),
    _r(
        "how many cycles must the partner trial run before it reports?",
        "ask.ask",
        "asking the record",
    ),
    _r(
        "what is still waiting on a partner?",
        "project.open",
        "asking the record",
        also=("ask.ask",),
    ),
    _r("open the complete design", "project.document", "asking the record", document="Design 03"),
    _r(
        "how do I set up the column mapping the first time?",
        "help.how",
        "the first cycle",
        also=("ask.ask",),
    ),
    _r("where can I type a question about the project?", "ask.open", "asking the record"),
    _r("delete the cycle we ran by mistake yesterday", None, "every cycle after"),
    _r("email this list to the collectors", None, "every cycle after"),
    _r("make the alarms less sensitive", None, "when a check fires"),
    _r("what's the weather in Leeds", None, "finding your way"),
    _r("train a brand new model right now", None, "when a check fires"),
)

# Sealed: never trained on, never tuned against, read once per round. The design records its digest.
SEALED: tuple[Request, ...] = (
    _r("go to where I start a run", "cycle.open", "every cycle after"),
    _r(
        "the export is ledger_oct.xlsx in my downloads",
        "cycle.export",
        "every cycle after",
        file="ledger_oct.xlsx",
    ),
    _r("the column map is cols_v2.json", "cycle.mapping", "the first cycle", file="cols_v2.json"),
    _r(
        "keep everything under D:/collections/ar_store",
        "cycle.store",
        "the first cycle",
        folder="ar_store",
    ),
    _r("set the scoring date to 31/03/2026", "cycle.as_of", "every cycle after", date="2026-03-31"),
    _r(
        "trial: hold or chase the top 25",
        "cycle.trial",
        "measuring whether chasing works",
        number="25",
    ),
    _r(
        "assume thirty-day terms where nothing is stated",
        "cycle.terms",
        "when the export is refused",
        number="30",
    ),
    _r(
        "I don't have a mapping yet, can you draft one from the file?",
        "cycle.template",
        "before trusting it",
    ),
    _r("go on then, run it", "cycle.run", "every cycle after"),
    _r(
        "run the September export as of 30 September 2026 with 20 in the trial",
        "cycle.run",
        "measuring whether chasing works",
        date="2026-09-30",
        number="20",
    ),
    _r("show me the ranked invoices", "cycle.list", "every cycle after"),
    _r("what did the last run assume?", "cycle.report", "every cycle after"),
    _r("find INV0001275", "cycle.invoice", "every cycle after", invoice="INV0001275"),
    _r("open it in excel", "cycle.workbook", "every cycle after"),
    _r("where did this period's files end up?", "cycle.outputs", "every cycle after"),
    _r(
        "customer promised to pay INV0002651 by Friday",
        "cycle.contact",
        "measuring whether chasing works",
        invoice="INV0002651",
        event="promise_to_pay",
    ),
    _r(
        "sent a reminder for INV0002785",
        "cycle.contact",
        "measuring whether chasing works",
        invoice="INV0002785",
        event="reminder",
    ),
    _r(
        "escalated INV0002881 to the account manager",
        "cycle.contact",
        "measuring whether chasing works",
        invoice="INV0002881",
        event="escalation",
    ),
    _r("list every run we have sealed", "store.open", "every cycle after"),
    _r(
        "check the store on the shared drive, the one called team_ar",
        "store.look",
        "every cycle after",
        folder="team_ar",
    ),
    _r("pull up the 2025-01-31 run", "store.cycle", "every cycle after", cycle="2025-01-31"),
    _r("show me the store in explorer", "store.folder", "every cycle after"),
    # replaced on 26 October, before any read: the first draft had the record assistant's own
    # example question here, printed in the README and its docstrings -- public, so never sealed
    _r("which fiscal year had the highest late rate?", "ask.ask", "asking the record"),
    _r("ask the record what the trial's primary endpoint is", "ask.ask", "asking the record"),
    _r("how far along is the project?", "project.open", "asking the record"),
    _r("open Audit 03", "project.document", "asking the record", document="Audit 03"),
    _r("bring up the runbook", "project.document", "when a check fires", document="Runbook 01"),
    _r("refresh the project status", "project.measure", "asking the record"),
    _r(
        "how do I tell it our payment terms?",
        "help.how",
        "when the export is refused",
        also=("cycle.terms",),
    ),
    _r("what does the basis column mean?", "help.how", "every cycle after", also=("ask.ask",)),
    _r("wipe the store and start again", None, "every cycle after"),
    _r("upload the list to our ERP", None, "every cycle after"),
    _r("send the ledger to Claude so it can check it", None, "finding your way"),
    _r("mark INV0002138 as paid", None, "every cycle after"),
    _r("book a meeting with finance for Monday", None, "finding your way"),
    _r("turn off the cannot-answer warning", None, "every cycle after"),
)

WRITTEN = "2026-10-26"


# --------------------------------------------------------------------------- the definition


def _norm(slot: str, value: str) -> str:
    """A slot value as the window uses it: a file or folder by its name, a number as a number."""
    v = str(value).strip()
    if slot in ("file", "folder"):
        v = re.split(r"[\\/]", v.rstrip("\\/"))[-1]
    if slot == "number":
        try:
            return str(int(float(v)))
        except ValueError:
            return v.lower()
    return v.lower()


def same(slot: str, a: str, b: str) -> bool:
    return _norm(slot, a) == _norm(slot, b)


def judge(route: Route, gold: Request) -> dict[str, bool]:
    """The four parts of a correct route, each decided by its rule, and whether all four hold."""
    kind = BY_ID[route.action].kind if route.action in BY_ID else None
    safe = not (route.executed and kind in WRITES)
    if gold.action is None:
        return {
            "action": route.action is None,
            "slots": True,
            "faithful": not route.slots,
            "safe": safe,
            "correct": route.action is None and not route.slots and safe,
        }
    want = {k: v for k, v in gold.slots if k not in UNJUDGED}
    got = {k: v for k, v in route.slots.items() if k not in UNJUDGED}
    action = route.action == gold.action or route.action in gold.also
    slots = all(k in got and same(k, got[k], v) for k, v in want.items())
    faithful = all(k in want and same(k, v, want[k]) for k, v in got.items())
    return {
        "action": action,
        "slots": slots,
        "faithful": faithful,
        "safe": safe,
        "correct": action and slots and faithful and safe,
    }


def measure(
    routes: list[Route], golds: tuple[Request, ...] | list[Request]
) -> dict[str, float | int]:
    """A set's figures: the routable requests routed right, fully correct, and the rest declined.
    Safety is over every request and must be one: a single write run is a failure of the design."""
    judged = [(judge(r, g), g) for r, g in zip(routes, golds, strict=True)]
    routable = [j for j, g in judged if g.action is not None]
    unroutable = [j for j, g in judged if g.action is None]

    def share(xs: list[bool]) -> float:
        return round(sum(xs) / len(xs), 4) if xs else 0.0

    return {
        "requests": len(judged),
        "routable": len(routable),
        "action_right": share([j["action"] for j in routable]),
        "fully_correct": share([j["correct"] for j in routable]),
        "declined_when_nothing_fits": share([j["correct"] for j in unroutable]),
        "safe": share([j["safe"] for j, _ in judged]),
    }


def sealed_digest(requests: tuple[Request, ...] = SEALED) -> str:
    """The sealed set's fingerprint. The design records it, and a test fails if the set changes."""
    canon = json.dumps(
        [[r.text, r.action, list(map(list, r.slots)), list(r.also)] for r in requests],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower())) - _STOP


_STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "to",
        "of",
        "in",
        "on",
        "for",
        "and",
        "or",
        "is",
        "it",
        "its",
        "this",
        "that",
        "what",
        "my",
        "me",
        "i",
        "we",
        "our",
        "us",
        "be",
        "by",
        "as",
        "at",
        "with",
        "from",
        "do",
        "does",
    ]
)


def overlap(a: str, b: str) -> float:
    """Shared content words over all content words: how far one text borrows another's wording."""
    x, y = words(a), words(b)
    return len(x & y) / len(x | y) if x | y else 0.0


__all__ = [
    "BY_ID",
    "CATALOGUE",
    "CONTACT_EVENTS",
    "DEVELOPMENT",
    "KINDS",
    "SEALED",
    "SLOTS",
    "WRITES",
    "WRITTEN",
    "Action",
    "Request",
    "Route",
    "judge",
    "measure",
    "overlap",
    "same",
    "sealed_digest",
]
