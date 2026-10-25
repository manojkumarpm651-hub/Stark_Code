# ruff: noqa: E501
"""Build 'Record-01-Every-Material-in-Date-Order.docx'.

Everything the repository holds, compacted into the sequence of days on which it grew, with the
connectedness audit. Every figure is read from reports/b2b7/records/record.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/records/b2b7_record.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_record_01.py"
"""

from __future__ import annotations

import json
from pathlib import Path

from shironeko.docstyle import GREY, NAVY, Doc
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "records" / "Record-01-Every-Material-in-Date-Order.docx"
R = json.loads((REPORTS / "b2b7" / "records" / "record.json").read_text(encoding="utf-8"))
C = R["counts"]

# What each day was, in a few words. Read from the timeline so the two documents cannot disagree
# about what happened on a date.
T = json.loads((REPORTS / "b2b7" / "records" / "timeline.json").read_text(encoding="utf-8"))


def _events_on(day: str) -> str:
    titles = [e["title"] for e in T["events"] if e["date"] == day]
    if not titles:
        return "—"
    if len(titles) == 1:
        return titles[0]
    return f"{titles[0]} (+{len(titles) - 1} more)"


def build() -> None:
    doc = Doc(footer_label="Record 01")

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Record 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("Every material, in the order it appeared", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", "16 October 2026"),
            (
                "What this is",
                f"An inventory of all {C['tracked_materials']} tracked materials across "
                f"{C['folders']} folders, dated from git, classified, linked to whatever produces "
                "and consumes them, and compacted into the "
                f"{C['days_the_repository_grew']} days on which the repository actually grew.",
            ),
            (
                "Why it exists",
                R["why"],
            ),
            (
                "The audit",
                f"{C['checks'] - C['findings']} of {C['checks']} checks pass. Timeline 01 records "
                "what happened; this records what exists, and asks whether the materials still "
                "form a connected whole.",
            ),
            ("Span", f"{C['first_day']} to {C['last_day']}"),
            (
                "Tracked",
                f"{C['bytes_tracked'] / 1e6:.1f} MB. The {C['raw_bytes'] / 1e9:.2f} GB of raw data "
                "has never entered git and is verified by checksum instead.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/records/b2b7_record.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The sequence")
    doc.p(
        f"{C['days_the_repository_grew']} days of work between {C['first_day']} and "
        f"{C['last_day']}. Each row is the materials that first appeared that day, "
        "beside what the chronology says was happening -- read from timeline.json, so the two "
        "documents cannot disagree about a date."
    )
    doc.table(
        ["Date", "New", "Kinds", "What was happening"],
        [
            [
                s["date"],
                str(s["materials_added"]),
                ", ".join(f"{k} {v}" for k, v in list(s["by_kind"].items())[:4]),
                _events_on(s["date"]),
            ]
            for s in R["sequence"]
        ],
        widths_cm=(2.2, 1.2, 4.6, 8.6),
        font_pt=8,
    )
    doc.p()
    doc.p(
        "The shape worth noticing is that the material count stops growing while the correction "
        "count does not. Most of what arrived after the first week was a register, a predicate "
        "or a document rebuilt from one -- which is what a project looks like once it starts "
        "checking itself rather than extending itself.",
        size=9.5,
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. What is where")
    doc.table(
        ["Folder", "Files", "Size", "What it holds"],
        [
            [
                f["folder"].replace("Project Shironeko/", ""),
                str(f["tracked_files"]),
                f"{f['bytes'] / 1000:,.0f} KB" if f["bytes"] else "—",
                f["what_it_holds"] or "—",
            ]
            for f in R["folders"]
            if f["what_it_holds"]
        ],
        widths_cm=(4.0, 1.2, 1.6, 9.8),
        font_pt=7.5,
    )
    doc.p()
    doc.h2("2.1 Deliberately untracked")
    doc.bullets([(f"{k} — ", v) for k, v in R["untracked_by_design"].items()])

    # ---------------------------------------------------------------- 3
    doc.h1("3. The materials by kind")
    doc.table(
        ["Kind", "Count", "What it means"],
        [[k, str(v), _kind_note(k)] for k, v in C["by_kind"].items()],
        widths_cm=(4.0, 1.4, 11.2),
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. The audit")
    doc.p(
        "Eight checks on whether the materials still form a connected whole. None of these would "
        "fail a test suite: every file involved is individually valid, and the defect is in the "
        "edges between them."
    )
    doc.table(
        ["", "Check", "Verdict", "Detail"],
        [
            [
                c["ref"],
                c["what"],
                c["verdict"],
                (
                    f"{c['n_offenders']}: " + ", ".join(Path(o).name for o in c["offenders"][:4])
                    if c["verdict"] == "FINDING"
                    else (c["note"] or "—")
                ),
            ]
            for c in R["audit"]
        ],
        widths_cm=(1.0, 6.4, 1.8, 7.4),
        font_pt=8,
    )
    doc.p()
    findings = [c for c in R["audit"] if c["verdict"] == "FINDING"]
    if findings:
        for c in findings:
            doc.callout(
                f"{c['what']} — {c['n_offenders']} offenders. {c['note']}",
                label=f"{c['ref']}, open",
            )
    else:
        doc.callout(
            "Every check passes. Three of the eight were failing when this file was first run, "
            "and two of those three were defects in the checks rather than in the repository: a "
            "figure classified as a report has no generated date to state, and a test writing a "
            "temporary copy is not the producer of a tracked report. The third was real -- eight "
            "reports carried no generated date, including one written the day before -- and was "
            "fixed at the source rather than exempted.",
            label="All eight pass, and what it took",
        )

    # ---------------------------------------------------------------- 5
    doc.h1("5. The documents, in order")
    docs = [m for m in R["materials"] if m["kind"] == "document"]
    doc.table(
        ["First appeared", "Document", "Revisions"],
        [
            [m["first_seen"], Path(m["path"]).stem.replace("-", " "), str(m["commits"])]
            for m in docs
        ],
        widths_cm=(2.6, 11.0, 2.2),
        font_pt=8,
    )
    doc.p()
    doc.p(
        "The revision counts are the honest measure of how much this project rewrote itself. A "
        "document generated from JSON is rebuilt whenever a number under it moves, so a high "
        "count is a document whose evidence kept changing rather than a document that was badly "
        "written.",
        size=9.5,
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 6
    doc.h1("6. The reports, and what reads them")
    reports = [
        m
        for m in R["materials"]
        if m["kind"] == "report" and m["path"].endswith((".json", ".jsonl"))
    ]
    doc.table(
        ["Report", "First", "Generated", "Read by"],
        [
            [
                Path(m["path"]).name,
                m["first_seen"],
                m.get("generated") or "—",
                str(len(m.get("consumed_by", []))),
            ]
            for m in reports
        ],
        widths_cm=(4.4, 2.2, 2.4, 1.8),
        font_pt=7.5,
    )
    doc.p()
    doc.p(
        "Every report is read by something and written by exactly one thing, which is what A-1 "
        "and A-2 check. A report nothing reads is a measurement nobody acts on, and a report two "
        "things write is a race nobody noticed.",
        size=9.5,
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


def _kind_note(kind: str) -> str:
    return {
        "script": "one per report, plus the pipeline that runs them in dependency order",
        "report": "the JSON every document is built from; no number is typed into a document",
        "module": "the library the scripts and tests import",
        "test": "property tests, data contracts and the registers' own contracts",
        "document generator": "one per document, so a correction is a re-run rather than an edit",
        "document": "what a reader actually opens",
        "figure": "generated alongside the report that measures what it shows",
        "evidence": "checksums, profiles and licensed extracts: verification without redistribution",
        "environment": "layered requirements and a lockfile, pinned",
        "manifest": "what was acquired, when, from where, and its checksum",
        "prose": "hand-written README and notes",
        "fixture": "the committed real-data sample, so CI tests against real rows",
        "ci": "lint and both test suites, on two operating systems",
        "other": "packaging and configuration",
    }.get(kind, "—")


if __name__ == "__main__":
    build()
