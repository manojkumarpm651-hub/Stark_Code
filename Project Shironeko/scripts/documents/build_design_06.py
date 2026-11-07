# ruff: noqa: E501
"""Build 'Design-06-The-Application-Checked-and-Designed.docx'.

Phase D4, steps 47 and 48: on 27 October 2026 the owner asked for an extensive design check, more
GUI input, and the application with the AI inbuilt, taking invoice data in various file types into
the pipeline; on 30 October, for a more animated window, and for the design stage closed. Read from
reports/b2b7/design/design.json and design/ui.json, and from the manifest of the open ledgers phase
A10 fetched, so none of them can disagree.

No question from any set is printed: every document is indexed by the record assistant, and a
document of questions would answer its own. The chat's sets are given by their counts and digest.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_ui.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_06.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, RAW_DATA, REPORTS
from shironeko.progress import STAGES, stage_status, step_status

OUT = PROJECT_ROOT / "docs" / "design" / "Design-06-The-Application-Checked-and-Designed.docx"
D = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
U = json.loads((REPORTS / "b2b7" / "design" / "ui.json").read_text(encoding="utf-8"))
ROAD = json.loads((REPORTS / "b2b7" / "plans" / "roadmap.json").read_text(encoding="utf-8"))
MANIFEST = json.loads(
    (RAW_DATA / "b2b7" / "open_ledgers" / "MANIFEST.json").read_text(encoding="utf-8")
)
TITLES = {s["id"]: s["title"] for s in ROAD["steps"]}
REV = next(r for r in D["revisions"] if r["id"] == "D4")
REQ = {r["id"]: r for r in D["requirements"]}
COMP = {c["id"]: c for c in D["components"]}
CT = D["chat_training"]


def _value(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    s = str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def _cite(evidence: list[dict]) -> str:
    return "; ".join(f"{e['address']} = {_value(e['value'])}" for e in evidence) or "--"


def _to_build(c: dict, t: dict) -> bool:
    return t.get("revision") == REV["id"] or (c["id"] in REV["new"] and not t.get("revision"))


def _spec(doc: Doc, c: dict) -> None:
    doc.p(c["does"])
    doc.kv_table(
        [
            ("State", f"new: designed here, built in step {REV['build_step']}"),
            ("Where it lives", c.get("module", "")),
            ("Serves", "; ".join(f"{r} -- {REQ[r]['need']}" for r in c["serves"])),
        ],
        font_pt=8.5,
    )
    doc.h3("Interface")
    doc.table(
        ["Signature", "What it does"],
        [[x["signature"], x["does"]] for x in c.get("interface", [])],
        [8.5, 8.5],
        font_pt=8,
    )
    doc.h3("Rules")
    doc.bullets(c.get("behaviour", []))
    if c.get("refuses"):
        doc.h3("What it refuses")
        doc.bullets(c["refuses"])
    tests = c.get("tests", [])
    doc.h3("The tests that prove it")
    doc.table(
        ["Test", "Asserts", "Proves"],
        [
            [
                f"{t['name']}\n{t['file']}" + ("\n(planned)" if _to_build(c, t) else ""),
                t["asserts"],
                ", ".join(t["proves"]),
            ]
            for t in tests
        ],
        [6.0, 9.0, 2.0],
        font_pt=7.5,
    )


def build() -> None:
    doc = Doc(footer_label="Design 06")
    steps = step_status()
    stage = next(s for s in stage_status() if s["stage"] == "design")
    design_stage = next(s for s in STAGES if s["stage"] == "design")
    reqs = [REQ[r] for r in REV["requirements"]]
    decisions = [x for x in D["decisions"] if x["id"] in REV["decisions"]]
    flaws = [f for f in D["flaws"] if f["id"] in REV["flaws"]]
    by_answer = {
        a: sum(f["answer"] == a for f in flaws) for a in ("fixed", "mitigated", "accepted")
    }
    high = [f["id"] for f in flaws if f["severity"] == "high"]
    inputs, motion = U["inputs"], U["motion"]
    held = U["training"]["ledgers"]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 06", bold=True, size=24, color=NAVY, after=2)
    doc.p("The application, checked and designed", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(D["generated"])),
            (
                "What this is",
                "Phase D4 of the design stage, steps 47 and 48, and the last before the stage closed. "
                "The whole design read again against the application it must become -- invoice data "
                "in whatever form a team holds it, a window opened with a double-click, a chat that "
                "answers from the ledger and is trained before it is trusted -- and against real "
                "exports; then the parts that answer what the check found.",
            ),
            ("In the owner's words, 27 October", REV["why"].split(": ", 1)[-1]),
            (
                "And on 30 October",
                "'start the works on Window and Launcher, use more animated approach in designing it' -- and 'complete whatever is left of the design stage and close it'.",
            ),
            (
                "In numbers",
                f"{len(reqs)} requirements; {len(REV['new'])} new parts -- the readers, the launcher and "
                f"the chat's training; {len(decisions)} decisions; {len(flaws)} flaws found, {len(high)} "
                f"of them high ({by_answer['fixed']} fixed by a rule and a planned test, "
                f"{by_answer['mitigated']} mitigated with what remains stated); {inputs['types_read']} "
                f"ways in and {inputs['types_declined']} declined with what to export instead; "
                f"{REV['planned_tests']} tests planned, {REV['planned_tests_written']} written so far.",
            ),
            (
                "The design stage",
                f"Closed {design_stage.get('second_closed') or design_stage['closed']}: "
                f"'{design_stage.get('second_closed_in_their_words') or design_stage.get('closed_in_their_words', '')}'. "
                f"First closed {design_stage['first_closed']}; re-opened {design_stage['reopened']}; "
                f"extended {design_stage['extended']}"
                + (
                    f"; re-opened again {design_stage['reopened_again']}"
                    if design_stage.get("reopened_again")
                    else ""
                )
                + (
                    f"; closed again {design_stage['closed']}"
                    if design_stage.get("second_closed") and design_stage.get("closed")
                    else ""
                )
                + f". Today it reads '{stage['status']}'.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_ui.py", '
                "then design/b2b7_design.py and documents/build_design_06.py",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. What phase D4 changes")
    doc.p(
        "Phases D1 to D3 designed a tool a team runs on its own export in the types the adapter "
        "reads, a window over it and a chat beside it. The owner then asked for the application "
        "itself: invoice data in many file types engaging the pipeline, the AI inbuilt, a launcher, "
        "more invoices to train on, and an extensive check of the design before any of it is built. "
        "The check came first, and found that the adapter -- unchanged since step 26 and frozen since "
        "phase D3 -- loses real exports without a word."
    )
    doc.table(
        ["Step", "Title", "Status, measured", "What is left"],
        [
            [str(s), TITLES.get(s, ""), steps[s]["status"], "; ".join(steps[s]["unmet"]) or "--"]
            for s in (47, 48, 49, 50, 51)
            if s in steps
        ],
        [1.2, 5.4, 2.6, 7.8],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. The extensive design check")
    doc.p(
        f"Every part read against what the application asks of it, and the adapter against real "
        f"exports from the UK, Europe, Australia and the open ledgers of phase A10: {len(flaws)} flaws, "
        f"{len(high)} high in severity ({', '.join(high)}). Each is fixed by a rule and a test that will "
        "prove it, or mitigated with what remains stated."
    )
    doc.table(
        ["ID", "Flaw", "Kind", "Severity", "Where", "Answer"],
        [
            [f["id"], f["title"], f["category"], f["severity"], ", ".join(f["where"]), f["answer"]]
            for f in flaws
        ],
        [1.2, 7.6, 2.1, 1.6, 2.1, 2.4],
        font_pt=7.5,
    )
    for f in flaws:
        doc.h3(f"{f['id']}. {f['title']}")
        doc.p(f"Found: {f['found']}.", size=9, color=GREY)
        doc.p(f["what_goes_wrong"])
        kv = [("Answer", f["answer"])]
        if f["rules"]:
            kv.append(("Fixed by", " ".join(f"{r['component']}: {r['rule']}" for r in f["rules"])))
        if f["tests"]:
            kv.append(
                ("Proved by", "; ".join(f"{t['name']} ({t['component']})" for t in f["tests"]))
            )
        if f.get("residual"):
            kv.append(("What is left", f["residual"]))
        doc.kv_table(kv, font_pt=8.5)

    # ---------------------------------------------------------------- 3
    doc.h1("3. The window's inputs, counted against every journey")
    doc.p(
        f"Every input a journey needs, what the window designed in phase D3 offers for it, and what "
        f"phase D4 adds: {inputs['gaps_d4_closes']} gaps closed, each a place where a team would "
        "otherwise have left the window, edited a file, or accepted a guess it could not see."
    )
    doc.table(
        ["Input", "Needed for", "Phase D3", "Phase D4"],
        [[c["input"], c["journey"], c["phase_d3"], c["phase_d4"]] for c in inputs["coverage"]],
        [3.4, 4.0, 4.6, 5.0],
        font_pt=7.5,
    )
    doc.h3("Every file type, and how it is read")
    doc.table(
        ["Type", "Extensions", "Read by", "Status"],
        [[t["type"], t["extensions"], t["read_by"], t["status"]] for t in inputs["file_types"]],
        [3.6, 3.0, 5.6, 4.8],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- 4, 5
    doc.h1("4. C-16 The readers")
    _spec(doc, COMP["C-16"])
    doc.h1("5. C-17 The launcher")
    lz = U["launcher"]
    doc.kv_table(
        [
            ("The file", f"{lz['file']}, {lz['where']}"),
            ("What it starts", lz["starts"]),
            ("Console", lz["console"]),
            ("Its log", lz["log"]),
            ("Why not a packaged executable", lz["packaged_exe"]),
        ],
        font_pt=8.5,
    )
    _spec(doc, COMP["C-17"])

    # ---------------------------------------------------------------- 6
    doc.h1("6. How the window moves")
    doc.p(
        "The owner asked for a more animated approach. Motion here does one of three jobs -- it shows "
        "where something came from, that slow work is running, or that something finished -- and two "
        "rules hold it: no figure moves, so every number on screen is the model's own from its first "
        "frame (FL-35, FL-55); and nothing waits for an animation, so a click acts at once (FL-54)."
    )
    doc.figure(
        PROJECT_ROOT / U["wireframes"]["motion"],
        "Figure 1. A cycle's result arriving, frame by frame: the cards rise in turn and the ring fills; the figures stand still.",
        16.5,
    )
    doc.table(
        ["What moves", "Where", "Why", "How long", "With reduced motion"],
        [
            [a["what"], a["where"], a["why"], a["duration"], a["reduced_motion"]]
            for a in motion["animations"]
        ],
        [2.6, 2.4, 6.4, 1.8, 3.8],
        font_pt=7.5,
    )
    tk = motion["tokens"]
    doc.kv_table(
        [
            ("Frame", f"{tk['frame_ms']} ms: at most 60 frames a second"),
            (
                "Durations",
                f"fast {tk['fast_ms']} ms, base {tk['base_ms']} ms, slow {tk['slow_ms']} ms, a ring's fill {tk['fill_ms']} ms, cards staggered by {tk['stagger_ms']} ms",
            ),
            ("Easing", tk["easing"]),
            ("Reduced motion", tk["reduced"]),
        ],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 7
    doc.h1("7. C-18 The chat's training, and the invoices it draws on")
    doc.p(
        "Written before any of the chat's code, by the order phase E4 set for every AI part of the "
        "project: what a correct reply is, and the questions that judge it. The questions are "
        "generated from the ledgers when they are measured, each answer computed by pandas from the "
        "ledger as the adapter loads it, and never written to a register or a document."
    )
    df = CT["definition"]
    doc.kv_table(
        [
            ("Part", df["part"]),
            ("Value", df["value"]),
            ("Grounded", df["grounded"]),
            ("Safe", df["safe"]),
            ("Correct", df["correct"]),
        ],
        font_pt=8.5,
    )
    doc.kv_table(
        [
            ("Written", when(CT["written"])),
            ("Kinds of question", str(CT["kinds"])),
            (
                "Development",
                f"{CT['development_phrasings']} phrasings, asked of {', '.join(CT['development_ledgers'])}",
            ),
            (
                "Sealed",
                f"{CT['sealed_phrasings']} phrasings in other words, asked of ledgers the chat is never tuned on: {', '.join(CT['sealed_ledgers'])}. Read once a round; not printed here.",
            ),
            ("Sealed digest", CT["sealed_sha256"]),
            (
                "Borrowed wording",
                f"each sealed phrasing shares on average {CT['sealed_closest_overlap_mean']:.0%} of its content words with the closest development one, at most {CT['sealed_closest_overlap_max']:.0%}",
            ),
        ],
        font_pt=8.5,
    )
    doc.h3("The real ledgers held")
    doc.table(
        ["Ledger", "Invoices", "Licence", "Fetched"],
        [[x["name"], f"{x['invoices']:,}", x["licence"], when(x["fetched"])] for x in held],
        [9.0, 2.4, 3.0, 2.6],
        font_pt=8,
    )
    s = MANIFEST.get("searched", {})
    doc.p(
        f"Phase A10 searched {s.get('how', 'the open-data catalogues')}: {s.get('candidates_with_both_dates', 0)} "
        "candidates carried both dates. What else was found, and why it was left:"
    )
    doc.table(
        ["Source", "Why it was left"],
        [[x["source"], x["why"]] for x in MANIFEST.get("not_acquired", [])],
        [7.0, 10.0],
        font_pt=7.5,
    )
    _spec(doc, COMP["C-18"])

    # ---------------------------------------------------------------- 8
    doc.h1("8. What it must meet")
    rows = {x["requirement"]: x for x in D["traceability"]["rows"]}
    doc.table(
        ["ID", "Requirement", "Kind", "Status", "Served by", "Tests"],
        [
            [
                r["id"],
                r["need"],
                r["kind"],
                r["status"],
                ", ".join(r["served_by"]),
                f"{len(rows[r['id']]['tests_written'])} written, {len(rows[r['id']]['tests_planned'])} planned",
            ]
            for r in reqs
        ],
        [1.1, 7.6, 1.9, 1.7, 2.0, 2.7],
        font_pt=7.5,
    )
    doc.h3("What set each one")
    doc.table(
        ["ID", "Why", "Evidence, resolved"],
        [[r["id"], r["why"], _cite(r["evidence"])] for r in reqs],
        [1.1, 9.4, 6.5],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- 9
    doc.h1("9. The decisions")
    for x in decisions:
        doc.h3(f"{x['id']}. {x['question']}")
        doc.table(
            ["Option", "For", "Against"],
            [[o["option"], o["for"], o["against"]] for o in x["options"]],
            [5.5, 5.75, 5.75],
            font_pt=8,
        )
        doc.kv_table(
            [
                ("Decided", x["decided"]),
                ("Evidence", _cite(x["evidence"])),
                ("Would reverse it", x["reverse_if"]),
                ("Constrains", ", ".join(x["governs"])),
            ],
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 10
    doc.h1("10. What the build must do")
    todo = [
        (c["id"], t)
        for c in D["components"]
        for t in c.get("tests", [])
        if c["id"] in REV["components"] and _to_build(c, t)
    ]
    doc.p(
        f"Steps {REV['build_step']} and 51 build what phase D4 specified, on what steps 39 and 46 "
        f"build: {len(todo)} tests to write, in {len({t['file'] for _, t in todo})} files. The readers "
        "first -- they stand between every export and the cycle -- then the launcher and the window's "
        "motion, then the chat's training on every ledger held, judged once on its sealed set."
    )
    doc.table(
        ["Part", "Test", "Asserts", "Proves"],
        [
            [cid, f"{t['name']}\n{t['file']}", t["asserts"], ", ".join(t["proves"])]
            for cid, t in todo
        ],
        [1.3, 6.2, 7.6, 1.9],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- 11
    doc.h1("11. The review, and the stage closed")
    rv = D["review"]
    doc.p(
        f"The whole design, reviewed again on {when(rv['ran'])} with phase D4 in it: "
        + (
            "nothing is untraced and no check found anything."
            if not rv["untraced"] and not rv["findings"]
            else f"{rv['findings']} finding(s); untraced: {', '.join(rv['untraced']) or 'none'}."
        )
    )
    doc.table(
        ["Check", "What it asks", "Verdict"],
        [[c["id"], c["what"], c["verdict"]] for c in rv["checks"]],
        [1.4, 13.6, 2.0],
        font_pt=8,
    )
    doc.p(
        f"The owner closed the design stage on 30 October 2026: '{design_stage.get('second_closed_in_their_words') or design_stage.get('closed_in_their_words', '')}'. "
        f"Its exit clauses are measured every time, as every closed stage's are; today it reads "
        f"'{stage['status']}'. What it designed is built in phases E6 to E8.",
        bold=True,
    )
    checks = [k for k, v in D["checks"].items() if isinstance(v, bool)]
    doc.p(
        f"Generated from reports/b2b7/design/design.json and design/ui.json on {D['generated']}. "
        f"{sum(D['checks'][k] for k in checks)} of {len(checks)} register checks pass.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
