# ruff: noqa: E501
"""Build 'Design-05-The-Chat-and-a-Friendlier-Window.docx'.

Phase D3, steps 43 to 45: on 27 October 2026 the owner asked for the chat extension designed, with
more of a graphical interface and a friendlier one, without changing the logic. Read from
reports/b2b7/design/design.json -- the register Designs 01 to 04 are built from -- and from
reports/b2b7/design/ui.json, the window's own register, so none of them can disagree.

No question or request from any set is printed. Every document is indexed by the record
assistant, and a document of questions would answer its own; the chat's rules are described by
what they recognise.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_ui.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_05.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import stage_status, step_status

OUT = PROJECT_ROOT / "docs" / "design" / "Design-05-The-Chat-and-a-Friendlier-Window.docx"
D = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
U = json.loads((REPORTS / "b2b7" / "design" / "ui.json").read_text(encoding="utf-8"))
F3 = json.loads((REPORTS / "b2b7" / "studies" / "chatbot.json").read_text(encoding="utf-8"))
ROAD = json.loads((REPORTS / "b2b7" / "plans" / "roadmap.json").read_text(encoding="utf-8"))
TITLES = {s["id"]: s["title"] for s in ROAD["steps"]}
REV = next(r for r in D["revisions"] if r["id"] == "D3")
REQ = {r["id"]: r for r in D["requirements"]}
COMP = {c["id"]: c for c in D["components"]}
JOURNEY = {j["name"]: j for j in D["journeys"]}


def _state(c: dict) -> str:
    if c["state"] == "new":
        return f"new: designed here, built in step {REV['build_step']}"
    revised = [r["id"] for r in D["revisions"] if c["id"] in r["components"]]
    return f"built, and revised by phase{'s' if len(revised) > 1 else ''} {' and '.join(revised)}"


def _value(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    s = str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def _cite(evidence: list[dict]) -> str:
    return "; ".join(f"{e['address']} = {_value(e['value'])}" for e in evidence) or "--"


def _to_build(c: dict, t: dict) -> bool:
    """A test step 46 has to write: one phase D3 planned for a built part, or any test of a part it
    added."""
    return t.get("revision") == REV["id"] or (c["id"] in REV["new"] and not t.get("revision"))


def _tests(doc: Doc, c: dict, tests: list[dict]) -> None:
    planned = sum(_to_build(c, t) for t in tests)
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


def _spec(doc: Doc, c: dict) -> None:
    """A new part as the register specifies it: interface, rules, refusals and tests."""
    doc.p(c["does"])
    doc.kv_table(
        [
            ("State", _state(c)),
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
    doc.h3("The tests that prove it")
    _tests(doc, c, c.get("tests", []))


def build() -> None:
    doc = Doc(footer_label="Design 05")
    steps = step_status()
    stage = next(s for s in stage_status() if s["stage"] == "design")
    reqs = [REQ[r] for r in REV["requirements"]]
    decisions = [x for x in D["decisions"] if x["id"] in REV["decisions"]]
    flaws = [f for f in D["flaws"] if f["id"] in REV["flaws"]]
    by_answer = {
        a: sum(f["answer"] == a for f in flaws) for a in ("fixed", "mitigated", "accepted")
    }
    high = [f["id"] for f in flaws if f["severity"] == "high"]
    contract, chat, mf = U["contract"], U["chat"], U["model_functions"]
    bk = F3["experiment"]["by_kind"]
    computations = [bk["aggregate"], bk["global"]]
    asked = sum(k["questions"] for k in computations)

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 05", bold=True, size=24, color=NAVY, after=2)
    doc.p("The chat and a friendlier window", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(D["generated"])),
            (
                "What this is",
                "Phase D3 of the design stage, steps 43 to 45. Feasibility 03 found a chat over the "
                "project's record and a team's ledger feasible as an extension, and named what it "
                "needs; the owner then asked for it designed, with a friendlier, more graphical "
                "window around it, and the logic left as it is. This designs both before any of it "
                "is built.",
            ),
            ("In the owner's words", REV["why"].split(": ", 1)[-1]),
            (
                "In numbers",
                f"{len(reqs)} requirements ({sum(r['status'] == 'met' for r in reqs)} met from the day it "
                f"was written, {sum(r['status'] == 'to design' for r in reqs)} to build); "
                f"{len(REV['components'])} components touched, {len(REV['new'])} of them new; "
                f"{len(decisions)} decisions; {len(flaws)} flaws found ({by_answer['fixed']} fixed by a "
                f"rule and a planned test, {by_answer['mitigated']} mitigated with its residual stated); "
                f"{REV['planned_tests']} tests planned for the build, {REV['planned_tests_written']} "
                "written so far.",
            ),
            (
                "Without changing the logic",
                f"{len(contract['frozen'])} logic modules fingerprinted on "
                f"{when(contract['fingerprinted'])} and compared on every push -- "
                + (
                    "all unchanged today"
                    if contract["every_frozen_module_is_unchanged"]
                    else f"changed since: {', '.join(contract['changed'])}"
                )
                + f"; {len(contract['planned_to_change'])} files planned to change, each with its "
                f"step; {len(contract['new_files'])} new; {len(contract['not_logic'])} hold no logic. "
                "Every module of the package is in one of the four.",
            ),
            (
                "The chat in one line",
                "Each message goes, by rules tried in order on this machine, to the one part that "
                "can answer it -- an invoice's row, a read-only query, the work list, the navigator "
                "or the record -- and the reply says which part answered and what it rests on. "
                "Claude is optional; of a team's ledger it sees the column names and the question, "
                "never a row.",
            ),
            (
                "The design stage",
                f"{stage['status']} -- first closed {stage['first_closed']}; re-opened "
                f"{stage['reopened']}; extended {stage['extended']}."
                + (
                    f" Closed again since: {stage['closed']}."
                    if stage.get("closed")
                    else " Closing it again is the owner's decision."
                ),
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_ui.py", '
                "then design/b2b7_design.py and documents/build_design_05.py",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. What phase D3 changes")
    db = F3["experiment"]["database"]
    doc.p(
        f"Feasibility 03 pointed the record assistant's retrieval at {db['invoices']:,} real open "
        f"invoices. It answered {bk['lookup']['correct']} of {bk['lookup']['questions']} lookups "
        f"right, {bk['aggregate']['correct']} of {bk['aggregate']['questions']} computations over "
        f"one agency and {bk['global']['correct']} of {bk['global']['questions']} over the whole "
        f"ledger -- and answered {sum(k['answered'] for k in computations)} of those {asked} "
        "computations anyway, each from the figure of the invoice it found first. A chat built "
        "from retrieval alone would do the same to a team's ledger, as confidently. The window, "
        "meanwhile, opens on the full run report, text first, and a first cycle means correcting a "
        "JSON file by hand."
    )
    doc.p(
        "Phase D3 designs a chat that routes each message to the part that can answer it, with a "
        "read-only query tool for the computations retrieval cannot do; a window with a home "
        "screen, a sidebar, a guided first cycle and a result at a glance; and the owner's "
        "condition -- no change to the logic -- as a test that runs on every push."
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
        "A condition the owner sets is only as good as the check that holds it. 'Without changing "
        "the logic' is therefore a contract with three parts: the views compute nothing, the "
        "window's model only calls the logic and shapes its results, and every logic module no "
        "planned build touches is fingerprinted here -- the fingerprints typed into the register, "
        "not computed by it, so regenerating the register cannot make a changed module pass.",
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. What it must meet")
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

    # ---------------------------------------------------------------- 3
    doc.h1("3. The window, friendlier")
    doc.h2("3.1 Principles")
    doc.table(
        ["Principle", "What it means"],
        [[p["name"], p["means"]] for p in U["principles"]],
        [4.0, 13.0],
        font_pt=8.5,
    )
    doc.h2("3.2 Where things are")
    doc.p(
        "Four tabs become five places in a sidebar, each an icon, a word and a shortcut, with home "
        "first. On every screen:"
    )
    doc.bullets(U["everywhere"])
    doc.table(
        ["Place", "Key", "Screen"],
        [[n["place"], n["key"], n["screen"]] for n in U["navigation"]],
        [7.0, 4.0, 6.0],
        font_pt=8.5,
    )
    doc.h2("3.3 The screens")
    doc.p(
        f"{len(U['screens'])} screens. Each names the functions of the window's model it calls: "
        f"{len(mf['existing'])} the model has today and {len(mf['new'])} the build adds, each a "
        "wrapper over logic that exists -- "
        + (
            "and every call resolves to one or the other."
            if mf["every_call_resolves"]
            else f"and {', '.join(mf['unresolved'])} resolve to neither."
        )
    )
    doc.table(
        ["ID", "Screen", "For", "What it shows", "Calls"],
        [
            [s["id"], s["name"], s["for"], "; ".join(s["elements"]), ", ".join(s["calls"])]
            for s in U["screens"]
        ],
        [1.0, 2.4, 4.2, 7.0, 2.4],
        font_pt=7.5,
    )
    doc.figure(
        PROJECT_ROOT / U["wireframes"]["home"],
        "Figure 1. Home: what to do next, and the last cycle at a glance.",
        16.0,
    )
    doc.figure(
        PROJECT_ROOT / U["wireframes"]["guide"],
        "Figure 2. A first cycle, guided: the export's columns matched in a table, each suggestion "
        "shown with the column's first values and confirmed before Run.",
        16.0,
    )
    doc.figure(
        PROJECT_ROOT / U["wireframes"]["results"],
        "Figure 3. A cycle's result: cards, each a field of the run report, before the list and "
        "the full report.",
        16.0,
    )
    doc.h2("3.4 Colour, type and space")
    tok = U["tokens"]
    doc.p(
        "Every colour that carries a meaning carries a word with it (FL-33), and every pair of text "
        "and background the window draws is checked against 4.5 to 1 -- "
        + (
            f"all pass, the lowest at {min(p['ratio'] for p in tok['text_on']):.2f} to 1."
            if tok["every_text_pair_passes"]
            else "and at least one does not."
        )
    )
    doc.table(
        ["Text", "On", "Contrast", "Passes 4.5 : 1"],
        [
            [
                f"{p['text']} {tok['colours'][p['text']]}",
                f"{p['on']} {tok['colours'][p['on']]}",
                f"{p['ratio']:.2f} : 1",
                "yes" if p["ratio"] >= 4.5 else "NO",
            ]
            for p in tok["text_on"]
        ],
        [4.6, 4.6, 3.8, 4.0],
        font_pt=8.5,
    )
    doc.kv_table(
        [(k, v) for k, v in tok["type"].items()] + [(k, v) for k, v in tok["spacing"].items()],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 4
    c14 = COMP["C-14"]
    doc.h1("4. C-14 The chat")
    doc.numbered(JOURNEY["Asking about the book"]["steps"])
    doc.figure(
        PROJECT_ROOT / U["wireframes"]["chat"],
        "Figure 4. The chat: each reply marked with the part that answered and what it rests on.",
        16.0,
    )
    doc.h2("4.1 The router")
    doc.p(
        "Rules tried in order, on this machine (D-18). Claude is asked only once a rule has chosen "
        "the part, and only to write the query or word the reply -- and for a team's ledger, from "
        "its column names alone (D-19)."
    )
    doc.figure(
        PROJECT_ROOT / U["wireframes"]["router"],
        "Figure 5. The router: one message, six rules tried in order, one part answering.",
        16.0,
    )
    doc.table(
        ["Order", "When the message", "Part", "Offline", "With Claude"],
        [
            [str(r["order"]), r["when"], r["tool"], r["offline"], r["with_claude"]]
            for r in chat["routes"]
        ],
        [1.2, 4.6, 2.4, 4.6, 4.2],
        font_pt=7.5,
    )
    doc.p(
        "Words that mark a computation: " + ", ".join(chat["computation_words"]) + ".",
        size=9,
        color=GREY,
    )
    doc.h2("4.2 Its interface, rules, refusals and tests")
    _spec(doc, c14)

    # ---------------------------------------------------------------- 5
    c15 = COMP["C-15"]
    doc.h1("5. C-15 The query tool")
    doc.p(
        "Feasibility 03's finding, answered: a computation over a ledger is a query, not a passage. "
        "The tool holds the ledger the last cycle read in Python's own sqlite3, in memory and "
        "read-only, and answers a computation with one bounded SELECT -- from a template on this "
        "machine first, from Claude only when asked and no template fits."
    )
    doc.table(
        ["Template", "Answers"],
        [[t["template"], t["answers"]] for t in chat["query_templates"]],
        [3.5, 13.5],
        font_pt=8.5,
    )
    sch = chat["schema"]
    doc.kv_table(
        [
            ("The table", sch["table"]),
            ("Required columns", ", ".join(sch["required"])),
            ("Derived when absent", ", ".join(sch["derivable"])),
            ("Optional", ", ".join(sch["optional"])),
            ("Sent to Claude", sch["sent_to_claude"]),
            (
                "Bounds",
                f"at most {chat['bounds']['max_rows']} rows back, and {chat['bounds']['max_seconds']:g} "
                "seconds to run, before a query is stopped (FL-28)",
            ),
        ],
        font_pt=8.5,
    )
    _spec(doc, c15)

    # ---------------------------------------------------------------- 6
    c11 = COMP["C-11"]
    later_rules = [
        b for b in c11.get("behaviour", []) if any(b.startswith(f"({f})") for f in REV["flaws"])
    ]
    d3_tests = [t for t in c11.get("tests", []) if t.get("revision") == REV["id"]]
    doc.h1("6. C-11 The window, revised")
    doc.p(
        "The window keeps its model and its views apart: the model is the only part that calls the "
        "logic, and the views show what it gives them. Phase D3 adds screens and the functions they "
        "need, and nothing else."
    )
    doc.numbered(JOURNEY["A first cycle, guided"]["steps"])
    doc.h3("What the model gains")
    doc.table(
        ["Function", "What it gives the screen", "Calls"],
        [[n, what, ", ".join(mf["wraps"].get(n, []))] for n, what in mf["new"].items()],
        [3.2, 8.8, 5.0],
        font_pt=8,
    )
    doc.h3("Rules phase D3 adds")
    doc.bullets(later_rules)
    doc.h3("The tests phase D3 adds")
    _tests(doc, c11, d3_tests)

    # ---------------------------------------------------------------- 7
    doc.h1("7. Without changing the logic: the contract")
    doc.bullets(contract["rules"])
    doc.p(
        f"Fingerprinted on {when(contract['fingerprinted'])}: each module's text, its line endings "
        "made the same on every system, digested and typed into the register. "
        "tests/scripts/test_ui.py compares each with the file as it stands on every push, and "
        "checks that every module of the package sits in exactly one of the four groups below."
    )
    doc.table(
        ["Logic module, frozen", "Fingerprint", "Unchanged"],
        [
            [p, h[:16] + "...", "no" if p in contract["changed"] else "yes"]
            for p, h in contract["frozen"].items()
        ],
        [8.5, 5.5, 3.0],
        font_pt=7.5,
    )
    doc.table(
        ["Planned to change", "When, and why"],
        [[p, why] for p, why in contract["planned_to_change"].items()],
        [6.5, 10.5],
        font_pt=7.5,
    )
    doc.table(
        ["New file", "Built in"],
        [[p, why] for p, why in contract["new_files"].items()],
        [6.5, 10.5],
        font_pt=7.5,
    )
    doc.table(
        ["Holds no logic", "What it is"],
        [[p, why] for p, why in contract["not_logic"].items()],
        [6.5, 10.5],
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
        doc.kv_table(
            [
                ("Decided", x["decided"]),
                ("Evidence", _cite(x["evidence"])),
                ("Would reverse it", x["reverse_if"]),
                ("Constrains", ", ".join(x["governs"])),
            ],
            font_pt=8.5,
        )

    # ---------------------------------------------------------------- 9
    doc.h1("9. Flaws found, and how the design answers them")
    doc.p(
        f"Reading the new parts against what they touch -- what Claude could write, what the router "
        f"cannot recognise, the store, the trial, the conversation and the owner's condition -- found "
        f"{len(flaws)} flaws, {len(high)} of them high in severity ({', '.join(high)}). Each is fixed "
        "by a rule and a test that will prove it, or mitigated with what is left stated."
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
        if f.get("reason"):
            kv.append(("Why accepted", f["reason"]))
        doc.kv_table(kv, font_pt=8.5)

    # ---------------------------------------------------------------- 10
    doc.h1("10. What the build must do")
    todo = [
        (c["id"], t)
        for c in D["components"]
        for t in c.get("tests", [])
        if c["id"] in REV["components"] and _to_build(c, t)
    ]
    doc.p(
        f"Step {REV['build_step']} builds what phase D3 specified: {len(todo)} tests to write, in "
        f"{len({t['file'] for _, t in todo})} files. The query tool first -- its authoriser and "
        "bounds, and a late rate that is the cycle's own -- then the chat's router, with nothing of a "
        "ledger sent and no held invoice offered for chasing; then the window's screens, each "
        "showing only what its model gives it. It follows step 39, whose navigator the chat routes "
        "to; and nothing in either changes a frozen module."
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
    doc.h1("11. The review")
    rv = D["review"]
    doc.p(
        f"The whole design, reviewed again on {when(rv['ran'])} with phase D3 in it: "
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
        f"Generated from reports/b2b7/design/design.json and design/ui.json on {D['generated']}. "
        f"{sum(D['checks'][k] for k in checks)} of {len(checks)} register checks pass.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
