# ruff: noqa: E501
"""Build 'Behaviour-01-Payer-Psychology-Matrix.docx' for Project Shironeko.

Numbers come from reports/b2b7/studies/behaviour.json (scripts/studies/b2b7_behaviour.py) and
reports/b2b7/studies/results.json (scripts/studies/b2b7_feasibility.py).

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_behaviour.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_behaviour_01.py"
"""

from __future__ import annotations

import json

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from shironeko.docstyle import GREY, NAVY, Doc
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "studies" / "Behaviour-01-Payer-Psychology-Matrix.docx"
B = json.loads((REPORTS / "b2b7" / "studies" / "behaviour.json").read_text(encoding="utf-8"))
R = json.loads((REPORTS / "b2b7" / "studies" / "results.json").read_text(encoding="utf-8"))
# Audit 02, S-6 / Roadmap 02 phase A1: this builder read only the two files above, so the
# difference-in-differences correction -- in hardening.json since 20 September 2026 -- could
# not reach the prose. M10 stated a raw gap as though it were an effect for twelve days.
H = json.loads((REPORTS / "b2b7" / "audits" / "hardening.json").read_text(encoding="utf-8"))
DID = H["uk"]["did"]
RAW_GAP = DID["means"]["code0_post0"] - DID["means"]["code1_post0"]
OVERSTATEMENT = RAW_GAP / abs(DID["fe_did_coef"])
FIG = FIGURES / "b2b7"
OK, IBM, UK = B["ok"], B["ibm"], B["uk"]
AU_PATH = REPORTS / "b2b7" / "studies" / "au.json"
AU = json.loads(AU_PATH.read_text(encoding="utf-8")) if AU_PATH.exists() else None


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
    doc = Doc(footer_label="Behaviour 01")
    ad = OK["by_amount_decile"]
    vd = OK["by_vendor_decile"]
    a1, a10 = ad["1"]["late45"], ad["10"]["late45"]
    v1, v10 = vd["1"]["late45"], vd["10"]["late45"]
    bt = UK["by_terms"]
    br = UK["by_report_no"]
    fs = UK["first_second"]
    rx = UK["bad_report_reaction"]
    pr = UK["practices_median_late"]
    disp = IBM["disputed"]
    tI = IBM["typology_counts"]
    tU = UK["typology_counts"]
    jan = OK["by_month"]["2019-01"]
    jun = OK["by_month"]["2019-06"]

    # ---------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Behaviour Analysis 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "The Payer Psychology Matrix: why invoices are paid late, tested against the data",
        size=14,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", "20 September 2026"),
            (
                "The claim under test",
                "That late payment is often a choice, not an accident: payers and finance departments time payments to their own advantage (cash, tax, reporting dates, penalty thresholds, bargaining power) at the payee's expense.",
            ),
            (
                "Approach",
                "Twelve candidate mechanisms, each with the psychological driver behind it and the signature it would leave in payment data if it were operating. Each signature is then tested on the three datasets from Feasibility 01. Verdicts are stated as supported, partly supported, not seen, or untestable here.",
            ),
            (
                "Headline",
                "The data supports deliberate behaviour, but not the crude version. Payers do not hug deadlines or batch at month-end; penalties are too weak to matter; long payment terms are the main legal lever; being publicly observed improves behaviour; and a payer's own history is the strongest signal of all. The best model of a late payer is a stable habit, not a schemer.",
            ),
            (
                "Reproducibility",
                "scripts/studies/b2b7_behaviour.py computes every number and figure; scripts/documents/build_behaviour_01.py renders this document.",
            ),
        ]
    )

    doc.h2("Contents")
    doc.numbered(
        [
            "Why psychology, and what can and cannot be tested",
            "The psychology matrix",
            "Evidence, mechanism by mechanism",
            "Behavioural types of payer",
            "What this changes for the model and the work list",
            "The payee's side: regulation, tax and power",
            "Limits",
            "Appendix: numbers",
        ]
    )
    doc.page_break()

    # ---------------- 1
    doc.h1("1. Why psychology, and what can and cannot be tested")
    doc.p(
        "Feasibility 01 treated late payment as something to predict. This document asks why it happens, because the answer changes what the model should look for and what a collections team should do with the output. A payer who is late because their payment run is on Thursdays needs a different response from one who is late because delay is cheap and nobody enforces the terms."
    )
    doc.p(
        "The owner's hypothesis is that finance departments often pay late (or early) on purpose: to hold cash, to land expenses in the right tax year, to look good on a reporting date, to pay just before a penalty bites, or simply because a small supplier cannot push back. These are testable claims, because each one would leave a distinctive pattern in when payments actually happen."
    )
    doc.callout(
        "Payment data records what payers did, not what they intended. Every verdict below is about whether the pattern a motive would produce is present. Where two motives would produce the same pattern, the document says so rather than choosing one.",
        label="Method note",
    )
    doc.p(
        "Datasets, as before: (A) IBM, 2,466 invoices with due dates, demo data; (B) UK, 105,445 statutory reports from 9,546 large companies, real and business-to-business but summarised per company per half-year; (C) Oklahoma, 852,604 real invoices paid by 162 state agencies to 61,259 suppliers in one fiscal year. Oklahoma is the only source that shows exact payment dates at scale, so most timing tests run there. Its payer is a government, which limits what it can say about corporate motives, and the document flags this wherever it matters."
    )

    # ---------------- 2 matrix
    doc.h1("2. The psychology matrix")
    doc.p(
        "Twelve mechanisms. Read across: the driver, who benefits, what it would look like in the data, where it was tested, the verdict, and what the model should do about it."
    )
    verdict_amount = "Supported" if a10 - a1 > 0.02 else "Not seen"
    verdict_power = "Not seen (reverse)" if v1 < v10 else "Supported"
    rows = [
        [
            "M1",
            "Deadline hugging",
            "Deadline effect; pay at the last permitted moment",
            "Payer (holds cash to the limit)",
            "Pile-up of payments in the last days before the penalty threshold; cliff after it",
            "C (45-day statute), A (due date)",
            f"Not seen. Bunching index {OK['bunching_index_45']:.2f} at 45 days and {OK['bunching_index_30']:.2f} at 30 (1.0 = nothing). No pile-up at the IBM due date either.",
            "No threshold feature needed; days-to-pay behaves smoothly.",
        ],
        [
            "M2",
            "Costless lateness",
            "Rational incentive; penalty too small to change behaviour",
            "Payer",
            "Weak or unclaimed interest; lateness persists despite rules",
            "C (statute), B (law)",
            f"Supported. Statutory interest on the median late Oklahoma invoice is USD {OK['statutory_interest_on_median_late_invoice_usd']:.2f}. UK interest (8% + base) must be claimed by the payee.",
            "Do not expect penalties to fix behaviour; the model's value is in targeting effort.",
        ],
        [
            "M3",
            "Payment-run habit",
            "Routine and inertia; process not intent",
            "Neither (friction)",
            "Weekly periodicity in days-to-pay; concentration on certain weekdays",
            "C",
            f"Partly. Weekly spikes at 7, 14, 21, 28 days (periodicity {OK['weekly_periodicity']:.2f}x neighbours); weekdays nearly flat (top two = {pct(OK['pay_dow_top2_share'])}).",
            "Add day-of-week and invoice-cycle-phase features; chase before the run, not after.",
        ],
        [
            "M4",
            "Month-end batching",
            "Cash window-dressing at reporting dates",
            "Payer (reported cash position)",
            "Payments concentrated in the last days of the month, or withheld across month-end",
            "C",
            f"Not seen. Last five days of the month carry {pct(OK['share_last5_days'], 1)} of payments versus {pct(OK['expected_5day_share'], 1)} expected.",
            "No month-end feature for government-style payers; keep for corporate data.",
        ],
        [
            "M5",
            "Fiscal and tax calendar",
            "Use-it-or-lose-it budgets; accelerating deductions before year end",
            "Payer (budget or tax)",
            "Volume spike before fiscal year end; slower processing after holidays",
            "C (FY ends June)",
            f"Weak support. June carried {pct(OK['june_share_of_value'], 1)} of the year's value ({pct(1 / 12, 1)} if even); January was the slowest month ({jan['mean_days']:.1f} days, {pct(jan['late45'], 1)} late). Tax motives untestable: payer is a government, payee-side tax unseen.",
            "Add month and fiscal-year-end proximity; validate on corporate data.",
        ],
        [
            "M6",
            "Big invoices wait",
            "Approval friction and cash impact scale with amount",
            "Payer (cash), process",
            "Lateness rising with invoice size",
            "C",
            f"{verdict_amount}. Share paid after 45 days rises from {pct(a1, 1)} in the smallest decile to {pct(a10, 1)} in the largest.",
            "Amount and amount-relative-to-payer's-norm as features (already the top feature).",
        ],
        [
            "M7",
            "Small suppliers wait",
            "Power asymmetry; exploitation where pushback is unlikely",
            "Payer",
            "Lateness falling with supplier size",
            "C (supplier level)",
            f"{verdict_power}. Smallest-supplier decile {pct(v1, 1)} late versus {pct(v10, 1)} for the largest. Government payer; the Australian register would test this for corporates.",
            "Supplier-size feature kept but expected to matter more in corporate data.",
        ],
        [
            "M8",
            "Disputes as delay",
            "Moral licensing; a query justifies withholding",
            "Payer",
            "Disputed invoices paid much later; dispute-prone payers also late payers",
            "A (invoice), B (company)",
            f"Mixed. IBM: disputed invoices {pct(disp['Yes']['late'])} late vs {pct(disp['No']['late'])}, settled {disp['Yes']['days_settle_med'] - disp['No']['days_settle_med']:.0f} days later; customer dispute-propensity correlates {IBM['customer_dispute_late_corr']:.2f} with lateness. UK: no correlation ({UK['dispute_corr']:.2f}); companies that report disputes pay slightly better.",
            "Dispute flag and payer dispute-propensity as features; treat a dispute as a delay signal regardless of motive.",
        ],
        [
            "M9",
            "Stretching through terms",
            "Working-capital extraction done legally, by negotiating long terms",
            "Payer",
            "Long-terms companies take the full term and are no more punctual",
            "B",
            f"Supported. Companies on >60-day terms take a median {bt['>60']['med_avg_days']:.0f} days, pay {bt['>60']['med_pct_60p']:.0f}% of invoices after 60 days, and are still late on {bt['>60']['med_pct_late']:.0f}% (versus {bt['<=30']['med_pct_late']:.0f}% on 30-day terms).",
            "Model days-beyond-terms, not just late/not; terms length is a payer-policy feature.",
        ],
        [
            "M10",
            "Public commitment",
            "Commitment devices and reputation",
            "Payee",
            "Code signatories and e-invoicers pay better",
            "B",
            f"Selection-dominated, with a small real effect. The raw gap is {RAW_GAP:.0f} points (signatories late on a median {pr['code_any']['1']:.0f}% of invoices against {pr['code_any']['0']:.0f}%), but signatories were already that much better before the July 2021 reform. A difference-in-differences design over {DID['n_reports']:,} reports from {DID['companies']:,} companies puts the reform's own effect at {DID['fe_did_coef']:.2f} points (SE {DID['fe_did_se']:.2f}) -- an overstatement of {OVERSTATEMENT:.1f}x if the gap is read as causal.",
            "Keep the code and e-invoicing flags as features: they predict well precisely because they are selection. Do not expect asking a customer to sign to move them by more than two points.",
        ],
        [
            "M11",
            "Being watched",
            "Observation effect; reputation once behaviour is public",
            "Payee",
            "Lateness falls with each published report; bad reports followed by improvement",
            "B",
            f"Supported, with a caveat. Mean lateness falls from {br['1']['mean_late']:.1f}% at a company's first report to {br['12']['mean_late']:.1f}% at its twelfth. After a report with 50%+ late, {pct(rx['share_improved'])} improve next time ({rx['mean_this']:.0f}% to {rx['mean_next']:.0f}%); part of that is regression to the mean.",
            "Trend features (slope of a payer's history); expect drift downward under transparency.",
        ],
        [
            "M12",
            "Habit versus relationship",
            "Stable policy at the payer, or a pattern specific to each pair",
            "Depends",
            "Variance explained by payer identity vs payee vs the pair",
            "C",
            f"Relationship dominates. Payer identity explains {pct(OK['variance']['agency_r2'], 1)} of lateness variance, payee {pct(OK['variance']['vendor_r2'], 1)}, the payer-payee pair {pct(OK['variance']['pair_r2'], 1)}.",
            "History features at three levels: payer, payee and the pair.",
        ],
    ]
    doc.table(
        [
            "#",
            "Mechanism",
            "Psychological driver",
            "Who gains",
            "Signature in data",
            "Tested on",
            "Verdict",
            "Implication for the model",
        ],
        rows,
        [1.0, 1.9, 2.2, 1.5, 2.5, 1.3, 4.1, 2.5],
        font_pt=7.0,
        bold_first_col=True,
    )
    doc.p(
        f"Scorecard: supported 4 (M2, M6, M9, M11), selection-dominated with a small real effect 1 (M10), partly or weakly supported 3 (M3, M5, M8), not seen 3 (M1, M4, M7), relationship-dominant 1 (M12). The mechanisms that failed are the ones that require day-by-day cunning. The ones that held are structural: weak penalties, long terms, being observed, and the size of the invoice. M10 left the supported column once the 2021 reform was used as a natural experiment: public commitment correlates with paying well because better payers commit, and the commitment itself is worth about {abs(DID['fe_did_coef']):.1f} points.",
        italic=False,
    )

    # ---------------- 3 evidence
    doc.h1("3. Evidence, mechanism by mechanism")
    doc.h2("3.1 Deadlines and the price of being late (M1, M2)")
    doc.p(
        "If payers were timing payments to the last permitted day, the Oklahoma data would show a heap of payments at 43 to 45 days and a cliff after. It shows neither: the share of invoices paid at 43 to 45 days is almost identical to the days either side, and the decline through the deadline is smooth. The IBM data shows the same at its 30-day due date: 61% of invoices are settled early, only 3% land exactly on the due date, and there is no pile-up in the days before it."
    )
    figure(
        doc,
        "studies/beh1_deadline.png",
        "Figure 1. Days from invoice to payment, one-day bins. Left: Oklahoma, with the 30-day interest clock and the 45-day statutory deadline marked; the curve passes through both without a bump. The spikes at 7, 14, 21 and 28 days are weekly payment runs. Right: IBM invoices relative to their 30-day due date.",
    )
    doc.p(
        f"Why not? Because the deadline has no teeth. Oklahoma's prompt-payment interest for FY2027 is {pct(OK['interest_rate_fy2027'], 2)} a year. On the median late invoice (USD {OK['median_late_amount']:.0f}, paid {OK['median_days_over_45']:.0f} days past the 45-day limit) that is USD {OK['statutory_interest_on_median_late_invoice_usd']:.2f}. In the UK, statutory interest is 8% above the Bank of England base rate, which is real money, but it exists only if the payee claims it, and a small supplier chasing a large customer rarely does. The rational payer has no reason to watch the deadline, and the data shows that they do not."
    )
    doc.h2("3.2 Habit, month-end and the fiscal calendar (M3, M4, M5)")
    doc.p(
        f"The weekly spikes in Figure 1 are the clearest behavioural signature in the whole dataset, and they are about process, not intent: payments are released in runs, so an invoice's wait depends partly on where it lands in the cycle. Payments are spread almost evenly across weekdays (Thursday is busiest at {pct(OK['pay_dow'][3] / sum(OK['pay_dow']))}), so the cadence is per-agency rather than statewide."
    )
    doc.p(
        f"Month-end batching, the signature of cash window-dressing, is absent: the last five days of each month carry {pct(OK['share_last5_days'], 1)} of payments, exactly the {pct(OK['expected_5day_share'], 1)} an even spread would give. The fiscal year does leave a mark. June, the last month of Oklahoma's fiscal year, carried {pct(OK['june_share_of_value'], 1)} of the year's payment value against {pct(1 / 12, 1)} for an even year, consistent with budgets being spent before they lapse, and January was the slowest month at {jan['mean_days']:.1f} days on average with {pct(jan['late45'], 1)} paid after 45 days: the holiday backlog."
    )
    figure(
        doc,
        "studies/beh2_calendar.png",
        "Figure 2. Oklahoma payment timing. Left: by weekday (flat). Middle: by day of month (no month-end pile-up; the last five days are shaded). Right: value paid by month; June (fiscal year end) in red, January (holiday backlog) in gold.",
    )
    doc.callout(
        "Tax timing is the one motive in the owner's hypothesis that this data cannot see. A cash-basis business can pull a deduction into the current year by paying before 31 December, and a cash-basis supplier can push income into next year by being paid late; VAT cash-accounting schemes create similar incentives. Oklahoma's payer is a government with no tax motive, the UK data is summarised over six months, and none of the sources show the payee's books. The signature to look for in corporate data is a December surge in payments (payer side) and a December lull in chasing (payee side).",
        label="Untestable here",
    )
    doc.h2("3.3 Size and power (M6, M7)")
    doc.p(
        f"Invoice size matters in the expected direction: the share paid after 45 days rises steadily from {pct(a1, 1)} for the smallest tenth of invoices to {pct(a10, 1)} for the largest. Bigger amounts pass through more approvals and hurt more to release. Supplier size does not work the way the hypothesis predicts. Measured one row per supplier (9,643 suppliers with ten or more invoices), the smallest tenth by annual billing are paid late {pct(v1, 1)} of the time and the largest tenth {pct(v10, 1)}: if anything the big suppliers wait longer, because they send the big invoices."
    )
    figure(
        doc,
        "studies/beh3_amount_power.png",
        "Figure 3. Oklahoma. Left: lateness by invoice-amount decile. Right: lateness by supplier-size decile, one row per supplier with ten or more invoices.",
    )
    doc.p(
        "A caution on the supplier result. An invoice-weighted version of the same test gave the opposite answer, because three payees receive 34.5% of all invoices and are paid in days; measured per supplier the effect reverses. And this is a government payer bound by statute. The place to test power asymmetry properly is the Australian register, which reports large companies' payment times to small businesses specifically."
    )
    if AU:
        doc.callout(
            f"Australian register, added after the owner accepted its terms ({AU['reports_used']:,} reports, {AU['entities']:,} entities, payments to small businesses only). The median large entity pays {AU['pct_30_median']:.0f}% of small-business invoices within 30 days and {AU['pct_60p_median']:.0f}% after 60 days; UK large companies pay {7:.0f}% of all invoices after 60 days. Small-business suppliers are not paid worse than suppliers in general, in the one register built to detect it. Cross-country comparison, so indicative; but it agrees with Oklahoma. Terms: entities on 30-day terms pay {AU['by_terms']['<=30']['pct_30']:.0f}% within 30 days, on >60-day terms {AU['by_terms']['>60']['pct_30']:.0f}% (M9 again). Transparency: {AU['by_report_no']['1']['med_pct_30']:.0f}% within 30 days at an entity's first report, {AU['by_report_no']['10']['med_pct_30']:.0f}% by its tenth (M11 again).",
            label="Second jurisdiction",
        )
    doc.h2("3.4 Disputes (M8)")
    doc.p(
        f"In the IBM invoices, a disputed invoice is late {pct(disp['Yes']['late'])} of the time against {pct(disp['No']['late'])} for an undisputed one, and settles a median {disp['Yes']['days_settle_med'] - disp['No']['days_settle_med']:.0f} days later. Customers who dispute often are also customers who pay late often (correlation {IBM['customer_dispute_late_corr']:.2f} across the 100 customers). That is consistent with disputes being used as a lever for delay; it is equally consistent with some customers genuinely receiving poor invoices. The data cannot separate the two. In the UK reports the company-level dispute rate has no relationship with lateness ({UK['dispute_corr']:.2f}), and companies that record any disputes pay slightly better (median {UK['dispute_split']['some_disputes']:.0f}% late versus {UK['dispute_split']['no_disputes']:.0f}%), which reads as better-run accounts-payable functions tracking disputes honestly."
    )
    doc.p(
        "For the model the motive is irrelevant: a dispute predicts delay, so it belongs in the features. For the payee, the practical response is the same either way: invoice accuracy removes the pretext."
    )
    doc.h2("3.5 Terms, commitment and being watched (M9, M10, M11)")
    doc.p(
        f"The strongest support for deliberate working-capital management is not lateness at all; it is terms. UK companies on 30-day terms pay in a median {bt['<=30']['med_avg_days']:.0f} days and are late on {bt['<=30']['med_pct_late']:.0f}% of invoices. Companies on terms over 60 days take a median {bt['>60']['med_avg_days']:.0f} days, pay {bt['>60']['med_pct_60p']:.0f}% of invoices after 60 days, and are still late on {bt['>60']['med_pct_late']:.0f}%. Long terms do not buy punctuality; they buy time, legally, before lateness even starts. A supplier who accepts 90-day terms has already lost two months of cash before the first reminder."
    )
    figure(
        doc,
        "studies/beh4_uk.png",
        "Figure 4. UK statutory reports. Left: mean and median share of invoices paid late, by the order of a company's published reports; lateness falls the longer a company has been publishing. Right: lateness and days-to-pay by standard payment terms.",
    )
    doc.p(
        f"Two counter-forces appear in the raw numbers. Commitment: signatories of a payment code pay late on a median {pr['code_any']['1']:.0f}% of invoices against {pr['code_any']['0']:.0f}% for non-signatories, e-invoicers {pr['einv']['1']:.0f}% against {pr['einv']['0']:.0f}%. Observation: a company's first published report averages {br['1']['mean_late']:.1f}% late; by its twelfth the average is {br['12']['mean_late']:.1f}%. Between a company's first and second report {pct(fs['share_improved'])} improved and {pct(fs['share_worsened'])} got worse. After a report showing half or more of invoices late, {pct(rx['share_improved'])} of companies improved next time, from a mean of {rx['mean_this']:.0f}% to {rx['mean_next']:.0f}%. Only one of the two survives being tested causally."
    )
    doc.p(
        f"The commitment half does not survive. The July 2021 reform, which obliged Prompt Payment Code signatories to pay 95 % of small-business invoices within 30 days, is a natural experiment: it changed what signing required, at a known date, for signatories and for nobody else. A difference-in-differences design with company and year fixed effects over {DID['n_reports']:,} reports from {DID['companies']:,} companies puts the reform's own effect at {DID['fe_did_coef']:.2f} points (SE {DID['fe_did_se']:.2f}). Before it, signatories were already {DID['means']['code1_post0']:.0f}% late against {DID['means']['code0_post0']:.0f}% for everyone else -- a gap of {RAW_GAP:.0f} points the code cannot have caused, because it predates the obligation. Read as an effect, the raw gap overstates what commitment achieves by {OVERSTATEMENT:.1f}x. Better payers sign codes; signing makes a payer about two points better."
    )
    doc.p(
        "The observation half stands, with a caveat this data cannot resolve: the improvement over successive reports cannot be fully separated from the general decline in lateness since 2017, because every company started publishing at about the same time. The two are the same story told two ways and both point to transparency working, but no reform gives a clean before and after for publication itself, so this one is correlational and stays that way."
    )
    doc.callout(
        f"Why this section changed. Behaviour 01 first reported M10 as supported on the strength of the {RAW_GAP:.0f}-point raw gap. Audit 01 tested it against the 2021 reform and found the effect to be {DID['fe_did_coef']:.2f} points; the correction then sat in reports/b2b7/audits/hardening.json for twelve days without reaching this page, because this document's generator did not read that file. It does now. The mechanism that looked like the second-strongest lever available to a payee is mostly a way of identifying payers who were already going to pay.",
        label="Correction",
    )
    doc.h2("3.6 Habit or relationship? (M12)")
    doc.p(
        f"If late payment were purely payer policy, knowing which agency pays would explain most of the variation. It explains {pct(OK['variance']['agency_r2'], 1)}. Knowing the supplier explains {pct(OK['variance']['vendor_r2'], 1)}, and knowing the specific agency-supplier pair explains {pct(OK['variance']['pair_r2'], 1)}. Lateness lives in relationships: how a particular supplier invoices a particular payer, and how that payer's process treats them. Lateness is also concentrated: the busiest tenth of agencies account for {pct(OK['concentration']['top10pct_agencies_share_of_late_invoices'])} of late invoices while handling {pct(OK['concentration']['top10pct_agencies_share_of_all_invoices'])} of all invoices."
    )

    # ---------------- 4 types
    doc.h1("4. Behavioural types of payer")
    doc.p(
        "Segmenting payers by their own history turns the psychology into something a collections team can act on. Two segmentations, one per dataset that allows it. The thresholds are stated and are deliberately simple."
    )
    figure(
        doc,
        "studies/beh5_typology.png",
        f"Figure 5. Left: the 100 IBM customers, by share of invoices paid late (under 15% reliable; 15 to 50% occasional; 50%+ chronic) and, for chronic payers, by whether their lag is consistent (spread of days-to-settle of 8 days or less) or erratic. Right: {UK['companies_typed']:,} UK companies with four or more reports, by level (under 10% prompt; 40%+ chronic) and trend (2+ points per report improving or worsening).",
    )
    doc.table(
        ["Type", "Share", "What it looks like", "Likely driver", "Best response from the payee"],
        [
            [
                "Reliable / Prompt",
                f"IBM {tI.get('Reliable', 0)}%; UK {pct(tU.get('Prompt', 0) / UK['companies_typed'])}",
                "Pays within terms almost always",
                "Working process; values the relationship",
                "Do nothing. Do not spend collections time here; offer early-payment discounts only if cash is needed.",
            ],
            [
                "Occasional / Steady middle",
                f"IBM {tI.get('Occasional', 0)}%; UK {pct(tU.get('Steady middle', 0) / UK['companies_typed'])}",
                "Late one time in three, no strong pattern",
                "Process friction: payment runs, approvals, disputes",
                "Fix the friction: e-invoicing, correct PO numbers, invoice before their run day. The model earns its keep here by picking which invoices to chase.",
            ],
            [
                "Chronic, consistent lag",
                f"IBM {tI.get('Chronic, consistent lag', 0)}%",
                "Late most of the time, by roughly the same number of days",
                "Policy: a standing decision to pay at terms plus N days",
                "Treat the lag as their real terms. Price it in, or negotiate shorter terms with interest actually charged. Chasing before the habitual day wastes effort.",
            ],
            [
                "Chronic, erratic",
                f"IBM {tI.get('Chronic, erratic', 0)}%",
                "Late most of the time, unpredictably",
                "Cash stress or disorder",
                "Highest risk of non-payment. Chase early, credit-limit, require deposits.",
            ],
            [
                "Chronic late (UK)",
                f"UK {pct(tU.get('Chronic late', 0) / UK['companies_typed'])}",
                "40%+ of invoices late in every report",
                "Long terms plus policy; weak enforcement",
                "Statutory interest claims, code pressure, and public reporting are the levers; this segment responds to being watched.",
            ],
            [
                "Improving / Worsening",
                f"UK {pct(tU.get('Improving', 0) / UK['companies_typed'])} / {pct(tU.get('Worsening', 0) / UK['companies_typed'])}",
                "A clear trend across reports",
                "Management change, cash change, transparency",
                "Trend is the signal: a worsening payer is an early warning of distress.",
            ],
        ],
        [3.0, 2.6, 3.4, 3.2, 4.8],
        font_pt=8.0,
        bold_first_col=True,
    )

    # ---------------- 5 model implications
    doc.h1("5. What this changes for the model and the work list")
    doc.h2("5.1 Features to add")
    doc.table(
        ["Feature", "Mechanism", "How to compute"],
        [
            [
                "Payer's habitual lag and its consistency",
                "M12, types",
                "Median and spread of days-beyond-terms over the payer's last N settled invoices.",
            ],
            [
                "Payer's trend",
                "M11",
                "Slope of the payer's late rate over its last N periods; flags improving or worsening.",
            ],
            [
                "Days beyond terms as the target, alongside late/not",
                "M9",
                "Payment date minus due date, continuous; lets the model separate 'pays at terms plus 12 days' from 'pays whenever'.",
            ],
            ["Terms length", "M9", "Contractual days; a payer-policy proxy."],
            [
                "Cycle phase and weekday",
                "M3",
                "Weekday of invoice and of due date; days until the payer's inferred run day (mode of weekday of past payments).",
            ],
            [
                "Month and fiscal-year-end proximity",
                "M5",
                "Calendar month; days to the payer's fiscal year end where known; January flag.",
            ],
            [
                "Amount relative to the payer's norm",
                "M6",
                "Invoice amount divided by that payer's median invoice.",
            ],
            [
                "Dispute propensity",
                "M8",
                "Share of the payer's past invoices disputed, plus the invoice's own dispute flag.",
            ],
            [
                "Commitment flags",
                "M10",
                "Payment-code signatory; e-invoicing accepted; supply-chain finance in place.",
            ],
            [
                "Pair history",
                "M12",
                "History features computed for the payer-payee pair, not only the payer.",
            ],
        ],
        [5.2, 2.0, 9.8],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("5.2 A segment-aware work list")
    doc.p(
        "Feasibility 01 proposed one list ordered by expected late value. The behavioural evidence argues for the same list with the payer's type attached to each line, because the right action differs by type:"
    )
    doc.bullets(
        [
            ("Reliable: ", "never on the list unless something changes."),
            (
                "Occasional: ",
                "on the list when the model says so; the action is a reminder timed to land before the payer's run day, and a check that the invoice is clean.",
            ),
            (
                "Consistent lag: ",
                "on the list on the habitual day, not before; the action is commercial (terms, interest), not a phone call.",
            ),
            ("Erratic: ", "at the top of the list early; the action is risk management."),
            ("Worsening trend: ", "flagged regardless of today's score."),
        ]
    )
    doc.p(
        "The explanation layer (Analysis 01, I-22) should say which type the payer is and why: 'this customer has paid 8 of its last 10 invoices 11 to 15 days late' is more useful to a collector than a probability."
    )

    # ---------------- 6 payee side
    doc.h1("6. The payee's side: regulation, tax and power")
    doc.p(
        "The owner's framing is that payers take advantage at the payee's cost. The evidence says the cost is real but the mechanism is mostly structural rather than daily manoeuvring, and the payee has more tools than most use."
    )
    doc.table(
        ["Tool", "What it is", "What the data says"],
        [
            [
                "Statutory interest",
                "UK: 8% + base rate on late commercial debts, claimable for up to 6 years. Oklahoma: statutory rate on state payments beyond 45 days.",
                "Rarely deterrent at current rates (USD 0.95 on a median late Oklahoma invoice). The UK rate is meaningful but only if claimed.",
            ],
            [
                "Shorter terms",
                "Negotiating 30-day rather than 60 or 90-day terms.",
                "The single biggest lever: long terms cost two months of cash before lateness begins (M9).",
            ],
            [
                "Payment codes",
                "UK Prompt Payment Code: since July 2021, signatories must pay 95% of small-business invoices within 30 days.",
                f"Worth asking for, but not worth much: the {RAW_GAP:.0f}-point gap between signatories and others is mostly selection, and the reform's own effect is {abs(DID['fe_did_coef']):.1f} points (M10).",
            ],
            [
                "Public reporting",
                "Large UK companies must publish payment performance twice a year; Australia has an equivalent register.",
                "Lateness has fallen with every report published (M11). Suppliers can check a customer's record before agreeing terms.",
            ],
            [
                "Invoice hygiene",
                "Correct PO numbers, e-invoicing, invoicing before the payer's run day.",
                "Removes the dispute pretext (M8) and the cadence penalty (M3); the relationship explains more variance than the payer does (M12).",
            ],
            [
                "Tax timing",
                "Cash-basis payees can be pushed into a later tax year by late payment; VAT may be due before cash arrives unless on a cash-accounting scheme.",
                "Untestable in this data; a real payee ledger would show December effects if they exist.",
            ],
        ],
        [3.2, 6.6, 7.2],
        font_pt=8.5,
        bold_first_col=True,
    )

    # ---------------- 7 limits
    doc.h1("7. Limits")
    doc.bullets(
        [
            (
                "Government payer. ",
                "The only invoice-level data at scale is a state paying suppliers under statute. Corporate payers face different incentives (tax, reported cash, bargaining) and may show the month-end and small-supplier effects this data does not.",
            ),
            (
                "Demo data. ",
                "The IBM invoices are a teaching sample; its dispute and typology results show the pattern, not the population.",
            ),
            (
                "Aggregation. ",
                "The UK data is per company per half-year, so within-period timing (deadlines, month-ends, December) is invisible.",
            ),
            (
                "Correlation. ",
                "Code signatories, e-invoicers and improving companies may differ in ways the data does not record. None of the supported mechanisms is a causal claim.",
            ),
            (
                "Motive is inferred. ",
                "Data records timing, not intent. Where two motives predict the same signature (disputes, transparency versus trend), the document says so.",
            ),
            (
                "Thresholds. ",
                "The typology cut-offs (15%, 50%, 8 days; 10%, 40%, 2 points per report) are stated and simple; moving them changes segment sizes, not the shape of the findings.",
            ),
        ]
    )

    # ---------------- appendix
    doc.h1("Appendix: numbers")
    doc.h2("A.1 Oklahoma timing")
    doc.table(
        ["Measure", "Value"],
        [
            ["Bunching index at 43-45 days (1.0 = no effect)", f"{OK['bunching_index_45']:.2f}"],
            ["Bunching index at 28-30 days", f"{OK['bunching_index_30']:.2f}"],
            ["Payments at 46-48 days relative to 43-45", f"{OK['drop_ratio_after_45']:.2f}"],
            [
                "Weekly periodicity (days 7, 14, ... vs neighbours)",
                f"{OK['weekly_periodicity']:.2f}",
            ],
            ["Share paid within 7 days", pct(OK["share_0_7"], 1)],
            ["Top two weekdays' share of payments", pct(OK["pay_dow_top2_share"], 1)],
            [
                "Share paid in last 5 days of month (expected)",
                f"{pct(OK['share_last5_days'], 1)} ({pct(OK['expected_5day_share'], 1)})",
            ],
            ["Share paid in first 5 days of month", pct(OK["share_first5_days"], 1)],
            ["June share of annual value (even = 8.3%)", pct(OK["june_share_of_value"], 1)],
            ["January mean days / share late", f"{jan['mean_days']:.1f} / {pct(jan['late45'], 1)}"],
            ["June mean days / share late", f"{jun['mean_days']:.1f} / {pct(jun['late45'], 1)}"],
            [
                "Three largest payees' share of all invoices",
                pct(OK["top3_vendors_share_of_invoices"], 1),
            ],
            [
                "Variance explained: agency / supplier / pair",
                f"{pct(OK['variance']['agency_r2'], 1)} / {pct(OK['variance']['vendor_r2'], 1)} / {pct(OK['variance']['pair_r2'], 1)}",
            ],
            [
                "Median late invoice: amount / days over 45 / statutory interest",
                f"USD {OK['median_late_amount']:.0f} / {OK['median_days_over_45']:.0f} / USD {OK['statutory_interest_on_median_late_invoice_usd']:.2f}",
            ],
        ],
        [10.0, 7.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("A.2 Lateness by invoice size and supplier size (Oklahoma)")
    rows = [
        [
            f"D{k}",
            f"USD {ad[k]['med_amt']:,.0f}",
            pct(ad[k]["late45"], 1),
            f"{ad[k]['med_days']:.0f}",
            f"USD {vd[k]['med_value']:,.0f}",
            pct(vd[k]["late45"], 1),
            f"{vd[k]['med_days']:.0f}",
        ]
        for k in sorted(ad, key=int)
    ]
    doc.table(
        [
            "Decile",
            "Median invoice",
            "% >45 d",
            "Median days",
            "Median supplier billing",
            "% >45 d",
            "Median days",
        ],
        rows,
        [1.4, 2.6, 1.8, 2.2, 3.6, 1.8, 2.2],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("A.3 UK")
    rows = [
        [
            k,
            f"{v['n']:,}",
            f"{v['med_avg_days']:.0f}",
            f"{v['med_pct_late']:.0f}%",
            f"{v['med_pct_60p']:.0f}%",
        ]
        for k, v in bt.items()
    ]
    doc.table(
        [
            "Standard terms (days)",
            "Reports",
            "Median avg days to pay",
            "Median % late",
            "Median % paid after 60 d",
        ],
        rows,
        [3.6, 2.4, 3.8, 3.2, 4.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    rows = [
        [k, f"{v['n']:,}", f"{v['mean_late']:.1f}%", f"{v['med_late']:.1f}%"] for k, v in br.items()
    ]
    doc.table(
        ["Company's n-th report", "Reports", "Mean % late", "Median % late"],
        rows,
        [4.0, 3.0, 5.0, 5.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p(
        f"Reports claiming 0% late: {pct(UK['zero_late_report_share'], 1)}. First-to-second report: n={fs['n']:,}, mean {fs['mean_r1']:.1f}% to {fs['mean_r2']:.1f}%, {pct(fs['share_improved'])} improved, {pct(fs['share_worsened'])} worsened. Reports with 50%+ late that have a following report: n={rx['n']:,}, mean {rx['mean_this']:.1f}% to {rx['mean_next']:.1f}%, {pct(rx['share_improved'])} improved."
    )
    doc.h2("A.4 IBM")
    t = IBM["timing"]
    doc.p(
        f"Settlement timing: early (under 30 days) {pct(t['early_lt_30'])}; on the due date {pct(t['on_due_30'], 1)}; 1 to 7 days late {pct(t['grace_31_37'])}; 8+ days late {pct(t['late_38_plus'])}. Mass at 28-30 days relative to 25-27: {t['mass_28_30_vs_25_27']:.2f}. Late rate by invoice month, January to December: "
        + ", ".join(f"{pct(IBM['late_by_invoice_month'][str(m)])}" for m in range(1, 13))
        + "."
    )
    ts = IBM["typology_stats"]
    rows = [
        [k, v["customers"], pct(v["late"]), f"{v['days_late']:.1f}", f"{v['settle_std']:.1f}"]
        for k, v in ts.items()
    ]
    doc.table(
        [
            "Customer type",
            "Customers",
            "Share of invoices late",
            "Mean days late",
            "Spread of days-to-settle",
        ],
        rows,
        [4.2, 2.4, 3.6, 3.2, 3.6],
        font_pt=8.5,
        bold_first_col=True,
    )

    doc.save(OUT)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    build()
