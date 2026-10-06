# ruff: noqa: E501
"""Build 'Summary-01-Project-Record-in-Plain-Terms.docx' for Project Shironeko.

A plain-language record of the project so far: how the topic was chosen, what data was used,
what was found, what it means, and what happens next. Written for a reader with no machine-
learning background. Numbers come from reports/b2b7/results.json so they match the
technical feasibility study exactly.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_summary_01.py"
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

OUT = PROJECT_ROOT / "docs" / "Summary-01-Project-Record-in-Plain-Terms.docx"
R = json.loads((REPORTS / "b2b7" / "results.json").read_text(encoding="utf-8"))
M = json.loads((RAW_DATA / "b2b7" / "MANIFEST.json").read_text(encoding="utf-8"))
FIG = FIGURES / "b2b7"
IBM, UK, OK = R["ibm"], R["uk"], R["ok"]
ib, ok = IBM["model_lightgbm"], OK["model_lightgbm"]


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


def out_of_100(x):
    return f"{round(x * 100)} out of 100"


def figure(doc: Doc, name: str, caption: str, width_cm: float = 16.5) -> None:
    doc.d.add_picture(str(FIG / name), width=Cm(width_cm))
    doc.d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.p(
        caption, italic=True, size=8.5, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=10
    )
    cap.paragraph_format.space_before = Pt(2)


def build() -> None:
    doc = Doc(footer_label="Summary 01")

    # ---------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Project Record in Plain Terms", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "What we set out to do, what we found, and what happens next", size=14, color=NAVY, after=14
    )
    doc.kv_table(
        [
            ("Date", "20 September 2026"),
            (
                "Who this is for",
                "Anyone who wants to understand the project without a background in data science. No formulas, no jargon; a short glossary is at the end.",
            ),
            (
                "What it covers",
                "The whole story so far: setting up, choosing a problem, gathering data, testing whether the idea works, and the results.",
            ),
            (
                "Where the detail is",
                "Three longer documents sit beside this one: Brainstorm 01, Analysis 01 and Feasibility 01. This document summarises them; it does not replace them.",
            ),
            (
                "The one-line result",
                "Businesses can predict which invoices will be paid late, using nothing more than each customer's past behaviour and the invoice itself. We proved this on real data. Building a working tool is feasible.",
            ),
        ]
    )

    doc.h2("Contents")
    doc.numbered(
        [
            "The project in one paragraph",
            "How we got here",
            "The problem, in plain terms",
            "What we wanted to check",
            "The data we used",
            "What we found",
            "What the results mean",
            "What is still unproven",
            "What happens next",
            "The numbers at a glance",
            "Glossary",
            "Where everything lives",
        ]
    )
    doc.page_break()

    # ---------------- 1
    doc.h1("1. The project in one paragraph")
    doc.p(
        "When one business sells to another, it usually sends an invoice and waits to be paid, typically within 30 days. Very often the payment comes late. A company's finance team cannot chase every invoice, so they have to choose which ones to follow up first. This project builds a tool that looks at each open invoice and estimates how likely it is to be paid late, so the team can spend its time on the invoices that most need attention. We tested the idea on real data from three sources and found that it works."
    )

    # ---------------- 2
    doc.h1("2. How we got here")
    doc.table(
        ["When", "What happened", "Outcome"],
        [
            [
                "9 September",
                "Set up a clean workspace on the D: drive with Python and a full set of machine-learning tools installed and checked.",
                "Ready to build anything; no topic yet.",
            ],
            [
                "18 September",
                "Brainstorm. Researched what businesses and consumers actually struggle with, using original reports from Gartner, Salesforce, PwC, Zendesk, Baymard, NRF, Atradius and others. Found 19 well-evidenced problems and came up with 22 project ideas.",
                "Brainstorm 01 (16 pages).",
            ],
            [
                "18 September",
                "Analysis. Ranked the 19 problems by how much good solving them would do, then checked which ones we could realistically build with public data and a laptop.",
                "Analysis 01. Three problems came top: late business payments, card fraud, abandoned shopping carts.",
            ],
            [
                "18 September",
                "Decision. The owner chose late business payments (called B2B-7 in the documents).",
                "Topic fixed.",
            ],
            [
                "18 September",
                "Feasibility study. Gathered real data, tested the idea three different ways, wrote up the results honestly.",
                "Feasibility 01: feasible, with two conditions.",
            ],
            ["20 September", "This summary.", ""],
        ],
        [2.4, 10.0, 4.6],
        font_pt=8.5,
        bold_first_col=True,
    )

    # ---------------- 3
    doc.h1("3. The problem, in plain terms")
    doc.p(
        "Late payment between businesses is enormous and normal. According to Atradius, a trade-credit insurer that surveys thousands of companies every year, 43% of business-to-business sales on credit in the United States are paid late, and 5% of the long-overdue ones are never paid at all. In the United Kingdom it is 51% and 7%."
    )
    doc.p(
        f"Our own data says the same. The UK government makes every large company publish, twice a year, how quickly it pays its suppliers. We downloaded all {UK['reports_usable']:,} of those reports, covering {UK['companies_usable']:,} companies from {UK['period_min'][:4]} to {UK['period_max'][:4]}. The typical large company pays {UK['pct_late_median']:.0f}% of its invoices later than it agreed to. One company in six pays more than half of its invoices late."
    )
    doc.p(
        "For the business waiting to be paid, this is a cash problem and a time problem. Money that should be in the bank is not, and someone has to spend hours on the phone chasing it. The chasing is usually done by size (biggest invoices first) or by age (oldest first), because nobody knows in advance which invoices are actually at risk."
    )
    doc.callout(
        "The tool does not make anyone pay faster. It tells the finance team which invoices to chase first, so their limited time lands where it matters. That is a modest promise, and it is the one we tested.",
        label="What the tool does",
    )

    # ---------------- 4
    doc.h1("4. What we wanted to check")
    doc.p(
        "Before building anything, we asked three questions. If any of them had come back 'no', the project would have stopped."
    )
    doc.numbered(
        [
            (
                "Do late payers keep paying late? ",
                "If a customer's past behaviour says nothing about its future behaviour, no prediction is possible. This is the foundation of the whole idea.",
            ),
            (
                "Can we spot risky invoices before they are due? ",
                "Not after the fact, when it is obvious, but at the moment the invoice is sent, using only what is known then.",
            ),
            (
                "Is a list ordered by the tool better than the usual way of working? ",
                "The usual way is 'biggest first'. If the tool cannot beat that, it is not worth building.",
            ),
        ]
    )

    # ---------------- 5
    doc.h1("5. The data we used")
    doc.p(
        "No single public dataset has everything we needed, so we combined three that each cover part of it. All three are free to use under open licences, and every file is recorded with its source, size and a digital fingerprint so it can be checked or re-downloaded."
    )
    doc.table(
        ["", "What it is", "Where it comes from", "Why we used it"],
        [
            [
                "A",
                f"{IBM['rows']:,} invoices from {IBM['customers']} customers, with the date each was sent, the date it was due and the date it was actually paid.",
                "A sample dataset published by IBM for teaching. Small and tidy; almost certainly made up for demonstrations.",
                "It is the only free dataset where every invoice has a due date, so it is where we first tried the idea. Its results are probably a little too good.",
            ],
            [
                "B",
                f"{UK['reports_usable']:,} official reports from {UK['companies_usable']:,} large UK companies on how fast they pay suppliers.",
                "UK government (Department for Business and Trade). Every large company must publish this by law.",
                "Real, large, and about businesses paying businesses. This is the dataset that proves late payers keep paying late.",
            ],
            [
                "C",
                f"{OK['invoices']:,} real invoices paid by the State of Oklahoma to {OK['vendors']:,} suppliers in one financial year, with invoice and payment dates and amounts.",
                "Oklahoma state government open-data portal.",
                "Real and huge. It shows the idea still works on messy, real-world invoices at scale. One caveat: the payer is a government, which tends to pay faster than businesses do.",
            ],
            [
                "D",
                "The Australian equivalent of dataset B.",
                "Australian Treasury.",
                "Not yet downloaded: the website asks the person downloading to accept its terms of use, which is the owner's decision to make.",
            ],
        ],
        [0.7, 5.6, 5.0, 5.7],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p(
        "Total downloaded: 481 megabytes across six files. The data itself is kept out of the code repository; the record of where it came from is kept in."
    )

    # ---------------- 6
    doc.h1("6. What we found")
    doc.h2("Finding 1: Late payers keep paying late")
    doc.p(
        f"We took every UK company's report and compared it with that company's next report six months later. The link is very strong. On a scale where 0 means 'no connection at all' and 1 means 'perfectly predictable', it scores {UK['persistence_corr_late']:.2f}."
    )
    if note := retention_note("uk_ppr"):
        doc.p(
            "One honest caveat about checking our work. " + note.split(". ", 1)[1],
            size=9,
            italic=True,
            color=GREY,
        )
    doc.p(
        f"Put more simply: we sorted companies into four groups by how late they paid in one period, then looked at the next period. The best group paid {UK['persistence_quartiles'][0]:.0f}% of invoices late. The worst group paid {UK['persistence_quartiles'][3]:.0f}% late. The same pattern showed up in all three datasets."
    )
    figure(
        doc,
        "fig1_persistence.png",
        "Figure 1. In every dataset, the customers who paid late before are the ones who pay late again. Left: IBM invoices. Middle: UK companies. Right: Oklahoma invoices. 'Q1 best' is the quarter of payers with the best past record; 'Q4 worst' the worst.",
    )

    doc.h2("Finding 2: Risky invoices can be spotted early")
    doc.p(
        "We built a prediction tool and tested it the honest way: we let it learn from the earlier months only, hid the later months from it completely, then checked its predictions against what really happened. Every fact the tool used was something a finance team would genuinely know on the day an invoice is sent: the amount, whether the customer had disputed things before, and how that customer had paid in the past."
    )
    doc.p(
        f"On the IBM invoices, if you pick one late invoice and one on-time invoice at random, the tool ranks the late one as riskier {out_of_100(ib['auc'])} times. On the Oklahoma invoices, real and far messier, it is {out_of_100(ok['auc'])}. A coin toss would get 50."
    )
    doc.p(
        f"Another way to see it: if the finance team only had time to look at the riskiest fifth of the list, that fifth would contain {pct(ib['recall_at_20'])} of all the late invoices on the IBM data and {pct(ok['recall_at_20'])} on the Oklahoma data. Picking a fifth at random would find 20%."
    )

    doc.h2("Finding 3: The tool's list beats 'biggest first'")
    doc.p(
        "The real test is money. We ordered the invoices the tool's way (risk multiplied by amount) and the usual way (amount only), and asked how much of the money that ended up late was sitting in the top fifth of each list."
    )
    doc.table(
        ["How the list was ordered", "IBM invoices", "Oklahoma invoices (large invoices capped)"],
        [
            ["Randomly", "20%", "20%"],
            [
                "Biggest invoice first (the usual way)",
                pct(ib["capture_top20_amount"]),
                pct(ok["capture_top20_amount_capped"]),
            ],
            [
                "The tool's way",
                pct(ib["capture_top20_model"]),
                pct(ok["capture_top20_model_capped"]),
            ],
        ],
        [7.0, 4.0, 6.0],
        font_pt=9,
        bold_first_col=True,
    )
    doc.p(
        f"One honest wrinkle. In the Oklahoma data a handful of enormous invoices hold most of the money: the largest 1% of invoices carry about two-thirds of the value. When that is the case, 'biggest first' is almost impossible to beat on raw money, because it is chasing the giants. The fair comparison above caps those giants at the size of the 95th-largest-in-100 invoice, and then the tool's advantage is clear: {pct(ok['capture_top20_model_capped'])} against {pct(ok['capture_top20_amount_capped'])}. The practical design that falls out of this is simple: chase the giants by size, and let the tool order everything else."
    )
    figure(
        doc,
        "fig2_capture.png",
        "Figure 2. Reading left to right: as the team works further down the list, how much of the late money has it reached? The blue line (the tool) rises faster than the gold line (biggest first). The dotted line marks the top fifth of the list.",
    )

    doc.h2("Finding 4: The customer's history is the signal")
    doc.p(
        f"We also tried to predict each UK company's next report using a more complicated model with extra information: its payment terms, whether it offers electronic invoicing, whether it has signed a prompt-payment code. The complicated model did no better than simply assuming the company will behave the way it did last time. It was in fact very slightly worse (off by {UK['mae_model']:.1f} percentage points on average, against {UK['mae_persistence']:.1f})."
    )
    doc.p(
        "This is good news, not bad. It means the tool does not need clever or hard-to-get information. What a customer did before is nearly the whole story, and every business already has that in its own books. The extra value of a tool comes at the individual-invoice level, where the amount, a dispute, and the timing add to that history."
    )
    figure(
        doc,
        "fig3_uk.png",
        f"Figure 3. Left: how late UK companies pay, one bar per report; the typical company pays {UK['pct_late_median']:.0f}% of invoices late, but a long tail pays far more. Right: the average has fallen from {UK['by_year']['2018']['mean_late']:.0f}% to {UK['by_year']['2025']['mean_late']:.0f}% since public reporting began in 2017, which suggests the reporting itself has changed behaviour.",
    )

    # ---------------- 7
    doc.h1("7. What the results mean")
    doc.callout(
        "The idea works. Late payment is predictable, the prediction can be made early, and a list ordered by the tool is better than the usual list. Building a first working version is feasible on the equipment we have.",
        label="Verdict",
    )
    doc.bullets(
        [
            (
                "Nothing exotic is required. ",
                "The tool uses the amount, the customer's payment history and a dispute flag. Every business with an accounting system has these.",
            ),
            (
                "It runs on an ordinary computer. ",
                "The entire analysis, including loading over a million payment records and training the models, takes about one minute on a laptop with no special hardware.",
            ),
            (
                "It can be checked. ",
                "Because we know exactly when every invoice was paid, we can measure how good the ranking is without guessing. Every result in this document was produced by a script anyone can re-run.",
            ),
            (
                "It can explain itself. ",
                "Each invoice's risk can be traced to a short reason: 'this customer paid 6 of its last 10 invoices late and this one is disputed'. Analysis 01 found that people expect this from any automated decision, and here it is straightforward.",
            ),
        ]
    )

    # ---------------- 8
    doc.h1("8. What is still unproven")
    doc.p(
        "Two things could not be settled with public data, and they are the conditions attached to the verdict."
    )
    doc.bullets(
        [
            (
                "We have not yet seen real business-to-business invoices at scale. ",
                "Dataset A is a small teaching sample. Dataset C is real and big but the payer is a government. Dataset B is real and business-to-business but summarised by company, not by invoice. A production tool needs a real supplier's ledger. Until a partner provides one, the plan is to build a realistic simulated ledger, tuned to match the real distributions we have now measured, and to say so plainly.",
            ),
            (
                "We have shown the ranking is good, not that it collects more cash. ",
                "Whether working the top of the tool's list actually brings money in sooner depends on what the collections team does with it. That can only be measured by trying it: half the team works the tool's list, half works the old list, and we compare after one cycle.",
            ),
        ]
    )

    # ---------------- 9
    doc.h1("9. What happens next")
    doc.p(
        "Five steps, roughly a week each for the first four. The fifth depends on finding a willing partner."
    )
    doc.numbered(
        [
            (
                "Build a realistic practice ledger. ",
                "Simulated invoices that match the real patterns: how late UK companies pay, how often invoices are written off, how invoice sizes are spread. This replaces the IBM teaching sample.",
            ),
            (
                "Build the feature pipeline properly. ",
                "Turn the 'what did this customer do before' calculations into tested code that can never accidentally peek at the future.",
            ),
            (
                "Build the tool and the list. ",
                "Risk score per invoice, a work list (giants by size, the rest by the tool), and a one-line reason next to each invoice.",
            ),
            (
                "Build the scoreboard. ",
                "Automatic tests that re-run the Oklahoma evaluation every time the code changes, so we know immediately if something got worse.",
            ),
            (
                "Find a partner and try it for real. ",
                "One supplier, one collections cycle, half the team on each list. This is the only way to measure the cash effect.",
            ),
        ]
    )
    doc.p(
        "Open item: the Australian dataset (D) is available under an open licence but the website asks for its terms of use to be accepted first. That is the owner's call. If accepted, it becomes a second real-world check on Finding 1."
    )

    # ---------------- 10
    doc.h1("10. The numbers at a glance")
    doc.table(
        ["Question", "Answer", "Where it comes from"],
        [
            [
                "How many UK companies' reports did we analyse?",
                f"{UK['reports_usable']:,} reports, {UK['companies_usable']:,} companies, {UK['period_min'][:4]}-{UK['period_max'][:4]}",
                "Dataset B",
            ],
            [
                "What share of invoices does a typical large UK company pay late?",
                f"{UK['pct_late_median']:.0f}% (average {UK['pct_late_mean']:.0f}%)",
                "Dataset B",
            ],
            [
                "How predictable is a company's lateness from its last report?",
                f"{UK['persistence_corr_late']:.2f} on a 0-to-1 scale",
                "Dataset B",
            ],
            [
                "Worst payers vs best payers, next period",
                f"{UK['persistence_quartiles'][3]:.0f}% late vs {UK['persistence_quartiles'][0]:.0f}% late",
                "Dataset B",
            ],
            [
                "How many real invoices did we test on?",
                f"{OK['invoices']:,} (Oklahoma), {IBM['rows']:,} (IBM)",
                "Datasets C and A",
            ],
            [
                "How often does the tool rank a late invoice above an on-time one?",
                f"{out_of_100(ok['auc'])} (Oklahoma); {out_of_100(ib['auc'])} (IBM)",
                "Feasibility 01, Test 2",
            ],
            [
                "Late invoices found in the riskiest fifth of the list",
                f"{pct(ok['recall_at_20'])} (Oklahoma); {pct(ib['recall_at_20'])} (IBM); random would be 20%",
                "Feasibility 01, Test 2",
            ],
            [
                "Late money in the top fifth: tool vs biggest-first",
                f"IBM {pct(ib['capture_top20_model'])} vs {pct(ib['capture_top20_amount'])}; Oklahoma (capped) {pct(ok['capture_top20_model_capped'])} vs {pct(ok['capture_top20_amount_capped'])}",
                "Feasibility 01, Test 2",
            ],
            [
                "How long does the whole analysis take to run?",
                "About one minute, on a laptop with no special hardware",
                "scripts/b2b7_feasibility.py",
            ],
            [
                "Data downloaded",
                "481 MB, six files, three sources, all open licences",
                "data/raw/b2b7/README.md",
            ],
        ],
        [6.4, 6.6, 4.0],
        font_pt=8.5,
        bold_first_col=True,
    )

    # ---------------- 11
    doc.h1("11. Glossary")
    doc.table(
        ["Term", "Plain meaning"],
        [
            ["Invoice", "The bill one business sends another after delivering goods or services."],
            [
                "Due date / payment terms",
                "The date by which the invoice is supposed to be paid; '30-day terms' means 30 days after the invoice date.",
            ],
            [
                "Late / overdue",
                "Paid after the due date. In the Oklahoma data, where there are no due dates, we treated anything paid more than 45 days after the invoice as late.",
            ],
            [
                "Collections",
                "The work of chasing unpaid invoices: reminders, phone calls, escalation.",
            ],
            [
                "B2B",
                "Business-to-business: one company selling to another, as opposed to selling to consumers.",
            ],
            [
                "Model / tool",
                "A program that has learned, from past invoices, which patterns go with late payment, and uses them to score new invoices.",
            ],
            [
                "Training and testing",
                "The model learns from one slice of the data (training) and is judged on a different, later slice it has never seen (testing). This is how we avoid fooling ourselves.",
            ],
            [
                "Risk score",
                "A number between 0 and 1 the model gives each invoice: its estimate of the chance the invoice will be paid late.",
            ],
            [
                "Work list",
                "The open invoices, ordered so the ones most worth chasing are at the top.",
            ],
            [
                "'Top fifth of the list'",
                "The 20% of invoices the tool is most worried about. We use it as a stand-in for 'the ones a busy team would realistically get to'.",
            ],
            [
                "Persistence",
                "Whether past behaviour continues: a customer who paid late before paying late again.",
            ],
            [
                "Open licence",
                "Permission from the data's publisher to download and use it, usually with a request to say where it came from.",
            ],
        ],
        [3.6, 13.4],
        font_pt=8.5,
        bold_first_col=True,
    )

    # ---------------- 12
    doc.h1("12. Where everything lives")
    doc.p(
        "All work is in the folder D:\\Stark_Code, which is also a private repository on GitHub (manojkumarpm651-hub/Stark_Code). Inside it:"
    )
    doc.table(
        ["Folder or file", "What is in it"],
        [
            [
                "Dependencies/",
                "The Python environment: every library used, pinned to exact versions, plus a script that rebuilds it.",
            ],
            [
                "Project Shironeko/docs/",
                "The four documents: Brainstorm 01, Analysis 01, Feasibility 01, and this Summary 01, each with the script that generates it.",
            ],
            [
                "Project Shironeko/data/raw/b2b7/",
                "The downloaded data (kept out of GitHub because of size) and a README listing every file's source, licence and fingerprint (kept in).",
            ],
            [
                "Project Shironeko/scripts/",
                "b2b7_feasibility.py, which runs the whole analysis, and b2b7_data_manifest.py, which writes the data README.",
            ],
            [
                "Project Shironeko/reports/",
                "results.json (every number in this document) and the four figures.",
            ],
            [
                "Project Shironeko/src/shironeko/",
                "The project's own code. Mostly empty for now; the next steps fill it.",
            ],
        ],
        [5.4, 11.6],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p(
        "To reproduce every number and figure: run scripts/b2b7_feasibility.py, then docs/build_feasibility_01.py and docs/build_summary_01.py. About two minutes end to end."
    )

    doc.save(OUT)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    build()
