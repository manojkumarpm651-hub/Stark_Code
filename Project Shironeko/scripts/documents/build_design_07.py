# ruff: noqa: E501
"""Build 'Design-07-The-Windows-Visualisations.docx'.

Phase D5, steps 55 and 56: on 3 November 2026 the owner asked for more attractive visualisations in
the application. Read from reports/b2b7/design/viz.json -- the check of what each place holds, the
catalogue of charts, the palette and its measurement, the rules -- and from design.json, where the
charts are a part of the design (C-19) with its requirements, decisions, flaws and planned tests,
so none of them can disagree.

No ledger row is printed: the wireframes were drawn from three real cycles, kept out of git, and
the figures here are what the run reports summarise -- counts, shares and edges -- with every
invoice and payer id masked in the wireframes.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_viz.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_07.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import STAGES, stage_status, step_status

OUT = PROJECT_ROOT / "docs" / "design" / "Design-07-The-Windows-Visualisations.docx"
D = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
V = json.loads((REPORTS / "b2b7" / "design" / "viz.json").read_text(encoding="utf-8"))
ROAD = json.loads((REPORTS / "b2b7" / "plans" / "roadmap.json").read_text(encoding="utf-8"))
TITLES = {s["id"]: s["title"] for s in ROAD["steps"]}
REV = next(r for r in D["revisions"] if r["id"] == "D5")
REQ = {r["id"]: r for r in D["requirements"]}
COMP = {c["id"]: c for c in D["components"]}
CHART = {c["id"]: c for c in V["charts"]}
# The charts phase D5 designed: V-14 was added by phase D6 and is Design 08's.
CHARTS = [c for c in V["charts"] if c.get("phase", "D5") == "D5"]

# Each wireframe, the place it shows, and the charts drawn on it, in the order a reader meets them.
WIREFRAMES = [
    ("result", "Run a cycle: the result", ["V-1", "V-2", "V-3", "V-4", "V-7"]),
    ("past", "Past cycles", ["V-8"]),
    ("home", "Home", ["V-9"]),
    ("chat", "Chat", ["V-10"]),
    ("project", "Project", ["V-11", "V-12", "V-13"]),
]
ROLES = [
    ("series.0", "series", 0, "this list; the one series a chart has"),
    ("series.1", "series", 1, "a second series, never a third"),
    ("context", "context", None, "what a chart compares against, or the rest"),
    ("track", "track", None, "a meter's unfilled track"),
    ("gridline", "gridline", None, "gridlines: recessive"),
    ("baseline", "baseline", None, "a zero line, an axis"),
]


def _value(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    s = str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def _cite(evidence: list[dict]) -> str:
    return "; ".join(f"{e['address']} = {_value(e['value'])}" for e in evidence) or "--"


def _to_build(c: dict, t: dict) -> bool:
    return t.get("revision") == REV["id"] or (
        c["id"] in REV["new"] and not t.get("revision") and not t.get("phase")
    )


def _points(x: float | None) -> str:
    """An edge over sorting by size, in percentage points."""
    return "--" if x is None else f"{x * 100:+.1f} points"


def _rule(key: str) -> str:
    return key.replace("_", " ").replace("windows", "window's").capitalize()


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


def build() -> None:
    doc = Doc(footer_label="Design 07")
    steps = step_status()
    stage = next(s for s in stage_status() if s["stage"] == "design")
    design_stage = next(s for s in STAGES if s["stage"] == "design")
    reqs = [REQ[r] for r in REV["requirements"]]
    decisions = [x for x in D["decisions"] if x["id"] in REV["decisions"]]
    flaws = [f for f in D["flaws"] if f["id"] in REV["flaws"]]
    check, rules, pal, val = V["check"], V["rules"], V["palette"], V["validation"]
    cycles = V["drawn_from"]["cycles"]
    newest = cycles[-1]
    held_rules = [k for k, v in rules.items() if isinstance(v, bool)]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 07", bold=True, size=24, color=NAVY, after=2)
    doc.p("The window's visualisations", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(V["generated"])),
            (
                "What this is",
                "Phase D5 of the design stage, steps 55 and 56. What each place of the window is asked, "
                "what it shows and what it already holds without showing; then a chart for each of those "
                "questions -- its form chosen by what the figures must show, the exact figure every mark "
                "draws, colours measured rather than chosen, the rules every chart keeps -- and wireframes "
                "drawn from three real cycles.",
            ),
            ("In the owner's words, 3 November", REV["why"].split(": ", 1)[-1]),
            (
                "In numbers",
                f"{len(CHARTS)} charts over {len(check['places'])} places; {len(reqs)} requirements; "
                f"one new part, C-19 Charts; {len(decisions)} decisions; {len(flaws)} flaws found, each "
                f"fixed by a rule and a planned test; {REV['planned_tests']} tests planned for the build, "
                f"{REV['planned_tests_written']} written so far; {len(V['needs_a_logic_change'])} charts "
                "left for the owner, because they need a figure no report holds"
                + (
                    " -- since decided on their word (Design 08)."
                    if all(x.get("decided") for x in V["needs_a_logic_change"])
                    else "."
                ),
            ),
            (
                "The palette",
                f"measured on {when(val['measured'])} for colour-blind separation and for contrast on the "
                f"surface it is drawn on; its digest {V['palette_digest'][:12]} is the one recorded"
                + (
                    " -- it is the measured one."
                    if V["palette_is_the_validated_one"]
                    else " -- IT HAS CHANGED SINCE IT WAS MEASURED."
                ),
            ),
            (
                "The design stage",
                f"Re-opened by the owner {design_stage.get('reopened_again', '')}; "
                f"closed again {design_stage.get('third_closed', '')} -- '{design_stage.get('third_closed_in_their_words', '')}'. "
                f"Since re-opened {design_stage.get('reopened_for_d7', '')}"
                + (
                    f", and closed {design_stage['closed']} -- '{design_stage.get('closed_in_their_words', '')}'. "
                    if design_stage["closed"]
                    else ". "
                )
                + f"Today it reads '{stage['status']}'."
                + ("" if design_stage["closed"] else " Closing it again is the owner's decision."),
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_viz.py", '
                "then design/b2b7_design.py and documents/build_design_07.py",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. What phase D5 changes")
    doc.p(
        "The window built in phase E8 moves -- places slide in, cards rise, rings fill -- but what it "
        "shows is mostly words and one ring. A chart is worth drawing only for a question a reader "
        "brings to a place, and only from a figure the window already holds: drawn from anything else, "
        "it is a second answer to a question the run report could answer, and the day the two differ "
        "nobody can tell which is right (FL-35). So the check came first, and the design draws only "
        "what it found held."
    )
    doc.table(
        ["Step", "Title", "Status, measured", "What is left"],
        [
            [str(s), TITLES.get(s, ""), steps[s]["status"], "; ".join(steps[s]["unmet"]) or "--"]
            for s in (55, 56, 57)
            if s in steps
        ],
        [1.2, 5.4, 2.6, 7.8],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. What each place holds and does not show (step 55)")
    doc.p(
        f"The run report has {len(check['run_report_fields'])} fields. The result place shows "
        f"{len(check['shown_on_cards_today'])} as cards ({', '.join(check['shown_on_cards_today'])}); "
        f"{len(check['said_in_words_not_drawn'])} are housekeeping, said in words where they are said at "
        f"all; and {len(check['not_shown_today'])} are held and never shown: "
        f"{', '.join(check['not_shown_today'])}. Every one of those is drawn by the design: "
        f"{', '.join(check['drawn_by_the_design'])}."
    )
    doc.table(
        [
            "Place",
            "What a reader comes asking",
            "What it shows today",
            "What it holds and does not show",
        ],
        [
            [p["place"], p["asked"], p["shows_today"], p["holds_and_does_not_show"]]
            for p in check["places"]
        ],
        [2.2, 4.0, 5.0, 5.8],
        font_pt=8,
    )
    doc.p(
        f"Measured on {check['measured_on']}: the cycle the window runs, run three times on the public "
        "Oklahoma FY2019 example, each export cut at a date as a team's export taken that day would "
        "look. The sample of rows they left is kept out of git -- it holds ledger rows -- and what was "
        "drawn from it is recorded here by cycle and by count.",
        size=9,
        color=GREY,
    )
    doc.table(
        [
            "Cycle",
            "Scored as of",
            "What it did",
            "On the list",
            "Edge measured",
            "Late invoices found",
            "Late value reached",
        ],
        [
            [
                c["cycle_id"],
                when(c["as_of"]),
                c["decision"],
                f"{c['rows']:,}",
                "yes" if c["edge_measured"] else "no: a first cycle trains",
                _points(c.get("edge_late_found")),
                _points(c.get("edge_late_value")),
            ]
            for c in cycles
        ],
        [3.4, 2.2, 2.0, 1.9, 3.1, 2.2, 2.2],
        font_pt=8,
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. The charts (step 56)")
    doc.p(
        "A form for each question, chosen by what the figures must show. Magnitude is a bar from "
        "zero; a comparison of two shares on one scale is a pair of dots; a status is a tile with an "
        "icon and a word, not a chart; a headline is one number; change over time is small multiples "
        "on one time axis -- never one chart with two y-scales. Every mark is a figure the window "
        "already holds, and every chart has a table of the figures it draws, a still form for reduced "
        "motion, and a sentence for when it has nothing to draw."
    )
    doc.table(
        ["Chart", "The question it answers", "Its form", "Where"],
        [[c["id"], c["question"], c["form"], c["place"]] for c in CHARTS],
        [1.3, 4.2, 8.0, 3.5],
        font_pt=7.5,
    )
    for n, (key, name, ids) in enumerate(WIREFRAMES, 1):
        doc.figure(
            REPORTS / V["wireframes"][key],
            f"Figure {n}. {name}: {', '.join(ids)}, drawn from the cycle scored as of {when(newest['as_of'])}"
            + (" and the two before it" if key in ("past", "home") else "")
            + ". Every figure is the report's own; invoice and payer ids are masked.",
            16.5,
        )

    doc.h2("Each chart in full")
    for c in CHARTS:
        doc.h3(f"{c['id']}. {c['question']}")
        doc.kv_table(
            [
                ("Where", c["place"]),
                ("Form", c["form"]),
                ("Why this form", c["why_this_form"]),
                ("Scale", c["scale"]),
                ("Draws", "; ".join(c["data"])),
                ("Marks", c["marks"]),
                ("Colours", "; ".join(f"{k}: {v}" for k, v in c["colours"].items())),
                ("Labels", c["labels"]),
                ("Hover", c["hover"]),
                ("Motion", c["motion"]),
                ("Still form", c["still"]),
                ("With nothing to draw", c["empty"]),
                ("Its table", "; ".join(c["table"])),
            ],
            font_pt=8,
        )

    # ---------------------------------------------------------------- 4
    doc.h1("4. Colour, measured")
    doc.p(
        "Colour is assigned by the job it does, and the palette is measured rather than judged: "
        f"{val['tool']}. Two series at most carry identity by colour; a third story is told by "
        "emphasis -- one hue against the context grey. Every status is an icon and a word beside its "
        "colour. Charts are drawn on white cards, never on the window's panel."
    )
    contrast = val["contrast_on_white"]
    rows = []
    for role, key, idx, use in ROLES:
        colour = pal[key][idx] if idx is not None else pal[key]
        rows.append(
            [role, colour, f"{contrast[colour]:.2f}:1" if colour in contrast else "not a mark", use]
        )
    for name, s in pal["status"].items():
        rows.append(
            [
                f"status: {name}",
                s["colour"],
                f"{contrast[s['colour']]:.2f}:1" if s["colour"] in contrast else "--",
                f"{s['icon']}  {s['word']}, always together",
            ]
        )
    doc.table(
        ["Role", "Colour", "Contrast on white", "Used for"], rows, [3.2, 2.6, 3.0, 8.2], font_pt=8
    )
    doc.h3("The measurements")
    doc.table(
        ["Palette", "Surface", "Pairs", "Verdict", "Readings", "So"],
        [
            [
                r["palette"],
                r["surface"],
                r["pairs"],
                r["verdict"],
                "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in r["readings"].items()),
                r.get("consequence", "--"),
            ]
            for r in val["runs"]
        ],
        [3.2, 1.7, 1.5, 1.4, 5.2, 4.0],
        font_pt=7.5,
    )
    doc.p(
        "; ".join(f"{c}: {why}" for c, why in val["below_three_to_one"].items())
        + ". Changing any colour changes the palette's digest, and a test then fails until the new "
        "colour is measured and recorded.",
        size=9,
        color=GREY,
    )

    # ---------------------------------------------------------------- 5
    doc.h1("5. The rules every chart keeps")
    doc.p(
        f"Each is decided over the catalogue when the register is written, and a test breaks the "
        f"catalogue on purpose to show each can fail. {sum(rules[k] for k in held_rules)} of "
        f"{len(held_rules)} hold; the longest motion any chart may use is {rules['motion_longest_ms']} ms, "
        "the window's own longest."
    )
    doc.table(
        ["Rule", "Holds"],
        [[_rule(k), "yes" if rules[k] else "NO"] for k in held_rules],
        [14.0, 3.0],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 6
    doc.h1("6. What it would take a logic change to draw")
    doc.p(
        "Three charts were considered and not designed, because a figure they need is in nothing the "
        "window holds: the cycle would have to compute it and write it into the run report, which is "
        "frozen logic. Drawn by the window instead, each would be a second answer to a question the "
        "report could answer itself. Whether any was worth unfreezing the report for was left to the "
        "owner"
        + (
            "; they left it in turn to be decided for them, and phase D6 decided it (Design 08)."
            if all(x.get("decided") for x in V["needs_a_logic_change"])
            else "."
        )
    )
    doc.table(
        ["Chart", "What it needs", "Decided"],
        [
            [x["chart"], x["needs"], x.get("decided", "the owner's")]
            for x in V["needs_a_logic_change"]
        ],
        [4.0, 6.0, 7.0],
        font_pt=8,
    )

    # ---------------------------------------------------------------- 7
    doc.h1("7. C-19 Charts")
    _spec(doc, COMP["C-19"])

    # ---------------------------------------------------------------- 8
    doc.h1("8. What it must meet")
    trace = {x["requirement"]: x for x in D["traceability"]["rows"]}
    doc.table(
        ["ID", "Requirement", "Kind", "Status", "Served by", "Tests"],
        [
            [
                r["id"],
                r["need"],
                r["kind"],
                r["status"],
                ", ".join(r["served_by"]),
                f"{len(trace[r['id']]['tests_written'])} written, {len(trace[r['id']]['tests_planned'])} planned",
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
    doc.h1("10. Flaws found, and how the design answers them")
    doc.p(
        f"Checking what each place holds and designing its charts found {len(flaws)} ways a chart could "
        "mislead or fail: each is fixed by a rule in C-19 and a test the build will write. Two were "
        "found by looking at the wireframes -- a trend scaled to its own range (FL-59) and a headline "
        "that showed only the edge the list wins (FL-64) -- which is why the wireframes are drawn from "
        "real cycles rather than invented ones."
    )
    doc.table(
        ["ID", "Flaw", "Kind", "Severity", "Found", "Answer"],
        [
            [f["id"], f["title"], f["category"], f["severity"], f["found"], f["answer"]]
            for f in flaws
        ],
        [1.2, 7.0, 2.1, 1.6, 3.1, 2.0],
        font_pt=7.5,
    )
    for f in flaws:
        doc.h3(f"{f['id']}. {f['title']}")
        doc.p(f["what_goes_wrong"])
        kv = [("Answer", f["answer"])]
        if f["rules"]:
            kv.append(("Fixed by", " ".join(f"{r['component']}: {r['rule']}" for r in f["rules"])))
        if f["tests"]:
            kv.append(
                ("Proved by", "; ".join(f"{t['name']} ({t['component']})" for t in f["tests"]))
            )
        if f["evidence"]:
            kv.append(("Evidence", _cite(f["evidence"])))
        doc.kv_table(kv, font_pt=8.5)

    # ---------------------------------------------------------------- 11
    todo = [
        (c["id"], t)
        for c in D["components"]
        for t in c.get("tests", [])
        if c["id"] in REV["components"] and _to_build(c, t)
    ]
    files = len({t["file"] for _, t in todo})
    if REV["built_in_step"]:
        said = next(
            (a for a in V.get("answered_by_the_owner", []) if "step 57" in a["question"]), {}
        )
        doc.h1("11. What the build wrote")
        doc.p(
            f"Step {REV['built_in_step']} built it on the owner's go-ahead"
            + (f" of {when(said['on'])} -- '{said['in_their_words']}'" if said else "")
            + f": a view module of the window's own, src/shironeko/gui/charts.py, and {len(todo)} tests "
            f"in {files} files, {REV['planned_tests_written']} of {REV['planned_tests']} written. It "
            "changed no logic: the cycle, its run report and every frozen module are as they were, "
            "their fingerprints unchanged; the window's model gained only accessors that hand on "
            "what the charts draw, read as it was written."
            + next(
                (
                    f" One part of the design it left out: {f['title'][0].lower() + f['title'][1:]} "
                    f"({f['id']}, found in {f['found']}) -- built since, in step 61."
                    for f in D["flaws"]
                    if f["id"] == "FL-71"
                ),
                "",
            )
        )
    else:
        doc.h1("11. What the build must do")
        doc.p(
            f"Step {REV['build_step']}, if the owner goes ahead: a view module of the window's own, "
            f"src/shironeko/gui/charts.py, and {len(todo)} tests in {files} files. It changes no "
            "logic: the cycle, its run report and every frozen module stay as they are; the window's "
            "model gains only accessors that hand on what the charts draw."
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

    # ---------------------------------------------------------------- 12
    doc.h1("12. The review, and what is the owner's")
    rv = D["review"]
    doc.p(
        f"The whole design, reviewed again on {when(rv['ran'])} with phase D5 in it: "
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
    for a in V.get("answered_by_the_owner", []):
        doc.p(
            f"Answered by the owner on {when(a['on'])}: {a['question']} -- '{a['in_their_words']}'.",
            bold=True,
        )
    for a in V.get("delegated_by_the_owner", []):
        doc.p(
            f"Left by the owner to be decided, on {when(a['on'])} -- '{a['in_their_words']}': "
            f"{a['question']}. Decided by {a['by']}: {a['decided']}.",
            bold=True,
        )
    left = V["for_the_owner"]
    if left:
        doc.p(
            f"{['No', 'One', 'Two', 'Three'][min(len(left), 3)]} decision{'s are' if len(left) != 1 else ' is'} still the owner's:",
            bold=True,
        )
        doc.numbered([x[0].upper() + x[1:] + "." for x in left])
    else:
        doc.p("No decision of this phase is still the owner's.", bold=True)
    checks = [k for k, v in D["checks"].items() if isinstance(v, bool)]
    doc.p(
        f"Generated from reports/b2b7/design/viz.json and design.json on {D['generated']}. "
        f"{sum(D['checks'][k] for k in checks)} of {len(checks)} register checks pass.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
