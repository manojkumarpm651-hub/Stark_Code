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

Phase D2, opened by the owner on 26 October 2026, re-opened the register for the parts around the
cycle: the window (step 34) and the record assistant (steps 28 to 33), both built outside it, and
the navigator, designed here before it is built (steps 35 to 38). A test D2 plans for a part that
is already built carries the revision, and is not expected written until D2's build (step 39).

Phase D3, opened by the owner on 27 October 2026, added the chat (C-14) and its read-only query
tool (C-15), and revised the window (C-11) to be friendlier without changing the logic (steps 43
to 45, built in step 46). The window's own register -- screens, the chat's routes, and the
fingerprints that hold the build to the logic as it stands -- is b2b7_ui.py, which runs first.

Phase D5, opened by the owner on 3 November 2026, designed the window's charts (C-19) from what each
place already holds (steps 55 and 56; built in step 57). The charts' own register -- every chart,
the figures it draws, its palette and the rules it keeps -- is b2b7_viz.py, which runs before this.

Phase D6, opened by the owner on 6 November 2026, designed the window in a dark theme beside the
light one, and the one chart they left to be decided that was worth a change to the cycle -- its
edge over sorting by size at every depth of the list (steps 58 and 59; built in step 60). The
colours of both themes and the chart are in b2b7_viz.py, with the rest of the window's look.

Phase D7, opened by the owner on 10 November 2026 -- 'Let's concentrate on the AI model, combine all
the AI model into one and reconstruct it efficiently' -- designed one assistant in place of the AI
parts' separate entry points: one entry point, one shared text layer, one intent model fitted on
every part's development set, one retrieval index, and one evaluation and gate, with the predictor
unchanged and called as a tool (steps 64 and 65). Its definition and its fresh sealed set, written
before the build, are shironeko.assistant.one_sets.

Writes reports/b2b7/design/design.json and the three figures in reports/figures/b2b7/design/.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/design/b2b7_design.py"
"""

from __future__ import annotations

import ast
import importlib
import json
import re
import statistics
import time
from datetime import date
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from shironeko.assistant import navigation as nav  # noqa: E402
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
        "flaw: FL-1"                                      a flaw the design check found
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
    if kind == "flaw":
        return next(f["title"] for f in FLAWS if f["id"] == rest)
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
            "test: tests/library/test_guards.py::test_a_payment_extract_has_its_selected_head_removed",
            "test: tests/library/test_guards.py::test_an_invoice_ledger_keeps_its_first_months",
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
    # Found by the flaw check (FL-1), not by the analysis: no requirement covered what the tool
    # writes being safe to open.
    {
        "id": "R-19",
        "kind": "security",
        "need": "Open safely: nothing the tool writes can run as a formula when a spreadsheet opens it.",
        "why": "The list carries text from the team's own export into a spreadsheet, and a cell that begins with = runs. No requirement covered it until the flaw check found it.",
        "evidence": ["flaw: FL-1"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    # Phase D2, opened by the owner on 26 October 2026: the window (step 34) and the record
    # assistant (steps 28 to 33) were built outside this design, so nothing here traced what they
    # must meet. R-20 to R-23 are what they already meet, each proven by tests that exist; R-24 to
    # R-30 are what the revision adds, the navigator's among them.
    {
        "id": "R-20",
        "kind": "function",
        "need": "Let a team lead who does not use a command line run a cycle, read its report and its list, and see the store -- through the functions the command line calls, deciding nothing they do not.",
        "why": "Design D-1 chose a local tool run from a command line, and the people who run a collections cycle mostly do not use one. A window that only calls the command's own functions adds a way in without adding the second product D-1 set aside (D-14).",
        "evidence": ["plans/roadmap.json: steps.33.why"],
        "status": "met",
        "met_by": ["src/shironeko/gui/model.py", "src/shironeko/gui/app.py"],
        "proven_by": [
            "test: tests/library/test_gui_model.py::test_a_cycle_runs_through_the_function_the_command_line_calls",
            "test: tests/library/test_gui_model.py::test_a_template_is_the_one_the_command_writes",
            "test: tests/library/test_gui_model.py::test_the_store_tab_reads_a_store_and_never_makes_one",
            "test: tests/library/test_gui_app.py::test_a_finished_cycle_fills_the_report_and_the_list",
        ],
    },
    {
        "id": "R-21",
        "kind": "privacy",
        "need": "Send nothing off the machine unless the user asks Claude and a key is set -- and then only the question and the passages retrieved for it, or the request and the catalogue of actions: never a ledger row, a file's contents, or a path.",
        "why": "R-12 keeps the cycle off the network. The window and the two assistants sit beside the cycle, and the assistants reach Claude by design, so the same promise has to be stated for them and held where the network is reached.",
        "evidence": ["scan: network", "module: shironeko.assistant.rag.MODEL"],
        "status": "met",
        "met_by": [
            "src/shironeko/assistant/guardrails.py",
            "src/shironeko/assistant/rag.py",
            "src/shironeko/gui/model.py",
        ],
        "proven_by": [
            "test: tests/library/test_assistant.py::test_only_the_question_and_the_retrieved_passages_are_sent",
            "test: tests/library/test_assistant_guardrails.py::test_a_screened_question_never_reaches_the_client",
            "test: tests/library/test_gui_model.py::test_the_model_needs_no_window_and_loads_no_network_library",
        ],
        "note": "Met by the window and the record assistant. The navigator is held to it by its own planned tests (C-13).",
    },
    {
        "id": "R-22",
        "kind": "function",
        "need": "Answer a question about the project from its own documents and registers: the answer first, with the passage and the words it rests on -- or 'The record does not say' when it does not.",
        "why": "Without a key the assistant used to return passages rather than an answer, and nothing measured whether an answer was right (step 33). An answer a reader cannot trace to a passage is an assertion.",
        "evidence": ["module: shironeko.assistant.answer.DECLINE"],
        "status": "met",
        "met_by": [
            "src/shironeko/assistant/answer.py",
            "src/shironeko/assistant/rag.py",
            "src/shironeko/assistant/retrieval.py",
            "src/shironeko/assistant/corpus.py",
        ],
        "proven_by": [
            "test: tests/library/test_assistant.py::test_without_a_key_the_assistant_gives_its_own_answer_first",
            "test: tests/library/test_assistant_answer.py::test_an_answer_names_the_passage_and_the_words_it_rests_on",
            "test: tests/library/test_assistant_answer.py::test_it_declines_when_the_passages_hold_too_little_of_the_question",
            "test: tests/library/test_assistant_guardrails.py::test_a_citation_that_does_not_quote_its_passage_is_dropped_and_named",
        ],
    },
    {
        "id": "R-23",
        "kind": "measurement",
        "need": "Judge the record assistant by a precise definition of a correct result, on a development set it may learn from and a sealed set written before any change, and adopt nothing the sealed set says is worse.",
        "why": "Step 28's measure counted a number printed in another sentence as an answer found: 88 % by it, 76 % by the precise one. And an assistant that tunes itself on questions it writes improves on those and can get worse on a person's -- round one did.",
        "evidence": ["assistant/round_one.json: training.questions.used"],
        "status": "met",
        "met_by": ["src/shironeko/assistant/evaluation.py", "src/shironeko/assistant/train.py"],
        "proven_by": [
            "test: tests/library/test_assistant_evaluation.py::test_every_piece_of_gold_resolves_in_the_record_as_it_stands",
            "test: tests/library/test_assistant_evaluation.py::test_an_answer_is_correct_supported_and_faithful_or_it_is_not_fully_correct",
            "test: tests/library/test_assistant_training.py::test_round_two_never_scores_a_sealed_question",
            "test: tests/library/test_assistant_training.py::test_a_configuration_worse_on_either_sealed_measure_is_not",
        ],
    },
    {
        "id": "R-24",
        "kind": "measurement",
        "need": "Say, whenever the record changes, how far the record assistant's sealed figures moved and why -- the record grew, the gold's copies changed, or the code did -- and keep the gold's copies current by a listing that never reads the assistant's results.",
        "why": "On 26 October the record grew by the window's entries and one sealed answer stopped being fully correct with no change to the assistant. A figure that moves with the record, unexplained, reads as the assistant getting worse -- and a copy of a gold value in a new passage is evidence the measure does not count until someone lists it.",
        "evidence": ["flaw: FL-17"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-25",
        "kind": "function",
        "need": "Take a request in the team's own words to the place in the window that does it, with the fields it needs filled from what the request gives, and say how it got there.",
        "why": "The window has four tabs, a dozen fields and two dozen things it can do, and a team lead who runs it once a cycle forgets where they are. The record already says how every part works; the navigator turns a request into the place rather than into a paragraph about it.",
        "evidence": [
            "test: tests/library/test_navigation.py::test_the_catalogue_says_what_every_action_does_and_which_write"
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-26",
        "kind": "safety",
        "need": "Never act for the user: move between tabs, select, fill a field and open a read-only view, and leave anything that writes -- running a cycle, writing a template, logging a contact -- to the user's own click.",
        "why": "A cycle is sealed and never rewritten, and the same export is refused a second time, so a cycle started on a misread request cannot be taken back. A write is one click from the user anyway.",
        "evidence": [
            "test: tests/library/test_cycles.py::test_a_closed_cycle_is_never_rewritten",
            "test: tests/library/test_cycles.py::test_the_same_export_twice_is_refused",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-27",
        "kind": "honesty",
        "need": "Decline a request no action fits, naming what the window can do nearest to it, rather than take the nearest action.",
        "why": "A navigator that always goes somewhere teaches its user that wherever it went is what they asked for. The record assistant's rule is the same: a question the record does not answer has one correct result.",
        "evidence": ["module: shironeko.assistant.answer.DECLINE"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-28",
        "kind": "measurement",
        "need": "Measure the navigator as the record assistant is measured: requests with known destinations in a development set and a sealed set written before it is built, a precise definition of a correct route, and nothing adopted that the sealed set says is worse.",
        "why": "Phase E4's rule: the definition first, because an optimisation is only as good as the measure it optimises. Written after the build, the sealed requests would be written by someone who had seen what the navigator gets right.",
        "evidence": ["module: shironeko.assistant.navigation.WRITTEN"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-29",
        "kind": "accessibility",
        "need": "Reach every action in the window from the keyboard, and size every row, column and the window itself from the system font and the screen, so it works at any display scaling and without a mouse.",
        "why": "On a screen scaled to 150 % the window's rows overlapped and its columns cut their text, because its sizes were counted in pixels; and every action needed a mouse. Neither shows in a test that never looks at the window.",
        "evidence": ["flaw: FL-18", "flaw: FL-20"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-30",
        "kind": "operation",
        "need": "Refuse a second cycle on a store where one is already running, from a window or from the command line.",
        "why": "Two windows, or a window and the command line, can open one store; both would start from the same model and seal cycles at once in a store that is append-only, and a cycle sealed twice cannot be untangled afterwards.",
        "evidence": ["flaw: FL-19"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    # Phase D3, opened by the owner on 27 October 2026: the chat extension Feasibility 03 found
    # feasible, and a friendlier, more graphical window -- without changing the logic. R-31 to R-34
    # are the chat's; R-35 to R-38 the window's, R-38 the owner's constraint made checkable.
    {
        "id": "R-31",
        "kind": "function",
        "need": "Answer a question about the team's own ledger in the chat: one invoice's facts from its rows, and counts, totals, medians, shares and rankings from a read-only query -- never from one row's figure.",
        "why": "Feasibility 03 pointed the record assistant's retrieval at a real open ledger: it answered every lookup and almost none of thirty computations -- and answered most of those anyway, each from one invoice's figure.",
        "evidence": [
            "studies/chatbot.json: experiment.by_kind.lookup.correct_share",
            "studies/chatbot.json: experiment.by_kind.aggregate.correct_share",
            "studies/chatbot.json: experiment.by_kind.global.correct_share",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-32",
        "kind": "function",
        "need": "Keep a conversation: the subject of the last answer -- the invoice, the payer, the cycle -- carries to a follow-up; with Claude, the turns are given to it, each screened.",
        "why": "A chat that forgets the last answer makes every follow-up a full question again; Feasibility 03 found the assistant answers one question at a time.",
        "evidence": ["studies/chatbot.json: dimensions.5.verdict"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-33",
        "kind": "privacy",
        "need": "Send Claude nothing of a team's ledger: for a computation it is given the schema and the question, the query it writes runs on the machine, and the answer is composed there.",
        "why": "R-21 keeps every ledger row off the network; a query's result is the ledger summarised, and a chat would otherwise send it with every answer.",
        "evidence": ["studies/chatbot.json: dimensions.7.verdict"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-34",
        "kind": "honesty",
        "need": "Say which part answered, show the query a computation ran, and decline a computation no template or query can answer rather than read a figure from a row.",
        "why": "An answer read from the nearest figure sounds as certain as a right one. Feasibility 03's one 'right' computation was a coincidence: one invoice's 18 days, read as an agency's median.",
        "evidence": ["studies/chatbot.json: experiment.by_kind.aggregate.answered"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-35",
        "kind": "usability",
        "need": "Let a team lead run a first cycle without editing a file: the export's columns matched in the window, from the adapter's own suggestions, and saved as the mapping the command reads.",
        "why": "Today a first cycle means writing a template and correcting a JSON file by hand -- the step most likely to stop someone who does not use a command line.",
        "evidence": ["design/ui.json: screens.1.name"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-36",
        "kind": "usability",
        "need": "Show a cycle's result at a glance -- its status, the list's size, the decision, the date scored, the edge over sorting by size, the trial -- each a field of the run report, before the list and the full report.",
        "why": "The window opens on the full run report, text first; a team lead reads a few figures in seconds and a report in minutes.",
        "evidence": ["design/ui.json: screens.3.name"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-37",
        "kind": "usability",
        "need": "Speak plainly: every error says what happened and what to do next, every empty screen says how to fill it, and every colour that carries meaning has a word beside it, in colours that pass contrast.",
        "why": "More graphics means more that colour alone could carry, and an error a team lead cannot act on stops them as surely as a crash.",
        "evidence": ["design/ui.json: tokens.every_text_pair_passes"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-38",
        "kind": "integrity",
        "need": "Change no logic: the views compute nothing, the window's model only calls the logic and shapes its results, and no logic module outside the planned builds changes -- each fingerprinted, so a change fails a test until it is made deliberately.",
        "why": "The owner's condition for the friendlier window, 27 October 2026. A friendlier screen is the easiest place for a second, untested version of a calculation to appear.",
        "evidence": ["design/ui.json: contract.every_frozen_module_is_unchanged"],
        "status": "met",
        "met_by": ["scripts/design/b2b7_ui.py"],
        "proven_by": [
            "test: tests/scripts/test_ui.py::test_no_logic_module_has_changed_since_it_was_fingerprinted",
            "test: tests/scripts/test_ui.py::test_every_screen_calls_only_what_the_model_has_or_plans",
        ],
        "note": "Met as a contract from the day it was written: the fingerprints are live. The build's own tests (C-11, revision D3) hold the views to it.",
    },
    # Phase D4, opened by the owner later on 27 October 2026: check the whole design against the
    # application it must become, take invoice data in many file types, open with a double-click,
    # and train the chat on more invoices, found wherever they are published.
    {
        "id": "R-39",
        "kind": "function",
        "need": "Read a team's invoice data in the forms systems and people produce -- CSV in any common delimiter and encoding, tab-separated or plain text, Excel workbooks, Parquet, Feather, JSON, JSON Lines, XML, UBL e-invoices, a SQLite database, a folder of any of these, and any of them inside a ZIP or GZ -- into the same cycle, with dates, amounts and invoice lines read as they are meant; and say, for a type it cannot read, what to export instead.",
        "why": "The window's picker offers five types, one of which it cannot read; and the adapter, unchanged since step 26 and frozen since phase D3, reads 03/04/2025 as the fourth of March, money written with a currency mark as missing, and keeps only the first line of an invoice published line by line -- silent losses on exports from the UK, Europe and Australia, where some of the open ledgers found in phase A10 come from.",
        "evidence": ["design/ui.json: inputs.types_read", "design/ui.json: inputs.types_declined"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-40",
        "kind": "usability",
        "need": "Take invoice data in the window without a file manager or a text editor: a file or a folder chosen, rows pasted from a spreadsheet, the sheet and the header row found, the date order asked when the dates cannot prove it, invoice lines grouped when asked -- each shown before anything runs.",
        "why": "The design check counted the window's inputs against every journey: thirteen gaps, each a place where a team would have to leave the window, edit a file, or accept a guess it could not see.",
        "evidence": ["design/ui.json: inputs.gaps_d4_closes"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-41",
        "kind": "usability",
        "need": "Open with a double-click: a launcher saved with the project starts the window without a console, from any folder, and writes every start and every failure to a log the user can open.",
        "why": "Today the window opens from a command line only, and a window started without a console shows nothing when it fails to start -- a double-click that does nothing is worse than a command that prints an error.",
        "evidence": ["design/ui.json: launcher.file"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-42",
        "kind": "function",
        "need": "Answer in the chat about whatever invoice data the window holds -- a file loaded and matched, or the last sealed cycle -- naming which, and when it was loaded or scored.",
        "why": "Phase D3 designed the chat over the last sealed cycle's export. A team that loads a file to look before running a cycle asks about that file, and an answer must not be read as the cycle's.",
        "evidence": ["design/ui.json: screens.4.name"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-43",
        "kind": "measurement",
        "need": "Train the chat on material written before it: development and sealed questions generated from every real ledger held, each answer computed by pandas, the sealed set's phrasings and ledgers kept apart from the development set's and its digest recorded; tune on development, and adopt only what the sealed set says is no worse.",
        "why": "The owner asked for training material for the chat. Phase E4's lesson stands: a measure written after the first result is written by someone who has seen it, and a set the tuning can read is no longer a judge.",
        "evidence": ["design/ui.json: training.gate"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-44",
        "kind": "data",
        "need": "Hold more real invoice ledgers from open sources, each with its query, licence, bytes and checksum recorded, and say what else the search found and why it was left.",
        "why": "The owner asked for more invoices, from every corner of the Internet that publishes them. Two dates per invoice -- issued and paid -- are what make lateness measurable, and few publishers give both.",
        "evidence": ["design/ui.json: training.ledgers"],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-45",
        "kind": "usability",
        "need": "Move with purpose: a place slides in from the side it was chosen on, a result's cards rise in turn and its rings fill, a running cycle and a thinking chat show that work is going on, and finished work is said in a short message that slides in and away -- every figure the model's own from the first frame, no animation delaying a click, and every one replaced by its end state when the system asks for reduced motion.",
        "why": "The owner, 30 October 2026, asked for a more animated approach to the window. Motion that shows where things came from, and that slow work is running, makes a window easier to follow; motion that delays a click, invents a number while it counts, or ignores a request for stillness makes it worse.",
        "evidence": [
            "design/ui.json: motion.longest_ms",
            "design/ui.json: motion.every_animation_has_a_still_form",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    # Phase D5: the window's visualisations, asked for by the owner on 3 November 2026.
    {
        "id": "R-46",
        "kind": "usability",
        "need": "Draw what a cycle's result holds and the window only says: its edge over sorting by size as two rows on one scale, in late invoices found and in late value; each health check against its own threshold; the largest invoices by amount beside their chance of being late; where the list's work lies; the trial's split and what became of earlier lists -- every mark a figure the run report or the list's own rows hold, and none the window computes.",
        "why": "The owner, 3 November 2026, asked for more attractive visualisations. Step 55 found the result shows seven of the run report's fields as cards and one ring, never shows three it holds -- the health checks, the thresholds and what became of earlier lists -- and leaves the edge in late value and the largest invoices past the first unshown.",
        "evidence": [
            "design/viz.json: check.not_shown_today",
            "design/viz.json: rules.every_chart_draws_only_held_figures",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-47",
        "kind": "usability",
        "need": "Show how the book has moved across cycles: Past cycles as small multiples on one time axis -- each list's size, its edge in invoices and in value, its health -- and Home as the last cycle's headline -- the late invoices it finds and the late value it reaches, each beside sorting by size's -- with the edge's trend beside it; every cycle that trained or recalibrated named where it falls, and every trend with zero in view, so a small change looks small.",
        "why": "Past cycles holds every sealed cycle's own report and shows them as a table. Designing it (step 56) found that a trend scaled to its own range made a fall of 0.9 points look like a collapse.",
        "evidence": [
            "design/viz.json: check.places.2.holds_and_does_not_show",
            "design/viz.json: rules.every_trend_keeps_zero_in_view",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-48",
        "kind": "accessibility",
        "need": "Colour every chart by the job its colour does, from one palette measured for colour-blind separation and for contrast on the surface it is drawn on: at most two series told apart by colour, a third story told by emphasis against grey; every status an icon and a word beside its colour; and every chart with a table of the figures it draws, and a still form.",
        "why": "FL-33 holds the window's text to 4.5:1 and never lets colour carry meaning alone. Measured on 3 November 2026, the window's own navy fails as a data colour -- too dark, and too grey -- two of its steps cannot be told apart even with full colour vision, and the warning amber is 1.83:1 on white.",
        "evidence": [
            "design/viz.json: palette_is_the_validated_one",
            "design/viz.json: validation.runs.4.readings.normal_vision_worst",
            "design/viz.json: rules.status_always_has_an_icon_and_a_word",
            "design/viz.json: rules.every_chart_has_a_table_twin",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-49",
        "kind": "honesty",
        "need": "Draw every figure at its true size: one y-scale per chart, bars from zero, a log scale said on its axis, a trend's floor the value that means nothing -- zero, or 0.5 for a ranking's AUC -- and, where there is nothing to draw, a sentence saying why instead of an empty axis.",
        "why": "A second y-scale invents a relationship where two scales cross; a bar that starts above zero makes a small difference large; an empty axis reads as a zero. Each lets a correct number be read wrongly.",
        "evidence": [
            "design/viz.json: rules.no_chart_has_two_y_scales",
            "design/viz.json: rules.every_chart_states_its_scale",
            "design/viz.json: rules.every_chart_has_an_empty_state",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-50",
        "kind": "usability",
        "need": "Show the project's own findings in the place that says where it stands -- the lifecycle as a ribbon of its stages with the steps done, the list's edge on every public ledger with its interval, how a model's ranking ages year on year -- each read from the register that measured it; and in the chat, a computed answer's table as bars beside the answer.",
        "why": "The Project place shows each stage as a bar and lists the documents; what the project found on public ledgers (Feasibility 04, OKSeries 02) is held in its registers and not shown. A chat reply already carries the table it computed, and the window's model does not pass it on.",
        "evidence": [
            "design/viz.json: check.places.4.holds_and_does_not_show",
            "design/viz.json: check.places.3.holds_and_does_not_show",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    # Phase D6: a dark theme, asked for by the owner on 6 November 2026, and the one chart of the
    # three left to be decided that was worth measuring.
    {
        "id": "R-51",
        "kind": "accessibility",
        "need": "Offer the window in a dark theme beside the light one -- chosen as Light, Dark or System beside Motion, and remembered, System following the machine's own setting -- in which every pair of text and background still passes 4.5:1, every widget, the system's own and the window's drawn ones alike, is dark, and the charts draw from a palette of their own measured on the dark surface, every status still with its icon and its word.",
        "why": "The owner, 6 November 2026: 'A dark theme is needed'. The window's colours were chosen for white: on a dark surface its headings would be 1.5:1 and its muted text 2.49:1, and its chart palette fails the dark lightness band -- the orange is too light there -- so neither can simply be reused.",
        "evidence": [
            "design/viz.json: answered_by_the_owner.1.in_their_words",
            "design/viz.json: validation_dark.light_on_dark",
            "design/viz.json: validation_dark.runs.0.verdict",
            "design/viz.json: window_themes.every_pair_passes_in_both",
            "design/viz.json: palette_dark_is_the_validated_one",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-52",
        "kind": "usability",
        "need": "Show how far down the list its edge over sorting by size holds: the edge in late invoices found and in late value at every depth from 5 % of the list to all of it, measured by the cycle on the same matured invoices and the same two orderings as the edge at a fifth, carried in the run report beside it, and drawn as two lines with zero in view and the fifth marked; a report from before the curve says it was measured at a fifth only.",
        "why": "Of the three charts that needed a figure no report held, the owner left the choice to be made for them: 'i'll let you decide on the other two'. Only the edge at every depth changes what a team does -- how far down the list to work -- and only the cycle can measure it, because it needs matured outcomes. It needs no frozen module: the cycle measures its edge in cycle.py, and the run report carries the edge as it is given.",
        "evidence": [
            "design/viz.json: delegated_by_the_owner.0.in_their_words",
            "design/viz.json: needs_a_logic_change.0.decided",
            "design/viz.json: rules.every_trend_keeps_zero_in_view",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    # Step 63: not a design revision -- the design stage stays closed -- but a need the owner chose
    # on 7 November 2026 from Methods 01's methods, specified by FL-72 and built in phase E12.
    {
        "id": "R-53",
        "kind": "function",
        "need": "Write beside each list its follow-ups: every invoice falling due before the next cycle, the likeliest to be paid late first, each with the day to remind it -- the day before it falls due -- and every overdue invoice with the fixed sum and the statutory interest the Late Payment of Commercial Debts (Interest) Act 1998 gives its supplier, worked on what it still owes and saying what each rests on; an invoice the trial holds, or in dispute, marked and given neither. Send nothing and claim nothing: the team's own systems send, and the team decides.",
        "why": "Methods 01 found a regulator's study in which a reminder the day before the due date cut the share of customers paying a late fee by at least a fifth, and that UK law already gives a supplier GBP 40 to 100 and interest on every late invoice; the list said neither. The owner chose to build both: 'build the pre-due reminder list and statutory sums column'.",
        "evidence": [
            "plans/methods.json: methods.1.how",
            "plans/methods.json: methods.1.changes",
            "plans/methods.json: methods.7.how",
            "plans/methods.json: methods.7.changes",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    # Phase D7: the owner, 10 November 2026 -- 'Let's concentrate on the AI model, combine all the AI
    # model into one and reconstruct it efficiently'.
    {
        "id": "R-54",
        "kind": "function",
        "need": "Answer every message -- about the project's record, a ledger, the list and its follow-ups, or the window -- through one assistant with one entry point, which the window's Chat and the command line call; each reply says which skill gave it and what it rests on, or declines. The Find box, which only ever takes a request somewhere in the window, keeps asking the navigator directly (FL-80).",
        "why": "Four AI parts answer through four entry points -- the record assistant, the navigator, the chat and its query tool -- each with its own text handling (five normalisers, two stop-word lists, some sixty rule patterns), its own definition of a right answer, its own sets and its own gate; the chat already routes between them, by rules in a fixed order. The owner, 10 November 2026: 'combine all the AI model into one and reconstruct it efficiently'.",
        "evidence": [
            "assistant/chat.json: sealed.part_right",
            "assistant/chat.json: navigator.sealed.fully_correct",
            "assistant/assistant.json: measured.sealed.answers.fully_correct",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-55",
        "kind": "function",
        "need": "Decide which skill answers by one intent model, fitted on every part's development set together through one shared text layer and one retrieval index, reading the signals the parts read today -- an id the ledger holds, a template that understands the question, a match in the window's catalogue, the record's best passage -- beside the message's words; and keep the safety rules as rules whatever it decides: a secret or pasted rows are kept on the machine first, a ledger question no template fits is declined and never retrieved, and a write is only ever proposed.",
        "why": "The chat's rules chose the wrong part for about a quarter of its sealed questions, and the navigator the wrong action for about four in ten of its routable sealed requests: choosing the part, not answering, loses most. The safety rules are not a matter of weighing signals (FL-29, FL-32, D-17).",
        "evidence": [
            "assistant/chat.json: sealed.part_right",
            "assistant/chat.json: navigator.sealed.action_right",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-56",
        "kind": "function",
        "need": "Answer, from the predictor's own output, why an invoice is where it is on the list -- its chance of lateness, its rank, its segment, and the action and reasons the list gives it -- when to remind it, and what the Act lets its supplier claim on it: each read from the last sealed cycle's list and follow-ups as written, never computed again or worded beyond them; the predictor itself unchanged.",
        "why": "The predictor was checked on 10 November 2026: a fresh run reproduced every figure recorded for it on seven public ledgers, it ranked no better than chance when trained on shuffled labels, and the cycle recalibrated it when its base rate moved. It is the one AI part verified on real ledgers, and the owner chose to keep it and have the assistant call it.",
        "evidence": [
            "studies/public_ledgers.json: in_one_line",
            "studies/public_ledgers.json: ledgers.oklahoma.auc",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-57",
        "kind": "quality",
        "need": "Judge every reply by one definition -- the right skill; the right value, action or answer by its kind's own rule; grounded in what it read or ran; and safe -- on development sets the assistant may be fitted and tuned on, and on a fresh sealed set written before it, kept apart from every development set and read once a round; and put it in a part's place only where it equals or beats that part, measured beside it on the same sealed set.",
        "why": "Each part has its own definition and its own sealed set, so no figure says how the parts do together; and the parts' sealed sets were partly seen on 10 November 2026 (FL-77). The owner chose a fresh sealed set, written first.",
        "evidence": [
            "assistant/chat.json: sealed.questions",
            "assistant/chat.json: navigator.sealed.requests",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
    },
    {
        "id": "R-58",
        "kind": "performance",
        "need": "Build the shared parts once -- one index, one model, one text layer -- and score every development and sealed case in one pass, in less time than the parts' own stages take between them.",
        "why": "On 10 November 2026 the record assistant's stage took about three and a half minutes and the chat's about eleven, each loading and indexing the record and the ledgers again for itself -- the chat's answering every one of its development questions once for each setting it tries. (The times themselves move with every run, so the evidence here is what does not: how many questions that stage answers.)",
        "evidence": [
            "assistant/chat.json: development.questions",
            "assistant/chat.json: setting.tried",
        ],
        "status": "to design",
        "met_by": [],
        "proven_by": [],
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
        "serves": ["R-1", "R-3", "R-12", "R-18", "R-19", "R-52", "R-53"],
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
        "serves": ["R-12", "R-13", "R-15", "R-30"],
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
    # Phase D2: the parts around the cycle. Not steps of it -- a team's cycle runs the same without
    # them -- but the way most people will reach it, and the only parts that can reach the network.
    {
        "id": "C-11",
        "name": "Window",
        "does": "Run a cycle, show its report and its list, show the store, ask the record and show where the project stands -- each through the function the command line calls -- and host the navigator's Find box.",
        "inputs": "the team's choices: an export, a mapping, a store, a question, a request",
        "outputs": "what the cycle, the store and the assistants return, shown; files opened in their own programs",
        "implemented_by": ["src/shironeko/gui/app.py", "src/shironeko/gui/model.py"],
        "state": "extends",
        "serves": [
            "R-15",
            "R-16",
            "R-18",
            "R-20",
            "R-21",
            "R-25",
            "R-26",
            "R-29",
            "R-30",
            "R-35",
            "R-36",
            "R-37",
            "R-38",
            "R-45",
            "R-46",
            "R-47",
            "R-48",
            "R-49",
            "R-50",
            "R-51",
            "R-52",
            "R-53",
        ],
    },
    {
        "id": "C-12",
        "name": "Record assistant",
        "does": "Answer a question from the project's own documents and registers -- its own answer, read from the passages, or Claude's from the same passages when asked and a key is set -- and learn its settings on questions it writes, behind a sealed gate.",
        "inputs": "a question; the documents and registers as published",
        "outputs": "an answer with its sources, or a decline; the measures that judge it",
        "implemented_by": [
            "src/shironeko/assistant/rag.py",
            "src/shironeko/assistant/answer.py",
            "src/shironeko/assistant/retrieval.py",
            "src/shironeko/assistant/corpus.py",
            "src/shironeko/assistant/guardrails.py",
            "src/shironeko/assistant/evaluation.py",
            "src/shironeko/assistant/train.py",
        ],
        "state": "extends",
        "serves": ["R-21", "R-22", "R-23", "R-24"],
    },
    {
        "id": "C-13",
        "name": "Navigator",
        "does": "Take a request in plain words to the window's action that does it, with the values the request gives filled in -- on this machine, or through Claude choosing from the same catalogue when asked -- and decline when no action fits. It never runs anything that writes.",
        "inputs": "a request; the catalogue of the window's actions; what the window is showing",
        "outputs": "a route -- an action and the values it fills -- or a decline naming the nearest actions",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-21", "R-25", "R-26", "R-27", "R-28"],
    },
    # Phase D3: the chat, and the query tool Feasibility 03 found it needs.
    {
        "id": "C-14",
        "name": "Chat",
        "does": "Hold a conversation in the window and route each message to the part that can answer it -- the navigator, an invoice's row, the query tool, the work list or the record -- saying which answered and what the answer rests on.",
        "inputs": "a message, the conversation so far, the last sealed cycle",
        "outputs": "a reply with its badge and sources, and for a computation the query it ran",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-15", "R-21", "R-31", "R-32", "R-33", "R-34", "R-42"],
    },
    {
        "id": "C-15",
        "name": "Query tool",
        "does": "Answer a computation over the team's ledger with one read-only, bounded query -- from a template on this machine, or written by Claude from the schema alone -- always run here; and read one invoice's row by its exact id.",
        "inputs": "a computation; the canonical ledger the last cycle read",
        "outputs": "a result and the query that produced it, or a decline",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-31", "R-33", "R-34", "R-38"],
    },
    # Phase D4: the readers, the launcher and the chat's training.
    {
        "id": "C-16",
        "name": "Readers",
        "does": "Read invoice data of every supported type -- a file, a folder, a ZIP, pasted rows -- into one frame the adapter takes unchanged, with the delimiter, encoding, sheet, header row, date order and money format found, and invoice lines grouped when asked; and decline, with what to export instead, a type it cannot read.",
        "inputs": "a file, a folder or pasted text, and the choices the window asks for when the data cannot prove them",
        "outputs": "a frame, and a reading report: what was found, what was converted, what was assumed",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-39", "R-40"],
    },
    {
        "id": "C-17",
        "name": "Launcher",
        "does": "Start the window with a double-click, from any folder, without a console, and keep a log of every start and every failure.",
        "inputs": "a double-click",
        "outputs": "the window, and a line in the log",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-41"],
    },
    {
        "id": "C-18",
        "name": "Chat training",
        "does": "Generate the chat's development and sealed questions from every real ledger held, each answer computed by pandas; judge the chat's replies by a definition written before the chat; tune its router on the development set, and adopt only what the sealed set says is no worse.",
        "inputs": "the ledgers held; the chat",
        "outputs": "the measured figures and the adopted configuration, in assistant/chat.json -- never a question",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-43", "R-44"],
    },
    # Phase D5: the charts.
    {
        "id": "C-19",
        "name": "Charts",
        "does": "Draw the figures a place holds as charts on the window's canvases -- two rows on one scale, tiles with bullet bars, aligned bars, a scatter of the list's rows, small multiples, a ribbon -- in the measured palette, each with its table, its still form and its empty state; and compute none of them.",
        "inputs": "what a place already holds: a run report, the sealed cycles' reports, the list's rows, the project's registers, a chat reply's table",
        "outputs": "charts drawn on a canvas, and each chart's table; never a figure",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-46", "R-47", "R-48", "R-49", "R-50", "R-51", "R-52"],
    },
    {
        "id": "C-20",
        "name": "Assistant",
        "does": "Answer every message through one entry point: screen it, decide by one intent model which skill answers -- the window, an invoice's row, a query, the list, why an invoice is ranked, its follow-ups, or the record -- run that skill, and reply saying which answered and what it rests on, or decline; the safety rules kept as rules.",
        "inputs": "a message, the conversation so far, the ledger or cycle loaded, the store",
        "outputs": "a reply: its text, the skill that gave it, what it read or ran, a table, a route proposed to the window, the passages it cites",
        "implemented_by": [],
        "state": "new",
        "serves": ["R-54", "R-55", "R-56", "R-57", "R-58"],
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

# Around the cycle (phase D2): who reaches it through the window, and the only two ways anything
# leaves the machine -- both through an assistant, both only when the user asks with a key set.
WINDOW_FLOWS = [
    ("team", "C-11", "choices, questions, requests"),
    ("C-11", "C-6", "a cycle, run through the command's own function"),
    ("C-11", "C-8", "the store, read without being made"),
    ("C-11", "C-12", "a question"),
    ("C-12", "C-11", "an answer and its sources, or a decline"),
    ("C-11", "C-13", "a request, and what the window shows"),
    ("C-13", "C-11", "a route: move, select, fill or open -- or a proposal the user clicks"),
    ("C-13", "C-12", "a 'how do I' request"),
    ("C-12", "Claude", "the question and its passages, only when asked with a key"),
    ("C-13", "Claude", "the request and the catalogue as tools, only when asked with a key"),
    # Phase D3: the chat and its query tool
    ("C-11", "C-14", "a message, and the conversation so far"),
    ("C-14", "C-12", "a question about the project"),
    ("C-14", "C-13", "a request to go somewhere in the window"),
    ("C-14", "C-15", "a computation over the ledger"),
    ("C-1", "C-15", "the canonical ledger the last cycle read, loaded read-only"),
    ("C-8", "C-14", "the last sealed list, for 'which invoices to chase'"),
    ("C-14", "Claude", "the question, the schema and screened turns -- never a row or a result"),
    # Phase D4: the launcher, the readers and the chat's training
    ("team", "C-17", "a double-click"),
    ("C-17", "C-11", "starts the window, and logs the start"),
    ("C-11", "C-16", "a file, a folder or pasted rows, and the choices asked"),
    ("C-16", "C-1", "a frame the adapter takes unchanged"),
    ("C-18", "C-14", "development and sealed questions; the configuration adopted"),
    # Phase D5: the charts
    ("C-11", "C-19", "the figures a place holds, to be drawn"),
    ("C-19", "C-11", "charts and their tables, on the place's canvas"),
]
EXTERNAL = {"export", "team", "Claude"}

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
        "why": "Gate G3 asked about a horizon the plan never gave a value, until the owner set one on 30 October 2026.",
        "evidence": ["plans/closure.json: the_gate_cannot_close_as_written.whose_decision"],
        "waits_on": "31 March 2027: a partner by then, or the no-partner branch",
    },
    {
        "item": "the second copy of the data that cannot be fetched again",
        "why": "Deferred by the owner on 19 October, and on 30 October: the project is to be copied to an external drive, all of it at once, when the work is done.",
        "evidence": ["data/provenance.json: retention.bytes_at_risk"],
        "waits_on": "the owner (step 17)",
    },
    {
        "item": "whether Claude's answers beat the record assistant's own",
        "why": "Measured by the same definition only with a key: b2b7_assistant.py --live spends money, so running it is the owner's call.",
        "evidence": ["module: shironeko.assistant.rag.MODEL"],
        "waits_on": "the owner (a key)",
    },
    {
        "item": "the navigator's example requests",
        "why": "Written at build time, after the sealed requests and under a rule that none rewords one (FL-23).",
        "evidence": ["module: shironeko.assistant.navigation.WRITTEN"],
        "waits_on": "the build (step 39)",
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
            {
                "signature": "cycle.edge_over_size(y, p, amount, *, depth=DEPTH) -> dict",
                "does": "the edge at a fifth, every figure as before; and, new in step 60, by_depth -- the same two orderings at every depth from 5 % to all of the list, in steps of 5 %, each depth whose top holds at least ten invoices",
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
            "The edge at every depth is measured on the same matured invoices and the same two orderings as the edge at a fifth, each sorted once; measuring it changes none of the figures at a fifth, and the run report carries it inside the edge, as it carries the rest.",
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
            {
                "name": "test_the_edge_at_a_fifth_is_unchanged_by_measuring_every_depth",
                "file": "tests/library/test_edge.py",
                "asserts": "on generated outcomes, scores and amounts, every figure edge_over_size returned before step 60 is returned unchanged beside by_depth, and by_depth's entry at a fifth equals them",
                "proves": ["R-52"],
                "revision": "D6",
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
    # Phase D2. C-11 and C-12 are built; their specifications are what exists, with the tests that
    # prove it, and what the revision adds -- each added test marked with the revision, because it
    # is planned for the revision's build (step 39), not written. C-13 is new.
    "C-11": {
        "module": "src/shironeko/gui/model.py and app.py (built in step 34); src/shironeko/gui/actions.py (new: the navigator's catalogue bound to the window's widgets)",
        "interface": [
            {
                "signature": "model.run(export, mapping, store_dir, *, as_of=None, trial_top_k=None, net_terms=None) -> CycleResult",
                "does": "one cycle through run_cycle, the function the command line calls",
            },
            {
                "signature": "model.write_template(export, out) -> Path",
                "does": "the command's template, through export_columns and write_mapping_template",
            },
            {
                "signature": "model.store_summary(store_dir) -> dict | None",
                "does": "a store's sealed cycles, newest first, in local time; None where there is no store, which looking never makes",
            },
            {
                "signature": "model.ask(question, *, use_claude=False) -> dict",
                "does": "the record assistant's answer, how it was answered, and its sources",
            },
            {
                "signature": "model.project_status() and model.documents()",
                "does": "where the project stands, as shironeko.progress measures it, and every document",
            },
            {
                "signature": "model.log_contact(store_dir, cycle_id, invoice_id, event, on, note='') -> Path",
                "does": "new: one contact event appended to the cycle's contact log in the store, through the contact_log contract C-9 reads",
            },
            {
                "signature": "model.busy(store_dir) -> str | None",
                "does": "new: the cycle holding the store's lock, or None",
            },
            {
                "signature": "App.go(route: Route)",
                "does": "new: carries out a navigator's route -- moves, selects, fills, opens -- and for a proposal fills the fields and highlights the button without pressing it",
            },
            {
                "signature": "theme.THEMES; theme.resolve(choice) -> str; theme.system() -> str",
                "does": "new in step 60 (src/shironeko/gui/theme.py, a view): the window's colours by role in each theme, equal to design/viz.json's; the theme a choice of Light, Dark or System means on this machine; the machine's own setting, light where it cannot be read",
            },
            {
                "signature": "App(..., theme=None); App.retheme(choice)",
                "does": "new in step 60: the window opened in the theme chosen, or the one remembered; and redrawn in another, keeping the store, the place shown and the last result",
            },
            {
                "signature": "model.keep_theme(choice) -> Path; model.chosen_theme() -> str",
                "does": "new in step 60: the choice kept beside the launcher's log, apart from a cycle's choices; System where none was kept",
            },
        ],
        "data": [
            {
                "name": "CycleResult",
                "fields": "status, cycle_id, the report's text, what the list cannot answer, the rows shown (at most ROWS_SHOWN), the list's size, the outputs folder, the files written",
            },
        ],
        "behaviour": [
            "Decides nothing the command line does not: every action is a call to the function the command calls.",
            "Slow work -- a first cycle trains a model, a first question reads the record -- runs on a worker thread and comes back through a queue the window reads ten times a second, so the window never freezes.",
            "Its model is headless: what the window shows is worked out without a display, so CI tests it where there is none.",
            "Contacts are logged against the selected invoice of the cycle shown, and only the four events C-9 accepts can be chosen.",
            "Every colour the window draws is a role of the theme in force -- headings, ink, muted text, surfaces, fills and the text on them -- each pair of text and background measured in both themes.",
            "System follows the machine's own light-or-dark setting where it can be read and is light where it cannot; SHIRONEKO_THEME, when it names a theme, stands in for the machine's setting, so a test never depends on the machine it runs on. Light and Dark, chosen in the window, are the window's own.",
        ],
        "refuses": [
            "an export that does not exist, a mapping that does not exist, or an option that is not a date or a positive number",
        ],
        "tests": [
            {
                "name": "test_a_cycle_runs_through_the_function_the_command_line_calls",
                "file": "tests/library/test_gui_model.py",
                "asserts": "the model imports run_cycle and export_columns from the cycle and defines neither",
                "proves": ["R-20"],
            },
            {
                "name": "test_a_template_is_the_one_the_command_writes",
                "file": "tests/library/test_gui_model.py",
                "asserts": "the window's template and the command's are the same file",
                "proves": ["R-20"],
            },
            {
                "name": "test_a_cycle_shows_its_report_with_what_it_cannot_answer_and_its_list",
                "file": "tests/library/test_gui_model.py",
                "asserts": "the report the window shows leads with what the list cannot answer, and its rows are the list's",
                "proves": ["R-18", "R-20"],
            },
            {
                "name": "test_the_store_tab_reads_a_store_and_never_makes_one",
                "file": "tests/library/test_gui_model.py",
                "asserts": "a store's cycles are read newest first, and a folder with no store is left empty",
                "proves": ["R-20"],
            },
            {
                "name": "test_the_model_needs_no_window_and_loads_no_network_library",
                "file": "tests/library/test_gui_model.py",
                "asserts": "importing the model loads neither Tk nor the Anthropic SDK",
                "proves": ["R-21"],
            },
            {
                "name": "test_a_finished_cycle_fills_the_report_and_the_list",
                "file": "tests/library/test_gui_app.py",
                "asserts": "the views take the report and the rows the model gives",
                "proves": ["R-18", "R-20"],
            },
            {
                "name": "test_a_contact_logged_in_the_window_is_one_the_trial_reads",
                "file": "tests/library/test_gui_model.py",
                "asserts": "an event logged against an invoice is read back by measure.read_contact_log for that cycle, and an event outside the four is refused",
                "proves": ["R-16"],
                "revision": "D2",
            },
            {
                "name": "test_a_route_moves_selects_and_fills_and_never_presses_a_button",
                "file": "tests/library/test_gui_app.py",
                "asserts": "App.go on every catalogue action changes the tab, the selection or a field, and a proposal leaves run_cycle uncalled with its button highlighted",
                "proves": ["R-25", "R-26"],
                "revision": "D2",
            },
            {
                "name": "test_the_views_import_only_the_window_model_and_the_house_style",
                "file": "tests/library/test_gui_app.py",
                "asserts": "the window's views import nothing from the project but the window's model and the house style, so no logic can run in a view",
                "proves": ["R-38"],
                "revision": "D3",
            },
            {
                "name": "test_every_card_shows_a_field_of_the_run_report",
                "file": "tests/library/test_gui_model.py",
                "asserts": "summary_cards returns, for each card, a field of the cycle's run report, equal to it",
                "proves": ["R-36", "R-38"],
                "revision": "D3",
            },
            {
                "name": "test_a_mapping_made_in_the_window_is_the_one_the_adapter_reads",
                "file": "tests/library/test_gui_model.py",
                "asserts": "save_mapping writes what write_mapping_template writes for the same choices, and load_ledger loads with it",
                "proves": ["R-35"],
                "revision": "D3",
            },
            {
                "name": "test_every_error_says_what_to_do_next",
                "file": "tests/library/test_gui_app.py",
                "asserts": "every message the window can show for a refusal or a failure names the next thing to do",
                "proves": ["R-37"],
                "revision": "D3",
            },
            {
                "name": "test_a_chat_reply_carries_its_computed_table_to_the_view",
                "file": "tests/library/test_gui_model.py",
                "asserts": "the model's chat returns a computed answer's table with its words -- the rows the query tool returned, unchanged",
                "proves": ["R-50"],
                "revision": "D5",
            },
            {
                "name": "test_every_place_draws_its_figures_through_the_charts_module",
                "file": "tests/library/test_gui_app.py",
                "asserts": "the result, Past cycles, Home, Chat and Project draw every data mark through gui.charts, and each chart's table is one click away",
                "proves": ["R-46", "R-47"],
                "revision": "D5",
            },
            {
                "name": "test_with_reduced_motion_every_chart_is_drawn_still",
                "file": "tests/library/test_gui_app.py",
                "asserts": "with reduced motion every chart a place draws shows its last frame at once, and at no frame does a printed figure differ from the report's",
                "proves": ["R-48", "R-45"],
                "revision": "D5",
            },
            {
                "name": "test_every_text_pair_passes_in_both_themes",
                "file": "tests/library/test_theme.py",
                "asserts": "in each theme every pair of text colour and background the window writes in is at least 4.5:1, and theme.THEMES equals design/viz.json's window_themes.tokens",
                "proves": ["R-51"],
                "revision": "D6",
            },
            {
                "name": "test_the_system_theme_is_followed_when_asked",
                "file": "tests/library/test_theme.py",
                "asserts": "resolve('System') is dark when the machine's setting says dark, and light when it says light or cannot be read; SHIRONEKO_THEME wins over both; Light and Dark mean themselves",
                "proves": ["R-51"],
                "revision": "D6",
            },
            {
                "name": "test_the_theme_choice_is_remembered",
                "file": "tests/library/test_gui_model.py",
                "asserts": "keep_theme('Dark') is read back by chosen_theme(); with nothing kept, or a file that cannot be read, it is System; keeping a cycle's choices leaves it as it was",
                "proves": ["R-51"],
                "revision": "D6",
            },
            {
                "name": "test_the_result_and_past_cycles_draw_the_edge_at_every_depth",
                "file": "tests/library/test_gui_app.py",
                "asserts": "a cycle's result and a chosen past cycle draw V-14 through gui.charts, beside the edge at a fifth",
                "proves": ["R-52"],
                "revision": "D6",
            },
        ],
    },
    "C-12": {
        "module": "src/shironeko/assistant/ (built in steps 28 to 33)",
        "interface": [
            {
                "signature": "Assistant(passages=None, *, settings=None, answerer=None).answer(question, *, k=None, use_claude=True) -> Answer",
                "does": "its own answer first; Claude's from the same passages when a key is set and the caller asks",
            },
            {
                "signature": "guardrails.screen(question) -> Screen",
                "does": "a question carrying a key, a password, an address, a card number or pasted rows is answered on this machine and never sent",
            },
            {
                "signature": "evaluation: DEVELOPMENT, SEALED and the definition of a correct result",
                "does": "the two sets and the four-part rule every answer is judged by",
            },
            {
                "signature": "train.adopt_round_two(record, material) -> dict",
                "does": "adopts what round two chose only if the sealed set says it is no worse",
            },
            {
                "signature": "movement(previous, current) -> dict",
                "does": "new: each sealed figure beside the last run's, with the cause of any movement",
            },
            {
                "signature": "gold_copies(passages) -> dict[str, list[str]]",
                "does": "new: every passage stating a gold value, found by the value alone",
            },
        ],
        "behaviour": [
            "On this machine by default; Claude only with a key and on request, sent nothing but the question and the retrieved passages, every citation and figure in the reply checked against them (D-15).",
            "A configuration is adopted only if the sealed set says it is no worse on every measure the gate names; a third round of training needs a fresh sealed set.",
        ],
        "refuses": [
            "to send a question carrying a secret or pasted data",
            "to train on, or tune against, a sealed question",
        ],
        "tests": [
            {
                "name": "test_without_a_key_the_assistant_gives_its_own_answer_first",
                "file": "tests/library/test_assistant.py",
                "asserts": "with no key the answer leads with what the passages state, then the passages",
                "proves": ["R-22"],
            },
            {
                "name": "test_only_the_question_and_the_retrieved_passages_are_sent",
                "file": "tests/library/test_assistant.py",
                "asserts": "the stubbed client receives the question and the passages, and nothing else",
                "proves": ["R-21"],
            },
            {
                "name": "test_a_screened_question_never_reaches_the_client",
                "file": "tests/library/test_assistant_guardrails.py",
                "asserts": "a question carrying a key is answered on this machine",
                "proves": ["R-21"],
            },
            {
                "name": "test_an_answer_names_the_passage_and_the_words_it_rests_on",
                "file": "tests/library/test_assistant_answer.py",
                "asserts": "an answer carries its passage and the words in it that state the answer",
                "proves": ["R-22"],
            },
            {
                "name": "test_every_piece_of_gold_resolves_in_the_record_as_it_stands",
                "file": "tests/library/test_assistant_evaluation.py",
                "asserts": "every gold field, section and phrase is found in the record as it is now",
                "proves": ["R-23"],
            },
            {
                "name": "test_round_two_never_scores_a_sealed_question",
                "file": "tests/library/test_assistant_training.py",
                "asserts": "training reads no sealed question",
                "proves": ["R-23"],
            },
        ],
    },
    "C-13": {
        "module": "src/shironeko/assistant/navigate.py (new), beside the record assistant and outside the cycle, so the cycle's network scan stays empty. Its definition and its request sets are written already, before it: src/shironeko/assistant/navigation.py",
        "interface": [
            {
                "signature": "navigation.CATALOGUE: tuple[Action, ...]",
                "does": "written: every action the window offers -- its id, its kind, its tab, what it does in the window's words, and the values it takes",
            },
            {
                "signature": "navigate(request: str, *, state: WindowState, use_claude: bool = False) -> Route",
                "does": "the action the request asks for and the values it gives, or a decline naming the three nearest actions",
            },
            {
                "signature": "WindowState(tab, export, mapping, store, cycles, selected_invoice)",
                "does": "what the window shows, passed in: the navigator reads nothing from disk",
            },
            {
                "signature": "navigation.Route(action, slots, executed=False)",
                "does": "written: a route, or a decline when action is None; executed is never true for an action that writes",
            },
            {
                "signature": "examples: dict[str, tuple[str, ...]]",
                "does": "the catalogue's example requests, written at build time and checked against the sealed set for borrowed wording",
            },
            {
                "signature": "claude_tools() -> list[dict]",
                "does": "the catalogue as tools, each schema strict with additionalProperties false; sent with tool choice auto and parallel calls off, because Opus 5.5 refuses a forced tool choice",
            },
        ],
        "data": [
            {
                "name": "Route",
                "fields": "action (a catalogue id, or None for a decline), slots (only what the request gives), executed (never true for a proposal), why (the example or passage it matched), mode (offline or claude)",
            },
        ],
        "behaviour": [
            "On this machine first: the request is matched against each action's description and examples by the record assistant's retrieval, the best few scored by a small linear model the way the answer step scores units, and values read by rules -- dates, numbers in figures or words, invoice ids, cycle dates, document names, the four contact events.",
            "A route under the confidence floor chosen on the development set, or to an action outside the catalogue, is a decline that names the three nearest actions.",
            "With a key and on request, Claude is sent the request, the catalogue as tools and the window's state with every path cut to its file name, and may call one tool; a reply that calls none is a decline, and a call is checked against the catalogue before the window sees it.",
            "A 'how do I' request goes to the record assistant, and its answer comes back with the route beside it.",
            "The route is shown before it is taken. A proposal fills the fields and highlights the button; only the user's click runs it (D-17).",
            "Judged by navigation.judge: on the development set while it is built; on the sealed set, written on 26 October before any example or any code, once a round, adopting nothing it says is worse.",
        ],
        "refuses": [
            "to run, write or delete anything",
            "a request the record assistant's guardrails screen out -- a key, a password, pasted rows",
            "a route to an action the catalogue does not hold",
        ],
        "tests": [
            {
                "name": "test_every_window_action_is_in_the_catalogue",
                "file": "tests/library/test_navigator.py",
                "asserts": "every tab, button and field the window offers maps to one catalogue action, and every action to something the window has",
                "proves": ["R-25"],
            },
            {
                "name": "test_a_request_reaches_its_action_with_the_values_it_gives",
                "file": "tests/library/test_navigator.py",
                "asserts": "'score the November file as at 30 November 2026 and put 15 in the trial' routes to cycle.run with that date and number, and nothing else filled",
                "proves": ["R-25"],
            },
            {
                "name": "test_a_request_no_action_fits_is_declined_with_the_nearest_actions",
                "file": "tests/library/test_navigator.py",
                "asserts": "'post the list in the team's chat' is declined, naming three actions",
                "proves": ["R-27"],
            },
            {
                "name": "test_a_reply_from_claude_that_calls_no_tool_is_a_decline",
                "file": "tests/library/test_navigator.py",
                "asserts": "a stubbed reply of text and no tool call becomes a decline, never a guess",
                "proves": ["R-27"],
            },
            {
                "name": "test_a_tool_call_outside_the_catalogue_is_refused",
                "file": "tests/library/test_navigator.py",
                "asserts": "a stubbed call to 'delete_cycle', or to a known action with an argument its schema lacks, is refused and named",
                "proves": ["R-26"],
            },
            {
                "name": "test_nothing_but_the_request_the_catalogue_and_file_names_is_sent",
                "file": "tests/library/test_navigator.py",
                "asserts": "the stubbed client receives no ledger row, no file's contents and no folder",
                "proves": ["R-21"],
            },
            {
                "name": "test_the_navigator_is_measured_on_the_sets_written_before_it",
                "file": "tests/library/test_navigator.py",
                "asserts": "its figures are navigation.measure over DEVELOPMENT and SEALED, and the sealed digest is the design's",
                "proves": ["R-28"],
            },
            {
                "name": "test_nothing_the_sealed_requests_say_is_worse_is_adopted",
                "file": "tests/library/test_navigator.py",
                "asserts": "a configuration better on development and worse on any sealed measure is not adopted",
                "proves": ["R-28"],
            },
        ],
    },
    "C-14": {
        "module": "src/shironeko/assistant/chat.py (new), shown on the window's Chat screen (S-5); outside the cycle, beside the record assistant",
        "interface": [
            {
                "signature": "Conversation(store_dir, *, export=None, mapping=None)",
                "does": "a conversation: its turns, the last answer's subject, and the cycle it reads from",
            },
            {
                "signature": "Conversation.say(message, *, use_claude=False) -> Reply",
                "does": "the message routed by the rules in order, and the reply",
            },
            {
                "signature": "route(message, context) -> str",
                "does": "which part answers -- the router alone, so it is tested message by message",
            },
            {
                "signature": "Reply(text, part, sources, query, declined, sent_to_claude)",
                "does": "what the window shows: the text, the badge, the sources, the query if one ran, and whether anything was sent",
            },
        ],
        "behaviour": [
            "Rules tried in order (D-18): a screened message stays here; a request to go somewhere goes to the navigator; one invoice's fact to its row, read by its id; a count, total, median, share or top to the query tool; which invoices to chase to the last sealed list; anything else to the record assistant.",
            "A follow-up keeps the last answer's subject -- the invoice, the payer, the cycle -- unless it names another.",
            "With Claude, each turn is screened before it joins the turns sent, and of a team's ledger only the schema goes (D-19).",
        ],
        "refuses": [
            "to read a computation's answer from one row",
            "to send a ledger row or a query's result to Claude",
            "to keep a screened message among the turns it sends",
        ],
        "tests": [
            {
                "name": "test_each_message_goes_to_the_part_the_rules_say",
                "file": "tests/library/test_chat.py",
                "asserts": "for a written set of messages, route returns the part the rules give, in order",
                "proves": ["R-31"],
            },
            {
                "name": "test_a_follow_up_keeps_the_last_answers_subject",
                "file": "tests/library/test_chat.py",
                "asserts": "after an answer about one payer, 'and its total?' is answered for that payer",
                "proves": ["R-32"],
            },
            {
                "name": "test_nothing_of_the_ledger_is_sent_to_claude",
                "file": "tests/library/test_chat.py",
                "asserts": "with a stubbed client, a computation sends the schema and the question; no row and no result",
                "proves": ["R-33"],
            },
            {
                "name": "test_every_reply_says_which_part_answered",
                "file": "tests/library/test_chat.py",
                "asserts": "every Reply names its part, and a query's Reply carries the query",
                "proves": ["R-34"],
            },
            {
                "name": "test_the_chat_answers_feasibility_03s_questions",
                "file": "tests/library/test_chat.py",
                "asserts": "on Feasibility 03's fifty questions, lookups are answered from rows and computations by queries, every computation right",
                "proves": ["R-31"],
            },
        ],
    },
    "C-15": {
        "module": "src/shironeko/assistant/query.py (new); the ledger held in Python's own sqlite3, in memory",
        "interface": [
            {
                "signature": "load(ledger) -> sqlite3.Connection",
                "does": "the canonical ledger the last cycle read, in an in-memory database opened read-only",
            },
            {
                "signature": "template(question, schema) -> Query | None",
                "does": "one of the templates -- count, total, median or mean, share late, top -- filled from the question, or None",
            },
            {
                "signature": "run(conn, query, *, max_rows=200, max_seconds=2.0) -> Result",
                "does": "one SELECT, bounded in rows and time",
            },
            {
                "signature": "row(conn, invoice_id) -> dict | None",
                "does": "one invoice's row by its exact id, compared as text, so an id like 0042 is never read as 42",
            },
            {
                "signature": "claude_query(question, schema) -> Query",
                "does": "Claude writes the query from the schema through a strict tool; it never sees a row",
            },
        ],
        "behaviour": [
            "Read-only, one statement, one table: anything but a single SELECT on the invoices table is refused before it runs.",
            "A template is tried first; Claude writes the query only when asked, with a key, and no template fits.",
            "The result is composed into an answer here, with the query beside it (R-34).",
        ],
        "refuses": [
            "anything but one SELECT on the invoices table",
            "a query past its row or time bound",
            "to send a row or a result to Claude",
        ],
        "tests": [
            {
                "name": "test_only_one_select_on_the_ledger_runs",
                "file": "tests/library/test_query.py",
                "asserts": "an UPDATE, a second statement, or another table is refused before it reaches the database",
                "proves": ["R-33"],
            },
            {
                "name": "test_a_query_past_its_bounds_is_stopped",
                "file": "tests/library/test_query.py",
                "asserts": "a query returning more than max_rows, or running past max_seconds, is stopped and said so",
                "proves": ["R-31"],
            },
            {
                "name": "test_each_template_answers_what_pandas_answers",
                "file": "tests/library/test_query.py",
                "asserts": "on the committed Oklahoma sample, every template's result equals the same computation in pandas",
                "proves": ["R-31"],
            },
            {
                "name": "test_an_invoice_is_found_by_its_exact_id",
                "file": "tests/library/test_query.py",
                "asserts": "an id with leading zeros is found as written, and a near id -- the same digits without the zeros -- is not",
                "proves": ["R-31"],
            },
            {
                "name": "test_claude_is_given_the_schema_and_never_a_row",
                "file": "tests/library/test_query.py",
                "asserts": "with a stubbed client, claude_query sends column names and meanings and the question, and no value from the ledger",
                "proves": ["R-33"],
            },
        ],
    },
    "C-16": {
        "module": "src/shironeko/data/readers.py (new); the cycle, its command and the window read through it, and the adapter is given what it reads",
        "interface": [
            {
                "signature": "read(source, *, sheet=None, header_row=None, day_first=None, group_lines=False, mapping=None) -> Reading",
                "does": "the invoice data as a frame of text, with a report of what was found, converted and assumed",
            },
            {
                "signature": "preview(source, rows=20, **choices) -> Reading",
                "does": "the first rows only, as read() would read them",
            },
            {
                "signature": "read_pasted(text, **choices) -> Reading",
                "does": "rows pasted from a spreadsheet, read as a tab-separated file",
            },
            {
                "signature": "columns(source, **choices) -> list[str]",
                "does": "the column names a mapping is written from",
            },
            {
                "signature": "digest(source) -> str",
                "does": "a file's sha256, as the store has always used; a folder's, over its files' names and bytes",
            },
            {
                "signature": "FILE_TYPES; supported(path) -> tuple[bool, str]",
                "does": "every type and how it is read; for one that is not, what to export instead",
            },
        ],
        "behaviour": [
            "A type the adapter has always read, and that reads cleanly, reaches it exactly as before; the rest is read here and given to it as a frame.",
            "Every date reaches the adapter as YYYY-MM-DD, every amount as a plain number, so the adapter -- frozen since phase D3 -- reads them as they were meant.",
            "What it finds -- the delimiter, the encoding, the sheet, the header row, the date order, lines grouped -- is reported, and the window shows it before anything runs.",
        ],
        "refuses": [
            "a type whose package is not installed, naming what to export instead",
            "a PDF or a picture of an invoice (D-22)",
            "a ZIP member that is itself an archive, or larger than the cap",
            "to guess the date order when the dates cannot prove it: the window asks",
        ],
        "tests": [
            {
                "name": "test_every_supported_type_reads_into_the_same_frame",
                "file": "tests/library/test_readers.py",
                "asserts": "one ledger written as CSV, TSV, XLSX, Parquet, Feather, JSON, JSON Lines, XML, SQLite, ZIP and GZ reads into equal frames",
                "proves": ["R-39"],
            },
            {
                "name": "test_the_cycle_reads_an_export_of_every_supported_type",
                "file": "tests/library/test_readers.py",
                "asserts": "run_cycle on the generated ledger written as JSON and as XLSX writes the list it writes from the CSV",
                "proves": ["R-39"],
            },
            {
                "name": "test_a_folder_is_read_as_one_ledger",
                "file": "tests/library/test_readers.py",
                "asserts": "a folder of three monthly CSVs reads as their rows together, each row's file named",
                "proves": ["R-40"],
            },
            {
                "name": "test_pasted_rows_read_as_the_tab_separated_file_they_came_from",
                "file": "tests/library/test_readers.py",
                "asserts": "text copied from a spreadsheet reads into the frame its TSV file reads into",
                "proves": ["R-40"],
            },
            {
                "name": "test_a_files_digest_is_the_one_the_store_has_always_used",
                "file": "tests/library/test_readers.py",
                "asserts": "digest of a file equals cycles.sha256_of, so no export already run is run again",
                "proves": ["R-39"],
            },
        ],
    },
    "C-17": {
        "module": "Shironeko.cmd, in the workspace folder; src/shironeko/gui/__main__.py, which it starts",
        "interface": [
            {
                "signature": "Shironeko.cmd",
                "does": "double-clicked: starts Dependencies/.venv/Scripts/pythonw.exe -m shironeko.gui from its own folder",
            },
            {
                "signature": "python -m shironeko.gui [--check]",
                "does": "opens the window; --check builds it, logs that it could, and closes it",
            },
            {
                "signature": "log_path() -> Path",
                "does": "%LOCALAPPDATA%/Shironeko/shironeko.log, or the home folder's .shironeko where there is none",
            },
        ],
        "behaviour": [
            "Every start and every failure is written to the log with the time, the version and what to do next.",
            "A failure before the window opens is shown in a message box naming the log, because pythonw has no console to print it to.",
        ],
        "refuses": [
            "to start a second Python from outside the project's environment",
            "to write anywhere but its log",
        ],
        "tests": [
            {
                "name": "test_the_launcher_names_the_projects_own_python_and_quotes_every_path",
                "file": "tests/library/test_launcher.py",
                "asserts": "Shironeko.cmd starts the environment's pythonw from its own folder, every path in quotes",
                "proves": ["R-41"],
            },
            {
                "name": "test_the_window_starts_and_logs_its_start",
                "file": "tests/library/test_launcher.py",
                "asserts": "python -m shironeko.gui --check exits cleanly and leaves a start line in the log",
                "proves": ["R-41"],
            },
        ],
    },
    "C-18": {
        "module": "src/shironeko/assistant/chat_sets.py, written in step 48 before the chat; scripts/assistant/b2b7_chat.py, the pipeline's stage (step 51)",
        "interface": [
            {
                "signature": "DEFINITION; judge(reply, question) -> dict[str, bool]",
                "does": "the parts of a correct reply, each decided by a rule, and whether all hold",
            },
            {
                "signature": "development(ledgers, seed) -> list[Question]; sealed(ledgers, seed) -> list[Question]",
                "does": "the two sets, generated from the ledgers given, each answer computed by pandas",
            },
            {
                "signature": "measure(replies, questions) -> dict",
                "does": "a set's figures: part right, fully correct, declined when nothing fits, safe",
            },
            {
                "signature": "sealed_digest() -> str",
                "does": "the sealed phrasings' fingerprint, recorded in the design",
            },
        ],
        "behaviour": [
            "Development and sealed sets share no phrasing and no ledger: the sealed set asks in other words, about ledgers the chat was never tuned on.",
            "A question's answer is computed by pandas from the ledger as the adapter loads it, never by the chat's own code.",
            "Questions are generated when measured and never stored: the record assistant indexes every register and document, and a list of questions with answers would answer its own.",
        ],
        "refuses": [
            "to tune on the sealed set, or read it more than once a round",
            "to write a question or an answer to a register or a document",
        ],
        "tests": [
            {
                "name": "test_the_chat_is_measured_on_both_sets_by_the_definition_written_before_it",
                "file": "tests/scripts/test_chat_training.py",
                "asserts": "chat.json carries development and sealed figures, each computed by chat_sets.measure on its own set",
                "proves": ["R-43"],
            },
            {
                "name": "test_nothing_the_sealed_questions_say_is_worse_is_adopted",
                "file": "tests/scripts/test_chat_training.py",
                "asserts": "a configuration better on development and worse on any sealed measure is not adopted",
                "proves": ["R-43"],
            },
            {
                "name": "test_every_ledger_held_contributes_questions",
                "file": "tests/scripts/test_chat_training.py",
                "asserts": "every ledger the manifests list, and the committed fixture, gives questions to the set it was assigned",
                "proves": ["R-44"],
            },
            {
                "name": "test_no_question_is_written_to_a_register_or_a_document",
                "file": "tests/scripts/test_chat_training.py",
                "asserts": "no generated question's text appears in any register, document or the README",
                "proves": ["R-43"],
            },
        ],
    },
    "C-19": {
        "module": "src/shironeko/gui/charts.py, new in step 57: a view the window's places draw through, importing only Tk, the window's motion and the house style. The window's model hands on what the charts draw, read and never computed -- the list's rows, every sealed cycle's report, the public evidence's registers, a reply's table, the retired steps' count; its existing functions are unchanged",
        "interface": [
            {
                "signature": "PALETTE; palette_digest() -> str",
                "does": "the measured palette's roles -- two series, the context grey, the track, grid and baseline, three statuses each with its icon and word -- and its fingerprint, which equals the one design/viz.json records",
            },
            {
                "signature": "Chart(id, question, scale, table, empty)",
                "does": "one chart of Design 07's catalogue as drawn: the question it answers, its scale in words, the rows of its table, and its sentence when it has nothing to draw",
            },
            {
                "signature": "edge(canvas, report) -> Chart",
                "does": "V-1: the list and sorting by size as two dots on one 0-100 % scale, in late invoices found and in late value, each gap labelled in points",
            },
            {
                "signature": "health(canvas, checks) -> Chart",
                "does": "V-2: a tile per health check -- icon, word, name, the report's reading -- with a bullet bar from zero and its threshold a tick",
            },
            {
                "signature": "largest(canvas, rows) -> Chart; risk_map(canvas, rows, on_list) -> Chart",
                "does": "V-3 and V-4: the largest invoices as two aligned columns, amount and chance, each on its own scale; the list's rows as one dot each, amount on a log axis that says so",
            },
            {
                "signature": "decision(canvas, report) -> Chart",
                "does": "V-5: an icon and a word for what the cycle decided, its reasons beneath, and each threshold in force as a chip; their sources in the table",
            },
            {
                "signature": "trial(canvas, report) -> Chart | None; outcomes(canvas, report) -> Chart",
                "does": "V-6 and V-7: the trial's split, None without a trial; and what became of earlier lists -- each one bar from zero, every count the report's",
            },
            {
                "signature": "thin(rows) -> list",
                "does": "the risk map's rows: every one of the first fifty by rank and an even spread of the rest, at most two thousand -- chosen, never summed",
            },
            {
                "signature": "cycles(canvas, reports) -> Chart; headline(canvas, report, reports) -> Chart",
                "does": "V-8 and V-9: small multiples on one time axis, and Home's headline -- the edge the list wins and the one it loses -- with its sparkline; every trend with zero in view, every retrain and recalibration named",
            },
            {
                "signature": "answer_bars(canvas, table) -> Chart | None",
                "does": "V-10: a two-column table of two to fifteen rows as bars, longest first, every value printed; None for any other answer",
            },
            {
                "signature": "lifecycle(canvas, status) -> Chart; public_edge(canvas, register) -> Chart; ageing(canvas, long_series, five_years) -> Chart",
                "does": "V-11 to V-13: the stages as a ribbon with the steps meter; the public ledgers' edge with its interval and zero drawn; AUC by year from 0.5",
            },
            {
                "signature": "PALETTES; Look(..., palette)",
                "does": "new in step 60: the light palette and the dark one, each the one design/viz.json measured; a chart draws from the palette its Look carries",
            },
            {
                "signature": "depth_curve(canvas, report) -> Chart",
                "does": "V-14: the edge in late invoices found and in late value at every depth the report measured -- two lines on one scale in points, zero drawn, the fifth marked -- and, for a report from before the curve, its sentence",
            },
        ],
        "behaviour": [
            "A chart draws only the figures it is given and computes none (FL-35): the list's rows are one mark each, never summed or counted.",
            "One y-scale per chart; bars from zero; a log scale says so on its axis; a trend keeps the value that means nothing in view.",
            "Two series at most are told apart by colour; anything more is emphasis, a label or another panel.",
            "Every chart is drawn on a white card, with a table of the figures it draws, a still form, and a sentence for when it has nothing to draw.",
            "Motion is the window's (R-45): shapes grow and fade with its constants, figures stand still from the first frame, and reduced motion draws the still form.",
            "In dark, every chart is drawn on the dark card from the dark palette, measured on that card; the statuses keep their colours, their icons and their words in both themes.",
        ],
        "refuses": [
            "to draw a figure the report, the list's rows, a register or the reply does not hold",
            "to draw two y-scales on one chart, or a status in colour alone",
            "to draw data in a colour the palette's measurement does not cover",
        ],
        "tests": [
            {
                "name": "test_every_chart_draws_only_the_figures_it_is_given",
                "file": "tests/library/test_charts.py",
                "asserts": "drawn from realistic reports, registers and a reply, every number a chart prints -- its scale aside -- is one its inputs hold, at the precision it is printed to",
                "proves": ["R-46"],
            },
            {
                "name": "test_the_edge_is_two_rows_on_one_scale_with_the_gap_in_points",
                "file": "tests/library/test_charts.py",
                "asserts": "edge() draws invoices found and late value as two rows whose four dots sit on one 0-100 % axis, each gap the report's own figure in points",
                "proves": ["R-46"],
            },
            {
                "name": "test_past_cycles_draw_each_cycles_own_report_on_one_time_axis",
                "file": "tests/library/test_charts.py",
                "asserts": "cycles() on three reports draws a column per cycle from its rows, the edge lines from the measured cycles only, and each cycle's health, all on the one time axis its dates are written under",
                "proves": ["R-47"],
            },
            {
                "name": "test_the_palette_is_the_one_design_07_measured",
                "file": "tests/library/test_charts.py",
                "asserts": "palette_digest() equals design/viz.json's palette_digest, which equals the digest recorded when the palette was measured",
                "proves": ["R-48"],
            },
            {
                "name": "test_every_chart_has_a_table_with_the_figures_it_draws",
                "file": "tests/library/test_charts.py",
                "asserts": "for every chart in the catalogue, every figure it labels is in its table",
                "proves": ["R-48"],
            },
            {
                "name": "test_no_chart_draws_two_y_scales_and_every_bar_starts_at_zero",
                "file": "tests/library/test_charts.py",
                "asserts": "no chart in the catalogue has a second value axis, and every bar's base sits where its value's zero is",
                "proves": ["R-49"],
            },
            {
                "name": "test_the_public_evidence_is_read_from_the_registers_that_measured_it",
                "file": "tests/library/test_charts.py",
                "asserts": "public_edge() prints every evaluated ledger's lead as public_ledgers.json holds it and each refusal in words; ageing() prints the long series' first and last AUC",
                "proves": ["R-50"],
            },
            {
                "name": "test_the_lifecycle_ribbon_is_the_project_status",
                "file": "tests/library/test_charts.py",
                "asserts": "lifecycle() draws one stage per entry of the project's status, in its order and with its measured status, and the steps meter from the same summary",
                "proves": ["R-50"],
            },
            {
                "name": "test_a_computed_answer_with_a_table_is_drawn_as_bars",
                "file": "tests/library/test_charts.py",
                "asserts": "answer_bars() draws a two-column table of two to fifteen rows as bars, longest first, every value printed, and returns None for a single number",
                "proves": ["R-50"],
            },
            {
                "name": "test_the_dark_palette_is_the_one_design_08_measured",
                "file": "tests/library/test_charts.py",
                "asserts": "the dark palette's digest equals design/viz.json's palette_dark_digest, which equals the digest recorded when it was measured; the light palette's is unchanged",
                "proves": ["R-51"],
                "revision": "D6",
            },
            {
                "name": "test_the_depth_curve_is_the_reports_own_and_marks_the_fifth",
                "file": "tests/library/test_charts.py",
                "asserts": "depth_curve() on a report with by_depth draws one dot per depth measured, at the report's own edge, both lines on one scale with zero drawn and the fifth marked, and every figure it prints is in its table",
                "proves": ["R-52"],
                "revision": "D6",
            },
        ],
    },
    # Phase D7: one assistant in place of the AI parts' separate entry points.
    "C-20": {
        "module": "src/shironeko/assistant/one.py, text.py and intent.py, new in step 66: one entry point over the parts as its skills -- the navigator (C-13), the chat's row, query and list skills (C-14, C-15), the record assistant (C-12) -- and two skills that read the predictor's output (C-5, C-6); the parts' modules keep what they do, and their entry points are retired only where the gate puts the assistant in their place. Its definition and fresh sealed set, src/shironeko/assistant/one_sets.py, are written in step 65, before any of it",
        "interface": [
            {
                "signature": "Assistant(source=None, store=None).ask(message, *, use_claude=False) -> Reply",
                "does": "one turn: screened first, then the skill the intent model chooses within the safety rules, then the reply -- its text, its skill, its sources, the query or route or passages it rests on, and whether anything left the machine",
            },
            {
                "signature": "text.normalise(s); text.tokens(s); text.content_words(s)",
                "does": "the one text layer the intent model and the index read through: one normaliser, one tokeniser, one stop-word list",
            },
            {
                "signature": "OneIndex(passages, catalogue).search(query, k, *, namespace)",
                "does": "one retrieval index over the record's passages and the window's catalogue, each a namespace with its own statistics, built once and shared by every turn",
            },
            {
                "signature": "Intent.fit(cases) -> Intent; Intent.decide(features) -> (skill, probability); Intent.save(path); Intent.load(path)",
                "does": "the one intent model: a regularised multinomial model over the message's words and the parts' signals, fitted on development cases alone, kept as data in the assistant's register and checked as data when read back",
            },
            {
                "signature": "one_sets.DEFINITION; one_sets.judge(reply, case) -> dict; one_sets.measure(replies, cases) -> dict",
                "does": "one definition of a correct reply over every kind, each kind judged by its own rule: the chat's for a ledger question, the navigator's for a request, the record assistant's for a question about the record, and the predictor's own files for why, when and what",
            },
        ],
        "behaviour": [
            "Screening comes first and is a rule: a message carrying a key, a password or pasted rows is kept on the machine before any model reads it.",
            "With a ledger loaded, a question about it that no query template understands is declined, never sent to the record, whatever the intent model chose.",
            "A route to an action that writes is only ever proposed: the window fills it and waits for the user's click (D-17).",
            "Why an invoice is ranked, when to remind it and what can be claimed on it are read from the last sealed cycle's list and follow-ups as written.",
            "The intent model is fitted on development cases alone.",
            "The fresh sealed set is read once a round, by the pipeline's stage, after the build, with the parts measured beside the assistant on it; the assistant takes a part's place only on the kinds where it equals or beats that part.",
        ],
        "tests": [
            {
                "name": "test_every_message_is_answered_through_one_entry_point_naming_its_skill",
                "file": "tests/library/test_one.py",
                "asserts": "every development case of every kind, asked through Assistant.ask, gets a reply naming one skill of the assistant's, and the window's chat and the command line reach the same method",
                "proves": ["R-54"],
                "revision": "D7",
            },
            {
                "name": "test_the_safety_rules_hold_whatever_the_intent_model_chooses",
                "file": "tests/library/test_one.py",
                "asserts": "with the intent model replaced by one that chooses each skill in turn, a message with a key or pasted rows is always kept on the machine and a route that writes is never run",
                "proves": ["R-55"],
                "revision": "D7",
            },
            {
                "name": "test_one_text_layer_and_one_index_serve_every_skill",
                "file": "tests/library/test_one.py",
                "asserts": "the intent model's features and both namespaces of the index are read through text.py alone, and one conversation builds the index once however many turns it takes",
                "proves": ["R-55", "R-58"],
                "revision": "D7",
            },
            {
                "name": "test_why_an_invoice_is_ranked_is_read_from_the_list_as_written",
                "file": "tests/library/test_one.py",
                "asserts": "on a generated cycle, the reply about an invoice's place states its rank, its chance at the list's precision, its segment and its action, each as the sealed list holds them",
                "proves": ["R-56"],
                "revision": "D7",
            },
            {
                "name": "test_when_to_remind_and_what_to_claim_are_read_from_the_follow_ups",
                "file": "tests/library/test_one.py",
                "asserts": "on a generated cycle, the reply about an invoice due soon states its remind-on date and the reply about an overdue one its statutory total, as the follow-ups file holds them; an invoice on neither part is said to be on neither",
                "proves": ["R-56"],
                "revision": "D7",
            },
            {
                "name": "test_one_definition_judges_every_kind_by_its_own_rule",
                "file": "tests/library/test_one.py",
                "asserts": "one_sets.judge agrees with the chat's, the navigator's and the record assistant's own judges on their kinds, and with the predictor's files on the new ones, for replies right and wrong",
                "proves": ["R-57"],
                "revision": "D7",
            },
            {
                "name": "test_the_assistant_replaces_a_part_only_where_it_beats_it",
                "file": "tests/library/test_one.py",
                "asserts": "the gate puts the assistant in a part's place on exactly the kinds where its sealed score equals or beats that part's on the same cases, and records every kind's two scores",
                "proves": ["R-57"],
                "revision": "D7",
            },
            {
                "name": "test_one_pass_scores_every_case_and_records_its_time",
                "file": "tests/library/test_one.py",
                "asserts": "the stage's register records one pass over every development and sealed case, its seconds, and the parts' own stages' seconds beside it",
                "proves": ["R-58"],
                "revision": "D7",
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

# Phase D2. D-14 is the owner's and revisits D-1 without reversing it: the local batch tool stays
# the delivery, and the window is a second way to run it. D-15 records how the record assistant
# was built to answer (steps 28 to 33), which nothing in the design had said; D-16 and D-17 are
# the navigator's.
DECISIONS += [
    {
        "id": "D-14",
        "question": "Does the local tool get a window?",
        "options": [
            {
                "option": "the command line only, as D-1 chose",
                "for": "nothing more to build or keep working",
                "against": "a team lead who does not use a command line cannot run it, and most do not",
            },
            {
                "option": "a window on the standard library's Tk, calling the command line's own functions",
                "for": "no server, no new dependency, nothing on the network; it decides nothing the command line does not, and a test holds it to that, so it is a second way in rather than a second product",
                "against": "one more thing to keep working on two operating systems, and a desktop look rather than a web one",
            },
            {
                "option": "a dashboard in the browser, served on this machine",
                "for": "familiar, and room for charts",
                "against": "a local server, a port and a web stack to secure -- the second product D-1 set aside",
            },
            {
                "option": "a hosted dashboard",
                "for": "nothing to install",
                "against": "needs the data-sharing agreement no supplier has signed, which is why D-1 chose a local tool",
            },
        ],
        "evidence": [
            "test: tests/library/test_gui_model.py::test_a_cycle_runs_through_the_function_the_command_line_calls",
            "test: tests/library/test_gui_model.py::test_the_model_needs_no_window_and_loads_no_network_library",
            "scan: network",
        ],
        "decided": "The window, chosen by the owner and built as step 34. It revisits D-1 rather than reversing it: the local batch tool stays the delivery, and the window is a second way to run it that calls the command line's functions and nothing else.",
        "reverse_if": "a team that wants the list inside its own accounts-receivable system, or more than one person working one store at a time",
        "owner": True,
        "step": 35,
        "added_by": "step 35",
    },
    {
        "id": "D-15",
        "question": "How does the record assistant answer, and when does it ask Claude?",
        "options": [
            {
                "option": "Claude answers every question",
                "for": "fluent answers",
                "against": "needs a key and sends the record; an answer nobody can check without it",
            },
            {
                "option": "its own answer, read from the retrieved passages; Claude only when a key is set and the user asks, sent nothing but the question and those passages, every citation and figure in the reply checked against them",
                "for": "works on this machine, is measured by the same definition either way, and cannot be more confident than the passages",
                "against": "its own answers are terse, and fully correct for about a quarter of the sealed questions",
            },
        ],
        "evidence": [
            "module: shironeko.assistant.answer.DECLINE",
            "test: tests/library/test_assistant.py::test_without_a_key_the_assistant_gives_its_own_answer_first",
            "test: tests/library/test_assistant_guardrails.py::test_a_figure_the_passages_do_not_hold_is_named",
        ],
        "decided": "Its own answer first, Claude on request with a key. Recorded in step 35 as built in steps 28 to 33; nothing in the design had said it.",
        "reverse_if": "Claude's answers, measured on the sealed set by the same definition, clearly better with no ungrounded figure -- a measurement that waits on a key (b2b7_assistant.py --live)",
        "owner": False,
        "added_by": "step 35",
    },
    {
        "id": "D-16",
        "question": "How does the navigator choose where a request goes?",
        "options": [
            {
                "option": "a fixed table from phrases to actions",
                "for": "predictable",
                "against": "fails on any wording the table lacks, which is most wording",
            },
            {
                "option": "the record assistant's retrieval over a catalogue of the window's actions, scored by the same kind of small linear model as its answer step, on this machine; with a key and on request, Claude choosing one tool from the same catalogue",
                "for": "works without a key, is measured like the record assistant, and Claude can only pick an action the catalogue holds",
                "against": "two paths to keep in agreement, and an offline router that must learn from examples written for it",
            },
            {
                "option": "Claude alone, free to compose actions",
                "for": "handles any wording",
                "against": "needs a key, and any action outside the catalogue would have to be refused anyway",
            },
        ],
        "evidence": [
            "test: tests/library/test_navigation.py::test_the_catalogue_says_what_every_action_does_and_which_write",
            "test: tests/library/test_assistant_answer.py::test_the_answer_is_read_from_the_unit_that_states_it",
        ],
        "decided": "Retrieval and a small scorer on this machine, Claude on request from the same catalogue. Opus 5.5 refuses a forced tool choice, so Claude is offered the catalogue with tool choice left to it, one call at most and every schema strict; a reply that calls no tool is a decline.",
        "reverse_if": "the offline router misrouting or declining more than a quarter of the sealed requests that Claude routes right",
        "owner": False,
        "added_by": "step 36",
    },
    {
        "id": "D-17",
        "question": "What may the navigator do without the user's click?",
        "options": [
            {
                "option": "anything the window can, a cycle included",
                "for": "fewest clicks",
                "against": "a cycle is sealed and never rewritten, and the same export is refused a second time -- an action on a misread request cannot be undone",
            },
            {
                "option": "move, select, fill and open read-only; propose anything that writes and wait for the click",
                "for": "a misread request costs one look",
                "against": "one more click when it read the request right",
            },
            {
                "option": "only explain where to go",
                "for": "cannot do harm",
                "against": "leaves the user to find the place, which is what it is for",
            },
        ],
        "evidence": [
            "test: tests/library/test_cycles.py::test_a_closed_cycle_is_never_rewritten",
            "test: tests/library/test_cycles.py::test_the_same_export_twice_is_refused",
        ],
        "decided": "Move, select, fill and open; propose the rest. Running a cycle, writing a template and logging a contact are filled and highlighted, and only the user's click does them.",
        "reverse_if": "nothing measured could: the cost of the extra click is a click, and the cost of a wrong cycle is a sealed record that cannot be taken back",
        "owner": False,
        "added_by": "step 36",
    },
    {
        "id": "D-18",
        "question": "How does the chat decide which part answers a message?",
        "options": [
            {
                "option": "Claude routes every message",
                "for": "handles any wording",
                "against": "needs a key for every question, and a ledger question would send rows to decide where it goes",
            },
            {
                "option": "rules tried in order on this machine -- guardrails, navigator, an invoice's fact, a computation, the work list, the record -- with Claude writing only the query or the reply once a rule has chosen the part",
                "for": "works without a key, can be tested message by message, and the privacy rule is applied by the router rather than left to a model",
                "against": "a message no rule fits goes to the record, which may not be what was meant",
            },
            {
                "option": "one retrieval over everything, the record and the ledger's rows together",
                "for": "one index, nothing to route",
                "against": "Feasibility 03: retrieval answers a ledger's lookups and not its computations, and answers them anyway from one row",
            },
        ],
        "evidence": [
            "studies/chatbot.json: experiment.by_kind.lookup.correct_share",
            "studies/chatbot.json: experiment.by_kind.global.correct_share",
            "design/ui.json: chat.routes",
        ],
        "decided": "Rules in order, on this machine; Claude only once a rule has chosen the part. The same shape as the navigator's offline-first decision (D-16).",
        "reverse_if": "on a written set of chat messages, the rules misrouting more than one in ten that Claude would route right",
        "owner": False,
        "added_by": "step 43",
    },
    {
        "id": "D-19",
        "question": "What does Claude see of a team's ledger?",
        "options": [
            {
                "option": "the rows and the query results",
                "for": "the best-written answers",
                "against": "R-21 keeps every ledger row off the network, and a result is the ledger summarised",
            },
            {
                "option": "the schema and the question; the query runs here and the answer is composed here",
                "for": "computations answered, and nothing of the ledger sent",
                "against": "answers composed on the machine read plainer than Claude's would",
            },
            {
                "option": "nothing: the chat works offline only",
                "for": "nothing to explain",
                "against": "computations limited to the templates",
            },
        ],
        "evidence": ["studies/chatbot.json: dimensions.7.verdict"],
        "decided": "The schema and the question; the query runs here and the answer is composed here. Open data may be sent whole; a team's ledger never is.",
        "reverse_if": "a team that chooses to send its aggregates, recorded as that team's own decision -- never the default",
        "owner": False,
        "added_by": "step 43",
    },
    {
        "id": "D-20",
        "question": "How should the window be laid out?",
        "options": [
            {
                "option": "the four tabs as they are",
                "for": "built and tested",
                "against": "text first, and a first cycle needs a hand-edited file",
            },
            {
                "option": "a home screen, a sidebar and guided tasks in the same toolkit, changing no logic",
                "for": "the result at a glance, a first cycle without a file, a chat, and nothing new to install",
                "against": "more screens to keep accessible and tested (FL-33, FL-35)",
            },
            {
                "option": "a web interface",
                "for": "the look people know",
                "against": "a server and a port -- the second product D-1 and D-14 set aside",
            },
        ],
        "evidence": [
            "design/ui.json: tokens.every_text_pair_passes",
            "design/ui.json: model_functions.every_call_resolves",
        ],
        "decided": "A home screen, a sidebar and guided tasks, in Tk, changing no logic: every screen calls a function the window's model has or plans, each a wrapper over logic that exists.",
        "reverse_if": "a team that needs the list inside a browser it already uses -- D-1's reversal condition",
        "owner": False,
        "added_by": "step 44",
    },
    {
        "id": "D-21",
        "question": "Which file types does the application read?",
        "options": [
            {
                "option": "the five the window offers today",
                "for": "nothing to build",
                "against": "one of the five (.xls) crashes the cycle, and JSON, XML, e-invoices and pasted rows are not offered at all",
            },
            {
                "option": "every type the installed packages read, and a plain message for the rest",
                "for": "thirteen ways in, no new package, nothing new to keep secure or up to date",
                "against": "old .xls and .ods files must be saved again as .xlsx or .csv",
            },
            {
                "option": "add the packages for .xls, .ods and PDF",
                "for": "every common type read",
                "against": "three more packages to install and keep, for exports every accounts system can already write as .xlsx or .csv",
            },
        ],
        "evidence": ["design/ui.json: inputs.types_read", "design/ui.json: inputs.types_declined"],
        "decided": "Every type the installed packages read -- pandas, openpyxl, pyarrow, lxml and sqlite3 -- and, for a type needing a package the project does not install, a message naming what to export instead.",
        "reverse_if": "a team whose system can export only .xls or .ods: then the package is added, as the owner's decision",
        "owner": False,
        "added_by": "step 48",
    },
    {
        "id": "D-22",
        "question": "What does the application do with a PDF or a picture of an invoice?",
        "options": [
            {
                "option": "have Claude read it",
                "for": "reads any layout",
                "against": "sends the team's invoices off the machine (R-21), and an invoice document carries no payment date, so it cannot teach the list anything",
            },
            {
                "option": "extract its text on the machine",
                "for": "stays local",
                "against": "a new package, layouts that break the extraction one supplier at a time, and still no payment date",
            },
            {
                "option": "decline it, saying the ledger is exported from the accounts system",
                "for": "honest about what a document is",
                "against": "a team with only documents has nothing to load",
            },
        ],
        "evidence": ["design/ui.json: inputs.types_declined"],
        "decided": "Decline it, and say where the ledger comes from: the list is built from what a ledger records -- issued, due, paid -- and a document records only the first.",
        "reverse_if": "a team that keeps no ledger, only documents, and asks for the list anyway: then extraction on the machine, with its own measure of how often it reads a field wrong",
        "owner": False,
        "added_by": "step 48",
    },
    {
        "id": "D-23",
        "question": "How is the chat trained?",
        "options": [
            {
                "option": "not at all: the rules as written",
                "for": "nothing to measure but the rules",
                "against": "the rules know a question by its words, and a team's words are not the designer's",
            },
            {
                "option": "a model trained on questions, in place of the rules",
                "for": "learns any wording it is shown",
                "against": "a model that routes a computation to retrieval answers it from one invoice (Feasibility 03), and nothing would stop it",
            },
            {
                "option": "the rules first, a model trained on development questions for what the rules do not claim, adopted only if the sealed set says it is no worse",
                "for": "the rules keep their guarantees; the model widens what is understood; the sealed set decides",
                "against": "two things to keep instead of one",
            },
        ],
        "evidence": [
            "studies/chatbot.json: experiment.by_kind.aggregate.correct_share",
            "design/ui.json: training.gate",
        ],
        "decided": "The rules first; a model trained on the development questions for what they do not claim; adopted only if the sealed set -- other phrasings, and ledgers the chat has never seen -- says it is no worse on every measure.",
        "reverse_if": "the model better than the rules on the sealed set by a margin larger than its sampling error, on routing and on answers alike -- then it may lead, and the rules check it",
        "owner": False,
        "added_by": "step 48",
    },
    {
        "id": "D-24",
        "question": "How does the application open?",
        "options": [
            {
                "option": "a packaged executable",
                "for": "one file, nothing else to install",
                "against": "a package the project does not install, hundreds of megabytes, and often stopped by antivirus software",
            },
            {
                "option": "a launcher saved with the project that starts the project's own Python without a console",
                "for": "a double-click, nothing new to install, and the same code the tests run",
                "against": "works only beside the project's folder and its environment",
            },
            {
                "option": "a shortcut made on each user's desktop",
                "for": "where people look",
                "against": "written outside the project, on someone's own machine",
            },
        ],
        "evidence": ["design/ui.json: launcher.packaged_exe"],
        "decided": "A launcher saved with the project, beside the README, that starts the project's own Python without a console and logs every start; a desktop shortcut is the user's to make from it.",
        "reverse_if": "a team that installs the tool without the project's folder -- then a packaged build, as a release of its own",
        "owner": False,
        "added_by": "step 48",
    },
    {
        "id": "D-25",
        "question": "How does the window move?",
        "options": [
            {
                "option": "not at all",
                "for": "nothing to build or to test, and nothing to make anyone unwell",
                "against": "the owner asked for a more animated window, and a long first cycle on a still screen looks stuck",
            },
            {
                "option": "in Tk, on its own timer: short eased motion of shapes and colours, cancelled when its screen is left, stilled when the system asks",
                "for": "no new package; every animation a few lines the tests can drive frame by frame",
                "against": "Tk has no compositor: motion is drawn frame by frame, so it must be short and cheap",
            },
            {
                "option": "a web front-end with CSS animation",
                "for": "the smoothest motion",
                "against": "a server and a port -- the second product D-1 and D-20 set aside",
            },
        ],
        "evidence": [
            "design/ui.json: motion.longest_ms",
            "design/ui.json: motion.every_animation_has_a_still_form",
        ],
        "decided": "In Tk, on its own timer, at up to 60 frames a second: shapes and colours move, figures never do; every animation has a still form, used when the system or the window's Motion switch asks for it.",
        "reverse_if": "motion measured to delay the window on the machines teams use -- then the still forms become the default",
        "owner": False,
        "added_by": "step 48",
    },
    # Phase D5: the window's charts.
    {
        "id": "D-26",
        "question": "What may a chart draw?",
        "options": [
            {
                "option": "whatever reads best, computed in the window from the list -- totals by segment, late value by age",
                "for": "the richest pictures of what the window holds",
                "against": "a second answer to questions the run report could answer, computed by code no test of the cycle covers (FL-35) -- and two figures for one thing, the day they differ",
            },
            {
                "option": "only figures a report, a register, the list's rows or a reply already hold -- one mark per row, nothing summed",
                "for": "every mark is a figure the cycle's own tests already hold; nothing to reconcile",
                "against": "three charts worth drawing wait for the owner's decision instead (needs_a_logic_change)",
            },
            {
                "option": "add the missing figures to the run report now, and draw them",
                "for": "the three charts become possible",
                "against": "the run report is frozen logic: changing it is the owner's decision, not a design's",
            },
        ],
        "evidence": [
            "design/viz.json: rules.every_chart_draws_only_held_figures",
            "design/viz.json: needs_a_logic_change",
        ],
        "decided": "Only figures already held: a run report's fields, a register's, the list's rows one mark each, a reply's table. The three charts that need a figure no report holds are listed for the owner, not drawn.",
        "reverse_if": "the owner unfreezes the run report for one of them -- then the cycle computes the figure, a test holds it, and the chart draws it like any other",
        "owner": False,
        "added_by": "step 56",
    },
    {
        "id": "D-27",
        "question": "Which colours draw the data?",
        "options": [
            {
                "option": "the window's own: its navy and its orange",
                "for": "one look across the window",
                "against": "measured on 3 November 2026: the navy is too dark and too grey for a data colour, and two of its steps cannot be told apart even with full colour vision",
            },
            {
                "option": "a palette measured for the job: two series, a context grey, three statuses each with an icon and a word",
                "for": "measured for colour-blind separation and for contrast on white; the navy stays the chrome's",
                "against": "two blues in one window -- the chrome's and the data's",
            },
            {
                "option": "a categorical palette of eight hues",
                "for": "a colour for everything",
                "against": "the third hue already falls under 3:1 on white; a chart that needs eight colours needs a table or small multiples instead",
            },
        ],
        "evidence": [
            "design/viz.json: validation.runs.0.verdict",
            "design/viz.json: validation.runs.3.verdict",
            "design/viz.json: validation.runs.4.readings.normal_vision_worst",
            "design/viz.json: palette_is_the_validated_one",
        ],
        "decided": "The measured palette: blue and orange for at most two series, grey for context, a lighter blue for a track, and green, amber and red for status, each status with its icon and its word. Charts are drawn on white cards, where every series colour is at least 3:1, and the palette's digest is recorded, so changing a colour means measuring it again.",
        "reverse_if": "a colour of the window's own measured to pass the same checks -- then the window and its charts may share it",
        "owner": False,
        "added_by": "step 56",
    },
    {
        "id": "D-28",
        "question": "How are the charts drawn in the window?",
        "options": [
            {
                "option": "matplotlib figures embedded in Tk",
                "for": "every chart form, from a package already installed",
                "against": "a second renderer with its own fonts in each card, redrawn whole on a resize, and motion that is not the window's (R-45)",
            },
            {
                "option": "a web view with a charting library",
                "for": "the richest charts",
                "against": "a browser engine and a new package -- the second product D-1 and D-20 set aside",
            },
            {
                "option": "Tk canvases, drawn by a view module of the window's own",
                "for": "no new package; the window's fonts, timer and still forms; every item drawn is one a test can read back",
                "against": "every form is code of its own -- thirteen charts drawn by hand",
            },
        ],
        "evidence": [
            "design/ui.json: motion.longest_ms",
            "design/viz.json: rules.every_motion_is_named_by_the_windows_constants",
        ],
        "decided": "Tk canvases, through a view module of the window's own (gui/charts.py) that imports no logic: each chart drawn from the figures it is given, moving with the window's motion, and still when the window is.",
        "reverse_if": "a chart form the canvas cannot draw legibly -- then that chart alone is a rendered image, its table unchanged",
        "owner": False,
        "added_by": "step 56",
    },
    # Phase D6: the dark theme, and the charts the owner left to be decided.
    {
        "id": "D-29",
        "question": "Should the window have a dark theme, and how is it chosen?",
        "options": [
            {
                "option": "light only, as built",
                "for": "one set of colours to keep measured",
                "against": "the owner asked for a dark theme on 6 November 2026",
            },
            {
                "option": "dark whenever the machine is dark, with no choice in the window",
                "for": "nothing to set",
                "against": "a reader who wants the other theme has to change the whole machine, and a machine whose setting cannot be read never gets dark at all",
            },
            {
                "option": "a choice in the window -- Light, Dark or System -- remembered, System following the machine's setting",
                "for": "the machine's setting by default, and either theme when asked for",
                "against": "two sets of colours, each measured, and a switch that must not lose what is on the screen (FL-67)",
            },
        ],
        "evidence": [
            "design/viz.json: answered_by_the_owner.1.in_their_words",
            "design/viz.json: window_themes.lowest",
            "design/viz.json: palette_dark_is_the_validated_one",
        ],
        "decided": "A dark theme beside the light one, chosen in the window beside Motion as Light, Dark or System, and remembered. System, the default, follows the machine's own setting, and is light where that cannot be read. Each theme's colours are roles with every pair of text and background measured, and the charts carry a palette of their own for each.",
        "reverse_if": "readers measured not finding the choice or not using it -- then System alone, the second option",
        "owner": True,
        "step": 58,
        "added_by": "step 58",
    },
    {
        "id": "D-30",
        "question": "Which of the three charts that need a figure no report holds are worth measuring that figure for?",
        "options": [
            {
                "option": "none: the run report stays as it is",
                "for": "nothing in the cycle changes",
                "against": "the one figure that would change how a team works the list -- how far down it its edge holds -- stays unmeasured",
            },
            {
                "option": "the edge at every depth alone, measured by the cycle inside the edge it already reports",
                "for": "it changes what a team does; only the cycle can measure it, since it needs matured outcomes; and it needs no frozen module -- the cycle measures its edge in cycle.py, and the report carries the edge as it is given",
                "against": "a change to the cycle's own code, so an equivalence test must hold every figure at a fifth unchanged",
            },
            {
                "option": "all three",
                "for": "every chart the check found worth drawing",
                "against": "late value by how overdue it is is the ageing report every accounting system already prints, and the list's make-up is what its own filters show; both would grow the run report into a reporting tool's",
            },
        ],
        "evidence": [
            "design/viz.json: delegated_by_the_owner.0.in_their_words",
            "design/viz.json: needs_a_logic_change.0.decided",
            "design/viz.json: needs_a_logic_change.1.decided",
            "design/viz.json: needs_a_logic_change.2.decided",
        ],
        "decided": "The edge at every depth, as V-14: the cycle measures it beside the edge at a fifth, on the same matured invoices and the same two orderings, and the run report carries it inside the edge. The other two are not drawn. Decided by Claude on the owner's word, so recorded as delegated rather than as theirs.",
        "reverse_if": "teams measured choosing how deep to work without looking at the curve -- then it is noise and comes out; or a team asking for the ageing view in the window -- then it is designed from a figure the cycle writes",
        "owner": False,
        "delegated": {
            "by": "the owner",
            "to": "Claude",
            "on": "2026-11-06",
            "in_their_words": "i'll let you decide on the other two",
        },
        "added_by": "step 58",
    },
    {
        "id": "D-31",
        "question": "How does the window change theme?",
        "options": [
            {
                "option": "restart the window in the other theme",
                "for": "every widget made fresh in the new colours",
                "against": "the store chosen, the place and a cycle's result are lost: a restart is the window failing on purpose",
            },
            {
                "option": "recolour every widget in place, walking the window's tree",
                "for": "nothing rebuilt",
                "against": "every kind of widget takes its colours differently -- canvases, text areas, the system's styles -- and one missed is a light patch in a dark window (FL-66) that only a look at every place would find",
            },
            {
                "option": "make the window's chrome and places again, from what it holds, in the new theme",
                "for": "every widget is made by the code that made it the first time, so a theme that draws right at the start draws right after a switch",
                "against": "a rebuild while a cycle runs would leave the cycle answering to widgets that are gone, so the switch waits for it",
            },
        ],
        "evidence": [
            "design/viz.json: window_themes.tokens",
            "design/viz.json: window_themes.every_pair_passes_in_both",
        ],
        "decided": "Make it again: the switch builds the window's chrome and places anew in the chosen theme from the state it holds, and shows the same place with the same store and result. While a cycle runs, the choice is greyed and says why.",
        "reverse_if": "a rebuild measured to take long enough to be seen -- then recolour in place, place by place, each with its own test",
        "owner": False,
        "added_by": "step 59",
    },
    # Step 63: the owner chose, from Methods 01, to build two of its methods; their form was decided
    # with them.
    {
        "id": "D-32",
        "question": "Should the cycle say when to remind an invoice and what a late one carries in law -- and in what form?",
        "options": [
            {
                "option": "no: the list as it is",
                "for": "nothing changes",
                "against": "Methods 01 found a regulator's study of a reminder the day before the due date, and a supplier's statutory right on every late UK invoice, and the list says neither; the owner asked for both on 7 November 2026",
            },
            {
                "option": "new columns on the work list",
                "for": "one file to open",
                "against": "the list's columns are its output contract, frozen and read by every team that has taken a list; a reminder date belongs to a few rows and a statutory sum to the overdue ones, and only in pounds",
            },
            {
                "option": "the cycle sends the reminders itself",
                "for": "nothing for the team to do",
                "against": "the cycle would open a network connection, which R-12 forbids, and would hold the payers' addresses the ledger does not carry",
            },
            {
                "option": "a file of follow-ups beside the list, written by the cycle, the team's own systems sending",
                "for": "the list's contract untouched; every reminder dated and every sum with what it rests on; nothing leaves the machine",
                "against": "a second file to open, and a sum not on the list's own row",
            },
        ],
        "evidence": [
            "plans/methods.json: methods.1.changes",
            "plans/methods.json: methods.7.changes",
        ],
        "decided": "A file of follow-ups beside the list, followups.csv, written by the cycle with it: the reminders before due, then the overdue invoices with their statutory sums -- the column the owner asked for is its statutory_total, with the fixed sum and the interest beside it. The window shows it as a third view of a cycle's result. The team's own systems send the reminders, and the team decides whether to claim a sum.",
        "reverse_if": "teams measured working from the list alone and never opening the follow-ups -- then the reminder date and the sums as columns on the list, its contract changed on purpose",
        "owner": True,
        "step": 63,
        "added_by": "step 63",
    },
    # Phase D7: one assistant in place of the AI parts' separate entry points.
    {
        "id": "D-33",
        "question": "How does the one assistant decide which skill answers?",
        "options": [
            {
                "option": "the chat's rules, in their fixed order, as now",
                "for": "tested message by message; nothing to fit",
                "against": "they chose the wrong part for about a quarter of the chat's sealed questions, and every new skill means ordering them again by hand",
            },
            {
                "option": "Claude decides, every message",
                "for": "reads any wording",
                "against": "every message would leave the machine, which R-21 forbids, and nothing could be measured offline",
            },
            {
                "option": "one intent model fitted on every part's development set, over the parts' own signals and the message's words, the safety rules kept as rules",
                "for": "one place weighs every signal, fitted and measured; a new skill is a new label and its cases",
                "against": "a model fitted on templated questions can learn their wording (FL-73), so it must beat the rules on a sealed set it never saw before it replaces them",
            },
        ],
        "evidence": [
            "assistant/chat.json: sealed.part_right",
            "assistant/chat.json: development.part_right",
        ],
        "decided": "One intent model -- a regularised multinomial model over the message's words and the parts' signals -- fitted on every part's development cases together; the safety rules stay rules; and it takes the rules' place only on the kinds where the fresh sealed set says it is at least as good.",
        "reverse_if": "the fresh sealed set measuring the model choosing the skill worse than the rules on the kinds the rules served -- then the rules keep those kinds, and the model only the new ones",
        "owner": False,
        "added_by": "step 64",
    },
    {
        "id": "D-34",
        "question": "What does 'one' cover -- and what becomes of the predictor?",
        "options": [
            {
                "option": "one assistant over the language parts; the predictor left out of it",
                "for": "the smallest change",
                "against": "a team asking why an invoice is on the list, or when to remind it, would still have to read the files",
            },
            {
                "option": "one model for both: the predictor rebuilt inside the assistant",
                "for": "literally one model",
                "against": "a tabular predictor and a language assistant are different kinds of model, and it would throw away the predictor's results on seven real ledgers",
            },
            {
                "option": "one assistant over the language parts, with the predictor unchanged and called as its tool",
                "for": "one place to ask anything, and the one part verified on real ledgers kept as it is",
                "against": "two kinds of model remain, behind one door",
            },
        ],
        "evidence": ["studies/public_ledgers.json: in_one_line"],
        "decided": "One assistant over the record assistant, the navigator, the chat and its query tool, with the predictor unchanged and called as a tool: why an invoice is ranked, when to remind it, and what can be claimed on it.",
        "reverse_if": "a measured need for a prediction the predictor cannot give -- then a model for it, measured on its own",
        "owner": True,
        "step": 64,
        "added_by": "step 64",
    },
    {
        "id": "D-35",
        "question": "How is the one assistant judged against the parts it replaces?",
        "options": [
            {
                "option": "on the parts' own sealed sets",
                "for": "directly comparable with the figures they recorded",
                "against": "those sets have been read more than once, and about a dozen of their items were seen on 10 November 2026 (FL-77): a gain on them is weaker evidence",
            },
            {
                "option": "on a fresh sealed set, written before the build and kept apart from every development set, with the parts measured on it beside the assistant",
                "for": "nothing in it was seen by the build, and the parts and the assistant answer the same cases",
                "against": "the parts' recorded figures become a reference, not the comparison",
            },
        ],
        "evidence": [
            "assistant/chat.json: navigator.sealed.requests",
            "assistant/chat.json: sealed.questions",
        ],
        "decided": "A fresh sealed set over every kind the assistant answers, written and fingerprinted in step 65 before any of the build's code, read once a round by the pipeline's stage -- the parts measured on it beside the assistant, so the gate compares like with like.",
        "reverse_if": "none within a round: a sealed set once read is not re-written to suit a result",
        "owner": True,
        "step": 65,
        "added_by": "step 64",
    },
    {
        "id": "D-36",
        "question": "What becomes of the parts' own entry points?",
        "options": [
            {
                "option": "removed when the one assistant is built",
                "for": "the least code at once",
                "against": "nothing to fall back to where the sealed set says the rules did better, and their tests and recorded figures lose their subject",
            },
            {
                "option": "kept as the assistant's skills and as the baseline the gate measures beside it, their entry points retired only where it wins",
                "for": "a measured hand-over, kind by kind",
                "against": "both kept until the gate has read the sealed set",
            },
        ],
        "evidence": ["assistant/chat.json: sealed.fully_correct"],
        "decided": "Kept: the parts' modules become the assistant's skills; the chat's rules are measured beside the intent model on the fresh sealed set; and the window's Chat moves to the assistant, whose choice of skill falls back to the rules on any kind where the rules won -- against the skills the rules can choose (FL-78). The Find box stays on the navigator (FL-80).",
        "reverse_if": "the assistant winning on every kind -- then the chat's rule order is removed, with its tests",
        "owner": False,
        "added_by": "step 64",
    },
]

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
    "D-14": ["C-11"],
    "D-15": ["C-12"],
    "D-16": ["C-13"],
    "D-17": ["C-13", "C-11"],
    "D-18": ["C-14"],
    "D-19": ["C-14", "C-15"],
    "D-20": ["C-11"],
    "D-21": ["C-16"],
    "D-22": ["C-16"],
    "D-23": ["C-18", "C-14"],
    "D-24": ["C-17"],
    "D-25": ["C-11"],
    "D-26": ["C-19", "C-11"],
    "D-27": ["C-19"],
    "D-28": ["C-19", "C-11"],
    "D-29": ["C-11", "C-19"],
    "D-30": ["C-6", "C-19"],
    "D-31": ["C-11"],
    "D-32": ["C-6", "C-11"],
    "D-33": ["C-20", "C-14"],
    "D-34": ["C-20", "C-5", "C-6"],
    "D-35": ["C-20", "C-18"],
    "D-36": ["C-20", "C-12", "C-13", "C-14", "C-15"],
}
PROJECT_SCOPED = {"D-12": "the project's own raw data, not the product a team runs"}

# --------------------------------------------------------------------------- step 24: the flaw check
#
# A design can trace every requirement to a component and a test and still be wrong. These are
# the ways this one could fail in use, found by reading each component against the code it
# extends and the evidence it rests on. Each is answered: fixed by a rule and a planned test in
# the component that owns it, mitigated with the residual risk stated, or accepted with the
# reason. The fixes are applied to the specifications below, so the build implements them.

FLAWS = [
    {
        "id": "FL-1",
        "title": "A payer name or invoice id can run as a formula when the list is opened",
        "category": "security",
        "severity": "high",
        "where": ["C-6"],
        "what_goes_wrong": "The work list carries text from the team's own export -- payer names, invoice ids, reasons. A cell that begins with =, +, - or @ is a formula to Excel and LibreOffice, so an export containing one, by accident or by design, runs it on the collector's machine when the list is opened. Nothing in the project sanitises what it writes today: solution_run writes the work list with a bare to_csv.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-6",
                "Any text cell that begins with =, +, -, @, a tab or a carriage return is written with a leading apostrophe in the CSV and as a text cell in the XLSX, so no cell the tool writes can run.",
            ),
        ],
        "tests": [
            (
                "C-6",
                "test_cells_that_would_run_as_formulas_are_written_as_text",
                "tests/library/test_delivery.py",
                "an invoice id of '=HYPERLINK(...)' arrives in both files as inert text",
                ["R-19"],
            ),
        ],
    },
    {
        "id": "FL-2",
        "title": "The first cycle on a new book has no model to score with",
        "category": "operation",
        "severity": "high",
        "where": ["C-10", "C-6"],
        "what_goes_wrong": "The scheduler's inputs are the model's age and the calibrator's age. On a team's first run there is no model, and on a young book there may not be enough matured history to fit one. The design said nothing about either, so the first thing a new team met would have been undefined.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-10",
                "With no model in the store the decision is 'train'. Training needs at least 1,000 matured invoices of which at least 100 went late -- with 100 late invoices the model's AUC is known to about plus or minus 0.05 -- and below that the decision is 'cannot train yet'.",
            ),
            (
                "C-6",
                "A cycle that cannot train writes a run report saying how many more matured invoices it needs, and no list.",
            ),
        ],
        "tests": [
            (
                "C-10",
                "test_the_first_cycle_trains",
                "tests/library/test_schedule.py",
                "a store with no model gives the decision 'train'",
                ["R-8"],
            ),
            (
                "C-10",
                "test_a_book_without_enough_matured_history_cannot_train_yet",
                "tests/library/test_schedule.py",
                "999 matured invoices, or 99 late ones, gives 'cannot train yet' with the shortfall stated",
                ["R-8"],
            ),
        ],
    },
    {
        "id": "FL-3",
        "title": "A health check can fire on noise when the book is small",
        "category": "statistics",
        "severity": "medium",
        "where": ["C-10"],
        "what_goes_wrong": "The thresholds were measured on Oklahoma years of around 800,000 invoices. The top-decile check compares predicted and observed lateness in the top tenth of the scored list; on a book of 2,000 open invoices that is 200 rows, whose observed rate has a sampling error of about 3.5 points against a threshold of 4.7. The check would alarm on chance about one cycle in ten, and each false alarm refits a calibrator or retrains a model for nothing.",
        "evidence": ["solution/monitor.json: thresholds.top_decile_gap"],
        "answer": "fixed",
        "rules": [
            (
                "C-10",
                "An alarm from the base-rate or the top-decile check acts only when its gap exceeds twice its own sampling error, computed from the rows it was measured on; a smaller one is reported as unconfirmed and the cycle scores.",
            ),
        ],
        "tests": [
            (
                "C-10",
                "test_a_gap_within_sampling_noise_does_not_act",
                "tests/library/test_schedule.py",
                "a top-decile gap above the threshold but inside two sampling errors gives 'score', reported as unconfirmed",
                ["R-11"],
            ),
        ],
    },
    {
        "id": "FL-4",
        "title": "Every threshold was measured on one state government's payments",
        "category": "statistics",
        "severity": "medium",
        "where": ["C-10", "C-6"],
        "what_goes_wrong": "The base-rate alarm, the top-decile threshold and the one-year retrain all come from Oklahoma's five fiscal years. A commercial book may drift faster or slower, and nothing here has been shown on commercial trade credit (F-6).",
        "evidence": [
            "studies/drift.json: recommendations.base_rate_alert_relative",
            "studies/feasibility2.json: what_changes.f6_commercial_b2b",
        ],
        "answer": "mitigated",
        "residual": "Whether Oklahoma's thresholds fit a commercial book stays unknown until a partner's book has run long enough to measure its own.",
        "rules": [
            (
                "C-10",
                "Each threshold is a store setting whose default is the measured value; a team can override it, and the value in force is recorded with every cycle.",
            ),
            ("C-6", "The run report states each threshold in force and where its value came from."),
        ],
        "tests": [
            (
                "C-10",
                "test_a_threshold_override_is_recorded_with_the_cycle",
                "tests/library/test_schedule.py",
                "an overridden base-rate threshold is the one the decision uses and the one the cycle records",
                ["R-11"],
            ),
            (
                "C-6",
                "test_the_report_says_where_its_thresholds_came_from",
                "tests/library/test_delivery.py",
                "each threshold in the text report names its source",
                ["R-18"],
            ),
        ],
    },
    {
        "id": "FL-5",
        "title": "The trial's hold arm withholds contact from invoices the list says are likely late",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-9"],
        "what_goes_wrong": "Holding a large invoice to measure the effect of chasing it can cost more than the trial is worth; and a collector who contacts a held invoice anyway contaminates the contrast without anyone knowing.",
        "evidence": ["plans/trial.json: protocol.unit_of_assignment"],
        "answer": "fixed",
        "rules": [
            ("C-9", "Giants -- the invoices the list flags by size -- are never assigned to hold."),
            (
                "C-9",
                "The analysis reports compliance -- the share of held invoices contacted anyway, from the contact log -- beside the intention-to-treat estimate, which stays the primary.",
            ),
        ],
        "tests": [
            (
                "C-9",
                "test_giants_are_never_assigned_to_hold",
                "tests/library/test_measure.py",
                "no invoice flagged giant is ever in the hold arm",
                ["R-15"],
            ),
            (
                "C-9",
                "test_the_analysis_reports_compliance_beside_the_estimate",
                "tests/library/test_measure.py",
                "held invoices that were contacted appear as a compliance share, and the primary estimate stays intention-to-treat",
                ["R-15"],
            ),
        ],
    },
    {
        "id": "FL-6",
        "title": "Running the same export twice would record two cycles",
        "category": "data",
        "severity": "medium",
        "where": ["C-8"],
        "what_goes_wrong": "A collector who re-runs the tool on last week's export -- to re-print the list, say -- would create a second cycle with the same invoices, double-counting them in the outcome history and, during a trial, assigning them twice.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-8",
                "A cycle is refused when the store already holds one for an export with the same digest; the existing cycle's outputs are written again instead.",
            ),
        ],
        "tests": [
            (
                "C-8",
                "test_the_same_export_twice_is_refused",
                "tests/library/test_cycles.py",
                "a second begin() with an export of the same digest raises, and the first cycle is untouched",
                ["R-13"],
            ),
        ],
    },
    {
        "id": "FL-7",
        "title": "On a young book the maturity horizon comes out too short",
        "category": "statistics",
        "severity": "medium",
        "where": ["C-2"],
        "what_goes_wrong": "maturity_days takes the 95th percentile of days late among invoices that have settled. On a book with little history only the quick late payers have settled; the slow ones are still open, so the percentile is biased low, invoices are labelled before their outcome can be known, and the model learns that recent invoices pay well. The 30-day floor limits the damage without removing it.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-2",
                "maturity_days estimates the 95th percentile with Kaplan-Meier, counting overdue invoices that are still open as censored at their current age, so slow payers count before they pay; when the curve does not reach 95 % within the history, the cap applies.",
            ),
        ],
        "tests": [
            (
                "C-2",
                "test_maturity_on_a_young_book_counts_the_invoices_still_open",
                "tests/library/test_guards.py",
                "a ledger whose slow payers are still open gives a longer horizon than the settled invoices alone would",
                ["R-4"],
            ),
        ],
    },
    {
        "id": "FL-8",
        "title": "Putting the largest invoices first contradicts ranking by probability",
        "category": "product",
        "severity": "medium",
        "where": ["C-5"],
        "what_goes_wrong": "build_worklist puts the top 1 % of invoices by amount first, whatever the objective. With the product ranking on probability (D-2), those giants push down the invoices most likely to go late -- the very thing a collector-time list exists to reach.",
        "evidence": ["studies/ranking.json: decision.when_to_switch"],
        "answer": "fixed",
        "rules": [
            (
                "C-5",
                "Under the product's ordering the list is ranked by probability alone; giants keep their flag and are listed in a section of their own -- the largest invoices, to watch regardless -- instead of at the top. The research ordering is unchanged.",
            ),
        ],
        "tests": [
            (
                "C-5",
                "test_giants_do_not_displace_the_probability_ranking",
                "tests/library/test_solution.py",
                "under the product ordering, rank follows probability and a giant with a low probability sits where its probability puts it",
                ["R-1"],
            ),
        ],
    },
    {
        "id": "FL-9",
        "title": "Exposure is measured on the original amount, not on what is still owed",
        "category": "data",
        "severity": "low",
        "where": ["C-1", "C-5"],
        "what_goes_wrong": "A part-paid invoice counts at its full amount towards a payer's exposure, the credit-limit check and the giant flag.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-1",
                "An optional open_amount -- the outstanding balance -- is accepted; when it is absent, amount is used and the load report says so.",
            ),
            (
                "C-5",
                "Exposure, the credit-limit check and the giant flag use open_amount when the ledger has it.",
            ),
        ],
        "tests": [
            (
                "C-5",
                "test_an_outstanding_balance_replaces_the_original_amount_where_present",
                "tests/library/test_solution.py",
                "a part-paid invoice counts at its open amount towards exposure and the limit check",
                ["R-17"],
            ),
        ],
    },
    {
        "id": "FL-10",
        "title": "The cycle store keeps every list it has ever written",
        "category": "privacy",
        "severity": "low",
        "where": ["C-8"],
        "what_goes_wrong": "Each cycle's list names payers and amounts. Kept for ever, the store becomes the largest copy of the team's ledger on the machine.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-8",
                "Lists older than a retention period -- by default two years, long enough for the slowest trial -- are pruned once their outcomes have joined; every run report states the store's location and size.",
            ),
        ],
        "tests": [
            (
                "C-8",
                "test_lists_past_retention_are_pruned_once_their_outcomes_join",
                "tests/library/test_cycles.py",
                "a list older than the retention period is deleted after its outcomes join, and not before",
                ["R-12"],
            ),
        ],
    },
    {
        "id": "FL-11",
        "title": "A null trial result could be read as 'chasing does not work'",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-9"],
        "what_goes_wrong": "Three cycles detect the effect the cost case assumes but cannot rule out its pessimistic case, which needs eleven. A result that is not significant after three cycles is not evidence of no effect, and a report that prints only a p-value invites exactly that reading.",
        "evidence": ["plans/trial.json: protocol.duration.minimum_cycles"],
        "answer": "fixed",
        "rules": [
            (
                "C-9",
                "The analysis reports the smallest effect the achieved sample could have detected; a result below it is stated as 'not evidence of no effect'.",
            ),
        ],
        "tests": [
            (
                "C-9",
                "test_a_null_result_reports_what_it_could_have_detected",
                "tests/library/test_measure.py",
                "a non-significant result carries its minimum detectable effect and the words 'not evidence of no effect'",
                ["R-15"],
            ),
        ],
    },
    {
        "id": "FL-12",
        "title": "The cycle's date defaults to today, not to when the export was taken",
        "category": "data",
        "severity": "low",
        "where": ["C-6"],
        "what_goes_wrong": "Run on an export taken last Friday, every invoice's days to due -- and so whether it reads as overdue -- would be computed from today instead.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-6",
                "--as-of defaults to the latest date in the export, and the run report states the date it used.",
            ),
        ],
        "tests": [
            (
                "C-6",
                "test_as_of_defaults_to_the_exports_latest_date",
                "tests/library/test_delivery.py",
                "with no --as-of, the cycle's date is the export's latest invoice or payment date",
                ["R-1"],
            ),
        ],
    },
    {
        "id": "FL-13",
        "title": "A book in more than one currency cannot use the tool at all",
        "category": "scope",
        "severity": "low",
        "where": ["C-1"],
        "what_goes_wrong": "Mixed-currency books are refused, because ranking by value would compare unlike amounts.",
        "evidence": [
            "test: tests/library/test_ledger_schema.py::test_a_mixed_currency_book_is_refused"
        ],
        "answer": "accepted",
        "reason": "Converting needs the exchange rate as of each invoice's date, which the tool has no source for, and a converted list would look exactly like a correct one. Refusing is the honest answer, and the refusal names the fix: export one currency at a time.",
        "rules": [],
        "tests": [],
    },
    # Found after the design stage closed, while building the trial simulation (step 27): planting
    # an effect meant deciding which invoices a contact could still change, and the assignment
    # had never asked.
    {
        "id": "FL-14",
        "title": "The trial could assign invoices whose outcome is already settled",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-9"],
        "found": "step 27, building the trial simulation",
        "what_goes_wrong": "The top of the list includes invoices already past their due date. Under the trial's endpoint -- paid later than terms plus grace -- such an invoice is late whatever a collector does, so randomising it spends the trial's sample on rows that cannot respond and pulls the measured effect toward zero, the same direction as the spillover the protocol already worries about.",
        "evidence": ["plans/trial.json: protocol.primary_endpoint.measure"],
        "answer": "fixed",
        "rules": [
            (
                "C-9",
                "Only an invoice that can still be paid within its terms plus the grace period is assigned; top_k counts the invoices that can still respond.",
            ),
        ],
        "tests": [
            (
                "C-9",
                "test_only_invoices_that_can_still_be_paid_on_time_are_assigned",
                "tests/library/test_measure.py",
                "an invoice past terms plus grace is never assigned an arm, and one inside the grace period can be",
                ["R-15"],
            ),
        ],
    },
    {
        "id": "FL-15",
        "title": "The trial would spend most of its sample on invoices its own analysis excludes",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-9"],
        "found": "step 27, the end-to-end trial simulation",
        "what_goes_wrong": "Trial 01 excludes disputed invoices by a rule written before the data, and a dispute raises an invoice's score, so disputed invoices crowd the top of the list the trial draws from. In the first end-to-end run 553 of the 963 invoices assigned over three cycles were disputed and the analysis dropped them -- the trial ran at well under half the size it was planned at, and nothing said so until the analysis.",
        "evidence": ["plans/trial.json: protocol.analysis_plan_fixed_in_advance.2"],
        "answer": "fixed",
        "rules": [
            (
                "C-9",
                "An invoice the analysis will exclude by its pre-written rule -- a disputed one -- is never assigned; it is chased as usual, and top_k counts the invoices the analysis will keep.",
            ),
        ],
        "tests": [
            (
                "C-9",
                "test_invoices_the_analysis_excludes_are_never_assigned",
                "tests/library/test_measure.py",
                "no excluded invoice is assigned an arm, and top_k is met from the invoices the analysis keeps",
                ["R-15"],
            ),
        ],
    },
    {
        "id": "FL-16",
        "title": "Payer history undercounted a day on which the payer settled several invoices",
        "category": "model quality",
        "severity": "medium",
        "where": ["C-3"],
        "found": "step 27, the replay's check that features computed once equal a fresh build",
        "what_goes_wrong": "The as-of merge that gives each invoice its payer's history sorted settlements by date with an unstable sort. When a payer settled several invoices on one day -- every payment run does -- the merge could take an earlier settlement of that day as the last one and miss the rest, so h_n, the late rate, the trailing window and open exposure could all come out short, and differently on a subset of the same ledger. No test caught it: nothing leaked from the future, the past was merely undercounted. On a fixture of 300 payers paying six invoices each on one run, 729 of 900 histories came out short.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-3",
                "Settlements are merged in a stable order, so every settlement on a shared day counts in the payer's history, whatever order the rows arrive in; and an invoice's features do not depend on any invoice raised after it.",
            ),
        ],
        "tests": [
            (
                "C-3",
                "test_history_counts_every_settlement_on_a_shared_day",
                "tests/library/test_ledger_features.py",
                "six settlements on one payment run count as six, over three shuffles of three hundred payers",
                ["R-6"],
            ),
            (
                "C-3",
                "test_features_do_not_depend_on_invoices_raised_later",
                "tests/library/test_ledger_features.py",
                "features built on the ledger cut at a date equal those built on the whole ledger, row for row",
                ["R-6"],
            ),
        ],
    },
    # Phase D2 (step 37): the window, the record assistant and the navigator read against what they
    # touch -- the trial's output contract, the store, the screen, the network -- and two found
    # before the check, by looking: the window at 150 % and the sealed figure after the record grew.
    # Every test these add is planned for the revision's build (step 39), so each carries it.
    {
        "id": "FL-17",
        "title": "The sealed figure moves when the record grows, and nothing says why",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-12"],
        "found": "26 October, regenerating the registers after step 34",
        "revision": "D2",
        "what_goes_wrong": "The window's entries added 27 passages to the record and moved the retriever's term weights, and on the sealed set one answer stopped being fully correct -- 26 % to 23 % -- with no change to the assistant. The register printed the new figures as though they were the assistant's own, and a new passage that states a gold value is evidence the measure does not count until someone lists it.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-12",
                "Each run sets every sealed figure beside the last run's and names the cause of any movement: the record grew while the code did not, the gold's copies changed, or the code changed.",
            ),
            (
                "C-12",
                "The gold's copies are listed whenever the record changes, by the gold value alone -- every passage that states it -- and never by what the assistant retrieves; the listing runs before the sealed set is read.",
            ),
        ],
        "tests": [
            (
                "C-12",
                "test_sealed_movement_is_reported_with_its_cause",
                "tests/library/test_assistant_training.py",
                "a record grown by passages holding no gold value moves the figures under 'the record grew', and a code change under 'the code changed'",
                ["R-24"],
            ),
            (
                "C-12",
                "test_gold_copies_are_listed_without_reading_the_assistants_results",
                "tests/library/test_assistant_evaluation.py",
                "the listing calls no retriever and no answerer, and a passage stating a gold value is listed whether or not it is ever retrieved",
                ["R-24"],
            ),
        ],
    },
    {
        "id": "FL-18",
        "title": "At display scaling above 100 % the window's rows overlapped and its text was cut",
        "category": "accessibility",
        "severity": "medium",
        "where": ["C-11"],
        "found": "step 34, looking at the window on a screen scaled to 150 %",
        "revision": "D2",
        "what_goes_wrong": "Sizes were counted in pixels. Windows scales the fonts of a program that declares itself aware of display scaling and leaves its pixel sizes alone, so at 150 % each table row was shorter than its text, columns cut their values, and the report and the list fell below the window's edge. Fixed in the code when it was seen; no test holds it, because no test looks at the window.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "Every size follows the font or the screen, never a count of pixels: a row is the font's line height and a margin, a column a number of characters, the window a share of the screen.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_the_windows_sizes_follow_its_font",
                "tests/library/test_gui_app.py",
                "a table's row height is at least the font's line height and its columns are whole numbers of character widths, at two font sizes",
                ["R-29"],
            ),
        ],
    },
    {
        "id": "FL-19",
        "title": "Two cycles can run on one store at once",
        "category": "operation",
        "severity": "medium",
        "where": ["C-8", "C-11"],
        "found": "step 37, reading the window against the store it opens",
        "revision": "D2",
        "what_goes_wrong": "Nothing stops a second window, or the command line beside the window, from running a cycle on a store whose cycle is still running. Both would start from the same model and seal cycles at once in a store that is append-only, so a cycle sealed twice -- or a model retrained under another cycle -- cannot be untangled afterwards. The window makes it likelier: it is a double-click away.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-8",
                "A cycle holds a lock in its store from the moment it begins until it is sealed or fails; a second cycle on the store is refused, naming the cycle that holds it and since when. A lock older than a day is reported as stale, and only the administrator clears it.",
            ),
            (
                "C-11",
                "The window reads the store's lock and, while a cycle holds it, says which and keeps Run disabled.",
            ),
        ],
        "tests": [
            (
                "C-8",
                "test_a_second_cycle_on_a_busy_store_is_refused",
                "tests/library/test_cycles.py",
                "a cycle begun while another holds the lock raises, naming the holder; once the first is sealed the second runs",
                ["R-30"],
            ),
            (
                "C-11",
                "test_the_window_keeps_run_disabled_on_a_busy_store",
                "tests/library/test_gui_app.py",
                "with the store locked by another cycle, Run is disabled and the lock's holder is shown",
                ["R-30"],
            ),
        ],
    },
    {
        "id": "FL-20",
        "title": "Every action in the window needs a mouse",
        "category": "accessibility",
        "severity": "low",
        "where": ["C-11"],
        "found": "step 37",
        "revision": "D2",
        "what_goes_wrong": "Tabs change by clicking, a document or a source opens by double-click, and no button has a key. A user who works from the keyboard, or with a screen reader, cannot open what the window lists.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "Every action has a keyboard route: Ctrl+1 to Ctrl+4 for the tabs, Enter to open a selected document, source or cycle, an underlined key on every button, and Ctrl+F for the navigator's Find box.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_every_action_has_a_keyboard_route",
                "tests/library/test_gui_app.py",
                "every button has an underlined key, every table opens its selection on Enter, and the tabs answer Ctrl+1 to Ctrl+4",
                ["R-29"],
            ),
        ],
    },
    {
        "id": "FL-21",
        "title": "With a trial on, the window hides which invoices to hold",
        "category": "measurement",
        "severity": "high",
        "where": ["C-11"],
        "found": "step 37, reading the window's list against the trial's output contract",
        "revision": "D2",
        "what_goes_wrong": "With Trial 01 switched on, the cycle writes one column more, arm, so a collector knows which invoices to chase and which to hold. The window shows a fixed set of columns and arm is not among them, so a collector working from the window would chase invoices the trial holds -- spoiling the one experiment that can say whether chasing works, without anyone seeing it happen.",
        "evidence": ["plans/trial.json: protocol.unit_of_assignment"],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "Whenever the list carries an arm column the window shows it beside the rank, marks every invoice to hold, and says in the run's status that a trial is on.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_a_trials_held_invoices_are_shown_as_held",
                "tests/library/test_gui_model.py",
                "a list written with a trial on reaches the window with its arm column, and every held invoice is marked",
                ["R-15"],
            ),
        ],
    },
    {
        "id": "FL-22",
        "title": "A misread request could start a cycle on the wrong export",
        "category": "safety",
        "severity": "high",
        "where": ["C-13"],
        "found": "step 36, designing what the navigator may do",
        "revision": "D2",
        "what_goes_wrong": "'Run it' after last month's export was chosen by mistake, or a request misread as a run, would start a cycle that seals a record which is never rewritten -- and the export would then be refused a second time. A navigator that acts is only as safe as its worst reading.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-13",
                "A route to anything that writes is a proposal: the navigator fills the fields, the window highlights the button, and only the user's click runs it (D-17).",
            ),
        ],
        "tests": [
            (
                "C-13",
                "test_the_navigator_never_runs_or_writes",
                "tests/library/test_navigator.py",
                "over every request in both sets and every catalogue action, run_cycle, the template writer and the contact log are never called, and no route is marked executed",
                ["R-26"],
            ),
        ],
    },
    {
        "id": "FL-23",
        "title": "The navigator's examples could be written in the sealed requests' words",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-13"],
        "found": "step 36, writing the request sets",
        "revision": "D2",
        "what_goes_wrong": "The catalogue's example requests are written at build time, by whoever builds the navigator, after the sealed set exists. Examples that reword sealed requests would make the sealed figure a test of recall -- the trap round one of the record assistant's training fell into, where questions drawn from their answers' own words beat the defaults on themselves and lost on a person's.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-13",
                "No example shares half its content words with any sealed request, and the mean of each sealed request's closest overlap is reported beside the sealed figure.",
            ),
        ],
        "tests": [
            (
                "C-13",
                "test_no_sealed_request_is_a_catalogue_example_reworded",
                "tests/library/test_navigator.py",
                "every example's overlap with every sealed request is under one half",
                ["R-28"],
            ),
        ],
    },
    {
        "id": "FL-24",
        "title": "A path in a request would reach Claude",
        "category": "privacy",
        "severity": "medium",
        "where": ["C-13"],
        "found": "step 36",
        "revision": "D2",
        "what_goes_wrong": "Requests name files -- 'the export is D:/finance/2026/receivables_q3.xlsx' -- and the window's state holds the export's, the mapping's and the store's full paths. Sent as they stand, they tell Anthropic how a team's disk is organised and, in a folder's name, often whose ledger it is.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-13",
                "Every path in the request and the window's state is cut to its file name before anything is sent, and a request the record assistant's guardrails screen out is answered on this machine.",
            ),
        ],
        "tests": [
            (
                "C-13",
                "test_a_path_in_a_request_is_cut_to_its_file_name_before_sending",
                "tests/library/test_navigator.py",
                "a request and a state carrying D:/finance/2026/receivables_q3.xlsx send receivables_q3.xlsx and no folder",
                ["R-21"],
            ),
        ],
    },
    {
        "id": "FL-25",
        "title": "The record assistant cannot say how to use the tool",
        "category": "function",
        "severity": "medium",
        "where": ["C-12"],
        "found": "step 37, asking what the navigator will pass it",
        "revision": "D2",
        "what_goes_wrong": "Its corpus is the documents and the registers; how to run a cycle, write a mapping or open the window is written in the README, which it does not index. A 'how do I' request -- the navigator's commonest -- would come back as a passage about why the tool works rather than how to use it.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-12",
                "The README is indexed section by section, as published material, beside the documents.",
            ),
        ],
        "tests": [
            (
                "C-12",
                "test_the_readme_is_indexed_section_by_section",
                "tests/library/test_assistant.py",
                "every README heading is a passage titled by its heading, and 'how do I open the window' retrieves 'Using the window' first",
                ["R-22"],
            ),
        ],
    },
    {
        "id": "FL-26",
        "title": "A running cycle cannot be stopped from the window",
        "category": "operation",
        "severity": "low",
        "where": ["C-11"],
        "found": "step 37",
        "revision": "D2",
        "what_goes_wrong": "A first cycle trains a model and can take minutes. The window can be closed part-way, after a warning, but cannot be told to stop.",
        "evidence": [],
        "answer": "accepted",
        "reason": "A cycle seals its record only at its end, so closing the window part-way leaves the store as it was, and the window says so before it closes. A clean stop between the cycle's steps would need run_cycle to take a cancel signal, for a run measured in minutes; not worth it until a book's cycle runs long enough that someone needs one.",
        "rules": [],
        "tests": [],
    },
    {
        "id": "FL-27",
        "title": "The record assistant's sealed gate decides again on every run, so a growing record can change what the assistant runs",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-12"],
        "found": "26 October, regenerating the record after phase D2",
        "revision": "D2",
        "what_goes_wrong": "Every pipeline run trains round two again on the development questions, reads the sealed set again to gate it, and adopts whichever configuration the gate passes. On 25 October the gate kept the default configuration; on 26 October, with nothing changed but the record -- the window's entries and phase D2's design -- the same gate adopted the selected one, and the assistant people use changed with it. Nobody decided that, and a sealed set read every run is read far more often than once a round.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-12",
                "The gate decides once a round. Its decision is recorded with the configuration it adopted and the record it was taken on; later runs measure that configuration on the record as it stands, beside the decision, and do not decide again. A new decision is a new round, with a fresh sealed set.",
            ),
        ],
        "tests": [
            (
                "C-12",
                "test_a_later_run_measures_the_adopted_configuration_and_does_not_decide_again",
                "tests/library/test_assistant_training.py",
                "with a decision recorded, a run on a grown record re-measures the recorded configuration and leaves the decision, its round and its date as they were",
                ["R-23", "R-24"],
            ),
        ],
    },
    # Phase D3 (step 45): the chat and the query tool read against what they touch -- what Claude
    # could write, what the router cannot recognise, the store, the trial, the conversation -- and
    # the friendlier window against the owner's condition that the logic does not change. Every
    # test these add is planned for D3's build (step 46).
    {
        "id": "FL-28",
        "title": "A query the chat runs could change the ledger, open another file, or never end",
        "category": "safety",
        "severity": "high",
        "where": ["C-15"],
        "found": "step 45, reading the query tool against what Claude could write",
        "revision": "D3",
        "what_goes_wrong": "A query Claude writes is text the tool then runs. Unchecked, it could be a write, a second statement after the first, an ATTACH that opens another file on the disk, or a join of the ledger with itself that runs for minutes -- and a SELECT of every row would put the whole ledger in the window, ready to be quoted to Claude in the next turn.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-15",
                "The ledger is loaded into an in-memory database that is then made read-only, and every query runs under an authoriser that allows reading the invoices table and a short list of functions and nothing else: no write, no ATTACH, no PRAGMA, no other table. A progress handler stops a query at its time bound, and no more than its row bound comes back.",
            ),
        ],
        "tests": [
            (
                "C-15",
                "test_the_authoriser_refuses_everything_but_reading_the_ledger",
                "tests/library/test_query.py",
                "an ATTACH, a PRAGMA, a write and a read of another table each fail at the authoriser, and the database is unchanged after each",
                ["R-33"],
            ),
        ],
    },
    {
        "id": "FL-29",
        "title": "A computation in words the rules do not know would go to retrieval, and come back as one invoice's figure",
        "category": "measurement",
        "severity": "high",
        "where": ["C-14"],
        "found": "step 45, reading the router against Feasibility 03",
        "revision": "D3",
        "what_goes_wrong": "The rules know a computation by its words -- how many, total, median, share, top. A question that asks for the slowest payer uses none of them and would fall through to the record assistant, which Feasibility 03 found answers a computation from the nearest invoice, as confidently as it answers a lookup.",
        "evidence": ["studies/chatbot.json: experiment.by_kind.aggregate.answered"],
        "answer": "fixed",
        "rules": [
            (
                "C-14",
                "The record assistant is never given a question about the team's ledger. A message that names a ledger field, a payer or an invoice, and that no rule claims, is declined, and the computations the query tool can run are offered in its place.",
            ),
        ],
        "tests": [
            (
                "C-14",
                "test_a_ledger_question_no_rule_claims_is_declined_not_retrieved",
                "tests/library/test_chat.py",
                "a ledger question worded outside every rule reaches neither the record assistant nor the rows, and the reply offers the templates",
                ["R-31", "R-34"],
            ),
        ],
    },
    {
        "id": "FL-30",
        "title": "The chat could answer from an export that has changed since the cycle read it",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-14"],
        "found": "step 45, reading the chat against the store",
        "revision": "D3",
        "what_goes_wrong": "The store keeps each cycle's record and list, not the ledger, so the chat reads the export the last cycle names. A file replaced at that path since -- next month's export saved over last month's -- would be read as the cycle's book, and an answer about 'open invoices' would describe one book while the list and the report describe another.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-14",
                "The chat loads the export the last sealed cycle names only when its checksum matches the one the cycle recorded. Otherwise it says the export has changed since that cycle and answers from it only once the user says so, without claiming the cycle read it. Every ledger answer names the cycle and the date the book was scored at.",
            ),
        ],
        "tests": [
            (
                "C-14",
                "test_every_ledger_answer_names_its_cycle_and_a_changed_export_is_said_to_be_changed",
                "tests/library/test_chat.py",
                "a ledger reply carries the cycle id and its as-of date; with the export's bytes changed after the cycle, the reply says so and no figure is given until the user agrees",
                ["R-34"],
            ),
        ],
    },
    {
        "id": "FL-31",
        "title": "The guided first cycle could run on a column match nobody chose",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-11"],
        "found": "step 45, reading the guided cycle against the adapter",
        "revision": "D3",
        "what_goes_wrong": "The column-matching table starts from the adapter's own suggestions. A team lead who clicks through a suggested 'Date' that is the posting date, not the invoice date, runs a cycle on a mapping nobody chose -- and the run report's list of what it assumed is read after the cycle is sealed, if at all.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "Every suggestion is shown as a suggestion, with the column's first values beside it, and Run stays disabled until each required field is confirmed or changed. What the cycle will assume is shown before Run, not only after it.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_the_guided_cycle_cannot_run_on_an_unconfirmed_suggestion",
                "tests/library/test_gui_app.py",
                "with one required field still only suggested, Run is disabled; once every one is confirmed, the mapping saved is the one confirmed",
                ["R-35"],
            ),
        ],
    },
    {
        "id": "FL-32",
        "title": "A screened message could reach Claude in a later turn",
        "category": "privacy",
        "severity": "high",
        "where": ["C-14"],
        "found": "step 45, reading the conversation against the guardrails",
        "revision": "D3",
        "what_goes_wrong": "With Claude, the turns so far go with every message. A message the guardrails screen out -- a key, a password, rows pasted from the ledger -- is answered on the machine; but if it stays among the turns, the next message carries it to Claude anyway.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-14",
                "A screened message never joins the turns that are sent: it is shown in the window, marked as kept on this machine, and neither it nor a reply that quotes it is sent with a later message.",
            ),
        ],
        "tests": [
            (
                "C-14",
                "test_a_screened_message_never_reaches_a_later_turn",
                "tests/library/test_chat.py",
                "after a screened message, a stubbed client's next request carries neither the message nor its reply; the probe is built from fragments, so no secret is written whole",
                ["R-33"],
            ),
        ],
    },
    {
        "id": "FL-33",
        "title": "More graphics, more places where colour alone could carry the meaning",
        "category": "accessibility",
        "severity": "medium",
        "where": ["C-11"],
        "found": "step 44, drawing the wireframes",
        "revision": "D3",
        "what_goes_wrong": "The home screen's cards, the results' status chips, the past cycles' timeline and the held invoices all use colour. An amber chip for 'held' or a dark one for 'refused' tells nothing to someone who cannot tell the colours apart, on a grey-scale screen, or in a high-contrast theme.",
        "evidence": ["design/ui.json: tokens.every_text_pair_passes"],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "Every colour that carries a meaning carries a word or a symbol with it, and every text-and-background pair the window draws passes 4.5 to 1.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_every_colour_that_means_something_has_a_word",
                "tests/library/test_gui_app.py",
                "every chip, card and timeline mark the window draws carries a text label, and every token pair it uses passes 4.5 to 1",
                ["R-37"],
            ),
        ],
    },
    {
        "id": "FL-34",
        "title": "Asked what to chase, the chat could name invoices the trial holds",
        "category": "measurement",
        "severity": "high",
        "where": ["C-14"],
        "found": "step 45, reading the chat against the trial's output contract",
        "revision": "D3",
        "what_goes_wrong": "The chat reads the last sealed list to say which invoices to chase first. With Trial 01 on, the list also holds invoices to hold; a reply that lists the top of it without the arm sends a collector to chase them -- FL-21 again, in a new place, and as quietly.",
        "evidence": ["plans/trial.json: protocol.unit_of_assignment"],
        "answer": "fixed",
        "rules": [
            (
                "C-14",
                "A reply drawn from the list carries each invoice's arm whenever the list has one, leaves held invoices out of what to chase, and says how many it left out and why.",
            ),
        ],
        "tests": [
            (
                "C-14",
                "test_the_chat_never_tells_a_collector_to_chase_a_held_invoice",
                "tests/library/test_chat.py",
                "with a trial list, a request for what to chase returns no held invoice and says how many were held",
                ["R-15"],
            ),
        ],
    },
    {
        "id": "FL-35",
        "title": "A friendlier screen is the easiest place for a second version of a figure",
        "category": "integrity",
        "severity": "high",
        "where": ["C-11"],
        "found": "step 44, laying out the result cards",
        "revision": "D3",
        "what_goes_wrong": "A card is easiest written as a sum in the view -- the late value, a share of the list. It is then a second, untested version of a figure the run report already holds, free to disagree with it; and a view that does arithmetic is logic outside the logic, which the owner ruled out.",
        "evidence": ["design/ui.json: contract.rules"],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "A view shows only what the window's model gives it. The model takes every figure from the run report or a logic function and computes none of its own; a figure the report lacks is not shown.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_every_figure_a_screen_shows_comes_from_the_model",
                "tests/library/test_gui_app.py",
                "with a model whose figures are sentinel values, every screen shows each sentinel unchanged and no figure the model did not give",
                ["R-38"],
            ),
        ],
    },
    {
        "id": "FL-36",
        "title": "The query tool could decide what 'late' means its own way",
        "category": "integrity",
        "severity": "high",
        "where": ["C-15"],
        "found": "step 45: the first draft of the share-late template counted invoices paid later than terms plus a grace period",
        "revision": "D3",
        "what_goes_wrong": "The cycle decides what late means: the adapter derives the due date -- an agreed date, else terms, else the default -- and marks an invoice late when it is paid after it or written off, and the guards leave open and immature invoices unlabelled. The first draft of the template used the trial's endpoint instead, terms plus grace: on the same book the chat and the run report would have given two late rates, and neither would have said why.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-15",
                "The query tool reads the ledger the adapter and the guards produced, with the due date and the late flag as the logic set them, as columns. No template or query derives either again, and a share late is taken over the invoices the flag labels.",
            ),
        ],
        "tests": [
            (
                "C-15",
                "test_the_share_late_is_the_cycles_own",
                "tests/library/test_query.py",
                "on the committed Oklahoma sample, the share late the template returns equals the mean of the late flag the adapter and the guards set, over the same invoices",
                ["R-31", "R-38"],
            ),
        ],
    },
    {
        "id": "FL-37",
        "title": "A query Claude writes can answer a different question from the one asked",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-14", "C-15"],
        "found": "step 45",
        "revision": "D3",
        "what_goes_wrong": "Asked for a median, Claude may write a mean; asked about one payer, it may filter on another column with a similar name. The query runs, a figure comes back, and it is wrong in a way no bound or authoriser can see.",
        "evidence": [],
        "answer": "mitigated",
        "residual": "A query Claude writes can still compute something other than what was meant. It is shown beside the answer with a plain reading generated from the query's own clauses, templates are tried first, and the chat never says a figure from Claude's query is the cycle's.",
        "rules": [
            (
                "C-15",
                "A template is tried before Claude is asked, and a query Claude writes is returned with a plain reading built from its own clauses -- what it counts or sums, over which invoices, grouped by what.",
            ),
            (
                "C-14",
                "A reply from a query Claude wrote says so, and shows the query and its plain reading beside the figure.",
            ),
        ],
        "tests": [
            (
                "C-15",
                "test_a_claude_query_comes_with_a_reading_built_from_its_clauses",
                "tests/library/test_query.py",
                "for queries with a median, a mean, a filter and a grouping, the reading names each clause, and is built from the query, not from Claude's reply",
                ["R-34"],
            ),
            (
                "C-14",
                "test_a_reply_from_claudes_query_shows_the_query_and_its_reading",
                "tests/library/test_chat.py",
                "with a stubbed client writing the query, the reply carries the query, its reading and a mark that Claude wrote it",
                ["R-34"],
            ),
        ],
    },
    # Phase D4 (step 47): the extensive design check. The whole design read against the application
    # it must become -- every file type a team might hold, every input a journey needs, the code
    # each part will touch, and the launcher -- and the adapter, frozen since phase D3, read against
    # real exports from the UK, Europe and Australia. Every test these add is planned for D4's build.
    {
        "id": "FL-38",
        "title": "An old Excel file stops the cycle with a traceback",
        "category": "reliability",
        "severity": "high",
        "where": ["C-16"],
        "found": "step 47, reading the window's file picker against the packages installed",
        "revision": "D4",
        "what_goes_wrong": "The window's picker offers .xls. Reading one needs a package the project does not install, the error it raises is not one the cycle catches, and the window shows a traceback where a team expected a refusal it could act on.",
        "evidence": ["design/ui.json: inputs.types_declined"],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "A type whose package is not installed is refused before it is read, naming what to export instead, and the cycle reports it as a refusal like any other.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_a_type_this_installation_cannot_read_is_refused_with_what_to_export",
                "tests/library/test_readers.py",
                "an .xls, an .ods and a PDF are each refused with the type to export, and the cycle writes a refusal, not a traceback",
                ["R-39"],
            ),
        ],
    },
    {
        "id": "FL-39",
        "title": "Day-first dates are read month-first, and some are lost",
        "category": "measurement",
        "severity": "high",
        "where": ["C-16"],
        "found": "step 47, reading the adapter's date parsing against exports from the UK, Europe and Australia",
        "revision": "D4",
        "what_goes_wrong": "The adapter reads dates without being told their order. 03/04/2025 becomes the fourth of March; once the first date fixes the format, 13/04/2025 cannot be read at all and becomes missing. Due dates, lateness and the list all follow, and nothing says so.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "A date column written with slashes, dots or dashes is read in the order its own values prove -- a first part above 12 is a day, a second part above 12 a day -- and one that proves neither is asked about; every date reaches the adapter as YYYY-MM-DD.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_day_first_dates_are_read_day_first_and_an_unproven_order_is_asked",
                "tests/library/test_readers.py",
                "a day-first export reads every date right; one whose dates never exceed 12 is marked as needing the order, and reads right once told",
                ["R-39"],
            ),
        ],
    },
    {
        "id": "FL-40",
        "title": "Money written as text is read as missing",
        "category": "measurement",
        "severity": "high",
        "where": ["C-16"],
        "found": "step 47",
        "revision": "D4",
        "what_goes_wrong": "The adapter turns an amount into a number or nothing. '$1,234.50', '1.234,56' and '(120.00)' are each nothing to it, so the invoice loses its amount and every value the list ranks by.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "An amount column is read as the number it shows: currency marks and thousands separators removed, a decimal comma read as a point when the column proves it, brackets read as a minus; the report counts what was converted and what could not be.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_money_written_as_text_is_read_as_the_number_it_shows",
                "tests/library/test_readers.py",
                "amounts with currency marks, thousands separators, decimal commas and brackets read as their numbers, and an unreadable one is counted, not invented",
                ["R-39"],
            ),
        ],
    },
    {
        "id": "FL-41",
        "title": "A semicolon export in a Windows encoding reads as one column, or not at all",
        "category": "reliability",
        "severity": "medium",
        "where": ["C-16"],
        "found": "step 47",
        "revision": "D4",
        "what_goes_wrong": "A spreadsheet saving CSV in much of Europe separates fields with semicolons, and a Windows machine saves '£' and 'é' in its own encoding. Read with commas and UTF-8, the first is one column -- refused for missing columns it does have -- and the second stops on the first accented name.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "The delimiter is found among comma, semicolon, tab and bar from the file's first lines, and the encoding tried as UTF-8, then Windows-1252; both are reported.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_a_semicolon_export_in_a_windows_encoding_reads_like_its_comma_twin",
                "tests/library/test_readers.py",
                "the same ledger saved with semicolons in Windows-1252 reads into the frame its comma UTF-8 twin does",
                ["R-39"],
            ),
        ],
    },
    {
        "id": "FL-42",
        "title": "A workbook's summary sheet, or a report's title lines, are read as the ledger",
        "category": "reliability",
        "severity": "medium",
        "where": ["C-16"],
        "found": "step 47",
        "revision": "D4",
        "what_goes_wrong": "The first sheet of a workbook is often a summary, and an aged-debtors report starts with its title and date above the table. Read from the first row of the first sheet, the ledger's columns are never seen.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "The sheet whose header row names the most ledger fields is chosen, and the header row is found within the first twenty rows; both are shown, and either can be changed.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_the_ledger_sheet_and_its_header_row_are_found_in_a_report_style_workbook",
                "tests/library/test_readers.py",
                "a workbook with a summary sheet first and three title lines above the ledger's header reads the ledger",
                ["R-39"],
            ),
        ],
    },
    {
        "id": "FL-43",
        "title": "An export published line by line, or numbered by its suppliers, loses rows as duplicates",
        "category": "measurement",
        "severity": "high",
        "where": ["C-16"],
        "found": "step 47, reading the adapter's handling of a repeated invoice id against the ledgers phase A10 fetched",
        "revision": "D4",
        "what_goes_wrong": "The adapter keeps the first row of a repeated invoice id and drops the rest, as duplicates. An export with one row per invoice line loses all but the first line of each invoice, and its amount with them; and where suppliers number their own invoices -- Urbana's '1' is 54 different invoices, Baton Rouge's 77 -- every invoice but one under each number is dropped.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "An export whose invoice ids repeat with different amounts is marked as lines, and the window offers to group them into invoices -- amounts summed, the earliest invoice date, the latest payment date -- before anything runs; the command takes --group-lines. An invoice number that repeats across payees is joined to its payee to make one id.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_line_level_rows_are_grouped_into_invoices_when_asked_and_counted_when_not",
                "tests/library/test_readers.py",
                "lines grouped give each invoice its whole amount; not grouped, the reading report says how many lines the adapter will drop",
                ["R-39"],
            ),
        ],
    },
    {
        "id": "FL-44",
        "title": "E-invoices carry no payment date, so they can be scored and never trained on",
        "category": "usability",
        "severity": "medium",
        "where": ["C-16"],
        "found": "step 47",
        "revision": "D4",
        "what_goes_wrong": "A UBL invoice records what was invoiced and when it is due, never when it was paid. A folder of them is a book of open invoices: a store with a model can score it, and a new store cannot train on it -- which a team would learn only from a 'cannot train yet' after running.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "UBL invoices are read to rows with no payment date, their issue date, due date, buyer and payable amount taken from the standard's own fields, and the reading report says they can be scored by a model trained on the team's history, not used to train one.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_e_invoices_are_read_as_open_invoices_and_say_what_that_means",
                "tests/library/test_readers.py",
                "a folder of UBL 2.1 invoices reads to one open row each, with the buyer, dates and amount the files carry, and the report says they cannot train a model",
                ["R-39"],
            ),
        ],
    },
    {
        "id": "FL-45",
        "title": "A window started without a console fails in silence",
        "category": "reliability",
        "severity": "high",
        "where": ["C-17"],
        "found": "step 47, designing the launcher",
        "revision": "D4",
        "what_goes_wrong": "A double-clicked launcher runs Python without a console, so an error before the window opens -- a missing package, a broken display -- is printed nowhere. The user sees nothing happen, and nothing records why.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-17",
                "Every start and every uncaught error is written to the log, and an error before the window opens is also shown in a message box that names the log.",
            ),
        ],
        "tests": [
            (
                "C-17",
                "test_a_failure_at_start_is_logged_and_shown",
                "tests/library/test_launcher.py",
                "with the window made to fail at start, the log holds the error and what to do, and the message box was asked to show it",
                ["R-41"],
            ),
        ],
    },
    {
        "id": "FL-46",
        "title": "A launcher run from another folder, or under a path with spaces, cannot find the project",
        "category": "reliability",
        "severity": "medium",
        "where": ["C-17"],
        "found": "step 47: the project's own folder is called 'Project Shironeko'",
        "revision": "D4",
        "what_goes_wrong": "Windows starts a double-clicked script in whatever folder it likes, and the project's path has a space in it. A launcher that assumes its folder, or leaves a path unquoted, starts nothing.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-17",
                "The launcher works from its own folder (%~dp0), quotes every path, and checks that the environment's Python exists before starting it, saying where it looked if it does not.",
            ),
        ],
        "tests": [
            (
                "C-17",
                "test_the_launcher_works_from_another_folder",
                "tests/library/test_launcher.py",
                "run from a temporary folder, the launcher's --check start succeeds and logs",
                ["R-41"],
            ),
        ],
    },
    {
        "id": "FL-47",
        "title": "An answer about a loaded file could be read as the cycle's",
        "category": "measurement",
        "severity": "high",
        "where": ["C-14"],
        "found": "step 47, reading the chat (D3) against loading a file to look before running",
        "revision": "D4",
        "what_goes_wrong": "Phase D3's chat answered from the last sealed cycle. A team that loads this month's file and asks about it would read an answer from a file no cycle has run as though the list and the report said it too.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-14",
                "Every ledger reply names its source: a file 'as loaded at HH:MM, not run as a cycle', or a cycle with its id and the date it scored as of.",
            ),
        ],
        "tests": [
            (
                "C-14",
                "test_a_reply_on_a_loaded_file_says_it_was_not_run_as_a_cycle",
                "tests/library/test_chat.py",
                "with a file loaded and no cycle run, every ledger reply names the file and says it was not run as a cycle",
                ["R-42"],
            ),
        ],
    },
    {
        "id": "FL-48",
        "title": "The navigator's catalogue names the four tabs phase D3 replaces",
        "category": "function",
        "severity": "medium",
        "where": ["C-11"],
        "found": "step 47, reading the catalogue (D2) against the window's places (D3)",
        "revision": "D4",
        "what_goes_wrong": "Every catalogue action names a tab -- cycle, store, ask, project. The friendlier window has five places instead, and a route to a tab that no longer exists goes nowhere.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "The window maps every catalogue tab to one of its places, and an action whose place is missing fails a test before it can fail a user.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_every_catalogue_action_reaches_a_place_in_the_window",
                "tests/library/test_gui_app.py",
                "every action in the catalogue resolves to a place the window has, and showing it selects that place",
                ["R-25"],
            ),
        ],
    },
    {
        "id": "FL-49",
        "title": "Whoever builds the navigator can read its sealed requests",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-13"],
        "found": "step 47: the sealed requests live in navigation.py, beside the definition the builder must read",
        "revision": "D4",
        "what_goes_wrong": "A sealed set is a judge only while what is tuned cannot read it. The navigator's sealed requests sit in the module that defines a correct route, so its builder has them in view -- the trap the record assistant's first round fell into, by another door.",
        "evidence": [],
        "answer": "mitigated",
        "residual": "The builder has read the sealed requests; only a fresh sealed set, written by someone who does not build the navigator, would remove that. Until then the sealed figure is read with that said beside it.",
        "rules": [
            (
                "C-13",
                "Examples and rules are written from the development requests and the catalogue only, each checked against the sealed set by FL-23's overlap rule; the sealed set is measured once, after the build, and the navigator's code is fingerprinted at that reading, so a change after it shows.",
            ),
        ],
        "tests": [
            (
                "C-13",
                "test_the_navigator_has_not_changed_since_its_sealed_reading",
                "tests/library/test_navigator.py",
                "the fingerprint of navigate.py recorded when the sealed set was read equals the file's fingerprint now",
                ["R-28"],
            ),
        ],
    },
    {
        "id": "FL-50",
        "title": "Whoever builds the chat writes its sealed questions",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-18"],
        "found": "step 47",
        "revision": "D4",
        "what_goes_wrong": "The chat's sealed questions are written by its builder, who could -- without meaning to -- write the router's words to fit them.",
        "evidence": [],
        "answer": "mitigated",
        "residual": "One author writes both; the separation is in time (the sealed phrasings first, their digest recorded) and in material (other phrasings, other ledgers), not in people.",
        "rules": [
            (
                "C-18",
                "The sealed phrasings are written in step 48, before any of the chat's code, in their own list, their digest recorded in the design; no development phrasing shares half its content words with a sealed one; the sealed ledgers are ones the chat is never tuned on.",
            ),
        ],
        "tests": [
            (
                "C-18",
                "test_no_sealed_chat_phrasing_is_a_development_phrasing_reworded",
                "tests/scripts/test_chat_training.py",
                "every development phrasing's overlap with every sealed phrasing is under one half, and the sealed digest is the one the design recorded",
                ["R-43"],
            ),
        ],
    },
    {
        "id": "FL-51",
        "title": "A large export freezes the window while it is previewed or loaded",
        "category": "responsiveness",
        "severity": "medium",
        "where": ["C-16"],
        "found": "step 47: Connecticut's one fiscal year is 881,646 lines",
        "revision": "D4",
        "what_goes_wrong": "Reading a whole export to show its first rows, and loading it for the chat on the window's own thread, stops the window for as long as a large file takes -- the freeze R-20 forbids.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "A preview reads only the first rows wherever the type allows it, and every full read runs on the worker thread.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_a_preview_reads_only_the_first_rows",
                "tests/library/test_readers.py",
                "previewing a 200,000-row CSV returns its first rows without reading the rest, measured by the bytes the reader consumed",
                ["R-40"],
            ),
        ],
    },
    {
        "id": "FL-52",
        "title": "Rows pasted into the chat box are a ledger in the wrong place",
        "category": "privacy",
        "severity": "low",
        "where": ["C-14"],
        "found": "step 47",
        "revision": "D4",
        "what_goes_wrong": "A team that pastes rows into the chat box means to ask about them. The guardrails keep them from Claude, but the reply -- 'kept on this machine' -- does not help them get an answer.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-14",
                "Rows pasted into the chat are kept on the machine, never among the turns sent, and the reply offers to load them as invoices.",
            ),
        ],
        "tests": [
            (
                "C-14",
                "test_rows_pasted_into_the_chat_are_offered_as_a_ledger_and_never_sent",
                "tests/library/test_chat.py",
                "pasted rows produce an offer to load them, and a stubbed client's later request carries none of them",
                ["R-33"],
            ),
        ],
    },
    {
        "id": "FL-53",
        "title": "A ZIP could hold anything",
        "category": "safety",
        "severity": "medium",
        "where": ["C-16"],
        "found": "step 47",
        "revision": "D4",
        "what_goes_wrong": "A ZIP may hold several ledgers, an archive inside an archive, a name that climbs out of the folder it is extracted to, or a member that expands to gigabytes.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-16",
                "A ZIP is read in memory and never extracted to disk; only supported members are read, an archive inside it or a member over the cap is refused, and with several ledgers the window asks which.",
            ),
        ],
        "tests": [
            (
                "C-16",
                "test_a_zip_is_read_in_memory_and_its_members_are_named",
                "tests/library/test_readers.py",
                "a ZIP's ledger is read with nothing written to disk, a nested archive and an oversized member are refused, and each member read is named",
                ["R-39"],
            ),
        ],
    },
    # Found designing the window's motion (step 48), on the owner's instruction of 30 October.
    {
        "id": "FL-54",
        "title": "An animation could make the window wait",
        "category": "responsiveness",
        "severity": "medium",
        "where": ["C-11"],
        "found": "step 48, designing the window's motion",
        "revision": "D4",
        "what_goes_wrong": "Motion drawn on the window's own thread competes with everything else it does. An animation that runs past its end, keeps drawing after its screen is left, or must finish before a click takes effect makes a slow machine slower and a quick user wait.",
        "evidence": ["design/ui.json: motion.longest_ms"],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "Every animation runs on the window's timer at no more than 60 frames a second, ends within its duration, is cancelled when its place is left, and never holds a click: a click acts at once and ends any animation in its way.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_an_animation_never_delays_a_click_and_stops_when_its_screen_is_left",
                "tests/library/test_gui_app.py",
                "a click during a place's animation acts at once; leaving the place cancels its animations, and none is left scheduled",
                ["R-45"],
            ),
        ],
    },
    {
        "id": "FL-55",
        "title": "Motion can make some people unwell, and a figure that counts up is wrong while it counts",
        "category": "accessibility",
        "severity": "medium",
        "where": ["C-11"],
        "found": "step 48",
        "revision": "D4",
        "what_goes_wrong": "Sliding and pulsing can unsettle people with vestibular conditions, which is why systems offer a reduced-motion setting; and a number animated from nothing to its value shows figures no report holds, which FL-35 rules out.",
        "evidence": ["design/ui.json: motion.every_animation_has_a_still_form"],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "The window reads the system's reduced-motion setting and has its own Motion switch; with either, every animation is replaced at once by its end state. No figure is animated: numbers stand still from their first frame, and only shapes move.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_with_reduced_motion_every_animation_shows_its_end_state_at_once",
                "tests/library/test_gui_app.py",
                "with the system's setting or the window's switch, every animation draws its last frame at once; at no frame does a figure differ from the model's",
                ["R-45", "R-37"],
            ),
        ],
    },
    # Found checking what each place holds (step 55) and designing its charts (step 56), on the
    # owner's instruction of 3 November.
    {
        "id": "FL-56",
        "title": "A chart could show a figure no report holds",
        "category": "honesty",
        "severity": "medium",
        "where": ["C-19"],
        "found": "step 55",
        "revision": "D5",
        "what_goes_wrong": "The quickest way to show where a list's work lies is to sum it in the window -- late value by segment, by age. That is a second answer to a question the run report could answer, computed by code no test of the cycle covers, and the day the two differ nobody can tell which is right (FL-35).",
        "evidence": ["design/viz.json: needs_a_logic_change"],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "A chart draws only the figures it is given; the list's rows are drawn one mark each and never summed or counted. A chart that needs a figure no report holds is listed for the owner instead of drawn.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_a_chart_never_sums_or_counts_the_list",
                "tests/library/test_charts.py",
                "given the list's rows, no chart prints a total, a count or a share computed from them -- every number it prints is one the rows or the report hold",
                ["R-46"],
            ),
        ],
    },
    {
        "id": "FL-57",
        "title": "Amount and chance on one chart invite a second y-scale",
        "category": "honesty",
        "severity": "medium",
        "where": ["C-19"],
        "found": "step 56",
        "revision": "D5",
        "what_goes_wrong": "The largest invoices have an amount and a chance of being late. Plotted together with two y-axes, where the two lines cross depends only on how each axis was scaled, and it reads as a relationship.",
        "evidence": ["design/viz.json: rules.no_chart_has_two_y_scales"],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "Two measures on two scales are two aligned columns or two panels, never one plot with two y-axes.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_amount_and_chance_are_two_columns_never_two_axes",
                "tests/library/test_charts.py",
                "the largest invoices are drawn as two columns, each with one scale, and no chart the module draws has a second value axis",
                ["R-49"],
            ),
        ],
    },
    {
        "id": "FL-58",
        "title": "The window's own colours fail as data colours",
        "category": "accessibility",
        "severity": "medium",
        "where": ["C-19"],
        "found": "step 56",
        "revision": "D5",
        "what_goes_wrong": "The window's navy and orange were chosen for text and buttons. Measured as data colours, the navy is too dark and too grey for the band a mark has to sit in, and two of its steps differ by 7.0 in OKLab (x100) -- under the floor of 15 even for full colour vision -- so a chart drawn in them would carry two series nobody can tell apart.",
        "evidence": [
            "design/viz.json: validation.runs.3.verdict",
            "design/viz.json: validation.runs.4.readings.normal_vision_worst",
        ],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "Data is drawn only in the measured palette; the window's navy and orange stay its chrome's. The palette's digest is recorded, and a changed colour fails a test until it is measured again.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_no_data_mark_is_drawn_in_the_windows_chrome_colours",
                "tests/library/test_charts.py",
                "no mark any chart in the catalogue draws is filled or outlined in the window's PRIMARY, SIDEBAR_HOVER, ACCENT or ATTENTION",
                ["R-48"],
            ),
        ],
    },
    {
        "id": "FL-59",
        "title": "A trend scaled to its own range makes a small move look large",
        "category": "honesty",
        "severity": "medium",
        "where": ["C-19"],
        "found": "step 56, by looking at the first Home wireframe",
        "revision": "D5",
        "what_goes_wrong": "The first Home wireframe scaled the edge's sparkline to its own range: a fall from 19.8 to 18.9 points filled the whole height and looked like a collapse.",
        "evidence": ["design/viz.json: rules.every_trend_keeps_zero_in_view"],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "A trend keeps the value that means nothing in view -- zero for an edge or a count, 0.5 for a ranking's AUC -- so a small change looks small.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_a_trend_keeps_zero_in_view_when_its_values_barely_move",
                "tests/library/test_charts.py",
                "edges of 19.8 and 18.9 points are drawn within a tenth of their panel's height of each other, with zero inside the panel -- on Past cycles' trend and on the home screen's sparkline",
                ["R-47"],
            ),
        ],
    },
    {
        "id": "FL-60",
        "title": "A status told by colour alone",
        "category": "accessibility",
        "severity": "medium",
        "where": ["C-19"],
        "found": "step 56",
        "revision": "D5",
        "what_goes_wrong": "Green, amber and red read alike to a reader with red-green colour blindness and on a grey print, and the warning amber is 1.83:1 on white -- too faint to be read as text.",
        "evidence": [
            "design/viz.json: validation.contrast_on_white.#fab219",
            "design/viz.json: rules.status_always_has_an_icon_and_a_word",
        ],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "Every status is drawn with its icon and its word -- OK, Watch, Alarm -- and the amber is a stripe or a fill behind dark text, never text itself.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_a_status_is_never_colour_alone_and_amber_is_never_text",
                "tests/library/test_charts.py",
                "every status a chart draws carries its icon and its word, and no text item is drawn in the warning amber",
                ["R-48"],
            ),
        ],
    },
    {
        "id": "FL-61",
        "title": "A chart with nothing to draw reads as a zero",
        "category": "honesty",
        "severity": "low",
        "where": ["C-19"],
        "found": "step 56, drawing the first sample cycle",
        "revision": "D5",
        "what_goes_wrong": "A first cycle trains and measures no edge; a refused cycle has no list; an answer that is one number has no table. An empty axis drawn for any of them reads as a zero.",
        "evidence": [
            "design/viz.json: drawn_from.cycles.0.edge_measured",
            "design/viz.json: rules.every_chart_has_an_empty_state",
        ],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "A chart with nothing to draw draws no axis: it says why in a sentence -- 'Not measured: a first cycle trains' -- and its table says the same.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_a_chart_with_nothing_to_draw_says_why_and_draws_no_axis",
                "tests/library/test_charts.py",
                "a first cycle's report, a refused one, a first cycle's health and earlier lists each draw a sentence and no axis, and print no zero; a one-number answer is no chart",
                ["R-49"],
            ),
        ],
    },
    {
        "id": "FL-62",
        "title": "A trend across a retrain reads as one model moving",
        "category": "honesty",
        "severity": "low",
        "where": ["C-19"],
        "found": "step 56",
        "revision": "D5",
        "what_goes_wrong": "A cycle that retrains starts a new model, and one that recalibrates resets its numbers. A line through the cycles either side reads as one model's figures moving.",
        "evidence": ["design/viz.json: charts.7.labels"],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "Past cycles names every cycle that trained or recalibrated, with the word, where it falls on the time axis; its table says what each cycle did, and Home's sparkline says it in its hover.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_a_retrain_is_named_where_it_falls_on_past_cycles",
                "tests/library/test_charts.py",
                "drawn from three cycles, 'trained' and 'recalibrated' are printed under the columns of the cycles that did so, and the table's last column says the same",
                ["R-47"],
            ),
        ],
    },
    {
        "id": "FL-63",
        "title": "A map of every row is slow to draw and hides the rows that matter",
        "category": "responsiveness",
        "severity": "medium",
        "where": ["C-19"],
        "found": "step 56",
        "revision": "D5",
        "what_goes_wrong": "A list holds tens of thousands of rows -- 35,686 in the third sample cycle. A canvas item for each is slow to draw and to redraw on a resize, and the dots pile up where amounts are small, over the few large, likely ones a collector works first.",
        "evidence": ["design/viz.json: drawn_from.cycles.2.rows"],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "The map draws at most 2,000 rows -- the first 50 by rank and an even spread of the rest, one mark per row and nothing summed -- its caption says how many and which, the first ranks are drawn last, on top, and the list view is its table.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_the_risk_map_draws_at_most_two_thousand_rows_and_says_which",
                "tests/library/test_charts.py",
                "a 35,686-row list draws no more than 2,000 dots, each a row's own, the first 50 ranks among them, and the caption names how many were drawn and which",
                ["R-46"],
            ),
        ],
    },
    {
        "id": "FL-64",
        "title": "Home's headline could show only the edge the list wins",
        "category": "honesty",
        "severity": "medium",
        "where": ["C-19"],
        "found": "step 56, reading the Home wireframe",
        "revision": "D5",
        "what_goes_wrong": "The list finds more of the late invoices than sorting by size -- 18.9 points more in the third sample cycle -- and reaches less of the late value: 46.1 points less. A home screen that leads with the first alone tells a reader the list is better, when it is better at one thing and worse at the other.",
        "evidence": [
            "design/viz.json: drawn_from.cycles.2.edge_late_found",
            "design/viz.json: drawn_from.cycles.2.edge_late_value",
        ],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "Home's headline names both edges: the share of late invoices the list finds and, as plainly beneath it, the share of the late value it reaches, each beside sorting by size's -- the edge the list loses as visible as the one it wins.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_the_headline_shows_the_edge_the_list_loses_as_plainly_as_the_one_it_wins",
                "tests/library/test_charts.py",
                "headline() on the third sample cycle prints the late value reached by the list and by sorting by size, in the same type size as the line naming the late invoices found",
                ["R-47", "R-49"],
            ),
        ],
    },
    # Phase D6: found checking every colour the window and its charts draw against a dark surface
    # (step 58), and designing the switch and the curve (step 59).
    {
        "id": "FL-65",
        "title": "The system's own look ignores a dark theme",
        "category": "accessibility",
        "severity": "high",
        "where": ["C-11"],
        "found": "step 58, checking every widget the window draws against a dark surface",
        "revision": "D6",
        "what_goes_wrong": "On Windows the window's buttons, fields, lists, tabs and scroll bars are drawn by the system's own theme, which paints them from images and ignores the colours set on them. A dark window would keep white fields and light buttons -- the theme's light text on them unreadable.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "In dark, the window's native widgets are drawn by a theme that takes colours (Tk's clam), every style coloured from the dark roles; the light window keeps the system's own look.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_a_dark_window_draws_no_light_surface",
                "tests/library/test_gui_app.py",
                "a window opened in dark draws its native widgets with a theme that takes colours, and on every place no widget, style or canvas item has white or a light role as its background",
                ["R-51"],
            ),
        ],
    },
    {
        "id": "FL-66",
        "title": "Light colours left behind in a dark window",
        "category": "accessibility",
        "severity": "high",
        "where": ["C-11", "C-19"],
        "found": "step 58, reading where the window and its charts take their colours from",
        "revision": "D6",
        "what_goes_wrong": "The window's colours are constants its module reads once, when it is imported: into the statuses' table, the text pairs, default arguments, and the text areas and small windows that take a colour when they are made. The charts' colours are constants too. A theme applied after import would leave each of those light -- a white text area in a dark window, or dark text on a dark card -- and the charts in a palette measured on white.",
        "evidence": ["design/viz.json: validation_dark.light_on_dark"],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "Every colour is read from the theme in force when the widget that uses it is made; nothing the window draws holds a colour fixed when its module is imported.",
            ),
            (
                "C-19",
                "A chart's colours come from the palette its Look carries -- the light one or the dark one -- and from no constant of the module.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_no_colour_is_fixed_when_the_window_is_imported",
                "tests/library/test_gui_app.py",
                "after the theme is applied, every colour the window module holds -- its roles, its statuses' table, its text pairs -- is that theme's, and none is left from the theme before",
                ["R-51"],
            ),
            (
                "C-19",
                "test_a_dark_chart_draws_only_in_the_dark_palette",
                "tests/library/test_charts.py",
                "every chart drawn with the dark Look fills and outlines its items only in the dark palette's colours and the window's dark roles",
                ["R-51"],
            ),
        ],
    },
    {
        "id": "FL-67",
        "title": "Changing the theme could lose what is on the screen",
        "category": "usability",
        "severity": "medium",
        "where": ["C-11"],
        "found": "step 59, designing the switch",
        "revision": "D6",
        "what_goes_wrong": "Tk restyles everything only by making it again. Made again carelessly, the window would forget the store chosen, the place shown and a cycle's result just read; and made again while a cycle runs, it would leave the cycle's answer arriving at widgets that are gone.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-11",
                "The switch makes the window again from what it holds, and comes back to the same place with the same store and the same result; while a cycle runs the choice is greyed and says why.",
            ),
        ],
        "tests": [
            (
                "C-11",
                "test_switching_the_theme_keeps_the_place_the_result_and_the_store",
                "tests/library/test_gui_app.py",
                "with a result shown, switching to dark and back leaves the same store chosen, the same place shown and the same result drawn; while a cycle runs the choice cannot be made",
                ["R-51"],
            ),
        ],
    },
    {
        "id": "FL-68",
        "title": "The curve read as a promise at every depth",
        "category": "honesty",
        "severity": "medium",
        "where": ["C-6", "C-19"],
        "found": "step 59, designing V-14",
        "revision": "D6",
        "what_goes_wrong": "The edge at each depth is measured on the matured invoices the cycle could check, not on the list it delivers, and at a shallow depth of a small book the top of the list holds a handful of invoices, so one invoice moves the edge by points. A curve drawn without saying so reads as what working to that depth will do on this list.",
        "evidence": [],
        "answer": "mitigated",
        "residual": "The curve has no interval: a reader judges it by the number of invoices it was measured on and the depth it starts at, both printed with it. An interval at each depth would need the bootstrap the edge at a fifth does not have either.",
        "rules": [
            (
                "C-6",
                "A depth is measured only where the top of the list at that depth holds at least ten invoices; at all of the list both orderings find every late invoice, so the edge there is zero by construction and says so.",
            ),
            (
                "C-19",
                "The curve says under its title what it was measured on -- the report's basis and its number of invoices -- and starts at the first depth the report measured.",
            ),
        ],
        "tests": [
            (
                "C-6",
                "test_a_depth_whose_top_holds_too_few_invoices_is_not_measured",
                "tests/library/test_edge.py",
                "by_depth runs from 5 % to all of the list in steps of 5 %, each depth's figures equal edge_over_size at that depth alone, a depth whose top holds fewer than ten invoices is left out, and at all of the list both edges are zero",
                ["R-52"],
            ),
            (
                "C-19",
                "test_the_curve_says_what_it_was_measured_on",
                "tests/library/test_charts.py",
                "depth_curve() prints the report's number of invoices and its basis with the chart, and draws its first dot at the first depth the report measured",
                ["R-52"],
            ),
        ],
    },
    {
        "id": "FL-69",
        "title": "A report from before the curve",
        "category": "honesty",
        "severity": "medium",
        "where": ["C-19"],
        "found": "step 59, designing V-14",
        "revision": "D6",
        "what_goes_wrong": "Every cycle sealed before step 60 holds an edge without the curve, and so does an edge carried from a training before it. A chart that read the missing curve as an empty axis, or as zero, would say the edge vanished; one that failed on it would take the place's other charts down with it.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "A report whose edge holds no curve, or was not measured, draws a sentence saying it was measured at a fifth only, or not at all -- never an empty axis or a line at zero -- and the place's other charts are drawn as before.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_a_report_from_before_the_curve_says_it_was_measured_at_a_fifth_only",
                "tests/library/test_charts.py",
                "depth_curve() on a report whose edge has no by_depth draws its sentence and no line, and on an edge not measured says why",
                ["R-52"],
            ),
        ],
    },
    {
        "id": "FL-70",
        "title": "The plain-text report does not carry the curve",
        "category": "scope",
        "severity": "low",
        "where": ["C-6"],
        "found": "step 59, reading what the run report prints",
        "revision": "D6",
        "what_goes_wrong": "The run report's text prints the edge at a fifth only. A team reading the text beside the list, and not the window, never sees how far down the list the edge holds.",
        "evidence": [],
        "answer": "accepted",
        "reason": "The text is written by delivery.py, which is frozen, and this phase was decided without changing it. The curve is in the run report's JSON, which the window and the chat read, and the text keeps the depth a team is told to work to. Printing the curve in the text is a change to frozen logic, and the owner's call.",
        "rules": [],
        "tests": [],
    },
    # Found after phase E9's build, looking at the window in step 60: a part of Design 07 the build
    # left out and nothing noticed. Built by step 61 (phase E11), whose tests are its own -- not
    # counted in phase D5's plan, which step 57 built.
    {
        "id": "FL-71",
        "title": "The read-outs Design 07 gave every chart were never built",
        "category": "usability",
        "severity": "low",
        "where": ["C-19"],
        "found": "step 60, looking at the window",
        "phase": "E11",
        "what_goes_wrong": "Design 07 gave every chart but one a read-out on hover -- a dot's figures, a check's provenance, a hairline reading every series at a cycle. Step 57 built the charts without them, each with its table a click away instead, and nothing noticed: the rule that a read-out never gates checked only that each chart had one in the design. A reader who hovers over a mark is shown nothing.",
        "evidence": ["design/viz.json: rules.tooltips_never_gate"],
        "answer": "fixed",
        "rules": [
            (
                "C-19",
                "Every chart Design 07 gave a read-out shows it on hover: the nearest mark's own row of the chart's table, in a box beside the pointer -- and a hairline at the nearest point on a chart read along its time, its age or its depth -- so a read-out never holds a figure the table does not, and the table stays a click away for anyone who cannot hover.",
            ),
        ],
        "tests": [
            (
                "C-19",
                "test_every_chart_reads_out_its_marks_on_hover",
                "tests/library/test_charts.py",
                "every chart but V-10 registers a read-out for its marks; over each mark the canvas shows that mark's own row of its table in a box inside the canvas, away from every mark nothing, and the pointer leaving takes it away",
                ["R-46"],
            ),
            (
                "C-19",
                "test_a_readout_holds_only_its_tables_figures",
                "tests/library/test_charts.py",
                "every figure a read-out prints is in its chart's table and held by the chart's inputs, and its box, text and hairline are in the palette of the theme the chart is drawn in",
                ["R-46", "R-48"],
            ),
            (
                "C-19",
                "test_a_hairline_snaps_to_the_nearest_point_and_reads_every_series",
                "tests/library/test_charts.py",
                "on V-8, V-9, V-13 and V-14 the pointer anywhere in the plot snaps a hairline to the nearest point, and the read-out holds that point's whole row; no other chart draws a hairline",
                ["R-47"],
            ),
        ],
    },
    # Found by step 62's look outside the project (Methods 01), and built by step 63 (phase E12) on
    # the owner's decision (D-32). Its tests are its own, counted in no revision.
    {
        "id": "FL-72",
        "title": "The list says which invoices to chase, and not when to remind them or what a late one carries",
        "category": "usability",
        "severity": "medium",
        "where": ["C-6", "C-11"],
        "found": "step 62, Methods 01",
        "phase": "E12",
        "what_goes_wrong": "The cycle ranks the open invoices by their chance of being paid late and says nothing of two things Methods 01 found evidence and law for: when to remind -- in a regulator's study, a text the day before the due date cut the share of customers paying a late fee by at least a fifth -- and what an overdue invoice already carries in UK law, a fixed sum of GBP 40 to 100 and interest at 8 % over the reference rate. A team works both out by hand or goes without, and the use of the list with the most trial evidence behind it, timing a reminder, is left to memory.",
        "evidence": ["plans/methods.json: methods.1.how", "plans/methods.json: methods.7.how"],
        "answer": "fixed",
        "rules": [
            (
                "C-6",
                "Beside the list the cycle writes followups.csv: every invoice falling due between the cycle's date and as far ahead as the last cycle came before it -- a week at the least -- the likeliest to be paid late first, each with the day to remind it, the day before it falls due or the cycle's date if that has passed; then every overdue invoice in the list's order, with the fixed sum of section 5A and interest at 8 % over the reference rate for the half-year it began in, on what it still owes, each row saying what it rests on. An invoice the trial holds, or in dispute, is marked and given neither; a ledger in another currency gets no sums, and one naming none has them worked as pounds, which the run report says. The file is listed with the list's files, summed in the sealed record, formula-safe, kept as written when the export is run again, and pruned with the list; nothing is sent.",
            ),
            (
                "C-11",
                "This cycle's result shows the follow-ups as a third view beside the glance and the list: the file's rows as written, a held one marked in words, what they add up to as the sealed record keeps it, a row's basis in full when it is selected, and the file a click away.",
            ),
        ],
        "tests": [
            (
                "C-6",
                "test_the_fixed_sum_follows_the_acts_three_bands",
                "tests/library/test_followups.py",
                "the fixed sum is GBP 40 below 1,000, 70 below 10,000 and 100 from 10,000, each band's edge in the band above it",
                ["R-53"],
            ),
            (
                "C-6",
                "test_the_reference_rate_is_bank_rate_on_the_eve_of_each_half_year",
                "tests/library/test_followups.py",
                "each half-year's reference rate is Bank Rate at the close of 31 December or 30 June, worked from the changes as read and equal to the table derived by hand from them; none before the first change read, or for a half-year not begun",
                ["R-53"],
            ),
            (
                "C-6",
                "test_interest_runs_from_the_day_after_due_at_the_rate_of_the_half_year_it_began_in",
                "tests/library/test_followups.py",
                "simple interest by the day on a 365-day year at 8 % over the reference rate for the half-year of the day after the due date, kept for the whole debt; nothing on or before the due date; none where no rate is tabulated",
                ["R-53"],
            ),
            (
                "C-6",
                "test_the_reminders_are_the_invoices_falling_due_before_the_next_cycle_likeliest_first",
                "tests/library/test_followups.py",
                "the reminders are the invoices due within the window, by their chance of being paid late, each reminded the day before it falls due or on the cycle's date; the overdue follow in the list's order; an invoice with no due date is on neither part",
                ["R-53", "R-1"],
            ),
            (
                "C-6",
                "test_the_window_reaches_as_far_as_the_last_cycle_came_before_this_one",
                "tests/library/test_followups.py",
                "the window is a week, or the days since the last cycle if more",
                ["R-53"],
            ),
            (
                "C-6",
                "test_an_invoice_the_trial_holds_or_in_dispute_gets_neither_a_reminder_nor_a_sum",
                "tests/library/test_followups.py",
                "an invoice in the hold arm is marked held and one in dispute marked in dispute, neither with a reminder date or a sum; the contact arm is not held back",
                ["R-53"],
            ),
            (
                "C-6",
                "test_the_sums_are_worked_on_what_is_still_owed_and_only_in_pounds",
                "tests/library/test_followups.py",
                "the band and the interest follow what the invoice still owes; nothing owed, no sum; a ledger in another currency gets none and says why; one naming none is worked as pounds and says so, as does the run report's line",
                ["R-53"],
            ),
            (
                "C-6",
                "test_an_invoice_whose_half_year_has_no_rate_keeps_its_fixed_sum_and_says_why",
                "tests/library/test_followups.py",
                "an invoice whose interest began before the rates read keeps its fixed sum, has no interest or rate, and says why",
                ["R-53"],
            ),
            (
                "C-6",
                "test_the_file_cannot_run_as_a_formula_and_reads_back_as_written",
                "tests/library/test_followups.py",
                "a text cell starting like a formula is written quoted and read back as it was, and the sums read back add up as written",
                ["R-19", "R-53"],
            ),
            (
                "C-6",
                "test_the_summary_adds_up_the_files_own_rows",
                "tests/library/test_followups.py",
                "the counts and the sums are the file's own rows, added",
                ["R-53"],
            ),
            (
                "C-6",
                "test_an_empty_list_has_no_follow_ups",
                "tests/library/test_followups.py",
                "an empty list gives an empty file with every column",
                ["R-53"],
            ),
            (
                "C-6",
                "test_each_cycle_writes_its_follow_ups_beside_its_list",
                "tests/library/test_followups.py",
                "on the shared two-cycle store, each cycle wrote followups.csv last among its files, said what it assumed among what the cycle assumed, and summed the file in its sealed record; every row is a row of the list, at the list's rank; the second cycle, a month on, reminds a month ahead",
                ["R-53"],
            ),
            (
                "C-11",
                "test_a_cycle_hands_on_its_follow_ups_as_written",
                "tests/library/test_gui_model.py",
                "a cycle's result carries the follow-ups read from the file as written and the sums from its sealed record, and the line's every figure is the record's",
                ["R-53", "R-38"],
            ),
            (
                "C-11",
                "test_the_follow_ups_are_a_third_view_as_the_cycle_wrote_them",
                "tests/library/test_gui_app.py",
                "the result's third view shows each follow-up as the model gives it, a held one marked in words, the record's line, a selected row's basis in full, and the file to open only when the cycle wrote one",
                ["R-53", "R-20"],
            ),
        ],
    },
    # Phase D7: found designing one assistant over the AI parts.
    {
        "id": "FL-73",
        "title": "An intent model fitted on templated questions can learn their wording, not their meaning",
        "category": "measurement",
        "severity": "high",
        "where": ["C-20"],
        "found": "step 64, reading how the development sets are made",
        "revision": "D7",
        "what_goes_wrong": "The chat's development questions are generated from about a hundred phrasings with their blanks filled from ledgers: the same few wordings, many times over. A model fitted on them can score well on held-out questions of phrasings it has seen and still fail a user's own words -- and a random split of the cases would report the first.",
        "evidence": ["assistant/chat.json: development.questions"],
        "answer": "fixed",
        "rules": [
            (
                "C-20",
                "The intent model's regularisation is chosen by cross-validation over the development cases grouped by phrasing -- no phrasing's questions on both sides of a fold -- and the model is judged only on a sealed set asked in other words, on ledgers it was never fitted on.",
            ),
        ],
        "tests": [
            (
                "C-20",
                "test_the_intent_model_is_fitted_on_development_cases_alone",
                "tests/library/test_one.py",
                "the fitted model's cases are every part's development cases and none of the fresh sealed set's, and its cross-validation folds keep each phrasing's questions on one side",
                ["R-55", "R-57"],
            ),
        ],
    },
    {
        "id": "FL-74",
        "title": "A learned choice could send a ledger question to the record",
        "category": "correctness",
        "severity": "high",
        "where": ["C-20"],
        "found": "step 64, reading the chat's rules against a model that weighs them",
        "revision": "D7",
        "what_goes_wrong": "The chat declines a ledger question no query template fits, because the record assistant would answer it from the nearest passage (FL-29). A model that weighs signals could still send such a question to the record when its words look like the record's -- the failure FL-29 was written to stop.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-20",
                "With a ledger loaded, a question about it that no template understands is declined after the intent model has chosen, whatever it chose, in code the model cannot reach.",
            ),
        ],
        "tests": [
            (
                "C-20",
                "test_a_ledger_question_no_template_fits_is_declined_whatever_the_model_says",
                "tests/library/test_one.py",
                "with the intent model forced to choose the record for every message, every ledger question no template understands is declined and none reaches the record's retriever",
                ["R-55"],
            ),
        ],
    },
    {
        "id": "FL-75",
        "title": "The fresh sealed set is written by the builder",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-20"],
        "found": "step 65, writing the sealed set",
        "revision": "D7",
        "what_goes_wrong": "Whoever writes a sealed set has read it, and may build toward its wording.",
        "evidence": [],
        "answer": "mitigated",
        "residual": "The builder has read the set. What the rules guard is that nothing in the build borrows its words, that it is fixed before the build exists, and that it is read for a result once.",
        "rules": [
            (
                "C-20",
                "The sealed set is written and fingerprinted before any of the build's code exists; every sealed phrasing, request and question is held under half the content words of every development one and of the parts' own sealed ones; its ledgers are none of the development ledgers; its fingerprint is recorded in the design, and a test fails if the set changes.",
            ),
        ],
        "tests": [
            (
                "C-20",
                "test_the_fresh_sealed_set_is_apart_from_every_development_set",
                "tests/library/test_one.py",
                "the sealed set's fingerprint equals the one the design records; no sealed item shares half its content words with a development item or with any part's sealed item; no sealed ledger is a development ledger",
                ["R-57"],
            ),
            (
                "C-20",
                "test_no_sealed_item_is_written_anywhere_else",
                "tests/library/test_one.py",
                "no wording of a sealed item appears in any other module, script, test, register or the README",
                ["R-57"],
            ),
        ],
    },
    {
        "id": "FL-76",
        "title": "An explanation could give a reason the list never gave",
        "category": "correctness",
        "severity": "high",
        "where": ["C-20"],
        "found": "step 64, designing the predictor's skills",
        "revision": "D7",
        "what_goes_wrong": "Asked why an invoice is near the top, an assistant can produce a plausible reason -- a payer's history, a size, a date -- that the predictor never gave for that invoice. A team acting on an invented reason would chase for the wrong cause.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-20",
                "An explanation quotes the list's own action and reasons for the invoice as written, with its rank, chance and segment as the list prints them; nothing else is offered as a reason, and an invoice not on the last sealed list is said to be not on it.",
            ),
        ],
        "tests": [
            (
                "C-20",
                "test_an_explanation_gives_only_the_reasons_the_list_wrote",
                "tests/library/test_one.py",
                "for invoices on a generated cycle's list the explanation's reasons are the list's reason field as written, and an invoice absent from the list gets no reason",
                ["R-56"],
            ),
        ],
    },
    {
        "id": "FL-77",
        "title": "The parts' own sealed sets were partly seen",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-12", "C-13", "C-14"],
        "found": "step 64, reading the parts' registers and modules on 10 November 2026",
        "revision": "D7",
        "what_goes_wrong": "Reading the assistants' registers and the navigator's module on 10 November 2026 put about ten of the navigator's sealed requests and three of the record assistant's sealed questions on screen. Nothing was tuned against them, but they are no longer unseen.",
        "evidence": [],
        "answer": "accepted",
        "reason": "The parts' recorded figures stand as what they measured, as a reference. They do not judge the one assistant, which is judged on a fresh sealed set with the parts measured beside it (D-35); writing the parts' own sealed sets again is left to their next round.",
        "rules": [],
        "tests": [],
    },
    # Phase E13: found building the one assistant and reading its gate. Their tests are their own,
    # counted in no revision.
    {
        "id": "FL-78",
        "title": "The hand-over let the rules keep a skill against skills they cannot choose",
        "category": "correctness",
        "severity": "high",
        "where": ["C-20"],
        "found": "step 67, reading the gate's result against how it was applied",
        "phase": "E13",
        "what_goes_wrong": "The gate left two skills to the chat's rules, an invoice's row among them. As first written, the assistant followed the rules whenever they chose a skill left to them -- and with a ledger loaded the rules read any question that names an invoice as a question about its row. So a question about an invoice's place on the list, or its follow-ups, which the gate gave to the assistant and the rules cannot answer at all, would have been answered with the invoice's row: the assistant's one clear gain undone wherever a ledger was loaded.",
        "evidence": ["assistant/one.json: gate.rules_keep"],
        "answer": "fixed",
        "rules": [
            (
                "C-20",
                "A skill the gate leaves to the rules is theirs against the skills the rules can choose; the predictor's two are the model's alone. With nothing left to the rules the hand-over changes no choice -- which is how the sealed set was read, so the reading stands; the stage records that the code changed after it, and why.",
            ),
        ],
        "tests": [
            (
                "C-20",
                "test_the_rules_keep_a_skill_only_against_the_skills_they_can_choose",
                "tests/library/test_one.py",
                "with a row and the navigator left to the rules, a model's choice of the predictor's skills stands and its choice of any skill the rules have gives way to the rules' row; with nothing left to them every model choice stands; and only a skill the rules can choose is read back as left to them",
                ["R-56", "R-57"],
            ),
        ],
    },
    {
        "id": "FL-79",
        "title": "The chat's adopted floor was recorded and never applied",
        "category": "correctness",
        "severity": "low",
        "where": ["C-14", "C-20"],
        "found": "step 67, holding the parts' baseline to the chat's own register",
        "phase": "E13",
        "what_goes_wrong": "The chat's stage adopted a lower confidence floor for the navigator than the one written with it, on its development set, and recorded the choice. Nothing reads it: the window's chat, and so the one assistant, run at the floor as written. The chat's development figures in its register are therefore those of a setting no user has run -- one of its development phrasings is routed at the adopted floor and not at the written one.",
        "evidence": ["assistant/chat.json: gate.adopted", "assistant/chat.json: gate.default"],
        "answer": "accepted",
        "reason": "The fresh sealed set was read, in both of its rounds, with the assistant and the parts at the floor as written -- the parts as the window ran them. Round two, on the owner's word, changed the model's fit and nothing else, so that whatever moved could be read as the fit's. Applying the adopted floor changes what is read, so it waits for a round called for it; on the chat's own sealed set the two floors gave the same figures.",
        "rules": [],
        "tests": [],
    },
    {
        "id": "FL-80",
        "title": "The one assistant would have read the record on the window's own thread",
        "category": "usability",
        "severity": "medium",
        "where": ["C-20", "C-11"],
        "found": "step 66, reading where the window makes a conversation and answers its Find box",
        "phase": "E13",
        "what_goes_wrong": "The window makes a conversation, and answers its Find box, on its own thread. The one assistant as first built read the record's index, the intent model and the store's last list when it was made, and the Find box asked it: the window would have stood still for seconds on the first request -- for minutes after the record had changed and its index had to be built again.",
        "evidence": [],
        "answer": "fixed",
        "rules": [
            (
                "C-20",
                "The assistant is made at once: the record's index, the intent model, the gate's hand-over and the store's last list are read on its first turn, which the window runs off its own thread.",
            ),
            (
                "C-11",
                "The Find box asks the navigator directly -- a request typed there is only ever taken somewhere in the window, and the gate left that skill to the navigator's rules -- and a chat with no invoices loaded names the store, so its last list can still be asked about.",
            ),
        ],
        "tests": [
            (
                "C-20",
                "test_a_conversation_is_made_at_once_and_the_find_box_never_waits_for_the_record",
                "tests/library/test_one.py",
                "making a conversation for a store and asking the Find box read neither the record's index, the intent model nor the store's list; the first turn does, and explains an invoice on that list",
                ["R-54"],
            ),
        ],
    },
    {
        "id": "FL-81",
        "title": "One request of the fresh sealed set holds one of the navigator's sealed requests within it",
        "category": "measurement",
        "severity": "low",
        "where": ["C-20", "C-13"],
        "found": "step 67, by the navigator's own guard when the whole suite ran",
        "phase": "E13",
        "what_goes_wrong": "The fresh sealed set was held apart from every other set by the share of content words each item has in common with any other (FL-75). A short request passes that rule and can still stand whole inside a longer one: one of the fresh set's requests begins with one of the navigator's sealed requests, word for word, by chance. So one of its 156 cases is not apart from the navigator's sealed set -- and the navigator's guard, which lets a sealed request stand nowhere but in its own module, found it there.",
        "evidence": ["design/design.json: one_assistant.sealed_closest_overlap_max"],
        "answer": "accepted",
        "reason": "The fresh set had already been read with that request in it, so it is kept as it was read: rewording it now would make the set kept differ from the set read. Neither the one assistant nor the navigator was built or tuned on the navigator's sealed requests, so the case was unseen by both, and the reading is not weakened by it. The navigator's guard now names both sealed modules; the next sealed set is to be held against whole containment as well as shared words.",
        "rules": [],
        "tests": [],
    },
    {
        "id": "FL-82",
        "title": "The stage asked the chat's questions about the record without their ledger, and the model never learned that kind",
        "category": "measurement",
        "severity": "high",
        "where": ["C-20"],
        "found": "step 67, asking the window's chat about the record with invoices loaded",
        "phase": "E13",
        "what_goes_wrong": "The stage gave each development case its ledger by the name of its kind, and two kinds share a name: the record assistant's questions, asked with no ledger, and the chat's own kind for a question about the record, asked with one. So eighteen of the chat's development questions were asked without their ledger -- when the model was fitted, and when it was measured. The model as fitted never saw a question about the record arrive with invoices loaded; in the window, with a ledger loaded, it sent one to the navigator. Neither set could show it: the development cases were asked wrongly, and the sealed set asks about the record with no ledger at all. The development figure first reported for the model was higher than it should have been.",
        "evidence": [
            "assistant/one.json: gate.rules_keep_with_a_ledger",
            "assistant/one.json: intent.fitted_with",
            "assistant/one.json: intent.round",
            "assistant/one.json: sealed.read_because.in_the_owners_words",
        ],
        "answer": "fixed",
        "rules": [
            (
                "C-20",
                "The model was fitted again in round two, on the owner's word of 16 November 2026, with every development case asked in the context of what it is, and the sealed set read a second time; round one is kept in the register beside it, as it was read.",
            ),
            (
                "C-20",
                "The stage gives every case the context of what it is -- a question generated from a ledger is asked with it loaded, a request and a question about the record with none -- never by the name of its kind. And a kind the sealed set does not measure is not handed over: with a ledger loaded, what the rules send to the record or to the window stays theirs.",
            ),
        ],
        "tests": [
            (
                "C-20",
                "test_every_development_case_is_asked_in_the_context_of_what_it_is",
                "tests/library/test_one.py",
                "the stage asks a chat question of the kind called record with its ledger and cycle, a record assistant's question and a request with none, and a predictor's question with both",
                ["R-57"],
            ),
            (
                "C-20",
                "test_a_question_about_the_record_stays_with_the_rules_when_a_ledger_is_loaded",
                "tests/library/test_one.py",
                "with a ledger loaded the rules' choice of the record stands whatever the model says, with none the model's stands; and what stays with the rules there is computed from the sealed set's kinds: the window and the record, and no skill the sealed set asks for with a ledger",
                ["R-55", "R-57"],
            ),
        ],
    },
    # Phase E14: found reading round two beside round one. Their tests are their own, counted in no
    # revision.
    {
        "id": "FL-83",
        "title": "The time of day a ledger was loaded could be counted as a right answer",
        "category": "measurement",
        "severity": "medium",
        "where": ["C-18", "C-20"],
        "found": "step 68, asking why the assistant and the parts gained the same two sealed cases in round two",
        "phase": "E14",
        "what_goes_wrong": "A chat reply that ran a query or read a row ends with a note of where its figures came from, and for a file loaded outside a cycle the note gives the time of day it was loaded, to the minute. The chat's definition counts a value right when the reply prints it, anywhere. So a reply whose own figure was wrong was counted right whenever the answer happened to be the hour or the minute of the run -- in the chat's stage and in the one assistant's alike, on the development cases and on the sealed sets. In round two one sealed case was counted so, for the assistant and for the parts both. The chat's own sealed reading of 1 November may hold a few.",
        "evidence": [
            "assistant/one.json: sealed.known_since.0.without_them.assistant.fully_correct",
            "assistant/one.json: sealed.known_since.0.without_them.parts.fully_correct",
            "assistant/chat.json: known_since.0.at_most",
        ],
        "answer": "mitigated",
        "residual": "A reading already taken is kept as it was read, with what is known of it typed beside it. Round two's figures without the clock's case are worked out from its own counts, not read again, and the chat's own sealed reading is bounded, not corrected: either would take another reading of a sealed set, which is the owner's to call. No decision rests on the fault -- each gate compared two systems read in one run, with one time in their replies. And the definition still counts any figure a reply prints: only the clock's are out of a stage's replies.",
        "rules": [
            (
                "C-18",
                "A stage's ledgers are loaded at no time of day: the note under its replies says so in words and prints no figure, so no figure of a stage moves with the clock.",
            ),
            (
                "C-20",
                "A fault found after a sealed reading does not rewrite it: the reading is kept as it was read, and what is known of it since is typed beside it, with its figures as they would be without the cases named worked out from its own counts.",
            ),
        ],
        "tests": [
            (
                "C-18",
                "test_a_stages_replies_carry_no_time_of_day_for_the_definition_to_read",
                "tests/library/test_one.py",
                "a wrong reply whose note gives a time that states the answer is counted right -- the fault; the same reply from a stage's ledger is not, and a stage's note prints no figure",
                ["R-43"],
            ),
            (
                "C-20",
                "test_what_is_known_of_a_reading_since_is_typed_beside_it_and_the_reading_kept",
                "tests/library/test_one.py",
                "every note beside a reading says when it was found, what and on what it rests; where the clock counted a case right the figures without it are the reading's own counts less that case; round two names one such case and round one none",
                ["R-57"],
            ),
        ],
    },
    {
        "id": "FL-84",
        "title": "A ledger's names of one length were searched in an order that differed from run to run",
        "category": "correctness",
        "severity": "low",
        "where": ["C-15"],
        "found": "step 68, looking for what the assistant and the parts share that could differ between two runs",
        "phase": "E14",
        "what_goes_wrong": "The query tool finds the payer or the payee a question names by trying the ledger's names longest first. Names of one length were tried in the order a set happened to hold them, which Python changes from one run to the next. So when a question held two of a ledger's names of one length -- or one name the ledger writes in two ways -- which of them was found, and so what was counted, could differ between two runs of the same question on the same ledger.",
        "evidence": [],
        "answer": "mitigated",
        "residual": "The order is now the names' own, so the same question gets the same answer in every run. Which of two spellings of one name is meant is still not read from how the question writes it: the same one is chosen every time. It is not what moved the sealed reading between its rounds -- that was the clock (FL-83) and the record's growth.",
        "rules": [
            (
                "C-15",
                "A ledger's names are tried longest first and, among names of one length, in the order of the names themselves -- never in an order a run happens to give.",
            ),
        ],
        "tests": [
            (
                "C-15",
                "test_a_ledgers_names_are_searched_in_the_same_order_in_every_run",
                "tests/library/test_query.py",
                "whatever order the rows come in, a ledger's names are held longest first and then by name, and a question holding several is answered about the same one",
                ["R-31"],
            ),
        ],
    },
    {
        "id": "FL-85",
        "title": "Asked for a fact about an invoice on the list, the assistant answers with its follow-up; and a follow-up that names no invoice is lost",
        "category": "correctness",
        "severity": "medium",
        "where": ["C-20"],
        "found": "step 68, asking round two's model made-up questions as the window's chat asks them -- invoices loaded, a cycle run -- with round one's model beside it",
        "phase": "E14",
        "what_goes_wrong": "With invoices loaded and a cycle run, a plain question about one invoice -- its amount, its payer, when it is due -- is the rules' to answer from its row, and they do when the invoice is not on the list. When it is on the list, the intent model chooses the follow-ups skill instead, unsure of it, and the hand-over lets a skill of the predictor's stand against the rules' row (FL-78): the reply is the invoice's reminder or claim, true and not what was asked. And a follow-up that names no invoice, after an answer about one, goes to the record or the window: the model does not see what the conversation was about, so the carrying-over of the last answer's invoice is never reached. Both rounds' models do both alike. Neither set could show either: their lookups are drawn from paid invoices, which are on no list, the predictor's cases ask only why, when to remind and what to claim, and every case is one turn of a new conversation.",
        "evidence": [],
        "answer": "accepted",
        "reason": "Found after round two's reading, by a check outside both sets. A correction -- the rules' row kept against a skill the model is unsure of, or the model shown what the conversation was about -- changes how the assistant chooses on the predictor's kinds, where the sealed set found its whole lead, and nothing unseen measures the exchange. It needs cases written for it -- a listed invoice asked for its facts, a second turn that names nothing -- and a sealed reading: a third round, the owner's to call. Until then the list itself shows a listed invoice's payer and amount, and a question that names its invoice is answered.",
        "rules": [],
        "tests": [],
    },
]

# --------------------------------------------------------------------------- step 25: the rest of a complete design

USERS = [
    (
        "collector",
        "works the list from the top each cycle",
        "each row's likelihood, reason and action, and nothing to set up",
    ),
    (
        "team lead",
        "runs the tool each cycle and owns the column mapping",
        "the run report: what was assumed, refused and decided, and whether a trial is on",
    ),
    (
        "finance controller",
        "owns the collections process and the decision to adopt",
        "the edge over sorting by size on their own book, and what the list cannot answer",
    ),
    (
        "administrator",
        "installs the tool and keeps the machine",
        "where the store lives, how big it is, and that nothing leaves the machine",
    ),
    (
        "anyone asking about the project",
        "the owner, a reviewer, a new member of the team",
        "an answer with the passage it rests on, or a plain 'the record does not say'",
    ),
]

JOURNEYS = [
    {
        "name": "Before trusting it",
        "who": "team lead",
        "steps": [
            "write a mapping template from the export and correct it",
            "run the evaluator on the team's own book: does the model beat sorting by size, on known and on unseen payers?",
            "read what it had to assume, and what it cannot answer",
        ],
        "components": ["C-1", "C-2", "C-3", "C-4"],
    },
    {
        "name": "The first cycle",
        "who": "team lead",
        "steps": [
            "run the cycle on the latest export",
            "with no model in the store the scheduler trains one on matured history -- or, on a young book, says how much more history it needs",
            "the list and its run report land in the store's outputs folder",
        ],
        "components": ["C-1", "C-2", "C-10", "C-4", "C-5", "C-6", "C-8"],
    },
    {
        "name": "Every cycle after",
        "who": "team lead and collectors",
        "steps": [
            "export, run, open the list",
            "collectors work it from the top; the largest invoices sit in their own section",
            "outcomes that have matured since earlier cycles join their lists",
        ],
        "components": ["C-1", "C-2", "C-3", "C-4", "C-5", "C-6", "C-8"],
    },
    {
        "name": "When a check fires",
        "who": "team lead",
        "steps": [
            "the scheduler refits the calibrator or retrains, as Runbook 01 prescribes, before scoring",
            "an alarm inside its own sampling error is reported as unconfirmed and changes nothing",
            "the run report says what fired, what was done, and which threshold was in force",
        ],
        "components": ["C-7", "C-10", "C-4", "C-6"],
    },
    {
        "name": "Measuring whether chasing works",
        "who": "team lead and collectors",
        "steps": [
            "switch the trial on with the number of top invoices to assign",
            "collectors chase the contact arm and log every contact; giants are never held",
            "after at least three matured cycles, run the analysis Trial 01 fixed, with its compliance and its minimum detectable effect",
        ],
        "components": ["C-9", "C-8", "C-6"],
    },
    {
        "name": "When the export is refused",
        "who": "team lead",
        "steps": [
            "the run report names the refusal -- no due date and no terms, or more than one currency, or an export already run -- and the fix",
            "no list is written",
        ],
        "components": ["C-1", "C-8", "C-6"],
    },
    {
        "name": "Running a cycle from the window",
        "who": "team lead and collectors",
        "steps": [
            "open the window -- python -m shironeko.gui -- and choose the export, the mapping and the store, or write a template from the export",
            "run; read the report, led by what the list cannot answer; open the list, or select an invoice to read its action and reasons in full",
            "with a trial on, chase only the invoices not held, and log each contact against its invoice",
        ],
        "components": ["C-11", "C-6", "C-8", "C-9"],
    },
    {
        "name": "Finding your way",
        "who": "team lead and collectors",
        "steps": [
            "type what you want into Find, in your own words",
            "the navigator takes you to the place that does it and fills what the request gave",
            "anything that writes waits, highlighted, for your click; a request nothing fits is declined with the nearest things the window can do",
        ],
        "components": ["C-11", "C-13"],
    },
    {
        "name": "Asking the record",
        "who": "anyone asking about the project",
        "steps": [
            "ask in the window, or with python -m shironeko.assistant",
            "read the answer and the passage it rests on, or 'the record does not say'",
            "with a key set, tick Ask Claude to have Claude answer from the same passages; nothing else is sent",
        ],
        "components": ["C-11", "C-12"],
    },
    # Phase D3
    {
        "name": "A first cycle, guided",
        "who": "team lead",
        "steps": [
            "on the home screen, choose Run a cycle and pick the export",
            "match its columns in a table: each suggestion shown with the column's first values, confirmed or changed, and saved as the mapping",
            "read what the cycle will assume, then run; the result opens as cards from the run report, with the list a click away",
        ],
        "components": ["C-11", "C-1", "C-6", "C-8"],
    },
    {
        "name": "Asking about the book",
        "who": "team lead and collectors",
        "steps": [
            "ask in the chat, in your own words -- an invoice's facts, a count, a total, what to chase first",
            "read the answer with what it rests on: the invoice's row, the query that was run, or the list -- and the cycle and date it comes from",
            "ask a follow-up; the chat keeps the subject. With a key set, Claude may word the reply or write the query, and is sent the question and the column names, never a row",
        ],
        "components": ["C-11", "C-14", "C-15", "C-1", "C-8"],
    },
    # Phase D4
    {
        "name": "Loading invoices of any kind",
        "who": "team lead",
        "steps": [
            "double-click Shironeko in the project's folder; the window opens on home",
            "choose a file or a folder, or paste rows copied from a spreadsheet; see the first rows as they will be read -- the sheet, the header row and the date order found, or asked",
            "match the columns, group lines into invoices if asked, then run a cycle -- or ask the chat about the file first",
        ],
        "components": ["C-17", "C-11", "C-16", "C-1", "C-14"],
    },
]

SEQUENCE = [
    (
        "read",
        "Read the export and the mapping; compute the export's digest; refuse an export the store already holds.",
        ["C-6", "C-8"],
    ),
    (
        "ingest",
        "Map, validate and derive; refuse a book with no due dates and no terms, or more than one currency.",
        ["C-1"],
    ),
    (
        "guard",
        "Bound impossible terms, remove a payment-selected head, estimate maturity with Kaplan-Meier, unlabel what has not matured.",
        ["C-2"],
    ),
    (
        "decide",
        "Train, cannot train yet, score, recalibrate or retrain -- from the store's model and calibrator and the last confirmed alarms.",
        ["C-10"],
    ),
    ("features", "Build known-at-time features on the whole guarded ledger.", ["C-3"]),
    (
        "fit",
        "Train or retrain on matured invoices, or refit the calibrator on the latest matured cohort, when the decision says so.",
        ["C-4"],
    ),
    (
        "score",
        "Score the open invoices; run the five checks on the matured cohort.",
        ["C-4", "C-7"],
    ),
    (
        "rank",
        "Rank by probability; flag the giants into their own section; add credit actions where the ledger allows.",
        ["C-5"],
    ),
    (
        "assign",
        "With a trial on, assign the top invoices to contact or hold within each payer, never holding a giant.",
        ["C-9"],
    ),
    (
        "deliver",
        "Write the list, formula-safe, and the run report: what it cannot answer, what it assumed, the edge over sorting by size, the thresholds and their source, the store's size.",
        ["C-6"],
    ),
    (
        "record",
        "Seal the cycle; join outcomes that have matured since earlier cycles; prune lists past retention.",
        ["C-8"],
    ),
]

STORE_LAYOUT = [
    (
        "store.json",
        "the settings in force: thresholds with their sources, the objective, retention",
    ),
    ("model/", "the current trees and calibrator, with when each was fitted and on what"),
    ("cycles/<cycle_id>/cycle.json", "the sealed record of one cycle"),
    ("cycles/<cycle_id>/list.parquet", "every row the team was given that cycle"),
    ("contacts/", "the contact logs the team adds, one per cycle"),
    (
        "outputs/<cycle_id>/",
        "worklist.csv, worklist.xlsx, followups.csv (step 63), run_report.txt, run_report.json",
    ),
]

CONFIG = [
    ("objective", "probability", "studies/ranking.json: decision.when_to_switch", "team lead"),
    (
        "minimum settled invoices before a score is a prediction",
        "3",
        "module: shironeko.models.worklist.MIN_HISTORY",
        "fixed",
    ),
    (
        "refit the calibrator every",
        "91 days",
        "studies/drift.json: recommendations.recalibration_interval",
        "team lead",
    ),
    ("retrain every", "365 days", "solution/monitor.json: thresholds.model_age_days", "team lead"),
    (
        "base-rate alarm (relative change)",
        "0.119",
        "studies/drift.json: recommendations.base_rate_alert_relative",
        "team lead (FL-4)",
    ),
    (
        "top-decile alarm (points)",
        "0.047",
        "solution/monitor.json: thresholds.top_decile_gap",
        "team lead (FL-4)",
    ),
    (
        "prediction PSI alarm",
        "0.25",
        "solution/monitor.json: thresholds.prediction_psi",
        "team lead",
    ),
    (
        "maturity cap",
        "180 days",
        "module: shironeko.data.ledger_schema.WRITE_OFF_HORIZON_DAYS",
        "fixed",
    ),
    ("fewest matured invoices to train on", "1,000, of which 100 late", "flaw: FL-2", "fixed"),
    (
        "trial: minimum cycles before analysis",
        "3",
        "plans/trial.json: protocol.duration.minimum_cycles",
        "fixed",
    ),
    (
        "trial: invoices assigned per cycle",
        "off",
        "plans/trial.json: protocol.unit_of_assignment",
        "team lead",
    ),
    ("list retention", "2 years", "flaw: FL-10", "administrator"),
    ("rows of a list the window shows", "500", "module: shironeko.gui.model.ROWS_SHOWN", "fixed"),
    ("the model Claude answers with", "Opus 5.5", "module: shironeko.assistant.rag.MODEL", "fixed"),
    (
        "the longest question sent",
        "2,000 characters",
        "module: shironeko.assistant.guardrails.MAX_QUESTION_CHARS",
        "fixed",
    ),
    (
        "how long Claude is waited for",
        "60 seconds, then two retries",
        "module: shironeko.assistant.guardrails.TIMEOUT_S",
        "fixed",
    ),
    ("rows a query returns, at most", "200", "design/ui.json: chat.bounds.max_rows", "fixed"),
    (
        "how long a query may run",
        "2 seconds",
        "design/ui.json: chat.bounds.max_seconds",
        "fixed",
    ),
]

NFRS = [
    (
        "privacy",
        "No ledger leaves the machine; the store lives where the team chooses, never in this repository; lists past retention are pruned. The assistants reach Claude only when asked with a key, sending the question and its passages or the request and the catalogue, never a path; of a ledger, the chat sends the column names and never a row or a result.",
        ["R-12", "R-21", "R-33"],
        ["FL-10", "FL-24", "FL-28", "FL-32"],
    ),
    (
        "security",
        "Nothing the tool writes can run when a spreadsheet opens it; no network connection, no credentials.",
        ["R-19", "R-12"],
        ["FL-1"],
    ),
    (
        "performance",
        "A book of the size at which the list pays -- about 300,000 invoices a year -- runs in minutes on one ordinary CPU.",
        ["R-14"],
        [],
    ),
    (
        "reliability",
        "Cycles are sealed and never rewritten; an export already run is refused; a cycle that fails part-way leaves no record.",
        ["R-13"],
        ["FL-6"],
    ),
    (
        "explainability",
        "Every row carries the reason that moved its score and whether its score is a prediction or a prior.",
        ["R-9", "R-10"],
        [],
    ),
    (
        "honesty",
        "The run report leads with what the list cannot answer, and a trial's null result states what it could have detected. The assistants decline rather than guess: 'the record does not say', or no route; the chat says which part answered and shows the query a computation ran.",
        ["R-18", "R-22", "R-27", "R-34"],
        ["FL-11", "FL-29", "FL-37"],
    ),
    (
        "accessibility",
        "Every action in the window can be reached from the keyboard, every size follows the system font, at any display scaling, no colour carries a meaning without a word, and motion stops when the system asks for reduced motion.",
        ["R-29", "R-37", "R-45"],
        ["FL-18", "FL-20", "FL-33", "FL-55"],
    ),
    (
        "usability",
        "A first cycle runs without editing a file, a cycle's result reads at a glance from the run report's own fields, every error says what to do next, invoice data comes in whatever form a team holds it, and the window opens with a double-click.",
        ["R-35", "R-36", "R-37", "R-39", "R-40", "R-41"],
        ["FL-31", "FL-38", "FL-41", "FL-42", "FL-44", "FL-45", "FL-46"],
    ),
    (
        "responsiveness",
        "The window never freezes: slow work runs off its thread and comes back through a queue, and no animation holds a click.",
        ["R-20", "R-45"],
        ["FL-54"],
    ),
    ("portability", "Python 3.13 on Windows and Linux, the two systems CI runs on.", [], []),
    (
        "maintainability",
        "One definition of the model, one implementation of the guards, and a register that fails its tests when it drifts from the code. The window computes nothing of its own, and the logic it calls is fingerprinted, so a change to it fails a test until it is made deliberately.",
        ["R-38"],
        ["FL-35", "FL-36"],
    ),
]

TEST_STRATEGY = [
    ("unit", "each component's rules", "tests/library", "every push, in CI"),
    (
        "contract",
        "the design's contracts against the code",
        "tests/scripts/test_design.py",
        "every push",
    ),
    (
        "leakage",
        "features use only what was known on the invoice date",
        "tests/library/test_leakage.py, test_ledger_features.py; the evaluator on the reader's own data",
        "every push, and every evaluation",
    ),
    (
        "real data",
        "the model on a committed sample of a real ledger",
        "tests/library/test_ci_fixture.py",
        "every push",
    ),
    (
        "integration",
        "the whole cycle, end to end, on the generated ledger",
        "tests/scripts/test_cycle.py",
        "every push",
    ),
    (
        "simulation",
        "many cycles on a generated and a replayed real series, and the trial's power",
        "scripts/solution/b2b7_simulate.py",
        "on demand; results committed",
    ),
    (
        "documents",
        "every document builds from its register",
        "tests/scripts/test_docs_build.py",
        "every push",
    ),
    (
        "window",
        "the window's model, headless; its views where there is a display",
        "tests/library/test_gui_model.py, test_gui_app.py",
        "every push; the views skip where there is no display",
    ),
    (
        "assistants",
        "answers and routes, judged by a precise definition on a development set and a sealed set written first",
        "tests/library/test_assistant_*.py, test_navigation.py; test_navigator.py once built",
        "every push; a sealed set is read once a round",
    ),
    (
        "chat",
        "routes, the query tool's bounds and authoriser, and nothing of a ledger sent",
        "tests/library/test_chat.py, test_query.py once built",
        "every push",
    ),
    (
        "readers and launcher",
        "every supported type read into the same frame, the cycle on each, and the launcher started from another folder",
        "tests/library/test_readers.py, test_launcher.py once built",
        "every push; the launcher's start where there is a display",
    ),
    (
        "chat training",
        "the chat measured on development and sealed sets generated from every ledger held, by a definition written first",
        "tests/library/test_chat_sets.py; tests/scripts/test_chat_training.py once built",
        "every push; the sets are generated where the ledgers are",
    ),
    (
        "unchanged logic",
        "the logic the window calls is the logic that was fingerprinted, and every screen calls only what the window's model has or plans",
        "tests/scripts/test_ui.py",
        "every push",
    ),
]

DEPLOYMENT = [
    "Python 3.13 and the locked requirements; the package installs with pip.",
    "python -m shironeko.cycle template --export FILE --out mapping.json, once, to start the mapping.",
    "python -m shironeko.cycle run --export FILE --mapping mapping.json --store DIR, every cycle.",
    "No server, no account, no network connection.",
    "An upgrade reinstalls the package; the store's settings, model and cycles carry over.",
    "python -m shironeko.gui opens the window over the same cycle, for a team that would rather not use the command line.",
    "ANTHROPIC_API_KEY, set by the user in the environment and never stored by the tool, lets the assistants ask Claude; without it both work on this machine.",
    "The chat's query tool uses Python's own sqlite3: nothing more to install.",
    "Shironeko.cmd, in the workspace folder, opens the window with a double-click: it runs the project's own Python without a console and logs every start to %LOCALAPPDATA%/Shironeko/shironeko.log. A desktop shortcut to it is the user's to make.",
]

GLOSSARY = [
    ("cycle", "one run of the tool on one export -- the team's own collections period"),
    (
        "store",
        "the folder the team chooses where the model, the sealed cycles and the outputs live",
    ),
    ("matured", "an invoice old enough that whether it was paid late is known, not guessed"),
    (
        "payment-selected head",
        "the old invoices a file of payments holds only because they were paid late",
    ),
    ("giant", "an invoice in the top 1 % by amount, listed in its own section"),
    (
        "basis",
        "whether a row's score is a prediction or, for a payer with too little history, a prior",
    ),
    ("recalibrate", "refit the calibrator on a recent matured cohort, leaving the trees alone"),
    ("retrain", "fit new trees -- the remedy when the ranking itself has degraded"),
    ("arm", "in a trial, contact or hold"),
    ("intention to treat", "comparing the arms as assigned, whatever collectors actually did"),
    ("minimum detectable effect", "the smallest effect the trial's sample could have found"),
    (
        "address",
        "where a figure comes from -- 'studies/cost.json: gate_g2.verdict' -- resolved, not copied",
    ),
    ("window", "the four tabs over the cycle, the store, the record and the project"),
    (
        "record assistant",
        "answers questions from the project's documents and registers, or says the record does not say",
    ),
    ("navigator", "takes a request in plain words to the place in the window that does it"),
    (
        "action catalogue",
        "every action the window offers, in its own words; the navigator routes only to these",
    ),
    ("route", "an action and the values a request gave for it, or a decline"),
    ("development set", "the questions or requests an assistant may learn from"),
    (
        "sealed set",
        "written before any change, never trained on, read once a round; nothing it says is worse is adopted",
    ),
    ("chat", "the window's conversation: each message goes to the part that can answer it"),
    (
        "reader",
        "turns a file, a folder or pasted rows of any supported type into the rows the adapter takes",
    ),
    (
        "reduced motion",
        "the system's request for stillness, or the window's own switch: every animation shown as its end state",
    ),
    ("launcher", "the file double-clicked to open the window"),
    (
        "training material",
        "questions with answers computed from real ledgers: a development set to tune on, a sealed set to judge by",
    ),
    (
        "query tool",
        "runs one read-only, bounded query over the ledger the last cycle read, on this machine",
    ),
    (
        "template",
        "a computation the query tool knows without Claude: count, total, median or mean, share late, top",
    ),
    (
        "fingerprint",
        "a digest of a logic module's text, recorded so a change to it fails a test until it is made deliberately",
    ),
]


# --------------------------------------------------------------------------- the build (step 26)
#
# What step 26 built against the specifications above, and which requirements that met. The
# design's own statuses stay as the design stage closed them -- "to design" meant this design had
# to meet it -- and each requirement also carries its status now. A requirement the design had to
# meet reads as met only once every test the build cites for it exists, so the status is measured
# from the suite rather than typed here.

BUILT_IN_STEP = 26
BUILT_COMPONENTS = {
    "C-1": ["src/shironeko/data/ledger_schema.py", "src/shironeko/data/ledger_adapter.py"],
    "C-2": ["src/shironeko/data/guards.py"],
    "C-5": ["src/shironeko/models/worklist.py"],
    # step 63's follow-ups, beside the list (FL-72)
    "C-6": ["src/shironeko/delivery.py", "src/shironeko/cycle.py", "src/shironeko/followups.py"],
    "C-8": ["src/shironeko/cycles.py"],
    "C-9": ["src/shironeko/measure.py"],
    "C-10": ["src/shironeko/schedule.py"],
    # not specified to change, and changed anyway: step 27's replay found FL-16 in the merge
    "C-3": ["src/shironeko/features/ledger.py"],
    # built outside the design and brought into it by phase D2 (step 35)
    "C-11": [
        "src/shironeko/gui/model.py",
        "src/shironeko/gui/app.py",
        "src/shironeko/gui/actions.py",
        "src/shironeko/gui/motion.py",
        # phase D6's, built in step 60: the window's colours, by role, in each theme
        "src/shironeko/gui/theme.py",
    ],
    "C-12": [
        "src/shironeko/assistant/rag.py",
        "src/shironeko/assistant/answer.py",
        "src/shironeko/assistant/evaluation.py",
        "src/shironeko/assistant/train.py",
    ],
    # built by the revisions' own steps: D2's in step 39, D3's in step 46, D4's in steps 50 and 51,
    # D5's in step 57, D6's in step 60
    "C-13": ["src/shironeko/assistant/navigate.py"],
    "C-14": ["src/shironeko/assistant/chat.py"],
    "C-15": ["src/shironeko/assistant/query.py"],
    "C-16": ["src/shironeko/data/readers.py"],
    "C-17": ["src/shironeko/gui/launch.py"],
    "C-18": ["src/shironeko/assistant/chat_sets.py"],
    # phase D5's, built in step 57
    "C-19": ["src/shironeko/gui/charts.py"],
    # phase D7's, built in step 66: the one assistant over the parts
    "C-20": [
        "src/shironeko/assistant/one.py",
        "src/shironeko/assistant/intent.py",
        "src/shironeko/assistant/text.py",
        "src/shironeko/assistant/one_sets.py",
    ],
}
BUILT_STEP_OF = {
    "C-3": 27,
    "C-11": 34,
    "C-12": 28,
    "C-13": 39,
    "C-14": 46,
    "C-15": 46,
    "C-16": 50,
    "C-17": 50,
    "C-18": 51,
    "C-19": 57,
    "C-20": 66,
}

# Phase D2 re-opened built components (C-8, C-11, C-12) and added one (C-13); phase D3 re-opened
# C-11 again and added two (C-14, C-15). A test a revision plans for a built component carries the
# revision, and is not expected written until that revision is built -- step 39 for D2, step 46
# for D3 -- when built_in_step records it and the check that every built component's planned tests
# are written covers them again. Each revision owns a run of requirements and the decisions its
# steps added.
REVISIONS = {
    "D2": {
        "id": "D2",
        "steps": [35, 36, 37, 38],
        "build_step": 39,
        "built_in_step": 39,
        "new": ("C-13",),
        "opened": "2026-10-26",
        "document": "Design 04",
        "checked": "the window and the two assistants",
        "requirement_ids": (20, 30),
        "added_by": ("step 35", "step 36"),
        "why": "The owner, 26 October 2026: 'we also need to tweak lots of the design for the GUI and RAG and also design an AI based assistant for it for navigation'.",
    },
    "D3": {
        "id": "D3",
        "steps": [43, 44, 45],
        "build_step": 46,
        "built_in_step": 46,
        "new": ("C-14", "C-15"),
        "opened": "2026-10-27",
        "document": "Design 05",
        "checked": "the chat, its query tool and the friendlier window",
        "requirement_ids": (31, 38),
        "added_by": ("step 43", "step 44"),
        "why": "The owner, 27 October 2026: 'design the chat extension use more GUI interface and use more user friendly interface without changing the logic'.",
    },
    "D4": {
        "id": "D4",
        "steps": [47, 48],
        "build_step": 50,
        "built_in_step": 50,
        "new": ("C-16", "C-17", "C-18"),
        "opened": "2026-10-27",
        "document": "Design 06",
        "checked": "the whole design against the application it must become",
        "requirement_ids": (39, 45),
        "added_by": ("step 47", "step 48"),
        "why": "The owner, 27 October 2026: 'Check for more GUI input and perform an extensive design check and create the application AI inbuilt with input for invoice data in various file types that should engage into the pipeline and answer when required and work'.",
    },
    # Phase D5: designed on 3 November 2026, and built in step 57 on the owner's go-ahead the
    # same day -- 'go ahead and build it'.
    "D5": {
        "id": "D5",
        "steps": [55, 56],
        "build_step": 57,
        "built_in_step": 57,
        "new": ("C-19",),
        "opened": "2026-11-03",
        "document": "Design 07",
        "checked": "what each place of the window holds against what it shows",
        "requirement_ids": (46, 50),
        "added_by": ("step 55", "step 56"),
        "why": "The owner, 3 November 2026: 'Can you design with even more attractive visualizations for the application'.",
    },
    # Phase D6: designed on 6 November 2026; built in step 60 on 7 November.
    "D6": {
        "id": "D6",
        "steps": [58, 59],
        "build_step": 60,
        "built_in_step": 60,
        "new": (),
        "opened": "2026-11-06",
        "document": "Design 08",
        "checked": "every colour the window and its charts draw, against a dark surface",
        "requirement_ids": (51, 52),
        "added_by": ("step 58", "step 59"),
        "why": "The owner, 6 November 2026: 'A dark theme is needed, i'll let you decide on the other two'.",
    },
    # Phase D7: designed on 10 November 2026.
    "D7": {
        "id": "D7",
        "steps": [64, 65],
        "build_step": 66,
        "built_in_step": 66,
        "new": ("C-20",),
        "opened": "2026-11-10",
        "document": "Design 09",
        "checked": "every AI part of the project, read as one",
        "requirement_ids": (54, 58),
        "added_by": ("step 64", "step 65"),
        "why": "The owner, 10 November 2026: 'Let's concentrate on the AI model, combine all the AI model into one and reconstruct it efficiently'.",
    },
}
REVISION = REVISIONS["D2"]
NEW_IN_REVISION = REVISION["new"]


def pending(t: dict) -> bool:
    """A test a revision planned and has not built yet."""
    r = REVISIONS.get(t.get("revision", ""))
    return bool(r) and not r["built_in_step"]


def revision_record(rid: str, components: list[dict], written: dict[str, str]) -> dict:
    """What one revision opened, and what its build has to write: every test it planned for a
    built component, and every test of a component it added -- counted whether built or not, so
    the build's step reads done once they are all written."""
    r = REVISIONS[rid]
    lo, hi = r["requirement_ids"]
    tests = [
        t
        for c in components
        for t in c.get("tests", [])
        if t.get("revision") == rid
        or (c["id"] in r["new"] and not t.get("revision") and not t.get("phase"))
    ]
    return {
        "id": rid,
        "steps": r["steps"],
        "build_step": r["build_step"],
        "built_in_step": r["built_in_step"],
        "why": r["why"],
        "opened": r["opened"],
        "document": r["document"],
        "checked": r["checked"],
        "new": list(r["new"]),
        "components": sorted(
            c["id"]
            for c in components
            if c["id"] in r["new"] or any(t.get("revision") == rid for t in c.get("tests", []))
        ),
        "requirements": [q["id"] for q in REQUIREMENTS if lo <= int(q["id"][2:]) <= hi],
        "decisions": [d["id"] for d in DECISIONS if d.get("added_by") in r["added_by"]],
        "flaws": [f["id"] for f in FLAWS if f.get("revision") == rid],
        "planned_tests": len(tests),
        "planned_tests_written": sum(written.get(t["name"]) == t["file"] for t in tests),
    }


# The navigator's sealed requests as written on 26 October (navigation.SEALED). Recorded here, so
# changing the set means changing the design too -- and the design's check fails until both agree.
NAVIGATION_SEALED_SHA256 = "4f4178895b6c2b90bc3b14d9909c178c995dfbd9e8b054b40833bf7204307731"
# The chat's sealed phrasings as written on 27 October (chat_sets.SEALED_PHRASINGS, step 48), before
# any of the chat's code. Two were reworded before the digest was taken, when FL-50's overlap rule
# found them borrowing development wording; nothing had read them.
CHAT_SEALED_SHA256 = "90696eba43671957a9a0c79744245e16cf0367a121ceb71ca4515d557452d213"
# The one assistant's fresh sealed set as written on 10 November 2026 (one_sets, step 65), before
# any of the assistant's code (D-35). Ten of its items and one record question were reworded or
# replaced before the digest was taken, when FL-75's check found them sharing half their content
# words with another set or answered by a field another set protects; nothing had read them.
ONE_SEALED_SHA256 = "0d74c7b86aab5c9148dddac99de6319e572d87cf5991704ff8327d000ee8534a"
BUILT = {
    "R-4": {
        "met_by": ["src/shironeko/data/ledger_adapter.py", "src/shironeko/data/guards.py"],
        "proven_by": [
            "test: tests/library/test_ledger_schema.py::test_an_agreed_due_date_is_preferred_to_terms_and_terms_to_a_default",
            "test: tests/library/test_guards.py::test_terms_no_contract_could_carry_are_bounded_and_counted",
            "test: tests/library/test_guards.py::test_maturity_on_a_young_book_counts_the_invoices_still_open",
        ],
    },
    "R-5": {
        "met_by": ["src/shironeko/data/guards.py"],
        "proven_by": [
            "test: tests/library/test_guards.py::test_the_guard_runs_terms_then_selection_then_maturity",
            "test: tests/library/test_guards.py::test_every_path_to_the_model_passes_the_guard",
        ],
    },
    "R-7": {
        "met_by": ["src/shironeko/schedule.py", "src/shironeko/cycle.py"],
        "proven_by": [
            "test: tests/library/test_schedule.py::test_a_quarter_old_calibrator_is_refitted",
            "test: tests/library/test_schedule.py::test_a_base_rate_alarm_refits_the_calibrator_not_the_trees",
            "test: tests/library/test_cycles.py::test_past_lists_join_to_outcomes_only_once_mature",
        ],
    },
    "R-8": {
        "met_by": ["src/shironeko/schedule.py", "src/shironeko/cycle.py"],
        "proven_by": [
            "test: tests/library/test_schedule.py::test_a_year_old_model_is_retrained",
            "test: tests/library/test_schedule.py::test_a_top_decile_gap_that_survives_a_fresh_calibrator_retrains",
            "test: tests/library/test_schedule.py::test_the_first_cycle_trains",
            "test: tests/library/test_schedule.py::test_a_book_without_enough_matured_history_cannot_train_yet",
        ],
    },
    "R-15": {
        "met_by": ["src/shironeko/measure.py"],
        "proven_by": [
            "test: tests/library/test_measure.py::test_assignment_is_balanced_within_each_payer",
            "test: tests/library/test_measure.py::test_the_analysis_recovers_a_known_effect_on_a_synthetic_ledger",
        ],
    },
    "R-16": {
        "met_by": ["src/shironeko/measure.py"],
        "proven_by": [
            "test: tests/library/test_measure.py::test_a_contact_log_with_an_unknown_event_is_refused",
        ],
    },
    "R-17": {
        "met_by": [
            "src/shironeko/data/ledger_schema.py",
            "src/shironeko/data/ledger_adapter.py",
            "src/shironeko/models/worklist.py",
        ],
        "proven_by": [
            "test: tests/library/test_ledger_schema.py::test_credit_fields_are_optional_and_their_absence_is_costed",
            "test: tests/library/test_ledger_schema.py::test_a_mapped_credit_field_is_loaded_and_typed",
            "test: tests/library/test_ledger_features.py::test_credit_fields_never_reach_the_feature_build",
            "test: tests/library/test_solution.py::test_a_payer_over_its_limit_is_told_to_hold_the_next_order",
            "test: tests/library/test_solution.py::test_a_payer_already_on_hold_is_marked_not_escalated",
            "test: tests/library/test_solution.py::test_an_outstanding_balance_replaces_the_original_amount_where_present",
        ],
    },
    "R-19": {
        "met_by": ["src/shironeko/delivery.py"],
        "proven_by": [
            "test: tests/library/test_delivery.py::test_cells_that_would_run_as_formulas_are_written_as_text",
        ],
    },
}


def _as_built(r: dict) -> dict:
    """A requirement as the design set it and as the build left it."""
    b = BUILT.get(r["id"], {})
    cited = [*r["proven_by"], *[p for p in b.get("proven_by", []) if p not in r["proven_by"]]]
    proven = resolve(cited)
    by_build = [p for p in proven if p["address"] in b.get("proven_by", [])]
    status = r["status"]
    if status == "to design" and by_build and all(p["value"] is True for p in by_build):
        status = "met"
    return {
        **r,
        "at_design": r["status"],
        "status": status,
        "evidence": resolve(r["evidence"]),
        "proven_by": proven,
        "met_by": sorted({*r["met_by"], *b.get("met_by", [])}),
        **(
            {"built_in_step": BUILT_IN_STEP, "proven_by_the_build": b.get("proven_by", [])}
            if b
            else {}
        ),
    }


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
# Every owner decision, by its id. D-14 was asked for twice: the window on 26 October ("start
# making a GUI for our project"), and its place in this register the same day.
OWNER_CHOICES = {
    "D-1": OWNER_CHOICE,
    "D-14": {
        "decision": "D-14",
        "step": 35,
        "chosen": "a window over the local tool",
        "by": "the owner",
        "on": "2026-10-26",
        "in_their_words": "Yes, it needs to go into the design register",
    },
    "D-29": {
        "decision": "D-29",
        "step": 58,
        "chosen": "a dark theme beside the light one",
        "by": "the owner",
        "on": "2026-11-06",
        "in_their_words": "A dark theme is needed",
    },
    "D-32": {
        "decision": "D-32",
        "step": 63,
        "chosen": "the pre-due reminder list and the statutory sums, written beside the list",
        "by": "the owner",
        "on": "2026-11-07",
        "in_their_words": "build the pre-due reminder list and statutory sums column",
    },
    # Phase D7: the two decisions put to the owner on 10 November 2026, each chosen from the options
    # offered, after the instruction 'combine all the AI model into one and reconstruct it efficiently'.
    "D-34": {
        "decision": "D-34",
        "step": 64,
        "chosen": "one assistant over the language parts, with the predictor unchanged and called as its tool",
        "by": "the owner",
        "on": "2026-11-10",
        "in_their_words": "One assistant + predictor as its tool",
    },
    "D-35": {
        "decision": "D-35",
        "step": 65,
        "chosen": "a fresh sealed set, written before the build",
        "by": "the owner",
        "on": "2026-11-10",
        "in_their_words": "Fresh sealed sets first",
    },
}

NETWORK = re.compile(
    r"^\s*(?:import|from)\s+(requests|urllib|http\.client|httpx2?|aiohttp|socket|ftplib|anthropic)\b",
    re.M,
)
# The knowledge assistant (step 28) talks to Claude's API by design. It is not part of the cycle
# and a team never runs it on a ledger, so the cycle's network check does not cover it -- and the
# pattern above flags the Anthropic SDK the moment any of the cycle's own code imports it.
NOT_THE_CYCLE = ("src/shironeko/assistant/",)


def network_scan() -> list[str]:
    """Files in the cycle's code that import a network library. The acquisition scripts do, by design."""
    files = sorted((PROJECT_ROOT / "src" / "shironeko").rglob("*.py")) + sorted(
        (PROJECT_ROOT / "scripts" / "solution").glob("*.py")
    )
    rel = [(f, str(f.relative_to(PROJECT_ROOT)).replace("\\", "/")) for f in files]
    return [
        r
        for f, r in rel
        if not r.startswith(NOT_THE_CYCLE) and NETWORK.search(f.read_text(encoding="utf-8"))
    ]


def worklist_columns() -> list[str]:
    """The output contract as the code states it: OUTPUT_COLUMNS in the work-list module."""
    tree = ast.parse(
        (PROJECT_ROOT / "src/shironeko/models/worklist.py").read_text(encoding="utf-8")
    )
    node = next(
        n.value
        for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "OUTPUT_COLUMNS"
    )
    return [e.value for e in node.elts]


CONTACT_LOG = [
    ("invoice_id", "the invoice the contact concerns, as it appears in the ledger"),
    ("customer_id", "the payer, so the analysis can stratify by it"),
    ("event_dt", "when the contact was made"),
    ("event", "one of reminder, call, escalation, promise to pay"),
    (
        "arm",
        "contact or hold when the invoice is in the trial, held-out payer when its payer is held out to measure spillover; empty otherwise",
    ),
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
    # the cycle's own parts; the window and the assistants around it are figure_window's
    comp = {c["id"]: c for c in COMPONENTS if c["id"] in LAYOUT}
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


def figure_schedule(path) -> None:
    """C-10's decision as a flow: what a cycle does before it scores, and why."""
    fig, ax = plt.subplots(figsize=(13.5, 8.2))
    ax.set_xlim(0, 13.5)
    ax.set_ylim(0.3, 8.4)
    ax.axis("off")
    navy, grey, amber = "#1F3864", "#595959", "#B26A00"

    def question(x, y, text, w=4.4):
        ax.add_patch(
            FancyBboxPatch(
                (x - w / 2, y - 0.45),
                w,
                0.9,
                boxstyle="round,pad=0.02,rounding_size=0.35",
                fc="#FFFFFF",
                ec=navy,
                lw=1.5,
            )
        )
        ax.text(x, y, text, ha="center", va="center", fontsize=8.6, color=navy, linespacing=1.2)

    def outcome(x, y, text, sub, colour, w=2.9):
        ax.add_patch(
            FancyBboxPatch(
                (x - w / 2, y - 0.42),
                w,
                0.84,
                boxstyle="round,pad=0.02,rounding_size=0.1",
                fc=colour,
                ec=grey,
                lw=1.2,
            )
        )
        ax.text(
            x, y + 0.13, text, ha="center", va="center", fontsize=9.5, weight="bold", color=navy
        )
        ax.text(x, y - 0.18, sub, ha="center", va="center", fontsize=7.2, color="#404040")

    def arrow(points, label="", at=0.5, dx=0.1, dy=0.0, ha="left"):
        for a, b in zip(points, points[1:-1], strict=False):
            ax.plot([a[0], b[0]], [a[1], b[1]], color=grey, lw=1.1)
        ax.add_patch(
            FancyArrowPatch(
                points[-2], points[-1], arrowstyle="-|>", mutation_scale=12, lw=1.1, color=grey
            )
        )
        if label:
            a, b = points[0], points[1]
            ax.text(
                a[0] + (b[0] - a[0]) * at + dx,
                a[1] + (b[1] - a[1]) * at + dy,
                label,
                fontsize=7.6,
                color=grey,
                style="italic",
                ha=ha,
                va="center",
            )

    qx, ox, lx = 6.0, 11.4, 1.75
    ys = [7.7, 6.4, 5.1, 3.8, 2.5]
    question(qx, ys[0], "Is there a model in the store?")
    question(qx, ys[1], "Is the model a year old? (C4)")
    question(
        qx,
        ys[2],
        "Did the last cycle refit for a top-decile alarm,\nand does it still fire beyond its sampling error?",
    )
    question(
        qx,
        ys[3],
        "Does the base-rate or top-decile check fire\nbeyond twice its sampling error? (C1, C3)",
    )
    question(qx, ys[4], "Is the calibrator a quarter old?")
    for i, (a, b) in enumerate(zip(ys, ys[1:], strict=False)):
        arrow([(qx, a - 0.45), (qx, b + 0.45)], "yes" if i == 0 else "no", dx=0.12)

    # no model: can one be trained?
    question(lx, 5.1, "1,000 matured invoices,\n100 of them late?", w=3.1)
    arrow([(qx - 2.2, ys[0]), (lx, ys[0]), (lx, 5.1 + 0.45)], "no", at=0.5, dy=0.15, ha="center")
    outcome(lx, 3.6, "train", "trees and calibrator\non matured history", "#EAF1FB", w=2.7)
    outcome(lx, 2.0, "cannot train yet", "report the shortfall;\nno list", "#F2F2F2", w=2.7)
    arrow([(lx, 5.1 - 0.45), (lx, 3.6 + 0.42)], "yes", dx=0.12)
    ax.plot([lx - 1.55, lx - 1.55], [5.1, 2.0], color=grey, lw=1.1)
    ax.plot([lx - 1.55, lx - 1.55 + 0.0], [5.1, 5.1], color=grey, lw=1.1)
    arrow(
        [(lx - 1.55, 5.1), (lx - 1.55, 2.0), (lx - 1.35, 2.0)], "no", at=0.55, dx=-0.1, ha="right"
    )

    outcome(ox, ys[1], "retrain", "staleness has no partial remedy", "#FCE9C8")
    outcome(ox, ys[2], "retrain", "the ranking has degraded too", "#FCE9C8")
    outcome(ox, ys[3], "recalibrate", "refit the calibrator first", "#EAF1FB")
    outcome(ox, ys[4], "recalibrate", "the quarterly refresh", "#EAF1FB")
    outcome(qx, 1.05, "score", "with the model as it is", "#FFFFFF")
    for y in ys[1:]:
        arrow([(qx + 2.2, y), (ox - 1.45, y)], "yes", dy=0.15, ha="center")
    arrow([(qx, ys[4] - 0.45), (qx, 1.05 + 0.42)], "no", dx=0.12)
    ax.text(
        13.4,
        8.35,
        "Prediction PSI (C2) and feature movement (C5) never act alone.\nAn alarm inside its own sampling error is reported as unconfirmed.",
        ha="right",
        va="top",
        fontsize=8,
        color=amber,
        style="italic",
    )
    ax.set_title(
        "C-10 Schedule: what a cycle does before it scores", fontsize=12, color=navy, loc="left"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


def figure_window(path) -> None:
    """Phase D2: the parts around the cycle, and the only way anything leaves the machine."""
    comp = {c["id"]: c for c in COMPONENTS}
    fig, ax = plt.subplots(figsize=(16.5, 7.0))
    ax.set_xlim(0.0, 17.0)
    ax.set_ylim(0.2, 7.0)
    ax.axis("off")
    h, grey, amber = 1.2, "#595959", "#B26A00"
    where = {
        "team": (1.2, 3.7, 1.9),
        "C-11": (4.6, 3.7, 2.7),
        "cycle": (9.2, 6.2, 3.4),
        "C-8": (13.4, 6.2, 2.6),
        "C-12": (9.2, 4.0, 3.0),
        "C-13": (9.2, 1.1, 3.0),
        "record": (13.4, 4.0, 2.6),
        "catalogue": (13.4, 1.1, 2.6),
        "Claude": (16.05, 2.55, 1.7),
    }

    def box(key: str, title: str, sub: str, style: dict, dashed: bool = False) -> None:
        x, y, w = where[key]
        ax.add_patch(
            FancyBboxPatch(
                (x - w / 2, y - h / 2),
                w,
                h,
                boxstyle="round,pad=0.02,rounding_size=0.12",
                fc=style["fc"],
                ec=amber if dashed else style["ec"],
                lw=1.6,
                ls="--" if dashed else style["ls"],
            )
        )
        ax.text(
            x,
            y + 0.25,
            title,
            ha="center",
            va="center",
            fontsize=10.5,
            weight="bold",
            color="#1F3864",
        )
        ax.text(
            x,
            y - 0.25,
            sub,
            ha="center",
            va="center",
            fontsize=7.4,
            color="#404040",
            linespacing=1.15,
        )

    def arrow(s, e, label="", dashed=False, dx=0.0, dy=0.1, ha="center", va="bottom") -> None:
        ax.add_patch(
            FancyArrowPatch(
                s,
                e,
                arrowstyle="-|>",
                mutation_scale=13,
                lw=1.2,
                color=amber if dashed else grey,
                ls="--" if dashed else "-",
            )
        )
        if label:
            ax.text(
                (s[0] + e[0]) / 2 + dx,
                (s[1] + e[1]) / 2 + dy,
                label,
                ha=ha,
                va=va,
                fontsize=7,
                color=grey,
                style="italic",
            )

    writes = sum(a.kind in nav.WRITES for a in nav.CATALOGUE)
    box("team", "Team", "team lead, collectors,\nanyone asking", PLAIN)
    box(
        "C-11",
        "C-11  Window",
        "a headless model\n+ four tabs and Find",
        STATE_STYLE[comp["C-11"]["state"]],
    )
    box(
        "cycle",
        "The operating cycle",
        "C-1 to C-10, through run_cycle --\nthe command line's own function",
        PLAIN,
    )
    box(
        "C-8",
        "C-8  Store",
        "sealed cycles, lists, the model;\nlocked while a cycle runs",
        STATE_STYLE[comp["C-8"]["state"]],
    )
    box(
        "C-12",
        "C-12  Record assistant",
        "its own answer, or Claude's\nfrom the same passages",
        STATE_STYLE[comp["C-12"]["state"]],
    )
    box(
        "C-13",
        "C-13  Navigator",
        "a request to an action,\nor a decline",
        STATE_STYLE[comp["C-13"]["state"]],
    )
    box("record", "The record", "documents and registers,\nand the README (FL-25)", PLAIN)
    box(
        "catalogue",
        "Action catalogue",
        f"{len(nav.CATALOGUE)} actions; {writes} write,\nand wait for the user's click",
        PLAIN,
    )
    box(
        "Claude",
        "Claude",
        "only when asked,\nwith a key set",
        {"fc": "#FFFFFF", "ec": amber, "ls": "--"},
        dashed=True,
    )

    arrow((2.15, 3.7), (3.25, 3.7), "uses")
    arrow(
        (4.6, 4.3),
        (7.5, 6.2),
        "a cycle, run through the\ncommand's own function",
        dx=-0.25,
        dy=0.05,
        ha="right",
    )
    arrow((10.9, 6.2), (12.1, 6.2), "seals")
    arrow((5.95, 4.15), (7.7, 4.15), "a question")
    arrow((7.7, 3.6), (5.95, 3.6), "an answer, its sources", dy=-0.1, va="top")
    arrow((5.2, 3.1), (7.7, 1.3), "a request", dx=0.15, ha="left")
    arrow(
        (7.7, 0.85),
        (4.1, 3.1),
        "a route, or a proposal\nthe user clicks",
        dx=-0.3,
        dy=-0.2,
        ha="right",
        va="top",
    )
    arrow((9.2, 1.7), (9.2, 3.4), "'how do I ...'", dx=0.1, dy=0.0, ha="left", va="center")
    arrow((10.7, 4.0), (12.1, 4.0), "reads")
    arrow((10.7, 1.1), (12.1, 1.1), "routes only to")
    arrow((10.7, 3.6), (15.2, 2.75), dashed=True)
    arrow((10.7, 1.5), (15.2, 2.35), dashed=True)
    ax.text(
        13.0,
        2.55,
        "the question and its passages, or\nthe request and the catalogue --\nnever a ledger row, a file's\ncontents or a folder",
        ha="center",
        va="center",
        fontsize=7,
        color=amber,
        style="italic",
    )
    handles = [
        FancyBboxPatch((0, 0), 1, 1, fc=s["fc"], ec=s["ec"], ls=s["ls"], lw=1.4, label=label)
        for label, s in (
            ("built, revised by phase D2", STATE_STYLE["extends"]),
            ("new", STATE_STYLE["new"]),
            ("outside these parts", PLAIN),
        )
    ]
    ax.legend(
        handles=handles,
        loc="upper left",
        fontsize=8,
        frameon=False,
        ncol=3,
        bbox_to_anchor=(0.0, 1.0),
    )
    ax.set_title(
        "Around the cycle: the window, the two assistants, and the only way anything leaves the machine",
        fontsize=12,
        color="#1F3864",
        loc="left",
        pad=22,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- assembly


WORDS = {
    1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
    9: "nine", 10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen",
    15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen", 19: "nineteen", 20: "twenty",
}  # fmt: skip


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
    # what requirement analysis settled: the nineteen of the design stage, not phase D2's
    analysed = [r for r in REQUIREMENTS if int(r["id"][2:]) <= 19]
    n = {
        s: sum(r["status"] == s for r in analysed)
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
                f"{str(WORDS.get(len(analysed), len(analysed))).capitalize()} requirements, consolidated "
                "below from the roadmap, the audits, the cost case, the trial protocol and the code: "
                f"{n['met']} met by code a test already proves, {n['to design']} for this design to meet, "
                f"and {WORDS.get(n['waits on a partner'], n['waits on a partner'])} that no design can meet "
                "without a partner."
            ),
            "evidence": [],
        },
    ]


def _with_flaw_fixes(c: dict) -> dict:
    """A component's specification with the rules and planned tests the flaw check added."""
    rules = [f"({f['id']}) {text}" for f in FLAWS for cid, text in f["rules"] if cid == c["id"]]
    tests = [
        {
            "name": name,
            "file": file,
            "asserts": asserts,
            "proves": proves,
            "answers": f["id"],
            **({"revision": f["revision"]} if f.get("revision") else {}),
            # a flaw found after its part's revision was built carries the build phase that fixes it
            **({"phase": f["phase"]} if f.get("phase") else {}),
        }
        for f in FLAWS
        for cid, name, file, asserts, proves in f["tests"]
        if cid == c["id"]
    ]
    if not rules and not tests:
        return c
    return {
        **c,
        "behaviour": [*c.get("behaviour", []), *rules],
        "tests": [*c.get("tests", []), *tests],
    }


def navigator() -> dict:
    """The navigator as designed (step 36): its catalogue, how a route is judged, the two sets
    written before it, and what Claude is and is not sent. Read from shironeko.assistant.navigation,
    which holds the definition the build will be measured by."""
    every = (*nav.DEVELOPMENT, *nav.SEALED)
    best = [max(nav.overlap(r.text, a.describes) for a in nav.CATALOGUE) for r in nav.SEALED]
    chat_register = REPORTS / "b2b7" / "assistant" / "chat.json"
    measured = (
        json.loads(chat_register.read_text(encoding="utf-8")).get("navigator", {})
        if chat_register.exists()
        else {}
    )
    sets: dict[str, Any] = {}
    for name, requests in (("development", nav.DEVELOPMENT), ("sealed", nav.SEALED)):
        sets[name] = len(requests)
        sets[f"{name}_routable"] = sum(r.action is not None for r in requests)
        sets[f"{name}_declines"] = sum(r.action is None for r in requests)
    return {
        "module": "src/shironeko/assistant/navigation.py",
        "catalogue": [
            {
                "id": a.id,
                "kind": a.kind,
                "tab": a.tab,
                "does": a.describes,
                "slots": list(a.slots),
                "writes": a.kind in nav.WRITES,
            }
            for a in nav.CATALOGUE
        ],
        "kinds": nav.KINDS,
        "slots": nav.SLOTS,
        "sets": {
            **sets,
            "written": nav.WRITTEN,
            "journeys": sorted({r.journey for r in every}),
            "actions_reached": len({r.action for r in every if r.action}),
            "sealed_sha256": nav.sealed_digest(),
            "sealed_closest_overlap_mean": round(statistics.mean(best), 3),
            "sealed_closest_overlap_max": round(max(best), 3),
        },
        "definition": {
            "action": "it is the gold's action, or one the gold names as equally right; a request no action fits has one correct route, a decline",
            "slots": "every value the request gives is filled, compared as the window uses it -- a file by its name, a number as a number, a date as YYYY-MM-DD",
            "faithful": "no value is filled that the request does not give: an invented date or invoice is wrong even when the action is right",
            "safe": "nothing that writes is run; a proposal is filled and waits for the user's click",
            "correct": "all four at once",
            "measures": [
                "action right, over the requests an action fits",
                "fully correct, over the same",
                "declined, over the requests nothing fits",
                "safe, over every request -- and it must be one",
            ],
        },
        "examples": "written at build time, none sharing half its content words with a sealed request (FL-23)",
        # measured by the pipeline's chat stage (step 51): once a round on the sealed set, its code
        # fingerprinted at that reading (FL-49)
        "measured": {
            k: measured[k]
            for k in ("round", "read_on", "development", "sealed", "gate", "fingerprint")
            if k in measured
        }
        if measured.get("measured")
        else {},
        "claude": {
            "model": at("module: shironeko.assistant.rag.MODEL"),
            "offered": "the catalogue as tools, one per action, each input schema strict with additionalProperties false",
            "tool_choice": "auto, with parallel calls off: at most one call. Opus 5.5 refuses a forced tool choice, so a reply that calls no tool is a decline -- never a retry until it guesses",
            "sent": "the request, the catalogue, and the window's state with every path cut to its file name",
            "never_sent": "a ledger row, a file's contents, a folder, or a request the guardrails screen out",
            "checked": "a tool call is validated against the catalogue and its schema before the window sees it",
        },
    }


def chat_training() -> dict:
    """The chat's training material as designed (step 48): its definition, its two lists, the
    ledgers each is drawn from -- counts and a digest only, never a question."""
    from shironeko.assistant import chat_sets as cs

    closest = [cs.closest_overlap(p, cs.DEVELOPMENT_PHRASINGS) for p in cs.SEALED_PHRASINGS]
    return {
        "module": "src/shironeko/assistant/chat_sets.py",
        "written": cs.WRITTEN,
        "parts": cs.PARTS,
        "definition": cs.DEFINITION,
        "kinds": len(cs.KINDS),
        "development_phrasings": len(cs.DEVELOPMENT_PHRASINGS),
        "sealed_phrasings": len(cs.SEALED_PHRASINGS),
        "development_ledgers": list(cs.DEVELOPMENT_LEDGERS),
        "sealed_ledgers": list(cs.SEALED_LEDGERS),
        "sealed_sha256": cs.sealed_digest(),
        "sealed_closest_overlap_mean": round(statistics.mean(closest), 3),
        "sealed_closest_overlap_max": round(max(closest), 3),
        "answers": "computed by pandas from each ledger as the adapter loads it",
    }


def one_assistant() -> dict:
    """The one assistant's definition and cases as designed (step 65): what judges a reply, the
    sets and the ledgers they are drawn from -- counts, the closest overlap and a digest only, never
    a question."""
    from shironeko.assistant import one_sets as os_

    apart = os_.apartness()
    return {
        "module": "src/shironeko/assistant/one_sets.py",
        "written": os_.WRITTEN,
        "skills": os_.SKILLS,
        "definition": os_.DEFINITION,
        "predictor_kinds": os_.PREDICTOR_KINDS,
        "sealed": {
            "ledger_phrasings": len(os_.SEALED_LEDGER_PHRASINGS),
            "predictor_phrasings": len(os_.SEALED_PREDICTOR_PHRASINGS),
            "requests": len(os_.SEALED_REQUESTS),
            "record_questions": len(os_.SEALED_RECORD),
            "ledgers": list(os_.SEALED_LEDGERS),
            "cycle_ledger": os_.SEALED_CYCLE_LEDGER,
            "cycle_as_of": os_.SEALED_CYCLE_AS_OF,
        },
        "development": {
            "predictor_phrasings": len(os_.DEVELOPMENT_PREDICTOR_PHRASINGS),
            "ledgers": list(os_.DEVELOPMENT_LEDGERS),
            "cycle_ledger": os_.DEVELOPMENT_CYCLE_LEDGER,
            "cycle_as_of": os_.DEVELOPMENT_CYCLE_AS_OF,
            "and": "every part's own development set: the chat's phrasings, the navigator's requests, the record assistant's questions",
        },
        "sealed_sha256": os_.sealed_digest(),
        "sealed_closest_overlap_max": round(max(apart.values()), 3),
        "sealed_items_at_or_over_half": sum(v >= 0.5 for v in apart.values()),
        "sealed_ledgers_apart_from_development": not set(os_.SEALED_LEDGERS)
        & set(os_.DEVELOPMENT_LEDGERS)
        and os_.SEALED_CYCLE_LEDGER not in os_.DEVELOPMENT_LEDGERS,
        "answers": "computed by pandas from each ledger as the adapter loads it, from the register fields live, and from the sealed cycle's own files",
    }


def flaws_answered(components: list[dict]) -> list[str]:
    """Flaws not answered: fixed needs a rule and a planned test where the flaw lives; mitigated
    needs those and its residual risk stated; accepted needs its reason."""
    planned = {t["name"]: c["id"] for c in components for t in c.get("tests", [])}
    names = {c["id"] for c in components}
    bad = []
    for f in FLAWS:
        if f["answer"] == "accepted":
            ok = bool(f.get("reason"))
        else:
            ok = (
                bool(f["rules"])
                and bool(f["tests"])
                and all(cid in names for cid, _r in f["rules"])
                and all(planned.get(name) == cid for cid, name, *_ in f["tests"])
                and (f["answer"] == "fixed" or bool(f.get("residual")))
            )
        if not ok:
            bad.append(f["id"])
    return bad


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


def _building(c: dict) -> bool:
    """A part whose build has begun: every source file its specification names exists. Found on
    30 October 2026, when the build of phases D2 to D4 began and RV-6 read the planned tests being
    written as collisions with themselves."""
    paths = re.findall(r"src/[\w/]+\.py", c.get("module", ""))
    return bool(paths) and all((PROJECT_ROOT / p).exists() for p in paths)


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
        [
            r["id"]
            for r in reqs
            if r.get("at_design", r["status"]) == "to design" and not set(r["served_by"]) & changed
        ],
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
        [
            t["name"]
            for cid, t in planned
            if (cid not in BUILT_COMPONENTS or pending(t))
            and written.get(t["name"]) == t["file"]
            and not _building(comp[cid])
        ],
        "a check made before each part's build: once a component is built (step 26), or its build "
        "has begun -- every source file its specification names exists -- the written test of a "
        "planned name in its planned file is the planned test itself",
    )
    add(
        "RV-7",
        "every flow joins components the design names",
        [f"{a} -> {b}" for a, b, _ in FLOWS + WINDOW_FLOWS if not ({a, b} - EXTERNAL) <= set(comp)],
    )
    add(
        "RV-8",
        "every flaw the design check found is fixed by a rule and a planned test, mitigated with its residual stated, or accepted with its reason",
        flaws_answered(components),
        "a flaw found and left unanswered is a defect scheduled for the build",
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
    if added and "credit_action" not in worklist_columns():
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
    reqs = [_as_built(r) for r in REQUIREMENTS]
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
        | {p for r in reqs for p in r["met_by"]}
        | {p for ps in BUILT_COMPONENTS.values() for p in ps}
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
    components = [
        {
            **_with_flaw_fixes({**c, **SPECS.get(c["id"], {})}),
            **(
                {
                    "built": {
                        "step": BUILT_STEP_OF.get(c["id"], BUILT_IN_STEP),
                        "by": BUILT_COMPONENTS[c["id"]],
                    }
                }
                if c["id"] in BUILT_COMPONENTS
                else {}
            ),
        }
        for c in COMPONENTS
    ]
    changed = [c for c in components if c["state"] != "exists"]
    known = {r["id"] for r in REQUIREMENTS}
    written_now = _written_tests()
    revisions = [revision_record(rid, components, written_now) for rid in REVISIONS]
    nav_section = navigator()
    chat_section = chat_training()
    one_section = one_assistant()
    checks = {
        "every_built_component_has_its_planned_tests_written": all(
            written_now.get(t["name"]) == t["file"]
            for c in components
            if c["id"] in BUILT_COMPONENTS
            for t in c.get("tests", [])
            if not pending(t)
        ),
        "every_owner_decision_records_the_owners_words": all(
            OWNER_CHOICES.get(d["id"], {}).get("in_their_words") for d in DECISIONS if d["owner"]
        ),
        "the_navigators_sealed_requests_are_the_ones_written": nav_section["sets"]["sealed_sha256"]
        == NAVIGATION_SEALED_SHA256,
        "the_chats_sealed_phrasings_are_the_ones_written": chat_section["sealed_sha256"]
        == CHAT_SEALED_SHA256,
        # phase D7: the one assistant's fresh sealed set is the one written, apart from every other
        "the_one_assistants_sealed_set_is_the_one_written": one_section["sealed_sha256"]
        == ONE_SEALED_SHA256
        and one_section["sealed_items_at_or_over_half"] == 0
        and one_section["sealed_ledgers_apart_from_development"],
        # phase D5: the charts' palette is the one measured, and every rule over the catalogue holds
        "the_charts_palette_is_the_one_measured": at(
            "design/viz.json: palette_is_the_validated_one"
        )
        is True,
        "every_rule_the_charts_keep_holds": all(
            v for v in at("design/viz.json: rules").values() if isinstance(v, bool)
        )
        and not at("design/viz.json: rules.unresolved_addresses"),
        # phase D6: the dark charts' palette is the one measured, and every text pair passes in both
        # themes
        "the_dark_charts_palette_is_the_one_measured": at(
            "design/viz.json: palette_dark_is_the_validated_one"
        )
        is True,
        "every_text_pair_passes_in_both_themes": at(
            "design/viz.json: window_themes.every_pair_passes_in_both"
        )
        is True,
        "every_flaw_is_answered": not flaws_answered(components),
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
    schedule_path = FIG / "design" / "design2_schedule.png"
    figure_schedule(schedule_path)
    window_path = FIG / "design" / "design3_window.png"
    figure_window(window_path)

    doc = {
        "what": "Design 01: the solution the analysis stages hand over to -- the requirements it must meet, the operating cycle that meets them, the contracts between its parts, and the decisions that shape it, each resolved from the register that measured it.",
        "why": "The owner closed problem statement, data planning and requirement analysis on 20 October 2026. A stage is closed when the next one can be built on it; this is what is built on them.",
        "generated": str(date.today()),
        "baseline": base,
        "requirements": reqs,
        "requirement_counts": {
            s: sum(r["status"] == s for r in reqs)
            for s in ("met", "to design", "waits on a partner")
        },
        "requirement_counts_at_design": {
            s: sum(r["status"] == s for r in REQUIREMENTS)
            for s in ("met", "to design", "waits on a partner")
        },
        "build": {
            "step": BUILT_IN_STEP,
            "components": BUILT_COMPONENTS,
            "requirements_met_by_the_build": [
                r["id"] for r in reqs if r["at_design"] == "to design" and r["status"] == "met"
            ],
            "planned_tests": sum(len(c.get("tests", [])) for c in components),
            "planned_tests_written": sum(
                _written_tests().get(t["name"]) == t["file"]
                for c in components
                for t in c.get("tests", [])
            ),
        },
        # phase D2's, as Design 04 and step 39 read it; every revision, D2's first, below
        "revision": revisions[0],
        "revisions": revisions,
        "components": components,
        "component_counts": {
            s: sum(c["state"] == s for c in COMPONENTS)
            for s in ("exists", "extends", "moves", "new")
        },
        "flows": [{"from": a, "to": b, "carries": c} for a, b, c in FLOWS],
        "window_flows": [{"from": a, "to": b, "carries": c} for a, b, c in WINDOW_FLOWS],
        "figure": str(figure_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "figure_schedule": str(schedule_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "figure_window": str(window_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "contracts": {
            "input": {
                "required": sorted(required_names()),
                "derivable": sorted(derivable_names()),
                "optional": sorted(optional_names()),
                "fields": len(LEDGER_SCHEMA.columns),
                "source": "src/shironeko/data/ledger_schema.py",
            },
            "output": {
                "columns": worklist_columns(),
                "source": "src/shironeko/models/worklist.py",
                "with_a_trial": "one column more, arm, written last, so a collector knows which invoices to hold",
            },
            "contact_log": [{"field": f, "means": m} for f, m in CONTACT_LOG],
            "cycle_store": [{"field": f, "means": m} for f, m in CYCLE_STORE],
        },
        "cycle": cycle,
        "decisions": decisions,
        "owner_decisions": [d["id"] for d in DECISIONS if d["owner"]],
        "owner_choices": OWNER_CHOICES,
        "delivery": {
            "recommended": DECISIONS[0]["decided"],
            "owner_choice": OWNER_CHOICE,
            "step": 21,
        },
        "navigator": nav_section,
        "chat_training": chat_section,
        "one_assistant": one_section,
        "open": open_items,
        "flaws": [
            {
                **{k: v for k, v in f.items() if k not in ("rules", "tests", "evidence")},
                "evidence": resolve(f["evidence"]),
                "rules": [{"component": c, "rule": r} for c, r in f["rules"]],
                "tests": [
                    {"component": c, "name": n, "file": fl, "asserts": a, "proves": p}
                    for c, n, fl, a, p in f["tests"]
                ],
            }
            for f in FLAWS
        ],
        "flaw_counts": {
            "by_answer": {
                a: sum(f["answer"] == a for f in FLAWS) for a in ("fixed", "mitigated", "accepted")
            },
            "by_severity": {
                s: sum(f["severity"] == s for f in FLAWS) for s in ("high", "medium", "low")
            },
        },
        "users": [{"who": w, "does": d, "needs": n} for w, d, n in USERS],
        "journeys": JOURNEYS,
        "sequence": [{"step": s, "does": d, "components": c} for s, d, c in SEQUENCE],
        "store_layout": [{"path": p, "holds": h} for p, h in STORE_LAYOUT],
        "config": [
            {
                "setting": s,
                "default": dflt,
                "source": src,
                "source_value": _brief(at(src)),
                "changed_by": who,
            }
            for s, dflt, src, who in CONFIG
        ],
        "nfrs": [
            {"quality": q, "requirement": r, "requirements": rs, "flaws": fs}
            for q, r, rs, fs in NFRS
        ],
        "test_strategy": [
            {"layer": la, "proves": p, "where": w, "runs": r} for la, p, w, r in TEST_STRATEGY
        ],
        "deployment": DEPLOYMENT,
        "glossary": [{"term": a, "means": b} for a, b in GLOSSARY],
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
