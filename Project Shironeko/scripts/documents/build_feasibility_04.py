# ruff: noqa: E501
"""Build 'Feasibility-04-The-Ranking-on-Every-Public-Ledger.docx'.

Phase A11, step 53. Every real public invoice ledger the project holds, run through the evaluation a
reader runs on their own export, with an interval on every lead -- and the ledger that could not be
evaluated, with why. Every figure is read from reports/b2b7/studies/public_ledgers.json
(scripts/studies/b2b7_public_ledgers.py).

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_public_ledgers.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_feasibility_04.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "studies" / "Feasibility-04-The-Ranking-on-Every-Public-Ledger.docx"
B = REPORTS / "b2b7"


def _load(name: str) -> dict:
    p = B / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


PL = _load("studies/public_ledgers.json")
ANSWERED = (
    _load("plans/closure.json")
    .get("the_gate_cannot_close_as_written", {})
    .get("checked", {})
    .get("answered", {})
)
BREAK_EVEN = _load("studies/cost.json").get("gate_g2", {}).get("breakeven_invoice_count_cross_year")


def lead(x: dict) -> str:
    lo, hi = x["interval_95"]
    return f"{x['lead'] * 100:+.1f}  [{lo * 100:+.1f}, {hi * 100:+.1f}]"


def build() -> None:
    led = PL["ledgers"]
    done = {k: v for k, v in led.items() if v.get("evaluated")}
    refused = {k: v for k, v in led.items() if not v.get("evaluated")}
    counts, history = PL["counts"], PL.get("against_payer_history", {})
    # Los Angeles is run twice, the second time on its own due dates: one ledger, two evaluations
    distinct = {k: v for k, v in done.items() if not v.get("same_ledger_as")}
    held = PL.get("held", len(led))
    n_test = sum(v["n_test"] for v in distinct.values())
    again = [v for v in done.values() if v.get("same_ledger_as")]

    doc = Doc(footer_label="Feasibility 04")
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Feasibility 04", bold=True, size=24, color=NAVY, after=2)
    doc.p("The ranking on every public ledger held", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(PL["generated"])),
            (
                "What this is",
                f"Every real public invoice ledger the project holds -- {held} of them -- run through the "
                "evaluation a reader runs on their own export: the adapter, the guards, a leakage check on the "
                "ledger's own data, the known-at-time features, a time-ordered split and the calibrated model, "
                "set against sorting by size, against the payer's own history and against random, at a fifth of "
                f"the list. {len(distinct)} could be evaluated, on {n_test:,} test invoices between them"
                + (
                    "; "
                    + " and ".join(led[v["same_ledger_as"]]["ledger"].split(",")[0] for v in again)
                    + f" was run a second time on its own due dates, for {len(done)} evaluations in all."
                    if again
                    else "."
                ),
            ),
            ("The headline", PL["in_one_line"]),
            ("What it is not", PL["what_this_does_not_answer"]),
            (
                "Why it exists now",
                f"The owner answered gate G3 on {when(ANSWERED['on']) if ANSWERED.get('on') else 'its horizon'}: "
                "no partner, so continue with the public information. A ranking measured on one state's ledger is a finding about that ledger. This "
                "asks whether it holds on every public book the project can reach, by the steps a reader would "
                "run on theirs.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_public_ledgers.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The ledgers")
    doc.p(
        "Each ledger is framed the way the worked example frames Oklahoma: the counterparty paid is the "
        "customer, and where no agreed terms are published a 30-day term is declared and recorded. Los "
        "Angeles publishes real due dates in two of its three systems, so it runs a second time on those "
        "alone -- the one public book with terms somebody agreed. Each ledger is split in time, never at "
        "random, and judged on the invoices after the split."
    )
    doc.table(
        ["Ledger", "Terms", "Train", "Test", "Late (test)", "AUC", "ECE", "Same day"],
        [
            [
                v["ledger"],
                v["terms"].replace("declared: ", "declared ").replace("agreed: ", ""),
                f"{v['n_train']:,}",
                f"{v['n_test']:,}",
                f"{v['base_rate_test']:.1%}",
                f"{v['auc']:.3f}",
                f"{v['ece_calibrated']:.3f}",
                f"{v['same_day_share']:.1%}",
            ]
            for v in done.values()
        ],
        widths_cm=(4.4, 2.8, 1.8, 1.7, 1.7, 1.4, 1.4, 1.6),
        font_pt=8,
    )
    doc.p(
        "Same day: the share of invoices paid on the date they were issued. ECE: the calibrated model's "
        "expected calibration error on the test invoices.",
        size=8.5,
        italic=True,
        color=GREY,
    )
    if refused:
        doc.table(
            ["Not evaluated", "Rows", "Why"],
            [[v["ledger"], f"{v.get('rows_loaded', 0):,}", v["refused"]] for v in refused.values()],
            widths_cm=(4.0, 2.0, 10.8),
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 2
    doc.h1("2. Against sorting by size, at a fifth of the list")
    lv, lf = counts["late_value_reached"], counts["late_invoices_found"]
    doc.p(
        "The list ordered by the model's expected late value -- the chance of lateness times the amount -- "
        "against the same invoices sorted largest first, each working the top fifth. Every lead below is in "
        "percentage points of the late invoices, or of the late value, that the top fifth reaches; the "
        f"bracket is a 95 % interval over {PL['how']['intervals'].split(' bootstrap')[0]} bootstrap draws "
        f"of the test invoices. The model is ahead on late value on {lv['model_ahead_interval_clear']} of "
        f"{lv['ledgers']} evaluations with the interval clear of zero, and sorting by size in "
        f"{lv['size_ahead_interval_clear']}; on late invoices found, {lf['model_ahead_interval_clear']} and "
        f"{lf['size_ahead_interval_clear']}."
    )
    doc.table(
        [
            "Ledger",
            "Late found, model",
            "by size",
            "Lead [95 %]",
            "Late value, model",
            "by size",
            "Lead [95 %]",
        ],
        [
            [
                v["ledger"],
                f"{v['at_a_fifth']['model_expected_late_value']['late_invoices_found_at_20pct']:.1%}",
                f"{v['at_a_fifth']['amount_largest_first']['late_invoices_found_at_20pct']:.1%}",
                lead(v["lead_over_size"]["late_invoices_found"]),
                f"{v['at_a_fifth']['model_expected_late_value']['late_value_reached_at_20pct']:.1%}",
                f"{v['at_a_fifth']['amount_largest_first']['late_value_reached_at_20pct']:.1%}",
                lead(v["lead_over_size"]["late_value_reached"]),
            ]
            for v in done.values()
        ],
        widths_cm=(3.6, 1.7, 1.5, 3.0, 1.7, 1.5, 3.0),
        font_pt=7.5,
    )
    doc.p()
    smaller = all(
        v["lead_over_size"]["late_value_reached"]["lead"]
        < v["lead_over_size"]["late_invoices_found"]["lead"]
        for v in done.values()
    )
    values = [v["lead_over_size"]["late_value_reached"]["lead"] * 100 for v in done.values()]
    found = [v["lead_over_size"]["late_invoices_found"]["lead"] * 100 for v in done.values()]
    if smaller:
        doc.callout(
            f"On every ledger the lead in late value ({min(values):.1f} to {max(values):.1f} points) is smaller "
            f"than the lead in late invoices found ({min(found):.1f} to {max(found):.1f}). Sorting by size "
            "already reaches most of the late value, because that is where the money is; what it misses is the "
            "many smaller late invoices, and that is where the model's edge lies. It is the collector-time "
            "product Costcase 01 described, not a cash-flow one, on every public book held.",
            label="Where the edge is",
        )

    # ---------------------------------------------------------------- 3
    if history:
        doc.h1("3. Against the payer's own history")
        hf, hv = history["late_invoices_found"], history["late_value_reached"]
        doc.p(
            "Sorting by size is the obvious rule; the payer's own record of lateness is the next one a sceptic "
            "would try. Both lists below rank by the chance of lateness alone -- the model's probability against "
            "the payer's past late rate, with the book's base rate standing in for a payer with no settled "
            "history -- so the comparison is like with like. The model is "
            f"ahead on late invoices found on {hf['model_ahead_interval_clear']} of {hf['ledgers']} evaluations with the "
            f"interval clear of zero, and payer history on {hf['history_ahead_interval_clear']}; on late value, "
            f"{hv['model_ahead_interval_clear']} and {hv['history_ahead_interval_clear']}."
        )
        doc.table(
            [
                "Ledger",
                "Model",
                "Payer history",
                "Lead, late found [95 %]",
                "Lead, late value [95 %]",
            ],
            [
                [
                    v["ledger"],
                    f"{v['at_a_fifth']['model_probability']['late_invoices_found_at_20pct']:.1%}",
                    f"{v['at_a_fifth']['payer_history_only']['late_invoices_found_at_20pct']:.1%}",
                    lead(v["lead_over_payer_history"]["late_invoices_found"]),
                    lead(v["lead_over_payer_history"]["late_value_reached"]),
                ]
                for v in done.values()
            ],
            widths_cm=(4.2, 1.9, 2.3, 4.2, 4.2),
            font_pt=8,
        )
        doc.p(
            "Model and Payer history: the share of late invoices each finds in the top fifth.",
            size=8.5,
            italic=True,
            color=GREY,
        )

    # ---------------------------------------------------------------- 4
    doc.h1("4. Payers it has seen, and payers it has not")
    doc.p(
        "A payer with fewer than three settled invoices before the split has no history the model can "
        "use, and is scored from the book's prior. The gap between the two halves is the number to watch "
        "when a book takes on new customers."
    )
    rows = []
    for v in done.values():
        bp = v["by_payer_history"]
        kp, nh = bp["known_payer"], bp["no_payer_history"]
        rows.append(
            [
                v["ledger"],
                f"{kp['n']:,}",
                f"{kp['auc']:.3f}" if kp.get("auc") is not None else "--",
                f"{nh['n']:,}",
                f"{nh['auc']:.3f}" if nh.get("auc") is not None else "--",
            ]
        )
    doc.table(
        ["Ledger", "Seen: invoices", "Seen: AUC", "New: invoices", "New: AUC"],
        rows,
        widths_cm=(5.0, 2.9, 2.6, 2.9, 2.6),
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 5
    ct = led.get("ct")
    if ct and not ct.get("evaluated"):
        doc.h1("5. Connecticut, and a rule that read the columns")
        check = ct.get("source_check", {})
        doc.p(
            f"The first run refused Connecticut for too little on one side of the split. That was true and "
            f"explained nothing. Its invoice date is its payment date on {ct['same_day_invoices']:,} of the "
            f"{ct['paid_invoices']:,} paid invoices the adapter keeps, so there is no lateness to rank. The extract was checked "
            f"against the publisher: on {when(check.get('checked', PL['generated']))} its own API was asked for "
            f"every line of the fiscal year the extract covers -- {check.get('lines', 0):,} -- whose invoice date "
            f"differs from its payment date, and the answer was {check.get('lines_whose_invoice_date_differs_from_the_payment_date', 0)}. "
            "The extract copied what was published."
            + (
                f" Of the {ct['extract_check']['invoices']:,} invoices extracted, "
                f"{ct['extract_check']['dates_differ']} carry two dates, and "
                + (
                    "every one of them is"
                    if ct["extract_check"]["of_which_paid_in_several_lines"]
                    == ct["extract_check"]["dates_differ"]
                    else f"{ct['extract_check']['of_which_paid_in_several_lines']} of them are"
                )
                + " an invoice paid in several lines on different days, which the extract's grouping gave the "
                "earliest line's date and the latest payment."
                if ct.get("extract_check")
                else ""
            )
        )
        doc.callout(
            "Phase A10 passed Connecticut on the rules Feasibility 02 used: both dates published per invoice, a "
            "payer on every row, an open licence, enough invoices. It meets every one on its columns, and "
            "fails on what is in them: the rules asked whether both dates are published, never whether they "
            "are two dates. A10's count of new ledgers that pass is two -- the ACT Government and Urbana -- "
            "not three. The study now asks every ledger first how often its two dates are one date, and a "
            "ledger that publishes no lateness is recorded with the share rather than evaluated. Connecticut's "
            "extract stays held and listed for the chat's training, where counts and totals over it are still "
            "right; a late rate over it reads the extract's grouping, not how Connecticut pays.",
            label="A correction to phase A10",
        )

    # ---------------------------------------------------------------- 6
    doc.h1(f"{6 if ct and not ct.get('evaluated') else 5}. What this does not answer")
    doc.bullets(
        [
            "Whether contacting an invoice changes when it is paid (S-7). Every number here is about ordering "
            "a list; none is about what a collector's call does. That is the one claim the project does not "
            "make, and the no-partner branch keeps it that way.",
            "How a commercial book behaves (F-6). Every ledger here is a public body paying its suppliers, on "
            "statutory or declared terms; none is a company collecting from its customers.",
            "What agreed terms would change, except on Los Angeles's two systems that publish them. Everywhere "
            "else lateness is measured against a declared 30 days, and that is a fact about the declaration "
            "as much as about the payer.",
            "Whether the edge is worth a collector's time on a given book. Costcase 01 puts the break-even "
            + (
                f"near {round(BREAK_EVEN, -2):,.0f} invoices a year"
                if BREAK_EVEN
                else "at a book's volume"
            )
            + "; the ledgers here run from a city's tens of thousands of invoices to a state's hundreds of "
            "thousands.",
        ]
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
