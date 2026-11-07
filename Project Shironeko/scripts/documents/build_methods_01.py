# ruff: noqa: E501
"""Build 'Methods-01-What-Could-Solve-the-Rest.docx'.

Phase A12, step 62: on 7 November 2026 the owner asked whether methods exist for the half of the
problem statement the project has not solved, and for the real-time ones among them. Read from
reports/b2b7/plans/methods.json -- the gaps, the trials elsewhere, every method with its evidence
and its kind, the project's own figures recomputed, the order of work and every source -- so the
document cannot say anything the register does not.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_methods.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_methods_01.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "plans" / "Methods-01-What-Could-Solve-the-Rest.docx"
M = json.loads((REPORTS / "b2b7" / "plans" / "methods.json").read_text(encoding="utf-8"))
GAP = {g["id"]: g for g in M["gaps"]}
SRC = M["sources"]
METHOD = {m["id"]: m for m in M["methods"]}


def _kinds(ids: list[str]) -> str:
    kinds = sorted({SRC[s]["kind"] for s in ids})
    return ", ".join(kinds) if kinds else "none found: a method, not yet a finding"


def _yes(b: bool) -> str:
    return "yes" if b else "no"


def build() -> None:
    doc = Doc(footer_label="Methods 01")
    c, n = M["counts"], M["numbers"]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Methods 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("What could solve the rest", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(M["generated"])),
            (
                "What this is",
                "Phase A12, step 62. The check of the problem statement on 7 November found half of it "
                "unsolved: whether working the list gets invoices paid earlier, whether solving it pays, "
                "and whether it holds on a commercial book. This sets out the methods that exist for each "
                "-- from trials, laws, data catalogues and price lists, each source read and named -- "
                "which of them work in real time, what each needs, and what changes in the project's own "
                "figures where a method changes their inputs.",
            ),
            ("In the owner's words", M["why"].split(": ", 1)[-1]),
            (
                "In numbers",
                f"{c['methods']} methods from {c['sources']} sources -- {c['randomised_trials']} of them "
                f"randomised trials and {c['vendor_claims']} a vendor's claim, recorded as one; "
                f"{c['startable_today']} can start today, {c['real_time']} work in real time, and "
                f"{c['needing_a_live_book']} wait on a team running the tool on a live book.",
            ),
            ("In one line", M["in_one_line"]),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_methods.py", '
                "then documents/build_methods_01.py",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The half not yet solved")
    doc.table(
        ["Gap", "What is unsolved", "Where the project records it", "As it stood"],
        [[g["id"], g["gap"], g["register"], g["then"]] for g in M["gaps"]],
        [1.2, 4.0, 4.3, 7.5],
        font_pt=8,
    )
    doc.table(
        ["Gap", "Methods bearing on it"],
        [[k, ", ".join(v)] for k, v in M["methods_by_gap"].items()],
        [2.0, 15.0],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. What reminders did elsewhere")
    doc.p(
        "The project could not measure whether a chase moves a payment, because only a book being "
        "worked can. Others have measured reminders, in randomised trials and in regulators' studies "
        "with providers. None of these is a supplier's invoice -- the closest is businesses' tax debts "
        "-- so they give a direction and an order of size, not the business-to-business figure."
    )
    doc.table(
        ["Setting", "What was done", "Design", "What it found", "Source"],
        [
            [e["setting"], e["intervention"], e["design"], e["effect"], e["source"]]
            for e in M["trials_elsewhere"]
        ],
        [3.0, 3.4, 2.2, 6.9, 1.5],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. The methods")
    doc.table(
        ["ID", "Method", "Gaps", "Evidence", "Real time", "Needs", "Today"],
        [
            [
                m["id"],
                m["method"],
                ", ".join(m["gaps"]),
                _kinds(m["evidence"]),
                _yes(m["real_time"]),
                m["needs"],
                _yes(m["startable_today"]),
            ]
            for m in M["methods"]
        ],
        [1.1, 5.4, 1.6, 3.6, 1.4, 2.2, 1.4],
        font_pt=7.5,
    )
    for m in M["methods"]:
        doc.h3(f"{m['id']}. {m['method']}")
        doc.p(m["how"])
        doc.kv_table(
            [
                ("Bears on", "; ".join(f"{g} {GAP[g]['gap'].lower()}" for g in m["gaps"])),
                (
                    "Evidence",
                    "; ".join(f"{s} ({SRC[s]['kind']})" for s in m["evidence"]) or "none found",
                ),
                ("Real time", _yes(m["real_time"])),
                ("Needs", m["needs"]),
                ("Can start today", _yes(m["startable_today"])),
                ("What it would change", m["changes"]),
            ],
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 4
    doc.h1("4. The project's figures, recomputed")
    doc.p(
        "Two of the project's own figures change when a method changes their inputs. Both are "
        "computed by the cost model as it stands, which is frozen and only called; "
        f"{n['assumed_unchanged']}."
    )
    doc.h3("The cash break-even, by who chases")
    doc.table(
        [
            "The chase",
            "Cost per chase, GBP",
            "Break-even invoice, GBP",
            "Invoices above it",
            "Late value above it",
        ],
        [
            [
                r["chase"],
                f"{r['cost_per_chase_gbp']:,.4f}",
                f"{r['breakeven_invoice_gbp']:,.2f}",
                f"{r['share_of_invoices_above_it']:.2%}",
                f"{r['share_of_late_value_above_it']:.2%}",
            ]
            for r in n["cash_breakeven_by_chase"]
        ],
        [5.6, 2.6, 3.0, 2.8, 3.0],
        font_pt=8,
    )
    doc.p(
        f"Shares over {n['fixture']['invoices']:,} invoices of {n['fixture']['source']}.",
        size=9,
        color=GREY,
    )
    doc.h3("The volume at which the list pays as collector time, by what owning the model costs")
    doc.table(
        ["Owning the model, GBP a year", "Pays above, invoices a year"],
        [
            [f"{r['model_annual_cost_gbp']:,.0f}", f"{r['breakeven_invoices_a_year']:,}"]
            for r in n["capacity_breakeven_by_cost_of_owning"]
        ],
        [8.5, 8.5],
        font_pt=8.5,
    )
    doc.p(n["reading"], bold=True)

    # ---------------------------------------------------------------- 5
    doc.h1("5. The real-time methods")
    doc.p(
        "Methods that act as events happen -- a due date approaching, a payment arriving, an outcome "
        "coming back -- rather than once a cycle:"
    )
    doc.bullets([f"{m['id']}: {m['method']}." for m in M["methods"] if m["real_time"]])

    # ---------------------------------------------------------------- 6
    doc.h1("6. What to do first")
    doc.p(
        "Today's methods first, then those that need the owner's decision or money, then those that "
        "wait on a team running the tool on a live book; the weakest last."
    )
    doc.numbered(
        [
            f"{i}: {METHOD[i]['method']} -- needs {METHOD[i]['needs']}"
            + ("; can start today." if METHOD[i]["startable_today"] else ".")
            for i in M["order_of_work"]
        ]
    )

    # ---------------------------------------------------------------- 7
    doc.h1("7. Sources")
    doc.p(
        f"Every source was read on {when(M['sources_read_on'])}. What each says is typed in the "
        "register with its address, so a reader can check it; where a source could not be read in "
        "full, the register says so beside it.",
        size=9,
        color=GREY,
    )
    doc.table(
        ["ID", "Source", "Kind", "Where"],
        [
            [k, s["title"] + (f" ({s['note']})" if s.get("note") else ""), s["kind"], s["url"]]
            for k, s in SRC.items()
        ],
        [1.1, 8.9, 2.3, 4.7],
        font_pt=7,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
