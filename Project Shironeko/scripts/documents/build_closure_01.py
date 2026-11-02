# ruff: noqa: E501
"""Build 'Closure-01-If-the-Partner-Gate-Closes.docx'.

The no-partner branch, resolved against the registers. Every number is read from
reports/b2b7/plans/closure.json, which resolves each one from the register that measured it.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_closure.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_closure_01.py"
"""

from __future__ import annotations

import json

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "plans" / "Closure-01-If-the-Partner-Gate-Closes.docx"
C = json.loads((REPORTS / "b2b7" / "plans" / "closure.json").read_text(encoding="utf-8"))

GATE = C["the_gate_cannot_close_as_written"]
COST = C["what_closure_costs"]
BECOMES = C["what_the_project_becomes"]
NOW = C["startable_now"]
WAIT = C["cost_of_waiting"]
BACK = C["re_entry"]


def build() -> None:
    doc = Doc(footer_label="Closure 01")

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Closure 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("If the partner gate closes", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(C["written"])),
            ("Figures as of", when(C["generated"])),
            ("Status of the gate", C["status_of_the_gate"]),
            (
                "What this is",
                "The no-partner branch, which Roadmap 02 carries as four bullets written on "
                "2 October before the answer was known. Four bullets are a direction. This "
                "resolves them against the registers: which claims outlive the gate closing, "
                "what is permanently lost, what the project becomes, and what is still worth "
                "building.",
            ),
            (
                "The headline",
                C["survival"]["in_one_line"],
            ),
            (
                "The thing nobody had noticed",
                "The gate could not close. It asked whether a partner arrives within a horizon the "
                "plan never gave a value, so there was no condition to meet or miss -- while the "
                "risk register claimed the gate forced the decision by a deadline. The owner set "
                f"the date on 30 October 2026: {when(GATE['checked']['horizon'])}"
                + (
                    f" -- and answered the gate before it, on {when(GATE['checked']['answered']['on'])}: "
                    f"{GATE['checked']['answered']['answer']}, so the no-partner branch is taken."
                    if GATE["checked"].get("answered")
                    else "."
                )
                if GATE["checked"].get("horizon")
                else "The gate cannot close. It asks whether a partner arrives within a horizon the "
                "plan never gives a value, so there is no condition to meet or miss -- while "
                "the risk register claimed the gate forced the decision by a deadline. Setting "
                "that date is the one genuinely outstanding decision.",
            ),
            (
                "Reproduce the numbers",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_closure.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1(
        "1. The gate, and its horizon"
        if GATE["checked"].get("horizon")
        else "1. The gate cannot close as written"
    )
    doc.p(GATE["problem"])
    doc.kv_table(
        [
            (
                "What G3 asks",
                "Is a partner available within the horizon the project is willing to wait?",
            ),
            ("When it fires", GATE["checked"]["gate_when"]),
            (
                "Where the horizon is invoked",
                ", ".join(GATE["checked"]["gate_fields_that_invoke_a_horizon"]),
            ),
            ("Where it is given a value", GATE["checked"]["where_it_is_given_a_value"]),
            ("Verdict", GATE["checked"]["verdict"]),
        ]
    )
    doc.p()
    doc.callout(GATE["consequence"], label="Why this is more than pedantry")
    doc.p(
        "This is the shape Audit 03 was built to catch: the project's account of itself "
        "describing a control the repository does not contain.",
        size=9.5,
    )
    doc.p(GATE["checked"]["risk_register_corrected"], size=9.5, italic=True, color=GREY)

    doc.h2("1.1 Candidate horizons")
    doc.p(
        "A date is a judgement about how much a partner is worth waiting for, so these are "
        "options rather than a recommendation. Each is anchored in something the project "
        "already measured rather than chosen for roundness."
    )
    doc.table(
        ["Horizon", f"Had it been set on {when(C['written'])}", "Set today", "The argument for it"],
        [
            [
                h["horizon"],
                when(h["expires"]) + (" -- passed" if h["lapsed_unset"] else ""),
                when(h["expires_if_set_today"]),
                h["argument"],
            ]
            for h in GATE["candidate_horizons"]
        ],
        widths_cm=(3.4, 2.8, 2.4, 8.0),
        font_pt=9,
    )
    doc.p(
        (
            f"A horizon runs from the day it is set. The owner set one on 30 October 2026: "
            f"{when(GATE['checked']['horizon'])}, later than any of these."
        )
        if GATE["checked"].get("horizon")
        else f"A horizon runs from the day it is set. As of {when(C['generated'])} none has been, so "
        "each one's end moves with every day the gate stays open.",
        size=9,
    )
    doc.p()
    doc.callout(GATE["recommendation"], label="What is and is not a judgement here")

    # ---------------------------------------------------------------- 2
    doc.h1("2. Which claims outlive the gate")
    doc.p(
        "The branch says to publish what is evidenced and say exactly what is not. That is an "
        "intention until it is a list. What decides each row is not the quality of the work but "
        "its subject: a figure measured on real public data is a fact about the world and stays "
        "true whether or not a partner appears, while a figure measured on the generated ledger "
        "is a fact about the generator."
    )
    doc.table(
        ["", "Claim", "Figure", "Rests on", "Outlives closure"],
        [
            [
                c["ref"],
                c["claim"],
                _fmt(c["figure"]),
                c["evidence_means"],
                "yes" if c["survives_closure"] else "no",
            ]
            for c in C["claim_register"]
        ],
        widths_cm=(1.2, 6.2, 2.2, 4.4, 2.6),
        font_pt=8.5,
    )
    doc.p()
    doc.p(
        f"{C['survival']['survive']} of {C['survival']['claims']} survive. Each figure above is "
        "resolved at build time from the register that measured it, by an address the tests "
        "re-resolve independently, so a claim and its evidence cannot drift apart.",
        size=9.5,
        italic=True,
        color=GREY,
    )

    doc.h2("2.1 The three that do not, and why they are listed anyway")
    doc.bullets(
        [
            (
                f"{c['ref']} — ",
                c["note"],
            )
            for c in C["claim_register"]
            if not c["survives_closure"]
        ]
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. What closure costs")
    doc.p(COST["the_honest_summary"])
    doc.table(
        ["Step", "What it was", "Effort", "What its absence costs"],
        [
            [str(s["id"]), s["title"], s["effort"], s["risk_if_skipped"]]
            for s in COST["steps_abandoned"]
        ],
        widths_cm=(1.4, 4.0, 3.2, 8.0),
        font_pt=8.5,
    )
    doc.p()
    doc.h2("3.1 The findings that stay open")
    doc.bullets([(f"{k} — ", v) for k, v in COST["findings_meaning"].items()])
    doc.p()
    doc.h2("3.2 The cost model becomes permanently conditional")
    doc.p(COST["why_that_matters"])
    doc.table(
        ["Unmeasured input", "What it is"],
        [[k.replace("_", " "), v] for k, v in COST["unmeasured_cost_inputs"].items()],
        widths_cm=(4.6, 12.0),
        font_pt=8.5,
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. What the project becomes")
    doc.p(BECOMES["headline"])
    s = BECOMES["scale"]
    doc.kv_table(
        [
            ("Fiscal years", f"{s['fiscal_years']} ({s['first']} to {s['last']})"),
            ("Invoices", f"{s['invoices']:,}"),
            ("Value covered", f"USD {s['value_total_usd'] / 1e9:,.1f} billion"),
        ]
    )
    doc.p()
    doc.p(BECOMES["why_this_is_the_headline"])
    doc.callout(BECOMES["what_it_is_not"], label="And what it is not")

    # ---------------------------------------------------------------- 5
    doc.h1("5. The part of the branch that is work, not writing")
    doc.p(NOW["the_observation"])
    doc.h2("5.1 What exists")
    doc.bullets(NOW["what_exists"])
    doc.h2("5.2 The four pieces, and whether they are built")
    doc.p(
        "Specified here on 7 October and built on 15 October. The state is measured from the "
        "repository rather than listed, so this table cannot go stale the way a hand-written "
        "one would."
    )
    doc.table(
        ["Piece", "Built", "Why it is needed"],
        [[x["piece"], "yes" if x["built"] else "no", x["why"]] for x in NOW["the_four_pieces"]],
        widths_cm=(4.6, 1.8, 10.2),
        font_pt=8.5,
    )
    doc.p()
    fp = NOW["the_field_problem"]
    doc.callout(
        fp["why_it_matters"],
        label=f"The hard part: {fp['groups_missing_from_every_public_source']} of {fp['groups_specified']} field groups are missing from every public source",
    )
    doc.p(NOW["why_it_is_the_best_move_under_closure"])

    # ---------------------------------------------------------------- 6
    doc.h1("6. What waiting costs")
    doc.p(WAIT["the_only_thing_that_decays"])
    doc.kv_table(
        [
            ("Files that cannot be refetched", str(WAIT["files_that_cannot_be_refetched"])),
            ("Copies known to exist", ", ".join(str(c) for c in WAIT["copies_known_to_exist"])),
            ("Held in one place", f"{WAIT['bytes_held_in_one_place'] / 1e9:,.2f} GB"),
        ]
    )
    doc.p()
    doc.p("What rests on the two that cannot be refetched:")
    doc.bullets(WAIT["what_rests_on_them"])
    doc.p()
    doc.callout(
        WAIT["the_argument_for_a_date"],
        label="Why this argues for a horizon and not for a short one",
    )

    # ---------------------------------------------------------------- 7
    doc.h1("7. Getting back in")
    doc.p(BACK["principle"])
    doc.h2("7.1 Still valid without rework")
    doc.bullets(BACK["still_valid_without_rework"])
    doc.h2("7.2 Must be re-run before being quoted")
    doc.table(
        ["Item", "Why", "Where it says so"],
        [[r["item"], r["why"], r["source"]] for r in BACK["must_be_re_run_before_being_quoted"]],
        widths_cm=(3.4, 10.0, 3.2),
        font_pt=8.5,
    )
    doc.p()
    doc.callout(BACK["what_closure_does_not_do"], label="Closure is not a one-way door")

    # ---------------------------------------------------------------- 8
    doc.h1("8. The branch itself")
    doc.p(C["principle"])
    doc.p()
    doc.bullets([(lead, rest) for lead, rest in C["do"]])
    if C.get("executed"):
        doc.p()
        doc.p(
            f"The owner answered the gate on {when(GATE['checked']['answered']['on'])}, and the branch "
            "has been carried out since, each action measured from the repository:",
            bold=True,
        )
        doc.table(
            ["Action", "Done", "Where"],
            [
                [e["action"], "yes" if e["done"] else "not yet", e["evidence"]]
                for e in C["executed"]
            ],
            widths_cm=(5.4, 1.4, 10.0),
            font_pt=8.5,
        )

    doc.save(OUT)
    print(f"wrote {OUT}")


def _fmt(v) -> str:
    """Figures land in the table as they come out of their registers, so format by type."""
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.3f}"
    return "see note"


if __name__ == "__main__":
    build()
