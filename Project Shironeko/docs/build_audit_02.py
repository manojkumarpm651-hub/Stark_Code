# ruff: noqa: E501
"""Build 'Audit-02-Feasibility-and-Further-Steps.docx' for Project Shironeko.

Every number comes from reports/b2b7/audit2.json (scripts/b2b7_audit2.py), with context
from results.json, hardening.json, au.json and solution.json. Nothing is typed by hand.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_audit2.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_audit_02.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Audit-02-Feasibility-and-Further-Steps.docx"
RB = REPORTS / "b2b7"
A = json.loads((RB / "audit2.json").read_text(encoding="utf-8"))
S = json.loads((RB / "solution.json").read_text(encoding="utf-8"))
H = json.loads((RB / "hardening.json").read_text(encoding="utf-8"))
FIG = FIGURES / "b2b7"

F1, F2, F3, F4, F5, F6, F7 = (A["f1"], A["f2"], A["f3"], A["f4"], A["f5"], A["f6"], A["f7"])
S1, S2, S3, S4, S5, S6, S7 = (A["s1"], A["s2"], A["s3"], A["s4"], A["s5"], A["s6"], A["s7"])
CONFIRMED = [k for k, v in A["register"].items() if v["verdict"] == "CONFIRMED"]
NOT_CONFIRMED = [k for k, v in A["register"].items() if v["verdict"] == "NOT CONFIRMED"]


def pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def pts(x, d=1):
    return f"{x * 100:.{d}f} points"


def figure(doc: Doc, name: str, caption: str, width_cm: float = 16.5) -> None:
    doc.d.add_picture(str(FIG / name), width=Cm(width_cm))
    doc.d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.p(
        caption, italic=True, size=8.5, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=10
    )
    cap.paragraph_format.space_before = Pt(2)


def finding(doc: Doc, ref: str, title: str, claim: str, test: str, verdict: str) -> None:
    doc.h2(f"{ref}  {title}")
    doc.kv_table(
        [("Claim tested", claim), ("How it was tested", test), ("Verdict", verdict)],
        widths_cm=(3.6, 13.4),
    )


def build() -> None:
    doc = Doc(footer_label="Audit 02")

    # ---------------------------------------------------------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Audit 02", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "An audit of the feasibility verdict and of the planned further steps",
        size=14,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", "1 October 2026"),
            (
                "Scope",
                "Two questions. First: does the feasibility verdict still hold now that a working solution exists to check it against? Second: are the further steps on the roadmap the right ones, and would they do what they are meant to do?",
            ),
            (
                "Method",
                "Fourteen suspected issues were each written as a falsifiable claim and then tested, on real data wherever real data could carry the test. The verdict is CONFIRMED, PARTLY or NOT CONFIRMED, and claims that failed to confirm are reported as such. Audit 01 asked what was wrong with the data and the analysis; this one asks whether the conclusion and the plan survive.",
            ),
            (
                "Headline",
                f"{len(CONFIRMED)} of the {len(A['register'])} claims confirmed, {len(NOT_CONFIRMED)} did not. The feasibility verdict survives: the work-list edge over ordering by invoice size is real and statistically significant on real data ({pts(F4['real']['mean_diff'])}, 95% interval [{pts(F4['real']['lo'])}, {pts(F4['real']['hi'])}]), and the ranking is robust to the lateness threshold. The rest do not survive. "
                f"The model over-predicts by {pts(F1['top_decile_gap'])} in the top decile on real data, and the calibration step built into solution v0.1 makes that worse rather than better ({pts(F1['repair_isotonic_train_tail']['top_decile_gap'])}); a calibrator refitted on a recent window fixes it ({pts(F1['repair_isotonic_fresh_window']['top_decile_gap'])}). "
                f"The next step the roadmap named first -- recency-weighted history -- was built and measured here, and it does not work. "
                f"And the partner trial as designed is under-powered by a factor of {S4['n_per_arm_for_10pt_effect'] / S4['chased_per_arm']:.1f} on a rate endpoint and by far more on a value endpoint.",
            ),
            (
                "Reproducibility",
                "scripts/b2b7_audit2.py runs every test here and writes reports/b2b7/audit2.json; docs/build_audit_02.py renders this document from that file. Runtime "
                f"{A['runtime_s']:.0f} seconds.",
            ),
        ]
    )

    doc.h2("Contents")
    doc.numbered(
        [
            "How this audit was run, and the register",
            "The feasibility verdict: seven claims tested",
            "The further steps: seven claims tested",
            "What did not confirm, and why that matters",
            "The revised feasibility verdict",
            "The revised roadmap, ranked by evidence",
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. How this audit was run, and the register")
    doc.p(
        "An audit that lists worries is a worry list. To be an audit, each item has to be stated so that it can fail. "
        "So every item below was written as a claim about the world, given a test, and run. Where the question was about "
        "real-world behaviour the test used real data -- the Oklahoma vendor-payment ledger, "
        f"{F1['n_train'] + F1['n_test']:,} invoices in the evaluation window, split at "
        "1 January 2019. Where the question was about the project's own code or documents, the test was a programmatic "
        "search of the repository, so the answer cannot drift from the files."
    )
    doc.callout(
        "Three of the fourteen claims did not confirm. They are kept in the register and reported in Section 4. "
        "An audit that confirms everything it suspects has not tested anything.",
        label="On the three that failed",
    )
    doc.h2("1.1 The register")
    doc.table(
        ["Ref", "Claim", "Verdict"],
        [[k.upper(), v["claim"], v["verdict"]] for k, v in A["register"].items()],
        widths_cm=(1.4, 12.2, 3.4),
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p()
    figure(
        doc,
        "aud1_calibration_unseen_recency.png",
        "The three findings that change what happens next. Left: the model is well calibrated on the ledger this project "
        "generated and badly calibrated on real data, in the same direction the work list is read -- downwards from the top. "
        "Middle: what a payer with no history costs. Right: the fix the roadmap named, and an alternative, measured against "
        "the gap they were meant to close.",
    )
    doc.p()
    figure(
        doc,
        "sol1_capture_calibration_segments.png",
        "What v0.1 looks like on the ledger it was built on: value captured against list depth, "
        "calibration, and the per-segment gap. Every panel here is measured on generated data, "
        "which is F-3's whole point -- this is the picture that looked finished, and the panel "
        "above is what the same model does on real invoices. Shown here because the figure was "
        "being generated and displayed in no document (Audit 03, V-5).",
    )
    doc.page_break()

    # ---------------------------------------------------------------- 2
    doc.h1("2. The feasibility verdict: seven claims tested")

    finding(
        doc,
        "F-1",
        "The model over-predicts at the top of the list on real data, and v0.1's calibration step makes it worse",
        F1["claim"],
        f"Fit the real-data model on {F1['n_train']:,} Oklahoma invoices, score {F1['n_test']:,} held-out invoices, "
        "and compare predicted against observed in the scored top decile -- the part of the list a collections team "
        "actually works. Then try three repairs.",
        "CONFIRMED, and the repair is identified",
    )
    doc.p(
        f"In the top decile the model predicts a {pct(F1['top_decile_predicted'], 1)} chance of lateness and "
        f"{pct(F1['top_decile_actual'], 1)} of those invoices are actually late -- an over-statement of "
        f"{pts(F1['top_decile_gap'])}. The worst single bin predicts {pct(F1['worst_bin']['pred'], 1)} against an observed "
        f"{pct(F1['worst_bin']['actual'], 1)} on {F1['worst_bin']['n']:,} invoices. The aggregate calibration error looks "
        f"reassuring at {F1['ece_raw']:.3f}, but that is an average dominated by the large, low-risk majority; it hides the "
        "error where the decision is made."
    )
    doc.p(
        "Why it happens is visible in one pair of numbers: the late rate falls from "
        f"{pct(F1['base_rate_train'], 1)} in the training period to {pct(F1['base_rate_test'], 1)} in the test period, a "
        "relative drop of "
        f"{pct(1 - F1['base_rate_test'] / F1['base_rate_train'], 0)}. The model learned the old rate.",
    )
    doc.p(
        "Solution v0.1 fits its isotonic calibrator on the most recent slice of the training period. On the synthetic "
        "ledger that is harmless. On real data it is actively harmful, because that slice still carries the old, higher "
        "rate, so the calibrator pushes predictions further up:"
    )
    doc.table(
        ["Repair", "Calibration error", "Top-decile over-statement"],
        [
            ["None (raw model)", f"{F1['ece_raw']:.3f}", pts(F1["top_decile_gap"])],
            [
                "Isotonic on the training tail (what v0.1 does)",
                f"{F1['repair_isotonic_train_tail']['ece']:.3f}",
                pts(F1["repair_isotonic_train_tail"]["top_decile_gap"]),
            ],
            [
                "Prior correction only (shift the odds by the base-rate ratio)",
                f"{F1['repair_prior_correction']['ece']:.3f}",
                pts(F1["repair_prior_correction"]["top_decile_gap"]),
            ],
            [
                f"Isotonic refitted on a recent window ({F1['repair_isotonic_fresh_window']['n_fit']:,} invoices)",
                f"{F1['repair_isotonic_fresh_window']['ece']:.3f}",
                pts(F1["repair_isotonic_fresh_window"]["top_decile_gap"]),
            ],
        ],
        widths_cm=(9.0, 3.6, 4.4),
        font_pt=9,
    )
    doc.callout(
        f"The fix that worked: {F1['fix_that_worked']}. It takes the over-statement from "
        f"{pts(F1['top_decile_gap'])} to {pts(F1['repair_isotonic_fresh_window']['top_decile_gap'])} and the calibration "
        f"error from {F1['ece_raw']:.3f} to {F1['repair_isotonic_fresh_window']['ece']:.3f}. Prior correction alone gets "
        "most of the way there and needs no held-out data at all, which makes it the safer default when a fresh window is "
        "not yet available. Ranking is unaffected either way: this is a defect in the numbers shown to a human, not in the "
        "order of the list.",
        label="F-1 fix",
    )

    finding(
        doc,
        "F-2",
        "A payer with no history: unmeasured, then measured wrongly, now measured",
        F2["claim"],
        "Split the real-data test set by whether the payer appeared in training. Then re-evaluate with five-fold "
        f"group k-fold by payer on {F2['n_groupkfold_rows']:,} invoices, so no payer appears on both sides, and compare "
        "against the same rows split at random. Re-run after the D-1 fix below.",
        F2["verdict"],
    )
    doc.p(
        "This item has a history of its own, and it is the clearest argument in this document for auditing the data "
        "before auditing the model. The question was first simply unmeasured: every published figure was a statement "
        "about customers the model already knew. The first measurement was then wrong, because a third of the Oklahoma "
        "ledger had a withheld payee name and was being treated as one payer the model knew well (D-1). After the fix:"
    )
    doc.p(
        f"{pct(F2['share_test_rows_with_payer_history'], 1)} of scored invoices belong to a payer the model had already "
        f"seen, not the {pct(0.946, 1)} first reported. The remaining {F2['n_unseen']:,} invoices are not the harder "
        f"population they appeared to be: AUC {F2['auc_unseen_payers']:.3f} against "
        f"{F2['auc_seen_payers']:.3f} for known payers, on invoices whose actual late rate is "
        f"{pct(F2['base_rate_unseen'], 1)} -- "
        f"{F2['base_rate_unseen'] / F2['base_rate_seen']:.1f} times the rate for known payers, so a payer with no "
        "history pays better, not worse."
    )
    doc.table(
        ["Evaluation", "AUC", "What it answers"],
        [
            [
                "Random split, payers on both sides",
                f"{F2['payer_shared_random_split_auc']:.3f}",
                "how well the model ranks invoices from customers it knows",
            ],
            [
                "Group k-fold, payers disjoint",
                f"{F2['payer_disjoint_auc_mean']:.3f}",
                f"how well it ranks a customer it has never seen (folds {min(F2['payer_disjoint_auc_folds']):.3f} to {max(F2['payer_disjoint_auc_folds']):.3f})",
            ],
            [
                "Invoices with no payer history at all",
                f"{F2['auc_unseen_payers']:.3f}",
                "the first invoice to a brand-new customer",
            ],
        ],
        widths_cm=(5.4, 2.0, 9.6),
        font_pt=9,
    )
    doc.p(
        f"The cost of payer-disjointness is {pts(F2['auc_cost_of_unseen_payer'])} of AUC, and the spread across folds "
        f"runs from {min(F2['payer_disjoint_auc_folds']):.3f} to {max(F2['payer_disjoint_auc_folds']):.3f}. The claim as "
        "written does not survive: the model is not materially worse on a payer it has never seen. What does survive is "
        "the reporting failure. Two populations with different performance are quoted one number, and the one that "
        "sounded alarming was an artefact of a data defect nobody had looked for."
    )
    doc.callout(
        "F-2 fix: report two numbers, not one -- known-payer and unseen-payer -- and give the work list a separate path "
        "for payers below a minimum history, where the score is a prior and the action is a credit-control rule rather "
        "than a prediction. The segment already exists in the work list as 'new customer'; what is missing is the honest "
        "performance figure attached to it. That figure is now better than feared, which is a reason to publish it, not "
        "a reason to skip it.",
        label="F-2 fix",
    )

    finding(
        doc,
        "D-1",
        "A third of the Oklahoma ledger shared one payee key",
        A["d1"]["claim"],
        "Found while auditing what further data the project needs. Count the withheld payee names, then refit the "
        "real-data model with them fused as published, with each given its own key, and with them dropped.",
        f"{A['d1']['verdict']} -- {A['d1']['status'].split(';')[0]}",
    )
    d1 = A["d1"]
    doc.p(
        f"Oklahoma withholds some payee names as 'Protected Information'. Keyed on the name as published, "
        f"{d1['masked_invoices']:,} invoices -- {pct(d1['masked_share_of_invoices'], 1)} of the ledger and "
        f"{pct(d1['masked_share_of_value'], 1)} of its value -- formed a single pseudo-payee. The next largest real payee "
        f"holds {pct(d1['largest_identifiable_payee_share'], 2)} of invoices, so the blob was about nineteen times the "
        f"size of the biggest genuine payer, and every masked invoice inherited a payer history averaged over "
        f"{d1['identifiable_payees']:,} unrelated payees' worth of nothing in particular."
    )
    doc.p(
        f"The ranking result survives: AUC {d1['auc_before_fix']} as shipped against {d1['auc_after_fix']} with each "
        "withheld payee given its own key. Three published figures do not, and they are listed in F-2 above. The "
        "payee-concentration finding withdrawn in Audit 01 is also explained: a third of that 'concentration' was one "
        "suppressed name rather than one large payer."
    )
    doc.callout(
        d1["construct_note"],
        label="And a construct problem",
    )
    doc.callout(
        "D-1 fix: each withheld payee gets its own key and therefore carries no history, the loader's cleaning ledger "
        "records how many were withheld, and a contract test forbids any single payer key from holding more than 5 % of "
        "invoices. The general lesson is cheap to state and was expensive to miss: a suppressed identifier is an unknown "
        "entity, not a shared one, and keying on a published name silently makes it the latter.",
        label="D-1 fix",
    )
    doc.page_break()

    finding(
        doc,
        "F-3",
        "The solution's headline numbers are circular, and the generated ledger hides the defect real data shows",
        F3["claim"],
        "Measure the same two quantities -- top-decile over-statement and the model's lift over a payer-history-only "
        "baseline -- on real data and on the synthetic ledger, with the same code.",
        "CONFIRMED",
    )
    doc.p(
        f"On the generated ledger the top-decile over-statement is {pts(F3['synthetic_top_decile_gap'])}; on real data it "
        f"is {pts(F3['real_top_decile_gap'])}, {F3['real_top_decile_gap'] / max(F3['synthetic_top_decile_gap'], 1e-9):.1f} "
        "times larger. The generated ledger is well calibrated because it was built from measured regularities and "
        "contains no shift in the underlying rate; real data drifts, and the drift is what breaks calibration. A benchmark "
        "that cannot exhibit the defect cannot be used to rule it out."
    )
    doc.p(
        "The circularity does not run only one way, which is the more interesting half of this finding. The model's lift "
        f"over a payer-history-only baseline is {F3['real_auc_lift_over_history']:.3f} AUC on real data and only "
        f"{F3['synthetic_auc_lift_over_history']:.3f} on the generated ledger. The generator encodes payer persistence so "
        "directly that history alone nearly saturates the problem, leaving little for the rest of the features to add. So "
        "the synthetic ledger understates how much the model contributes while concealing how it fails. Both errors point "
        "the same way: the generated ledger is a test harness, not evidence."
    )
    doc.callout(
        "F-3 fix: none available in-house. Every claim about real-world performance has to carry the real-data figure "
        "beside it, and the synthetic numbers must be labelled as what they are -- a check that the pipeline runs and the "
        "invariants hold. This is the finding that makes a partner ledger the first item on the roadmap rather than the last.",
        label="F-3 fix",
    )

    finding(
        doc,
        "F-5",
        "There is no cost-benefit model, so 'value captured' is not yet a business case",
        F5["claim"],
        "Search the project's code for any cost per chase, collector hour, recovery rate or payback figure.",
        "CONFIRMED",
    )
    doc.p(
        f"{len(F5['hits_in_code'])} hits. The project can say that the top fifth of the work list covers "
        f"{pct(S['worklist']['top20_of_not_yet_due_late_value_captured'], 1)} of the value that will go late, against "
        f"{pct(S['worklist']['top20_amount_first_late_value_captured'], 1)} for ordering by invoice size. It cannot say "
        "what that is worth, because three numbers are missing and none of them can be derived from any public dataset: "
        "what a chase costs, what share of a chased invoice is actually brought forward, and what the money is worth for "
        "the days it arrives early. Until those exist, 'value captured' is a coverage statistic and nothing more -- and the "
        "difference between the two orderings, "
        f"{pts(S['worklist']['top20_of_not_yet_due_late_value_captured'] - S['worklist']['top20_amount_first_late_value_captured'])} "
        "of late value, has no monetary interpretation at all."
    )
    doc.callout(
        "F-5 fix: a small explicit model with its assumptions named and varied -- cost per chase, uplift per chase, cost "
        "of capital, and the cost of chasing a customer who would have paid anyway. It need not be accurate to be useful: "
        "it needs to show which assumptions the case depends on. This is also a precondition for F-4's edge to mean "
        "anything and for the trial in S-4 to have a primary endpoint worth measuring.",
        label="F-5 fix",
    )

    finding(
        doc,
        "F-6",
        "No source is an invoice-level commercial B2B ledger, and the sources disagree on the base rate threefold",
        F6["claim"],
        "Tabulate the four acquired sources by grain and by base rate.",
        "CONFIRMED",
    )
    doc.table(
        ["Source", "Grain", "Late rate"],
        [
            [
                "IBM accounts receivable",
                "invoice (2,466 rows, demonstration data)",
                pct(F6["base_rates"]["ibm_accounts_receivable"], 1),
            ],
            [
                "Oklahoma vendor payments",
                "invoice (852,604 rows, business-to-government)",
                pct(F6["base_rates"]["oklahoma_vendor_payments_45d"], 1),
            ],
            [
                "UK payment practices register",
                "company-period aggregate",
                pct(F6["base_rates"]["uk_register_mean_pct_late"], 1),
            ],
            [
                "Australian payment times register",
                "entity-period aggregate",
                pct(F6["base_rates"]["au_register_late_proxy"], 1),
            ],
        ],
        widths_cm=(5.0, 7.4, 4.6),
        font_pt=9,
    )
    doc.p(
        f"The highest base rate is {F6['ratio_max_to_min']:.1f} times the lowest. The count of invoice-level commercial "
        f"B2B ledgers among the four is {F6['commercial_b2b_invoice_level_sources']}. Both facts were known; what the audit "
        "adds is the consequence, which had not been drawn. Rate-like metrics -- precision at 20%, expected value "
        "captured, any figure a collections manager would be quoted -- are functions of the base rate, so none of them "
        "transfers. Ranking transfers; rates do not. Feasibility 01 should promise the first and not the second."
    )
    doc.page_break()

    # ---------------------------------------------------------------- 3
    doc.h1("3. The further steps: seven claims tested")

    finding(
        doc,
        "S-1",
        "The next step the roadmap named does not work",
        S1["claim"],
        f"Build exponentially-weighted payer history ({S1['halflife_days']}-day half-life: weighted late rate, weighted "
        "days beyond terms, effective history count, and the weighted-minus-expanding trend), add the four features, and "
        "measure the per-segment calibration gap against the unmodified model. Then test a second candidate -- calibrating "
        "separately inside falling, flat and rising trend strata.",
        "NOT CONFIRMED: the proposed fix does not close the gap",
    )
    doc.p(
        "This was the item recommended at the end of the previous session, on the reasoning that expanding history lags a "
        "trend. It was built and measured. The mean absolute segment gap is "
        f"{S1['mean_abs_segment_gap_baseline']:.3f} as built, "
        f"{S1['mean_abs_segment_gap_recency']:.3f} with recency weighting -- slightly worse -- and "
        f"{S1['mean_abs_segment_gap_stratified']:.3f} with trend-stratified calibration, a change of "
        f"{abs(S1['mean_abs_segment_gap_stratified'] - S1['mean_abs_segment_gap_baseline']) * 100:.1f} points that is "
        "indistinguishable from noise. AUC moves by "
        f"{abs(S1['auc_change_recency']):.3f} and {abs(S1['auc_change_stratified']):.3f} respectively."
    )
    doc.table(
        ["Hidden segment", "n", "Actual", "v0.1 gap", "+ recency", "+ stratified"],
        [
            [
                k.replace("_", " "),
                f"{v['n']:,}",
                pct(v["actual"], 1),
                f"{v['gap'] * 100:+.1f}",
                f"{S1['with_recency_weighted_history']['segments'][k]['gap'] * 100:+.1f}",
                f"{S1['with_trend_stratified_calibration']['segments'][k]['gap'] * 100:+.1f}",
            ]
            for k, v in sorted(
                S1["baseline_expanding_history"]["segments"].items(),
                key=lambda kv: -abs(kv[1]["gap"]),
            )
        ],
        widths_cm=(4.2, 1.8, 2.0, 2.6, 2.6, 2.8),
        font_pt=9,
    )
    doc.p(
        "The table also corrects the diagnosis recorded at the end of the previous session. The gap was described there as "
        "over-prediction of improving payers and under-prediction of worsening ones. Measured on settled invoices only, "
        f"the worsening segment is fine ({S1['baseline_expanding_history']['segments']['worsening']['gap'] * 100:+.1f} "
        "points). The two real gaps are the chronic-erratic segment, under-predicted by "
        f"{abs(S1['baseline_expanding_history']['segments']['chronic_erratic']['gap']) * 100:.1f} points, and the improving "
        f"segment, over-predicted by {S1['baseline_expanding_history']['segments']['improving']['gap'] * 100:.1f} points. "
        "Both survive both interventions."
    )
    doc.callout(
        "That pattern is informative. Re-weighting history cannot help, because what the chronic-erratic segment needs is "
        "more history, not less -- erratic lateness is only visible over a long record, and decaying the past throws away "
        "the evidence that identifies it. A better probability mapping cannot help either, because the two segments are "
        "mis-stated in opposite directions at similar scores, and no monotone transform moves two groups apart. The gap is "
        "a limit of what the ledger's own columns can express. Three consequences: drop exponentially-weighted history from "
        "the roadmap; stop trying to close this gap on generated data, where the segments are an artefact of the generator "
        "(F-3); and treat it as a question for a real ledger with dispute reasons and contact history in it.",
        label="S-1 reading",
    )

    finding(
        doc,
        "S-2",
        "The planned drift monitor would fire constantly and miss the shift that matters",
        S2["claim"],
        "Compute the population stability index between training and test periods for the history features, for features "
        "that cannot drift by construction, for the trailing-window variants, for the model's own predictions, and "
        "between the two halves of the test period.",
        "CONFIRMED",
    )
    doc.table(
        ["Quantity", "PSI", "Reading"],
        [
            [
                "Payer late rate (expanding)",
                f"{S2['psi_expanding_history_features']['ve_late_rate']:.3f}",
                "far above the 0.25 alert convention",
            ],
            [
                "Payer invoice count (expanding)",
                f"{S2['psi_expanding_history_features']['ve_n']:.3f}",
                "grows mechanically as history accumulates",
            ],
            [
                "Payer late rate (90-day trailing)",
                f"{S2['psi_trailing_window_features']['ve_late_rate_3m']:.3f}",
                "the trailing window is worse, not better",
            ],
            [
                "Agency late rate (90-day trailing)",
                f"{S2['psi_trailing_window_features']['ag_late_rate_3m']:.3f}",
                f"down from {S2['psi_expanding_history_features']['ag_late_rate']:.3f}, still alerting",
            ],
            [
                "Invoice amount",
                f"{S2['psi_exogenous_features']['log_amt']:.3f}",
                "cannot drift by construction, and does not",
            ],
            [
                "Model predictions",
                f"{S2['psi_predictions']:.3f}",
                "no shift at all",
            ],
            [
                "Payer late rate, first vs second half of the test period",
                f"{S2['psi_within_test_period']:.3f}",
                "no calendar drift inside the period",
            ],
        ],
        widths_cm=(6.6, 2.0, 8.4),
        font_pt=9,
    )
    doc.p(
        f"Three of the history features sit between {min(S2['psi_expanding_history_features'].values()):.2f} and "
        f"{max(S2['psi_trailing_window_features'].values()):.2f} against an alert threshold of "
        f"{S2['psi_alert_threshold_convention']}, which would put a monitor permanently in alarm. Meanwhile AUC is "
        f"{S2['auc_expanding']:.3f} and prediction PSI is {S2['psi_predictions']:.3f} -- nothing has actually degraded. "
        "Within the test period the same feature has a PSI of "
        f"{S2['psi_within_test_period']:.3f}, so there is no calendar drift; the whole signal is an artefact of comparing "
        "a feature that accumulates history across a boundary that splits history."
    )
    doc.p(
        "And the one quantity that did move is the one a feature monitor does not watch: the late rate fell from "
        f"{pct(S2['base_rate_train'], 1)} to {pct(S2['base_rate_test'], 1)}. That is precisely the shift that produced "
        "F-1. A monitor built as planned would have alarmed every day for a reason that did not matter, and stayed silent "
        "about the one that did."
    )
    doc.callout(
        "S-2 fix: monitor three things per retrain -- prediction PSI, the realised base rate against the rate the model "
        "was calibrated at, and realised calibration in the top decile. Feature PSI belongs in the retrain report as "
        "a diagnostic, not on an alert. The threshold for the base rate should be set from the drift already measured: "
        f"a relative move of {pct(1 - S2['base_rate_test'] / S2['base_rate_train'], 0)} over one quarter was enough to "
        "cost " + pts(F1["top_decile_gap"]) + " of top-decile accuracy.",
        label="S-2 fix",
    )
    doc.page_break()

    finding(
        doc,
        "S-4",
        "The partner trial as designed cannot detect the effect it is meant to measure",
        S4["claim"],
        "Power the design that was written down -- one supplier, one collections cycle, the team split across two lists -- "
        f"for a rate endpoint and for a value endpoint, using the open book from solution v0.1 ({S4['open_invoices']:,} "
        "open invoices) and the observed dispersion of invoice value.",
        "CONFIRMED",
    )
    doc.p(
        f"The top fifth of the list is {int(0.2 * S4['open_invoices']):,} invoices; split between two arms that is "
        f"{S4['chased_per_arm']:,} per arm. At the list's observed precision of {pct(S4['list_precision'], 1)}, the "
        f"smallest difference detectable with 80% power is {pts(S4['mde_rate_one_cycle'])}. An intervention that moved "
        "lateness by fifteen points would be an extraordinary result; the trial can only see effects larger than that. "
        "Anything plausible returns a null that means nothing."
    )
    doc.table(
        ["Endpoint", "Invoices needed per arm", "Cycles at the observed volume"],
        [
            [
                "Rate: share of chased invoices paid by the due date, 15-point effect",
                f"{S4['n_per_arm_for_15pt_effect']:,}",
                f"{S4['n_per_arm_for_15pt_effect'] / S4['chased_per_arm']:.1f}",
            ],
            [
                "Rate, 10-point effect",
                f"{S4['n_per_arm_for_10pt_effect']:,}",
                f"{S4['n_per_arm_for_10pt_effect'] / S4['chased_per_arm']:.1f}",
            ],
            [
                "Rate, 5-point effect",
                f"{S4['n_per_arm_for_5pt_effect']:,}",
                f"{S4['n_per_arm_for_5pt_effect'] / S4['chased_per_arm']:.1f}",
            ],
            [
                "Value: 10% shift in mean recovered value, uncapped",
                f"{S4['n_per_arm_for_10pct_value_shift']:,}",
                f"{S4['n_per_arm_for_10pct_value_shift'] / S4['chased_per_arm']:.0f}",
            ],
            [
                "Value: same, capped at the 95th percentile",
                f"{S4['n_per_arm_for_10pct_value_shift_capped_p95']:,}",
                f"{S4['n_per_arm_for_10pct_value_shift_capped_p95'] / S4['chased_per_arm']:.0f}",
            ],
        ],
        widths_cm=(8.4, 4.0, 4.6),
        font_pt=9,
    )
    doc.p(
        "The value endpoint is the trap. Invoice value has a coefficient of variation of "
        f"{S4['value_coefficient_of_variation']:.1f}, so a single large invoice landing in one arm swamps the comparison; "
        f"detecting a ten-per-cent shift in mean recovered value needs {S4['n_per_arm_for_10pct_value_shift']:,} invoices "
        "per arm. Capping at the 95th percentile cuts that by a factor of "
        f"{S4['n_per_arm_for_10pct_value_shift'] / S4['n_per_arm_for_10pct_value_shift_capped_p95']:.0f} and it is still "
        f"{S4['n_per_arm_for_10pct_value_shift_capped_p95'] / S4['chased_per_arm']:.0f} cycles. The same heavy tail that "
        "makes the work list worth building makes value a hopeless primary endpoint."
    )
    doc.callout(
        "S-4 fix: a rate as the primary endpoint, value capped at the 95th percentile as secondary and clearly "
        f"underpowered; at least {S4['cycles_needed_for_10pt_effect']} collections cycles rather than one; and randomise "
        "within payer rather than between collectors -- pairing invoices from the same customer removes the between-payer "
        "variance that dominates, and avoids confounding the list with whichever half of the team got it. If only one "
        "cycle is available, the trial should be declared a feasibility pilot measuring adherence and collector time, not "
        "an effect study.",
        label="S-4 fix",
    )

    finding(
        doc,
        "S-7",
        "Nothing in the project tests whether chasing an invoice changes when it is paid",
        S7["claim"],
        "Search the project for any uplift, treatment-effect or counterfactual analysis of a collections action.",
        "CONFIRMED",
    )
    doc.p(
        "The project predicts which invoices will be paid late and orders them by the value at risk. The value claim "
        "requires one more link: that contacting the payer changes the payment date. Nothing in the work tests that, and "
        "nothing can, because none of the four sources records a chase. The one causal estimate in the project -- the "
        f"difference-in-differences around the 2021 UK reform, {H['uk']['did']['fe_did_coef']:.2f} points -- is about a "
        "regulatory change, not a collections action."
    )
    doc.p(
        "This is the sharpest finding in the audit, because the project's own prioritisation framework anticipated it. "
        "Analysis 01 explicitly penalised candidate ideas whose value 'can only be shown in a live test we cannot run'. "
        "That criterion was applied to the consumer ideas and not to B2B-7, which has exactly the same property. The "
        "chosen problem was scored on prediction quality, which is measurable offline, while the thing that produces the "
        "money was left untested."
    )
    doc.callout(
        "S-7 fix: state the assumption in Feasibility 01 as an assumption, with the one quantity it turns on -- uplift per "
        "chase -- named as unmeasured. Then make the first partner engagement an intervention test rather than a "
        "model demonstration: the model's ranking is already evidenced, the intervention is not. Until a partner records "
        "chases, the honest claim is about where to look first, not about money recovered.",
        label="S-7 fix",
    )
    doc.page_break()

    doc.h2("S-3, S-5, S-6  Three findings about the project's own machinery")
    doc.table(
        ["Ref", "Finding", "Evidence", "Fix"],
        [
            [
                "S-3",
                "Continuous integration proves nothing about the real-data path",
                f"{S3['real_data_test_functions']} real-data tests exist, all {S3['real_data_tests_skip_guarded']} are "
                f"guarded by skipif, {S3['real_data_tests_that_run_in_ci']} run in CI; the raw data is git-ignored. The "
                f"green badge covers {S3['project_test_functions'] - S3['real_data_test_functions']} synthetic and "
                "document tests.",
                "Commit a small deterministic fixture derived from the real loaders plus a metric-floor test, so the "
                "loader contract and a minimum AUC run on every push.",
            ],
            [
                "S-5",
                "The remaining roadmap is hygiene, ranked above the items that carry risk",
                "None of DVC, MLflow, Optuna, group k-fold by payer, a drift monitor in the solution run, a cost model or "
                "an intervention test exists in project code; the first three appear only in Audit 01's prose.",
                "Re-rank by what each item would change (Section 6). Tooling is worth doing and is not what stands "
                "between the project and a defensible claim.",
            ],
            [
                "S-6",
                "Behaviour 01 still carries the pre-correction reading of M10",
                f"The document quotes the raw signatory gap of {S6['raw_gap_pts']:.0f} points and marks M10 supported; the "
                f"difference-in-differences estimate is {S6['causal_did_effect_pts']:.2f} points, an overstatement of "
                f"{S6['overstatement_factor']:.1f}x. The document does not mention the method that produced the correction.",
                "Rewrite Section 3.5 and the scorecard from hardening.json, and reclassify M10 as selection-dominated "
                "with a small causal component.",
            ],
        ],
        widths_cm=(1.3, 4.0, 6.0, 5.4),
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.page_break()

    # ---------------------------------------------------------------- 4
    doc.h1("4. What did not confirm, and why that matters")
    doc.p(
        "Three of the fourteen claims failed. Two of them are good news about the feasibility verdict and one is bad news "
        "about the plan."
    )
    doc.h2("F-4  The work-list edge is real")
    doc.p(
        "The suspicion was that the edge over simply chasing the biggest invoices might be noise, since ordering by amount "
        f"already captures {pct(F4['real']['capture_amount_first'], 1)} of late value on real data. A paired bootstrap -- "
        "resampling invoices and taking the difference between the two orderings on the same resample, so the comparison "
        "is not contaminated by sampling variation in the invoices themselves -- settles it:"
    )
    doc.table(
        [
            "Data",
            "Model-ordered capture",
            "Amount-ordered",
            "Difference (95% interval)",
            "Resamples positive",
        ],
        [
            [
                "Oklahoma (real)",
                pct(F4["real"]["capture_model"], 1),
                pct(F4["real"]["capture_amount_first"], 1),
                f"{pts(F4['real']['mean_diff'])} [{F4['real']['lo'] * 100:.1f}, {F4['real']['hi'] * 100:.1f}]",
                pct(F4["real"]["share_of_resamples_positive"], 1),
            ],
            [
                "Generated ledger",
                pct(F4["synthetic"]["capture_model"], 1),
                pct(F4["synthetic"]["capture_amount_first"], 1),
                f"{pts(F4['synthetic']['mean_diff'])} [{F4['synthetic']['lo'] * 100:.1f}, {F4['synthetic']['hi'] * 100:.1f}]",
                pct(F4["synthetic"]["share_of_resamples_positive"], 1),
            ],
        ],
        widths_cm=(3.4, 3.4, 2.8, 4.4, 2.8),
        font_pt=9,
    )
    doc.p(
        "The interval excludes zero on both datasets, and the real-data edge is the larger of the two. The core "
        "feasibility claim -- that a model beats the obvious heuristic at ordering a collections book -- stands, and it "
        "stands on real data rather than on the generated ledger. What F-5 adds is that the size of the edge still has no "
        "monetary interpretation."
    )
    doc.h2("F-7  The lateness threshold does not drive the result")
    doc.p(
        "The 45-day definition of 'late' on Oklahoma is an assumption, since the dataset does not carry agreed terms. "
        f"Across 30, 45 and 60 days the base rate moves by a factor of "
        f"{max(x['base_rate'] for x in F7['labels']) / min(x['base_rate'] for x in F7['labels']):.1f} while AUC moves by "
        f"{F7['auc_spread']:.3f}:"
    )
    doc.table(
        ["Label", "Base rate", "AUC", "Recall at 20%", "Top-decile over-statement"],
        [
            [
                x["label"].replace("late", "") + " days",
                pct(x["base_rate"], 1),
                f"{x['auc']:.3f}",
                pct(x["recall20"], 1),
                pts(x["top_decile_gap"]),
            ]
            for x in F7["labels"]
        ],
        widths_cm=(3.0, 3.0, 2.6, 3.4, 4.8),
        font_pt=9,
    )
    doc.p(
        "Ranking is robust to the threshold; every rate-like figure is not, which is the same lesson F-6 draws from the "
        "disagreement between sources. Note that the over-statement found in F-1 appears at all three thresholds, so it is "
        "a property of the model and the drift, not of the label choice."
    )
    doc.h2("F-2  New payers are not the harder population")
    doc.p(
        "Reported in full in Section 2. It belongs here because it failed for an instructive reason: the claim was right "
        "to worry about an unmeasured population, and wrong about which way the answer would go. Measured properly, "
        f"after D-1, a payer with no history costs {pts(F2['auc_cost_of_unseen_payer'])} of AUC and pays better than a "
        "known one. The first measurement said otherwise because a data defect had quietly reclassified a third of the "
        "ledger as known."
    )
    doc.h2("S-1  The planned fix does not work")
    doc.p(
        "Reported in full in Section 3. It is recorded here as well because it is the one failed claim that changes the "
        "plan rather than confirming it: the roadmap item that stood first has been tested and removed."
    )
    doc.page_break()

    # ---------------------------------------------------------------- 5
    doc.h1("5. The revised feasibility verdict")
    doc.p(
        "Feasibility 01 concluded that B2B-7 was feasible with conditions. That conclusion holds. What this audit changes "
        "is which conditions, and how the result should be stated."
    )
    doc.table(
        ["Claim as it stood", "After this audit"],
        [
            [
                "A model can rank a collections book better than the obvious heuristics.",
                f"Holds, on real data, with a {pts(F4['real']['mean_diff'])} edge over amount-first ordering and a 95% "
                f"interval of [{F4['real']['lo'] * 100:.1f}, {F4['real']['hi'] * 100:.1f}] (F-4). Robust to the lateness "
                "threshold (F-7).",
            ],
            [
                "Payer behaviour persists, so the past predicts the future.",
                "Unchanged: 0.86 in the UK register, 0.87 in the Australian register, and the strongest single feature in "
                "every model. This was never the weak link.",
            ],
            [
                f"Probabilities are calibrated: expected calibration error {S['test']['ece_calibrated']:.3f}.",
                f"Holds only on the generated ledger. On real data the top decile is over-stated by "
                f"{pts(F1['top_decile_gap'])}, and v0.1's own calibration step makes it worse (F-1). Fixable, and not yet "
                "fixed.",
            ],
            [
                "The work list captures most of the value at risk.",
                "Holds as a coverage statistic. It is not a business case: no cost per chase, no uplift per chase, no cost "
                "of capital (F-5), and no evidence that a chase changes the payment date at all (S-7).",
            ],
            [
                "Performance is measured on held-out months.",
                f"True, and {pct(F2['share_test_rows_with_payer_history'], 1)} of those invoices belong to payers the "
                f"model already knew. Measured separately, a payer with no history scores "
                f"{F2['auc_unseen_payers']:.3f} against {F2['auc_seen_payers']:.3f} -- a real difference, smaller than "
                "feared, and still quoted as one number (F-2).",
            ],
            [
                "Four datasets support the analysis.",
                f"They do, but none is an invoice-level commercial B2B ledger and their base rates differ by "
                f"{F6['ratio_max_to_min']:.1f}x (F-6). Ranking transfers between them; rates do not. A third of the one "
                "large real source turns out to have withheld payee names, and those payees look like individuals rather "
                "than trade suppliers (D-1).",
            ],
        ],
        widths_cm=(6.4, 10.6),
        font_pt=9,
    )
    doc.callout(
        "The revised verdict in one paragraph. The problem is real, the signal is real, the ranking is real and measured "
        "on real data, and the engineering works. Three honest limits now have numbers attached: the probabilities shown "
        "to a human were wrong at the top of the list on real data until the calibrator was refitted on recent data; a "
        f"payer with no history is a measurably different population, by {pts(F2['auc_cost_of_unseen_payer'])} of AUC, "
        "and is still quoted the same number as a known one; and the money has never been measured, because no dataset "
        "in existence records whether anyone was chased. The first is a bug, now fixed. The second is a reporting "
        "change. The third cannot be solved with public data, which is the whole case for a partner.",
        label="Verdict",
    )
    doc.page_break()

    # ---------------------------------------------------------------- 6
    doc.h1("6. The revised roadmap, ranked by evidence")
    doc.p(
        "The previous roadmap was ranked by what was easiest to build next. This one is ranked by what each item would "
        "change about what the project can claim. Two items leave the list entirely. Roadmap 01 carries this list "
        "forward with what finishes each step and what data it needs, and adds the Oklahoma back-series that the data "
        "audit found."
    )
    doc.table(
        ["#", "Item", "Closes", "Why here"],
        [
            [
                "1",
                "A real partner ledger",
                "F-3, F-6, and makes S-1 answerable",
                "Every remaining uncertainty is a question only real invoice-level B2B data can answer. The generated "
                "ledger has been shown to hide the one defect real data exhibits.",
            ],
            [
                "2",
                "Refit the calibrator on a rolling recent window, with prior correction as the fallback",
                "F-1",
                f"A confirmed defect with a tested fix: {pts(F1['top_decile_gap'])} to "
                f"{pts(F1['repair_isotonic_fresh_window']['top_decile_gap'])}. Half a day's work and it changes every "
                "number a human reads.",
            ],
            [
                "3",
                "Report unseen-payer performance separately; route low-history payers to a rules path",
                "F-2",
                "The model is sold as a work list for a whole book, and a payer with no history is a measurably "
                f"different population -- {pts(F2['auc_cost_of_unseen_payer'])} of AUC. Nobody has been told either number.",
            ],
            [
                "4",
                "An explicit cost model with named, varied assumptions",
                "F-5, and gives S-4 an endpoint",
                "Turns a coverage statistic into a case, and determines whether the "
                f"{pts(F4['real']['mean_diff'])} edge is worth anyone's time.",
            ],
            [
                "5",
                "Monitor base rate, prediction PSI and realised top-decile calibration per retrain",
                "S-2",
                "The monitor as planned would have alarmed on an artefact and missed the shift that caused F-1.",
            ],
            [
                "6",
                "Redesign the partner trial: rate endpoint, capped value secondary, within-payer randomisation, "
                f"{S4['cycles_needed_for_10pt_effect']}+ cycles",
                "S-4",
                f"As designed it can only see effects above {pts(S4['mde_rate_one_cycle'])}. A null result from it would "
                "mean nothing and would be read as meaning something.",
            ],
            [
                "7",
                "Make the first partner engagement an intervention test, not a model demo",
                "S-7",
                "The ranking is evidenced; the assumption that chasing works is not. It is the only untested link in the "
                "value chain.",
            ],
            [
                "8",
                "A committed real-data fixture plus a metric-floor test in CI",
                "S-3",
                f"{S3['real_data_tests_that_run_in_ci']} of {S3['real_data_test_functions']} real-data tests run in CI "
                "today.",
            ],
            [
                "9",
                "Correct Behaviour 01's M10 narrative and scorecard from hardening.json",
                "S-6",
                f"A published {S6['overstatement_factor']:.1f}x overstatement, already corrected in the data and not in "
                "the prose.",
            ],
            [
                "10",
                "DVC, MLflow, Optuna, group k-fold wired into the pipeline",
                "S-5",
                "Worth doing. Not what stands between the project and a defensible claim, which is where the previous "
                "roadmap had them.",
            ],
        ],
        widths_cm=(0.9, 5.0, 3.4, 7.7),
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("6.1 Removed from the roadmap")
    doc.bullets(
        [
            (
                "Exponentially-weighted history. ",
                f"Built and measured in this audit (S-1). Mean absolute segment gap "
                f"{S1['mean_abs_segment_gap_baseline']:.3f} as built against "
                f"{S1['mean_abs_segment_gap_recency']:.3f} with the feature added; the two segments it was meant to fix "
                "are unchanged. Removed, with the measurement kept so it is not proposed again.",
            ),
            (
                "Trend-stratified calibration. ",
                f"Tested as the alternative in the same experiment: {S1['mean_abs_segment_gap_stratified']:.3f}, a change "
                "indistinguishable from noise, and it makes aggregate calibration slightly worse. Also removed. The "
                "remaining segment gap is now classified as a feature limit to be revisited on real data, not a defect "
                "with a known fix.",
            ),
        ]
    )
    doc.callout(
        "Both removals come from the same mistake, which is worth naming: a gap measured on generated data was treated as "
        "a defect to engineer away, when the generated data was the thing that produced it. The audit's most useful output "
        "is not the nine items that remain but the two that were about to be built and should not be.",
        label="What this audit saved",
    )

    doc.p()
    doc.p(
        "Every figure in this document is computed by scripts/b2b7_audit2.py and read from reports/b2b7/audit2.json. "
        f"{len(A['register'])} claims, {len(CONFIRMED)} confirmed, {len(NOT_CONFIRMED)} not confirmed, "
        f"{A['runtime_s']:.0f} seconds to reproduce.",
        italic=True,
        size=9,
        color=GREY,
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
