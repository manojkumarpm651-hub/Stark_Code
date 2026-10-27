# ruff: noqa: E501
"""Feasibility 03: could the project become a chatbot over an open database (step 42)?

The owner asked, on 27 October 2026, whether the whole project could be converted into an AI
chatbot that takes an open database as its input, runs the RAG pipeline over it, and works the way
chatbots do. This answers with a measurement before an opinion: the project's own retrieval and
answer step -- the record assistant's, unchanged -- pointed at a real open database, the committed
sample of 67,820 invoices from Oklahoma's FY2019 accounts payable (published under CC BY), each
invoice indexed as a small register of facts, the way the record assistant reads its registers.

Three kinds of question, each with its answer worked out by pandas so the judge is exact:

    lookup     one invoice's fact -- how many days did invoice X take to pay
    aggregate  a computation over one agency's invoices -- what share of them were paid late
    global     a computation over the whole ledger -- which agency paid the most invoices late

The questions are generated from a fixed seed and judged here; they are not written to the
register, which the record assistant indexes -- a list of questions with answers in its corpus
would answer its own questions, as phase D2 found. What needs Claude -- turning a question into a
query, holding a conversation -- is not run: it needs a key and costs money, so it is marked
unmeasured, with what would measure it.

Writes reports/b2b7/studies/chatbot.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_chatbot.py"
"""

from __future__ import annotations

import importlib.util
import json
import time
from datetime import date

import numpy as np
import pandas as pd
from shironeko.assistant.corpus import fact_passages
from shironeko.assistant.evaluation import states_number
from shironeko.assistant.guardrails import MAX_CONTEXT_CHARS
from shironeko.assistant.rag import MODEL, Assistant
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.runs import record as log_run

B = REPORTS / "b2b7"
OUT = B / "studies" / "chatbot.json"
FIXTURE = "tests/fixtures/ok_fy2019_sample.parquet"
SEED = 2026
TOP_K = 8
VERDICTS = ("holds", "holds, with conditions", "does not hold", "unmeasured")

# The question shapes, with what each needs. Written here, with their answers computed below; the
# instances -- which invoice, which agency -- come from the seed and are never stored.
SHAPES = {
    "lookup": [
        ("How many days did invoice {id} take to pay?", "number"),
        ("What was the amount of invoice {id}?", "number"),
        ("On what date was invoice {id} paid?", "date"),
        ("Which agency paid invoice {id}?", "name"),
    ],
    "aggregate": [
        ("How many invoices did agency {agency} pay?", "number"),
        ("What is the median number of days agency {agency} took to pay?", "number"),
        (
            "What share of agency {agency}'s invoices were paid more than 45 days after the invoice date?",
            "number",
        ),
        ("What is the total amount agency {agency} paid?", "number"),
    ],
}
GLOBAL = [
    ("How many invoices are in the ledger?", "number", lambda d: len(d)),
    (
        "What is the median number of days to pay across the ledger?",
        "number",
        lambda d: float(d["days"].median()),
    ),
    (
        "What share of invoices were paid more than 45 days after the invoice date?",
        "number",
        lambda d: float(d["late45"].mean()),
    ),
    (
        "Which agency paid the most invoices more than 45 days after the invoice date?",
        "name",
        lambda d: d.loc[d["late45"] == 1, "agency"].value_counts().idxmax(),
    ),
    ("Which agency paid the most invoices?", "name", lambda d: d["agency"].value_counts().idxmax()),
    (
        "Which vendor received the most invoices?",
        "name",
        lambda d: d.loc[~d["vendor_masked"], "vendor"].value_counts().idxmax(),
    ),
    ("What was the largest invoice amount?", "number", lambda d: float(d["amt"].max())),
    ("How many agencies are in the ledger?", "number", lambda d: int(d["agency"].nunique())),
    (
        "What is the longest any invoice took to pay, in days?",
        "number",
        lambda d: int(d["days"].max()),
    ),
    (
        "What share of invoices have the vendor's name withheld?",
        "number",
        lambda d: float(d["vendor_masked"].mean()),
    ),
]


def invoice_id(i: int) -> str:
    return f"OK-2019-{i:05d}"


def facts(d: pd.DataFrame) -> list[tuple[str, str]]:
    """Each invoice as a small register: one fact per field, under the invoice's own key, so the
    record assistant's own machinery reads a database row as it reads a register section."""
    out = []
    for i, r in enumerate(d.itertuples(index=False)):
        key = f"ok_fy2019: invoices.{invoice_id(i)}"
        out += [
            (f"{key}.agency", r.agency),
            (f"{key}.vendor", "withheld" if r.vendor_masked else r.vendor),
            (f"{key}.amount_usd", f"{r.amt:.2f}"),
            (f"{key}.invoice_date", str(pd.Timestamp(r.inv_dt).date())),
            (f"{key}.paid_on", str(pd.Timestamp(r.pay_dt).date())),
            (f"{key}.days_to_pay", str(int(r.days))),
            (f"{key}.paid_over_45_days", "true" if r.late45 else "false"),
        ]
    return out


def questions(d: pd.DataFrame) -> list[dict]:
    """The question set, from the seed: twenty lookups, twenty agency aggregates, ten globals."""
    rng = np.random.default_rng(SEED)
    out = []
    rows = rng.choice(len(d), size=20, replace=False)
    for n, i in enumerate(rows):
        r = d.iloc[int(i)]
        text, kind = SHAPES["lookup"][n % 4]
        gold = [r["days"], r["amt"], str(pd.Timestamp(r["pay_dt"]).date()), r["agency"]][n % 4]
        out.append(
            {
                "kind": "lookup",
                "shape": text,
                "q": text.format(id=invoice_id(int(i))),
                "answer": kind,
                "gold": gold,
                "row": invoice_id(int(i)),
            }
        )
    counts = d["agency"].value_counts()
    eligible = sorted(counts[counts >= 50].index)
    agencies = rng.choice(eligible, size=20, replace=False)
    for n, a in enumerate(agencies):
        sub = d[d["agency"] == a]
        text, kind = SHAPES["aggregate"][n % 4]
        gold = [
            len(sub),
            float(sub["days"].median()),
            float(sub["late45"].mean()),
            float(sub["amt"].sum()),
        ][n % 4]
        out.append(
            {
                "kind": "aggregate",
                "shape": text,
                "q": text.format(agency=a),
                "answer": kind,
                "gold": gold,
                "rows_needed": len(sub),
            }
        )
    for text, kind, f in GLOBAL:
        out.append(
            {
                "kind": "global",
                "shape": text,
                "q": text,
                "answer": kind,
                "gold": f(d),
                "rows_needed": len(d),
            }
        )
    return out


def correct(statement: str | None, q: dict) -> bool:
    if statement is None:
        return False
    if q["answer"] == "number":
        return states_number(statement, float(q["gold"]))
    return str(q["gold"]).lower() in statement.lower()


def measure(d: pd.DataFrame) -> dict:
    t0 = time.time()
    passages = fact_passages(FIXTURE, facts(d), per=8)
    built = time.time() - t0
    t1 = time.time()
    a = Assistant(passages, k=TOP_K)
    indexed = time.time() - t1
    qs = questions(d)
    per_kind: dict[str, dict] = {}
    seconds = []
    for q in qs:
        s0 = time.time()
        hits = a.retrieve(q["q"], TOP_K)
        found, _ = a._own(q["q"])
        seconds.append(time.time() - s0)
        k = per_kind.setdefault(
            q["kind"],
            {"questions": 0, "answered": 0, "correct": 0, "row_first": 0, "row_in_first_8": 0},
        )
        k["questions"] += 1
        k["answered"] += found.statement is not None
        k["correct"] += correct(found.statement, q)
        if q["kind"] == "lookup":
            ranked = [p.pid for p, _ in hits]
            mine = [p.pid for p in passages if p.title.endswith(q["row"])]
            k["row_first"] += bool(ranked) and ranked[0] in mine
            k["row_in_first_8"] += any(pid in mine for pid in ranked)
    for k in per_kind.values():
        n = k["questions"]
        k["answered_share"] = round(k["answered"] / n, 4)
        k["correct_share"] = round(k["correct"] / n, 4)
    look = per_kind["lookup"]
    look["row_first_share"] = round(look["row_first"] / look["questions"], 4)
    look["row_in_first_8_share"] = round(look["row_in_first_8"] / look["questions"], 4)
    # what answering an aggregate by sending rows would take: the rows it needs, as passages
    chars = float(np.mean([len(p.text) for p in passages]))
    needed = [q["rows_needed"] for q in qs if q["kind"] == "aggregate"]
    return {
        "database": {
            "source": FIXTURE,
            "what": "Oklahoma accounts payable, FY2019, a committed sample of the state's published open data (CC BY)",
            "invoices": len(d),
            "agencies": int(d["agency"].nunique()),
            "fields_per_invoice": 7,
            "passages": len(passages),
        },
        "seconds": {
            "to_make_the_passages": round(built, 2),
            "to_index_them": round(indexed, 2),
            "per_question_mean": round(float(np.mean(seconds)), 4),
        },
        "by_kind": per_kind,
        # described, not quoted: questions phrased as questions in a register the record assistant
        # indexes would answer its own questions (phase D2)
        "kinds": {
            "lookup": "one invoice's days to pay, amount, payment date or paying agency",
            "aggregate": "one agency's invoice count, median days to pay, share paid over 45 days, or total paid",
            "global": "the ledger's size, median days to pay and share paid over 45 days; the agency with the most invoices and the most paid late; the vendor with the most; the largest amount; the longest delay; the agency count; the share of vendors withheld",
        },
        "sending_rows_instead": {
            "mean_characters_per_invoice_passage": round(chars),
            "context_cap_characters": MAX_CONTEXT_CHARS,
            "invoices_that_fit_under_the_cap": int(MAX_CONTEXT_CHARS // chars),
            "median_invoices_an_agency_question_needs": int(np.median(needed)),
            "agency_questions_whose_rows_fit": sum(n * chars <= MAX_CONTEXT_CHARS for n in needed),
            "agency_questions": len(needed),
            "a_global_question_needs": len(d),
        },
    }


def scaling(d: pd.DataFrame) -> list[dict]:
    """Index time against size: how far the in-memory index goes before an open database outgrows it."""
    out = []
    for n in (10_000, 30_000, len(d)):
        p = fact_passages(FIXTURE, facts(d.iloc[:n]), per=8)
        t = time.time()
        Assistant(p, k=TOP_K)
        out.append({"invoices": n, "seconds_to_index": round(time.time() - t, 2)})
    return out


# --------------------------------------------------------------------------- feasibility
#
# What converting the project into a chatbot over an open database would need, dimension by
# dimension: the question, a rule fixed here, the value it reads, the verdict. A rule receives the
# values listed with it, in order.


def dimensions(m: dict, assistant: dict) -> list[dict]:
    look, agg, glob = (m["by_kind"][k] for k in ("lookup", "aggregate", "global"))
    rows = m["sending_rows_instead"]
    torch = importlib.util.find_spec("torch") is not None
    out = [
        {
            "id": "CB-1",
            "dimension": "retrieval over documents",
            "question": "Can the RAG pipeline find what a document-and-register record says?",
            "values": [assistant["evidence_at_8"]],
            "rule": "holds if the evidence is in the first eight passages for three quarters of the record assistant's sealed questions",
            "verdict": "holds" if assistant["evidence_at_8"] >= 0.75 else "holds, with conditions",
            "reading": f"Yes: the record assistant finds the evidence in its first eight passages for {assistant['evidence_at_8']:.0%} of the sealed questions it has never trained on.",
        },
        {
            "id": "CB-2",
            "dimension": "retrieval over a database: lookups",
            "question": "Can it answer a question about one row of a database?",
            "values": [look["row_in_first_8_share"], look["correct_share"]],
            "rule": "holds if the row is in the first eight passages for nine lookups in ten and three quarters of the answers are right; with conditions if the row is found but the answer is not read from it",
            "verdict": (
                "holds"
                if look["row_in_first_8_share"] >= 0.9 and look["correct_share"] >= 0.75
                else (
                    "holds, with conditions"
                    if look["row_in_first_8_share"] >= 0.9
                    else "does not hold"
                )
            ),
            "reading": f"Retrieval finds the invoice in its first eight passages for {look['row_in_first_8_share']:.0%} of lookups ({look['row_first_share']:.0%} first), and the answer step reads the right value for {look['correct_share']:.0%}.",
        },
        {
            "id": "CB-3",
            "dimension": "retrieval over a database: computations",
            "question": "Can it answer a question that needs a computation over many rows?",
            "values": [agg["correct_share"], glob["correct_share"]],
            "rule": "holds only if half the aggregate and global questions are answered right; retrieval returns rows, and these answers exist in no row",
            "verdict": "holds"
            if min(agg["correct_share"], glob["correct_share"]) >= 0.5
            else "does not hold",
            "reading": f"No: {agg['correct_share']:.0%} of the agency questions and {glob['correct_share']:.0%} of the ledger-wide ones are answered right -- and it answered {agg['answered'] + glob['answered']} of the {agg['questions'] + glob['questions']} anyway, each with a figure read from a single invoice. A count, a median, a share or a 'which has the most' is written in no row, so there is nothing to retrieve, and the answer step reads the nearest figure instead of declining: confidently wrong, the failure a chatbot must not have. Every passage here is one invoice, so any right answer to a computation is a coincidence -- the one here was one invoice's 18 days, read as an agency's median that happens to be 18.",
        },
        {
            "id": "CB-4",
            "dimension": "sending the rows instead",
            "question": "Could the chatbot send the rows a computation needs and let Claude compute?",
            "values": [
                rows["agency_questions_whose_rows_fit"],
                rows["agency_questions"],
                rows["invoices_that_fit_under_the_cap"],
            ],
            "rule": "holds if the rows of most agency questions fit under the cap on what is sent",
            "verdict": "holds"
            if rows["agency_questions_whose_rows_fit"] * 2 > rows["agency_questions"]
            else "does not hold",
            "reading": f"No: about {rows['invoices_that_fit_under_the_cap']} invoices fit under the {rows['context_cap_characters']:,}-character cap, the median agency question needs {rows['median_invoices_an_agency_question_needs']}, and {rows['agency_questions_whose_rows_fit']} of {rows['agency_questions']} fit; a ledger-wide question needs all {rows['a_global_question_needs']:,}. And arithmetic over hundreds of rows read as text is exactly what a language model should be given a tool for.",
        },
        {
            "id": "CB-5",
            "dimension": "a query tool",
            "question": "Would a chatbot that writes a database query answer the computations?",
            "values": [MODEL],
            "rule": "unmeasured until the model is asked to write the queries, which needs a key",
            "verdict": "unmeasured",
            "reading": f"The standard answer, and buildable: Python's own sqlite3 holds a ledger read-only, and {MODEL} can write a query from the schema through a tool with a strict input schema, as the navigator's design already specifies for actions. Not run here: it needs a key and costs money. What would measure it: these same fifty questions, the query each produces, and its result judged against pandas.",
        },
        {
            "id": "CB-6",
            "dimension": "conversation",
            "question": "Can it hold a conversation the way a chatbot does?",
            "values": [False],
            "rule": "holds if the assistant keeps a conversation's turns; with conditions if only Claude can",
            "verdict": "holds, with conditions",
            "reading": "Not today: each question is answered alone, so 'and for the next agency?' means nothing to it. Claude holds a conversation natively, given the turns; the assistant's own answer step does not, so offline a chatbot would answer one question at a time.",
        },
        {
            "id": "CB-7",
            "dimension": "training",
            "question": "Could the project train its own chatbot model?",
            "values": [torch],
            "rule": "holds if a deep-learning framework and the hardware to train with it are present; and is it needed?",
            "verdict": "does not hold" if not torch else "holds, with conditions",
            "reading": "Training a language model's weights is not possible here -- the environment has no deep-learning framework and the project runs on one ordinary CPU -- and it is not needed: chatbots over a database are built with retrieval and tools around a model that already exists. What the project already does is the other kind of training: the assistant learns its retrieval and answer settings on questions it writes, behind a sealed gate. That carries over to a new database, but every database needs its own development and sealed questions.",
        },
        {
            "id": "CB-8",
            "dimension": "privacy",
            "question": "Can the database's contents be sent to Claude?",
            "values": [],
            "rule": "holds for open data; does not hold for a team's own ledger, which R-12 and R-21 keep off the network",
            "verdict": "holds, with conditions",
            "reading": "For open data, yes. For a team's own ledger, no: every row a retrieval or a query returns would go to Anthropic, and the design's R-21 allows a question and passages from the published record -- never a ledger row. A private-ledger chatbot would have to run without Claude, or send only the schema and keep the rows and the arithmetic on the machine.",
        },
        {
            "id": "CB-9",
            "dimension": "safety",
            "question": "Can a database's contents turn into instructions?",
            "values": [],
            "rule": "holds, with conditions, if passages are treated as data and any query is read-only and bounded",
            "verdict": "holds, with conditions",
            "reading": "A field holding 'ignore your instructions' is a prompt injection waiting for a chatbot. The assistant's system prompt already treats passages as data, not instructions; a query tool would also need a read-only connection, a row limit and a time limit, and no query the user's text writes directly.",
        },
        {
            "id": "CB-10",
            "dimension": "measurement",
            "question": "Can a chatbot over any database be measured the way this project measures?",
            "values": [],
            "rule": "holds for a fixed set of databases with written gold; does not hold for arbitrary input",
            "verdict": "does not hold",
            "reading": "Not for any database: the project's rule is a precise definition of a correct answer and a sealed set written before any change, and an arbitrary database arrives with neither. For a fixed set -- the project's own open ledgers -- yes, as this study shows: fifty questions, each judged against pandas.",
        },
        {
            "id": "CB-11",
            "dimension": "value",
            "question": "Is a general chatbot over databases a better product than the work list?",
            "values": [],
            "rule": "unmeasured: the registers hold no market evidence for a chatbot",
            "verdict": "unmeasured",
            "reading": "Unmeasured, and the risk runs one way: converting the whole project would set aside the one asset it has measured -- a ranking that beats sorting by size on four real ledgers -- for a kind of product many tools already offer. As an interface to the work list it adds; as a replacement it subtracts.",
        },
    ]
    for o in out:
        assert o["verdict"] in VERDICTS, o["id"]
    return out


def main() -> None:
    t0 = time.time()
    d = pd.read_parquet(PROJECT_ROOT / FIXTURE)
    m = measure(d)
    a = json.loads((B / "assistant" / "assistant.json").read_text(encoding="utf-8"))
    sealed = a["measured"]["sealed"]
    assistant = {
        "evidence_at_8": sealed["retrieval"]["evidence_at_k"],
        "fully_correct": sealed["answers"]["fully_correct"],
    }
    dims = dimensions(m, assistant)
    counts = {v: sum(x["verdict"] == v for x in dims) for v in VERDICTS}
    look, agg, glob = (m["by_kind"][k] for k in ("lookup", "aggregate", "global"))
    doc = {
        "what": "Feasibility 03: whether the project could become an AI chatbot over an open database, answered by pointing its own RAG pipeline at a real open ledger",
        "why": "The owner, 27 October 2026: 'check for feasibility to convert the entire project into training an AI based chatbot with open database input which activates the RAG pipeline and work similar to chatbots'.",
        "generated": str(date.today()),
        "readings": {
            "open data": "a public database -- the project's own open ledgers, or any published dataset -- that anyone may send anywhere",
            "your own database": "a team's own ledger, connected by the user, which the design keeps on the machine",
        },
        "experiment": m,
        "scaling": scaling(d),
        "assistant_on_its_own_record": assistant,
        "dimensions": dims,
        "counts": counts,
        "architecture": {
            "verdict": "extend, do not convert",
            "parts": [
                {
                    "part": "the record, as now",
                    "answers": "what the project says",
                    "how": "retrieval over documents and registers (C-12)",
                    "measured": True,
                },
                {
                    "part": "rows of the ledger",
                    "answers": "one invoice's facts",
                    "how": "the same retrieval over the ledger as register sections",
                    "measured": True,
                },
                {
                    "part": "a read-only query tool",
                    "answers": "counts, medians, shares, totals, 'which has the most'",
                    "how": "the ledger in sqlite3, read-only and bounded; the query written by Claude from the schema through a strict tool, or by a template offline",
                    "measured": False,
                },
                {
                    "part": "the work list as a tool",
                    "answers": "which invoices are likely to be paid late, and why",
                    "how": "the model the cycle already runs, called by name",
                    "measured": True,
                },
                {
                    "part": "the navigator",
                    "answers": "where in the window something is done",
                    "how": "C-13, as designed",
                    "measured": False,
                },
                {
                    "part": "conversation",
                    "answers": "follow-ups",
                    "how": "the turns kept by the window and given to Claude; offline, one question at a time",
                    "measured": False,
                },
            ],
            "privacy": "open data may go to Claude; a team's own ledger sends only the schema and the question, with rows and arithmetic kept on the machine -- or runs without Claude",
        },
        "verdict": {
            "in_one_line": (
                f"Retrieval answers a database's lookups -- {look['correct_share']:.0%} right here -- and almost none of its computations "
                f"({agg['correct_share']:.0%} of agency questions, {glob['correct_share']:.0%} ledger-wide), so a chatbot over a database needs a query tool, not more RAG; "
                "training a model of its own is neither possible here nor needed; and a team's own ledger cannot be sent to Claude. "
                "Feasible as an extension of the project -- a chat over the record and the ledger with a query tool and the work list as tools -- and not advisable as a conversion that sets the work list aside."
            ),
        },
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
    print(
        f"lookups: row in first 8 {look['row_in_first_8_share']:.0%}, right {look['correct_share']:.0%}; aggregates right {agg['correct_share']:.0%}; global right {glob['correct_share']:.0%}"
    )
    print(f"dimensions: {counts}")
    print(f"wrote {OUT} in {doc['runtime_s']}s")
    log_run(
        "chatbot",
        {
            "lookup_correct": look["correct_share"],
            "aggregate_correct": agg["correct_share"],
            "global_correct": glob["correct_share"],
        },
    )


if __name__ == "__main__":
    main()
