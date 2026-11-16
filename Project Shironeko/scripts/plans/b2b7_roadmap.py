# ruff: noqa: E501
"""Assemble reports/b2b7/plans/roadmap.json: the change record, the confirmed next steps, and the
data audit that says what each step needs and whether it can be had.

The history and the inventory are read from git and from the repository, so the record cannot
drift from what was actually done. The headline numbers are read from the other report JSONs.
The step register, the data-requirement matrix and the candidate-source register are carried
here as versioned data, so the document renders them rather than restating them.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_roadmap.py"
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date

from shironeko.paths import PROJECT_ROOT, RAW_DATA, REPORTS
from shironeko.progress import step_status

OUT = REPORTS / "b2b7"
ROOT = PROJECT_ROOT.parent  # the git repository is the workspace, one level up

# ---------------------------------------------------------------- what each release delivered
# Keyed by commit subject prefix so the note follows the commit even if the hash changes.
RELEASE_NOTES = {
    "Initial workspace": {
        "built": "Python 3.13 environment in Dependencies/ (layered requirements, a 181-package lock, an installer and a verifier), the Project Shironeko skeleton, canonical paths, and the root test suite.",
        "proved": "The environment is reproducible on this machine and the layout is importable from anywhere.",
        "cost": "CPU-only stack, 1.94 GiB, 64,525 files.",
    },
    "B2B-7: feasibility": {
        "built": "Three datasets acquired and documented in a manifest; validated loaders with pandera schemas and cleaning ledgers; known-at-time history features with leakage tests; the feasibility, behaviour, hardening and document-building scripts; six documents; CI.",
        "proved": "Payer behaviour persists (0.86 UK). Invoices can be ranked before they fall due on real data. Twelve behavioural mechanisms tested; the structural ones hold and day-to-day gaming does not appear.",
        "cost": "10,574 lines across 35 files.",
    },
    "ci: install the full ML stack": {
        "built": "CI installs torch from the CPU index before the rest, so the environment tests mean the same thing in CI as locally.",
        "proved": "The first CI run failed for exactly this reason; the fix made it green.",
        "cost": "One file.",
    },
    "Version the report figures": {
        "built": "The report figures are versioned, so every document builds from a clean checkout.",
        "proved": "The second CI failure was document builds with no figures to embed.",
        "cost": "Eleven files.",
    },
    "Australian register": {
        "built": "The Australian Payment Times register (a fourth dataset, two report formats harmonised); the root README as a landing page; solution v0.1 end to end -- calibrated synthetic ledger, 23 known-at-time ledger features, a calibrated model with per-invoice reasons, and the ranked work list.",
        "proved": "The UK findings replicate in a second country and a second scheme (persistence 0.87). A work list can be built and evaluated end to end in about ten seconds.",
        "cost": "3,878 lines across 31 files.",
    },
    "Audit the feasibility verdict": {
        "built": "Audit 02: fourteen falsifiable claims, each run as an experiment; the calibration repairs (recalibrate and set_prior) with a drift stress test; the audit register and experimental-feature contract tests.",
        "proved": "The feasibility verdict survives on real data. One shipped defect found and fixed. Two roadmap items built, measured and removed.",
        "cost": "4,588 lines across 15 files.",
    },
}

# ---------------------------------------------------------------- corrections, newest first
CORRECTIONS = [
    {
        "what": "A third of the Oklahoma ledger shared one payee key",
        "detail": "Oklahoma withholds some payee names as 'Protected Information'. Keyed on the name as published, 267,115 invoices -- 31.3 % of the ledger and 33 % of its value -- formed a single pseudo-payee nineteen times larger than the next, and each of them inherited a payer history averaged over unrelated payees.",
        "found": "Auditing what further data the project needs (2 October 2026)",
        "effect": "The ranking result held (AUC 0.813 to 0.811), but three published figures were wrong: the share of scored invoices with a real payer history, the cost of an unseen payer, and the payee-concentration finding, where a third of the 'concentration' was one suppressed name. Audit 02's F-2 verdict flipped from confirmed to not confirmed.",
        "fix": "Each withheld payee gets its own key and carries no history; a contract test forbids any single key from holding more than 5 % of invoices.",
    },
    {
        "what": "The shipped calibration step made calibration worse under drift",
        "detail": "The isotonic calibrator was fitted on the tail of the training period, which carries the training base rate. When the real rate fell by a fifth, the calibrator pushed scores further up: the top decile over-stated lateness by 24.2 points against 12.9 with no calibration at all.",
        "found": "Audit 02, F-1",
        "effect": "Every probability shown to a human at the top of the list was wrong on real data. Ranking was unaffected throughout.",
        "fix": "recalibrate() refits on a matured cohort, set_prior() corrects for a known rate with no labels; both monotone. A drift stress test induces the shift on every run.",
    },
    {
        "what": "A cohort of settled invoices is biased low",
        "detail": "The first recalibration cohort was 'everything that has settled', which conditions on the outcome: the slow payers are still open. It read a late rate of 0.209 against a true 0.290.",
        "found": "Building the F-1 fix",
        "effect": "Would have made the model under-predict in exactly the population it is meant to flag.",
        "fix": "The cohort is aged past a maturity horizon chosen from the settlement curve (60 days covers 98.4 %), and an invoice still unpaid past it counts as late.",
    },
    {
        "what": "'Payment codes work' was mostly selection",
        "detail": "Signatories of a payment code pay late on a median 12 % of invoices against 21 % for others -- but they were already 8 points better before the 2021 reform.",
        "found": "Audit 01, H7 (difference-in-differences)",
        "effect": "The reform's own effect is -2.41 points (SE 0.53), not the raw gap. A 3.3x overstatement, still uncorrected in Behaviour 01's prose.",
        "fix": "Corrected in the data; the narrative rewrite is step 9.",
    },
    {
        "what": "Invoice-weighted deciles reversed a finding's sign",
        "detail": "Three payees held 34.5 % of all invoices, so weighting by invoice made the small-supplier result point the wrong way.",
        "found": "Audit 01",
        "effect": "The 'small suppliers are paid later' claim was withdrawn.",
        "fix": "One row per supplier with at least ten invoices. Note that the masked-payee defect above explains most of that concentration.",
    },
    {
        "what": "A frame that failed validation was cached as valid",
        "detail": "The loader wrote its parquet cache before running the pandera schema, so a bad frame could be served from cache on the next run.",
        "found": "Audit 01",
        "effect": "Validation could be silently bypassed.",
        "fix": "Validate before caching, in every loader.",
    },
    {
        "what": "Word numbered lists continued across sections",
        "detail": "Word shares one counter per style, so the second numbered list in a document carried on from the first -- 13, 14, 15.",
        "found": "Reading the built documents",
        "effect": "Every multi-list document was mis-numbered.",
        "fix": "A fresh numbering instance per list; all documents rebuilt.",
    },
]

# ---------------------------------------------------------------- the steps
STEPS = [
    {
        "id": 1,
        "title": "A real partner ledger",
        "why": "Every remaining uncertainty is a question only real invoice-level B2B data can answer, and the generated ledger has been shown to hide the one defect real data exhibits.",
        "closes": ["F-3", "F-6"],
        "unblocks": [6, 7],
        "done_when": "One supplier's accounts-receivable export loads through a validated schema, the leakage tests pass on it, and the work list is rebuilt from it with known-payer and unseen-payer performance reported separately.",
        "needs_data": "partner",
        "effort": "weeks, mostly not engineering",
        "risk_if_skipped": "Every performance number stays a statement about generated data or about payments to a US state government.",
        "disposition": "active",
    },
    {
        "id": 2,
        "title": "Extend Oklahoma across fiscal years",
        "why": "Oklahoma publishes FY2008 to FY2027 at invoice level under the same licence, and the project uses one year of it. A multi-year series is the only way to measure real base-rate drift, set the recalibration cadence from evidence rather than assumption, and see genuine new-payer cohorts arrive.",
        "closes": ["S-2 thresholds", "F-1 cadence", "S-3"],
        "unblocks": [5, 8],
        "done_when": "A harmonising loader reads both published layouts, the series spans at least five fiscal years, and the drift monitor's thresholds and the retraining interval are set from the measured year-on-year movement.",
        "needs_data": "public, verified available",
        "effort": "a day or two; the two layouts differ in column names and date format only",
        "risk_if_skipped": "The calibration refresh and the monitor thresholds remain calibrated against a single four-month window.",
        "disposition": "active",
    },
    {
        "id": 3,
        "title": "Report unseen-payer performance separately",
        "why": "The model is offered as a work list for a whole book, and a payer with no history is a different problem. The masked-payee fix changed this picture: the cost is 2.1 points of AUC, not 5.1, and new payers pay better rather than worse -- but nobody has been told either number.",
        "closes": ["F-2"],
        "unblocks": [],
        "done_when": "The work list carries a known-payer and an unseen-payer figure, and low-history payers route to a credit-control rule rather than a prediction.",
        "needs_data": "have",
        "effort": "hours",
        "risk_if_skipped": "A collections team reads one number and applies it to two populations.",
        "disposition": "active",
    },
    {
        "id": 4,
        "title": "An explicit cost model",
        "why": "The project can say the top fifth of the list covers 85 % of the value that will go late. It cannot say what that is worth, and the gap over amount-first ordering has no monetary interpretation at all.",
        "closes": ["F-5"],
        "unblocks": [6],
        "done_when": "Cost per chase, uplift per chase, cost of capital and the cost of chasing someone who would have paid anyway are stated as named assumptions and varied, with the break-even made explicit.",
        "needs_data": "assumptions, not data",
        "effort": "a day",
        "risk_if_skipped": "There is no business case, and the trial has no primary endpoint worth measuring.",
        "disposition": "active",
    },
    {
        "id": 5,
        "title": "Monitor the base rate, prediction PSI and realised calibration",
        "why": "A monitor on raw feature PSI would have alarmed permanently on an artefact of expanding history and stayed silent about the base-rate shift that actually broke calibration.",
        "closes": ["S-2"],
        "unblocks": [],
        "done_when": "Each retrain reports prediction PSI, the realised base rate against the rate the model was calibrated at, and realised top-decile calibration, with thresholds set from the drift measured in step 2.",
        "needs_data": "have, better with step 2",
        "effort": "a day",
        "risk_if_skipped": "The failure mode found in F-1 recurs unobserved.",
        "disposition": "active",
    },
    {
        "id": 6,
        "title": "Redesign the partner trial",
        "why": "As written -- one supplier, one cycle, the team split across two lists -- it can only detect effects above 15.7 points. A null result would mean nothing and would be read as meaning something.",
        "closes": ["S-4"],
        "unblocks": [7],
        "done_when": "A rate primary endpoint, value capped at the 95th percentile as an underpowered secondary, randomisation within payer rather than between collectors, and at least three collections cycles.",
        "needs_data": "none for the design, partner to run it",
        "effort": "design now, run with step 1",
        "risk_if_skipped": "The one experiment that could settle the value question produces an uninterpretable result.",
        "disposition": "active",
    },
    {
        "id": 7,
        "title": "Make the first partner engagement an intervention test",
        "why": "The ranking is evidenced. The assumption that chasing an invoice changes when it is paid is not, and no public dataset records a chase. It is the only untested link in the value chain.",
        "closes": ["S-7"],
        "unblocks": [],
        "done_when": "The partner records contact events against invoices, and the effect of a chase on the payment date is estimated with its uncertainty.",
        "needs_data": "partner",
        "effort": "one collections cycle to instrument, three to measure",
        "risk_if_skipped": "The project can rank invoices and still not know whether ranking them is worth anything.",
        "disposition": "active",
    },
    {
        "id": 8,
        "title": "A real-data fixture and a metric floor in CI",
        "why": "None of the four real-data tests runs in continuous integration, because the raw data is git-ignored. The green badge covers synthetic and document tests.",
        "closes": ["S-3"],
        "unblocks": [],
        "done_when": "A small committed fixture derived from the real loaders, plus a minimum-AUC test, run on every push.",
        "needs_data": "have",
        "effort": "half a day",
        "risk_if_skipped": "A loader regression on real data is invisible until someone runs the pipeline by hand.",
        "disposition": "active",
    },
    {
        "id": 9,
        "title": "Correct Behaviour 01's M10 narrative",
        "why": "The document still quotes the raw signatory gap and marks the mechanism supported. The correction exists in hardening.json and has never reached the prose.",
        "closes": ["S-6"],
        "unblocks": [],
        "done_when": "Section 3.5 and the scorecard are rebuilt from hardening.json and M10 is reclassified as selection-dominated with a small causal component.",
        "needs_data": "have",
        "effort": "an hour",
        "risk_if_skipped": "A published document overstates a causal effect by a factor of three.",
        "disposition": "active",
    },
    {
        "id": 10,
        "title": "DVC, MLflow, Optuna, group k-fold in the pipeline",
        "why": "Worth doing. Not what stands between the project and a defensible claim, which is where the previous roadmap had them.",
        "closes": ["S-5"],
        "unblocks": [],
        "done_when": "Raw data versioned, runs tracked, the hyperparameter search uses the rolling-origin objective, and payer-disjoint evaluation is a pipeline stage rather than an audit script.",
        "needs_data": "have",
        "effort": "a few days",
        "risk_if_skipped": "Reproducibility stays manual. Nothing about the conclusions changes.",
        "disposition": "deferred",
    },
    {
        "id": 11,
        "title": "Re-rank the work list on the objective whose edge survives",
        "why": "The list ranks by expected late value -- probability times amount -- and phase A4 measured that ordering's advantage over sorting by invoice size decaying to nothing across a year. Ordering by probability alone does not decay: a year after training it reaches 40.4 % of late invoices at a fifth of the list against 21.7 % for size-ordering, while the shipped ordering reaches 25.4 %. The product is ranked for the objective that fails and the one that survives is unused.",
        "closes": ["G2 recommendation"],
        "unblocks": [],
        "done_when": "The work list can be built on either ordering, each carries its cross-year evidence, and the choice between them is recorded as a decision about what a collections team is trying to reach rather than left as a default.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the product ships ranked for value capture, which phase A4 showed is the commercial framing that fails, while the objective that transfers goes unused.",
        "disposition": "active",
    },
    {
        "id": 12,
        "title": "Establish the size of the tuning effect",
        "why": "Phase A5 found that tuning against a rolling-origin objective trades in-year fit for cross-year transfer: 0.021 AUC worse in its own year, 0.025 better a year later. One seed, one tuning year. The direction and the mechanism are clear and the size is not, and a configuration change justified by a single draw is the kind of thing this project audits other people for.",
        "closes": ["A5 open question"],
        "unblocks": [],
        "done_when": "The search is repeated over at least three seeds and two tuning years, and the in-year and next-year effects are reported as spreads rather than points, with a stated decision on whether to adopt the tuned configuration.",
        "needs_data": "have",
        "effort": "half a day, mostly compute",
        "risk_if_skipped": "either a real improvement is left on the table or a noise result becomes the shipped configuration.",
        "disposition": "active",
    },
    {
        "id": 13,
        "title": "Close the data-retention exposure, or state it in print",
        "why": "Phase A5 tested whether the raw data can be fetched again, not merely verified. Two of the four original datasets cannot: the UK register is a live export that serves current data, and the Australian file is gone from a publisher that is still up. Both carry the payer-persistence correlations that are the premise of the whole project, and this disk holds the only copy.",
        "closes": ["A5 exposure"],
        "unblocks": [],
        "done_when": "A second copy of the irretrievable files exists off this machine with its checksum recorded in the manifest, or the documents that cite those findings say in print that they rest on a single copy that cannot be re-obtained.",
        "needs_data": "have",
        "effort": "hours",
        "risk_if_skipped": "losing one disk makes two published findings unreproducible, and nobody would know until they tried.",
        "disposition": "active",
    },
    {
        "id": 14,
        "title": "Confirm or dismiss the payer-identity signal",
        "why": "The payer-disjoint guard built in phase A5 found the cost of an unseen payer roughly tripling between FY2019 and FY2021, and the interesting part is which side moved: the disjoint figures are close across the years while the random-split figure rises. That is the shape of the model leaning harder on payer identity. One run, and the folds within each year overlap.",
        "closes": ["A5 flagged signal"],
        "unblocks": [],
        "done_when": "The guard runs across every year of the series with intervals, and the trend is either confirmed as a real change in what payer identity is worth or dismissed as sampling, in writing.",
        "needs_data": "have",
        "effort": "hours",
        "risk_if_skipped": "either a drift signal the guard was built to catch is ignored on its first firing, or a sampling artefact becomes folklore.",
        "disposition": "active",
    },
    # ---------------------------------------------------------------- phase A7
    #
    # What building the generic ledger tool generated, on 16 October. The same shape as A6:
    # finishing a piece of work produced findings, and a finding does not become a step by
    # itself. Two of these three are the no-partner branch's own publishing actions, which had
    # been sitting in Closure 01 as prose; the first is a defect in this project's own model that
    # nothing had looked for until its features met a long real file.
    {
        "id": 15,
        "title": "Re-test the feature-transfer defect on a second draw",
        "why": "Running the ledger feature set on Oklahoma found the published 23 features scoring AUC 0.485 against 0.749 for the subset excluding the ones that grow with the calendar, and the published set predicting 77 % late where the base rate is 23 %. That is one ledger, one split, one seed. Phase A6 took back three conclusions that each rested on a single draw, and this one is mine and it is already in the README and a commit message.",
        "closes": ["the 16 October transfer finding"],
        "unblocks": [],
        "done_when": "The comparison is run on a second real invoice-level ledger and across at least three Oklahoma year pairs, the spread is reported rather than a single number, and the direction is either confirmed with a range or withdrawn in writing.",
        "needs_data": "have",
        "effort": "hours",
        "risk_if_skipped": "a single-draw claim about the project's own feature set stays in print, which is exactly what phase A6 existed to stop happening again.",
        "disposition": "active",
    },
    {
        "id": 16,
        "title": "Publish the five-year Oklahoma study as its own result",
        "why": "Closure 01 found that after phase A2 the project had a multi-year, invoice-level, real-data study it never needed a partner for, and that it kept presenting that study as scaffolding for a synthetic headline Audit 02 then found circular. It is the largest of the eight claims that outlive gate G3 closing and the only one with no document of its own.",
        "closes": ["C-8 by replacing it"],
        "unblocks": [],
        "done_when": "A document reports the series as the result rather than as evidence for something else: its scale, the decay decomposition that explains it, the ranking trade, and F-6 stated beside the numbers rather than in a footnote -- generated from drift.json and results.json.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the project's strongest defensible contribution stays unpublished while the circular one is the thing a reader meets first.",
        "disposition": "active",
    },
    {
        "id": 17,
        "title": "Close or formally accept the data-retention exposure",
        "why": "Two of twelve acquired files cannot be re-fetched: the UK register serves a live export and the Australian file is gone from a publisher that is still up. 127.5 MB sits behind the 0.859 and 0.872 persistence correlations that are the premise of the project, in one place, on one machine. Step 13 declared this in print rather than mitigating it, because the other branch needs a destination and where someone's data goes is not a decision for a script.",
        "closes": ["the retention exposure declared by step 13"],
        "unblocks": [],
        "done_when": "Either the two files exist in a second location recorded in the manifest, or the owner's decision not to copy them is recorded with its reason.",
        "needs_data": "have",
        "effort": "minutes once a destination is chosen",
        "risk_if_skipped": "the evidence under the project's premise is one disk failure from being unreproducible, and the claims would have to be withdrawn rather than re-measured.",
        # The owner chose the destination on 19 October -- an external drive, later -- which was
        # a decision to defer, not to decline. Carried out on 2 November 2026, to a folder the owner
        # made on their own drive, so the step is active again and measures done.
        "disposition": "active",
    },
    # The design stage, opened on 20 October 2026 when the owner closed problem statement, data
    # planning and requirement analysis. Design 01 is steps 18 to 20.
    {
        "id": 18,
        "title": "Consolidate the requirements the design must meet",
        "why": "The analysis stages left their requirements in six places: the roadmap's definitions of done, three audits, the cost case, the trial protocol, and the docstrings of code that already meets some of them. A design checked against requirements nobody has listed is checked against nothing.",
        "closes": [],
        "unblocks": [19, 20],
        "done_when": "A requirement register in which every requirement cites the register field, constant or test that set it, every citation resolves, and each is marked met by code a test proves, to be designed, or waiting on a partner.",
        "needs_data": "have",
        "effort": "hours",
        "risk_if_skipped": "the design is judged against what its author remembers rather than against what the analysis found.",
        "disposition": "active",
    },
    {
        "id": 19,
        "title": "Lay out the solution architecture",
        "why": "Most of the cycle already exists as tested modules, written as research code. What a product adds -- running every cycle on a live book, remembering what it said, and learning whether acting on it worked -- has no home until the parts, and the data that passes between them, are named.",
        "closes": [],
        "unblocks": [22],
        "done_when": "Every component of the operating cycle names what it takes, what it gives, and the module that implements it or that it is new; every named module exists; every requirement is served by at least one component; and Design 01 publishes the architecture with its data flow.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the build stage starts from a list of modules rather than a system, and the new parts are discovered by needing them.",
        "disposition": "active",
    },
    {
        "id": 20,
        "title": "Record each design decision with the evidence that made it",
        "why": "Twelve choices shape the design, and one of them reverses a research default: the product ranks on probability where every published figure ranked on value. A choice whose reason is not written down is re-made by whoever touches it next, usually without the evidence.",
        "closes": [],
        "unblocks": [22],
        "done_when": "Each decision states the options weighed, the measurement that chose between them and what would reverse it, and every measurement it cites resolves.",
        "needs_data": "have",
        "effort": "hours",
        "risk_if_skipped": "the design's choices look like taste, and the next reader reverses the ones the evidence settled.",
        "disposition": "active",
    },
    {
        "id": 21,
        "title": "Choose how the work list reaches a collector",
        "why": "Design 01 recommends a local batch tool: no data-sharing agreement, no server, and it extends the evaluator that already exists. A hosted service would put the list where collectors already work, but it needs exactly the agreement no supplier has signed. That is a product decision, and it is the owner's.",
        "closes": [],
        "unblocks": [22],
        "done_when": "The owner's choice of delivery surface is recorded in design.json.",
        "needs_data": "none -- the owner's decision",
        "effort": "minutes once decided",
        "risk_if_skipped": "the delivery component is specified against an assumption, and respecified if the assumption is wrong.",
        "disposition": "active",
    },
    {
        "id": 22,
        "title": "Specify the components the design adds",
        "why": "Every component that is new, moves into the package or extends existing code needs an interface and the tests that will prove it before it is built: the delivery writer, the scheduler, the trial's assignment and contact log, the guard's move, and the extensions to ingest, the work list and the run ledger.",
        "closes": [],
        "unblocks": [23],
        "done_when": "Each component that is new, moves or extends has an interface, the tests that will prove it, and the requirement it serves.",
        "needs_data": "have",
        "effort": "two days",
        "risk_if_skipped": "the build stage designs as it goes, which is how the guard ended up living in one script.",
        "disposition": "active",
    },
    {
        "id": 23,
        "title": "Review the design against the requirements",
        "why": "A requirement with no component meeting it and no test proving it is the design's version of a report nothing reads. Record 01 checks that property for materials; this checks it for the design, before anything is built on it.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every requirement traces to a component and to a test, written or planned, and a review of the design against the requirements finds nothing untraced.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a requirement is discovered unmet after the build, which is the expensive time to find it.",
        "disposition": "active",
    },
    # 21 October 2026: the owner asked for the design to be documented completely and checked
    # for flaws, then built and simulated, then for an AI assistant over the project's record.
    {
        "id": 24,
        "title": "Check the design for flaws, and answer each one",
        "why": "A design can trace every requirement to a component and a test and still fail in use: a formula in a payer's name, a first cycle with no model, a health check that fires on noise. The traceability review cannot see any of that, because each is a requirement nobody wrote down or a rule nobody specified.",
        "closes": [],
        "unblocks": [25, 26],
        "done_when": "A flaw register in which each flaw says what goes wrong, how badly and where, and is fixed by a rule and a planned test in the component that owns it, mitigated with its residual risk stated, or accepted with its reason -- and the design review checks that every one is answered.",
        "needs_data": "have",
        "effort": "hours",
        "risk_if_skipped": "the build implements the design's flaws faithfully.",
        "disposition": "active",
    },
    {
        "id": 25,
        "title": "Document the design completely",
        "why": "Design 01 lays out the cycle and Design 02 specifies its new parts; neither says who uses the tool, in what order a cycle runs, where its files go, which settings a team can change and where each default came from, how it is tested or how it is installed.",
        "closes": [],
        "unblocks": [26],
        "done_when": "Design 03 covers the users and their journeys, the cycle's sequence, the store's layout, every setting with the source of its default, the non-functional requirements, the test strategy, deployment and a glossary -- generated from the design register beside the requirements, architecture, contracts, decisions, specifications, flaws and review.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the people who would run the tool have a set of specifications and no account of what using it is like.",
        "disposition": "active",
    },
    {
        "id": 26,
        "title": "Build the operating cycle the design specifies",
        "why": "The design stage specified seven parts and forty-eight tests. Until they exist the product is a model and a work-list function, and nothing runs a cycle on a team's book.",
        "closes": [],
        "unblocks": [27],
        "done_when": "Every component that is new, moves or extends exists where its specification says, and every planned test is written in the file its specification names.",
        "needs_data": "have",
        "effort": "three days",
        "risk_if_skipped": "the design stays a document.",
        "disposition": "active",
    },
    {
        "id": 27,
        "title": "Run the cycle many times: simulate it",
        "why": "A unit test proves a rule; it cannot show what the rules do together over a year of cycles -- whether the scheduler refits and retrains when it should, whether the list keeps its edge over sorting by size as the base rate moves, and whether the trial could find the effect it is looking for.",
        "closes": [],
        "unblocks": [],
        "done_when": "The cycle runs over a generated series and a replayed real one, the scheduler's decisions follow the runbook's rules at every cycle, the list's edge over sorting by size is measured cycle by cycle, and the trial's analysis recovers an effect planted at Trial 01's assumed size; the results are generated into simulation.json and published.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the first evidence of how the cycle behaves over time comes from a team's live book.",
        "disposition": "active",
    },
    {
        "id": 28,
        "title": "A knowledge assistant that answers from the project's own record",
        "why": "The project is twenty-three documents and two dozen registers deep. A question like 'why does the product rank on probability?' has an exact answer with a source, but finding it means knowing which register holds it. The owner asked for an AI model with a retrieval-augmented pipeline, over the project's own material and answered by Claude.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every document and register is indexed; retrieval is measured on questions whose answers are known register fields; answers cite the documents and register fields they rest on; and the assistant runs offline as retrieval, and with Claude when a key is set, sending nothing but the project's own published material.",
        "needs_data": "have",
        "effort": "two days",
        "risk_if_skipped": "the record is complete and hard to ask anything of.",
        "disposition": "active",
    },
    # 23 October 2026: the owner asked for the files to be checked and compressed, and all the
    # code optimised -- the assistant included, training itself, with careful guardrails.
    {
        "id": 29,
        "title": "Check every file, and compress what pays",
        "why": "A document truncated by a crash or a register cut off mid-write fails no test until somebody needs it; and the caches, fixture, model and documents were stored at whatever their writers defaulted to.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every file a commit would hold opens as its kind; each class of compressed file is measured against how it was stored before, and reads back unchanged; and the raw data stays verified against its manifest -- never compressed, moved or rewritten.",
        "needs_data": "have",
        "effort": "hours",
        "risk_if_skipped": "a damaged file is found by the person who needed it.",
        "disposition": "active",
    },
    {
        "id": 30,
        "title": "Make the code faster without changing what it computes",
        "why": "A cycle wrote its workbook cell by cell, judged each row's segment and credit action one at a time, sorted each explanation separately, re-read its store several times a run, and parsed every document again for each question to the assistant.",
        "closes": [],
        "unblocks": [],
        "done_when": "Each optimised path has a test that holds it to the output the path it replaced gave: the segments, the credit actions and the reasons; the streamed workbook against the CSV; the feature joins on a shared day and as of any date; the store's cached records against a fresh read; the cached corpus against a built one; and the batched retrieval against one question at a time.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a faster path that computes something slightly different, found in a work list.",
        "disposition": "active",
    },
    {
        "id": 31,
        "title": "Let the assistant train its own retrieval, behind guardrails",
        "why": "Step 28 measured its retrieval on hand-written questions and chose its settings by hand. A model that tunes itself on questions it writes can improve without anyone labelling anything -- or quietly get worse at the questions people ask, unless something it never trains on is the judge.",
        "closes": [],
        "unblocks": [],
        "done_when": "The assistant writes its own questions from the record and chooses its retrieval settings on them, confirming on files it never trained on; it adopts nothing the sealed questions say is worse; a question carrying a secret or pasted data is never sent; and every answer's citations and figures are checked against the passages sent.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the assistant stays as tuned by hand, and nothing stops a question carrying a key from being sent.",
        "disposition": "active",
    },
    # 23 October 2026, after E3: the owner asked for the model and the pipe completed and
    # optimised for correct results -- the definition of correctness made accurate first.
    {
        "id": 32,
        "title": "Define a correct result precisely, and measure the assistant by it",
        "why": "Step 28 counted an answer as found when its value appeared anywhere in what was retrieved -- a number printed in another sentence, or any passage of a fifty-passage document. Optimising against that would optimise the coincidences.",
        "closes": [],
        "unblocks": [33],
        "done_when": "A correct result is defined part by part, each part decided by a rule; every piece of gold is checked to resolve in the record as it stands; a sealed set, written before any change, is kept apart from the development set; step 28's measure and the precise one are reported side by side; and retrieval and answers are measured on both sets by the precise definition.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "every figure about the assistant measures something looser than what a reader is told it measures.",
        "disposition": "active",
    },
    {
        "id": 33,
        "title": "Complete the assistant's model and pipe: its own answer, trained, and gated",
        "why": "Without a key the assistant returned passages, not answers, and nothing measured whether an answer was right; and round one trained only retrieval, on a measure the precise one replaces.",
        "closes": [],
        "unblocks": [],
        "done_when": "The assistant reads its own answer from the passages, or declines; its answer model is fitted on questions it writes, sealed against every protected question, and confirmed on files it never saw; retrieval and the answer step are chosen on the development set alone; nothing is adopted that the sealed set says is worse; and the assistant's own answer leads without Claude and is recorded beside Claude's.",
        "needs_data": "have",
        "effort": "two days",
        "risk_if_skipped": "an assistant that cannot say what it found, or that it found nothing.",
        "disposition": "active",
    },
    # 26 October 2026: the owner asked for the requirements checked and a GUI started. Design D-1
    # set aside "a dashboard over the local tool" as a second product to maintain; this is built so
    # that it is not one.
    {
        "id": 34,
        "title": "A window over the local tool",
        "why": "The cycle and the assistant run from a command line, which a team lead who does not use one cannot do. Design D-1 set aside a dashboard as a second product to maintain before the first has a user; a window that calls the command line's own functions, and decides nothing they do not, is not one.",
        "closes": [],
        "unblocks": [],
        "done_when": "The window runs a cycle, writes a mapping template, reads the store and asks the record through the functions the command line calls; what a list cannot answer leads its report in the window, as it does on disk; the window opens no network connection, and loads nothing that can until Claude is asked; its views are tested where there is a display, and its model where there is not; and the README says how to open it.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the tool stays usable only by someone at home on a command line.",
        "disposition": "active",
    },
    # 26 October 2026, later: the owner put the window into the design register and asked for the
    # design tweaked for the window and the record assistant, and an AI assistant designed for
    # navigation. Phase D2 re-opens the design stage; step 39 builds what it specifies.
    {
        "id": 35,
        "title": "Bring the window and the record assistant into the design",
        "why": "Both were built outside the design -- the assistant in steps 28 to 33, marked 'not the cycle', the window in step 34 -- so nothing in the design register traced what they must meet, and the owner's choice of the window was recorded nowhere a test could read.",
        "closes": [],
        "unblocks": [36],
        "done_when": "The window and the record assistant are components of the design, built, each serving requirements a written test proves; the owner's choice of the window is a decision of its own, recorded in their words; and how the record assistant answers without Claude is a decision with its evidence.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a design that describes a tool without the window most people will use, and two parts that can reach the network with nothing in the design saying how.",
        "disposition": "active",
    },
    {
        "id": 36,
        "title": "Design the navigator: an assistant for finding the way around the window",
        "why": "The owner asked for an AI assistant for navigation. By phase E4's rule an AI component's definition of a correct result, and a sealed set to judge it by, come before it is built -- written after, they would be written by someone who had seen what it gets right.",
        "closes": [],
        "unblocks": [37, 39],
        "done_when": "The navigator is specified: its interface, what it refuses and the tests that will prove it; its catalogue holds the window's actions and says which write; a correct route is defined part by part, and the definition is tested; a development and a sealed set were written before it, the sealed set's digest recorded; and it chooses only from the catalogue, and runs nothing that writes.",
        "needs_data": "have",
        "effort": "two days",
        "risk_if_skipped": "a navigator built first and measured afterwards, by requests written knowing its answers.",
        "disposition": "active",
    },
    {
        "id": 37,
        "title": "Check the new parts for flaws",
        "why": "Step 24's lesson: a design can trace every requirement and still be wrong in use. The window, the record assistant and the navigator touch the trial, the store, the screen and the network.",
        "closes": [],
        "unblocks": [38],
        "done_when": "The new parts were checked for flaws, and every flaw found is fixed by a rule and a planned test where it lives, or accepted with its reason.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "among others, a window that hides which invoices a trial holds -- found by reading, which no test could.",
        "disposition": "active",
    },
    {
        "id": 38,
        "title": "Review the revised design and publish it",
        "why": "The review is what says the revision left nothing untraced; Design 04 is what the owner reads before the build.",
        "closes": [],
        "unblocks": [39],
        "done_when": "The review finds nothing untraced, and every check the design runs passes; Design 04 is built; and the README says what phase D2 designed.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a revision nobody can read without the register open.",
        "disposition": "active",
    },
    {
        "id": 39,
        "title": "Build what phase D2 specified",
        "why": "D2 designs; this builds it: the navigator, the window's trial fixes and keyboard routes, the store's lock, and the record assistant's account of why its sealed figures move.",
        "closes": [],
        "unblocks": [46],
        "done_when": "Every test phase D2 planned is written; the navigator is measured on its sealed requests by the definition written before it; and the window shows a trial's held invoices and logs contacts the trial reads.",
        # the chat (step 46) routes requests to go somewhere to the navigator this step builds
        "needs_data": "have",
        "effort": "a week",
        "risk_if_skipped": "a design that says what to build, and a window that still hides a trial's held invoices.",
        "disposition": "active",
    },
    # 27 October 2026: the owner asked for feasibility and the potential for growth rechecked,
    # including the current design, and the disadvantages found.
    {
        "id": 40,
        "title": "Recheck feasibility, growth and disadvantages with the design in hand",
        "why": "Feasibility 01 judged the topic on 7 October and Audit 02 re-tested it; since then the cost model priced the list, five fiscal years and three municipal ledgers were measured, and the cycle, a window and two assistants were designed and built. A verdict that predates the design cannot say whether it helps or hurts.",
        "closes": [],
        "unblocks": [],
        "done_when": "Feasibility is rechecked dimension by dimension, each verdict decided by a rule over the registers; growth is sized where the registers allow, and marked unmeasured where they do not; every disadvantage carries its evidence, a severity and what would mitigate it; and Audit 04 is published.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "an owner deciding what to build next on a feasibility verdict written before the project knew what the list is worth.",
        "disposition": "active",
    },
    # 27 October 2026, later: the owner asked for methods to mitigate the disadvantages, and
    # whether the project could become an AI chatbot over an open database.
    {
        "id": 41,
        "title": "Find the methods that would reduce each disadvantage",
        "why": "Audit 04 recorded nineteen disadvantages with a line each on what would mitigate them. Which of those can start today, what each needs, and how much each would change decide the order of everything after.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every disadvantage Audit 04 records has a method, with what it needs and whether it can start today; the effects are sized from their sources where the registers allow; the order of work puts what can start today first, most severe first; and Mitigation 01 is published.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the disadvantages stay named and nothing is done about the ones that could be.",
        "disposition": "active",
    },
    {
        "id": 42,
        "title": "Measure whether the project could become a chatbot over an open database",
        "why": "Converting the whole project into a chatbot would set aside the work list for a new product; whether retrieval can answer what people ask of a database is measurable today, on a database the project already holds.",
        "closes": [],
        "unblocks": [],
        "done_when": "The RAG pipeline is measured on a real open database, lookups and computations apart; each dimension of the conversion is decided by a rule over the measurement; the register quotes none of the questions it asked; and Feasibility 03 is published.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a conversion decided on how chatbots look rather than on what retrieval does with a database.",
        "disposition": "active",
    },
    # 27 October 2026, later still: the owner asked for the chat extension designed, with more of
    # a graphical interface and a friendlier one, without changing the logic. Phase D3 extends the
    # design stage, still open after D2; step 46 builds what it specifies.
    {
        "id": 43,
        "title": "Design the chat: a router, and a query tool for what retrieval cannot compute",
        "why": "Feasibility 03 found the chat feasible as an extension and named what it needs: retrieval answers a ledger's lookups and almost none of its computations, and answers those anyway from one invoice. A chat designed without that would repeat it.",
        "closes": [],
        "unblocks": [45, 46],
        "done_when": "The chat and its query tool are specified: their interfaces, what they refuse and the tests that will prove them; the router's rules are written in order, each naming the part that answers; what Claude is sent of a ledger is decided -- the schema and the question, never a row; and the requirements the phase adds trace to a component and a test.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a chat that answers a ledger's computations from one invoice, as confidently as Feasibility 03 found.",
        "disposition": "active",
    },
    {
        "id": 44,
        "title": "Design a friendlier window that changes no logic",
        "why": "The window opens on text, and a first cycle means correcting a JSON file by hand. The owner asked for more of a graphical interface and a friendlier one, with the logic left as it is -- which has to be checkable, or it is a hope.",
        "closes": [],
        "unblocks": [45, 46],
        "done_when": "Every screen is specified with the model functions it calls, and every call resolves; every text pair passes contrast; the logic the window calls is fingerprinted and unchanged, every module accounted for, and a test holds it; and the home screen, the guided cycle, the result and the chat are drawn.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a friendlier screen with a second, untested version of a figure in it.",
        "disposition": "active",
    },
    {
        "id": 45,
        "title": "Check the chat and the window for flaws, review the design, and publish Design 05",
        "why": "Step 37's lesson again: the new parts touch the ledger, the trial, the conversation and Claude, and a design can trace every requirement and still be wrong in use.",
        "closes": [],
        "unblocks": [46],
        "done_when": "The new parts were checked for flaws, and every flaw found is fixed by a rule and a planned test, or mitigated with its residual stated; the review finds nothing untraced, and every check the design runs passes; Design 05 is built; and the README says what phase D3 designed.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "among others, a query tool with its own idea of what late means.",
        "disposition": "active",
    },
    {
        "id": 46,
        "title": "Build the chat and the friendlier window",
        "why": "D3 designs; this builds it: the chat and its query tool, the home screen, the guided cycle and the result cards -- changing no logic.",
        "closes": [],
        "unblocks": [50, 51],
        "done_when": "Every test phase D3 planned is written; the chat answers Feasibility 03's questions, lookups from rows and every computation by a query, right; and the chat and the query tool are new modules, with no logic module changed.",
        "needs_data": "have",
        "effort": "a week",
        "risk_if_skipped": "a design for a chat, and a window that still opens on text.",
        "disposition": "active",
    },
    # 27 October 2026, later: the owner asked for an extensive design check, more GUI input, the
    # application with the AI inbuilt taking invoice data in various file types, and more invoices
    # to train on; on 30 October, for a more animated window, and for the design stage closed.
    {
        "id": 47,
        "title": "Check the whole design against the application it must become",
        "why": "Phases D1 to D3 designed a tool for a team's own export in the types the adapter reads. The application takes invoice data in whatever form a team holds it, opens with a double-click, and trains its chat; every part has to be read again against that, and against real exports.",
        "closes": [],
        "unblocks": [48],
        "done_when": "The whole design was read against the application, and every flaw found is answered; and the window's inputs are counted against every journey.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "an application that loses day-first dates, money written as text and invoice lines without a word -- the losses the check found in the adapter.",
        "disposition": "active",
    },
    {
        "id": 48,
        "title": "Design the application's inputs, launcher, motion and the chat's training",
        "why": "What the check found has to be designed out before it is built: the readers, the launcher, the window's motion the owner asked for, and the chat's definition and sets written before the chat.",
        "closes": [],
        "unblocks": [50, 51],
        "done_when": "The readers, the launcher and the chat's training are specified: interfaces, refusals and tests; the window's motion is designed, every animation with its still form; the chat's definition and its two sets were written before the chat, the sealed digest recorded; the review finds nothing untraced, and every check the design runs passes; Design 06 is built; and the README says what phase D4 designed.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a chat tuned on the questions that judge it, and animation that invents a figure while it counts.",
        "disposition": "active",
    },
    {
        "id": 49,
        "title": "Find more open invoice ledgers that publish both dates",
        "why": "The owner asked for more invoices to train on. Two dates per invoice -- issued and paid -- are what make lateness measurable, and few publishers give both.",
        "closes": [],
        "unblocks": [51],
        "done_when": "The open ledgers that pass the rules are held, each with its query, licence and checksum; what else was found, and why it was left, is recorded; and every ledger held is listed for the chat's training.",
        "needs_data": "fetch",
        "effort": "a day",
        "risk_if_skipped": "a chat trained on the ledgers it is measured on, and nothing new to learn a schema from.",
        "disposition": "active",
    },
    {
        "id": 50,
        "title": "Build the application: every file type, the animated window, the launcher",
        "why": "D4 designs; this builds it -- on what steps 39 and 46 build.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every test phase D4 planned is written; the cycle reads every supported type; and the launcher opens the window from its own folder, and logs.",
        "needs_data": "have",
        "effort": "a week",
        "risk_if_skipped": "a design for an application, and a window still opened from a command line.",
        "disposition": "active",
    },
    {
        "id": 51,
        "title": "Train the chat on every ledger held, gated by its sealed set",
        "why": "The owner asked for training material for the chat. It is tuned on the development questions and judged once on the sealed ones, about ledgers it was never tuned on.",
        "closes": [],
        "unblocks": [],
        "done_when": "The chat is measured on development and sealed sets by the definition written before it; nothing the sealed questions say is worse is adopted; and no question is written to a register or a document.",
        "needs_data": "have",
        "effort": "two days",
        "risk_if_skipped": "a chat whose understanding is only what its builder thought to write.",
        "disposition": "active",
    },
    # 2 November 2026: the owner answered gate G3 -- 'i don't think i can get a partner, so we
    # should continue with the public information' -- and chose to close out on the no-partner
    # branch, then extend the public evidence.
    {
        "id": 52,
        "title": "Take the no-partner branch Closure 01 wrote",
        "why": "The owner answered gate G3 before its horizon: no partner is in prospect. Closure 01 resolved in advance what the branch keeps and what it loses; it is now executed rather than documented against a possibility.",
        "closes": [],
        "unblocks": [],
        "done_when": "Gate G3 is recorded as answered by the owner; steps 1 and 7 are retired, not left waiting; the registers read the gate closed; and the README leads with the Oklahoma series, with whether chasing changes a payment date named as the one claim not made.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a project that reads as waiting on a partner nobody is looking for, its headline still the commercial case it can no longer make.",
        "disposition": "active",
    },
    {
        "id": 53,
        "title": "Test the ranking on every public invoice ledger held",
        "why": "Without a partner, the public ledgers are the only books the ranking can be checked on. It was measured on Oklahoma, and on three municipal ledgers in Feasibility 02 under another design; six are held, and the evaluation a reader runs on their own export had been run on one.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every public invoice ledger held is run through the reader's own evaluation, each with its lead over sorting by size and a 95 % interval, and a ledger that cannot be evaluated says why; tests hold the study; and Feasibility 04 is built.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a headline measured on one state's ledger, offered to every reader as if it held on theirs.",
        "disposition": "active",
    },
    {
        "id": 54,
        "title": "Acquire the Oklahoma years before FY2017, and study the long series",
        "why": "Gate G1 measured drift over five years, and every cross-year finding -- agency history decays, payee history transfers, calibration drifts where ranking holds -- rests on four year-on-year moves. The data audit verified the series back to FY2008, under the same licence.",
        "closes": [],
        "unblocks": [],
        "done_when": "FY2008 to FY2016 are held with a checksum on every file; each year's comparability is decided by rules fixed before it was read; the long series is studied apart from the five-year one, which is unchanged; tests hold it; and OKSeries 02 is built.",
        "needs_data": "fetch",
        "effort": "two days",
        "risk_if_skipped": "a retraining interval and an alert threshold set from four year-on-year moves, when the same publisher had published more.",
        "disposition": "active",
    },
    # 3 November 2026: the owner asked for more attractive visualisations in the application --
    # 'Can you design with even more attractive visualizations for the application'.
    {
        "id": 55,
        "title": "Check what each place of the window holds against what it shows",
        "why": "A chart is worth drawing only for a question a reader brings to a place, and only from figures the window already holds. The window says most of what it holds in words, and some of it not at all.",
        "closes": [],
        "unblocks": [56],
        "done_when": "Every place is recorded with what it is asked, what it shows, and what it holds and does not show; the run report's fields the window does not show are read from its own cards; and the check is drawn from real cycles, one of them with its edge measured.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "charts chosen for how they look rather than for what a reader asks, and drawn from figures the window would have to invent.",
        "disposition": "active",
    },
    {
        "id": 56,
        "title": "Design the window's visualisations",
        "why": "What the check found the window holds and does not show has to be designed before it is drawn: a form for each question, the figure every mark draws, colours measured rather than chosen, and the rules every chart keeps.",
        "closes": [],
        "unblocks": [57],
        "done_when": "Every chart answers one question from figures the window already holds, and every rule the catalogue keeps holds; the palette is the one measured for colour-blind separation and contrast; the charts are specified as a part of the design: interface, refusals and tests; wireframes are drawn from the real cycles; the review finds nothing untraced, and every check the design runs passes; Design 07 is built; and the README says what phase D5 designed.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "charts that look attractive and say what the report does not: a figure summed in the window, a second y-scale, a trend scaled to exaggerate, a status in colour alone.",
        "disposition": "active",
    },
    {
        "id": 57,
        "title": "Build the window's visualisations",
        "why": "D5 designs; this draws it -- a view module of the window's own, on the window step 50 built, changing no logic.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every test phase D5 planned is written; and the charts are a view module of their own, and no logic module has changed.",
        "needs_data": "have",
        "effort": "three days",
        "risk_if_skipped": "a design for charts, and a window that still says in words what it could show.",
        "disposition": "active",
    },
    # 6 November 2026: the owner asked for a dark theme and left the other two open decisions to be
    # made for them -- 'A dark theme is needed, i'll let you decide on the other two'.
    {
        "id": 58,
        "title": "Check every colour the window and its charts draw against a dark surface, and decide what was left open",
        "why": "The window's colours and its chart palette were chosen and measured on white. A dark theme has to be measured on its own surface, not flipped; and the two decisions D5 left the owner -- three charts that need a figure no report holds, and closing the design stage -- are now to be made for them.",
        "closes": [],
        "unblocks": [59],
        "done_when": "Both themes' colours are recorded by role, and every pair of text and background passes in each; the charts' dark palette is measured on the dark surface, and the light one measured there and set aside; and the decisions left open after D5 are each made, with why, and none is still the owner's.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a dark window with text it cannot be read in, and charts in colours measured for another surface.",
        "disposition": "active",
    },
    {
        "id": 59,
        "title": "Design the dark theme and the edge at every depth",
        "why": "What the check decided has to be specified before it is built: how the window takes its colours, how it changes theme without losing what is on the screen, and what the cycle measures for the curve and how the window draws it.",
        "closes": [],
        "unblocks": [60],
        "done_when": "The dark theme and the curve are specified in the parts that draw them: interface, rules and planned tests; the owner's decision is recorded in their words, and the delegated one with the words that delegated it; the curve is in the catalogue, and every rule the catalogue keeps holds; the review finds nothing untraced, and every check the design runs passes; Design 08 is built; and the README says what phase D6 designed.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a theme switch that loses a cycle's result, light patches left in a dark window, and a curve read as a promise.",
        "disposition": "active",
    },
    {
        "id": 60,
        "title": "Build the dark theme and the edge at every depth",
        "why": "D6 designs; this builds it -- the window's colours as a view module of their own, the switch, the dark palette, and the cycle measuring its edge at every depth -- changing no frozen module.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every test phase D6 planned is written; and the themes are a view module of their own, and no frozen module has changed.",
        "needs_data": "have",
        "effort": "two days",
        "risk_if_skipped": "a design for a dark theme, and a window still light only.",
        "disposition": "active",
    },
    # 7 November 2026: the owner asked for the gap found in step 60 to be closed here -- 'Do this
    # task here: Build or retire the chart hover read-outs'.
    {
        "id": 61,
        "title": "Build the read-outs Design 07 gave the charts",
        "why": "Design 07 gave every chart but one a read-out on hover. Step 57 built the charts without them and nothing noticed: the rule that a read-out never gates checked only that each chart had one in the design (FL-71).",
        "closes": [],
        "unblocks": [],
        "done_when": "Every chart Design 07 gave a read-out reads its marks out on hover, each read-out its mark's own row of the chart's table; the flaw that left them out is recorded and answered; and no frozen module has changed.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a design that promises read-outs, and charts that show nothing when a reader points at a mark.",
        "disposition": "active",
    },
    # 7 November 2026, after the check of the problem statement: 'check if there exists any methods
    # to solve those and find out various real-time methods to solve them'.
    {
        "id": 62,
        "title": "Find the methods that could solve what the project has not",
        "why": "The check of the problem statement found half of it unsolved: whether working the list gets invoices paid earlier, whether it pays, and whether it holds on a commercial book. Mitigation 01 looked inward, at what the project could do; what exists outside it -- in trials, laws, data catalogues and current practice, the real-time methods among them -- had not been looked for.",
        "closes": [],
        "unblocks": [],
        "done_when": "Every gap the check of the problem statement left has its methods, each with its evidence named and of a stated kind; the real-time methods are named, and what each needs and whether it can start today; the project's own figures are recomputed where a method changes their inputs, by the cost model as it stands; and Methods 01 is published.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the unsolved half stays labelled 'needs a partner' when some of it needs only an application, a build or a reading of what others have measured.",
        "disposition": "active",
    },
    # 7 November 2026, after Methods 01: the owner chose two of its methods to build -- 'build the
    # pre-due reminder list and statutory sums column'.
    {
        "id": 63,
        "title": "Write the reminders before due and the statutory sums beside the list",
        "why": "Methods 01 found a regulator's study in which a reminder the day before the due date cut the share of customers paying a late fee by at least a fifth, and that UK law already gives a supplier a fixed sum and interest on every late invoice; the list said neither (FL-72). Both need only a build, and the owner chose to build them.",
        "closes": [],
        "unblocks": [],
        "done_when": "Beside each list the cycle writes its follow-ups -- the invoices to remind before they fall due, the likeliest to be paid late first, and the overdue ones with the statutory sums the Act gives -- each saying what it rests on and nothing sent; the window shows them as a third view of a cycle's result; the gap is recorded and answered on the owner's decision in their own words; and no frozen module has changed.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "the list's best-evidenced use -- timing a reminder -- and a supplier's statutory right on every late invoice stay with whoever remembers them.",
        "disposition": "active",
    },
    # 10 November 2026: 'Let's concentrate on the AI model, combine all the AI model into one and
    # reconstruct it efficiently' -- with the owner's two choices that day (D-34, D-35).
    {
        "id": 64,
        "title": "Design one assistant over the AI parts, with the predictor as its tool",
        "why": "Four AI parts answer through four entry points, each with its own text handling, its own definition of a right answer, its own sets and its own gate; the chat's fixed rules choose the wrong part for about a quarter of its sealed questions. The predictor, checked on 10 November, is the one part verified on real ledgers.",
        "closes": [],
        "unblocks": [65, 66],
        "done_when": "One assistant is designed -- its requirements, its part, its decisions with the owner's two in their own words, and the flaws it was checked for, each answered -- and Design 09 is published.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a rebuild with nothing written down to hold it to.",
        "disposition": "active",
    },
    {
        "id": 65,
        "title": "Write the one assistant's definition and a fresh sealed set, before any of its code",
        "why": "Phase E4 fixed the order for every AI part: what a correct result is, and the questions that judge it, come before the thing they judge. The parts' own sealed sets were partly seen on 10 November (FL-77), and the owner chose a fresh one.",
        "closes": [],
        "unblocks": [66],
        "done_when": "The one assistant's definition and its fresh sealed set are written, and the set is the one the design fingerprinted; every sealed item is under half the content words of every other set's, on ledgers no development case uses.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a sealed set written after the build, by someone who has seen what it gets right.",
        "disposition": "active",
    },
    {
        "id": 66,
        "title": "Build the one assistant",
        "why": "What D7 designed: one entry point, one text layer, one intent model fitted on every part's development set, one index, the predictor's two skills, and one evaluation.",
        "closes": [],
        "unblocks": [67],
        "done_when": "One assistant answers every message through one entry point, choosing the skill by one intent model fitted on every part's development set, the safety rules kept as rules; and no frozen module has changed.",
        "needs_data": "have",
        "effort": "two days",
        "risk_if_skipped": "a design for one assistant and four entry points still.",
        "disposition": "active",
    },
    {
        "id": 67,
        "title": "Read the fresh sealed set once, and hand over kind by kind",
        "why": "D-35 and D-36: the assistant is judged on cases its build never saw, with the parts answering the same cases beside it, and takes a part's place only where it equals or beats it.",
        "closes": [],
        "unblocks": [],
        "done_when": "The fresh sealed set has been read once, with the parts measured beside the assistant on the same cases; the assistant takes a part's place only on the kinds where it equals or beats it; and what the build and the reading found is recorded and answered, and a change to the code since the reading is said.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a rebuild adopted on its development figures.",
        "disposition": "active",
    },
    {
        "id": 68,
        "title": "Fit the model again on the corrected cases, and read the sealed set a second time",
        "why": "FL-82: the model of round one was fitted on development cases eighteen of which its stage had asked without their ledger. The owner's word of 16 November 2026 -- 'Do all the above', of the list of what was left -- called the second round: the fit changed and nothing else, so that whatever moved could be read as the fit's.",
        "closes": [],
        "unblocks": [],
        "done_when": "The model was fitted again on the corrected cases and the sealed set read a second time, on the owner's word, with round one kept beside it as it was read; and what the two rounds side by side found is recorded and answered -- the case the clock counted right, typed beside the reading with its figures without it -- and no figure of a stage moves with the clock.",
        "needs_data": "have",
        "effort": "a day",
        "risk_if_skipped": "a model known to be fitted on wrongly asked cases, kept because fitting it again was never called.",
        "disposition": "active",
    },
]

REMOVED = [
    {
        "title": "Exponentially-weighted payer history",
        "reason": "Built, leak-tested and measured in Audit 02 (S-1). Mean absolute segment gap 0.048 as built against 0.052 with the feature added, and the two segments it was meant to fix are unchanged.",
    },
    {
        "title": "Trend-stratified calibration",
        "reason": "Tested as the alternative in the same experiment: 0.047, indistinguishable from noise, and aggregate calibration slightly worse.",
    },
]

# ---------------------------------------------------------------- the data audit
DATA_HAVE = [
    {
        "key": "uk_ppr",
        "name": "UK payment practices register",
        "grain": "company-period",
        "answers": "Does payer behaviour persist? What moves it -- terms, codes, observation?",
        "cannot": "Anything per invoice. No invoice, no due date, no amount.",
    },
    {
        "key": "au_ptrs",
        "name": "Australian Payment Times register",
        "grain": "entity-period",
        "answers": "Do the UK findings replicate in another country and scheme? Are small suppliers paid later?",
        "cannot": "Anything per invoice. Small-business payments only.",
    },
    {
        "key": "us_ap",
        "name": "Oklahoma vendor payments",
        "grain": "invoice",
        "answers": "Can invoices be ranked before they fall due, on real data? Calibration, drift, unseen payers.",
        "cannot": "Agreed terms (so the due date is assumed), disputes, credit limits, any contact history. Payments by a state government, and a third of the payees are withheld and appear to be individuals.",
    },
    {
        "key": "ibm_ar",
        "name": "IBM accounts-receivable sample",
        "grain": "invoice",
        "answers": "The modelling pattern end to end, with a real due date and a dispute flag.",
        "cannot": "Any effect size. 2,466 rows, one term length, demonstration data.",
    },
]

DATA_CANDIDATES = [
    {
        "source": "Oklahoma vendor payments, FY2008-FY2027",
        "status": "VERIFIED AVAILABLE",
        "licence": "Creative Commons Attribution",
        "grain": "invoice",
        "checked": "FY2023 July file read directly: INVOICE_DT, PYMNT_DT, CANCEL_DT, VOUCHER_ID, VOUCHER_STYLE, PYMNT_AMT all present. Column names and date format differ from FY2019 (AGENCYNBR/VENDOR_NAME rather than BUSINESS_UNIT/NAME1; 7/11/2022 0:00 rather than 11-JUL-2022), and the files are monthly rather than quarterly.",
        "would_answer": "Real base-rate drift over years, the right recalibration cadence, retraining interval, genuine new-payer cohorts, and a long-series real-data regression test.",
        "caveat": "The voucher-style mix has moved: journal vouchers were 1.3 % of FY2019 Q1 lines and 45 % of the FY2023 sample, so comparability across years has to be established rather than assumed. The withheld-payee share also differs by year (26 % in FY2019 Q1, 13 % in the FY2023 sample).",
        "recommendation": "Acquire. This is the highest-value step available without a partner.",
    },
    {
        "source": "New Zealand Business Payment Practices register",
        "status": "REGIME LIVE, EXPORT UNCONFIRMED",
        "licence": "not yet established",
        "grain": "entity-period",
        "checked": "The Business Payment Practices Act 2023 regime is in force: entities above NZ$33 m revenue and NZ$10 m third-party spend disclose every six months, first disclosures due 31 March 2025, published on a searchable MBIE register. Whether a bulk export exists was not confirmed -- the register URL returned 404 to an unauthenticated fetch.",
        "would_answer": "A third independent replication of persistence and of the terms effect, in a third jurisdiction.",
        "caveat": "Same grain limitation as the UK and Australian registers: company-period aggregates, not invoices. Only two or three disclosure periods exist so far, so persistence can barely be measured yet.",
        "recommendation": "Check the live register for an export. Low cost, modest value: it would be a third confirmation of something already shown twice.",
    },
    {
        "source": "San Francisco vendor payments (vouchers)",
        "status": "VERIFIED UNUSABLE",
        "licence": "Open Data Commons Public Domain Dedication",
        "grain": "voucher",
        "checked": "Column metadata read from the portal API: 8,183,420 rows and 32 columns, and not one of them is a date except the fiscal year and the load timestamp. No invoice date, no payment date.",
        "would_answer": "Nothing. Lateness needs two dates and this has neither.",
        "caveat": "Worth recording precisely because it looks ideal on size and licence.",
        "recommendation": "Reject.",
    },
    {
        "source": "Other government 'checkbook' portals (Houston, Iowa, New York, Delaware, Milwaukee, Vermont)",
        "status": "TWO VERIFIED UNUSABLE, FOUR UNCHECKED",
        "licence": "various open",
        "grain": "payment",
        "checked": "Spot-checked on 19 October 2026 against the publishers' own metadata. Delaware's state checkbook publishes a check date only; Vermont's vendor payments a quarter-ending date only. Neither can measure lateness. Houston, Iowa, New York and Milwaukee were not checked, because the same search found better.",
        "would_answer": "Nothing, for the two checked.",
        "caveat": "The audit's 'low prospect' was right about these two and wrong about the category: the search that confirmed it found three that work.",
        "recommendation": "Reject Delaware and Vermont. See the municipal checkbooks below.",
    },
    {
        "source": "Municipal checkbooks with invoice and payment dates (Los Angeles, Fulton County GA, Baton Rouge)",
        "status": "VERIFIED AVAILABLE",
        "licence": "CC BY 4.0 (Los Angeles, Fulton County); Public Domain (Baton Rouge)",
        "grain": "invoice line, grouped to invoice on the publisher's server",
        "checked": "19 October 2026, by the publishers' field definitions and by Feasibility 02 on 1,177,058 invoices: an invoice date and a payment date on every source, a stable vendor code in Los Angeles and Fulton County, a vendor name only in Baton Rouge, and agreed due dates in two of Los Angeles's three systems.",
        "would_answer": "A second, third and fourth real invoice-level ledger -- what step 15's last clause was waiting on a partner for -- and, in Los Angeles, the first lateness measured against agreed terms.",
        "caveat": "All three are government payers, so they widen the evidence across public payers and close nothing about commercial trade credit (F-6). All three are payment records and carry the selection Oklahoma's do. LADWP's due dates are a system default and are not terms.",
        "recommendation": "Use. Feasibility 02 is the study; the full Los Angeles archive is a separate decision.",
    },
    {
        "source": "Swedish payment-time reporting (Bolagsverket)",
        "status": "UNVERIFIED",
        "licence": "unknown",
        "grain": "company-period",
        "checked": "Companies with 250 or more employees report payment times for purchases from smaller companies. Whether the filings are published as a reusable register was not established.",
        "would_answer": "A fourth jurisdiction, if published.",
        "caveat": "Likely Swedish-language and possibly not published as open data.",
        "recommendation": "Park unless a European comparison becomes important.",
    },
    {
        "source": "Commercial trade-credit data (payment-behaviour scores from credit bureaux)",
        "status": "NOT FREE",
        "licence": "commercial",
        "grain": "company",
        "checked": "Not pursued: paid, and licence terms would restrict publishing results.",
        "would_answer": "An external prior for a payer with no history -- exactly the gap in step 3.",
        "caveat": "Cost, and a licence that may forbid reporting what the project is for.",
        "recommendation": "Only via a partner who already subscribes.",
    },
]

PARTNER_FIELDS = [
    (
        "invoice id, payer id, issue date, agreed due date, amount, currency",
        "have equivalents",
        "The minimum to rebuild everything already built, with a real due date instead of an assumed one.",
    ),
    (
        "settlement date and amount, part-payments, credit notes, write-offs",
        "have equivalents",
        "The label, and the write-off horizon.",
    ),
    (
        "agreed payment terms per customer and per invoice",
        "Los Angeles only (FMS and Harbor ERP due dates; a government payer's terms)",
        "Terms are the strongest lever found in both registers, and Oklahoma does not publish them. Corrected 19 October: Feasibility 02 found agreed due dates in two of Los Angeles's three systems.",
    ),
    (
        "dispute raised, dispute reason, dispute resolved date",
        "IBM has a flag only",
        "Disputes double the late rate. A reason code is what would distinguish a process failure from a pretext.",
    ),
    (
        "contact events: reminder sent, call made, escalation, promise to pay",
        "MISSING everywhere",
        "The only way to answer S-7 -- whether chasing changes the payment date. No public dataset records it.",
    ),
    (
        "credit limit, credit hold, order block",
        "MISSING everywhere",
        "Turns a prediction into an action that is already available to the business.",
    ),
    (
        "purchase order present, goods-receipt date, invoice-approval date",
        "partial: a purchase-order number in Oklahoma; approval and receipt dates missing everywhere",
        "Separates the payer's deliberate delay from the buyer's own approval backlog, which Behaviour 01 could not distinguish. Corrected 19 October: Oklahoma's raw files carry a PO_ID the loader never read, on about a third of invoices. The two dates that would make the split are still missing everywhere.",
    ),
    (
        "customer size, sector, relationship start date",
        "partial",
        "The size and relationship effects measured in the registers could be tested at invoice level.",
    ),
]


def sh(*args) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def history() -> list[dict]:
    log = sh("log", "--reverse", "--date=short", "--pretty=format:%h|%ad|%s")
    out = []
    for line in log.splitlines():
        h, d, subject = line.split("|", 2)
        stat = sh("show", "--shortstat", "--oneline", h).splitlines()[-1]
        files = int(re.search(r"(\d+) files? changed", stat).group(1)) if "file" in stat else 0
        ins = int(m.group(1)) if (m := re.search(r"(\d+) insertion", stat)) else 0
        dele = int(m.group(1)) if (m := re.search(r"(\d+) deletion", stat)) else 0
        note = next((v for k, v in RELEASE_NOTES.items() if subject.startswith(k)), {})
        out.append(
            {
                "commit": h,
                "date": d,
                "subject": subject,
                "files_changed": files,
                "insertions": ins,
                "deletions": dele,
                **note,
            }
        )
    return out


def inventory() -> dict:
    builders = PROJECT_ROOT / "scripts" / "documents"

    def count_py(d, skip=None):
        return sorted(
            p.name
            for p in (PROJECT_ROOT / d).rglob("*.py")
            if "__pycache__" not in str(p) and not (skip and skip in p.parents)
        )

    tests = {}
    for d in (PROJECT_ROOT / "tests", ROOT / "Dependencies" / "tests"):
        for f in sorted(d.rglob("test_*.py")):
            tests[f.name] = len(re.findall(r"^def test_", f.read_text(encoding="utf-8"), re.M))
    pkg = [
        str(p.relative_to(PROJECT_ROOT / "src" / "shironeko")).replace("\\", "/")
        for p in (PROJECT_ROOT / "src" / "shironeko").rglob("*.py")
        if "__pycache__" not in str(p) and p.name != "__init__.py"
    ]
    # test functions and collected tests differ: the document-builder test is parametrised
    collected = None
    try:
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                str(PROJECT_ROOT / "tests"),
                str(ROOT / "Dependencies" / "tests"),
                "-q",
                "--collect-only",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=600,
        )
        # pytest -q --collect-only prints one "<file>: <n>" line per test file
        per_file = re.findall(r"^.+\.py: (\d+)$", p.stdout, re.M)
        if per_file:
            collected = sum(int(x) for x in per_file)
    except Exception:  # noqa: BLE001 -- the count is informational
        pass
    return {
        "package_modules": sorted(pkg),
        "scripts": count_py("scripts", skip=builders),
        "document_builders": [n for n in count_py("scripts/documents") if n.startswith("build_")],
        "documents": sorted(p.name for p in (PROJECT_ROOT / "docs").rglob("*.docx")),
        "tests_by_file": tests,
        "test_functions": sum(tests.values()),
        "tests_collected": collected,
        "figures": len(list((PROJECT_ROOT / "reports" / "figures" / "b2b7").rglob("*.png"))),
    }


def measured_steps() -> list[dict]:
    """The steps, with status measured from the repository rather than typed.

    Audit 03 (V-2) found five of these ten complete and every one of them still marked open.
    The status had to be remembered, so it was not. ``disposition`` is what remains typed --
    active, deferred, partner-gated -- because that is a decision rather than an observation,
    and a decision does not go stale on its own.
    """
    measured = step_status()
    out = []
    for s in STEPS:
        m = measured[s["id"]]
        out.append(
            {
                **s,
                "status": m["status"],
                "status_is": "measured from the repository by shironeko.progress",
                "done_when_clauses": m["clauses"],
                "unmet": m["unmet"],
                "phase": m["phase"],
                "blocked_because": m["blocked"],
                "retired_because": m.get("retired", ""),
            }
        )
    return out


def state() -> dict:
    def rd(name):
        p = OUT / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    res, sol, aud, au = (
        rd("studies/results.json"),
        rd("solution/solution.json"),
        rd("audits/audit2.json"),
        rd("studies/au.json"),
    )
    man = json.loads((RAW_DATA / "b2b7" / "MANIFEST.json").read_text(encoding="utf-8"))
    ds = {}
    for k, v in man["datasets"].items():
        ds[k] = {
            "licence": v["licence"].split(".")[0],
            "rows": sum(f.get("rows") or 0 for f in v["files"]),
            "bytes": sum(f.get("bytes") or 0 for f in v["files"]),
            "grain": v["grain"].split(":")[0],
        }
    reg = aud.get("register", {})
    # The series arrived in phase A2 and the state block went on counting one fiscal year
    # (Audit 03, X-6). ``ok_invoices`` stays the year the AUC was measured on -- re-scoping it
    # to the series while leaving ``ok_auc`` alone would have made the pair say something false.
    drift = rd("studies/drift.json")
    sm = RAW_DATA / "b2b7" / "us_ap_series" / "MANIFEST.json"
    series_man = json.loads(sm.read_text(encoding="utf-8")) if sm.exists() else {}
    series_bytes = int(series_man.get("bytes") or 0)
    series = {
        "fiscal_years": series_man.get("comparable_years", []),
        "invoices": sum(y["invoices"] for y in drift.get("per_year", [])),
        "bytes": series_bytes,
        "files": len(series_man.get("files", [])),
        "late45_min": drift.get("drift", {}).get("late45_min"),
        "late45_max": drift.get("drift", {}).get("late45_max"),
    }
    decay = drift.get("decay_by_model_age_years", {}).get("auc", {})
    return {
        "datasets": ds,
        "series": series,
        "raw_bytes_total": sum(d["bytes"] for d in ds.values()) + series_bytes,
        "ok_invoices": res.get("ok", {}).get("invoices"),
        "ok_invoices_scope": "FY2019 only -- the year ok_auc was measured on",
        "ok_invoices_series": series["invoices"],
        "ok_auc": aud.get("d1", {}).get("auc_after_fix"),
        "ok_auc_scope": "within one fiscal year",
        "ok_auc_one_year_later": (decay.get("1") or {}).get("mean_auc"),
        "uk_persistence": res.get("uk", {}).get("persistence_corr_late"),
        "au_persistence": au.get("persistence_corr_pct30"),
        "solution_auc": sol.get("test", {}).get("auc"),
        "solution_ece": sol.get("test", {}).get("ece_calibrated"),
        "worklist_capture": sol.get("worklist", {}).get("top20_of_not_yet_due_late_value_captured"),
        "worklist_capture_amount_first": sol.get("worklist", {}).get(
            "top20_amount_first_late_value_captured"
        ),
        "audit_register": reg,
        "audit_confirmed": sum(1 for v in reg.values() if v["verdict"] == "CONFIRMED"),
        "audit_not_confirmed": sum(1 for v in reg.values() if v["verdict"] == "NOT CONFIRMED"),
        "unseen_payer_cost_auc": aud.get("f2", {}).get("auc_cost_of_unseen_payer"),
        "unseen_payer_auc": aud.get("f2", {}).get("auc_unseen_payers"),
        "known_payer_auc": aud.get("f2", {}).get("auc_seen_payers"),
        "share_known_payer": aud.get("f2", {}).get("share_test_rows_with_payer_history"),
        "masked": aud.get("d1", {}),
        "drift_stress": sol.get("drift_stress", {}),
        "calibration_refresh": sol.get("calibration_refresh", {}),
    }


def main() -> None:
    doc = {
        "generated": str(date.today()),
        "history": history(),
        "corrections": CORRECTIONS,
        "inventory": inventory(),
        "state": state(),
        "steps": measured_steps(),
        "removed": REMOVED,
        "data_have": DATA_HAVE,
        "data_candidates": DATA_CANDIDATES,
        "partner_fields": [
            {"fields": a, "availability": b, "why": c} for a, b, c in PARTNER_FIELDS
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "plans" / "roadmap.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    st = doc["state"]
    print(f"releases: {len(doc['history'])}   corrections: {len(CORRECTIONS)}")
    done = [s["id"] for s in doc["steps"] if s["status"] == "done"]
    print(f"steps: {len(STEPS)} ({len(done)} measured done: {done})")
    print(
        f"tests: {doc['inventory']['test_functions']} functions, {doc['inventory']['tests_collected']} collected   documents: {len(doc['inventory']['documents'])}"
    )
    print(f"audit: {st['audit_confirmed']} confirmed, {st['audit_not_confirmed']} not confirmed")
    print(f"data candidates: {len(DATA_CANDIDATES)}   partner field groups: {len(PARTNER_FIELDS)}")
    print(f"wrote {OUT / 'plans' / 'roadmap.json'}")


if __name__ == "__main__":
    main()
