# ruff: noqa: E501
"""The read-only query tool (C-15, step 46): one bounded SELECT on the ledger, answered on this
machine, read back in plain words -- and nothing of the ledger ever given to Claude."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pandas as pd
import pytest
from shironeko.assistant import query as Q
from shironeko.data.ledger_adapter import load_ledger
from shironeko.paths import PROJECT_ROOT

FIXTURE = PROJECT_ROOT / "tests" / "fixtures" / "ok_fy2019_sample.parquet"


@pytest.fixture(scope="module")
def ok():
    """The committed Oklahoma sample as Feasibility 03 framed it, through the adapter."""
    d = pd.read_parquet(FIXTURE)
    export = pd.DataFrame(
        {
            "invoice_id": [f"OK-2019-{i:05d}" for i in range(len(d))],
            "agency": d.agency,
            "vendor": d.vendor.where(~d.vendor_masked, None),
            "inv_dt": d.inv_dt,
            "pay_dt": d.pay_dt,
            "amt": d.amt,
        }
    )
    frame, _ = load_ledger(export, {"agency": "customer_id", "amt": "amount"}, net_terms_default=30)
    frame = frame.join(export.set_index("invoice_id")[["vendor"]], on="invoice_id")
    ledger = Q.Ledger(
        frame,
        extras={"vendor": "vendor"},
        names={"customer_id": ["agency", "payer"], "vendor": ["vendor", "supplier"]},
    )
    return SimpleNamespace(d=d, frame=frame, ledger=ledger)


def _one(ledger, question):
    q = Q.template(question, ledger)
    assert q is not None, question
    return ledger.run(q).rows[0]


def test_only_one_select_on_the_ledger_runs(ok):
    for bad in (
        "UPDATE invoices SET amount = 0",
        "SELECT 1; DROP TABLE invoices",
        "DELETE FROM invoices",
    ):
        with pytest.raises(Q.QueryError):
            ok.ledger.run(Q.Query(bad))
    assert ok.ledger.run(Q.Query("SELECT COUNT(*) FROM invoices")).rows[0][0] == len(ok.d)


def test_the_authoriser_refuses_everything_but_reading_the_ledger(ok):
    """FL-28: refused at the authoriser, whatever got past the statement check, and the data is
    unchanged after each attempt."""
    before = ok.ledger.run(Q.Query("SELECT COUNT(*), SUM(amount) FROM invoices")).rows[0]
    for bad in (
        "SELECT * FROM sqlite_master",
        "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT MAX(n) FROM r",
        "SELECT load_extension('evil')",
        "SELECT readfile('C:/Windows/win.ini')",
    ):
        with pytest.raises(Q.QueryError):
            ok.ledger.run(Q.Query(bad))
    for stmt in (
        "ATTACH DATABASE 'x.db' AS x",
        "PRAGMA query_only = OFF",
        "INSERT INTO invoices DEFAULT VALUES",
    ):
        with pytest.raises(Q.QueryError):
            ok.ledger.run(Q.Query(stmt))
        with pytest.raises(Exception):  # noqa: B017 -- the raw connection refuses it too
            ok.ledger.con.execute(stmt)
    assert ok.ledger.run(Q.Query("SELECT COUNT(*), SUM(amount) FROM invoices")).rows[0] == before


def test_a_query_past_its_bounds_is_stopped(ok):
    res = ok.ledger.run(Q.Query("SELECT invoice_id FROM invoices"), max_rows=50)
    assert len(res.rows) == 50 and res.truncated
    with pytest.raises(Q.QueryError, match="bound"):
        ok.ledger.run(Q.Query("SELECT COUNT(*) FROM invoices a, invoices b"), max_seconds=0.05)


def test_each_template_answers_what_pandas_answers(ok):
    d = ok.d
    a = sorted(d.agency.value_counts()[lambda s: s >= 50].index)[3]
    sub = d[d.agency == a]
    L = ok.ledger
    assert _one(L, "How many invoices are in the ledger?")[0] == len(d)
    assert _one(L, f"How many invoices did agency {a} pay?")[0] == len(sub)
    assert (
        _one(L, f"What is the median number of days agency {a} took to pay?")[0]
        == sub.days.median()
    )
    assert _one(
        L,
        f"What share of agency {a}'s invoices were paid more than 45 days after the invoice date?",
    )[0] == pytest.approx(sub.late45.mean())
    assert _one(L, f"What is the total amount agency {a} paid?")[0] == pytest.approx(sub.amt.sum())
    assert _one(L, "What is the average invoice amount?")[0] == pytest.approx(d.amt.mean())
    assert _one(L, "Which agency paid the most invoices?")[0] == d.agency.value_counts().idxmax()
    assert (
        _one(L, "Which vendor received the most invoices?")[0]
        == d.loc[~d.vendor_masked, "vendor"].value_counts().idxmax()
    )
    assert _one(L, "How many agencies are in the ledger?")[0] == d.agency.nunique()
    assert _one(L, "What was the largest invoice amount?")[1] == d.amt.max()
    assert _one(L, "What is the longest any invoice took to pay, in days?")[1] == d.days.max()
    assert _one(L, "What share of invoices have the vendor's name withheld?")[0] == pytest.approx(
        d.vendor_masked.mean()
    )


def test_a_question_no_template_fits_is_none_not_a_guess(ok):
    for q in (
        "Which salesperson brought in the most revenue?",
        "What is gate G3?",
        "Show me the riskiest open invoices.",
    ):
        assert Q.template(q, ok.ledger) is None, q


def test_an_invoice_is_found_by_its_exact_id():
    frame = pd.DataFrame(
        {
            "invoice_id": ["0042", "42", "INV-7"],
            "customer_id": ["A", "B", "C"],
            "inv_dt": ["2025-01-01"] * 3,
            "pay_dt": ["2025-01-10", "2025-01-20", None],
            "amount": [1.0, 2.0, 3.0],
        }
    )
    L = Q.Ledger(frame)
    assert L.row("0042")["customer_id"] == "A"
    assert L.row("42")["customer_id"] == "B"
    assert L.row("inv-7")["customer_id"] == "C"  # an id's case is forgiven, its digits never
    assert L.row("042") is None
    assert L.find_invoices("what did invoice 42 cost, over 45 days?") == ["42"]


def test_the_share_late_is_the_cycles_own(ok):
    """FL-36: the late rate the template returns is the mean of the late flag the adapter and the
    guards set -- never terms plus a grace period, never derived again from the dates."""
    from shironeko.data.guards import guard

    as_of = pd.Timestamp(ok.frame.pay_dt.max())
    guarded, _ = guard(ok.frame.drop(columns=["vendor"]), as_of=as_of, net_terms_default=30)
    L = Q.Ledger(guarded)
    share = _one(L, "What share of invoices were paid late?")[0]
    assert share == pytest.approx(guarded.late.dropna().mean())
    assert "late" in Q.template("What share of invoices were paid late?", L).sql
    assert "grace" not in Q.template("What share of invoices were paid late?", L).sql


class _Client:
    """A stand-in for the Anthropic client: records what it was sent, writes the query it is given."""

    def __init__(self, sql):
        self.sql, self.sent = sql, []
        self.messages = self

    def create(self, **kwargs):
        self.sent.append(kwargs)
        block = SimpleNamespace(type="tool_use", name="write_query", input={"sql": self.sql})
        return SimpleNamespace(content=[block], stop_reason="tool_use")


def test_claude_is_given_the_schema_and_never_a_row(ok):
    client = _Client("SELECT COUNT(*) FROM invoices WHERE late = 1")
    q = Q.claude_query("How many invoices did we get paid late?", ok.ledger, client=client)
    assert q.source == "claude" and q.sql.startswith("SELECT")
    sent = json.dumps(client.sent[0]["messages"])
    sample = ok.frame.sample(200, random_state=1)
    for value in (*sample.invoice_id, *sample.customer_id, *sample.amount.astype(str)):
        assert str(value) not in sent
    assert "customer_id" in sent and "late" in sent
    assert client.sent[0]["tool_choice"] == {"type": "auto", "disable_parallel_tool_use": True}


def test_a_claude_query_comes_with_a_reading_built_from_its_clauses(ok):
    """FL-37: asked for a median, a query that takes a mean reads as a mean -- the reading comes from
    the query, not from what Claude said it did."""
    cases = {
        "SELECT AVG(days_to_pay) FROM invoices WHERE customer_id = 'A1'": (
            "averages",
            "payer is A1",
        ),
        "SELECT MEDIAN(amount) FROM invoices": ("median",),
        "SELECT customer_id, COUNT(*) AS n FROM invoices GROUP BY customer_id ORDER BY n DESC LIMIT 5": (
            "for each payer",
            "highest first",
            "top 5",
        ),
        "SELECT SUM(amount) FROM invoices WHERE pay_dt IS NULL": ("adds up amount", "unpaid"),
    }
    for sql, words in cases.items():
        client = _Client(sql)
        q = Q.claude_query("what is the median?", ok.ledger, client=client)
        for w in words:
            assert w in q.reading, (sql, q.reading)
    assert (
        Q.claude_query(
            "x",
            ok.ledger,
            client=SimpleNamespace(
                messages=SimpleNamespace(
                    create=lambda **k: SimpleNamespace(content=[], stop_reason="end_turn")
                )
            ),
        )
        is None
    )


def test_finding_a_value_is_the_same_answer_sooner():
    """Step 66's fast path in Ledger.find -- a value the question does not hold is passed over
    before a pattern is built for it -- gives, on made-up questions and values, exactly what the
    search it replaced gave: the longest-first walk, the case rule for a short value, the column
    word before a value of digits alone, the whole-word edges."""
    import random
    import re

    from shironeko.assistant.query import Ledger

    def before(text, values, words=None):
        flat = " " + re.sub(r"\s+", " ", text) + " "
        low = flat.lower()
        for v in values:
            vv = v.strip()
            if len(vv) < 2:
                continue
            hay, needle = (flat, vv) if len(vv) <= 4 else (low, vv.lower())
            for m in re.finditer(re.escape(needle), hay):
                i, j = m.start(), m.end()
                if hay[i - 1].isalnum() or (j < len(hay) and hay[j].isalnum()):
                    continue
                if vv.isdigit():
                    b = low[:i].rstrip()
                    if not any(b.endswith(w) for w in (words or [])):
                        continue
                return v
        return None

    rng = random.Random(66)
    stock = [
        "IT",
        "it",
        "Acme Ltd",
        "ACME",
        "316",
        "45",
        "Bolt & Co.",
        "C0012",
        "a.b|c",
        "X",
        "north (east)",
        "9",
    ]
    glue = [" ", "", "-", ", ", "? ", " vendor ", " days ", "x", "(", ")"]
    hits = 0
    for _ in range(3000):
        values = rng.sample(stock, rng.randint(1, len(stock)))
        parts = [
            rng.choice(stock + ["how many", "paid", "Vendor", "invoices for"])
            for _ in range(rng.randint(1, 6))
        ]
        text = "".join(p + rng.choice(glue) for p in parts)
        words = rng.choice([None, [], ["vendor"], ["vendor", "customer"]])
        want = before(text, values, words)
        assert Ledger.find(None, text, values, words) == want, (text, values, words)
        hits += want is not None
    assert 500 < hits < 2900, "the made-up cases find a value often, and often not"


def test_a_ledgers_names_are_searched_in_the_same_order_in_every_run():
    """FL-84. Names of one length were kept in the order a set gave them, which differs from one
    run of Python to the next: so which of two names a question held was found first could differ
    too, and the same question could get two answers. The order is the names' own -- the longest
    first, then by the name -- whatever order the rows come in."""
    import random

    from shironeko.assistant.query import Ledger

    names = ["Bolt", "Acme", "Zeta", "Echo", "Delta Co", "Alpha Co", "Io", "Ab", "ACME LTD"]
    names.append("Acme Ltd")
    want = ["ACME LTD", "Acme Ltd", "Alpha Co", "Delta Co", "Acme", "Bolt", "Echo", "Zeta"]
    want += ["Ab", "Io"]
    rng = random.Random(84)
    for _ in range(12):
        rows = names * 2
        rng.shuffle(rows)
        frame = pd.DataFrame(
            {
                "invoice_id": [f"I{i}" for i in range(len(rows))],
                "customer_id": rows,
                "amount": 1.0,
                "inv_dt": pd.Timestamp("2025-01-01"),
                "pay_dt": pd.Timestamp("2025-01-09"),
                "due_dt": pd.Timestamp("2025-01-31"),
            }
        )
        held = Ledger(frame)
        assert held.payers == want
        assert held.find("what did Zeta and Acme and Bolt pay?", held.payers) == "Acme"
        # two spellings of one name: the same one every time, not whichever the run came to first
        assert held.find("what did acme ltd pay?", held.payers) == "ACME LTD"
