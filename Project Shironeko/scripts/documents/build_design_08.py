# ruff: noqa: E501
"""Build 'Design-08-The-Window-In-The-Dark.docx'.

Phase D6, steps 58 and 59: on 6 November 2026 the owner asked for a dark theme -- "A dark theme is
needed" -- and left the two other decisions phase D5 had left them to be made for them: "i'll let you
decide on the other two". Read from reports/b2b7/design/viz.json -- both themes' colours with every
text pair measured, the charts' dark palette and its measurement, the three charts decided, V-14 --
and from design.json, where the phase is a revision of three parts (C-6, C-11, C-19) with its
requirements, decisions, flaws and planned tests, so none of them can disagree.

No ledger row is printed: the one figure is drawn from the themes alone.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_viz.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_08.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import STAGES, stage_status, step_status

OUT = PROJECT_ROOT / "docs" / "design" / "Design-08-The-Window-In-The-Dark.docx"
D = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
V = json.loads((REPORTS / "b2b7" / "design" / "viz.json").read_text(encoding="utf-8"))
ROAD = json.loads((REPORTS / "b2b7" / "plans" / "roadmap.json").read_text(encoding="utf-8"))
TITLES = {s["id"]: s["title"] for s in ROAD["steps"]}
REV = next(r for r in D["revisions"] if r["id"] == "D6")
REQ = {r["id"]: r for r in D["requirements"]}
COMP = {c["id"]: c for c in D["components"]}
CHART = {c["id"]: c for c in V["charts"]}

# What each of the window's roles colours, in the order a reader meets them.
ROLES = [
    ("SURFACE", "a card, a field, a list: where most text sits"),
    ("PANEL", "the window behind the cards"),
    ("LINE", "a card's edge, a rule between rows"),
    ("SELECTED", "a selected row"),
    ("INK", "text"),
    ("MUTED", "secondary text: a card's line beneath its title, a caption"),
    ("PRIMARY", "headings, links, the figure on a card"),
    ("ATTENTION", "a warning said in words"),
    ("ACCENT", "the sidebar's marker, a ring's fill"),
    ("SIDEBAR", "the sidebar"),
    ("SIDEBAR_HOVER", "the place shown, and the one under the pointer"),
    ("ON_SIDEBAR", "text on the sidebar"),
    ("FILL", "a button the window proposes, a message"),
    ("ATTENTION_FILL", "a message that needs a look"),
    ("ON_FILL", "text on a fill"),
]
PALETTE_ROLES = [
    ("series 1", "series", 0),
    ("series 2", "series", 1),
    ("context", "context", None),
    ("track", "track", None),
    ("gridline", "gridline", None),
    ("baseline", "baseline", None),
    ("card", "surface", None),
]
# The rules phase D6 added to a part's behaviour: a flaw's rule carries the flaw's id, and the
# phase's own rules are told apart from the ones before it by what they are about.
D6_WORDS = ("theme", "dark", "every depth")


def _added(rule: str) -> bool:
    if rule.startswith("(FL-"):
        return rule[1:].split(")", 1)[0] in REV["flaws"]
    return any(w in rule.lower() for w in D6_WORDS)


def _value(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    s = "; ".join(f"{k}: {x}" for k, x in v.items()) if isinstance(v, dict) else str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def _cite(evidence: list[dict]) -> str:
    return "; ".join(f"{e['address']} = {_value(e['value'])}" for e in evidence) or "--"


def _to_build(c: dict, t: dict) -> bool:
    return t.get("revision") == REV["id"]


def _pts(x: float) -> str:
    """An edge in percentage points, signed."""
    return f"{x * 100:+.1f} points".replace("-", "−")


def _colour(pal: dict, key: str, idx: int | None) -> str:
    return pal[key][idx] if idx is not None else pal[key]


def build() -> None:
    doc = Doc(footer_label="Design 08")
    steps = step_status()
    stage = next(s for s in stage_status() if s["stage"] == "design")
    design_stage = next(s for s in STAGES if s["stage"] == "design")
    reqs = [REQ[r] for r in REV["requirements"]]
    decisions = [x for x in D["decisions"] if x["id"] in REV["decisions"]]
    flaws = [f for f in D["flaws"] if f["id"] in REV["flaws"]]
    themes, val = V["window_themes"], V["validation_dark"]
    light, dark = V["palette"], V["palette_dark"]
    curve = CHART["V-14"]
    said = V["answered_by_the_owner"][-1]
    delegated = V.get("delegated_by_the_owner", [])

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 08", bold=True, size=24, color=NAVY, after=2)
    doc.p("The window in the dark, and the edge at every depth", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(V["generated"])),
            (
                "What this is",
                "Phase D6 of the design stage, steps 58 and 59. Every colour the window and its charts "
                "draw, checked against a dark surface; the window's colours made roles, measured in a "
                "light theme and a dark one; a chart palette of its own for the dark card; the three "
                "charts phase D5 left the owner, decided; and the one worth it designed -- the list's "
                "edge at every depth.",
            ),
            ("In the owner's words, 6 November", REV["why"].split(": ", 1)[-1]),
            (
                "In numbers",
                f"{len(themes['tokens']['dark'])} colour roles in each theme; {len(themes['pairs'])} pairs "
                f"of text and background, the lowest {themes['lowest']['light']}:1 in light and "
                f"{themes['lowest']['dark']}:1 in dark; {len(reqs)} requirements; {len(decisions)} "
                f"decisions; {len(flaws)} flaws found; {REV['planned_tests']} tests planned for the build, "
                f"{REV['planned_tests_written']} written so far.",
            ),
            (
                "The palettes",
                f"the dark one measured on {when(val['measured'])} on the dark card; its digest "
                f"{V['palette_dark_digest'][:12]} is the one recorded"
                + (
                    " -- it is the measured one."
                    if V["palette_dark_is_the_validated_one"]
                    else " -- IT HAS CHANGED SINCE IT WAS MEASURED."
                )
                + " The light one is unchanged"
                + (" and still the measured one." if V["palette_is_the_validated_one"] else "."),
            ),
            (
                "The design stage",
                f"Closed {design_stage.get('third_closed', '')} -- '{design_stage.get('third_closed_in_their_words', '')}'. "
                f"Since re-opened {design_stage.get('reopened_for_d7', '')}"
                + (
                    f", and closed {design_stage['closed']} -- '{design_stage.get('closed_in_their_words', '')}'. "
                    if design_stage["closed"]
                    else ". "
                )
                + f"Today it reads '{stage['status']}'.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_viz.py", '
                "then design/b2b7_design.py and documents/build_design_08.py",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. What phase D6 changes")
    doc.p(
        "The window was designed on white. Its colours were constants chosen for it, every pair of "
        "text and background measured there (FL-33), and its charts' palette measured on a white "
        "card (Design 07). A dark theme is not those colours inverted: each has to be chosen again "
        "for a dark surface and measured on it. And phase D5 had left the owner two decisions; on "
        "6 November they left both to be made for them, so this phase makes them and says why."
    )
    doc.table(
        ["Step", "Title", "Status, measured", "What is left"],
        [
            [str(s), TITLES.get(s, ""), steps[s]["status"], "; ".join(steps[s]["unmet"]) or "--"]
            for s in (58, 59, 60)
            if s in steps
        ],
        [1.2, 5.4, 2.6, 7.8],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. Every colour, against a dark surface (step 58)")
    doc.p(
        "On the dark surface the light window's own colours fail: "
        + "; ".join(f"{k} at {v}:1" for k, v in val["light_on_dark"].items())
        + ". So the window's colours become roles -- what a colour is for, not what it is -- and "
        "each theme gives every role its value. The light theme's values are the window's as it "
        "was. One role had two jobs: the light window's navy was both its headings' colour and its "
        "sidebar's fill, which no dark value can be at once -- a fill dark enough to be a sidebar is "
        "too dark to be read as text -- so the sidebar and the fills have roles of their own, with "
        "the text that sits on them."
    )
    doc.table(
        ["Role", "Light", "Dark", "What it colours"],
        [[r, themes["tokens"]["light"][r], themes["tokens"]["dark"][r], use] for r, use in ROLES],
        [3.4, 2.2, 2.2, 9.2],
        font_pt=8,
    )
    doc.figure(
        REPORTS / V["wireframes"]["themes"],
        "Figure 1. Both themes, each colour where the window uses it, with the contrast it was "
        "measured at. Drawn from the themes alone: no cycle and no ledger.",
        16.5,
    )
    doc.h3("Every pair of text and background, in both")
    doc.p(
        f"Text needs 4.5:1 against what it sits on. Every pair the window writes in passes in "
        f"both themes: the lowest is {themes['lowest']['light']}:1 in light and "
        f"{themes['lowest']['dark']}:1 in dark."
        if themes["every_pair_passes_in_both"]
        else "A PAIR FAILS: see the table."
    )
    doc.table(
        ["Text", "On", "Light", "Dark"],
        [[p["text"], p["on"], f"{p['light']}:1", f"{p['dark']}:1"] for p in themes["pairs"]],
        [4.0, 4.0, 4.5, 4.5],
        font_pt=8,
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. The charts in the dark")
    doc.p(
        "The charts' palette is measured, not chosen, and measured on the surface it is drawn on. "
        "Measured on the dark card, the light palette fails: its orange is lighter than the dark "
        "band allows. The dark palette takes the same two hues at the steps the dark band holds, "
        "steps the track, gridline and baseline down so they recede, and keeps the statuses as they "
        "are -- one scale of meaning in both themes, each status still with its icon and its word."
    )
    contrast = val["contrast_on_dark"]
    doc.table(
        ["Role", "Light", "Dark", "Dark: contrast on the dark card"],
        [
            [
                role,
                _colour(light, key, idx),
                _colour(dark, key, idx),
                (
                    f"{contrast[_colour(dark, key, idx)]:.2f}:1"
                    if _colour(dark, key, idx) in contrast
                    else "recessive: not a data mark"
                ),
            ]
            for role, key, idx in PALETTE_ROLES
        ]
        + [
            [
                f"status: {name}",
                s["colour"],
                dark["status"][name]["colour"],
                f"{contrast[s['colour']]:.2f}:1, with {s['icon']} and '{s['word']}'",
            ]
            for name, s in light["status"].items()
        ],
        [3.2, 2.4, 2.4, 9.0],
        font_pt=8,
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
        [3.2, 1.7, 1.5, 1.6, 5.0, 4.0],
        font_pt=7.5,
    )
    doc.p(
        f"Measured with {val['tool']}. Changing any colour changes the palette's digest, and a test "
        "then fails until the new colour is measured and recorded.",
        size=9,
        color=GREY,
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. What phase D5 left open, decided (step 58)")
    doc.p(
        "Design 07 left the owner two decisions: whether any of three charts was worth a figure no "
        "report held, and whether to close the design stage again. On 6 November 2026 the owner "
        "left both to be made for them. They are recorded as decided by Claude on the owner's word, "
        "not as the owner's own."
    )
    doc.table(
        ["Chart", "What it needed", "Decided"],
        [[x["chart"], x["needs"], x.get("decided", "--")] for x in V["needs_a_logic_change"]],
        [4.0, 5.0, 8.0],
        font_pt=8,
    )
    for a in delegated:
        doc.kv_table(
            [
                ("Left to be decided", a["question"]),
                ("In the owner's words", f"'{a['in_their_words']}' ({when(a['on'])})"),
                ("Decided by", a["by"]),
                ("Decided", a["decided"]),
            ],
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 5
    doc.h1("5. V-14: the edge at every depth (step 59)")
    doc.p(
        "The list's edge over sorting by size is measured at a fifth of the list, the depth a team is "
        "told to work to. How far down the edge holds is what tells a team whether to work deeper "
        "or stop sooner, and only the cycle can measure it, because it needs the outcomes of "
        "matured invoices. The cycle already sorts those invoices twice -- by the model's score and "
        "by amount -- to measure the edge at a fifth; measured at every depth from the same two "
        "orderings, the edge becomes a curve, and the run report carries it inside the edge it "
        "already reports, so no frozen module changes."
    )
    doc.kv_table(
        [
            ("Where", curve["place"]),
            ("Form", curve["form"]),
            ("Why this form", curve["why_this_form"]),
            ("Scale", curve["scale"]),
            ("Draws", "; ".join(curve["data"])),
            ("Marks", curve["marks"]),
            ("Colours", "; ".join(f"{k}: {v}" for k, v in curve["colours"].items())),
            ("Labels", curve["labels"]),
            ("Hover", curve["hover"]),
            ("Motion", curve["motion"]),
            ("Still form", curve["still"]),
            ("With nothing to draw", curve["empty"]),
            ("Its table", "; ".join(curve["table"])),
        ],
        font_pt=8,
    )
    drawn = [c for c in V["drawn_from"]["cycles"] if c.get("edge_by_depth")]
    if drawn:
        newest = drawn[-1]
        found = {d["depth"]: d["edge_late_found"] for d in newest["edge_by_depth"]}
        value = {d["depth"]: d["edge_late_value"] for d in newest["edge_by_depth"]}
        peak = max(found, key=lambda k: found[k])
        short = [k for k in found if k < 1.0]
        doc.p(
            f"Measured on a real cycle: the three cycles of Design 07 run again on the public Oklahoma "
            f"example with the curve, the newest scored as of {when(newest['as_of'])}. The edge in late "
            f"invoices found is {_pts(found[min(found)])} at {min(found):.0%} of the list, "
            f"{_pts(found[0.2])} at a fifth, highest at {peak:.0%} ({_pts(found[peak])}) and "
            f"{_pts(found[0.5])} at half; the edge in late value is {_pts(value[min(value)])} at "
            f"{min(value):.0%}, {_pts(value[0.2])} at a fifth and {_pts(value[0.5])} at half. The list "
            + (
                "finds more of the late invoices than sorting by size at every depth short of all of "
                "it, "
                if all(found[k] > 0 for k in short)
                else "does not find more of the late invoices at every depth, "
            )
            + (
                "and reaches less of the late value at every depth"
                + (
                    " -- by less the deeper the list is worked"
                    if all(
                        value[a] <= value[b]
                        for a, b in zip(sorted(value), sorted(value)[1:], strict=False)
                    )
                    else ""
                )
                + ". Every figure at the fifth is the one Design 07 drew."
                if all(value[k] < 0 for k in short)
                else "and its edge in late value changes sign along the list."
            ),
            size=9,
            color=GREY,
        )

    # ---------------------------------------------------------------- 6
    doc.h1("6. The parts it changes")
    doc.p(
        "No new part: the phase changes three. The window (C-11) takes its colours from a theme and "
        "changes theme; the charts (C-19) carry a palette for each theme and draw the curve; and "
        "Deliver (C-6), through the cycle's edge, measures it."
    )
    for cid in REV["components"]:
        c = COMP[cid]
        new_interface = [
            x for x in c.get("interface", []) if "step 60" in x["does"] or "V-14" in x["does"]
        ]
        new_rules = [b for b in c.get("behaviour", []) if _added(b)]
        doc.h2(f"{cid} {c['name']}")
        if new_interface:
            doc.table(
                ["Signature", "What it does"],
                [[x["signature"], x["does"]] for x in new_interface],
                [7.0, 10.0],
                font_pt=8,
            )
        if new_rules:
            doc.h3("Rules it gains")
            doc.bullets(new_rules)

    # ---------------------------------------------------------------- 7
    doc.h1("7. What it must meet")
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

    # ---------------------------------------------------------------- 8
    doc.h1("8. The decisions")
    for x in decisions:
        doc.h3(f"{x['id']}. {x['question']}")
        doc.table(
            ["Option", "For", "Against"],
            [[o["option"], o["for"], o["against"]] for o in x["options"]],
            [5.5, 5.75, 5.75],
            font_pt=8,
        )
        kv = [("Decided", x["decided"])]
        if x["owner"]:
            choice = D["owner_choices"].get(x["id"], {})
            kv.append(
                (
                    "The owner's",
                    f"'{choice.get('in_their_words', '')}' ({when(choice.get('on', ''))})",
                )
            )
        if x.get("delegated"):
            g = x["delegated"]
            kv.append(
                (
                    "Delegated",
                    f"by {g['by']} to {g['to']}, {when(g['on'])}: '{g['in_their_words']}'",
                )
            )
        kv += [
            ("Evidence", _cite(x["evidence"])),
            ("Would reverse it", x["reverse_if"]),
            ("Constrains", ", ".join(x["governs"])),
        ]
        doc.kv_table(kv, font_pt=8.5)

    # ---------------------------------------------------------------- 9
    doc.h1("9. Flaws found, and how the design answers them")
    answers = [f["answer"] for f in flaws]
    doc.p(
        f"Checking every colour against a dark surface and designing the switch and the curve found "
        f"{len(flaws)} ways the phase could mislead or fail: {answers.count('fixed')} fixed by a rule "
        f"and a test the build will write, {answers.count('mitigated')} mitigated with what is left "
        f"stated, and {answers.count('accepted')} accepted with the reason."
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
        if f.get("residual"):
            kv.append(("What is left", f["residual"]))
        if f.get("reason"):
            kv.append(("Why accepted", f["reason"]))
        if f["rules"]:
            kv.append(("Fixed by", " ".join(f"{r['component']}: {r['rule']}" for r in f["rules"])))
        if f["tests"]:
            kv.append(
                ("Proved by", "; ".join(f"{t['name']} ({t['component']})" for t in f["tests"]))
            )
        if f["evidence"]:
            kv.append(("Evidence", _cite(f["evidence"])))
        doc.kv_table(kv, font_pt=8.5)

    # ---------------------------------------------------------------- 10
    todo = [
        (c["id"], t)
        for c in D["components"]
        for t in c.get("tests", [])
        if c["id"] in REV["components"] and _to_build(c, t)
    ]
    files = len({t["file"] for _, t in todo})
    if REV["built_in_step"]:
        doc.h1("10. What the build wrote")
        doc.p(
            f"Step {REV['built_in_step']} built it on 7 November 2026: the window's colours as a view "
            f"module of their own, src/shironeko/gui/theme.py, the switch, the dark palette and the "
            f"curve, and {len(todo)} tests in {files} files, {REV['planned_tests_written']} of "
            f"{REV['planned_tests']} written. No frozen module changed: their fingerprints hold. The "
            "cycle's edge gained the curve, and an equivalence test holds every figure at a fifth to "
            "what it was -- as did the three real cycles run again with it, whose every other figure "
            "and every row came out as before. A switch makes the window again in under a fifth of a "
            "second (D-31 would have reversed on one long enough to be seen)."
        )
        doc.p(
            "Looking at the window in dark found three things no test had: the title bar, which Windows "
            "draws, left white -- now asked for in the theme's colours each time a window is shown, "
            "since asked before, Windows ignores it; the curve's labels at the fifth written over its "
            "own line -- now set on the side of each point the line does not go on to; and, in both "
            "themes since step 57, a card whose label wraps to two lines drawing its figure over the "
            "second -- now set beneath the label, however many lines it takes.",
        )
    else:
        doc.h1("10. What the build must do")
        doc.p(
            f"Step {REV['build_step']}: the window's colours as a view module of their own, "
            f"src/shironeko/gui/theme.py; the switch; the dark palette; the cycle's edge measured at "
            f"every depth and drawn; and {len(todo)} tests in {files} files. No frozen module "
            "changes: the run report carries the edge as the cycle gives it."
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
    doc.h1("11. The review, and what is the owner's")
    rv = D["review"]
    doc.p(
        f"The whole design, reviewed again on {when(rv['ran'])} with phase D6 in it: "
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
        f"Answered by the owner on {when(said['on'])}: {said['question']} -- '{said['in_their_words']}'.",
        bold=True,
    )
    left = V["for_the_owner"]
    doc.p(
        "No decision of this phase is still the owner's."
        if not left
        else f"Still the owner's: {'; '.join(left)}.",
        bold=True,
    )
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
