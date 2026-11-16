# ruff: noqa: E501
"""Build 'Audit-04-Feasibility-Growth-and-Disadvantages.docx'.

Step 40: the project's feasibility, its room to grow and its disadvantages, rechecked against the
registers with the design built. Everything is read from reports/b2b7/audits/audit4.json, which
resolves every figure from the register that measured it and decides every verdict by a rule
fixed in the audit script.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/audits/b2b7_audit4.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_audit_04.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "audits" / "Audit-04-Feasibility-Growth-and-Disadvantages.docx"
A = json.loads((REPORTS / "b2b7" / "audits" / "audit4.json").read_text(encoding="utf-8"))


def _value(v) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:,.4g}" if abs(v) < 1000 else f"{v:,.0f}"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    if isinstance(v, dict):
        return "; ".join(f"{k} {x}" for k, x in v.items())
    s = str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def _cite(evidence: list[dict]) -> str:
    return "; ".join(f"{e['address']} = {_value(e['value'])}" for e in evidence) or "--"


def build() -> None:
    doc = Doc(footer_label="Audit 04")
    fc, v = A["feasibility_counts"], A["verdict"]
    dc = A["disadvantage_counts"]["by_severity"]
    g = A["growth"]
    be = g["the_threshold_is_an_assumption"]["breakeven"]
    then = A["then"]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Audit 04", bold=True, size=24, color=NAVY, after=2)
    doc.p("Feasibility, growth and disadvantages, rechecked", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(A["generated"])),
            (
                "What this is",
                "The three questions an owner has to keep asking -- can it be done, how far can it "
                "grow, what could sink it -- asked again of the registers as they stand, with the "
                "operating cycle designed, built and simulated, and the window and two assistants "
                "added. Every verdict is a rule fixed in the audit script and applied to values "
                "resolved from the register that measured them.",
            ),
            ("Feasible?", f"{v['feasible'][0].upper()}{v['feasible'][1:]}."),
            ("In one line", v["in_one_line"]),
            (
                "Sixteen dimensions",
                f"{fc['holds']} hold, {fc['holds, with conditions']} hold with conditions, "
                f"{fc['does not hold']} do not hold, {fc['unmeasured']} are unmeasured.",
            ),
            ("Growth", f"{v['growth'][0].upper()}{v['growth'][1:]}."),
            *(
                (
                    f"Brought up to date, {when(u['on'])}",
                    f"{' and '.join(u['entries'])}, on the owner's word -- '{u['in_the_owners_words']}'. {u['what']}",
                )
                for u in A.get("brought_up_to_date", [])
            ),
            (
                "Disadvantages",
                f"{len(A['disadvantages'])} recorded: {dc['high']} high, {dc['medium']} medium, {dc['low']} low.",
            ),
            (
                "Before",
                f"Feasibility 01: {then['feasibility_01']}. Audit 02: {then['audit_02']['confirmed']} of "
                f"{then['audit_02']['claims']} claims confirmed. Closure 01: {then['closure_01']}",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/audits/b2b7_audit4.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The answer")
    doc.p(v["in_one_line"])
    doc.p(
        "Feasible as what the evidence supports -- a work list that saves collectors' time on a "
        "large book -- and not as what the project set out to sell, faster cash. The verdict has "
        "moved since Feasibility 01 in two directions at once: the technical case is broader, "
        "tested now on every real ledger F-1 reads below and a year out of sample -- and, since two "
        "of those ledgers rank under the bar it sets, no longer without a condition; the commercial "
        "case is narrower, because the cost model priced it.",
    )
    doc.p("What would change the verdict:", bold=True)
    doc.bullets(v["what_would_change_it"])

    # ---------------------------------------------------------------- 2
    doc.h1("2. Feasibility, dimension by dimension")
    doc.table(
        ["ID", "Dimension", "Question", "Verdict"],
        [[f["id"], f["dimension"], f["question"], f["verdict"]] for f in A["feasibility"]],
        [1.2, 2.6, 9.6, 3.6],
        font_pt=8,
    )
    for f in A["feasibility"]:
        doc.h3(f"{f['id']}. {f['question']}")
        doc.kv_table(
            [
                ("Verdict", f["verdict"]),
                ("Now", f["reading"]),
                ("Before", f["then"]),
                ("The rule", f["rule"]),
                ("Evidence", _cite(f["evidence"])),
            ],
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 3
    doc.h1("3. Room to grow")
    doc.p(g["the_market_is_volume"]["finding"])
    doc.p(g["the_threshold_is_an_assumption"]["finding"])
    doc.figure(
        PROJECT_ROOT / A["figure"],
        "Figure 1. Each real book's invoices a year, on a log scale, against the capacity case's "
        f"break-even: the solid line at central assumptions ({be['central']:,}), the dashed line if "
        f"the model cost the low end of its range to own ({be['if_owning_the_model_cost_its_low_end']:,}). "
        f"The grey band is where the break-even can fall across the cost register's ranges, "
        f"{be['lowest']:,} to {be['highest']:,}.",
        16.5,
    )
    doc.table(
        [
            "Book",
            "Invoices a year",
            "Basis",
            "Times the break-even",
            "Clears it",
            "Clears if cheap to own",
        ],
        [
            [
                b["book"],
                f"{b['invoices_per_year']:,}",
                b["basis"],
                f"{b['times_the_breakeven']:.2f}",
                "yes" if b["clears_at_central"] else "no",
                "yes" if b["clears_if_owning_the_model_cost_its_low_end"] else "no",
            ]
            for b in g["the_market_is_volume"]["books"]
        ],
        [3.4, 2.2, 4.4, 2.3, 1.9, 2.8],
        font_pt=8,
    )
    doc.h3("What the threshold rests on")
    doc.table(
        ["Input", "Central", "Range", "Standing"],
        [
            [k.replace("_", " "), _value(x["central"]), _value(x.get("range", "--")), x["standing"]]
            for k, x in be["inputs"].items()
        ],
        [4.4, 2.4, 3.6, 6.6],
        font_pt=8.5,
    )
    doc.p(
        f"{be['rule'][0].upper()}{be['rule'][1:]}. If only half the freed time were used, the "
        f"break-even would double to about {be['if_half_the_freed_time_were_used']:,} invoices a year.",
        size=9,
        color=GREY,
    )
    doc.h3("What would grow it")
    doc.table(
        ["ID", "Lever", "What it would change", "What it needs", "Sized"],
        [
            [x["id"], x["lever"], x["changes"], x["needs"], "yes" if x["sized"] else "no"]
            for x in g["levers"]
        ],
        [1.1, 3.0, 6.6, 5.1, 1.2],
        font_pt=7.5,
    )
    doc.h3("What no register here can measure")
    doc.table(
        ["What", "What would measure it"],
        [[u["what"], u["would_be_measured_by"]] for u in g["unmeasured"]],
        [6.5, 10.5],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. Disadvantages")
    doc.p(
        "Weaknesses of the product, the data, the model, the design and the project's own "
        "process, each with the evidence for it, what it costs, and what would mitigate it. "
        "Several are trades the design made on purpose and says so; a disadvantage accepted is "
        "still a disadvantage."
    )
    doc.table(
        ["ID", "Disadvantage", "Kind", "Severity", "Status"],
        [
            [w["id"], w["title"], w["category"], w["severity"], w["status"]]
            for w in A["disadvantages"]
        ],
        [1.1, 7.0, 2.2, 1.6, 5.1],
        font_pt=7.5,
    )
    for w in A["disadvantages"]:
        doc.h3(f"{w['id']}. {w['title']}")
        doc.kv_table(
            [
                ("What it costs", w["consequence"]),
                ("Evidence", _cite(w["evidence"])),
                ("What would mitigate it", w["mitigation"]),
                ("Status", w["status"]),
            ],
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 5
    doc.h1("5. How it was checked")
    doc.bullets(
        [
            "Every verdict is a rule written in the audit script before it reads the registers, applied to the values listed beside it; a moved measurement moves the verdict on the next run.",
            "Nothing was re-estimated: the studies, the cost model, the simulation and the assistants' measures are read as their own stages left them.",
            "What no register measures -- the size of the market, the competition, whether freed time is used -- is marked unmeasured, with what would measure it, rather than guessed.",
            "The break-even's range is the cost model's own: its central value, scaled to the ends of the ranges its assumption register gives the inputs.",
        ]
    )
    doc.p(
        f"Generated from reports/b2b7/audits/audit4.json on {A['generated']}.", size=8.5, color=GREY
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
