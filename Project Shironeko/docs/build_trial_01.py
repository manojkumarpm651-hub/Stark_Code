# ruff: noqa: E501
"""Build 'Trial-01-Protocol-for-the-Partner-Engagement.docx'.

Phase B2, step 6. Every number is read from reports/b2b7/trial.json, which computes them from
Audit 02's S-4 measurements rather than from judgement.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_trial.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_trial_01.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from shironeko.paths import PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Trial-01-Protocol-for-the-Partner-Engagement.docx"
T = json.loads((REPORTS / "b2b7" / "trial.json").read_text(encoding="utf-8"))
P = T["protocol"]
A = T["assumptions"]
SETTLE = T["would_it_settle_a4s_question"]


def build() -> None:
    doc = Doc(footer_label="Trial 01")

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Trial 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("A protocol for the first partner engagement", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", "6 October 2026"),
            (
                "What this is",
                "The design for the one experiment this project cannot run on public data: whether "
                "contacting an invoice changes when it is paid. Written before a partner exists, "
                "because a protocol is a document and only running it needs one.",
            ),
            (
                "Why it was rewritten",
                f"Audit 02 (S-4) found the original sketch could not detect the effect it was "
                f"meant to measure. One cycle of {A['invoices_per_arm_per_cycle']} invoices per arm "
                f"could only distinguish a {T['what_the_original_could_detect']['mde_pts']:.1%} "
                "difference in the late rate from noise — larger than chasing plausibly achieves. "
                "It would have returned a null result whatever was true.",
            ),
            (
                "The headline of the redesign",
                f"A rate primary endpoint, value capped and declared underpowered, assignment "
                f"within payer, and {P['duration']['minimum_cycles']} cycles as a floor. The floor "
                f"is sized on the effect hoped for; ruling out the effect that would end the "
                f"commercial case takes "
                f"{P['duration']['cycles_to_rule_out_the_case_that_kills_the_business']}.",
            ),
            (
                "What it is not",
                "A plan to prove the model works. The estimand is the effect of a contact, which "
                "is a fact about collections rather than about this project, and the trial is "
                "designed so it can come back zero.",
            ),
            (
                "Reproduce the numbers",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_trial.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. What is being measured")
    doc.p(P["estimand"])
    doc.kv_table(
        [
            ("Unit of assignment", P["unit_of_assignment"]),
            ("Why within payer", P["why_within_payer"]),
            ("Primary endpoint", P["primary_endpoint"]["measure"]),
            (
                "Test",
                f"{P['primary_endpoint']['test']}, alpha {P['primary_endpoint']['alpha']}, power {P['primary_endpoint']['power']:.0%}",
            ),
            (
                "Control rate assumed",
                f"{P['primary_endpoint']['control_rate_assumed']:.3f} — {P['primary_endpoint']['where_that_came_from']}",
            ),
        ]
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. How long it has to run")
    doc.p(
        "The original design's problem was arithmetic, so the redesign starts there. At the list "
        f"size the work list produces, each cycle supplies {A['invoices_per_arm_per_cycle']} "
        "invoices per arm, and the smallest detectable difference falls as cycles accumulate."
    )
    doc.table(
        ["Cycles", "Invoices per arm", "Smallest detectable rate effect"],
        [
            [
                str(r["cycles"]),
                f"{r['n_per_arm']:,}",
                f"{r['mde_pts']:.3f}"
                + ("   ← the floor" if r["cycles"] == P["duration"]["minimum_cycles"] else ""),
            ]
            for r in T["mde_by_cycles"]
        ],
        widths_cm=(2.4, 4.4, 9.4),
        font_pt=9,
    )
    doc.p()
    doc.h2("2.1 What three cycles is actually sized for")
    doc.p(
        "This is the part worth reading twice. Phase A4's cost model turns on how often a chase "
        "works, which nothing has measured — Audit 02 called it S-7, and it is the reason this "
        "trial exists. A4 varied that probability around a central estimate. On the population "
        "this list selects, a chase that works moves an invoice out of the late class, so each of "
        "A4's assumptions implies a rate effect this design can be sized against."
    )
    doc.table(
        ["A4's scenario", "Chase works", "Implied rate effect", "Cycles needed", "Within three?"],
        [
            [
                s["scenario"].replace("_", " "),
                f"{s['chase_success_prob']:.2f}",
                f"{s['implied_rate_effect_pts']:.3f}" if s["implied_rate_effect_pts"] else "—",
                str(s["cycles_needed"]) if s["cycles_needed"] else "nothing to detect",
                "yes" if s["within_a_three_cycle_trial"] else "no",
            ]
            for s in SETTLE["scenarios"]
        ],
        widths_cm=(5.4, 2.4, 3.4, 3.0, 2.6),
        font_pt=9,
    )
    doc.p()
    doc.callout(
        P["duration"]["the_decision_this_forces"], label="A decision for whoever commissions this"
    )
    doc.p(
        "The roadmap's wording — at least three collections cycles — is satisfied by three, and "
        "three is the floor rather than the answer. A trial that can find a good result and "
        "cannot rule out a bad one is a trial with an asymmetry, and the asymmetry should be "
        "chosen deliberately rather than inherited from a phrase.",
        size=9.5,
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. Why the money is a secondary endpoint")
    s = P["secondary_endpoint"]
    doc.p(
        "The commercial question is about cash, so the obvious primary endpoint is value. It "
        f"cannot be. Invoice amounts on this ledger have a coefficient of variation of "
        f"{A['value_coefficient_of_variation']}, and that variance sits in the numerator of every "
        "sample-size calculation."
    )
    doc.table(
        ["Shift in mean value", "Invoices per arm, uncapped", "Capped at the 95th percentile"],
        [
            [
                f"{v['relative_shift']:.0%}",
                f"{v['n_per_arm_uncapped']:,}",
                f"{v['n_per_arm_capped_p95']:,}",
            ]
            for v in T["value_endpoint_power"]
        ],
        widths_cm=(4.4, 6.0, 5.8),
        font_pt=9,
    )
    doc.p()
    doc.p(s["why_capped"])
    doc.callout(s["why_report_it_at_all"], label="Reported anyway, with its power stated")

    # ---------------------------------------------------------------- 4
    doc.h1("4. The threat the design creates for itself")
    th = P["principal_threat"]
    doc.p(th["why"])
    doc.kv_table(
        [
            ("Direction of bias", th["direction_of_bias"]),
            ("How it would be detected", th["how_it_would_be_detected"]),
            ("What that costs", th["cost"]),
        ]
    )
    doc.p()
    doc.table(
        ["Leakage", "Extra sample needed", "Cycles for a 10-point effect"],
        [
            [
                f"{x['leakage']:.0%}",
                f"{x['sample_multiplier']:.2f}x",
                str(x["cycles_for_a_10pt_effect"]),
            ]
            for x in T["spillover"]
        ],
        widths_cm=(3.4, 5.4, 7.4),
        font_pt=9,
    )
    doc.p()
    doc.p(
        "Nothing in the roadmap's definition of done mentions spillover. It is here because "
        "leaving it out would repeat S-4's mistake in a new place: a design whose sample size is "
        "computed as though the thing it is most vulnerable to does not happen.",
        size=9.5,
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 5
    doc.h1("5. The analysis, fixed now")
    doc.p(
        "Written before any data exists, which is the only time it can be written honestly. A "
        "plan agreed afterwards is a plan chosen with knowledge of what it would produce."
    )
    doc.bullets(P["analysis_plan_fixed_in_advance"])

    doc.h1("6. What this trial cannot answer")
    doc.bullets(P["what_this_trial_cannot_answer"])
    doc.p()
    doc.callout(
        A["caveat"],
        label="And the numbers themselves are provisional",
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
