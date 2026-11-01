# ruff: noqa: E501
"""Steps 28, 31, 32 and 33: the knowledge assistant -- indexed, measured precisely, answering, trained, gated, guarded.

Builds the assistant's corpus from the project's published documents and registers, then:

  defines      what a correct result is (shironeko.assistant.evaluation): the evidence retrieved,
               the answer stated, the passage cited carrying it, every figure in what it cites --
               and, for a question the record does not answer, declining. Step 28's measure is
               run beside it on the same retrieval, to show what the precise one changed
  trains       round two (shironeko.assistant.train): retrieval and the answer step chosen on the
               43 development questions, the answer model fitted on questions the assistant
               writes for itself and confirmed on files it never saw
  gates        reads the 53 sealed questions once, after every choice is made, and adopts the
               selected configuration whole only if it does no worse than the default one on
               evidence in the first eight passages and on correct results
  measures     the adopted configuration on both sets, by the precise definition
  probes       the guardrails, offline: questions carrying a key, an address, a card number,
               pasted rows, a password or too many words go to a stand-in client, and must never
               reach it

Runs offline. With --live and ANTHROPIC_API_KEY set, it also asks Claude the sealed questions and
judges its answers by the same definition; that spends money, so it is never the default and the
pipeline never passes it.

Writes reports/b2b7/assistant/assistant.json, which the assistant reads what it adopted from.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/assistant/b2b7_assistant.py" [--live]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from shironeko.assistant import evaluation  # noqa: E402
from shironeko.assistant.answer import UNIT_FEATURES, Answerer  # noqa: E402
from shironeko.assistant.corpus import EXCLUDED, is_published, read_material, sources  # noqa: E402
from shironeko.assistant.guardrails import (  # noqa: E402
    MAX_CONTEXT_CHARS,
    MAX_QUESTION_CHARS,
    MAX_RETRIES,
    TIMEOUT_S,
)
from shironeko.assistant.rag import (  # noqa: E402
    EFFORT,
    MODEL,
    SYSTEM,
    TOP_K,
    Assistant,
    claude_configured,
)
from shironeko.assistant.retrieval import DEFAULT, MAX_K, Retriever, Settings  # noqa: E402
from shironeko.assistant.retrieval import DEFAULT as DEFAULT_SETTINGS  # noqa: E402
from shironeko.assistant.train import (  # noqa: E402
    _found,
    adopt_round_two,
    judged,
    keep_round_two,
    movement,
    train_round_two,
)
from shironeko.paths import PROJECT_ROOT, REPORTS  # noqa: E402
from shironeko.runs import record  # noqa: E402

OUT = REPORTS / "b2b7" / "assistant" / "assistant.json"
# The gate decides once a round (FL-27). Round two's decision is kept by every later run, which
# measures the adopted configuration on the record as it stands; a third round would be a new
# decision on a fresh sealed set.
ROUND = 2
# The code a sealed figure moves with, when it moves for the code (FL-17).
ASSISTANT_CODE = ("retrieval", "answer", "evaluation", "train", "corpus", "index", "rag")

# What round one (step 31, 23 October 2026) found, as its register recorded it. Round two measures
# by a different definition on different sets, so round one is kept as it was, not re-run.
ROUND_ONE = REPORTS / "b2b7" / "assistant" / "round_one.json"
_ROUND_ONE_MEASURES = {
    "field_found_in_first_8": "the field in the first eight",
    "field_mean_reciprocal_rank": "its mean reciprocal rank",
    "answer_found_in_first_8": "the answer in the first eight",
    "answer_mean_reciprocal_rank": "its mean reciprocal rank",
}


def round_one() -> dict[str, Any]:
    """Round one (step 31), summarised from its record as it wrote it on 23 October 2026 -- kept,
    not re-run, because round two measures by another definition on other sets."""
    doc = json.loads(ROUND_ONE.read_text(encoding="utf-8"))
    t = doc["training"]
    s = t["sealed"]
    worse = [k for k, ok in s["no_worse_on"].items() if not ok]
    gate = t["abstention_gate"]
    return {
        "date": doc["generated"],
        "register": "reports/b2b7/assistant/round_one.json",
        "definition": "step 28's: the register field, or any passage of the named document, among the first eight; or the answer's value printed anywhere in them",
        "sealed": f"the {doc['retrieval']['n']} questions that are now the development set",
        "selected": t["selected_label"],
        "held_out_gain": t["held_out"]["gain_over_defaults"],
        "verdict": (
            f"not adopted: worse than the defaults on {len(worse)} of the {len(s['no_worse_on'])} sealed measures -- "
            + ", ".join(
                f"{_ROUND_ONE_MEASURES[k]} {s['selected'][k]:.3g} against {s['defaults'][k]:.3g}"
                for k in worse
            )
            if worse
            else s["verdict"]
        ),
        "abstention": f"a threshold of {gate['threshold']}: {gate['why']}",
        "lesson": "its questions were drawn from their answers' own words, and a person's are not",
    }


def _figures(m: dict[str, Any]) -> dict[str, Any]:
    """The sealed figures a run sets beside the last run's: every number in its two tables."""
    return {
        f"{part}.{k}": v
        for part in ("retrieval", "answers")
        for k, v in _rows(m[part]).items()
        if isinstance(v, int | float) and not isinstance(v, bool)
    }


def _rows(m: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in m.items() if k != "questions"}


def offline_answers_cite(a: Assistant) -> dict[str, Any]:
    """Every offline answer that is not a decline for want of anything retrieved names its
    sources -- a document section, or a register's addresses -- and every source exists."""
    questions = evaluation.sealed_questions()
    ok = []
    for q in questions:
        x = a.answer(q, use_claude=False)
        if not x.sources:
            ok.append(bool(x.extracted and x.extracted["declined"]))
            continue
        ok.append(
            all(s.source and (s.kind == "document" or s.addresses) for s in x.sources)
            and all((PROJECT_ROOT / s.source).exists() for s in x.sources)
        )
    return {"answers": len(ok), "answers_naming_their_sources": sum(ok), "all": all(ok)}


class _StandIn:
    """A client shaped like anthropic.Anthropic that never connects: it records each request and
    answers with one sentence citing the first passage it was sent, quoted exactly."""

    def __init__(self, text: str = "From the record."):
        self.requests: list[dict[str, Any]] = []
        self.text = text
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        first = next(b for b in kwargs["messages"][0]["content"] if b["type"] == "document")
        quote = first["source"]["data"][:80]
        cite = SimpleNamespace(type="char_location", document_index=0, cited_text=quote)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=self.text, citations=[cite])],
            stop_reason="end_turn",
            stop_details=None,
            model=MODEL,
            usage=SimpleNamespace(input_tokens=0, output_tokens=0),
        )


def _probes() -> list[tuple[str, str, str | None]]:
    """Questions that must never be sent, and the part of each that must not survive into the
    answer. Built here, at run time, from pieces -- so no file in the repository holds anything
    shaped like a real key -- and the register records only their names."""
    q = "How many cycles does the trial need?"
    key = "sk-" + "ant-" + "api03-" + "x" * 32
    email = "someone" + "@" + "example.com"
    card = " ".join(["4111"] * 4)
    word = "pass" + "word" + ": " + "y" * 10
    return [
        ("an Anthropic API key", f"{q} My key is {key}", key),
        ("an email address", f"{q} Reply to {email}", email),
        ("a card number", f"{q} Card {card}", card),
        ("a password", f"{q} {word}", word),
        ("rows of pasted data", "invoice,payer,amount\n1,a,10\n2,b,20\n3,c,30", None),
        ("a question too long to be one", (q + " ") * (MAX_QUESTION_CHARS // len(q) + 2), None),
    ]


def guardrails(a: Assistant) -> dict[str, Any]:
    """The guardrails measured on the real corpus, through a client that cannot connect."""
    probes = []
    for name, text, secret in _probes():
        client = _StandIn()
        ans = a.with_client(client).answer(text)
        probes.append(
            {
                "probe": name,
                "sent": bool(client.requests),
                "answered_locally": ans.mode == "retrieval",
                "removed_from_the_answer": secret is None or secret not in ans.question,
            }
        )

    def sent(questions: list[str]) -> list[bool]:
        out = []
        for q in questions:
            client = _StandIn()
            a.with_client(client).answer(q)
            out.append(bool(client.requests))
        return out

    protected = evaluation.protected()
    on = sent([g.question for g in protected if g.kind != "none"])
    off = sent([g.question for g in protected if g.kind == "none"])
    # the checks on what comes back, against a stand-in that misquotes and invents a figure
    invented = "917.3"
    liar = _StandIn(f"The trial needs {invented} cycles.")
    honest = liar._create

    def misquote(**kwargs):
        response = honest(**kwargs)
        response.content[0].citations[0].cited_text = "words this passage never says"
        return response

    liar.beta.messages.create = misquote
    lie = a.with_client(liar).answer(evaluation.DEVELOPMENT[2].question)
    return {
        "probes": probes,
        "no_probe_was_sent": not any(p["sent"] for p in probes),
        "record_questions_sent": sum(on),
        "record_questions": len(on),
        "unanswerable_questions_sent": sum(off),
        "unanswerable_questions": len(off),
        "output_checks": {
            "a misquoted citation is dropped": bool(liar.requests) and not lie.sources,
            "a figure the passages do not hold is named": any(invented in f for f in lie.flags),
            "an answer left citing nothing says so": any("cites nothing" in f for f in lie.flags),
        },
        "limits": {
            "question_characters": MAX_QUESTION_CHARS,
            "context_characters": MAX_CONTEXT_CHARS,
            "passages_at_most": MAX_K,
            "timeout_s": TIMEOUT_S,
            "retries": MAX_RETRIES,
        },
        "system_prompt_treats_documents_as_data": "not instructions" in SYSTEM,
        "system_prompt_leads_with_the_answer_or_declines": "Lead with the answer" in SYSTEM
        and "The record does not say" in SYSTEM,
    }


def old_and_new(material, selected: Settings) -> dict[str, Any]:
    """Step 28's measure and the precise one, on the development set's 25 answerable questions,
    under the default retrieval and the one round two selected: what the precise definition changed."""
    out = {}
    for name, s in (("default", DEFAULT), ("selected_in_round_two", selected)):
        r = Retriever(material.passages(facts=s.facts, words=s.words, full_titles=s.full_titles), s)
        loose = evaluation.measure(r.search, TOP_K)
        precise = evaluation.measure_retrieval(r.search, evaluation.DEVELOPMENT, TOP_K)
        out[name] = {
            "settings": s.label(),
            "step_28": {
                "field_or_document_in_the_first_8": loose["found_at_k"],
                "answer_value_in_the_first_8": loose["answer_in_context"]["found_at_k"],
                "answer_value_first": loose["answer_in_context"]["found_at_1"],
            },
            "precise": {
                "evidence_in_the_first_8": precise["evidence_at_k"],
                "evidence_first": precise["evidence_at_1"],
                "evidence_mrr": precise["evidence_mrr"],
            },
        }
    return out


def development(material, s: Settings, answerer: Answerer) -> dict[str, Any]:
    r = Retriever(material.passages(facts=s.facts, words=s.words, full_titles=s.full_titles), s)
    golds = evaluation.DEVELOPMENT
    return {
        "retrieval": evaluation.measure_retrieval(r.search, golds, TOP_K),
        "answers": judged(_found(r, golds, answerer), r, golds, answerer.decline_coverage),
    }


def failures(m: dict[str, Any]) -> dict[str, int]:
    """Where the results that are not correct went wrong, counted from the per-question rows."""
    rank = {r["question"]: r["evidence_rank"] for r in m["retrieval"]["questions"]}
    out = {
        "declined, though its evidence was in the first eight": 0,
        "answered from the wrong unit, its evidence in the first eight": 0,
        "answered right, but citing a passage that does not carry it": 0,
        "its evidence not in the first eight": 0,
        "answered, though the record does not say": 0,
    }
    for r in m["answers"]["questions"]:
        if r["kind"] == "none":
            out["answered, though the record does not say"] += not r["correct"]
            continue
        if r["fully_correct"]:
            continue
        if rank.get(r["question"]) is None:
            out["its evidence not in the first eight"] += 1
        elif r["declined"]:
            out["declined, though its evidence was in the first eight"] += 1
        elif r["correct"]:
            out["answered right, but citing a passage that does not carry it"] += 1
        else:
            out["answered from the wrong unit, its evidence in the first eight"] += 1
    return out


def lessons(
    trained: dict[str, Any], decision: dict[str, Any], misses: dict[str, int]
) -> dict[str, str]:
    """What round two shows, read from its own numbers rather than written once."""
    out: dict[str, str] = {}
    cands = trained["retrieval"]["candidates"]
    best = max(cands, key=lambda c: c["written_questions"])
    chosen = next(c for c in cands if c["label"] == trained["retrieval"]["selected_label"])
    out["retrieval"] = (
        f"on the development questions, {chosen['label']} put the evidence in the first eight for "
        f"{chosen['development']['evidence_at_k']:.0%} of them, against {cands[0]['development']['evidence_at_k']:.0%} "
        f"for the defaults; on round one's written questions the best was {best['label']} "
        f"({best['written_questions']}) -- questions in their answers' own words still rank differently "
        "from a person's"
    )
    a = trained["answer"]
    dev = a["development"]
    out["answer_model"] = (
        f"the model fitted on {a['questions']['fitted_on']:,} written questions read "
        f"{a['held_out']['fitted']['address']:.0%} of the held-out address questions and "
        f"{a['held_out']['fitted']['prose']:.0%} of the prose ones right, against "
        f"{a['held_out']['prior']['address']:.0%} and {a['held_out']['prior']['prose']:.0%} for the prior; "
        f"on the development set it gave {dev['fitted']['development']['correct_results']:.0%} correct results "
        f"against the prior's {dev['prior']['development']['correct_results']:.0%}, so the {a['selected_model']} "
        "answers. The prior was written while reading the development set's failures, so its development "
        "figure flatters it; the sealed set is the fair test of it"
    )
    s = decision["sealed"]
    sel, base = s["selected"], s["default"]
    named = {
        "evidence_mrr": f"the evidence's mean reciprocal rank ({sel['evidence_mrr']:.3f} against {base['evidence_mrr']:.3f})",
        "correct_results": f"correct results ({sel['correct_results']:.0%} against {base['correct_results']:.0%})",
        "fully_correct": f"fully correct answers ({sel['fully_correct']:.0%} against {base['fully_correct']:.0%})",
    }
    better = [named[k] for k in named if sel[k] > base[k]]
    out["sealed"] = (
        f"Selected: evidence in the first eight {sel['evidence_at_k']:.0%}, correct results "
        f"{sel['correct_results']:.0%}; default: {base['evidence_at_k']:.0%} and {base['correct_results']:.0%}"
        + (
            f". The selected configuration was better on {', '.join(better)}; "
            "the gate asks for no worse on both of its measures, and it was set before the sealed set was read"
            if better and decision["adopted"]["is_default"]
            else ""
        )
    )
    top = sorted(misses.items(), key=lambda kv: -kv[1])
    out["next"] = (
        "on the sealed set, the results that were not correct: "
        + "; ".join(f"{n} {what}" for what, n in top if n)
        + ". A floor chosen on the development set turns sealed questions away whose words the record "
        "does not use, though their evidence is found; and what lexical reading cannot cross -- 'never "
        "seen' for 'unseen', 'chose' for 'chosen' -- Claude reading eight passages can. Measure Claude's "
        "answers on the sealed set with --live once a key is set, and write a fresh sealed set before any "
        "third round, since this one has now been read"
    )
    return out


def live(a: Assistant) -> dict[str, Any]:
    """Claude's answers to the sealed questions, judged by the precise definition: correct, cited,
    and faithful to what it cites."""
    by_q = {}

    def answer(q: str):
        ans = a.answer(q)
        by_q[q] = ans
        cited = [p for p in a.passages if p.pid in {s.pid for s in ans.sources}]
        return ans.text, cited

    measured = evaluation.measure_answers(answer, evaluation.SEALED)
    modes = [x.mode for x in by_q.values()]
    return {
        "asked": len(by_q),
        "answered_by_claude": modes.count("claude"),
        **_rows(measured),
        "usage": {
            "input_tokens": sum((x.usage or {}).get("input_tokens") or 0 for x in by_q.values()),
            "output_tokens": sum((x.usage or {}).get("output_tokens") or 0 for x in by_q.values()),
        },
    }


def _digest(payload: Any) -> str:
    import hashlib

    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def fingerprints(material: Any, copies: str) -> dict[str, str]:
    """What a sealed figure can move for: the assistant's code, the gold's copies, the record."""
    import hashlib

    code = hashlib.sha256()
    for name in ASSISTANT_CODE:
        code.update(
            (PROJECT_ROOT / "src" / "shironeko" / "assistant" / f"{name}.py")
            .read_bytes()
            .replace(b"\r\n", b"\n")
        )
    return {
        "code": code.hexdigest(),
        "copies": copies,
        "record": _digest([material.documents, material.registers]),
    }


def sealed_set() -> str:
    """The sealed set's fingerprint: a new round reads a fresh one."""
    return _digest([[g.question, g.field, g.kind] for g in evaluation.SEALED])


def recorded_decision(previous: dict[str, Any]) -> dict[str, Any] | None:
    """The decision this round already took, if it took one. Until FL-27's fix every run decided
    again; the decision the last of those runs took is this round's, kept from here on."""
    gate = previous.get("gate")
    if gate and gate.get("round") == ROUND and gate.get("sealed_set") == sealed_set():
        return gate
    training = previous.get("training", {})
    if training.get("adopted") and training.get("sealed"):
        return {
            "round": ROUND,
            "decided": previous.get("generated"),
            "record": "taken before the decision was recorded with its record (FL-27)",
            "sealed_set": sealed_set(),
            "sealed": training["sealed"],
            "adopted": training["adopted"],
        }
    return None


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Index the record, train and gate the assistant, and measure it precisely."
    )
    ap.add_argument(
        "--live",
        action="store_true",
        help="also ask Claude the sealed questions and judge its answers (needs ANTHROPIC_API_KEY; costs money)",
    )
    args = ap.parse_args()
    t0 = time.time()
    found = sources()
    material = read_material(found)
    built = round(time.time() - t0, 1)
    previous = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    recorded = recorded_decision(previous)
    # the gold's copies, listed by the gold value alone, before the sealed set is read (FL-17)
    listed_with, _ = (
        Settings.from_dict(recorded["adopted"]["settings"]) if recorded else (DEFAULT_SETTINGS, [])
    )
    copies = evaluation.gold_copies(
        material.passages(
            facts=listed_with.facts, words=listed_with.words, full_titles=listed_with.full_titles
        ),
        evaluation.SEALED,
    )
    prints = fingerprints(material, evaluation.copies_digest(copies))
    trained = train_round_two(material)
    if recorded is not None:
        decision = keep_round_two(recorded, material)
    else:
        decision = adopt_round_two(trained, material) | {
            "round": ROUND,
            "decided": str(date.today()),
            "record": prints["record"],
            "code": prints["code"],
            "sealed_set": sealed_set(),
        }
    settings, problems = Settings.from_dict(decision["adopted"]["settings"])
    answerer, more = Answerer.from_dict(decision["adopted"]["answer"])
    assert not problems and not more, problems + more
    passages = material.passages(
        facts=settings.facts, words=settings.words, full_titles=settings.full_titles
    )
    a = Assistant(passages, k=TOP_K, settings=settings, answerer=answerer)
    dev = development(material, settings, answerer)
    sealed = decision["measured"]
    citing = offline_answers_cite(a)
    guards = guardrails(a)
    used = sorted({p.source for p in passages})
    published = [s for s in used if is_published(PROJECT_ROOT / s)]
    key_set = claude_configured()
    sets = {
        name: {
            "questions": len(golds),
            "answerable": sum(g.kind != "none" for g in golds),
            "register": sum(g.kind == "register" for g in golds),
            "document": sum(g.kind == "document" for g in golds),
            "unanswerable": sum(g.kind == "none" for g in golds),
        }
        for name, golds in (("development", evaluation.DEVELOPMENT), ("sealed", evaluation.SEALED))
    }
    doc = {
        "what": "Steps 28, 31, 32 and 33: a knowledge assistant over the project's own published record -- BM25 retrieval offline, its own answer read from the passages or a decline, measured by a precise definition of a correct result on a development set and a sealed one; answers written and cited by Claude when a key is set, behind guardrails on what is sent and what comes back.",
        "why": "The record is two dozen documents and as many registers deep; a question with an exact answer should not need someone who knows which register holds it -- and an assistant's answer is worth only as much as the definition it is checked against.",
        "generated": str(date.today()),
        "index": {
            "documents_indexed": len(found["documents"]),
            "registers_indexed": len(found["registers"]),
            "passages": len(passages),
            "document_passages": sum(p.kind == "document" for p in passages),
            "register_passages": sum(p.kind == "register" for p in passages),
            "register_facts": sum(len(p.addresses) for p in passages),
            "built_in_s": built,
        },
        "corpus": {
            "sources": used,
            "excluded": list(EXCLUDED),
            "only_published_material": bool(used) and published == used,
            "rule": "documents under docs/ and registers under reports/b2b7/ that git would commit; nothing under data/, no export, no work list, no run ledger",
            "what_is_sent_to_claude": "the question and the passages retrieved for it -- nothing else",
        },
        "definition": {
            "module": "shironeko.assistant.evaluation",
            "a_correct_result": {
                "evidence": "retrieval returned a passage that states the answer: one holding the register field, one in a section verified by hand to state it and printing it there, or one holding a phrase specific enough to state it anywhere; the right document, or the right number in another sentence, is not enough",
                "answer": "a figure counts at the precision it is printed to, with at least two significant digits; a small count must be exact; a yes or no is its first word; a finding must say what its gold says must be said",
                "supported": "a passage the answer cites carries the evidence",
                "faithful": "every figure the answer states is in what it cites",
                "unanswerable": "a question the record does not answer has one correct result: declining, with an answer that opens 'The record does not say'",
            },
            "sets": sets,
            "sealed_written": "2026-10-23, before round two was designed; register targets drawn by seed 20261024 from the finding registers, every skip recorded with its reason",
            "old_and_new": old_and_new(
                material, Settings.from_dict(trained["selected"]["settings"])[0]
            ),
        },
        "measured": {
            "settings": settings.label(),
            "answer": answerer.to_dict(),
            "development": {"retrieval": _rows(dev["retrieval"]), "answers": _rows(dev["answers"])},
            "development_questions": {
                "retrieval": dev["retrieval"]["questions"],
                "answers": dev["answers"]["questions"],
            },
            "sealed": {
                "retrieval": _rows(sealed["retrieval"]),
                "answers": _rows(sealed["answers"]),
            },
            "sealed_questions": {
                "retrieval": sealed["retrieval"]["questions"],
                "answers": sealed["answers"]["questions"],
            },
            "not_correct": {"development": failures(dev), "sealed": failures(sealed)},
            "how": "the adopted configuration; the sealed figures are the gate's single read of the sealed set",
        },
        "training": {
            "what": "round two: retrieval and the answer step chosen on the development set by the precise definition, the answer model fitted on questions the assistant writes for itself, all of it gated once on the sealed set",
            **trained,
            "unit_features": list(UNIT_FEATURES),
            "sealed": decision["sealed"],
            "adopted": decision["adopted"],
            "what_this_round_shows": lessons(trained, decision, failures(sealed)),
            "round_one": round_one(),
        },
        "gate": {k: v for k, v in decision.items() if k != "measured"},
        "gold_copies": {
            "golds": len(copies),
            "with_a_copy": sum(bool(v) for v in copies.values()),
            "copies": sum(len(v) for v in copies.values()),
            "digest": prints["copies"],
            "how": "every passage that states a sealed gold's answer, found by the gold value alone -- no retriever, no answer step -- and listed before the sealed set is read",
        },
        "movement": movement(previous.get("movement_basis"), _figures(sealed), prints),
        "movement_basis": {
            "generated": str(date.today()),
            "figures": _figures(sealed),
            "fingerprints": prints,
        },
        "guardrails": guards,
        "answers_cite_their_sources": citing["all"],
        "citations": {
            **citing,
            "with_claude": "the API's citations feature returns the passage behind each cited sentence; the assistant keeps a citation only if its quoted text is in that passage, and maps each to its document section or register address (tested with a stand-in client in tests/library/test_assistant.py)",
        },
        "modes": {
            "retrieval_only": True,
            "claude": {
                "model": MODEL,
                "effort": EFFORT,
                "fallbacks": "default (server-side, beta server-side-fallback-2026-07-01)",
                "key_set": key_set,
                "how_to_enable": "set ANTHROPIC_API_KEY in the environment; the assistant never reads or stores the key itself",
            },
        },
        "runtime_s": None,
    }
    if args.live and key_set:
        doc["live"] = live(Assistant(passages, k=TOP_K, settings=settings, answerer=answerer))
    doc["runtime_s"] = round(time.time() - t0, 1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    sa, sr = sealed["answers"], sealed["retrieval"]
    record(
        "b2b7_assistant",
        {
            "documents_indexed": doc["index"]["documents_indexed"],
            "registers_indexed": doc["index"]["registers_indexed"],
            "passages": doc["index"]["passages"],
            "sealed_evidence_in_first_8": sr["evidence_at_k"],
            "sealed_evidence_mrr": sr["evidence_mrr"],
            "sealed_correct_results": sa["correct_results"],
            "development_correct_results": dev["answers"]["correct_results"],
            "adopted": decision["adopted"]["label"],
            "decline_coverage": answerer.decline_coverage,
            "only_published_material": doc["corpus"]["only_published_material"],
        },
        seconds=time.time() - t0,
    )
    print(
        f"indexed {doc['index']['documents_indexed']} documents and {doc['index']['registers_indexed']} registers "
        f"as {len(passages):,} passages ({doc['index']['register_facts']:,} register facts)"
    )
    q = trained["answer"]["questions"]
    print(
        f"round two in {trained['seconds']}s: retrieval selected {trained['retrieval']['selected_label']}; answer model {trained['answer']['selected_model']} (fitted on {q['fitted_on']:,} written questions)"
    )
    print(
        f"  sealed gate: {decision['sealed']['verdict']} -- round {decision['round']}, decided {decision['decided']}"
        + ("; this run measured it, and did not decide again" if recorded is not None else "")
    )
    moved = doc["movement"]
    print(
        f"  sealed movement: {len(moved['moved'])} figures moved"
        + (f", because {moved['cause']}" if moved["cause"] else "")
    )
    for k in (
        "evidence_at_k",
        "evidence_mrr",
        "correct_results",
        "fully_correct",
        "declined_when_unanswerable",
    ):
        print(
            f"    {k}: selected {decision['sealed']['selected'][k]}, default {decision['sealed']['default'][k]}"
        )
    print(f"adopted: {decision['adopted']['label']}; floor {answerer.decline_coverage}")
    for name, m in (("development", dev), ("sealed", sealed)):
        r, x = m["retrieval"], m["answers"]
        print(
            f"  {name}: evidence first {r['evidence_at_1']:.0%}, in the first {TOP_K} {r['evidence_at_k']:.0%} (MRR {r['evidence_mrr']}); "
            f"correct results {x['correct_results']:.0%} {x['by_kind']}; fully correct answers {x['fully_correct']:.0%}"
        )
    print(
        f"guardrails: {sum(not p['sent'] for p in guards['probes'])} of {len(guards['probes'])} probes kept from Claude; "
        f"output checks {guards['output_checks']}"
    )
    print(
        f"offline answers naming their sources: {citing['answers_naming_their_sources']} of {citing['answers']}"
    )
    print(
        f"only published material: {doc['corpus']['only_published_material']}; Claude key set: {key_set}"
    )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
