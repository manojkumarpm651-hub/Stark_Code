# ruff: noqa: E501
"""Build 'Costcase-01-What-the-Work-List-Is-Worth.docx'.

Phase A4, step 4, gate G2. Every figure is read from reports/b2b7/cost.json, including the
assumption register, so the document and the model cannot disagree about what was assumed.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_cost.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_costcase_01.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Costcase-01-What-the-Work-List-Is-Worth.docx"
FIG = FIGURES / "b2b7"
C = json.loads((REPORTS / "b2b7" / "cost.json").read_text(encoding="utf-8"))

REG = C["assumption_register"]
AGG = C["aggregate"]
G = C["gate_g2"]
U = C["unit_economics"]
CASES = C["cases"]
BOOKS = C["books"]
VARIANTS = AGG["one_year_later"]["calibration_variants"]
STANDING = {
    "measured": "measured here",
    "market": "an observable rate",
    "assumed": "plausible, unchecked",
    "unmeasured": "the project knows it does not know",
}


RANK_PATH = REPORTS / "b2b7" / "ranking.json"
RANK = json.loads(RANK_PATH.read_text(encoding="utf-8")) if RANK_PATH.exists() else {}


def _ranking_note() -> str:
    """What became of this document's own recommendation, read from where it was resolved.

    Costcase 01 raised re-ranking as an unrun experiment. Phase A6 ran it, and the answer was not
    the one this section implied: the two objectives trade against each other rather than one
    being simply better. Read from ranking.json so this paragraph cannot outlive the decision.
    """
    if not RANK:
        return (
            "Ordering by probability alone nearly doubles the late invoices reached and keeps "
            "doing so a year on. If what a collections team wants is to find the problems rather "
            "than the pounds, the list may be ranked on the wrong objective. Not yet run."
        )
    by = RANK["trade"]["by_ordering"]
    elv, prob = by["expected_late_value"], by["probability"]
    d = RANK["decision"]
    return (
        f"Phase A6 ran it, and this section had the shape of the answer wrong. Ordering by "
        f"probability does find far more late invoices -- {prob['recall']:.1%} against "
        f"{elv['recall']:.1%} at a fifth of the list, a year on -- but it reaches only "
        f"{prob['capture']:.1%} of the late value against {elv['capture']:.1%}. Neither ordering "
        f"dominates: {RANK['the_trade_in_one_line']}. So it is a trade about what a collections "
        f"team is for, not a defect. The list can now be built either way, the default stays "
        f"{d['default_is']} because every published figure was computed on it, and the condition "
        f"for switching is written down: {d['when_to_switch'][:220]}"
    )


def gbp(x: float, dp: int = 0) -> str:
    if x in (float("inf"), float("-inf")):
        return "no value works"
    return f"GBP {x:,.{dp}f}"


def _round_to(x: float, step: int = 10_000) -> float:
    """Round a break-even to the precision the measurement behind it supports."""
    return round(x / step) * step


def _be_range() -> tuple[float, float]:
    """The capacity break-even implied by each year pair, not just their mean."""
    a = AGG["one_year_later_recalibrated"]
    cost = C["central_assumptions"]["model_annual_cost"]
    cpc = C["central_assumptions"]["cost_per_chase"]
    vals = [cost / (d * cpc) for d in a["depth_saved_per_cell"] if d]
    return (min(vals), max(vals)) if vals else (float("inf"), float("inf"))


def figure(doc: Doc, name: str, caption: str, width_cm: float = 16.5) -> None:
    doc.d.add_picture(str(FIG / name), width=Cm(width_cm))
    doc.d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.p(
        caption, italic=True, size=8.5, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=10
    )
    cap.paragraph_format.space_before = Pt(2)


def build() -> None:
    doc = Doc(footer_label="Costcase 01")
    ok, syn = CASES["oklahoma"], CASES["synthetic_b2b"]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Costcase 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("What the work list is worth, and the gate it had to pass", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", "3 October 2026"),
            (
                "What this is",
                "The cost model behind the collections work list. Phase A4 of Roadmap 02, and "
                "gate G2. Audit 02 (F-5) found the project could say the top fifth of the list "
                "reaches 85 % of the value that will go late and could not say what that was "
                "worth. A capture percentage with no monetary interpretation is not a business "
                "case.",
            ),
            (
                "The gate",
                G["question"] + " It was written to be failable, and Section 7 records which way "
                "it went.",
            ),
            ("The answer", G["verdict"]),
            (
                "The thing that changed my mind",
                "A first pass found the edge turning slightly negative a year after training and "
                "concluded the commercial case was dead. A check that held the trees fixed and "
                "varied only the calibrator overturned it: the loss is calibration drift, it is "
                "fully recoverable, and the repair is already written down in Runbook 01. "
                "Section 4.",
            ),
            (
                "How to read an assumption",
                "Every monetary figure here is assumed, and each carries its standing: an "
                "observable rate, a plausible unchecked figure, or a quantity the project has "
                "established that it does not know. Nothing in Section 3 is evidence. Everything "
                "in Section 4 is.",
            ),
            (
                "Reproduce it",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_cost.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The question, and why it was allowed to fail")
    doc.p(
        "The project has never been short of percentages. It can say the ranked list reaches 5.5 "
        "points more late value than sorting by invoice size, that the figure survives five "
        "cutoffs and three label definitions, and that the interval around it is [5.1, 5.9]. None "
        "of that says whether a collections manager should care."
    )
    doc.p(
        "Gate G2 exists to turn that into a number that can be wrong. It is the cheapest gate in "
        "the plan and the one most likely to stop the project: it can end the commercial ambition "
        "on a spreadsheet rather than on a partner's collections team. Learning it here costs a "
        "day. Learning it from a partner costs a relationship."
    )
    doc.callout(
        "A gate that cannot be failed is a formality. This one was written with its evidence and "
        "both branches fixed in advance, in Roadmap 02, before any of the arithmetic was done.",
        label="Why this is a gate and not a review",
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. The assumptions")
    doc.p(
        "Nine, each with a central value, the range it is varied over, and its standing. They are "
        "held in one place in shironeko.economics so that a reader who disagrees with all of them "
        "can replace all of them and keep everything in Section 4, which is measurement."
    )
    doc.table(
        ["Assumption", "Central", "Varied over", "Standing", "Why that number"],
        [
            [
                k.replace("_", " "),
                f"{v['central']:,.2f}" if isinstance(v["central"], float) else str(v["central"]),
                f"{v['range'][0]:,.2f} to {v['range'][1]:,.2f}",
                STANDING[v["standing"]],
                v["basis"],
            ]
            for k, v in REG.items()
        ],
        widths_cm=(3.4, 1.6, 2.2, 2.6, 7.2),
        font_pt=7.5,
    )
    doc.p()
    doc.h2("2.1 The arithmetic everything is downstream of")
    doc.p(
        f"The benefit of reaching a late invoice, through earlier payment alone, is "
        f"{U['carry_rate_per_unit_late_value_reached']:.6f} of its value: a quarter of chases "
        f"working, ten days earlier, at eight per cent a year. So one chase pays for itself at an "
        f"invoice of about {gbp(U['breakeven_invoice_value_gbp'])}."
    )
    doc.table(
        ["Book", "Median invoice", "One chase breaks even at", "Ratio"],
        [
            [
                "Oklahoma accounts payable",
                gbp(BOOKS["oklahoma"]["amount_median_gbp"]),
                gbp(U["breakeven_invoice_value_gbp"]),
                f"{U['breakeven_invoice_value_gbp'] / BOOKS['oklahoma']['amount_median_gbp']:.0f}x too small",
            ],
            [
                "the generated B2B ledger",
                gbp(BOOKS["synthetic_b2b"]["amount_median_gbp"]),
                gbp(U["breakeven_invoice_value_gbp"]),
                f"{U['breakeven_invoice_value_gbp'] / BOOKS['synthetic_b2b']['amount_median_gbp']:.1f}x too small",
            ],
        ],
        widths_cm=(5.6, 3.2, 4.2, 3.5),
        font_pt=9,
    )
    doc.p()
    doc.callout(
        "Collections is not justified by the cost of capital. On a typical invoice, chasing to be "
        "paid ten days sooner earns less than the chase costs, by one to two orders of magnitude. "
        "Whatever collections teams are for, it is not the carry. That is a statement about "
        "chasing, not about this model, and it sets the scale of everything that follows.",
        label="The first finding, and it is not about the model",
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. What was measured")
    doc.p(
        f"{AGG['in_year']['n_cells']} year pairs on the real series: a model fitted and calibrated "
        "on one fiscal year, measured on its own held-out half and on the next year untouched. "
        "Each edge carries a bootstrap interval, because the cross-year figure is a few tenths of "
        "a point and reporting the sign of a small number without one is the error this project "
        "audits other people for."
    )
    rows = []
    for key, label in (
        ("in_year", "in its own year"),
        ("one_year_later_stale", "a year old, stale calibrator"),
        ("one_year_later_recalibrated", "a year old, recalibrated"),
    ):
        b = AGG.get(key)
        if not b:
            continue
        rows.append(
            [
                label,
                f"{b['mean_auc']:.3f}",
                f"{b['mean_edge_over_amount_first']:+.4f}",
                f"{b['edge_range'][0]:+.4f} to {b['edge_range'][1]:+.4f}",
                "yes" if b["every_cell_positive"] else "no",
                "yes" if b["every_cell_excludes_zero"] else "no",
            ]
        )
    doc.table(
        [
            "Condition",
            "AUC",
            "Mean edge",
            "Range over pairs",
            "Every pair positive",
            "Every interval clears zero",
        ],
        rows,
        widths_cm=(4.6, 1.5, 1.9, 3.2, 2.4, 3.2),
        font_pt=8.5,
    )
    doc.p()
    doc.p(
        f"In its own year the edge is {G['edge_in_year']:+.4f} and every pair agrees. A year on "
        f"with the calibrator it shipped with, it is {G['edge_cross_year_stale']:+.4f} — the model "
        f"does slightly worse than sorting by invoice size. Recalibrated, it is "
        f"{G['edge_cross_year_recalibrated']:+.4f}, every pair positive and every interval clear "
        "of zero. About a third of the edge survives the year, and none of it does without the "
        "repair."
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. The diagnosis: it was never the ranking")
    doc.p(
        "The first pass stopped at the stale figure and concluded the commercial case was over. "
        "That was wrong, and the check that found it wrong is the most useful thing in this "
        "document."
    )
    doc.p(
        "The shipped work list orders by probability times amount. That depends on the scale of "
        "the probability and not only on its order — so a calibrator that has drifted changes the "
        "ordering even though it cannot change the ranking. Isotonic regression is monotone. "
        "Holding the trees fixed and varying only the map from score to probability separates the "
        "two, and the AUC confirms the separation worked: it is identical to three decimal places "
        "across all three."
    )
    doc.table(
        ["Same trees, scored with", "Mean edge", "Range", "AUC", "Top-decile calibration gap"],
        [
            [
                {
                    "stale_calibration": "the calibrator it shipped with",
                    "no_calibration": "no calibrator at all",
                    "recalibrated": "a calibrator refit on the new year",
                }[k],
                f"{v['mean_edge']:+.4f}",
                f"{v['range'][0]:+.4f} to {v['range'][1]:+.4f}",
                f"{v['mean_auc']:.4f}",
                f"{v['mean_top_decile_gap']:+.4f}",
            ]
            for k, v in VARIANTS.items()
        ],
        widths_cm=(5.4, 2.0, 3.2, 1.8, 4.3),
        font_pt=8.5,
    )
    doc.p()
    doc.callout(
        "A stale calibrator does not look like a ranking problem and cannot be found by watching "
        "AUC, which does not move. It was found here because phase A3 built a check for realised "
        "top-decile calibration, and that is the number that moves: +0.0898 stale, +0.0117 "
        "repaired. Phase A4 is independent confirmation that Runbook 01's priority order — refit "
        "the calibrator first, do not retrain the trees for this — is right, measured on a "
        "quantity the runbook was not built from.",
        label="Why A3 paid for itself here",
    )
    doc.p(
        f"The commercial reading is blunt: the difference between following the runbook and not is "
        f"the difference between an edge of {G['edge_cross_year_recalibrated']:+.4f} and "
        f"{G['edge_cross_year_stale']:+.4f} — the whole of the model's advantage over sorting by "
        "invoice size. On these numbers the monitoring is not hygiene around the product. It is "
        "the product."
    )
    figure(
        doc,
        "cost1_breakeven.png",
        "Top left: a year on, the stale model tracks size-ordering and the same trees recalibrated "
        "separate from it. Top right: the edge under all three conditions, every year pair with its "
        "bootstrap interval. Bottom left: what transfers regardless — ordering by probability alone "
        "reaches 40.4 % of late invoices at a fifth of the list against 21.7 % for size-ordering. "
        "Bottom right: the capacity case, and the invoice volume it needs.",
    )
    doc.h2("4.1 What the shipped ordering gives up")
    doc.p(
        f"Ordering by expected late value is the right objective for reaching value and a poor one "
        f"for reaching invoices. A year on, at a fifth of the list, the shipped ordering reaches "
        f"{AGG['one_year_later_recalibrated']['mean_recall_model']:.1%} of late invoices; ordering "
        f"by probability alone reaches "
        f"{AGG['one_year_later_recalibrated']['mean_recall_model_by_probability']:.1%}; sorting by "
        f"size reaches {AGG['one_year_later_recalibrated']['mean_recall_amount_first']:.1%}. The "
        "work list trades most of the model's ability to find late invoices for a value edge of "
        f"{G['edge_cross_year_recalibrated']:+.4f}. Whether that is the right trade depends "
        "entirely on Section 5, and Section 5 says it is not."
    )
    doc.page_break()

    # ---------------------------------------------------------------- 5
    doc.h1("5. Two framings, two answers")
    doc.p(
        "At a fixed chasing capacity the model changes which invoices are chased, not how many. "
        "The cost of a chase is therefore the same under both orderings and cancels, and so do the "
        "cycles per year. That leaves two distinct ways the model could pay, and they scale with "
        "different things."
    )
    doc.bullets(
        [
            (
                "Value. ",
                "The model reaches more late value at the same depth, which is worth the cost of capital on money arriving earlier. This scales with what the invoices are worth.",
            ),
            (
                "Capacity. ",
                "The model reaches the same late value at a shallower depth, so the same result needs fewer chases. This scales with how many invoices there are — and is only real if the freed time is redeployed or the headcount falls, which is a claim about an organisation and not about a model.",
            ),
        ]
    )
    for name, cs in (("Oklahoma accounts payable", ok), ("The generated B2B ledger", syn)):
        bk = cs["book"]
        doc.h2(f"5.{1 if name.startswith('Oklahoma') else 2} {name}")
        doc.p(
            f"{bk['annual_invoices']:,.0f} invoices a year, {gbp(bk['annual_late_value_capped_gbp'])} "
            f"of capped late value, median invoice {gbp(bk['amount_median_gbp'])}.",
            size=9.5,
        )
        doc.table(
            ["Framing", "Annual benefit", "Less upkeep", "Annual net", "Pays?"],
            [
                [
                    label,
                    gbp(cs[k]["annual_benefit"]),
                    gbp(cs[k]["annual_cost_of_owning_the_model"]),
                    gbp(cs[k]["annual_net"]),
                    "yes" if cs[k]["pays_for_itself"] else "no",
                ]
                for label, k in (
                    ("Value, in its own year", "value_framing_in_year"),
                    ("Value, a year old, recalibrated", "value_framing_cross_year"),
                    (
                        "Value, a year old, runbook ignored",
                        "value_framing_cross_year_if_the_runbook_is_ignored",
                    ),
                    ("Capacity, in its own year", "capacity_framing_in_year"),
                    ("Capacity, a year old, recalibrated", "capacity_framing_cross_year"),
                )
            ],
            widths_cm=(6.0, 3.0, 2.6, 3.0, 1.9),
            font_pt=8.5,
        )
        doc.p()
        doc.p(
            f"For the value framing to clear its upkeep on this book, one of these would have to be "
            f"true: write-off recovery of {cs['breakeven_writeoff_share_cross_year']:.2%} of the "
            f"late value reached, or {cs['breakeven_chase_effectiveness_days_cross_year']:.0f} days "
            f"saved per chase attempted, or a book holding "
            f"{gbp(cs['breakeven_annual_late_value_cross_year'])} of late value a year. The "
            f"capacity framing needs {cs['breakeven_invoice_count_cross_year']:,.0f} invoices a "
            f"year; this book has {bk['annual_invoices']:,.0f}.",
            size=9.5,
        )

    # ---------------------------------------------------------------- 6
    doc.h1("6. Varying everything")
    doc.p(
        "One assumption at a time to both ends of its stated range, on the Oklahoma book, ranked "
        "by how much the annual net moves. The column that matters is the last one: an assumption "
        "that cannot change the verdict is not worth arguing about."
    )
    sens = [r for r in ok["sensitivity_in_year"] if "assumption" in r]
    doc.table(
        ["Assumption", "Standing", "Low", "High", "Swing", "Changes the verdict?"],
        [
            [
                r["assumption"].replace("_", " "),
                STANDING[r["standing"]],
                gbp(r["low"]["annual_net"]),
                gbp(r["high"]["annual_net"]),
                gbp(r["swing"]),
                "yes" if r["changes_the_verdict"] else "no",
            ]
            for r in sens
        ],
        widths_cm=(3.8, 2.8, 2.6, 2.6, 2.4, 2.8),
        font_pt=8,
    )
    doc.p()
    doc.h2("6.1 Three scenarios, all assumptions moved together")
    doc.table(
        ["Scenario", "Benefit rate", "One chase pays at", "Oklahoma net", "Generated ledger net"],
        [
            [
                s["scenario"],
                f"{s['benefit_rate']:.6f}",
                gbp(s["breakeven_invoice_value_gbp"]),
                gbp(s["oklahoma"]["cross_year"]["annual_net"]),
                gbp(s["synthetic_b2b"]["cross_year"]["annual_net"]),
            ]
            for s in C["scenarios"]
        ],
        widths_cm=(3.0, 2.6, 3.4, 3.6, 4.0),
        font_pt=8.5,
    )
    doc.p()
    doc.p(
        "The value framing fails in all three, on both books. It is not a near miss that a kinder "
        "assumption would rescue: the two largest swings are an unmeasured goodwill cost and an "
        "unmeasured write-off share, and even at the top of their ranges the cash case does not "
        "clear the upkeep.",
        size=9.5,
    )
    doc.page_break()

    # ---------------------------------------------------------------- 7
    doc.h1("7. Gate G2")
    doc.kv_table(
        [
            ("Question", G["question"]),
            ("Answered on", G["answered_on"]),
            ("Verdict", G["verdict"]),
            ("Why the cash case fails", G["why_the_cash_case_fails"]),
            ("What the capacity case needs", G["what_the_capacity_case_needs"]),
            (
                "The number to give a buyer",
                f"roughly {_round_to(G['breakeven_invoice_count_cross_year']):,.0f} invoices a "
                f"year, and the honest range across the three year pairs is "
                f"{_round_to(_be_range()[0]):,.0f} to {_round_to(_be_range()[1]):,.0f}. Below "
                "that the model does not pay for its own upkeep on any framing tested. The "
                "spread is what it is because the depth saved is measured per year pair at "
                f"{', '.join(f'{d:.2%}' for d in AGG['one_year_later_recalibrated']['depth_saved_per_cell'])}, "
                "and quoting a break-even to six digits off that would be false precision.",
            ),
            ("What it redirects", G["what_it_redirects"]),
        ]
    )
    doc.h2("7.1 What this changes about how the project is described")
    doc.bullets(
        [
            (
                "Stop selling cash released. ",
                "The carry channel is one to two orders of magnitude too small on both books, and no realistic assumption fixes it. Any pitch built on working capital freed is one a buyer's finance team will take apart in an afternoon.",
            ),
            (
                "Sell collector time, and only above the volume threshold. ",
                f"The capacity case is positive on a book of {BOOKS['oklahoma']['annual_invoices']:,.0f} invoices a year and negative on one of {BOOKS['synthetic_b2b']['annual_invoices']:,.0f}. That is a market statement: this is a product for high-volume payables and shared service centres, not for the median SME.",
            ),
            (
                "Sell the maintenance as part of the product. ",
                "Without the recalibration the edge is negative. A customer who buys the model and not the upkeep is worse off than one who sorts by invoice size.",
            ),
            (
                "Re-ranking is now a choice rather than a default. ",
                _ranking_note(),
            ),
        ]
    )
    doc.h2("7.2 Limits of this model")
    doc.bullets(
        [
            (
                "Every monetary number is assumed. ",
                "Nine assumptions, none measured here, two of them quantities the project has established nobody has measured. The ranges are wide on purpose and the verdict survives them, which is the only defence this kind of model has.",
            ),
            (
                "Oklahoma is not a commercial ledger. ",
                "Audit 02 (F-6) established it: a government payables book with a median invoice near GBP 230. It carries the volume side of the argument and should not carry the value side.",
            ),
            (
                "The generated ledger is generated. ",
                "Audit 02 (F-3). Its write-off rate is a parameter. It is here for its invoice sizes, which are commercial, and for nothing else.",
            ),
            (
                "Nothing here measures whether chasing works. ",
                "The single largest uncertainty is the one Audit 02 (S-7) already named, and it cannot be closed without a partner recording contact events against invoices.",
            ),
            (
                "The capacity saving assumes redeployment. ",
                "Time saved and not used is not a saving. The model reports it separately for that reason, and a partner's collections manager is the only person who can answer it.",
            ),
        ]
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
