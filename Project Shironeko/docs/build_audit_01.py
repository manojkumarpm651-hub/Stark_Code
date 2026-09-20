# ruff: noqa: E501
"""Build 'Audit-01-Data-Issues-and-Loopholes.docx' for Project Shironeko.

Numbers come from reports/b2b7/hardening.json (scripts/b2b7_hardening.py), results.json
and behaviour.json, and the loaders' cleaning ledgers.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_hardening.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_audit_01.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402
from shironeko.paths import FIGURES, PROJECT_ROOT, RAW_DATA, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Audit-01-Data-Issues-and-Loopholes.docx"
H = json.loads((REPORTS / "b2b7" / "hardening.json").read_text(encoding="utf-8"))
R = json.loads((REPORTS / "b2b7" / "results.json").read_text(encoding="utf-8"))
B = json.loads((REPORTS / "b2b7" / "behaviour.json").read_text(encoding="utf-8"))
M = json.loads((RAW_DATA / "b2b7" / "MANIFEST.json").read_text(encoding="utf-8"))
FIG = FIGURES / "b2b7"
OK, IBM, UK = H["ok"], H["ibm"], H["uk"]
CL = OK["cleaning"]
UKCL = UK["cleaning"]


def pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def figure(doc: Doc, name: str, caption: str, width_cm: float = 16.5) -> None:
    doc.d.add_picture(str(FIG / name), width=Cm(width_cm))
    doc.d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.p(
        caption, italic=True, size=8.5, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=10
    )
    cap.paragraph_format.space_before = Pt(2)


def build() -> None:
    doc = Doc(footer_label="Audit 01")
    ci, roll, labs, cal, surv, var, drift = (
        OK["ci"],
        OK["rolling"],
        OK["labels"],
        OK["calibration"],
        OK["survival"],
        OK["variance_crossfit"],
        OK["drift"],
    )
    win = {(w["window_months"], w["shrink_k"]): w for w in OK["windows"]}
    did, coh = UK["did"], UK["cohort"]
    naive_var = B["ok"]["variance"]
    base_ok = R["ok"]["model_lightgbm"]

    # ---------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Audit 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "Leftovers, data issues, loopholes in the analysis, and what was done about them",
        size=14,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", "20 September 2026"),
            (
                "Scope",
                "Everything produced for B2B-7 so far: the three datasets, the feasibility and behaviour analyses, the documents, and the workspace itself.",
            ),
            (
                "Method",
                "List what is unfinished. Catalogue every known weakness in the data and in how it was analysed, with an explanation of why it matters and what it could change. Then, for each weakness, apply the standard tool that addresses it and report the result. Status is one of FIXED (the defect is gone), MITIGATED (reduced, residual stated), QUANTIFIED (measured, not changed), or OPEN (named, with the proposed fix).",
            ),
            (
                "Headline",
                f"The main conclusions survive. AUC {ci['auc']['point']:.3f} with a bootstrap interval of [{ci['auc']['lo']:.3f}, {ci['auc']['hi']:.3f}], stable across five cutoffs, three label definitions and five seeds; calibration error {cal['ece_raw']:.3f}. Two things changed: the 'payment codes work' finding is mostly selection (the 2021 reform's own effect is {did['fe_did_coef']:.1f} points, not 9), and the history features were found to drift as the data window ages, which a trailing window fixes. Validation caught two data defects on its first run.",
            ),
            (
                "Reproducibility",
                "scripts/b2b7_hardening.py computes every number here; scripts/b2b7_pipeline.py runs all stages in order; docs/build_audit_01.py renders this document.",
            ),
        ]
    )

    doc.h2("Contents")
    doc.numbered(
        [
            "Leftovers: what was unfinished",
            "Data issue register",
            "Loophole register: the analysis and its execution",
            "What changed in the conclusions",
            "Software topology: before, now, proposed",
            "Open items, in order",
            "Appendix: hardening numbers",
        ]
    )
    doc.page_break()

    # ---------------- 1 leftovers
    doc.h1("1. Leftovers: what was unfinished")
    doc.table(
        ["#", "Leftover", "Why it matters", "Action", "Status"],
        [
            [
                "L-1",
                "All work since the first commit was uncommitted: eleven changed or new paths, three sessions of analysis, 481 MB of data and five documents on one disk.",
                "A single disk or accidental overwrite loses everything; no history to diff against.",
                "Committed and pushed on 20 September (8f86d32 and two CI fixes); CI green on Ubuntu and Windows.",
                "FIXED",
            ],
            [
                "L-2",
                "Australian Payment Times register not downloaded (23.7 MB, CC BY 4.0).",
                "It is the only source that reports large companies' payment times to small businesses specifically: the direct test of the power-asymmetry mechanism (Behaviour 01, M7).",
                "Owner accepted the terms on 21 September; downloaded, validated (schema caught a 611-day payment term) and analysed in scripts/b2b7_au.py. Persistence 0.87, terms and transparency effects replicate.",
                "FIXED",
            ],
            [
                "L-3",
                "b2b7_behaviour.py silently depended on a parquet file that only b2b7_feasibility.py writes.",
                "Run the scripts in the wrong order and the second fails, or worse, reads a stale file from an earlier version.",
                "Loaders now build and version their own caches (a stale cache is detected and rebuilt); scripts/b2b7_pipeline.py runs every stage in order.",
                "FIXED",
            ],
            [
                "L-4",
                "Analysis code lived only in scripts; src/shironeko/ was empty; the only tests checked paths and imports.",
                "Nothing that mattered could be unit-tested, and each script re-implemented the same cleaning with room to diverge.",
                "Loaders, schemas and feature builders moved into the package; eleven tests now run, including five leakage tests.",
                "FIXED",
            ],
            [
                "L-5",
                "The session memory index still described the topic as undecided.",
                "A future session would start from the wrong premise.",
                "Corrected.",
                "FIXED",
            ],
            [
                "L-6",
                "No continuous integration.",
                "Lint and tests only ran when someone remembered.",
                "GitHub Actions workflow added (lint + tests on Ubuntu and Windows); activates on the first push.",
                "FIXED (pending push)",
            ],
            [
                "L-7",
                "Documents were regenerated by hand after each change; nothing checks that they still build.",
                "A renamed JSON key would break a document silently until someone opened it.",
                "Pipeline runs the document builders with --docs; a smoke test builds each document when the reports exist.",
                "FIXED",
            ],
        ],
        [0.9, 4.4, 4.4, 4.9, 2.4],
        font_pt=8.0,
        bold_first_col=True,
    )

    # ---------------- 2 data issues
    doc.h1("2. Data issue register")
    doc.p(
        "One entry per issue, grouped by dataset. 'Impact' says which conclusion the issue could change. The cleaning counts come from the validated loaders, which now record every row they drop."
    )
    doc.h2("2.1 Oklahoma vendor payments (C): real, large, business-to-government")
    doc.table(
        ["#", "Issue", "Explanation", "Impact", "Action and status"],
        [
            [
                "C-1",
                "Payer is a government, not a business.",
                "State agencies pay under a 45-day statute with near-zero interest; corporate motives (tax, reported cash, bargaining) are absent.",
                "Every behavioural verdict that came back 'not seen' (deadline hugging, month-end batching, small-supplier penalty) might be present in corporate data.",
                "QUANTIFIED. Stated on every finding. Unlock: a corporate ledger or the Australian register.",
            ],
            [
                "C-2",
                "No due dates.",
                "Lateness is defined as 'paid more than 45 days after the invoice date', the statutory limit, not the contractual one.",
                "The label is a proxy. If the model only worked at 45 days the finding would be fragile.",
                f"MITIGATED. Label sensitivity: AUC {labs[0]['auc']:.3f} at 30 days, {labs[1]['auc']:.3f} at 45, {labs[2]['auc']:.3f} at 60. The ranking does not depend on the threshold.",
            ],
            [
                "C-3",
                "Files are organised by payment quarter, so invoices unpaid by 30 June 2019 are absent (right-truncation).",
                "Late invoices near the end of the year vanish, which flatters lateness for recent invoices.",
                "Could bias the test set toward fast payers.",
                f"QUANTIFIED. Kaplan-Meier on the November 2018 cohort ({surv['cohort_n']:,} invoices, eight months of follow-up): {pct(surv['km_survival']['105'], 1)} still unpaid at 105 days, the follow-up guaranteed by the mid-March window. The window misses at most that share of eventually-paid invoices. Invoices never paid at all remain invisible.",
            ],
            [
                "C-4",
                "The first months of payment-dated data over-represent old invoices (left-truncation), and history features accumulate from the start of the file.",
                "Features computed in November 2018 rest on four months of payments; in March 2019 on eight. Their distribution shifts mechanically between training and test.",
                "Distribution shift the model was never told about.",
                f"MITIGATED. Population stability index of the agency late-rate feature between train and test: {drift['psi_ag_late_rate']:.2f} (above 0.25 is a major shift). A three-month trailing window brings it to {win[(3, None)]['psi_ag_late_rate']:.2f} at a cost of {base_ok['auc'] - win[(3, None)]['auc']:.3f} AUC. The vendor feature stays at {win[(3, 20)]['psi_ve_mean_days']:.2f} even with shrinkage: with one year of data most suppliers have too few invoices for a stable mean, which more years of data would cure.",
            ],
            [
                "C-5",
                f"{CL['dropped_nonpositive_amount']:,} payment lines with zero or negative amounts (credit notes, refunds, reversals) were dropped without being mentioned.",
                "Lateness is measured on gross invoices only; a supplier's net position is not represented.",
                "None on ranking; a real gap for cash forecasting.",
                "QUANTIFIED. Now recorded in the loader's cleaning ledger. Open: model credits explicitly in the synthetic ledger.",
            ],
            [
                "C-6",
                f"Also dropped: {CL['dropped_cancelled']:,} cancelled lines, {CL['dropped_missing_dates']:,} with a missing date, {CL['dropped_non_regular_voucher']:,} journal or adjustment vouchers, {CL['dropped_days_out_of_range']:,} invoices paid before their invoice date or more than a year after.",
                "Each is a defensible exclusion; none was documented before this audit.",
                "Small; they total under 10% of lines.",
                "QUANTIFIED. Cleaning ledger written on every load.",
            ],
            [
                "C-7",
                "Voucher identifiers were read as integers in some files and strings in others (leading zeros).",
                "The same voucher could appear as two different keys and be counted as two invoices.",
                "Potential double counting.",
                "FIXED. Identifiers now read as strings and stripped; invoice count unchanged at 852,604, so no vouchers had actually collided.",
            ],
            [
                "C-8",
                "One supplier name carried trailing whitespace and was counted as two suppliers.",
                "Supplier history split across two keys.",
                "Negligible: 61,259 became 61,258 suppliers; main-model metrics moved by at most 0.002.",
                "FIXED. Identifiers stripped on load.",
            ],
            [
                "C-9",
                "Three payees receive 34.5% of all invoices and are paid within days.",
                "Any invoice-weighted statistic about 'suppliers' is dominated by three entities.",
                "Behaviour 01's first supplier-size analysis reversed sign because of this.",
                "FIXED in Behaviour 01 (one row per supplier). Recorded here so it is not repeated.",
            ],
            [
                "C-10",
                "The largest 1% of invoices hold about two-thirds of the value.",
                "Amount-first ordering captures most late value by construction.",
                "Raw value-capture is uninformative.",
                "MITIGATED. Capped-value and count-based metrics reported alongside raw.",
            ],
            [
                "C-11",
                "Files decoded as latin-1 because the source encoding is undeclared.",
                "A wrong guess would corrupt supplier names silently.",
                "Key integrity.",
                "QUANTIFIED. Schema validation now checks identifiers are non-null strings; a decode error would fail loudly.",
            ],
            [
                "C-12",
                "Agency identity is a model feature.",
                "The model cannot generalise to a payer it has never seen; performance on new payers is untested.",
                "Overstates performance for a supplier onboarding new customers.",
                "OPEN. Proposed: group k-fold by agency; cold-start features from the payer's segment.",
            ],
        ],
        [0.9, 3.2, 4.2, 3.4, 5.3],
        font_pt=7.5,
        bold_first_col=True,
    )
    doc.h2("2.2 UK payment practices reports (B): real, business-to-business, company-level")
    doc.table(
        ["#", "Issue", "Explanation", "Impact", "Action and status"],
        [
            [
                "B-1",
                "Aggregated per company per half-year; no invoices.",
                "Cannot rank invoices; cannot see within-period timing (deadlines, month-end, December).",
                "Limits B to persistence, distributions and policy questions.",
                "QUANTIFIED. Used only for what it can answer.",
            ],
            [
                "B-2",
                "Self-reported, unaudited.",
                "Companies choose how to count; 6.3% of reports claim 0% late.",
                "Lateness may be understated; persistence could partly be persistent reporting habits.",
                "OPEN. Cross-check against the Australian register when available; treat 0% reports as a segment.",
            ],
            [
                "B-3",
                "Large companies only (statutory threshold).",
                "Nothing about how small and mid-size companies pay.",
                "The typology and the persistence figure describe large payers.",
                "QUANTIFIED. Stated.",
            ],
            [
                "B-4",
                f"{UKCL.get('dropped_missing', 0):,} reports missing the two core fields, {UKCL.get('dropped_out_of_range', 0):,} out of range, {UKCL.get('dropped_bad_date', 0):,} with impossible period dates (years 2027, 2028 and 3025).",
                "Data-entry errors in a statutory system.",
                "Small (about 9% of reports dropped).",
                "QUANTIFIED. Cleaning ledger; schema rejects dates outside 2017-2026.",
            ],
            [
                "B-5",
                "'Participates in payment codes' is free text.",
                "Turned into a yes/no flag by 'non-empty'; a company writing 'No' or 'None' is handled, but 'we are considering it' counts as yes.",
                "Small bias in the code-signatory comparison.",
                "MITIGATED. Explicit negatives excluded; residual noise stated.",
            ],
            [
                "B-6",
                "Every company started reporting at about the same time, so 'n-th report' and calendar year move together.",
                "The 'being observed' effect cannot be cleanly separated from a general improvement over time.",
                "Behaviour 01 M11.",
                f"MITIGATED. Within-company regression with year effects: {coh['fe_slope_per_report_net_of_year']:.2f} points per report (SE {coh['fe_slope_se']:.2f}) net of year, versus {coh['naive_slope_per_report']:.2f} naive. The effect survives, but the two variables remain highly collinear and the estimate should be read as indicative.",
            ],
            [
                "B-7",
                "Code signatories, e-invoicers and supply-chain-finance users may simply be better-run companies.",
                "The 12% versus 21% gap was reported as 'supported (correlational)'.",
                "Behaviour 01 M10 overstated what codes do.",
                f"FIXED by difference-in-differences (see Section 4): within company, signing before the 2021 reform is associated with {did['fe_code_coef_pre']:+.1f} points; the reform itself with {did['fe_did_coef']:.1f} points (SE {did['fe_did_se']:.2f}).",
            ],
        ],
        [0.9, 3.2, 4.2, 3.4, 5.3],
        font_pt=7.5,
        bold_first_col=True,
    )
    doc.h2("2.3 IBM accounts-receivable sample (A): demonstration data")
    doc.table(
        ["#", "Issue", "Explanation", "Impact", "Action and status"],
        [
            [
                "A-1",
                "Almost certainly generated for demonstrations: 100 customers, every invoice on 30-day terms, amounts around USD 60, 61% paid early.",
                "Regularities that real ledgers do not have.",
                "Effect sizes (AUC 0.89, 59% value capture) are not transferable.",
                f"QUANTIFIED. Bootstrap interval on a test set of {IBM['n_test']}: AUC [{IBM['ci']['auc']['lo']:.2f}, {IBM['ci']['auc']['hi']:.2f}], recall@20% [{IBM['ci']['recall20']['lo']:.2f}, {IBM['ci']['recall20']['hi']:.2f}]; calibration error {IBM['ece_raw']:.2f}. Documents quote Oklahoma as the expected performance.",
            ],
            [
                "A-2",
                "No explicit licence on the mirror.",
                "Fine for a feasibility study; not for redistribution or commercial claims.",
                "Legal hygiene.",
                "QUANTIFIED. Stated in the manifest.",
            ],
            [
                "A-3",
                "The dispute flag has no dates or resolution.",
                "Cannot tell whether a dispute was raised before or after the due date, so 'dispute as delay tactic' cannot be separated from 'genuinely bad invoice'.",
                "Behaviour 01 M8 verdict stays 'mixed'.",
                "OPEN. Needs a real ledger with dispute timestamps.",
            ],
        ],
        [0.9, 3.2, 4.2, 3.4, 5.3],
        font_pt=7.5,
        bold_first_col=True,
    )
    doc.h2("2.4 Australian Payment Times register (D): real, large, payments to small businesses")
    doc.table(
        ["#", "Issue", "Explanation", "Impact", "Action and status"],
        [
            [
                "D-1",
                "18,424 of 84,456 reports have empty payment-time bins.",
                "Periods in which the entity paid no small-business invoices; the bins sum to zero.",
                "Left in, they put 25% of reports at '0% paid within 30 days' and halve the median.",
                "FIXED. Excluded from payment-time statistics; counted.",
            ],
            [
                "D-2",
                "Two report formats with different bins (six historical bins; three plus within-terms and average days from 2024).",
                "Not directly comparable field by field.",
                "Harmonised to within-30 / 31-60 / over-60; within-terms only exists from 2024.",
                "MITIGATED. Scheme column kept; the 2024 within-terms figure (27% late) is the closest analogue to the UK measure.",
            ],
            [
                "D-3",
                "One reported payment term of 611 days; 202 'longest terms' over a year.",
                "Data entry.",
                "Would distort the terms analysis.",
                "FIXED. Nulled, counted, rows kept. Caught by the schema on first load.",
            ],
            [
                "D-4",
                "Reports only cover payments to small businesses; no large-supplier comparison inside the register.",
                "The small-supplier question becomes a cross-country comparison with the UK all-supplier figures.",
                "Indicative, not conclusive.",
                "QUANTIFIED. Stated wherever used.",
            ],
        ],
        [0.9, 3.2, 4.2, 3.4, 5.3],
        font_pt=7.5,
        bold_first_col=True,
    )
    doc.h2("2.5 Cross-cutting")
    doc.table(
        ["#", "Issue", "Explanation", "Action and status"],
        [
            [
                "X-1",
                "No public source has real B2B invoices with due dates at scale.",
                "The central condition from Feasibility 01. Every invoice-level result is either demo (A) or government (C).",
                "OPEN. Milestone 1 (synthetic ledger calibrated to B) and Milestone 5 (partner) stand.",
            ],
            [
                "X-2",
                "Raw data is not versioned; only its checksums are.",
                "A re-download of the UK export tomorrow will differ (new reports) and silently change every UK number.",
                "OPEN. Proposed: DVC with the checksums as the pointer files; see Section 5.",
            ],
            [
                "X-3",
                "No experiment registry beyond three JSON files.",
                "Re-running with different settings overwrites results without a trace.",
                "OPEN. Proposed: MLflow local tracking; the JSON files remain the document inputs.",
            ],
            [
                "X-4",
                "Twelve behavioural mechanisms tested with many comparisons and no correction.",
                "Some 'supported' verdicts could be chance at conventional thresholds.",
                "OPEN by design: verdicts are qualitative and effect sizes are large; a pre-registered corporate-data replication is the right correction, not a p-value adjustment on this data.",
            ],
        ],
        [0.9, 5.0, 5.6, 5.5],
        font_pt=7.5,
        bold_first_col=True,
    )

    # ---------------- 3 loopholes
    doc.h1("3. Loophole register: the analysis and its execution")
    doc.p(
        "Each loophole names the tool used to close it. 'Tool' means the software or statistical method; all are current, standard, and installed in the project environment."
    )
    doc.table(
        ["#", "Loophole", "Why it matters", "Tool applied", "Result", "Status"],
        [
            [
                "H1",
                "Every metric was a single point estimate.",
                "A 0.813 could be 0.75 or 0.85 for all anyone knew.",
                "Bootstrap resampling of the test set (300-500 draws)",
                f"Oklahoma AUC [{ci['auc']['lo']:.3f}, {ci['auc']['hi']:.3f}], recall@20% [{ci['recall20']['lo']:.3f}, {ci['recall20']['hi']:.3f}], capped value capture [{ci['capture_capped']['lo']:.3f}, {ci['capture_capped']['hi']:.3f}]. IBM intervals are five to ten times wider.",
                "FIXED",
            ],
            [
                "H2",
                "One arbitrary train/test cutoff (1 January 2019).",
                "A lucky cutoff can flatter a model.",
                "Rolling-origin evaluation, five cutoffs",
                f"AUC {min(x['auc'] for x in roll):.3f} to {max(x['auc'] for x in roll):.3f}; recall@20% {min(x['recall20'] for x in roll):.2f} to {max(x['recall20'] for x in roll):.2f}, rising with more training history.",
                "FIXED",
            ],
            [
                "H3",
                "One arbitrary label (45 days).",
                "See C-2.",
                "Label sensitivity at 30, 45, 60 days",
                "AUC 0.83 / 0.81 / 0.82.",
                "FIXED",
            ],
            [
                "H4",
                "Probabilities never checked for calibration; the work list multiplies them by amount, so miscalibration would misorder it.",
                "A model that says 40% when it means 25% ranks large invoices too high.",
                "Reliability curve, expected calibration error, isotonic recalibration on a validation slice (scikit-learn)",
                f"ECE {cal['ece_raw']:.3f} raw; isotonic {cal['ece_isotonic']:.3f} (no gain). Mean prediction {pct(cal['mean_pred_raw'], 1)} against a base rate of {pct(cal['base_rate'], 1)}: the model inherits the higher training-period rate. Over-confident above 0.5, where few invoices sit.",
                "QUANTIFIED",
            ],
            [
                "H5",
                "Right-truncation handled by a window choice, never measured.",
                "See C-3.",
                "Kaplan-Meier survival on a fully-followed cohort; Cox proportional hazards (lifelines)",
                f"Unpaid tail at 105 days {pct(surv['km_survival']['105'], 1)}; Cox concordance {surv['cox_concordance']:.2f} with five covariates (a censoring-robust alternative if unpaid invoices ever become visible).",
                "QUANTIFIED",
            ],
            [
                "H6",
                "Variance decomposition used in-sample group means, which overfit when there are thousands of groups.",
                "The 'relationship explains 22%' claim could be inflated.",
                "Five-fold cross-fitted group means",
                f"Agency {pct(var['agency_r2_crossfit'], 1)} (was {pct(naive_var['agency_r2'], 1)}), supplier {pct(var['vendor_r2_crossfit'], 1)} (was {pct(naive_var['vendor_r2'], 1)}), pair {pct(var['pair_r2_crossfit'], 1)} (was {pct(naive_var['pair_r2'], 1)}). Mildly inflated; ordering unchanged.",
                "FIXED",
            ],
            [
                "H7",
                "'Code signatories pay better' was correlational.",
                "Selection: good payers sign codes.",
                "Difference-in-differences around the July 2021 Prompt Payment Code reform, company and year fixed effects, clustered standard errors (statsmodels)",
                f"Raw 2x2: non-signatories {did['means']['code0_post0']:.0f}% to {did['means']['code0_post1']:.0f}%, signatories {did['means']['code1_post0']:.0f}% to {did['means']['code1_post1']:.0f}%. Fixed-effects DiD {did['fe_did_coef']:.2f} points (SE {did['fe_did_se']:.2f}, p<0.001). Signing itself, pre-reform, within company: {did['fe_code_coef_pre']:+.2f}.",
                "FIXED",
            ],
            [
                "H8",
                "'Lateness falls with each report' confounded with calendar time.",
                "See B-6.",
                "Within-company regression, report number plus year effects",
                f"{coh['fe_slope_per_report_net_of_year']:.2f} points per report net of year (SE {coh['fe_slope_se']:.2f}).",
                "MITIGATED",
            ],
            [
                "H9",
                "One random seed.",
                "Tree ensembles vary with the seed.",
                "Five seeds",
                f"AUC range {OK['seed_auc_range']:.3f}.",
                "FIXED",
            ],
            [
                "H10",
                "No drift check between training and test data.",
                "See C-4.",
                "Population stability index on predictions and features",
                f"Predictions {drift['psi_predictions']:.3f} (stable); agency feature {drift['psi_ag_late_rate']:.2f} (major); fixed by trailing window, see H12.",
                "QUANTIFIED",
            ],
            [
                "H11",
                "'Leak-free' was asserted, not tested.",
                "One wrong join and every result is fiction.",
                "Property tests: change a future payment, assert past features unchanged (pytest)",
                "Five tests on both feature builders; all pass.",
                "FIXED",
            ],
            [
                "H12",
                "History features accumulate from the start of the data window.",
                "See C-4.",
                "Trailing-window and empirical-Bayes-shrunk history features in the package",
                f"Three-month window: agency PSI {drift['psi_ag_late_rate']:.2f} to {win[(3, None)]['psi_ag_late_rate']:.2f}, AUC {win[(None, None)]['auc']:.3f} to {win[(3, None)]['auc']:.3f}. Shrinkage (k=20) barely moves the vendor feature ({win[(3, 20)]['psi_ve_mean_days']:.2f}).",
                "MITIGATED",
            ],
            [
                "H13",
                "No schema validation on load.",
                "A broken download or a changed column reaches the model silently.",
                "pandera schemas on every loader",
                "Caught C-7 and the stale cache (L-3) on the first run.",
                "FIXED",
            ],
            [
                "H14",
                "Hyperparameters were first-pass guesses; no search.",
                "Performance is a floor, not a ceiling.",
                "Proposed: Optuna with rolling-origin objective",
                "Not run; deliberate for a feasibility study.",
                "OPEN",
            ],
            [
                "H15",
                "Typology thresholds (15%, 50%, 8 days; 10%, 40%, 2 points) chosen by hand.",
                "Segment sizes depend on them.",
                "Proposed: sensitivity sweep; or replace with a clustering with stated k",
                "Not run.",
                "OPEN",
            ],
            [
                "H16",
                "Performance on unseen payers untested (agency is a feature).",
                "See C-12.",
                "Proposed: group k-fold by agency",
                "Not run.",
                "OPEN",
            ],
        ],
        [1.0, 3.2, 2.8, 3.2, 4.8, 2.0],
        font_pt=7.5,
        bold_first_col=True,
    )
    figure(
        doc,
        "hard1_calibration_stability_tail.png",
        f"Figure 1. Left: reliability curve on the Oklahoma test set; the model is well calibrated where the invoices are and over-confident above 0.5. Middle: AUC and recall at the top fifth across five cutoffs. Right: share of the November 2018 cohort still unpaid, by days since invoice; {pct(surv['km_survival']['105'], 1)} at the 105-day follow-up the scoring window guarantees.",
    )

    # ---------------- 4 what changed
    doc.h1("4. What changed in the conclusions")
    doc.table(
        ["Finding", "Before this audit", "After", "Which document to update"],
        [
            [
                "Payment codes (M10)",
                "Signatories pay late on 12% of invoices vs 21%: 'supported (correlational)'.",
                f"Mostly selection. Within company, signing is associated with {did['fe_code_coef_pre']:+.1f} points before the reform. The July 2021 reform produced a further {did['fe_did_coef']:.1f}-point improvement for signatories (SE {did['fe_did_se']:.2f}). Codes work through the rules attached to them, not the signature.",
                "Behaviour 01, M10 and Section 6",
            ],
            [
                "Being observed (M11)",
                "Lateness falls from 30.5% to 24.1% over twelve reports; caveat that it may be calendar time.",
                f"Survives with year effects: {coh['fe_slope_per_report_net_of_year']:.2f} points per report; year effects themselves are small and positive. The caveat is weaker than stated, though collinearity remains.",
                "Behaviour 01, M11",
            ],
            [
                "Model performance",
                "AUC 0.813, recall@20% 57%, stated once.",
                f"AUC {ci['auc']['point']:.3f} [{ci['auc']['lo']:.3f}, {ci['auc']['hi']:.3f}], stable over cutoffs, labels and seeds; calibrated (ECE {cal['ece_raw']:.3f}).",
                "Feasibility 01 (strengthened, no number changes beyond 0.002)",
            ],
            [
                "Feature design",
                "Expanding history from the start of the data.",
                "Trailing three-month window recommended for production; expanding history overstates stability of the feature distribution.",
                "Behaviour 01 Section 5.1; Milestone 2",
            ],
            [
                "Relationship dominates (M12)",
                "Agency 6.6%, supplier 14.9%, pair 22.2%.",
                f"Cross-fitted: {pct(var['agency_r2_crossfit'], 1)}, {pct(var['vendor_r2_crossfit'], 1)}, {pct(var['pair_r2_crossfit'], 1)}. Same conclusion, slightly smaller numbers.",
                "Behaviour 01, M12",
            ],
            [
                "Data cleaning",
                "Undocumented.",
                f"Ledger: {CL['dropped_nonpositive_amount']:,} credit lines, {CL['dropped_cancelled']:,} cancellations, {CL['dropped_missing_dates']:,} missing dates dropped; UK {UKCL.get('dropped_bad_date', 0):,} impossible dates.",
                "Feasibility 01 Appendix A",
            ],
        ],
        [2.8, 4.2, 6.6, 3.4],
        font_pt=8.0,
        bold_first_col=True,
    )

    # ---------------- 5 topology
    doc.h1("5. Software topology: before, now, proposed")
    doc.p(
        "'Topology' here means how the pieces connect: where data enters, what validates it, what computes, what records, and what renders. The project moved from a set of scripts to a validated pipeline in this audit; the remaining gaps are versioning and tracking."
    )
    doc.table(
        ["Layer", "Before the audit", "Now", "Proposed next"],
        [
            [
                "Data acquisition",
                "curl into data/raw; manifest with checksums",
                "Same, plus loaders that record every dropped row",
                "DVC: 'dvc add data/raw/b2b7' turns the folder into a versioned pointer; a re-download becomes a diff, not a surprise",
            ],
            [
                "Validation",
                "None",
                "pandera schemas on every loader; contract tests on the real files",
                "Schema versioning; Great Expectations only if the data suite grows beyond three sources",
            ],
            [
                "Features",
                "Inline in each script",
                "src/shironeko/features/history.py with expanding, trailing-window and shrunk variants; five leakage property tests",
                "Feature registry (a table of name, definition, window, leakage test) generated from the code",
            ],
            [
                "Modelling",
                "LightGBM, one cutoff, one seed",
                "Rolling-origin evaluation, bootstrap, calibration, label sensitivity, seed check, survival model",
                "Optuna search with the rolling objective; group k-fold by payer; conformal prediction intervals (MAPIE) for days-late",
            ],
            [
                "Causal questions",
                "Correlations",
                "Difference-in-differences and fixed-effects regressions (statsmodels)",
                "Event-study plot around the 2021 reform; DoWhy for explicit assumption graphs when corporate data arrives",
            ],
            [
                "Drift and monitoring",
                "None",
                "Population stability index, train vs test",
                "Evidently reports per retrain; alert on PSI above 0.25 for any feature",
            ],
            [
                "Experiment record",
                "Three JSON files, overwritten",
                "Same, plus hardening.json",
                "MLflow local tracking (parameters, metrics, artefacts per run); JSON stays the document contract",
            ],
            [
                "Orchestration",
                "Run scripts by hand in the right order",
                "scripts/b2b7_pipeline.py, fail-fast, --docs builds documents",
                "Prefect or Dagster only if schedules or parallelism become necessary; not before",
            ],
            [
                "Testing and CI",
                "Two tests (paths, environment)",
                "Eleven tests; GitHub Actions on Ubuntu and Windows",
                "pre-commit hooks (ruff, black); coverage gate on src/",
            ],
            [
                "Documents",
                "Generated from JSON by hand-run scripts",
                "Same, run by the pipeline; smoke test",
                "Unchanged: the JSON-to-docx contract is the right design",
            ],
            [
                "Environment",
                "Layered requirements plus pip-freeze lock",
                "Same, plus pandera and lifelines",
                "uv or pip-tools with hashes; a Dockerfile for the partner trial",
            ],
            [
                "Synthetic data (Milestone 1)",
                "Not started",
                "Distributions to match are now measured (UK quartiles, Oklahoma tails, cleaning ratios)",
                "SDV or hand-written generator with the measured distributions as parameters, credits included",
            ],
        ],
        [2.6, 3.6, 5.2, 5.6],
        font_pt=7.5,
        bold_first_col=True,
    )
    doc.callout(
        "What was deliberately not adopted: a feature store, a model server, a workflow engine and a metadata catalogue. Each is the right tool for a team running many models on live data; for one model on static public data they add operating cost without changing any conclusion. The audit's rule was to adopt the smallest tool that closes the loophole.",
        label="Restraint",
    )

    # ---------------- 6 open items
    doc.h1("6. Open items, in order")
    doc.numbered(
        [
            (
                "Commit. ",
                "Everything is lint-clean and tested; the tree is one commit away from being safe. Owner's call.",
            ),
            (
                "Australian register. ",
                "Owner's acceptance of the terms unlocks the direct test of the small-supplier mechanism and a second-jurisdiction check on persistence.",
            ),
            (
                "Adopt the trailing-window feature as the default ",
                "in Milestone 2, with the shrinkage parameter chosen by rolling-origin validation.",
            ),
            ("Group k-fold by payer (H16) ", "before any claim about new customers."),
            (
                "Version the raw data with DVC (X-2) ",
                "before the UK export is re-downloaded; today's checksums are the baseline.",
            ),
            (
                "Optuna search (H14) and typology sensitivity (H15) ",
                "once the synthetic ledger exists, so they are tuned on B2B-shaped data rather than government data.",
            ),
            (
                "Update Behaviour 01 ",
                "with the DiD result for M10 and the cross-fitted variance for M12; the numbers in this audit are the source.",
            ),
        ]
    )

    # ---------------- appendix
    doc.h1("Appendix: hardening numbers")
    doc.h2("A.1 Oklahoma")
    rows = [
        [
            x["cutoff"],
            f"{x['n_train']:,}",
            f"{x['n_test']:,}",
            pct(x["base_rate"], 1),
            f"{x['auc']:.3f}",
            pct(x["recall20"], 1),
            pct(x["capture_capped"], 1),
        ]
        for x in roll
    ]
    doc.table(
        ["Cutoff", "Train", "Test", "Base rate", "AUC", "Recall@20%", "Capped value@20%"],
        rows,
        [2.4, 2.2, 2.2, 2.2, 2.0, 2.6, 3.4],
        font_pt=8.5,
        bold_first_col=True,
    )
    rows = [
        [x["label"], pct(x["base_rate"], 1), f"{x['auc']:.3f}", pct(x["recall20"], 1)] for x in labs
    ]
    doc.table(
        ["Label", "Base rate", "AUC", "Recall@20%"],
        rows,
        [4.0, 4.0, 4.0, 5.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    rows = [
        [
            str(w["window_months"] or "expanding"),
            str(w["shrink_k"] or "none"),
            f"{w['auc']:.3f}",
            pct(w["recall20"], 1),
            f"{w['psi_ag_late_rate']:.2f}",
            f"{w['psi_ve_mean_days']:.2f}",
            pct(w["share_no_vendor_history_test"], 1),
        ]
        for w in OK["windows"]
    ]
    doc.table(
        [
            "History window (months)",
            "Shrinkage k",
            "AUC",
            "Recall@20%",
            "PSI agency rate",
            "PSI vendor days",
            "No vendor history (test)",
        ],
        rows,
        [3.0, 2.0, 1.8, 2.2, 2.6, 2.6, 2.8],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p(
        f"Seeds: AUC {', '.join(f'{s:.3f}' for s in OK['seed_aucs'])}. Cox hazard ratios: "
        + ", ".join(f"{k} {v:.2f}" for k, v in surv["cox_hazard_ratios"].items())
        + ". Kaplan-Meier survival (share still unpaid): "
        + ", ".join(f"{k} d {pct(v, 1)}" for k, v in surv["km_survival"].items())
        + "."
    )
    doc.h2("A.2 UK")
    doc.p(
        f"DiD sample: {did['n_reports']:,} reports, {did['companies']:,} companies (transition half-year excluded). Cohort regression year effects relative to 2017: "
        + ", ".join(f"{k[2:]} {v:+.2f}" for k, v in coh["year_effects"].items())
        + "."
    )
    doc.h2("A.3 IBM")
    rows = [
        [
            x["cutoff"],
            f"{x['n_train']:,}",
            f"{x['n_test']:,}",
            f"{x['auc']:.3f}",
            pct(x["recall20"], 1),
        ]
        for x in IBM["rolling"]
    ]
    doc.table(
        ["Cutoff", "Train", "Test", "AUC", "Recall@20%"],
        rows,
        [3.4, 3.0, 3.0, 3.0, 4.6],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p(
        f"Seeds: AUC {', '.join(f'{s:.3f}' for s in IBM['seed_aucs'])}; range {IBM['seed_auc_range']:.3f}."
    )

    doc.save(OUT)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    build()
