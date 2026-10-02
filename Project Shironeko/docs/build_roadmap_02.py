# ruff: noqa: E501
"""Build 'Roadmap-02-Execution-Plan.docx'.

Every date, duration and step title comes from reports/b2b7/plan.json (scripts/b2b7_plan.py),
which reads its steps from roadmap.json rather than restating them -- so this document and
Roadmap 01 cannot disagree about what a step is or what it depends on.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_plan.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_roadmap_02.py"
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from shironeko.paths import PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Roadmap-02-Execution-Plan.docx"
P = json.loads((REPORTS / "b2b7" / "plan.json").read_text(encoding="utf-8"))
R = json.loads((REPORTS / "b2b7" / "roadmap.json").read_text(encoding="utf-8"))
PHASES, GATES, RISKS, BRANCH = P["phases"], P["gates"], P["risks"], P["no_partner_branch"]
TRACK_A = [p for p in PHASES if p["track"] == "A"]
TRACK_B = [p for p in PHASES if p["track"] == "B"]


def pretty(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{d.day} {d:%b} {d.year}"


def build() -> None:
    doc = Doc(footer_label="Roadmap 02")

    # ---------------------------------------------------------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Roadmap 02", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "The execution plan: two tracks, three gates, and a branch for the thing we cannot control",
        size=13,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", pretty(P["generated"])),
            (
                "Scope",
                f"Roadmap 01 ranked {P['steps_total']} steps by what each would change about what the project can claim. "
                "This schedules them: dependency order, working-day estimates, the gates where a decision is due, and "
                "what happens if no partner ever appears.",
            ),
            (
                "How it relates to Roadmap 01",
                "It does not restate the steps. The generator reads them from roadmap.json and schedules those same "
                "objects, then refuses to build unless every step is scheduled exactly once and no phase precedes "
                "something it depends on. Writing it that way found a wrong dependency in Roadmap 01 on the first run -- "
                "the partner ledger was recorded as unblocking the Oklahoma back-series and a document correction, "
                "neither of which needs a partner. Corrected before this plan was scheduled.",
            ),
            (
                "Shape of it",
                f"Track A is {P['steps_in_track_a']} steps and {P['track_a_work_days']} working days, needs nothing the project does not "
                f"already have, and finishes {pretty(P['track_a_finishes'])}. Track B is {P['steps_in_track_b']} steps and "
                f"{P['track_b_work_days']} working days of work, and is gated on one supplier sharing a ledger -- a gate that cannot be "
                "opened by working harder.",
            ),
            (
                "The honest headline",
                "Everything that can be done without a partner takes about two working weeks. Everything that would turn "
                "a measured ranking into a measured amount of money is blocked on one relationship. The plan is built so "
                "that the first does not wait on the second, and so that the second failing is a branch rather than a stall.",
            ),
        ]
    )

    doc.h2("Contents")
    doc.numbered(
        [
            "Is the original idea intact?",
            "Track A: everything that needs no partner",
            "Track B: everything that does",
            "The three gates",
            "If no partner ever appears",
            "Risks, and what is already done about them",
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. Is the original idea intact?")
    doc.p(
        "The project began as a sequence of instructions: isolate the work, fix the language, put the dependencies in "
        "one place, build a machine-learning project skeleton, create a clean private repository, find a real problem "
        "from primary sources, choose one, prove it is feasible, explain it plainly, analyse the behaviour behind it, "
        "audit the result, and build a solution. Each was checked against the repository before this plan was written."
    )
    doc.table(
        ["The original instruction", "State"],
        [
            [
                "Isolate the work to one workspace",
                "Intact. No commit in the project's history touches a path outside it.",
            ],
            [
                "Fix the language and put every dependency in Dependencies/",
                "Intact. Python 3.13.9 in a virtualenv inside Dependencies/, pinned by pyproject to >=3.13,<3.14. "
                "Changed with consent: the stack was pruned from 181 packages to 53 after an audit found 1.4 GiB of it "
                "was never imported. The folder, the layering and the lockfile are unchanged in kind.",
            ],
            [
                "A project folder with multiple folders ready for machine learning",
                "Intact, and narrower on purpose. Eleven folders remain and every one is written to or read from. Four "
                "that nothing ever used -- configs, logs, notebooks, references -- were removed on instruction to drop "
                "what is not required. The skeleton is now shaped to this project rather than to any project.",
            ],
            [
                "A clean private repository with this as its base",
                "Intact. Private, tracking origin/main, raw data never committed, CI green on Ubuntu and Windows.",
            ],
            [
                "Pain points from sources that state them clearly, recorded in a document",
                "Intact. Brainstorm 01: 19 evidenced pain points from 21 primary sources, 22 ideas scored.",
            ],
            [
                "Prioritise by effect, with a biased and an unbiased analysis and the transition between them",
                "Intact. Analysis 01, including the secondary priority assigned after the first pass on what each "
                "solution would require.",
            ],
            [
                "Choose one, and prove feasibility from valid sources",
                "Intact. B2B-7, four datasets, 529.7 MB verified byte-exact against the manifest with checksums.",
            ],
            [
                "Compile it into simple terms",
                "Intact. Summary 01, written for a reader without a data background.",
            ],
            [
                "A psychology matrix for the behaviour behind the numbers",
                "Intact. Behaviour 01, twelve mechanisms tested. One finding later corrected and the prose correction is "
                "the first item in this plan.",
            ],
            [
                "Find the leftovers and the loopholes, and use current tooling on them",
                "Intact, and done twice. Audit 01 on the data and the method; Audit 02 on the verdict and the plan.",
            ],
            [
                "Accept the Australian terms, take the register, remake the README, start the solution",
                "Intact. Register acquired on the owner's acceptance, READMEs rewritten, solution v0.1 built, audited and "
                "since corrected twice.",
            ],
        ],
        widths_cm=(5.6, 11.4),
        font_pt=8,
        bold_first_col=True,
    )
    doc.callout(
        "Two things changed from the original brief, both deliberately and both on instruction. The dependency stack is "
        "no longer the full machine-learning stack: it is what this project imports, because the topic turned out to be "
        "tabular. And the folder skeleton is no longer generic: four unused directories are gone. Everything else stands, "
        "and nine documents, ten pipeline stages and 75 tests still build and pass from a clean checkout.",
        label="What changed, and why",
    )
    doc.page_break()

    # ---------------------------------------------------------------- 2 and 3
    for track, phases, heading, lead in (
        (
            "A",
            TRACK_A,
            "2. Track A: everything that needs no partner",
            f"{P['steps_in_track_a']} steps, {P['track_a_work_days']} working days, finishing {pretty(P['track_a_finishes'])} if started now. "
            "Nothing here waits on anyone outside the project. Dates assume working days and one person; they are "
            "estimates stated per step so they can be argued with rather than defended.",
        ),
        (
            "B",
            TRACK_B,
            "3. Track B: everything that does",
            f"{P['steps_in_track_b']} steps and {P['track_b_work_days']} working days of actual work, all of it behind one gate. The waiting is not "
            "effort and is not scheduled: a date here would be fiction.",
        ),
    ):
        doc.h1(heading)
        doc.p(lead)
        doc.table(
            ["Phase", "What", "Steps", "Days", "When", "Closes"],
            [
                [
                    p["phase"],
                    p["name"],
                    ", ".join(str(s) for s in p["steps"]),
                    str(p["work_days"]),
                    f"{pretty(p['start'])} – {pretty(p['end'])}" if track == "A" else p["start"],
                    ", ".join(p["closes"]) or "--",
                ]
                for p in phases
            ],
            widths_cm=(1.4, 5.0, 1.4, 1.2, 4.4, 3.6),
            font_pt=8,
            bold_first_col=True,
        )
        doc.p()
        for p in phases:
            doc.h3(f"{p['phase']}  ·  {p['name']}")
            doc.kv_table(
                [
                    (
                        "Steps",
                        "; ".join(
                            f"{s}. {t}" for s, t in zip(p["steps"], p["step_titles"], strict=True)
                        ),
                    ),
                    ("Starts when", p["entry"]),
                    ("Finished when", p["exit"]),
                    ("Why here", p["why_first"]),
                    (
                        "Size",
                        f"{p['work_days']} working day{'s' if p['work_days'] != 1 else ''}"
                        + (
                            f", {pretty(p['start'])} to {pretty(p['end'])}"
                            if track == "A"
                            else ", once the gate opens"
                        ),
                    ),
                ],
                widths_cm=(3.0, 14.0),
                font_pt=8.5,
            )
            doc.p(after=4)
        doc.page_break()

    # ---------------------------------------------------------------- 4
    doc.h1("4. The three gates")
    doc.p(
        "A gate is a question with a date and a piece of evidence attached. Each of these can send the plan somewhere "
        "other than forward, which is the only thing that makes it a gate rather than a milestone."
    )
    for g in GATES:
        doc.h3(f"{g['gate']}  ·  {g['when']}")
        doc.kv_table(
            [
                ("Question", g["question"]),
                ("Evidence that answers it", g["evidence"]),
                ("If yes", g["if_yes"]),
                ("If no", g["if_no"]),
            ],
            widths_cm=(3.4, 13.6),
            font_pt=8.5,
        )
        doc.p(after=4)
    doc.callout(
        "G2 is the one worth reading twice. It can end the project's commercial ambition on the strength of a "
        "spreadsheet, before a partner's collections team is involved. That is not a failure of the gate: learning that "
        "the edge is not worth collecting costs a day there and costs a relationship later.",
        label="On G2",
    )
    doc.page_break()

    # ---------------------------------------------------------------- 5
    doc.h1("5. If no partner ever appears")
    doc.p(BRANCH["trigger"], bold=True)
    doc.p(BRANCH["principle"])
    doc.p("What to do instead:", bold=True)
    doc.numbered([(a, b) for a, b in BRANCH["do"]])
    doc.callout(
        "The branch exists because the alternative is worse than stopping. Three of ten steps are blocked on one "
        "relationship, and a plan that treats that relationship as inevitable will quietly convert into more synthetic "
        "modelling -- which Audit 02 already measured and found worthless for this question. Writing the branch down now "
        "means the decision gets made at Gate G3 rather than drifting.",
        label="Why this is written in advance",
    )

    # ---------------------------------------------------------------- 6
    doc.h1("6. Risks, and what is already done about them")
    doc.table(
        ["Risk", "Likelihood", "If it happens", "Already done about it"],
        [[r["risk"], r["likelihood"], r["impact"], r["mitigation"]] for r in RISKS],
        widths_cm=(3.6, 2.4, 4.4, 6.6),
        font_pt=8,
        bold_first_col=True,
    )
    doc.p()
    doc.h2("6.1 The next action")
    doc.p(
        f"Phase {TRACK_A[0]['phase']}: {TRACK_A[0]['name'].lower()}. "
        f"{TRACK_A[0]['work_days']} working days, starting {pretty(TRACK_A[0]['start'])}, and it needs nothing but the "
        "decision to start. Both of its steps fix something that is wrong in print right now."
    )
    doc.p()
    doc.p(
        f"Generated from reports/b2b7/plan.json on {P['generated']}: {len(PHASES)} phases over "
        f"{P['track_a_work_days'] + P['track_b_work_days']} working days, {len(GATES)} gates, {len(RISKS)} risks, "
        f"{P['steps_total']} steps read from roadmap.json. Consistency checks passed: "
        + "; ".join(P["checks_passed"])
        + ".",
        italic=True,
        size=9,
        color=GREY,
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
