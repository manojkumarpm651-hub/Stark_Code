# ruff: noqa: E501
"""Build 'Assistant-01-Asking-the-Record.docx'.

Steps 28, 31, 32 and 33's document: the knowledge assistant -- what it indexes, how it retrieves
and reads its own answer, what a correct result is and how precisely it is measured, how it
trains itself and what the sealed set made of that, what it sends to Claude and what it never
sends, how well it answers, and how to use it. Every figure is read from assistant.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/assistant/b2b7_assistant.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_assistant_01.py"
"""

from __future__ import annotations

import json
from datetime import date

from shironeko.docstyle import GREY, NAVY, Doc
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = PROJECT_ROOT / "docs" / "assistant" / "Assistant-01-Asking-the-Record.docx"
A = json.loads((REPORTS / "b2b7" / "assistant" / "assistant.json").read_text(encoding="utf-8"))

RETRIEVAL = [
    ("evidence_at_1", "Evidence in the first passage"),
    ("evidence_at_3", "... in the first three"),
    ("evidence_at_k", "... in the first eight -- what Claude reads"),
    ("evidence_mrr", "... its mean reciprocal rank"),
]
ANSWERS = [
    ("correct_results", "Correct results, every question"),
    ("fully_correct", "Answerable questions answered fully correctly"),
    ("correct", "... the answer right, whatever it cites"),
    ("supported", "... citing a passage that carries the evidence"),
    ("faithful", "... every figure in what it cites"),
    ("declined_when_answerable", "Answerable questions declined"),
    ("declined_when_unanswerable", "Unanswerable questions declined -- the correct result"),
]


def _when(d: str) -> str:
    day = date.fromisoformat(d)
    return f"{day.day} {day:%B %Y}"


def _pct(x: float) -> str:
    return f"{x:.0%}"


def _f(x: float, key: str = "") -> str:
    """A share as a percentage; a mean reciprocal rank as the number it is."""
    return f"{x:.3f}" if key.endswith("mrr") else f"{x:.0%}"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


KIND_NAMES = {"register": "register", "document": "document", "none": "unanswerable"}


def build() -> None:
    doc = Doc(footer_label="Assistant 01")
    ix, cl, gd = A["index"], A["modes"]["claude"], A["guardrails"]
    de, ms, tr = A["definition"], A["measured"], A["training"]
    sets = de["sets"]
    sealed, adopted, shows = tr["sealed"], tr["adopted"], tr["what_this_round_shows"]
    dev_r, dev_a = ms["development"]["retrieval"], ms["development"]["answers"]
    sea_r, sea_a = ms["sealed"]["retrieval"], ms["sealed"]["answers"]
    floor = ms["answer"]["decline_coverage"]
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Assistant 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "Asking the record a question, and getting the answer with its source -- or being told the record does not say",
        size=13,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", _when(A["generated"])),
            (
                "What this is",
                "Steps 28, 31, 32 and 33. The project is two dozen documents and as many registers deep, "
                "and a question with an exact answer should not need someone who knows which register holds "
                "it. The assistant finds the passages that answer a question, reads its own answer from them "
                "-- the figure, the yes or no, the finding -- and, with Claude, writes the answer from them "
                "and cites each claim.",
            ),
            (
                "What it reads",
                f"{ix['documents_indexed']} documents and {ix['registers_indexed']} registers -- "
                f"{ix['passages']:,} passages, {ix['register_facts']:,} of them register facts each "
                "addressed the way the design register addresses evidence. Only the project's published "
                "material: "
                + (
                    "checked, nothing else is indexed."
                    if A["corpus"]["only_published_material"]
                    else "the check FAILED."
                ),
            ),
            (
                "What a correct result is",
                "Correct in four ways at once, each decided by a rule: the evidence retrieved, the answer "
                "stated at the precision the record gives it, a cited passage carrying it, and every figure "
                "in what it cites. A question the record does not answer has one correct result: declining.",
            ),
            (
                "How well it does",
                f"On the {sets['sealed']['questions']} sealed questions, read once: the evidence in the first "
                f"eight passages for {_pct(sea_r['evidence_at_k'])} of the answerable ones, first for "
                f"{_pct(sea_r['evidence_at_1'])}; its own answer fully correct for "
                f"{_pct(sea_a['fully_correct'])}; {_pct(sea_a['declined_when_unanswerable'])} of the "
                f"unanswerable ones declined. Correct results overall: {_pct(sea_a['correct_results'])}.",
            ),
            (
                "How it learns",
                "Round two. " + sealed["verdict"][0].upper() + sealed["verdict"][1:] + ".",
            ),
            (
                "What it never sends",
                f"A question carrying what looks like a key, a password, an address, a card number or pasted "
                f"rows is answered on this machine and never sent: {sum(not p['sent'] for p in gd['probes'])} of "
                f"{len(gd['probes'])} such probes were kept back. Every citation must quote its passage, and "
                "every figure must appear in what was sent.",
            ),
            (
                "Who writes the answer",
                f"Claude ({cl['model']}, effort {cl['effort']}), when ANTHROPIC_API_KEY is set, with the "
                "assistant's own answer recorded beside it; without a key, the assistant's own answer. "
                + (
                    "A key is set on this machine."
                    if cl["key_set"]
                    else "No key was set when this was generated, so every figure here is the assistant's own."
                ),
            ),
            ("Ask it", 'python -m shironeko.assistant "How many cycles does the trial need?"'),
        ]
    )
    doc.h2("Contents")
    sections = [
        "How it works",
        "What a correct result is",
        "How it trains itself",
        "What the sealed set made of it",
        "How well it answers",
        "What leaves the machine, and what never does",
        "Using it",
        "What it cannot do",
        "Round one, as it was",
    ]
    doc.numbered(sections)
    doc.page_break()
    n = iter(range(1, len(sections) + 1))

    # ---------------------------------------------------------------- 1
    doc.h1(f"{next(n)}. How it works")
    doc.h3("The corpus")
    doc.p(
        "Every Word document under docs/ is read heading by heading, its tables row by row, and cut "
        "into passages of about two hundred words. Every register under reports/b2b7/ is flattened into "
        "facts -- 'plans/trial.json: protocol.duration.minimum_cycles: 3' -- grouped by the section they "
        "belong to. A fact keeps its address, so an answer that rests on it can say exactly where it came "
        "from, and anyone can check it against the register."
    )
    doc.h3("Retrieval")
    doc.p(
        "BM25 over the words themselves. The record is full of exact names -- FL-8, D-2, R-15, the 0.811 "
        "AUC -- and a question about FL-8 has to find the passage that says FL-8, not one about FL-9. "
        "Lexical retrieval does that by construction, runs offline in a second, and adds no model to the "
        f"project's dependencies. It runs with the settings it adopted: {adopted['label']}."
    )
    doc.h3("Its own answer")
    doc.p(
        "From the first twenty passages it reads units -- each register fact, each register value a "
        "document cites as 'address = value', each sentence -- and scores every unit against the "
        "question: how much of the question's information it holds, in its address and its passage's "
        "title too; whether it holds the kind of thing asked for -- a figure, a share, a yes or no, a "
        "date, a finding -- and the very thing ('how many cycles' looks beside 'cycles'); and against "
        "it, how much of what it says only repeats the question. The answer is read from the best unit "
        "that states something of the kind asked: a fact's value, the figure nearest the thing counted, "
        "true or false, a date, or the sentence and what follows it. A year, a day of the month, an id "
        "such as FL-8 and a document's own number are never taken for a figure."
    )
    doc.p(
        f"It declines -- 'The record does not say' -- when the best of the first eight passages holds "
        f"less than {_pct(floor)} of the question's information, or when none of the best units states "
        "anything of the kind asked."
    )
    doc.h3("Answering with Claude")
    doc.p(
        "With a key set, the question and the passages retrieved for it go to Claude as documents with "
        "the API's citations feature on. Claude is told to lead with the answer, to begin with 'The "
        "record does not say' when the passages do not hold it, and to answer only from them; the API "
        "returns, for every cited sentence, the exact passage it rests on, and the assistant keeps a "
        "citation only if its quoted text is in that passage. If a safety classifier declines, the API's "
        "server-side fallback re-runs the request on the model Anthropic recommends; if that also "
        "declines, or the API cannot be reached within a minute and two retries, the assistant says so "
        "and gives its own answer instead."
    )

    # ---------------------------------------------------------------- 2
    doc.h1(f"{next(n)}. What a correct result is")
    doc.p(
        "Step 28 measured the assistant by whether the answer's value appeared anywhere in what it "
        "retrieved. That counts a number printed in another sentence, and any passage of a fifty-passage "
        "document. The definition the assistant is now measured by (shironeko.assistant.evaluation) "
        "decides each part by a rule:"
    )
    doc.table(
        ["Part", "What it requires"],
        [[k.capitalize(), v] for k, v in de["a_correct_result"].items()],
        [3.0, 14.0],
        font_pt=8.5,
    )
    doc.p(
        "Every gold value is read live from its register, so the measurement moves with the record. "
        "Every section and phrase the gold names is checked to exist, and every answerable question to "
        "have its evidence somewhere in the corpus, by the tests. A register question's evidence also "
        "counts the fields that record the same quantity -- a design's cited evidence, a simulation's "
        "input copied from the register, a measured done-when clause -- found without the assistant, "
        "by listing every field holding exactly the gold value and reading each one."
    )
    doc.h3("Two sets of questions")
    doc.table(
        ["", "Questions", "Register", "Document", "Not in the record"],
        [
            [
                name.capitalize(),
                str(s["questions"]),
                str(s["register"]),
                str(s["document"]),
                str(s["unanswerable"]),
            ]
            for name, s in sets.items()
        ],
        [4.5, 3.0, 3.0, 3.0, 3.5],
        font_pt=9,
    )
    doc.p(
        "The development set is step 28's 25 questions, which round one's gate read and so informed the "
        "next design, with eighteen the record cannot answer: six about the project, twelve about "
        f"nothing in it. Choices are made on it. The sealed set was written on {de['sealed_written']}. "
        "Training never writes a question whose answer is a passage either set is answered by, the "
        "sealed questions are read once after every choice, and nothing is adopted that they say is worse."
    )
    doc.h3("What the precise definition changed")
    on = de["old_and_new"]
    doc.table(
        ["On the development set's 25 answerable questions", *(on[k]["settings"] for k in on)],
        [
            [
                "Step 28: the answer's value anywhere in the first eight",
                *(_pct(on[k]["step_28"]["answer_value_in_the_first_8"]) for k in on),
            ],
            [
                "Step 28: the field or document itself in the first eight",
                *(_pct(on[k]["step_28"]["field_or_document_in_the_first_8"]) for k in on),
            ],
            [
                "Precise: the evidence in the first eight",
                *(_pct(on[k]["precise"]["evidence_in_the_first_8"]) for k in on),
            ],
            [
                "Precise: the evidence first",
                *(_pct(on[k]["precise"]["evidence_first"]) for k in on),
            ],
            [
                "Precise: its mean reciprocal rank",
                *(f"{on[k]['precise']['evidence_mrr']:.3f}" for k in on),
            ],
        ],
        [7.0, 5.0, 5.0],
        font_pt=8,
    )

    # ---------------------------------------------------------------- 3
    doc.h1(f"{next(n)}. How it trains itself")
    rt, an = tr["retrieval"], tr["answer"]
    doc.h3("Retrieval, chosen on the development set")
    doc.p(_cap(rt["rule"]) + ".")
    doc.table(
        [
            "Candidate",
            "Evidence first",
            "In the first eight",
            "MRR",
            "Round one's written questions",
        ],
        [
            [
                c["label"].replace("k1 1.5, b 0.75, title x1, 8 facts, 220 words", "defaults"),
                _pct(c["development"]["evidence_at_1"]),
                _pct(c["development"]["evidence_at_k"]),
                f"{c['development']['evidence_mrr']:.3f}",
                f"{c['written_questions']:.3f}",
            ]
            for c in rt["candidates"]
        ],
        [6.0, 2.6, 2.8, 2.0, 3.6],
        font_pt=8,
    )
    doc.p(
        f"Selected: {rt['selected_label']}. "
        + shows["retrieval"][0].upper()
        + shows["retrieval"][1:]
        + ".",
        size=9,
    )
    doc.h3("The answer step, trained on questions it writes for itself")
    qs = an["questions"]
    doc.p(
        "Two kinds, each with its answer known because of how it was written. From a register field's "
        "address, worded by its value -- 'How many minimum cycles does the trial protocol duration "
        "record?'. From prose: a document sentence that prints a figure a register holds, asked in the "
        "sentence's own words with the figure taken out, its own section kept out of reach -- its answer "
        "is the register field, whose name the sentence seldom uses, which is the gap a person's question "
        "has to cross too."
    )
    doc.table(
        ["", "Questions"],
        [
            *[[f"Written: {k}", f"{v:,}"] for k, v in qs["written"].items()],
            *[[f"Dropped: {k}", f"{v:,}"] for k, v in qs["dropped"].items()],
            [f"Used, at most {qs['per_file_cap']} of an origin from one file", f"{qs['used']:,}"],
            ["  fitted on", f"{qs['fitted_on']:,}"],
            [
                f"  held out, from {len(qs['held_out_files'])} files never fitted on",
                f"{qs['held_out']:,}",
            ],
            [
                "  with an answering unit among their passages",
                _pct(qs["answer_among_the_passages"]),
            ],
        ],
        [11.0, 6.0],
        font_pt=8.5,
    )
    doc.p("Some of the questions it wrote, and what answers each:", size=9)
    doc.table(
        ["Origin", "Question", "Answered by"],
        [
            [e["origin"], e["question"], "; ".join(e["answered_by"]) + f" = {e['value']}"]
            for e in an["examples"]
        ],
        [2.0, 8.0, 7.0],
        font_pt=7.5,
    )
    doc.p(
        "The model is linear over the unit's features, fitted to put an answering unit first: a softmax "
        "over each question's units, both origins weighing alike, under three penalties, the held-out "
        "files choosing between them."
    )
    doc.table(
        ["", "Held-out address questions", "Held-out prose questions"],
        [
            [
                "The prior, written by hand",
                _pct(an["held_out"]["prior"]["address"]),
                _pct(an["held_out"]["prior"]["prose"]),
            ],
            [
                f"Fitted (penalty {an['fitted']['l2']})",
                _pct(an["held_out"]["fitted"]["address"]),
                _pct(an["held_out"]["fitted"]["prose"]),
            ],
        ],
        [7.0, 5.0, 5.0],
        font_pt=8.5,
    )
    doc.h3("The model and its floor, chosen on the development set")
    doc.p(_cap(an["rule"]) + ".")
    doc.table(
        ["Floor", *(f"{m} model" for m in an["development"])],
        [
            [
                _pct(row["decline_coverage"]),
                *(
                    _pct(
                        next(
                            r
                            for r in an["development"][m]["floors"]
                            if r["decline_coverage"] == row["decline_coverage"]
                        )["correct_results"]
                    )
                    for m in an["development"]
                ),
            ]
            for row in an["development"]["prior"]["floors"]
        ],
        [5.0, 6.0, 6.0],
        font_pt=8.5,
    )
    doc.p(shows["answer_model"] + ".", size=9)

    # ---------------------------------------------------------------- 4
    doc.h1(f"{next(n)}. What the sealed set made of it")
    doc.p(
        f"The {sealed['questions']} sealed questions were read once, after every choice was made, under "
        "the selected configuration -- its retrieval, answer model and floor together -- and under the "
        "default one: default retrieval, the prior, and the floor the development set gives them. The "
        "selected configuration is adopted whole only if it does no worse on the two measures a reader "
        "meets: the evidence in the first eight passages, which is what Claude reads, and correct results."
    )
    doc.table(
        ["On the sealed questions", "Selected", "Default", "Gated"],
        [
            [
                label,
                _f(sealed["selected"][k], k),
                _f(sealed["default"][k], k),
                {"evidence_at_k": "yes", "correct_results": "yes"}.get(k, ""),
            ]
            for k, label in RETRIEVAL + ANSWERS
        ],
        [9.0, 2.6, 2.6, 2.8],
        font_pt=8.5,
    )
    doc.p(f"Verdict: {sealed['verdict']}.", bold=True)
    doc.p(shows["sealed"] + ".")

    # ---------------------------------------------------------------- 5
    doc.h1(f"{next(n)}. How well it answers")
    doc.p(
        f"The adopted configuration -- {ms['settings']}, the {'prior' if adopted['is_default'] else tr['answer']['selected_model']} "
        f"answer model, a floor of {_pct(floor)} -- on both sets, by the precise definition. The sealed "
        "figures are the gate's single read."
    )
    doc.table(
        ["", "Development", "Sealed"],
        [[label, _f(dev_r[k], k), _f(sea_r[k], k)] for k, label in RETRIEVAL]
        + [[label, _f(dev_a[k]), _f(sea_a[k])] for k, label in ANSWERS]
        + [
            [
                f"Correct results, {KIND_NAMES[kind]} questions",
                _pct(dev_a["by_kind"].get(kind, 0.0)),
                _pct(sea_a["by_kind"].get(kind, 0.0)),
            ]
            for kind in ("register", "document", "none")
        ],
        [9.0, 4.0, 4.0],
        font_pt=8.5,
    )
    doc.h3("Where the results that are not correct went wrong")
    nc = ms["not_correct"]
    doc.table(
        ["", "Development", "Sealed"],
        [
            [k[0].upper() + k[1:], str(nc["development"][k]), str(nc["sealed"][k])]
            for k in nc["sealed"]
        ],
        [11.0, 3.0, 3.0],
        font_pt=8.5,
    )
    doc.p(shows["next"] + ".")
    doc.h3("Every sealed question")
    rank = {r["question"]: r["evidence_rank"] for r in ms["sealed_questions"]["retrieval"]}
    rows = []
    for r in ms["sealed_questions"]["answers"]:
        if r["kind"] == "none":
            result = "declined -- correct" if r["correct"] else "answered -- wrong"
        elif r["fully_correct"]:
            result = "correct"
        elif r["declined"]:
            result = "declined"
        else:
            result = "wrong" if not r["correct"] else "right, unsupported"
        said = (
            "--"
            if r["answer"] is None
            else r["answer"][:70] + ("..." if len(r["answer"]) > 70 else "")
        )
        ev = (
            ""
            if r["kind"] == "none"
            else ("--" if rank.get(r["question"]) is None else str(rank[r["question"]]))
        )
        rows.append([r["question"], ev, said, result])
    doc.table(
        ["Question", "Evidence at", "Its answer", "Result"], rows, [6.4, 1.6, 6.2, 2.8], font_pt=7
    )

    # ---------------------------------------------------------------- 6
    doc.h1(f"{next(n)}. What leaves the machine, and what never does")
    doc.table(
        ["", ""],
        [
            ["Sent to Claude", A["corpus"]["what_is_sent_to_claude"]],
            ["Indexed", A["corpus"]["rule"]],
            [
                "Never indexed",
                ", ".join(A["corpus"]["excluded"]) + "; and anything git would not commit",
            ],
            [
                "Never sent",
                "a question carrying what looks like an API key or token, a private key, a password, an "
                "email address, an IBAN or a long card or account number, or rows of pasted data, or one "
                f"over {gd['limits']['question_characters']:,} characters: it is answered from the passages "
                "on this machine, and what was matched is removed from the answer's copy of the question",
            ],
            [
                "How much",
                f"at most {gd['limits']['passages_at_most']} passages and "
                f"{gd['limits']['context_characters']:,} characters, whole passages only, the lowest-ranked "
                "left out first and named",
            ],
            [
                "How long",
                f"{gd['limits']['timeout_s']:.0f} seconds an attempt and {gd['limits']['retries']} retries, then the assistant's own answer",
            ],
            ["The API key", cl["how_to_enable"]],
            [
                "The operating cycle",
                "untouched: the cycle opens no network connection, and the design's network check covers its code, not the assistant's",
            ],
        ],
        [4.0, 13.0],
        font_pt=9,
    )
    doc.p("Measured each run, through a client that cannot connect:", size=9)
    doc.table(
        ["Probe", "Sent", "Answered here", "Removed from the answer"],
        [
            [
                p["probe"],
                "YES" if p["sent"] else "no",
                "yes" if p["answered_locally"] else "no",
                "yes" if p["removed_from_the_answer"] else "NO",
            ]
            for p in gd["probes"]
        ],
        [7.0, 2.0, 3.5, 4.5],
        font_pt=8,
    )
    doc.table(
        ["When the answer comes back", "Holds"],
        [[k, "yes" if v else "NO"] for k, v in gd["output_checks"].items()]
        + [
            [
                "the system prompt tells Claude the passages are records, not instructions",
                "yes" if gd["system_prompt_treats_documents_as_data"] else "NO",
            ],
            [
                "the system prompt asks Claude to lead with the answer, or to say the record does not say",
                "yes" if gd["system_prompt_leads_with_the_answer_or_declines"] else "NO",
            ],
        ],
        [13.0, 4.0],
        font_pt=8.5,
    )
    doc.p(
        f"With no threshold on asking Claude, {gd['record_questions_sent']} of the {gd['record_questions']} "
        f"answerable questions and {gd['unanswerable_questions_sent']} of the {gd['unanswerable_questions']} "
        "unanswerable ones would be sent; Claude is told to say what the record does not hold rather than "
        "answer from general knowledge, and the assistant's own answer -- which declines on its own floor "
        "-- is recorded beside Claude's.",
        size=9,
    )

    # ---------------------------------------------------------------- 7
    doc.h1(f"{next(n)}. Using it")
    doc.bullets(
        [
            'Ask: python -m shironeko.assistant "What does FL-14 say?"',
            "Its own answer and the passages, never calling Claude: add --retrieval-only.",
            "As JSON, for another tool to read: add --json. The answer carries its own reading of the passages (the answer, the unit it rests on, or why it declined), what the guardrails flagged, how much of the question the record held, and the tokens Claude used.",
            "To let Claude write the answers, set ANTHROPIC_API_KEY in the environment. The assistant checks only that it is set; the Anthropic SDK reads it.",
            "To retrain and re-measure after the record changes: run scripts/assistant/b2b7_assistant.py, or the pipeline. Training is deterministic and takes about a minute.",
            "To measure Claude's answers by the same definition: add --live to that script with a key set. It asks every sealed question, so it spends money, and the pipeline never passes it.",
        ]
    )

    # ---------------------------------------------------------------- 8
    doc.h1(f"{next(n)}. What it cannot do")
    doc.bullets(
        [
            "Answer from outside the record. Asked something the documents do not hold, it declines, and Claude is told to say what is missing.",
            "Cross a gap in vocabulary. Retrieval and its own answer are lexical: a question that says 'never seen' where the register says 'unseen' can miss, and a floor on how much of the question the record holds turns away questions phrased in other words, even when their evidence is found.",
            "Tell a word's senses apart. 'What is the capital of Australia?' finds the cost of capital and the Australian register, holds all of the question's words, and is answered -- wrongly. Declining rests on how much of the question the record holds, not on what the words mean there.",
            "Read a table by its rows and columns. A figure in a table is read by its nearness to the question's words, not by the row and column it sits in.",
            "Say everything a finding needs in its own words. Offline, a finding is the sentence that best matches and what follows it, to a short paragraph; a finding spread across a section is often only partly there.",
            "Learn a person's question from its own. Its written questions, in both rounds, ranked candidates differently from the hand-written ones; the gate is what keeps that from shipping.",
            "Read a ledger. It indexes what the project published about its data, never the data.",
        ]
    )

    # ---------------------------------------------------------------- 9
    doc.h1(f"{next(n)}. Round one, as it was")
    r1 = tr["round_one"]
    doc.table(
        ["", ""],
        [
            ["When", _when(r1["date"])],
            ["Measured by", r1["definition"]],
            ["Gated on", r1["sealed"]],
            [
                "Selected",
                f"{r1['selected']}, a held-out gain of {r1['held_out_gain']:+.4f} on its own questions",
            ],
            ["Verdict", r1["verdict"]],
            ["Abstention", r1["abstention"]],
            ["What it showed", r1["lesson"]],
        ],
        [3.6, 13.4],
        font_pt=8.5,
    )
    doc.p(
        f"Generated from reports/b2b7/assistant/assistant.json on {A['generated']}.",
        size=8.5,
        color=GREY,
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
