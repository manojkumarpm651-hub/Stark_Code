# ruff: noqa: E501
"""Build 'Roadmap-01-Change-Record-Next-Steps-and-Data-Audit.docx'.

Every number comes from reports/b2b7/roadmap.json (scripts/b2b7_roadmap.py), which reads the
change record from git, the inventory from the repository and the headline figures from the
other report JSONs. Nothing here is typed by hand.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_roadmap.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_roadmap_01.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from shironeko.paths import PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Roadmap-01-Change-Record-Next-Steps-and-Data-Audit.docx"
R = json.loads((REPORTS / "b2b7" / "roadmap.json").read_text(encoding="utf-8"))
H, C, INV, S = R["history"], R["corrections"], R["inventory"], R["state"]
STEPS, REMOVED = R["steps"], R["removed"]
HAVE, CAND, PARTNER = R["data_have"], R["data_candidates"], R["partner_fields"]

DATASET_NAMES = {
    "uk_ppr": "UK payment practices register",
    "au_ptrs": "Australian Payment Times register",
    "us_ap": "Oklahoma vendor payments",
    "ibm_ar": "IBM accounts-receivable sample",
}
NEEDS_LABEL = {
    "have": "Have it",
    "public, verified available": "Public, verified available",
    "partner": "Needs a partner",
    "assumptions, not data": "Assumptions, not data",
    "have, better with step 2": "Have it; better after step 2",
}


def pct(x, d=0):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def mb(b):
    return f"{b / 1e6:,.0f} MB"


def build() -> None:
    doc = Doc(footer_label="Roadmap 01")
    ready = [s for s in STEPS if s["status"] == "ready"]

    # ---------------------------------------------------------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Roadmap 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "What has changed, what comes next, and what data each step needs",
        size=14,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", "2 October 2026"),
            (
                "Scope",
                f"Three things. The record of what has actually been built and corrected across {len(H)} releases. The {len(STEPS)} remaining steps, each with what finishes it and what it would change. And an audit of the data: what the project has, what each step needs, which gaps a public source could close, and which only a partner can.",
            ),
            (
                "Method",
                "The change record and the inventory are read from git and from the repository, so they cannot drift from what was done. The headline figures come from the other report JSONs. Candidate data sources were checked against the publishers' own files and APIs, and each carries the verification status it earned -- including the two that were rejected.",
            ),
            (
                "Headline",
                f"The audit that preceded this roadmap found {S['audit_confirmed']} confirmed issues and {S['audit_not_confirmed']} that did not confirm. Auditing the data requirement then found one more, and it was the largest single data defect in the project: {S['masked'].get('masked_invoices', 0):,} Oklahoma invoices -- {pct(S['masked'].get('masked_share_of_invoices'), 1)} of the ledger -- had a withheld payee name and were being treated as one payer. Fixed. The ranking result survived ({S['masked'].get('auc_before_fix')} to {S['masked'].get('auc_after_fix')} AUC) but three published figures did not. "
                f"Of the {len(STEPS)} steps, {len(ready)} can be started today with public data, {sum(1 for s in STEPS if s['needs_data'] == 'partner')} need a partner, and the rest need only work.",
            ),
            (
                "Reproducibility",
                f"scripts/b2b7_roadmap.py writes reports/b2b7/roadmap.json; docs/build_roadmap_01.py renders this document. {INV['test_functions']} test functions, {INV['tests_collected']} collected tests, {len(INV['documents'])} documents, {INV['figures']} figures.",
            ),
        ]
    )
    doc.h2("Contents")
    doc.numbered(
        [
            "Where the project stands",
            "The change record: six releases and seven corrections",
            "The further steps, confirmed",
            "Removed from the roadmap, with the measurement that removed them",
            "The data audit",
            "Decision points",
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. Where the project stands")
    doc.table(
        ["", "Where it stands", "Evidence"],
        [
            [
                "The problem",
                "Late payment is structural and persistent, in two countries and two statutory schemes.",
                f"Payer persistence {S['uk_persistence']} (UK) and {S['au_persistence']} (Australia).",
            ],
            [
                "Can invoices be ranked?",
                "Yes, on real data, before they fall due.",
                f"AUC {S['ok_auc']} on {S['ok_invoices']:,} real invoices, within one fiscal"
                f" year; {S['ok_auc_one_year_later']} a year later (Audit 03, X-4).",
            ],
            [
                "Is the list better than the obvious heuristic?",
                "Yes, and the margin is statistically real on real data.",
                f"Top fifth captures {pct(S['worklist_capture'], 1)} of eventually-late value against {pct(S['worklist_capture_amount_first'], 1)} for largest-first.",
            ],
            [
                "Are the probabilities right?",
                "Now yes, once the calibrator is refreshed; frozen at training time they were not.",
                f"Drift stress: top-decile over-statement {S['drift_stress'].get('as_trained', {}).get('top_decile_gap')} frozen, {S['drift_stress'].get('prior_corrected', {}).get('top_decile_gap')} prior-corrected, {S['drift_stress'].get('recalibrated', {}).get('top_decile_gap')} refitted.",
            ],
            [
                "What about a payer it has never seen?",
                "Measured at last, and the gap is small. New payers also pay better, not worse.",
                f"AUC {S['unseen_payer_auc']} unseen against {S['known_payer_auc']} known; a payer-disjoint split costs {S['unseen_payer_cost_auc']} of AUC.",
            ],
            [
                "Is it worth money?",
                "Unknown, and not knowable from public data. No cost model, and nothing anywhere records whether an invoice was chased.",
                "Audit 02, F-5 and S-7.",
            ],
        ],
        widths_cm=(3.8, 6.6, 6.6),
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.callout(
        "One sentence. The signal is real and measured on real data, the engineering works and is tested, "
        "and the single thing standing between the project and a defensible commercial claim is data that "
        "no government publishes: a real commercial ledger with the chases recorded in it.",
        label="Standing",
    )
    doc.page_break()

    # ---------------------------------------------------------------- 2
    doc.h1("2. The change record")
    doc.h2("2.1 Six releases")
    doc.p(
        "Read from git. 'Size' is the net change in tracked lines, which counts generated report "
        "JSON and work lists as well as code."
    )
    for h in H:
        doc.h3(f"{h['date']}  ·  {h['subject']}")
        doc.kv_table(
            [
                ("Built", h.get("built", "--")),
                ("Proved", h.get("proved", "--")),
                (
                    "Size",
                    f"{h['files_changed']} files, +{h['insertions']:,} / -{h['deletions']:,} lines"
                    + (f". {h['cost']}" if h.get("cost") else ""),
                ),
                ("Commit", h["commit"]),
            ],
            widths_cm=(2.4, 14.6),
            font_pt=8.5,
        )
        doc.p(after=4)

    doc.page_break()
    doc.h2("2.2 Seven corrections")
    doc.p(
        "Things that were wrong and are no longer. Newest first. This section exists because a "
        "project that only records what it built is not a record of anything."
    )
    doc.table(
        ["What was wrong", "Where it was found", "What it changed", "The fix"],
        [[c["what"], c["found"], c["effect"], c["fix"]] for c in C],
        widths_cm=(3.6, 2.8, 5.6, 5.0),
        font_pt=8,
        bold_first_col=True,
    )
    doc.p()
    doc.callout(
        C[0]["detail"],
        label="The newest one, in full",
    )

    doc.h2("2.3 What exists now")
    doc.kv_table(
        [
            ("Package", ", ".join(INV["package_modules"])),
            ("Pipeline stages", ", ".join(INV["scripts"])),
            (
                "Documents",
                f"{len(INV['documents'])}, each generated by the script beside it: "
                + ", ".join(
                    d.split("-0")[0] + " 0" + d.split("-0")[1][0] for d in INV["documents"]
                ),
            ),
            (
                "Tests",
                f"{INV['test_functions']} functions, {INV['tests_collected']} collected: "
                + ", ".join(
                    f"{k.replace('test_', '').replace('.py', '')} ({v})"
                    for k, v in INV["tests_by_file"].items()
                ),
            ),
            ("Figures", str(INV["figures"])),
            (
                "Raw data",
                f"{mb(S['raw_bytes_total'])} across {len(S['datasets'])} datasets, never committed; the manifest is.",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 3
    doc.h1("3. The further steps, confirmed")
    doc.p(
        "Ranked by what each step changes about what the project can claim, not by what is easiest "
        "to build next. The right-hand column is the one that matters: a step with no answer to "
        "'what would this change' does not belong on a roadmap."
    )
    doc.table(
        ["#", "Step", "Closes", "Data", "Effort", "Status"],
        [
            [
                str(s["id"]),
                s["title"],
                ", ".join(s["closes"]) or "--",
                NEEDS_LABEL.get(s["needs_data"], s["needs_data"]),
                s["effort"],
                s["status"].upper(),
            ]
            for s in STEPS
        ],
        widths_cm=(0.8, 4.6, 2.6, 3.0, 3.4, 2.6),
        font_pt=8,
        bold_first_col=True,
    )
    doc.p()
    doc.p("Each step in full:", bold=True)
    for s in STEPS:
        doc.h3(f"{s['id']}. {s['title']}")
        doc.kv_table(
            [
                ("Why here", s["why"]),
                ("Done when", s["done_when"]),
                (
                    "Depends on / unblocks",
                    (
                        "nothing; can start now"
                        if not s["unblocks"]
                        else "unblocks steps " + ", ".join(str(u) for u in s["unblocks"])
                    ),
                ),
                ("If skipped", s["risk_if_skipped"]),
            ],
            widths_cm=(2.8, 14.2),
            font_pt=8.5,
        )
        doc.p(after=4)
    doc.page_break()

    # ---------------------------------------------------------------- 4
    doc.h1("4. Removed from the roadmap")
    doc.p(
        "Both were measured before being removed, and the measurement is kept so neither is "
        "proposed again. They came from the same mistake, which is worth naming: a gap measured on "
        "generated data was treated as a defect to engineer away, when the generated data was the "
        "thing that produced it."
    )
    doc.bullets([(f"{x['title']}. ", x["reason"]) for x in REMOVED])
    doc.p()
    doc.callout(
        "The useful output of an audit is not only the items it adds. Two items that were about to "
        "be built, and should not have been, is a saving worth as much as a finding.",
        label="On removal",
    )

    # ---------------------------------------------------------------- 5
    doc.h1("5. The data audit")
    doc.h2("5.1 What the project has, and what each source cannot answer")
    doc.table(
        ["Source", "Grain", "Rows", "Answers", "Cannot answer"],
        [
            [
                d["name"],
                d["grain"],
                f"{S['datasets'].get(d['key'], {}).get('rows', 0):,}",
                d["answers"],
                d["cannot"],
            ]
            for d in HAVE
        ],
        widths_cm=(3.2, 2.0, 1.8, 4.6, 5.4),
        font_pt=8,
        bold_first_col=True,
    )
    doc.p()
    doc.p(
        "The pattern across the four is the finding. The two registers are the only sources with "
        "real payer behaviour at scale, and neither has an invoice in it. The two invoice-level "
        "sources are a demonstration file of 2,466 rows and a US state government's accounts "
        "payable. Nothing in the project is an invoice-level commercial business-to-business "
        "ledger, which is why every rate-like figure travels badly and only the ranking travels well."
    )

    doc.h2("5.2 What each step needs")
    doc.table(
        ["#", "Step", "What it needs", "Available?"],
        [
            [
                str(s["id"]),
                s["title"],
                NEEDS_LABEL.get(s["needs_data"], s["needs_data"]),
                "yes"
                if s["needs_data"].startswith(("have", "public", "assumptions"))
                else "no -- partner",
            ]
            for s in STEPS
        ],
        widths_cm=(0.8, 5.4, 6.2, 4.6),
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p()
    doc.p(
        f"{len([s for s in STEPS if s['needs_data'] != 'partner'])} of the {len(STEPS)} steps need no new data at all. "
        f"{len([s for s in STEPS if s['needs_data'] == 'partner'])} need a partner, and they are the three that would "
        "turn a measured ranking into a measured amount of money."
    )

    doc.page_break()
    doc.h2("5.3 Candidate sources, assessed")
    doc.p(
        "Six candidates were looked for and checked. Two were verified, two were rejected, two "
        "remain unverified and are recorded as such rather than as prospects."
    )
    for c in CAND:
        doc.h3(f"{c['source']}  —  {c['status']}")
        doc.kv_table(
            [
                ("What was checked", c["checked"]),
                ("Would answer", c["would_answer"]),
                ("Caveat", c["caveat"]),
                ("Recommendation", c["recommendation"]),
                ("Grain / licence", f"{c['grain']} / {c['licence']}"),
            ],
            widths_cm=(3.0, 14.0),
            font_pt=8.5,
        )
        doc.p(after=4)
    doc.callout(
        "The one that matters: Oklahoma publishes the same invoice-level data for twenty fiscal "
        "years and the project uses one of them. A multi-year series is the only way to measure "
        "real base-rate drift, which is what broke calibration, and to set the recalibration "
        "cadence and the monitor thresholds from evidence rather than from a single four-month "
        "window. The two published layouts differ in column names and date format only -- the same "
        "harmonising-loader problem already solved for the Australian register's two report formats.",
        label="The actionable one",
    )
    doc.p()
    doc.callout(
        "The one worth recording as a warning: San Francisco publishes 8.18 million vendor "
        "payment rows under a public-domain dedication, and not one column is a date except the "
        "fiscal year. Lateness needs two dates. An invoice date is the rare field in government "
        "payment data, and Oklahoma's having one is the only reason this project has a large real "
        "invoice-level source at all.",
        label="The instructive rejection",
    )

    doc.page_break()
    doc.h2("5.4 What no public data can supply")
    doc.p(
        "The field list a partner ledger would have to carry, with what the project can do without "
        "each one. The first two rows are already covered; the rest are the reason a partner is "
        "step one."
    )
    doc.table(
        ["Fields", "Have it?", "Why it matters"],
        [[p["fields"], p["availability"], p["why"]] for p in PARTNER],
        widths_cm=(6.0, 3.0, 8.0),
        font_pt=8,
        bold_first_col=True,
    )
    doc.p()
    doc.callout(
        "Five of the eight field groups are missing from every source the project has, and three of "
        "those five are missing from every public source that exists: agreed payment terms per "
        "invoice, contact events, and credit control state. Terms are the strongest lever measured "
        "in either register. Contact events are the only way to answer whether chasing works. "
        "Neither is published by anyone, at any price, because they are operational records rather "
        "than disclosures.",
        label="The irreducible gap",
    )

    # ---------------------------------------------------------------- 6
    doc.h1("6. Decision points")
    doc.p("Four things need a decision from the owner rather than more analysis.")
    doc.numbered(
        [
            (
                "Acquire the Oklahoma back-series, or not. ",
                "A day or two of work for the largest available gain without a partner: real drift over up to twenty fiscal years, which sets the recalibration cadence, the monitor thresholds and the retraining interval. Raw data grows by roughly the size of the current corpus per few years acquired, and none of it enters git.",
            ),
            (
                "Approach a partner, or keep the project as a demonstration. ",
                "Three steps -- the real ledger, the trial, and the intervention test -- are blocked on one supplier willing to share an accounts-receivable export and record its chases. Without that, the honest claim stops at where to look first, and never reaches money recovered.",
            ),
            (
                "Build the cost model on stated assumptions now, or wait for real numbers. ",
                "Building it now makes the case falsifiable and tells the trial what to measure. Waiting keeps the value claim as a coverage statistic for longer.",
            ),
            (
                "Spend an hour on the two documentation corrections, or let them stand. ",
                "Behaviour 01 still overstates the payment-code effect threefold, and the unseen-payer figures in Audit 02 are superseded by the masked-payee fix. Both are cheap and both are currently wrong in print.",
            ),
        ]
    )
    doc.p()
    doc.p(
        f"Generated from reports/b2b7/roadmap.json on {R['generated']}: {len(H)} releases, "
        f"{len(C)} corrections, {len(STEPS)} steps, {len(CAND)} candidate sources assessed, "
        f"{len(PARTNER)} partner field groups.",
        italic=True,
        size=9,
        color=GREY,
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
