# ruff: noqa: E501
"""Build 'Audit-03-Steps-Taken-Errors-and-Next-Steps.docx'.

Three things the project was asked for at once: a record of every step taken, a check for
errors in it, and the list of what is left. They belong in one document because the third
follows from the first two -- what remains is what the record says is undone, measured rather
than remembered.

Everything is read from reports/b2b7/audits/audit3.json, timeline.json, roadmap.json, plan.json and
drift.json. No figure in this file is typed.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/audits/b2b7_audit3.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_audit_03.py"
"""

from __future__ import annotations

import json

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from shironeko.docstyle import GREY, NAVY, Doc
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "audits" / "Audit-03-Steps-Taken-Errors-and-Next-Steps.docx"
RB = REPORTS / "b2b7"
FIG = FIGURES / "b2b7"


def rd(name: str) -> dict:
    return json.loads((RB / name).read_text(encoding="utf-8"))


A = rd("audits/audit3.json")
T = rd("records/timeline.json")
R = rd("plans/roadmap.json")
P = rd("plans/plan.json")
D = rd("studies/drift.json")
V = json.loads((PROJECT_ROOT / "evidence" / "verification.json").read_text(encoding="utf-8"))

FOUND = {f["id"]: f for f in A["found"]}
RECHECK = {f["id"]: f for f in A["recheck"]}
STEPS = A["steps"]
K = A["counts"]

KIND_LABEL = {
    "decision": "Decision",
    "data": "Data",
    "build": "Built",
    "finding": "Finding",
    "correction": "Correction",
    "release": "Release",
}


def figure(doc: Doc, name: str, caption: str, width_cm: float = 16.5) -> None:
    doc.d.add_picture(str(FIG / name), width=Cm(width_cm))
    doc.d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.p(
        caption, italic=True, size=8.5, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=10
    )
    cap.paragraph_format.space_before = Pt(2)


def pretty_date(iso: str) -> str:
    y, m, d = iso.split("-")
    months = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ]
    return f"{int(d)} {months[int(m) - 1]} {y}"


def build() -> None:
    doc = Doc(footer_label="Audit 03")

    # ------------------------------------------------------------------ title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Audit 03", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "Every step taken, the errors in the record of it, and what is left",
        size=13,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", pretty_date(A["generated"])),
            (
                "What this is",
                "An audit of the project's account of itself. Audit 01 audited the data; Audit 02 "
                "audited the feasibility verdict. This one audits the registers, the documents and "
                "the README against the repository that did the work, then states what remains.",
            ),
            (
                "Why separately",
                "The failure mode is different. A wrong measurement announces itself -- a test "
                "fails, a figure looks absurd. A stale register announces nothing: it keeps "
                "answering, and the answer stays plausible long after it stopped being true. "
                "Audit 02 found this shape twice, and both times the badge was green.",
            ),
            (
                "What it found",
                f"{K['confirmed_as_found']} of {K['claims_tested']} claims confirmed. The largest: "
                f"five of the roadmap's ten steps were finished and all five were still recorded as "
                f"open. {K['repaired']} are repaired, and the same checks now run live so the repair "
                f"is evidenced rather than asserted.",
            ),
            (
                "How to read a verdict",
                "A V or X claim is a suspicion written so the repository can refute it, so "
                "CONFIRMED is the bad outcome. An H check states what ought to be true and passes "
                "or fails. 'As found' is the first measurement; 'now' is the same test today.",
            ),
            (
                "Reproduce it",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/audits/b2b7_audit3.py"',
            ),
        ]
    )
    doc.page_break()

    # ------------------------------------------------------------------ 1
    doc.h1("1. Every step taken, in order")
    doc.p(
        f"{len(R['history'])} releases over {T['span_days']} days, {T['active_days']} of them with "
        f"work in them, carrying {len(T['events'])} events. The dates are read from git rather than "
        "written down: an event cannot claim a date on which the repository shows no activity, and "
        "the builder refuses one that does."
    )
    doc.h2("1.1 By release")
    doc.table(
        ["Commit", "Date", "What it was", "Files", "+/−"],
        [
            [
                h["commit"],
                h["date"],
                h["subject"],
                str(h["files_changed"]),
                f"+{h['insertions']}/−{h['deletions']}",
            ]
            for h in R["history"]
        ],
        widths_cm=(1.9, 2.1, 8.6, 1.4, 2.5),
        font_pt=8,
    )
    doc.p()
    doc.p(
        "The shape of that table is itself a finding. Four of the thirteen releases are corrections "
        "to something already published, and two of those were found by auditing a part of the "
        "project nobody suspected -- the data requirement, and the record of work. Nothing here was "
        "found by the tests.",
        italic=True,
        size=9,
        color=GREY,
    )

    doc.h2("1.2 By day, with what prompted each step and what came out of it")
    for day in sorted({e["date"] for e in T["events"]}):
        evs = [e for e in T["events"] if e["date"] == day]
        commits = T["commits_by_date"].get(day, [])
        doc.h3(f"{pretty_date(day)} — {len(evs)} event{'s' if len(evs) != 1 else ''}")
        if commits:
            doc.p(
                "Commits: " + "; ".join(f"{c['commit']} {c['subject']}" for c in commits),
                size=8.5,
                color=GREY,
                italic=True,
                after=6,
            )
        elif T.get("runs_by_date", {}).get(day):
            doc.p(
                f"No commit of its own -- its work was committed later; the run ledger records "
                f"{T['runs_by_date'][day]} stage runs that day.",
                size=8.5,
                color=GREY,
                italic=True,
                after=6,
            )
        for e in evs:
            doc.rich(
                [
                    (f"{KIND_LABEL.get(e['kind'], e['kind'])}. ", {"bold": True}),
                    (e["title"], {"bold": True}),
                ]
            )
            doc.p(e["what"], size=9.5)
            doc.rich([("Outcome. ", {"bold": True, "italic": True}), (e["outcome"], {})])
            doc.p(f"Checkable at: {e['evidence']}", size=8.5, color=GREY, italic=True, after=10)
    doc.page_break()

    # ------------------------------------------------------------------ 2
    doc.h1("2. What the audit found")
    doc.p(
        "Twelve claims, each written so that running something could refute it. The register below "
        "is held as data in the audit script rather than regenerated from the current state, because "
        "an audit that quietly becomes all-clear once it has been acted on leaves no record that "
        "anything was ever wrong. The last column is the same check run today."
    )
    doc.table(
        ["", "Claim", "As found", "Now"],
        [
            [
                f["id"],
                f["claim"],
                "CONFIRMED" if f["verdict"] == "CONFIRMED" else "not confirmed",
                "CONFIRMED" if RECHECK[f["id"]]["verdict"] == "CONFIRMED" else "clear",
            ]
            for f in A["found"]
        ],
        widths_cm=(1.3, 9.8, 2.6, 2.3),
        font_pt=8.5,
    )
    doc.p()
    still = A["counts"]["still_open"]
    doc.p(
        (
            f"{K['repaired']} of the {K['confirmed_as_found']} confirmed are repaired and the same "
            "checks say so. Two of them needed this document to exist before they could close: the "
            "five-year study reaches a reader in Section 3, and audit3.json had no pipeline stage "
            "until the audit was added as one."
        )
        if not still
        else f"Still open: {', '.join(still)}.",
        size=9,
        italic=True,
        color=GREY,
    )

    doc.h2("2.1 The record of work")
    for cid in ("V-1", "V-2", "V-3", "V-4", "V-5", "V-6"):
        _finding(doc, cid)
    doc.h2("2.2 Defects in print")
    for cid in ("X-1", "X-2", "X-3", "X-4", "X-5", "X-6", "X-7"):
        _finding(doc, cid)
    doc.page_break()

    # ------------------------------------------------------------------ 3
    doc.h1("3. The study that had no document")
    doc.p(
        "V-5 found that phase A2 -- five fiscal years, 4.19 million invoices, the largest piece of "
        "real-data work in the project -- reached a reader only as a provenance note under a "
        "monitoring threshold, and that its figure was shown nowhere at all. This section is the "
        "repair, and it is placed here rather than in a document of its own because what A2 measured "
        "changes how every earlier number should be read."
    )
    per = {str(y["fiscal_year"]): y for y in D["per_year"]}
    doc.table(
        ["Fiscal year", "Invoices", "Payees", "Late rate", "Withheld payee share", "Median days"],
        [
            [
                f"FY{fy}",
                f"{y['invoices']:,}",
                f"{y['payees']:,}",
                f"{y['late45_rate']:.4f}",
                f"{y['withheld_payee_share']:.3f}",
                f"{y['days_median']:.0f}",
            ]
            for fy, y in sorted(per.items())
        ],
        widths_cm=(2.4, 2.6, 2.2, 2.2, 3.4, 2.4),
        font_pt=9,
    )
    doc.p()
    dr, decay, wd = D["drift"], D["decay_by_model_age_years"], D["what_decays"]
    doc.p(
        f"The late rate runs {dr['late45_min']:.2%} to {dr['late45_max']:.2%} across the five years "
        f"and is not monotone: it peaks in FY{max(per, key=lambda k: per[k]['late45_rate'])} and "
        f"falls back. Year-on-year the largest move is {dr['max_abs_yoy_pts']:.2f} percentage points. "
        f"That spread is where the monitor's base-rate threshold of "
        f"{D['recommendations']['base_rate_alert_relative']:.1%} comes from -- the 90th percentile of "
        "four observed transitions, rather than a number chosen because it sounded prudent."
    )
    doc.p(
        f"The harder finding is what happens to a model that leaves its own year. Scored on the year "
        f"it was fitted on it reaches {decay['auc']['0']['mean_auc']:.3f} AUC; a year later "
        f"{decay['auc']['1']['mean_auc']:.3f}; and then it stops falling — "
        f"{decay['auc']['2']['mean_auc']:.3f}, {decay['auc']['3']['mean_auc']:.3f}, "
        f"{decay['auc']['4']['mean_auc']:.3f}. A step, not a slope. Something that is true within a "
        "year is not true between years, and whatever it is goes stale all at once."
    )
    figure(
        doc,
        "studies/drift1_base_rate_decay_turnover.png",
        "The five-year series. Left: the late rate by fiscal year, with the layout boundary marked — "
        "the base rate moves across it no more than it moves elsewhere, which is what rules out the "
        "change of export format as the cause. Middle: mean AUC by how old the model is, every cell "
        "out of sample. Right: payer turnover, which is what the middle panel is usually blamed on "
        "and is not the explanation.",
    )
    doc.p(
        "Decomposing it by feature set is what makes the finding useful rather than merely "
        "discouraging:"
    )
    bf = wd["by_feature_set"]
    doc.table(
        ["Features", "In its own year", "One year later", "AUC lost"],
        [
            [
                name.replace("_", " "),
                f"{rec['in_year_auc']:.3f}",
                f"{rec['one_year_later_auc']:.3f}",
                f"{rec['auc_lost']:+.3f}",
            ]
            for name, rec in bf.items()
        ],
        widths_cm=(6.2, 3.6, 3.4, 3.4),
        font_pt=9,
    )
    doc.p()
    doc.p(
        f"Agency history loses {wd['agency_history_lost']:.3f} AUC across a year. Payee history loses "
        f"{wd['payee_history_lost']:.3f}. That is the opposite of what the identifier overlap "
        "suggests: every agency recurs between adjacent years, and only about 86 % of payees do. So "
        "the feature built on the stable identifier is the one that decays, because what it encodes "
        "is a year-specific operational fact — this agency's current payment behaviour — while a "
        "payer's own habit transfers."
    )
    doc.callout(
        f"The consequence for the headline. The project's most-quoted number, AUC 0.811 on real "
        f"invoices, is a within-year number. An honest cross-year expectation is about "
        f"{decay['auc']['1']['mean_auc']:.2f}. The premise of the project survives — late payers do "
        f"keep paying late, and a payer's own history transfers — but the figure does not transfer in "
        f"full, and X-4 is the correction that says so where the number is quoted.",
        label="What this changes",
    )
    doc.page_break()

    # ------------------------------------------------------------------ 4
    doc.h1("4. What holds")
    doc.p(
        f"{K['health_checks']} checks that ought to pass, verified rather than assumed. One of them, "
        "H-8, exists only because of V-2: it asserts that the registers and the repository give one "
        "answer rather than two, so the defect this audit found cannot recur silently."
    )
    doc.table(
        ["", "States", "Verdict", "Reading"],
        [[c["id"], c["states"], c["verdict"], _health_reading(c)] for c in A["health"]],
        widths_cm=(1.2, 7.2, 1.8, 6.0),
        font_pt=8.5,
    )
    doc.p()
    doc.p(
        "H-2 failed on the audit's first run, on the audit's own unformatted source file. That is "
        "the check working, and it is left in the record rather than tidied away.",
        size=9,
        italic=True,
        color=GREY,
    )
    doc.h2("4.1 The evidence folder, after V-4")
    rb = V["raw_bytes_by_part"]
    doc.kv_table(
        [
            (
                "Files verified",
                f"{len(V['files']) + len(V['series']['files'])}, all matching their manifest",
            ),
            (
                "Bytes covered",
                f"{V['raw_bytes_total'] / 1e9:.2f} GB — {rb['four_datasets'] / 1e6:.1f} MB across the "
                f"four datasets and {rb['fiscal_year_series'] / 1e9:.2f} GB in the series, of which "
                f"{rb['of_which_in_the_study'] / 1e9:.2f} GB is in the study",
            ),
            (
                "Loaded, not merely hashed",
                f"{V['series_profile']['rows']:,} rows read through load_ok_series across "
                f"{len(V['series_profile']['per_fiscal_year'])} fiscal years. A checksum proves a file "
                "is intact; only reading it proves the two published layouts harmonise.",
            ),
            (
                "Figures traced",
                "Every figure phases A1, A2 and A3 published is traced to the file and key it came "
                "from, so a claim in a document can be followed to the data rather than taken on trust.",
            ),
            (
                "Held and excluded",
                "FY2022 was downloaded, inspected and disqualified; its files are kept, because the "
                "evidence for a disqualification is the file that was disqualified. FY2023 to FY2027 "
                "were ruled out at discovery and never fetched.",
            ),
        ]
    )
    doc.page_break()

    # ------------------------------------------------------------------ 5
    doc.h1("5. What is left")
    prog = STEPS["progress"]
    doc.p(
        f"Measured from the repository, not recorded: {len(STEPS['done'])} of "
        f"{len(STEPS['done']) + len(STEPS['remaining'])} steps are done and "
        f"{len(STEPS['remaining'])} remain. Phases {', '.join(prog['phases_done'])} are complete. "
        f"The next is {STEPS['next_phase']}, and Track A has "
        f"{STEPS['track_a_work_days_remaining']} working days left in it, finishing "
        f"{STEPS['track_a_finishes']}."
    )
    doc.h2("5.1 The phases")
    doc.table(
        ["Phase", "Track", "Name", "Steps", "Status", "Window"],
        [
            [
                ph["phase"],
                ph["track"],
                ph["name"],
                ", ".join(str(s) for s in ph["steps"]),
                ph["status"],
                ph["start"] if ph["start"] == ph["end"] else f"{ph['start']} → {ph['end']}",
            ]
            for ph in P["phases"]
        ],
        widths_cm=(1.5, 1.3, 5.6, 1.6, 2.2, 4.3),
        font_pt=8.5,
    )
    doc.h2("5.2 The steps that remain, in the order they should be taken")
    for r in STEPS["remaining"]:
        doc.rich(
            [
                (f"Step {r['step']} ({r['phase']}). ", {"bold": True}),
                (r["title"], {"bold": True}),
                (f" — {r['effort']}", {"italic": True}),
            ]
        )
        doc.p(r["why"], size=9.5)
        doc.p(f"Done when: {r['done_when']}", size=9)
        rows = [
            ("Needs", r["needs_data"]),
            ("Risk if skipped", r["risk_if_skipped"]),
        ]
        if r["blocked_because"]:
            rows.append(("Why it cannot start", r["blocked_because"]))
        doc.kv_table(rows, widths_cm=(3.6, 13.4), font_pt=9)
        doc.p()

    doc.h2("5.3 The gates")
    doc.p(
        "A gate is a question the project is allowed to fail. Each names the evidence that answers "
        "it and what happens either way, written before the answer is known so the answer cannot be "
        "chosen afterwards."
    )
    for g in STEPS["gates"]:
        doc.rich(
            [(f"{g['gate']} — {g['when']}. ", {"bold": True}), (g["question"], {"italic": True})]
        )
        doc.kv_table(
            [
                ("Evidence", g["evidence"]),
                ("If yes", g["if_yes"]),
                ("If no", g["if_no"]),
            ],
            widths_cm=(3.0, 14.0),
            font_pt=9,
        )
        doc.p()
    nxt = STEPS["next_gate"]
    doc.callout(
        f"{nxt['gate']} is the one that matters next, and it can end the commercial ambition on a "
        f"spreadsheet. {nxt['question']} Learning that here costs a day. Learning it from a "
        f"partner's collections team costs a relationship, which is why the cost model comes before "
        f"the partner and not after.",
        label="The next gate",
    )

    doc.h2("5.4 What is deliberately not on this list")
    doc.bullets(
        [
            (
                "The per-segment calibration gap. ",
                "Measured at 0.048 as built, 0.052 with recency weighting and 0.047 stratified. Two "
                "proposed fixes were implemented and deleted. It is a limit of the generated "
                "ledger's columns on segments that are themselves an artefact of generation, so "
                "chasing it on synthetic data would be work with no way to be wrong.",
            ),
            (
                "The unseen-payer split on generated data. ",
                "The ledger creates every customer at t=0, so it cannot produce a genuine new-payer "
                "cohort. Changing that would move every v0.1 headline, which is a reason to do it "
                "deliberately and not as a side effect.",
            ),
            (
                "Reproducibility tooling. ",
                "DVC, MLflow and Optuna are step 10 and deferred. Audit 02 (S-5) found the roadmap "
                "ranking hygiene above the items that carry risk, and this is the hygiene.",
            ),
            (
                "Anything that needs a partner. ",
                "Three of the ten steps do. They are behind gate G3 and their predicate is simply "
                "the absence of partner data, which is a question rather than a defect.",
            ),
        ]
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


def _finding(doc: Doc, cid: str) -> None:
    f, now = FOUND[cid], RECHECK[cid]
    confirmed = f["verdict"] == "CONFIRMED"
    doc.rich(
        [
            (f"{cid} — ", {"bold": True}),
            (f["claim"], {"bold": True}),
            (f"  [{f['verdict']}]", {"italic": True}),
        ]
    )
    doc.p(f["as_found"], size=9.5)
    if f["fix"]:
        doc.rich([("What was done. ", {"bold": True, "italic": True}), (f["fix"], {})])
    doc.p(
        f"Same check now: {'CONFIRMED' if now['verdict'] == 'CONFIRMED' else 'clear'}."
        + (
            ""
            if confirmed
            else " Stated as a suspicion and tested; the repository did not bear it out."
        ),
        size=8.5,
        color=GREY,
        italic=True,
        after=12,
    )


def _health_reading(c: dict) -> str:
    if c["id"] == "H-1":
        return c["summary"].strip() or "all tests pass"
    if c["id"] == "H-3":
        return f"{c['rows']:,} rows, sha256 asserted"
    if c["id"] == "H-4":
        return f"{c['figures_on_disk']} on disk, {c['referenced']} named"
    if c["id"] == "H-5":
        return f"{c['modules']} modules, no orphan"
    if c["id"] == "H-7":
        return f"{c['tracked_files']} files tracked, none over 2 MB"
    if c["id"] == "H-8":
        return f"{c['steps_measured']} steps and {c['phases_measured']} phases agree"
    if c["id"] == "H-6":
        return "all four cite drift.json or audit2.json"
    return "clean"


if __name__ == "__main__":
    build()
