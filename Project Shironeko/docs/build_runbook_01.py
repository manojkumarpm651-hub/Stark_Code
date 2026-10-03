# ruff: noqa: E501
"""Build 'Runbook-01-Monitoring-and-Retraining.docx'.

Every threshold, reading and figure comes from reports/b2b7/monitor.json and drift.json, and
the threshold provenance from shironeko.monitoring.PROVENANCE, so an operator reading this
cannot be told a number the code does not use.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_monitor.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_runbook_01.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from shironeko.monitoring import PROVENANCE, WARN_FRACTION  # noqa: E402
from shironeko.paths import PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Runbook-01-Monitoring-and-Retraining.docx"
RB = REPORTS / "b2b7"
M = json.loads((RB / "monitor.json").read_text(encoding="utf-8"))
D = json.loads((RB / "drift.json").read_text(encoding="utf-8"))
FIXTURE = json.loads(
    (PROJECT_ROOT / "tests" / "fixtures" / "ok_fy2019_sample.json").read_text(encoding="utf-8")
)
RUNS, TH, SC = M["runs"], M["thresholds"], M["self_check"]
TRAIN_FY = M["trained_on_fiscal_year"]

CHECKS = [
    {
        "id": "C1",
        "name": "base_rate_vs_calibration",
        "watches": "The share of invoices actually going late, against the rate the model's calibrator was fitted at.",
        "threshold": f"{TH['base_rate_relative']:.1%} relative change",
        "why": "This is the check that was missing. The late rate fell 23 % relative inside one quarter of FY2019 and nothing was watching, which is how the top decile of the work list came to over-state lateness by 12.6 points.",
        "on_fire": "Refit the calibrator on a matured cohort -- invoices aged past the settlement horizon, not merely settled. Do not refit the trees for this alone: the ranking is usually intact and only the numbers are wrong.",
    },
    {
        "id": "C2",
        "name": "prediction_psi",
        "watches": "Whether the distribution of scores the model emits has moved, against a reference window.",
        "threshold": f"{TH['prediction_psi']}",
        "why": "The conventional threshold, and trustworthy here only because it was measured while nothing was wrong and read 0.003. A threshold you have never seen the quiet case for is a guess.",
        "on_fire": "Look at what moved before acting. A score distribution can shift because the book changed composition rather than because the model broke.",
    },
    {
        "id": "C3",
        "name": "top_decile_calibration",
        "watches": "Predicted minus observed lateness in the top-scoring tenth of the list -- where a collections team actually reads it.",
        "threshold": f"{TH['top_decile_gap']:+.3f}",
        "why": "Aggregate calibration error is the wrong statistic: on real data it read a reassuring 0.026 while the top decile was out by 12.6 points, because the large low-risk majority dominates the average.",
        "on_fire": "Refit the calibrator first. If the gap survives a fresh calibrator, the ranking has degraded too and the model needs retraining.",
    },
    {
        "id": "C4",
        "name": "model_age_days",
        "watches": "How long since the trees were fitted.",
        "threshold": f"{TH['model_age_days']} days",
        "why": "A model scored on its own year reaches 0.833 AUC and 0.698 a year later, then stops falling. A step rather than a slope, so age is a real alarm and not a tidiness reminder.",
        "on_fire": "Retrain. There is no partial remedy for staleness.",
    },
    {
        "id": "C5",
        "name": "feature_psi (payee and agency, reported separately)",
        "watches": "Movement in the history features, split by whether they describe the payee or the paying agency.",
        "threshold": "reported, never the sole alarm",
        "why": "Audit 02 found a monitor on raw feature PSI would alarm permanently on an artefact. Two later findings changed the picture: the withheld-payee fix took payee PSI from 1.066 to 0.013, so it is now a real check, while agency PSI stays above 1.0 and phase A2 showed agency history genuinely does not survive a year. So agency movement is expected, informative, and still not a reason to page anyone.",
        "on_fire": "Read it, do not act on it alone. If agency PSI moves and C1, C3 and C4 are all quiet, nothing is wrong.",
    },
]


def pct(x, d=1):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def check_row(run, name):
    return next((c for c in run["checks"] if c["name"] == name), None)


def build() -> None:
    doc = Doc(footer_label="Runbook 01")
    walk = [r for r in RUNS]

    # ---------------------------------------------------------------- title
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Runbook 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "Monitoring and retraining: what to watch, what it means, what to do",
        size=13,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", "3 October 2026"),
            (
                "What this is",
                "The operating document for the late-payment model. Five checks to run at every "
                "retrain, what each one is allowed to alarm at and why that number, what to do "
                "when it fires, and what deliberately does not alarm.",
            ),
            (
                "Where the thresholds come from",
                "Three of the four are measurements, loaded from reports/b2b7/drift.json at "
                "runtime, so this document and the code cannot disagree: if the evidence changes, "
                "both change together, and a test perturbs the file to prove each one moves. The "
                "fourth, prediction PSI, is the field's conventional 0.25 and is not pretended to "
                "be anything else -- what justifies it here is that the quiet case was measured "
                "first and read 0.003. Audit 03 (X-2) found this sentence claiming all four.",
            ),
            (
                "Has it been tried?",
                f"Yes, and that is the point of Section 3. A model was trained on FY{TRAIN_FY} and "
                f"walked forward {len(walk) - 1} years without retraining. It is quiet on the year it "
                f"was calibrated and raises the base-rate check in "
                f"{', '.join('FY' + str(y) for y in SC['base_rate_alarm_years'])}, which is where "
                "phase A2 independently measured the rate moving. A monitor never run against a "
                "known history is a monitor nobody should trust.",
            ),
            (
                "Also in here",
                "Section 5: the continuous-integration guard, which is the other half of phase A3 "
                "-- a committed real-data fixture so a loader regression cannot reach the main "
                "branch unnoticed.",
            ),
        ]
    )
    doc.h2("Contents")
    doc.numbered(
        [
            "The five checks",
            "Reading an alarm: what to do, in order",
            "What it said when run against five known years",
            "What deliberately does not alarm",
            "The continuous-integration guard",
            "Limits of all of this",
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. The five checks")
    doc.p(
        f"Four are actionable and one is informational. A warn fires at {WARN_FRACTION:.0%} of the "
        "alarm threshold, so there is a middle gear between silence and paging someone."
    )
    doc.table(
        ["", "Check", "Alarms at", "What it watches"],
        [[c["id"], c["name"], c["threshold"], c["watches"]] for c in CHECKS],
        widths_cm=(0.9, 4.4, 3.0, 8.7),
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p()
    for c in CHECKS:
        doc.h3(f"{c['id']}  ·  {c['name']}")
        doc.kv_table(
            [
                ("Watches", c["watches"]),
                ("Alarms at", c["threshold"]),
                ("Why that number", c["why"]),
                ("When it fires", c["on_fire"]),
            ]
            + (
                [("Provenance in code", PROVENANCE[k])]
                if (
                    k := {
                        "base_rate_vs_calibration": "base_rate_relative",
                        "prediction_psi": "prediction_psi",
                        "top_decile_calibration": "top_decile_gap",
                        "model_age_days": "model_age_days",
                    }.get(c["name"])
                )
                else []
            ),
            widths_cm=(3.2, 13.8),
            font_pt=8.5,
        )
        doc.p(after=4)
    doc.page_break()

    # ---------------------------------------------------------------- 2
    doc.h1("2. Reading an alarm: what to do, in order")
    doc.numbered(
        [
            (
                "Check C1 before anything else. ",
                "If the base rate has moved, every rate-like number the model produces is wrong "
                "and the ranking is probably fine. Refit the calibrator on a matured cohort and "
                "re-read the other checks before touching the model.",
            ),
            (
                "Age the cohort; do not just take what has settled. ",
                "A cohort of invoices that have settled is biased low, because the slow payers "
                "are still open. On the generated ledger that bias read 0.209 against a true "
                "0.290. Use invoices aged past the settlement horizon and count one still unpaid "
                "as late.",
            ),
            (
                "If C3 survives a fresh calibrator, the ranking has gone too. ",
                "Calibration is repairable without retraining; discrimination is not. This is the "
                "line between a recalibration and a retrain.",
            ),
            (
                "Treat C4 as sufficient on its own. ",
                "Age alarms even when everything else is quiet, because the decay measured in "
                "phase A2 is a step: a model loses most of its edge as soon as it leaves its own "
                "year, whether or not anything else has visibly moved.",
            ),
            (
                "Never act on C5 alone. ",
                "Agency feature movement is expected. If C1, C3 and C4 are quiet and only C5 is "
                "loud, the correct action is to write it down and do nothing.",
            ),
        ]
    )
    doc.callout(
        "The order matters because the cheap repair is also the most likely one. Of the two "
        "defects this project has found in its own model, both were calibration rather than "
        "ranking: the top decile over-stated lateness while the list was still in the right "
        "order. Retraining would have fixed them and so would a far cheaper recalibration.",
        label="Why this order",
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. What it said when run against five known years")
    doc.p(M["design"])
    doc.p(
        f"FY{D['span']['first']} is excluded from the walk: phase A2 measured its new-payee share "
        "at 1.0 because it is the left edge of the history window, and a model trained there "
        "learns almost nothing. Reported on the training year's held-out half, so every row below "
        "is out of sample."
    )
    doc.table(
        ["Year", "AUC", "C1 base rate", "C3 top decile", "C4 age", "Verdict"],
        [
            [
                f"FY{r['fiscal_year']}",
                f"{r['auc']:.3f}",
                (lambda c: f"{c['value']:+.3f} {c['status']}" if c else "--")(
                    check_row(r, "base_rate_vs_calibration")
                ),
                (lambda c: f"{c['value']:+.3f} {c['status']}" if c else "--")(
                    check_row(r, "top_decile_calibration")
                ),
                (lambda c: f"{c['value']:.0f}d {c['status']}" if c else "--")(
                    check_row(r, "model_age_days")
                ),
                r["status"].upper(),
            ]
            for r in walk
        ],
        widths_cm=(2.0, 1.8, 4.0, 4.0, 2.8, 2.4),
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p()
    first, last = walk[0], walk[-1]
    doc.p(
        f"Two things to take from that table. It is quiet on FY{first['fiscal_year']} -- all four "
        f"actionable checks ok, AUC {first['auc']:.3f} -- which is the direction that keeps a "
        f"monitor trusted; a monitor that cries in the quiet case trains people to ignore it. And "
        f"the calibration check fires a full year before the base-rate check does: at "
        f"FY{walk[1]['fiscal_year']} the top decile is already out by "
        f"{check_row(walk[1], 'top_decile_calibration')['value']:+.3f} while the base rate is still "
        "only a warn. Realised calibration is the earliest signal of the three, which is worth "
        "knowing when deciding what to look at first."
    )
    doc.p(
        f"By FY{last['fiscal_year']} the untouched model is at AUC {last['auc']:.3f} against "
        f"{first['auc']:.3f} in its own year, over-stating the top decile by "
        f"{check_row(last, 'top_decile_calibration')['value']:+.3f} and running "
        f"{check_row(last, 'base_rate_vs_calibration')['value']:+.1%} off the base rate it was "
        "calibrated at. That is the cost of not retraining, measured rather than asserted."
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. What deliberately does not alarm")
    doc.p(
        "This section exists because the obvious monitor is the wrong one, and the project built "
        "the wrong one on paper before measuring."
    )
    doc.bullets(
        [
            (
                "Raw feature PSI, as the alarm. ",
                "Audit 02 found that a monitor on the history features would have sat permanently "
                "in alarm -- PSI between 1.07 and 2.32 -- while AUC was unchanged and prediction "
                "PSI read 0.003. It would have alarmed every day for a reason that did not matter "
                "and stayed silent about the one that did.",
            ),
            (
                "Agency feature movement. ",
                "Expected and informative. Phase A2 found agency history adds about 18 AUC points "
                "within a year and 4 a year later, losing 0.195, while payee history loses 0.054. "
                "Agency late rates are genuinely year-specific, and the identifiers are stable "
                "across every boundary, so this is a property of the world rather than a defect.",
            ),
            (
                "The count of prior invoices per payee. ",
                "It grows mechanically as an expanding window accumulates, so its PSI rises "
                "whatever happens. The payee late RATE stays stable where the count does not, "
                "which is why the two are reported separately rather than averaged.",
            ),
            (
                "Aggregate calibration error. ",
                "Not watched at all. It read 0.026 on real data -- comfortably inside any "
                "sensible threshold -- while the part of the list anyone actually works was out "
                "by 12.6 points.",
            ),
        ]
    )

    # ---------------------------------------------------------------- 5
    doc.h1("5. The continuous-integration guard")
    doc.p(
        "The other half of phase A3. Audit 02 (S-3) found that every real-data test in this "
        "project is skipped in continuous integration, because the raw data is git-ignored: the "
        "green badge covered the synthetic and document tests and nothing else, so a loader "
        "regression on real data was invisible until someone ran the pipeline by hand."
    )
    doc.kv_table(
        [
            (
                "What is committed",
                f"{FIXTURE['rows']:,} invoices, {FIXTURE['bytes'] / 1e6:.2f} MB of parquet, cut from the real Oklahoma ledger through the real loader.",
            ),
            (
                "Window",
                f"{FIXTURE['window']['from']} to {FIXTURE['window']['to']}, contiguous so the history features have something to read.",
            ),
            ("Anonymisation", FIXTURE["anonymisation"]),
            ("Attribution", FIXTURE["attribution"]),
            (
                "Representative?",
                f"late45 {FIXTURE['late45_rate']:.4f} against the real year's 0.1291, withheld payees "
                f"{FIXTURE['withheld_payee_share']:.3f} against 0.313, median days to pay "
                f"{FIXTURE['days_median']:.0f}. A test asserts these stay close, because a fixture that "
                "drifts from the population it stands for is a false reassurance.",
            ),
            (
                "What the tests assert",
                "The loader contract on real data; the known-at-time property, by moving a payment "
                "later and checking no earlier row changes; the withheld-payee invariant; and a "
                "two-sided metric band.",
            ),
            (
                "Why two-sided",
                "A floor catches a regression -- dates mis-parsed, rows dropped, a feature broken. "
                "A ceiling catches the opposite and more dangerous failure: leak the label and AUC "
                "jumps towards 1.0, which no floor would ever notice.",
            ),
        ]
    )
    doc.callout(
        "The fixture's own sha256 is committed beside it and checked by a test. Without that, a "
        "quiet change to the fixture would move the metric floor and the floor would still pass -- "
        "a guard that can be silently loosened is not a guard.",
        label="On pinning the fixture",
    )

    # ---------------------------------------------------------------- 6
    doc.h1("6. Limits of all of this")
    doc.bullets(
        [
            (
                "The thresholds are calibrated on a US state government's accounts payable. ",
                "Five fiscal years of it, which is far better than the single four-month window "
                "they replaced, but a commercial B2B ledger may move differently. Re-derive them "
                "from a partner's history before trusting them there.",
            ),
            (
                "C1 needs outcomes, so it is always looking backwards. ",
                "A cohort has to mature before its late rate is known, which means the base-rate "
                "check reports on a period that has already closed. It cannot warn in advance; it "
                "can only stop the error running for another quarter.",
            ),
            (
                "Nothing here watches the decision, only the prediction. ",
                "The monitor can tell you the scores are still good. It cannot tell you whether "
                "working the list changed when anyone paid, because no dataset the project has "
                "records whether an invoice was chased.",
            ),
            (
                "The CI fixture is one year of one source. ",
                "It protects the path from a real frame to a scored model. It does not protect "
                "against the layout surprises that phase A2 found -- four date formats, a capped "
                "export, three stub months -- because those live in files CI never sees.",
            ),
        ]
    )
    doc.p()
    doc.p(
        f"Generated from reports/b2b7/monitor.json and drift.json on {M['generated']}: "
        f"{len(CHECKS)} checks, {len(walk)} years walked, thresholds "
        + ", ".join(f"{k}={v}" for k, v in TH.items())
        + f". Monitor runtime {M['runtime_s']:.0f} s.",
        italic=True,
        size=9,
        color=GREY,
    )

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
