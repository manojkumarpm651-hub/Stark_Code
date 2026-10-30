# ruff: noqa: E501
"""Build 'Design-01-Solution-Requirements-Architecture-and-Decisions.docx'.

The first design document: what the closed analysis stages hand over to. Every figure is read
from reports/b2b7/design/design.json, which resolves each one from the register that measured
it; step status is measured live by shironeko.progress.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_01.py"
"""

from __future__ import annotations

import json

from docx.shared import Cm
from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import STAGES, carried_forward, step_status

OUT = (
    PROJECT_ROOT
    / "docs"
    / "design"
    / "Design-01-Solution-Requirements-Architecture-and-Decisions.docx"
)
D = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
ROAD = json.loads((REPORTS / "b2b7" / "plans" / "roadmap.json").read_text(encoding="utf-8"))
TITLES = {s["id"]: s["title"] for s in ROAD["steps"]}
COMP = {c["id"]: c for c in D["components"]}
DESIGN_PHASES = next(s["phases"] for s in STAGES if s["stage"] == "design")


def _value(v) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:,.4g}" if abs(v) < 1000 else f"{v:,.0f}"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, list):
        return "none" if not v else ", ".join(str(x) for x in v)
    s = str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def _cite(evidence: list[dict]) -> str:
    return "; ".join(f"{e['address']} = {_value(e['value'])}" for e in evidence) or "--"


def build() -> None:
    doc = Doc(footer_label="Design 01")
    # the design stage's record: requirements as the stage closed them, before the build met them
    rc, cc = D.get("requirement_counts_at_design", D["requirement_counts"]), D["component_counts"]
    choices = D.get("owner_choices", {"D-1": D["delivery"]["owner_choice"]})
    owners = [x for x in D["decisions"] if x["owner"]]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "The solution, designed: requirements, architecture and decisions",
        size=13,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", when(D["generated"])),
            (
                "What this is",
                "The first document of the design stage. On 20 October 2026 the owner closed problem "
                "statement, data planning and requirement analysis, with every exit clause measured as "
                "holding. This is what those stages hand over to: the requirements the solution must "
                "meet, the operating cycle that meets them, the contracts between its parts, and the "
                "decisions that shape it.",
            ),
            (
                "The design in one line",
                "A collections work list a finance team runs on its own ledger every collections "
                "cycle, ranked to save collector time, that decides for itself when to recalibrate "
                "and retrain, remembers what it said, and can measure whether acting on it works.",
            ),
            (
                "What it rests on",
                f"{len(D['requirements'])} requirements -- {rc['met']} met by code a test already proves, "
                f"{rc['to design']} for this design to meet, {rc['waits on a partner']} waiting on a partner -- "
                "each addressed to the register field, constant or test that set it.",
            ),
            (
                "What it reuses and what it adds",
                f"{len(D['components'])} components: {cc['exists']} exist as they are, {cc['extends']} are "
                f"extended, {cc['moves']} moves from a script into the package, and {cc['new']} are new.",
            ),
            (
                "The owner's decisions",
                " ".join(
                    f"{x['id']}, {x['question'][0].lower() + x['question'][1:]} {x['decided']}"
                    for x in owners
                ),
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. What the analysis settled")
    doc.p(
        "Three stages are closed. Each settled something the design can now take as given, and "
        "each handed on what it could not finish. The figures below are resolved from the "
        "registers when this document is generated, not copied into it."
    )
    for b in D["baseline"]:
        doc.h3(b["stage"][0].upper() + b["stage"][1:])
        doc.p(b["settled"])
    doc.h3("Handed on unfinished")
    cf = carried_forward()
    doc.table(
        ["Step", "Title", "Why it is not done"],
        [[str(c["step"]), TITLES.get(c["step"], ""), c["why"]] for c in cf],
        [1.4, 5.6, 10.0],
    )
    doc.p(
        "None of these blocks design. Steps 1 and 7 need a partner's ledger and collections team; "
        "step 17 is the owner's copy of the data that cannot be fetched again. The design carries "
        "them as interfaces -- a partner's export goes through the same ingest as anyone's, and "
        "the contact log exists before anyone fills it.",
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. Requirements the design must meet")
    doc.p(
        "The analysis left its requirements in six places: the roadmap's definitions of done, three "
        "audits, the cost case, the trial protocol, and the docstrings of code that already meets "
        "some of them. Consolidating them is the hand-off from requirement analysis to design. Each "
        "is addressed to what set it; where it is met, the test that proves it is named."
    )
    doc.table(
        ["ID", "Requirement", "Status", "Served by", "Proven by"],
        [
            [
                r["id"],
                r["need"],
                r.get("at_design", r["status"]),
                ", ".join(r["served_by"]),
                "; ".join(
                    p["address"].split("::")[-1]
                    for p in r["proven_by"]
                    if p["address"] not in r.get("proven_by_the_build", [])
                )
                or "--",
            ]
            for r in D["requirements"]
        ],
        [1.2, 7.6, 1.9, 1.8, 4.5],
        font_pt=8,
    )
    doc.h3("What set each one")
    doc.table(
        ["ID", "Why", "Evidence, resolved"],
        [[r["id"], r["why"], _cite(r["evidence"])] for r in D["requirements"]],
        [1.2, 7.4, 8.4],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. The architecture: one operating cycle")
    doc.p(
        "The cycle runs once per collections cycle, on the machine the ledger is already on. Most "
        "of it exists, written as research code and tested; what a product adds is the part a "
        "research pipeline never needed -- running the same thing every cycle on somebody's live "
        "book, remembering what it said, and finding out whether acting on it changed anything."
    )
    doc.d.add_picture(str(PROJECT_ROOT / D["figure"]), width=Cm(17.0))
    doc.p(
        "Figure 1. The operating cycle. White boxes exist and are tested; blue ones exist and are "
        "extended; the dashed one exists in a script and moves into the package; amber ones are new.",
        italic=True,
        size=9,
        color=GREY,
    )
    doc.table(
        ["ID", "Component", "What it does", "Implemented by", "State", "Serves"],
        [
            [
                c["id"],
                c["name"],
                c["does"],
                ", ".join(p.split("/")[-1] for p in c["implemented_by"]) or "--",
                c["state"],
                ", ".join(c["serves"]),
            ]
            for c in D["components"]
        ],
        [1.1, 1.7, 7.0, 3.3, 1.7, 2.2],
        font_pt=8,
    )
    doc.h3("What passes between them")
    doc.table(
        ["From", "To", "Carries"],
        [
            [
                COMP[f["from"]]["name"] if f["from"] in COMP else f["from"],
                COMP[f["to"]]["name"] if f["to"] in COMP else f["to"],
                f["carries"],
            ]
            for f in D["flows"]
        ],
        [4.0, 4.0, 9.0],
    )
    if D.get("figure_window"):
        doc.h3("Around the cycle: the window and the two assistants")
        doc.p(
            "Phase D2 brought into the design the window the owner chose (D-14) and the record "
            "assistant, both built outside it, and designed the navigator before it is built. None "
            "is a step of the cycle -- a team's cycle runs the same without them -- but they are "
            "how most people will reach it, and the only parts that can reach the network. "
            "Design 04 has them in full."
        )
        doc.figure(
            PROJECT_ROOT / D["figure_window"],
            "Figure 2. The window and the two assistants around the cycle.",
            16.5,
        )
    if any(r["id"] == "D3" for r in D.get("revisions", [])):
        doc.p(
            "Phase D3 designed the chat over a team's own ledger -- a router that sends each "
            "message to the one part that can answer it, and a read-only query tool for the "
            "computations retrieval cannot do -- and a friendlier window around it, changing no "
            "logic: the logic modules are fingerprinted, and a test fails if one changes. Design 05 "
            "has them in full."
        )

    # ---------------------------------------------------------------- 4
    doc.h1("4. The contracts")
    inp = D["contracts"]["input"]
    doc.h3("In: the ledger a team exports")
    doc.kv_table(
        [
            ("Required", ", ".join(inp["required"])),
            ("Derived when absent", ", ".join(inp["derivable"])),
            ("Optional, each with its cost reported", ", ".join(inp["optional"])),
            ("Defined in", inp["source"]),
        ]
    )
    doc.h3("Out: the work list a collector works from")
    doc.p(", ".join(D["contracts"]["output"]["columns"]) + ".")
    doc.p(
        f"Read from {D['contracts']['output']['source']}; a test fails if the code's columns and "
        "this contract ever differ.",
        italic=True,
        color=GREY,
    )
    doc.h3("New: the contact log")
    doc.table(
        ["Field", "What it holds"],
        [[f["field"], f["means"]] for f in D["contracts"]["contact_log"]],
        [3.5, 13.5],
    )
    doc.h3("New: the cycle store")
    doc.table(
        ["Field", "What it holds"],
        [[f["field"], f["means"]] for f in D["contracts"]["cycle_store"]],
        [3.5, 13.5],
    )

    # ---------------------------------------------------------------- 5
    doc.h1("5. The operating rhythm")
    doc.table(
        ["What", "When", "Why"],
        [[c["activity"], c["when"], c["why"]] for c in D["cycle"]],
        [4.0, 5.0, 8.0],
        font_pt=8.5,
    )
    doc.p(
        "The response to each monitor check is Runbook 01's: refit the calibrator first, because "
        "calibration is repairable without retraining and discrimination is not.",
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 6
    doc.h1("6. Decisions")
    doc.p(
        f"{len(D['decisions'])} choices shape the design. Each records the options weighed, the "
        "measurement that chose between them, and what would reverse it -- so the next reader can "
        "tell a decision the evidence settled from one that was taste."
    )
    for x in D["decisions"]:
        doc.h3(f"{x['id']}. {x['question']}")
        doc.table(
            ["Option", "For", "Against"],
            [[o["option"], o["for"], o["against"]] for o in x["options"]],
            [5.5, 5.75, 5.75],
            font_pt=8.5,
        )
        rows = [
            ("Decided", x["decided"]),
            ("Evidence", _cite(x["evidence"])),
            ("Would reverse it", x["reverse_if"]),
        ]
        if x["owner"]:
            rows.append(
                (
                    "Whose decision",
                    f"The owner's, step {x['step']}: {choice['chosen']}, chosen on {when(choice['on'])} -- "
                    f"'{choice['in_their_words']}'."
                    if (choice := choices.get(x["id"]))
                    else f"The owner's: step {x['step']}. Recorded when it is taken.",
                )
            )
        doc.kv_table(rows, font_pt=8.5)

    # ---------------------------------------------------------------- 7
    doc.h1("7. What the design does not settle")
    doc.table(
        ["What", "Why", "Waits on"],
        [[o["item"], o["why"], o["waits_on"]] for o in D["open"]],
        [4.0, 9.0, 4.0],
    )

    # ---------------------------------------------------------------- 8
    doc.h1("8. The design stage")
    st = step_status()
    doc.table(
        ["Step", "Title", "Status, measured", "What is left"],
        [
            [
                str(s),
                TITLES.get(s, ""),
                st[s]["status"]
                + (
                    " -- waits on the owner"
                    if st[s]["blocked"] and st[s]["status"] != "done"
                    else ""
                ),
                "; ".join(st[s]["unmet"]) or "--",
            ]
            for s in sorted(k for k, v in st.items() if v["phase"] in DESIGN_PHASES)
        ],
        [1.2, 5.0, 3.3, 7.5],
        font_pt=8.5,
    )
    tr = D["traceability"]
    doc.p(
        f"{len(tr['rows']) - len(tr['without_a_test'])} of {len(tr['rows'])} requirements trace to "
        "a component and a test, written or planned"
        + (
            ": none is left untraced, which step 23's review checks each time the design is generated."
            if not tr["without_a_test"]
            else f". Still untraced: {', '.join(tr['without_a_test'])}."
        )
    )
    checks = [k for k, v in D["checks"].items() if isinstance(v, bool)]
    doc.p(
        f"Generated from reports/b2b7/design/design.json on {D['generated']}. "
        f"{sum(D['checks'][k] for k in checks)} of {len(checks)} checks pass: "
        + ", ".join(k.replace("_", " ") for k in checks if D["checks"][k])
        + ".",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
