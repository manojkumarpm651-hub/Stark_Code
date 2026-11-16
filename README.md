# Stark_Code — Project Shironeko

[![ci](https://github.com/manojkumarpm651-hub/Stark_Code/actions/workflows/ci.yml/badge.svg)](https://github.com/manojkumarpm651-hub/Stark_Code/actions/workflows/ci.yml)

A machine-learning project that predicts **which business-to-business invoices will be paid
late** and turns the prediction into a **ranked collections work list** — so a finance team's
limited chasing time lands on the invoices that most need it.

Python 3.13, CPU-only, one shared environment in `Dependencies/`, one project in
`Project Shironeko/`. Every number in every document is produced by a script from the data
in this repository's manifest; nothing is typed in by hand.

## Status — 16 November 2026

| | |
|---|---|
| **Headline** | **The Oklahoma series** — the project's own measurement, and the one a reader can check: invoices paid by a US state, 4.19 M over the five comparable years FY2017–FY2021 and 7.14 M over the long series FY2013–FY2021 without FY2016. Lateness is predictable from history at AUC **0.833** within a year and **0.698** a year on, and after that a model ages slowly — **0.651** at 8 years. What decays is the paying agencies' behaviour, not the payees'. On every public ledger that publishes lateness (6 of the 7 held), the ranking reaches more late value and finds more late invoices than sorting by size, every interval clear of zero. It is not a commercial book (F-6), and whether chasing an invoice changes when it is paid (S-7) is **the one claim the project does not make**: without a partner, nobody records a contact. |
| **Problem** | B2B-7 from the brainstorm: late payment is structural (43–51 % of B2B credit sales overdue in the US and UK; a median large UK company pays 20 % of its invoices late). |
| **Feasibility** | Feasible with conditions, re-audited and still standing. The ranking beats the obvious heuristic on real data by 5.5 points of late-value capture (95 % interval [5.1, 5.9]) and is robust to the lateness threshold. Three limits now carry numbers: see Audit 02. |
| **Evidence base** | Four public datasets plus the Oklahoma series, **7.03 GB**: UK statutory payment reports, the Australian Payment Times register, Oklahoma state vendor payments (FY2017–FY2021, 4.19 M invoices; and FY2008–FY2016, fetched for the long series, of which FY2013, FY2014, FY2015 pass its rules), and an IBM demo ledger. Checked: all 71 raw files re-hashed against their manifests. Six more public ledgers sit beside them under manifests of their own (Feasibility 02, phase A10). |
| **Audit 01** | 26 data issues and 16 methodological loopholes catalogued; most closed with validation, leakage tests, bootstrap intervals, rolling cutoffs, calibration, survival analysis, cross-fitting and a difference-in-differences design. |
| **Audit 02** | The feasibility verdict and the roadmap re-examined as 15 falsifiable claims. 11 confirmed, 4 did not. The verdict survives. One shipped defect found (the model over-predicts by 12.6 points in the top decile on real data, and v0.1's own calibration step makes it worse) with a tested fix, since applied; two roadmap items built, measured, and removed. |
| **Solution v0.1** | Built: calibrated synthetic B2B ledger → leak-tested feature pipeline → calibrated model with per-invoice reasons, recalibrated on a matured cohort before scoring → ranked collections work list. On unseen months: AUC 0.79, calibration error 0.02; the top fifth of the list captures 85 % of eventually-late value among not-yet-due invoices vs 80 % for largest-first. Those figures are measured on the generated ledger — read them with Audit 02, F-3. |
| **Roadmap 01** | The change record (52 releases, 7 corrections), 10 remaining steps with what finishes each, and a data audit: 6 candidate sources assessed, 2 verified, 2 rejected, and the 8 field groups a partner ledger would have to carry. |
| **Timeline 01** | 117 dated events over 61 days — 31 decisions, 7 on data, 27 builds, 32 findings and 20 corrections. Dates are checked against git and the dataset manifest, and the generator refuses to leave an unevidenced date unreported. |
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
| **Step 6** | Done. The partner trial redesigned and **sized against the question it exists to answer**. Rate primary (value needs 25× the sample), capped value secondary declared underpowered, within-payer assignment, three cycles as a floor. The finding: three cycles detect A4's central assumption about chase effectiveness (12.2 pts, reachable in two) and **cannot distinguish its pessimistic case from no effect** — that needs **eleven**. Three cycles can find a good result and cannot rule out the bad one. |
| **Closure 01** | No partner yet, so the no-partner branch was resolved against the registers instead of left as four bullets. **11 of 14 headline claims outlive the gate closing** — what is lost is the commercial claim, not the findings: the synthetic headline (already retired as circular), the cost case (4 of its 9 inputs are unmeasured) and the chase assumption under it. The five-year Oklahoma series becomes the headline it had been all along. Two things came out of writing it. **The gate cannot close as written** — it asks about a horizon the plan never gives a value, while the risk register claimed it forced the decision by a deadline, so the mitigation was the drift it was written to prevent; corrected, and setting the date is the owner's call. And three of the branch's four actions are publishing, while **the fourth is engineering G3 never blocked**: a generic ledger schema so a supplier can evaluate the model without a data-sharing agreement. **You answered the gate on 2 November: no partner, so the branch is taken** — and Closure 01 now records each of its four actions as carried out, and where (phase A11). |
| **Run it on your own ledger** | Built 15 October: a generic schema, an adapter that maps an arbitrary export onto it, and one entry point from file to answer — so a supplier can judge the model on their own book **without a data-sharing agreement and without sending anybody their data**. Four columns required (invoice id, payer id, invoice date, amount); everything else is derived or optional with its cost stated. It refuses two things rather than guessing: a file with no due date **and** no terms (assuming a term invents the label) and a mixed-currency book. ~~Finding from the worked example: the published feature set scores 0.485 on real data against 0.749 without the calendar-growing features.~~ **Withdrawn 18 October by step 15** — see Phase A7. The number reproduces, but it was the demo file, not the features: Oklahoma's files record *payments*, so an old invoice is in one only because it was paid late. The evaluator now detects and removes that payment-selected head. |
| **Phase A7** | Done except step 17, which is yours. **Step 15 withdrew my own 15 October finding.** It reproduces at three seeds (gap +0.264) — and with the payment-selected head removed on an *identical* test set it becomes **−0.009**; on the five-year series in clean invoice-year cohorts the published set **wins every year pair** (−0.023, −0.011, −0.013, −0.010). The mechanism I gave was backwards: dropping the four features I said were extrapolating changed nothing (0.482), and dropping month and the December–January flag recovered the whole gap — they had learned where an invoice sat in a payment file. Its last clause needed a second *real* ledger, and IBM's sample is demonstration data, so it waited on a partner until Feasibility 02 found three — now done. **Step 16**: the five-year study published as its own result, **OKSeries 01**. **Step 17**: a mechanism that makes a verified second copy or records the decision not to — **waiting on your choice of destination**. |
| **Feasibility 02** | 19 October. Spot-checking two portals the data audit had written off confirmed them — Delaware and Vermont publish no invoice date — and the same search found three that publish both dates: **Los Angeles, Fulton County GA and Baton Rouge**. 1,177,058 invoices fetched, tested against rules fixed before the data was read: **all three are feasible second real invoice ledgers.** Payer persistence 0.66–0.83 by the rule Oklahoma passes at 0.83; AUC 0.81–0.90; the work list beats sorting by size on each, and on two of them sorting by size is **worse than random**. **Los Angeles carries agreed due dates** in two of its three systems — the first lateness in the project measured against terms anyone agreed — and there the 30-day convention behind every Oklahoma figure **overstates lateness 4.7×**. Our own Oklahoma files hold an unused spend category with a 56-point lateness spread. All government payers, so F-6 and S-7 stay open. It closed **step 15**: on twelve year pairs across the three, the published features beat the subset in every one but a +0.002 tie, so the 15 October withdrawal holds on four real ledgers. |
| **Layout** | 20 October. Every file sorted into a folder by the kind of work it is, with one set of names across `scripts/`, `reports/b2b7/` and `docs/` — data, studies, solution, audits, plans, records — so the script that computed a number, the JSON that holds it and the document that prints it are found the same way. 130 files moved as exact renames, so each keeps its history on GitHub. Doing it found one defect that would have shipped with it: Record 01 dated every material by its path, so all 130 would have looked new on the day they moved. It now follows renames. |
| **Stages** | 21 October. The owner closed problem statement, data planning and requirement analysis on 20 October, and the registers now carry it as a lifecycle: each stage's exit clauses are measured from the repository the way every step's definition of done is, and all of them hold. What the stages could not finish is carried forward by name — steps 1 and 7 wait on a partner, step 17 on the owner's external drive (now recorded as deferred), gate G3 on a horizon — and two field groups, contact events and credit control, exist in no public source, so the design has to capture them itself. Re-running everything after the move also found four records that had drifted — a declaration date that moved with every run, a check that recorded no counts, a verdict line that contradicted the one below it, a stale docstring — each corrected where it is produced. |
| **Design 01** | The first design document. **Nineteen requirements** consolidated from six places, each traced to the measurement or test that set it — 11 already met by tested code, 7 for the design (the seventh, R-19, added when the flaw check found nothing covered a list being safe to open), 1 waiting on a partner; a **ten-part operating cycle** a finance team runs on its own ledger every collections cycle, of which three parts exist as tested modules, three are extended, one moves into the package and three are new (delivery, the scheduler, and the trial's assignment and contact log); and its **decisions**, each with its evidence and what would reverse it. It reverses one research default on evidence already held: the product **ranks on probability**, because the product is collector time and that is the buyer the ranking study's own switching condition names. **One decision was yours** (step 21): how the list reaches a collector. Design 01 recommended a local batch tool — a tool that runs where the ledger already is needs no data-sharing agreement, and that agreement is the one thing no supplier has given — and **you chose it on 21 October**. |
| **Design 02** | Step 22: the **seven parts that are new, move or extend, specified before any is built** — where each will live, its interface, the data it passes, its rules, what it refuses — with **33 planned tests**, each naming the requirements it proves (48 once the flaw check added its own), so **every requirement traces to a component and a test**. The delivery is the local batch tool you chose: one command a team runs on its own export. Specifying found what laying out had not: the credit-control fields enter through ingest, so ingest extends — and they **never reach the model** (decision D-13), because an export carries today's hold status on invoices raised long before the hold, and holds are placed because invoices went late. |
| **Design review** | 21 October. Step 23, the last of the design stage: the design checked against its requirements in code — every requirement traces to a component and a test, everything the design must meet is served by a part that changes, everything called met has a written test today, every decision constrains a named component (or, for D-12, says it concerns the project), and every planned test has its own name. **Seven checks pass; nothing is untraced.** It also records what the build must not forget: two tests move with the guard, and R-5's citations with them, and the work list's new `credit_action` column changes the output contract. **The design stage is done.** |
| **Flaws and Design 03** | 21 October. You closed the design stage and asked for the build, in an order: document the design completely, check it for flaws, build and simulate, confirm everything still works, then an AI assistant with a retrieval pipeline. Step 24 read every part against the code it extends and found **13 flaws** before anything was built — two high: a payer name or invoice id that would **run as a formula** when the list is opened, and a first cycle with **no model to score with** — each fixed by a rule and a planned test, mitigated with what remains stated, or accepted with its reason. Step 25, **Design 03**: the whole design in one document, from who uses the tool to how it is installed. |
| **Build** | 22 October. Step 26: the seven parts built where their specifications said, and **every one of the 48 planned tests written** under the name and in the file the design gave it. One command a team runs on its own export — `python -m shironeko.cycle run` — ingests, guards, **decides for itself whether to score, recalibrate or retrain** (Runbook 01 in code, acting on an alarm only beyond twice its own sampling error), ranks on probability with the largest invoices in a section of their own and a **credit action** where the ledger allows, writes a formula-safe list and a run report that leads with what the list cannot answer, and seals a record of the cycle. The seven requirements the design had to meet are met, each read as met only because the tests the build cites exist. |
| **Simulation 01** | 22 October. Step 27: the cycle run month after month — **25 cycles** on a generated ledger with a base-rate drop planted half-way, **43 cycles** of Oklahoma's five years replayed as each day's export would have shown them, and Trial 01's analysis on an effect planted at the size the cost case assumes. **Every scheduler decision is the one the runbook's rules give**, and the list beat sorting by size in every cycle measured on invoices the model had not seen. Running it found three defects: the trial could assign invoices already past due (FL-14) and invoices its own analysis excludes (FL-15) — and **payer history undercounted any day a payer settled several invoices** (FL-16), because a merge sorted settlements unstably. Nothing leaked, so no test had caught it; every published figure built on the features was regenerated with the fix. |
| **Assistant 01** | 22 October. Step 28: a **knowledge assistant over the project's own record** — `python -m shironeko.assistant "your question"`. The 25 documents and every register indexed as passages, register facts keeping the addresses the design resolves; BM25 retrieval, offline; and with `ANTHROPIC_API_KEY` set, **Claude answers from the retrieved passages alone, and the API's citations return the passage behind every cited sentence**. Retrieval is measured on questions whose answer is a known register field. Nothing but published material is indexed or sent. |
| **Files and code** | 23 October. Steps 29 and 30, on your instruction to check and compress the files and optimise all the code. A new pipeline stage opens **every file a commit would hold as its kind** — documents, registers, figures, the fixture, tables, code, settings — and re-measures compression each run: parquet in zstd, **23 % smaller** for the committed fixture and **40 %** for the local caches; the model saved compressed, **58 %**; documents at the highest deflate level, 1.8 % — little, because their bulk is figures already compressed. Everything reads back unchanged, and the raw data is never touched. The code got faster without changing what it computes — the workbook streams (2.5× faster), segments and credit actions are judged a column at a time, explanations sorted in one call, the store's records read once a run, the assistant's corpus cached and its retrieval batched — and **each optimised path is held by a test to the output of the one it replaced**. The check also found figures that had gone stale: this README gave the raw data as 505 MB and Record 01 as 990 MB, against 2.70 GB; each is now read from what it describes. |
| **The assistant trains itself** | 23 October. Step 31. The assistant **writes its own questions from the record** — from register addresses, register values and document sentences, each answered by construction — drops every one the 25 hand-written questions could have contributed to, and tunes its retrieval on three quarters of the files, confirming on the rest: BM25's constants, how the corpus is cut, query feedback and a learned reranker. The hand-written questions are **sealed**: never trained on, read once, and the judge. This round, what it chose beat the defaults on its own held-out questions and **did worse on the sealed ones, so the defaults stand** — its questions are drawn from their answers' own words, and a person's are not. **Guardrails on both sides of Claude**: a question carrying a key, a password, an address, a card number or pasted rows is answered on this machine and never sent; every citation must quote its passage, every figure must appear in what was sent, and a minute and two retries bound the wait. |
| **Correct, precisely** | 23–25 October. Steps 32 and 33, on your instruction to complete the model and the pipe for correct results, with the definition of correctness made accurate first. **A result is correct only if it is correct four ways at once**: the evidence retrieved, the answer stated at the precision the record gives it, a cited passage carrying it, every figure in what it cites — and a question the record does not answer has one correct result, **declining**. Step 28's measure said the answer was in the first eight passages for 88 % of its questions; **the precise one says 76 %** — the rest were coincidences. Round one's 25 questions became the development set and **53 sealed questions were written before anything changed**. The assistant now **reads its own answer** — the figure, the yes or no, the finding, or 'The record does not say' — and round two chose its retrieval and answer step on the development set, then read the sealed set once: the choice was better on mean reciprocal rank and fully correct answers but found one question's evidence fewer in the first eight passages, so **the default configuration stands**. On the sealed set as the record stands on 27 October: evidence in the first eight for **77 %**, its own answer fully correct for **26 %**, and **71 %** of the unanswerable questions declined. These move whenever the record grows — and on 26 October the same gate, on a larger record, adopted the configuration it had turned down on 25 October (FL-27, which the design now answers: the gate is to decide once a round). |
| **The window** | 26 October. Step 34, on your instruction to check the requirements and start a GUI. Checked against the design first: D-1 set a dashboard aside as a second product to maintain, and R-12 allows the cycle no network connection — so it is a **window on the standard library's Tk**, with no server and no new dependency, that **calls the functions the command line calls** and decides nothing they do not. Four tabs: **run a cycle** (export, mapping template, the run report led by what the list cannot answer, and the list), the **store** (every sealed cycle, in local time), **ask the record** (the assistant, its sources a double-click away) and the **project** (where it stands, measured from the repository, and every document). Everything it shows is worked out without a window and tested where CI has none. Looking at it on a screen scaled to 150 % found overlapping rows and text cut short, which no test could; every size now follows the font. |
| **Design, re-opened** | 26 October. Phase D2, steps 35 to 38, on your instruction to put the window into the design and design an assistant for navigating it. The window and the record assistant — both built outside the design — are now components whose requirements trace to the tests that prove them, and your choice is **decision D-14, in your words**: it revisits D-1 without reversing it. The **navigator** is designed before any of it is built: a catalogue of the window's 25 actions, of which 3 write and so only ever wait for your click; a tested definition of a correct route; and **61 requests written first** — 25 to learn from, 36 sealed, the sealed set's digest typed into the register and a test that fails if any of its wording appears anywhere else. The flaw check on the new parts found ten, two of them high: **with a trial on, the window hides which invoices to hold**, and a navigator that acted could start a cycle that cannot be taken back. Regenerating found an eleventh: the record assistant's sealed gate decides again on every run, so the grown record changed which configuration it runs (FL-27). All in **Design 04**; step 39 builds it. |
| **Audit 04** | 27 October. Step 40, on your instruction to recheck feasibility and growth with the design in hand and find the disadvantages. Sixteen dimensions, each decided by a rule over the registers: **3 hold, 7 hold with conditions, 4 do not** — no commercial book, two files that cannot be fetched again, the cash case, and no partner or horizon — **and 2 are unmeasured**. **Feasible, with conditions, as a collector-time product for large books.** Of the four real invoice ledgers held, **one clears the break-even** of about 293,542 invoices a year — and across the cost register's own ranges that break-even runs from about **14,765 to 5.8 million**, because the cost of a chase and of owning the model are assumed, not measured. On the lists as a team receives them the edge over sorting by size is **5.5 points** of late invoices found, against 22.7 out of time: most of it is in invoices not yet due. The largest growth lever the registers can size is the cost of owning the model, not its accuracy. **19 disadvantages**, 4 high: nobody has shown chasing changes payment, it pays only on large books, it cannot be sold as faster cash, and no commercial book has been seen. |
| **Mitigation 01** | 27 October. Step 41, on your instruction to check methods to mitigate the disadvantages. **33 methods for the 19 disadvantages; 16 can start today**, two of them yours in minutes — gate G3's horizon and the second copy of the data. Three effects measured for the first time: on the real Oklahoma sample, **9.1% of invoices are large enough for one chase to pay through earlier cash — and they hold 91% of the invoiced value**, so the cash case fails at the median and holds where the money is, where sorting by size already works: chase those as a rule, and let the model order the rest for collector time. A partner with **3.4 times today's invoices per cycle could finish the trial in three cycles**, not eleven. And a cycle takes about 18 seconds of computing: what owning the model costs is people's time. |
| **Feasibility 03** | 27 October. Step 42, on your instruction to check whether the project could become an AI chatbot over an open database. The project's RAG pipeline, unchanged, pointed at 67,820 real open invoices: **lookups 100% right, computations almost never** — 5% of agency questions, 0% of ledger-wide ones — and 28 of those 30 answered anyway from one invoice's figure. A count or a median is written in no row; about 104 invoices fit under the cap on what is sent, and the median agency question needs 290. **A chatbot over a database needs a query tool, not more retrieval**; training a model of its own is neither possible here nor needed; a team's own ledger cannot go to Claude. **Feasible as an extension** — a chat over the record and the ledger, with a query tool and the work list as tools — **not as a conversion** that sets the measured work list aside. |
| **The chat, designed** | 27 October. Phase D3, steps 43 to 45, on your instruction to design the chat extension, with more of a graphical interface and a friendlier one, without changing the logic. Feasibility 03 said what a chat over a ledger needs, and the design follows it: **each message goes, by rules tried in order on this machine, to the one part that can answer it** — an invoice's row read by its id, a **read-only query** for a count, a total, a median, a share or a top, the work list, the navigator, or the record — and the reply says which part answered and shows the query a computation ran. Claude is optional, and of a team's ledger it sees **the column names and the question, never a row**. The window gains a home screen, a sidebar, a **guided first cycle** that matches the export's columns in a table instead of a hand-edited file, and a cycle's result as cards, each a field of the run report. **Your condition is a test**: 21 logic modules are fingerprinted, every module of the package is accounted for, and a change to a frozen one fails on every push until it is made deliberately. The flaw check found ten, six of them high — among them the first draft of the chat's late-rate template, which counted late by the trial's terms-plus-grace rule rather than the cycle's own late flag, so the chat and the run report would have given two late rates for one book. All in **Design 05**; step 46 builds it, after step 39. |
| **The application, checked and designed** | 27 and 30 October. Phase D4, steps 47 and 48, on your instruction to check for more GUI input, perform an extensive design check and create the application with the AI inbuilt, taking invoice data in various file types. **The check found the adapter loses real exports without a word**: 03/04/2025 read as the fourth of March, 13/04/2025 read as nothing, '$1,234.50' and '1.234,56' read as missing, and only the first row of a repeated invoice id kept — so invoices published line by line, or numbered by their suppliers, are dropped as duplicates. **Eighteen flaws, six high**, each answered. The **readers** put dates, money and lines right before the adapter, which stays frozen, across **13 ways in** — CSV, TSV/TXT, Excel, Parquet, Feather, JSON, JSON Lines, XML, UBL e-invoices, SQLite, folders, ZIP and GZ — and decline .xls, .ods and PDF with what to export instead; an export the cycle already read cleanly reaches it exactly as before. A **launcher** opens the window with a double-click and logs every start. The window's **motion**, on your instruction of 30 October, moves shapes and never figures — every number is the run report's own from its first frame — and stops when the system asks for reduced motion. The chat's **training material** was written before the chat: a definition of a correct reply, development and sealed questions in other words about ledgers it is never tuned on, the sealed digest recorded. All in **Design 06**. **You closed the design stage on 30 October.** |
| **More invoices** | 27 October. Phase A10, step 49, on your instruction to find more invoices to train on from every corner of the Internet. Every portal the Socrata discovery API indexes — several hundred governments — was searched for ledgers carrying both an invoice date and a payment date, and the catalogues of the UK, Canada, Ireland, Australia and the European data portal besides: **36 candidates**. Three pass the rules Feasibility 02 used: **Connecticut** (571,048 invoices, public domain), Australia's **ACT Government** (108,511, CC BY 4.0) and **Urbana, Illinois** (58,434, public domain). Ten more are recorded with why they were left — most state no licence; two Spanish registers did not answer from this machine. Raw extracts stay out of git, beside a tracked manifest. **Corrected on 2 November: two pass, not three.** Connecticut's published invoice date is its payment date — the publisher's own API holds none of 881,646 FY2025 lines where the two differ, and the 48 extracted invoices with two dates are invoices paid in several lines on different days — so it publishes no lateness. The rules asked whether both dates are published, never whether they are two dates. It stays in the chat's training, where counts and totals over it are still right. |
| **The build, complete** | 30 October to 1 November. The readers, the read-only **query tool**, the **chat**, the **navigator**, the **window** and its **launcher** are built and tested, and the store refuses a second cycle while one runs. The window opens with a double-click on `Shironeko.cmd`: five places that move, a guided first cycle over any file type the readers read, the run report as cards. The chat was trained on **400 development and 127 sealed questions** from nine real ledgers: **83 % and 81 % fully correct**, nothing sent anywhere, and **Feasibility 03's fifty questions all right** -- twenty lookups from rows, thirty computations by queries. The navigator reads every development request right and **57 % of its sealed ones**: the honest measure of phrasing it was never shown, so it declines and names the nearest actions rather than guess. The record assistant's gate now decides once a round, every sealed figure is set beside the last run's with the cause of any movement, and the README is indexed. Writing the chat's tests found the query tool's templates answering questions they had not understood -- every invoice counted for 'the ones above a thousand' -- fixed before the sealed set was read. All in **Summary 03**. |
| **No partner, and the public evidence** | 2 November. Phase A11, steps 52 to 54, on your answer to gate G3 — *i don't think i can get a partner, so we should continue with the public information* — and your choice to close out, then extend. **The no-partner branch is taken**: steps 1 and 7 retired, the partner stage with them, a stage of validation on public evidence in its place, and each of Closure 01's four actions measured as done. **Feasibility 04** runs the evaluation a reader runs on their own export on every public ledger held: 6 could be evaluated, and Los Angeles a second time on its own due dates. At a fifth of the list the model reaches more late value than sorting by size in 7 of 7 evaluations and finds more late invoices in 7, every interval clear of zero — but the edge in value is small (0.6 to 6.6 points) beside the edge in invoices found (4.1 to 17.4): sorting by size already reaches the money, and what the model adds is the smaller late invoices, a collector-time product on every public book. Against the payer's own history alone, the model finds more late invoices in 5 of 7 (history ahead in 0). **OKSeries 02** takes the Oklahoma series back to FY2008: all 9 older years fetched under the same licence, and judged by rules fixed before they were read — 3 join (FY2013, FY2014, FY2015), and 6 are out on the publisher's own files: export caps that cut every quarter short, a fund style that is a third of two years' lines, a damaged header, and a year with three months unpublished and three carrying two to three times a normal month's lines. One rule was amended after reading, and says so. Over the long series a model loses 12.9 AUC points in its first year, as over five, and 0.66 a year after that; agency history loses 0.197 a year on and payee history 0.045 (five years: 0.195 and 0.054); the alert threshold and yearly retraining hold; and calibration binds before ranking as it did over five years once its miss is read by size — 0.014 in a model's own year, 0.044 a year on — though the drift study's signed average says otherwise, because it cancels across years that move the base rate opposite ways. The runbook's refresh on a matured cohort answers the miss whichever way it points. The five-year series is untouched: its loader is frozen, and a second loader is held equal to it, row for row, by test. |
| **The window's visualisations, designed** | 3 November. Phase D5, steps 55 and 56, on your instruction to design more attractive visualisations for the application. **The check came first**: the result shows seven of the run report's fields as cards and one ring, and never shows three it holds — the health checks, their thresholds, and what became of earlier lists — while the edge in late value and every large invoice past the first go unshown. **Thirteen charts**, each answering one question a reader brings to a place, each drawing only figures the window already holds and computing none: the list against sorting by size as two dots on one scale, in invoices found and in value; each health check as a tile with its icon, its word and a bar against its threshold; the largest invoices as two aligned columns, amount and chance, never two y-axes; where the list's work lies as one dot per row; past cycles as small multiples on one time axis; the project's stages as a ribbon; a computed chat answer as bars. **The colours were measured, not chosen**: the window's own navy fails as a data colour — too dark, too grey, and two of its shades cannot be told apart even with full colour vision — so the charts use a palette measured for colour-blind separation and for contrast on white, every status with an icon and a word. **Wireframes drawn from three real cycles found two ways a chart misleads**: a trend scaled to its own range made a 0.9-point fall look like a collapse, and Home's headline showed only the edge the list wins (+18.9 points in late invoices found), not the one it loses (−46.1 points in late value) — both designed out. Nine flaws, each fixed by a rule and a planned test; three charts need a figure no report holds and are left for you. All in **Design 07**. |
| **The window's charts, built** | 3 and 4 November. Phase E9, step 57, on your go-ahead — *go ahead and build it*. **Every place now draws what it holds**, through one view module of the window's own, `gui/charts.py`, on its own canvases — no new package, and no logic changed: the 21 frozen modules are byte for byte as they were. The result of a cycle opens **At a glance** — its edge in invoices and in value, each health check against its limit, the largest invoices, where the list's work lies, the decision and its thresholds, earlier lists and the trial — with the list one click away; **Home** leads with the last cycle's headline, both edges, and its trend; **Past cycles** opens on **The trend**, every cycle on one time axis, each retrain named; **Project** draws the lifecycle as a ribbon and, under **What it found**, the ranking on every public ledger and how a model ages; and a computed **Chat** answer gets its bars. Every chart has its table a click away and is still when Motion is off. **Looking at the window found what the tests had not**: a progress meter animated below its own canvas, an invoice column squeezed to an ellipsis, and white text on the blue at 4.42 to 1, under the window's 4.5 — each fixed before the tests that now hold it; two deliberate breaks, a bar moved off zero and a count printed, each failed the test that guards it. 21 tests. |
| **The window in the dark, designed** | 6 November. Phase D6, steps 58 and 59, on your instruction — *A dark theme is needed, i'll let you decide on the other two*. **A dark theme is not the light one inverted**: on a dark surface the window's headings would be 1.5 to 1 and its muted text 2.49, and the charts' orange is lighter than a chart on a dark card allows. So the window's colours became **roles** — what a colour is for — with a value in each theme, and **every pair of text and background passes in both**: the lowest is 6.47 to 1 in light and 6.07 in dark. The sidebar and the buttons got roles of their own, because the light window's navy was both a heading colour and the sidebar's fill, and no dark value can be both. The charts get **a palette of their own for the dark card**, measured there; the statuses stay the same in both, each with its icon and its word. The window will offer **Light, Dark or System** beside Motion, remembered, System following Windows' own setting. **The two decisions you left me**: of the three charts that needed a figure no report held, only **the edge at every depth** is worth it — it tells a team how far down the list to work, only the cycle can measure it, and it needs no frozen module; the ageing view is what every accounting system already prints, and the list's make-up is what its own filters show. And the design stage closes, this phase reviewed clean. Six flaws, each answered — among them the system's own buttons ignoring a dark theme, light colours left behind by a switch, and a curve read as a promise at every depth. All in **Design 08**. |
| **The window in the dark, built** | 7 November. Phase E10, step 60. **The window opens in the theme you choose** — Light, Dark or System, beside Motion in the sidebar, and kept; System follows Windows' own setting, which on this machine is dark. Every colour is a role read from the theme when a widget is made; in dark the system's own buttons, fields and scroll bars, which ignore colours, give way to a look that takes them, and the title bar is asked to go dark with the rest. **A switch takes under a fifth of a second** and keeps the store, the place you are on, a cycle's result, the choices made on Run a cycle and the chat's conversation; while work runs the choice is greyed, and says why. **The cycle now measures its edge at every depth**: on the newest of Design 07's three real Oklahoma cycles, run again with it, the edge in late invoices found is +8.6 points at 5 % of the list, +18.9 at a fifth, highest at 30 % (+19.3) and still +17.2 at half; the edge in late value is −63.8 points at 5 % and narrows to −25.6 at half — on this one cycle, working deeper than a fifth would keep most of the edge in invoices while the gap in value narrows. One public ledger, not a rule for every book. Every figure at a fifth is exactly as before, held by a test that keeps the old code beside the new, and the run report carries the curve inside the edge, so no frozen module changed. **Looking at the window found what the tests had not**: the title bar left white, the curve's labels written over its own line, and — in both themes since step 57 — a card whose label wraps to two lines drawing its figure over the second; all three fixed. 14 tests. |
| **The charts' read-outs, built** | 7 November. Phase E11, step 61, on your instruction — *Do this task here: Build or retire the chart hover read-outs*. Built, not retired: Design 07 specified them and you had approved that design as it stood. **Point at a mark and its figures appear beside the pointer** — a dot, a tile, a bar, a chip, a stage; on the charts read along time, age or depth, a hairline snaps to the nearest point and reads every series there. A read-out is its mark's own row of the chart's table, so it never shows a figure the table does not, and the table stays a click away for anyone who cannot point. Every chart but the chat's bars, which print every figure already, in either theme. Lining the rows up as read-outs showed two tables whose headings made sense only side by side; each heading now stands on its own. 3 tests. |
| **Methods 01** | 7 November. Step 62, on your question — *check if there exists any methods to solve those and find out various real-time methods to solve them*. **Methods exist for all three unsolved parts, and only one still needs a live book.** *Does chasing move a payment?* Five studies elsewhere, three of them randomised trials — business tax debts, court fines, small-business loans, buy-now-pay-later — found reminders do: a letter raised payment of business tax debts by about 25 percentage points, a text the day before the due date cut late fees by a fifth. None is a supplier's invoice. *Does it pay?* An automated reminder instead of seven minutes of a person brings the cash break-even from about £6,387 to about £80 for a text (71.9 % of Oklahoma's invoices are above it) and pennies for an email — but a chase's cost cancels out of the model's own value, so what the model adds becomes where a person's call goes, when to remind and which reliable payers to spare; and UK law already gives a supplier £40 to £100 per late invoice, plus interest. *A commercial book?* Smart Data Foundry holds pseudonymised UK small-business invoices from a major cloud accounting provider, open to researchers by application: the first commercial invoices within reach without a partner. 15 methods from 19 sources, 5 startable today, 6 working in real time; the business-to-business chase effect itself still needs a team running the tool on a live book. All in **Methods 01**. |
| **Follow-ups** | 7 and 10 November. Step 63, on your decision — *build the pre-due reminder list and statutory sums column*. **Each cycle now writes `followups.csv` beside its list.** First, every invoice falling due before the next cycle — a week ahead, or as far as the last cycle came before this one — the likeliest to be paid late first, each with the day to remind it: the day before it falls due, the timing after which a Dutch regulator's study found the share of customers paying a late fee fell by at least a fifth. Then every overdue invoice with what UK law already gives you on it: the fixed sum of £40, £70 or £100 by its size, and interest at 8 % over the Bank of England's reference rate for the half-year it fell overdue in, worked on what it still owes, each row saying what it rests on. The sums column you asked for is its `statutory_total`, with the fixed sum and the interest beside it; it is a file beside the list rather than columns on it, because the list's columns are its fixed output contract. An invoice the trial holds, or in dispute, is marked and given neither; a ledger in another currency gets no sums. Nothing is sent and nothing is claimed: your own email or text system sends the reminders, and claiming a sum is your call — it applies to a business contract under UK law that sets no other remedy. The window shows the file as **Follow-ups**, beside **At a glance** and **The list**. 14 tests; no frozen module changed. |
| **One assistant** | 10 to 16 November. Steps 64 to 68, on your instruction — *combine all the AI model into one and reconstruct it efficiently* — and your two choices: one assistant with the predictor as its tool, judged on a fresh sealed set written first. **First, the check you asked for: the predictor works.** A fresh run reproduced every figure recorded for it on the public ledgers, it ranks at chance when trained on shuffled labels, and run through the cycle on Oklahoma it raised its own alarm and recalibrated when the late rate moved. **The language parts are now one**: one entry point (`python -m shironeko.assistant.one`, and the window's Chat), one way of reading a message, one index, and one small model that decides which skill answers — the window, an invoice's row, a query on the ledger, the list, the record — with the safety rules kept as rules it cannot reach. It also answers three things nothing answered before, from the predictor's own output as written: *why is this invoice where it is on the list*, *when should it be reminded*, and *what can be claimed on it*. **Measured once on 156 fresh cases, it is fully correct on 50 %, against 45 % for the old parts on the same cases** — and all of that lead is the three new kinds (10 of 14 right) and one more record question. On what the parts already did it is level on 27 kinds and one or two cases behind on two, so those two — going somewhere in the window, and reading one invoice's row — stay with the old rules; and so, with invoices loaded, does a question about the record, a kind the sealed set never asked that way. Both score far below their development figures: asked in other words on other ledgers, looking up one invoice by its id fails for both. **A correction, 15 November:** the development figure I first reported for the model, 82 % against the parts' 79 %, was an error in my own measuring stage, found when the window's chat sent a question about the record to the navigator. Asked rightly, the model on its own is level with the old rules there, 78 % against 79 %; it is the assistant *as adopted* — the model, with the rules keeping what was not handed over — that reaches 82 %, and is behind the parts on no kind. **Round two, 16 November, on your word:** the model was fitted again on the corrected cases and the sealed set read a second time. It reads 52 % against 46 %, where round one read 50 % and 45 % — and neither point is the model's. The assistant and the old parts gained the same two cases. One was counted right by the time of day: a reply ends with a note of when its file was loaded, the hour happened to be the answer, and the judge counts any figure a reply prints (FL-83, found that day; the measuring stages no longer print a time). The other is a question about the record, which has grown. Without the clock's case round two is 51 % against 45 % (70 and 62 of 137): the same eight-case lead as round one, and the same hand-over. **So fitting the model again moved nothing on unseen cases.** On the development cases it is now a little ahead of the old rules on its own, 81 % against 79 %; as adopted, 82 % as before. Round one is kept in the register beside round two, as it was read. It is also quicker: 79 seconds to fit and measure on its first run, against 843 for the parts' two stages. Eight flaws found along the way are recorded (FL-78 to FL-85). All in **Design 09**. |
| **Audit 04, corrected** | 11 November. On your instruction — *Bring Audit 04's F-1 and F-16 up to date*. Two of its sixteen verdicts had gone stale, and neither holds as it read. **F-1, can invoices be ranked on real ledgers:** it still read the four ledgers held in October and said every one cleared its bar of 0.75; six are evaluated now, and two — the ACT Government at 0.719 and Urbana at 0.673 — rank under it, so by its own rule it **does not hold** on every ledger. The ranking is weaker on those two, not absent: the list still finds more late invoices than sorting by size on all seven evaluations. **F-16, will the navigator work:** it still said unmeasured; measured on 1 November it takes 57 % of requests it had not seen to the right place, fully correctly — so by the bar the audit already sets the record assistant it **does not hold** beyond its own phrasing, though it never ran anything that writes. The audit now counts **4 that hold, 6 with conditions, 5 that do not, 1 unmeasured**. Its verdict stands, with one condition said aloud: feasible as a collector-time product for large books, *the ranking checked on the team's own ledger first* — which the evaluation tool does. |
| **Next** | **Every step is measured done** except the two you retired. **The design stage is closed**, by you on 16 November. **Two things the window's chat gets wrong** (FL-85), found on 16 November by asking it made-up questions with invoices loaded and a cycle run: asked for the amount, the payer or the due date of an invoice that is on the list, it answers with that invoice's follow-up instead of its row; and a follow-up that names no invoice — *and when should it be reminded?* — goes to the record instead of the invoice just discussed. Both rounds' models do it alike, and neither test set asks either. They are left as found: a correction changes how the assistant chooses exactly where the sealed set found its lead, so it needs cases written for it and one sealed reading. **For a third round of the assistant**, if you want one: those two first; then, since round two showed that choosing the skill better is not what the unseen cases are short of, what the skills can do — looking up an invoice whose id is written in several parts or asked for in other words; the navigator's reach beyond its own phrasing; the record assistant's own answers, still its weakest skill — and apply the floor the chat adopted and never used (FL-79). **One reading is yours to call**: the chat's own sealed figure of 1 November, 81 %, was read with the time of day in its replies, and up to five of its 127 questions could have been counted right by it (FL-83); only reading that set again would say how many were. **Two of Methods 01's decisions are still yours**: whether to apply to Smart Data Foundry for its small-business invoices (an application in your name, with ethics approval and perhaps a fee), and whether to license a credit bureau's payment data. The third — the reminders before due and the statutory sums — you made on 7 November, and it is built (step 63). **Step 17 is done**: on 2 November the two files no publisher will serve again were copied to your drive at `E:\Project Shironeko` and recorded as the project's verified second copy, each checksum read back there; the rest of the raw data is copied beside them — 84 files, 7.24 GB in all, each hashed at both ends and listed with its checksum in `BACKUP.json`. The drive returned read errors on 4 freshly written files, which writing them again cleared; worth knowing before it is the only other copy of anything. Gate G3 is answered and steps 1 and 7 are retired; a partner who appears later re-enters by Closure 01's rules, and a team can already run the cycle on its own export without sending anybody anything. For a next round, with a fresh sealed set: invoice ids written in several parts, and the navigator's reach beyond its own phrasing. Optional: set `ANTHROPIC_API_KEY` to let Claude word the record's answers and write the queries no template fits, and run `b2b7_assistant.py --live` to measure them (it spends money). |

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
| Does the ranking hold on other ledgers? | On every public ledger that publishes lateness — 6 of the 7 held, and Los Angeles again on its own due dates — it reaches more late value and finds more late invoices than sorting by size, every interval clear of zero. The edge is in invoices found (4.1 to 17.4 points), not in value (0.6 to 6.6). No commercial book has been tested. | Feasibility 04 |
| How fast does a model age? | 12.9 AUC points in its first year, then 0.66 a year: 0.827 in its own year, 0.698 a year on, 0.651 at 8 years, over FY2013–FY2021 without FY2016. | OKSeries 02 |

## The documents

In `Project Shironeko/docs/`, a folder for each kind. Each is built by the generator of the
same name in `scripts/documents/` — `build_audit_03.py` builds Audit 03 — from the JSON in
`reports/b2b7/`, so a correction is a re-run rather than an edit.

| Folder | Document | What it is |
|---|---|---|
| `summaries/` — the whole project in one place | Summary 02 | **Start here.** The whole project in one document: what stands, the gates, every phase and event, what was taken back, where each step stands, what comes next, and an index of every report |
|  | Summary 03 | The application, built and measured: how to open it, what each place does, how the chat, the navigator and the record assistant measured on sets written before them, what the build found and put right, and what remains and why |
|  | Summary 01 | The whole project in plain terms, for readers without a data background |
| `topic-choice/` — how the problem was chosen | Brainstorm 01 | 19 evidenced B2B/B2C pain points from 21 primary sources; 22 ML ideas scored |
|  | Analysis 01 | Effect-first re-ranking; unbiased → biased transition; tiers with requirement checks |
| `studies/` — what the data shows | Feasibility 01 | Data acquired, three tests (persistence, ranking, real company data), verdict, next steps |
|  | Behaviour 01 | The payer psychology matrix: twelve payment-timing mechanisms tested against the data |
|  | Costcase 01 | What the work list is worth: nine named assumptions varied, the break-even made explicit, the calibration diagnosis, and gate G2 answered both ways it can be |
|  | Reproducibility 01 | What was adopted and what was declined: the four capabilities step 10 asks for, each tool judged against a measurement, and what each decision gives up |
|  | OKSeries 01 | The five-year Oklahoma study as the project's result: how lateness behaves, how far ahead it is predictable, what decays and why, and what the files are not |
|  | Feasibility 02 | Three municipal invoice ledgers found and tested — Los Angeles, Fulton County, Baton Rouge — what Los Angeles's due dates actually are, and the columns in our own Oklahoma files we never read |
|  | Feasibility 04 | The ranking on every public ledger held: the evaluation a reader runs on their own export, run on each, with every lead over sorting by size and over payer history carrying its interval — and the ledger whose two dates are one date |
|  | OKSeries 02 | The long series: the Oklahoma years back to FY2008 judged by rules fixed before they were read, what the publisher's files turned out to hold, and how a model ages over eight years rather than five |
|  | Feasibility 03 | Whether the project could become a chatbot over an open database: its RAG pipeline measured on 67,820 real open invoices, lookups and computations apart, eleven dimensions of the conversion, and the architecture that would work |
| `solution/` — running the model | Runbook 01 | Monitoring and retraining: five checks with thresholds traced to measurements, what to do when each fires, what deliberately does not alarm, and the CI guard |
|  | Simulation 01 | The cycle run many times: two years of it on a generated book and a real one, every scheduler decision checked against the runbook, the list's edge over sorting by size cycle by cycle, the trial's power on a planted effect, and the three defects running it found |
| `audits/` — the audits of the work | Audit 01 | Leftovers, data-issue register, loophole register, what changed, software topology |
|  | Audit 02 | The feasibility verdict and the roadmap as 15 falsifiable claims, each tested; the revised verdict and the re-ranked roadmap |
|  | Audit 03 | Every step taken in order, the project's account of itself audited against the repository, the five-year study that had no document, and what is left with status measured rather than recorded |
|  | Audit 04 | Feasibility, growth and disadvantages rechecked with the design built: sixteen dimensions each decided by a rule over the registers, which real books the list pays on and how far the break-even can move, what would grow it, and nineteen disadvantages with their evidence and mitigation |
| `plans/` — what comes next | Roadmap 01 | The change record, the remaining steps with their definitions of done, and the data audit — what exists, what each step needs, and what only a partner can supply |
|  | Roadmap 02 | The execution plan: Track A (no partner, 11 working days), Track B (partner-gated, retired with the gate on 2 November), three decision gates, and what to do if no partner appears |
|  | Trial 01 | The protocol for the first partner engagement: what is measured, how long it must run, why the money is a secondary endpoint, and the threat the design creates for itself |
|  | Closure 01 | What the project becomes if the partner gate closes: which claims outlive it, what is permanently lost, what is still worth building, and what expires if a partner arrives later — and, since 2 November, the branch carried out, action by action |
|  | Methods 01 | What could solve the half of the problem the project has not: the trials of reminders elsewhere, fifteen methods with their evidence and its kind, which work in real time, what each needs, the cash and capacity break-evens recomputed, and every source |
|  | Mitigation 01 | The methods that would reduce each of Audit 04's disadvantages, what each needs and whether it can start today, three effects measured for the first time, and the order of work |
| `records/` — what happened when, and what exists | Timeline 01 | The project as a chronology: 117 dated events over 61 days, the corrections in order, and what the sequence shows |
|  | Record 01 | Every tracked material in date order, what is in which folder, and the audit of whether they still form a connected whole |
| `design/` — the solution the analysis hands over to | Design 01 | The first design document: the requirements traced to the measurements that set them, the operating cycle and the contracts between its parts, and every design decision with its evidence and what would reverse it |
|  | Design 02 | The parts the design adds, specified: each new, moved or extended component's interface, data, rules and refusals, the tests that will prove it, and the requirement-to-test matrix step 23 reviews |
|  | Design 03 | The complete design in one document: who uses the tool and how, one cycle in order, every part specified, the data and where it is kept, every setting with the source of its default, the qualities it must hold, the decisions, every flaw found and its answer, the tests, the review and how it is installed |
|  | Design 04 | The window and its assistants (phase D2): the window and the record assistant brought into the design with the tests that prove them, the owner's decision D-14 in their words, the navigator designed before it is built — its catalogue of actions, what a correct route is, the requests written to judge it — the flaws found in all three, and what the build must do |
|  | Design 05 | The chat and a friendlier window (phase D3): the chat's router and its read-only query tool, what Claude is sent of a ledger and what it never is, the window's home screen, guided first cycle and result cards, the contract that holds the build to changing no logic, the flaws found, and what the build must do |
|  | Design 06 | The application, checked and designed (phase D4): the extensive design check and its eighteen flaws, the window's inputs counted against every journey and every file type it reads, the readers, the launcher, how the window moves, the chat's training material and the open ledgers it draws on, and the design stage closed |
|  | Design 07 | The window's visualisations (phase D5): what each place holds and does not show, a chart for each question with the exact figures it draws, the palette and how it was measured, the rules every chart keeps, wireframes drawn from three real cycles, the charts that would need a logic change, and what the build must do |
|  | Design 09 | One assistant, with the predictor as its tool (phase D7): what the four AI parts lose by answering through four entry points, the one part that replaces them and its skills, five requirements, four decisions, five flaws answered, how it is judged — one definition, and a fresh sealed set written and fingerprinted before any of its code — and what the build measured, kind by kind, in both of its rounds |
|  | Design 08 | The window in the dark, and the edge at every depth (phase D6): every colour checked against a dark surface, the window's colours as roles measured in both themes, the charts' dark palette and its measurement, the decisions phase D5 left open and how they were made, the curve, the flaws, and what the build must do |
| `assistant/` — asking the record a question | Assistant 01 | The knowledge assistant: what it indexes, how it retrieves and reads its own answer, what a correct result is and how precisely it is measured, how it trains itself and what the sealed set made of that, what it sends to Claude and what it never sends, and how well it answers |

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

## Running a collections cycle

The evaluator answers whether the model is worth having on your book; the cycle is the tool a
team runs every collections cycle once it is. It keeps its model, its settings and a sealed
record of every list in a store folder you choose — never inside this repository — and opens no
network connection.

```bash
Dependencies/.venv/Scripts/python.exe -m shironeko.cycle template --export ar.csv --out mapping.json
```

```bash
Dependencies/.venv/Scripts/python.exe -m shironeko.cycle run --export ar.csv --mapping mapping.json --store D:/collections/store
```

Each run decides first: train on the first cycle (or say how much more history it needs),
recalibrate when the base rate or the top decile has drifted beyond its own sampling error or the
calibrator is a quarter old, retrain at a year, otherwise score. It writes `worklist.csv`,
`worklist.xlsx`, `followups.csv` -- the invoices to remind before they fall due, and the
statutory sums the overdue ones carry -- and a run report to `outputs/<cycle>/` in the store. The same export run twice is
refused rather than recorded twice. `--trial-top-k N` switches on Trial 01's assignment.

## Asking the record

```bash
Dependencies/.venv/Scripts/python.exe -m shironeko.assistant "Why does the product rank on probability?"
```

Since step 66 one assistant answers everything -- the record, and with a store named, the last
list and its follow-ups: why an invoice is where it is, when to remind it, what can be claimed on
it. It says which skill answered and what the answer rests on, and sends nothing anywhere.

```bash
Dependencies/.venv/Scripts/python.exe -m shironeko.assistant.one "When should INV0003447 be reminded?" --store D:/collections/store
```

Without a key it gives its own answer, read from the passages -- the figure, the yes or no, the
finding, with the passage and words it rests on -- or says the record does not say, then the
passages themselves with their document sections and register addresses. With
`ANTHROPIC_API_KEY` set in the environment, Claude writes the answer from those passages and
cites them, and the assistant's own answer is recorded beside it; the question and the passages
are all that is sent.

A question carrying what looks like an API key, a password, an email address, a card or account
number or rows of pasted data is never sent: it is answered from the passages on this machine,
and what was matched is removed from the answer's copy of the question. When the answer comes
back, every citation must quote the passage it points at and every figure must appear in what was
sent; anything that does not is named beside the answer. The pipeline retrains the assistant
whenever the record changes -- its retrieval and its answer step chosen on the development
questions -- and adopts what it chose only if the sealed questions say it is no worse.

## Using the window

To open the window, double-click **Shironeko.cmd**, beside this README. It starts the window with
the project's own Python and no console, from wherever the workspace is copied, and writes every start and every
failure to `%LOCALAPPDATA%\Shironeko\shironeko.log`. To open it from a command line instead:

```bash
Dependencies/.venv/Scripts/python.exe -m shironeko.gui
```

The same cycle, store and assistant in five places, for anyone who would rather not use a command
line. **Home** says what to do next and how the last cycle went. **Run a cycle** takes your
invoices in four steps the first time -- a file of any type the readers read, a folder, or rows
pasted from a spreadsheet; the columns matched, every suggestion confirmed; the store; Run -- and
every later cycle opens at the fourth with last time's choices. The result comes as the run
report's own fields on cards, led by what the list cannot answer, beside the list itself: search
it, filter it by segment, select an invoice to read its action and its reasons in full, log a
contact for the trial, or open the workbook. **Chat** answers in plain words, and says which part
answered. **Past cycles** lists every sealed cycle and its cards. **Project** shows where the
project stands, measured from the repository, and opens any document. The **Find** box takes a
request in your own words to the place that does it, and never presses a button for you.

Each place also draws what it holds. A cycle's result opens **At a glance**: the list against
sorting by size in invoices found and in value, each health check against its limit, the largest
invoices, where the list's work lies, the decision and its thresholds, and what became of earlier
lists -- **The list** is one click away, and **Follow-ups** beside it, as the cycle wrote them. **Past cycles** opens on **The trend**, every cycle on one
time axis; **Home** leads with the last cycle's headline and its trend; **Project** shows the
lifecycle as a ribbon, and **What it found** on the public ledgers; a computed answer in **Chat**
gets its bars. Every chart draws only figures the run report or the project's registers already
hold, and its table is a click away -- **Its table**, or Enter on the chart.

Places slide in, cards rise and a running cycle shimmers -- but no figure ever moves, no animation
holds a click, and the window is still when Windows' *Show animations* is off or its own *Motion*
switch is. It needs nothing beyond the standard library's Tk, and nothing leaves the machine unless
you tick *Ask Claude* with a key set.

## Getting started

```powershell
# environment (Python 3.13; 72 pinned packages, about 0.62 GiB)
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

Raw data is git-ignored (7.24 GB on disk). `Project Shironeko/data/raw/b2b7/README.md` records every
file's source URL, licence, size, row count and SHA-256 so it can be re-acquired exactly.

| Source | Grain | Licence |
|---|---|---|
| UK Payment Practices and Performance Reporting (Department for Business and Trade) | company × half-year, 114,986 reports | Open Government Licence v3 |
| Australian Payment Times Reports Register (Treasury) | entity × period, 84,456 reports, payments to small businesses | CC BY 4.0 |
| State of Oklahoma vendor payments FY2019 (OMES) | payment line, 1.17 M lines → 852,604 invoices | CC BY |
| IBM Watson Analytics accounts-receivable sample | invoice, 2,466 | demo data, no explicit licence |
| State of Oklahoma vendor payments FY2017–FY2021 (OMES), the five-year series | invoice, 4.19 M | CC BY |
| Checkbook L.A. (City of Los Angeles, Office of the Controller) | invoice, 508,206 | CC BY 4.0 |
| Vendor Payments, Fulton County Government, Georgia | invoice, 195,898 | CC BY 4.0 |
| Open Checkbook BR (City of Baton Rouge / Parish of East Baton Rouge) | invoice, 472,954 | public domain |
| Open Expenditures, State of Connecticut (Office of the State Comptroller) | invoice, 540,381 — its invoice date is its payment date, so it publishes no lateness | public domain |
| Notifiable Invoices Register, ACT Government (Australia) | invoice, 108,511 | CC BY 4.0 |
| Open Expenditures, City of Urbana, Illinois | invoice, 58,434 | public domain |
| State of Oklahoma vendor payments FY2008–FY2016 (OMES), fetched for the long series | payment line; FY2013, FY2014, FY2015 pass its rules → 2,950,017 invoices | CC BY |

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
│   │                          checks) · the cycle: guards · schedule · cycles (the store) ·
│   │                          delivery · measure (the trial) · cycle (the command) ·
│   │                          assistant (the knowledge assistant) · docstyle (the house style)
│   │                          · gui (the window over the cycle and the assistant)
│   │                          · assistant/navigation (the navigator's definition and requests)
│   │                          · assistant/navigate · chat · query (the navigator, the chat, its
│   │                          read-only query tool) · assistant/chat_sets (the chat's definition
│   │                          and questions) · data/readers (every file type into the cycle)
│   ├── scripts/               b2b7_pipeline runs the 32 stages below in dependency order;
│   │   │                      opt-in: validate behind --search (hours), transfer behind
│   │   │                      --retest, the simulation behind --simulate
│   │   ├── data/              fetch, record, verify, keep: the manifest, provenance, retention,
│   │   │                      the evidence folder, the CI fixture. ok_series_*, fs2_acquire and
│   │   │                      a10_acquire reach the network, so they run once, outside the pipeline
│   │   ├── studies/           feasibility · au · behaviour · drift · cost · ranking · validate ·
│   │   │                      reproducibility · transfer · feasibility2 · chatbot
│   │   ├── solution/          solution_run · evaluate_ledger (your own ledger) · monitor ·
│   │   │                      simulate (the cycle run many times)
│   │   ├── audits/            hardening · audit2 · audit3 · audit4 (feasibility, growth,
│   │   │                      disadvantages rechecked)
│   │   ├── plans/             roadmap · plan · trial · closure · mitigation
│   │   ├── records/           timeline · record · files (every file opened, compression measured)
│   │   ├── design/            the design stage: requirements, components, decisions, flaws
│   │   │                      · ui (the window and the chat: screens, routes, frozen logic)
│   │   ├── assistant/         the assistant: its own answer, trained, gated on the sealed set, measured
│   │   └── documents/         one generator per document
│   ├── reports/b2b7/          the JSON every document is built from, in the folder named like
│   │                          the script that writes it; the work lists in solution/ are ignored
│   ├── reports/figures/b2b7/  the figures, the same way
│   ├── docs/                  the thirty-eight documents: topic-choice · studies · solution ·
│   │                          audits · plans · records · summaries · design · assistant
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
(Kaplan–Meier, Cox), pandera (validation), matplotlib, python-docx; Tk, from the standard
library, for the window; and the Anthropic SDK, used
only by the knowledge assistant, the one part of the project that reaches the network. Deliberately not adopted
yet: feature stores, model servers, workflow engines — wrong size for one model on static data.
Of the tools step 10 named, each had to earn its place against a measurement (Phase A5): Optuna
was kept, MLflow declined in favour of an append-only run ledger that commits, and DVC declined
for now with the exposure recorded.

## Roadmap

Full detail in **Roadmap 01**: what finishes each step, what it would change, and what data it
needs; the schedule is in **Roadmap 02** and what remains is in **Audit 03**, Section 5.
Sixty-eight steps: every one measured done except the two the owner retired, 1 and 7. The analysis stages are closed. The design
stage was closed on 21 October, re-opened by the owner on 26 October for phase D2 -- the window and
the record assistant brought into the design, and a navigator designed before it is built --
extended on 27 October for phases D3 and D4 -- the chat and a friendlier window, designed to
change no logic, and the application checked against real exports and designed -- closed
again by the owner on 30 October 2026, re-opened by the owner on 3 November 2026 for phase D5 -- the
window's visualisations, designed before they are drawn (Design 07) -- extended on 6 November for
phase D6 -- the window in a dark theme, and the edge at every depth of the list (Design 08) -- and
closed that day on the owner's word: 'i'll let you decide on the other two' -- and re-opened by the owner on 10 November 2026 for phase D7, one assistant over the AI parts (Design 09), and closed by the owner on 16 November 2026: 'Do all the above', of the list of what was left. The build -- the operating cycle, its simulation, the knowledge assistant, the checking,
compression, optimisation and self-training that followed, the precise definition of a
correct answer the assistant is now measured by, and a window over the cycle and the
assistant -- is done, and so are phase E6 (step 39), which built what D2 specified, E7 (step 46)
what D3 specified, E8 (steps 50 and 51) what D4 specified, E9 (step 57) what D5 specified,
E10 (step 60) what D6 specified, E11 (step 61) the charts' read-outs D5 had specified and
step 57 left out, E12 (step 63) the follow-ups beside the list, and E13 (steps 66 and 67) the one
assistant D7 specified, its sealed set read once, and E14 (step 68) its second round -- the model
fitted again and the set read a second time;
step 17, the owner's copy of
the raw data, was made on their drive and verified on 2 November 2026. The two steps that needed a partner -- a real partner ledger and the
intervention test -- were retired on 2 November 2026, when the owner answered gate G3: no partner is
in prospect. Phase A11 took the no-partner branch and extended the public evidence: the ranking on
every public ledger held (Feasibility 04), and the Oklahoma series back to FY2008 (OKSeries 02). What the project
becomes if no partner arrives is in **Closure 01**, written while the gate was still open. Status is computed from the repository by
`shironeko.progress`, not recorded by hand — Audit 03 (V-2) found five finished steps still
marked open.

The list below is the roadmap as Audit 02 re-ranked it on 4 October, kept for the reasoning behind
each item. Its numbering predates the register's, and all of it has since been done except the two
items that need a partner, 6 and 12; Roadmap 01 has the sixty-seven steps as they stand. Gate G3 was answered on 2 November 2026, before its
horizon of 31 March 2027: no partner.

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
