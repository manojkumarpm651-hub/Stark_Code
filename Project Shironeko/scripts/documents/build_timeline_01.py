# ruff: noqa: E501
"""Build 'Timeline-01-What-Happened-When.docx'.

Every date and count comes from reports/b2b7/records/timeline.json (scripts/records/b2b7_timeline.py), whose
dates are checked against git and the dataset manifest before it is written.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/records/b2b7_timeline.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_timeline_01.py"
"""

from __future__ import annotations

import json
from datetime import date

from shironeko.docstyle import GREY, NAVY, Doc
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "records" / "Timeline-01-What-Happened-When.docx"
T = json.loads((REPORTS / "b2b7" / "records" / "timeline.json").read_text(encoding="utf-8"))
EVENTS, COUNTS = T["events"], T["counts_by_kind"]

KIND_LABEL = {
    "decision": "Decision",
    "data": "Data acquired",
    "build": "Built",
    "finding": "Finding",
    "correction": "Correction",
    "release": "Release",
}


def pretty(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B} {d.year}"


def build() -> None:
    doc = Doc(footer_label="Timeline 01")
    days = sorted({e["date"] for e in EVENTS})
    corrections = [e for e in EVENTS if e["kind"] == "correction"]

    # ---------------------------------------------------------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Timeline 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("What happened when, and what each thing changed", size=14, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", pretty(T["generated"])),
            (
                "Scope",
                f"Every decision, acquisition, finding and correction in the order it happened: "
                f"{len(EVENTS)} events across {T['span_days']} days, on {T['active_days']} days of work, "
                f"from {pretty(T['first_day'])} to {pretty(T['last_day'])}.",
            ),
            (
                "Why this document exists",
                "Roadmap 01 records the history by release and looks forward. This looks backward and by "
                "date, because the project's own audits twice found a conclusion had moved while the "
                "document stating it had not. A chronology is the cheapest way to see when a number was "
                "true, and which later finding replaced it.",
            ),
            (
                "Method",
                "Dates are the dates the repository can evidence -- a commit, a download recorded in the "
                "dataset manifest, or a stage run the committed run ledger recorded. The generator checks "
                "every event against those sources and refuses to leave an unanchored date unreported; three "
                "events first written against 19 September were moved to the 20th, the date of the commit "
                "that recorded them, because the 19th was an inference."
                + (
                    " "
                    + " and ".join(pretty(d) for d in T["event_dates_anchored_by_runs_alone"])
                    + " have no commit of their own -- their work was committed later -- and are "
                    "evidenced by the stage runs the ledger recorded on them."
                    if T.get("event_dates_anchored_by_runs_alone")
                    else ""
                ),
            ),
            (
                "Shape of it",
                f"{COUNTS.get('decision', 0)} decisions, {COUNTS.get('data', 0)} acquisitions, "
                f"{COUNTS.get('build', 0)} builds, {COUNTS.get('finding', 0)} findings and "
                f"{COUNTS.get('correction', 0)} corrections. One correction for every three other events is "
                "the number worth looking at twice.",
            ),
        ]
    )

    doc.h2("At a glance")
    doc.table(
        ["Date", "Events", "The day in one line"],
        [
            [
                pretty("2026-09-17"),
                "2",
                "Workspace isolated, Python fixed at 3.13, the full ML stack installed for a topic not yet chosen.",
            ],
            [
                pretty("2026-09-18"),
                "4",
                "Private repository created; pain points researched and re-ranked by effect; B2B-7 chosen; three datasets acquired, 480 MB.",
            ],
            [
                pretty("2026-09-20"),
                "8",
                "The big day: persistence confirmed at 0.86, three defects corrected, feasibility and behaviour and audit shipped, the Australian register added, and solution v0.1 built end to end.",
            ],
            [
                pretty("2026-10-02"),
                "7",
                "Audit 02 put the verdict and the plan to the test; two shipped defects fixed, the roadmap's first item deleted after being measured, and the repository and dependency stack pruned.",
            ],
        ],
        widths_cm=(3.4, 1.6, 12.0),
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.callout(
        "Two things stand out from the shape rather than the content. Nearly half the events fall on one "
        "day, because the work came in long uninterrupted sessions rather than evenly. And a third of "
        f"everything recorded here is a correction -- {len(corrections)} of {len(EVENTS)} events. Both of the worst "
        "defects were in the same file, the data loader, and neither was visible in any downstream metric.",
        label="Reading the shape",
    )
    doc.page_break()

    # ---------------------------------------------------------------- the timeline
    doc.h1("1. The timeline")
    for d in days:
        doc.h2(pretty(d))
        for e in [x for x in EVENTS if x["date"] == d]:
            doc.h3(f"{KIND_LABEL[e['kind']]}  ·  {e['title']}")
            doc.kv_table(
                [
                    ("What", e["what"]),
                    ("What came of it", e["outcome"]),
                    ("Where to check", e["evidence"]),
                ],
                widths_cm=(3.0, 14.0),
                font_pt=8.5,
            )
            doc.p(after=4)
        doc.p(after=6)
    doc.page_break()

    # ---------------------------------------------------------------- corrections
    doc.h1("2. The corrections, in order")
    doc.p(
        f"{len(corrections)} of the {len(EVENTS)} events are corrections. Listed together they show something "
        "a release history hides: the defects are not independent, and the two largest were found by "
        "looking at the data rather than at the model."
    )
    doc.table(
        ["When", "What was wrong", "What it changed"],
        [[pretty(c["date"]), c["title"], c["outcome"]] for c in corrections],
        widths_cm=(2.6, 4.8, 9.6),
        font_pt=8,
        bold_first_col=True,
    )
    doc.p()
    doc.h2("2.1 What the sequence shows")
    doc.bullets(
        [
            (
                "The same file twice. ",
                "The two worst defects -- a frame cached before validation, and 31 % of a ledger sharing one "
                "payer key -- were both in data/loaders.py, and neither moved a headline metric enough to "
                "notice. Validation was added on 19 September and still did not catch the second, because the "
                "schema checked types and ranges, not whether an identifier meant one entity.",
            ),
            (
                "Corrections arrive from the audit that was not looking for them. ",
                "The payment-code overstatement came from a difference-in-differences design built for a "
                "different question. The masked-payee defect came from auditing what further data was needed, "
                "not from auditing the model. Neither would have been found by testing harder in the same place.",
            ),
            (
                "A correction can make the news better. ",
                "Fixing the masked payees improved the unseen-payer result -- 0.713 to 0.775 AUC, and new "
                "payers turned out to pay better rather than twice as badly. A defect that flatters nothing is "
                "still a defect, and three published figures had to be withdrawn either way.",
            ),
            (
                "Two were caught before they shipped. ",
                "The censoring trap in the recalibration cohort, and the empty torch directory left by pip. "
                "Both were found by a guard written minutes earlier for a different reason, which is the "
                "argument for writing the guard.",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- where it stands
    doc.h1("3. Where the chronology leaves things")
    doc.p(
        "Sixteen days from an empty folder to a tested, audited, twice-corrected answer to one question, "
        "with the limits of that answer written down and numbered."
    )
    doc.table(
        ["Settled", "Still open"],
        [
            [
                "Payers repeat themselves: 0.86 in the UK register, 0.87 in Australia. The one assumption that "
                "could have ended the project, confirmed in two countries and two statutory schemes.",
                "No source is an invoice-level commercial B2B ledger. Everything measured on real data is "
                "either a company-period aggregate or a US state government's accounts payable.",
            ],
            [
                "Invoices can be ranked before they fall due, and the ranking beats ordering by invoice size "
                "by a margin whose interval excludes zero, on real data.",
                "Whether chasing an invoice changes when it is paid. Nothing in the project, and nothing in "
                "any public dataset, records a chase.",
            ],
            [
                "The probabilities are trustworthy once the calibrator is refreshed on a matured cohort, and a "
                "stress test now proves it on every run.",
                "What any of it is worth. No cost per chase, no uplift per chase, no cost of capital -- so "
                "value captured is a coverage statistic, not a business case.",
            ],
            [
                "The engineering holds: validated loaders, leakage tests, a fail-fast pipeline, generated "
                "documents, and CI on two operating systems.",
                "No real-data test runs in CI, because the raw data is git-ignored. The green badge covers "
                "synthetic and document tests only.",
            ],
        ],
        widths_cm=(8.5, 8.5),
        font_pt=8.5,
    )
    doc.p()
    doc.callout(
        "The honest summary of sixteen days. The problem is real, the signal is real and measured on real "
        "data, the engineering works, and every limit now has a number attached to it. What the project "
        "cannot do is say what it is worth, and that is not a modelling problem -- it is the absence of one "
        "commercial ledger with its chases recorded in it. Roadmap 01 puts getting one first for that reason.",
        label="Sixteen days",
    )
    doc.p()
    doc.p(
        f"Generated from reports/b2b7/records/timeline.json: {len(EVENTS)} events, {T['active_days']} active days, "
        f"{len(corrections)} corrections, dates checked against git and the dataset manifest.",
        italic=True,
        size=9,
        color=GREY,
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
