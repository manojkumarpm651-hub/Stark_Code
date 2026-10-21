# Stark_Code — Project Shironeko

[![ci](https://github.com/manojkumarpm651-hub/Stark_Code/actions/workflows/ci.yml/badge.svg)](https://github.com/manojkumarpm651-hub/Stark_Code/actions/workflows/ci.yml)

A machine-learning project that predicts **which business-to-business invoices will be paid
late** and turns the prediction into a **ranked collections work list** — so a finance team's
limited chasing time lands on the invoices that most need it.

Python 3.13, CPU-only, one shared environment in `Dependencies/`, one project in
`Project Shironeko/`. Every number in every document is produced by a script from the data
in this repository's manifest; nothing is typed in by hand.

## Status — 21 October 2026

| | |
|---|---|
| **Problem** | B2B-7 from the brainstorm: late payment is structural (43–51 % of B2B credit sales overdue in the US and UK; a median large UK company pays 20 % of its invoices late). |
| **Feasibility** | Feasible with conditions, re-audited and still standing. The ranking beats the obvious heuristic on real data by 5.5 points of late-value capture (95 % interval [5.1, 5.9]) and is robust to the lateness threshold. Three limits now carry numbers: see Audit 02. |
| **Evidence base** | Four public datasets plus a five-year invoice-level series, **2.70 GB**: UK statutory payment reports, the Australian Payment Times register, Oklahoma state vendor payments (FY2017–FY2021, 4.19 M invoices), and an IBM demo ledger. All 35 files re-hashed against their manifests. |
| **Audit 01** | 26 data issues and 16 methodological loopholes catalogued; most closed with validation, leakage tests, bootstrap intervals, rolling cutoffs, calibration, survival analysis, cross-fitting and a difference-in-differences design. |
| **Audit 02** | The feasibility verdict and the roadmap re-examined as 15 falsifiable claims. 11 confirmed, 4 did not. The verdict survives. One shipped defect found (the model over-predicts by 12.6 points in the top decile on real data, and v0.1's own calibration step makes it worse) with a tested fix, since applied; two roadmap items built, measured, and removed. |
| **Solution v0.1** | Built: calibrated synthetic B2B ledger → leak-tested feature pipeline → calibrated model with per-invoice reasons, recalibrated on a matured cohort before scoring → ranked collections work list. On unseen months: AUC 0.79, calibration error 0.02; the top fifth of the list captures 85 % of eventually-late value among not-yet-due invoices vs 80 % for largest-first. Those figures are measured on the generated ledger — read them with Audit 02, F-3. |
| **Roadmap 01** | The change record (35 releases, 7 corrections), 10 remaining steps with what finishes each, and a data audit: 6 candidate sources assessed, 2 verified, 2 rejected, and the 8 field groups a partner ledger would have to carry. |
| **Timeline 01** | 44 dated events over 35 days — 6 decisions, 4 acquisitions, 13 builds, 9 findings and 12 corrections. Dates are checked against git and the dataset manifest, and the generator refuses to leave an unevidenced date unreported. |
| **Repository** | Pruned 2 October 2026: the dependency stack cut to what the project imports (1.98 GiB and 181 packages → **0.58 GiB and 53**), plus a regenerated 573 KB work list, a config template nothing read, two docstring-only packages and four unused directories. |
| **Phase A1** | Done. Behaviour 01's M10 is reclassified as selection-dominated (the builder never read `hardening.json`, which is why the correction sat unpublished for twelve days), and the work list now labels every row `prediction` or `prior` and routes payers without history to a credit-control rule. |
| **Evidence** | `Project Shironeko/evidence/` — all 35 raw files re-hashed and verified against their manifests (2.70 GB), a column profile of each dataset and of the five-year series after loading, and a licensed extract from the four sources whose licence permits one. No extract of the IBM sample: our manifest classes it as not for redistribution. |
| **Phase A2** | Done. Five complete fiscal years acquired (FY2017–FY2021, 4.19 M invoices, 2.18 GB). The late rate runs 11.84 %–14.61 % across the five years, peaking in FY2020 (FY2017 11.95 % to FY2021 14.39 %); a model loses 13.5 AUC points the moment it leaves its own year and then stops falling. Agency history carries that loss (−0.195), payee history transfers (−0.054) — so the premise holds and the single-year headline does not transfer in full. |
| **Phase A3** | Done. Five per-retrain checks with every threshold traced to A2, walked over the five known years: quiet on the training year, alarming exactly where the rate moved. Plus a committed real-data fixture so CI finally tests the real path — 0 → 7 real-data tests running there. |
| **Audit 03** | The project's account of itself audited against the repository: 12 claims, **11 confirmed**. Five of the roadmap's ten steps were finished and all five still recorded as open, because status was a string someone had to remember to change; the evidence folder covered 19.6 % of the data held; the five-year study had no document; and four smaller defects in print. Status is now measured from the repository by `shironeko.progress`, with a check asserting the registers and the repository cannot give two answers. |
| **Phase A4** | Done, and it changed what the project is. Nine named cost assumptions, each ranged and varied, and **Gate G2 answered**. The cash case fails by one to two orders of magnitude: one chase pays for itself only above a **£6,387** invoice, against medians of £237 and £2,520. The capacity case pays above roughly **290,000 invoices a year** (240k–430k across the three year pairs). On the way there, a check that held the trees fixed and varied only the calibrator found that the cross-year edge loss is **calibration drift, not ranking decay** — the same trees score −0.012 stale and **+0.015 recalibrated** at identical AUC. |
| **Phase A5** | Done. **Track A is complete.** Step 10's title names four tools; its definition of done names four capabilities, so the capabilities were built and each tool had to earn its place. Tuned against a rolling-origin objective the model came out **0.021 worse in its own year and 0.025 better a year later** — the opposite of the usual tuning story, because the objective selects for transfer and picks a smaller, more regularised model. Optuna **kept** (+0.016 over random search on the same budget); MLflow **declined** for an append-only ledger that commits; DVC **declined for now**, with the exposure recorded. |
| **Data provenance** | Verification is not versioning. All 35 files hash-check, and only **10 of 12 sampled can actually be fetched back**: the UK register is a live export and the Australian file is gone from a publisher that is still up. Both sit behind the persistence correlations the project rests on. |
| **Phase A6** | Done, and it took back three of the four things A4 and A5 had concluded. **Re-ranking** is a trade, not a fix: probability-ordering finds 40.7 % of late invoices against 25.7 % but reaches 48.2 % of late value against 88.7 %, so the list can now be built either way and the switching condition is written down. **Tuning** does not repeat: across three seeds and two tuning years the in-year cost showed in all six runs and the cross-year benefit in five, mean range including zero — **do not adopt**. The **payer-identity signal** is dismissed; across five years the gap is 0.011, 0.041, 0.017, 0.035, 0.053, which is noise and not a trend. |
| **Step 6** | Done. The partner trial redesigned and **sized against the question it exists to answer**. Rate primary (value needs 25× the sample), capped value secondary declared underpowered, within-payer assignment, three cycles as a floor. The finding: three cycles detect A4's central assumption about chase effectiveness (12.3 pts, reachable in two) and **cannot distinguish its pessimistic case from no effect** — that needs **eleven**. Three cycles can find a good result and cannot rule out the bad one. |
| **Closure 01** | No partner yet, so the no-partner branch was resolved against the registers instead of left as four bullets. **8 of 11 headline claims outlive the gate closing** — what is lost is the commercial claim, not the findings: the synthetic headline (already retired as circular), the cost case (4 of its 9 inputs are unmeasured) and the chase assumption under it. The five-year Oklahoma series becomes the headline it had been all along. Two things came out of writing it. **The gate cannot close as written** — it asks about a horizon the plan never gives a value, while the risk register claimed it forced the decision by a deadline, so the mitigation was the drift it was written to prevent; corrected, and setting the date is the owner's call. And three of the branch's four actions are publishing, while **the fourth is engineering G3 never blocked**: a generic ledger schema so a supplier can evaluate the model without a data-sharing agreement. |
| **Run it on your own ledger** | Built 15 October: a generic schema, an adapter that maps an arbitrary export onto it, and one entry point from file to answer — so a supplier can judge the model on their own book **without a data-sharing agreement and without sending anybody their data**. Four columns required (invoice id, payer id, invoice date, amount); everything else is derived or optional with its cost stated. It refuses two things rather than guessing: a file with no due date **and** no terms (assuming a term invents the label) and a mixed-currency book. ~~Finding from the worked example: the published feature set scores 0.485 on real data against 0.749 without the calendar-growing features.~~ **Withdrawn 18 October by step 15** — see Phase A7. The number reproduces, but it was the demo file, not the features: Oklahoma's files record *payments*, so an old invoice is in one only because it was paid late. The evaluator now detects and removes that payment-selected head. |
| **Phase A7** | Done except step 17, which is yours. **Step 15 withdrew my own 15 October finding.** It reproduces at three seeds (gap +0.264) — and with the payment-selected head removed on an *identical* test set it becomes **−0.009**; on the five-year series in clean invoice-year cohorts the published set **wins every year pair** (−0.023, −0.011, −0.013, −0.010). The mechanism I gave was backwards: dropping the four features I said were extrapolating changed nothing (0.482), and dropping month and the December–January flag recovered the whole gap — they had learned where an invoice sat in a payment file. Its last clause needed a second *real* ledger, and IBM's sample is demonstration data, so it waited on a partner until Feasibility 02 found three — now done. **Step 16**: the five-year study published as its own result, **OKSeries 01**. **Step 17**: a mechanism that makes a verified second copy or records the decision not to — **waiting on your choice of destination**. |
| **Feasibility 02** | 19 October. Spot-checking two portals the data audit had written off confirmed them — Delaware and Vermont publish no invoice date — and the same search found three that publish both dates: **Los Angeles, Fulton County GA and Baton Rouge**. 1,177,058 invoices fetched, tested against rules fixed before the data was read: **all three are feasible second real invoice ledgers.** Payer persistence 0.66–0.83 by the rule Oklahoma passes at 0.83; AUC 0.81–0.89; the work list beats sorting by size on each, and on two of them sorting by size is **worse than random**. **Los Angeles carries agreed due dates** in two of its three systems — the first lateness in the project measured against terms anyone agreed — and there the 30-day convention behind every Oklahoma figure **overstates lateness 4.7×**. Our own Oklahoma files hold an unused spend category with a 56-point lateness spread. All government payers, so F-6 and S-7 stay open. It closed **step 15**: on twelve year pairs across the three, the published features beat the subset in every one but a +0.003 tie, so the 15 October withdrawal holds on four real ledgers. |
| **Layout** | 20 October. Every file sorted into a folder by the kind of work it is, with one set of names across `scripts/`, `reports/b2b7/` and `docs/` — data, studies, solution, audits, plans, records — so the script that computed a number, the JSON that holds it and the document that prints it are found the same way. 130 files moved as exact renames, so each keeps its history on GitHub. Doing it found one defect that would have shipped with it: Record 01 dated every material by its path, so all 130 would have looked new on the day they moved. It now follows renames. |
| **Stages** | 21 October. The owner closed problem statement, data planning and requirement analysis on 20 October, and the registers now carry it as a lifecycle: each stage's exit clauses are measured from the repository the way every step's definition of done is, and all of them hold. What the stages could not finish is carried forward by name — steps 1 and 7 wait on a partner, step 17 on the owner's external drive (now recorded as deferred), gate G3 on a horizon — and two field groups, contact events and credit control, exist in no public source, so the design has to capture them itself. Re-running everything after the move also found four records that had drifted — a declaration date that moved with every run, a check that recorded no counts, a verdict line that contradicted the one below it, a stale docstring — each corrected where it is produced. |
| **Design 01** | The first design document. **Eighteen requirements** consolidated from six places, each traced to the measurement or test that set it — 11 already met by tested code, 6 for the design, 1 waiting on a partner; a **ten-part operating cycle** a finance team runs on its own ledger every collections cycle, of which three parts exist as tested modules, three are extended, one moves into the package and three are new (delivery, the scheduler, and the trial's assignment and contact log); and its **decisions**, each with its evidence and what would reverse it. It reverses one research default on evidence already held: the product **ranks on probability**, because the product is collector time and that is the buyer the ranking study's own switching condition names. **One decision was yours** (step 21): how the list reaches a collector. Design 01 recommended a local batch tool — a tool that runs where the ledger already is needs no data-sharing agreement, and that agreement is the one thing no supplier has given — and **you chose it on 21 October**. |
| **Design 02** | Step 22: the **seven parts that are new, move or extend, specified before any is built** — where each will live, its interface, the data it passes, its rules, what it refuses — with **33 planned tests**, each naming the requirements it proves, so **all 18 requirements now trace to a component and a test**. The delivery is the local batch tool you chose: one command a team runs on its own export. Specifying found what laying out had not: the credit-control fields enter through ingest, so ingest extends — and they **never reach the model** (decision D-13), because an export carries today's hold status on invoices raised long before the hold, and holds are placed because invoices went late. |
| **Design review** | 21 October. Step 23, the last of the design stage: the design checked against its requirements in code — every requirement traces to a component and a test, everything the design must meet is served by a part that changes, everything called met has a written test today, every decision constrains a named component (or, for D-12, says it concerns the project), and every planned test has its own name. **Seven checks pass; nothing is untraced.** It also records what the build must not forget: two tests move with the guard, and R-5's citations with them, and the work list's new `credit_action` column changes the output contract. **The design stage is done.** |
| **Next** | **Close the design stage and open the build** — your call; the build starts from Design 02's specifications. Alongside it, **step 17**, deferred by you on 19 October: the project will be copied to an external drive, after which `b2b7_retention.py --copy-to` on that drive verifies and records the copy. Steps 1 and 7 need a partner; gate **G3**'s horizon is still unset. |

## Results at a glance

| Question | Answer | Where |
|---|---|---|
| Do late payers keep paying late? | Yes. Correlation of a payer's lateness with its own next period: **0.86** (UK, 95,899 company-periods) and **0.87** (Australia, 71,528 entity-periods). Worst quartile pays 53 % late next period; best 3 %. Both rest on files neither publisher will serve again — reproducible from this project's copy, not from source. | Feasibility 01, Test 1; Reproducibility 01 |
| Can invoices be ranked before they fall due? | Within one fiscal year, yes: AUC **0.811** [0.808, 0.814] on 173,256 real invoices, stable across five cutoffs, three label definitions and five seeds. It does not hold across years — **0.70** one year on (Phase A2). | Feasibility 01, Audit 01, Audit 03 X-4 |
| Are the probabilities themselves trustworthy? | They are now, once the calibrator is refreshed. Frozen at training time it predicted 53.2 % where 40.6 % were late — and the shipped isotonic step widened that to 23.3; refitting on a recent window closes it to 4.1. Both repairs are monotone, so ranking was never affected. | Audit 02, F-1 |
| How does it do on a customer it has never seen? | AUC **0.775** against 0.826 for known payers — a 2.1-point cost on a payer-disjoint split, and new payers pay *better*, not worse. The first answer (0.713, twice as likely to be late) was wrong: a third of the ledger had a withheld payee name and counted as known. | Audit 02, F-2 and D-1 |
| Is the ranked list better than "largest invoice first"? | Working the top fifth of the list finds 57 % of all late invoices (random: 20 %); with the largest 5 % of amounts capped, 91 % of late value vs 86 % for amount-first. | Feasibility 01, Test 2 |
| Why are invoices paid late? | Not deadline-hugging or month-end batching (not seen). Weak penalties (USD 0.95 interest on a median late invoice), long payment terms, invoice size, habit and the payer–payee relationship (supported). | Behaviour 01 |
| Do payment codes work? | Mostly selection: better payers sign. The July 2021 UK reform itself produced −2.4 points (SE 0.53) for signatories. | Audit 01, H7 |

## The documents

In `Project Shironeko/docs/`, a folder for each kind. Each is built by the generator of the
same name in `scripts/documents/` — `build_audit_03.py` builds Audit 03 — from the JSON in
`reports/b2b7/`, so a correction is a re-run rather than an edit.

| Folder | Document | What it is |
|---|---|---|
| `summaries/` — the whole project in one place | Summary 02 | **Start here.** The whole project in one document: what stands, the gates, every phase and event, what was taken back, where each step stands, what comes next, and an index of every report |
|  | Summary 01 | The whole project in plain terms, for readers without a data background |
| `topic-choice/` — how the problem was chosen | Brainstorm 01 | 19 evidenced B2B/B2C pain points from 21 primary sources; 22 ML ideas scored |
|  | Analysis 01 | Effect-first re-ranking; unbiased → biased transition; tiers with requirement checks |
| `studies/` — what the data shows | Feasibility 01 | Data acquired, three tests (persistence, ranking, real company data), verdict, next steps |
|  | Behaviour 01 | The payer psychology matrix: twelve payment-timing mechanisms tested against the data |
|  | Costcase 01 | What the work list is worth: nine named assumptions varied, the break-even made explicit, the calibration diagnosis, and gate G2 answered both ways it can be |
|  | Reproducibility 01 | What was adopted and what was declined: the four capabilities step 10 asks for, each tool judged against a measurement, and what each decision gives up |
|  | OKSeries 01 | The five-year Oklahoma study as the project's result: how lateness behaves, how far ahead it is predictable, what decays and why, and what the files are not |
|  | Feasibility 02 | Three municipal invoice ledgers found and tested — Los Angeles, Fulton County, Baton Rouge — what Los Angeles's due dates actually are, and the columns in our own Oklahoma files we never read |
| `solution/` — running the model | Runbook 01 | Monitoring and retraining: five checks with thresholds traced to measurements, what to do when each fires, what deliberately does not alarm, and the CI guard |
| `audits/` — the audits of the work | Audit 01 | Leftovers, data-issue register, loophole register, what changed, software topology |
|  | Audit 02 | The feasibility verdict and the roadmap as 15 falsifiable claims, each tested; the revised verdict and the re-ranked roadmap |
|  | Audit 03 | Every step taken in order, the project's account of itself audited against the repository, the five-year study that had no document, and what is left with status measured rather than recorded |
| `plans/` — what comes next | Roadmap 01 | The change record, the remaining steps with their definitions of done, and the data audit — what exists, what each step needs, and what only a partner can supply |
|  | Roadmap 02 | The execution plan: Track A (no partner, 11 working days), Track B (partner-gated), three decision gates, and what to do if no partner appears |
|  | Trial 01 | The protocol for the first partner engagement: what is measured, how long it must run, why the money is a secondary endpoint, and the threat the design creates for itself |
|  | Closure 01 | What the project becomes if the partner gate closes: which claims outlive it, what is permanently lost, what is still worth building, and what expires if a partner arrives later |
| `records/` — what happened when, and what exists | Timeline 01 | The project as a chronology: 44 dated events over 35 days, the corrections in order, and what the sequence shows |
|  | Record 01 | Every tracked material in date order, what is in which folder, and the audit of whether they still form a connected whole |
| `design/` — the solution the analysis hands over to | Design 01 | The first design document: the requirements traced to the measurements that set them, the operating cycle and the contracts between its parts, and every design decision with its evidence and what would reverse it |
|  | Design 02 | The parts the design adds, specified: each new, moved or extended component's interface, data, rules and refusals, the tests that will prove it, and the requirement-to-test matrix step 23 reviews |

## Evaluating it on your own ledger

Nothing here reaches the network, and no data leaves the machine. Start with the worked
example on Oklahoma's public file to see what the output looks like:

```bash
Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution/b2b7_evaluate_ledger.py" --demo
```

Then point it at an export of your own. Write a mapping template, correct it, and run:

```bash
Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution/b2b7_evaluate_ledger.py" --file ar.csv --template mapping.json
```

```bash
Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution/b2b7_evaluate_ledger.py" --file ar.csv --mapping mapping.json --out result.json
```

**Required**: invoice id, payer id, invoice date, amount. **Derived when absent**: due date
(from terms, or from a `--net-terms` default you declare), terms, days late, the label.
**Optional, each with its cost reported**: settlement date, write-offs, disputes, currency.

It refuses rather than guesses in two cases. A file with no due date *and* no terms cannot be
labelled — assuming thirty days invents the label and the resulting figures are
indistinguishable from real ones, so the assumption has to be declared on the command line.
And a mixed-currency book is refused, because the work list is value-ranked by default and
would be comparing unlike amounts.

What it reports, beyond the score: what it had to assume and what each assumption costs; a
leakage check run on *your* data rather than on this project's fixtures; how many invoices
were too recent to have an observable outcome; which features put your test period outside
the training range; and the comparison that answers the actual question — the model against
sorting by size, against payer history alone, and against random, at a fifth of the list.

It does not answer whether chasing an invoice changes when it is paid. Nothing in a ledger
does. See **Trial 01** for the experiment that would.

## Getting started

```powershell
# environment (Python 3.13; 53 packages, ~0.6 GB)
python -m venv Dependencies\.venv
Dependencies\.venv\Scripts\python.exe -m pip install -r Dependencies\requirements-lock.txt
Dependencies\.venv\Scripts\python.exe -m pip install -e "Project Shironeko"

# checks
Dependencies\.venv\Scripts\python.exe -m pytest -q Dependencies\tests         # environment guardrails
cd "Project Shironeko"; ..\Dependencies\.venv\Scripts\python.exe -m pytest -q # project tests

# the whole analysis pipeline, in order, fail-fast (over half an hour with the data present;
# the five-year drift study and the cost model are the slowest stages)
..\Dependencies\.venv\Scripts\python.exe scripts\b2b7_pipeline.py --docs
```

`Dependencies/install.ps1` rebuilds the environment from scratch; `-Lock` uses exact pins.

## Data

Raw data is git-ignored (505 MB). `Project Shironeko/data/raw/b2b7/README.md` records every
file's source URL, licence, size, row count and SHA-256 so it can be re-acquired exactly.

| Source | Grain | Licence |
|---|---|---|
| UK Payment Practices and Performance Reporting (Department for Business and Trade) | company × half-year, 114,986 reports | Open Government Licence v3 |
| Australian Payment Times Reports Register (Treasury) | entity × period, 84,456 reports, payments to small businesses | CC BY 4.0 |
| State of Oklahoma vendor payments FY2019 (OMES) | payment line, 1.17 M lines → 852,604 invoices | CC BY |
| IBM Watson Analytics accounts-receivable sample | invoice, 2,466 | demo data, no explicit licence |

Loaders (`src/shironeko/data/`) validate every frame against a pandera schema and record
every row they drop; their parquet caches live in `data/interim/`.

## Layout

One set of folder names runs through `scripts/`, `reports/b2b7/` and `docs/`, so the script that
computed a number, the JSON that holds it and the document that prints it are found the same way:
`scripts/studies/b2b7_drift.py` writes `reports/b2b7/studies/drift.json`, which OKSeries 01 in
`docs/studies/` is built from.

```
Stark_Code/
├── Dependencies/              shared venv, layered requirements, lockfile, rebuild script
│   └── tests/                 environment guardrails (right Python, every layer importable)
├── Project Shironeko/
│   ├── src/shironeko/         paths · progress (status, measured) · data (validated loaders,
│   │                          schemas) · features (known-at-time) · synth (calibrated ledger)
│   │                          · models (late payment, work list) · monitoring (per-retrain
│   │                          checks) · docstyle (the house style every document is built in)
│   ├── scripts/               b2b7_pipeline runs the 26 stages below in dependency order;
│   │   │                      validate is opt-in behind --search (hours), transfer behind --retest
│   │   ├── data/              fetch, record, verify, keep: the manifest, provenance, retention,
│   │   │                      the evidence folder, the CI fixture. ok_series_* and fs2_acquire
│   │   │                      reach the network, so they run once, outside the pipeline
│   │   ├── studies/           feasibility · au · behaviour · drift · cost · ranking · validate ·
│   │   │                      reproducibility · transfer · feasibility2
│   │   ├── solution/          solution_run · evaluate_ledger (your own ledger) · monitor
│   │   ├── audits/            hardening · audit2 · audit3
│   │   ├── plans/             roadmap · plan · trial · closure
│   │   ├── records/           timeline · record
│   │   ├── design/            the design stage: requirements, components, decisions
│   │   └── documents/         one generator per document
│   ├── reports/b2b7/          the JSON every document is built from, in the folder named like
│   │                          the script that writes it; the work lists in solution/ are ignored
│   ├── reports/figures/b2b7/  the figures, the same way
│   ├── docs/                  the twenty-two documents: topic-choice · studies · solution ·
│   │                          audits · plans · records · summaries · design
│   ├── evidence/              checksums, profiles, licensed extracts, per-phase figure tracing
│   ├── models/                late_payment_v0.1.joblib (ignored)
│   ├── data/                  raw (ignored) · interim caches (ignored) · manifests (tracked)
│   └── tests/                 library/ (leakage properties, data contracts, the real-data fixture,
│                              the model, monitoring, the registers) · scripts/ (each study's
│                              decision rules, every document building) · fixtures/
├── .github/workflows/ci.yml   lint + both test suites on Ubuntu and Windows
└── pyproject.toml             language pin (>=3.13,<3.14), ruff and pytest config
```

## Methods and tooling

scikit-learn, LightGBM, statsmodels (fixed-effects and difference-in-differences), lifelines
(Kaplan–Meier, Cox), pandera (validation), matplotlib, python-docx. Deliberately not adopted
yet: feature stores, model servers, workflow engines — wrong size for one model on static data.
DVC, MLflow and Optuna remain proposed rather than adopted, and Audit 02 moved them down the
roadmap: they are hygiene, not the thing standing between the project and a defensible claim.

## Roadmap

Full detail in **Roadmap 01**: what finishes each step, what it would change, and what data it
needs; the schedule is in **Roadmap 02** and what remains is in **Audit 03**, Section 5.
Twenty-three steps, twenty measured done. The analysis stages are closed and the design stage
is done; what remains is the owner's copy of the data (step 17) and two
steps that need a partner -- a real partner ledger and the intervention test, whose protocol is
already written. What the project
becomes if no partner arrives is in **Closure 01**, written while the gate was still open. Status is computed from the repository by
`shironeko.progress`, not recorded by hand — Audit 03 (V-2) found five finished steps still
marked open.

1. ~~**Synthetic B2B ledger**~~ done (v0.1): calibrated to UK/AU persistence and lateness
   quartiles, terms mix, dispute and size effects, weekly runs, credit notes, write-offs.
2. ~~**Feature pipeline**~~ done (v0.1): expanding and trailing customer history, trend,
   exposure, invoice signals; leak-tested.
3. ~~**Model and work list**~~ done (v0.1): calibrated classifier + days-late regressor;
   giants by amount, the rest by expected late value; segment, action and reason per row.
4. ~~**Refit the calibrator on a rolling recent window**~~ done, with prior correction as the
   fallback (`LatePaymentModel.recalibrate` / `.set_prior`, both monotone so list order never
   changes). A drift stress test induces a base-rate shift on every run: top-decile
   over-statement +6.1 points frozen, +0.0 prior-corrected, +2.7 refitted. Building it
   surfaced a second trap — a cohort of invoices that have *settled* reads low, because the
   slow payers are still open (0.290 vs 0.209), so the cohort is aged past a maturity horizon
   instead (Audit 02, F-1).
5. ~~**Stop withheld payee names fusing into one payer**~~ done. Found while auditing the data
   requirement: 267,115 Oklahoma invoices — 31.3 % of the ledger, 33 % of its value — shared
   one key and inherited a fake payer history. Each now carries its own key and no history; a
   contract test forbids any key holding over 5 % of invoices (Audit 02, D-1).
6. **A real partner ledger.** Every remaining uncertainty is a question only real
   invoice-level B2B data can answer, and the generated ledger hides the one defect real data
   exhibits (F-3).
7. **Extend Oklahoma across fiscal years.** FY2008–FY2027 is published at invoice level under
   the same licence and the project uses one year. The only way to measure real base-rate
   drift and set the recalibration cadence and monitor thresholds from evidence. Verified
   available; a day or two of harmonising-loader work.
8. **Report unseen-payer performance separately**; route low-history payers to a
   credit-control rule rather than a prediction (F-2).
9. **A cost model** — cost per chase, uplift per chase, cost of capital — with its assumptions
   named and varied. Turns value captured into a case, and gives the trial an endpoint (F-5).
10. **Monitor the base rate, prediction PSI and realised top-decile calibration** per retrain.
    Feature PSI, which the old plan would have alerted on, sits at 1.07–2.32 while nothing has
    degraded (S-2).
11. **Redesign the partner trial**: rate endpoint, value capped at the 95th percentile as a
    secondary, within-payer randomisation, three or more cycles. As written it could only
    detect effects above 15.7 points (S-4).
12. **Make the first partner engagement an intervention test**, not a model demonstration.
    Nothing in the project — or in any public dataset — tests whether chasing an invoice
    changes when it is paid (S-7).
13. **A committed real-data fixture plus a metric-floor test in CI.** Today 0 of 4 real-data
    tests run there (S-3).
14. **Correct Behaviour 01's M10 narrative** from `hardening.json`: a 3.3× overstatement,
    already fixed in the data and not in the prose (S-6).
15. **DVC, MLflow, Optuna, group k-fold wired into the pipeline.** Worth doing; not what
    stands between the project and a defensible claim (S-5).

**Tested and dropped:** exponentially-weighted history and trend-stratified calibration. Both
were built and measured against the segment gap they were meant to close; neither moved it
(mean absolute gap 0.048 → 0.052 and 0.047). The gap is a limit of the ledger's own columns,
and the segments that show it are an artefact of generated data (S-1).

**Rejected data source, recorded as a warning:** San Francisco publishes 8.18 M vendor-payment
rows under a public-domain dedication with no date column except the fiscal year. Lateness
needs two dates. An invoice date is the rare field in government payment data, and Oklahoma's
having one is why it is the project's only large real invoice-level source.

## Conventions

- Documents are built from JSON; edit the generator, not the `.docx`.
- Raw data never enters git; the manifest does.
- Commits and pushes happen only when the owner asks.
- Data flows one way, `raw → interim → processed`. Only `raw/` is precious, and it is never
  overwritten; everything downstream is rebuilt by code, so a corrupted intermediate is never a
  crisis and no transformation lives only in a notebook cell someone ran once.
- Status is measured, not typed: `shironeko.progress` reads it from the repository.
- A file lives in the folder for its kind of work: a stage in `scripts/<kind>/`, the JSON it
  writes in `reports/b2b7/<kind>/`, its figures in `reports/figures/b2b7/<kind>/`, and the
  documents in `docs/<kind>/`.

### Adding a dataset

1. Fetch it into `data/raw/b2b7/<source>/` with a script in `scripts/data/`, and record it in that folder's
   `MANIFEST.json` with its licence, grain, row count and SHA-256.
2. Check how it was *selected*. A file of payments made contains old invoices only because they
   were paid late; the evaluator's `drop_payment_selected_head` catches that before any time split.
3. Give it a `pandera` schema with cross-field checks, or map it onto the generic ledger schema
   through `ledger_adapter`.
4. Validate **before** caching, and record what was dropped and why.
5. Write its measurements to a JSON in `reports/b2b7/<kind>/` from a pipeline stage in
   `scripts/<kind>/`, with any decision rule fixed in code before the data is analysed, and build
   documents from that JSON.

The project's worst data defects were all of this kind and all invisible downstream: a frame
cached before validation, 31 % of a ledger sharing one payer key, and a payment-selected file
evaluated as an invoice ledger -- the last of which cost a published finding.
