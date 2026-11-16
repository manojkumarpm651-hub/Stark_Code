# ruff: noqa: E501
"""The one assistant (component C-20, step 66): every message through one entry point.

    from shironeko.assistant.one import Assistant
    Assistant(source, store=store_dir).ask("why is INV0042 near the top?")

One turn, in order:

    1  screened   a key, a password or pasted rows: kept on the machine before any model reads it
                  (a rule, FL-32)
    2  choose     the intent model (shironeko.assistant.intent) weighs the signals the parts read
                  and the message's words, read through the one text layer, and names a skill;
                  on a kind the gate gave back to the chat's rules (D-36), the rules choose
    3  rules      whatever was chosen: with a ledger loaded, a question about it that no query
                  template understands is declined, never sent to the record (FL-29, FL-74); a
                  skill that needs a ledger or a list that is not loaded says so
    4  answer     by the skill: the window (the navigator, C-13, which only ever proposes a write),
                  an invoice's row or a query (C-15), the list (C-14), why an invoice is ranked or
                  its follow-ups -- read from the last sealed cycle's files as written (FL-76) --
                  or the record (C-12)

The parts keep what they do: this module chooses between them and adds the predictor's two skills.
One index serves the record and the window's catalogue (OneIndex), built once and shared by every
turn and every conversation. ``router='rules'`` keeps the chat's rule order instead of the model:
the gate measures both on the same cases (D-35, D-36).
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

import pandas as pd

from shironeko.assistant import chat as C
from shironeko.assistant import navigate
from shironeko.assistant import query as Q
from shironeko.assistant import text as T
from shironeko.assistant.guardrails import screen
from shironeko.assistant.intent import Intent
from shironeko.assistant.navigation import BY_ID, CATALOGUE
from shironeko.assistant.one_sets import SKILLS
from shironeko.paths import REPORTS

REGISTER = REPORTS / "b2b7" / "assistant" / "one.json"
# The predictor's words: from its development phrasings and the follow-ups module's own vocabulary.
FOLLOWUP_WORDS = re.compile(
    r"\bremind(?:er|ers|ing)?\b|\bclaim\b|\bstatutory\b|\binterest\b|\bfixed sum\b|\blate payment\b|\bfollow[- ]?ups?\b"
)
EXPLAIN_WORDS = re.compile(r"\bwhy\b|\bexplain|\breasons?\b|\bscore\b|\brisk\b")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-_/.]*[A-Za-z0-9]|[A-Za-z0-9]")


@dataclass
class OneReply(C.Reply):
    """The chat's reply, with the passages a record answer rests on and how sure the choice was."""

    passages: list[Any] = field(default_factory=list)
    probability: float | None = None

    @property
    def skill(self) -> str:
        return self.part

    @classmethod
    def of(cls, r: C.Reply, **extra: Any) -> OneReply:
        if isinstance(r, cls):
            for k, v in extra.items():
                setattr(r, k, v)
            return r
        return cls(**{f.name: getattr(r, f.name) for f in fields(C.Reply)}, **extra)


# --------------------------------------------------------------------------- the one index
class OneIndex:
    """One retrieval index over the record's passages and the window's catalogue, each a namespace:
    the record's searched by its own retriever with the settings training adopted, the catalogue's
    by the content words of each action's description. Built once and shared."""

    _shared: OneIndex | None = None
    # one index however many threads ask for it: the window warms it off its own thread while a
    # first turn may be asking for it on another
    _lock = threading.Lock()

    def __init__(self, record: Any = None) -> None:
        if record is None:
            from shironeko.assistant.rag import Assistant as Record

            record = Record()
        self.record = record
        self.catalogue = {
            a.id: set(T.content_words(f"{a.describes} {a.tab} {a.id.replace('.', ' ')}"))
            for a in CATALOGUE
        }
        self.builds = 1

    @classmethod
    def shared(cls, record: Any = None) -> OneIndex:
        with cls._lock:
            if cls._shared is None or (record is not None and cls._shared.record is not record):
                cls._shared = cls(record)
            return cls._shared

    def search(
        self, query: str, k: int = 8, *, namespace: str = "record"
    ) -> list[tuple[Any, float]]:
        if namespace == "record":
            return self.record.retrieve(query, k)
        if namespace == "catalogue":
            q = set(T.content_words(query))
            scored = [
                (len(q & w) / len(q | w) if q | w else 0.0, a) for a, w in self.catalogue.items()
            ]
            return [(a, round(s, 4)) for s, a in sorted(scored, reverse=True)[:k]]
        raise ValueError(f"no namespace {namespace!r}")

    def record_score(self, message: str) -> float:
        """How much of the message the record's best passage holds: its share of the content words."""
        words = set(T.content_words(message))
        hits = self.search(message, 1) if words else []
        if not hits:
            return 0.0
        return round(len(words & set(T.content_words(hits[0][0].text))) / len(words), 4)


# --------------------------------------------------------------------------- the last sealed cycle
@dataclass
class Cycle:
    """The last sealed cycle as the predictor's skills read it: its list and its follow-ups."""

    id: str
    listed: pd.DataFrame
    follow: pd.DataFrame | None = None

    def __post_init__(self) -> None:
        self.listed = self.listed.assign(invoice_id=self.listed.invoice_id.astype(str))
        self.rows = self.listed.drop_duplicates("invoice_id").set_index("invoice_id")
        if self.follow is not None:
            self.follow = self.follow.assign(invoice_id=self.follow.invoice_id.astype(str))
            self.follows = self.follow.drop_duplicates("invoice_id").set_index("invoice_id")
        else:
            self.follows = None
        self.ids = {i.lower(): i for i in self.rows.index}

    @classmethod
    def last(cls, store_dir: Path | str | None) -> Cycle | None:
        got = C.last_cycle(store_dir)
        if got is None or got[1] is None:
            return None
        rec, listed = got
        from shironeko.followups import FILE, read_followups

        follow = read_followups(Path(store_dir).expanduser() / "outputs" / rec["cycle_id"] / FILE)
        return cls(rec["cycle_id"], listed, follow)

    def invoice(self, message: str) -> str | None:
        for t in _ID.findall(message):
            hit = self.ids.get(t.lower())
            if hit is not None:
                return hit
        return None


def adopted_rules_keep(path: Path = REGISTER) -> set[str]:
    """The skills the gate left to the chat's rules (D-36): none until the sealed set is read.
    Read as data and checked as data: only a skill the rules can choose can be left to them."""
    return _kept(path, "rules_keep")


def adopted_rules_keep_loaded(path: Path = REGISTER) -> set[str]:
    """The skills left to the rules when a ledger is loaded, beside those: the ones the sealed set
    does not measure there, so the gate could not hand them over (FL-82)."""
    return _kept(path, "rules_keep_with_a_ledger")


def _kept(path: Path, key: str) -> set[str]:
    try:
        kept = json.loads(path.read_text(encoding="utf-8")).get("gate", {}).get(key, [])
        return {s for s in kept if s in C.PARTS}
    except (OSError, ValueError, AttributeError, TypeError):
        return set()


# --------------------------------------------------------------------------- the assistant
class Assistant:
    """One entry point for every message. ``source`` is the ledger loaded, as the chat holds it;
    ``cycle`` or ``store`` the last sealed list and its follow-ups."""

    def __init__(
        self,
        source: C.Source | None = None,
        *,
        cycle: Cycle | None = None,
        store: Path | str | None = None,
        intent: Intent | None = None,
        router: str = "model",
        rules_keep: set[str] | None = None,
        rules_keep_loaded: set[str] | None = None,
        record: Any = None,
        threshold: float | None = None,
    ) -> None:
        # Made at once, on whichever thread asks for it -- the window makes one on its own. The
        # record's index, the intent model, the gate's hand-over and the store's last list are
        # read on the first turn, which the window runs off its own thread (FL-80).
        self.conv = C.Conversation(source, assistant=None, threshold=threshold)
        self._record_given, self._store, self._cycle = record, store, cycle
        self._index: OneIndex | None = None
        self._kept_given = rules_keep is not None
        self.rules_keep: set[str] = set(rules_keep or ())
        self.rules_keep_loaded: set[str] = set(rules_keep_loaded or ())
        self.note: str | None = None
        self.router = router
        self.intent = intent
        self._ready = False

    def _load(self) -> None:
        """What a turn needs, read once: the one index, the store's last list and its follow-ups,
        the intent model and what the gate left to the rules."""
        if self._ready:
            return
        self._ready = True
        self._index = OneIndex.shared(self._record_given)
        self.conv._assistant = self._index.record
        if self._cycle is None and self._store:
            self._cycle = Cycle.last(self._store)
        src = self.conv.source
        if self._cycle is not None and src is not None and src.worklist is None:
            src.worklist, src.worklist_cycle = self._cycle.listed, self._cycle.id
        if self.router == "model" and self.intent is None:
            self.intent = Intent.load(allowed=set(SKILLS))
            if self.intent is None:
                self.router = "rules"
                self.note = "the intent model's register is missing or failed its check, so the chat's rules choose"
        if not self._kept_given:
            self.rules_keep = adopted_rules_keep()
            self.rules_keep_loaded = adopted_rules_keep_loaded()

    @property
    def index(self) -> OneIndex:
        self._load()
        return self._index  # type: ignore[return-value]

    @property
    def cycle(self) -> Cycle | None:
        self._load()
        return self._cycle

    @property
    def source(self) -> C.Source | None:
        return self.conv.source

    @property
    def turns(self) -> list[str]:
        return self.conv.turns

    # ---------------------------------------------------------------- reading a message
    def signals(self, message: str) -> dict[str, float]:
        """What the parts read in a message, as the intent model's inputs, each from 0 to 1."""
        low = message.lower()
        nav = navigate.rules(message)
        catalogue = self.index.search(message, 1, namespace="catalogue")
        src = self.source
        template = (
            src is not None
            and Q.understand(self.conv._with_subject(message), src.ledger) is not None
        )
        return {
            "navigator_rule": float(
                nav is not None
                and bool(nav.route.action)
                and BY_ID[nav.route.action].kind not in ("ask", "explain")
            ),
            "navigator_score": float(catalogue[0][1]) if catalogue else 0.0,
            "invoice_in_ledger": float(bool(src is not None and self.conv._invoices(message))),
            "invoice_on_list": float(
                self.cycle is not None and self.cycle.invoice(message) is not None
            ),
            "template": float(template),
            "list_words": float(bool(C.WORKLIST.search(low))),
            "ledger_words": float(bool(C.LEDGER.search(low))),
            "followup_words": float(bool(FOLLOWUP_WORDS.search(low))),
            "explain_words": float(bool(EXPLAIN_WORDS.search(low))),
            "record_score": self.index.record_score(message),
            "has_ledger": float(src is not None),
            "has_list": float(self.cycle is not None),
        }

    def choose(self, message: str) -> tuple[str, float | None]:
        """The skill that answers: screened first, then the model -- or the rules where the gate
        left a kind to them -- then the rules every choice is held to."""
        self._load()
        if self.conv.screened(message):
            return "screened", None
        rule = self.conv.route(message)
        if self.router == "rules" or self.intent is None:
            return rule, None
        skill, p = self.intent.decide(self.signals(message), T.content_words(message))
        # D-36, as corrected after the gate's first reading (FL-78): a skill the gate left to the
        # rules is theirs against the skills the rules can choose. Why an invoice is ranked and
        # its follow-ups are not among those -- the rules have no such choice to make -- so their
        # 'row' for a question about an invoice's place on the list is not theirs to keep.
        # And a kind the sealed set does not measure is not handed over (FL-82): with a ledger
        # loaded, what the rules send to the record or the window stays theirs.
        kept = self.rules_keep | (self.rules_keep_loaded if self.source is not None else set())
        if rule in kept and skill in C.PARTS:
            skill, p = rule, None
        return self.held_to_rules(message, skill, rule), p

    def held_to_rules(self, message: str, skill: str, rule: str = "decline") -> str:
        """The rules every choice is held to, in code the intent model cannot reach. FL-74: with a
        ledger loaded, a question about it that no template understands is declined, never sent to
        the record. And a skill whose input is not there -- an invoice's row with no invoice the
        ledger holds, a query no template understands -- gives way to the rules' own choice."""
        src = self.source
        understood = (
            src is not None
            and Q.understand(self.conv._with_subject(message), src.ledger) is not None
        )
        if (
            skill == "record"
            and src is not None
            and self.conv._ledger_question(message)
            and not self.conv._invoices(message)
            and not understood
        ):
            return "decline"
        if skill == "row" and (src is None or not self.conv._invoices(message)):
            return rule
        if skill == "query" and not understood:
            return rule
        return skill

    # ---------------------------------------------------------------- one turn
    def ask(self, message: str, *, use_claude: bool = False, client: Any = None) -> OneReply:
        self._load()
        src = self.source
        if (
            src is not None
            and src.changed_since
            and re.search(
                r"\buse (?:it|the file|the new file|the export) (?:anyway|as it is)\b",
                message.lower(),
            )
        ):
            src.confirmed = True
            return OneReply(
                f"Answering from {src.name} as it is now, not as cycle {src.changed_since} read it.",
                "query",
            )
        skill, p = self.choose(message)
        if (
            skill in ("row", "query")
            and src is not None
            and src.changed_since
            and not src.confirmed
        ):
            return OneReply(
                f"{src.name} has changed since cycle {src.changed_since} read it, so its figures are not the cycle's. Say 'use it anyway' to be answered from the file as it is now.",
                skill,
                declined=True,
            )
        if skill == "screened":
            reply = OneReply.of(self.conv._screened(message))
        else:
            self.conv.turns.append(screen(message).redacted)
            handler = {
                "navigator": self.conv._navigator,
                "row": self._needs_ledger(self.conv._row),
                "query": self._needs_ledger(self.conv._query),
                "worklist": self._worklist,
                "explain": self._explain,
                "followups": self._followups,
                "record": self._record,
                "decline": self.conv._decline,
            }[skill]
            reply = OneReply.of(handler(message, use_claude=use_claude, client=client))
        reply.probability = p
        if reply.subject:
            self.conv.subject = reply.subject
        return reply

    def say(self, message: str, **kw: Any) -> OneReply:
        """The window's chat calls say(): the same turn as ask()."""
        return self.ask(message, **kw)

    # ---------------------------------------------------------------- the skills
    def _needs_ledger(self, skill: Any) -> Any:
        def run(message: str, **kw: Any) -> C.Reply:
            if self.source is None:
                return OneReply(
                    "No invoices are loaded to answer from: load a ledger, or a cycle's export, first.",
                    "decline",
                    declined=True,
                )
            return skill(message, **kw)

        return run

    def _record(self, message: str, *, use_claude: bool = False, client: Any = None) -> OneReply:
        """The record assistant's own answer -- its statement, or a decline below its coverage floor
        -- citing the passage it rests on, as its own measure judged it."""
        rec = self.index.record
        a = rec.answer(message, use_claude=use_claude)
        if a.mode == "claude":
            pids = {s.pid for s in a.sources}
            return OneReply(
                a.text,
                "record",
                sources=[s.source for s in a.sources],
                sent_to_claude=True,
                passages=[x for x in rec.passages if x.pid in pids],
                reading=a.render(),
            )
        x = a.extracted or {}
        floor = getattr(getattr(rec, "answerer", None), "decline_coverage", 0.0) or 0.0
        declined = (
            bool(x.get("declined", True))
            or float(x.get("coverage") or 0.0) < floor
            or not x.get("answer")
        )
        cited = [p for p in rec.passages if p.pid == x.get("source")]
        text = "The record does not say." if declined else str(x["answer"])
        return OneReply(
            text,
            "record",
            sources=[s.source for s in a.sources],
            declined=declined,
            passages=[] if declined else cited,
            reading=a.render(),
        )

    def _invoice(self, message: str) -> str | None:
        """The invoice a question about the list names -- or, in a follow-up that names none, the
        one the last answer was about, if it is on the list (R-32)."""
        cyc = self.cycle
        if cyc is None:
            return None
        named = cyc.invoice(message)
        if named is not None:
            return named
        last = str(self.conv.subject.get("invoice") or "")
        if last and C.FOLLOW_UP.search(message):
            return cyc.ids.get(last.lower())
        return None

    def _no_list(self, part: str) -> OneReply:
        return OneReply(
            "There is no sealed list to read yet: run a cycle from the Run a cycle screen, and the list and its follow-ups will be here.",
            part,
            declined=True,
        )

    def _worklist(self, message: str, **kw: Any) -> C.Reply:
        if self.source is not None and self.source.worklist is not None:
            return self.conv._worklist(message, **kw)
        if self.cycle is None:
            return self._no_list("worklist")
        wl = self.cycle.listed
        if "arm" in wl.columns:
            wl = wl[wl.arm != "hold"]
        top = wl.sort_values("rank").head(10)
        lines = [
            f"{int(r['rank'])}. {r['invoice_id']} ({r['customer_id']}) -- {float(r['p_late']):.0%} likely late, {float(r['amount']):,.2f}; {r.get('action', '')}"
            for r in top.to_dict("records")
        ]
        return OneReply(
            f"Chase these first, from cycle {self.cycle.id}:\n" + "\n".join(lines),
            "worklist",
            sources=[f"cycle {self.cycle.id}"],
            table=[
                [r["rank"], r["invoice_id"], r["customer_id"], r["p_late"]]
                for r in top.to_dict("records")
            ],
        )

    def _explain(self, message: str, **_: Any) -> OneReply:
        """FL-76: the list's own figures, action and reasons for the invoice, as written; nothing else."""
        cyc = self.cycle
        if cyc is None:
            return self._no_list("explain")
        inv = self._invoice(message)
        if inv is None:
            return OneReply(
                f"Which invoice? Name it by its id, as the list from cycle {cyc.id} prints it, and I will say where it is on the list and why.",
                "explain",
                declined=True,
                sources=[f"cycle {cyc.id}"],
            )
        r = cyc.rows.loc[inv]
        reasons = [x.strip() for x in str(r.get("reason", "") or "").split(";") if x.strip()]
        text = (
            f"{inv} ({r['customer_id']}) is number {int(r['rank'])} on the list from cycle {cyc.id}: "
            f"{float(r['p_late']):.1%} likely to be paid late, in the segment '{r.get('segment', '')}'.\n"
            f"The list's action for it: {r.get('action', '')}\n"
            + (
                "Its reasons, as the list gives them:\n" + "\n".join(f"  - {x}" for x in reasons)
                if reasons
                else "The list gives no reasons for it."
            )
        )
        return OneReply(text, "explain", sources=[f"cycle {cyc.id}"], subject={"invoice": inv})

    def _followups(self, message: str, **_: Any) -> OneReply:
        """An invoice's reminder date or its statutory sums, as the follow-ups file holds them."""
        from shironeko.followups import CLAIM, DISPUTED, HELD, NO_CLAIM, REMIND

        cyc = self.cycle
        if cyc is None or cyc.follows is None:
            return self._no_list("followups")
        src = [f"cycle {cyc.id}"]
        inv = self._invoice(message)
        if inv is None:
            f = cyc.follow
            soon = f[f.follow_up == REMIND].head(10)
            lines = [
                f"{r['invoice_id']}: remind on {r['remind_on']}, due {r['due_dt']}"
                for r in soon.to_dict("records")
            ]
            n_claim = int((f.follow_up == CLAIM).sum())
            return OneReply(
                f"From cycle {cyc.id}'s follow-ups: {int((f.follow_up == REMIND).sum()):,} invoices to remind before they fall due"
                + (", the first:\n" + "\n".join(lines) if lines else ".")
                + f"\n{n_claim:,} overdue invoices carry a statutory sum; name one to see it.",
                "followups",
                sources=src,
            )
        if inv not in cyc.follows.index:
            return OneReply(
                f"{inv} is on neither part of cycle {cyc.id}'s follow-ups: it does not fall due before the next cycle, and it is not overdue.",
                "followups",
                sources=src,
                subject={"invoice": inv},
            )
        r = cyc.follows.loc[inv]
        kind = r["follow_up"]
        if kind == REMIND:
            text = f"Remind the payer of {inv} on {r['remind_on']}: it falls due on {r['due_dt']}. ({r['basis']})"
        elif kind == CLAIM:
            interest = r.get("statutory_interest")
            has_interest = interest is not None and not pd.isna(interest)
            text = (
                f"{inv} is {int(float(r['days_overdue']))} days overdue. Under the Late Payment of Commercial Debts (Interest) Act 1998 its supplier may claim "
                f"a fixed sum of {float(r['statutory_fixed_sum']):,.2f}"
                + (
                    f" and interest of {float(interest):,.2f} at {float(r['statutory_interest_rate']):.2%} a year"
                    if has_interest
                    else ""
                )
                + f": {float(r['statutory_total']):,.2f} in all. ({r['basis']})"
            )
        elif kind in (HELD, DISPUTED, NO_CLAIM):
            text = f"{inv}: {kind}. ({r['basis']})"
        else:
            text = f"{inv}: {kind}."
        return OneReply(text, "followups", sources=src, subject={"invoice": inv})


# --------------------------------------------------------------------------- the command line
def main(argv: list[str] | None = None) -> int:
    import argparse
    import sys

    ap = argparse.ArgumentParser(
        prog="python -m shironeko.assistant.one",
        description="Ask Project Shironeko's one assistant: the record, the window, the last list and its follow-ups.",
    )
    ap.add_argument("message", nargs="+", help="the message, in plain words")
    ap.add_argument("--store", help="a store, for its last sealed list and follow-ups")
    ap.add_argument("--json", action="store_true", help="print the reply as JSON")
    a = ap.parse_args(argv)
    r = Assistant(store=a.store).ask(" ".join(a.message))
    if a.json:
        print(
            json.dumps(
                {"text": r.text, "skill": r.part, "sources": r.sources, "declined": r.declined},
                indent=2,
            )
        )
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(r.text)
        print(
            f"\n-- answered by: {SKILLS.get(r.part, r.part)}"
            + (f"; resting on {', '.join(map(str, r.sources[:3]))}" if r.sources else "")
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "REGISTER",
    "Assistant",
    "Cycle",
    "OneIndex",
    "OneReply",
    "adopted_rules_keep",
    "adopted_rules_keep_loaded",
    "main",
]
