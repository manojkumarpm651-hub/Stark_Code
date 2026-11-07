# ruff: noqa: E501
"""Methods 01: what could solve the half of the problem the project has not (phase A12, step 62).

The owner, 7 November 2026: "check if there exists any methods to solve those and find out various
real-time methods to solve them" -- 'those' being what the check of the problem statement found
unsolved the same day, each as Audit 04 records it:

    G-1  whether working the list gets invoices paid earlier -- measured nowhere (F-9)
    G-2  whether solving it pays -- not as cash (F-7), as collector time only on large books (F-8)
    G-3  whether it holds on a commercial book -- every real ledger is a government payer's (F-4)

Each method found is recorded with what it is, the gaps it bears on, the evidence for it and of what
kind -- a randomised trial, a law, a government's record, a paper, a data catalogue, a price list, a
vendor's own claim -- with its source and the day it was read; whether it works in real time; what
it needs; and whether the project can start it today. A vendor's claim is recorded as one, never as
evidence that something works. Nothing here was fetched by this script: the sources were read on
7 November 2026 and their findings are typed here with their addresses, so a reader can check each.

Two of the project's own figures are recomputed with the methods that change their inputs, through
shironeko.economics as it stands (it is frozen, and only called):

    the cash break-even, if a chase is an automated reminder rather than seven minutes of a person
    the volume at which the list pays as collector time, if owning the model costs less

Writes reports/b2b7/plans/methods.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_methods.py"
"""

from __future__ import annotations

import json
import time
from datetime import date

import pandas as pd
from shironeko.economics import Assumptions, breakeven_invoice_count, breakeven_invoice_value
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.runs import record as log_run

B = REPORTS / "b2b7"
OUT = B / "plans" / "methods.json"
FIXTURE = PROJECT_ROOT / "tests" / "fixtures" / "ok_fy2019_sample.parquet"
READ_ON = "2026-11-07"
IN_THEIR_WORDS = "check if there exists any methods to solve those and find out various real-time methods to solve them"
# What a method needs, from least to most: the project has it, a build, the owner's decision, money
# for a licence, an application, a user who runs the tool on a live book, a change in the law.
NEEDS = ("have", "a build", "the owner", "a licence", "an application", "a live book", "the law")
EVIDENCE = (
    "randomised trial",
    "regulator's study",
    "deployed system",
    "law",
    "bill",
    "government record",
    "paper",
    "data catalogue",
    "vendor documentation",
    "price list",
    "vendor claim",
    "method",
    "project register",
)

# ------------------------------------------------------------------------------------- the gaps
GAPS = [
    {
        "id": "G-1",
        "gap": "Whether working the list gets invoices paid earlier",
        "register": "audits/audit4.json: feasibility F-9",
        "then": "measured nowhere: only a partner trial could measure it, and the owner judged no partner in prospect on 2 November 2026",
    },
    {
        "id": "G-2",
        "gap": "Whether solving it pays",
        "register": "audits/audit4.json: feasibility F-7 and F-8",
        "then": "not as cash -- a chase pays for itself through earlier payment only above an invoice of about GBP 6,387 -- and as collector time only above about 293,500 invoices a year, which 1 of 4 real ledgers clears",
    },
    {
        "id": "G-3",
        "gap": "Whether it holds on a commercial book",
        "register": "audits/audit4.json: feasibility F-4",
        "then": "every real ledger tested is a government payer's: nothing measures commercial trade credit",
    },
]

# ------------------------------------------------------------------------------------- the sources
SOURCES = {
    "S-1": {
        "title": "Gillitzer and Sinning (2018), Nudging Businesses to Pay Their Taxes: Does Timing Matter? IZA discussion paper 11599; TTPI working paper 13/2018",
        "url": "https://docs.iza.org/dp11599.pdf",
        "kind": "randomised trial",
    },
    "S-2": {
        "title": "Haynes, Green, Gallagher, John and Torgerson (2013), Collection of delinquent fines: an adaptive randomised trial to assess the effectiveness of alternative text messages, Journal of Policy Analysis and Management 32(4), 718-730",
        "url": "https://www.povertyactionlab.org/evaluation/assessing-effectiveness-alternative-text-messages-improve-collection-delinquent-fines",
        "kind": "randomised trial",
    },
    "S-3": {
        "title": "Cadena and Schoar (2011), Remembering to Pay? Reminders vs. Financial Incentives for Loan Payments, NBER working paper 17020",
        "url": "https://www.nber.org/papers/w17020",
        "kind": "randomised trial",
    },
    "S-4": {
        "title": "AFM (the Dutch financial markets authority) with Riverty (2024), the effect of an SMS payment reminder on buy-now-pay-later customers",
        "url": "https://www.afm.nl/~/profmedia/files/rapporten/2024/bnpl-riverty-experiment-en.pdf",
        "kind": "regulator's study",
        "note": "figures as the AFM's publication summarises them; the report itself could not be rendered here",
    },
    "S-5": {
        "title": "AFM with in3 (2025), Payment behaviour in the arrears phase",
        "url": "https://www.afm.nl/en/persbericht/2025/mei/pb-betaalgedrag-in-de-achterstandsfase-in3",
        "kind": "regulator's study",
        "note": "the press release does not say whether customers were assigned at random",
    },
    "S-6": {
        "title": "Abe et al. (2010), Optimizing Debt Collections Using Constrained Reinforcement Learning, KDD 2010, doi 10.1145/1835804.1835817",
        "url": "https://research.ibm.com/publications/optimizing-debt-collections-using-constrained-reinforcement-learning",
        "kind": "deployed system",
        "note": "deployed at the New York State Department of Taxation and Finance; the savings quoted for it are a projection, not a measured outcome",
    },
    "S-7": {
        "title": "Twilio SMS prices, United Kingdom: USD 0.056 per outbound message, as a third-party tracker read it on 4 September 2026 (Twilio's own page did not show its rates)",
        "url": "https://textbee.dev/sms-pricing/twilio",
        "kind": "price list",
    },
    "S-8": {
        "title": "Amazon SES prices: USD 0.10 per 1,000 emails a la carte, USD 0.16 per 1,000 on the Essentials plan new accounts start on from July 2026 -- as secondary trackers report them",
        "url": "https://aws.amazon.com/ses/pricing/",
        "kind": "price list",
    },
    "S-9": {
        "title": "Smart Data Foundry, SMB Invoices (DS_SMB_INV), version 1.0.0, published 23 February 2026: pseudonymised small and medium-sized business invoices from a major UK cloud accounting provider",
        "url": "https://data.sdruk.ukri.org/browser/dataset/88",
        "kind": "data catalogue",
        "note": "controlled access in a trusted research environment -- data analysed in place, never downloaded -- with ethics approval and project-specific restrictions; a fee may be asked for cost recovery",
    },
    "S-10": {
        "title": "Dun & Bradstreet, Detailed Trade Risk Insight: days beyond terms over 3 and 12 months, from payment experiences suppliers report, through its Direct for Finance API",
        "url": "https://www.dnb.com/en-us/resources/supplier-risk/detailed-trade-risk-insight.html",
        "kind": "vendor documentation",
    },
    "S-11": {
        "title": "France's e-invoicing reform: in force from 1 September 2026 for large and intermediate firms, small ones from 1 September 2027, with invoice lifecycle statuses including 'encaissee' (collected) reported to the tax authority",
        "url": "https://www.ey.com/en_gl/technical/tax-alerts/france-revises-schedule-for-adopting-e-invoicing-reform",
        "kind": "law",
        "note": "the status list is from secondary sources (advisers and developers' guides), not checked against the DGFiP's own documents",
    },
    "S-12": {
        "title": "Late Payment of Commercial Debts (Interest) Act 1998, section 5A, and the Late Payment of Commercial Debts Regulations 2002: statutory interest at 8 % over the Bank of England base rate, and a fixed sum per late invoice -- GBP 40 below GBP 1,000, GBP 70 to GBP 9,999.99, GBP 100 above",
        "url": "https://www.legislation.gov.uk/ukpga/1998/20/section/5A",
        "kind": "law",
        "note": "the three bands are as secondary sources state them",
    },
    "S-13": {
        "title": "UK Commercial Payments Bill: the government's response of March 2026 -- a 60-day ceiling on payment terms and statutory interest made mandatory -- still before Parliament, not law, as at October 2026",
        "url": "https://www.mayerbrown.com/en/insights/publications/2026/03/uk-government-response-to-late-payment-consultation",
        "kind": "bill",
    },
    "S-14": {
        "title": "EU Late Payment Regulation (proposal 2023/0323): a 30-day limit on B2B terms, blocked by a minority of member states in the Council",
        "url": "https://icisa.org/news/update-on-eu-late-payment-regulation-blocking-majority-forms-in-european-council/",
        "kind": "bill",
    },
    "S-15": {
        "title": "Klapper, Laeven and Rajan (2011), Trade Credit Contracts, NBER working paper 17146: almost 30,000 trade credit contracts; and the arithmetic of 2/10 net 30 -- about 36 % a year",
        "url": "https://www.nber.org/papers/w17146",
        "kind": "paper",
    },
    "S-16": {
        "title": "A pay-by-bank provider's blog: a design studio's average time to payment from 30 days to 18 after adding pay-by-bank links to invoices -- an unnamed client, no comparison group",
        "url": "https://blog.finexer.com/invoice-payment-methods/",
        "kind": "vendor claim",
    },
    "S-17": {
        "title": "Federated learning for payment risk: order-level late-payment risk in supply-chain finance trained without pooling data; a Cambridge thesis (2025) on collaborative payment-risk prediction; FedQuAD (2026) for credit default from private accounting data",
        "url": "https://www.repository.cam.ac.uk/items/bbb7f1cf-f325-47ee-bc84-7fcad735d1ad",
        "kind": "paper",
    },
    "S-18": {
        "title": "Italy's public administration: 30 days on average to pay its trade debts at the end of 2024, from 43 in 2019, after e-invoicing (2015) and the trade-credit platform -- coincident with other reforms, and not shown causal",
        "url": "https://en.ilsole24ore.com/art/turnaround-12-years-delays-pa-now-pays-companies-within-30-days-AHinOrPB",
        "kind": "government record",
    },
    "S-19": {
        "title": "Kaggle 'Payment Date Dataset': about 50,000 invoice rows with buyers, due dates and payment terms; its provenance is not stated",
        "url": "https://baselight.app/u/kaggle/dataset/rajattomar132_payment_date_dataset",
        "kind": "data catalogue",
    },
}

# ------------------------------------------------------------------------------------- trials
# What randomised trials and regulators' studies elsewhere found when a debtor was reminded. None is
# a commercial supplier's invoice; together they are the evidence G-1 has had none of.
EFFECTS = [
    {
        "setting": "Australian businesses' tax debts",
        "intervention": "a reminder letter from the tax office, against none; and its timing varied over three weeks",
        "design": "randomised trial",
        "effect": "the letter raised the probability of payment by about 25 percentage points; an earlier letter brought earlier payment without changing whether the debt was paid in seven weeks; no effect on debts above AUD 8,000",
        "source": "S-1",
    },
    {
        "setting": "UK delinquent court fines",
        "intervention": "text messages, plain or addressed to the debtor by name",
        "design": "randomised trial (adaptive)",
        "effect": "average payment rose from GBP 4.46 to GBP 10.94 -- 145 % -- in the first phase; the message using the debtor's name did best",
        "source": "S-2",
    },
    {
        "setting": "Ugandan small-business borrowers (1,121 loans)",
        "intervention": "SMS reminders, against cash-back or a lower future interest rate",
        "design": "randomised trial",
        "effect": "reminders improved repayment about as much as sizeable financial incentives, at a fraction of the cost",
        "source": "S-3",
    },
    {
        "setting": "Dutch buy-now-pay-later customers (more than 34,000)",
        "intervention": "an SMS reminder one day before the due date",
        "design": "regulator's study with a provider",
        "effect": "the share of customers paying a late fee fell by at least a fifth; one in eight still paid one",
        "source": "S-4",
    },
    {
        "setting": "Dutch buy-now-pay-later customers in arrears (7,425)",
        "intervention": "14 more days before collection, with extra reminders, one explaining the consequences",
        "design": "regulator's study with a provider",
        "effect": "the share passed to collection with fees of EUR 40 or more was almost a third lower; customers reminded of the consequences paid earlier; the share in arrears two months later did not change",
        "source": "S-5",
    },
]

# ------------------------------------------------------------------------------------- the methods
METHODS = [
    # G-1: whether chasing moves a payment
    {
        "id": "M-1",
        "method": "Take the effect of a reminder from randomised trials elsewhere, as the prior the project has never had",
        "gaps": ["G-1"],
        "how": "Five trials and regulators' studies of reminders -- business tax debts, court fines, small-business loans, buy-now-pay-later -- each found a reminder moved payment, by 25 percentage points on business tax debts and a fifth fewer late fees a day before the due date. F-9 stops being 'measured nowhere' and becomes 'measured in four other settings, never on a supplier's invoice': a direction and an order of size, not the B2B number.",
        "evidence": ["S-1", "S-2", "S-3", "S-4", "S-5"],
        "real_time": False,
        "needs": "have",
        "startable_today": True,
        "changes": "audits/audit4.json F-9: from no evidence to evidence from adjacent settings; the cost case's chase-effectiveness stays an assumption until a book measures it",
    },
    {
        "id": "M-2",
        "method": "Remind the likeliest-late invoices before they fall due",
        "gaps": ["G-1", "G-2"],
        "how": "A reminder a day before the due date cut late fees by a fifth (S-4) and an earlier letter brought earlier payment (S-1); and F-3 found most of the list's edge is in invoices not yet due. So the list's not-yet-due rows, ranked by their chance of being late, are where a pre-due reminder belongs -- triggered by the due date, which is a real-time rule a team's own email or SMS system can run from the list.",
        "evidence": ["S-1", "S-4"],
        "real_time": True,
        "needs": "a build",
        "startable_today": True,
        "changes": "a 'remind before due' column or file from the cycle, the team's own systems sending it -- the cycle itself stays without a network",
    },
    {
        "id": "M-3",
        "method": "A randomised holdout inside the tool, run by any team on its own book",
        "gaps": ["G-1"],
        "how": "Trial 01's design, already in the cycle (trial top-k): within each payer, some invoices are held from chasing and the rest worked, and the contact log records what was done. It needs no partner contract -- only a team running the cycle on a live book and logging its contacts.",
        "evidence": [],
        "real_time": False,
        "needs": "a live book",
        "startable_today": False,
        "changes": "measures G-1 on a real supplier's invoices: three cycles detect an effect above 9 points (plans/trial.json)",
    },
    {
        "id": "M-4",
        "method": "Learn the chasing policy while it runs: adaptive experiments and constrained reinforcement learning",
        "gaps": ["G-1", "G-2"],
        "how": "Deployed for tax collections at the New York State Department of Taxation and Finance (S-6): which action to take on which debt, learned from the outcomes as they arrive, within the collectors' capacity. The real-time successor to a fixed trial -- and like it, it needs a live book.",
        "evidence": ["S-6"],
        "real_time": True,
        "needs": "a live book",
        "startable_today": False,
        "changes": "would measure and optimise the chase effect continuously, where M-3 measures it once",
    },
    {
        "id": "M-5",
        "method": "A natural experiment at a fixed reminder rule",
        "gaps": ["G-1"],
        "how": "Where an accounting system sends a reminder at a fixed number of days, invoices just either side of that day differ only in whether they were reminded: a regression discontinuity. It needs a ledger that logs its reminders; none held does, and no B2B study of this kind was found.",
        "evidence": [],
        "real_time": False,
        "needs": "a live book",
        "startable_today": False,
        "changes": "would measure G-1 from records alone, without randomising",
    },
    # G-2: whether it pays
    {
        "id": "M-6",
        "method": "Make the chase an automated reminder rather than seven minutes of a person",
        "gaps": ["G-2"],
        "how": "The cash break-even is the cost of a chase over what an earlier payment is worth (shironeko.economics). At GBP 3.50 a chase it is GBP 6,387; an automated text costs about USD 0.056 (S-7) and an email about USD 0.00016 (S-8), which -- the reminder's effect assumed as before -- brings the break-even to the invoice sizes in the table: chasing pays on nearly every invoice. But the cost of a chase cancels out of the model's own value, since both orderings make the same chases: once reminders are nearly free, the model is worth what it adds in deciding where a person's call goes, when a reminder goes, and which reliable payers to leave alone.",
        "evidence": ["S-7", "S-8", "S-1", "S-2", "S-4"],
        "real_time": True,
        "needs": "a build",
        "startable_today": True,
        "changes": "audits/audit4.json F-7 for chasing in general; the capacity case (F-8) then counts only the chases a person still makes",
    },
    {
        "id": "M-7",
        "method": "Lower what owning the model costs -- inside the accounting systems teams already use",
        "gaps": ["G-2"],
        "how": "The volume at which the list pays as collector time is the cost of owning the model over the chases it saves per invoice, so it falls in proportion with that cost (the table). Audit 04 found it the largest lever the registers can size. Offered inside an accounting or receivables system -- as an app on its marketplace -- the hosting, the upkeep and the export would be the platform's, not each team's.",
        "evidence": [],
        "real_time": False,
        "needs": "the owner",
        "startable_today": False,
        "changes": "audits/audit4.json F-8 and growth: the threshold of about 293,500 invoices a year",
    },
    {
        "id": "M-8",
        "method": "Claim what UK law already gives a supplier for a late invoice",
        "gaps": ["G-2"],
        "how": "Statutory interest at 8 % over base and a fixed sum per late invoice -- GBP 40, 70 or 100 by size (S-12) -- more than ten times the GBP 3.50 a chase is assumed to cost. Few small suppliers claim it, for fear of the relationship; the list could say which late invoices carry the right and what it is worth, and leave the decision to the team. The Commercial Payments Bill would make the interest mandatory and cap terms at 60 days (S-13), but is not law; the EU's equivalent is blocked (S-14).",
        "evidence": ["S-12", "S-13", "S-14"],
        "real_time": False,
        "needs": "a build",
        "startable_today": True,
        "changes": "a recoverable amount beside each late UK invoice; the cost case counts no recovery today (writeoff_recovery_share 0)",
    },
    {
        "id": "M-9",
        "method": "Offer an early-payment discount to the payers likeliest to be late",
        "gaps": ["G-2"],
        "how": "2/10 net 30 costs the supplier about 36 % a year (S-15), against the 8 % the cost case values earlier cash at, and buyers rarely take it. It pays only where the payer would otherwise be very late, or the supplier's own cash is very dear. Weak for this problem.",
        "evidence": ["S-15"],
        "real_time": True,
        "needs": "a build",
        "startable_today": False,
        "changes": "nothing in the registers; recorded so it is not proposed again unweighed",
    },
    {
        "id": "M-10",
        "method": "Put a pay-by-bank link or a request to pay in the invoice",
        "gaps": ["G-1", "G-2"],
        "how": "Instant account-to-account payment -- Faster Payments, SEPA Instant, FedNow -- started from the invoice itself. The only figure found is a vendor's unnamed client, 30 days to 18 with no comparison (S-16): unproven. Cheap to test inside M-3's holdout.",
        "evidence": ["S-16"],
        "real_time": True,
        "needs": "a live book",
        "startable_today": False,
        "changes": "nothing until measured",
    },
    # G-3: a commercial book
    {
        "id": "M-11",
        "method": "Apply to Smart Data Foundry for its SMB Invoices data",
        "gaps": ["G-3"],
        "how": "Pseudonymised invoices of UK small and medium-sized businesses from a major cloud accounting provider -- invoice type, due date, amount, the dates of the first and last payments, status and amount outstanding (S-9). Analysed inside its trusted research environment, never downloaded, after an application with ethics approval. The reader's own evaluation could run there unchanged: the project's first commercial invoices, without a partner. It holds no record of reminders, so it bears on G-3, not G-1.",
        "evidence": ["S-9"],
        "real_time": False,
        "needs": "an application",
        "startable_today": True,
        "changes": "audits/audit4.json F-4: the first commercial book, in aggregates the environment lets out",
    },
    {
        "id": "M-12",
        "method": "License payment-behaviour data from a business credit bureau",
        "gaps": ["G-3"],
        "how": "Days beyond terms, over 3 and 12 months, for commercial payers, from what many suppliers report (S-10). Payer-level, not invoice-level: it would test whether commercial payers persist, as public ones do, and give a new team's payers a history on its first cycle (W-8).",
        "evidence": ["S-10"],
        "real_time": False,
        "needs": "a licence",
        "startable_today": False,
        "changes": "closure.json C-12 on commercial payers; the starting model for a young book",
    },
    {
        "id": "M-13",
        "method": "France's e-invoicing statuses",
        "gaps": ["G-3", "G-1"],
        "how": "Since 1 September 2026 French large and intermediate firms invoice electronically, small ones from September 2027, and each invoice's lifecycle -- deposited, rejected, refused, collected -- is reported to the tax authority (S-11). For a French supplier the 'collected' status is a real-time payment event; nationally it is the first register of B2B payment timing at invoice level. Nothing aggregate is published yet.",
        "evidence": ["S-11"],
        "real_time": True,
        "needs": "a live book",
        "startable_today": False,
        "changes": "a French user's book with payment events as they happen; a public statistic if one is ever published",
    },
    {
        "id": "M-14",
        "method": "Train across firms without pooling their data: federated learning",
        "gaps": ["G-3"],
        "how": "Each firm's model learns on its own ledger and only its parameters are combined (S-17). Shown in research on supply-chain payment risk and credit default; not deployed for receivables. It needs several firms running the tool -- the design's W-11 already plans to share parameters, never data.",
        "evidence": ["S-17"],
        "real_time": False,
        "needs": "a live book",
        "startable_today": False,
        "changes": "a model that has seen many commercial books, none of them shared",
    },
    {
        "id": "M-15",
        "method": "Open invoice data online",
        "gaps": ["G-3"],
        "how": "The only invoice-level set found with buyers, due dates and terms is a Kaggle upload of unstated provenance (S-19) -- set aside in phase A10 for that reason, and still. Government payment records, Italy's included (S-18), are public payers again.",
        "evidence": ["S-19", "S-18"],
        "real_time": False,
        "needs": "have",
        "startable_today": False,
        "changes": "nothing: no provenanced commercial set is open",
    },
]

# What to do first: today's methods, then the owner's, then those that wait on a live book or money.
ORDER = [
    "M-1",
    "M-6",
    "M-2",
    "M-11",
    "M-8",
    "M-7",
    "M-12",
    "M-3",
    "M-4",
    "M-10",
    "M-13",
    "M-14",
    "M-5",
    "M-9",
    "M-15",
]


def j(path: str) -> dict:
    return json.loads((B / path).read_text(encoding="utf-8"))


def recompute() -> dict:
    """The two figures the methods change, through the frozen cost model."""
    cost = j("studies/cost.json")
    usd = float(cost["usd_per_gbp"])
    a = Assumptions.central()
    chases = {
        "a person, seven minutes (the cost case's central)": a.cost_per_chase,
        "an automated text (USD 0.056, S-7)": 0.056 / usd,
        "an automated email (USD 0.00016, S-8)": 0.00016 / usd,
    }
    d = pd.read_parquet(FIXTURE)
    late = d["late45"] == 1
    rows = []
    for name, c in chases.items():
        gbp = breakeven_invoice_value(a.with_(cost_per_chase=c))
        above = d["amt"] >= gbp * usd
        rows.append(
            {
                "chase": name,
                "cost_per_chase_gbp": round(c, 6),
                "breakeven_invoice_gbp": round(gbp, 2),
                "share_of_invoices_above_it": round(float(above.mean()), 4),
                "share_of_late_value_above_it": round(
                    float(d.loc[above & late, "amt"].sum() / d.loc[late, "amt"].sum()), 4
                ),
            }
        )
    case = cost["cases"]["oklahoma"]
    count = float(case["breakeven_invoice_count_cross_year"])
    depth = a.model_annual_cost / (a.cost_per_chase * count)  # the chases saved per invoice
    owning = [
        {
            "model_annual_cost_gbp": m,
            "breakeven_invoices_a_year": round(
                breakeven_invoice_count(a.with_(model_annual_cost=m), depth_saved=depth)
            ),
        }
        for m in (15_000.0, 7_500.0, 3_000.0, 1_500.0)
    ]
    return {
        "cash_breakeven_by_chase": rows,
        "capacity_breakeven_by_cost_of_owning": owning,
        "depth_saved_per_invoice": round(depth, 6),
        "fixture": {
            "invoices": len(d),
            "source": "tests/fixtures/ok_fy2019_sample.parquet, a committed sample of Oklahoma FY2019",
        },
        "assumed_unchanged": "the chance a chase works (0.25) and the days it saves (10): the trials elsewhere support a reminder moving payment, and none measures this on a supplier's invoices",
        "reading": "With an automated reminder, chasing pays on nearly every invoice -- but the cost of a chase cancels out of the model's own value, since both orderings make the same chases. What the model adds then is where a person's call goes, when a reminder goes and which reliable payers are spared: the capacity case for the calls a person still makes, and the goodwill a wasted reminder costs.",
    }


def main() -> None:
    t0 = time.time()
    numbers = recompute()
    by_gap = {g["id"]: [m["id"] for m in METHODS if g["id"] in m["gaps"]] for g in GAPS}
    today = [m["id"] for m in METHODS if m["startable_today"]]
    doc = {
        "what": "The methods that could solve the half of the problem statement the project has not -- each with its evidence and of what kind, whether it works in real time, what it needs and whether it can start today -- and the project's own figures recomputed where a method changes their inputs",
        "why": "The owner, 7 November 2026: '" + IN_THEIR_WORDS + "'",
        "generated": str(date.today()),
        "sources_read_on": READ_ON,
        "gaps": GAPS,
        "sources": SOURCES,
        "trials_elsewhere": EFFECTS,
        "methods": METHODS,
        "numbers": numbers,
        "order_of_work": ORDER,
        "counts": {
            "methods": len(METHODS),
            "by_gap": {k: len(v) for k, v in by_gap.items()},
            "startable_today": len(today),
            "real_time": sum(m["real_time"] for m in METHODS),
            "needing_a_live_book": sum(m["needs"] == "a live book" for m in METHODS),
            "sources": len(SOURCES),
            "randomised_trials": sum(s["kind"] == "randomised trial" for s in SOURCES.values()),
            "vendor_claims": sum(s["kind"] == "vendor claim" for s in SOURCES.values()),
        },
        "methods_by_gap": by_gap,
        "startable_today": today,
        "in_one_line": (
            "Methods exist for all three: reminders measurably move payment in five studies elsewhere, three of them randomised trials, though never yet on a supplier's invoice; "
            f"an automated reminder brings the cash break-even from about GBP {int(numbers['cash_breakeven_by_chase'][0]['breakeven_invoice_gbp']):,} to "
            f"about GBP {int(numbers['cash_breakeven_by_chase'][1]['breakeven_invoice_gbp']):,} for a text and pennies for an email; and the first commercial "
            "invoices within reach without a partner are Smart Data Foundry's, by application. What still needs a live book is the B2B effect itself."
        ),
    }
    OUT.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    log_run(
        "methods",
        {"methods": len(METHODS), "startable_today": len(today)},
        seconds=round(time.time() - t0, 2),
    )
    print(doc["in_one_line"])
    for r in numbers["cash_breakeven_by_chase"]:
        print(
            f"  {r['chase']}: break-even GBP {r['breakeven_invoice_gbp']:,.2f}; {r['share_of_invoices_above_it']:.1%} of invoices above it"
        )
    for r in numbers["capacity_breakeven_by_cost_of_owning"]:
        print(
            f"  owning at GBP {r['model_annual_cost_gbp']:,.0f}: pays above {r['breakeven_invoices_a_year']:,} invoices a year"
        )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
