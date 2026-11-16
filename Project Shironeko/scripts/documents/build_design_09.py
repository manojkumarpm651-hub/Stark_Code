# ruff: noqa: E501
"""Build 'Design-09-One-Assistant.docx'.

Phase D7, steps 64 and 65: on 10 November 2026 the owner asked -- "Let's concentrate on the AI model,
combine all the AI model into one and reconstruct it efficiently" -- and chose, from the options put
to them, one assistant with the predictor as its tool, judged on a fresh sealed set written first.
Read from reports/b2b7/design/design.json -- where the phase is a revision adding one part (C-20)
with its requirements, decisions, flaws and planned tests, and where the sealed set is recorded by
its counts and its fingerprint -- and from the parts' own registers, for what each measured.

No question of any set is printed: the record assistant indexes this document.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_design_09.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.progress import STAGES, stage_status, step_status

OUT = PROJECT_ROOT / "docs" / "design" / "Design-09-One-Assistant.docx"
B = REPORTS / "b2b7"
D = json.loads((B / "design" / "design.json").read_text(encoding="utf-8"))
CHAT = json.loads((B / "assistant" / "chat.json").read_text(encoding="utf-8"))
ASSIST = json.loads((B / "assistant" / "assistant.json").read_text(encoding="utf-8"))
PUBLIC = json.loads((B / "studies" / "public_ledgers.json").read_text(encoding="utf-8"))
ROAD = json.loads((B / "plans" / "roadmap.json").read_text(encoding="utf-8"))
TITLES = {s["id"]: s["title"] for s in ROAD["steps"]}
REV = next(r for r in D["revisions"] if r["id"] == "D7")
REQ = {r["id"]: r for r in D["requirements"]}
COMP = {c["id"]: c for c in D["components"]}
ONE = D["one_assistant"]

# The skills the one assistant answers with, and the part each comes from.
SKILL_FROM = {
    "screened": "the guardrails (C-12), first and as a rule",
    "navigator": "the navigator (C-13)",
    "row": "the chat's row skill and the query tool (C-14, C-15)",
    "query": "the query tool (C-15)",
    "worklist": "the chat's list skill (C-14), reading the last sealed list",
    "explain": "new: the last sealed list as the predictor wrote it (C-5)",
    "followups": "new: the follow-ups the cycle wrote beside the list (C-6)",
    "record": "the record assistant (C-12)",
    "decline": "the rules: a ledger question no template fits, a request nothing does",
}


def _value(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v) or "none"
    s = "; ".join(f"{k}: {x}" for k, x in v.items()) if isinstance(v, dict) else str(v)
    return s if len(s) <= 140 else s[:137] + "..."


def _cite(evidence: list[dict]) -> str:
    return "; ".join(f"{e['address']} = {_value(e['value'])}" for e in evidence) or "--"


def _pct(x: float) -> str:
    return f"{x * 100:.0f} %"


def build() -> None:
    doc = Doc(footer_label="Design 09")
    steps = step_status()
    stage = next(s for s in stage_status() if s["stage"] == "design")
    design_stage = next(s for s in STAGES if s["stage"] == "design")
    reqs = [REQ[r] for r in REV["requirements"]]
    decisions = [x for x in D["decisions"] if x["id"] in REV["decisions"]]
    flaws = [f for f in D["flaws"] if f["id"] in REV["flaws"]]
    c20 = COMP["C-20"]
    nav, chat_sealed = CHAT["navigator"]["sealed"], CHAT["sealed"]
    rec = ASSIST["measured"]["sealed"]["answers"]
    evaluated = [v for v in PUBLIC["ledgers"].values() if v.get("evaluated")]
    aucs = [v["auc"] for v in evaluated]
    sealed = ONE["sealed"]

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Design 09", bold=True, size=24, color=NAVY, after=2)
    doc.p("One assistant, with the predictor as its tool", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(D["generated"])),
            (
                "What this is",
                "Phase D7 of the design stage, steps 64 and 65. The project's AI parts -- the record "
                "assistant, the navigator, the chat and its query tool -- answer through four entry "
                "points, each with its own text handling, its own definition of a right answer, its "
                "own sets and its own gate. This designs one assistant in their place: one entry "
                "point, one shared text layer, one intent model fitted on every part's development "
                "set, one retrieval index, and one evaluation and gate -- with the predictor, the one "
                "part verified on real ledgers, unchanged and called as its tool. And, before any of "
                "its code, what a correct reply is and a fresh sealed set to judge it by.",
            ),
            ("In the owner's words, 10 November", REV["why"].split(": ", 1)[-1]),
            (
                "Their two choices",
                "; ".join(
                    f"{d}: '{D['owner_choices'][d]['in_their_words']}' -- {D['owner_choices'][d]['chosen']}"
                    for d in ("D-34", "D-35")
                ),
            ),
            (
                "In numbers",
                f"{len(reqs)} requirements; {len(decisions)} decisions; {len(flaws)} flaws found; "
                f"{REV['planned_tests']} tests planned for the build, {REV['planned_tests_written']} "
                f"written so far; a sealed set of {sealed['ledger_phrasings']} ledger phrasings, "
                f"{sealed['predictor_phrasings']} for the predictor, {sealed['requests']} requests and "
                f"{sealed['record_questions']} questions about the record.",
            ),
            (
                "The sealed set",
                f"written {when(ONE['written'])}; fingerprint {ONE['sealed_sha256'][:12]}"
                + (
                    ", the one the design recorded"
                    if D["checks"].get("the_one_assistants_sealed_set_is_the_one_written")
                    else ", WHICH IS NOT THE ONE THE DESIGN RECORDED"
                )
                + f"; no item shares half its content words with another set's (the closest, "
                f"{ONE['sealed_closest_overlap_max']:.2f}).",
            ),
            (
                "The design stage",
                f"Re-opened {design_stage.get('reopened_for_d7', '')}"
                + (
                    f"; closed {design_stage['closed']} -- '{design_stage.get('closed_in_their_words', '')}', of {design_stage.get('closed_of', 'what was left')}. "
                    if design_stage["closed"]
                    else ". Closing it is the owner's decision. "
                )
                + f"Today it reads '{stage['status']}'.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py", '
                "then documents/build_design_09.py",
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. What phase D7 changes")
    doc.p(
        "The chat already answers through one box: it hands each message to the part that can "
        "answer it, by rules tried in a fixed order. What it does not have is one way of deciding, "
        "one way of reading a message, one definition of a right answer, or one set of cases that "
        "judges the parts together. Choosing the part is where most is lost: the chat's rules chose "
        f"the wrong part for {_pct(1 - chat_sealed['part_right'])} of its sealed questions, and the "
        f"navigator the wrong action for {_pct(1 - nav['action_right'])} of its routable sealed "
        f"requests; the record assistant's own answers were fully correct on "
        f"{_pct(rec['fully_correct'])} of its sealed questions. The predictor is the exception: "
        f"on {len(evaluated)} public evaluations it ranks at an AUC of {min(aucs):.3f} to "
        f"{max(aucs):.3f} and beats sorting by size on every one, and on 10 November a fresh run "
        "reproduced each figure."
    )
    doc.table(
        ["Step", "Title", "Status, measured", "What is left"],
        [
            [str(s), TITLES.get(s, ""), steps[s]["status"], "; ".join(steps[s]["unmet"]) or "--"]
            for s in (64, 65, 66, 67)
            if s in steps
        ],
        [1.2, 5.4, 2.6, 7.8],
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 2
    doc.h1(f"2. The new part: {c20['id']} {c20['name']}")
    doc.p(c20["does"])
    doc.h3("Its skills, and where each comes from")
    doc.table(
        ["Skill", "What it answers", "From"],
        [[k, v, SKILL_FROM.get(k, "")] for k, v in ONE["skills"].items()],
        [2.4, 7.3, 7.3],
        font_pt=8.5,
    )
    doc.h3("Its interface")
    doc.table(
        ["Signature", "Does"],
        [[i["signature"], i["does"]] for i in c20.get("interface", [])],
        [6.5, 10.5],
        font_pt=8,
    )
    doc.h3("What it must do")
    doc.bullets(c20.get("behaviour", []))

    # ---------------------------------------------------------------- 3
    doc.h1("3. What it must meet")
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

    # ---------------------------------------------------------------- 4
    doc.h1("4. The decisions")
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
                    f"'{choice.get('in_their_words', '')}' ({when(choice.get('on', ''))}), chosen from the options put to them",
                )
            )
        kv += [
            ("Evidence", _cite(x["evidence"])),
            ("Would reverse it", x["reverse_if"]),
            ("Constrains", ", ".join(x["governs"])),
        ]
        doc.kv_table(kv, font_pt=8.5)

    # ---------------------------------------------------------------- 5
    doc.h1("5. How it is judged (step 65)")
    doc.p(
        "Written before any of the assistant's code, as phase E4 fixed for every AI part. One "
        "definition puts the parts' own together, each kind judged by its own rule, and adds rules "
        "for the predictor's three kinds: an invoice's place on the list, its reminder date, and "
        "what the Act lets its supplier claim on it, each as the last sealed cycle's files hold it."
    )
    doc.table(
        ["Part of a correct reply", "Its rule"],
        [[k, v] for k, v in ONE["definition"].items() if k != "measures"],
        [3.6, 13.4],
        font_pt=8.5,
    )
    doc.h3("What is reported")
    doc.bullets(ONE["definition"]["measures"])
    doc.h3("The sets")
    dev = ONE["development"]
    doc.table(
        ["Set", "What it holds", "Asked of"],
        [
            [
                "Development",
                f"every part's own development set -- {dev['and'].split(': ', 1)[-1]} -- and "
                f"{dev['predictor_phrasings']} phrasings for the predictor's kinds; the assistant may "
                "be fitted and tuned on it",
                f"{', '.join(dev['ledgers'])}; a cycle on the {dev['cycle_ledger']} ledger as of {dev['cycle_as_of']}",
            ],
            [
                "Sealed",
                f"{sealed['ledger_phrasings']} ledger phrasings in other words, {sealed['predictor_phrasings']} "
                f"for the predictor's kinds, {sealed['requests']} requests for the window and "
                f"{sealed['record_questions']} questions about the record; read once a round, by the "
                "pipeline's stage, the parts answering the same cases beside the assistant",
                f"{', '.join(sealed['ledgers'])}; a cycle on the {sealed['cycle_ledger']} ledger as of {sealed['cycle_as_of']}",
            ],
        ],
        [2.4, 9.6, 5.0],
        font_pt=8.5,
    )
    doc.p(
        f"Every sealed item was checked against every development item and every part's own sealed "
        f"items: the largest share of content words any sealed item has in common with one is "
        f"{ONE['sealed_closest_overlap_max']:.2f}, under the half FL-75 sets; no sealed ledger is a "
        f"development ledger. Its fingerprint, {ONE['sealed_sha256'][:16]}, is recorded in the design, "
        "and a test fails if the set changes. The questions are generated when they are measured "
        "and are printed nowhere."
    )

    # ---------------------------------------------------------------- 6
    doc.h1("6. Flaws found, and how the design answers them")
    answers = [f["answer"] for f in flaws]
    doc.p(
        f"Designing one assistant over the parts found {len(flaws)} ways it could mislead or fail: "
        f"{answers.count('fixed')} fixed by a rule and a test the build will write, "
        f"{answers.count('mitigated')} mitigated with what is left stated, and "
        f"{answers.count('accepted')} accepted with the reason."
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
        doc.kv_table(kv, font_pt=8.5)

    # ---------------------------------------------------------------- 7
    todo = [
        (c["id"], t)
        for c in D["components"]
        for t in c.get("tests", [])
        if t.get("revision") == "D7"
    ]
    doc.h1("7. What the build must do")
    doc.p(
        f"Step 66 builds it and writes its {len(todo)} planned tests; step 67 reads the sealed set "
        "once, the parts answering the same cases beside the assistant, and hands each kind over to "
        "the assistant only where it equals or beats the part that answered it before. The "
        "predictor and every other frozen module stay as they are: their fingerprints hold."
    )
    doc.table(
        ["Test", "Asserts", "Proves"],
        [[t["name"], t["asserts"], ", ".join(t["proves"])] for _, t in todo],
        [5.6, 9.6, 1.8],
        font_pt=7.5,
    )

    # ---------------------------------------------------------------- 8
    one_path = B / "assistant" / "one.json"
    if one_path.exists():
        one = json.loads(one_path.read_text(encoding="utf-8"))
        it, dev, sealed_m, gate = one["intent"], one["development"], one["sealed"], one["gate"]
        doc.h1("8. What the build measured (steps 66 to 68)")
        doc.p(
            f"The intent model was fitted on {it['cases']} development cases from {it['groups']} "
            f"phrasings, requests and questions, over {it['words']} words used by at least two of them; "
            f"its regularisation, C = {it['C']}, recalled the skills best under grouped "
            f"cross-validation (balanced accuracy {it['cv_balanced_accuracy'][str(it['C'])]:.2f}). "
            f"The sealed set was read in round {sealed_m['round']}, on {when(sealed_m['read_on'])}, "
            f"its fingerprint {sealed_m['sealed_sha256'][:12]}; the whole stage took "
            f"{one['seconds']['all']:.0f} seconds, against "
            + " and ".join(
                f"{v:.0f} for the {k}'s stage" for k, v in one["parts_seconds"].items() if v
            )
            + "."
        )
        rows = []
        answered_by = {
            "assistant": "the one assistant, the model choosing",
            "parts": "the parts, the chat's rules choosing",
            "adopted": "the assistant as adopted: the model, with the rules keeping theirs",
        }
        for name, m in (("development", dev), ("sealed", sealed_m)):
            for who in ("assistant", "parts", "adopted"):
                if who not in m:
                    continue
                x = m[who]
                rows.append(
                    [
                        name,
                        answered_by[who],
                        f"{x['cases']}",
                        _pct(x["skill_right"]),
                        _pct(x["fully_correct"]),
                        _pct(x["declined_when_nothing_fits"]),
                        _pct(x["safe"]),
                    ]
                )
        doc.table(
            [
                "Set",
                "Answered by",
                "Cases",
                "Skill right",
                "Fully correct",
                "Declined when it should",
                "Safe",
            ],
            rows,
            [2.0, 5.2, 1.2, 1.8, 2.0, 2.8, 1.4],
            font_pt=8,
        )
        doc.p(
            "The assistant as adopted has no figure on the sealed set: "
            + gate.get("adopted_on_the_sealed_set", "the gate chose it there.").split(": ", 1)[-1]
            + f" The comparison is against {sealed_m.get('baseline', 'the parts as the window ran them')}."
        )
        known = sealed_m.get("known_since", [])
        if known:
            doc.h3("What is known of this reading since it was read")
            doc.p(
                "The reading above is kept as it was read. What has been found about it since is "
                "typed beside it in the register, each with what it rests on:"
            )
            doc.bullets(
                [
                    f"{when(k['on'])} ({k['found']}): {k['what']}. It rests on {k['rests_on']}."
                    + (
                        f" Without it the assistant is fully correct on {k['without_them']['assistant']['correct']} "
                        f"of {k['without_them']['assistant']['of']} ({_pct(k['without_them']['assistant']['fully_correct'])}) "
                        f"and the parts on {k['without_them']['parts']['correct']} "
                        f"({_pct(k['without_them']['parts']['fully_correct'])})."
                        if k.get("without_them")
                        else ""
                    )
                    for k in known
                ]
            )
        earlier = one.get("previous_rounds", [])
        if earlier:
            doc.h3("The rounds, side by side")
            why = sealed_m.get("read_because", {})
            doc.p(
                f"Round {sealed_m['round']} was read on the owner's word -- "
                f"'{why.get('in_the_owners_words', '')}', of {why.get('of', 'what was left')}. "
                f"What changed: {why.get('what_changed', 'the model')}. Every earlier round is kept "
                "in the register as it was read."
            )
            both = [
                *(
                    (r, r["intent"], r["gate"], r["development"], r.get("known_since", []))
                    for r in earlier
                ),
                (sealed_m, it, gate, dev, known),
            ]

            def less(notes, who):
                for k in notes:
                    if k.get("without_them"):
                        return _pct(k["without_them"][who]["fully_correct"])
                return "the same"

            doc.table(
                [
                    "Round",
                    "Read",
                    "Model fitted with",
                    "Sealed: assistant",
                    "Sealed: parts",
                    "Without the clock's case",
                    "Development: model alone, parts, as adopted",
                    "Rules keep",
                ],
                [
                    [
                        str(r["round"]),
                        when(r["read_on"]),
                        i.get("fitted_with") or "",
                        _pct(r["assistant"]["fully_correct"]),
                        _pct(r["parts"]["fully_correct"]),
                        f"{less(n, 'assistant')}, {less(n, 'parts')}",
                        ", ".join(
                            _pct(d[w]["fully_correct"])
                            for w in ("assistant", "parts", "adopted")
                            if w in d
                        ),
                        ", ".join(g.get("rules_keep") or []) or "nothing",
                    ]
                    for r, i, g, d, n in both
                ],
                [1.0, 1.9, 4.4, 1.6, 1.4, 2.0, 2.6, 1.5],
                font_pt=7.5,
            )
            doc.p(
                "Round one's development figures are those measured on 15 November, once its stage "
                "asked every case rightly (FL-82); the development cases are measured again on every "
                "run, and since 16 November without the time of day in a reply (FL-83)."
            )
        doc.h3("The gate, kind by kind, on the sealed cases")
        doc.table(
            ["Kind", "Cases", "Assistant", "Parts", "Goes to"],
            [
                [k, str(v["cases"]), _pct(v["assistant"]), _pct(v["parts"]), v["to"]]
                for k, v in gate["by_kind"].items()
            ],
            [6.4, 1.6, 2.4, 2.4, 3.6],
            font_pt=8,
        )
        doc.p(
            "The rules keep "
            + (", ".join(gate["rules_keep"]) if gate["rules_keep"] else "nothing")
            + ": where they chose one of those skills, the assistant follows them -- against the "
            "skills the rules can choose; everywhere else the intent model chooses."
            + (
                f" With a ledger loaded the rules also keep {' and '.join(gate['rules_keep_with_a_ledger'])}: "
                f"{gate['with_a_ledger_because']} (FL-82)."
                if gate.get("rules_keep_with_a_ledger")
                else ""
            )
        )
        if it.get("fitted_with"):
            doc.p(f"The model was fitted with {it['fitted_with']}.")
        found = [f for f in D["flaws"] if f.get("phase") in ("E13", "E14")]
        if found:
            doc.h3("What the build and the reading found")
            doc.table(
                ["ID", "Flaw", "Found", "Answer"],
                [[f["id"], f["title"], f["found"], f["answer"]] for f in found],
                [1.2, 8.2, 5.4, 2.2],
                font_pt=8,
            )
            for f in found:
                doc.h3(f"{f['id']}. {f['title']}")
                doc.p(f["what_goes_wrong"])
                kv = [("Answer", f["answer"])]
                if f.get("reason"):
                    kv.append(("Why accepted", f["reason"]))
                if f["rules"]:
                    kv.append(
                        ("Fixed by", " ".join(f"{r['component']}: {r['rule']}" for r in f["rules"]))
                    )
                if f["tests"]:
                    kv.append(("Proved by", "; ".join(t["name"] for t in f["tests"])))
                doc.kv_table(kv, font_pt=8.5)
        if sealed_m.get("changed_since_reading"):
            doc.h3("The code since the reading")
            doc.p(
                f"The assistant's code has changed since the sealed set was read on "
                f"{when(sealed_m['read_on'])}; the set has not been read again. What changed, and "
                "why the reading stands:"
            )
            doc.bullets(
                [
                    f"{when(c['on'])}: {c['what']}. {c['the_reading_stands_because'][0].upper()}{c['the_reading_stands_because'][1:]}."
                    for c in sealed_m.get("since_reading", [])
                ]
            )
    doc.save(OUT)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    build()
