# ruff: noqa: E501
"""Build 'OKSeries-01-Five-Years-of-Payment-Lateness.docx'.

Phase A7, step 16. The five-year Oklahoma series reported as the project's result rather than as
scaffolding for something else. Closure 01 found that after phase A2 the project held a
multi-year, invoice-level, real-data study it never needed a partner for, and kept presenting it
as evidence for a synthetic headline Audit 02 then found circular. This is that study, on its own
terms, with F-6 beside the numbers rather than under them.

Every figure is read from a register: drift.json for the series, results.json for the single
year, ranking.json for the ordering trade, transfer.json for the step 15 re-test, provenance.json
for what can still be re-obtained.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_drift.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_okseries_01.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "OKSeries-01-Five-Years-of-Payment-Lateness.docx"
B = REPORTS / "b2b7"
FIG = FIGURES / "b2b7"


def _load(name: str) -> dict:
    p = B / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


D = _load("drift.json")
RES = _load("results.json").get("ok", {})
RK = _load("ranking.json")
T = _load("transfer.json")
PV = _load("provenance.json")

YEARS = D["per_year"]
SPAN = D["span"]
DRIFT = D["drift"]
DECAY = D["decay_by_model_age_years"]
WD = D["what_decays"]


def figure(doc: Doc, name: str, caption: str, width_cm: float = 16.5) -> None:
    if not (FIG / name).exists():
        return
    doc.d.add_picture(str(FIG / name), width=Cm(width_cm))
    doc.d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.p(
        caption, italic=True, size=8.5, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=10
    )
    cap.paragraph_format.space_before = Pt(2)


def build() -> None:
    doc = Doc(footer_label="OKSeries 01")
    invoices = sum(y["invoices"] for y in YEARS)
    value = sum(y["value_total"] for y in YEARS)
    in_year = DECAY["auc"]["0"]["mean_auc"]
    a_year_on = DECAY["auc"]["1"]["mean_auc"]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("OKSeries 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("Five years of payment lateness, invoice by invoice", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", "18 October 2026"),
            (
                "What this is",
                f"The project's result, reported on its own terms. {SPAN['years']} fiscal years of a real "
                f"ledger -- {invoices:,} invoices worth USD {value / 1e9:,.1f} billion, paid by the State of "
                f"Oklahoma from FY{SPAN['first']} to FY{SPAN['last']} -- and what they show about how payment "
                "lateness behaves, how far ahead it can be predicted, and what decays.",
            ),
            (
                "The headline",
                f"Lateness is predictable from history at AUC {in_year:.3f} within a year and {a_year_on:.3f} a "
                "year later. What decays is the payer-side behaviour of the agencies, not the vendors' history, "
                "and the agencies themselves never change -- every agency identifier persists across every "
                "year boundary, so the decay is real behaviour and not a renamed key.",
            ),
            (
                "What it is not (F-6)",
                "A study of commercial B2B trade credit. The payer is a US state government on statutory terms, "
                "the file publishes no due date, the median invoice is under USD 300, and every file is a "
                "record of payments rather than an accounts-receivable ledger. Each of these is stated beside "
                "the number it qualifies below, not here alone.",
            ),
            (
                "Why it exists now",
                "Closure 01 found that this study was the largest of the eight claims that outlive the partner "
                "gate closing, and the only one with no document of its own. It had been presented as evidence "
                "for a synthetic headline that Audit 02 found circular.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_drift.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The ledger")
    doc.p(
        "One row per invoice, after the same cleaning the single-year study used: cancelled vouchers, "
        "missing dates, non-positive amounts and non-regular vouchers dropped, days-to-pay held to "
        "0-365, and a withheld payee name given its own key so that no history forms across unrelated "
        "payees."
    )
    doc.table(
        [
            "Fiscal year",
            "Invoices",
            "Payees",
            "Payee withheld",
            "Late > 45 d",
            "Late > 30 d",
            "Median days",
            "Median USD",
        ],
        [
            [
                f"FY{y['fiscal_year']}",
                f"{y['invoices']:,}",
                f"{y['payees']:,}",
                f"{y['withheld_payee_share']:.1%}",
                f"{y['late45_rate']:.3f}",
                f"{y['late30_rate']:.3f}",
                f"{y['days_median']:.0f}",
                f"{y['amt_median']:,.0f}",
            ]
            for y in YEARS
        ],
        widths_cm=(2.0, 2.2, 1.9, 2.2, 1.9, 1.9, 1.9, 1.9),
        font_pt=8,
    )
    doc.p()
    doc.callout(
        "Oklahoma publishes no due date, so lateness here is measured from the invoice date -- more "
        "than 45 days to pay, or more than 30 -- rather than as days past an agreed term. That is a "
        "fact about the payer and the terms together, not about the payer alone, and it is the single "
        "largest reason these figures do not transfer to a book with negotiated terms.",
        label="F-6, beside the numbers",
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. The base rate moves")
    doc.p(
        f"Gate G1 asked whether the base rate drifts year to year in real data. It does: the share paid "
        f"more than 45 days late ranges from {DRIFT['late45_min']:.3f} to {DRIFT['late45_max']:.3f}, a "
        f"range of {DRIFT['late45_range_pts']:.2f} points, with year-on-year moves of "
        + ", ".join(f"{x:+.2f}" for x in DRIFT["yoy_abs_change_pts"])
        + " points. It is not monotone, and the mean absolute move is "
        f"{DRIFT['mean_abs_yoy_pts']:.2f} points."
    )
    lb = D.get("layout_boundary", {})
    if lb:
        doc.callout(
            f"The largest move, {lb['change_at_boundary_pts']:+.1f} points, falls on the boundary between "
            f"{lb['between']}, where the state changed how it publishes the file -- a 29-column quarterly "
            "export before it, a 51-column annual one after. Every other year-on-year move is under "
            f"{lb['max_change_elsewhere_pts']:.2f} points. The real change and the publication change cannot "
            "be separated, so this one move is reported as both.",
            label="One move that may not be behaviour",
        )
    figure(
        doc,
        "drift1_base_rate_decay_turnover.png",
        "Base rate by year, AUC by model age, and payee turnover. Generated by b2b7_drift.py from the series.",
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. How far ahead it can be predicted")
    doc.p(
        "A model trained on one fiscal year, scored on every year. The diagonal is the in-year figure "
        "every earlier result in this project quoted; everything off it is a model the age a deployed "
        "one would actually be for most of its life."
    )
    years = [str(y["fiscal_year"]) for y in YEARS]
    doc.table(
        ["Trained on", *[f"FY{y}" for y in years]],
        [[f"FY{row['trained_on']}", *[f"{row[y]:.3f}" for y in years]] for row in D["auc_matrix"]],
        widths_cm=(2.4, *(2.6 for _ in years)),
        font_pt=8.5,
    )
    doc.p()
    doc.table(
        ["Model age", "Year pairs", "Mean AUC", "Top-decile over-statement"],
        [
            [
                f"{age} year{'s' if age != '1' else ''}" if age != "0" else "same year",
                str(DECAY["auc"][age]["n"]),
                f"{DECAY['auc'][age]['mean_auc']:.3f}",
                f"{DECAY['top_decile_gap'][age]['mean_gap']:+.3f}",
            ]
            for age in sorted(DECAY["auc"], key=int)
        ],
        widths_cm=(3.4, 2.8, 3.0, 7.4),
        font_pt=9,
    )
    doc.p()
    rec = D.get("recommendations", {})
    doc.p(
        f"Most of the loss happens in the first year and then stops: {in_year:.3f} in-year, {a_year_on:.3f} "
        "a year on, and roughly flat after that. That shape is what sets the retraining interval at one "
        "year -- "
        + rec.get("retrain_basis", "")
        + " -- and the calibration finding beside it: "
        + rec.get("calibration_basis", "")
        + "."
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. What decays, and what does not")
    doc.p(
        "The decay is not uniform across the features, and the decomposition is the finding that "
        "explains the series rather than reporting it. The same model is fitted on four feature sets "
        "and scored in-year and a year later."
    )
    fs = WD["by_feature_set"]
    labels = {
        "exogenous_only": "invoice and calendar features only",
        "exogenous_plus_agency": "plus agency (payer) history",
        "exogenous_plus_payee": "plus payee (vendor) history",
        "everything": "everything",
    }
    doc.table(
        ["Feature set", "In-year AUC", "A year later", "Lost"],
        [
            [
                labels.get(k, k),
                f"{v['in_year_auc']:.3f}",
                f"{v['one_year_later_auc']:.3f}",
                f"{v['auc_lost']:.3f}",
            ]
            for k, v in fs.items()
        ],
        widths_cm=(7.0, 3.0, 3.0, 2.6),
        font_pt=9,
    )
    doc.p()
    ov = WD["identifier_overlap_between_adjacent_years"]
    doc.p(
        f"Agency history loses {fs['exogenous_plus_agency']['auc_lost']:.3f} of AUC in a year; payee history "
        f"loses {fs['exogenous_plus_payee']['auc_lost']:.3f}. And it is not that the agencies turn over: "
        f"{min(ov['agency'].values()):.0%} of agency identifiers persist across every year boundary, against "
        f"{min(ov['payee'].values()):.0%} to {max(ov['payee'].values()):.0%} of payees. The same agencies "
        "behave differently from one year to the next. "
        + WD["reading"].split(". ", 1)[0][0].upper()
        + WD["reading"].split(". ", 1)[0][1:]
        + "."
    )
    doc.callout(
        "This is the project's premise holding in the form that matters. Payer behaviour persists -- "
        "the registers showed it at company level, and here the vendors' own payment histories carry "
        "nearly all their predictive value a year on. What does not persist is the paying agency's "
        "year-specific behaviour, which is a property of a public body's budget cycle and staffing "
        "and has no obvious analogue in a commercial book. That last clause is an inference, not a "
        "measurement: F-6 is exactly the gap that would test it.",
        label="What it supports, and where it stops",
    )

    # ---------------------------------------------------------------- 5
    doc.h1("5. The ranking trade")
    tr = RK.get("trade", {})
    bo = tr.get("by_ordering", {})
    if bo:
        doc.p(
            "Phase A6 found that two orderings of the work list trade against each other rather than one "
            f"dominating. Measured {tr.get('condition', '')}, at {tr.get('depth', 0.2):.0%} of the list:"
        )
        doc.table(
            ["Ordering", "Late value reached", "Late invoices found", "Precision"],
            [
                [
                    k.replace("_", " "),
                    f"{v['capture']:.3f}",
                    f"{v['recall']:.3f}",
                    f"{v['precision']:.3f}",
                ]
                for k, v in bo.items()
            ],
            widths_cm=(5.0, 3.8, 3.8, 3.4),
            font_pt=9,
        )
        doc.p()
        doc.p(RK.get("the_trade_in_one_line", ""), size=9.5, italic=True, color=GREY)

    # ---------------------------------------------------------------- 6
    doc.h1("6. What these files are, and the selection that comes with it")
    doc.p(
        "Every file in the series is a record of payments made in a fiscal year, not a ledger of "
        "invoices issued in it. That difference is invisible in the row counts and decisive for any "
        "analysis that splits by invoice date, because which invoices a payment file contains depends "
        "on when they were paid."
    )
    a = T.get("designs", {}).get("A", {})
    if a:
        doc.p(
            f"An invoice issued well before a fiscal year appears in that year's payment file only if it "
            f"was paid late enough to fall inside it. In the FY2019 file, {a.get('head_rows_in_training', 0):,} "
            f"of the training invoices were issued before the first payment in the file, at a late rate of "
            f"{a.get('head_late_rate_in_training', 0):.3f}. At the other end, invoices issued in the last "
            "months appear only if they were paid quickly, so the most recent month in the file carries a "
            "late rate of zero. Both ends are artefacts of when the file was cut."
        )
    doc.callout(
        "The comparisons in sections 3 and 4 are not affected, because they split by file: each fiscal "
        "year carries the same selection at each end, so a model trained on one file and scored on "
        "another compares like with like. What is affected is anything that splits a single file by "
        "invoice date -- which is what the generic ledger evaluator did on 15 October, and is what "
        "step 15 re-tested.",
        label="Why the drift study stands and the 15 October finding did not",
    )

    # ---------------------------------------------------------------- 7
    doc.h1("7. The 15 October finding, re-tested")
    v = T.get("verdict", {})
    if v:
        doc.p(v.get("summary", ""))
        doc.bullets(v.get("lines", []))
        sp = T.get("spread", {})
        c = T.get("designs", {}).get("C", [])
        if c:
            doc.table(
                ["Year pair", "Published", "Transferable", "Gap"],
                [
                    [
                        x["year_pair"],
                        f"{x['results']['published']['auc']:.3f}",
                        f"{x['results']['transferable']['auc']:.3f}",
                        f"{x['gap']:+.3f}",
                    ]
                    for x in c
                ],
                widths_cm=(4.0, 3.6, 3.6, 3.0),
                font_pt=9,
            )
            doc.p()
            doc.p(
                f"Across {sp.get('clean_year_pairs')} clean year pairs the gap runs from {sp.get('gap_min'):+.3f} "
                f"to {sp.get('gap_max'):+.3f}. Reported as a spread, because one number is what went wrong last time.",
                size=9.5,
            )
    else:
        doc.p("The re-test has not been run. See step 15.", italic=True, color=GREY)

    # ---------------------------------------------------------------- 8
    doc.h1("8. What can still be checked")
    # Read, not asserted. The first draft of this section said the Oklahoma files "can be fetched
    # again", and the register says otherwise for one year in five: the four FY2019 quarterly files
    # resolve to a landing page rather than to the file. Checking cost one query; not checking would
    # have put a false sentence about reproducibility into the document whose whole claim is that a
    # reader can reproduce it.
    ok_rows = [x for x in PV.get("rows", []) if x.get("dataset", "").startswith("us_ap")]
    by_state: dict[str, list[str]] = {}
    for x in ok_rows:
        by_state.setdefault(x["state"], []).append(x["file"])
    doc.p(
        "This is the version of the project a reader can check, and how far that is true is recorded "
        "per file rather than assumed. Of the Oklahoma files the series was built from:"
    )
    doc.table(
        ["State", "Files", "Which"],
        [[s, str(len(f)), ", ".join(sorted(f))] for s, f in sorted(by_state.items())],
        widths_cm=(3.4, 1.4, 11.8),
        font_pt=8,
    )
    doc.p()
    meaning = PV.get("states_meaning", {})
    for s in sorted(by_state):
        if s in meaning:
            doc.p(f"{s}: {meaning[s]}", size=9, color=GREY)
    landing = by_state.get("landing page only", [])
    if landing:
        doc.callout(
            f"{len(landing)} of {len(ok_rows)} files -- the FY2019 quarterly exports, which are one year in "
            "five of the series and the whole of the single-year study every earlier result rests on -- "
            "resolve to the publisher's landing page rather than to the file. They are held here and "
            "verified by checksum, and a reader can still obtain them through the portal by hand, but "
            "not by the URL recorded at acquisition. The other four years are directly retrievable.",
            label="One year in five is reproducible only by hand",
        )
    lost = [
        f.get("dataset") for f in PV.get("retention", {}).get("files_that_cannot_be_refetched", [])
    ]
    if lost:
        doc.p(
            f"The files that cannot be re-obtained at all are {', '.join(lost)} -- the UK and Australian "
            "registers, which carry the company-level persistence correlations. Nothing in sections 1 to 5 "
            "depends on them.",
            size=9.5,
            italic=True,
            color=GREY,
        )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
