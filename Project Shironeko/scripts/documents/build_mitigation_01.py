# ruff: noqa: E501
"""Build 'Mitigation-01-Reducing-the-Disadvantages.docx'.

Step 41: the methods that could reduce each of Audit 04's disadvantages, what each needs, and the
order to take them in. Read from reports/b2b7/plans/mitigation.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_mitigation.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_mitigation_01.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "plans" / "Mitigation-01-Reducing-the-Disadvantages.docx"
M = json.loads((REPORTS / "b2b7" / "plans" / "mitigation.json").read_text(encoding="utf-8"))
NEEDS = {
    "have": "already in place",
    "a build": "a build",
    "the owner": "the owner",
    "a partner": "a partner",
    "a key": "an API key",
}


def build() -> None:
    doc = Doc(footer_label="Mitigation 01")
    c, s = M["counts"], M["sizes"]
    cash, trial, comp = (
        s["cash_on_large_invoices"],
        s["a_trial_in_three_cycles"],
        s["what_a_cycle_costs_in_computing"],
    )

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Mitigation 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("Reducing the disadvantages", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(M["generated"])),
            (
                "What this is",
                "Audit 04 recorded nineteen disadvantages, each with one line on what would mitigate "
                "it. This sets out the methods for each -- what it does, what it needs, whether it can "
                "start today, and its effect, sized from the registers wherever they allow -- and the "
                "order to take them in.",
            ),
            ("In one line", M["in_one_line"]),
            (
                "In numbers",
                f"{c['disadvantages']} disadvantages, {c['methods']} methods: {c['startable_today']} can start "
                f"today, {c['already_in_place']} are already in place, "
                + ", ".join(f"{n} wait on {NEEDS[k]}" for k, n in c["waiting"].items())
                + ".",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_mitigation.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. Three things measured for the first time")
    doc.h3("The cash case, on the invoices large enough for it")
    doc.p(
        f"One chase pays for itself through earlier payment only above about GBP "
        f"{cash['breakeven_invoice_gbp']:,.0f} (USD {cash['breakeven_invoice_usd']:,.0f}). On the "
        f"committed sample of {cash['invoices']:,} Oklahoma invoices, {cash['share_of_invoices_above_it']:.1%} "
        f"are that large -- and they hold {cash['share_of_invoiced_value_above_it']:.0%} of the invoiced "
        f"value and {cash['share_of_late_value_above_it']:.0%} of the late value. The cash framing that "
        "fails at the median invoice holds where the money is. But there, sorting by size already "
        "finds the money and needs no model; the model earns its place on the rest, in collector time. "
        "Split that way, the pitch is true on both halves."
    )
    doc.h3("A trial that ends in three cycles")
    doc.p(
        f"At today's {trial['per_arm_per_cycle_now']} invoices per arm per cycle, three cycles detect "
        f"effects above {trial['detectable_in_three_cycles_now'] * 100:.1f} points, and ruling out the "
        f"pessimistic {trial['pessimistic_effect'] * 100:.1f} takes {trial['cycles_needed_at_todays_size']} "
        f"cycles. A partner with about {trial['per_arm_per_cycle_needed']:,} invoices per arm per cycle -- "
        f"{trial['times_larger']:.1f} times as many -- could rule it out in three. ({trial['rule'][0].upper()}{trial['rule'][1:]}.)"
    )
    doc.h3("What a cycle costs in computing")
    doc.p(
        f"The simulation replayed {comp['replay_cycles']} monthly cycles of a book of "
        f"{comp['invoices_in_the_replayed_book']:,} invoices in {comp['replay_seconds']:,.0f} seconds: "
        f"about {comp['seconds_per_cycle']} seconds a cycle, retrains included. {comp['reading'][0].upper()}{comp['reading'][1:]}."
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. The order of work")
    doc.p(
        "What can start today, most severe first, and within a severity a sized effect before an "
        "unsized one. Methods already in place are left out; they are listed under each disadvantage below."
    )
    doc.table(
        ["#", "For", "Severity", "Method", "Needs", "Effort"],
        [
            [str(i), x["disadvantage"], x["severity"], x["method"], NEEDS[x["needs"]], x["effort"]]
            for i, x in enumerate(M["order_of_work"]["startable_today"], 1)
        ],
        [0.8, 1.2, 1.6, 8.6, 2.2, 2.6],
        font_pt=7.5,
    )
    doc.h3("Waiting on someone")
    doc.table(
        ["For", "Severity", "Method", "Needs", "Effort"],
        [
            [x["disadvantage"], x["severity"], x["method"], NEEDS[x["needs"]], x["effort"]]
            for x in M["order_of_work"]["waiting_on_someone"]
        ],
        [1.2, 1.6, 9.4, 2.2, 2.6],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. Disadvantage by disadvantage")
    for w in M["disadvantages"]:
        doc.h3(f"{w['id']}. {w['title']} ({w['severity']})")
        doc.table(
            ["Method", "Needs", "Today", "Effect"],
            [
                [m["method"], NEEDS[m["needs"]], "yes" if m["startable_now"] else "no", m["effect"]]
                for m in w["methods"]
            ],
            [4.6, 2.0, 1.2, 9.2],
            font_pt=7.5,
        )
    doc.p(
        f"Generated from reports/b2b7/plans/mitigation.json on {M['generated']}.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
