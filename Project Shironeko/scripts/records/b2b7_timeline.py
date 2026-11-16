# ruff: noqa: E501
"""Assemble reports/b2b7/records/timeline.json: the project as a chronology.

Roadmap 01 records the change history by release and looks forward. This looks backward and
by date: every decision, acquisition, finding and correction in the order it happened, with
what prompted it and what came out of it. Written because the project's own audits twice
found that a conclusion had moved while the document stating it had not, and a chronology is
the cheapest way to see when a number was true.

Dates and sizes are read from git and from the manifest. The event register is carried here
as versioned data and keyed to those dates, so an event cannot claim a date git disagrees
with -- the builder checks exactly that.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/records/b2b7_timeline.py"
"""

from __future__ import annotations

import json
import subprocess
from datetime import date, datetime

from shironeko.paths import PROJECT_ROOT, RAW_DATA, REPORTS

OUT = REPORTS / "b2b7"
ROOT = PROJECT_ROOT.parent

# kind: decision | data | build | finding | correction | release
#
# Dates are the dates the repository can evidence: a commit, or a manifest download date.
# Three events first written against 19 September were moved to the 20th, the date of the
# commit that recorded them -- the work happened between the 18th acquisition and that
# commit, and the 19th was an inference. The check at the bottom of this file is what
# caught it, and it stays: a timeline whose dates cannot be checked is the problem this
# document exists to solve.
# "evidence" names where the claim can be checked. "cost" is what it took, where that is known.
EVENTS = [
    {
        "date": "2026-09-17",
        "kind": "decision",
        "title": "Work isolated to one workspace, and the language fixed",
        "what": "All work confined to D:\\Stark_Code, leaving an older tree untouched. Python chosen and pinned to 3.13 (not 3.14, where ML wheel coverage was still patchy), with every dependency in a virtualenv inside Dependencies/.",
        "outcome": "A layered dependency manifest and a 181-package lock. The full ML stack was installed deliberately: deep learning and NLP included, because the topic had not been chosen yet.",
        "evidence": "Dependencies/README.md, commit 00d2fae",
    },
    {
        "date": "2026-09-17",
        "kind": "build",
        "title": "Project Shironeko skeleton",
        "what": "A conventional ML layout with one rule enforced from the first commit: canonical paths in shironeko.paths, imported everywhere, never relative.",
        "outcome": "Nineteen environment guardrail tests and three path tests. The path rule held for the whole project; nothing ever broke from a working-directory change.",
        "evidence": "src/shironeko/paths.py, tests/library/test_paths.py",
    },
    {
        "date": "2026-09-18",
        "kind": "decision",
        "title": "A private repository, with the workspace as its base",
        "what": "GitHub authorised and a private repository created, loose ends cleaned up first.",
        "outcome": "Raw data excluded from version control from the start; only the manifest is committed. That decision held through 505 MB of acquisitions.",
        "evidence": ".gitignore, data/raw/b2b7/MANIFEST.json",
    },
    {
        "date": "2026-09-18",
        "kind": "finding",
        "title": "Pain points researched from primary sources, then re-ranked by effect",
        "what": "B2B and B2C pain points gathered from primary sources rather than summaries, 22 machine-learning ideas scored, then re-ranked by the effect of solving them rather than by how interesting they were to build. A biased and an unbiased pass, and the transition between them, were written out rather than merged.",
        "outcome": "Late payment reached the top tier on evidence. One criterion in that framework -- penalising ideas whose value can only be shown in a live test -- was applied to the consumer ideas and not to the one chosen, which Audit 02 would find fourteen days later as S-7.",
        "evidence": "Brainstorm 01, Analysis 01",
    },
    {
        "date": "2026-09-18",
        "kind": "decision",
        "title": "B2B-7 chosen: which invoices will be paid late",
        "what": "The owner chose invoice-overdue prediction and collections prioritisation from the top tier.",
        "outcome": "Everything after this point is one problem, which is why the corrections compound into a usable answer rather than scattering.",
        "evidence": "Feasibility 01",
    },
    {
        "date": "2026-09-18",
        "kind": "data",
        "title": "Three datasets acquired",
        "what": "UK statutory payment-practices register (114,986 company-period reports, Open Government Licence), Oklahoma state vendor payments FY2019 (1.17 million payment lines, Creative Commons Attribution), and the IBM accounts-receivable sample (2,466 invoices, demonstration data).",
        "outcome": "480 MB, none of it committed. The UK register gives real payer behaviour at scale; Oklahoma gives real invoices; IBM gives a real due date and a dispute flag. No source is an invoice-level commercial B2B ledger, and that gap is still open.",
        "evidence": "MANIFEST.json with a SHA-256 per file",
    },
    {
        "date": "2026-09-20",
        "kind": "finding",
        "title": "The core assumption holds: payers repeat themselves",
        "what": "A payer's lateness correlated with its own lateness in the next period, across 95,899 UK company-periods.",
        "outcome": "0.86. The worst quartile pays 53 % of invoices late next period; the best 3 %. This was the one assumption that could have ended the project, and it was never the weak link.",
        "evidence": "Feasibility 01, Test 1",
    },
    {
        "date": "2026-09-20",
        "kind": "correction",
        "title": "Validation caught two data defects on its first run",
        "what": "Pandera schemas were added to every loader. The first run rejected Oklahoma voucher identifiers read as a mix of integers and strings with leading zeros, and a supplier name carrying trailing whitespace.",
        "outcome": "Vendor count moved 61,259 to 61,258 and every headline metric by at most 0.002. Small, but it established that validation was load-bearing rather than decorative -- and the same loader would later hide a much larger defect.",
        "evidence": "Audit 01, data issue register",
    },
    {
        "date": "2026-09-20",
        "kind": "correction",
        "title": "A finding withdrawn: invoice-weighted deciles reversed its sign",
        "what": "The 'small suppliers are paid later' result was computed with one row per invoice. Three payees held 34.5 % of all invoices.",
        "outcome": "Recomputed with one row per supplier of at least ten invoices, the finding reversed and was withdrawn. Thirteen days later the masked-payee defect would explain where most of that concentration came from.",
        "evidence": "Audit 01",
    },
    {
        "date": "2026-09-20",
        "kind": "build",
        "title": "Feasibility, behaviour and audit, in one release",
        "what": "Validated loaders, known-at-time features with property-based leakage tests, the feasibility analysis, the payer psychology matrix (twelve mechanisms), the audit registers, and the hardening pass that answers each methodological loophole with a standard tool.",
        "outcome": "10,574 lines. Invoices can be ranked before they fall due on real data. The behavioural mechanisms that held were structural -- weak penalties, long terms, invoice size, being observed; the ones needing day-to-day cunning did not appear.",
        "evidence": "commit 8f86d32",
    },
    {
        "date": "2026-09-20",
        "kind": "correction",
        "title": "'Payment codes work' turned out to be mostly selection",
        "what": "Code signatories pay late on a median 12 % of invoices against 21 % for others. A difference-in-differences design around the July 2021 reform asked how much of that the reform itself caused.",
        "outcome": "-2.41 points (SE 0.53), against a raw gap of 8. Better payers sign codes. The headline overstated the causal effect roughly threefold, and the narrative in Behaviour 01 still carries the old reading -- the oldest open item in the project.",
        "evidence": "Audit 01, H7; hardening.json",
    },
    {
        "date": "2026-09-20",
        "kind": "correction",
        "title": "A frame that failed validation was being cached as valid",
        "what": "Every loader wrote its parquet cache before running its schema, so a rejected frame could be served from cache on the next run.",
        "outcome": "Validation moved before caching in every loader. The bug class is the dangerous kind: it makes a safety check pass by skipping it.",
        "evidence": "Audit 01; data/loaders.py",
    },
    {
        "date": "2026-09-20",
        "kind": "data",
        "title": "Australian register acquired, on the owner's acceptance of its terms",
        "what": "The Payment Times Reports Register (84,456 reports, 12,928 entities, CC BY 4.0), after the owner accepted the publisher's terms of use. Two report formats harmonised by one loader. Validation immediately caught a reported payment term of 611 days, and 18,424 periods with empty payment-time bins were excluded.",
        "outcome": "Persistence 0.87 in a second country and a second scheme. Terms are the lever again: 30-day terms give 83 % paid within 30 days, over-60-day terms 40 %. Being watched works again: 71 % at an entity's first report, 78 % by its tenth.",
        "evidence": "au.json; Feasibility 01",
    },
    {
        "date": "2026-09-20",
        "kind": "build",
        "title": "Solution v0.1, end to end",
        "what": "A synthetic B2B ledger calibrated to what the registers measure, 23 known-at-time ledger features, a calibrated classifier with a days-late regressor and per-invoice reasons, and the ranked collections work list. About ten seconds end to end.",
        "outcome": "On unseen months AUC 0.79 and the top fifth of the list capturing 85 % of eventually-late value against 80 % for largest-first. Two CI failures on the way: the environment tests needed the full stack, and the document builds needed the figures committed.",
        "evidence": "commit 95537de; solution.json",
    },
    {
        "date": "2026-10-02",
        "kind": "finding",
        "title": "Audit 02: the verdict and the plan put to the test",
        "what": "Fourteen suspicions about the feasibility verdict and the roadmap, each written as a claim that could fail and then run as an experiment on real data wherever real data could carry it.",
        "outcome": "Eleven confirmed, three did not. The verdict survived: the work list beats ordering by invoice size by 5.5 points of late-value capture, interval excluding zero, on real data.",
        "evidence": "Audit 02; audit2.json",
    },
    {
        "date": "2026-10-02",
        "kind": "correction",
        "title": "The shipped calibration step was making calibration worse",
        "what": "On real data the top decile of the list predicted 53 % late where 41 % were. The isotonic calibrator was fitted on the tail of the training period, which still carried the old base rate, so as the real rate fell by a fifth the calibrator pushed scores further up -- to a 23-point over-statement, worse than no calibration at all.",
        "outcome": "Fixed the same day. recalibrate() refits on a matured cohort, set_prior() corrects for a known rate with no labels, both monotone so a work list never reorders. A drift stress test now induces the shift on every run.",
        "evidence": "Audit 02, F-1; models/late_payment.py",
    },
    {
        "date": "2026-10-02",
        "kind": "correction",
        "title": "A cohort of settled invoices reads low, and nearly shipped that way",
        "what": "The first recalibration cohort was 'everything that has settled', which conditions on the outcome: the slow payers are still open. It measured a late rate of 0.209 against a true 0.290.",
        "outcome": "Caught before the commit. The cohort is now aged past a maturity horizon taken from the settlement curve -- 60 days covers 98.4 % -- and an invoice still unpaid past it counts as late.",
        "evidence": "scripts/solution/solution_run.py; solution.json calibration_refresh",
    },
    {
        "date": "2026-10-02",
        "kind": "finding",
        "title": "The next step on the roadmap was built, measured, and deleted",
        "what": "Exponentially-weighted payer history was the item recommended first. It was implemented with a leakage test, and measured against the per-segment calibration gap it was meant to close. So was a second candidate, trend-stratified calibration.",
        "outcome": "Mean absolute segment gap 0.048 as built, 0.052 with recency weighting, 0.047 stratified. Neither works. The two segments that matter survive both, so the gap is a limit of the ledger's columns on segments that are an artefact of generated data. Both removed, with the measurement kept so neither is proposed again.",
        "evidence": "Audit 02, S-1",
    },
    {
        "date": "2026-10-02",
        "kind": "correction",
        "title": "A third of the Oklahoma ledger shared one payee key",
        "what": "Found while auditing what further data the project needs, not while auditing the model. Oklahoma withholds some payee names as 'Protected Information'. Keyed on the name as published, 267,115 invoices -- 31.3 % of the ledger, 33 % of its value -- formed one pseudo-payee nineteen times the size of the largest real one, and each inherited a payer history averaged over unrelated payees.",
        "outcome": "The ranking survived: AUC 0.813 to 0.811. Three figures published the day before did not. Known-payer share 94.6 % to 62.8 %; the cost of an unseen payer 5.1 to 2.1 AUC points; and unseen payers turned out to pay better, not twice as badly. Audit 02's F-2 flipped to not confirmed. A contract test now forbids any payer key from holding more than 5 % of invoices.",
        "evidence": "Audit 02, D-1; data/loaders.py",
    },
    {
        "date": "2026-10-02",
        "kind": "build",
        "title": "Roadmap 01, and the data audit behind it",
        "what": "The change record read from git, ten remaining steps each with what finishes it, and an audit of the data requirement: what the four sources can and cannot answer, what each step needs, and six candidate sources checked against the publishers' own files.",
        "outcome": "Oklahoma publishes FY2008-FY2027 at invoice level under the same licence and the project uses one year -- verified, and the highest-value step available without a partner. San Francisco's 8.18 million vendor payments were verified unusable: no date column but the fiscal year. Three field groups a partner would need exist nowhere public at any price: agreed terms per invoice, contact events, and credit-control state.",
        "evidence": "Roadmap 01; roadmap.json",
    },
    {
        "date": "2026-10-02",
        "kind": "decision",
        "title": "The repository pruned, and the stack cut to what it imports",
        "what": "An audit of every import found that torch, torchvision, transformers, tokenizers, datasets, sentence-transformers, nltk, xgboost, catboost, seaborn, tqdm, black, mypy and the Jupyter stack were never used -- the full ML stack chosen in September for a topic not yet known, which turned out to be tabular. Removed, along with a regenerated 573 KB work list that was the largest file in the repository, a config template nothing read, two packages holding only docstrings, and four directories nothing wrote to.",
        "outcome": "Environment 1.98 GiB and 181 packages to 0.58 GiB and 53. CI dropped its PyTorch CPU-index step. One trap found doing it: pip uninstall leaves an empty directory that Python still imports as a namespace package, so `import torch` succeeded and returned nothing -- which is why the virtualenv is rebuilt rather than uninstalled from, and why a test now asserts each pruned package does not import.",
        "evidence": "Dependencies/README.md; Dependencies/tests/test_environment.py",
    },
    {
        "date": "2026-10-02",
        "kind": "build",
        "title": "Phase A1: the two corrections, and an evidence folder for the data behind them",
        "what": "Roadmap 02 put the corrections first because they were wrong in print. Behaviour 01's M10 was rebuilt from hardening.json -- the builder had never imported it, which is why a difference-in-differences correction sat unpublished for twelve days -- and the work list learned to say which kind of number each row carries: a `basis` column reading prediction or prior, a `known_payer` flag, and payers with fewer than three settled invoices routed to a credit-control rule instead of a score their history cannot support.",
        "outcome": "M10 reclassified as selection-dominated with a small causal component, 2.4 points of the raw gap. Roadmap steps 9 and 3 finished. An evidence folder was published alongside: sha256 over all 529.7 MB of raw input, a profile per dataset, and three licensed 25-row extracts. The IBM extract was withheld, because the project's own manifest classifies that source as no-redistribution and an evidence folder that breaks its own licence terms is not evidence.",
        "evidence": "commit 32669e0; evidence/VERIFICATION.md",
    },
    {
        "date": "2026-10-03",
        "kind": "data",
        "title": "Phase A2: five fiscal years, and the disqualification of a sixth",
        "what": "Oklahoma publishes the same ledger back to FY2008. Twenty-eight files and 2.18 GB were acquired for FY2017, FY2018, FY2020, FY2021, joining the FY2019 already held, for 4,190,792 invoices. Two published layouts had to be harmonised -- a 29-column quarterly export with d-b-Y dates to FY2019, a 51-column annual one with m/d/Y after it -- behind a guard that tells a wrong layout map from an unparseable date and raises on the first rather than dropping rows. FY2022 was downloaded and then excluded on inspection: three of its twelve months are partial stubs and one is a differently generated export with title-case headers, a BOM and ISO dates.",
        "outcome": "The premise holds and the headline does not transfer. The late rate runs 11.84 % to 14.61 % over the five years, peaking in FY2020. A model scored on its own year reaches 0.833 AUC and 0.698 a year later, then stops falling -- a step, not a slope. Decomposed: agency history loses 0.195 AUC across a year while payee history loses 0.054, which is the opposite of what the identifier overlap suggests, since every agency recurs and only 86 % of payees do. An honest cross-year expectation is about 0.70, not 0.811.",
        "evidence": "commit 19a2a90; drift.json; data/raw/b2b7/us_ap_series/MANIFEST.json",
    },
    {
        "date": "2026-10-03",
        "kind": "correction",
        "title": "The withheld-payee key collided across fiscal years",
        "what": "The D-1 fix gave each withheld payee a key built from its business unit and voucher id. Across a multi-year series that key stopped being unique: Oklahoma reuses voucher ids between fiscal years, and eleven pairs of unrelated invoices fused again.",
        "outcome": "The key now carries the fiscal year. Found by running the single-year fix over five years, which is the cheapest kind of test there is -- the same fix, more data.",
        "evidence": "data/loaders.py, load_ok_series",
    },
    {
        "date": "2026-10-03",
        "kind": "build",
        "title": "Phase A3: a monitor whose thresholds are measurements, and CI that tests real data",
        "what": "Five per-retrain checks, each threshold loaded from the drift analysis at runtime so the code and the evidence cannot diverge: base rate against the rate the model was calibrated at, prediction PSI, realised top-decile calibration, model age, and feature PSI reported with payee kept apart from agency. Then the monitor was walked over the five years its thresholds came from, because a monitor never tried on a known history is one nobody should trust.",
        "outcome": "Quiet on its own held-out year (AUC 0.814, all four checks ok) and loud from FY2019 onward, where A2 independently measured the movement. One operationally useful finding: realised calibration alarms a full year before the base-rate check, so it is the earliest of the three signals. Alongside it, a committed 67,820-invoice fixture cut through the real loader with salted-hash identifiers and a two-sided metric band -- a floor catching regression, a ceiling catching a leaked label -- took the real-data tests running in CI from none to seven.",
        "evidence": "commit 9666ab2; Runbook 01; monitor.json",
    },
    {
        "date": "2026-10-03",
        "kind": "finding",
        "title": "Audit 03: the registers had stopped telling the truth",
        "what": "An audit of the project's account of itself rather than of its measurements. Twelve claims about the registers, the documents and the README, each written so the repository could refute it.",
        "outcome": "Eleven confirmed. Five of the roadmap's ten steps were finished and all five were still marked open, because status was a string somebody had to remember to change. The evidence folder covered 19.6 % of the data the project holds and none of the series every finding since A1 rests on. The five-year study had no document. Four smaller defects in print, including a shipped JSON file that named a different training year from the one it recorded using. Status is now measured from the repository, and the scheduler no longer re-books work that is done.",
        "evidence": "Audit 03; audit3.json; src/shironeko/progress.py",
    },
    {
        "date": "2026-10-04",
        "kind": "finding",
        "title": "Phase A4: the gate that was meant to be failable, and what it caught instead",
        "what": "The cost model behind the work list, with nine named assumptions, each ranged and varied, and gate G2 answered on the cross-year edge rather than the within-year one. A first pass found the edge turning slightly negative a year after training and concluded the commercial case was dead. A second check held the trees fixed and varied only the calibrator.",
        "outcome": "The edge loss is calibration drift, not ranking decay, and it is fully recoverable: the same trees score -0.012 stale and +0.015 recalibrated, with AUC identical to three decimals, because the list orders by probability times amount and a monotone recalibration moves the scale without touching the ranking. G2 came out split. The cash case fails everywhere -- one chase pays for itself only above a GBP 6,387 invoice, against medians of GBP 237 and GBP 2,520 -- and the capacity case pays above roughly 290,000 invoices a year, with a 240,000 to 430,000 spread across the three year pairs. One correction found on the way out: the first reading took the curve crossing off a 1 % grid, which quantised it and understated the saving by more than a factor of two. The project is a collector-time product for high-volume payables, not a working-capital product, and the monitoring built in A3 is not hygiene around it but the thing that keeps the edge positive.",
        "evidence": "Costcase 01; cost.json; src/shironeko/economics.py",
    },
    {
        "date": "2026-10-05",
        "kind": "finding",
        "title": "Phase A5 finished Track A, and the tuning result went the other way",
        "what": "Step 10 is titled after four tools and its done_when names four capabilities, so the capabilities were built and each tool was made to earn its place against a measurement. Building the search turned up something that had to be fixed first: the Oklahoma model was copy-pasted into three scripts with nothing checking they agreed, so there was no single definition to tune. The search was then scored on a rolling-origin objective -- train on the past, score on the future -- rather than one cutoff, because Audit 01 had already measured AUC moving 0.807 to 0.816 across five cutoffs of the same year.",
        "outcome": "The expectation written down going in was that tuning would buy nothing worth having. It was refuted, but not by making the model better: the tuned configuration is 0.021 AUC worse in its own year and 0.025 better a year later, recovering about a fifth of the 0.117 cross-year decay. The configuration the search picked is smaller and more regularised on every parameter, which is the mechanism -- an objective that scores on the future penalises fitting the recent past closely. Optuna beat a random search over the identical space by 0.016 and was kept; MLflow was declined for an append-only ledger that commits and diffs; DVC was declined for now with the exposure written down.",
        "evidence": "Reproducibility 01; validation.json; src/shironeko/tuning.py",
    },
    {
        "date": "2026-10-05",
        "kind": "correction",
        "title": "Two of the four original datasets can no longer be fetched back",
        "what": "The project's answer to data versioning had been its manifest: a sha256 per raw file, re-hashed on every run, all 35 passing. That is verification. Phase A5 asked the other question -- can the exact bytes be obtained again -- per file, against the live publishers.",
        "outcome": "Ten of twelve files sampled are retrievable, one is a live export and one is superseded. The UK register's URL streams current data, so the September snapshot cannot be asked for; the Australian register's dated file is gone while its site is up. Both carry the persistence correlations that are the premise of the project. Four of the five remaining gaps closed on inspection: the Oklahoma FY2019 quarters had direct URLs sitting in the phase A2 discovery file, found in October and never written back to the manifest that is supposed to say where the data came from. Writing them where they belong took the retrievable share from six of twelve to ten.",
        "evidence": "provenance.json; data/raw/b2b7/MANIFEST.json",
    },
    {
        "date": "2026-10-06",
        "kind": "finding",
        "title": "Phase A6 took back three of the four things A4 and A5 had concluded",
        "what": "Track A had been declared complete with four pieces of work outstanding -- each named in a measurement from phase A4 or A5, none of them turned into a step, because nothing in the process does that. They were added as steps 11 to 14 and run. Three were there to test something the earlier phases had asserted on one draw.",
        "outcome": "Step 11 found the re-ranking recommendation wrong in shape: ordering by probability reaches 40.7 % of late invoices against 25.7 % but only 48.2 % of the late value against 88.7 %, so the two objectives trade rather than one being better, and the list can now be built either way with the switching condition written down. Step 12 repeated the tuning search over three seeds and two tuning years: the in-year cost appeared in all six repeats and the cross-year benefit in five, with a mean whose range includes zero -- so A5's clean result was one draw, and the decision is not to adopt. Step 14 ran the payer-identity guard across all five years and dismissed its own first signal: the costs are 0.011, 0.041, 0.017, 0.035, 0.053, not a trend, and the movement is smaller than the spread between folds inside a single year. The tripling A5 flagged was two points chosen from a noisy series.",
        "evidence": "ranking.json; validation.json; Reproducibility 01; Costcase 01",
    },
    {
        "date": "2026-10-06",
        "kind": "correction",
        "title": "Two findings are reproducible from this project's copy and not from their publishers",
        "what": "Step 13 offered two ways to close the retention exposure phase A5 measured: a second copy off this machine, or the limit said in print. There is no remote to put a copy on, and where someone's data goes is not a decision for a script.",
        "outcome": "Declared instead, next to the findings rather than only in a report. The UK register's export serves current data and the Australian file is gone from a publisher that is still up; together they are 127.5 MB behind the 0.86 and 0.87 payer-persistence correlations that are the premise of the project. Feasibility 01, Summary 01 and the README now say so where the numbers appear, reading the limit from provenance.json so the note disappears by itself if a copy is ever made.",
        "evidence": "provenance.json, retention; Feasibility 01; Summary 01",
    },
    {
        "date": "2026-10-06",
        "kind": "build",
        "title": "The partner trial redesigned, and sized against the question it exists to answer",
        "what": "Step 6, which phase A6 found mis-gated: its definition of done is a protocol, and a protocol can be written before a partner exists. Audit 02 (S-4) had shown the original sketch could distinguish only a 15.8-point difference in the late rate from noise, so it would have returned a null whatever was true. The redesign puts the rate first because value needs twenty-five times the sample, caps the value secondary and declares it underpowered in advance, assigns within payer because payers vary far more than their invoices do, and sets three cycles as a floor.",
        "outcome": "The useful part is what the power calculation says about the roadmap's own wording. Three cycles detect phase A4's central assumption about how often a chase works -- 12.3 points on the chased population, reachable in two -- and cannot distinguish its pessimistic case of 4.9 points from no effect, which needs eleven. Three cycles can find a good result and cannot rule out the bad one, and the bad one is where the commercial argument dies. The protocol also names the threat the design creates for itself: assigning within payer removes payer variance and invites spillover, which biases toward zero and costs 56 % more sample at twenty per cent leakage. Nothing in the definition of done mentioned it.",
        "evidence": "Trial 01; trial.json; Audit 02, S-4",
    },
    {
        "date": "2026-10-07",
        "kind": "decision",
        "title": "No partner yet, so the no-partner branch was resolved against the registers",
        "what": "Roadmap 02 carried a four-bullet no-partner branch written on 2 October, before the answer to gate G3 was known. Asked with no partner available, the bullets turned out to be directions rather than a plan. Closure 01 resolves them: every headline claim classified by what it rests on, the loss named from the roadmap rather than regretted in general, and the Oklahoma five-year series promoted from supporting evidence to the headline result it had been all along.",
        "outcome": "Eight of eleven headline claims outlive the gate closing; the three that do not are the synthetic headline, the commercial case and the chase assumption under it. Closure costs the project its commercial claim and none of its findings. Two further things came out of writing it. The gate cannot close as written -- it asks whether a partner arrives within a horizon the plan never gives a value, while the risk register claimed it forced the decision by a deadline, so the mitigation was the drift it was written to prevent; the register has been corrected and setting the date is the owner's. And of the branch's four actions, three are publishing and the fourth is engineering that G3 never blocked: a generic ledger schema so a supplier can evaluate the model without a data-sharing agreement, which the branch itself argues is the likeliest way of eventually getting one.",
        "evidence": "Closure 01; closure.json; plan.json, risks",
    },
    {
        "date": "2026-10-16",
        "kind": "build",
        "title": "The work list made runnable on somebody else's ledger, which found a defect in its own features",
        "what": "Built on 15 October and committed on the 16th, which is the date git can evidence. The one no-partner action that was engineering rather than publishing, and the one gate G3 never blocked. A generic schema stating the shape the model actually consumes, an adapter that maps an arbitrary export onto it, and one entry point from file to answer. Four columns are required and everything else is derived or optional with its cost stated, because four of the eight specified partner field groups are absent from every public source and a schema requiring them would reject every export in existence. It refuses two things rather than guessing: a file with no due date and no terms, since assuming a term invents the label, and a mixed-currency book, since the list is value-ranked.",
        "outcome": "Running it on Oklahoma -- the first time the ledger feature set had met a long real file -- the published 23-feature set scored 0.485 against 0.749 for the subset excluding the features that grow with the calendar. Relationship age runs to 494 days in training and 549 in test, accumulated open exposure to 54.3 million and 34.4 million; a tree clamps at its last split rather than extrapolating, so the test rows collapse into one terminal region and the score stops discriminating. The 24-month synthetic ledger is too stationary to show it, which is F-3 in a place nobody had looked. FEATURES was left alone, since every published figure was computed on it, and the entry point now fits both sets and reports the gap. Two bugs of my own on the way: the label column was declared a non-nullable integer, so the schema rejected every file carrying an open invoice, and immature invoices were being deleted rather than unlabelled, which truncated the history of every payer appearing in the tail.",
        "evidence": "ledger_demo.json; ledger_schema.py; test_ledger_schema.py, 24 tests",
    },
    {
        "date": "2026-10-17",
        "kind": "finding",
        "title": "Everything audited, every material dated, and three steps the work had generated without becoming steps",
        "what": "An inventory of every tracked material across every folder, dated from git, linked to whatever produces and consumes it, and compacted into the days on which the repository actually grew. Eight checks on whether the materials still form a connected whole -- a report nothing reads, a generator whose source has been renamed, a document that can no longer be regenerated. None of that fails a test suite, because every file involved is individually valid and the defect is in the edges between them.",
        "outcome": "Three of the eight checks failed on the first run and two were defects in the checks themselves: a figure classified as a report has no generated date to state, and a test writing a temporary copy is not the producer of a tracked report. The third was real. Eight reports carried no generated date at all -- the five earliest, written before the convention existed, plus audit2, drift, and the ledger evaluator's own output written the day before -- so a report could not be told apart from a stale copy of itself. Fixed at the source in eight scripts rather than exempted. The forward work was then finalised as phase A7: re-test the transfer defect, because 0.485 against 0.749 is a single draw and phase A6 exists precisely because single draws do not hold; publish the five-year Oklahoma series as its own result; and close or formally accept the retention exposure. None needs a partner, so the next phase is startable today and gate G3 is no longer the only thing in front of the project.",
        "evidence": "record.json; Record 01; roadmap.json, steps 15-17",
    },
    {
        "date": "2026-10-18",
        "kind": "correction",
        "title": "Phase A7 withdrew the finding phase A7 was created to re-test",
        "what": "Step 15 existed because the 15 October transfer finding -- the published feature set scoring 0.485 against 0.749 on real data -- rested on one ledger, one split and one seed. Before writing the re-test, two things made its explanation doubtful: the FY2019 file is selected on payment date, so every invoice from 2017 Q3 to 2018 Q1 in it is late, and only 5.8 % of test rows had been outside the training range. So the re-test was built to tell the explanations apart, with its decision rule fixed before any number existed: the demo reproduced over three seeds, the same file with the payment-selected head removed on an identical test set, the five-year series in invoice-year cohorts with both selections removed, and IBM's sample reported but not counted.",
        "outcome": "Withdrawn. The number reproduces at every seed, gap +0.264, and with the head removed on the same test rows it becomes -0.009; on clean cohorts the published set wins every year pair. The mechanism given on 15 October was backwards: removing the four accumulating features said to extrapolate changed nothing, and removing month and the December-January flag recovered the whole gap -- they had learned where an invoice sat in a payment file. So the defect was in the evaluation data, and the evaluator now detects and removes a payment-selected head. Three more of my own on the way: step 15 assumed IBM was a real ledger when the manifest says it is demonstration data, so its predicate was corrected before any result existed; the first run's controlled comparison was not controlled, because removing the head moved the data-derived maturity threshold and changed the test set; and progress.py judged a phase blocked only when every step was, so B2 had read as startable for days with its one remaining step waiting on a partner.",
        "evidence": "transfer.json; Record 01; OKSeries 01; progress.py",
    },
    {
        "date": "2026-10-19",
        "kind": "build",
        "title": "Everything in one place, read from the registers rather than restated",
        "what": "Summary 02: the whole project in one document -- what it set out to do, what stands, the three gates, every phase and event, what was taken back, where each step stands and what it waits on, what comes next, and an index of every report. Summary 01 had stopped at the feasibility stage.",
        "outcome": "Nothing in it is typed. Figures come from the registers, step status from shironeko.progress, and the report index reads each document's own title and subtitle out of the built file, so a report renamed or rewritten cannot leave a stale description behind. The owner chose to defer step 17: the project will be copied to an external drive later, and b2b7_retention.py --copy-to on that drive records and verifies the copy.",
        "evidence": "Summary 02",
    },
    {
        "date": "2026-10-19",
        "kind": "data",
        "title": "Three more real invoice ledgers, found by checking the portals the audit had written off",
        "what": "Asked to spot-check two of the government portals the data audit listed as low-prospect, the two confirmed it -- Delaware publishes a check date only, Vermont a quarter-ending date only -- and the same search of publishers' metadata found three that publish both an invoice date and a payment date: the City of Los Angeles, Fulton County in Georgia, and Baton Rouge. Feasibility 02 fetched 1,177,058 invoices from them, grouped to invoices on the publishers' servers and bounded to mature windows, and tested each against rules fixed before the data was read.",
        "outcome": "All three are feasible as second real invoice-level ledgers, which is what step 15's last clause had been waiting on a partner for. The premise holds on each by the same rule Oklahoma passes, and the work list beats sorting by size on each -- which on two of them points the wrong way. Los Angeles carries agreed due dates in two of its three systems, the first lateness in the project measured against terms anyone agreed, and there the 30-day convention behind every Oklahoma figure overstates lateness several-fold. Two things were wrong on the way: the third Los Angeles system's due dates are a receipt-plus-one-day default, which reading the column name would have counted as terms; and the selection rule written in step 15 could not fire on a ledger that already pays late, which Fulton County exposed on first contact. Our own Oklahoma files turned out to hold a spend category the loader never read, with a 56-point spread in lateness between categories.",
        "evidence": "Feasibility 02; feasibility2.json; municipal MANIFEST.json",
    },
    {
        "date": "2026-10-20",
        "kind": "build",
        "title": "Every material sorted into a folder by the kind of work it is",
        "what": "Asked to put files with similar content together. Twenty documents and their twenty generators had shared one folder, thirty-one stages another and twenty-four reports a third, each ordered only by name. One set of folder names now runs through scripts/, reports/ and docs/ -- data, studies, solution, audits, plans, records -- so the script that computed a number, the JSON that holds it and the document that prints it are found the same way; topic-choice and summaries hold the documents no single stage feeds. The generators moved to scripts/documents/, the tests split into library/ and scripts/, and the environment guardrails moved beside the environment they test. The house style all twenty documents share left the Brainstorm 01 generator, where it was first written and where every other generator had been importing it from, for the package as shironeko.docstyle.",
        "outcome": "130 files moved as exact renames in a commit of their own, so every file's history follows it on GitHub. One defect would have shipped with the move: Record 01 dated each material by its path, which would have shown all 130 as new on the day they moved and sent A-10 looking for an event to explain them. It now follows renames, and every moved file keeps the date it first appeared. Re-running every stage from the new layout and comparing each output with its committed copy also found two registers older than the code that writes them -- ledger_demo.json predated the odds-ratio rule and feasibility2.json the adapter fix in its own commit -- both regenerated, with no number moving.",
        "evidence": "README.md (Layout); Record 01; scripts/records/b2b7_record.py",
    },
    {
        "date": "2026-10-21",
        "kind": "decision",
        "title": "The owner closed the three analysis stages, and design began",
        "what": "On 20 October the owner judged problem statement, data planning and requirement analysis complete and asked for design to begin. Checked against the registers rather than taken as read: each stage's exit clauses are now measured from the repository by shironeko.progress, the way every step's definition of done already was -- the topic chosen from evidenced alternatives, the verdict re-tested as falsifiable claims and gate G2 answered; every candidate source assessed, the raw data checksum-verified and a second real ledger found; every partner field group located or shown missing, the input contract fixed in code, every step's definition of done measured, the trial specified and the no-partner branch resolved.",
        "outcome": "All of them hold. What the stages could not finish is carried forward by name rather than dropped: steps 1 and 7 wait on a partner, step 17 on the owner's external drive -- now recorded as deferred, where until today it lived only in the README -- and gate G3 on a horizon the owner has not set. Two field groups, contact events and credit control, exist in no public source, so the design has to capture them itself. plan.json now carries the lifecycle: each stage, its clauses as measured, and the date it closed.",
        "evidence": "plan.json lifecycle; shironeko.progress stage_status",
    },
    {
        "date": "2026-10-21",
        "kind": "correction",
        "title": "Four records that had drifted, found by re-running everything after the move",
        "what": "Re-running every stage from the reorganised layout and comparing each output with its committed copy found four records saying something no longer true. The retention exposure's declaration date was stamped with whichever day the provenance stage last ran. Audit 03's H-1 passed every test run while recording no test counts, because a second -q suppressed the summary line it parses. Step 15's R5 line still said no second real ledger was held, two lines above R6 reporting twelve year pairs on three of them. And the generic schema's docstring still said four field groups were missing from every public source, which Feasibility 02 had made two.",
        "outcome": "Each corrected where it is produced, and the produced files regenerated. None moved a number a conclusion rests on. Each was the kind of drift no test catches, because every file was individually valid; they were found only by comparing a re-run with what had been committed.",
        "evidence": "provenance.json retention; audit3.json H-1; transfer.json R5; ledger_schema.py",
    },
    {
        "date": "2026-10-21",
        "kind": "build",
        "title": "Design 01: the solution the analysis hands over to",
        "what": "The first document of the design stage, and steps 18 to 20. Eighteen requirements consolidated from six places -- the roadmap's definitions of done, three audits, the cost case, the trial protocol and the code -- each addressed to the field, constant or test that set it; a ten-part operating cycle in which four parts exist as tested modules, two are extended, one moves from a script into the package and three are new; and twelve decisions, each with its options, its evidence and what would reverse it. Every address is resolved when the design is generated, and again by its tests.",
        "outcome": "The design reverses one research default on evidence the project already had: the product ranks on probability, because gate G2 found the product is collector time and the ranking study's own switching condition names that buyer -- while every published figure stays on expected late value. One decision was the owner's: how the list reaches a collector. Design 01 recommended a local batch tool -- the binding constraint has never been engineering but that no supplier has shared a ledger, and a tool that runs where the ledger already is inherits no such gate -- and the owner chose it the same day, which closes step 21.",
        "evidence": "Design 01; design.json",
    },
    {
        "date": "2026-10-21",
        "kind": "build",
        "title": "Design 02: the parts the design adds, specified before any is built",
        "what": "Step 22. Every component that is new, moves into the package or extends existing code -- ingest, the guard, the work list, delivery, the cycle store, the trial's measurement and the scheduler -- specified with where it will live, its interface, the data it passes, the rules it follows, what it refuses, and thirty-three planned tests, each naming the requirements it proves. The delivery is the local batch tool the owner chose: one command a team runs on its own export, writing its list and run report to its own disk.",
        "outcome": "Every one of the eighteen requirements now traces to a component and a test, written or planned, which is what step 23 reviews. Specifying found what laying out had not: the credit-control fields R-17 needs enter through ingest, so ingest extends rather than exists -- and they must never reach the model, because an export carries today's hold status on invoices raised long before the hold, and holds are placed because invoices went late. That is decision D-13: the fields set the list's action column only, and a planned test asserts the feature build never sees them.",
        "evidence": "Design 02; design.json components",
    },
    {
        "date": "2026-10-21",
        "kind": "build",
        "title": "The design reviewed against its requirements, and nothing untraced",
        "what": "Step 23, the last of the design stage. A complete traceability matrix can still hide a requirement served only by parts nobody will touch, a requirement called met with no test behind it, or a decision that constrains nothing the build will change. So the review asks those questions in code, the way Record 01 audits the materials: seven checks, from every requirement tracing to a component and a test, to every decision naming the components it constrains, to every planned test having a name of its own.",
        "outcome": "All seven pass and nothing is untraced, so the design stage is done; closing it and opening the build stage is the owner's call. The review also wrote down what the build must not forget: two written tests move with the guard into a file of their own, and R-5's citations move with them; and the work list's new credit_action column changes the output contract the design is checked against.",
        "evidence": "Design 02, the review; design.json review",
    },
    {
        "date": "2026-10-21",
        "kind": "decision",
        "title": "The owner closed the design stage and asked for the build",
        "what": "In the owner's words: 'Completely document the design, check for flaws and build a model and run simulations, after confirming everything is working as usual, build an AI based model with RAG pipeline.' Asked what the retrieval pipeline was for, the owner chose a knowledge assistant over the project's own documents and registers, answered by Claude through the API.",
        "outcome": "The design stage closed with its exit clauses measured as holding, and the build opened as Track E: steps 24 and 25 finish the design (its flaws, then the whole of it in one document), 26 builds it, 27 simulates it, and 28 builds the assistant -- in that order, because the owner asked for everything to be confirmed working before the assistant.",
        "evidence": "plan.json lifecycle; roadmap.json steps 24-28",
    },
    {
        "date": "2026-10-21",
        "kind": "finding",
        "title": "The design checked for flaws before anything was built",
        "what": "Step 24. A design can trace every requirement to a component and a test and still fail in use, so each component was read against the code it extends and the evidence it rests on. Thirteen flaws: two high -- a payer name or invoice id that runs as a formula when the list is opened, and a first cycle with no model to score with -- seven medium and four low.",
        "outcome": "Each answered in the design before any code: eleven fixed by a rule and a planned test, one mitigated with what remains stated, one accepted with its reason. The formula flaw had no requirement covering it at all, which is how R-19 came to exist. The fixes join the specifications of the components that own them, and the review gained an eighth check: every flaw answered.",
        "evidence": "design.json flaws; Design 03",
    },
    {
        "date": "2026-10-21",
        "kind": "build",
        "title": "Design 03: the complete design in one document",
        "what": "Step 25. Who uses the tool and how, the order a cycle runs in, where its files go, every setting with the source of its default, the qualities it must hold, the decisions, the flaws and their answers, the test strategy, the review and how it is installed -- all read from the design register, so the three design documents cannot disagree.",
        "outcome": "The design stage's documents are complete; its clauses hold.",
        "evidence": "Design 03; design.json",
    },
    {
        "date": "2026-10-22",
        "kind": "build",
        "title": "The build: seven parts, and the forty-eight tests the design planned",
        "what": "Step 26. Ingest gains the credit-control fields and an outstanding balance, with the due date taken invoice by invoice from the agreed date, then the terms, then a declared default; the three guards move into the package with a terms bound and a Kaplan-Meier maturity estimate; the work list ranks on probability with giants in their own section and a credit action; and four parts are new -- delivery and the cycle command, the cycle store, the trial's measurement, and the scheduler that applies Runbook 01 in code. Every planned test was written under the name and in the file the specification gave it.",
        "outcome": "The seven requirements the design had to meet are met, each read as met only because the tests the build cites exist. Running the cycle found one thing the design had not: the score-stability check compared the open list's scores with matured invoices', two different populations, and alarmed on the difference; it now compares the open list with the open list.",
        "evidence": "design.json build; src/shironeko",
    },
    {
        "date": "2026-10-22",
        "kind": "finding",
        "title": "The cycle simulated, and three defects found by running it",
        "what": "Step 27. The cycle run month by month: twenty-five cycles on a generated ledger with a base-rate drop planted half-way, forty-three on Oklahoma's five years replayed as each day's export would have shown them, and Trial 01's analysis on an effect planted at the size the cost case assumes -- through three trial cycles end to end and across hundreds of generated trials.",
        "outcome": "Every decision the scheduler took is the one the runbook's rules give, and the list beat sorting by size in every cycle measured out of time. It also found three defects. FL-14: the trial could assign invoices already past their due date, whose outcome no contact can change. FL-15: disputed invoices crowd the top of the list and the trial's own rule excludes them, so the first end-to-end run lost more than half its sample. FL-16, the one that reaches back: payer history undercounted any day on which a payer settled several invoices, because the as-of merge sorted settlements unstably. No test had caught it -- nothing leaked, the past was merely undercounted -- and every published figure built on the features was regenerated with the fix.",
        "evidence": "Simulation 01; simulation.json; design.json flaws FL-14 to FL-16",
    },
    {
        "date": "2026-10-22",
        "kind": "build",
        "title": "A knowledge assistant over the project's own record",
        "what": "Step 28. The published documents and registers indexed as passages -- register facts keeping the addresses the design register resolves -- and searched by BM25, offline; with a key set, Claude answers from the retrieved passages alone and the API's citations return the passage behind every cited sentence.",
        "outcome": "Retrieval is measured on questions whose answer is a known register field or document, read live so the measurement moves with the record. Nothing but published material is indexed or sent: no data, no export, no run ledger.",
        "evidence": "Assistant 01; assistant.json",
    },
    {
        "date": "2026-10-23",
        "kind": "decision",
        "title": "The owner asked for the files checked and compressed, and all the code optimised",
        "what": "In the owner's words: 'Once completed, check and compress files and optimize any and all codes including the AI based RAG model with training itself completely with careful guardrails.'",
        "outcome": "Opened as phase E3, with its limits set before any work: raw data, evidence checksums and git history untouched; every optimisation held by a test to the output of the path it replaces; and the assistant's twenty-five hand-written questions sealed -- never trained on, read once, and the judge of whether anything it learns is adopted. Step 29 checks and compresses the files, 30 makes the code faster without changing what it computes, 31 has the assistant train its own retrieval behind guardrails.",
        "evidence": "plan.json phase E3; roadmap.json steps 29-31",
    },
    {
        "date": "2026-10-23",
        "kind": "build",
        "title": "Every file checked, compression measured, the code made faster with identical outputs",
        "what": "Steps 29 and 30. Every file a commit would hold is opened as its kind -- documents, registers, figures, the fixture, tables, code and settings -- by a new pipeline stage. Parquet is written with zstd, 23 % smaller for the committed fixture and 40 % for the local caches, every table reading back identical; the model is saved compressed, 58 % smaller; documents are deflated at the highest level, which saves 1.8 %, little because their bulk is figures already compressed. The workbook streams instead of being built cell by cell, segments and credit actions are judged a column at a time, explanations sorted in one call, the store's records read once a run, the assistant's corpus cached and its retrieval batched.",
        "outcome": "Each optimised path is held by a test to the output of the path it replaced. The check found what nobody had: the README gave the raw data as 505 MB against 2.70 GB held, Record 01 gave it as 990 MB, the model as 1.7 MB and its sequence as nine days of work against fourteen -- each now read from what it describes -- and the model on disk was still the uncompressed one, because nothing had re-saved it since compression was turned on. A spelling of a time interval that NumPy 2.5 deprecates, and will one day refuse, was replaced in twenty-two places.",
        "evidence": "records/files.json; progress.py EQUIVALENCE_TESTS",
    },
    {
        "date": "2026-10-23",
        "kind": "finding",
        "title": "The assistant trained its own retrieval, and the sealed test kept the defaults",
        "what": "Step 31. The assistant writes questions from its own record, each answered by construction -- from a register field's address, from the words of a register value, from a sentence of a document -- drops every one the sealed questions could have contributed to, and tunes BM25's constants, how the corpus is cut, pseudo-relevance feedback and a learned reranker on three quarters of the files, confirming on the rest. Guardrails sit on both sides of Claude: a question carrying a key, a password, an address, a card number or pasted rows is never sent; every citation must quote its passage; every figure must appear in what was sent.",
        "outcome": "What it chose beat the defaults on its own held-out questions and did worse on the hand-written ones, so the defaults stand; an abstention threshold was turned down the same way, for turning two real questions away. The questions it writes are drawn from their answers' own words, and a person's are not. A next round would write its questions in the documents' words about the register fields they quote, and needs a fresh sealed set, because this one has now informed its design.",
        "evidence": "Assistant 01; assistant/round_one.json",
    },
    {
        "date": "2026-10-23",
        "kind": "decision",
        "title": "The owner asked for the model and the pipe completed, correctness defined first",
        "what": "In the owner's words: 'Complete the model and the Pipe while optimizing it to give correct results but before that get the definition of correctness accurate with precise RAG results.'",
        "outcome": "Opened as phase E4: step 32 defines a correct result and measures the assistant by it, step 33 completes the assistant's own answer, trains it and gates it. Round one's twenty-five sealed questions, having informed the next design, became the development set, and a fresh sealed set of fifty-three was written before anything changed: register targets drawn by a fixed seed, every skip recorded with its reason.",
        "evidence": "plan.json phase E4; roadmap.json steps 32-33; evaluation.py",
    },
    {
        "date": "2026-10-23",
        "kind": "finding",
        "title": "A correct result defined precisely, and the old measure found loose",
        "what": "Step 32. A result is correct only if it is correct four ways at once, each decided by a rule: the evidence retrieved -- the field, a hand-verified section printing the answer, or a phrase specific to it; the answer stated at the precision the record gives it; a cited passage carrying it; every figure in what it cites. A question the record does not answer has one correct result: declining.",
        "outcome": "On the development set's twenty-five, step 28's measure said the answer was in the first eight passages for 88 % of them; the precise one says 76 %. The difference is coincidences: a number printed in another sentence, any passage of the right document. Every piece of gold is now checked against the record by the tests, and a field that records the same quantity elsewhere -- a design's evidence, a simulation's copied input -- counts, found by listing every field holding the gold value and reading each one.",
        "evidence": "Assistant 01; assistant.json definition; test_assistant_evaluation.py",
    },
    {
        "date": "2026-10-25",
        "kind": "finding",
        "title": "The assistant's own answer, trained, and the sealed set kept the default configuration",
        "what": "Step 33. The assistant reads its own answer from the passages -- a figure, a yes or no, a finding -- or declines when the record holds too little of the question. Round two chose its retrieval and its answer step on the development set, fitted an answer model on questions it wrote from register addresses and from sentences that print a register's figure, sealed against every protected question, and read the sealed set once.",
        "outcome": "The selected configuration -- stemmed terms, full document titles, the hand-written answer model and a floor of a half -- was better on the sealed set's mean reciprocal rank and its fully correct answers, no better on correct results, and found one question's evidence fewer in the first eight passages, so by the gate's rule, set before the read, the default configuration stands. On the sealed set it finds the evidence in the first eight for 82 % of the answerable questions, answers 26 % fully correctly offline, and declines 71 % of those the record does not answer. The fitted model did not beat the hand-written one on the development set.",
        "evidence": "Assistant 01; assistant.json measured and training",
    },
    {
        "date": "2026-10-26",
        "kind": "correction",
        "title": "Two dates that were not the day they claimed",
        "what": "A check of the dates the project records about itself. The closure stage had pinned the date it stamped its register with to 7 October, the day its analysis was written, so every regeneration since claimed that day -- and Closure 01's candidate horizons for gate G3 read as expiring on dates that hold only had a horizon been set on the 7th. The data manifest took each raw file's download date from its modification time, so a copy or a restore of the data -- step 17's copy is one -- would have moved every download to the day of the copy, and the chronology's acquisition dates with it.",
        "outcome": "The closure register is dated the day it is generated and keeps 7 October as the day it was written, and each candidate horizon states when it would end had it been set then and if it is set today: the first, one Track A again, would have ended on 1 November, and set today ends on 20 November. The manifest carries each file's download date forward by its bytes. A test refuses any stage that stamps its register with anything but the day it runs.",
        "evidence": "closure.json; data/raw/b2b7/MANIFEST.json; tests/scripts/test_dates.py",
    },
    {
        "date": "2026-10-26",
        "kind": "decision",
        "title": "The owner asked for the requirements checked and a GUI started",
        "what": "In the owner's words: 'commit and push the required ones, fix any date and time issues. Then check on requirements and start making a GUI for our project'.",
        "outcome": "Opened as phase E5, step 34. Checked first against the design: decision D-1 had set aside a dashboard over the local tool as a second product to maintain before the first has a user, and requirement R-12 allows the cycle no network connection. So the window is built on the standard library's Tk, with no server and no new dependency, and calls the functions the command line calls -- deciding nothing they do not.",
        "evidence": "plan.json phase E5; roadmap.json step 34; design.json D-1 and R-12",
    },
    {
        "date": "2026-10-26",
        "kind": "build",
        "title": "A window over the local tool",
        "what": "Step 34. Four tabs: run a cycle on an export, with a mapping template written from its headers and the list and its run report shown when it is done; the store's sealed cycles, in local time; a question to the record, answered by the assistant with its sources a double-click away; and where the project stands, measured from the repository, with every document. Slow work runs on a worker thread so the window never freezes, and every size follows the font, so a screen scaled to 150 % neither overlaps rows nor cuts text.",
        "outcome": "Everything the window shows is worked out by a model with no window, tested where CI has no display: a cycle through the same run_cycle the command calls, a template identical to the command's, a store read without ever being made, and a question through the assistant and its guardrails. What a list cannot answer leads the window's report as it leads the one on disk. Looking at it on a scaled screen found what no test had -- rows overlapping, columns and labels cutting their text -- and building the line that shows a selected invoice in full found that the table reads an invoice number like 0042 back as 42, so the line reads the rows as written, with a test.",
        "evidence": "src/shironeko/gui; test_gui_model.py; test_gui_app.py",
    },
    {
        "date": "2026-10-26",
        "kind": "decision",
        "title": "The owner put the window into the design and asked for a navigator designed",
        "what": "In the owner's words: 'Yes, it needs to go into the design register' and 'we also need to tweak lots of the design for the GUI and RAG and also design an AI based assistant for it for navigation'.",
        "outcome": "Opened as phase D2, re-opening the design stage the owner closed on 21 October: step 35 brings the window and the record assistant into the register, step 36 designs the navigator, step 37 checks the new parts for flaws, step 38 reviews and publishes. Step 39, the build, follows. The owner also asked what gate G3's horizon leaves pending: one value, a date, never set.",
        "evidence": "plan.json phases D2 and E6; roadmap.json steps 35-39",
    },
    {
        "date": "2026-10-26",
        "kind": "finding",
        "title": "The design re-opened: the window traced, and a navigator designed before it exists",
        "what": "Steps 35 to 38. Eleven requirements, three components and four decisions -- the owner's D-14 among them, revisiting D-1 without reversing it. The navigator's definition of a correct route is written and tested, and its 25 development and 36 sealed requests were written before any of its code, the sealed set's digest typed into the register.",
        "outcome": "The flaw check on the new parts found ten, two of them high. With a trial on, the window hides the arm column, so a collector working from it would chase invoices the trial holds; and a navigator acting on a misread request could start a cycle that cannot be taken back, so it runs nothing that writes. Opus 5.5 refuses a forced tool choice, so Claude is offered the catalogue with the choice left to it, and a reply that calls no tool is a decline. Regenerating the record afterwards found an eleventh: the record assistant's sealed gate decides again on every run, and the grown record had it adopt the configuration it turned down on 25 October -- answered in the design, so the gate is to decide once a round.",
        "evidence": "design.json revision, navigator and flaws; navigation.py; Design 04",
    },
    {
        "date": "2026-10-27",
        "kind": "decision",
        "title": "The owner asked for feasibility, growth and the disadvantages rechecked",
        "what": "In the owner's words: 'recheck feasibility and potential of growth including the current design, find any potential disadvantages as well'.",
        "outcome": "Opened as phase A8, step 40: an audit that reads the registers as they stand, decides each verdict by a rule fixed before reading them, and marks what no register measures as unmeasured rather than estimating it.",
        "evidence": "plan.json phase A8; roadmap.json step 40",
    },
    {
        "date": "2026-10-27",
        "kind": "finding",
        "title": "Feasible as a collector-time product for large books, and narrower than it looked",
        "what": "Step 40, Audit 04. Of sixteen dimensions, 3 hold, 7 hold with conditions, 4 do not -- no commercial book, two files that cannot be fetched again, the cash case, and no partner or horizon -- and 2 are unmeasured. 19 disadvantages recorded, 4 of them high.",
        "outcome": "Of the four real invoice ledgers held, one clears the capacity case's break-even of about 293,542 invoices a year -- and across the ranges the cost register gives its assumed inputs that break-even runs from about 14,765 to 5,801,773, so the threshold is an assumption. The simulation's lists as a team receives them beat sorting by size by 5.5 points of late invoices found, against 22.7 out of time: most of the edge is in invoices not yet due. The largest growth lever the registers can size is the cost of owning the model, not its accuracy.",
        "evidence": "audits/audit4.json; Audit 04",
    },
    {
        "date": "2026-10-27",
        "kind": "decision",
        "title": "The owner asked for mitigations, and whether the project could become a chatbot",
        "what": "In the owner's words: 'check for methods to mitigate the disadvantages and check for feasibility to convert the entire project into training an AI based chatbot with open database input which activates the RAG pipeline and work similar to chatbots'.",
        "outcome": "Opened as phase A9: step 41 sets out the methods for each of Audit 04's disadvantages, step 42 answers the chatbot question by pointing the project's own RAG pipeline at a real open database.",
        "evidence": "plan.json phase A9; roadmap.json steps 41-42",
    },
    {
        "date": "2026-10-27",
        "kind": "finding",
        "title": "The cash case holds where the money is, and every disadvantage has a method",
        "what": "Step 41, Mitigation 01. 33 methods for 19 disadvantages; 16 can start today, two of them the owner's in minutes -- gate G3's horizon and the second copy of the data.",
        "outcome": "On the committed Oklahoma sample, 9.1% of invoices are large enough for one chase to pay through earlier cash, and they hold 91% of the invoiced value: the cash case fails at the median and holds where the money is -- where sorting by size already works, so the model's case is the rest, in collector time. A partner with 3.4 times today's invoices per cycle could rule out the pessimistic chase effect in three cycles, not eleven.",
        "evidence": "plans/mitigation.json; Mitigation 01",
    },
    {
        "date": "2026-10-27",
        "kind": "finding",
        "title": "Retrieval answers a database's lookups and almost none of its computations",
        "what": "Step 42, Feasibility 03. The project's RAG pipeline, unchanged, over 67,820 real open invoices: 100% of lookups answered right; 5% of agency computations and 0% of ledger-wide ones -- and 28 of those 30 answered anyway, each from one invoice's figure.",
        "outcome": "A chatbot over a database needs a query tool, not more retrieval: about 104 invoices fit under the cap on what is sent and the median agency question needs 290. Training a model of its own is neither possible on this machine nor needed, and a team's own ledger cannot go to Claude. Feasible as an extension -- a chat over the record and the ledger with a query tool and the work list as tools -- not as a conversion that sets the work list aside.",
        "evidence": "studies/chatbot.json; Feasibility 03",
    },
    {
        "date": "2026-10-27",
        "kind": "decision",
        "title": "The owner asked for the chat designed, and a friendlier window that changes no logic",
        "what": "In the owner's words: 'commit and push it, then design the chat extension use more GUI interface and use more user friendly interface without changing the logic'.",
        "outcome": "Opened as phase D3, extending the design stage the owner had not closed again after D2: step 43 designs the chat, step 44 the friendlier window, step 45 checks both for flaws, reviews the design and publishes Design 05. Step 46, the build, follows step 39's.",
        "evidence": "plan.json phases D3 and E7; roadmap.json steps 43-46",
    },
    {
        "date": "2026-10-27",
        "kind": "finding",
        "title": "The chat designed around a query tool, and 'without changing the logic' made a test",
        "what": "Steps 43 to 45, Design 05. Eight requirements, two new components -- the chat and a read-only query tool -- and the window revised, with three decisions: the chat routes each message by rules on this machine, Claude sees a ledger's schema and never a row, and the window gains a home screen, a sidebar and guided tasks in the same toolkit.",
        "outcome": "The owner's condition is a test: 21 logic modules are fingerprinted, every module of the package is frozen, planned to change, new, or named as holding no logic, and a change to a frozen one fails on every push until it is made deliberately. The flaw check found ten, six of them high -- among them the first draft of the chat's share-late template, which counted invoices paid later than terms plus a grace period: the trial's endpoint, not the cycle's own late flag, so the chat and the run report would have given two late rates for one book.",
        "evidence": "design.json revisions and flaws; design/ui.json; tests/scripts/test_ui.py; Design 05",
    },
    {
        "date": "2026-10-27",
        "kind": "decision",
        "title": "The owner asked for the application, with the AI inbuilt, and for more invoices",
        "what": "In the owner's words: 'Check if the AI based chatbot is working as it intended and create an application file which launches and save it. Then complete the pipeline with training material for the AI chatbot. Find more invoices to train over every corner of the Internet if possible. Check for more GUI input and perform an extensive design check and create the application AI inbuilt with input for invoice data in various file types that should engage into the pipeline and answer when required and work'.",
        "outcome": "Checked first: the chat and the navigator were designed, not built, and the record assistant -- built -- answers a ledger's computations almost never. Opened as phase D4 (steps 47 and 48: the design check and the application's design), A10 (step 49: more invoices) and E8 (steps 50 and 51: the build and the chat's training).",
        "evidence": "plan.json phases D4, A10 and E8; roadmap.json steps 47-51",
    },
    {
        "date": "2026-10-27",
        "kind": "data",
        "title": "Three more open ledgers, found by searching every Socrata portal and five national catalogues",
        "what": "Step 49. The Socrata discovery API, which indexes the open-data portals of several hundred governments, was searched for datasets whose columns carry both an invoice date and a payment date: 36 were found. The CKAN catalogues of the UK, Canada, Ireland and Australia, and the European data portal, added aggregates and two Spanish registers that did not answer from this machine.",
        "outcome": "Three pass the rules Feasibility 02 used: the State of Connecticut's ledger (571,048 invoices, public domain), the ACT Government's notifiable invoices register in Australia (108,511, CC BY 4.0) and the City of Urbana's (58,434, public domain). Ten other finds are recorded with why they were left -- most for stating no licence.",
        "evidence": "data/raw/b2b7/open_ledgers/MANIFEST.json; scripts/data/a10_acquire.py",
    },
    {
        "date": "2026-10-27",
        "kind": "finding",
        "title": "The design check: the adapter loses real exports without a word",
        "what": "Step 47. Every part read against the application it must become and against real exports. The adapter, unchanged since step 26, reads 03/04/2025 as the fourth of March and 13/04/2025 as nothing; turns '$1,234.50' and '1.234,56' into missing amounts; and keeps only the first row of a repeated invoice id -- so an export published line by line loses all but each invoice's first line, and one whose suppliers number their own invoices loses every invoice but one under each number.",
        "outcome": "Eighteen flaws in phase D4, each answered: the readers (C-16) put dates, money and lines right before the adapter, which stays frozen, and an export it has always read cleanly reaches it exactly as before. The navigator's and the chat's builders have read their sealed sets, which is recorded beside each, and the chat's sealed phrasings were written before any of its code.",
        "evidence": "design.json flaws FL-38 to FL-55; Design 06",
    },
    {
        "date": "2026-10-30",
        "kind": "decision",
        "title": "The owner closed the design stage, set gate G3's horizon, and asked for an animated window",
        "what": "In the owner's words: 'complete whatever is left of the design stage and close it. Set the G3 horizon to 31st march 2027. I will make the copy of everything at once when it's done. commit and push everything that needs to be put. And start the works on Window and Launcher, use more animated approach in designing it'.",
        "outcome": "The window's motion was designed into phase D4 before the stage closed -- every figure still from its first frame, every animation with a still form for reduced motion -- and the design stage closed with its exit clauses holding. Gate G3 can close for the first time since the plan was written: a partner by 31 March 2027, or the no-partner branch. Step 17's copy is to be made of everything at once.",
        "evidence": "progress.py STAGES; plan.json gates; closure.json; design.json R-45, D-25, FL-54, FL-55",
    },
    {
        "date": "2026-10-30",
        "kind": "build",
        "title": "The window rebuilt as five places that move, and a launcher that opens it with a double-click",
        "what": "Step 50, in part: the four tabs became Home, Run a cycle, Chat, Past cycles and Project; the first cycle became four guided steps over any file the readers read, its suggestions confirmed before Run; the result became the run report's own fields on cards; and Shironeko.cmd starts the window with no console and logs every start and failure.",
        "outcome": "Places slide, cards rise, rings fill and a running cycle shimmers -- every figure still from its first frame, every animation cancelled when its place is left, and the window still when the system asks. Sixteen tests the design planned for the window and four for the launcher written; the first screenshots found the sidebar's marker drawn 84 pixels above its row, a card's note over its figure, and an animation outliving its card, each fixed before the commit.",
        "evidence": "src/shironeko/gui/app.py, motion.py, launch.py; Shironeko.cmd; tests/library/test_gui_app.py, test_launcher.py, test_motion.py",
    },
    {
        "date": "2026-11-01",
        "kind": "decision",
        "title": "The owner asked for everything remaining to be completed, and a summary report",
        "what": "In the owner's words: 'Complete any and all remaining. Then compile a summary report'.",
        "outcome": "Every step that did not need a partner or the owner's own copy was built: steps 39, 46, 50 and 51. Steps 1 and 7 wait on a partner (gate G3, open until 31 March 2027), and step 17 on the owner's copy of everything.",
        "evidence": "progress.py; roadmap.json",
    },
    {
        "date": "2026-11-01",
        "kind": "build",
        "title": "The chat trained, the navigator read on its sealed set, and the record assistant's three planned fixes made",
        "what": "Steps 39, 46, 50 and 51: the chat measured on 400 development and 127 sealed questions from nine real ledgers, its router's one setting chosen on development and gated on sealed; the navigator measured once on its sealed requests, its code fingerprinted at the reading; the record assistant's gate deciding once a round, every sealed figure set beside the last run's with the cause of any movement, and the README indexed paragraph by paragraph. Forty planned tests written.",
        "outcome": "The chat: 83 % fully correct on development, 81 % on the sealed set, nothing sent anywhere; Feasibility 03's fifty questions all right through it. The navigator: every development request right, 57 % of its sealed requests -- the honest measure of how it reads phrasing it was never shown.",
        "evidence": "assistant/chat.json; assistant/assistant.json gate, gold_copies, movement; tests/library/test_chat.py, test_navigator.py; tests/scripts/test_chat_training.py",
    },
    {
        "date": "2026-11-01",
        "kind": "finding",
        "title": "The query tool's templates answered questions they had not understood",
        "what": "Writing the chat's tests found that a template dropped any qualifier it could not read: 'invoices bigger than a thousand dollars' counted every invoice, 'paid in March' totalled the year, and 'the moodiest payer' ranked payers by their invoices.",
        "outcome": "A template now declines a question carrying a month, a weekday, a quarter, a comparison or a name filter it did not read, or a ranking by something it does not name; with Claude asked, Claude writes the query that honours it. Fixed before the chat's sealed set was read. The training found two limits left for the next round: an invoice id written as several parts is not recognised in a lookup, and the navigator reads unseen phrasing far less well than its own.",
        "evidence": "src/shironeko/assistant/query.py unhonoured(); tests/library/test_chat.py; assistant/chat.json by_kind",
    },
    {
        "date": "2026-11-02",
        "kind": "decision",
        "title": "The owner answered gate G3: no partner, so the no-partner branch is taken, and the public evidence is to be extended",
        "what": "In the owner's words: 'i don't think i can get a partner, so we should continue with the public information'; asked how far, the owner chose to close out on the no-partner branch and then extend the public evidence -- the Oklahoma years not yet held, and the ranking tested on the six other public ledgers already held.",
        "outcome": "Gate G3 closed before its horizon, on the branch's own trigger -- no partner in prospect. Steps 1 and 7 were retired rather than left waiting, and the partner stage reads retired. What the project keeps and loses is the register Closure 01 wrote in advance: the findings stay, the commercial claim goes, and whether chasing changes a payment date stays the one claim it does not make.",
        "evidence": "plans/plan.json gates.G3.answered; plans/closure.json status_of_the_gate; progress.py RETIRED",
    },
    {
        "date": "2026-11-02",
        "kind": "correction",
        "title": "Connecticut publishes no lateness: phase A10 had passed it on its columns",
        "what": "Run through the reader's own evaluation, Connecticut was refused for too little on one side of the split -- true, and no explanation. Its invoice date is its payment date on 540,379 of the 540,381 paid invoices the adapter keeps; the publisher's own API, asked for every FY2025 line whose two dates differ, returned none of 881,646; and the 48 extracted invoices with two dates are all invoices paid in several lines on different days.",
        "outcome": "Phase A10's count of new ledgers that pass the rules is two, not three: the rules asked whether both dates are published, never whether they are two dates. The study now asks every ledger first how often its dates are one date, and records a ledger that publishes no lateness with that share rather than evaluating it. The extract stays in the chat's training, where counts and totals over it are still right.",
        "evidence": "studies/public_ledgers.json ledgers.ct; scripts/data/a10_acquire.py docstring; tests/scripts/test_public_ledgers.py",
    },
    {
        "date": "2026-11-02",
        "kind": "data",
        "title": "The Oklahoma years back to FY2008 fetched, and each judged by rules fixed before it was read",
        "what": "All 9 older years -- 36 files, 4.3 GB, the licence the held years carry, in the 29-column layout FY2017 to FY2019 use -- fetched with a checksum on every file, and judged by six rules written before any was read: licence, layout read from each header column for column, every month carrying payments, no export cap, the population the cleaning keeps, and the year being its own.",
        "outcome": "3 join (FY2013, FY2014, FY2015) and 6 are out on the publisher's own files: FY2008 and FY2009 cut at an export cap of 311,073 or 207,382 rows a file, FY2009 with three months missing; FY2010 and FY2011 a third of their lines in a fund style the held years barely use; FY2012 with a file whose first column is named 'Z'; FY2016 with no payments in April to June and two to three times a normal month's lines in January to March. The cap rule knew only round caps and let FY2008 through; it was amended after reading, recorded as such, and the amendment can only take a year out.",
        "evidence": "studies/long_series.json rules, amendments, comparability; src/shironeko/data/long_series.py; us_ap_series/MANIFEST.json",
    },
    {
        "date": "2026-11-02",
        "kind": "build",
        "title": "A second loader for the long series, held equal to the frozen one",
        "what": "The five-year loader and the history builder are frozen by the window's design, and the five-year loader holds every year's payment lines in memory at once. The long series is loaded a year at a time by the frozen loader's own rules, and the history built by attach_history's own steps.",
        "outcome": "The first attempt at eight years' history committed 31 GB on a 15.7 GB machine: the payee grid held every withheld payee -- a key per invoice -- against every month. Those keys can never carry history, so the payee grid was built over named payees alone, and judging the years, loading the series and building its history then took about two minutes. Tests hold the long loader equal to the frozen one row for row over the five held years, and the history equal to attach_history's; no frozen module changed.",
        "evidence": "tests/library/test_long_series.py; scripts/design/b2b7_ui.py NEW_FILES",
    },
    {
        "date": "2026-11-02",
        "kind": "finding",
        "title": "The ranking holds on every public ledger that publishes lateness, and its edge is in invoices, not value",
        "what": "Feasibility 04. The evaluation a reader runs on their own export, run on every public ledger held: 6 evaluated, and Los Angeles again on its own due dates, each lead with a 95 % bootstrap interval.",
        "outcome": "At a fifth of the list the model reaches more late value than sorting by size in 7 of 7 evaluations and finds more late invoices in 7. The value edge is 0.6 to 6.6 points and the invoice edge 4.1 to 17.4: sorting by size already reaches the money. Against the payer's own history alone the model finds more late invoices in 5 of 7, history in 0.",
        "evidence": "studies/public_ledgers.json; docs/studies/Feasibility-04",
    },
    {
        "date": "2026-11-02",
        "kind": "finding",
        "title": "Over eight years a model ages slowly after its first, and the five-year recommendations hold",
        "what": "OKSeries 02. The drift study's questions, by its own method, over FY2013-FY2021 without FY2016: models up to 8 years old, where five years allowed four.",
        "outcome": "A model loses 12.9 AUC points in its first year -- 0.698 a year on, as over five -- and 0.66 a year after that, to 0.651 at 8 years. Agency history loses 0.197 a year on and payee history 0.045, against 0.195 and 0.054. The alert threshold and yearly retraining hold; so does the reading that calibration binds before ranking, once its miss is read by size (0.014 in a model's own year, 0.044 a year on). The drift study's signed average says it does not: over more pairs it cancels, because the sign of a year's miss follows the way the base rate moved.",
        "evidence": "studies/long_series.json ageing, what_decays, recommendations; docs/studies/OKSeries-02",
    },
    {
        "date": "2026-11-02",
        "kind": "data",
        "title": "Step 17 done: the raw data copied to a drive the owner chose, and read back there",
        "what": "On the owner's choice -- a folder they made on their own drive, and everything held locally -- the raw data was mirrored there, 84 files and 7.24 GB, each file hashed at the source and read back from the drive; and b2b7_retention.py --copy-to copied, verified and recorded the 2 files no publisher will serve again.",
        "outcome": "The exposure step 13 declared in print is closed: the payer-persistence findings no longer rest on one disk. Reading the copy back was not a formality -- the drive returned cyclic-redundancy-check errors on 4 freshly written files, which writing them again cleared, and every file then read back true. The code and the registers were already on GitHub; the raw data is what git never held.",
        "evidence": "data/raw/b2b7/MANIFEST.json retention.second_copy; BACKUP.json beside the copy",
    },
    {
        "date": "2026-11-02",
        "kind": "finding",
        "title": "The backup drive is failing: step 17's copy stands, on a disk that cannot be trusted with it alone",
        "what": "At the owner's request the drive the copy was made to -- a 4.66 TB WD My Passport on USB -- was checked with chkdsk in read-only mode, and its own reliability counters were read beside it.",
        "outcome": "Chkdsk stopped in its first stage, 'Errors found. CHKDSK cannot continue in read-only mode', with 198 damaged attribute records among 2,328,832 file records -- in file data and in folder indexes. The drive reports 102 read errors it could not correct and none it could, and a slowest read of 201 seconds, after only 357 hours powered on: damage, not age. Nothing was changed. The copy itself was read back in full after it was written and matched, so step 17 stands as measured; but it rests on a failing disk, so it holds only until the data has a home on another drive. The owner was advised to copy anything that lives only on that drive before any repair (chkdsk /f), to run the maker's diagnostic, and to claim a replacement under warranty.",
        "evidence": "CHKDSK-2026-11-02.txt beside the copy: the scan and the reliability counters as they were read",
    },
    {
        "date": "2026-11-03",
        "kind": "decision",
        "title": "The owner asked for more attractive visualisations, and the design stage re-opened for phase D5",
        "what": "In the owner's words: 'Can you design with even more attractive visualizations for the application'.",
        "outcome": "Phase D5: step 55 checks what each place of the window holds against what it shows, step 56 designs a chart for each question, and step 57 builds them on the owner's go-ahead. The design stage, closed on 30 October, reads open until the owner closes it again.",
        "evidence": "progress.py STAGES; roadmap.json steps 55 to 57; plan.json phases D5 and E9",
    },
    {
        "date": "2026-11-03",
        "kind": "finding",
        "title": "The window holds more than it shows, and two charts drawn from real cycles would have misled",
        "what": "Steps 55 and 56. The result place shows seven of the run report's fields and one ring, and never shows three it holds: the health checks, their thresholds, and what became of earlier lists. Thirteen charts were designed over five places, each drawing only figures the window already holds, and drawn as wireframes from three real cycles on the public Oklahoma example.",
        "outcome": "The wireframes found what a sketch would not: a trend scaled to its own range made a 0.9-point fall look like a collapse, and Home's headline showed only the edge the list wins (+18.9 points in late invoices found) and not the one it loses (-46.1 points in late value). Both are designed out, with seven more flaws; the window's own navy, measured as a data colour, failed, so the charts use a palette measured for colour-blind separation and contrast. Three charts need a figure no report holds, and are left for the owner rather than computed in the window.",
        "evidence": "design/viz.json; design.json R-46 to R-50, C-19, D-26 to D-28, FL-56 to FL-64; Design 07",
    },
    {
        "date": "2026-11-03",
        "kind": "decision",
        "title": "The owner approved the build of the window's charts",
        "what": "In the owner's words: 'go ahead and build it'.",
        "outcome": "Step 57, phase E9, began the same day. The two other decisions Design 07 left open stay open, and their defaults stand: the run report stays frozen, so the three charts that would need a figure no report holds are not built, and the window stays light.",
        "evidence": "design/viz.json answered_by_the_owner, for_the_owner",
    },
    {
        "date": "2026-11-04",
        "kind": "build",
        "title": "The window draws what it holds: thirteen charts on its own canvases",
        "what": "Step 57: gui/charts.py, a view importing only Tk, the window's motion and the house style, and every place drawing through it -- the result at a glance, the home screen's headline and its trend, Past cycles' small multiples, the project's ribbon and its public evidence, and a computed answer's bars -- each chart on a card with its table a click away. The window's model gained read-only accessors for what the charts draw. Twenty-one planned tests written.",
        "outcome": "No logic changed: the 21 frozen modules' fingerprints hold. Looking at the window found what no test had yet: a progress meter animated below its own canvas, because its motion read a position the code had since moved; an invoice column squeezed to an ellipsis; and white counts on the blue at 4.42 to 1, under the window's 4.5 -- each fixed before the tests that now hold it. Two deliberate breaks, a bar moved off its zero and a count printed from the list, each failed the test that guards it.",
        "evidence": "src/shironeko/gui/charts.py; tests/library/test_charts.py, test_gui_app.py, test_gui_model.py; design.json revisions D5",
    },
    {
        "date": "2026-11-04",
        "kind": "correction",
        "title": "A window test that never ran could pass as a skip for want of a display",
        "what": "Every test that opens a window treated any Tk error as 'no display' and skipped. On this project's Windows machine Tcl has now and then failed to read its own library -- 'Can't find a usable init.tcl', about a file that is there -- while the next start in the same run succeeded -- so a window test that had not run was reported as one with nothing to run on.",
        "outcome": "One helper now starts Tk for all of them: no display at all, as on CI's Linux runner, still skips, saying so; any other failure to start is tried again after a pause, and a Tk that never starts fails the test with Tk's own words. A test of the helper, needing no display, holds all three.",
        "evidence": "tests/library/tkstart.py, test_tkstart.py; test_gui_app.py, test_charts.py, test_launcher.py, test_navigator.py",
    },
    {
        "date": "2026-11-06",
        "kind": "decision",
        "title": "The owner asked for everything pending to be completed, committed and pushed",
        "what": "In the owner's words: 'Complete anything pending, then commit and push'.",
        "outcome": "Phases D5 and E9 -- the window's charts, designed on 3 November and built on 3 and 4 November -- and the window tests' Tk start were committed as 16304a4 and pushed. Their fifteen new files are dated by that commit, which is why this day has its event. Nothing else was pending that is the project's to do: two decisions stay with the owner, whether to unfreeze the run report for the three charts that would need it and a dark theme, and the design stage, re-opened for phase D5, closes when they say.",
        "evidence": "git log 16304a4; design/viz.json for_the_owner",
    },
    {
        "date": "2026-11-06",
        "kind": "decision",
        "title": "The owner asked for a dark theme, and left the other two decisions to be made for them",
        "what": "In the owner's words: 'A dark theme is needed, i'll let you decide on the other two'. The other two were the ones Design 07 left them: whether any of three charts was worth a figure no report holds, and whether to close the design stage again.",
        "outcome": "Phase D6 opened -- step 58 checks every colour against a dark surface, step 59 designs the theme -- and E10 (step 60) builds it. Of the three charts only the edge at every depth was judged worth it: it tells a team how far down the list to work, only the cycle can measure it, and it needs no frozen module. The ageing view and the list's make-up were not, being what an accounting system and the list's own filters already show. The design stage was to close once D6 was reviewed clean. Each is recorded as decided by Claude on the owner's word, not as theirs.",
        "evidence": "design/viz.json answered_by_the_owner, delegated_by_the_owner, needs_a_logic_change; design.json D-29, D-30",
    },
    {
        "date": "2026-11-06",
        "kind": "finding",
        "title": "A dark theme cannot reuse a single colour of the light window's chrome or its chart palette as they are",
        "what": "Step 58: every colour the window and its charts draw, measured against a dark surface.",
        "outcome": "On the dark surface the light window's headings would be 1.5 to 1 and its muted text 2.49 to 1, against the 4.5 text needs; and the charts' palette, measured on the dark card, fails the lightness band a dark chart allows -- its orange is too light. One colour had two jobs: the light window's navy was its headings' colour and its sidebar's fill, and no dark value can be both. So the window's colours became roles, each with a value in each theme -- every pair of text and background passing in both, the lowest 6.47 to 1 in light and 6.07 in dark -- and the charts got a dark palette of their own, measured on the dark card, the statuses unchanged.",
        "evidence": "design/viz.json validation_dark, window_themes, palette_dark_is_the_validated_one",
    },
    {
        "date": "2026-11-06",
        "kind": "build",
        "title": "The window in the dark, designed, and the design stage closed",
        "what": "Step 59: the theme, the switch and the curve specified in the three parts that change -- the window takes its colours from a theme and changes it by making itself again from what it holds; the charts carry a palette for each theme and draw the edge at every depth; and the cycle measures that edge from the same two orderings as the edge at a fifth.",
        "outcome": "Two requirements, three decisions and six flaws -- among them the system's own buttons ignoring a dark theme, light colours left behind after a switch, and a curve read as a promise at every depth -- each answered, and fourteen tests planned for the build. The review found nothing untraced and every check passed, so the design stage was closed on the owner's word; Design 08 published.",
        "evidence": "design.json R-51, R-52, D-29 to D-31, FL-65 to FL-70, revisions D6; progress.py STAGES; Design 08",
    },
    {
        "date": "2026-11-07",
        "kind": "build",
        "title": "The window in the dark, built: a theme chosen in the window, and the edge measured at every depth",
        "what": "Step 60: gui/theme.py, the window's colours by role in each theme; the window made in the theme in force, Tk's clam coloured from the dark roles where the system's own look ignores colours, and the title bar asked to follow; Light, Dark or System beside Motion, kept apart from a cycle's choices; a switch that makes the window again from what it holds; the charts' dark palette; and the cycle's edge measured at every twentieth of the list as well as at a fifth, drawn as V-14 on a cycle's result and a past cycle. Fourteen planned tests written.",
        "outcome": "No frozen module changed. Every figure at a fifth is the one before, held by a test that keeps the old function beside the new, and the three real cycles of Design 07 run again with the curve came out with every other figure and every row as before. A switch takes under a fifth of a second and keeps the store, the place, a result, the choices on Run a cycle and the chat's conversation; while work runs it is refused and the sidebar says why. Looking at the window found the title bar left white -- Windows ignores the request until a window is shown -- and the curve's labels written over its own line; both fixed before the tests were final.",
        "evidence": "src/shironeko/gui/theme.py, app.py, charts.py, model.py, cycle.py; tests/library/test_theme.py, test_edge.py, test_charts.py, test_gui_app.py, test_gui_model.py; design.json revisions D6",
    },
    {
        "date": "2026-11-07",
        "kind": "finding",
        "title": "On a real cycle the list's edge in invoices holds well past a fifth, and its gap in value narrows the deeper it is worked",
        "what": "The curve measured on the newest of Design 07's three real cycles on the public Oklahoma example, run again with step 60's cycle.",
        "outcome": "The edge in late invoices found is +8.6 points at 5 % of the list, +18.9 at a fifth, highest at 30 % (+19.3) and +17.2 at half. The edge in late value is -63.8 points at 5 %, -46.1 at a fifth and -25.6 at half, narrowing at every step to nothing at all of the list. So the fifth every report reads is not where the edge peaks, and the value the list gives up is largest at the very top. One cycle on one public ledger: a reading, not a rule.",
        "evidence": "design/viz.json drawn_from.cycles.2.edge_by_depth; Design 08, section 5",
    },
    {
        "date": "2026-11-07",
        "kind": "correction",
        "title": "A card whose label wrapped drew its figure over the label's second line",
        "what": "Since step 57 a card put its figure at a fixed height. 'Late invoices in the top fifth' wraps to two lines at the window's usual width, and its second line was drawn under the figure -- in both themes -- unnoticed until the dark window was looked at.",
        "outcome": "The figure now sits beneath the label however many lines it takes; a card whose label fits on one line is drawn exactly as before.",
        "evidence": "src/shironeko/gui/app.py Card",
    },
    {
        "date": "2026-11-07",
        "kind": "decision",
        "title": "The owner asked for the charts' missing read-outs to be dealt with in this session",
        "what": "In the owner's words: 'Do this task here: Build or retire the chart hover read-outs'. The task was the one step 60 flagged: Design 07 gave every chart a read-out on hover, and step 57 built none.",
        "outcome": "Built rather than retired: Design 07 specified them and the owner had approved that design as it stood -- 'go ahead and build it' -- so building them finishes approved work, where retiring them would have changed it. Step 61, phase E11.",
        "evidence": "roadmap.json step 61; plan.json phase E11; design.json FL-71",
    },
    {
        "date": "2026-11-07",
        "kind": "build",
        "title": "Every chart reads out its marks: the read-outs Design 07 specified, built",
        "what": "Step 61: one mechanism in gui/charts.py -- each chart records where its marks are and the row of its table each reads, and the canvas shows that row in a box beside the pointer; on the charts read along time, age or depth (V-8, V-9, V-13, V-14) a hairline snaps to the nearest point. Wired into every chart but V-10, whose bars print every figure already. Three tests, the ones FL-71 planned.",
        "outcome": "A read-out is its mark's own row of the table, so it never holds a figure the table does not, and it is drawn in the palette of the theme in force. Reading the rows one under another showed two tables whose headings made sense only side by side -- 'by size' twice in V-14, 'interval' twice in V-12 -- and each heading now stands on its own. No frozen module changed.",
        "evidence": "src/shironeko/gui/charts.py; tests/library/test_charts.py; design.json FL-71",
    },
    {
        "date": "2026-11-07",
        "kind": "decision",
        "title": "The owner asked for everything pending to be finished, committed and pushed -- and whether the original problem is solved",
        "what": "In the owner's words: 'Complete anything pending, then commit and push. Check if we have solved our original problem statement'. The problem statement was B2B-7 -- late payment is structural, not exceptional -- answered by invoice-level prediction and collections prioritised by expected recovery; its stage asked what problem and for whom, whether it can be solved, and whether solving it pays.",
        "outcome": "Half of it. Solved: lateness is predictable and rankable on real ledgers -- AUC 0.806 to 0.899 on four, 0.698 a year after training and about 0.65 seven and eight years on -- the list finds more late invoices than sorting by size in 42 of 42 replayed Oklahoma cycles and on every public ledger evaluated, and it ships as a tool a team runs on its own export, sending nothing anywhere. Not solved: whether working the list gets invoices paid earlier is measured nowhere, and only a partner could measure it; it pays as cash nowhere -- a chase pays through earlier payment only above an invoice of about GBP 6,387 -- and as collector time only above about 293,500 invoices a year, which 1 of 4 real ledgers clears; and every real ledger is a government payer's. Phases D6, E10 and E11 were committed as 3963d44 and pushed.",
        "evidence": "audits/audit4.json feasibility F-1 to F-9 and growth; plans/closure.json survival; studies/public_ledgers.json in_one_line; studies/long_series.json; git log 3963d44",
    },
    {
        "date": "2026-11-07",
        "kind": "decision",
        "title": "The owner asked whether methods exist for the unsolved half, and for the real-time ones",
        "what": "In the owner's words: 'check if there exists any methods to solve those and find out various real-time methods to solve them'.",
        "outcome": "Phase A12, step 62: the methods outside the project -- in trials, laws, data catalogues and current practice -- for each unsolved gap, each with its evidence named and of a stated kind, and the project's own figures recomputed where a method changes their inputs.",
        "evidence": "roadmap.json step 62; plan.json phase A12",
    },
    {
        "date": "2026-11-07",
        "kind": "finding",
        "title": "Methods exist for all three unsolved gaps, and only the business-to-business chase effect still needs a live book",
        "what": "Fifteen methods from nineteen sources read that day, three of them randomised trials and one a vendor's claim, recorded as one.",
        "outcome": "Five studies elsewhere -- business tax debts, court fines, small-business loans, buy-now-pay-later -- found reminders move payment, a letter raising payment of business tax debts by about 25 percentage points; none is a supplier's invoice. An automated reminder instead of seven minutes of a person brings the cash break-even from about GBP 6,387 to about GBP 80 for a text, below 71.9 % of Oklahoma's invoices, and pennies for an email -- but a chase's cost cancels out of the model's own value, so what the model adds becomes where a person's call goes, when to remind and which payers to spare. UK law already gives a supplier GBP 40 to 100 per late invoice and interest. Smart Data Foundry holds pseudonymised UK small-business invoices, open to researchers by application: the first commercial invoices within reach without a partner.",
        "evidence": "plans/methods.json; tests/scripts/test_methods.py; Methods 01",
    },
    {
        "date": "2026-11-07",
        "kind": "decision",
        "title": "The owner asked for phase A12 to be finished and committed",
        "what": "In the owner's words: 'complete everything and commit to github'.",
        "outcome": "Methods 01, its register and its tests, the README's document and raw-file counts, and every regenerated register and document were committed as 237a81b and pushed, with Audit 03 reading 8 of 8 and the suite 705 passed.",
        "evidence": "audits/audit3.json health H-1 and H-8; git log 237a81b",
    },
    {
        "date": "2026-11-07",
        "kind": "decision",
        "title": "The owner chose to build two of Methods 01's methods: reminders before due, and the statutory sums",
        "what": "In the owner's words: 'build the pre-due reminder list and statutory sums column'. Of the three decisions Methods 01 left with the owner, the one that needed only a build.",
        "outcome": "Phase E12, step 63: the cycle writes beside its list the invoices to remind before they fall due and the statutory sums the overdue ones carry, and the window shows them. Their form was decided with them (D-32): a file beside the list, since the list's own columns are its frozen output contract, and the team's own systems sending, since the cycle opens no network connection.",
        "evidence": "roadmap.json step 63; plan.json phase E12; design.json D-32",
    },
    {
        "date": "2026-11-10",
        "kind": "build",
        "title": "Each cycle writes its follow-ups beside the list: the reminders before due and the statutory sums",
        "what": "src/shironeko/followups.py, called by the cycle once the list is written, and a third view of a cycle's result in the window -- the gap Methods 01 found in the list answered (FL-72), on a requirement of its own (R-53).",
        "outcome": "followups.csv beside each list: every invoice falling due before the next cycle -- a week ahead, or as long as the last cycle came before this one -- the likeliest to be paid late first, each to be reminded the day before it falls due; then every overdue invoice with the fixed sum of section 5A of the Late Payment of Commercial Debts (Interest) Act 1998 -- GBP 40, 70 or 100 -- and interest at 8 % over the Bank of England's reference rate for the half-year it began in, worked from the Bank Rate changes as read on 7 November, on what it still owes. An invoice the trial holds, or in dispute, is marked and given neither; a ledger in another currency gets no sums, and one naming none has them worked as pounds, which the run report says. The file is formula-safe, listed with the list, summed in the sealed record and pruned with it; nothing is sent. On the generated ledger's two cycles a month apart, 23 and then 169 invoices to remind, and 34 and 33 overdue with a sum. Fourteen tests; no frozen module changed.",
        "evidence": "src/shironeko/followups.py; tests/library/test_followups.py; design.json FL-72, R-53, D-32",
    },
    {
        "date": "2026-11-10",
        "kind": "decision",
        "title": "The owner asked for step 63 to be committed and pushed once its checks finished",
        "what": "In the owner's words: 'go ahead and commit and push when it finishes'.",
        "outcome": "The follow-ups, their registers, the README and every regenerated document were committed as 1838432 and pushed, with Audit 03 reading 8 of 8 and the suite 719 passed. The first audit run had read 7 of 8: a button the window offered mapped to no catalogue action, and the suite had run before the documents were rebuilt; the button was mapped and the audit run again.",
        "evidence": "audits/audit3.json health H-1 and H-8; git log 1838432",
    },
    {
        "date": "2026-11-10",
        "kind": "decision",
        "title": "The owner asked again whether the original problem is solved, now that the follow-ups are built",
        "what": "In the owner's words: 'check if the original problem is solved now', and then, of the answer, 'yes, record it in the timeline and commit'.",
        "outcome": "Still half of it, as on 7 November: Audit 04, recomputed that day, gives the same verdicts. Lateness is predictable and rankable on four real ledgers -- AUC 0.806 to 0.899, and 0.698 a year on with the calibrator refitted -- and the list beats sorting by size in 42 of 42 replayed cycles. Whether working the list gets invoices paid earlier is measured nowhere (F-9); it pays not as cash, a person's chase paying for itself only above an invoice of about GBP 6,387 (F-7), and as collector time only above about 293,500 invoices a year, which 1 of 4 real ledgers clears (F-8); and no ledger is a commercial book (F-4). Steps 62 and 63 gave the tool two cheaper ways to act -- reminders before due, and the statutory sums -- but measured neither, and neither is the model's own value: the sums are owed on every late invoice whatever its rank, and a reminder goes to every invoice falling due. What the prediction adds is still where a person's call goes, and when. Only a live book can settle the first two parts; Smart Data Foundry's invoices, by application, the third.",
        "evidence": "audits/audit4.json feasibility F-1 to F-4 and F-7 to F-9, and verdict; plans/methods.json gaps",
    },
    {
        "date": "2026-11-10",
        "kind": "finding",
        "title": "The trained models checked: the predictor reproduces every figure recorded for it, and the language parts are the weak ones",
        "what": "In the owner's words: 'perform a check on AI model we trained and if it's working or not'. A fresh run of the predictor on every public ledger held, with the code as it stood, beside what the registers recorded; two monthly exports of Oklahoma's file through the cycle as a team would run it; and the assistants' own registers read. The run itself was a check, kept as no register.",
        "outcome": "The predictor works. All eight evaluations recorded on 2 November came out the same, intervals included: an AUC of 0.673 to 0.899 on the ledgers evaluated, and more late invoices found than sorting by size on every one. Trained on shuffled labels it ranks at 0.491, which is chance. Through the cycle it trained on 132,793 matured invoices, and four months on -- the late rate having risen from 20.9 % as calibrated to 25.0 % -- the health checks alarmed and the cycle refitted the calibrator, as designed; on the 319,526 invoices matured since training its top fifth held 39.3 % of the late ones, against 21.6 % sorting by size. Two things the check found stale in Audit 04: its first verdict reads four ledgers, and two of the six now evaluated rank under the 0.75 it sets -- the ACT at 0.719 and Urbana at 0.673; and it still calls the navigator unmeasured. The language parts are weaker: on their own sealed sets the chat is fully correct on 81 %, the navigator on 57 % and the record assistant on 23 %.",
        "evidence": "studies/public_ledgers.json ledgers; assistant/chat.json sealed and navigator.sealed; assistant/assistant.json measured.sealed.answers; audits/audit4.json feasibility F-1 and F-16",
    },
    {
        "date": "2026-11-10",
        "kind": "decision",
        "title": "The owner asked for the AI parts to be combined into one and rebuilt, and chose its scope and how it is judged",
        "what": "In the owner's words: 'Let's concentrate on the AI model, combine all the AI model into one and reconstruct it efficiently'. Asked what one should cover and how it should be measured, they chose from the options put to them: 'One assistant + predictor as its tool', and 'Fresh sealed sets first'.",
        "outcome": "The design stage re-opened for phase D7, steps 64 and 65 -- one assistant over the record assistant, the navigator, the chat and its query tool, with the predictor unchanged and called as its tool (D-34), judged on a fresh sealed set written before any of its code (D-35) -- and phase E13, steps 66 and 67, to build it and read that set once.",
        "evidence": "design.json owner_choices D-34 and D-35; roadmap.json steps 64 to 67; plan.json phases D7 and E13",
    },
    {
        "date": "2026-11-10",
        "kind": "build",
        "title": "One assistant designed, its sealed set written first, and built over the parts as its skills",
        "what": "Design 09: five requirements (R-54 to R-58), one new part (C-20), four decisions and five flaws answered. Then, before any of the assistant's code, one definition of a correct reply -- each kind judged by its own part's rule, and three new kinds for the predictor's output -- and a fresh sealed set, every item under half the content words of every other set's, on ledgers no development case uses, its fingerprint recorded in the design. Then the build: one entry point, one text layer, one index over the record and the window's catalogue, and one intent model -- a regularised multinomial model over the parts' own signals and the message's words, fitted on every part's development cases, each phrasing's cases kept on one side of every fold.",
        "outcome": "src/shironeko/assistant/one.py, intent.py, text.py and one_sets.py; the window's chat and the command line ask it. Two new skills read the predictor's output as written: why an invoice is where it is on the list, and when to remind it or what the Act lets its supplier claim. The safety rules stay rules, in code the model cannot reach: a secret or pasted rows are kept on the machine first, a ledger question no template fits is declined, and a write is only ever proposed. Profiling the first runs found most of a turn spent searching a ledger's thousands of names for ones the question does not hold; a plain test before each search removed it, held to the old answers by an equivalence test -- 72 turns in 0.7 seconds where they took 15.",
        "evidence": "design.json revisions D7, requirements R-54 to R-58, one_assistant; tests/library/test_one.py; tests/library/test_query.py; Design 09",
    },
    {
        "date": "2026-11-10",
        "kind": "finding",
        "title": "The fresh sealed set, read once: the one assistant is ahead by what it adds, not by understanding other wordings better",
        "what": "156 sealed cases, 137 of them with an answer, asked of the assistant with the model choosing the skill and of the parts with the chat's rules choosing, the same skills behind both; each kind then handed to whichever did at least as well.",
        "outcome": "Fully correct: 50 % for the assistant against 45 % for the parts; the skill right on 65 % against 60 %; nothing sent anywhere and nothing that writes run by either. The whole of the lead is what the parts cannot do at all -- the predictor's three kinds, right on 10 of 14 -- and one more question about the record. On what the parts already did the two are level on 27 kinds; the rules are ahead on two, by one case in 20 on requests and two in six on one kind of lookup, so the gate left the navigator and an invoice's row to the rules, and the other 31 kinds to the assistant. Both fall well short of their development figures -- 82 % and 79 % -- and one failure is shared and plain: asked in other words on other ledgers, a lookup of one invoice by its id is right on none of 27 cases for the assistant and two for the parts. The assistant as adopted is not given a sealed figure: the gate chose it on those cases, so it would flatter. On its first run the stage took 79 seconds, against the 843 the parts' two stages had taken between them.",
        "evidence": "assistant/one.json sealed, development and gate",
    },
    {
        "date": "2026-11-11",
        "kind": "correction",
        "title": "Four things found reading the gate, the window and the whole suite against the build, each recorded; the reading stands",
        "what": "The hand-over as first written followed the rules whenever they chose a skill left to them -- and with a ledger loaded the rules read any question naming an invoice as one about its row, so the predictor's two skills, the assistant's one clear gain, would have been lost there (FL-78). The assistant read the record's index when it was made, and the Find box asked it, on the window's own thread: the window would have stood still for seconds, or minutes after the record changed (FL-80). Holding the parts' baseline to the chat's own register showed that the floor the chat's stage adopted on 1 November was recorded and never applied (FL-79). And when the whole suite ran, the navigator's own guard found one of its sealed requests standing, word for word, inside one of the fresh set's: a short request passes a rule about shared words and can still be held whole in a longer one (FL-81).",
        "outcome": "The rules now keep a skill only against the skills the rules can choose. The assistant is made at once and reads on its first turn; the Find box asks the navigator directly, as before. The chat's adopted floor is left for the next round: applying it changes what was read. The fresh set is kept as it was read, that one request with it -- neither build had seen it -- and the navigator's guard now names both sealed modules. The sealed set was not read again -- it was read with nothing handed over, which the correction does not touch -- and the register says the code changed after the reading, and why.",
        "evidence": "design.json flaws FL-78 to FL-81; assistant/one.json sealed.since_reading; tests/library/test_one.py; tests/library/test_navigation.py",
    },
    {
        "date": "2026-11-11",
        "kind": "correction",
        "title": "Audit 04's first and sixteenth verdicts brought up to date: neither holds as it read",
        "what": "In the owner's words: 'Do this task here: Bring Audit 04's F-1 and F-16 up to date'. The check of the trained models on 10 November had found both stale. F-1 -- can invoices be ranked on real ledgers -- still read the four ledgers held when it was written and said every one was above its bar of 0.75, after Feasibility 04 had evaluated two more under it. F-16 -- will the navigator work -- still said unmeasured, after the navigator had been read against its sealed requests on 1 November.",
        "outcome": "Each now reads the registers that measured it, by a rule fixed in the audit's script. F-1, by its own rule unchanged: does not hold on every ledger -- an AUC of 0.673 to 0.899 across six real ledgers, four above the bar and two under it, the ACT Government at 0.719 and Urbana at 0.673; the ranking is weaker there, not absent, the list finding more late invoices than sorting by size on all seven evaluations. F-16, by the bar F-15 sets the record assistant: does not hold -- it takes 57 % of its unseen requests to the right place, fully correctly, and runs nothing that writes. The audit now counts 4 that hold, 6 with conditions, 5 that do not and 1 unmeasured, and its verdict stands with one condition said aloud: feasible as a collector-time product for large books, the ranking checked on the team's own ledger first. The chronology's entries of 7 and 10 November quote the four ledgers' range, 0.806 to 0.899, as the audit then read.",
        "evidence": "audits/audit4.json feasibility F-1 and F-16, feasibility_counts, brought_up_to_date and verdict; studies/public_ledgers.json ledgers; assistant/chat.json navigator.sealed",
    },
    {
        "date": "2026-11-15",
        "kind": "correction",
        "title": "The one assistant's development figure was an error of its own stage: on its own the model is no better than the rules",
        "what": "Asked in the window, with invoices loaded, what one of the project's gates is, the one assistant sent the question to the navigator. The cause was in the stage that fitted and measured it: it gave each development case its ledger by the name of its kind, and the chat's kind for a question about the record shares its name with the record assistant's -- so eighteen of the chat's questions were asked without their ledger, when the model was fitted and when it was measured (FL-82). The model never saw a question about the record arrive with invoices loaded, and neither set could show it: the sealed set asks about the record with no ledger at all.",
        "outcome": "Asked rightly, the model on its own is fully correct on 78 % of the development cases, against 79 % for the parts -- not the 82 % against 79 % reported on 10 November -- and on none of those eighteen, where the rules are right on all. The model is kept as it was fitted and read: a new fit needs the sealed set read again, which is the next round's and the owner's to call. What changed is the hand-over: a kind the sealed set does not measure is not handed over, so with a ledger loaded what the rules send to the record or to the window stays theirs. So adopted, the assistant is fully correct on 82 % of the development cases and behind the parts on no kind; its lead there is the predictor's three kinds, the window's requests and one question about the record. The sealed reading stands: no sealed case is of that kind.",
        "evidence": "assistant/one.json development, gate.rules_keep_with_a_ledger and sealed.since_reading; design.json flaws FL-82; tests/library/test_one.py",
    },
    {
        "date": "2026-11-16",
        "kind": "decision",
        "title": "The owner called everything left: the commit, a second round of the assistant, the design stage closed",
        "what": "What was left on 15 November was put to the owner as a list of four: commit and push; fit the model again on the corrected cases, which needs the sealed set read a second time; close the design stage; and the bar reused for Audit 04's F-16, to change if they preferred another. In the owner's words: 'Do all the above'.",
        "outcome": "Phases D7 and E13 committed and pushed. A second round, step 68 in a new phase E14: the model fitted again and the sealed set read a second time, round one kept in the register as it was read. The design stage closed by the owner that day, with phase D7 designed, built and read. F-16's bar stays the one F-15 sets the record assistant: no other was named.",
        "evidence": "git 38b79f1; assistant/one.json sealed.read_because and previous_rounds; plans/roadmap.json step 68; plans/plan.json phase E14; the design stage's closing in src/shironeko/progress.py; audits/audit4.json feasibility F-16",
    },
    {
        "date": "2026-11-16",
        "kind": "finding",
        "title": "Round two: fitting the model again moved nothing on the sealed set",
        "what": "The intent model fitted again with every development case asked in the context of what it is -- 470 cases, its regularisation chosen again under grouped cross-validation -- and the fresh sealed set read a second time: the assistant with the model choosing, the parts with the chat's rules choosing, as in round one. Nothing else was changed, so that whatever moved could be read as the fit's.",
        "outcome": "As read, 52 % fully correct for the assistant against 46 % for the parts, where round one read 50 % and 45 %. Neither point is the model's: the assistant and the parts gained the same two cases, in kinds where both answer with the same skill. One was counted right by the time of day (FL-83, the next entry); the other is a question about the record, which has grown since 10 November. Without the clock's case round two is 51 % against 45 % -- 70 and 62 of 137 -- the assistant ahead by the same eight cases as in round one, the skill right on 65 % against 60 % as before, and the gate unchanged: the navigator and an invoice's row stay with the rules, the other 31 kinds go to the assistant. On the development cases the model on its own is now ahead of the rules, 81 % against 79 %, where round one's was level with them at 78 %; as adopted the assistant is fully correct on 82 %, as before, and behind the parts on no kind. So choosing the skill better is not what the sealed set is short of. What it gets wrong, both ways of choosing get wrong: one invoice looked up by its id in other words, the window's requests in unseen phrasing, the record's own answers.",
        "evidence": "assistant/one.json sealed, sealed.known_since, previous_rounds, development and gate",
    },
    {
        "date": "2026-11-16",
        "kind": "correction",
        "title": "The time of day a ledger was loaded could be counted as a right answer; in round two one sealed case was",
        "what": "Round two read two cases more than round one for the assistant and for the parts alike, so not by the model's doing. One was traced without asking a sealed question again. A reply that ran a query or read a row ends with a note of when its file was loaded, to the minute; the chat's definition counts a value right when the reply prints it, anywhere; and the hour the stage loaded its ledgers on 16 November is one sealed ledger's count of payers. That kind's cases were all wrong in round one, read at another hour, with the same skill chosen and the same tool answering.",
        "outcome": "The stages' ledgers are now loaded at no time of day -- their note says so in words -- so no figure of a stage moves with the clock; a test holds it, and holds the fault itself. Measured again without it, the development figures of the chat and of the one assistant are what they were in the run before, to the case: no development case was resting on the clock. A reading already taken is kept as it was read, with what is known of it typed beside it: round two's figures without that case are worked out from its own counts, round one's reading held no such case, and the chat's own sealed reading of 1 November is bounded -- five of its 127 questions at most have an answer the clock stated that day -- not corrected, since reading a sealed set again is the owner's to call. No decision rests on the fault: each gate compared two systems read in one run, with one time in their replies. Looking for the cause also found a ledger's names of one length searched in an order that differed from run to run (FL-84); the order is now the names' own.",
        "evidence": "design.json flaws FL-83 and FL-84; assistant/one.json sealed.known_since; assistant/chat.json known_since; tests/library/test_one.py; tests/library/test_query.py",
    },
    {
        "date": "2026-11-16",
        "kind": "finding",
        "title": "Asked as the window asks it, the assistant answers a listed invoice's facts with its follow-up, and loses a follow-up that names no invoice",
        "what": "Round two's model was asked made-up questions the way the window's chat asks them -- a store with two cycles, the export loaded -- and round one's model the same questions beside it. The lesson of 15 November: a new model is checked where it is used, not only through its stage.",
        "outcome": "The two models choose alike on every one of them, so the second round changed nothing a user of the window would see. Both answer as they should why an invoice is where it is, when to remind it, what to claim on it, a count, a payer's median and a question about the record. Both get two things wrong that neither set asks. A plain question about an invoice that is on the list -- its amount, its payer, when it is due -- is answered with its follow-up, not its row: the model reads an invoice on the list as a matter for the predictor's skills, and the hand-over lets those stand against the rules' row (FL-78). And a follow-up that names no invoice, after an answer about one, goes to the record or the window: the model does not see what the conversation was about, so the carrying-over built on 11 November is never reached. Recorded as FL-85 and left as found: a correction changes how the assistant chooses on the kinds where the sealed set found its whole lead, and needs cases written for it and a sealed reading -- a third round, the owner's to call.",
        "evidence": "design.json flaws FL-85; src/shironeko/assistant/one.py choose, signals and held_to_rules",
    },
]


def sh(*args) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()


def commits_by_date() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for line in sh("log", "--reverse", "--date=short", "--pretty=format:%h|%ad|%s").splitlines():
        h, d, subject = line.split("|", 2)
        out.setdefault(d, []).append({"commit": h, "subject": subject})
    return out


def runs_by_date() -> dict[str, int]:
    """Stage runs the run ledger records on each day, in local time as the commits' dates are.
    Work done one day and committed the next still shows here: on 25 October the build of 22 and
    23 October was committed at once, and those days had no commit of their own."""
    out: dict[str, int] = {}
    for line in (OUT / "records" / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            day = str(datetime.fromisoformat(json.loads(line)["at"]).astimezone().date())
        except (ValueError, KeyError, TypeError):
            continue
        out[day] = out.get(day, 0) + 1
    return out


def main() -> None:
    commits = commits_by_date()
    man = json.loads((RAW_DATA / "b2b7" / "MANIFEST.json").read_text(encoding="utf-8"))
    acquisitions: dict[str, list[dict]] = {}
    for key, ds in man["datasets"].items():
        for f in ds["files"]:
            acquisitions.setdefault(f.get("downloaded", "?"), []).append(
                {
                    "dataset": key,
                    "file": f["file"],
                    "rows": f.get("rows") or 0,
                    "bytes": f.get("bytes") or 0,
                }
            )

    events = sorted(EVENTS, key=lambda e: (e["date"], EVENTS.index(e)))
    days = sorted({e["date"] for e in events})
    kinds: dict[str, int] = {}
    for e in events:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1

    # an event must not claim a date on which the repository shows no activity at all: a commit,
    # a download, or a stage run the committed run ledger recorded
    runs = runs_by_date()
    known = set(commits) | set(acquisitions) | set(runs) | {str(date.today())}
    unanchored = sorted({e["date"] for e in events if e["date"] not in known})
    by_runs_alone = sorted(
        {e["date"] for e in events if e["date"] in runs and e["date"] not in commits}
    )

    doc = {
        "generated": str(date.today()),
        "first_day": days[0],
        "last_day": days[-1],
        "span_days": (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days + 1,
        "active_days": len(days),
        "events": events,
        "counts_by_kind": kinds,
        "commits_by_date": commits,
        "acquisitions_by_date": acquisitions,
        "runs_by_date": runs,
        "event_dates_anchored_by_runs_alone": by_runs_alone,
        "unanchored_event_dates": unanchored,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "records" / "timeline.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(f"{len(events)} events over {doc['span_days']} days ({doc['active_days']} active)")
    print("  " + "  ".join(f"{k}:{v}" for k, v in sorted(kinds.items())))
    if unanchored:
        print(f"  WARNING unanchored dates: {unanchored}")
    print(f"wrote {OUT / 'records' / 'timeline.json'}")


if __name__ == "__main__":
    main()
