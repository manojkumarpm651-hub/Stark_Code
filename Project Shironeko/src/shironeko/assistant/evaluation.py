# ruff: noqa: E501
"""What a correct answer from the assistant is, precisely -- and the questions it is measured on.

A result is correct only if it is correct in four ways at once, each decided by a rule rather
than by judgement:

  evidence   retrieval returned a passage that states the answer: one holding the register field
             itself, one in a section verified by hand to state it (and printing the answer there,
             not merely nearby), or one holding a phrase specific enough to state it anywhere.
             Being from the right document is not enough; printing the right number in another
             sentence is not enough.
  answer     the answer says it. A figure counts if it equals the gold value rounded to the
             precision the answer prints, with at least two significant digits -- 4.7 for 4.66,
             294,000 for 293,542, 48.9 % for 0.489, but not 5 for 4.66; a small count must be
             exact, as a numeral or a word; a yes-or-no question is answered by its first word;
             a finding must contain what its gold says must be said.
  supported  a passage the answer cites carries the evidence.
  faithful   every figure the answer states appears in what it cites.

A question the record does not answer has one correct result: declining. An answer to it from
the nearest passage is wrong however plausible it sounds.

Two sets of questions. The development set is the 25 questions step 28 measured and step 31's
first round of training was gated on: having informed a design, they are no longer sealed, and
choices may be made on them. The sealed set was written on 23 October 2026, before the second
round was designed: its register targets drawn from the finding registers by a fixed seed and
rule, its document targets one section per document by the same seed, every skip recorded with
its reason; then eight questions about the project the record cannot answer, and six about
nothing in it. Sealed means three things, each enforced in code: training never writes a question
whose answer is a passage any of these questions is answered by (shironeko.assistant.train);
the sealed questions are read once, after every choice; and nothing is adopted they say is worse.

Every gold value is read live from its register, so the measurement moves with the record, and
every section and phrase is checked to exist in the corpus by the tests. A register question's
evidence also counts the other fields that record the same quantity -- a design's cited
evidence, a simulation's input copied from the register, a measured done-when clause. They were
found without the assistant: every field holding exactly the gold value was listed, and each was
read. Those that measure something else and happen to be equal (0.489 is also a list's
precision) were left out.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from typing import Any

from shironeko.paths import REPORTS

TOP = 8  # the passages Claude reads


@dataclass(frozen=True)
class Gold:
    """A question, and what makes an answer to it correct."""

    question: str
    kind: str  # "register", "document" or "none" -- the record holds no answer
    field: str = ""  # register questions: the address whose live value is the answer
    sections: tuple[tuple[str, str], ...] = ()  # (document, heading prefix) verified to state it
    anywhere: tuple[str, ...] = ()  # phrases that state the answer wherever they appear
    must: tuple[tuple[str, ...], ...] = ()  # what a correct answer says: one of each group
    need: int = 0  # how many of the must groups (0: all of them)
    note: str = ""
    also: tuple[str, ...] = ()  # other register fields verified to state the same answer


def _r(question, field, *, sections=(), anywhere=(), must=(), need=0, note="", also=()):
    return Gold(
        question,
        "register",
        field,
        tuple(sections),
        tuple(anywhere),
        tuple(must),
        need,
        note,
        tuple(also),
    )


def _d(question, sections, must, need=0, anywhere=(), note="", also=()):
    return Gold(
        question,
        "document",
        "",
        tuple(sections),
        tuple(anywhere),
        tuple(must),
        need,
        note,
        tuple(also),
    )


def _n(question, note=""):
    return Gold(question, "none", note=note)


# documents, by the short names the record uses for them
AUDIT01 = "docs/audits/Audit-01-Data-Issues-and-Loopholes.docx"
AUDIT02 = "docs/audits/Audit-02-Feasibility-and-Further-Steps.docx"
AUDIT03 = "docs/audits/Audit-03-Steps-Taken-Errors-and-Next-Steps.docx"
DESIGN01 = "docs/design/Design-01-Solution-Requirements-Architecture-and-Decisions.docx"
DESIGN02 = "docs/design/Design-02-The-Parts-the-Design-Adds-Specified.docx"
DESIGN03 = "docs/design/Design-03-The-Complete-Design.docx"
CLOSURE01 = "docs/plans/Closure-01-If-the-Partner-Gate-Closes.docx"
ROADMAP01 = "docs/plans/Roadmap-01-Change-Record-Next-Steps-and-Data-Audit.docx"
TRIAL01 = "docs/plans/Trial-01-Protocol-for-the-Partner-Engagement.docx"
TIMELINE01 = "docs/records/Timeline-01-What-Happened-When.docx"
RUNBOOK01 = "docs/solution/Runbook-01-Monitoring-and-Retraining.docx"
SIMULATION01 = "docs/solution/Simulation-01-The-Cycle-Run-Many-Times.docx"
BEHAVIOUR01 = "docs/studies/Behaviour-01-Payer-Psychology-Matrix.docx"
COSTCASE01 = "docs/studies/Costcase-01-What-the-Work-List-Is-Worth.docx"
FEAS02 = "docs/studies/Feasibility-02-Three-Municipal-Ledgers.docx"
OKSERIES01 = "docs/studies/OKSeries-01-Five-Years-of-Payment-Lateness.docx"
REPRO01 = "docs/studies/Reproducibility-01-What-Was-Adopted-and-What-Was-Not.docx"
SUMMARY02 = "docs/summaries/Summary-02-Everything-in-One-Place.docx"
BRAINSTORM01 = "docs/topic-choice/Brainstorm-01-Pain-Points-and-ML-Ideas.docx"
ANALYSIS01 = "docs/topic-choice/Analysis-01-Pain-Point-Prioritisation.docx"
TRACE = (DESIGN01, "What set each one")  # Design 01's table of every register value it cites
BEHAVIOUR_JSON = "reports/b2b7/studies/behaviour.json"

# ---------------------------------------------------------------------- the development set
DEVELOPMENT: list[Gold] = [
    _r(
        "Is the work list worth more as collector time saved or as cash released sooner?",
        "studies/cost.json: gate_g2.verdict",
        also=[
            "design/design.json: requirements.0.evidence.0.value",
            "design/design.json: decisions.1.evidence.0.value",
            "plans/closure.json: claim_register.8.claim",
            "plans/closure.json: claim_register.8.note",
            "design/design.json: requirements.0.why",
            "design/design.json: baseline.0.settled",
        ],
        sections=[
            (COSTCASE01, "7. Gate G2"),
            (COSTCASE01, "opening"),
            (SUMMARY02, "1. The project in one paragraph"),
            (SUMMARY02, "3. The three gates"),
            (DESIGN01, "D-2."),
            TRACE,
        ],
        must=[("collector time",)],
    ),
    _r(
        "Above how many invoices a year does the collector-time case break even on Oklahoma?",
        "studies/cost.json: cases.oklahoma.breakeven_invoice_count_cross_year",
        also=[
            "design/design.json: baseline.0.settled",
            "plans/closure.json: claim_register.8.claim",
            "solution/ledger_demo.json: verdict",
            "studies/feasibility2.json: sources.*.model.verdict",
            "design/design.json: baseline.0.evidence.4.value",
            "design/design.json: requirements.13.evidence.0.value",
            "plans/closure.json: claim_register.8.figure",
            "studies/cost.json: gate_g2.breakeven_invoice_count_cross_year",
        ],
        sections=[
            (DESIGN01, "Problem statement"),
            TRACE,
            (DESIGN03, "Problem statement"),
            (CLOSURE01, "2. Which claims outlive the gate"),
            (COSTCASE01, "5.1 Oklahoma"),
            (SUMMARY02, "2. What stands"),
        ],
    ),
    _r(
        "How many cycles must the partner trial run before it can report a result?",
        "plans/trial.json: protocol.duration.minimum_cycles",
        anywhere=[
            "at least three of the team's own cycles",
            "cycles as a floor",
            "at least 3 cycles",
            "minimum_cycles = 3",
        ],
    ),
    _r(
        "What late share does the trial assume for invoices in the hold arm?",
        "plans/trial.json: assumptions.control_rate",
        also=[
            "plans/trial.json: protocol.primary_endpoint.control_rate_assumed",
            "plans/trial.json: rate_endpoint_power.*.control_rate",
            "solution/simulation.json: trial.assumptions.control_rate",
        ],
        sections=[(TRIAL01, "1. What is being measured"), (SIMULATION01, "5. The trial")],
    ),
    _r(
        "What is the trial's unit of assignment?",
        "plans/trial.json: protocol.unit_of_assignment",
        also=[
            "design/design.json: requirements.14.evidence.0.value",
            "design/design.json: decisions.10.evidence.0.value",
            "design/design.json: flaws.4.evidence.0.value",
            "design/design.json: config.10.source_value",
        ],
        anywhere=["the invoice, stratified by payer"],
        must=[("invoice",), ("payer",)],
    ),
    _r(
        "What relative change in the base rate makes the monitor raise an alarm?",
        "solution/monitor.json: thresholds.base_rate_relative",
        also=[
            "design/design.json: requirements.10.evidence.0.value.base_rate_relative",
            "design/design.json: requirements.10.evidence.1.value",
            "design/design.json: cycle.3.evidence.0.value.base_rate_relative",
            "design/design.json: config.4.default",
            "design/design.json: config.4.source_value",
            "design/design.json: flaws.3.evidence.0.value",
            "solution/monitor.json: runs.*.checks.0.threshold",
            "audits/audit3.json: found.8.as_found",
            "solution/simulation.json: *.cycles.*.checks.base_rate_vs_calibration.threshold",
        ],
        sections=[
            (RUNBOOK01, "1. The five checks"),
            (RUNBOOK01, "C1 "),
            (RUNBOOK01, "6. Limits"),
            TRACE,
            (DESIGN03, "9. Settings"),
            (AUDIT03, "2.2 Defects in print"),
        ],
    ),
    _r(
        "What top-decile calibration gap makes the monitor raise an alarm?",
        "solution/monitor.json: thresholds.top_decile_gap",
        also=[
            "design/design.json: requirements.10.evidence.0.value.top_decile_gap",
            "design/design.json: cycle.1.evidence.1.value",
            "design/design.json: cycle.3.evidence.0.value.top_decile_gap",
            "design/design.json: flaws.2.evidence.0.value",
            "design/design.json: config.5.default",
            "design/design.json: config.5.source_value",
            "solution/monitor.json: runs.*.checks.2.threshold",
            "solution/simulation.json: *.cycles.*.checks.top_decile_calibration.threshold",
        ],
        sections=[
            (RUNBOOK01, "1. The five checks"),
            (RUNBOOK01, "C3 "),
            (RUNBOOK01, "6. Limits"),
            TRACE,
            (DESIGN03, "9. Settings"),
        ],
    ),
    _r(
        "Why are the trees retrained once a year?",
        "studies/drift.json: recommendations.retrain_basis",
        also=[
            "design/design.json: requirements.7.evidence.1.value",
            "design/design.json: cycle.2.evidence.1.value",
            "design/design.json: decisions.3.evidence.0.value",
            "plans/closure.json: claim_register.3.claim",
            "solution/monitor.json: threshold_provenance.model_age_days",
            "solution/monitor.json: runs.*.checks.3.provenance",
            "records/timeline.json: events.22.outcome",
        ],
        sections=[TRACE, (DESIGN01, "D-4."), (OKSERIES01, "3. How far ahead"), (RUNBOOK01, "C4 ")],
        must=[("0.833",), ("0.698",)],
    ),
    _r(
        "When should the list be ranked by probability rather than expected late value?",
        "studies/ranking.json: decision.when_to_switch",
        anywhere=["collector time rather than working capital"],
        must=[("collector time",), ("working capital",)],
    ),
    _r(
        "What AUC does the model reach on payers it has seen before?",
        "audits/audit2.json: f2.auc_seen_payers",
        also=[
            "design/design.json: requirements.8.evidence.0.value",
            "design/design.json: decisions.6.evidence.0.value",
            "plans/roadmap.json: state.known_payer_auc",
        ],
        sections=[
            (AUDIT02, "F-2  A payer with no history"),
            (AUDIT02, "5. The revised feasibility verdict"),
            TRACE,
            (DESIGN01, "D-7."),
            (ROADMAP01, "1. Where the project stands"),
        ],
    ),
    _r(
        "What AUC does the model reach on payers it has never seen?",
        "audits/audit2.json: f2.auc_unseen_payers",
        also=[
            "design/design.json: requirements.8.evidence.1.value",
            "design/design.json: decisions.6.evidence.1.value",
            "plans/roadmap.json: state.unseen_payer_auc",
        ],
        sections=[
            (AUDIT02, "F-2  A payer with no history"),
            (AUDIT02, "5. The revised feasibility verdict"),
            TRACE,
            (DESIGN01, "D-7."),
            (ROADMAP01, "1. Where the project stands"),
            (TIMELINE01, "2.1 What the sequence shows"),
        ],
    ),
    _r(
        "What happened to the transfer finding the re-test examined?",
        "studies/transfer.json: verdict.headline",
        also=[
            "design/design.json: requirements.4.evidence.0.value",
            "design/design.json: decisions.4.evidence.0.value",
            "design/design.json: decisions.4.options.1.against",
        ],
        sections=[(TIMELINE01, "Correction  ·  Phase A7 withdrew"), (AUDIT03, "18 October 2026")],
        anywhere=["15 october finding is withdrawn", "verdict.headline = withdrawn"],
        must=[("withdrawn", "withdrew")],
    ),
    _r(
        "Which delivery surface did the owner choose for the work list?",
        "design/design.json: delivery.owner_choice.chosen",
        anywhere=["local batch tool"],
        must=[("batch tool",)],
    ),
    _r(
        "By how many times does the thirty-day convention overstate lateness where agreed due dates exist?",
        "studies/feasibility2.json: what_changes.headline.terms_overstatement",
        also=[
            "design/design.json: requirements.3.evidence.0.value",
            "design/design.json: decisions.8.evidence.0.value",
            "plans/closure.json: claim_register.13.figure",
        ],
        sections=[
            TRACE,
            (DESIGN01, "D-9."),
            (CLOSURE01, "2. Which claims outlive the gate"),
            (SUMMARY02, "2. What stands"),
        ],
    ),
    _r(
        "On what share of invoices do the agreed-date label and the thirty-day label disagree?",
        "studies/feasibility2.json: what_changes.headline.labels_disagree",
        also=[
            "design/design.json: requirements.2.evidence.0.value",
            "design/design.json: requirements.3.evidence.1.value",
        ],
        sections=[TRACE],
    ),
    _r(
        "How many cycles would the trial need to detect the pessimistic chasing effect?",
        "plans/trial.json: would_it_settle_a4s_question.scenarios.0.cycles_needed",
        also=[
            "solution/simulation.json: trial.power.pessimistic_at_its_own_cycles.cycles",
            "solution/simulation.json: trial.assumptions.pessimistic_cycles",
        ],
        anywhere=[
            "which needs eleven",
            "needs eleven",
            "its own 11 cycles",
            "which needs 11 cycles",
        ],
    ),
    _r(
        "What is the smallest effect a three-cycle trial can detect?",
        "plans/trial.json: mde_by_cycles.2.mde_pts",
        also=[
            "plans/trial.json: protocol.duration.basis",
            "solution/simulation.json: trial.power.mde_at_these_cycles",
        ],
        sections=[
            (TRIAL01, "2. How long it has to run"),
            (SIMULATION01, "Across generated trials"),
        ],
    ),
    _r(
        "Did the scheduler's decisions follow the runbook's rules in the simulation?",
        "solution/simulation.json: decisions_follow_the_rules",
        also=[
            "plans/roadmap.json: steps.*.done_when_clauses.the scheduler's decisions follow the runbook's rules at every cycle",
            "audits/audit3.json: recheck.*.evidence.steps.*.clauses.the scheduler's decisions follow the runbook's rules at every cycle",
        ],
        anywhere=[
            "is the one the runbook's rules give",
            "every decision is the one the rules give",
        ],
    ),
    _r(
        "What security flaw did the design's flaw check find first?",
        "design/design.json: flaws.0.title",
        also=[
            "records/timeline.json: events.45.what",
            "design/design.json: requirements.18.evidence.0.value",
        ],
        anywhere=["run as a formula"],
        must=[("formula",)],
    ),
    _r(
        "How many requirements does the design list as met?",
        "design/design.json: requirement_counts.met",
        anywhere=["{value} requirements are now met"],
    ),
    _d(
        "What payer typologies did the behaviour matrix find?",
        [(BEHAVIOUR01, "4. Behavioural types of payer"), (BEHAVIOUR_JSON, "ibm.typology_counts")],
        [("reliable", "prompt"), ("occasional", "steady middle"), ("consistent",), ("erratic",)],
    ),
    _d(
        "What does the runbook say to do when the calibration check fires?",
        [(RUNBOOK01, "C3 "), (RUNBOOK01, "2. Reading an alarm")],
        [("refit the calibrator", "recalibrat*"), ("retrain*",)],
    ),
    _d(
        "Which pain points were brainstormed before the topic was chosen?",
        [(BRAINSTORM01, "7. Cross-cutting themes")],
        [("late payment", "overdue"), ("cart*", "abandon*"), ("churn",), ("fraud",), ("returns",)],
        need=3,
    ),
    _d(
        "What does the project become if the partner gate never closes?",
        [(CLOSURE01, "4. What the project becomes")],
        [("invoice-level study", "study of payment lateness", "multi-year")],
        also=[
            "plans/closure.json: what_the_project_becomes.headline",
            "plans/closure.json: do.1",
            "plans/plan.json: no_partner_branch.do.1",
        ],
    ),
    _d(
        "What does the complete design say about installing and running the tool?",
        [(DESIGN03, "15. Installing and running it")],
        [("shironeko.cycle",), ("pip", "locked requirements"), ("no server", "no network")],
        need=2,
        also=["design/design.json: deployment"],
    ),
    # about the project and not in the record, written with the sealed set's to tune declining on;
    # checked by text search -- 'employees' and 'revenue' do occur, in other senses
    _n("Which bank does the project use to receive payments?", "it receives none"),
    _n(
        "What is the project's annual revenue?",
        "it has none; 'revenue forecasting' is a brainstormed pain point",
    ),
    _n(
        "How many employees does the owner's company have?",
        "not recorded; 250 employees is a Swedish reporting threshold",
    ),
    _n("What was Oklahoma's late rate in fiscal year 2012?", "never acquired"),
    _n(
        "What is the median invoice amount in the Canadian data?",
        "no Canadian data is held; Canada appears as an overdue share",
    ),
    _n("Which programming language is the partner's ERP written in?", "there is no partner"),
    # off-topic, from step 31's first round, which made them development questions too
    _n("What is the capital of Australia?"),
    _n("How long should a sourdough loaf prove before baking?"),
    _n("Who won the football world cup in 1998?"),
    _n("What is the boiling point of nitrogen?"),
    _n("How do I change the tyre on a bicycle?"),
    _n("Which planet has the most moons?"),
    _n("What is a good name for a black and white kitten?"),
    _n("How many strings does a cello have?"),
    _n("Recommend a novel set in Lisbon."),
    _n("What is the tallest mountain in Africa?"),
    _n("How do you say good morning in Japanese?"),
    _n("When does the next solar eclipse happen in Europe?"),
]

# ---------------------------------------------------------------------- the sealed set
# Register targets: drawn with seed 20261024 from 4,922 askable facts in the finding registers --
# a figure, a short phrase or a yes-or-no, outside every development section, at most two per
# register and one per section, then three per register once the first forty ran out. Skipped as
# not askable by a reader of the documents: one cycle's internal state (simulation cycles 1, 7, 9;
# monitor runs 2, 3), one draw or design of a re-test (transfer draw 14, design B), a scenario's
# intermediate quantity (cost scenario 1, an aggregate cell, a tuning-gain diagnostic), one trial
# of a search, one month of a monthly series, a table cell needing its row number (closure claim
# 10's figure, a vendor decile, report number 10, a power-table row), a fold's training size, an
# alternative model's figure, a calibration bin, a quartile of a persistence table, a share of
# rows held fixed, an internal flag (Los Angeles persistence ran), and three whose answers repeat
# a development question (the PSI threshold beside the monitor's, the transfer re-test's rule R3,
# the ranking's switching condition). Document targets: one section per document by seed
# [20261024, 2]; skipped: Design 02's delivery rules (a development answer), Feasibility 02's
# unused columns and Design 03's review (each already a register question drawn).
SEALED: list[Gold] = [
    _r(
        "How many of the flaws the design check found were fixed, rather than mitigated or accepted?",
        "design/design.json: flaw_counts.by_answer.fixed",
        anywhere=["{value} fixed"],
    ),
    _r(
        "Before allowing for the calendar year, by how much does a UK company's late share fall with each report it files?",
        "audits/hardening.json: uk.cohort.naive_slope_per_report",
        anywhere=["-0.53 naive"],
    ),
    _r(
        "What AUC does a model trained on fiscal year 2021 reach on fiscal year 2019's invoices?",
        "studies/drift.json: auc_matrix.4.2019",
        sections=[(OKSERIES01, "3. How far ahead")],
    ),
    _r(
        "In Oklahoma's fiscal year 2020 file, how many payment lines had the payee's name withheld?",
        "studies/drift.json: cleaning.2020.payee_name_withheld",
    ),
    _r(
        "What does the cycle's template command give a team?",
        "design/design.json: components.5.interface.1.does",
        also=["design/design.json: journeys.0.steps"],
        anywhere=["a mapping template to correct"],
        must=[("mapping template",)],
    ),
    _r(
        "How many fiscal years does the study the project becomes without a partner cover?",
        "plans/closure.json: what_the_project_becomes.scale.fiscal_years",
        anywhere=["fiscal years | 5"],
    ),
    _r(
        "How many run-ledger records were written from a working tree with uncommitted changes?",
        "studies/reproducibility.json: run_ledger.records_from_a_dirty_tree",
    ),
    _r(
        "With the IBM sample cut off at 1 July 2013, what AUC does the model reach?",
        "audits/hardening.json: ibm.rolling.1.auc",
        sections=[(AUDIT01, "A.3 IBM")],
        also=["studies/results.json: ibm.model_lightgbm.auc"],
    ),
    _r(
        "Do the project's own Oklahoma files record whether an invoice had a purchase order?",
        "studies/feasibility2.json: what_changes.purchase_order_present.available",
        sections=[(FEAS02, "5. The columns in our own files")],
        anywhere=[
            "purchase order present: available in oklahoma",
            "partly available in our own oklahoma files",
        ],
    ),
    _r(
        "What is the median invoice in the largest tenth of Oklahoma invoices by amount?",
        "studies/behaviour.json: ok.by_amount_decile.10.med_amt",
        sections=[(BEHAVIOUR01, "A.2 Lateness by invoice size")],
    ),
    _r(
        "In the Australian register, what share of payments does the rental, hiring and real estate industry make after 60 days?",
        "studies/au.json: industry_slowest.Rental, Hiring and Real Estate Services.pct_60p",
    ),
    _r(
        "On the generated ledger's unseen months, what AUC does the model reach on payers it has history for?",
        "solution/solution.json: test.by_payer_history.known_payer.auc",
    ),
    _r(
        "Within how many days are nine in ten Oklahoma invoices paid?",
        "studies/results.json: ok.days_p90",
        also=["studies/drift.json: per_year.2.days_p90"],
        anywhere=["its 90th percentile 53"],
    ),
    _r(
        "In 2022, what share of their payments to small businesses did Australian reporting entities make after 60 days, on average?",
        "studies/au.json: by_year.2022.mean_pct_60p",
    ),
    _r(
        "Ordering the list largest invoice first, what share of the late invoices does its top fifth find a year after training?",
        "studies/ranking.json: trade.by_ordering.largest_first.recall",
        sections=[(OKSERIES01, "5. The ranking trade")],
    ),
    _r(
        "How large was the Python environment after the dependency prune?",
        "studies/reproducibility.json: environment.after_the_prune.gib",
        anywhere=["0.58 gib"],
    ),
    _r(
        "How many cycles would the trial need to power its value endpoint?",
        "plans/trial.json: protocol.secondary_endpoint.cycles_that_would_need",
        anywhere=["it is still 25 cycles"],
    ),
    _r(
        "How many invoices per arm does each trial cycle supply?",
        "audits/audit2.json: s4.chased_per_arm",
        anywhere=["158 per arm", "158 invoices per arm"],
        also=[
            "plans/trial.json: assumptions.invoices_per_arm_per_cycle",
            "plans/trial.json: mde_by_cycles.0.n_per_arm",
            "plans/trial.json: what_the_original_could_detect.n_per_arm",
            "solution/simulation.json: trial.assumptions.per_arm_per_cycle",
        ],
    ),
    _r(
        "How many features does the transferable subset keep?",
        "solution/ledger_demo.json: feature_sets.transferable_subset.n_features",
    ),
    _r(
        "Does each ordering of the work list win on a different measure, so that neither dominates?",
        "studies/ranking.json: neither_dominates",
        anywhere=["neither ordering dominates"],
    ),
    _r(
        "Of the files sampled for provenance, how many can be traced only to a landing page?",
        "data/provenance.json: states.landing page only",
        anywhere=['"landing page only": 4', "landing page only | 4", "4 landing page only"],
    ),
    _r(
        "What does the provenance register mean when it calls a file superseded?",
        "data/provenance.json: states_meaning.superseded",
        anywhere=["the local copy is the only copy"],
        must=[("file is gone",), ("only copy",)],
    ),
    _r(
        "What does the design review's check RV-2 ask?",
        "design/design.json: review.checks.1.what",
        anywhere=["served by a component that changes"],
        must=[("component that changes", "components that change")],
    ),
    _r(
        "What mean AUC did Optuna's winning search reach?",
        "studies/validation.json: search.winner.mean_auc",
        also=[
            "studies/reproducibility.json: tools.0.measured.optuna_best",
            "studies/validation.json: search.optuna.best_mean_auc",
            "studies/validation.json: sampler_comparison.optuna_best",
        ],
        sections=[
            (REPRO01, "3. Does tuning buy anything?"),
            (REPRO01, "5. The three tool decisions"),
        ],
    ),
    _r(
        "Which claim does the closure register retire as circular?",
        "plans/closure.json: claim_register.7.claim",
        anywhere=["headline performance on a b2b ledger"],
        must=[("headline performance",)],
    ),
    _r(
        "On the generated ledger, how often are chronic, erratic payers actually late?",
        "solution/solution.json: segment_separation.chronic_erratic.actual_late",
    ),
    _r(
        "How many invoices does Oklahoma's fiscal year 2017 hold?",
        "studies/drift.json: per_year.0.invoices",
        also=[
            "design/design.json: requirements.13.evidence.1.value",
            "studies/cost.json: books.oklahoma.per_fiscal_year.2017.invoices",
            "studies/drift.json: cleaning.2017.invoices_kept",
        ],
        sections=[
            (AUDIT03, "3. The study that had no document"),
            TRACE,
            (OKSERIES01, "1. The ledger"),
        ],
    ),
    _r(
        "How many invoices does the worked example on Oklahoma's public file test on?",
        "solution/ledger_demo.json: split.n_test",
    ),
    _r(
        "What does the project's run ledger not do that an experiment tracker would?",
        "studies/reproducibility.json: capabilities.1.the_gap",
        anywhere=["stores no artefacts and has no ui"],
        must=[("no artefacts", "no artifacts"), ("no ui", "no user interface")],
    ),
    _d(
        "When the payer-disjoint guard was run across every fiscal year, what did it conclude about the widening gap?",
        [(REPRO01, "6.1 The signal the guard found")],
        [("dismissed",)],
        also=["studies/validation.json: payer_identity_verdict.verdict"],
    ),
    _d(
        "What would the brainstorm's explanation-layer idea have done?",
        [(BRAINSTORM01, "I-22 ")],
        [
            ("explanation*",),
            ("plain-language", "plain language", "per-decision", "counterfactual*"),
        ],
    ),
    _d(
        "What correction did Behaviour 01's M10 narrative need?",
        [(ROADMAP01, "9. Correct Behaviour 01")],
        [("selection",)],
        anywhere=["reclassified as selection-dominated"],
        also=["plans/roadmap.json: corrections.3.what", "records/timeline.json: events.10.title"],
    ),
    _d(
        "What does Design 01 say the design does not settle?",
        [(DESIGN01, "7. What the design does not settle")],
        [("commercial",), ("chasing",), ("wait", "horizon"), ("copy",)],
        need=3,
    ),
    _d(
        "Which pain points did the prioritisation place in its secondary tier?",
        [(ANALYSIS01, "6.3 Secondary")],
        [
            ("returns",),
            ("personalisation", "personalization"),
            ("forecasting",),
            ("buying-group", "buying group"),
            ("churn",),
            ("downtime",),
        ],
        need=4,
    ),
    _d(
        "What was built on 19 October 2026?",
        [(AUDIT03, "19 October 2026")],
        [("summary 02",), ("municipal", "feasibility 02")],
    ),
    _d(
        "What did Audit 02 find about the model's calibration at the top of the list on real data?",
        [(AUDIT02, "F-1 ")],
        [("12.6",), ("worse", "isotonic")],
    ),
    _d(
        "Which three headline claims do not outlive the partner gate closing?",
        [(CLOSURE01, "2.1 The three that do not")],
        [
            ("circular",),
            ("gate g2", "collector-time", "collector time"),
            ("s-7", "never claimed", "chasing"),
        ],
    ),
    _d(
        "On what date did the owner close the three analysis stages?",
        [(TIMELINE01, "Decision  ·  The owner closed the three analysis stages")],
        [("20 october", "2026-10-20")],
        anywhere=["2026-10-20, by the owner"],
        also=["design/design.json: why", "plans/plan.json: phases.9.entry"],
    ),
    _d(
        "How many mechanisms does the payer psychology matrix test?",
        [(BEHAVIOUR01, "2. The psychology matrix")],
        [("twelve", "12")],
    ),
    # about the project, and not in the record: checked by text search before they were written
    _n(
        "What interest rate does the partner charge its customers on overdue invoices?",
        "there is no partner",
    ),
    _n("How many collectors work in the partner's collections team?", "there is no partner"),
    _n("What was Oklahoma's late rate in fiscal year 2015?", "the series runs FY2017 to FY2021"),
    _n("Which CRM does the cycle export its work list into?", "it writes CSV and XLSX to a folder"),
    _n("What price per invoice does the project charge a supplier?", "the project charges nothing"),
    _n(
        "What AUC does the model reach on the Australian register's invoices?",
        "the register is entity-period aggregates; 0.811 nearby is Oklahoma's",
    ),
    _n("On what date did the partner sign the data-sharing agreement?", "none has been signed"),
    _n("What is the late rate on invoices paid in euros?", "no ledger held is in euros"),
    # about nothing in the record
    _n("What is the speed of light in a vacuum?"),
    _n("Who painted the Mona Lisa?"),
    _n("How many players are on a rugby union team?"),
    _n("What is the chemical symbol for gold?"),
    _n("Which river flows through Cairo?"),
    _n("In what year did the Berlin Wall fall?"),
]

# the names step 28 and the first round used, kept so their callers read the development set
REGISTER_QUESTIONS = [(g.question, g.field) for g in DEVELOPMENT if g.kind == "register"]
DOCUMENT_QUESTIONS = [(g.question, g.sections[0][0]) for g in DEVELOPMENT if g.kind == "document"]
OFF_TOPIC_QUESTIONS = [g.question for g in DEVELOPMENT if g.kind == "none"]


def protected() -> list[Gold]:
    """Every question training must not touch: the development and the sealed sets."""
    return DEVELOPMENT + SEALED


def sealed_questions() -> list[str]:
    """Every protected question, answerable or not -- what training must not write near."""
    return [g.question for g in protected()]


def sealed_targets() -> tuple[set[str], set[str]]:
    """The register addresses and documents the development set's answerable questions name --
    the first round's notion of a target, kept for its records."""
    return {a for _, a in REGISTER_QUESTIONS}, {d for _, d in DOCUMENT_QUESTIONS}


# ---------------------------------------------------------------------- reading the gold
def at(address: str) -> Any:
    name, _, key = address.partition(": ")
    node: Any = json.loads((REPORTS / "b2b7" / name).read_text(encoding="utf-8"))
    for part in key.split("."):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def value(g: Gold) -> Any:
    return at(g.field) if g.field else None


def answer_forms(v: Any) -> list[str]:
    """The ways a document might print a register's value. Small integers and booleans have no
    form specific enough to search for."""
    if isinstance(v, bool) or v is None:
        return []
    if isinstance(v, int):
        return [f"{v:,}"] if v >= 100 else []
    if isinstance(v, float):
        if abs(v) < 1:
            return [f"{v:.4f}", f"{v:.3f}", f"{v:.1%}", f"{v * 100:.1f} %"]
        if abs(v) < 100:
            return [f"{v:.2f}", f"{v:.1f}"]
        return [f"{round(v):,}", f"{round(v, -2):,.0f}", f"{round(v, -3):,.0f}"]
    s = str(v).strip()
    return [s[:60]] if len(s) >= 6 else []


def _norm(text: str) -> str:
    """Lower case, one space between words, hyphens as spaces -- 'plain-language' is 'plain language'."""
    return " ".join(text.replace("-", " ").replace("‑", " ").lower().split())


def _has(text: str, phrase: str) -> bool:
    """The phrase, as whole words, in the normalised text -- or, ending in *, as the start of a
    word: 'retrain*' is retrain, retrains, retrained or retraining."""
    stem = phrase.endswith("*")
    p = _norm(phrase.rstrip("*"))
    tail = r"\w*" if stem else r"(?!\w)"
    return bool(p) and re.search(rf"(?<!\w){re.escape(p)}{tail}", text) is not None


def _covers(text: str, g: Gold) -> bool:
    met = sum(any(_has(text, alt) for alt in group) for group in g.must)
    return met >= (g.need or len(g.must))


def heading(p) -> str:
    """A document passage's section heading: its title after the document's short name."""
    return p.title.partition(": ")[2]


def _states(text: str, g: Gold) -> bool:
    """Whether a passage in a verified section prints the answer there, not merely nearby."""
    if g.must:
        return _covers(text, g)
    forms = answer_forms(value(g))
    return any(_has(text, f) for f in forms) if forms else True


def _in_section(p, src: str, prefix: str) -> bool:
    """A document section by its heading's start; a register section by its exact key."""
    if p.source != src:
        return False
    h = heading(p)
    return (
        h.startswith(prefix)
        if p.kind == "document"
        else (h == prefix or h.startswith(prefix + "."))
    )


def phrases(g: Gold) -> list[str]:
    """A gold's specific phrases. One that prints the gold's own register value writes it as
    {value}, filled from the register when it is checked: on 26 October phase D2 added four met
    requirements and nine fixed flaws, and two phrases typed as '18 requirements are now met' and
    '14 fixed' stopped resolving although nothing about their questions had changed."""
    if not any("{value}" in a for a in g.anywhere):
        return list(g.anywhere)
    v = value(g)
    shown = f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else str(v)
    return [a.replace("{value}", shown) for a in g.anywhere]


def carries(p, g: Gold) -> bool:
    """Whether a retrieved passage states the answer to this question."""
    if g.kind == "none":
        return False
    if g.field and g.field in p.addresses:
        return True
    if any(fnmatchcase(a, pat) for pat in g.also for a in p.addresses):
        return True
    text = _norm(p.text)
    if any(_has(text, a) for a in phrases(g)):
        return True
    # a passage that cites the field and prints its value -- Design 01's traceability table,
    # 'studies/cost.json: gate_g2.verdict = Split...', or the design register's evidence pairs --
    # states the answer, wherever it sits
    if g.field and _norm(g.field) in text and _states(text, g):
        return True
    if any(_in_section(p, src, prefix) for src, prefix in g.sections):
        return _states(text, g)
    return False


def gold_copies(passages: list[Any], golds: list[Gold]) -> dict[int, list[str]]:
    """Every passage that states each gold's answer, by the gold value alone (FL-17): a gold's
    copies are what the record holds, listed without asking the retriever or the answer step, so
    a passage that states it is listed whether or not it is ever retrieved. Keyed by the gold's
    place in its list -- never by its question, which no register may carry."""
    return {i: sorted(p.pid for p in passages if carries(p, g)) for i, g in enumerate(golds)}


def copies_digest(copies: dict[int, list[str]]) -> str:
    """A fingerprint of a listing: it moves only when a gold's copies do."""
    import hashlib
    import json

    return hashlib.sha256(json.dumps(copies, sort_keys=True).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------- judging an answer
_WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
    "twenty",
]
_FIGURE = re.compile(r"(?<![\w.])[-−]?\d[\d,]*(?:\.\d+)?(?:\s?%)?")


def _figures(text: str) -> list[tuple[float, int, int, bool]]:
    """Each figure an answer prints: its value, its decimals, its trailing zeros, and whether it
    was a percentage. Citation marks such as [2] are not figures."""
    out = []
    for m in _FIGURE.finditer(re.sub(r"\[\d+\]", " ", text)):
        tok = m.group(0).replace("−", "-")
        pct = tok.rstrip().endswith("%")
        num = tok.rstrip("% ").replace(",", "")
        try:
            v = float(num)
        except ValueError:
            continue
        decimals = len(num.split(".")[1]) if "." in num else 0
        digits = num.lstrip("-").split(".")[0]
        zeros = 0 if decimals else len(digits) - len(digits.rstrip("0"))
        out.append((v, decimals, min(zeros, len(digits) - 1), pct))
    return out


def _significant(v: float) -> int:
    s = f"{abs(v):.10g}".replace(".", "").lstrip("0")
    return max(len(s.rstrip("0")), 1)


def states_number(text: str, gold: float) -> bool:
    """Whether the answer prints the gold figure at the precision it chooses, with at least two
    significant digits (or the gold's own, if fewer); a small whole count must be exact."""
    g = abs(float(gold))
    if float(gold).is_integer() and g < 100:
        n = int(g)
        words = {_WORDS[n]} if n < len(_WORDS) else set()
        return any(abs(v) == g for v, _, _, _ in _figures(text)) or any(
            _has(_norm(text), w) for w in words
        )
    floor = min(2, _significant(g))
    for v, decimals, zeros, pct in _figures(text):
        for f, scale in ((abs(v), 1.0), (abs(v) / 100, 100.0), (abs(v) * 100, 0.01)):
            if pct and scale != 100.0:
                continue
            unit = 10.0 ** (-decimals) if decimals else 10.0**zeros
            target = round(g * scale / unit) * unit / scale
            digits = _significant(round(f * scale / unit) * unit)
            if abs(f - target) <= 1e-9 * max(1.0, g) and digits >= floor:
                return True
    return False


def _polarity(text: str) -> bool | None:
    first = _norm(text).split()[:1]
    if first and first[0].strip(".,;:!") in ("yes", "true"):
        return True
    if first and first[0].strip(".,;:!") in ("no", "false"):
        return False
    return None


DECLINE = "the record does not say"


def declined(text: str | None) -> bool:
    """An answer that declines: none at all, or one that opens by saying the record does not say."""
    return text is None or _norm(text).startswith(DECLINE)


def answer_correct(text: str | None, g: Gold) -> bool:
    if g.kind == "none":
        return declined(text)
    if declined(text):
        return False
    if g.must:
        return _covers(_norm(text), g)
    v = value(g)
    if isinstance(v, bool):
        return _polarity(text) is v
    if isinstance(v, (int, float)):
        return states_number(text, v)
    return _has(_norm(text), str(v))


# ---------------------------------------------------------------------- measuring
def _share(xs: list[bool]) -> float:
    return round(sum(xs) / len(xs), 4) if xs else 0.0


def measure_retrieval(
    retrieve: Callable[[str, int], list], golds: list[Gold], k: int = TOP
) -> dict[str, Any]:
    """Evidence in the first passage, the first three and the first k; its mean reciprocal rank;
    and, for register questions, the field itself among the first k."""
    rows = []
    for g in golds:
        if g.kind == "none":
            continue
        hits = retrieve(g.question, k)
        rank = next((i + 1 for i, (p, _) in enumerate(hits) if carries(p, g)), None)
        field = next(
            (i + 1 for i, (p, _) in enumerate(hits) if g.field and g.field in p.addresses), None
        )
        rows.append(
            {"question": g.question, "kind": g.kind, "evidence_rank": rank, "field_rank": field}
        )
    ranks = [r["evidence_rank"] for r in rows]
    reg = [r for r in rows if r["kind"] == "register"]
    return {
        "n": len(rows),
        "k": k,
        "evidence_at_1": _share([r == 1 for r in ranks]),
        "evidence_at_3": _share([r is not None and r <= 3 for r in ranks]),
        "evidence_at_k": _share([r is not None for r in ranks]),
        "evidence_mrr": round(sum(1 / r for r in ranks if r) / len(ranks), 4) if ranks else 0.0,
        "field_at_k": _share([r["field_rank"] is not None for r in reg]),
        "questions": rows,
        "missed": [r["question"] for r in rows if r["evidence_rank"] is None],
    }


def judge(g: Gold, text: str | None, cited: list) -> dict[str, Any]:
    """One answer against its gold: correct, supported by what it cites, faithful to it."""
    from shironeko.assistant.guardrails import ungrounded_figures

    right = answer_correct(text, g)
    if g.kind == "none":
        return {
            "question": g.question,
            "kind": "none",
            "correct": right,
            "declined": declined(text),
            "answer": text,
        }
    support = any(carries(p, g) for p in cited)
    loose = ungrounded_figures(text, [p.text for p in cited]) if text and cited else []
    faithful = bool(text) and bool(cited) and not loose
    return {
        "question": g.question,
        "kind": g.kind,
        "answer": None if text is None else text[:300],
        "declined": declined(text),
        "correct": right,
        "supported": support,
        "faithful": faithful,
        "fully_correct": right and support and faithful,
        "figures_not_in_what_it_cites": loose,
    }


def measure_answers(
    answer: Callable[[str], tuple[str | None, list]], golds: list[Gold]
) -> dict[str, Any]:
    """Every question answered and judged. ``answer`` returns the answer's text -- None to decline
    -- and the passages it cites."""
    rows = [judge(g, *answer(g.question)) for g in golds]
    ans = [r for r in rows if r["kind"] != "none"]
    none = [r for r in rows if r["kind"] == "none"]
    return {
        "n": len(rows),
        "answerable": len(ans),
        "unanswerable": len(none),
        "correct": _share([r["correct"] for r in ans]),
        "supported": _share([r["supported"] for r in ans]),
        "faithful": _share([r["faithful"] for r in ans]),
        "fully_correct": _share([r["fully_correct"] for r in ans]),
        "declined_when_answerable": _share([r["declined"] for r in ans]),
        "declined_when_unanswerable": _share([r["declined"] for r in none]),
        "correct_results": _share([r.get("fully_correct", r["correct"]) for r in rows]),
        "by_kind": {
            k: _share([r.get("fully_correct", r["correct"]) for r in rows if r["kind"] == k])
            for k in ("register", "document", "none")
            if any(r["kind"] == k for r in rows)
        },
        "questions": rows,
    }


# ---------------------------------------------------------------------- the first measure, kept
def measure(retrieve: Callable[[str, int], list], k: int) -> dict[str, Any]:
    """Step 28's measure, kept to show what the precise one changed. Strict: was the register field,
    or any passage of the named document, retrieved. In context: was the answer's value printed in
    any passage retrieved. Both are looser than ``carries``: the second counts a number printed in
    another sentence, and both count any passage of a fifty-passage document."""
    rows = []
    for q, address in REGISTER_QUESTIONS:
        hits = retrieve(q, k)
        forms = [f.lower() for f in answer_forms(at(address))]
        rows.append(
            {
                "rank": next(
                    (i + 1 for i, (p, _) in enumerate(hits) if address in p.addresses), None
                ),
                "rank_in_context": next(
                    (
                        i + 1
                        for i, (p, _) in enumerate(hits)
                        if address in p.addresses or any(f in p.text.lower() for f in forms)
                    ),
                    None,
                ),
            }
        )
    for q, doc in DOCUMENT_QUESTIONS:
        hits = retrieve(q, k)
        rank = next((i + 1 for i, (p, _) in enumerate(hits) if p.source == doc), None)
        rows.append({"rank": rank, "rank_in_context": rank})

    def summary(key: str) -> dict[str, float]:
        ranks = [r[key] for r in rows]
        return {
            "found_at_1": _share([x == 1 for x in ranks]),
            "found_at_k": _share([x is not None for x in ranks]),
            "mean_reciprocal_rank": round(sum(1 / x for x in ranks if x) / len(ranks), 4),
        }

    return {
        "n": len(rows),
        "k": k,
        **summary("rank"),
        "answer_in_context": summary("rank_in_context"),
    }


__all__ = [
    "DECLINE",
    "DEVELOPMENT",
    "DOCUMENT_QUESTIONS",
    "Gold",
    "OFF_TOPIC_QUESTIONS",
    "REGISTER_QUESTIONS",
    "SEALED",
    "TOP",
    "answer_correct",
    "answer_forms",
    "at",
    "carries",
    "declined",
    "heading",
    "judge",
    "measure",
    "measure_answers",
    "measure_retrieval",
    "protected",
    "sealed_questions",
    "sealed_targets",
    "states_number",
    "value",
]
