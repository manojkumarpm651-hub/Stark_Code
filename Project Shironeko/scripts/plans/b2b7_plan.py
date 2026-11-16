# ruff: noqa: E501
"""Assemble reports/b2b7/plans/plan.json: the execution plan for the steps Roadmap 01 ranked.

Roadmap 01 answers "what should be done and why, in what order of importance". This answers
"when, in what order of dependency, and what happens if the one thing we cannot control never
arrives". It does not restate the steps: it reads them from roadmap.json and schedules those
objects, so the two documents cannot disagree about what a step is or what it depends on.

Three checks run before the file is written, and each has already caught something:
  * every step in roadmap.json appears in exactly one phase -- no step silently dropped
  * no phase starts before a step it depends on has finished -- the dependency graph is obeyed
  * every gate names the evidence that answers it -- a gate with no evidence is a wish

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/plans/b2b7_plan.py"
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from shironeko.paths import REPORTS
from shironeko.progress import carried_forward, phase_status, stage_status, summary

OUT = REPORTS / "b2b7"

# Working-day estimates for the steps Roadmap 01 describes. These are estimates, not
# measurements, and they are stated here rather than in prose so the schedule is one number
# per step and can be argued with. Partner steps carry the work days only -- the waiting is
# modelled separately, because it is not effort.
DAYS = {
    1: 3, 2: 2, 3: 1, 4: 1, 5: 1, 6: 2, 7: 4, 8: 1, 9: 1, 10: 4, 11: 1, 12: 1, 13: 1, 14: 1,
    # Phase A7. Step 16 is a document and a day; the other two are hours, but a step is never
    # scheduled at less than a day because the unit here is a working day, not elapsed effort.
    15: 1, 16: 1, 17: 1,
    # Phase D1, the design stage. Step 21 is the owner's decision: a day on the calendar, not of work.
    18: 1, 19: 1, 20: 1, 21: 1, 22: 2, 23: 1,
    # The design stage's last two, then Track E: build, simulate, and the assistant.
    24: 1, 25: 1, 26: 3, 27: 1, 28: 2,
    # Phase E3: the file check and compression are hours, so a day; the optimisation and the
    # assistant's training a day each.
    29: 1, 30: 1, 31: 1,
    # Phase E4: the definition and its two sets a day; the answer step, its training and the
    # sealed gate two.
    32: 1, 33: 2,
    # Phase E5: the window, a day -- it calls what exists and decides nothing of its own.
    34: 1,
    # Phase D2: the register a day, the navigator two -- its definition and request sets are
    # written, not sketched -- the flaw check and the review a day each. E6 builds it: a week.
    35: 1, 36: 2, 37: 1, 38: 1, 39: 5,
    # Phase A8: the recheck reads registers already written, so a day.
    40: 1,
    # Phase A9: the methods a day; the chatbot study a day -- one experiment on a committed sample.
    41: 1, 42: 1,
    # Phase D3: the chat a day, the window a day, the flaw check, review and Design 05 a day. E7
    # builds the chat, the query tool and four screens: a week.
    43: 1, 44: 1, 45: 1, 46: 5,
    # Phase D4: the design check a day, the application's design a day. A10 a day of searching and
    # fetching. E8 builds the readers, the animated window and the launcher, and trains the chat.
    47: 1, 48: 1, 49: 1, 50: 5, 51: 2,
    # Phase A11: the close-out a day of registers and documents; the public ledgers a day -- the
    # reader's own evaluation, run seven times; the long series two -- 4.3 GB fetched, every year
    # judged by rules fixed first, and a study of its own.
    52: 1, 53: 1, 54: 2,
    # Phase D5: the check a day -- three real cycles run for it -- and the design a day. E9 draws
    # thirteen charts on the window's canvases: three days.
    55: 1, 56: 1, 57: 3,
    # Phase D6: the check a day -- every colour measured on the dark surface -- and the design a
    # day. E10 builds the themes, the switch and the curve: two days.
    58: 1, 59: 1, 60: 2,
    # Phase E11: the read-outs, a day -- one mechanism, every chart wired to it, three tests.
    61: 1,
    # Phase A12: reading what exists and recomputing two figures, a day.
    62: 1,
    # Phase E12: the follow-ups, a day -- one module, the cycle and the window wired to it.
    63: 1,
    # Phases D7 and E13: the one assistant designed and its sealed set written, then built and read.
    64: 1, 65: 1, 66: 2, 67: 1,
    # Phase E14: the model fitted again and the sealed set read a second time, a day.
    68: 1,
}  # fmt: skip

# Track A needs nothing the project does not already have. Track B is gated on one supplier.
PHASES = [
    {
        "phase": "A1",
        "track": "A",
        "name": "Correct what is wrong in print",
        "steps": [9, 3],
        "entry": "Nothing. Both can start today.",
        "exit": "Behaviour 01's M10 section and scorecard are rebuilt from hardening.json, and the work list reports known-payer and unseen-payer performance as two figures rather than one.",
        "why_first": "These are the only items where something already published is wrong. A 3.3x overstatement of the payment-code effect and a single performance number covering two populations are both cheap to fix and both currently misleading a reader.",
    },
    {
        "phase": "A2",
        "track": "A",
        "name": "Get the real-data series",
        "steps": [2],
        "entry": "Phase A1 complete, or running in parallel -- A1 touches documents, A2 touches loaders.",
        "exit": "A harmonising loader reads both published Oklahoma layouts, the series spans at least five fiscal years, and the year-on-year movement in the base rate is measured.",
        "why_first": "It is the only step that converts an assumption into a measurement without a partner. Every threshold the project currently sets from a single four-month window -- the recalibration cadence, the drift alert levels, the retraining interval -- becomes evidence-based.",
    },
    {
        "phase": "A3",
        "track": "A",
        "name": "Make the engineering hold its own ground",
        "steps": [5, 8],
        "entry": "Phase A2 complete: both steps want the measured drift from the Oklahoma series.",
        "exit": "Each retrain reports prediction PSI, the realised base rate against the calibration rate, and realised top-decile calibration, with thresholds from A2. A committed fixture and a metric floor run on every push.",
        "why_first": "The F-1 defect was a drift failure nobody was watching for. A monitor set from one window would have been guesswork; set from a multi-year series it is a threshold.",
    },
    {
        "phase": "A4",
        "track": "A",
        "name": "Make the value claim falsifiable",
        "steps": [4],
        "entry": "Nothing technical. Can run in parallel with A2 and A3.",
        "exit": "Cost per chase, uplift per chase, cost of capital and the cost of chasing someone who would have paid anyway are written down as named assumptions, varied, and the break-even stated.",
        "why_first": "Until this exists there is no business case, and the trial in B2 has no endpoint worth measuring. It needs no data -- only that the assumptions be stated where they can be argued with.",
    },
    {
        "phase": "A5",
        "track": "A",
        "name": "Reproducibility, once the questions are settled",
        "steps": [10],
        "entry": "Phases A1 to A4 complete.",
        "exit": "Raw data versioned, runs tracked, the hyperparameter search uses the rolling-origin objective, and payer-disjoint evaluation is a pipeline stage rather than an audit script.",
        "why_first": "Last on purpose. It is worth doing and changes no conclusion, which is exactly why Audit 02 found it ranked above the items that carry risk.",
    },
    {
        "phase": "A6",
        "track": "A",
        "name": "Finish what A4 and A5 started",
        "steps": [11, 12, 13, 14],
        "entry": "Nothing. All four use data the project already holds.",
        "exit": "The list can be ranked on the objective that survives the year, the tuning effect has a size rather than a direction, the two irretrievable datasets are either copied or declared, and the payer-identity signal is confirmed or dismissed.",
        "why_first": "Because Track A was declared complete with all four outstanding. Each came out of a measurement in phase A4 or A5, and none became a step, because a finding does not turn into one by itself. They are cheap, they need no partner, and three of the four are about not leaving a loose claim in print.",
    },
    {
        "phase": "A7",
        "track": "A",
        "name": "Finish what the generic ledger started",
        "steps": [15, 16, 17],
        "entry": "Nothing. All three use data the project already holds, and none needs a partner.",
        "exit": "The transfer defect has a spread rather than a single number and is confirmed or withdrawn; the five-year Oklahoma series is published as its own result; and the retention exposure is either closed by a second copy or formally accepted with its reason recorded.",
        "why_first": "The same reason A6 existed: finishing a piece of work produced findings, and a finding does not become a step by itself. Making the work list runnable on somebody else's ledger found the published feature set scoring 0.485 against 0.749 on real data -- a defect in this project's own model, on one draw, already in print. Phase A6 took back three conclusions that each rested on a single draw, so re-testing this one is the discipline A6 established rather than a new idea. The other two are the no-partner branch's own publishing actions, which had been sitting in Closure 01 as prose.",
    },
    {
        "phase": "A8",
        "track": "A",
        "name": "Recheck feasibility, growth and disadvantages with the design in hand",
        "steps": [40],
        "entry": "The design built and revised, and the owner's instruction of 27 October to recheck feasibility and the potential for growth including the current design, and to find the disadvantages.",
        "exit": "Feasibility rechecked dimension by dimension, each verdict a rule over the registers; growth sized where the registers allow and marked unmeasured where they do not; every disadvantage with its evidence, a severity and what would mitigate it; Audit 04 published.",
        "why_first": "Feasibility was last judged before the cost model priced the list and before the design existed; a verdict that predates both cannot say whether the design helps or hurts.",
    },
    {
        "phase": "A9",
        "track": "A",
        "name": "Methods for the disadvantages, and the chatbot question",
        "steps": [41, 42],
        "entry": "Audit 04 published, and the owner's instruction of 27 October to check methods to mitigate the disadvantages, and the feasibility of converting the project into an AI chatbot over an open database that activates the RAG pipeline.",
        "exit": "Every disadvantage has its methods, what each needs and whether it can start today, sized where the registers allow, with an order of work; and the RAG pipeline is measured on a real open database, lookups and computations apart, each dimension of the conversion decided by a rule over that measurement. Mitigation 01 and Feasibility 03 published.",
        "why_first": "Because Audit 04 named what could sink the project without sizing the ways out, and a conversion into a chatbot would replace the one product the project has measured -- so it needs a measurement before anyone builds it.",
    },
    {
        "phase": "B1",
        "track": "B",
        "name": "A real partner ledger",
        "steps": [1],
        "entry": "One supplier agrees to share an accounts-receivable export. This is the gate the project cannot open by working harder.",
        "exit": "The export loads through a validated schema, the leakage tests pass on it, and the work list is rebuilt from it with known-payer and unseen-payer performance reported separately.",
        "why_first": "Every uncertainty left after Track A is one only real invoice-level B2B data can answer. The generated ledger has been shown to hide the one defect real data exhibits.",
    },
    {
        "phase": "B2",
        "track": "B",
        "name": "A trial that can detect something",
        "steps": [6, 7],
        "entry": "Phase B1 complete and Phase A4 complete -- the trial needs a ledger and an endpoint.",
        "exit": "A rate primary endpoint, value capped at the 95th percentile as an underpowered secondary, randomisation within payer, three or more collections cycles, and an estimate of the effect of a chase on the payment date with its uncertainty.",
        "why_first": "The ranking is evidenced and the intervention is not. This is the only experiment that can tell the difference between a good work list and a worthwhile one.",
    },
    {
        "phase": "D1",
        "track": "D",
        "name": "Design the solution the analysis hands over to",
        "steps": [18, 19, 20, 21, 22, 23, 24, 25],
        "entry": "Problem statement, data planning and requirement analysis closed -- by the owner on 20 October 2026, with every exit clause measured as holding.",
        "exit": "The requirements are consolidated and traced; the operating cycle is laid out with its contracts; every decision has its evidence; the owner has chosen the delivery surface; every new part has an interface and its tests; and a review finds no requirement untraced.",
        "why_first": "It is the next stage, and nothing in it waits on a partner. The prototype was built on 20 September, before most of the requirements existed; this is the first time the solution is designed against them rather than ahead of them.",
    },
    {
        "phase": "E1",
        "track": "E",
        "name": "Build the operating cycle, and run it many times",
        "steps": [26, 27],
        "entry": "The design documented completely and checked for flaws, and the owner's instruction to build.",
        "exit": "Every specified component built where its specification says, every planned test written and passing, and the cycle simulated over a generated and a replayed real series with the trial's power measured.",
        "why_first": "It is what the design was for. Building before simulating means the simulation runs the real code rather than a model of it.",
    },
    {
        "phase": "E2",
        "track": "E",
        "name": "An assistant over the project's own record",
        "steps": [28],
        "entry": "The cycle built and simulated, and everything confirmed working as before -- the order the owner asked for.",
        "exit": "Every document and register indexed, retrieval measured on questions with known answers, answers citing their sources, and the assistant running offline and with Claude.",
        "why_first": "Last, because it answers questions about everything above it.",
    },
    {
        "phase": "E3",
        "track": "E",
        "name": "Check, compress and optimise what was built; let the assistant train itself, guarded",
        "steps": [29, 30, 31],
        "entry": "Everything built and confirmed working, and the owner's instruction of 23 October to check and compress the files, optimise all the code, and have the assistant train itself with careful guardrails.",
        "exit": "Every file opens as its kind and compression is measured and lossless; every optimisation is tested to give the outputs it gave before; and the assistant chooses its own retrieval settings on questions it writes, adopts nothing the sealed questions say is worse, never sends a question carrying a secret, and checks every answer's citations and figures.",
        "why_first": "Last, because it reworks what the phases above built and must leave every one of their results standing.",
    },
    {
        "phase": "E4",
        "track": "E",
        "name": "Define a correct result precisely, then complete the assistant's model and pipe for it",
        "steps": [32, 33],
        "entry": "Phase E3 complete, and the owner's instruction of 23 October to complete the model and the pipe while optimising it to give correct results -- but before that, to make the definition of correctness accurate, with precise results.",
        "exit": "A correct result is defined part by part and every piece of its gold checked against the record; retrieval and answers are measured by it on a development set and on a sealed set written before any change; the assistant reads its own answer or declines; and what round two chose on the development set is adopted only if the sealed set says it is no worse.",
        "why_first": "The definition first, because every optimisation is only as good as the measure it optimises: step 28's counted a number printed in another sentence as an answer found.",
    },
    {
        "phase": "E5",
        "track": "E",
        "name": "A window over the local tool",
        "steps": [34],
        "entry": "Phase E4 complete, and the owner's instruction of 26 October to check the requirements and start making a GUI for the project.",
        "exit": "A window runs a cycle, writes a mapping template, reads the store and asks the record through the functions the command line calls; what a list cannot answer leads its report there as it does on disk; it opens no network connection; and its views are tested where there is a display and its model where there is not.",
        "why_first": "Last, because it is a face on everything above it and must decide nothing they do not. Design D-1 set aside a dashboard as a second product to maintain before the first has a user; a window that only calls the command line's own functions is not one.",
    },
    {
        "phase": "D2",
        "track": "D",
        "name": "Re-open the design for the window, the record assistant and a navigator",
        "steps": [35, 36, 37, 38],
        "entry": "The window built (step 34), and the owner's instruction of 26 October: the window into the design register, the design tweaked for the window and the record assistant, and an AI assistant designed for navigating the window.",
        "exit": "The window and the record assistant are components whose requirements are traced to tests; the owner's choice is decision D-14 in their words; the navigator is specified, with its catalogue, its definition of a correct route and its two request sets written before it and the sealed set's digest recorded; every flaw in the new parts is answered; the review is clean; and Design 04 is published.",
        "why_first": "Before the navigator is built, because an AI component's measure has to exist before its first result does -- phase E4's lesson. And the window and the record assistant were built outside the design, so nothing traced what they must meet.",
    },
    {
        "phase": "E6",
        "track": "E",
        "name": "Build what phase D2 specified",
        "steps": [39],
        "entry": "Phase D2 done, and Design 04 read by the owner.",
        "exit": "Every test D2 planned is written and passing; the navigator is measured on its sealed requests by the definition written before it, adopting nothing they say is worse; and the window shows a trial's held invoices and logs contacts the trial reads.",
        "why_first": "Last, because it builds what D2 designed -- and the trial's two fixes first within it: a collector working from the window today would chase invoices a trial holds.",
    },
    {
        "phase": "D3",
        "track": "D",
        "name": "Design the chat, and a friendlier window that changes no logic",
        "steps": [43, 44, 45],
        "entry": "Feasibility 03 published, and the owner's instruction of 27 October: design the chat extension, with more of a graphical interface and a friendlier one, without changing the logic.",
        "exit": "The chat and its query tool are specified, with the router's rules in order and nothing of a ledger sent to Claude but its schema; every screen calls only what the window's model has or plans; every logic module is fingerprinted and every module of the package accounted for, with a test that fails if one changes; every flaw in the new parts is answered; the review is clean; and Design 05 is published.",
        "why_first": "Before the chat is built, because Feasibility 03 showed what a chat over a ledger gets wrong when it is built from retrieval alone -- and 'without changing the logic' has to be a check before the build, or the build is the first to test it.",
    },
    {
        "phase": "E7",
        "track": "E",
        "name": "Build the chat and the friendlier window",
        "steps": [46],
        "entry": "Phases D3 and E6 done -- the chat routes requests to go somewhere to the navigator E6 builds -- and Design 05 read by the owner.",
        "exit": "Every test D3 planned is written and passing; the chat answers Feasibility 03's questions, lookups from rows and every computation by a query, right; and no logic module has changed.",
        "why_first": "Last, because it builds what D3 designed on what E6 builds.",
    },
    {
        "phase": "D4",
        "track": "D",
        "name": "Check the whole design against the application, and design what it adds",
        "steps": [47, 48],
        "entry": "The owner's instruction of 27 October: check for more GUI input, perform an extensive design check, and create the application with the AI inbuilt, taking invoice data in various file types into the pipeline; and of 30 October: a more animated window.",
        "exit": "Every part read against the application and real exports, every flaw answered; the window's inputs counted against every journey; the readers, the launcher, the motion and the chat's training specified, the chat's definition and sets written before it; the review clean; Design 06 published; and the design stage closed by the owner.",
        "why_first": "Before the application is built, because the check found the adapter loses real exports silently -- dates read the wrong way round, money read as missing, lines dropped as duplicates -- and a friendlier window would only have made those losses easier to reach.",
    },
    {
        "phase": "A10",
        "track": "A",
        "name": "More invoices, from every open source that publishes both dates",
        "steps": [49],
        "entry": "The owner's instruction of 27 October to find more invoices to train on, from every corner of the Internet that publishes them.",
        "exit": "Every Socrata portal and five national catalogues searched; the ledgers that pass the rules fetched with their query, licence and checksum; what was left recorded with why.",
        "why_first": "It needs nothing the project does not hold, and the chat's training (step 51) is drawn from every ledger held.",
    },
    {
        "phase": "E8",
        "track": "E",
        "name": "Build the application: every file type, the animated window, the launcher, and the chat trained",
        "steps": [50, 51],
        "entry": "Phases D4 and E7 done, and the owner's go-ahead of 30 October.",
        "exit": "Every test D4 planned written and passing; the launcher opens the window from its own folder and logs; the chat measured on development and sealed sets by the definition written first, adopting nothing the sealed set says is worse.",
        "why_first": "Last, because it builds what D4 designed on what E6 and E7 build.",
    },
    {
        "phase": "A11",
        "track": "A",
        "name": "Close out on the no-partner branch, and extend the public evidence",
        "steps": [52, 53, 54],
        "entry": "The owner's answer to gate G3 on 2 November 2026 -- 'i don't think i can get a partner, so we should continue with the public information' -- and their choice to close out on that branch, then extend the evidence.",
        "exit": "The gate recorded as answered and steps 1 and 7 retired; the registers and the README reading the branch taken; the ranking tested on every public ledger held, with intervals; the Oklahoma years back to FY2008 held, each judged by rules fixed before it was read, and the long series studied apart from the five-year one; Feasibility 04 and OKSeries 02 published.",
        "why_first": "It needs nothing the project does not hold or cannot fetch under an open licence, and it is the evidence the no-partner branch says to strengthen.",
    },
    {
        "phase": "A12",
        "track": "A",
        "name": "Methods for what the project has not solved",
        "steps": [62],
        "entry": "The check of the problem statement on 7 November 2026, and the owner's question the same day: 'check if there exists any methods to solve those and find out various real-time methods to solve them'.",
        "exit": "Every unsolved gap has its methods, each with named evidence of a stated kind, what it needs and whether it can start today, the real-time ones named; the cash and capacity break-evens recomputed where a method changes their inputs; Methods 01 published.",
        "why_first": "It needs nothing but reading and two recomputations, and it decides which of the unsolved half needs a partner at all.",
    },
    {
        "phase": "D5",
        "track": "D",
        "name": "Design the window's visualisations",
        "steps": [55, 56],
        "entry": "The owner's instruction of 3 November 2026: 'Can you design with even more attractive visualizations for the application'.",
        "exit": "Each place recorded with what it is asked, what it shows and what it holds; a chart for each question, drawn only from figures already held; the palette measured for colour-blind separation and contrast; the charts specified with interface, refusals and tests, every flaw answered; wireframes drawn from real cycles; the review clean; and Design 07 published.",
        "why_first": "Before anything is drawn, because a chart is the easiest place to say what the report does not: a figure summed in the window, a second y-scale, a trend scaled to exaggerate, a status in colour alone.",
    },
    {
        "phase": "E9",
        "track": "E",
        "name": "Build the window's visualisations",
        "steps": [57],
        "entry": "Phase D5 done, Design 07 read by the owner, and the owner's go-ahead.",
        "exit": "Every test D5 planned written and passing; the charts a view module of their own; and no logic module changed.",
        "why_first": "Last, because it draws what D5 designed on the window E8 built.",
    },
    {
        "phase": "D6",
        "track": "D",
        "name": "Design the dark theme, and decide what D5 left open",
        "steps": [58, 59],
        "entry": "The owner's instruction of 6 November 2026: 'A dark theme is needed, i'll let you decide on the other two'.",
        "exit": "Both themes' colours by role with every text pair passing in each; a dark chart palette measured on the dark surface; the three charts that needed a figure no report held each decided, the one worth it designed; the switch, the colours and the curve specified with tests, every flaw answered; the review clean; and Design 08 published.",
        "why_first": "Before anything is built, because a dark theme flipped rather than measured puts text where it cannot be read, and a theme switched carelessly loses what is on the screen.",
    },
    {
        "phase": "E10",
        "track": "E",
        "name": "Build the dark theme and the edge at every depth",
        "steps": [60],
        "entry": "Phase D6 done, and the owner's instruction -- the dark theme was asked for to be had, not only designed.",
        "exit": "Every test D6 planned written and passing; the themes a view module of their own; the edge at a fifth unchanged; and no frozen module changed.",
        "why_first": "Last, because it builds what D6 designed on the window E9 drew.",
    },
    {
        "phase": "E11",
        "track": "E",
        "name": "Build the charts' read-outs",
        "steps": [61],
        "entry": "The owner's instruction of 7 November 2026: 'Do this task here: Build or retire the chart hover read-outs'.",
        "exit": "Every chart Design 07 gave a read-out reads its marks out on hover, each its mark's own row of the chart's table, in either theme; FL-71 answered; no frozen module changed.",
        "why_first": "After E10, which found the gap while looking at the window, and on the charts it had just made themeable.",
    },
    {
        "phase": "E12",
        "track": "E",
        "name": "Build the follow-ups beside the list",
        "steps": [63],
        "entry": "The owner's decision of 7 November 2026, after Methods 01: 'build the pre-due reminder list and statutory sums column'.",
        "exit": "Each cycle writes its follow-ups beside its list -- the reminders before due and the statutory sums -- listed with it, summed in its sealed record and shown in the window; FL-72 answered; no frozen module changed.",
        "why_first": "After A12, which found the two methods and that each needs only a build.",
    },
    {
        "phase": "D7",
        "track": "D",
        "name": "One assistant over the AI parts, designed",
        "steps": [64, 65],
        "entry": "The owner's instruction of 10 November 2026: 'Let's concentrate on the AI model, combine all the AI model into one and reconstruct it efficiently'; and their two choices that day.",
        "exit": "Design 09 published; R-54 to R-58, C-20, D-33 to D-36 and FL-73 to FL-77 in the register; the definition and a fresh sealed set written and fingerprinted before any of the assistant's code.",
        "why_first": "Before the build, by the order phase E4 fixed for every AI part: what a correct result is, and what judges it, first.",
    },
    {
        "phase": "E13",
        "track": "E",
        "name": "Build the one assistant, and read its sealed set once",
        "steps": [66, 67],
        "entry": "Phase D7's design and its fingerprinted sealed set.",
        "exit": "The assistant built and its tests written; the sealed set read once, the parts beside it; the window and the command line moved to it kind by kind, where it equals or beats them; no frozen module changed.",
        "why_first": "After D7, which fixed what it must meet and what judges it.",
    },
    {
        "phase": "E14",
        "track": "E",
        "name": "Round two of the one assistant: the model fitted again, the sealed set read a second time",
        "steps": [68],
        "entry": "The owner's word of 16 November 2026 -- 'Do all the above', of the list of what was left on 15 November, whose second item was fitting the model again on the corrected cases (FL-82).",
        "exit": "The model fitted again and the sealed set read a second time, round one kept beside it as it was read; what the two rounds side by side found recorded and answered (FL-83, FL-84); no frozen module changed.",
        "why_first": "After E13, whose reading and its correction of 15 November left fitting the model again as the owner's to call.",
    },
]

GATES = [
    {
        "gate": "G1",
        "when": "End of Phase A2",
        "question": "Does the base rate actually drift year to year in real data, and by how much?",
        "evidence": "The year-on-year movement in the Oklahoma late rate across at least five fiscal years, against the 13.7 % to 10.6 % drop measured over one quarter in FY2019.",
        "if_yes": "Set the recalibration cadence and the monitor thresholds from it. Phase A3 proceeds as written.",
        "if_no": "The F-1 defect was a one-window artefact rather than a standing risk. A3 shrinks to a single base-rate check, and the saved effort goes to A4.",
    },
    {
        "gate": "G2",
        "when": "End of Phase A4",
        "question": "Under the stated assumptions, is the work list's edge over largest-first worth a collector's time at all?",
        "evidence": "The break-even from the cost model, against the measured 5.5-point advantage in late-value capture on real data.",
        "if_yes": "Track B is worth pursuing, and the trial has a primary endpoint.",
        "if_no": "Stop before the trial. A model that ranks better than the heuristic but not profitably is a finding worth publishing and not worth deploying -- and it is cheaper to learn from a spreadsheet than from a partner's collections team.",
    },
    {
        "gate": "G3",
        "when": "Entry to Phase B1, and no later than 31 March 2027",
        "question": "Is a partner available within the horizon the project is willing to wait?",
        # Set by the owner on 30 October 2026 -- the value the gate lacked since the plan was written
        "horizon": "2027-03-31",
        "horizon_set": {
            "on": "2026-10-30",
            "by": "the owner",
            "in_their_words": "Set the G3 horizon to 31st march 2027",
        },
        # Answered by the owner on 2 November 2026, before the horizon: no partner is in prospect,
        # which is the branch's own trigger. Steps 1 and 7 are retired with it (progress.RETIRED).
        "answered": {
            "on": "2026-11-02",
            "by": "the owner",
            "in_their_words": "i don't think i can get a partner, so we should continue with the public information",
            "answer": "no partner is in prospect",
            "taken": "the no-partner branch",
        },
        "evidence": "A signed data-sharing agreement by 31 March 2027, or its absence on that date.",
        "if_yes": "Track B proceeds.",
        "if_no": "On 31 March 2027, without a signed agreement, take the no-partner branch below. Do not substitute more synthetic work for it.",
    },
]

NO_PARTNER_BRANCH = {
    "trigger": "Gate G3 fails, or no partner is in prospect once Track A is complete.",
    "principle": "The temptation at that point is to improve the model on generated data. Audit 02 established why that fails: the synthetic ledger cannot exhibit the one defect real data shows, and two roadmap items were built and deleted after being measured against gaps it had manufactured. More synthetic work would buy nothing and look like progress.",
    "do": [
        (
            "Publish what is evidenced, and say exactly what is not. ",
            "Payer persistence in two national registers, a ranking that beats the obvious heuristic on real data with an interval excluding zero, and calibration that holds once refreshed. Then the three limits with their numbers: no invoice-level commercial ledger, no cost model validated against reality, and no evidence that chasing changes a payment date.",
        ),
        (
            "Make the Oklahoma series the headline result rather than the synthetic one. ",
            "After Phase A2 the project has a multi-year real-data study of payment lateness at invoice level. That is a defensible contribution on its own, and it is the version a reader can check.",
        ),
        (
            "Convert the work list into something a reader can run on their own ledger. ",
            "A documented schema, the loader, the leakage tests and the calibration maintenance, so a supplier can evaluate it without a data-sharing agreement. The project stops needing a partner to be useful, which is also the most likely way of eventually finding one.",
        ),
        (
            "Leave the intervention question open and labelled. ",
            "Not as a gap to be filled by cleverness, but as the one claim the project does not make. S-7 is the honest boundary of what public data can establish.",
        ),
    ],
}

RISKS = [
    {
        "risk": "No partner ever materialises",
        "likelihood": "moderate to high",
        "impact": "The value claim stays unmeasurable; three of ten steps never start.",
        "mitigation": "The no-partner branch is written and does not depend on hope, and Closure 01 resolves it against the registers rather than leaving it as four bullets. Track A delivers a complete real-data study without a partner. One correction, 7 October 2026: this mitigation used to say the gate forced the decision by a deadline. It does not. G3 asks whether a partner arrives within a horizon the plan never gives a value, so as written the gate cannot close -- it can only stay open, which is the drift the mitigation claimed to prevent. On 30 October 2026 the owner set it: 31 March 2027, so the gate now forces the decision on that date.",
    },
    {
        "risk": "The Oklahoma back-series is not comparable across years",
        "likelihood": "moderate -- already partly confirmed",
        "impact": "Phase A2 yields a shorter usable series, and the drift thresholds stay weakly evidenced.",
        "mitigation": "Known before starting: journal vouchers were 1.3 % of FY2019 Q1 lines and 45 % of the FY2023 sample, and the withheld-payee share moved from 26 % to 13 %. Establish comparability first and treat the usable span as an output of A2, not an assumption.",
    },
    {
        "risk": "The cost model shows the edge is not worth collecting",
        "likelihood": "unknown -- that is why it is a gate",
        "impact": "Track B is abandoned.",
        "mitigation": "This is a successful outcome of Gate G2, not a failure of it. Learning it from a cost model costs a day; learning it from a partner's trial costs a relationship.",
    },
    {
        "risk": "A defect is found in work already published, again",
        "likelihood": "high -- it has happened seven times",
        "impact": "Figures withdrawn and documents rebuilt.",
        "mitigation": "Every document is generated from JSON, so a correction is a re-run rather than an edit. The guards that caught the last two -- the recalibration cohort check and the payer-key concentration test -- came from writing the check at the moment of the mistake. Keep doing that.",
    },
    {
        "risk": "The two roadmaps drift apart",
        "likelihood": "low, by construction",
        "impact": "The plan schedules steps that no longer say what it thinks they say.",
        "mitigation": "This plan reads its steps from roadmap.json rather than restating them, and refuses to build if any step is unscheduled or any dependency is violated. Building it this way found a wrong dependency in Roadmap 01 on the first run.",
    },
]


def main() -> None:
    road = json.loads((OUT / "plans" / "roadmap.json").read_text(encoding="utf-8"))
    steps = {s["id"]: s for s in road["steps"]}

    # --- check 1: every step scheduled exactly once
    scheduled = [sid for p in PHASES for sid in p["steps"]]
    missing = sorted(set(steps) - set(scheduled))
    duplicated = sorted({s for s in scheduled if scheduled.count(s) > 1})
    if missing or duplicated:
        raise SystemExit(f"step coverage broken: missing={missing} duplicated={duplicated}")

    # --- check 2: no phase runs before a step it depends on
    phase_of = {sid: i for i, p in enumerate(PHASES) for sid in p["steps"]}
    violations = []
    for s in road["steps"]:
        for later in s["unblocks"]:
            if phase_of[later] < phase_of[s["id"]]:
                violations.append(
                    f"step {s['id']} ({PHASES[phase_of[s['id']]]['phase']}) must precede "
                    f"step {later} ({PHASES[phase_of[later]]['phase']})"
                )
    if violations:
        raise SystemExit("dependency order broken:\n  " + "\n  ".join(violations))

    # --- check 3: every gate names its evidence
    for g in GATES:
        if not g.get("evidence"):
            raise SystemExit(f"gate {g['gate']} has no evidence")

    # --- schedule: Track A sequentially by phase, from the next working day
    def next_working_day(d: date) -> date:
        while d.weekday() >= 5:
            d += timedelta(days=1)
        return d

    def add_working_days(d: date, n: int) -> date:
        for _ in range(n):
            d = next_working_day(d + timedelta(days=1))
        return d

    # Audit 03 (V-3) found two things wrong here. The plan could not say which phases were
    # finished -- the only record of progress was a prose row in the README -- and because it
    # could not, it kept re-booking completed work into the future, so the Track A finish date
    # counted three phases that were already done. Status is now measured from the repository,
    # and a phase measured done is not scheduled again.
    measured = phase_status()
    # One cursor per scheduled track. Track D does not wait for Track A: the only step Track A has
    # left is one the owner deferred, and design needs nothing from it.
    cursors = {t: next_working_day(date.today() + timedelta(days=1)) for t in ("A", "D", "E")}
    out_phases = []
    for p in PHASES:
        days = sum(DAYS[s] for s in p["steps"])
        m = measured.get(p["phase"], {})
        status = m.get("status", "not done")
        row = {
            **p,
            "step_titles": [steps[s]["title"] for s in p["steps"]],
            "work_days": days,
            "status": status,
            "status_is": "measured from the repository by shironeko.progress",
            "unmet_steps": [s for s in p["steps"] if steps[s]["status"] != "done"],
            "closes": sorted({c for s in p["steps"] for c in steps[s]["closes"]}),
        }
        # A phase part done books only the days of the steps it has left. On 25 October A7 --
        # steps 15 and 16 done, 17 not -- was booked at all three of its days, which put Track A's
        # finish two days later than the one step left in it could: V-3's defect, one level down.
        left = sum(DAYS[s] for s in row["unmet_steps"])
        row["remaining_work_days"] = 0 if status == "done" else left
        if status == "done":
            row["start"] = "complete"
            row["end"] = "complete"
        elif p["track"] in cursors:
            cursor = cursors[p["track"]]
            row["start"] = str(cursor)
            row["end"] = str(add_working_days(cursor, left - 1))
            cursors[p["track"]] = add_working_days(cursor, left)
        elif m.get("retired"):
            # Track B after the owner answered G3: nothing will open it, so it is not scheduled
            row["start"] = "retired"
            row["end"] = "retired by the owner on 2026-11-02: no partner"
        else:
            row["start"] = "on the partner gate (G3)"
            row["end"] = f"+{left} working days from the gate"
        out_phases.append(row)

    track_a = [p for p in out_phases if p["track"] == "A"]
    track_b = [p for p in out_phases if p["track"] == "B"]
    track_d = [p for p in out_phases if p["track"] == "D"]
    track_e = [p for p in out_phases if p["track"] == "E"]
    doc = {
        "generated": str(date.today()),
        "phases": out_phases,
        "progress": summary(),
        "gates": GATES,
        "no_partner_branch": NO_PARTNER_BRANCH,
        "risks": RISKS,
        "track_a_work_days": sum(p["work_days"] for p in track_a),
        "track_a_work_days_remaining": sum(p["remaining_work_days"] for p in track_a),
        "track_b_work_days": sum(p["work_days"] for p in track_b),
        "track_b_retired": bool(track_b) and all(p["start"] == "retired" for p in track_b),
        "track_a_finishes": track_a[-1]["end"],
        "track_d_work_days": sum(p["work_days"] for p in track_d),
        "track_d_work_days_remaining": sum(p["remaining_work_days"] for p in track_d),
        "track_d_finishes": track_d[-1]["end"] if track_d else None,
        "track_e_work_days": sum(p["work_days"] for p in track_e),
        "track_e_work_days_remaining": sum(p["remaining_work_days"] for p in track_e),
        "track_e_finishes": track_e[-1]["end"] if track_e else None,
        "steps_total": len(steps),
        "steps_in_track_a": sum(len(p["steps"]) for p in track_a),
        "steps_in_track_b": sum(len(p["steps"]) for p in track_b),
        "steps_in_track_d": sum(len(p["steps"]) for p in track_d),
        "steps_in_track_e": sum(len(p["steps"]) for p in track_e),
        # The lifecycle in the owner's terms, measured: which stages are closed, whether their
        # exit clauses still hold, and what they handed on unfinished.
        "lifecycle": stage_status(),
        "carried_forward": carried_forward(),
        "checks_passed": [
            "every step in roadmap.json is scheduled exactly once",
            "no phase precedes a step it depends on",
            "every gate names the evidence that answers it",
        ],
    }
    (OUT / "plans" / "plan.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(
        f"Track A: {doc['steps_in_track_a']} steps, {doc['track_a_work_days_remaining']} of "
        f"{doc['track_a_work_days']} working days remaining, "
        f"finishes {doc['track_a_finishes']}"
    )
    print(
        f"Track B: {doc['steps_in_track_b']} steps, {doc['track_b_work_days']} working days, "
        + ("retired by the owner: no partner" if doc["track_b_retired"] else "gated on a partner")
    )
    print(
        f"Track D: {doc['steps_in_track_d']} steps, {doc['track_d_work_days_remaining']} of "
        f"{doc['track_d_work_days']} working days remaining, finishes {doc['track_d_finishes']}"
    )
    print(
        f"Track E: {doc['steps_in_track_e']} steps, {doc['track_e_work_days_remaining']} of "
        f"{doc['track_e_work_days']} working days remaining, finishes {doc['track_e_finishes']}"
    )
    print("stages: " + "; ".join(f"{s['stage']} {s['status']}" for s in doc["lifecycle"]))
    print(f"gates: {len(GATES)}   risks: {len(RISKS)}   all 3 consistency checks passed")
    print(f"wrote {OUT / 'plans' / 'plan.json'}")


if __name__ == "__main__":
    main()
