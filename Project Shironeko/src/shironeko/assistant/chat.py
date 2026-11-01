# ruff: noqa: E501
"""The chat (component C-14, step 46): a conversation in the window, each message answered by the
one part that can answer it, saying which part answered and what the answer rests on.

The rules are tried in order, on this machine (D-18):

    1  screened   a key, a password or pasted rows: kept here, never among the turns sent (FL-32);
                  pasted rows are offered as invoices to load (FL-52)
    2  navigator  a request to go somewhere or do something in the window (C-13)
    3  row        one invoice's fact, read from its row by its exact id (C-15)
    4  query      a count, total, median, mean, share, extreme or ranking, by one read-only query
                  (C-15); a ledger question no template fits is declined, never retrieved (FL-29)
    5  worklist   which invoices to chase: the last sealed list, held invoices left out (FL-34)
    6  record     anything else: the project's record (C-12)

Claude is optional. Asked, with a key set, it may write a query no template fits -- from the
schema and the question alone (D-19) -- and the record assistant may answer from its passages. Every
ledger answer is composed here, from the result, and names its source: a file as loaded and not
run as a cycle, or a cycle and the date it scored as of (FL-30, FL-47).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from shironeko.assistant import navigate
from shironeko.assistant import query as Q
from shironeko.assistant.guardrails import SENSITIVE, screen
from shironeko.assistant.navigation import BY_ID, Route

PARTS = ("screened", "navigator", "row", "query", "worklist", "record", "decline")
_LONG_NUMBER = next(rx for what, rx in SENSITIVE if "card number" in what)
PAYEE_HINTS = re.compile(r"vendor|supplier|payee|beneficiar|merchant|creditor", re.I)
WORKLIST = re.compile(
    r"\bchas(?:e|ing)\b|\bcollect(?:ors?|ion)?\b|\bfollow(?:ing)? up\b|\bprioriti[sz]e\b|\bpriority\b|\brisk(?:y|iest|s)?\b|"
    r"\blikely to be (?:paid )?late\b|\bwork on\b|\bwork ?list\b|\bwho should (?:i|we) call\b"
)
LEDGER = re.compile(
    r"\binvoices?\b|\bbills?\b|\bpaid\b|\bpay(?:ment)?s?\b|\bamounts?\b|\bledger\b|\blate\b|\boverdue\b|\bowed?\b|\bspen[dt]\b|\brevenue\b|\bsales\b"
)
FOLLOW_UP = re.compile(
    r"^\s*(?:and|what about|how about|same for|also)\b|\b(?:its|their|that one|this one|them|it)\b",
    re.I,
)
CAN = (
    "I can count invoices, add up their amounts, take the median or average of days to pay or of "
    "amounts, give the share paid late or past a number of days, rank the {whos} -- or read one "
    "invoice by its id."
)


@dataclass
class Reply:
    """What the window shows for one message: the text, the part that answered and what it rests
    on, the query a computation ran and its reading, and whether anything left the machine."""

    text: str
    part: str
    sources: list[str] = field(default_factory=list)
    query: str | None = None
    reading: str | None = None
    declined: bool = False
    sent_to_claude: bool = False
    subject: dict[str, Any] = field(default_factory=dict)
    table: list[list[Any]] | None = None
    route: Route | None = None
    offer: str | None = None


@dataclass
class Source:
    """The invoice data the chat answers from, and how it came to be held."""

    ledger: Q.Ledger
    name: str
    kind: str  # 'file' or 'cycle'
    loaded_at: str
    who: str
    whos: str
    as_of: str | None = None
    cycle_id: str | None = None
    worklist: pd.DataFrame | None = None
    worklist_cycle: str | None = None
    # the cycle whose export this file's name matches and its bytes no longer do (FL-30)
    changed_since: str | None = None
    confirmed: bool = False

    def note(self) -> str:
        if self.kind == "cycle":
            return f"From cycle {self.cycle_id}, scored as of {self.as_of}."
        if self.changed_since:
            return (
                f"From {self.name} as it is now, loaded at {self.loaded_at} -- not the export cycle "
                f"{self.changed_since} read: the file has changed since."
            )
        return f"From {self.name}, as loaded at {self.loaded_at}, not run as a cycle."


def _words_for(column: str) -> list[str]:
    """What a team calls a column, from its name: 'reporting_entity' is 'reporting entity' and
    'entity'; 'Account No' is 'account no' and 'account'."""
    s = re.sub(r"[_\-]+", " ", str(column)).strip().lower()
    s = re.sub(r"\s+", " ", s)
    out = [s] if s else []
    head = re.sub(r"\b(?:id|no|nr|num|number|code|key|name|ref)\b", " ", s).split()
    if head:
        out.append(head[-1])
    return [w for w in dict.fromkeys(out) if w]


def _plural(word: str) -> str:
    return Q._plural(word)


def source_from_frame(
    frame: pd.DataFrame,
    mapping: dict[str, str] | None,
    *,
    name: str,
    kind: str = "file",
    payee: str | None = None,
    worklist: pd.DataFrame | None = None,
    **cycle: Any,
) -> Source:
    """A loaded canonical ledger as the chat's source. ``frame`` carries the adapter's canonical
    columns, and the payee's column beside them when the export has one."""
    payer_cols = [c for c, canon in (mapping or {}).items() if canon == "customer_id"]
    payer_words = _words_for(payer_cols[0]) if payer_cols else []
    names = {"customer_id": [*payer_words, *(w for w in Q.PAYER_WORDS if w not in payer_words)]}
    extras = {}
    if payee and payee in frame.columns:
        extras[payee] = payee
        names[Q._safe(payee)] = [
            *_words_for(payee),
            *(w for w in ("vendor", "supplier", "payee") if w not in _words_for(payee)),
        ]
    ledger = Q.Ledger(frame, extras=extras, names=names)
    who = payer_words[-1] if payer_words else "payer"
    return Source(
        ledger,
        name,
        kind,
        datetime.now().strftime("%H:%M"),
        who,
        _plural(who),
        worklist=worklist,
        **cycle,
    )


def last_cycle(store_dir: Path | str | None) -> tuple[dict[str, Any], pd.DataFrame | None] | None:
    """The last sealed cycle's record and list, read without making a store where there is none."""
    if not store_dir:
        return None
    from shironeko.cycles import STORE_FILE, CycleStore

    if not (Path(store_dir).expanduser() / STORE_FILE).exists():
        return None
    store = CycleStore(store_dir)
    sealed = [r for r in store.cycles() if r.get("sealed")]
    if not sealed:
        return None
    rec = sealed[-1]
    return rec, store.list_of(rec["cycle_id"])


def load_file(
    path: Path | str,
    mapping: dict[str, str] | None = None,
    *,
    net_terms_default: float | None = None,
    store_dir: Path | str | None = None,
    **choices: Any,
) -> Source:
    """A file of any supported type, read and loaded as the cycle would load it, held for the chat.
    With a store, the last sealed cycle's list is held beside it for 'what to chase'; and if this is
    the file that cycle read -- byte for byte -- answers name the cycle, while a file of the same name
    whose bytes have changed is said to have changed (FL-30)."""
    from shironeko.data import readers
    from shironeko.data.ledger_adapter import load_ledger

    reading = readers.read(path, mapping=mapping, **choices)
    raw = reading.frame
    frame, _report = load_ledger(raw, mapping, net_terms_default=net_terms_default)
    payee = next(
        (c for c in raw.columns if PAYEE_HINTS.search(str(c)) and c not in (mapping or {})), None
    )
    if payee is not None:
        ids_col = next(
            (c for c, canon in (mapping or {}).items() if canon == "invoice_id"), "invoice_id"
        )
        if ids_col in raw.columns:
            side = (
                raw[[ids_col, payee]]
                .drop_duplicates(ids_col)
                .rename(columns={ids_col: "invoice_id"})
            )
            side["invoice_id"] = side["invoice_id"].astype(str)
            frame = frame.merge(side, on="invoice_id", how="left")
    cycle: dict[str, Any] = {}
    held = last_cycle(store_dir)
    if held is not None:
        rec, wl = held
        cycle.update(worklist=wl, worklist_cycle=rec["cycle_id"])
        digest = readers.digest(path)
        if digest == rec.get("ledger_sha256"):
            cycle.update(kind="cycle", cycle_id=rec["cycle_id"], as_of=rec.get("as_of"))
        elif rec.get("ledger_name") == Path(path).name:
            cycle.update(changed_since=rec["cycle_id"])
    worklist = cycle.pop("worklist", None)
    return source_from_frame(
        frame, mapping, name=Path(path).name, payee=payee, worklist=worklist, **cycle
    )


class Conversation:
    """One conversation: the source it answers from, the turns it may send, and the last subject."""

    def __init__(
        self,
        source: Source | None = None,
        *,
        assistant: Any = None,
        threshold: float | None = None,
    ) -> None:
        self.source = source
        self.turns: list[str] = []
        self.subject: dict[str, Any] = {}
        self._assistant = assistant
        # the navigator's confidence floor, the one setting the router has: tuned on the
        # development set by the pipeline's chat stage, and adopted only if the sealed set agrees
        self.threshold = navigate.THRESHOLD if threshold is None else threshold

    # ---------------------------------------------------------------- the router
    def screened(self, message: str) -> list[str]:
        """Why a message is kept on this machine, if it is. A ledger's own ids are long numbers --
        'OK-2019-58217', 'A7011994420' -- so the guardrails' card-number rule does not hold a message
        back when every long number in it is an id the ledger holds; any other secret still does."""
        check = screen(message)
        if check.sent:
            return []
        reasons = list(check.reasons)
        card = next((r for r in reasons if "long account or card number" in r), None)
        if card and self.source is not None:
            L = self.source.ledger
            known = [*self._invoices(message)]
            for values, words in (
                (L.payers, L.words_for("customer_id")),
                (L.payees, L.words_for(L.payee) if L.payee else []),
            ):
                hit = L.find(message, values, words)
                if hit:
                    known.append(hit)
            runs = [m.group(0) for m in _LONG_NUMBER.finditer(message)]
            if runs and all(
                any(re.sub(r"[ \-]", "", run) in re.sub(r"[ \-]", "", k) for k in known)
                for run in runs
            ):
                reasons.remove(card)
        return reasons

    def route(self, message: str) -> str:
        """Which part answers, by the rules in order -- tested message by message."""
        if self.screened(message):
            return "screened"
        nav = navigate.rules(message)
        if (
            nav is not None
            and nav.route.action
            and BY_ID[nav.route.action].kind not in ("ask", "explain")
            and not self._ledger_question(message)
        ):
            return "navigator"
        if (
            self.source is not None
            and self._invoices(message)
            and not WORKLIST.search(message.lower())
        ):
            return "row"
        if (
            self.source is not None
            and Q.understand(self._with_subject(message), self.source.ledger) is not None
        ):
            return "query"
        if WORKLIST.search(message.lower()):
            return "worklist"
        if (
            nav is not None
            and nav.route.action
            and BY_ID[nav.route.action].kind not in ("ask", "explain")
        ):
            return "navigator"
        if self.source is not None and self._ledger_question(message):
            return "decline"
        if nav is None:
            scored = navigate.route(message, threshold=self.threshold)
            if (
                scored.route.action
                and BY_ID[scored.route.action].kind not in ("ask", "explain")
                and scored.by == "scores"
                and not LEDGER.search(message.lower())
            ):
                return "navigator"
        return "record"

    def _invoices(self, message: str) -> list[str]:
        return self.source.ledger.find_invoices(message) if self.source is not None else []

    def _ledger_question(self, message: str) -> bool:
        """A question about the ledger's invoices or its payers, whatever its words."""
        low = message.lower()
        if self.source is None:
            return False
        words = [
            *self.source.ledger.words_for("customer_id"),
            *(
                self.source.ledger.words_for(self.source.ledger.payee)
                if self.source.ledger.payee
                else []
            ),
        ]
        return bool(LEDGER.search(low)) or Q._mentions(" " + low + " ", words)

    def _with_subject(self, message: str) -> str:
        """A follow-up keeps the last answer's subject unless it names another (R-32)."""
        s = self.subject
        if not s or not FOLLOW_UP.search(message):
            return message
        if self.source is not None:
            L = self.source.ledger
            if L.find(message, L.payers, L.words_for("customer_id")) or self._invoices(message):
                return message
        if s.get("payer"):
            return f"{message.rstrip('?. ')} for {self.source.who if self.source else 'payer'} {s['payer']}?"
        if s.get("invoice"):
            return f"{message.rstrip('?. ')} for invoice {s['invoice']}?"
        return message

    # ---------------------------------------------------------------- one turn
    def say(self, message: str, *, use_claude: bool = False, client: Any = None) -> Reply:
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
            return Reply(
                f"Answering from {src.name} as it is now, not as cycle {src.changed_since} read it.",
                "query",
            )
        part = self.route(message)
        if part in ("row", "query") and src is not None and src.changed_since and not src.confirmed:
            return Reply(
                f"{src.name} has changed since cycle {src.changed_since} read it, so its figures are not "
                "the cycle's. Say 'use it anyway' to be answered from the file as it is now.",
                part,
                declined=True,
            )
        if part == "screened":
            reply = self._screened(message)
        else:
            # only what passed the screen joins the turns, redacted of anything the guardrails find
            self.turns.append(screen(message).redacted)
            handler = {
                "navigator": self._navigator,
                "row": self._row,
                "query": self._query,
                "worklist": self._worklist,
                "record": self._record,
                "decline": self._decline,
            }[part]
            reply = handler(message, use_claude=use_claude, client=client)
        if reply.subject:
            self.subject = reply.subject
        return reply

    def _screened(self, message: str) -> Reply:
        reasons = self.screened(message)
        pasted = any("pasted" in r for r in reasons)
        text = (
            "Kept on this machine, and not used or sent anywhere: "
            + "; ".join(reasons)
            + "."
            + (
                " These look like rows from a ledger -- load them as invoices from the Run a cycle screen, with Paste invoices, and ask about them there."
                if pasted
                else ""
            )
        )
        return Reply(text, "screened", offer="load_pasted" if pasted else None)

    def _navigator(self, message: str, **_: Any) -> Reply:
        nav = navigate.route(message, threshold=self.threshold)
        if nav.route.action is None:
            return self._record(message)
        a = BY_ID[nav.route.action]
        filled = ", ".join(f"{k}: {v}" for k, v in nav.route.slots.items())
        text = f"{a.describes}." + (f" Filled in -- {filled}." if filled else "")
        if a.kind == "propose":
            text += " It writes, so it waits, highlighted, for your click."
        return Reply(text, "navigator", route=nav.route)

    # ---------------------------------------------------------------- the ledger
    def _row(self, message: str, **_: Any) -> Reply:
        src = self.source
        inv = self._invoices(message)[0]
        r = src.ledger.row(inv)
        low = message.lower()
        who = src.who
        lines = []
        days = r.get("days_to_pay")
        paid = r.get("pay_dt")
        if re.search(r"\bdays?\b|\bhow long\b|\btake\b|\btook\b|\btime\b|\bpassed\b", low):
            lines.append(
                f"Invoice {inv} took {int(days)} days to pay."
                if days is not None and paid
                else f"Invoice {inv} has not been paid."
            )
        elif re.search(r"\bdue\b", low):
            lines.append(
                f"Invoice {inv} was due on {r.get('due_dt') or 'a date the ledger does not give'}."
            )
        elif re.search(r"\bwhen\b|\bdate\b|\bday\b|\bsettled\b|\bcleared\b", low):
            lines.append(
                f"Invoice {inv} was paid on {paid}."
                if paid
                else f"Invoice {inv} has not been paid."
            )
        elif re.search(r"\bwhich\b|\bwho\b|\bwhose\b|\bbehind\b|\bowns?\b", low) or Q._mentions(
            " " + low + " ", src.ledger.words_for("customer_id")
        ):
            lines.append(f"Invoice {inv} belongs to {who} {r.get('customer_id')}.")
        else:
            lines.append(f"Invoice {inv} is for {float(r.get('amount') or 0):,.2f}.")
        facts = [
            f"{who} {r.get('customer_id')}",
            f"amount {float(r['amount']):,.2f}" if r.get("amount") is not None else None,
            f"issued {r.get('inv_dt')}",
            f"due {r.get('due_dt')}" if r.get("due_dt") else None,
            f"paid {paid}" if paid else "unpaid",
        ]
        text = lines[0] + "\nThe invoice: " + "; ".join(f for f in facts if f) + ".\n" + src.note()
        return Reply(
            text,
            "row",
            sources=[src.name],
            subject={"invoice": inv, "payer": r.get("customer_id")},
            table=[[k, v] for k, v in r.items()],
        )

    def _query(self, message: str, *, use_claude: bool = False, client: Any = None) -> Reply:
        src = self.source
        asked = self._with_subject(message)
        q = Q.template(asked, src.ledger)
        sent = False
        if q is None and use_claude:
            # the turns before this one, each screened when it was said: never a reply, never a row
            q = Q.claude_query(asked, src.ledger, client=client, context=self.turns[-4:-1])
            sent = True
            if q is None:
                return self._decline(message, sent=True)
        if q is None:
            return self._decline(message)
        try:
            res = src.ledger.run(q)
        except Q.QueryError as e:
            return Reply(
                f"The query could not run: {e}. Ask it another way, or ask for one of the computations I know.",
                "query",
                query=q.sql,
                reading=q.reading,
                declined=True,
                sent_to_claude=sent,
            )
        text, table = compose(q, res, src)
        plan = q.plan
        subject = {
            "payer": (plan.phrase.get("payer") if plan else None) or self.subject.get("payer"),
            "kind": plan.agg if plan else "claude",
        }
        shown = q.sql + (f"\n  with: {', '.join(str(p) for p in q.params)}" if q.params else "")
        text += f"\nHow: {q.reading}." + (
            "\nClaude wrote this query from the column names alone; it ran here."
            if q.source == "claude"
            else ""
        )
        text += "\n" + src.note()
        return Reply(
            text,
            "query",
            sources=[src.name],
            query=shown,
            reading=q.reading,
            sent_to_claude=sent,
            subject={k: v for k, v in subject.items() if v},
            table=table,
        )

    def _decline(self, message: str, *, sent: bool = False, **_: Any) -> Reply:
        whos = self.source.whos if self.source else "payers"
        return Reply(
            "I can't answer that from this ledger by any computation I know, and I won't guess it from one invoice. "
            + CAN.format(whos=whos),
            "decline",
            declined=True,
            sent_to_claude=sent,
        )

    # ---------------------------------------------------------------- the list
    def _worklist(self, message: str, **_: Any) -> Reply:
        src = self.source
        wl = src.worklist if src is not None else None
        if wl is None or len(wl) == 0:
            return Reply(
                "There is no list yet for this data: it has not been run as a cycle. Run one from the Run a cycle screen, and the invoices to chase first will be listed, with why.",
                "worklist",
            )
        held = 0
        if "arm" in wl.columns:
            held = int((wl.arm == "hold").sum())
            wl = wl[wl.arm != "hold"]
        top = wl.sort_values("rank").head(10)
        lines = [
            f"{int(r['rank'])}. {r['invoice_id']} ({r['customer_id']}) -- {float(r['p_late']):.0%} likely late, {float(r['amount']):,.2f}; {r.get('action', '')}"
            for r in top.to_dict("records")
        ]
        text = f"Chase these first, from cycle {src.worklist_cycle}:\n" + "\n".join(lines)
        if held:
            text += f"\n{held:,} invoices the trial holds are left out: chasing them would spoil the experiment."
        return Reply(
            text,
            "worklist",
            sources=[f"cycle {src.worklist_cycle}"],
            table=[
                [r["rank"], r["invoice_id"], r["customer_id"], r["p_late"]]
                for r in top.to_dict("records")
            ],
        )

    # ---------------------------------------------------------------- the record
    def _record(self, message: str, *, use_claude: bool = False, client: Any = None) -> Reply:
        if self._assistant is None:
            from shironeko.assistant import Assistant

            self._assistant = Assistant()
        a = self._assistant.answer(message, use_claude=use_claude)
        declined = bool(a.extracted and a.extracted.get("declined"))
        return Reply(
            a.render(),
            "record",
            sources=[s.source for s in a.sources],
            declined=declined,
            sent_to_claude=a.mode == "claude",
        )


def _days(v: float) -> str:
    return f"{int(v)}" if float(v).is_integer() else f"{v:,.1f}"


def _pct(x: float) -> str:
    """A share with at least two significant figures: 37.2%, 5.2%, 0.52%."""
    p = 100 * float(x)
    if p == 0:
        return "0%"
    if abs(p) >= 1:
        return f"{p:.1f}%"
    if abs(p) >= 0.1:
        return f"{p:.2f}%"
    return f"{p:.3f}%"


def compose(q: Q.Query, res: Q.Result, src: Source) -> tuple[str, list[list[Any]] | None]:
    """A result in words, figures printed as the house prints them -- composed here, from the
    result, never by Claude."""
    plan = q.plan
    row = res.rows[0] if res.rows else None
    if row is None or all(v is None for v in row):
        return "Nothing in the ledger matches that.", None
    scope = ""
    if plan and plan.phrase.get("payer"):
        scope = f" for {src.who} {plan.phrase['payer']}"
    if plan and plan.phrase.get("payee"):
        scope += f" with {plan.phrase['payee']}"
    if plan is None:
        cols = res.columns
        table = [list(r) for r in res.rows[:10]]
        return "The query returned: " + "; ".join(
            f"{c} {v}" for c, v in zip(cols, row, strict=False)
        ), table
    agg = plan.agg
    if agg == "count":
        return f"{int(row[0]):,} invoices{scope}.", None
    if agg == "sum":
        return f"{float(row[0] or 0):,.2f} in total{scope}, over {int(row[1]):,} invoices.", None
    if agg in ("avg", "median"):
        word = "median" if agg == "median" else "average"
        if plan.measure in ("days_to_pay", "days_late"):
            what = "days to pay" if plan.measure == "days_to_pay" else "days late"
            return (
                f"The {word} is {_days(float(row[0]))} {what}{scope}, over {int(row[1]):,} paid invoices.",
                None,
            )
        return (
            f"The {word} amount is {float(row[0]):,.2f}{scope}, over {int(row[1]):,} invoices.",
            None,
        )
    if agg == "share":
        return f"{_pct(row[0])}{scope} ({int(row[1]):,} of {int(row[2]):,} invoices).", None
    if agg in ("max", "min"):
        word = "largest" if agg == "max" else "smallest"
        if plan.measure in ("days_to_pay", "days_late"):
            word = "longest" if agg == "max" else "shortest"
            return f"The {word} is {_days(float(row[1]))} days, on invoice {row[0]}{scope}.", None
        return f"The {word} invoice is {float(row[1]):,.2f}, invoice {row[0]}{scope}.", None
    if agg == "distinct":
        return (
            f"{int(row[0]):,} different {_plural(plan.phrase.get('group', src.who))}{scope}.",
            None,
        )
    if agg == "top":
        table = [list(r) for r in res.rows]
        fmt = (
            (lambda v: f"{int(v):,} invoices")
            if plan.by == "count"
            else (lambda v: f"{float(v):,.2f}")
        )
        first = f"{row[0]}, with {fmt(row[1])}."
        rest = "; ".join(f"{r[0]} ({fmt(r[1])})" for r in res.rows[1:3])
        return first + (f" Next: {rest}." if rest else ""), table
    return "The query returned: " + ", ".join(str(v) for v in row), None


__all__ = ["PARTS", "Conversation", "Reply", "Source", "compose", "load_file", "source_from_frame"]
