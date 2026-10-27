# ruff: noqa: E501
"""Build 'Design-02-The-Parts-the-Design-Adds-Specified.docx'.

Step 22 of the design stage: every component that is new, moves or extends, specified before it
is built. Everything is read from reports/b2b7/design/design.json, the register Design 01 is
built from too, so the two documents cannot disagree about a component.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_02.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "design" / "Design-02-The-Parts-the-Design-Adds-Specified.docx"
D = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
REQ = {r["id"]: r for r in D["requirements"]}
SPECIFIED = [c for c in D["components"] if c["state"] != "exists"]
STATE = {
    "extends": "exists, extended",
    "moves": "exists in a script, moves into the package",
    "new": "new",
}


def _value(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    s = str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def build() -> None:
    doc = Doc(footer_label="Design 02")
    tests = [t for c in SPECIFIED for t in c.get("tests", [])]
    files = sorted({t["file"] for t in tests})
    tr = D["traceability"]
    traced = len(tr["rows"]) - len(tr["without_a_test"])
    added = [x for x in D["decisions"] if x.get("added_by") == "step 22"]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 02", bold=True, size=24, color=NAVY, after=2)
    doc.p("The parts the design adds, specified", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(D["generated"])),
            (
                "What this is",
                "Step 22 of the design stage, and phase D2's revision of it. Design 01 laid out a "
                "ten-part operating cycle and, since phase D2, the window and the two assistants around "
                f"it; this specifies the {len(SPECIFIED)} parts that are new, move into the package, "
                "extend existing code or were revised by D2: where each lives, its interface, the data "
                "it passes, the rules it follows, what it refuses, and the tests that prove it.",
            ),
            (
                "The tests",
                f"{len(tests)} planned, in {len(files)} files. Each names the requirements it proves, so "
                "the traceability step 23 reviews is read from the specifications rather than asserted.",
            ),
            (
                "Traceability",
                f"{traced} of {len(tr['rows'])} requirements now trace to a component and to a test, "
                "written or planned."
                + (
                    " None is left untraced."
                    if not tr["without_a_test"]
                    else f" Still untraced: {', '.join(tr['without_a_test'])}."
                ),
            ),
            (
                "The review (step 23)",
                (
                    f"{sum(c['verdict'] == 'PASS' for c in D['review']['checks'])} of "
                    f"{len(D['review']['checks'])} checks pass, nothing untraced. "
                    f"{len(D['review']['notes'])} notes for the build stage."
                )
                if D.get("review")
                else "Not run yet.",
            ),
            (
                "What specifying changed",
                "Ingest extends rather than exists: the credit-control fields R-17 needs have to enter "
                "through it. And a thirteenth decision: those fields set the work list's action column "
                "and never reach the model, because an export carries today's hold status on invoices "
                "raised long before it -- the future, leaking into the past."
                if added
                else "Nothing outside the components themselves.",
            ),
            *(
                [
                    (
                        "Phase D2",
                        f"Re-opened by the owner on 26 October 2026: {', '.join(rev['components'])} "
                        f"specified or revised, {len(rev['flaws'])} flaws answered, and "
                        f"{rev['planned_tests']} tests planned for the build (step {rev['build_step']}), "
                        "each marked below. Design 04 has the revision in full.",
                    )
                ]
                if (rev := D.get("revision"))
                else []
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. What is specified")
    doc.table(
        ["ID", "Component", "State", "Where it will live", "Serves"],
        [
            [c["id"], c["name"], STATE[c["state"]], c.get("module", ""), ", ".join(c["serves"])]
            for c in SPECIFIED
        ],
        [1.1, 1.8, 3.4, 8.2, 2.5],
        font_pt=8,
    )
    untouched = [c for c in D["components"] if c["state"] == "exists"]
    doc.p(
        "Not specified here, because nothing about them changes: "
        + "; ".join(
            f"{c['id']} {c['name']} ({', '.join(p.split('/')[-1] for p in c['implemented_by'])})"
            for c in untouched
        )
        + ".",
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 2 .. n
    for i, c in enumerate(SPECIFIED, start=2):
        doc.h1(f"{i}. {c['id']} {c['name']}")
        doc.p(c["does"])
        doc.kv_table(
            [
                ("State", STATE[c["state"]]),
                ("Where it will live", c.get("module", "")),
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
        if c.get("data"):
            doc.h3("What it passes")
            doc.table(
                ["Structure", "Fields"],
                [[x["name"], x["fields"]] for x in c["data"]],
                [3.5, 13.5],
                font_pt=8,
            )
        doc.h3("Rules")
        doc.bullets(c.get("behaviour", []))
        if c.get("refuses"):
            doc.h3("What it refuses")
            doc.bullets(c["refuses"])
        doc.h3("The tests that prove it")
        doc.table(
            ["Test", "Asserts", "Proves"],
            [
                [
                    f"{t['name']}\n{t['file']}"
                    + ("\n(planned in phase D2)" if t.get("revision") else ""),
                    t["asserts"],
                    ", ".join(t["proves"]),
                ]
                for t in c.get("tests", [])
            ],
            [6.0, 9.0, 2.0],
            font_pt=7.5,
        )

    # ---------------------------------------------------------------- traceability
    n = len(SPECIFIED) + 2
    doc.h1(f"{n}. Requirement to component to test")
    doc.p(
        "Step 23 reviews the design against its requirements. This is the matrix it will read: "
        "every requirement, the components that serve it, the tests already written that prove it, "
        "and the tests this document plans."
    )
    doc.table(
        ["Req.", "Components", "Tests written", "Tests planned"],
        [
            [
                row["requirement"],
                ", ".join(row["components"]),
                "; ".join(t.split("::")[-1] for t in row["tests_written"]) or "--",
                "; ".join(row["tests_planned"]) or "--",
            ]
            for row in tr["rows"]
        ],
        [1.2, 2.3, 6.5, 7.0],
        font_pt=7,
    )

    # ---------------------------------------------------------------- the decision specifying added
    if added:
        doc.h1(f"{n + 1}. The decision specifying added")
        for x in added:
            doc.h3(f"{x['id']}. {x['question']}")
            doc.table(
                ["Option", "For", "Against"],
                [[o["option"], o["for"], o["against"]] for o in x["options"]],
                [4.5, 6.25, 6.25],
                font_pt=8.5,
            )
            doc.kv_table(
                [
                    ("Decided", x["decided"]),
                    (
                        "Evidence",
                        "; ".join(f"{e['address']} = {_value(e['value'])}" for e in x["evidence"]),
                    ),
                    ("Would reverse it", x["reverse_if"]),
                ],
                font_pt=8.5,
            )

    # ---------------------------------------------------------------- step 23: the review
    rv = D.get("review")
    if rv:
        doc.h1(f"{n + (2 if added else 1)}. The review: the design against its requirements")
        doc.p(
            "Step 23. Traceability says every requirement has a component and a test; a complete "
            "matrix can still hide a requirement served only by parts nobody will touch, a "
            "requirement called met with no test behind it, or a decision that constrains nothing "
            "the build will change. The review asks those questions in code, the way Record 01 "
            f"audits the materials. It ran on {when(rv['ran'])}: "
            + (
                "nothing is untraced and no check found anything."
                if not rv["untraced"] and not rv["findings"]
                else f"{rv['findings']} finding(s); untraced: {', '.join(rv['untraced']) or 'none'}."
            )
        )
        doc.table(
            ["Check", "What it asks", "Verdict", "Offenders"],
            [
                [c["id"], c["what"], c["verdict"], ", ".join(c["offenders"]) or "--"]
                for c in rv["checks"]
            ],
            [1.4, 9.6, 2.0, 4.0],
            font_pt=8,
        )
        doc.h3("Which decisions each component must honour")
        doc.table(
            ["Component", "Decisions"],
            [
                [
                    f"{cid} {next(c['name'] for c in D['components'] if c['id'] == cid)}",
                    ", ".join(ds) or "--",
                ]
                for cid, ds in rv["decisions_by_component"].items()
            ],
            [5.0, 12.0],
            font_pt=8,
        )
        if rv["notes"]:
            doc.h3("For the build stage")
            doc.bullets(rv["notes"])

    doc.p(
        f"Generated from reports/b2b7/design/design.json on {D['generated']}.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
