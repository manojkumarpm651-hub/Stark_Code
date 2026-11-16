# ruff: noqa: E501
"""The read-only query tool (component C-15, step 46): a computation over a team's ledger,
answered by one bounded query on this machine.

Feasibility 03 found that retrieval answers a ledger's lookups and almost none of its computations
-- and answers those anyway, from the nearest invoice. A count, a total, a median or a 'which has the
most' is written in no row: it is computed. So the chat (C-14) asks this tool, which holds the ledger
the window loaded in Python's own sqlite3, in memory, made read-only, and runs one SELECT at a time
under an authoriser that allows reading the invoices table and a short list of functions and nothing
else (FL-28) -- stopped at its time bound, cut at its row bound.

A question becomes a query by a template here first (understand, then build); Claude writes one only
when asked, with a key set, and no template fits -- from the schema alone, never a row (D-19).
Whoever wrote it, the query comes back with a plain reading built from its own clauses (FL-37), and
the late flag and the due date are the adapter's and the guards', never derived again here (FL-36).
The days from invoice to payment are computed once, at load, from the two dates as the ledger holds
them, and named as such.
"""

from __future__ import annotations

import re
import sqlite3
import statistics
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

TABLE = "invoices"
MAX_ROWS = 200
MAX_SECONDS = 2.0
# What a query may call. Everything else -- a write, ATTACH, PRAGMA, another table, a recursive
# query -- is refused by the authoriser before it reaches the data (FL-28).
ALLOWED_FUNCTIONS = frozenset(
    {
        "count",
        "sum",
        "total",
        "avg",
        "min",
        "max",
        "median",
        "round",
        "abs",
        "julianday",
        "date",
        "strftime",
        "lower",
        "upper",
        "coalesce",
        "ifnull",
        "nullif",
        "length",
        "substr",
        "instr",
        "trim",
        "iif",
    }
)

# The ledger's own columns as the adapter loads them, with what each means. A team's extra columns
# -- a payee, a department -- are kept beside them as text, under names made safe for SQL.
MEANINGS = {
    "invoice_id": "the invoice's id, as text",
    "customer_id": "the payer: who pays the invoice",
    "inv_dt": "the invoice date, YYYY-MM-DD",
    "due_dt": "the due date, YYYY-MM-DD, as the adapter derived it",
    "pay_dt": "the payment date, YYYY-MM-DD; empty while unpaid",
    "amount": "the invoice's amount",
    "open_amount": "what is still owed on it",
    "terms": "payment terms in days",
    "days_late": "days paid after the due date, as the adapter derived it",
    "late": "1 if paid after its due date or written off, 0 if not, empty while it cannot yet be known -- the ledger's own flag",
    "disputed": "1 if disputed",
    "written_off": "1 if written off",
    "currency": "the currency",
    "days_to_pay": "days from the invoice date to the payment date, as the ledger's two dates give them",
}
_CANONICAL = tuple(k for k in MEANINGS if k != "days_to_pay")


class QueryError(ValueError):
    """A query refused before it ran, or stopped while it ran."""


@dataclass
class Query:
    """One query, what wrote it, and what it computes in plain words."""

    sql: str
    params: tuple[Any, ...] = ()
    template: str = ""
    source: str = "template"  # 'template' or 'claude'
    reading: str = ""
    plan: Plan | None = None


@dataclass
class Result:
    columns: list[str]
    rows: list[tuple[Any, ...]]
    truncated: bool
    seconds: float
    query: Query


@dataclass
class Plan:
    """What a question asks, before it is SQL: an aggregate of a measure, under conditions, and for
    a ranking, what it groups by."""

    agg: str  # count, sum, avg, median, share, max, min, distinct, top
    measure: str = "rows"  # rows, amount, days_to_pay, days_late
    where: list[tuple[str, str, Any]] = field(default_factory=list)
    condition: tuple[str, str, Any] | None = None  # what a share is the share of
    group: str | None = None
    by: str = "count"  # a ranking's order: count, or sum of the measure
    k: int = 5
    phrase: dict[str, str] = field(default_factory=dict)


class _Median:
    """SQLite has no median; this is the same one pandas takes."""

    def __init__(self) -> None:
        self.values: list[float] = []

    def step(self, value: Any) -> None:
        if value is not None:
            self.values.append(float(value))

    def finalize(self) -> float | None:
        return statistics.median(self.values) if self.values else None


def _safe(name: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z_]+", "_", str(name).strip()).strip("_").lower() or "column"
    return s if not s[0].isdigit() else f"c_{s}"


def _authorizer(action: int, arg1: Any, arg2: Any, _db: Any, _source: Any) -> int:
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        return sqlite3.SQLITE_OK if arg1 == TABLE else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        return (
            sqlite3.SQLITE_OK
            if str(arg2 or "").lower() in ALLOWED_FUNCTIONS
            else sqlite3.SQLITE_DENY
        )
    return sqlite3.SQLITE_DENY


def _longest_first(value: str) -> tuple[int, str]:
    """The order a ledger's names are searched in: the longest first, then by the name itself."""
    return (-len(value), value)


class Ledger:
    """The ledger held for queries: an in-memory database made read-only, and what its columns are
    called -- the canonical names, and the words the team's own export used for them."""

    def __init__(
        self,
        frame: pd.DataFrame,
        *,
        extras: dict[str, str] | None = None,
        names: dict[str, list[str]] | None = None,
    ) -> None:
        cols = [c for c in _CANONICAL if c in frame.columns]
        out = pd.DataFrame(index=frame.index)
        for c in cols:
            s = frame[c]
            if c.endswith("_dt"):
                out[c] = pd.to_datetime(s, errors="coerce").dt.strftime("%Y-%m-%d")
            elif c in ("invoice_id", "customer_id", "currency"):
                out[c] = s.astype("string").where(s.notna(), None)
            else:
                out[c] = pd.to_numeric(s, errors="coerce")
        if "inv_dt" in frame.columns and "pay_dt" in frame.columns:
            out["days_to_pay"] = (
                pd.to_datetime(frame.pay_dt, errors="coerce")
                - pd.to_datetime(frame.inv_dt, errors="coerce")
            ).dt.days
        # extras: {display name: the frame's column}, kept as text under safe names
        self.extras: dict[str, str] = {}
        for display, col in (extras or {}).items():
            if col in frame.columns:
                safe = _safe(display)
                while safe in out.columns:
                    safe += "_x"
                out[safe] = frame[col].astype("string").where(frame[col].notna(), None)
                self.extras[safe] = display
        self.columns = list(out.columns)
        self.rows = len(out)
        self.names = {k: [w.lower() for w in v] for k, v in (names or {}).items()}
        self._lock = threading.Lock()
        con = sqlite3.connect(":memory:", check_same_thread=False)
        con.create_aggregate("median", 1, _Median)
        out.to_sql(TABLE, con, index=False)
        if "invoice_id" in out.columns:
            con.execute(f'CREATE INDEX ix_invoice ON {TABLE} ("invoice_id")')
        con.execute("PRAGMA query_only = ON")
        con.set_authorizer(_authorizer)
        self.con = con
        # Longest first, and names of one length in their own order (step 68, FL-83): sorted by
        # length alone, they kept the order a set happened to give them, which differs from one
        # run to the next -- so which of two names a question held was found first could too.
        self.payers = (
            sorted({str(v) for v in out["customer_id"].dropna()}, key=_longest_first)
            if "customer_id" in out.columns
            else []
        )
        self.payee = next((k for k in self.extras if self.names.get(k)), None)
        self.payees = (
            sorted({str(v) for v in out[self.payee].dropna()}, key=_longest_first)
            if self.payee
            else []
        )

    # ---------------------------------------------------------------- what may be said of it
    def schema(self) -> dict[str, Any]:
        """Column names and meanings, and the question's words for them -- never a value (D-19)."""
        cols = {
            c: MEANINGS.get(c, f"the export's column '{self.extras.get(c, c)}', as text")
            for c in self.columns
        }
        return {
            "table": TABLE,
            "columns": cols,
            "called": {k: v for k, v in self.names.items() if v},
            "functions": sorted(ALLOWED_FUNCTIONS),
            "median": "median(x) is available as an aggregate",
        }

    def words_for(self, column: str) -> list[str]:
        return self.names.get(column, [])

    # ---------------------------------------------------------------- running
    def run(
        self, query: Query, *, max_rows: int = MAX_ROWS, max_seconds: float = MAX_SECONDS
    ) -> Result:
        sql = check(query.sql)
        deadline = time.monotonic() + max_seconds
        with self._lock:
            self.con.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
            t0 = time.monotonic()
            try:
                cur = self.con.execute(sql, query.params)
                rows = cur.fetchmany(max_rows + 1)
                names = [d[0] for d in cur.description or []]
            except sqlite3.OperationalError as e:
                if "interrupted" in str(e):
                    raise QueryError(
                        f"the query ran past its {max_seconds:g}-second bound and was stopped"
                    ) from e
                raise QueryError(f"the query could not run: {e}") from e
            except sqlite3.DatabaseError as e:
                raise QueryError(f"the query was refused: {e}") from e
            finally:
                self.con.set_progress_handler(None, 0)
        if not query.reading:
            query.reading = reading(sql, query.params, self)
        return Result(
            names, rows[:max_rows], len(rows) > max_rows, round(time.monotonic() - t0, 4), query
        )

    def row(self, invoice_id: str) -> dict[str, Any] | None:
        """One invoice by its exact id, compared as text: 0042 is never read as 42."""
        if "invoice_id" not in self.columns:
            return None
        q = Query(f"SELECT * FROM {TABLE} WHERE invoice_id = ? LIMIT 2", (str(invoice_id),), "row")
        res = self.run(q)
        if not res.rows:
            q = Query(
                f"SELECT * FROM {TABLE} WHERE invoice_id = ? COLLATE NOCASE LIMIT 2",
                (str(invoice_id),),
                "row",
            )
            res = self.run(q)
        if len(res.rows) != 1:
            return None
        return dict(zip(res.columns, res.rows[0], strict=True))

    def has_invoice(self, invoice_id: str) -> bool:
        return self.row(invoice_id) is not None

    def find_invoices(self, text: str) -> list[str]:
        """Invoice ids a question names, exactly as the ledger writes them. A token counts only if it
        looks like an id -- letters and digits together, or five characters or more -- or follows
        the word invoice, so '45 days' is never read as invoice 45."""
        hits = []
        for m in re.finditer(r"[A-Za-z0-9][A-Za-z0-9_\-/.#]*[A-Za-z0-9]|\d", text):
            t = m.group(0)
            if not any(ch.isdigit() for ch in t):
                continue
            named = re.search(r"(?i)(?:invoice|inv|bill|#|no\.?|number)\s*$", text[: m.start()])
            if not (named or len(t) >= 5 or (re.search(r"[A-Za-z]", t) and re.search(r"\d", t))):
                continue
            r = self.row(t)
            if r is not None and str(r["invoice_id"]) not in hits:
                hits.append(str(r["invoice_id"]))
        return hits

    def find(self, text: str, values: list[str], words: list[str] | None = None) -> str | None:
        """The longest of a column's values the question names, as a whole word or phrase. A short
        value must match its case ('IT', never 'it'), and a value of digits alone must follow one
        of the column's own words ('vendor 316', never '316 days')."""
        flat = " " + re.sub(r"\s+", " ", text) + " "
        low = flat.lower()
        for v in values:
            vv = v.strip()
            if len(vv) < 2:
                continue
            hay, needle = (flat, vv) if len(vv) <= 4 else (low, vv.lower())
            # step 66: most of a ledger's thousands of values are not in the question at all, and a
            # plain search says so without building a pattern for each -- the same answer, sooner
            if needle not in hay:
                continue
            for m in re.finditer(re.escape(needle), hay):
                i, j = m.start(), m.end()
                if hay[i - 1].isalnum() or (j < len(hay) and hay[j].isalnum()):
                    continue
                if vv.isdigit():
                    before = low[:i].rstrip()
                    if not any(before.endswith(w) for w in (words or [])):
                        continue
                return v
        return None


def check(sql: str) -> str:
    """One SELECT, nothing after it: anything else is refused before it reaches the database."""
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        raise QueryError("only one statement may run")
    if not re.match(r"(?is)^\s*(select|with)\b", s):
        raise QueryError("only a SELECT may run")
    return s


# --------------------------------------------------------------------------- understanding


_N = re.compile(
    r"(?:more than|over|longer than|past|beyond|exceed(?:ing|s|ed)?|greater than|above|after|>)\s*(\d{1,4})\s*(?:days?|d)\b"
)
_LATE_DAYS = re.compile(
    r"(\d{1,4})\s*(?:\+\s*)?days?\s*(?:late|overdue|past due|past the due date)"
)
_LATE = re.compile(
    r"\b(?:late|after (?:its|the|their) due date|after due|overdue|past due|behind on)\b"
)
_ON_TIME = re.compile(r"\bon time\b|\bbefore (?:the|its) due date\b")
_OPEN = re.compile(r"\b(?:unpaid|open|outstanding|not (?:yet )?paid|still owed|still open)\b")
_YEAR = re.compile(
    r"\b(?:in|during|for|from)\s+(?:fy\s*|fiscal year\s*|the year\s*)?((?:19|20)\d{2})\b"
)
_TOP_K = re.compile(r"\btop\s+(\d{1,2})\b|\b(\d{1,2})\s+(?:biggest|largest|highest|slowest|most)\b")
_WITHHELD = re.compile(r"\b(?:withheld|missing|blank|unknown|empty|no)\b")

AGG_WORDS = {
    "median": re.compile(r"\bmedian\b|\bmiddle value\b|\busually\b|\btypical(?:ly)?\b"),
    "avg": re.compile(r"\baverage\b|\bmean\b|\bon average\b|\bavg\b"),
    "share": re.compile(
        r"\bshare\b|\bpercent(?:age)?\b|%|\bproportion\b|\bfraction\b|\bportion\b|\bhow often\b|\brate\b|\bratio\b"
    ),
    "sum": re.compile(
        r"\btotal\b|\bsum\b|\badd(?:s|ed)? up\b|\bcombined\b|\baltogether\b|\bin all\b|\bhow much\b"
    ),
    "count": re.compile(r"\bhow many\b|\bcount\b|\bnumber of\b|\bsize of\b|\bquantity of\b"),
    "max": re.compile(
        r"\blargest\b|\bbiggest\b|\bhighest\b|\bmaximum\b|\bmax\b|\blongest\b|\bslowest\b|\bgreatest\b"
    ),
    "min": re.compile(
        r"\bsmallest\b|\blowest\b|\bminimum\b|\bmin\b|\bshortest\b|\bfastest\b|\bquickest\b"
    ),
}
DAYS_WORDS = re.compile(
    r"\bdays?\b|\bhow long\b|\btime to pay\b|\btime to payment\b|\bpayment time\b|\bto pay\b|\bto settle\b|\btook to\b|\btake to\b|\btakes to\b|\bslowest\b|\bfastest\b|\bquickest\b|\blongest\b|\bshortest\b|\bwait"
)
AMOUNT_WORDS = re.compile(
    r"\bamounts?\b|\bvalues?\b|\bmoney\b|\bspend\b|\bspent\b|\binvoiced\b|\$|£|€|\bdollars?\b|\bbig(?:gest)?\b|\blarge(?:st)?\b|\bsize\b|\bworth\b|\bsums?\b|\btotal\b"
)
INVOICE_WORDS = re.compile(
    r"\binvoices?\b|\bbills?\b|\brows?\b|\bentries\b|\brecords?\b|\bdocuments?\b"
)
PAYER_WORDS = ("payer", "customer", "client", "buyer", "debtor", "account")


def _plural(word: str) -> str:
    if re.search(r"[^aeiou]y$", word):
        return word[:-1] + "ies"
    return word + ("es" if word.endswith(("s", "x", "ch", "sh")) else "s")


def _mentions(text: str, words: list[str]) -> bool:
    for w in words:
        for form in {w, _plural(w)}:
            if re.search(rf"(?<![a-z0-9]){re.escape(form)}(?![a-z0-9])", text):
                return True
    return False


def understand(question: str, ledger: Ledger) -> Plan | None:
    """What a question asks of the ledger, by rules -- or None, when no rule fits it. None is not a
    guess: the chat declines and says what it can compute instead (FL-29)."""
    raw = question.strip()
    low = " " + re.sub(r"\s+", " ", raw.lower()) + " "
    payer_words = ledger.words_for("customer_id") or list(PAYER_WORDS)
    payee_words = ledger.words_for(ledger.payee) if ledger.payee else []
    payer = ledger.find(raw, ledger.payers, payer_words)
    payee = ledger.find(raw, ledger.payees, payee_words) if ledger.payee else None
    # the entities' own words must not be read as keywords
    for v in (payer, payee):
        if v:
            low = low.replace(v.lower(), " ")
    where: list[tuple[str, str, Any]] = []
    phrase: dict[str, str] = {}
    if payer:
        where.append(("customer_id", "=", payer))
        phrase["payer"] = payer
    if payee:
        where.append((ledger.payee, "=", payee))
        phrase["payee"] = payee
    m = _YEAR.search(low)
    if m:
        where.append(("strftime('%Y', inv_dt)", "=", m.group(1)))
        phrase["year"] = m.group(1)

    n_late = _LATE_DAYS.search(low)
    n = _N.search(low)
    cond: tuple[str, str, Any] | None = None
    if n_late and "days_late" in ledger.columns:
        cond = ("days_late", ">", int(n_late.group(1)))
    elif n:
        cond = ("days_to_pay", ">", int(n.group(1)))
    elif _ON_TIME.search(low) and "late" in ledger.columns:
        cond = ("late", "=", 0)
    elif _LATE.search(low) and "late" in ledger.columns:
        cond = ("late", "=", 1)
    elif _OPEN.search(low) and "pay_dt" in ledger.columns:
        cond = ("pay_dt", "is", None)
    for col, display in ledger.extras.items():
        if _WITHHELD.search(low) and _mentions(low, [display.lower(), *ledger.words_for(col)]):
            cond = (col, "is", None)

    aggs = [a for a, rx in AGG_WORDS.items() if rx.search(low)]
    asks_days = bool(DAYS_WORDS.search(low))
    asks_amount = bool(AMOUNT_WORDS.search(low))
    group_payer = _mentions(low, payer_words) and not payer
    group_payee = bool(payee_words) and _mentions(low, payee_words) and not payee
    group_words = [*payer_words, *payee_words]
    which = bool(
        re.search(
            r"^\s*(?:which|who|whose)\b|\btop\b|\bmost often\b|\bappears? most\b|\bshows? up most\b|\bthe most\b",
            low,
        )
        or any(re.search(rf"^\s*what\s+(?:\w+\s+)?{re.escape(w)}\b", low) for w in group_words)
    )

    # how many different payers or payees
    if re.search(
        r"\bhow many (?:different |distinct |separate )?\w+|\bcount (?:the )?(?:distinct|different|unique)\b|\bnumber of (?:different|distinct)\b",
        low,
    ):
        for col, words, on in (
            ("customer_id", payer_words, group_payer),
            (ledger.payee, payee_words, group_payee),
        ):
            if (
                on
                and col
                and any(
                    re.search(
                        rf"\b(?:how many|count|number of)\b[^?]*\b{re.escape(_plural(w))}\b", low
                    )
                    for w in words
                )
            ):
                return Plan(
                    "distinct", "rows", where, group=col, phrase=phrase | {"group": words[0]}
                )
    # a ranking: which payer or payee has the most of something
    if which and (group_payer or group_payee) and "median" not in aggs and "avg" not in aggs:
        col = ledger.payee if group_payee and not group_payer else "customer_id"
        words = payee_words if col == ledger.payee else payer_words
        k = 1
        mk = _TOP_K.search(low)
        if mk:
            k = int(mk.group(1) or mk.group(2))
        by, measure = "count", "rows"
        if (
            (
                "sum" in aggs
                or "max" in aggs
                or re.search(
                    r"\bmost money\b|\blargest total\b|\bhighest total\b|\bspen[dt]\b|\bvalue\b|\bamount\b",
                    low,
                )
            )
            and not re.search(r"\bmost invoices\b|\bmost bills\b", low)
            and (asks_amount or re.search(r"\bmost money\b|\btotal\b", low))
        ):
            by, measure = "sum", "amount"
        top_where = list(where)
        if cond is not None:
            top_where.append(cond)
        if col == ledger.payee:
            top_where.append((col, "is not", None))
        return Plan(
            "top",
            measure,
            top_where,
            group=col,
            by=by,
            k=k,
            phrase=phrase | {"group": words[0] if words else col},
        )
    if (
        which
        and not (group_payer or group_payee)
        and re.search(
            r"^\s*which (?!invoices?\b|bills?\b|of\b|one\b|is\b|was\b|day\b|date\b)([a-z]+)", low
        )
    ):
        # a ranking by something the ledger does not hold: no rule fits, and nothing is guessed
        return None

    measure = (
        "days_to_pay"
        if asks_days and "days_to_pay" in ledger.columns
        else ("amount" if asks_amount else "rows")
    )
    if (
        "days_late" in ledger.columns
        and re.search(r"\bdays late\b|\bdays overdue\b", low)
        and not n_late
    ):
        measure = "days_late"
    if "share" in aggs:
        if cond is None:
            return None
        base = list(where)
        col = cond[0]
        if col in ("late", "days_late"):
            base.append(("late" if col == "late" else "days_late", "is not", None))
        elif col == "days_to_pay":
            base.append(("days_to_pay", "is not", None))
        return Plan("share", "rows", base, condition=cond, phrase=phrase)
    for agg in ("median", "avg"):
        if agg in aggs:
            m2 = (
                measure
                if measure != "rows"
                else ("days_to_pay" if "pay" in low or "settle" in low else "amount")
            )
            w = list(where) + ([cond] if cond else [])
            if m2 in ("days_to_pay", "days_late"):
                w.append((m2, "is not", None))
            return Plan(agg, m2, w, phrase=phrase)
    if ("max" in aggs or "min" in aggs) and not group_payer:
        agg = "max" if "max" in aggs else "min"
        m2 = "days_to_pay" if asks_days and "days_to_pay" in ledger.columns else "amount"
        w = list(where) + ([cond] if cond else []) + [(m2, "is not", None)]
        return Plan(agg, m2, w, phrase=phrase)
    if "sum" in aggs and (asks_amount or "how much" in low or "total" in low):
        if cond is not None and cond[0] == "pay_dt" and "open_amount" in ledger.columns:
            return Plan("sum", "open_amount", list(where), phrase=phrase)
        return Plan("sum", "amount", list(where) + ([cond] if cond else []), phrase=phrase)
    if "count" in aggs or (
        INVOICE_WORDS.search(low) and re.search(r"\bhow many\b|\bcount\b|\bnumber\b", low)
    ):
        if asks_days and not INVOICE_WORDS.search(low):
            return None  # 'how many days' over many invoices is a median or a mean; say which
        return Plan("count", "rows", list(where) + ([cond] if cond else []), phrase=phrase)
    if "sum" in aggs:
        return Plan("sum", "amount", list(where) + ([cond] if cond else []), phrase=phrase)
    return None


def _sql_where(where: list[tuple[str, str, Any]]) -> tuple[str, list[Any]]:
    parts, params = [], []
    for col, op, value in where:
        c = col if col.startswith("strftime(") else f'"{col}"'
        if op in ("is", "is not"):
            parts.append(f"{c} {op.upper()} NULL")
        else:
            parts.append(f"{c} {op} ?")
            params.append(value)
    return (" WHERE " + " AND ".join(parts)) if parts else "", params


def build(plan: Plan, ledger: Ledger, template: str = "") -> Query:
    """A plan as one SELECT, with its parameters bound, never pasted in."""
    w, params = _sql_where(plan.where)
    m = plan.measure
    if plan.agg == "count":
        sql = f"SELECT COUNT(*) AS invoices FROM {TABLE}{w}"
    elif plan.agg == "sum":
        sql = f'SELECT SUM("{m}") AS total, COUNT(*) AS invoices FROM {TABLE}{w}'
    elif plan.agg in ("avg", "median"):
        fn = "AVG" if plan.agg == "avg" else "MEDIAN"
        sql = f'SELECT {fn}("{m}") AS value, COUNT("{m}") AS invoices FROM {TABLE}{w}'
    elif plan.agg in ("max", "min"):
        order = "DESC" if plan.agg == "max" else "ASC"
        sql = f'SELECT invoice_id, "{m}" AS value FROM {TABLE}{w} ORDER BY "{m}" {order}, invoice_id LIMIT 1'
    elif plan.agg == "distinct":
        sql = f'SELECT COUNT(DISTINCT "{plan.group}") AS different FROM {TABLE}{w}'
    elif plan.agg == "share":
        col, op, value = plan.condition
        hit = f'"{col}" {op.upper()} NULL' if op in ("is", "is not") else f'"{col}" {op} ?'
        cond_params = [] if op in ("is", "is not") else [value]
        sql = (
            f"SELECT AVG(CASE WHEN {hit} THEN 1.0 ELSE 0.0 END) AS share, "
            f"SUM(CASE WHEN {hit} THEN 1 ELSE 0 END) AS matching, COUNT(*) AS invoices FROM {TABLE}{w}"
        )
        params = cond_params + cond_params + params
    elif plan.agg == "top":
        g = plan.group
        value = "COUNT(*)" if plan.by == "count" else f'SUM("{m}")'
        sql = (
            f'SELECT "{g}" AS name, {value} AS value, COUNT(*) AS invoices FROM {TABLE}{w} '
            f'GROUP BY "{g}" ORDER BY value DESC, name LIMIT {max(plan.k, 3)}'
        )
    else:
        raise QueryError(f"no template builds a {plan.agg}")
    q = Query(sql, tuple(params), template or plan.agg, "template", plan=plan)
    q.reading = reading(sql, q.params, ledger)
    return q


# Qualifiers no template honours: a month, a weekday, a quarter or a season; a comparison with a
# figure the parser did not read as a condition; a superlative it does not know. A template that
# met one would answer a different question -- every invoice counted for 'the ones above a
# thousand', the year totalled for 'in March' -- and a figure for a different question is worse
# than none (FL-29). So it declines; with Claude asked, Claude writes the query that honours it,
# shown with its reading (FL-37).
_WHEN = re.compile(
    r"\b(?:january|february|march|april|june|july|august|september|october|november|december|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekends?|weekdays?|"
    r"quarters?|q[1-4]|seasons?|fortnights?|(?:this|last|next) (?:year|month|week))\b"
)
_COMPARES = re.compile(
    r"\b(?:bigger|larger|smaller|greater|fewer|higher|lower|above|below|over|under|exceeding|"
    r"more than|less than|at least|at most)\b"
)
# A filter on a name or its letters, which no template reads.
_FILTERS = re.compile(
    r"\b(?:begins?|starts?|ends?) with\b|\bcontain(?:s|ing)?\b|\bnamed\b|\blike\b|\bspelled\b"
)
_SUPERLATIVE = re.compile(r"\b[a-z]{3,}iest\b")
# The words a ranking is ordered by. Without one, a ranking would default to counting invoices,
# whatever the question ranked by.
_RANKS = re.compile(
    r"\b(?:most|top|fewest|least|highest|largest|biggest|slowest|longest|greatest|lowest|"
    r"smallest|quickest|fastest)\b"
)


def unhonoured(question: str, plan: Plan) -> list[str]:
    """The qualifiers in a question that its plan does not carry out -- none, for a question a
    template answers as asked."""
    low = question.lower()
    found = [m.group(0) for m in _WHEN.finditer(low)] + [
        m.group(0) for m in _SUPERLATIVE.finditer(low)
    ]
    if not plan.where and plan.condition is None:
        found += [m.group(0) for m in _COMPARES.finditer(low)]
        found += [m.group(0) for m in _FILTERS.finditer(low)]
    if plan.agg == "top" and not _RANKS.search(low):
        found.append("a ranking by something the question does not name")
    return found


def template(question: str, ledger: Ledger) -> Query | None:
    plan = understand(question, ledger)
    if plan is None or unhonoured(question, plan):
        return None
    return build(plan, ledger)


# --------------------------------------------------------------------------- the reading (FL-37)

_FUNC = {
    "count(*)": "counts the invoices",
    "count": "counts the values of",
    "sum": "adds up",
    "avg": "averages",
    "median": "takes the median of",
    "max": "takes the largest",
    "min": "takes the smallest",
}


def _col_words(col: str, ledger: Ledger | None) -> str:
    col = col.strip().strip('"')
    if ledger is not None and col in ledger.extras:
        return f"'{ledger.extras[col]}'"
    return {
        "days_to_pay": "days from invoice to payment",
        "days_late": "days paid after the due date",
        "customer_id": "payer",
        "amount": "amount",
        "open_amount": "amount still owed",
        "inv_dt": "invoice date",
        "pay_dt": "payment date",
        "due_dt": "due date",
        "late": "the ledger's late flag",
        "invoice_id": "invoice id",
    }.get(col, col)


def _cond_words(cond: str, params: list[Any], ledger: Ledger | None) -> str:
    out = []
    for part in re.split(r"\s+AND\s+", cond.strip(), flags=re.I):
        m = re.match(
            r'(?is)^\s*(strftime\([^)]*\)|"?[\w]+"?)\s*(=|>=|<=|>|<|!=|IS NOT|IS)\s*(\?|NULL|\'[^\']*\'|[-\d.]+)\s*$',
            part,
        )
        if not m:
            out.append(part.strip())
            continue
        col, op, val = m.group(1), m.group(2).upper(), m.group(3)
        if val == "?":
            val = params.pop(0) if params else "?"
        val = str(val).strip("'")
        if col.startswith("strftime("):
            out.append(f"the invoice year is {val}")
            continue
        name = _col_words(col, ledger)
        if op == "IS" and val.upper() == "NULL":
            out.append("unpaid" if col.strip('"') == "pay_dt" else f"{name} is empty")
        elif op == "IS NOT" and val.upper() == "NULL":
            out.append(f"{name} is known")
        elif col.strip('"') == "late":
            out.append(
                "the ledger marks them late"
                if val in ("1", "1.0")
                else "the ledger marks them on time"
            )
        elif op == "=":
            out.append(f"the {name} is {val}")
        else:
            words = {
                ">": "more than",
                "<": "fewer than",
                ">=": "at least",
                "<=": "at most",
                "!=": "not",
            }[op]
            out.append(f"{name} {words} {val}")
    return ", ".join(o for o in out if o)


def reading(
    sql: str, params: tuple[Any, ...] | list[Any] = (), ledger: Ledger | None = None
) -> str:
    """What a query computes, in plain words, built from its own clauses -- so a query Claude wrote
    is read the same way as one a template built, and a mean asked for as a median shows (FL-37)."""
    s = " ".join(sql.split())
    p = list(params)
    m = re.match(r"(?is)^SELECT\s+(.*?)\s+FROM\s+\w+(.*)$", s)
    if not m:
        return "a query whose clauses could not be read back; it is shown as written"
    select, rest = m.group(1), m.group(2)
    w = re.search(r"(?is)\bWHERE\s+(.*?)(?=\s+GROUP BY|\s+ORDER BY|\s+LIMIT|$)", rest)
    g = re.search(r"(?is)\bGROUP BY\s+(.*?)(?=\s+ORDER BY|\s+LIMIT|$)", rest)
    o = re.search(r"(?is)\bORDER BY\s+(.*?)(?=\s+LIMIT|$)", rest)
    lim = re.search(r"(?is)\bLIMIT\s+(\d+)", rest)
    sel_params = []
    case = re.search(r"(?is)AVG\(CASE WHEN (.*?) THEN 1(?:\.0)? ELSE 0(?:\.0)? END\)", select)
    if case:
        n = case.group(1).count("?")
        sel_params = p[:n]
        p = p[2 * n :] if select.count("CASE WHEN") > 1 else p[n:]
    words: list[str] = []
    if case:
        words.append(
            f"the share of invoices where {_cond_words(case.group(1), sel_params, ledger)}"
        )
    else:
        for fn, col in re.findall(
            r"(?i)\b(count|sum|avg|median|max|min)\s*\(\s*(distinct\s+[^)]+|[^)]*)\)", select
        ):
            fn = fn.lower()
            col = col.strip()
            if fn == "count" and col == "*":
                words.append("counts the invoices")
            elif fn == "count" and col.lower().startswith("distinct"):
                words.append(f"counts the different {_col_words(col[8:], ledger)}s")
            elif fn == "count":
                continue
            else:
                words.append(f"{_FUNC[fn]} {_col_words(col, ledger)}")
        if not words and o:
            col = o.group(1).split(",")[0].strip()
            desc = "DESC" in col.upper()
            col = re.sub(r"(?i)\s+(asc|desc)$", "", col)
            words.append(
                f"finds the invoice with the {'largest' if desc else 'smallest'} {_col_words(col, ledger)}"
            )
    if w:
        words.append("over invoices where " + _cond_words(w.group(1), p, ledger))
    if g:
        words.append(f"for each {_col_words(g.group(1), ledger)}")
        if o and "desc" in o.group(1).lower():
            words.append("highest first")
        if lim:
            words.append(f"the top {lim.group(1)} shown")
    seen: list[str] = []
    for x in words:
        if x not in seen:
            seen.append(x)
    return "; ".join(seen) or "selects rows as written"


# --------------------------------------------------------------------------- Claude, from the schema alone

QUERY_TOOL = {
    "name": "write_query",
    "description": "Write one read-only SQLite SELECT over the table 'invoices' that answers the user's question about their ledger, using only the columns listed. median(x) is an aggregate. Never invent a column.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {"sql": {"type": "string", "description": "one SELECT statement"}},
        "required": ["sql"],
        "additionalProperties": False,
    },
}
SYSTEM = (
    "You turn a finance team's question about its own invoice ledger into one SQLite SELECT over a "
    "table called invoices. You see the table's columns and what they mean, never its rows. Use only "
    "those columns; dates are text, YYYY-MM-DD. The ledger's late flag is the column 'late'; do not "
    "derive lateness again from dates. If the question cannot be answered from these columns, do not "
    "call the tool."
)


def claude_query(
    question: str, ledger: Ledger, *, client: Any = None, context: list[str] | None = None
) -> Query | None:
    """Claude writes the query from the schema and the question -- never a row, never a result.
    ``context`` is the user's earlier messages, each screened when it was said, so a follow-up
    makes sense to it. A reply that calls no tool is a decline; a call is checked before it runs."""
    from shironeko.assistant.rag import MODEL

    if client is None:
        import anthropic

        from shironeko.assistant.guardrails import MAX_RETRIES, TIMEOUT_S

        client = anthropic.Anthropic(timeout=TIMEOUT_S, max_retries=MAX_RETRIES)
    schema = ledger.schema()
    lines = [f"- {c}: {m}" for c, m in schema["columns"].items()]
    called = [
        f"- '{w}' in the question means column {c}"
        for c, ws in schema["called"].items()
        for w in ws[:3]
    ]
    content = (
        "Table invoices, columns:\n"
        + "\n".join(lines)
        + ("\nWords the team uses:\n" + "\n".join(called) if called else "")
        + ("\n\nAsked earlier:\n" + "\n".join(f"- {t}" for t in context) if context else "")
        + f"\n\nQuestion: {question}"
    )
    response = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        system=SYSTEM,
        tools=[QUERY_TOOL],
        tool_choice={"type": "auto", "disable_parallel_tool_use": True},
        messages=[{"role": "user", "content": content}],
    )
    calls = [
        b
        for b in response.content
        if getattr(b, "type", None) == "tool_use" and b.name == QUERY_TOOL["name"]
    ]
    if not calls:
        return None
    sql = (calls[0].input or {}).get("sql", "")
    sql = check(sql)
    q = Query(sql, (), "claude", "claude")
    q.reading = reading(sql, (), ledger)
    return q


__all__ = [
    "ALLOWED_FUNCTIONS",
    "MAX_ROWS",
    "MAX_SECONDS",
    "MEANINGS",
    "QUERY_TOOL",
    "TABLE",
    "Ledger",
    "Plan",
    "Query",
    "QueryError",
    "Result",
    "build",
    "check",
    "claude_query",
    "reading",
    "template",
    "understand",
]
