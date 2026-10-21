# ruff: noqa: E501
"""Design 01: the solution the analysis stages hand over to, and the decisions that shape it.

On 20 October 2026 the owner closed problem statement, data planning and requirement analysis.
This is the design those stages hand over to -- steps 18 to 20 of the roadmap, the first of the
design stage. It designs the product the evidence supports rather than the one the project set
out imagining: a collections work list a finance team runs on its own ledger, sold as collector
time saved rather than cash released, that measures whether its own advice works.

Three registers, each checkable:

  requirements  what the design must meet, each addressed to the field that set it, and the
                test that proves it where it is already met
  components    the parts of the operating cycle, each mapped to the module that implements it
                or marked new, and the requirements each one serves
  decisions     each choice the design makes: the options weighed, the measurement that chose
                between them, and what would reverse it

Every figure is an address -- "studies/cost.json: gate_g2.edge_cross_year_stale" -- resolved
here and stored beside its address, so a test can resolve it again and a changed measurement
either moves the design or fails it, the way Closure 01's claims do. What is typed is the
reasoning, and the reasoning says which measurement it rests on.

Most of the cycle exists. Of the ten components, six are modules this project already tests;
what the design adds is the part a research pipeline never needed -- running the same thing
every week on somebody's live book, remembering what it said, and finding out whether acting on
it changed anything.

Writes reports/b2b7/design/design.json and reports/figures/b2b7/design/design1_architecture.png.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
"""

from __future__ import annotations

import ast
import importlib
import json
import re
import time
from datetime import date
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from shironeko.data.ledger_schema import (  # noqa: E402
    LEDGER_SCHEMA,
    derivable_names,
    optional_names,
    required_names,
)
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS  # noqa: E402
from shironeko.runs import record as log_run  # noqa: E402

OUT = REPORTS / "b2b7"
FIG = FIGURES / "b2b7"

# --------------------------------------------------------------------------- addresses

_CACHE: dict[str, Any] = {}


def at(address: str) -> Any:
    """Resolve an address to what it names.

        "studies/cost.json: gate_g2.verdict"              a field in a report
        "module: shironeko.models.worklist.MIN_HISTORY"   a constant in the package
        "test: tests/library/test_leakage.py::test_x"     whether that test exists
        "doc: Runbook-01"                                 whether that document is built
        "scan: network"                                   the cycle's code that imports a
                                                          network library -- empty, it should be

    A register field is the measurement; a constant is the code that acts on it; a test is the
    proof that the code does what the requirement says; a scan is a property of the code read
    off the code. All five are checkable, which is the only property an address needs.
    """
    kind, _, rest = address.partition(":")
    kind, rest = kind.strip(), rest.strip()
    if kind == "module":
        mod, _, name = rest.rpartition(".")
        return getattr(importlib.import_module(mod), name)
    if kind == "test":
        path, _, func = rest.partition("::")
        tree = ast.parse((PROJECT_ROOT / path).read_text(encoding="utf-8"))
        return any(isinstance(n, ast.FunctionDef) and n.name == func for n in tree.body)
    if kind == "doc":
        return any((PROJECT_ROOT / "docs").rglob(f"{rest}-*.docx"))
    if kind == "scan":
        if rest != "network":
            raise ValueError(f"no scan called {rest!r}")
        return network_scan()
    if kind not in _CACHE:
        _CACHE[kind] = json.loads((OUT / kind).read_text(encoding="utf-8"))
    node = _CACHE[kind]
    for part in rest.split("."):
        if part:
            node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def _brief(v: Any) -> Any:
    """What is stored beside an address: the value, shortened if it is a long text or a table."""
    if isinstance(v, str) and len(v) > 400:
        return v[:397] + "..."
    if isinstance(v, (dict, list)) and len(json.dumps(v, default=str)) > 400:
        return f"<{type(v).__name__} of {len(v)}>"
    return v


def resolve(addresses: list[str]) -> list[dict]:
    return [{"address": a, "value": _brief(at(a))} for a in addresses]


# --------------------------------------------------------------------------- requirements
#
# What the design must meet. The analysis stages produced these, but scattered across a
# roadmap, three audits, a cost case, a trial protocol and the docstrings of the code that
# already meets some of them. Consolidating them is the hand-off from requirement analysis to
# design, and the first thing a design has to be checked against.
#
# status: met (code exists and a test proves it), to design (this design has to meet it), or
# waits on a partner (no amount of design work can).

REQUIREMENTS = [
    {
        "id": "R-1",
        "kind": "function",
        "need": "Rank a ledger's open invoices so that a collections team working from the top reaches the most invoices that will be paid late.",
        "why": "The cost case found the product pays as collector time saved, not as cash released, and the ranking study's own switching condition says that buyer is served by ordering on probability.",
        "evidence": [
            "studies/cost.json: gate_g2.verdict",
            "studies/ranking.json: decision.when_to_switch",
        ],
        "status": "met",
        "met_by": ["src/shironeko/models/worklist.py"],
        "proven_by": [
            "test: tests/library/test_solution.py::test_the_list_can_be_ranked_on_either_objective"
        ],
        "note": "build_worklist already ranks either way; the product's default is decision D-2.",
    },
    {
        "id": "R-2",
        "kind": "data",
        "need": "Accept any ledger export that carries an invoice id, a payer id, an invoice date and an amount; derive what can be derived; report every assumption with what it costs.",
        "why": "A schema that required the fields the model would most like to have would reject every export in existence. The generic schema is the shape a supplier can actually be asked to meet.",
        "evidence": [
            "plans/closure.json: startable_now.the_four_pieces.0.why",
            "module: shironeko.data.ledger_schema.WRITE_OFF_HORIZON_DAYS",
        ],
        "status": "met",
        "met_by": ["src/shironeko/data/ledger_schema.py", "src/shironeko/data/ledger_adapter.py"],
        "proven_by": [
            "test: tests/library/test_ledger_schema.py::test_the_required_set_is_minimal_and_universal",
            "test: tests/library/test_ledger_schema.py::test_every_optional_field_states_what_its_absence_costs",
        ],
    },
    {
        "id": "R-3",
        "kind": "data",
        "need": "Refuse a ledger that cannot be labelled honestly -- no due date and no terms, or more than one currency -- rather than invent the label.",
        "why": "Lateness measured from an invented thirty-day term is a fact about the assumption, and a value-ranked list over two currencies compares unlike amounts. Both produce figures indistinguishable from real ones.",
        "evidence": ["studies/feasibility2.json: what_changes.headline.labels_disagree"],
        "status": "met",
        "met_by": ["src/shironeko/data/ledger_adapter.py"],
        "proven_by": [
            "test: tests/library/test_ledger_schema.py::test_no_due_date_and_no_terms_is_refused",
            "test: tests/library/test_ledger_schema.py::test_a_mixed_currency_book_is_refused",
        ],
    },
    {
        "id": "R-4",
        "kind": "data",
        "need": "Measure lateness against the due date the customer agreed whenever the ledger carries one, bound terms to what a real contract can say, and state the convention whenever one is used instead.",
        "why": "Where Los Angeles publishes agreed due dates, the thirty-day convention every Oklahoma figure rests on overstates lateness several times over, and the two labels disagree on more than a quarter of invoices.",
        "evidence": [
            "studies/feasibility2.json: what_changes.headline.terms_overstatement",
            "studies/feasibility2.json: what_changes.headline.labels_disagree",
        ],
        "status": "to design",
        "met_by": ["src/shironeko/data/ledger_adapter.py"],
        "proven_by": [],
        "note": "The adapter already prefers a due date to terms and terms to a declared default. The bounds -- terms of 0 to 180 days -- live in the Feasibility 02 frame builders, not in the adapter, so a supplier's ledger does not get them.",
    },
    {
        "id": "R-5",
        "kind": "data quality",
        "need": "Detect a payment-selected extract before any time split, and remove the head that the selection created.",
        "why": "An old invoice appears in a file of payments only because it was paid late. Evaluating such a file as an invoice ledger cost the project a published finding.",
        "evidence": [
            "studies/transfer.json: verdict.headline",
            "solution/ledger_demo.json: payment_selection.rule",
        ],
        "status": "to design",
        "met_by": ["scripts/solution/b2b7_evaluate_ledger.py"],
        "proven_by": [
            "test: tests/library/test_ledger_schema.py::test_a_payment_extract_has_its_selected_head_removed",
            "test: tests/library/test_ledger_schema.py::test_an_invoice_ledger_keeps_its_first_months",
        ],
        "note": "Met in the evaluator script only. Decision D-8 moves it into the package so that every path through the cycle passes it.",
    },
    {
        "id": "R-6",
        "kind": "model quality",
        "need": "Use only what was known on the invoice date, and prove it on the reader's own data rather than on this project's fixtures.",
        "why": "A feature that peeks at the future scores beautifully and fails in use. The evaluator perturbs the latest settlement on the reader's own book and asserts that no earlier invoice's features move.",
        "evidence": ["solution/ledger_demo.json: leakage"],
        "status": "met",
        "met_by": ["src/shironeko/features/ledger.py", "scripts/solution/b2b7_evaluate_ledger.py"],
        "proven_by": [
            "test: tests/library/test_ledger_features.py::test_features_immune_to_future_changes",
            "test: tests/library/test_ledger_schema.py::test_the_leakage_check_catches_a_leak",
        ],
    },
    {
        "id": "R-7",
        "kind": "model quality",
        "need": "Refit the calibrator on a recent matured cohort before scoring, on a schedule and whenever the calibration check fires.",
        "why": "With the calibrator it was trained with, a year-old model's edge over sorting by size is negative; refitted, it is positive in every year pair. The loss is calibration drift, and it is fully recoverable -- but only if something does the recovering.",
        "evidence": [
            "studies/cost.json: gate_g2.edge_cross_year_stale",
            "studies/cost.json: gate_g2.edge_cross_year_recalibrated",
            "studies/drift.json: recommendations.recalibration_interval",
        ],
        "status": "to design",
        "met_by": ["src/shironeko/models/late_payment.py"],
        "proven_by": [
            "test: tests/library/test_solution.py::test_a_base_rate_shift_breaks_the_frozen_calibrator_and_the_repairs_fix_it"
        ],
        "note": "LatePaymentModel.recalibrate exists and is tested. Nothing yet decides when to call it; that is component C-10.",
    },
    {
        "id": "R-8",
        "kind": "model quality",
        "need": "Retrain the trees at least once a year.",
        "why": "AUC falls by about fourteen points from the training year to the next and then flattens. Calibration can be repaired without retraining; discrimination cannot.",
        "evidence": [
            "studies/drift.json: recommendations.retrain_interval_years",
            "studies/drift.json: recommendations.retrain_basis",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-9",
        "kind": "function",
        "need": "Give a payer with fewer than three settled invoices a credit-control rule rather than a prediction, and report known-payer and unseen-payer performance separately.",
        "why": "On real data the model ranks payers it knows better than payers it has never seen, so one figure covering both describes neither, and a score for a payer with no history is closer to a prior than to a prediction.",
        "evidence": [
            "audits/audit2.json: f2.auc_seen_payers",
            "audits/audit2.json: f2.auc_unseen_payers",
            "module: shironeko.models.worklist.MIN_HISTORY",
        ],
        "status": "met",
        "met_by": ["src/shironeko/models/worklist.py"],
        "proven_by": [
            "test: tests/library/test_solution.py::test_worklist_separates_prediction_from_prior"
        ],
    },
    {
        "id": "R-10",
        "kind": "function",
        "need": "Give every row the reason that moved its score and the action its payer's behaviour calls for.",
        "why": "A collector acts on a row, not on an AUC. The reason is the model's own per-feature contribution, so what is shown is exactly what moved the score.",
        "evidence": ["module: shironeko.models.worklist.SEGMENT_ACTIONS"],
        "status": "met",
        "met_by": ["src/shironeko/models/worklist.py", "src/shironeko/models/late_payment.py"],
        "proven_by": ["test: tests/library/test_solution.py::test_explanations_are_sentences"],
    },
    {
        "id": "R-11",
        "kind": "operation",
        "need": "Run five checks at every retrain and recalibration, each with a threshold that is a measurement, and say what to do when each fires.",
        "why": "A monitor built the obvious way -- stability of the raw history features -- would have alarmed for ever on an artefact and stayed silent about the base-rate shift that actually broke calibration.",
        "evidence": [
            "solution/monitor.json: thresholds",
            "studies/drift.json: recommendations.base_rate_alert_relative",
            "doc: Runbook-01",
        ],
        "status": "met",
        "met_by": ["src/shironeko/monitoring.py"],
        "proven_by": [
            "test: tests/library/test_monitoring.py::test_every_measured_threshold_responds_to_a_changed_measurement"
        ],
        "note": "The checks exist; component C-10 is what acts on them.",
    },
    {
        "id": "R-12",
        "kind": "privacy",
        "need": "Open no network connection and send no ledger anywhere: the cycle runs on the machine the ledger is already on.",
        "why": "No supplier has shared a ledger, and the reason the generic schema exists is that a supplier can judge the model on their own book without a data-sharing agreement. A tool that needed one would be blocked by the same gate the project is.",
        "evidence": ["plans/closure.json: startable_now.the_observation", "scan: network"],
        "status": "met",
        "met_by": ["src/shironeko", "scripts/solution"],
        "proven_by": [
            "test: tests/scripts/test_design.py::test_the_cycle_opens_no_network_connection"
        ],
        "note": "Checked by scanning the cycle's code for a network import, here and in a test; the acquisition scripts, which do reach the network, are not part of the cycle.",
    },
    {
        "id": "R-13",
        "kind": "reproducibility",
        "need": "Record every run with the commit it ran at and whether the tree was clean, and keep what each cycle produced.",
        "why": "Each report overwrites the last, so without a ledger nothing can say what the headline did over the last ten runs. A metric from a dirty tree is a metric whose code is not in the history.",
        "evidence": [
            "studies/reproducibility.json: tools.1.verdict",
        ],
        "status": "met",
        "met_by": ["src/shironeko/runs.py"],
        "proven_by": [
            "test: tests/library/test_runs.py::test_a_record_carries_the_commit_it_ran_at"
        ],
        "note": "Runs are recorded. What a cycle produced -- the list, the model, the calibrator -- is component C-8's cycle store, which is new.",
    },
    {
        "id": "R-14",
        "kind": "scale",
        "need": "Score a book of the size at which the work list pays for itself on one ordinary CPU within a working cycle.",
        "why": "The capacity case breaks even at roughly this many invoices a year. One Oklahoma fiscal year is about three times that, and the drift study builds features and fits models on all five of them on this machine in minutes.",
        "evidence": [
            "studies/cost.json: cases.oklahoma.breakeven_invoice_count_cross_year",
            "studies/drift.json: per_year.0.invoices",
        ],
        "status": "met",
        "met_by": ["src/shironeko/features/ledger.py", "src/shironeko/models/late_payment.py"],
        "proven_by": [
            "test: tests/library/test_ledger_features.py::test_builder_scales_to_the_synthetic_ledger"
        ],
        "note": "The test proves the feature build scales on the generated ledger; the drift study, which runs the whole five-year series, is the load test on real data.",
    },
    {
        "id": "R-15",
        "kind": "measurement",
        "need": "Measure whether chasing changes when an invoice is paid: assign contact at the invoice, stratified by payer, over at least three of the team's own cycles, on a rate endpoint fixed in advance.",
        "why": "Nothing in the project or in any public dataset tests whether chasing works, and the whole cost case rests on it. Three cycles detect the effect the cost case assumes; ruling out its pessimistic case needs eleven.",
        "evidence": [
            "plans/trial.json: protocol.unit_of_assignment",
            "plans/trial.json: protocol.duration.minimum_cycles",
            "plans/trial.json: protocol.primary_endpoint.measure",
        ],
        "status": "waits on a partner",
        "met_by": [],
        "proven_by": [],
        "note": "The component that assigns and logs (C-9) is this design's to build; running it needs a partner's collections team, which is step 7.",
    },
    {
        "id": "R-16",
        "kind": "data",
        "need": "Capture contact events -- reminder sent, call made, escalation, promise to pay -- against the invoice they concern.",
        "why": "No public ledger records contact with the payer. It is the only way to answer whether chasing changes the payment date, so a product that wants to know has to record it itself.",
        "evidence": [
            "plans/roadmap.json: partner_fields.4.availability",
            "studies/feasibility2.json: what_changes.s7_whether_chasing_works",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [
            "test: tests/library/test_ledger_schema.py::test_the_four_groups_public_data_barely_carries_are_all_optional"
        ],
        "note": "The schema accepts the field group as optional; nothing captures it yet.",
    },
    {
        "id": "R-17",
        "kind": "data",
        "need": "Use credit limit, credit hold and order block when the ledger carries them, so a prediction can become an action the business already has.",
        "why": "Missing from every public source. Where it exists it turns 'this invoice is likely to be late' into 'hold the next order', which a collections team can do today without asking anyone.",
        "evidence": [
            "plans/roadmap.json: partner_fields.5.availability",
            "plans/roadmap.json: partner_fields.5.why",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-18",
        "kind": "honesty",
        "need": "Say, beside every list, what it cannot answer: nothing here shows that chasing an invoice changes when it is paid.",
        "why": "A tool that reports a ranking without that caveat would be the project's own claim overstated to a stranger.",
        "evidence": ["solution/ledger_demo.json: what_this_does_not_answer"],
        "status": "met",
        "met_by": ["scripts/solution/b2b7_evaluate_ledger.py"],
        "proven_by": [
            "test: tests/library/test_ledger_schema.py::test_the_entry_point_says_what_it_cannot_answer"
        ],
        "note": "The evaluator says it; the run report written beside each cycle's list (C-6) has to carry it too.",
    },
]

# --------------------------------------------------------------------------- components
#
# The operating cycle. "exists" is a module this project already tests; "moves" is code that
# exists in a script and has to move into the package so every path uses it; "extends" exists
# and needs a part added; "new" is not built.

COMPONENTS = [
    {
        "id": "C-1",
        "name": "Ingest",
        "does": "Map the export onto the canonical ledger, validate it against the contract, and report what was supplied, derived, filled in and what each fill costs; carry the credit-control fields through when the ledger has them.",
        "inputs": "the team's accounts-receivable export (csv, tsv, parquet or xlsx) and a column mapping",
        "outputs": "the canonical ledger and its load report",
        "implemented_by": [
            "src/shironeko/data/ledger_adapter.py",
            "src/shironeko/data/ledger_schema.py",
        ],
        "state": "extends",
        "serves": ["R-2", "R-3", "R-4", "R-12", "R-17"],
    },
    {
        "id": "C-2",
        "name": "Guard",
        "does": "Remove what would fake a result before anything is split: the payment-selected head, the labels of invoices too recent to have an outcome, and terms no contract could carry.",
        "inputs": "the canonical ledger",
        "outputs": "the guarded ledger and a guard report",
        "implemented_by": ["scripts/solution/b2b7_evaluate_ledger.py"],
        "state": "moves",
        "serves": ["R-4", "R-5"],
    },
    {
        "id": "C-3",
        "name": "Features",
        "does": "Build payer history, exposure and invoice features, each from what was known on the invoice date.",
        "inputs": "the guarded ledger",
        "outputs": "one feature row per invoice",
        "implemented_by": ["src/shironeko/features/ledger.py"],
        "state": "exists",
        "serves": ["R-6", "R-14"],
    },
    {
        "id": "C-4",
        "name": "Score",
        "does": "The calibrated probability of paying late, the expected days late, and the reason behind each score; refit the calibrator or the trees when C-10 says so.",
        "inputs": "feature rows; a matured cohort when recalibrating",
        "outputs": "a probability, expected days late and a reason per open invoice",
        "implemented_by": ["src/shironeko/models/late_payment.py"],
        "state": "exists",
        "serves": ["R-7", "R-8", "R-10", "R-14"],
    },
    {
        "id": "C-5",
        "name": "Rank",
        "does": "Order the open book -- the largest invoices first by amount, the rest by the chosen objective -- and give every row its segment, action, reason and the kind of number its score is.",
        "inputs": "scored open invoices; optionally the credit-control fields",
        "outputs": "the ranked work list",
        "implemented_by": ["src/shironeko/models/worklist.py"],
        "state": "extends",
        "serves": ["R-1", "R-9", "R-10", "R-17"],
    },
    {
        "id": "C-6",
        "name": "Deliver",
        "does": "Write the work list a collector works from and, beside it, the run report: what was assumed, what was refused, how the list compares with sorting by size, and what it cannot answer.",
        "inputs": "the ranked work list, the load, guard and monitor reports",
        "outputs": "a work list file and a run report, on the team's own disk",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-1", "R-3", "R-12", "R-18"],
    },
    {
        "id": "C-7",
        "name": "Monitor",
        "does": "Run the five checks against the thresholds the drift study measured.",
        "inputs": "this cycle's scores and the outcomes that have matured since the last",
        "outputs": "a monitor report: ok, warn or alarm per check",
        "implemented_by": ["src/shironeko/monitoring.py"],
        "state": "exists",
        "serves": ["R-11"],
    },
    {
        "id": "C-8",
        "name": "Record",
        "does": "Append every run to the run ledger, and keep a cycle store -- the model, the calibrator, each cycle's list -- so that outcomes can be joined back to what the list said when it said it.",
        "inputs": "every component's output",
        "outputs": "the run ledger and the cycle store",
        "implemented_by": ["src/shironeko/runs.py"],
        "state": "extends",
        "serves": ["R-12", "R-13", "R-15"],
    },
    {
        "id": "C-9",
        "name": "Measure",
        "does": "Assign the top of each list to contact or hold within payer, log the contact events the team makes, and analyse the outcome on the plan Trial 01 fixed before any data exists.",
        "inputs": "each cycle's list; the team's contact events",
        "outputs": "assignments, a contact log, and the trial's analysis once outcomes mature",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-15", "R-16"],
    },
    {
        "id": "C-10",
        "name": "Schedule",
        "does": "Decide, each cycle, whether to score with the current model, recalibrate first, or retrain -- from the calendar and from the monitor's alarms.",
        "inputs": "the monitor report, the model's age, the calibrator's age",
        "outputs": "one of: score, recalibrate then score, retrain then score",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-7", "R-8", "R-11"],
    },
]

# Where data goes between components, for the architecture figure and the reader.
FLOWS = [
    ("export", "C-1", "export"),
    ("C-1", "C-2", "canonical ledger"),
    ("C-2", "C-3", "guarded ledger"),
    ("C-3", "C-4", "features"),
    ("C-4", "C-5", "scores, reasons"),
    ("C-5", "C-6", "ranked list"),
    ("C-6", "team", "work list, run report"),
    ("team", "C-9", "contact events"),
    ("C-6", "C-9", "this cycle's list"),
    ("C-4", "C-7", "scores, matured outcomes"),
    ("C-7", "C-10", "alarms"),
    ("C-10", "C-4", "recalibrate, retrain"),
    ("C-9", "C-8", "assignments, outcomes"),
]

# --------------------------------------------------------------------------- the cycle

CYCLE = [
    {
        "activity": "score the open book and write the work list",
        "when": "every cycle -- whatever cadence the team already works to",
        "why": "Trial 01 fixes the unit as the team's own cycle: changing their cadence would change the thing being measured.",
        "evidence": ["plans/trial.json: protocol.duration.note"],
        "components": ["C-1", "C-2", "C-3", "C-4", "C-5", "C-6"],
    },
    {
        "activity": "refit the calibrator on the latest matured cohort",
        "when": "quarterly, and at once when the base-rate or top-decile check fires",
        "why": "A quarter is the right default because one quarter of FY2019 moved the base rate by a fifth; the drift series says annually at the outside. Runbook 01 refits the calibrator first, because the ranking usually survives when only the numbers are wrong.",
        "evidence": [
            "studies/drift.json: recommendations.recalibration_interval",
            "solution/monitor.json: thresholds.top_decile_gap",
            "doc: Runbook-01",
        ],
        "components": ["C-10", "C-4"],
    },
    {
        "activity": "retrain the trees",
        "when": "when the model is a year old, or when the top-decile gap survives a fresh calibrator",
        "why": "Calibration is repairable without retraining; discrimination is not. A gap that outlives a refitted calibrator means the ranking has gone too.",
        "evidence": [
            "solution/monitor.json: thresholds.model_age_days",
            "studies/drift.json: recommendations.retrain_basis",
            "doc: Runbook-01",
        ],
        "components": ["C-10", "C-3", "C-4"],
    },
    {
        "activity": "run the five checks",
        "when": "at every retrain and every recalibration",
        "why": "The thresholds are the drift study's measurements, so a changed measurement moves them.",
        "evidence": ["solution/monitor.json: thresholds"],
        "components": ["C-7"],
    },
    {
        "activity": "join outcomes back to the lists that preceded them",
        "when": "once an invoice is mature -- past the book's own settlement horizon",
        "why": "An invoice that has not had time to go late is not on time, it is unknown. Labelling it would teach the model that recent invoices pay well.",
        "evidence": ["solution/ledger_demo.json: maturity"],
        "components": ["C-8", "C-9"],
    },
]

# --------------------------------------------------------------------------- decisions

DECISIONS = [
    {
        "id": "D-1",
        "question": "How does the work list reach a collector?",
        "options": [
            {
                "option": "a local batch tool that reads the team's export and writes the list and its report to their own disk",
                "for": "needs no data-sharing agreement, no server and no account; extends the evaluator that already exists",
                "against": "the team runs it themselves; no live view",
            },
            {
                "option": "a hosted service the accounts-receivable system calls",
                "for": "the list appears where collectors already work",
                "against": "needs exactly the data-sharing agreement no supplier has signed, plus authentication, tenancy and operations",
            },
            {
                "option": "a dashboard over the local tool",
                "for": "a view a team lead can use",
                "against": "a second product to maintain before the first has a user",
            },
        ],
        "evidence": [
            "plans/plan.json: gates.2.question",
            "plans/closure.json: startable_now.the_observation",
        ],
        "decided": "The local batch tool: recommended here, and chosen by the owner on 21 October 2026. The binding constraint on this project has never been engineering; it is that no supplier has shared a ledger. A product that needs a ledger shared with it inherits that gate, and one that runs where the ledger already is does not.",
        "reverse_if": "a partner wants the list inside their own system, or more than one team runs it",
        "owner": True,
        "step": 21,
    },
    {
        "id": "D-2",
        "question": "What does the product rank on by default?",
        "options": [
            {
                "option": "expected late value",
                "for": "every published figure in this project was computed on it",
                "against": "reaches the money, which the cost case found does not pay",
            },
            {
                "option": "probability of paying late",
                "for": "reaches the most invoices that will go late, at higher precision -- the measure a collector-time buyer is paid on",
                "against": "reaches less of the late value",
            },
        ],
        "evidence": [
            "studies/cost.json: gate_g2.verdict",
            "studies/ranking.json: decision.when_to_switch",
            "studies/ranking.json: the_trade_in_one_line",
        ],
        "decided": "Probability, for the product. The research default stays on expected late value, so nothing already in print is re-scoped; the product sets the objective explicitly, and the run report says which it used.",
        "reverse_if": "the buyer's collections team is paid for cash released rather than for accounts worked",
        "owner": False,
    },
    {
        "id": "D-3",
        "question": "How is the calibrator kept honest?",
        "options": [
            {
                "option": "fit once at training and keep it",
                "for": "simplest",
                "against": "turns a year-old model's edge over sorting by size negative",
            },
            {
                "option": "refit on a matured recent cohort quarterly and on alarm, with prior correction as the fallback",
                "for": "recovers the whole cross-year edge at identical AUC",
                "against": "needs matured outcomes, so it always looks backwards",
            },
        ],
        "evidence": [
            "studies/cost.json: gate_g2.edge_cross_year_stale",
            "studies/cost.json: gate_g2.edge_cross_year_recalibrated",
            "studies/drift.json: recommendations.calibration_is_the_binding_constraint",
        ],
        "decided": "Refit on a matured cohort, quarterly and on alarm; correct the prior when no cohort has matured yet.",
        "reverse_if": "nothing measured so far: a stale calibrator loses to sorting by size in every year pair",
        "owner": False,
    },
    {
        "id": "D-4",
        "question": "When are the trees retrained?",
        "options": [
            {
                "option": "continuously",
                "for": "always current",
                "against": "no stable model to monitor against; the monitor's own baseline moves",
            },
            {
                "option": "at a year, or when the top-decile gap survives a fresh calibrator",
                "for": "matches where discrimination is measured to fall",
                "against": "a year of slowly degrading ranking if nothing alarms",
            },
        ],
        "evidence": [
            "studies/drift.json: recommendations.retrain_basis",
            "solution/monitor.json: thresholds.model_age_days",
        ],
        "decided": "At a year, or on the surviving alarm.",
        "reverse_if": "a partner book whose ranking decays faster than Oklahoma's",
        "owner": False,
    },
    {
        "id": "D-5",
        "question": "Which features does the model use?",
        "options": [
            {
                "option": "the published set",
                "for": "beats the transferable subset on every clean cohort tested, real municipal ledgers included",
                "against": "includes calendar features a payment-selected file can exploit",
            },
            {
                "option": "the subset without calendar-growing features",
                "for": "safer on a file whose selection is unknown",
                "against": "loses on clean data, and its case rested on a finding since withdrawn",
            },
        ],
        "evidence": [
            "studies/transfer.json: verdict.headline",
            "studies/transfer.json: verdict.rules.R6_second_real_ledger",
        ],
        "decided": "The published set, behind the guard that removes a payment-selected head. The evaluator keeps reporting the subset beside it as a symptom check, not as an alternative.",
        "reverse_if": "a clean ledger on which the subset beats the published set",
        "owner": False,
    },
    {
        "id": "D-6",
        "question": "Are the hyperparameters tuned per ledger?",
        "options": [
            {
                "option": "one fixed definition",
                "for": "one model to monitor, one place to change it",
                "against": "may leave accuracy on the table for an unusual book",
            },
            {
                "option": "a search per ledger",
                "for": "fits each book",
                "against": "the measured gain did not repeat across seeds and years",
            },
        ],
        "evidence": [
            "studies/validation.json: adoption_decision",
            "module: shironeko.tuning.OK_PARAMS",
        ],
        "decided": "One fixed definition. The search stays available behind the pipeline's --search flag.",
        "reverse_if": "a search whose gain repeats across seeds and tuning years",
        "owner": False,
    },
    {
        "id": "D-7",
        "question": "What does a payer with no history get?",
        "options": [
            {
                "option": "a score like everyone else's",
                "for": "one list, one rule",
                "against": "a prior presented as a prediction",
            },
            {
                "option": "a credit-control rule, with the row marked as a prior",
                "for": "says what kind of number the row carries",
                "against": "a second rule for collectors to learn",
            },
        ],
        "evidence": [
            "audits/audit2.json: f2.auc_seen_payers",
            "audits/audit2.json: f2.auc_unseen_payers",
            "module: shironeko.models.worklist.MIN_HISTORY",
        ],
        "decided": "The credit-control rule, with the basis column on every row.",
        "reverse_if": "an external prior for new payers -- a credit score or a bureau feed -- that closes the gap",
        "owner": False,
    },
    {
        "id": "D-8",
        "question": "Where do the guards live?",
        "options": [
            {
                "option": "in the evaluator script, as now",
                "for": "no change",
                "against": "any other path through the cycle skips them",
            },
            {
                "option": "in the package, run by ingest before anything else",
                "for": "nothing can reach the model without passing them",
                "against": "a move, with its tests",
            },
        ],
        "evidence": ["studies/transfer.json: verdict.summary"],
        "decided": "The package. The guard's absence cost a published finding; a guard that one entry point remembers to call is a guard the next entry point forgets.",
        "reverse_if": "nothing: the cost of the move is a day, and the cost of its absence is already measured",
        "owner": False,
    },
    {
        "id": "D-9",
        "question": "What is lateness measured against?",
        "options": [
            {
                "option": "a thirty-day convention",
                "for": "every ledger can be labelled",
                "against": "overstates lateness several times over where agreed dates exist",
            },
            {
                "option": "the agreed due date, else the invoice's terms, else a default the team declares and the report names",
                "for": "measures the thing a contract actually says",
                "against": "a ledger with neither has to be declared, not guessed",
            },
        ],
        "evidence": [
            "studies/feasibility2.json: what_changes.headline.terms_overstatement",
            "studies/feasibility2.json: what_changes.agreed_terms",
        ],
        "decided": "The agreed due date first, bounded to terms a contract could carry.",
        "reverse_if": "nothing: the convention is kept only as a declared, reported fallback",
        "owner": False,
    },
    {
        "id": "D-10",
        "question": "How are runs and models tracked?",
        "options": [
            {
                "option": "MLflow",
                "for": "a comparison UI, a model registry, an artefact store",
                "against": "a server or a store that does not commit, for one model run by one person",
            },
            {
                "option": "the run ledger, plus a cycle store for each cycle's model, calibrator and list",
                "for": "commits, diffs, needs no service",
                "against": "no UI",
            },
        ],
        "evidence": [
            "studies/reproducibility.json: tools.1.verdict",
            "studies/reproducibility.json: tools.1.would_change_the_answer",
        ],
        "decided": "The run ledger and a cycle store.",
        "reverse_if": "more than one model in production, or more than one person running the cycle",
        "owner": False,
    },
    {
        "id": "D-11",
        "question": "What does the trial randomise?",
        "options": [
            {
                "option": "payers",
                "for": "no spill-over between arms",
                "against": "too few units; payer differences swamp the effect",
            },
            {
                "option": "invoices, stratified by payer",
                "for": "the power the trial needs, with payer held fixed",
                "against": "a payer can see both arms, which the protocol names as its principal threat",
            },
        ],
        "evidence": [
            "plans/trial.json: protocol.unit_of_assignment",
            "plans/trial.json: protocol.why_within_payer",
        ],
        "decided": "Invoices, stratified by payer, as Trial 01 fixed.",
        "reverse_if": "a spill-over estimate from the trial itself large enough to bias the contrast",
        "owner": False,
    },
    {
        "id": "D-12",
        "question": "How is the raw data kept?",
        "options": [
            {
                "option": "DVC with a remote",
                "for": "content-addressed and recoverable",
                "against": "a remote is a second machine this project does not have",
            },
            {
                "option": "checksummed manifests and one verified second copy off this disk",
                "for": "closes the exposure the manifests already measure",
                "against": "the copy is made by hand",
            },
        ],
        "evidence": [
            "studies/reproducibility.json: tools.2.verdict",
            "data/provenance.json: retention.bytes_at_risk",
        ],
        "decided": "Manifests and the second copy the owner has chosen to make on an external drive (step 17).",
        "reverse_if": "a second machine, a collaborator, or anything that makes losing this disk plausible",
        "owner": False,
    },
]

# --------------------------------------------------------------------------- not settled here

OPEN = [
    {
        "item": "a commercial ledger",
        "why": "Every real ledger the project holds is a government payer's. Nothing here says how a commercial book behaves.",
        "evidence": ["studies/feasibility2.json: what_changes.f6_commercial_b2b"],
        "waits_on": "a partner (step 1)",
    },
    {
        "item": "whether chasing works",
        "why": "The design can capture contact events and assign them; only a team acting on the list can produce them.",
        "evidence": ["studies/feasibility2.json: what_changes.s7_whether_chasing_works"],
        "waits_on": "a partner (step 7)",
    },
    {
        "item": "how long to wait for a partner",
        "why": "Gate G3 asks about a horizon the plan never gives a value.",
        "evidence": ["plans/closure.json: the_gate_cannot_close_as_written.whose_decision"],
        "waits_on": "the owner",
    },
    {
        "item": "the second copy of the data that cannot be fetched again",
        "why": "Deferred by the owner on 19 October: the project is to be copied to an external drive.",
        "evidence": ["data/provenance.json: retention.bytes_at_risk"],
        "waits_on": "the owner (step 17)",
    },
]

# --------------------------------------------------------------------------- step 22: the specifications
#
# Every component that is new, moves or extends, specified before it is built: where it will live,
# its interface, the data it passes, the rules it follows, what it refuses, and the tests that will
# prove it -- each test naming the requirements it proves, so the traceability step 23 reviews is
# read from here rather than asserted.
#
# Specifying R-17 changed the architecture: credit-control fields enter through ingest, so C-1
# extends rather than exists, and they reach the work list's action column and never the feature
# build (decision D-13).

SPECS = {
    "C-1": {
        "module": "src/shironeko/data/ledger_schema.py, src/shironeko/data/ledger_adapter.py",
        "interface": [
            {
                "signature": "CANONICAL gains credit_limit: float, credit_hold: bool, order_block: bool -- all optional, partner group 'credit control'",
                "does": "lets a team map the credit fields their ledger already carries; each states what its absence costs, like every optional field",
            },
            {
                "signature": "load_ledger(source, mapping, *, net_terms_default=None, ...) -> tuple[DataFrame, LoadReport]",
                "does": "unchanged signature; maps the three fields when present and reports them when absent",
            },
        ],
        "behaviour": [
            "Precedence for the due date is the agreed due date, then the invoice's terms, then a default the team declares -- and the report names which one each invoice used.",
            "The credit fields are carried on the rows as exported: today's value, not the value on each invoice's date. They are marked so the feature build can refuse them.",
        ],
        "refuses": [
            "a ledger with no due date and no terms unless a default is declared (unchanged)",
            "a mixed-currency book (unchanged)",
        ],
        "tests": [
            {
                "name": "test_an_agreed_due_date_is_preferred_to_terms_and_terms_to_a_default",
                "file": "tests/library/test_ledger_schema.py",
                "asserts": "a row with all three uses the due date; without it, the terms; without both, the declared default -- and the load report counts each",
                "proves": ["R-4"],
            },
            {
                "name": "test_credit_fields_are_optional_and_their_absence_is_costed",
                "file": "tests/library/test_ledger_schema.py",
                "asserts": "a ledger without the three loads, and the report says the list cannot turn a score into a credit action",
                "proves": ["R-2", "R-17"],
            },
            {
                "name": "test_a_mapped_credit_field_is_loaded_and_typed",
                "file": "tests/library/test_ledger_schema.py",
                "asserts": "credit_limit arrives as a float and the two flags as booleans, whatever the export called them",
                "proves": ["R-17"],
            },
            {
                "name": "test_credit_fields_never_reach_the_feature_build",
                "file": "tests/library/test_ledger_features.py",
                "asserts": "build_ledger_features output carries none of the three, and the features of an old invoice do not move when today's hold flag changes",
                "proves": ["R-6", "R-17"],
            },
        ],
    },
    "C-2": {
        "module": "src/shironeko/data/guards.py (new module; the three functions move from scripts/solution/b2b7_evaluate_ledger.py)",
        "interface": [
            {
                "signature": "maturity_days(frame, cap=WRITE_OFF_HORIZON_DAYS) -> tuple[int, str]",
                "does": "moves unchanged: the book's own 95th-percentile settlement lag, capped",
            },
            {
                "signature": "drop_payment_selected_head(frame, *, min_share=0.005, min_head_rate=0.5, odds_ratio=3.0) -> tuple[DataFrame, dict]",
                "does": "moves unchanged: the rule step 15 fixed",
            },
            {
                "signature": "mask_immature(frame, days) -> tuple[DataFrame, dict]",
                "does": "moves unchanged: unlabels, never deletes",
            },
            {
                "signature": "bound_terms(frame, lo=0, hi=180) -> tuple[DataFrame, dict]",
                "does": "new: terms no contract could carry lose their due date, which is re-derived from a declared default or left unlabelled",
            },
            {
                "signature": "guard(frame, *, as_of=None) -> tuple[DataFrame, GuardReport]",
                "does": "new: runs the four in their fixed order and returns one report",
            },
        ],
        "data": [
            {
                "name": "GuardReport",
                "fields": "rows_in, rows_out, terms_bounded, selected_head (fired, rows, share, head_late_rate, odds_ratio), maturity_days and its basis, unlabelled",
            },
        ],
        "behaviour": [
            "The order is fixed: terms first, because the label depends on the due date; then the selected head, before anything is split; then maturity.",
            "The evaluator imports these instead of defining them, so the cycle and the evaluator run one implementation (D-8).",
        ],
        "refuses": [
            "nothing: a guard that fires reports what it removed rather than stopping the run"
        ],
        "tests": [
            {
                "name": "test_a_payment_extract_has_its_selected_head_removed",
                "file": "tests/library/test_guards.py",
                "asserts": "moves from test_ledger_schema.py unchanged",
                "proves": ["R-5"],
            },
            {
                "name": "test_an_invoice_ledger_keeps_its_first_months",
                "file": "tests/library/test_guards.py",
                "asserts": "moves unchanged: a ledger that is not payment-selected loses nothing",
                "proves": ["R-5"],
            },
            {
                "name": "test_terms_no_contract_could_carry_are_bounded_and_counted",
                "file": "tests/library/test_guards.py",
                "asserts": "terms of -5 or 4,000 days lose their due date, the report counts them, and nothing else moves",
                "proves": ["R-4"],
            },
            {
                "name": "test_the_guard_runs_terms_then_selection_then_maturity",
                "file": "tests/library/test_guards.py",
                "asserts": "the report's steps appear in that order and a fixture that needs all three comes out right only in that order",
                "proves": ["R-4", "R-5"],
            },
            {
                "name": "test_every_path_to_the_model_passes_the_guard",
                "file": "tests/library/test_guards.py",
                "asserts": "the cycle and the evaluator both call guard() before any split or fit",
                "proves": ["R-5"],
            },
        ],
    },
    "C-5": {
        "module": "src/shironeko/models/worklist.py",
        "interface": [
            {
                "signature": "build_worklist(open_inv, model, as_of, giant_quantile=0.99, rank_by=DEFAULT_ORDERING) -> DataFrame",
                "does": "unchanged signature; gains one output column, credit_action",
            },
            {
                "signature": "PRODUCT_ORDERING = 'probability'",
                "does": "the product's default (D-2); DEFAULT_ORDERING stays expected_late_value for the research figures already in print",
            },
            {
                "signature": "credit_action(row) -> str",
                "does": "the action the credit fields make available, or empty when the ledger carries none",
            },
        ],
        "behaviour": [
            "On hold or order-blocked: 'on hold -- confirm the hold is still wanted before chasing'.",
            "Open exposure above the credit limit: 'over limit -- hold the next order until this is paid'.",
            "No credit fields: the column is empty and every other column is exactly what it was.",
        ],
        "tests": [
            {
                "name": "test_without_credit_fields_the_list_is_unchanged",
                "file": "tests/library/test_solution.py",
                "asserts": "the list built with and without the change is identical apart from an empty credit_action",
                "proves": ["R-1", "R-17"],
            },
            {
                "name": "test_a_payer_over_its_limit_is_told_to_hold_the_next_order",
                "file": "tests/library/test_solution.py",
                "asserts": "open exposure above credit_limit yields the over-limit action",
                "proves": ["R-17"],
            },
            {
                "name": "test_a_payer_already_on_hold_is_marked_not_escalated",
                "file": "tests/library/test_solution.py",
                "asserts": "a held account gets the on-hold action and no escalation",
                "proves": ["R-17"],
            },
            {
                "name": "test_the_product_ranks_on_probability_and_says_so",
                "file": "tests/library/test_solution.py",
                "asserts": "a list built by the cycle has ranked_by == 'probability'",
                "proves": ["R-1"],
            },
        ],
    },
    "C-6": {
        "module": "src/shironeko/delivery.py and the command python -m shironeko.cycle (new) -- the local batch tool the owner chose (D-1)",
        "interface": [
            {
                "signature": "python -m shironeko.cycle run --export FILE --mapping FILE --store DIR [--as-of DATE] [--trial-top-k N]",
                "does": "one cycle: ingest, guard, decide, score, rank, deliver, record",
            },
            {
                "signature": "python -m shironeko.cycle template --export FILE --out FILE",
                "does": "a mapping template to correct, from the adapter that already writes one",
            },
            {
                "signature": "write_worklist(worklist, out_dir, cycle_id) -> list[Path]",
                "does": "the list as CSV and XLSX, columns exactly the output contract",
            },
            {
                "signature": "write_run_report(report: RunReport, out_dir) -> Path",
                "does": "the run report as JSON and as plain text",
            },
        ],
        "data": [
            {
                "name": "RunReport",
                "fields": "cycle_id, as_of, ledger_sha256, decision, load report, guard report, objective used, comparison with sorting by size on the latest matured cohort, monitor status, what the list cannot answer",
            },
        ],
        "behaviour": [
            "Writes only under the folder the team names, and opens no network connection.",
            "The plain-text report leads with what the list cannot answer, then what was assumed, then the list's edge over sorting by size.",
        ],
        "refuses": ["a refused ledger produces a run report saying why, and no list"],
        "tests": [
            {
                "name": "test_the_list_file_has_exactly_the_output_contract",
                "file": "tests/library/test_delivery.py",
                "asserts": "the CSV's header is the contract's columns, in order",
                "proves": ["R-1"],
            },
            {
                "name": "test_the_run_report_says_what_the_list_cannot_answer",
                "file": "tests/library/test_delivery.py",
                "asserts": "the text report's first section is the S-7 caveat",
                "proves": ["R-18"],
            },
            {
                "name": "test_a_refused_ledger_writes_a_report_and_no_list",
                "file": "tests/library/test_delivery.py",
                "asserts": "a ledger with neither due dates nor terms yields a report naming the refusal and no list file",
                "proves": ["R-3"],
            },
            {
                "name": "test_nothing_is_written_outside_the_chosen_folder",
                "file": "tests/library/test_delivery.py",
                "asserts": "a cycle run in a temporary folder leaves every other path untouched",
                "proves": ["R-12"],
            },
            {
                "name": "test_the_cycle_command_runs_end_to_end_on_the_synthetic_ledger",
                "file": "tests/scripts/test_cycle.py",
                "asserts": "two cycles on the generated ledger produce two lists, two reports and two cycle records",
                "proves": ["R-1", "R-14"],
            },
        ],
    },
    "C-8": {
        "module": "src/shironeko/cycles.py (new) beside src/shironeko/runs.py",
        "interface": [
            {
                "signature": "CycleStore(root: Path)",
                "does": "a store the team keeps wherever they choose, outside this repository",
            },
            {
                "signature": "CycleStore.begin(as_of, ledger_path) -> Cycle",
                "does": "opens a cycle named by its date and the export's digest",
            },
            {
                "signature": "Cycle.record(decision, monitor, model_id, calibrator_cohort) and Cycle.save_list(worklist)",
                "does": "what this cycle used and said",
            },
            {
                "signature": "Cycle.close()",
                "does": "seals the cycle; a closed cycle is never rewritten",
            },
            {
                "signature": "CycleStore.latest_model() -> tuple[LatePaymentModel, dict]",
                "does": "the model and calibrator the next cycle starts from",
            },
            {
                "signature": "CycleStore.join_outcomes(ledger, maturity_days) -> DataFrame",
                "does": "every past list's rows with the outcomes that have matured since",
            },
        ],
        "data": [
            {
                "name": "the cycle store's record",
                "fields": "the cycle_store contract in section 4 of Design 01",
            },
        ],
        "behaviour": [
            "Append-only: a cycle's record and list are written once and sealed.",
            "An outcome joins a list only once its invoice is past the book's settlement horizon; before that it is unknown, not on time.",
        ],
        "refuses": [
            "a root inside this repository, so a team's ledger can never be committed by accident"
        ],
        "tests": [
            {
                "name": "test_a_cycle_records_its_ledger_digest_model_and_decision",
                "file": "tests/library/test_cycles.py",
                "asserts": "a sealed cycle carries the export's sha256, the model id, the calibrator's cohort and C-10's decision",
                "proves": ["R-13"],
            },
            {
                "name": "test_a_closed_cycle_is_never_rewritten",
                "file": "tests/library/test_cycles.py",
                "asserts": "writing to a sealed cycle raises",
                "proves": ["R-13"],
            },
            {
                "name": "test_past_lists_join_to_outcomes_only_once_mature",
                "file": "tests/library/test_cycles.py",
                "asserts": "an invoice inside the settlement horizon joins as unknown, and as paid or late once past it",
                "proves": ["R-7", "R-15"],
            },
            {
                "name": "test_the_store_refuses_a_root_inside_the_repository",
                "file": "tests/library/test_cycles.py",
                "asserts": "CycleStore(PROJECT_ROOT / 'anything') raises",
                "proves": ["R-12"],
            },
        ],
    },
    "C-9": {
        "module": "src/shironeko/measure.py (new)",
        "interface": [
            {
                "signature": "assign(worklist, *, top_k, seed, cycle_id) -> DataFrame",
                "does": "the top k rows get arm 'contact' or 'hold', randomised within each payer; the seed is recorded with the cycle",
            },
            {
                "signature": "CONTACT_EVENTS = ('reminder', 'call', 'escalation', 'promise_to_pay')",
                "does": "the four events the contact log accepts",
            },
            {
                "signature": "read_contact_log(path) -> DataFrame",
                "does": "the team's contact log, validated against the contact_log contract",
            },
            {
                "signature": "analyse(store, ledger, *, grace_days, min_cycles=3) -> dict",
                "does": "Trial 01's primary endpoint: the share paid later than terms plus grace, contact against hold, stratified by payer",
            },
        ],
        "behaviour": [
            "The analysis is the one Trial 01 fixed before any data: the two-proportion test stratified by payer as the primary and nothing promoted afterwards; disputed or credited invoices excluded by a rule written first; segment, size band and tenure only as exploratory subgroups.",
            "Run once, after the final cycle has matured. No interim look.",
            "Reports the spillover check the protocol names as its principal threat beside the result.",
        ],
        "refuses": [
            "a contact log with an event outside the four, or an invoice no list ever held",
            "to report before the minimum number of cycles has matured",
        ],
        "tests": [
            {
                "name": "test_assignment_is_balanced_within_each_payer",
                "file": "tests/library/test_measure.py",
                "asserts": "for every payer with two or more selected invoices, the arms differ by at most one",
                "proves": ["R-15"],
            },
            {
                "name": "test_assignment_is_reproducible_from_its_recorded_seed",
                "file": "tests/library/test_measure.py",
                "asserts": "the same list and seed give the same arms",
                "proves": ["R-15"],
            },
            {
                "name": "test_a_contact_log_with_an_unknown_event_is_refused",
                "file": "tests/library/test_measure.py",
                "asserts": "'email blast' is refused with the four allowed events named",
                "proves": ["R-16"],
            },
            {
                "name": "test_the_analysis_refuses_to_report_before_the_minimum_cycles",
                "file": "tests/library/test_measure.py",
                "asserts": "two matured cycles give a refusal, not a p-value",
                "proves": ["R-15"],
            },
            {
                "name": "test_the_analysis_recovers_a_known_effect_on_a_synthetic_ledger",
                "file": "tests/library/test_measure.py",
                "asserts": "an effect planted in generated data at Trial 01's assumed size is detected at its stated power",
                "proves": ["R-15"],
            },
        ],
    },
    "C-10": {
        "module": "src/shironeko/schedule.py (new)",
        "interface": [
            {
                "signature": "Decision(action: 'score' | 'recalibrate' | 'retrain', reasons: list[str], checks: dict)",
                "does": "what this cycle does before scoring, and why",
            },
            {
                "signature": "decide(*, monitor, model_trained_on, calibrator_fitted_on, as_of, last=None, recalibrate_every_days=91, retrain_every_days=365) -> Decision",
                "does": "Runbook 01's responses, applied in code",
            },
        ],
        "behaviour": [
            "Retrain when the model is a year old: the model_age_days check, C4. There is no partial remedy for staleness.",
            "Recalibrate when base_rate_vs_calibration (C1) or top_decile_calibration (C3) alarms, or when the calibrator is a quarter old.",
            "Retrain when the last cycle recalibrated because of C3 and C3 still alarms: the gap survived a fresh calibrator, so the ranking has gone too.",
            "Never act on prediction_psi (C2) or feature movement (C5) alone.",
            "Otherwise score with what there is.",
        ],
        "tests": [
            {
                "name": "test_a_year_old_model_is_retrained",
                "file": "tests/library/test_schedule.py",
                "asserts": "model age of 365 days gives retrain",
                "proves": ["R-8"],
            },
            {
                "name": "test_a_quarter_old_calibrator_is_refitted",
                "file": "tests/library/test_schedule.py",
                "asserts": "a calibrator 91 days old gives recalibrate with a quiet monitor",
                "proves": ["R-7"],
            },
            {
                "name": "test_a_base_rate_alarm_refits_the_calibrator_not_the_trees",
                "file": "tests/library/test_schedule.py",
                "asserts": "C1 alarming on a young model gives recalibrate, never retrain",
                "proves": ["R-7", "R-11"],
            },
            {
                "name": "test_a_top_decile_gap_that_survives_a_fresh_calibrator_retrains",
                "file": "tests/library/test_schedule.py",
                "asserts": "C3 alarming after a C3-driven recalibration gives retrain",
                "proves": ["R-8", "R-11"],
            },
            {
                "name": "test_score_movement_alone_changes_nothing",
                "file": "tests/library/test_schedule.py",
                "asserts": "only C2 or C5 alarming gives score",
                "proves": ["R-11"],
            },
            {
                "name": "test_a_quiet_monitor_and_a_fresh_model_just_score",
                "file": "tests/library/test_schedule.py",
                "asserts": "nothing alarming and everything young gives score",
                "proves": ["R-11"],
            },
        ],
    },
}

D13 = {
    "id": "D-13",
    "question": "Do the credit-control fields feed the model?",
    "options": [
        {
            "option": "as features",
            "for": "a hold or an over-limit account is about as strong a signal of lateness as a ledger carries",
            "against": "an export carries today's value on every invoice, including ones raised long before the hold -- and holds are usually placed because invoices went late, so the future leaks into the past",
        },
        {
            "option": "as actions only, in the work list",
            "for": "turns a score into something the team can do today, with no way to leak",
            "against": "the model cannot learn from them",
        },
    ],
    "evidence": [
        "plans/roadmap.json: partner_fields.5.why",
        "module: shironeko.features.ledger.FEATURES",
    ],
    "decided": "Actions only. The fields arrive through ingest, set the work list's credit_action, and never reach the feature build -- a test asserts it.",
    "reverse_if": "a ledger that dates each hold and limit change, so a known-at-time credit feature can be built",
    "owner": False,
}

# The decision specifying added, kept with the rest so every document renders it.
DECISIONS.append({**D13, "added_by": "step 22"})

# Which components each decision constrains: what the build has to honour, and where. D-12 is about
# the project's own evidence rather than the product a team runs, so it constrains no component and
# says so instead of being left blank.
GOVERNS = {
    "D-1": ["C-6"],
    "D-2": ["C-5"],
    "D-3": ["C-4", "C-10"],
    "D-4": ["C-10"],
    "D-5": ["C-3"],
    "D-6": ["C-4"],
    "D-7": ["C-5"],
    "D-8": ["C-2"],
    "D-9": ["C-1", "C-2"],
    "D-10": ["C-8"],
    "D-11": ["C-9"],
    "D-12": [],
    "D-13": ["C-1", "C-5"],
}
PROJECT_SCOPED = {"D-12": "the project's own raw data, not the product a team runs"}

# The owner's answer to D-1, recorded as given. A decision is typed rather than measured --
# nothing in the repository can observe it -- so it carries who made it, when, and in what words.
OWNER_CHOICE = {
    "decision": "D-1",
    "step": 21,
    "chosen": "the local batch tool",
    "by": "the owner",
    "on": "2026-10-21",
    "in_their_words": "go with the local batch tool for step 21",
}

NETWORK = re.compile(
    r"^\s*(?:import|from)\s+(requests|urllib|http\.client|httpx|aiohttp|socket|ftplib)\b", re.M
)


def network_scan() -> list[str]:
    """Files in the cycle's code that import a network library. The acquisition scripts do, by design."""
    files = sorted((PROJECT_ROOT / "src" / "shironeko").rglob("*.py")) + sorted(
        (PROJECT_ROOT / "scripts" / "solution").glob("*.py")
    )
    return [
        str(f.relative_to(PROJECT_ROOT)).replace("\\", "/")
        for f in files
        if NETWORK.search(f.read_text(encoding="utf-8"))
    ]


def worklist_columns() -> list[str]:
    """The output contract as the code states it: the column list build_worklist returns."""
    tree = ast.parse(
        (PROJECT_ROOT / "src/shironeko/models/worklist.py").read_text(encoding="utf-8")
    )
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "build_worklist")
    cols = next(
        n.value
        for n in ast.walk(fn)
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "cols"
    )
    return [e.value for e in cols.elts]


CONTACT_LOG = [
    ("invoice_id", "the invoice the contact concerns, as it appears in the ledger"),
    ("customer_id", "the payer, so the analysis can stratify by it"),
    ("event_dt", "when the contact was made"),
    ("event", "one of reminder, call, escalation, promise to pay"),
    ("arm", "contact or hold, when the invoice is in the trial; empty otherwise"),
    ("cycle_id", "the cycle whose list put the invoice in front of the collector"),
    ("collector", "optional: who made the contact, if the team records it"),
]

CYCLE_STORE = [
    ("cycle_id", "one per run of the cycle"),
    ("as_of", "the date the open book was scored at"),
    ("ledger_sha256", "the export the cycle read, so a result can be traced to its input"),
    ("model_id", "the trees in use: the parameters and the training window"),
    ("calibrator_cohort", "the matured window the calibrator was last fitted on"),
    (
        "decision",
        "what C-10 chose this cycle: score, recalibrate then score, or retrain then score",
    ),
    ("monitor", "the five checks' readings"),
    ("list", "rank, invoice, probability, objective and arm for every row the team was given"),
]


# --------------------------------------------------------------------------- the figure

STATE_STYLE = {
    "exists": {"fc": "#FFFFFF", "ec": "#1F3864", "ls": "-"},
    "extends": {"fc": "#EAF1FB", "ec": "#1F3864", "ls": "-"},
    "moves": {"fc": "#FFFFFF", "ec": "#1F3864", "ls": "--"},
    "new": {"fc": "#FCE9C8", "ec": "#B26A00", "ls": "-"},
}
PLAIN = {"fc": "#F2F2F2", "ec": "#7F7F7F", "ls": "-"}

# where each box sits, and how wide it is; the record runs under the whole cycle
LAYOUT = {
    "export": (0.9, 5.0, 1.85),
    "C-1": (3.0, 5.0, 1.85),
    "C-2": (5.1, 5.0, 1.85),
    "C-3": (7.2, 5.0, 1.85),
    "C-4": (9.3, 5.0, 1.85),
    "C-5": (11.4, 5.0, 1.85),
    "C-6": (13.5, 5.0, 1.85),
    "team": (15.6, 5.0, 1.85),
    "C-10": (8.5, 2.75, 1.85),
    "C-7": (11.4, 2.75, 1.85),
    "C-9": (14.55, 2.75, 1.85),
    "C-8": (8.25, 0.95, 13.5),
}
BOX_H = 1.15
# a slanted or vertical flow's label sits beside it; these two would collide, so one goes left
LABEL_LEFT = {("C-10", "C-4")}

# which edge each flow leaves and enters, with a sideways offset where two flows share an edge
ROUTES = {
    ("C-4", "C-7"): (("bottom", 0.35), ("top", -0.2)),
    ("C-10", "C-4"): (("top", 0.0), ("bottom", -0.35)),
    ("C-7", "C-10"): (("left", 0.0), ("right", 0.0)),
    ("C-6", "C-9"): (("bottom", 0.0), ("top", -0.3)),
    ("team", "C-9"): (("bottom", 0.0), ("top", 0.3)),
    ("C-9", "C-8"): (("bottom", 0.0), ("top", 6.3)),
}


def _edge(key: str, side: str, offset: float) -> tuple[float, float]:
    x, y, w = LAYOUT[key]
    return {
        "top": (x + offset, y + BOX_H / 2),
        "bottom": (x + offset, y - BOX_H / 2),
        "left": (x - w / 2, y + offset),
        "right": (x + w / 2, y + offset),
    }[side]


def figure(path) -> None:
    comp = {c["id"]: c for c in COMPONENTS}
    fig, ax = plt.subplots(figsize=(16.5, 7.4))
    ax.set_xlim(-0.2, 16.8)
    ax.set_ylim(0.05, 6.4)
    ax.axis("off")

    def box(key: str, title: str, sub: str, style: dict) -> None:
        x, y, w = LAYOUT[key]
        ax.add_patch(
            FancyBboxPatch(
                (x - w / 2, y - BOX_H / 2),
                w,
                BOX_H,
                boxstyle="round,pad=0.02,rounding_size=0.12",
                fc=style["fc"],
                ec=style["ec"],
                lw=1.6,
                ls=style["ls"],
            )
        )
        ax.text(
            x,
            y + 0.24,
            title,
            ha="center",
            va="center",
            fontsize=10.5,
            weight="bold",
            color="#1F3864",
        )
        ax.text(
            x,
            y - 0.24,
            sub,
            ha="center",
            va="center",
            fontsize=7.4,
            color="#404040",
            linespacing=1.15,
        )

    for cid, c in comp.items():
        mods = [m.split("/")[-1].removesuffix(".py") for m in c["implemented_by"]]
        sub = {"new": "new", "moves": "moves into\nthe package"}.get(
            c["state"], ",\n".join(mods[:2]) + ("\n(extended)" if c["state"] == "extends" else "")
        )
        if cid == "C-8":
            sub = "run ledger (exists) + cycle store (new): each cycle's model, calibrator and list"
        box(cid, f"{cid}  {c['name']}", sub, STATE_STYLE[c["state"]])
    box("export", "Ledger export", "+ contact log,\ncredit fields", PLAIN)
    box("team", "Collections\nteam", "works the list\ntop-down", PLAIN)

    for a, b, label in FLOWS:
        if (a, b) in ROUTES:
            (sa, so), (ea, eo) = ROUTES[(a, b)]
            s, e = _edge(a, sa, so), _edge(b, ea, eo)
        else:  # along the top row, left to right
            s, e = _edge(a, "right", 0.0), _edge(b, "left", 0.0)
        ax.add_patch(
            FancyArrowPatch(s, e, arrowstyle="-|>", mutation_scale=13, lw=1.2, color="#595959")
        )
        horizontal = abs(s[1] - e[1]) < 0.01
        mx, my = (s[0] + e[0]) / 2, (s[1] + e[1]) / 2
        style = {"fontsize": 7, "color": "#595959", "style": "italic"}
        if horizontal and s[1] > 4:
            # the top row's gaps are too narrow for a label, so it sits above the row
            ax.text(mx, s[1] + BOX_H / 2 + 0.08, label, ha="center", va="bottom", **style)
        elif horizontal:
            ax.text(mx, my + 0.1, label, ha="center", va="bottom", **style)
        else:
            left = (a, b) in LABEL_LEFT
            ax.text(
                mx + (-0.1 if left else 0.1),
                my,
                label,
                ha="right" if left else "left",
                va="center",
                **style,
            )
    # every component writes to the record: one dotted feed rather than ten arrows
    ax.add_patch(
        FancyArrowPatch(
            _edge("C-2", "bottom", 0.0),
            (5.1, 0.95 + BOX_H / 2),
            arrowstyle="-|>",
            mutation_scale=11,
            lw=1.0,
            color="#9A9A9A",
            ls=":",
        )
    )
    ax.text(5.2, 3.0, "every component's output", fontsize=7, color="#7F7F7F", style="italic")
    handles = [
        FancyBboxPatch((0, 0), 1, 1, fc=s["fc"], ec=s["ec"], ls=s["ls"], lw=1.4, label=label)
        for label, s in (
            ("exists, tested", STATE_STYLE["exists"]),
            ("exists, extended", STATE_STYLE["extends"]),
            ("exists in a script, moves into the package", STATE_STYLE["moves"]),
            ("new", STATE_STYLE["new"]),
        )
    ]
    ax.legend(
        handles=handles,
        loc="upper left",
        fontsize=8,
        frameon=False,
        ncol=4,
        bbox_to_anchor=(0.0, 1.0),
    )
    ax.set_title(
        "The operating cycle: one run per collections cycle, on the team's own machine",
        fontsize=12,
        color="#1F3864",
        loc="left",
        pad=22,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- assembly


WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 18: "eighteen"}


def _group(fields: str) -> str:
    """'contact events: reminder sent, call made' reads as 'contact events (reminder sent, call made)'."""
    name, sep, rest = fields.partition(": ")
    return f"{name} ({rest})" if sep else fields


def baseline() -> list[dict]:
    """What each closed stage settled, in the stage's own figures."""
    problem = [
        "studies/results.json: uk.persistence_corr_late",
        "studies/au.json: persistence_corr_pct30",
        "studies/results.json: ok.model_lightgbm.auc",
        "studies/results.json: ok.n_test",
        "studies/cost.json: cases.oklahoma.breakeven_invoice_count_cross_year",
    ]
    data = [
        "studies/feasibility2.json: what_changes.headline.new_real_ledgers",
        "studies/feasibility2.json: what_changes.headline.auc_min",
        "studies/feasibility2.json: what_changes.headline.auc_max",
        "plans/roadmap.json: partner_fields",
    ]
    v = {a: at(a) for a in problem + data}
    missing = [
        f["fields"]
        for f in v["plans/roadmap.json: partner_fields"]
        if f["availability"].startswith("MISSING")
    ]
    n = {
        s: sum(r["status"] == s for r in REQUIREMENTS)
        for s in ("met", "to design", "waits on a partner")
    }
    return [
        {
            "stage": "problem statement",
            "settled": (
                f"Late payment persists by payer -- a payer's lateness correlates {v[problem[0]]:.2f} with its own next "
                f"period in the UK register and {v[problem[1]]:.2f} in Australia's -- and invoices can be ranked before they "
                f"fall due: AUC {v[problem[2]]:.3f} on {v[problem[3]]:,} real invoices within a year. Gate G2 settled what "
                f"the product is: collector time saved, not cash released, worth it above roughly {round(v[problem[4]], -3):,.0f} "
                "invoices a year."
            ),
            "evidence": problem,
        },
        {
            "stage": "data planning",
            "settled": (
                f"The real invoice-level evidence is a five-year state series and "
                f"{WORDS.get(v[data[0]], v[data[0]])} municipal ledgers, on which the model scores AUC "
                f"{v[data[1]]:.2f} to {v[data[2]]:.2f}. {WORDS.get(len(missing), len(missing)).capitalize()} "
                "of the field groups a partner ledger should carry exist in no public source: "
                + ", and ".join(_group(m) for m in missing)
                + "."
            ),
            "evidence": data,
        },
        {
            "stage": "requirement analysis",
            "settled": (
                f"{WORDS.get(len(REQUIREMENTS), len(REQUIREMENTS)).capitalize()} requirements, consolidated "
                "below from the roadmap, the audits, the cost case, the trial protocol and the code: "
                f"{n['met']} met by code a test already proves, {n['to design']} for this design to meet, "
                f"and {WORDS.get(n['waits on a partner'], n['waits on a partner'])} that no design can meet "
                "without a partner."
            ),
            "evidence": [],
        },
    ]


def traceability(reqs: list[dict], components: list[dict]) -> dict:
    """Requirement to component to test. Complete when every requirement has both.

    A written test is one a requirement cites and that exists; a planned test is one a
    component's specification names as proving the requirement (step 22).
    """
    rows = [
        {
            "requirement": r["id"],
            "components": r["served_by"],
            "tests_written": [
                p["address"].removeprefix("test: ") for p in r["proven_by"] if p["value"] is True
            ],
            "tests_planned": sorted(
                {
                    t["name"]
                    for c in components
                    for t in c.get("tests", [])
                    if r["id"] in t["proves"]
                }
            ),
        }
        for r in reqs
    ]
    open_rows = [
        x["requirement"]
        for x in rows
        if not x["components"] or not (x["tests_written"] or x["tests_planned"])
    ]
    return {"rows": rows, "without_a_test": open_rows, "complete": not open_rows}


def _written_tests() -> dict[str, str]:
    """Every test function in the suite, by name, with the file it is in."""
    out: dict[str, str] = {}
    for f in sorted((PROJECT_ROOT / "tests").rglob("test_*.py")):
        rel = str(f.relative_to(PROJECT_ROOT)).replace("\\", "/")
        for n in ast.parse(f.read_text(encoding="utf-8")).body:
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
                out[n.name] = rel
    return out


def review(reqs: list[dict], components: list[dict], decisions: list[dict], trace: dict) -> dict:
    """Step 23: the design checked against its requirements, the way Record 01 checks the materials.

    Traceability says every requirement has a component and a test. The review asks the harder
    questions that a complete matrix can still hide: whether what the design must meet is served
    by something that actually changes, whether what is called met has a test that exists today,
    whether every decision constrains something the build will touch, and whether the planned
    tests can be written without colliding with the ones already there.
    """
    comp = {c["id"]: c for c in components}
    changed = {c["id"] for c in components if c["state"] != "exists"}
    rows = {x["requirement"]: x for x in trace["rows"]}
    written = _written_tests()
    planned = [(c["id"], t) for c in components for t in c.get("tests", [])]
    names = [t["name"] for _, t in planned]
    checks: list[dict] = []

    def add(rid: str, what: str, offenders: list[str], note: str = "") -> None:
        checks.append(
            {
                "id": rid,
                "what": what,
                "verdict": "PASS" if not offenders else "FINDING",
                "offenders": offenders,
                "note": note,
            }
        )

    untraced = [
        r["id"]
        for r in reqs
        if not rows[r["id"]]["components"]
        or not (rows[r["id"]]["tests_written"] or rows[r["id"]]["tests_planned"])
    ]
    add(
        "RV-1",
        "every requirement traces to a component and to a test, written or planned",
        untraced,
    )
    add(
        "RV-2",
        "every requirement the design must meet is served by a component that changes",
        [r["id"] for r in reqs if r["status"] == "to design" and not set(r["served_by"]) & changed],
        "a requirement served only by components nobody will touch is a requirement nothing will meet",
    )
    add(
        "RV-3",
        "every requirement called met has a written test that exists today",
        [r["id"] for r in reqs if r["status"] == "met" and not rows[r["id"]]["tests_written"]],
        "met without a test is an assertion",
    )
    add(
        "RV-4",
        "every decision constrains a component the design names, or says it concerns the project",
        [
            d["id"]
            for d in decisions
            if not d["governs"]
            and d["id"] not in PROJECT_SCOPED
            or any(c not in comp for c in d["governs"])
        ],
        "a decision that constrains nothing the build touches will not be built",
    )
    add(
        "RV-5",
        "every planned test has a name of its own",
        sorted({n for n in names if names.count(n) > 1}),
        "two checks under one name would be merged by whoever writes the second",
    )
    add(
        "RV-6",
        "no planned test collides with a written test in the file it is planned for",
        [t["name"] for _, t in planned if written.get(t["name"]) == t["file"]],
    )
    add(
        "RV-7",
        "every flow joins components the design names",
        [f"{a} -> {b}" for a, b, _ in FLOWS if not ({a, b} - {"export", "team"}) <= set(comp)],
    )
    moving = sorted(
        {
            (t["name"], written[t["name"]], t["file"])
            for _, t in planned
            if t["name"] in written and written[t["name"]] != t["file"]
        }
    )
    cited = {
        p["address"].split("::")[-1]: r["id"]
        for r in reqs
        for p in r["proven_by"]
        if "::" in p["address"]
    }
    notes = [
        f"{n} moves from {src} to {dst} when C-2 is built; {cited[n]}'s citation moves with it."
        if n in cited
        else f"{n} moves from {src} to {dst} when C-2 is built."
        for n, src, dst in moving
    ]
    added = [
        x["signature"].split("->")[0].strip()
        for x in comp["C-5"].get("interface", [])
        if "column" in x["does"] and "gains" in x["does"]
    ]
    if added:
        notes.append(
            "The work list gains a credit_action column when C-5 is built; the output contract in "
            "design.json follows the code, so test_the_output_contract_is_the_work_lists will pass "
            "only once the design is regenerated with it."
        )
    return {
        "ran": str(date.today()),
        "checks": checks,
        "untraced": untraced,
        "findings": sum(c["verdict"] == "FINDING" for c in checks),
        "notes": notes,
        "decisions_by_component": {
            c: sorted(d["id"] for d in decisions if c in d["governs"]) for c in comp
        },
    }


def main() -> None:
    t0 = time.time()
    reqs = [
        {**r, "evidence": resolve(r["evidence"]), "proven_by": resolve(r["proven_by"])}
        for r in REQUIREMENTS
    ]
    decisions = [
        {**d, "evidence": resolve(d["evidence"]), "governs": GOVERNS[d["id"]]} for d in DECISIONS
    ]
    cycle = [{**c, "evidence": resolve(c["evidence"])} for c in CYCLE]
    open_items = [{**o, "evidence": resolve(o["evidence"])} for o in OPEN]
    base = baseline()
    for b in base:
        b["evidence"] = resolve(b["evidence"])

    served = {
        r["id"]: [c["id"] for c in COMPONENTS if r["id"] in c["serves"]] for r in REQUIREMENTS
    }
    for r in reqs:
        r["served_by"] = served[r["id"]]
    paths = sorted(
        {p for c in COMPONENTS for p in c["implemented_by"]}
        | {p for r in REQUIREMENTS for p in r["met_by"]}
    )
    missing_paths = [p for p in paths if not (PROJECT_ROOT / p).exists()]
    unresolved = [
        e["address"]
        for group in (reqs, decisions, cycle, open_items, base)
        for item in group
        for e in item["evidence"]
        if e["value"] is None
    ]
    tests_missing = [p["address"] for r in reqs for p in r["proven_by"] if p["value"] is not True]
    unknown_components = sorted(
        {c for r in REQUIREMENTS for c in []}
        | {x for c in COMPONENTS for x in c["serves"] if x not in served}
    )
    components = [{**c, **SPECS.get(c["id"], {})} for c in COMPONENTS]
    changed = [c for c in components if c["state"] != "exists"]
    known = {r["id"] for r in REQUIREMENTS}
    checks = {
        "every_changed_component_is_specified": all(
            c.get("interface") and c.get("tests") for c in changed
        ),
        "every_planned_test_proves_a_requirement_its_component_serves": all(
            t["proves"] and set(t["proves"]) <= known and set(t["proves"]) & set(c["serves"])
            for c in changed
            for t in c.get("tests", [])
        ),
        "every_address_resolves": not unresolved,
        "unresolved": unresolved,
        "every_cited_test_exists": not tests_missing,
        "tests_missing": tests_missing,
        "every_requirement_is_served": all(served.values()),
        "unserved": [r for r, cs in served.items() if not cs],
        "every_component_serves_a_requirement": all(c["serves"] for c in COMPONENTS)
        and not unknown_components,
        "every_implementing_path_exists": not missing_paths,
        "missing_paths": missing_paths,
        "every_decision_weighs_options": all(
            len(d["options"]) >= 2 and d["evidence"] and d["reverse_if"] for d in DECISIONS
        ),
        "the_cycle_opens_no_network_connection": not network_scan(),
    }
    figure_path = FIG / "design" / "design1_architecture.png"
    figure(figure_path)

    doc = {
        "what": "Design 01: the solution the analysis stages hand over to -- the requirements it must meet, the operating cycle that meets them, the contracts between its parts, and the decisions that shape it, each resolved from the register that measured it.",
        "why": "The owner closed problem statement, data planning and requirement analysis on 20 October 2026. A stage is closed when the next one can be built on it; this is what is built on them.",
        "generated": str(date.today()),
        "baseline": base,
        "requirements": reqs,
        "requirement_counts": {
            s: sum(r["status"] == s for r in REQUIREMENTS)
            for s in ("met", "to design", "waits on a partner")
        },
        "components": components,
        "component_counts": {
            s: sum(c["state"] == s for c in COMPONENTS)
            for s in ("exists", "extends", "moves", "new")
        },
        "flows": [{"from": a, "to": b, "carries": c} for a, b, c in FLOWS],
        "figure": str(figure_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "contracts": {
            "input": {
                "required": sorted(required_names()),
                "derivable": sorted(derivable_names()),
                "optional": sorted(optional_names()),
                "fields": len(LEDGER_SCHEMA.columns),
                "source": "src/shironeko/data/ledger_schema.py",
            },
            "output": {"columns": worklist_columns(), "source": "src/shironeko/models/worklist.py"},
            "contact_log": [{"field": f, "means": m} for f, m in CONTACT_LOG],
            "cycle_store": [{"field": f, "means": m} for f, m in CYCLE_STORE],
        },
        "cycle": cycle,
        "decisions": decisions,
        "owner_decisions": [d["id"] for d in DECISIONS if d["owner"]],
        "delivery": {
            "recommended": DECISIONS[0]["decided"],
            "owner_choice": OWNER_CHOICE,
            "step": 21,
        },
        "open": open_items,
        "traceability": (trace := traceability(reqs, components)),
        "review": review(reqs, components, decisions, trace),
        "checks": checks,
        "runtime_s": round(time.time() - t0, 1),
    }
    path = OUT / "design" / "design.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")

    rc, cc = doc["requirement_counts"], doc["component_counts"]
    print(
        f"requirements: {len(REQUIREMENTS)} -- {rc['met']} met, {rc['to design']} to design, {rc['waits on a partner']} wait on a partner"
    )
    print(
        f"components: {len(COMPONENTS)} -- {cc['exists']} exist, {cc['extends']} extended, {cc['moves']} move into the package, {cc['new']} new"
    )
    print(f"decisions: {len(DECISIONS)}, {len(doc['owner_decisions'])} for the owner")
    tr = doc["traceability"]
    print(
        f"traceability: {len(tr['rows']) - len(tr['without_a_test'])} of {len(tr['rows'])} requirements have a component and a test"
    )
    failed = [k for k, v in checks.items() if isinstance(v, bool) and not v]
    total = sum(isinstance(v, bool) for v in checks.values())
    print(
        f"checks: {total - len(failed)} of {total} pass" + (f"; FAILED {failed}" if failed else "")
    )
    print(f"wrote {path} and {figure_path} in {doc['runtime_s']}s")
    log_run(
        "design",
        {
            "requirements": len(REQUIREMENTS),
            "decisions": len(DECISIONS),
            "checks_failed": len(failed),
        },
    )
    if failed:
        raise SystemExit(f"design checks failed: {failed}")


if __name__ == "__main__":
    main()
