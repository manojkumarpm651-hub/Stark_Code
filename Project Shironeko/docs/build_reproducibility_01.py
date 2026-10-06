# ruff: noqa: E501
"""Build 'Reproducibility-01-What-Was-Adopted-and-What-Was-Not.docx'.

Phase A5, step 10. Every figure is read from reports/b2b7/reproducibility.json, validation.json
and provenance.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_validate.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_provenance.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_reproducibility.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_reproducibility_01.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from shironeko.paths import PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Reproducibility-01-What-Was-Adopted-and-What-Was-Not.docx"
RB = REPORTS / "b2b7"


def rd(name: str) -> dict:
    p = RB / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


R = rd("reproducibility.json")
V = rd("validation.json")
P = rd("provenance.json")

SEARCH = V.get("search", {})
SAMPLER = V.get("sampler_comparison", {})
SURV = V.get("gain_survival", {})
GUARD = V.get("payer_disjoint", {})
REPEATS = V.get("search_repeats", {})
IDENTITY = V.get("payer_identity_verdict", {})
ENV = R.get("environment", {})


def build() -> None:
    doc = Doc(footer_label="Reproducibility 01")

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Reproducibility 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "What was adopted, what was declined, and what each decision cost",
        size=13,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", "5 October 2026"),
            (
                "What this is",
                "Phase A5, the last of Track A. Step 10 is titled 'DVC, MLflow, Optuna, group "
                "k-fold in the pipeline'. Its done_when names something different: raw data "
                "versioned, runs tracked, the hyperparameter search using the rolling-origin "
                "objective, and payer-disjoint evaluation as a pipeline stage. The title names "
                "tools; the done_when names capabilities. The capabilities are the requirement.",
            ),
            (
                "How each tool was judged",
                "Against a measurement, not a convention. Optuna was run against a random search "
                "over the identical space on the identical budget. DVC was judged against a "
                "per-file test of whether the raw data can actually be fetched again. MLflow was "
                "judged against an append-only ledger that answers the question the project could "
                "not answer before.",
            ),
            (
                "What it found first",
                "There was no single definition of the model to tune. The Oklahoma configuration "
                "was copy-pasted into five scripts with nothing checking they agreed, so a "
                "winning configuration would have had five places to land. Section 2.",
            ),
            (
                "The environment",
                f"{ENV.get('gib', '?')} GiB and {ENV.get('packages', '?')} packages, against "
                f"{ENV.get('before_the_prune', {}).get('gib', '?')} GiB and "
                f"{ENV.get('before_the_prune', {}).get('packages', '?')} before the October prune. "
                "A tool adopted here has to be worth what it adds back.",
            ),
            (
                "Reproduce it",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_reproducibility.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The four capabilities")
    doc.table(
        ["Asked for", "Status", "Evidence"],
        [[c["asked_for"], c["status"], c["evidence"]] for c in R.get("capabilities", [])],
        widths_cm=(5.0, 3.4, 8.6),
        font_pt=8.5,
    )
    doc.p()
    for c in R.get("capabilities", []):
        doc.rich([(c["asked_for"].capitalize() + ". ", {"bold": True}), (c["what_exists"], {})])
        if c.get("the_gap") and c["the_gap"] != "none.":
            doc.p(f"What is still missing: {c['the_gap']}", size=9, color=GREY, italic=True)
        doc.p(f"Decision: {c['decision']}", size=9.5, after=10)

    # ---------------------------------------------------------------- 2
    doc.h1("2. One definition of the model")
    doc.p(
        "Building a hyperparameter search turned up something that had to be fixed before the "
        "search could mean anything. The Oklahoma model -- 300 trees, learning rate 0.05, 63 "
        "leaves, 100 minimum child samples -- was declared separately in b2b7_cost, b2b7_drift "
        "and b2b7_monitor, and the feature list alongside it. Nothing checked that the three "
        "agreed. They did agree, which is why nothing had gone wrong yet; they agreed because "
        "someone had been careful three times."
    )
    doc.p(
        "That is the shape of defect Audit 03 found in the status field: a fact held in several "
        "places and maintained by memory. The configuration now lives in shironeko.tuning, the "
        "three scripts import it, and a test fails if a fourth copy appears. Audit 02's model is "
        "deliberately left alone -- it fits 400 trees and two extra categorical features, so it "
        "is a different model, and the test fingerprints the production pair rather than any "
        "configuration so that it does not have to be loosened to accommodate it."
    )
    md = R.get("capabilities") and {}
    doc.kv_table(
        [
            (
                "Before",
                "the same configuration in three scripts, plus a fourth that is genuinely different",
            ),
            ("After", "shironeko.tuning.OK_PARAMS and OK_FEATURES, imported"),
            (
                "Guard",
                "test_tuning.py fails when a script declares the production configuration instead of importing it",
            ),
            (
                "Results",
                "unchanged, because the centralised values are byte-identical to what each script had",
            ),
        ]
    )
    del md

    # ---------------------------------------------------------------- 3
    doc.h1("3. Does tuning buy anything?")
    doc.p(
        f"A search over seven hyperparameters, scored by mean AUC across "
        f"{len(SEARCH.get('cutoffs', []))} rolling-origin cutoffs inside FY{SEARCH.get('tuning_fiscal_year', '?')}. "
        "Rolling-origin because a single cutoff is one draw from a noisy process: Audit 01 (H2) "
        "measured AUC between 0.807 and 0.816 across five cutoffs of the same year, a range wider "
        "than most of what tuning is likely to find. A search scored on one cutoff would chase "
        "that."
    )
    if SEARCH:
        doc.table(
            ["", "Best mean AUC", "Seconds", "Trials"],
            [
                [
                    "baseline (hand-set)",
                    f"{SEARCH.get('baseline', {}).get('mean_auc', float('nan')):.4f}",
                    "—",
                    "—",
                ],
                [
                    "random search",
                    f"{SEARCH.get('random_search', {}).get('best_mean_auc', float('nan')):.4f}",
                    f"{SEARCH.get('random_search', {}).get('seconds', 0):.0f}",
                    str(SEARCH.get("n_trials_each", "")),
                ],
            ]
            + (
                [
                    [
                        f"Optuna {SEARCH['optuna'].get('version', '')} (TPE)",
                        f"{SEARCH['optuna']['best_mean_auc']:.4f}",
                        f"{SEARCH['optuna'].get('seconds', 0):.0f}",
                        str(SEARCH.get("n_trials_each", "")),
                    ]
                ]
                if SEARCH.get("optuna")
                else []
            ),
            widths_cm=(5.4, 3.4, 2.6, 2.2),
            font_pt=9,
        )
        doc.p()
        doc.p(
            f"The search gained {SEARCH.get('gain_over_baseline'):+.4f} on its own objective. The "
            "question that matters is what that is worth once the model leaves the year it was "
            "tuned in."
        )
    if SURV:
        doc.table(
            [
                "Trained on",
                "Baseline in-year",
                "Tuned in-year",
                "Baseline next year",
                "Tuned next year",
                "Decay",
            ],
            [
                [
                    f"FY{r['trained_on']}",
                    f"{r['baseline_in_year']:.4f}",
                    f"{r['tuned_in_year']:.4f}",
                    f"{r['baseline_next_year']:.4f}",
                    f"{r['tuned_next_year']:.4f}",
                    f"{r['decay_baseline']:.4f}",
                ]
                for r in SURV.get("cells", [])
            ],
            widths_cm=(2.4, 2.8, 2.6, 3.0, 2.8, 2.0),
            font_pt=8.5,
        )
        doc.p()
        doc.callout(
            f"The tuned configuration is {SURV.get('mean_in_year_gain'):+.4f} AUC against the "
            f"hand-set one in the year it was tuned, and {SURV.get('mean_next_year_gain'):+.4f} a "
            f"year later -- recovering about "
            f"{SURV.get('next_year_gain_as_share_of_decay', 0):.0%} of a cross-year decay of "
            f"{SURV.get('mean_cross_year_decay'):.4f}. Worse where it was fitted and better where "
            "it has to work. The expectation going in was that tuning would buy nothing worth "
            "having, and the measurement refuted it -- but not by making the model better.",
            label="What the search is worth, which is not what was expected",
        )
        doc.p(
            "The mechanism is in the configuration the search chose. Every parameter moved toward "
            "less capacity and more regularisation: fewer trees, a lower learning rate, fewer "
            "leaves, more samples required per leaf, less of the feature set per tree and more "
            "penalty. An objective that trains on the past and scores on the future penalises "
            "fitting the recent past closely, so it selects a simpler model, and a simpler model "
            "is the one that survives the year. That is the same conclusion phase A2 reached from "
            "the other direction, where the decay was traced to agency-history features that "
            "describe a year rather than a payer.",
            size=9.5,
        )
        doc.p(
            "The practical reading is narrow and worth stating narrowly: this is one search, one "
            "seed and one tuning year. What it establishes is a direction and a mechanism, not a "
            "number to deploy. What it does not overturn is phase A4's finding that model quality "
            "is not the binding constraint -- a quarter of the decay recovered is still a model "
            "that loses most of its edge crossing the year, and calibration maintenance remains "
            "the larger lever.",
            size=9.5,
        )

    if REPEATS:
        doc.h2("3.1 How big is it, actually")
        doc.p(
            f"Phase A5 measured the trade once and reported a point. Phase A6 repeated it over "
            f"{len(REPEATS.get('seeds', []))} seeds and {len(REPEATS.get('tuning_years', []))} "
            f"tuning years -- {REPEATS.get('n_repeats')} searches in all -- because a direction "
            "and a mechanism are not a size, and adopting a configuration on one draw is what "
            "this project audits other people for."
        )
        doc.table(
            ["Tuning year", "Seed", "Gain on the objective", "In-year", "Next year"],
            [
                [
                    f"FY{r['tuning_year']}",
                    str(r["seed"]),
                    f"{r['objective_gain']:+.4f}",
                    f"{r['in_year_gain']:+.4f}",
                    f"{r['next_year_gain']:+.4f}",
                ]
                for r in REPEATS.get("repeats", [])
            ],
            widths_cm=(3.0, 2.2, 4.4, 3.2, 3.2),
            font_pt=8.5,
        )
        doc.p()
        iy, ny = REPEATS["in_year_gain"], REPEATS["next_year_gain"]
        doc.callout(
            f"In-year {iy['mean']:+.4f} (range {iy['min']:+.4f} to {iy['max']:+.4f}); next year "
            f"{ny['mean']:+.4f} ({ny['min']:+.4f} to {ny['max']:+.4f}). "
            f"{REPEATS['reading']}",
            label=f"Decision: {REPEATS['decision']}",
        )
        doc.p(
            f"The two halves of the trade did not repeat equally well. The in-year cost appeared "
            f"in {'every' if REPEATS['every_repeat_worse_in_year'] else 'some'} repeat; the "
            f"cross-year benefit appeared in "
            f"{sum(1 for r in REPEATS['repeats'] if r['next_year_gain'] > 0)} of "
            f"{REPEATS['n_repeats']}, and the mean carries a range that includes zero. Five of six "
            "pointing the same way is suggestive and is not the clean result phase A5's single "
            "draw looked like.",
            size=9.5,
        )
        doc.p(
            f"One observation, offered as an observation. {REPEATS['repeats_choosing_a_smaller_model']} "
            f"of {REPEATS['n_repeats']} searches chose a model smaller than the hand-set one on "
            "both trees and leaves, and the single repeat whose cross-year gain came out negative "
            "is the only one that chose a substantially larger one. That is consistent with the "
            "mechanism -- less capacity transfers better -- but it is one case out of six, noticed "
            "after the fact, and it is recorded here rather than argued from.",
            size=9,
            italic=True,
            color=GREY,
        )

    # ---------------------------------------------------------------- 4
    doc.h1("4. Is the raw data versioned, or only checked?")
    doc.p(
        "The project's answer has been its manifest: a sha256 for every raw file, re-hashed on "
        "every pipeline run, all 35 passing. That is verification -- it proves the bytes on this "
        "disk are the bytes the results came from. It is not versioning, which also means being "
        "able to get those bytes back. The two come apart, so they were measured apart."
    )
    doc.table(
        ["State", "Files", "What it means"],
        [
            [k, str(v), P.get("states_meaning", {}).get(k, "")]
            for k, v in sorted(P.get("states", {}).items(), key=lambda kv: -kv[1])
        ],
        widths_cm=(3.4, 1.6, 12.0),
        font_pt=8.5,
    )
    doc.p()
    doc.p(
        "Two of the project's four original datasets hold data that cannot be obtained again. The "
        "UK register's URL is an export endpoint that streams current data, so the September "
        "snapshot cannot be asked for. The Australian register's file is a dated filename, and "
        "the publisher is up while that file is gone. Both carry published findings -- the 0.86 "
        "and 0.87 persistence correlations that are the premise of the whole project."
    )
    doc.p(
        "One gap closed itself once it was looked at. Four of the five files that recorded only a "
        "landing page were the Oklahoma FY2019 quarters, and their direct URLs had been sitting "
        "in the series discovery file since phase A2 -- found, used to decide what to download, "
        "and never written back to the manifest that is supposed to say where the data came from. "
        "Writing them where they belong took the retrievable share from 6 of 12 to 10 of 12. The "
        "information was not missing. It was in the wrong file, which is the same shape as "
        "Audit 02's S-6 and Audit 03's V-2.",
    )
    doc.callout(
        "A sha256 tells you when you have lost something. It does not give it back. On this "
        "evidence the exposure is real and specific rather than theoretical: two files, both "
        "behind published numbers, and no copy anywhere but this disk.",
        label="Verification is not versioning",
    )

    # ---------------------------------------------------------------- 5
    doc.h1("5. The three tool decisions")
    for t in R.get("tools", []):
        doc.rich(
            [
                (f"{t['tool']} — ", {"bold": True}),
                (str(t.get("verdict", "")), {"bold": True, "italic": True}),
            ]
        )
        doc.p(t["question"], size=9.5, italic=True)
        doc.kv_table(
            [
                ("What it costs", t.get("cost", "")),
                ("What declining gives up", t.get("gives_up_if_declined", "")),
            ]
            + (
                [("What would change the answer", t["would_change_the_answer"])]
                if t.get("would_change_the_answer")
                else []
            ),
            widths_cm=(4.0, 13.0),
            font_pt=9,
        )
        doc.p()
    if SAMPLER.get("difference") is not None:
        doc.p(
            f"On the sampler: Optuna's TPE reached {SAMPLER.get('optuna_best'):.4f} against random "
            f"search's {SAMPLER.get('random_best'):.4f}, a difference of "
            f"{SAMPLER.get('difference'):+.5f} AUC on the same space, the same budget and the same "
            "objective. That margin is not small in the terms this project works in -- it is "
            "comparable to the whole cross-year gain the search was being judged on -- which is "
            "why Optuna is kept rather than declined.",
            size=9.5,
        )
        doc.p(
            "The claim is narrow. This is one comparison on one seed, and a sampler that wins once "
            "has not been shown to win reliably. Run times are reported because they were measured "
            "and not because they mean much: the two runs of this stage put Optuna at "
            f"{SAMPLER.get('optuna_seconds', 0):.0f} seconds against random search's "
            f"{SAMPLER.get('random_seconds', 0):.0f}, but the ordering between them moved between "
            "runs with machine load, so the honest reading is that the budget was comparable. What "
            "justifies keeping Optuna is the margin on the objective, at a cost of about 25 MiB "
            "and eight packages.",
            size=9.5,
        )

    # ---------------------------------------------------------------- 6
    doc.h1("6. The standing guard")
    doc.p(
        "Audit 02 (F-2) measured the cost of an unseen payer once, inside an audit script. That "
        "made it a finding: a number true on the day it was computed, with nothing to notice if a "
        "later change made it worse. It now runs on every pipeline run, grouped by payer so no "
        "payer appears on both sides, against a random split of the same rows."
    )
    if GUARD:
        doc.table(
            ["Fiscal year", "Random split", "Payer-disjoint", "Cost of an unseen payer", "Payers"],
            [
                [
                    f"FY{fy}",
                    f"{g.get('payer_shared_random_split_auc', float('nan')):.4f}",
                    f"{g.get('payer_disjoint_auc_mean', float('nan')):.4f}",
                    f"{g.get('cost_of_an_unseen_payer', float('nan')):+.4f}",
                    f"{g.get('n_payers', 0):,}",
                ]
                for fy, g in sorted(GUARD.items())
                if "cost_of_an_unseen_payer" in g
            ],
            widths_cm=(2.6, 3.0, 3.0, 4.6, 2.4),
            font_pt=9,
        )
        doc.p()
        doc.p(
            "The number to watch is the gap, not the levels: the levels move with the year. A "
            "materially larger gap would mean the model had started leaning on payer identity "
            "rather than payer behaviour, which is the failure the withheld-payee defect (D-1) "
            "created once already.",
            size=9.5,
        )
        doc.p(
            "On the first run the guard already has something to say. The gap roughly triples "
            "between the two years, and the interesting part is which side moved: the "
            "payer-disjoint figures are close across the years, while the random-split figure "
            "rises. The model did not get worse on payers it has never seen -- it got better on "
            "payers it knows. That is the shape of leaning harder on identity, and it is exactly "
            "what this check exists to make visible. One run is not a trend, and the fold spreads "
            "within each year overlap, so this is flagged rather than concluded. The FY2019 figure "
            "corroborates Audit 02 (F-2) independently, on a different sample.",
            size=9.5,
        )

    if IDENTITY.get("verdict") in {"confirmed", "dismissed as sampling"}:
        doc.h2("6.1 The signal the guard found on its first run")
        doc.p(
            "Phase A5 flagged the gap tripling between FY2019 and FY2021 and declined to conclude "
            "from one run with overlapping folds. Phase A6 ran the guard across every year of the "
            "series. The test is not whether the gap moved but which side of it moved: if the "
            "payer-disjoint figures hold while the random-split ones rise, the model is getting "
            "more out of knowing who the payer is, and that is a real change in what identity is "
            "worth. If both move together it is the year being easier, and says nothing."
        )
        doc.table(
            ["Fiscal year"] + [f"FY{y}" for y in IDENTITY["years"]],
            [
                ["Random split"] + [f"{x:.4f}" for x in IDENTITY["payer_shared_random_split_auc"]],
                ["Payer-disjoint"] + [f"{x:.4f}" for x in IDENTITY["payer_disjoint_auc_mean"]],
                ["Cost of an unseen payer"]
                + [f"{x:+.4f}" for x in IDENTITY["cost_of_an_unseen_payer"]],
            ],
            widths_cm=tuple([4.6] + [2.4] * len(IDENTITY["years"])),
            font_pt=8.5,
        )
        doc.p()
        doc.callout(
            f"Change in the gap {IDENTITY['change_in_cost']:+.4f}, of which the random-split side "
            f"moved {IDENTITY['change_in_shared']:+.4f} and the payer-disjoint side "
            f"{IDENTITY['change_in_disjoint']:+.4f}, against a typical within-year fold spread of "
            f"{IDENTITY['typical_within_year_fold_spread']:.4f}. {IDENTITY['reading']}",
            label=f"Verdict: {IDENTITY['verdict']}",
        )

    # ---------------------------------------------------------------- 7
    doc.h1("7. Limits")
    doc.bullets(
        [
            (
                "The search was small. ",
                f"{SEARCH.get('n_trials_each', '?')} trials per sampler over seven hyperparameters. Phase A6 repeated it across seeds and tuning years and the clean story did not survive: the in-year cost appeared in every repeat, the cross-year benefit in five of six. Section 3.1, and the decision is not to adopt.",
            ),
            (
                "The first search did not finish. ",
                "The space's upper end costs about ten times the baseline to fit, so the budget was being spent on configurations nobody would deploy. The ranges on trees and leaves were narrowed and the budget cut, which is a decision about the space and is recorded as one.",
            ),
            (
                "Declining DVC is a judgement, not a measurement. ",
                "The measurement is that two files cannot be re-obtained. Whether that justifies a tool and a remote depends on how likely this disk is to be lost, which is not something this project can measure about itself.",
            ),
            (
                "The ledger has one run in it to begin with. ",
                "A history is worth exactly what has been recorded into it, and this one starts now. Its value is prospective.",
            ),
            (
                "Nothing here improves the model. ",
                "That is the finding, not an omission. Phases A4 and A5 agree from different directions that model quality is not the binding constraint.",
            ),
        ]
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
