# ruff: noqa: E501
"""Build 'Feasibility-03-A-Chatbot-over-Open-Databases.docx'.

Step 42: whether the project could become an AI chatbot over an open database, answered by pointing
its own RAG pipeline at a real open ledger. Read from reports/b2b7/studies/chatbot.json. The
questions asked are described, never quoted: the record assistant indexes this document, and a
document of questions would answer its own.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_chatbot.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_feasibility_03.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "studies" / "Feasibility-03-A-Chatbot-over-Open-Databases.docx"
C = json.loads((REPORTS / "b2b7" / "studies" / "chatbot.json").read_text(encoding="utf-8"))


def build() -> None:
    doc = Doc(footer_label="Feasibility 03")
    e, n = C["experiment"], C["counts"]
    db, bk, rows = e["database"], e["by_kind"], e["sending_rows_instead"]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Feasibility 03", bold=True, size=24, color=NAVY, after=2)
    doc.p("A chatbot over open databases", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(C["generated"])),
            (
                "The question",
                "Could the whole project be converted into an AI chatbot that takes an open database "
                "as its input, runs the RAG pipeline over it, and works the way chatbots do?",
            ),
            ("The answer", C["verdict"]["in_one_line"]),
            (
                "How it was answered",
                f"The project's own retrieval and answer step, unchanged, pointed at a real open database: "
                f"{db['invoices']:,} invoices from Oklahoma's FY2019 accounts payable, each indexed as a small "
                "register of facts, and asked fifty questions whose answers pandas worked out.",
            ),
            (
                "Eleven dimensions",
                f"{n['holds']} hold, {n['holds, with conditions']} hold with conditions, {n['does not hold']} "
                f"do not, {n['unmeasured']} unmeasured.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_chatbot.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The question, read two ways")
    doc.p(
        "An 'open database' can mean data anyone may publish -- the project's own open ledgers, or "
        "any public dataset -- or a database the user opens and connects, a team's own ledger. The "
        "two differ in the one way that decides most of this: whether its contents may be sent to Claude."
    )
    doc.table(
        ["Reading", "What it means"],
        [[k, v] for k, v in C["readings"].items()],
        [4.0, 13.0],
        font_pt=9,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. What the RAG pipeline does with a database")
    doc.p(
        f"The database: {db['what']} -- {db['invoices']:,} invoices from {db['agencies']} agencies. Each "
        f"invoice became a passage of {db['fields_per_invoice']} facts under its own key, read by the "
        "machinery that reads the project's registers. Indexing took "
        f"{e['seconds']['to_index_them']} seconds, and a question {e['seconds']['per_question_mean'] * 1000:.0f} milliseconds."
    )
    doc.table(
        ["Kind of question", "What it asks", "Asked", "Answered", "Right", "Invoice found first"],
        [
            [
                k,
                C["experiment"]["kinds"][k],
                str(bk[k]["questions"]),
                f"{bk[k]['answered_share']:.0%}",
                f"{bk[k]['correct_share']:.0%}",
                f"{bk[k]['row_first_share']:.0%}" if k == "lookup" else "--",
            ]
            for k in ("lookup", "aggregate", "global")
        ],
        [2.4, 7.4, 1.4, 1.9, 1.5, 2.4],
        font_pt=8,
    )
    doc.p(
        "Lookups work: the invoice is found and its value read, every time. Computations do not: a "
        "count, a median, a share or a 'which has the most' is written in no row, so there is nothing "
        "to retrieve -- and the answer step does not decline, it reads the nearest figure from one "
        "invoice. That is the failure a chatbot must not have: an answer that sounds certain and is "
        "a coincidence at best."
    )
    doc.h3("Sending the rows instead")
    doc.p(
        f"Could the chatbot send the rows a computation needs and let Claude do the arithmetic? An "
        f"invoice passage is about {rows['mean_characters_per_invoice_passage']} characters, so about "
        f"{rows['invoices_that_fit_under_the_cap']} fit under the {rows['context_cap_characters']:,}-character "
        f"cap on what is sent. The median agency question needs {rows['median_invoices_an_agency_question_needs']}; "
        f"{rows['agency_questions_whose_rows_fit']} of {rows['agency_questions']} fit; a ledger-wide question "
        f"needs all {rows['a_global_question_needs']:,}. Computation belongs in a query, not in a prompt."
    )
    doc.h3("How far the index goes")
    doc.table(
        ["Invoices", "Seconds to index"],
        [[f"{x['invoices']:,}", f"{x['seconds_to_index']:.2f}"] for x in C["scaling"]],
        [8.5, 8.5],
        font_pt=9,
    )
    doc.p(
        "Index time grows in step with the rows, so a year of Oklahoma's ledger -- some 850,000 "
        "invoices -- would index in about a minute and a half, in memory. A database of tens of "
        "millions of rows would need an index kept on disk.",
        size=9,
        color=GREY,
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. Feasibility, dimension by dimension")
    doc.table(
        ["ID", "Dimension", "Question", "Verdict"],
        [[x["id"], x["dimension"], x["question"], x["verdict"]] for x in C["dimensions"]],
        [1.3, 3.4, 8.8, 3.5],
        font_pt=8,
    )
    for x in C["dimensions"]:
        doc.h3(f"{x['id']}. {x['question']}")
        doc.kv_table(
            [("Verdict", x["verdict"]), ("Reading", x["reading"]), ("The rule", x["rule"])],
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 4
    doc.h1("4. What would work: extend, do not convert")
    arch = C["architecture"]
    doc.p(
        "A chatbot over a database is retrieval and tools around a model that already exists. The "
        "project has most of the parts; what it lacks is the query tool and the conversation."
    )
    doc.table(
        ["Part", "Answers", "How", "Measured here"],
        [
            [p["part"], p["answers"], p["how"], "yes" if p["measured"] else "no"]
            for p in arch["parts"]
        ],
        [3.4, 4.2, 7.6, 1.8],
        font_pt=8,
    )
    doc.p(f"Privacy: {arch['privacy']}.", size=9)
    doc.p(
        "Converted wholesale, the project would trade the one thing it has measured -- a ranking that "
        "beats sorting by size on four real ledgers -- for a kind of product many tools already offer. "
        "As a way into the work list it adds; as a replacement it subtracts."
    )
    doc.p(
        f"Generated from reports/b2b7/studies/chatbot.json on {C['generated']}.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
