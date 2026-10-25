# ruff: noqa: E501
"""Build 'Simulation-01-The-Cycle-Run-Many-Times.docx'.

Step 27's results: the operating cycle run month after month on a generated ledger with a planted
base-rate drop and on Oklahoma's real series replayed, every scheduler decision checked against
Runbook 01's rules, the list's edge over sorting by size measured cycle by cycle, and Trial 01's
analysis tested on a planted effect. Every figure is read from simulation.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution/b2b7_simulate.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_simulation_01.py"
"""

from __future__ import annotations

import json
from datetime import date

from docx.shared import Cm
from shironeko.docstyle import GREY, NAVY, Doc
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "solution" / "Simulation-01-The-Cycle-Run-Many-Times.docx"
S = json.loads((REPORTS / "b2b7" / "solution" / "simulation.json").read_text(encoding="utf-8"))
DESIGN = json.loads((REPORTS / "b2b7" / "design" / "design.json").read_text(encoding="utf-8"))
# the flaws this step found, as the design register recorded them
FOUND = [f for f in DESIGN["flaws"] if "step 27" in f.get("found", "")]


def _when(d: str) -> str:
    day = date.fromisoformat(d)
    return f"{day.day} {day:%B %Y}"


def _pct(v, signed: bool = False) -> str:
    if v is None:
        return "--"
    return f"{v:+.1%}" if signed else f"{v:.1%}"


def _actions(rules: dict) -> str:
    a = {k: v for k, v in rules["actions"].items() if v}
    return ", ".join(f"{v} {k}" for k, v in a.items())


def _check(c: dict | None) -> str:
    if not c or c.get("value") is None:
        return "--"
    tag = " acted" if c.get("acts") else (" unconfirmed" if c.get("alarm") else "")
    return f"{c['value']:+.3f}{tag}"


def _cycle_table(doc: Doc, sim: dict) -> None:
    doc.table(
        [
            "As of",
            "Decision",
            "Rules say",
            "Model age",
            "Calibrator age",
            "C1 base rate",
            "C3 top decile",
            "Edge, late found",
        ],
        [
            [
                x["as_of"],
                x["action"],
                "agree" if x["rules_say"] == x["action"] else x["rules_say"],
                "--" if x["model_age_days"] is None else f"{x['model_age_days']} d",
                "--" if x["calibrator_age_days"] is None else f"{x['calibrator_age_days']} d",
                _check(x["checks"].get("base_rate_vs_calibration")),
                _check(x["checks"].get("top_decile_calibration")),
                _pct(x["edge_over_size"].get("edge_late_found"), signed=True)
                + ("" if x["edge_over_size"].get("basis", "").startswith("out of time:") else " *"),
            ]
            for x in sim["cycles"]
        ],
        [2.0, 2.1, 1.6, 1.6, 1.9, 2.3, 2.3, 2.2],
        font_pt=7.5,
    )
    doc.p(
        "Ages are in days at the cycle's date. A check marked acted fired beyond twice its own "
        "sampling error; unconfirmed means it crossed its threshold inside that band and changed "
        "nothing. An edge marked * was measured when the model was trained, on invoices held back "
        "from it, because too few had matured since.",
        size=8.5,
        color=GREY,
    )


def build() -> None:
    doc = Doc(footer_label="Simulation 01")
    syn, rep, tri = S["synthetic"], S["replay"], S["trial"]
    a, power, e2e = tri["assumptions"], tri["power"], tri["end_to_end"]
    at = power["at_the_assumed_effect"]
    prim = e2e["analysis"].get("primary", {})

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Simulation 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "The cycle run many times: two years of it, on a generated book and a real one",
        size=13,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", _when(S["generated"])),
            (
                "What this is",
                "Step 27. A unit test proves a rule; it cannot show what the rules do together over "
                "two years of cycles. This runs the operating cycle the way a team would, once a month: "
                f"{len(syn['cycles'])} cycles on a generated ledger with a base-rate drop planted half-way, "
                f"{len(rep['cycles'])} on Oklahoma's real series replayed month by month, and Trial 01's "
                "analysis on an effect planted at the size the cost case assumes.",
            ),
            (
                "Did the scheduler follow the rules?",
                (
                    "Yes, at every cycle. "
                    if S["decisions_follow_the_rules"]
                    else "No -- see section 2. "
                )
                + f"Generated series: {_actions(syn['rules'])}. Replay: {_actions(rep['rules'])}. Each "
                "decision was checked against Runbook 01's rules restated independently, and each next "
                "cycle against what this one did.",
            ),
            (
                "Did the list keep its edge?",
                f"On invoices the model had not seen, the list found {_pct(syn['edge']['edge_late_found_mean'], True)} "
                f"more of the late invoices in its top fifth than sorting by size did, on average across the "
                f"generated series, and {_pct(rep['edge']['edge_late_found_mean'], True)} on the Oklahoma replay; "
                f"it beat size in {syn['edge']['cycles_where_the_model_beat_size']} of {syn['edge']['cycles_measured_out_of_time']} "
                f"and {rep['edge']['cycles_where_the_model_beat_size']} of {rep['edge']['cycles_measured_out_of_time']} cycles.",
            ),
            (
                "Can the trial find what it looks for?",
                f"Planted at the {_pct(a['assumed_effect'])} the cost case assumes, the effect was found in "
                f"{_pct(at['detected'])} of {power['replicates']} generated trials -- Trial 01 promised at least 80 %. "
                f"Through the cycles end to end the analysis estimated {_pct(prim.get('effect_pts'))} "
                f"(95 % interval {_pct(prim.get('ci95', [None, None])[0])} to {_pct(prim.get('ci95', [None, None])[1])}). "
                f"The pessimistic case, at its own {power['pessimistic_at_its_own_cycles']['cycles']} cycles, was found in "
                f"{_pct(power['pessimistic_at_its_own_cycles']['detected'])}.",
            ),
            (
                "What it found that was wrong",
                (
                    "; ".join(f"{f['id']} ({f['answer']}): {f['title']}" for f in FOUND)
                    + ". Building the planted effect made the question unavoidable; recorded in the "
                    "design register with its rule and test."
                )
                if FOUND
                else "nothing the design register records as found here",
            ),
        ]
    )
    doc.h2("Contents")
    sections = [
        "What was run",
        "The scheduler, cycle by cycle",
        "The list's edge over sorting by size",
        "The checks that may act",
        "The trial",
        "What a simulation cannot show",
    ]
    doc.numbered(sections)
    doc.page_break()
    n = iter(range(1, len(sections) + 1))

    # ---------------------------------------------------------------- what was run
    doc.h1(f"{next(n)}. What was run")
    sh = syn["shift"]
    src = rep["source"]
    doc.table(
        ["", "Generated series", "Oklahoma replay"],
        [
            [
                "Book",
                f"{syn['ledger']['n_customers']} payers, {syn['ledger']['months']} months, {syn['ledger']['invoices']:,} invoices",
                f"{src['invoices']:,} invoices from {src['payees']:,} payees: {src['how_sampled']}",
            ],
            [
                "Cycles",
                f"{len(syn['cycles'])}, monthly, {syn['cycles'][0]['as_of']} to {syn['cycles'][-1]['as_of']}",
                f"{len(rep['cycles'])}, monthly, {rep['cycles'][0]['as_of']} to {rep['cycles'][-1]['as_of']}",
            ],
            [
                "How each cycle ran",
                "the export written as a file and run through the cycle command's own function",
                "the series as an export taken that day would have shown it, run through the same cycle; features computed once",
            ],
            [
                "Drift",
                f"planted: from {sh['date']}, {sh['share_of_late_invoices_made_on_time']:.0%} of late invoices paid on time -- the late rate {sh['late_rate_before']:.1%} to {sh['late_rate_after']:.1%}",
                "whatever Oklahoma's five years did; nothing planted",
            ],
            ["Terms", "agreed, per invoice", src["terms"]],
        ],
        [3.0, 7.0, 7.0],
        font_pt=8.5,
    )
    doc.p(
        "Features computed once are exact, not an approximation: an invoice's known-at-time features "
        "depend only on what had happened by its own date, so they cannot change as the as-of date moves "
        "past it. One replay cycle was rebuilt from scratch to show it -- "
        + (
            "the two agree to the last digit."
            if rep["features_computed_once_match_a_fresh_build"]
            else "and they DISAGREE, which voids the replay."
        )
    )

    # ---------------------------------------------------------------- the scheduler
    doc.h1(f"{next(n)}. The scheduler, cycle by cycle")
    for name, sim in (("The generated series", syn), ("The Oklahoma replay", rep)):
        rules = sim["rules"]
        doc.h3(name)
        doc.p(
            f"{rules['cycles']} cycles: {_actions(rules)}. "
            + (
                "Every decision is the one the rules give. "
                if rules["follow_the_rules"]
                else f"{len(rules['disagreements'])} decisions differ from the rules. "
            )
            + (
                "And every cycle after a refit started from what that refit produced."
                if rules["acted_on"]
                else f"{len(rules['not_acted_on'])} cycles did not start from what the cycle before them did."
            )
        )
        _cycle_table(doc, sim)

    # ---------------------------------------------------------------- the edge
    doc.h1(f"{next(n)}. The list's edge over sorting by size")
    doc.p(
        "Measured each cycle on the invoices issued since the model's training data ended and matured "
        "by the cycle's date -- invoices the model had never seen -- at the depth a team works, a fifth "
        "of the list. The product ranks on probability, so the measure is the share of late invoices "
        "found, against the same share for a list sorted by size."
    )
    doc.d.add_picture(str(PROJECT_ROOT / S["figures"]["edge"]), width=Cm(17.0))
    doc.p(
        "Figure 1. Late invoices found in the top fifth, cycle by cycle.",
        italic=True,
        size=9,
        color=GREY,
    )
    doc.table(
        ["", "Generated series", "Oklahoma replay"],
        [
            [
                "Cycles measured out of time",
                str(syn["edge"]["cycles_measured_out_of_time"]),
                str(rep["edge"]["cycles_measured_out_of_time"]),
            ],
            [
                "Edge, late invoices found: mean",
                _pct(syn["edge"]["edge_late_found_mean"], True),
                _pct(rep["edge"]["edge_late_found_mean"], True),
            ],
            [
                "Edge: lowest and highest cycle",
                f"{_pct(syn['edge']['edge_late_found_min'], True)} to {_pct(syn['edge']['edge_late_found_max'], True)}",
                f"{_pct(rep['edge']['edge_late_found_min'], True)} to {_pct(rep['edge']['edge_late_found_max'], True)}",
            ],
            [
                "Cycles where the list beat size",
                f"{syn['edge']['cycles_where_the_model_beat_size']} of {syn['edge']['cycles_measured_out_of_time']}",
                f"{rep['edge']['cycles_where_the_model_beat_size']} of {rep['edge']['cycles_measured_out_of_time']}",
            ],
            [
                "Late value reached: list, size",
                f"{_pct(syn['edge']['late_value_model_mean'])}, {_pct(syn['edge']['late_value_size_mean'])}",
                f"{_pct(rep['edge']['late_value_model_mean'])}, {_pct(rep['edge']['late_value_size_mean'])}",
            ],
            [
                "On the lists as given, once outcomes joined",
                _pct(syn["realised"]["edge_on_the_lists_as_given_mean"], True),
                _pct(rep["realised"]["edge_on_the_lists_as_given_mean"], True),
            ],
        ],
        [6.0, 5.5, 5.5],
        font_pt=8.5,
    )
    doc.p(
        "Ranking on probability reaches fewer late pounds than sorting by size does -- the trade the "
        "ranking study recorded and the owner's product accepts, because the case that pays is collector "
        "time, not cash. The last row reads every list as it was handed over, against what then happened; "
        "it mixes invoices already overdue with ones not yet due, so it is the list as a team meets it "
        "rather than a clean test of the model.",
        size=9,
    )

    # ---------------------------------------------------------------- the checks
    doc.h1(f"{next(n)}. The checks that may act")
    doc.p(
        "Only two health checks may change what a cycle does: the base rate against the rate the "
        "calibrator was fitted at (C1), and calibration in the top decile where the list is read (C3). "
        "Each acts only beyond twice its own sampling error (FL-3), which on a small book is the "
        "difference between refitting on noise and refitting on drift."
    )
    doc.d.add_picture(str(PROJECT_ROOT / S["figures"]["checks"]), width=Cm(17.0))
    doc.p(
        "Figure 2. C1 and C3 on the generated series, with the band inside which an alarm is reported but not acted on.",
        italic=True,
        size=9,
        color=GREY,
    )
    unconf = sum(1 for x in syn["cycles"] if x["unconfirmed"])
    acted = [
        x
        for x in syn["cycles"]
        if x["as_of"] >= sh["date"]
        and {"base_rate_vs_calibration", "top_decile_calibration"} & set(x["because"])
    ]
    doc.p(
        f"On the generated series {unconf} cycles saw an alarm inside its own sampling error and changed "
        "nothing. "
        + (
            f"After the base-rate drop planted on {sh['date']}, a confirmed alarm first refitted the "
            f"calibrator at the cycle of {acted[0]['as_of']}, and {len(acted)} cycles in all acted on one."
            if acted
            else f"No alarm acted on the base-rate drop planted on {sh['date']}; the calibrator was "
            "refreshed on its quarterly schedule instead."
        )
    )

    # ---------------------------------------------------------------- the trial
    doc.h1(f"{next(n)}. The trial")
    doc.p(
        f"Trial 01 assumes a control late share of {_pct(a['control_rate'])}, {a['per_arm_per_cycle']} invoices "
        f"per arm per cycle and at least {a['cycles']} cycles, and the cost case assumes chasing cuts the late "
        f"share by {_pct(a['assumed_effect'])}. Two tests of whether the analysis could find that:"
    )
    doc.h3("Across generated trials")
    doc.table(
        [
            "Effect planted",
            "Found (p < 0.05)",
            "Trial 01's formula",
            "Mean estimate",
            "Interval covers it",
        ],
        [
            [
                _pct(c["planted_effect"]),
                _pct(c["detected"]),
                _pct(c["analytic_power"]),
                _pct(c["mean_estimate"]),
                _pct(c["ci_coverage"]),
            ]
            for c in power["curve"]
        ],
        [3.2, 3.4, 3.4, 3.4, 3.6],
        font_pt=8.5,
    )
    doc.d.add_picture(str(PROJECT_ROOT / S["figures"]["trial"]), width=Cm(15.0))
    doc.p(
        "Figure 3. The trial's power, simulated and as Trial 01 computed it.",
        italic=True,
        size=9,
        color=GREY,
    )
    at_mde = min(
        power["curve"], key=lambda c: abs(c["planted_effect"] - power["mde_at_these_cycles"])
    )
    gap = at_mde["detected"] - at_mde["analytic_power"]
    compared = (
        "more powerful than the formula it was sized with: payers differ, and the analysis compares within them"
        if gap > 0.02
        else "as powerful as the formula it was sized with"
        if gap >= -0.02
        else "less powerful than the formula it was sized with, so the protocol's sample size is optimistic"
    )
    doc.p(
        f"With no effect planted the analysis declared one in {_pct(power['false_positive_rate'])} of trials, "
        f"against the 5 % the test is set at. At the smallest effect three cycles were sized to detect "
        f"({_pct(power['mde_at_these_cycles'])}) it found it in {_pct(at_mde['detected'])}, where the protocol "
        f"sized for 80 %: the stratified analysis is {compared}."
    )
    doc.h3("Through the cycles, end to end")
    doc.p(
        f"Three cycles with the trial on, through the tool: after each, the planted effect was written "
        f"into the future of the contact arm -- a late invoice made on time with the probability that "
        f"cuts the arm's late share by {_pct(a['assumed_effect'])} -- and later cycles let the outcomes "
        "mature before the one analysis the protocol allows."
    )
    doc.table(
        ["Cycle", "Assigned", "Late share in the trial", "Contact invoices made on time"],
        [
            [
                p["cycle_id"],
                str(p["assigned"]),
                _pct(p["late_share_in_the_trial"]),
                str(p["contact_invoices_made_on_time"]),
            ]
            for p in e2e["planted"]
        ],
        [4.5, 3.0, 4.5, 5.0],
        font_pt=8.5,
    )
    ana = e2e["analysis"]
    if ana.get("reported"):
        doc.p(
            f"The analysis: {prim.get('reading', '')}. Hold-arm late share {_pct(prim.get('late_share_hold'))}, "
            f"contact {_pct(prim.get('late_share_contact'))}, across {prim.get('payers_in_both_arms', 0):,} payers "
            f"with invoices in both arms. "
            + (
                "It recovers the planted effect."
                if e2e["recovered"]
                else "It does NOT recover the planted effect."
            )
        )
    else:
        doc.p(f"The analysis refused to report: {ana.get('refused', '')}")
    for f in FOUND:
        doc.callout(
            f"{f['what_goes_wrong']} Answer ({f['answer']}): "
            + " ".join(r["rule"] for r in f["rules"]),
            label=f"{f['id']}, found here",
        )

    # ---------------------------------------------------------------- limits
    doc.h1(f"{next(n)}. What a simulation cannot show")
    doc.bullets(
        [
            "Whether chasing works. The trial's effect was planted; the simulation shows the analysis would find it, not that it exists.",
            "A commercial book. The generated ledger is calibrated to measured shapes but is still generated, and the real series is one state government's payments.",
            "The replay is a payment extract. An invoice not paid by the end of FY2021 is missing from it, which is why the replay stops six months before the series does.",
            "One draw of each. The generated series and the end-to-end trial are single runs with fixed seeds; the power curve is the part that is repeated.",
            "Spillover. No contact reached a held invoice's other invoices here, so the spillover check reads zero by construction.",
        ]
    )
    doc.p(
        f"Generated from reports/b2b7/solution/simulation.json on {S['generated']}.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
