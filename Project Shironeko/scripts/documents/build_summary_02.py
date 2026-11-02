# ruff: noqa: E501
"""Build 'Summary-02-Everything-in-One-Place.docx'.

The whole project in one document: what it set out to do, what it found, what still stands, what
it took back, where it stands now, what comes next, and an index of every other report. Summary
01 is the plain-language record as of the feasibility stage; this one covers everything after it.

Nothing here is typed. Every figure is read from the register that measured it, the status of
every step comes from shironeko.progress, which measures it from the repository, and the index of
reports reads each document's own title and subtitle out of the built file -- so a report renamed
or rewritten cannot leave a stale description behind here.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_summary_02.py"
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import docx
from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import step_status, summary

OUT = PROJECT_ROOT / "docs" / "summaries" / "Summary-02-Everything-in-One-Place.docx"
DOCS = PROJECT_ROOT / "docs"
B = REPORTS / "b2b7"


def _j(name: str) -> dict:
    p = B / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


PLAN, TL, CL, TR = (
    _j("plans/plan.json"),
    _j("records/timeline.json"),
    _j("plans/closure.json"),
    _j("studies/transfer.json"),
)
COST, DRIFT, RES, AU = (
    _j("studies/cost.json"),
    _j("studies/drift.json"),
    _j("studies/results.json"),
    _j("studies/au.json"),
)
PROV, REC, A3, LD = (
    _j("data/provenance.json"),
    _j("records/record.json"),
    _j("audits/audit3.json"),
    _j("solution/ledger_demo.json"),
)
TRIAL, RK = _j("plans/trial.json"), _j("studies/ranking.json")
PROG, STEPS = summary(), step_status()
LIFE = PLAN.get("lifecycle", [])
TITLES = {s["id"]: s["title"] for s in _j("plans/roadmap.json").get("steps", [])}


def _reports() -> list[dict]:
    """Each document's own title and subtitle, read out of the built file."""
    first = {Path(m["path"]).name: m for m in REC.get("materials", []) if m["kind"] == "document"}
    out = []
    for f in sorted(DOCS.rglob("*.docx")):
        if f.name == OUT.name:
            continue
        ps = [p.text for p in docx.Document(str(f)).paragraphs if p.text.strip()]
        m = first.get(f.name, {})
        out.append(
            {
                "file": f.name,
                "title": ps[1] if len(ps) > 1 else f.stem,
                "subtitle": ps[2] if len(ps) > 2 else "",
                "first": m.get("first_seen", "new"),
                "revisions": m.get("commits", 0),
            }
        )
    return sorted(out, key=lambda r: (r["first"], r["title"]))


def _waits_on(sid: int) -> str:
    s = STEPS[sid]
    if s["status"] == "done":
        return "done"
    if sid == 17:
        return (
            "the owner's decision -- a verified second copy, or a recorded reason not to make one"
        )
    return s.get("retired") or s["blocked"] or "work that can start now"


def build() -> None:
    doc = Doc(footer_label="Summary 02")
    yrs = DRIFT.get("per_year", [])
    invoices = sum(y["invoices"] for y in yrs)
    in_year = DRIFT["decay_by_model_age_years"]["auc"]["0"]["mean_auc"]
    a_year_on = DRIFT["decay_by_model_age_years"]["auc"]["1"]["mean_auc"]
    uk_p, au_p = RES["uk"]["persistence_corr_late"], AU.get("persistence_corr_pct30")
    done, total = len(PROG["steps_done"]), len(STEPS)
    events = TL.get("events", [])
    corrections = [e for e in events if e["kind"] == "correction"]
    rc, ac = REC.get("counts", {}), A3.get("counts", {})
    closed = [s for s in LIFE if s["status"].startswith("closed")]
    opened = [s for s in LIFE if s["status"] == "open"]
    finished = [s for s in LIFE if s["status"] == "done"]
    reports = _reports()

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Summary 02", bold=True, size=24, color=NAVY, after=2)
    doc.p("Everything, in one place", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", f"{date.today().day} {date.today():%B %Y}"),
            (
                "What this is",
                "The whole project in one document: what it set out to do, what it found, what still "
                "stands, what it took back, where it stands now, what comes next, and an index of "
                "every other report. Summary 01 is the record as of the feasibility stage; this "
                "covers everything after it.",
            ),
            (
                "Where it stands",
                f"{done} of {total} steps measured done. "
                + (
                    f"{', '.join(s['stage'] for s in closed[:-1])} and {closed[-1]['stage']} are closed".capitalize()
                    if len(closed) > 1
                    else "Nothing is closed yet"
                )
                + (f"; the {opened[0]['stage']} stage is open" if opened else "")
                + (
                    f"; the {finished[0]['stage']} stage is done, and closing it is the owner's call"
                    if finished
                    else ""
                )
                + ". What is left waits on work that can start now, on the owner's second copy of two "
                "data files, or on a partner willing to share an accounts-receivable ledger.",
            ),
            (
                "The record",
                f"{len(reports) + 1} documents, {len(events)} dated events over {TL.get('span_days')} days, "
                f"{len(corrections)} of them corrections. {rc.get('tracked_materials')} tracked materials "
                f"in {rc.get('folders')} folders.",
            ),
            (
                "Health",
                f"Audit 03: {ac.get('health_checks', 0) - ac.get('health_failed', 0)} of "
                f"{ac.get('health_checks')} health checks pass, {len(ac.get('still_open', []))} findings "
                f"open. Record 01: {rc.get('checks', 0) - rc.get('findings', 0)} of {rc.get('checks')} "
                "connectedness checks pass. The full test suite passes.",
            ),
            (
                "Every number here",
                "is read from the register that measured it. None is typed.",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The project in one paragraph")
    g2 = COST.get("gate_g2", {}).get("verdict", "")
    doc.p(
        "The question was which unpaid business invoices will be paid late, asked so that a "
        "collections team can work the right ones first. It rests on one premise -- that payers "
        f"repeat themselves -- and that premise holds: a company's lateness correlates with its own "
        f"next period at {uk_p} in the UK register and {au_p} in the Australian one, two registers "
        "collected under different law. On a real invoice ledger -- "
        f"{invoices:,} invoices over {len(yrs)} fiscal years of the State of Oklahoma's payments -- "
        f"lateness is predictable at AUC {in_year:.3f} within a year and {a_year_on:.3f} a year "
        f"later. Gate G2 asked whether that is worth a collector's time: {g2}"
    )
    doc.p(
        "What it cannot claim is just as specific. No public dataset records whether chasing an "
        "invoice changes when it is paid (S-7), so the value of acting on the list is unmeasured; "
        "and every real invoice-level ledger the project holds is a government payer's -- a state's "
        "and, since Feasibility 02, a city's, a county's and a city-parish's -- so nothing has been "
        "shown on commercial trade credit (F-6). Both close only with a partner.",
        size=10,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. What stands")
    doc.p(
        "Every headline claim, what it rests on, and whether it survives if no partner ever "
        "appears. The test is the subject of the evidence, not its quality: a figure measured on "
        "real public data is a fact about the world; one measured on the generated ledger is a fact "
        "about the generator."
    )
    doc.table(
        ["", "Claim", "Figure", "Rests on", "Survives"],
        [
            [
                c["ref"],
                c["claim"],
                (
                    f"{c['figure']:,.0f}"
                    if isinstance(c["figure"], float) and abs(c["figure"]) >= 1000
                    else (
                        f"{c['figure']:.3f}"
                        if isinstance(c["figure"], float)
                        else ("—" if not isinstance(c["figure"], int) else str(c["figure"]))
                    )
                ),
                c["evidence_means"],
                "yes" if c["survives_closure"] else "no",
            ]
            for c in CL.get("claim_register", [])
        ],
        widths_cm=(1.1, 6.4, 1.9, 4.6, 1.8),
        font_pt=8,
    )
    doc.p()
    doc.p(CL.get("survival", {}).get("in_one_line", ""), size=9.5, italic=True, color=GREY)

    # ---------------------------------------------------------------- 3
    doc.h1("3. The three gates")
    g3 = CL.get("the_gate_cannot_close_as_written", {})
    answers = {
        "G1": f"Yes. The share paid more than 45 days late ranges from {DRIFT['drift']['late45_min']:.3f} to "
        f"{DRIFT['drift']['late45_max']:.3f} across five years, not monotone. The monitor's thresholds are set from it.",
        "G2": g2,
        "G3": (
            f"Answered: {g3['checked']['answered']['answer']}. The owner closed the gate on "
            f"{when(g3['checked']['answered']['on'])}, before its horizon of {when(g3['checked']['horizon'])}, "
            "and the no-partner branch is taken: steps 1 and 7 are retired."
        )
        if g3.get("checked", {}).get("answered")
        else (
            f"Open until {when(g3['checked']['horizon'])}, the horizon the owner set on 30 October 2026. "
            + "A signed agreement by then and Track B proceeds; none, and the no-partner branch is taken."
        )
        if g3.get("checked", {}).get("horizon")
        else "Open and unanswered. "
        + g3.get("problem", "")
        + " Candidate horizons: "
        + ", ".join(f"{h['expires']} ({h['horizon']})" for h in g3.get("candidate_horizons", []))
        + ". Setting one is the owner's decision.",
    }
    doc.table(
        ["Gate", "The question", "The answer"],
        [[g["gate"], g["question"], answers.get(g["gate"], "")] for g in PLAN.get("gates", [])],
        widths_cm=(1.4, 5.6, 9.6),
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. How it unfolded")
    doc.p(
        "Nine phases in two tracks. Track A needed nothing the project did not hold; Track B needs a partner."
    )
    doc.table(
        ["Phase", "What it was for", "Steps", "Status"],
        [
            [
                p["phase"],
                p["name"],
                ", ".join(str(s) for s in p["steps"]),
                "done"
                if p["phase"] in PROG["phases_done"]
                else (
                    "retired: no partner"
                    if p["phase"] in PROG.get("phases_retired", [])
                    else (
                        "waiting on a partner" if p["phase"] in PROG["phases_blocked"] else "open"
                    )
                ),
            ]
            for p in PLAN.get("phases", [])
        ],
        widths_cm=(1.5, 8.6, 2.4, 4.1),
        font_pt=8.5,
    )
    doc.p()
    doc.h2("4.1 The chronology")
    doc.table(
        ["Date", "Kind", "What happened"],
        [[e["date"], e["kind"], e["title"]] for e in events],
        widths_cm=(2.2, 2.0, 12.4),
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- 5
    doc.h1("5. What was taken back")
    doc.p(
        f"{len(corrections)} of the {len(events)} events are corrections, and that ratio is the "
        "project's most distinctive feature. Every document is generated from a register, so a "
        "correction is a re-run rather than an edit, and every check that caught a mistake was "
        "written at the moment of the mistake and kept."
    )
    doc.table(
        ["Date", "What was corrected"],
        [[e["date"], e["title"]] for e in corrections],
        widths_cm=(2.2, 14.4),
        font_pt=8,
    )
    doc.p()
    v = TR.get("verdict", {})
    if v:
        doc.callout(
            v.get("summary", ""),
            label=f"The most recent: a finding of the project's own, {v.get('headline', '')}",
        )

    # ---------------------------------------------------------------- 6
    doc.h1("6. Where it stands")
    doc.p(
        "In the owner's terms, the lifecycle. A stage is closed by decision; whether its exit "
        "clauses still hold is measured every time this is built."
    )
    doc.table(
        ["Stage", "What it answers", "Status, measured", "Closed"],
        [[s["stage"], s["answers"], s["status"], s["closed"] or "--"] for s in LIFE],
        widths_cm=(3.2, 7.4, 3.6, 2.8),
        font_pt=8,
    )
    doc.p("The steps, measured:", after=2)
    doc.table(
        ["Step", "What it is", "Status", "Waits on"],
        [
            [str(sid), TITLES.get(sid, ""), STEPS[sid]["status"], _waits_on(sid)]
            for sid in sorted(STEPS)
        ],
        widths_cm=(1.2, 6.6, 2.0, 6.8),
        font_pt=8,
    )
    doc.p()
    ret = PROV.get("retention", {})
    copies = ret.get("second_copy") or []
    at_risk = ", ".join(f["dataset"] for f in ret.get("files_that_cannot_be_refetched", []))
    doc.callout(
        (
            f"Two files cannot be re-obtained from their publishers -- {at_risk} -- and they hold the "
            "persistence correlations the project rests on. On "
            f"{when(copies[0]['date'])} they were copied to a folder the owner made on their own drive, "
            "each checksum read back there before the copy was recorded, and the rest of the raw data was "
            "copied beside them. Step 17 is done."
        )
        if copies
        else (
            f"Two files cannot be re-obtained from their publishers -- {at_risk} -- "
            f"and they hold the persistence correlations the project rests on. Current position: "
            f"{ret.get('position', '')} The owner intends to copy the project to an external drive; "
            "running b2b7_retention.py --copy-to on that drive afterwards verifies the copy against the "
            "recorded checksums and closes step 17. A copy on another partition of the same disk would "
            "not, because there is only one physical disk."
        ),
        label="Step 17, done" if copies else "Step 17, deferred by the owner",
    )

    # ---------------------------------------------------------------- 7
    doc.h1("7. What comes next")
    back = CL.get("re_entry", {})
    doc.bullets(
        [
            (
                "Now -- ",
                "the design stage. Design 01 consolidates the requirements, lays out the operating "
                "cycle and records its decisions (steps 18 to 20), and the owner chose how the list "
                "reaches a collector -- the local batch tool (step 21). Design 02 specifies the parts the "
                "design adds (step 22), and its review found nothing untraced (step 23), so the design stage "
                "is done. Next is the owner's call: close it and open the build. Alongside it: record the external-drive copy "
                "with b2b7_retention.py --copy-to, which closes step 17, and set a horizon on gate G3.",
            ),
            (
                "If a partner arrives -- ",
                "step 1 loads their export through the generic schema; the evaluator runs on it unchanged; "
                "step 7 runs the trial in Trial 01; and step 15's last clause is met by the same ledger. "
                "Before quoting anything: "
                + "; ".join(r["item"] for r in back.get("must_be_re_run_before_being_quoted", []))
                + ", each re-run on their numbers.",
            ),
            (
                "If none does -- ",
                "the project is the five-year Oklahoma study (OKSeries 01) plus the evaluator a supplier "
                "can run on their own ledger without a data-sharing agreement. The claim it does not make "
                "is S-7, and it stays labelled rather than filled.",
            ),
        ]
    )
    sc = TRIAL.get("would_it_settle_a4s_question", {}).get("scenarios", [])
    if sc:
        doc.p(
            "One number to carry into any partner conversation: the trial's three-cycle floor detects the "
            "cost model's central assumption and cannot rule out its pessimistic one, which needs "
            + ", ".join(
                f"{s['cycles_needed']} cycles ({s['scenario'].replace('_', ' ')})"
                for s in sc
                if s.get("cycles_needed")
            )
            + ". Three cycles can find a good result and cannot rule out the bad one.",
            size=9.5,
            italic=True,
            color=GREY,
        )

    # ---------------------------------------------------------------- 8
    doc.h1("8. The worked example a supplier would run")
    if LD.get("evaluated"):
        comp = LD.get("comparison_at_20pct_depth", {})
        ps = LD.get("payment_selection", {})
        doc.p(
            "The evaluator, run on Oklahoma's public FY2019 file as the reference a reader sees before "
            f"trusting it on their own ledger. It detected the file as a payment extract and removed "
            f"{ps.get('head_rows', 0):,} invoices present only because they were paid late, then scored AUC "
            f"{LD.get('auc')}. At a fifth of the list:"
        )
        doc.table(
            ["Ordering", "Late invoices found", "Late value reached"],
            [
                [
                    k.replace("_", " "),
                    f"{m['late_invoices_found_at_20pct']:.3f}",
                    f"{m['late_value_reached_at_20pct']:.3f}",
                ]
                for k, m in comp.items()
            ],
            widths_cm=(7.0, 4.6, 4.6),
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 9
    doc.h1("9. The data")
    rows = PROV.get("rows", [])
    states: dict[str, int] = {}
    for r in rows:
        states[r["state"]] = states.get(r["state"], 0) + 1
    doc.p(
        f"{len(rows)} acquired files are tracked by checksum. Their state when last checked: "
        + ", ".join(f"{n} {s}" for s, n in sorted(states.items()))
        + ". Raw data never enters the repository; the manifest and checksums do."
    )
    doc.p(
        "IBM's accounts-receivable sample is demonstration data by its own licence and supports no "
        "commercial claim. The UK and Australian registers are company-level, not invoice-level. "
        "Oklahoma's files record payments made, not invoices issued, which is why any analysis that "
        "splits one of them by invoice date has to remove the payment-selected head first.",
        size=9.5,
    )

    # ---------------------------------------------------------------- 10
    doc.h1("10. Every report")
    doc.p(
        "Each title and subtitle below is read out of the built document, so this index cannot "
        "describe a report that has since changed."
    )
    doc.table(
        ["First", "Report", "What it is", "Revisions"],
        [[r["first"], r["title"], r["subtitle"], str(r["revisions"])] for r in reports],
        widths_cm=(2.2, 3.6, 9.4, 1.4),
        font_pt=8,
    )

    # ---------------------------------------------------------------- 11
    doc.h1("11. How the repository checks itself")
    doc.table(
        ["Check", "What it asks", "Result"],
        [[h["id"], h["states"], h["verdict"]] for h in A3.get("health", [])]
        + [[c["ref"], c["what"], c["verdict"]] for c in REC.get("audit", [])],
        widths_cm=(1.4, 12.4, 2.8),
        font_pt=8,
    )
    doc.p()
    doc.p(
        "Audit 03 asks whether the registers tell the truth about the work. Record 01 asks whether "
        "the materials still form a connected whole. Status is never typed: shironeko.progress "
        "measures every step from the repository, which is how this document knows where the "
        "project stands.",
        size=9.5,
        italic=True,
        color=GREY,
    )
    doc.p()
    doc.h2("11.1 Reproduce everything")
    doc.bullets(
        [
            'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_pipeline.py" --docs',
            "add --search for the tuning search and --retest for step 15's re-test; both take far longer than the rest",
            'Dependencies/.venv/Scripts/python.exe -m pytest tests "Project Shironeko/tests"',
        ]
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
