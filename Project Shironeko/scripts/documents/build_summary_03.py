# ruff: noqa: E501
"""Build 'Summary-03-The-Application-Built-and-Measured.docx'.

What the build finished, in one document: the application the owner opens with a double-click, how
its AI parts measured on sets written before them, what the build found and put right on the way,
and what remains and why. Summary 02 is the whole project in one place; this one is its last
stretch -- the window, the chat, the navigator, the record assistant's rounds, and the launcher.

Nothing here is typed. Every figure is read from the register that measured it: progress from
shironeko.progress, the chat and the navigator from assistant/chat.json, the record assistant from
assistant/assistant.json, the design's checks from design/design.json, the window from
design/ui.json, health from audits/audit3.json, the events from records/timeline.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_summary_03.py"
"""

from __future__ import annotations

import json
from datetime import date

from shironeko.docstyle import GREY, NAVY, Doc, pct, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import stage_status, step_status, summary

OUT = PROJECT_ROOT / "docs" / "summaries" / "Summary-03-The-Application-Built-and-Measured.docx"
B = REPORTS / "b2b7"
BUILD_STEPS = (39, 46, 50, 51)
SINCE = "2026-10-30"  # the build's last stretch began when the owner closed the design stage


def _j(name: str) -> dict:
    p = B / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


CHAT, ASSIST, DESIGN, UI = (
    _j("assistant/chat.json"),
    _j("assistant/assistant.json"),
    _j("design/design.json"),
    _j("design/ui.json"),
)
A3, TL, PLAN, ROAD, REC = (
    _j("audits/audit3.json"),
    _j("records/timeline.json"),
    _j("plans/plan.json"),
    _j("plans/roadmap.json"),
    _j("records/record.json"),
)
STEPS, PROG, STAGES = step_status(), summary(), stage_status()
TITLES = {s["id"]: s["title"] for s in ROAD.get("steps", [])}


def _share(x: float | None) -> str:
    return pct(float(x)) if x is not None else "--"


def build() -> None:
    doc = Doc(footer_label="Summary 03")
    done = [k for k, v in STEPS.items() if v["status"] == "done"]
    left = sorted(k for k, v in STEPS.items() if v["status"] != "done")
    g3 = next((g for g in PLAN.get("gates", []) if g["gate"] == "G3"), {})
    health = {h["id"]: h for h in A3.get("health", [])}
    # the revisions the build covered -- D2 to D4; a revision designed since is not this build's
    revisions = {
        r["id"]: r for r in DESIGN.get("revisions", []) if r.get("build_step") in BUILD_STEPS
    }
    planned = sum(r["planned_tests"] for r in revisions.values())
    written = sum(r["planned_tests_written"] for r in revisions.values())

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Summary 03", bold=True, size=24, color=NAVY, after=2)
    doc.p("The application, built and measured", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Written", when(date.today().isoformat())),
            (
                "Covers",
                f"the build's last stretch, from {when(SINCE)}: steps {', '.join(map(str, BUILD_STEPS))} -- the window and its launcher, the chat and its training, the navigator's sealed reading, the record assistant's rounds",
            ),
            (
                "Where it stands",
                f"{len(done)} of {len(STEPS)} steps measured done; the steps left are {', '.join(map(str, left))}",
            ),
            (
                "Read with",
                "Summary 02, the whole project in one place; Design 06, what this stretch built to",
            ),
        ]
    )

    # ------------------------------------------------------------------ 1
    doc.h1("1. Where it stands")
    stages = "; ".join(f"{s['stage']} {s['status']}" for s in STAGES)
    doc.p(
        f"{len(done)} of {len(STEPS)} steps are measured done, from the repository rather than recorded by hand. "
        f"The stages: {stages}. Every step that needed neither a partner nor the owner's own hand is finished."
    )
    doc.p(
        f"What is left waits on two things outside the code. Steps 1 and 7 need a partner's ledger and its contact log, "
        f"and gate G3 decides whether one comes: the owner set its horizon to {when(g3.get('horizon', ''))}. "
        "Step 17 is the owner's copy of everything, to be made at once now the work is done."
    )

    # ------------------------------------------------------------------ 2
    doc.h1("2. What the build finished")
    rows = []
    for k in BUILD_STEPS:
        v = STEPS.get(k, {})
        rows.append([str(k), v.get("phase", ""), TITLES.get(k, ""), v.get("status", "")])
    doc.table(
        ["Step", "Phase", "What it finishes", "Measured"],
        rows,
        (1.2, 1.4, 11.6, 2.4),
        bold_first_col=True,
    )
    checks = DESIGN.get("checks", {})
    trace = DESIGN.get("traceability", {})
    rows_traced = trace.get("rows", [])
    doc.p(
        f"Every test the design planned for its three revisions is written: {written} of {planned}. The design's own "
        f"checks pass, {sum(v is True for v in checks.values())} of {sum(isinstance(v, bool) for v in checks.values())}, and "
        f"{len(rows_traced) - len(trace.get('without_a_test', []))} of {len(rows_traced)} requirements trace to a "
        "component and a test."
    )

    # ------------------------------------------------------------------ 3
    doc.h1("3. Opening it, and what it does")
    launcher = UI.get("launcher", {})
    places = UI.get("navigation", [])
    inputs = UI.get("inputs", {})
    motion = UI.get("motion", {})
    doc.p(
        f"Double-click {launcher.get('file', 'Shironeko.cmd')}, in {launcher.get('where', 'the workspace folder')}. "
        f"It starts the window with no console -- {launcher.get('starts', '')} -- and every start and every "
        f"failure is written to the log, {launcher.get('log', '')}"
    )
    doc.table(
        ["Place", "Key", "What it is for"],
        [
            [
                p["place"],
                p["key"],
                next((s["for"] for s in UI.get("screens", []) if s["id"] == p["screen"]), ""),
            ]
            for p in places
        ],
        (3.2, 2.0, 11.4),
        bold_first_col=True,
    )
    doc.p(
        f"It reads invoice data of {inputs.get('types_read', '')} kinds -- files of every common type, a folder, a ZIP, or rows "
        f"pasted from a spreadsheet -- and declines {inputs.get('types_declined', '')} with what to export instead. "
        "A first cycle is four guided steps; Run stays disabled until every column the cycle needs is matched and every "
        "suggestion confirmed, and while another cycle holds the store."
    )
    doc.p(
        f"It moves: places slide in, cards rise and their rings fill, a running cycle shimmers, the chat shows it is "
        f"thinking. No animation lasts longer than {motion.get('longest_ms', '')} milliseconds, none holds a click, no "
        "number ever moves, and the window is still when Windows' own setting or its Motion switch asks."
    )

    # ------------------------------------------------------------------ 4
    doc.h1("4. The AI parts, measured")
    doc.p(
        "Each AI part was judged by a definition of a correct result written before it, on a development set it "
        "could be tuned on and a sealed set read once a round. A sealed figure is the fair one: it is how the part "
        "does on questions in words it was never shown."
    )
    cd, cs_, nav = CHAT.get("development", {}), CHAT.get("sealed", {}), CHAT.get("navigator", {})
    nd, ns = nav.get("development", {}), nav.get("sealed", {})
    gate = ASSIST.get("gate", {})
    measured = ASSIST.get("measured", {})
    ar, aa = (
        measured.get("sealed", {}).get("retrieval", {}),
        measured.get("sealed", {}).get("answers", {}),
    )
    f03 = CHAT.get("feasibility_03", {})
    doc.table(
        ["Part", "Development", "Sealed", "Judged by"],
        [
            [
                "The chat",
                f"{_share(cd.get('fully_correct'))} fully correct, {cd.get('questions', '')} questions",
                f"{_share(cs_.get('fully_correct'))} fully correct, {cs_.get('questions', '')} questions",
                "the right part answered, the right value, grounded in a query or a row, nothing sent",
            ],
            [
                "The navigator",
                f"{_share(nd.get('fully_correct'))} fully correct, {nd.get('routable', '')} requests",
                f"{_share(ns.get('fully_correct'))} fully correct, {ns.get('routable', '')} requests",
                "the right action, every value given filled, nothing invented, nothing run",
            ],
            [
                "The record assistant",
                f"{_share(measured.get('development', {}).get('answers', {}).get('correct_results'))} correct results",
                f"{_share(aa.get('correct_results'))} correct results; evidence in the first eight {_share(ar.get('evidence_at_k'))}",
                "the answer stated at its printed precision, cited, faithful -- or the record does not say",
            ],
            [
                "Feasibility 03, through the chat",
                f"lookups {_share(f03.get('lookups_right_share'))} right",
                f"computations {_share(f03.get('computations_right_share'))} right",
                "a lookup from its row, a computation by a query, each figure right",
            ],
        ],
        (3.4, 4.0, 4.6, 4.6),
        bold_first_col=True,
    )
    g = CHAT.get("gate", {})
    doc.p(
        f"The chat's router has one setting, tried at {', '.join(map(str, CHAT.get('setting', {}).get('tried', [])))}: "
        f"{g.get('adopted_because', '')}. The navigator kept its own: {nav.get('gate', {}).get('adopted_because', '')}. "
        f"Its code was fingerprinted at its sealed reading on {when(nav.get('read_on', ''))}; a test fails if it changes after."
    )
    doc.callout(
        f"The navigator reads every one of its own development requests right and {_share(ns.get('fully_correct'))} of the "
        "sealed ones. That gap is the honest measure of how far its rules reach beyond the words they were written from: "
        "it routes what it was taught well, and phrasing it was never shown far less well. The window shows a decline and "
        "the nearest actions rather than guessing, so a miss costs a click, never a wrong action.",
        label="Read this before trusting the Find box",
    )

    # ------------------------------------------------------------------ 5
    doc.h1("5. The record assistant's rounds")
    copies = ASSIST.get("gold_copies", {})
    moved = ASSIST.get("movement", {})
    doc.p(
        f"The record assistant's gate now decides once a round. Round {gate.get('round', '')} was decided on "
        f"{when(str(gate.get('decided', ''))[:10]) if gate.get('decided') else '--'}: {gate.get('sealed', {}).get('verdict', '')}. "
        "Every later run measures that configuration on the record as it stands and leaves the decision as it was."
    )
    doc.p(
        f"Before the sealed set is read, each run lists the passages that state each sealed answer, by the answer alone: "
        f"{copies.get('with_a_copy', '')} of {copies.get('golds', '')} sealed answers are stated somewhere in the record, in "
        f"{copies.get('copies', '')} passages. Each sealed figure is then set beside the last run's, and a movement names "
        f"its cause. This run: {len(moved.get('moved', {}))} figures moved"
        + (f", because {moved['cause']}." if moved.get("cause") else ".")
    )
    doc.p(
        "The README is indexed beside the documents, one passage a paragraph, so a question about how to use the tool "
        "finds the README's own answer."
    )

    # ------------------------------------------------------------------ 6
    doc.h1("6. Found on the way, and put right")
    found = [
        e
        for e in TL.get("events", [])
        if e.get("date", "") >= SINCE and e.get("kind") in ("finding", "correction")
    ]
    doc.bullets(
        [f"{when(e['date'])} -- {e['title']}. {e['outcome']}" for e in found] or ["Nothing."]
    )

    # ------------------------------------------------------------------ 7
    doc.h1("7. What remains, and why")
    doc.table(
        ["Step", "Phase", "What it waits on"],
        [
            [
                str(k),
                STEPS[k]["phase"],
                STEPS[k].get("retired")
                or STEPS[k].get("blocked")
                or STEPS[k].get("deferred")
                or "; ".join(STEPS[k].get("unmet", [])),
            ]
            for k in left
        ],
        (1.2, 1.4, 14.0),
        bold_first_col=True,
    )
    lookups = {k: v for k, v in cd.get("by_kind", {}).items() if k.startswith("lookup_")}
    right = sum(v["correct"] for v in lookups.values())
    asked = sum(v["questions"] for v in lookups.values())
    doc.p(
        f"For a next round, with a fresh sealed set: the chat answers {right} of its {asked} development lookups by an "
        "invoice's id, because an id written in several parts -- a vendor, a number and a system joined -- is not "
        "recognised as one; and the navigator's reach beyond its own phrasing, above. Both are measured, so a next round "
        "would show whether a change helped."
    )

    # ------------------------------------------------------------------ 8
    doc.h1("8. Health")
    rc = REC.get("counts", {})
    doc.kv_table(
        [
            ("Tests", health.get("H-1", {}).get("summary", "")),
            (
                "Lint and format",
                "clean" if health.get("H-2", {}).get("verdict") == "PASS" else "not clean",
            ),
            (
                "Repository health",
                f"{sum(h['verdict'] == 'PASS' for h in health.values())} of {len(health)} checks pass",
            ),
            (
                "The record of materials",
                f"{rc.get('checks', 0) - rc.get('findings', 0)} of {rc.get('checks', 0)} audit checks pass, over {rc.get('tracked_materials', '')} tracked materials"
                if rc
                else "--",
            ),
            ("Releases", f"{len(ROAD.get('history', []))} commits in the change record"),
        ]
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
