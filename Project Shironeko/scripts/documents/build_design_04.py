# ruff: noqa: E501
"""Build 'Design-04-The-Window-and-Its-Assistants.docx'.

Phase D2, steps 35 to 38: the design re-opened by the owner on 26 October 2026 for the parts around
the cycle -- the window and the record assistant, both built outside the design, and the navigator,
designed here before it is built. Everything is read from reports/b2b7/design/design.json, the
register Designs 01 to 03 are built from, so the four cannot disagree.

The navigator's sealed requests are not printed. Every document is indexed by the record
assistant, and a sealed set is only sealed while nothing that learns can read it; the document
gives its size and its digest instead, and the development requests in full.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_04.py"
"""

from __future__ import annotations

import json

from shironeko.assistant.navigation import DEVELOPMENT
from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import stage_status, step_status

OUT = PROJECT_ROOT / "docs" / "design" / "Design-04-The-Window-and-Its-Assistants.docx"
D = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
ROAD = json.loads((REPORTS / "b2b7" / "plans" / "roadmap.json").read_text(encoding="utf-8"))
TITLES = {s["id"]: s["title"] for s in ROAD["steps"]}
REV = D["revision"]
NAV = D["navigator"]
# what later revisions added is theirs, and their own documents say it: Design 04 shows each part
# as phase D2 specified it
LATER = [r for r in D.get("revisions", []) if r["steps"][0] > REV["steps"][0]]
LATER_IDS = {r["id"] for r in LATER}
LATER_NEW = {c for r in LATER for c in r["new"]}
LATER_REQS = {q for r in LATER for q in r["requirements"]}
LATER_FLAWS = {f for r in LATER for f in r["flaws"]}
REQ = {r["id"]: r for r in D["requirements"]}
COMP = {c["id"]: c for c in D["components"]}
LATER_TESTS = {
    t["name"]
    for c in D["components"]
    for t in c.get("tests", [])
    if t.get("revision") in LATER_IDS or c["id"] in LATER_NEW
}
STATE = {
    "exists": "exists, tested",
    "extends": "built, and revised by phase D2",
    "moves": "exists in a script, moves into the package",
    "new": "new: designed here, built in step 39",
}


def _value(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    s = str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def _cite(evidence: list[dict]) -> str:
    return "; ".join(f"{e['address']} = {_value(e['value'])}" for e in evidence) or "--"


def _to_build(c: dict, t: dict) -> bool:
    """A test the revision's build has to write: one it planned for a built part, or any test of
    the part it added."""
    return t.get("revision") == REV["id"] or (c["state"] == "new" and c["id"] in REV["components"])


def _as_of_d2(c: dict) -> dict:
    """A component as phase D2 left it: without the rules, tests and requirements a later
    revision added to it."""
    return {
        **c,
        "serves": [r for r in c["serves"] if r not in LATER_REQS],
        "behaviour": [
            b
            for b in c.get("behaviour", [])
            if not any(b.startswith(f"({f})") for f in LATER_FLAWS)
        ],
        "tests": [t for t in c.get("tests", []) if t.get("revision") not in LATER_IDS],
    }


def _later(c: dict) -> list[str]:
    """The later revisions that touch a component."""
    return [r["id"] for r in LATER if c["id"] in r["components"]]


def _spec(doc: Doc, c: dict) -> None:
    """One component as the register specifies it: interface, rules, refusals and tests."""
    later = _later(c)
    c = _as_of_d2(c)
    doc.p(c["does"])
    if later:
        doc.p(
            f"Revised again by phase {', '.join(later)}: "
            + "; ".join(f"{r['document']} has what it adds" for r in LATER if r["id"] in later)
            + ".",
            size=9,
            color=GREY,
        )
    doc.kv_table(
        [
            ("State", STATE[c["state"]]),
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
    tests = c.get("tests", [])
    planned = sum(_to_build(c, t) for t in tests)
    doc.h3("The tests that prove it")
    doc.p(
        f"{len(tests) - planned} written and passing; {planned} planned for the build (step "
        f"{REV['build_step']}), each naming the requirements it proves.",
        size=9,
        color=GREY,
    )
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
    doc = Doc(footer_label="Design 04")
    steps = step_status()
    design_stage = next(s for s in stage_status() if s["stage"] == "design")
    reqs = [REQ[r] for r in REV["requirements"]]
    decisions = [x for x in D["decisions"] if x["id"] in REV["decisions"]]
    flaws = [f for f in D["flaws"] if f["id"] in REV["flaws"]]
    by_answer = {
        a: sum(f["answer"] == a for f in flaws) for a in ("fixed", "mitigated", "accepted")
    }
    high = [f["id"] for f in flaws if f["severity"] == "high"]
    choice = D["owner_choices"]["D-14"]
    sets = NAV["sets"]
    writes = [a for a in NAV["catalogue"] if a["writes"]]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 04", bold=True, size=24, color=NAVY, after=2)
    doc.p("The window and its assistants", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(D["generated"])),
            (
                "What this is",
                "Phase D2 of the design stage, steps 35 to 38. The owner closed the design stage on "
                "21 October and re-opened it on 26 October for the parts around the cycle: the "
                "window and the record assistant, both built outside the design, and an assistant "
                "for finding the way around the window -- the navigator -- designed here, before "
                "any of it is built.",
            ),
            ("In the owner's words", REV["why"].split(": ", 1)[-1]),
            (
                "In numbers",
                f"{len(reqs)} requirements ({sum(r['status'] == 'met' for r in reqs)} the window and the "
                f"record assistant already meet, {sum(r['status'] == 'to design' for r in reqs)} to build); "
                f"{len(REV['components'])} components touched, one of them new; {len(decisions)} decisions; "
                f"{len(flaws)} flaws found ({by_answer['fixed']} fixed by a rule and a planned test, "
                f"{by_answer['accepted']} accepted); {REV['planned_tests']} tests planned for the build, "
                f"{REV['planned_tests_written']} written so far.",
            ),
            (
                "The owner's decision",
                f"D-14: {choice['chosen']}, {when(choice['on'])} -- '{choice['in_their_words']}'. It "
                "revisits D-1 without reversing it: the local batch tool stays the delivery.",
            ),
            (
                "The navigator in one line",
                f"A request in plain words, taken to the one of {len(NAV['catalogue'])} actions the window "
                f"offers that does it, with what the request gave filled in; {len(writes)} of those actions "
                "write, and wait for the user's own click; a request nothing fits is declined.",
            ),
            (
                "The design stage",
                f"{design_stage['status']} -- first closed {design_stage['first_closed']}; re-opened "
                f"{design_stage['reopened']}."
                + (
                    f" Closed again since: {design_stage['closed']}."
                    if design_stage.get("closed")
                    else " Closing it again is the owner's decision."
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
    doc.h1("1. What phase D2 changed")
    doc.p(
        "The design register described a tool run from a command line. The window built in step "
        "34 was in it nowhere, and the record assistant built in steps 28 to 33 was named only as "
        "'not the cycle', so nothing traced what either must meet, and the owner's choice of the "
        "window was recorded nowhere a test could read. Phase D2 brings both into the register with "
        "the tests that already prove them, designs the navigator, checks all three for flaws, and "
        "reviews the whole design again."
    )
    doc.table(
        ["Step", "Title", "Status, measured", "What is left"],
        [
            [
                str(s),
                TITLES.get(s, ""),
                steps[s]["status"],
                "; ".join(steps[s]["unmet"]) or "--",
            ]
            for s in [*REV["steps"], REV["build_step"]]
        ],
        [1.2, 5.4, 2.6, 7.8],
        font_pt=8.5,
    )
    doc.p(
        "An AI component is measured by what was fixed before its first result, not after: the "
        "lesson of phase E4, where the record assistant's first measure counted a number printed "
        "in another sentence as an answer found. So the navigator's definition of a correct route "
        "and the requests that judge it were written in step 36, before any of its code -- and the "
        "sealed requests' digest is typed into the register, so changing them means changing the "
        "design.",
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. The parts around the cycle")
    doc.figure(
        PROJECT_ROOT / D["figure_window"],
        "Figure 1. The window and the two assistants around the cycle. Blue parts are built and "
        "revised by phase D2; the amber one is new. Dashed: the only way anything leaves the machine.",
        16.5,
    )
    doc.table(
        ["ID", "Component", "What it does", "State", "Serves"],
        [
            [c["id"], c["name"], c["does"], STATE[c["state"]], ", ".join(c["serves"])]
            for c in (_as_of_d2(COMP[i]) for i in REV["components"])
        ],
        [1.1, 2.0, 8.4, 3.0, 2.5],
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
            for f in D["window_flows"]
            if not {f["from"], f["to"]} & LATER_NEW
        ],
        [3.6, 3.6, 9.8],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. What they must meet")
    rows = {x["requirement"]: x for x in D["traceability"]["rows"]}
    doc.table(
        ["ID", "Requirement", "Kind", "Status", "Served by", "Tests"],
        [
            [
                r["id"],
                r["need"],
                r["kind"],
                r["status"],
                ", ".join(c for c in r["served_by"] if c not in LATER_NEW),
                f"{len(rows[r['id']]['tests_written'])} written, "
                f"{len(set(rows[r['id']]['tests_planned']) - LATER_TESTS)} planned",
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

    # ---------------------------------------------------------------- 4, 5
    doc.h1("4. C-11 The window")
    _spec(doc, COMP["C-11"])
    doc.h1("5. C-12 The record assistant")
    _spec(doc, COMP["C-12"])

    # ---------------------------------------------------------------- 6
    nav13 = COMP["C-13"]
    doc.h1("6. C-13 The navigator")
    finding = next(j for j in D["journeys"] if j["name"] == "Finding your way")
    doc.p(
        "The window has four tabs, a dozen fields and two dozen things it can do, and a team lead "
        "who runs it once a cycle forgets where they are. The record already says how every part "
        "works; the navigator turns a request into the place rather than into a paragraph about it."
    )
    doc.numbered(finding["steps"])

    doc.h2("6.1 What it can do: the action catalogue")
    doc.p(
        f"Every action the window offers, {len(NAV['catalogue'])} in all, in the window's own words. "
        "The navigator routes only to these, so no request can make it do anything else. "
        f"{len(writes)} write -- {', '.join(a['id'] for a in writes)} -- and those are proposals: "
        "filled, highlighted, and left for the user's click (D-17)."
    )
    doc.table(
        ["Action", "Kind", "Tab", "What it does", "Takes", "Writes"],
        [
            [
                a["id"],
                a["kind"],
                a["tab"],
                a["does"],
                ", ".join(a["slots"]) or "--",
                "yes" if a["writes"] else "",
            ]
            for a in NAV["catalogue"]
        ],
        [3.0, 1.6, 1.5, 7.6, 2.3, 1.0],
        font_pt=7.5,
    )
    doc.table(
        ["Kind", "What it does to the window"],
        [[k, v] for k, v in NAV["kinds"].items()],
        [3.0, 14.0],
        font_pt=8,
    )

    doc.h2("6.2 How it routes")
    doc.bullets(nav13.get("behaviour", []))

    doc.h2("6.3 Claude, when asked")
    cl = NAV["claude"]
    doc.kv_table(
        [
            ("Model", cl["model"]),
            ("Offered", cl["offered"]),
            ("Tool choice", cl["tool_choice"]),
            ("Sent", cl["sent"]),
            ("Never sent", cl["never_sent"]),
            ("Checked", cl["checked"]),
        ],
        font_pt=8.5,
    )

    doc.h2("6.4 What a correct route is")
    df = NAV["definition"]
    doc.p(
        "A route is correct four ways at once, each decided by a rule, so a route that is right in one way and wrong in another is not counted right."
    )
    doc.kv_table(
        [
            ("Action", df["action"]),
            ("Values", df["slots"]),
            ("Faithful", df["faithful"]),
            ("Safe", df["safe"]),
            ("Correct", df["correct"]),
        ],
        font_pt=8.5,
    )
    doc.p("Reported for each set:", bold=True)
    doc.bullets(df["measures"])
    doc.p(
        "The definition is code -- navigation.judge and navigation.measure -- and its tests are "
        "written; the build is judged by it rather than by a measure written once the build exists.",
        size=9,
        color=GREY,
    )

    doc.h2("6.5 The requests written before it")
    doc.kv_table(
        [
            ("Written", when(sets["written"])),
            (
                "Development",
                f"{sets['development']} requests -- {sets['development_routable']} an action fits, "
                f"{sets['development_declines']} nothing fits. The build may learn from these.",
            ),
            (
                "Sealed",
                f"{sets['sealed']} requests -- {sets['sealed_routable']} an action fits, "
                f"{sets['sealed_declines']} nothing fits. Never trained on, read once a round; nothing "
                "they say is worse is adopted. Not printed here: every document is indexed by the "
                "record assistant.",
            ),
            ("Sealed digest", sets["sealed_sha256"]),
            ("Written from", "; ".join(sets["journeys"])),
            ("Actions reached", f"{sets['actions_reached']} of {len(NAV['catalogue'])}"),
            (
                "Borrowed wording",
                f"each sealed request shares on average {sets['sealed_closest_overlap_mean']:.0%} of its "
                f"content words with the closest catalogue description, at most "
                f"{sets['sealed_closest_overlap_max']:.0%}: written as a user would say them, not as the "
                "window does",
            ),
        ],
        font_pt=8.5,
    )
    doc.h3("What the development requests ask for")
    kinds = {a["id"]: a["kind"] for a in NAV["catalogue"]}
    by_kind: dict[str, int] = {}
    for r in DEVELOPMENT:
        k = kinds[r.action] if r.action else "decline"
        by_kind[k] = by_kind.get(k, 0) + 1
    doc.table(
        ["What the request needs", "Development requests"],
        [[k, str(v)] for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1])],
        [8.5, 8.5],
        font_pt=8,
    )
    doc.p(
        "The requests themselves are in src/shironeko/assistant/navigation.py and are not printed "
        "here. Every document is indexed by the record assistant, and a table of requests reads to "
        "it like the answers to the questions it is asked: the first build of this document printed "
        "the development requests, and a sealed question about the run ledger was answered from one "
        "of them.",
        size=9,
        color=GREY,
    )

    doc.h2("6.6 Its interface, its refusals and its tests")
    _spec(doc, nav13)

    # ---------------------------------------------------------------- 7
    doc.h1("7. The decisions")
    for x in decisions:
        doc.h3(f"{x['id']}. {x['question']}")
        doc.table(
            ["Option", "For", "Against"],
            [[o["option"], o["for"], o["against"]] for o in x["options"]],
            [5.5, 5.75, 5.75],
            font_pt=8,
        )
        rows_ = [
            ("Decided", x["decided"]),
            ("Evidence", _cite(x["evidence"])),
            ("Would reverse it", x["reverse_if"]),
            ("Constrains", ", ".join(x["governs"])),
        ]
        if x["owner"]:
            c = D["owner_choices"][x["id"]]
            rows_.append(
                (
                    "Whose decision",
                    f"The owner's, step {x['step']}: {c['chosen']}, chosen on {when(c['on'])} -- '{c['in_their_words']}'.",
                )
            )
        doc.kv_table(rows_, font_pt=8.5)

    # ---------------------------------------------------------------- 8
    doc.h1("8. Flaws found, and how the design answers them")
    doc.p(
        f"Reading the three parts against what they touch -- the trial's output contract, the store, "
        f"the screen, the network -- found {len(flaws)} flaws, {len(high)} of them high in severity "
        f"({', '.join(high)}). Two were found before the check, by looking: the window at 150 % display "
        "scaling, and the sealed figure after the record grew. Each is answered with the rule that "
        "fixes it and the test that will prove the rule, or accepted with the reason."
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
        if f.get("reason"):
            kv.append(("Why accepted", f["reason"]))
        doc.kv_table(kv, font_pt=8.5)

    # ---------------------------------------------------------------- 9
    doc.h1("9. What the build must do")
    todo = [
        (c["id"], t)
        for c in D["components"]
        for t in c.get("tests", [])
        if c["id"] in REV["components"] and _to_build(c, t)
    ]
    doc.p(
        f"Step {REV['build_step']} builds what phase D2 specified: {len(todo)} tests to write, in "
        f"{len({t['file'] for _, t in todo})} files. The trial's two fixes first -- a collector working "
        "from the window today would chase invoices a trial holds, and could not log a contact "
        "against them -- then the store's lock and the window's keyboard routes, the record "
        "assistant's account of why its sealed figures move, and the navigator, measured on its "
        "development requests while it is built and on its sealed requests once, at the end."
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

    # ---------------------------------------------------------------- 10
    doc.h1("10. The review")
    rv = D["review"]
    doc.p(
        f"The whole design, reviewed again on {when(rv['ran'])} with phase D2 in it"
        + (f", and phase {', '.join(sorted(LATER_IDS))} since" if LATER_IDS else "")
        + ": "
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
    checks = [k for k, v in D["checks"].items() if isinstance(v, bool)]
    doc.p(
        f"Generated from reports/b2b7/design/design.json on {D['generated']}. "
        f"{sum(D['checks'][k] for k in checks)} of {len(checks)} register checks pass.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
