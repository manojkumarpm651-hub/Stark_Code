# ruff: noqa: E501
"""Build 'Design-03-The-Complete-Design.docx'.

The design in one document: who uses the tool and how, what it must meet, how it is built, in
what order a cycle runs, where its files go, which settings a team can change and where each
default came from, the qualities it must hold, the decisions behind it, the flaws found in it and
how each is answered, how it is tested, and how it is installed. Design 01 keeps the reasoning
and Design 02 every interface; this is the whole of it, read from the same register so the three
cannot disagree.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_03.py"
"""

from __future__ import annotations

import json

from docx.shared import Cm
from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import stage_status

OUT = PROJECT_ROOT / "docs" / "design" / "Design-03-The-Complete-Design.docx"
D = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
REQ = {r["id"]: r for r in D["requirements"]}
COMP = {c["id"]: c for c in D["components"]}
STATE = {
    "exists": "exists, tested",
    "extends": "exists, extended",
    "moves": "exists in a script, moves into the package",
    "new": "new",
}


def _short(v, n: int = 110) -> str:
    s = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
    return s if len(s) <= n else s[: n - 3] + "..."


def build() -> None:
    doc = Doc(footer_label="Design 03")
    rc, fc = D.get("requirement_counts_at_design", D["requirement_counts"]), D["flaw_counts"]
    now, build = D["requirement_counts"], D.get("build", {})
    changed = [c for c in D["components"] if c["state"] != "exists"]
    planned = sum(len(c.get("tests", [])) for c in D["components"])
    design_stage = next(s for s in stage_status() if s["stage"] == "design")
    choices = D.get("owner_choices", {"D-1": D["delivery"]["owner_choice"]})
    owners = [x for x in D["decisions"] if x["owner"]]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 03", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "The complete design: what is built, for whom, and how it is checked",
        size=13,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", when(D["generated"])),
            (
                "What this is",
                "The whole design in one document. Design 01 keeps the reasoning behind the "
                "architecture and Design 02 every interface; this adds who uses the tool and how, "
                "the order a cycle runs in, where its files go, every setting and where its default "
                "came from, the qualities it must hold, how it is tested and installed -- and the "
                "flaws found in it, each with its answer. All of it is read from the design register.",
            ),
            (
                "The design in one line",
                "A collections work list a finance team runs on its own ledger every collections "
                "cycle -- a local batch tool, by the owner's choice -- ranked to save collector "
                "time, that decides for itself when to recalibrate and retrain, keeps a sealed "
                "record of what it said, and can measure whether acting on it works; reached through "
                "a window or the command line, with an assistant over the project's record and a "
                "navigator around the window.",
            ),
            (
                "In numbers",
                f"{len(D['requirements'])} requirements ({rc['met']} met, {rc['to design']} to design, "
                f"{rc['waits on a partner']} waiting on a partner); {len(D['components'])} components, "
                f"{len(changed)} of them new, moved or extended; {len(D['decisions'])} decisions; "
                f"{len(D['flaws'])} flaws found ({fc['by_answer']['fixed']} fixed, "
                f"{fc['by_answer']['mitigated']} mitigated, {fc['by_answer']['accepted']} accepted); "
                f"{planned} planned tests.",
            ),
            (
                "Since the build",
                (
                    f"step {build['step']} built the {len(build['components'])} parts the design specified "
                    f"and wrote {build['planned_tests_written']} of its {build['planned_tests']} planned tests; "
                    f"{now['met']} requirements are now met and {now['waits on a partner']} waits on a partner."
                )
                if build
                else "not built yet",
            ),
            (
                "The design stage",
                design_stage["status"]
                + (f" -- {design_stage['closed']}" if design_stage["closed"] else "")
                + (
                    f" -- first closed {design_stage['first_closed']}; re-opened {design_stage['reopened']}"
                    if design_stage.get("reopened")
                    else ""
                )
                + ".",
            ),
            (
                "The owner's decisions",
                "; ".join(
                    f"{x['id']}: {c['chosen']}, {when(c['on'])}"
                    if (c := choices.get(x["id"]))
                    else f"{x['id']}: waiting"
                    for x in owners
                )
                + ".",
            ),
        ]
    )
    doc.h2("Contents")
    sections = [
        "What it is for",
        "Who uses it",
        "How it is used",
        "What it must meet",
        "The architecture",
        "One cycle, in order",
        "The parts, specified",
        "The data",
        "Settings, and where each default came from",
        "Qualities it must hold",
        "The decisions",
        "Flaws found, and how the design answers them",
        "How it is tested",
        "The review",
        "Installing and running it",
        "What the design does not settle",
        "Terms",
    ]
    doc.numbered(sections)
    doc.page_break()
    n = iter(range(1, len(sections) + 1))

    # ---------------------------------------------------------------- purpose
    doc.h1(f"{next(n)}. What it is for")
    for b in D["baseline"]:
        doc.h3(b["stage"][0].upper() + b["stage"][1:])
        doc.p(b["settled"])

    # ---------------------------------------------------------------- users
    doc.h1(f"{next(n)}. Who uses it")
    doc.table(
        ["Who", "What they do", "What they need from it"],
        [[u["who"], u["does"], u["needs"]] for u in D["users"]],
        [3.2, 6.4, 7.4],
    )

    # ---------------------------------------------------------------- journeys
    doc.h1(f"{next(n)}. How it is used")
    for j in D["journeys"]:
        doc.h3(f"{j['name']} -- {j['who']}")
        doc.numbered(j["steps"])
        doc.p(
            "Components: " + ", ".join(f"{c} {COMP[c]['name']}" for c in j["components"]),
            size=8.5,
            color=GREY,
        )

    # ---------------------------------------------------------------- requirements
    doc.h1(f"{next(n)}. What it must meet")
    doc.p(
        "Each requirement is addressed to the register field, constant or test that set it, and "
        "traced to the components that serve it and the tests -- written or planned -- that prove it. "
        "A status the build changed says what it was when the design stage closed; it reads as met "
        "only once every test the build cites for it exists."
    )
    rows = {x["requirement"]: x for x in D["traceability"]["rows"]}
    doc.table(
        ["ID", "Requirement", "Kind", "Status", "Served by", "Tests"],
        [
            [
                r["id"],
                r["need"],
                r["kind"],
                r["status"]
                if r["status"] == r.get("at_design", r["status"])
                else f"{r['status']} (step {r['built_in_step']}; was {r['at_design']})",
                ", ".join(r["served_by"]),
                f"{len(rows[r['id']]['tests_written'])} written, {len(rows[r['id']]['tests_planned'])} planned",
            ]
            for r in D["requirements"]
        ],
        [1.1, 7.4, 1.8, 1.8, 2.2, 2.7],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- architecture
    doc.h1(f"{next(n)}. The architecture")
    doc.d.add_picture(str(PROJECT_ROOT / D["figure"]), width=Cm(17.0))
    doc.p("Figure 1. The operating cycle.", italic=True, size=9, color=GREY)
    if D.get("figure_window"):
        doc.d.add_picture(str(PROJECT_ROOT / D["figure_window"]), width=Cm(16.5))
        doc.p(
            "Figure 2. Around the cycle: the window and the two assistants (phase D2).",
            italic=True,
            size=9,
            color=GREY,
        )
    doc.table(
        ["ID", "Component", "What it does", "State", "Serves"],
        [
            [c["id"], c["name"], c["does"], STATE[c["state"]], ", ".join(c["serves"])]
            for c in D["components"]
        ],
        [1.1, 1.7, 8.6, 3.0, 2.6],
        font_pt=8,
    )

    # ---------------------------------------------------------------- sequence
    doc.h1(f"{next(n)}. One cycle, in order")
    doc.table(
        ["Step", "What happens", "Components"],
        [[s["step"], s["does"], ", ".join(s["components"])] for s in D["sequence"]],
        [2.0, 12.0, 3.0],
        font_pt=8.5,
    )
    doc.d.add_picture(str(PROJECT_ROOT / D["figure_schedule"]), width=Cm(16.5))
    doc.p(
        f"Figure {3 if D.get('figure_window') else 2}. The scheduler's decision, taken before every cycle scores.",
        italic=True,
        size=9,
        color=GREY,
    )

    # ---------------------------------------------------------------- parts
    doc.h1(f"{next(n)}. The parts, specified")
    doc.p(
        "The components that are new, move into the package or extend existing code, as Design 02 "
        "specifies them, with the rules the flaw check added. Rules marked FL- answer a flaw in "
        "section 12."
    )
    for c in changed:
        doc.h3(f"{c['id']} {c['name']} -- {STATE[c['state']]}")
        doc.p(f"Lives in: {c.get('module', '')}", size=9, color=GREY)
        doc.table(
            ["Interface", "What it does"],
            [[x["signature"], x["does"]] for x in c.get("interface", [])],
            [8.5, 8.5],
            font_pt=7.5,
        )
        doc.bullets(c.get("behaviour", []))
        if c.get("refuses"):
            doc.p("Refuses: " + "; ".join(c["refuses"]) + ".", size=9)
        doc.p(
            f"Proved by {len(c.get('tests', []))} tests, written or planned: "
            + ", ".join(t["name"] for t in c.get("tests", []))
            + ".",
            size=8,
            color=GREY,
        )

    # ---------------------------------------------------------------- data
    doc.h1(f"{next(n)}. The data")
    inp = D["contracts"]["input"]
    doc.h3("In: the ledger a team exports")
    doc.kv_table(
        [
            ("Required", ", ".join(inp["required"])),
            ("Derived when absent", ", ".join(inp["derivable"])),
            ("Optional", ", ".join(inp["optional"])),
        ]
    )
    doc.h3("Out: the work list")
    doc.p(", ".join(D["contracts"]["output"]["columns"]) + ".", size=9)
    for key, title in (("contact_log", "The contact log"), ("cycle_store", "A cycle's record")):
        doc.h3(title)
        doc.table(
            ["Field", "What it holds"],
            [[f["field"], f["means"]] for f in D["contracts"][key]],
            [4.0, 13.0],
            font_pt=8.5,
        )
    doc.h3("Where the files go")
    doc.table(
        ["Path in the store", "What it holds"],
        [[s["path"], s["holds"]] for s in D["store_layout"]],
        [5.5, 11.5],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- config
    doc.h1(f"{next(n)}. Settings, and where each default came from")
    doc.table(
        ["Setting", "Default", "Who may change it", "Source"],
        [
            [
                c["setting"],
                c["default"],
                c["changed_by"],
                f"{c['source']} = {_short(c['source_value'], 70)}",
            ]
            for c in D["config"]
        ],
        [4.4, 2.6, 2.6, 7.4],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- qualities
    doc.h1(f"{next(n)}. Qualities it must hold")
    doc.table(
        ["Quality", "What it means here", "Requirements", "Flaws it answers"],
        [
            [
                q["quality"],
                q["requirement"],
                ", ".join(q["requirements"]) or "--",
                ", ".join(q["flaws"]) or "--",
            ]
            for q in D["nfrs"]
        ],
        [2.6, 10.0, 2.2, 2.2],
        font_pt=8,
    )

    # ---------------------------------------------------------------- decisions
    doc.h1(f"{next(n)}. The decisions")
    doc.p(
        "Each with its options, evidence and reversal condition in full in Design 01; here, what was decided and what it constrains."
    )
    doc.table(
        ["ID", "Question", "Decided", "Constrains"],
        [
            [x["id"], x["question"], x["decided"], ", ".join(x["governs"]) or "the project"]
            for x in D["decisions"]
        ],
        [1.1, 4.4, 9.5, 2.0],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- flaws
    doc.h1(f"{next(n)}. Flaws found, and how the design answers them")
    checked = [f for f in D["flaws"] if not f.get("found")]
    later = [f for f in D["flaws"] if f.get("found") and not f.get("revision")]
    revised = [
        (rev, [f for f in D["flaws"] if f.get("revision") == rev["id"]])
        for rev in D.get("revisions", [])
    ]
    doc.p(
        "A design can trace every requirement to a component and a test and still fail in use. "
        f"Reading each component against the code it extends and the evidence it rests on found "
        f"{len(checked)}"
        + (
            f", building it found {len(later)} more ({', '.join(f['id'] for f in later)})"
            if later
            else ""
        )
        + "".join(
            f", {'and ' if i == len(revised) - 1 else ''}phase {rev['id']}'s check of "
            f"{rev['checked']} found {len(fs)} ({fs[0]['id']} to {fs[-1]['id']})"
            for i, (rev, fs) in enumerate(revised)
            if fs
        )
        + f": {fc['by_severity']['high']} high, {fc['by_severity']['medium']} medium "
        f"and {fc['by_severity']['low']} low in severity. Each is answered in the design, with the "
        "rule that fixes it and the test that proves the rule."
    )
    doc.table(
        ["ID", "Flaw", "Kind", "Severity", "Where", "Answer"],
        [
            [f["id"], f["title"], f["category"], f["severity"], ", ".join(f["where"]), f["answer"]]
            for f in D["flaws"]
        ],
        [1.2, 7.6, 2.0, 1.6, 2.2, 2.4],
        font_pt=7.5,
    )
    for f in D["flaws"]:
        doc.h3(f"{f['id']}. {f['title']}")
        if f.get("revision"):
            doc.p(f"Found in phase {f['revision']}: {f['found']}.", size=9, color=GREY)
        elif f.get("found"):
            doc.p(f"Found after the design stage closed: {f['found']}.", size=9, color=GREY)
        doc.p(f["what_goes_wrong"])
        rows = [("Answer", f["answer"])]
        if f["rules"]:
            rows.append(
                ("Fixed by", " ".join(f"{r['component']}: {r['rule']}" for r in f["rules"]))
            )
        if f["tests"]:
            rows.append(
                ("Proved by", "; ".join(f"{t['name']} ({t['component']})" for t in f["tests"]))
            )
        if f.get("residual"):
            rows.append(("What remains", f["residual"]))
        if f.get("reason"):
            rows.append(("Why accepted", f["reason"]))
        doc.kv_table(rows, font_pt=8.5)

    # ---------------------------------------------------------------- tests
    doc.h1(f"{next(n)}. How it is tested")
    doc.table(
        ["Layer", "What it proves", "Where", "When it runs"],
        [[t["layer"], t["proves"], t["where"], t["runs"]] for t in D["test_strategy"]],
        [2.2, 5.4, 6.0, 3.4],
        font_pt=8,
    )
    tr = D["traceability"]
    doc.p(
        f"{len(tr['rows']) - len(tr['without_a_test'])} of {len(tr['rows'])} requirements trace to a "
        f"component and a test; {planned} tests are planned for the build."
    )

    # ---------------------------------------------------------------- review
    doc.h1(f"{next(n)}. The review")
    rv = D["review"]
    doc.table(
        ["Check", "What it asks", "Verdict"],
        [[c["id"], c["what"], c["verdict"]] for c in rv["checks"]],
        [1.4, 13.6, 2.0],
        font_pt=8,
    )
    if rv["notes"]:
        doc.p("For the build:", bold=True)
        doc.bullets(rv["notes"])

    # ---------------------------------------------------------------- deployment
    doc.h1(f"{next(n)}. Installing and running it")
    doc.bullets(D["deployment"])

    # ---------------------------------------------------------------- open
    doc.h1(f"{next(n)}. What the design does not settle")
    doc.table(
        ["What", "Why", "Waits on"],
        [[o["item"], o["why"], o["waits_on"]] for o in D["open"]],
        [4.0, 9.0, 4.0],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- glossary
    doc.h1(f"{next(n)}. Terms")
    doc.table(
        ["Term", "Means"],
        [[g["term"], g["means"]] for g in D["glossary"]],
        [4.0, 13.0],
        font_pt=8.5,
    )

    doc.p(
        f"Generated from reports/b2b7/design/design.json on {D['generated']}.", size=8.5, color=GREY
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
