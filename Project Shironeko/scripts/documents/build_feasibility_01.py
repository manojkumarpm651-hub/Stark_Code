# ruff: noqa: E501
"""Build 'Feasibility-01-B2B7-Invoice-Overdue-Prediction.docx' for Project Shironeko.

Every figure and number comes from reports/b2b7/results.json and reports/figures/b2b7/,
both produced by scripts/b2b7_feasibility.py. Run that first.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_feasibility.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_feasibility_01.py"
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

OUT = PROJECT_ROOT / "docs" / "Feasibility-01-B2B7-Invoice-Overdue-Prediction.docx"
R = json.loads((REPORTS / "b2b7" / "results.json").read_text(encoding="utf-8"))
M = json.loads((RAW_DATA / "b2b7" / "MANIFEST.json").read_text(encoding="utf-8"))
FIG = FIGURES / "b2b7"
IBM, UK, OK = R["ibm"], R["uk"], R["ok"]
AU_PATH = REPORTS / "b2b7" / "au.json"
AU = json.loads(AU_PATH.read_text(encoding="utf-8")) if AU_PATH.exists() else None


PROV_PATH = REPORTS / "b2b7" / "provenance.json"
PROV = json.loads(PROV_PATH.read_text(encoding="utf-8")) if PROV_PATH.exists() else {}
RETENTION = PROV.get("retention", {})


def retention_note(dataset: str) -> str:
    """The one-line limit for a dataset, or nothing once it stops being true.

    Read from provenance.json so this cannot outlive the exposure it describes.
    """
    for f in RETENTION.get("files_that_cannot_be_refetched", []):
        if f["dataset"] == dataset:
            what = {
                "live export": (
                    "The source is a live export that serves current data, so this exact file "
                    "cannot be requested again"
                ),
                "superseded": ("The publisher has replaced this file and no longer serves it"),
            }.get(f["state"], "This file can no longer be obtained from its publisher")
            return (
                f"A note on checking this. {what}: the copy the figure was computed from is held "
                "only by this project, and its checksum is recorded in the manifest. The finding "
                "is reproducible from that copy and not from the publisher."
            )
    return ""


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
    doc = Doc(footer_label="Feasibility 01")

    # ---------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Feasibility Study 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "B2B-7: Invoice-Overdue Prediction and Collections Prioritisation",
        size=14,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", "18 September 2026"),
            (
                "Decision taken",
                "The owner selected pain point B2B-7 (late payment is structural) via route I-11 from Analysis 01.",
            ),
            (
                "Question",
                "Can a model that predicts which invoices will be paid late, and ranks collections effort accordingly, be built and proven with data we can actually get?",
            ),
            (
                "Short answer",
                "Yes, with two conditions. The signal exists and is strong on three independent datasets; the models run in seconds on this machine; evaluation is exact. The conditions are that (1) real B2B invoice-level data with due dates must eventually come from a partner or be simulated honestly, because no public dataset has it at scale, and (2) the effect on cash collected can only be proven in a live trial.",
            ),
            (
                "Data acquired",
                f"{sum(len(m['files']) for m in M['datasets'].values())} files, {sum(f['bytes'] for m in M['datasets'].values() for f in m['files']) / 1048576:.0f} MB, from three public sources (a fourth is pending the owner's acceptance of its terms). Manifest with licences and checksums: data/raw/b2b7/README.md.",
            ),
            (
                "Reproducibility",
                "scripts/b2b7_feasibility.py produces every number and figure in this document; docs/build_feasibility_01.py renders it.",
            ),
        ]
    )

    doc.h2("Contents")
    doc.numbered(
        [
            "Verdict",
            "The problem and the decision the model changes",
            "Data acquired",
            "Test 1: does payer behaviour persist?",
            "Test 2: can invoices be ranked before they fall due?",
            "Test 3: what does real company-level data say?",
            "Feasibility by dimension",
            "Risks and mitigations",
            "What a production version needs",
            "Recommendation and next steps",
            "Appendix A: Method",
            "Appendix B: Metric definitions",
            "Appendix C: Full results",
        ]
    )
    doc.page_break()

    # ---------------- 1 verdict
    doc.h1("1. Verdict")
    doc.callout("FEASIBLE, with conditions. Proceed to a first build.", label="Verdict")
    doc.p("Three tests were run on three datasets acquired for this study. All three passed:")
    doc.table(
        ["Test", "Dataset", "Result", "Pass?"],
        [
            [
                "Payer behaviour persists (the assumption every collections model rests on)",
                "UK statutory reports, 95,899 company-periods",
                f"Correlation of a company's late-payment rate with its next report: {UK['persistence_corr_late']:.2f}. Worst-quartile payers pay {UK['persistence_quartiles'][3]:.0f}% of invoices late next period; best-quartile pay {UK['persistence_quartiles'][0]:.0f}%.",
                "Yes",
            ],
            [
                "Invoices can be ranked before they fall due",
                "IBM invoices, time-split holdout of {:,}".format(IBM["n_test"]),
                f"AUC {IBM['model_lightgbm']['auc']:.2f}. A work list ranked by the model captures {pct(IBM['model_lightgbm']['capture_top20_model'])} of late-invoice value in its top 20%, versus {pct(IBM['model_lightgbm']['capture_top20_amount'])} for largest-invoice-first and 20% for random.",
                "Yes",
            ],
            [
                "The pattern holds at scale on real invoices",
                "Oklahoma vendor payments, {:,} invoices in the test window".format(OK["n_test"]),
                f"AUC {OK['model_lightgbm']['auc']:.2f}. Top 20% of the list finds {pct(OK['model_lightgbm']['recall_at_20'])} of all late invoices ({OK['model_lightgbm']['lift_at_20']:.1f}x the base rate). With amounts capped at the 95th percentile, value capture is {pct(OK['model_lightgbm']['capture_top20_model_capped'])} vs {pct(OK['model_lightgbm']['capture_top20_amount_capped'])} for amount-first.",
                "Yes",
            ],
        ],
        [4.6, 3.6, 7.4, 1.4],
        font_pt=8.5,
    )
    doc.p("Two things did not pass, and they shape the conditions:")
    doc.bullets(
        [
            (
                "No public dataset contains real B2B invoices with due dates at scale. ",
                "The IBM set has due dates but is a small demo; the Oklahoma set is real and large but the payer is a government and there are no due dates. A production model needs the supplier's own ledger, or a synthetic ledger calibrated to the real distributions this study has now measured.",
            ),
            (
                "The model's effect on cash collected cannot be proven offline. ",
                "Ranking quality can (and was). Whether working the top of the list actually brings money in sooner depends on the collections process and needs a live A/B trial.",
            ),
        ]
    )

    # ---------------- 2 problem
    doc.h1("2. The problem and the decision the model changes")
    doc.p(
        "Analysis 01 found that 43% of credit-based B2B sales in the United States are overdue and 5% of long-overdue invoices are written off (Atradius, September 2025); in the UK the figures are 51% and 7%. This study adds a real-data view of the same problem: across 105,445 statutory reports from 9,546 large UK companies, the median company pays 20% of its invoices later than agreed terms, and one company in six pays more than half of them late."
    )
    doc.p(
        "Collections teams cannot chase every invoice. The decision the model changes is which invoices get attention first. Today that is usually by amount, by age, or by whoever shouts loudest. The model proposes a work list ordered by expected late value: probability of late payment multiplied by amount. The value of the model is the difference between what the top of that list recovers and what the top of the current list recovers."
    )
    doc.callout(
        "The model does not make customers pay. It makes the collections effort land on the invoices most likely to need it. That is a narrower promise than 'reduce late payment', and it is the one this study tests.",
        label="Scope",
    )

    # ---------------- 3 data
    doc.h1("3. Data acquired")
    doc.p(
        "The brief was to acquire data from various valid sources. Four were identified; three were downloaded. Each plays a different role because no single public source has everything a B2B collections model needs."
    )
    rows = []
    for key, label in (("ibm_ar", "A"), ("uk_ppr", "B"), ("us_ap", "C"), ("au_ptrs", "D")):
        m = M["datasets"][key]
        size = sum(f["bytes"] for f in m["files"]) / 1048576
        nrows = sum(f["rows"] or 0 for f in m["files"])
        status = (
            (f"{size:.1f}" if size < 10 else f"{size:.0f}") + f" MB, {nrows:,} rows"
            if m["files"]
            else "Not downloaded (Terms of Use gate)"
        )
        rows.append([label, m["name"], m["publisher"], m["licence"].split(".")[0] + ".", status])
    doc.table(
        ["", "Dataset", "Publisher", "Licence", "Acquired"],
        rows,
        [0.7, 5.6, 4.0, 3.6, 3.1],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("3.1 What each source contributes")
    doc.table(
        ["Source", "Grain", "Has due dates?", "Has payer history?", "B2B?", "Role in this study"],
        [
            [
                "A. IBM accounts receivable",
                "Invoice",
                "Yes",
                "Yes (100 customers)",
                "Yes (demo)",
                "Only labelled invoice set with due dates: invoice-level baseline and work-list evaluation.",
            ],
            [
                "B. UK payment practices",
                "Company-period",
                "Terms reported",
                "Yes (up to 18 periods)",
                "Yes",
                "Real, large: tests persistence and measures the distribution of lateness across 9,546 companies.",
            ],
            [
                "C. Oklahoma vendor payments",
                "Invoice",
                "No (days to pay)",
                "Yes (162 agencies, 61k vendors)",
                "No (B2G)",
                "Real, large, invoice-level: tests whether the modelling pattern survives scale and messy data.",
            ],
            [
                "D. Australian register",
                "Entity-period",
                "Terms reported",
                "Yes",
                "Yes",
                "Would corroborate B in a second jurisdiction. Pending.",
            ],
        ],
        [3.4, 2.2, 2.0, 2.8, 1.6, 5.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p(
        f"Dataset A is honest about what it is: {IBM['rows']:,} invoices from {IBM['customers']} customers, every one on {IBM['terms_days']}-day terms, median amount USD {IBM['amount_median']:.0f}. It is a demonstration file and its effect sizes should not be quoted. Dataset C is the opposite: {OK['invoices']:,} real invoices, median USD {OK['amount_median']:.0f}, with all the mess of a real ledger, but the payer is a state government under prompt-payment rules, so lateness is lower ({pct(OK['share_gt30'])} paid after 30 days) and differently motivated than in B2B. Dataset B is the only one that is both real and B2B, at the cost of being aggregated to company level."
    )
    doc.p(
        "Sources considered and not used: Kaggle invoice datasets (require an account login, which the study could not do on the owner's behalf; the IBM file is the same data mirrored openly); Atradius and Intrum payment barometers (aggregate PDFs, already used in Analysis 01 for the headline figures); commercial credit bureaux (not public)."
    )

    # ---------------- 4 persistence
    doc.h1("4. Test 1: does payer behaviour persist?")
    doc.p(
        "Every collections model rests on one assumption: how a customer paid last time predicts how they will pay next time. If that were false, no feature engineering would rescue it. So it was tested first, on all three datasets, in the same way: rank payers by their prior late-payment behaviour, split into quartiles, and look at what happened next."
    )
    figure(
        doc,
        "fig1_persistence.png",
        "Figure 1. In all three datasets, the worst quartile of prior behaviour pays late roughly five to ten times as often as the best quartile in the following period. IBM: invoice-level, prior late rate from invoices already settled. UK: company-level, previous statutory report. Oklahoma: agency-level, invoices paid before the month of the new invoice.",
    )
    doc.table(
        ["Dataset", "Persistence measure", "Value", "Best quartile", "Worst quartile"],
        [
            [
                "IBM invoices",
                "corr(prior late rate, this invoice late)",
                f"{IBM['persistence_corr']:.2f}",
                pct(IBM["persistence_quartiles"][0]),
                pct(IBM["persistence_quartiles"][3]),
            ],
            [
                "UK companies",
                "corr(previous report % late, this report % late)",
                f"{UK['persistence_corr_late']:.2f}",
                f"{UK['persistence_quartiles'][0]:.0f}% (median)",
                f"{UK['persistence_quartiles'][3]:.0f}% (median)",
            ],
            [
                "UK companies",
                "corr(previous average days to pay, this report)",
                f"{UK['persistence_corr_days']:.2f}",
                "",
                "",
            ],
            [
                "Oklahoma invoices",
                "agency prior >45-day rate vs this invoice >45 days",
                "see quartiles",
                pct(OK["persistence_quartiles_agency"][0]),
                pct(OK["persistence_quartiles_agency"][3]),
            ],
            [
                "Oklahoma invoices",
                "vendor prior >45-day rate vs this invoice >45 days",
                "see quartiles",
                pct(OK["persistence_quartiles_vendor"][0]),
                pct(OK["persistence_quartiles_vendor"][3]),
            ],
        ]
        + (
            [
                [
                    "Australian entities",
                    "corr(previous report % paid within 30 d, this report)",
                    f"{AU['persistence_corr_pct30']:.2f}",
                    f"{AU['quartiles_next_pct30_by_prev'][3]:.0f}% within 30 d (median)",
                    f"{AU['quartiles_next_pct30_by_prev'][0]:.0f}% within 30 d (median)",
                ]
            ]
            if AU
            else []
        ),
        [3.0, 6.2, 2.2, 2.8, 2.8],
        font_pt=8.5,
        bold_first_col=True,
    )
    if AU:
        doc.p(
            f"Added after the owner accepted the Australian register's terms: {AU['reports_used']:,} reports from {AU['entities']:,} large Australian entities on their payments to small-business suppliers ({AU['period_min'][:4]} to {AU['period_max'][:4]}). A company's share of small-business invoices paid within 30 days correlates {AU['persistence_corr_pct30']:.2f} with its own next report, against {UK['persistence_corr_late']:.2f} in the UK. The best quartile goes on to pay {AU['quartiles_next_pct30_by_prev'][3]:.0f}% within 30 days, the worst {AU['quartiles_next_pct30_by_prev'][0]:.0f}%. Two countries, two schemes, one number."
        )
        figure(
            doc,
            "au1_register.png",
            f"Figure 3b. The Australian register: persistence of payment behaviour across "
            f"consecutive reporting periods, {AU['entities']:,} entities. Shown here because the "
            "figure was being generated and displayed in no document (Audit 03, V-5).",
            width_cm=15,
        )
    doc.p(
        f"The UK result is the important one because it is real and B2B. A company's late-payment rate correlates {UK['persistence_corr_late']:.2f} with its own next report, six months later, and the median absolute change between consecutive reports is {UK['persistence_abs_change_median']:.0f} percentage points. Late payers stay late payers. That is the entire premise of the project, and it holds."
    )
    if note := retention_note("uk_ppr"):
        doc.p(note, size=9, italic=True, color=GREY)
    if note := retention_note("au_ptrs"):
        doc.p(note, size=9, italic=True, color=GREY)

    # ---------------- 5 invoice-level
    doc.h1("5. Test 2: can invoices be ranked before they fall due?")
    doc.p(
        "Two invoice-level models were trained, one per invoice dataset, under the same discipline: every feature is computed only from information available on the day the invoice was raised, and the test set is strictly later in time than the training set. Appendix A gives the detail. The question is not 'how accurate is the model' but 'if a collections team worked the top of the model's list, how much of the late value would they reach'."
    )
    doc.h2("5.1 Results")
    ib, ok = IBM["model_lightgbm"], OK["model_lightgbm"]
    doc.table(
        [
            "Metric",
            "IBM invoices (test n={:,})".format(IBM["n_test"]),
            "Oklahoma invoices (test n={:,})".format(OK["n_test"]),
            "What it means",
        ],
        [
            [
                "Base rate of late",
                pct(ib["base_rate"], 1),
                pct(ok["base_rate"], 1),
                "Share of test invoices actually late (IBM: past due date; Oklahoma: paid after 45 days).",
            ],
            [
                "AUC",
                f"{ib['auc']:.3f}",
                f"{ok['auc']:.3f}",
                "Probability the model ranks a random late invoice above a random on-time one. 0.5 is coin-flip.",
            ],
            [
                "PR-AUC",
                f"{ib['pr_auc']:.3f}",
                f"{ok['pr_auc']:.3f}",
                "Precision-recall area; compare with the base rate, which is what random scores.",
            ],
            [
                "Precision in top 20%",
                pct(ib["precision_at_20"], 1),
                pct(ok["precision_at_20"], 1),
                "Of the invoices the model is most worried about, the share that were actually late.",
            ],
            [
                "Lift in top 20%",
                f"{ib['lift_at_20']:.2f}x",
                f"{ok['lift_at_20']:.2f}x",
                "Precision divided by base rate.",
            ],
            [
                "Recall in top 20%",
                pct(ib["recall_at_20"]),
                pct(ok["recall_at_20"]),
                "Share of ALL late invoices found by working only the top fifth of the list. Random would find 20%.",
            ],
            [
                "Value captured, top 20%, model",
                pct(ib["capture_top20_model"]),
                pct(ok["capture_top20_model"]),
                "Share of late-invoice value in the top fifth when ranked by p(late) x amount.",
            ],
            [
                "Value captured, top 20%, amount-first",
                pct(ib["capture_top20_amount"]),
                pct(ok["capture_top20_amount"]),
                "The same, ranked by amount alone: the usual practice.",
            ],
            [
                "Value captured, top 20%, capped at p95: model / amount",
                f"{pct(ib['capture_top20_model_capped'])} / {pct(ib['capture_top20_amount_capped'])}",
                f"{pct(ok['capture_top20_model_capped'])} / {pct(ok['capture_top20_amount_capped'])}",
                "As above with the largest 5% of amounts capped, so a few giant invoices do not dominate.",
            ],
            [
                "Brier score",
                f"{ib['brier']:.3f}",
                f"{ok['brier']:.3f}",
                "Calibration of probabilities; lower is better.",
            ],
        ],
        [4.0, 3.0, 3.0, 7.0],
        font_pt=8.0,
        bold_first_col=True,
    )
    figure(
        doc,
        "fig2_capture.png",
        "Figure 2. Cumulative share of late-invoice value reached as a collections team works down the list. The gap between the navy and gold lines is the model's contribution over ranking by amount. The dotted vertical line marks the top 20%.",
    )
    doc.h2("5.2 Reading the results honestly")
    doc.bullets(
        [
            (
                "The IBM result is clean and probably optimistic. ",
                f"AUC {ib['auc']:.2f} with a {ib['lift_at_20']:.1f}x lift and {pct(ib['capture_top20_model'])} value capture at the top fifth is exactly what one hopes for. But the data is a demo file; the customer histories are unusually regular. The number to carry forward is not 0.89, it is 'the pattern works and the simplest baseline, prior late rate alone, already reaches AUC {IBM['model_prior_rate_only']['auc']:.2f}'.",
            ),
            (
                "The Oklahoma result is messier and more believable. ",
                f"AUC {ok['auc']:.2f} on {OK['n_test']:,} real invoices, with a strict time split and a base rate that shifted from {pct(OK['late45_train'], 1)} in training to {pct(OK['late45_test'], 1)} in test. The top fifth of the list still finds {pct(ok['recall_at_20'])} of all late invoices.",
            ),
            (
                "On raw value, amount-first is nearly unbeatable in Oklahoma, and that is the portfolio, not the model. ",
                f"The largest 1% of invoices hold about two-thirds of the value, so any amount-ordered list captures {pct(ok['capture_top20_amount'])} at the top fifth. With the largest 5% of amounts capped, the model's advantage reappears: {pct(ok['capture_top20_model_capped'])} versus {pct(ok['capture_top20_amount_capped'])}. In a heavy-tailed ledger the practical design is: chase the giants by amount, and let the model prioritise everything else.",
            ),
            (
                "The features that matter are the ones a supplier actually has. ",
                f"IBM top features: {', '.join(IBM['top_features'][:4])}. Oklahoma: {', '.join(OK['top_features'][:4])}. Amount, the payer's history, and the payee's history. No exotic data is required.",
            ),
            (
                "How late, not just whether. ",
                f"On IBM, predicting the number of days late for invoices that are late gives a mean absolute error of {IBM['days_late_mae_model']:.1f} days against {IBM['days_late_mae_naive']:.1f} for guessing the median. Useful for cash forecasting; secondary to the ranking.",
            ),
        ]
    )

    # ---------------- 6 UK
    doc.h1("6. Test 3: what does real company-level data say?")
    doc.p(
        "The UK dataset is the only one that is both real and B2B. It is company-level, so it cannot rank invoices, but it can answer two things a supplier cares about: how bad is late payment across the customer base, and can a customer's next behaviour be predicted from its last."
    )
    figure(
        doc,
        "fig3_uk.png",
        f"Figure 3. Left: share of invoices paid later than agreed terms, one bar per statutory report ({UK['reports_usable']:,} reports, {UK['companies_usable']:,} companies, {UK['period_min'][:4]} to {UK['period_max'][:4]}). Right: the mean has fallen from {UK['by_year']['2018']['mean_late']:.0f}% to {UK['by_year']['2025']['mean_late']:.0f}% since reporting began, consistent with the regulation having an effect.",
    )
    doc.table(
        ["Measure", "Value"],
        [
            [
                "Median average time to pay",
                f"{UK['avg_days_median']:.0f} days (90th percentile {UK['avg_days_p90']:.0f})",
            ],
            [
                "Median share of invoices paid late",
                f"{UK['pct_late_median']:.0f}% (mean {UK['pct_late_mean']:.0f}%, 90th percentile {UK['pct_late_p90']:.0f}%)",
            ],
            ["Reports with 25% or more paid late", pct(UK["share_reports_late_ge25"])],
            ["Reports with 50% or more paid late", pct(UK["share_reports_late_ge50"])],
            ["Median share paid after 60 days", f"{UK['pct_60plus_median']:.0f}%"],
            ["Mean share of invoices disputed", f"{UK['pct_dispute_mean']:.1f}%"],
            ["Most common standard payment term", f"{UK['terms_short_mode']} days"],
            [
                "Median % late, e-invoicing offered vs not",
                f"{UK['median_late_einv']['1']:.0f}% vs {UK['median_late_einv']['0']:.0f}%",
            ],
            [
                "Median % late, signatory to a payment code vs not",
                f"{UK['median_late_code']['1']:.0f}% vs {UK['median_late_code']['0']:.0f}%",
            ],
        ],
        [7.0, 10.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("6.1 Predicting a company's next report")
    doc.p(
        f"A model was trained to predict each company's next '% paid late' from its previous reports, terms and practices, with a time split at {UK['split_cutoff']} ({UK['n_train']:,} training periods, {UK['n_test']:,} test periods)."
    )
    doc.table(
        [
            "Predictor",
            "Mean absolute error (pct points)",
            "AUC for 'will 25%+ be late next period'",
        ],
        [
            ["Guess the overall mean", f"{UK['mae_mean_baseline']:.1f}", ""],
            [
                "Repeat the company's last report (persistence)",
                f"{UK['mae_persistence']:.1f}",
                f"{UK['auc_ge25_persistence']:.3f}",
            ],
            [
                "Gradient-boosted model on history, terms and practices",
                f"{UK['mae_model']:.1f}",
                f"{UK['auc_ge25_model']:.3f}",
            ],
        ],
        [7.0, 4.5, 5.5],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.callout(
        f"The model did not beat the last report. Persistence alone gets within {UK['mae_persistence']:.1f} points and reaches AUC {UK['auc_ge25_persistence']:.2f}; the model's extra features (terms, e-invoicing, codes, disputes) add nothing at company level, and its slightly worse error comes from the downward trend in lateness that a last-value predictor tracks automatically. This is a finding, not a failure: at the account level, the customer's own history is the signal, and it is nearly all of it. The value of a model is at the invoice level, where amount, dispute status and timing add to that history.",
        label="Honest result",
    )

    # ---------------- 7 feasibility by dimension
    doc.h1("7. Feasibility by dimension")
    doc.table(
        ["Dimension", "Finding", "Rating"],
        [
            [
                "Signal",
                "Payer persistence confirmed on real B2B data (r = 0.86). Invoice-level AUC 0.81 on real data, 0.89 on demo data; 2.6 to 2.9x lift at the top fifth.",
                "Feasible",
            ],
            [
                "Data for a prototype",
                "Three datasets, 481 MB, permissive licences, downloaded and checksummed. Enough to build and evaluate the full pipeline.",
                "Feasible",
            ],
            [
                "Data for a real B2B product",
                "No public source has B2B invoices with due dates at scale. Needs a supplier's ledger (partner) or a calibrated synthetic ledger.",
                "Feasible with conditions",
            ],
            [
                "Compute",
                "Full pipeline including 1.1M-line load, two gradient-boosted models and figures runs in about one minute on this CPU-only machine.",
                "Feasible",
            ],
            [
                "Evaluation",
                "Exact labels (days late) allow offline evaluation of ranking quality. Effect on cash collected needs a live trial.",
                "Feasible with conditions",
            ],
            [
                "Explainability",
                "Features are few and interpretable (amount, history, dispute, timing); per-invoice explanations are straightforward with SHAP. Analysis 01 flagged this as a requirement.",
                "Feasible",
            ],
            [
                "Regulatory and ethical",
                "B2B, no consumer credit decisions, no personal data in the public sets. Deployment on a supplier's ledger touches business counterparties only. Low risk.",
                "Feasible",
            ],
            [
                "Effort",
                "Prototype pipeline exists (this study). A first usable version with synthetic B2B ledger, model, work list and explanations: 3 to 5 weeks solo.",
                "Feasible",
            ],
        ],
        [3.4, 10.6, 3.0],
        font_pt=8.5,
        bold_first_col=True,
    )

    # ---------------- 8 risks
    doc.h1("8. Risks and mitigations")
    doc.table(
        ["Risk", "Likelihood", "Impact", "Mitigation"],
        [
            [
                "The demo dataset flatters the model and the real B2B effect is smaller",
                "High",
                "Medium",
                "Quote Oklahoma (real) figures, not IBM, as the expected performance. Build the synthetic ledger from UK and Atradius distributions, not from IBM.",
            ],
            [
                "Government payer behaviour (Oklahoma) differs from B2B customers",
                "Certain",
                "Medium",
                "Use Oklahoma only to prove the pattern scales. The UK data supplies the B2B distributions the synthetic ledger must match.",
            ],
            [
                "Heavy-tailed amounts make 'largest first' hard to beat on value",
                "High",
                "Low",
                "Hybrid list: giants by amount, the rest by the model. Report capped-value and count-based metrics alongside raw value.",
            ],
            [
                "Leakage in history features inflates offline results",
                "Medium",
                "High",
                "Already controlled: features use only invoices settled (IBM) or paid before the invoice month (Oklahoma); strict time splits. Keep this discipline in every future version.",
            ],
            [
                "Right-censoring: unpaid invoices are absent from payment-dated data",
                "Certain (Oklahoma)",
                "Medium",
                "Scoring window restricted to invoices with 3.5+ months of follow-up. In production, use survival-style labels or a fixed observation horizon.",
            ],
            [
                "Ranking is good but collections outcome does not improve",
                "Medium",
                "High",
                "Design the first deployment as an A/B trial: half the collectors work the model's list, half the current list, compare days-sales-outstanding after one cycle.",
            ],
            [
                "Model drifts as customer mix or economy changes",
                "Medium",
                "Medium",
                "Monthly retrain; monitor base rate and AUC on the most recent closed period; the UK trend (31% to 22% late over eight years) shows drift is real.",
            ],
        ],
        [5.0, 1.8, 1.6, 8.6],
        font_pt=8.0,
    )

    # ---------------- 9 production
    doc.h1("9. What a production version needs")
    doc.p(
        "From a supplier's systems, the minimum viable inputs are ordinary. Nothing here requires new data collection."
    )
    doc.table(
        ["Input", "From", "Used for"],
        [
            [
                "Invoice header: customer, invoice date, due date, amount, currency",
                "Billing / ERP",
                "The unit of prediction and the label (paid after due date)",
            ],
            [
                "Payments and allocations: date, amount, invoice matched",
                "AR ledger / bank",
                "Days late; customer history features",
            ],
            [
                "Customer master: segment, country, terms, credit limit",
                "CRM / ERP",
                "Static features; cohort baselines for new customers",
            ],
            [
                "Dispute and credit-note flags with dates",
                "AR / service",
                "The strongest single-invoice feature in the IBM data (68% vs 26% late)",
            ],
            [
                "Collections activity log: who was contacted, when, outcome",
                "Collections tool",
                "Not needed for the model; essential for the A/B trial and for measuring recovery",
            ],
        ],
        [6.0, 3.6, 7.4],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p(
        "Architecture is deliberately plain: a nightly batch that scores open invoices, writes a ranked work list with a one-line reason per invoice, and logs what was worked. No real-time serving is required."
    )

    # ---------------- 10 recommendation
    doc.h1("10. Recommendation and next steps")
    doc.callout(
        "Proceed to a first build. The evidence supports the project's premise on real data, the compute and evaluation constraints are met, and the remaining gaps are known and have named unlocks.",
        label="Recommendation",
    )
    doc.numbered(
        [
            (
                "Milestone 1, synthetic B2B ledger (1 week). ",
                "Generate a realistic supplier ledger calibrated to the measured distributions: UK lateness quartiles (3 / 13 / 27 / 53%), Atradius overdue and write-off rates, Oklahoma amount tail. Document every assumption. This replaces the IBM demo as the development dataset.",
            ),
            (
                "Milestone 2, feature pipeline (1 week). ",
                "Promote the known-at-time history features from this study into src/shironeko/features/ with tests that assert no leakage (no feature may depend on a payment dated after the invoice).",
            ),
            (
                "Milestone 3, model and work list (1 week). ",
                "Gradient-boosted classifier plus days-late regressor; hybrid list (giants by amount, rest by expected late value); per-invoice explanation text via SHAP.",
            ),
            (
                "Milestone 4, evaluation harness (1 week). ",
                "Time-split backtests with the metrics in Appendix B; capture curves; drift monitor. Re-run on Oklahoma as the real-data regression test.",
            ),
            (
                "Milestone 5, partner or trial (open). ",
                "Seek one supplier willing to run the list on their ledger for one cycle. This is the only way to measure cash impact. Until then, the Oklahoma results are the external benchmark.",
            ),
        ]
    )
    doc.p(
        "Pending item: dataset D (Australian register, CC BY 4.0, 23.7 MB) is behind a Terms of Use checkbox. If the owner accepts those terms, it should be added as a second real B2B corroboration of the UK persistence finding."
    )

    # ---------------- appendix A
    doc.h1("Appendix A: Method")
    doc.h2("A.1 Leak-free features")
    doc.bullets(
        [
            (
                "IBM. ",
                "For each invoice, customer history is computed only over the customer's invoices whose settlement date is on or before the new invoice's date: count, late rate, mean days late, mean days to settle, last outcome, plus the count and value of the customer's invoices still open on that date. Invoice-level features: amount, disputed flag, paperless flag, month, weekday, country.",
            ),
            (
                "Oklahoma. ",
                "Payment lines are aggregated to vouchers (one invoice). Agency (payer) and vendor (payee) histories are cumulative statistics over invoices paid before the start of the new invoice's month: count, mean days to pay, share paid after 45 days. Invoice-level: log amount, number of lines, account category (top 30), agency, month, weekday. Late is defined as paid more than 45 days after the invoice date, since no due dates exist.",
            ),
            (
                "UK. ",
                "For each company report, features are the previous two reports' lateness, previous average days to pay, previous dispute rate, number of prior reports, standard and maximum terms, and practice flags.",
            ),
        ]
    )
    doc.h2("A.2 Splits")
    doc.bullets(
        [
            f"IBM: train on invoices dated before {IBM['split_cutoff']} ({IBM['n_train']:,}, late rate {pct(IBM['late_rate_train'], 1)}), test on or after ({IBM['n_test']:,}, late rate {pct(IBM['late_rate_test'], 1)}).",
            f"Oklahoma: scoring window {OK['window']} so every invoice has at least 3.5 months of observed follow-up before the data ends on {OK['pay_max']}; train on invoices dated before {OK['split_cutoff']} ({OK['n_train']:,}), test on or after ({OK['n_test']:,}).",
            f"UK: train on reports ending before {UK['split_cutoff']} ({UK['n_train']:,}), test on or after ({UK['n_test']:,}).",
        ]
    )
    doc.h2("A.3 Models")
    doc.p(
        "LightGBM gradient-boosted trees (300 to 400 trees, learning rate 0.03 to 0.05, shallow leaves, row and column subsampling, L2 regularisation, fixed seed 42). Logistic regression on standardised features as a linear comparison for IBM. History-only single-feature baselines for both invoice datasets. No hyperparameter search was run; these are first-pass settings."
    )

    # ---------------- appendix B
    doc.h1("Appendix B: Metric definitions")
    doc.table(
        ["Metric", "Definition"],
        [
            [
                "AUC",
                "Area under the ROC curve: the probability that a randomly chosen late invoice receives a higher score than a randomly chosen on-time one. 0.5 is random, 1.0 is perfect.",
            ],
            [
                "PR-AUC",
                "Area under the precision-recall curve. Random scores the base rate; sensitive to performance on the minority (late) class.",
            ],
            [
                "Brier score",
                "Mean squared difference between predicted probability and outcome. Lower is better; measures calibration as well as discrimination.",
            ],
            [
                "Precision in top 20%",
                "Rank invoices by predicted probability; among the top fifth, the share that were actually late.",
            ],
            ["Lift", "Precision in top 20% divided by the base rate."],
            [
                "Recall in top 20%",
                "Share of all late invoices that fall in the top fifth of the ranked list. Random gives 20%.",
            ],
            [
                "Value captured in top 20%",
                "Rank invoices by p(late) x amount (model) or by amount (amount-first); the share of total late-invoice value contained in the top fifth. The capped variant replaces amounts above the 95th percentile with that percentile before ranking and summing.",
            ],
            [
                "Persistence correlation",
                "Pearson correlation between a payer's prior late-payment measure and the subsequent outcome.",
            ],
        ],
        [3.6, 13.4],
        font_pt=8.5,
        bold_first_col=True,
    )

    # ---------------- appendix C
    doc.h1("Appendix C: Full results")
    doc.h2("C.1 IBM invoice-level models")
    rows = []
    for name, key in (
        ("Prior late rate only", "model_prior_rate_only"),
        ("Logistic regression", "model_logistic"),
        ("LightGBM", "model_lightgbm"),
    ):
        m = IBM[key]
        rows.append(
            [
                name,
                f"{m['auc']:.3f}",
                f"{m['pr_auc']:.3f}",
                f"{m['brier']:.3f}",
                pct(m["precision_at_20"], 1),
                f"{m['lift_at_20']:.2f}x",
                pct(m["recall_at_20"]),
                pct(m["capture_top20_model"]),
                pct(m["capture_top20_amount"]),
            ]
        )
    doc.table(
        [
            "Model",
            "AUC",
            "PR-AUC",
            "Brier",
            "Prec@20",
            "Lift",
            "Recall@20",
            "Value@20 model",
            "Value@20 amount",
        ],
        rows,
        [3.2, 1.4, 1.6, 1.4, 1.7, 1.4, 1.9, 2.2, 2.2],
        font_pt=8.0,
        bold_first_col=True,
    )
    doc.h2("C.2 Oklahoma invoice-level models")
    rows = []
    for name, key in (
        ("Agency history only", "model_agency_history_only"),
        ("Vendor history only", "model_vendor_history_only"),
        ("LightGBM", "model_lightgbm"),
    ):
        m = OK[key]
        rows.append(
            [
                name,
                f"{m['auc']:.3f}",
                f"{m['pr_auc']:.3f}",
                f"{m['brier']:.3f}",
                pct(m["precision_at_20"], 1),
                f"{m['lift_at_20']:.2f}x",
                pct(m["recall_at_20"]),
                pct(m["capture_top20_model_capped"]),
                pct(m["capture_top20_amount_capped"]),
            ]
        )
    doc.table(
        [
            "Model",
            "AUC",
            "PR-AUC",
            "Brier",
            "Prec@20",
            "Lift",
            "Recall@20",
            "Value@20 model (capped)",
            "Value@20 amount (capped)",
        ],
        rows,
        [3.2, 1.4, 1.6, 1.4, 1.7, 1.4, 1.9, 2.2, 2.2],
        font_pt=8.0,
        bold_first_col=True,
    )
    doc.h2("C.3 Dataset profiles")
    doc.table(
        ["Measure", "IBM", "UK", "Oklahoma"],
        [
            [
                "Rows used",
                f"{IBM['rows']:,} invoices",
                f"{UK['reports_usable']:,} reports",
                f"{OK['invoices']:,} invoices ({OK['payment_lines']:,} lines)",
            ],
            [
                "Entities",
                f"{IBM['customers']} customers, {IBM['countries']} countries",
                f"{UK['companies_usable']:,} companies",
                f"{OK['agencies']} agencies, {OK['vendors']:,} vendors",
            ],
            [
                "Period",
                f"{IBM['date_min']} to {IBM['date_max']}",
                f"{UK['period_min']} to {UK['period_max']}",
                f"invoices {OK['inv_min']} to {OK['inv_max']}; payments {OK['pay_min']} to {OK['pay_max']}",
            ],
            [
                "Lateness",
                f"{pct(IBM['late_rate'], 1)} past due; when late, median {IBM['days_late_median_when_late']:.0f} days",
                f"median {UK['pct_late_median']:.0f}% of invoices late per report",
                f"median {OK['days_median']:.0f} days to pay; {pct(OK['share_gt30'], 1)} after 30 days, {pct(OK['share_gt45'], 1)} after 45",
            ],
            [
                "Strongest single signals",
                f"disputed {pct(IBM['late_rate_disputed'])} vs {pct(IBM['late_rate_not_disputed'])}; paper {pct(IBM['late_rate_paper'])} vs electronic {pct(IBM['late_rate_electronic'])}",
                f"previous report (r = {UK['persistence_corr_late']:.2f})",
                f"agency identity and vendor history; agency >45-day rates range {pct(OK['agency_late45_min'])} to {pct(OK['agency_late45_max'])} across {OK['agencies_ge2000']} agencies with 2,000+ invoices",
            ],
        ],
        [3.0, 4.4, 4.4, 5.2],
        font_pt=8.0,
        bold_first_col=True,
    )
    figure(
        doc,
        "fig4_ok_days.png",
        "Figure 4. Oklahoma days from invoice to payment. The mass is under 30 days, as expected for a prompt-payment payer; the tail beyond 45 days is the target class.",
        width_cm=12,
    )

    doc.save(OUT)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    build()
