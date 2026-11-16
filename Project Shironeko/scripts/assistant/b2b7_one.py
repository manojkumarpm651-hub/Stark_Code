# ruff: noqa: E501
"""The one assistant, fitted, measured and gated (phase E13, steps 66 and 67).

    1  the ledgers and the two cycles the cases are asked of, each loaded once
    2  the intent model fitted on every development case -- the parts' own development sets and the
       predictor's development phrasings -- and nothing else, its regularisation chosen by
       cross-validation with each phrasing's cases on one side of every fold (FL-73)
    3  the development cases answered twice: by the assistant, its skill chosen by the model, and
       by the parts, their skill chosen by the chat's rules in their fixed order -- the same skills
       behind each, so only the choosing differs
    4  the fresh sealed set read the same two ways -- once a round (ROUND, as the chat's stage keeps
       its own): a later run in the same round carries that reading rather than reading the set
       again, with the code's fingerprint at the reading beside its fingerprint now, and what has
       changed since typed beside them (SINCE_READING)
    5  the gate, kind by kind: the assistant takes a kind where it equals or beats the parts on the
       sealed cases, and the rules keep the rest (D-36)
    6  the assistant as adopted -- the model choosing, the rules keeping what the gate left them --
       measured on the development cases; its own figure on the sealed set would flatter it, since
       the gate chose it there, so none is given

The model is fitted once a round and kept: one of its signals reads the record, which grows with
every document, so fitting it again on every run would make every run a new model -- and a new
reading of the sealed set. A new round, declared by raising ROUND, fits and reads again, and the
round it replaces is kept in the register beside it, as it was read (previous_rounds).

Writes the model's register and reports/b2b7/assistant/one.json. No question is written to either.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/assistant/b2b7_one.py"
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Any

from shironeko.assistant import chat as C
from shironeko.assistant import chat_sets as CS
from shironeko.assistant import one_sets as OS
from shironeko.assistant import text as T
from shironeko.assistant.intent import Intent, counts
from shironeko.assistant.one import Assistant, Cycle, OneIndex, OneReply
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.runs import record as log_run

OUT = REPORTS / "b2b7" / "assistant" / "one.json"
INTENT_OUT = REPORTS / "b2b7" / "assistant" / "intent.json"
ROUND = 2
# Why each round was read, and with what the model of each was fitted: typed, with the owner's word
# for every round after the first.
ROUNDS = {
    1: {
        "on": "2026-11-10",
        "fitted_with": "its cases as the stage then asked them: eighteen of them, the chat's questions about the record, without their ledger (FL-82)",
    },
    2: {
        "on": "2026-11-16",
        "in_the_owners_words": "Do all the above",
        "of": "what was left on 15 November, put to the owner as a list: its second item was fitting the model again on the corrected cases, which needs the sealed set read a second time",
        "what_changed": "the model's fit and nothing else: every development case asked in the context of what it is (FL-82)",
        "fitted_with": "every development case asked in the context of what it is",
    },
}
# What has changed in the assistant's code since THIS round's sealed reading, and why the reading
# stands -- typed here, beside the fingerprints that show that something did. Empty: nothing has.
SINCE_READING: list[dict[str, str]] = []
# What changed after each earlier round's reading, kept with that round's record.
SINCE_EARLIER_READINGS = {
    1: [
        {
            "on": "2026-11-10",
            "what": "the hand-over corrected (FL-78): a skill the gate left to the rules is kept only against the skills the rules can choose, so why an invoice is ranked and its follow-ups stay the model's",
            "the_reading_stands_because": "the sealed set was read with nothing handed over -- the model alone, and the rules alone -- and neither reads the hand-over; a test holds that with nothing kept the hand-over changes no choice",
        },
        {
            "on": "2026-11-15",
            "what": "the stage asks every development case in the context of what it is (FL-82): the chat's record-kind questions had been asked without their ledger, so the model as fitted never saw a question about the record arrive with invoices loaded, and its development figures were higher than they should have been; and the hand-over keeps to the rules, when a ledger is loaded, the skills the sealed set does not measure there",
            "the_reading_stands_because": "no sealed case is of that kind -- the sealed set asks about the record with no ledger loaded, and was read so -- and the model is kept as it was read: it is not fitted again within the round",
        },
    ],
}
# What is known of a round's reading that its figures do not show -- typed, with what it rests
# on. A reading is kept as it was read: what it would be without a fault found later is worked out
# from its own counts and written beside it (without_them), never in its place.
KNOWN_OF_READINGS: dict[int, list[dict[str, Any]]] = {
    1: [
        {
            "on": "2026-11-16",
            "found": "FL-83",
            "what": "the time of day passed no case of this reading",
            "rests_on": "one sealed case has for its answer a figure the minute this round's ledgers were loaded states; its kind's count is the same in round two, read at another hour, for the assistant and for the parts",
            "passed_by_the_clock": 0,
        },
    ],
    2: [
        {
            "on": "2026-11-16",
            "found": "FL-83",
            "what": "one case of this reading was counted right by the time of day, for the assistant and for the parts alike: a reply that ran a query ends with a note of when its file was loaded, the definition counts any figure a reply prints, and the hour this round's ledgers were loaded is one sealed ledger's count of payers",
            "rests_on": "the kind's own counts in both rounds -- none of its three cases right in round one, one in round two, the query skill chosen for all three both times, and the query tool answering as it did (its one change between them, a faster search, is held to the same answers by a test) -- with the run's time in the run log and the ledger's own count; the sealed question was not asked again to see its answer, which would be a third reading",
            "kind": "ledger:distinct_payers",
            "passed_by_the_clock": 1,
            "also_checked": "four more sealed cases have answers that hour or minute states; their kinds' counts are what they were in round one",
        },
        {
            "on": "2026-11-16",
            "found": "the two rounds side by side",
            "what": "one more of the twelve questions about the record is answered in full than in round one, by the assistant and by the parts alike: the record they answer from has grown since 10 November, and every reading of a set about the record moves with it",
            "rests_on": "the record skill was chosen for the same ten of the twelve in both rounds by both, and the model chooses a skill, not an answer; which question it is was not looked at",
            "passed_by_the_clock": 0,
        },
        {
            "on": "2026-11-16",
            "found": "FL-84",
            "what": "after this reading the order a ledger's names are searched in was made the same in every run; it was read with the order its run happened to give",
            "rests_on": "the order decides an answer only when a question holds two of a ledger's names of one length; no sealed kind's count is known to rest on it",
            "passed_by_the_clock": 0,
        },
    ],
}
BASELINE = "the parts as the window ran them: the chat's rules in their fixed order, at the navigator's default floor"
CODE = [
    PROJECT_ROOT / "src" / "shironeko" / "assistant" / f
    for f in ("one.py", "intent.py", "text.py", "one_sets.py")
]


def _chat_stage():
    spec = importlib.util.spec_from_file_location(
        "b2b7_chat", PROJECT_ROOT / "scripts" / "assistant" / "b2b7_chat.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_chat"] = mod
    spec.loader.exec_module(mod)
    return mod


def _cycle(chat, key: str, as_of: str, root: Path) -> Cycle:
    """A cycle run on one ledger as of a day, in a store of its own: the predictor's output to ask of."""
    from shironeko.cycle import cycle_on_frame
    from shironeko.cycles import CycleStore
    from shironeko.data.ledger_adapter import load_ledger
    from shironeko.followups import FILE, read_followups

    export, mapping, _, _ = chat.LEDGERS[key]()
    frame, load = load_ledger(export, mapping, net_terms_default=30)
    store = CycleStore(root / key)
    rep = cycle_on_frame(
        store,
        frame,
        load,
        digest=hashlib.sha256(key.encode()).hexdigest(),
        export_name=key,
        as_of=as_of,
    )
    return Cycle(
        rep.cycle_id,
        store.list_of(rep.cycle_id),
        read_followups(store.root / "outputs" / rep.cycle_id / FILE),
    )


def fingerprint(intent: Intent) -> str:
    """The assistant as it would answer: its code, its model and its sealed set."""
    h = hashlib.sha256()
    for p in CODE:
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    h.update(json.dumps(intent.to_dict(), sort_keys=True).encode())
    h.update(OS.sealed_digest().encode())
    return h.hexdigest()


class Asker:
    """Every case asked of a fresh conversation over its own ledger and cycle, nothing sent anywhere."""

    def __init__(self, sources: dict[str, Any], cycles: dict[str, Cycle]) -> None:
        self.sources, self.cycles = sources, cycles
        self.failed: list[str] = []

    def context(self, case: OS.Case) -> tuple[Any, Cycle | None]:
        """A case's ledger and cycle, by what the case is: a question generated from a ledger is
        asked with it loaded; a request for the window and a question about the record, with none.
        Not by the name of its kind -- the chat has a kind called 'record' too, asked with a ledger,
        and until 15 November 2026 this read it as the record assistant's and asked it with none
        (FL-82)."""
        if not isinstance(case.gold, (CS.Question, OS.PredictorGold)):
            return None, None
        return self.sources.get(case.ledger), self.cycles.get(case.ledger)

    def assistant(self, case: OS.Case, **kw: Any) -> Assistant:
        source, cycle = self.context(case)
        return Assistant(source, cycle=cycle, **kw)

    def answer(self, cases: list[OS.Case], **kw: Any) -> list[Any]:
        """Every case's reply. A turn that fails is a wrong answer, counted -- not a stage that
        stops half-way through a set it may read only once."""
        out = []
        for c in cases:
            try:
                out.append(self.assistant(c, **kw).ask(c.text))
            except Exception as e:  # noqa: BLE001
                self.failed.append(f"{c.kind}: {type(e).__name__}")
                out.append(OneReply(f"failed: {type(e).__name__}", "error"))
        return out


def without(m: dict[str, Any], cases: int) -> dict[str, Any]:
    """A measure's share fully correct with some of the cases it counted right taken out."""
    n = m["with_an_answer"]
    right = round(m["fully_correct"] * n) - cases
    return {"correct": right, "of": n, "fully_correct": round(right / n, 4)}


def known_of(reading: dict[str, Any]) -> list[dict[str, Any]]:
    """What is known of a reading since it was read, each note with the reading's figures as they
    would be without the cases it names -- for the assistant and for the parts."""
    notes = []
    for k in KNOWN_OF_READINGS.get(reading.get("round"), []):
        k = dict(k)
        if k.get("passed_by_the_clock"):
            k["without_them"] = {
                who: without(reading[who], k["passed_by_the_clock"])
                for who in ("assistant", "parts")
            }
        notes.append(k)
    return notes


def figures(m: dict[str, Any]) -> dict[str, Any]:
    """A measure's own figures, without its tables by kind and by skill."""
    return {k: v for k, v in m.items() if not isinstance(v, dict)}


def earlier(prior: dict[str, Any], today: str) -> list[dict[str, Any]]:
    """Every earlier round's reading, kept as it was recorded: when a new round is read, the one
    in force until then joins them -- its figures, its gate, its model's fit, and why it gave way."""
    rounds = list(prior.get("previous_rounds", []))
    ps = prior.get("sealed", {})
    if ps.get("round") in (None, ROUND) or any(r.get("round") == ps["round"] for r in rounds):
        return rounds
    rounds.append(
        {
            "round": ps["round"],
            "read_on": ps.get("read_on"),
            "fingerprint": ps.get("fingerprint"),
            "sealed_sha256": ps.get("sealed_sha256"),
            "cases": ps.get("cases"),
            "assistant": ps.get("assistant"),
            "parts": ps.get("parts"),
            "gate": {
                k: prior.get("gate", {}).get(k)
                for k in ("by_kind", "to_the_assistant", "rules_keep", "rules_keep_with_a_ledger")
            },
            "intent": {
                **{
                    k: prior.get("intent", {}).get(k)
                    for k in (
                        "C",
                        "cv_balanced_accuracy",
                        "cases",
                        "groups",
                        "words",
                        "fitted_on_day",
                    )
                },
                "fitted_with": ROUNDS.get(ps["round"], {}).get("fitted_with"),
            },
            "development": {
                k: figures(prior.get("development", {}).get(k, {}))
                for k in ("assistant", "parts", "adopted")
            },
            "since_its_reading": SINCE_EARLIER_READINGS.get(ps["round"], []),
            "gave_way_on": today,
            "to_round": ROUND,
            "because": ROUNDS.get(ROUND, {}),
        }
    )
    return rounds


def gate(sealed: dict[str, Any]) -> dict[str, Any]:
    """Kind by kind, on the same sealed cases: the assistant takes a kind where its share correct
    equals or beats the parts', and the rules keep the rest -- by the skill each kind needs (D-36)."""
    a_k, p_k = sealed["assistant"]["by_kind"], sealed["parts"]["by_kind"]
    by_kind = {}
    for kind in sorted(a_k):
        a, p = a_k[kind]["share_correct"], p_k.get(kind, {}).get("share_correct", 0.0)
        by_kind[kind] = {
            "cases": a_k[kind]["cases"],
            "assistant": a,
            "parts": p,
            "to": "assistant" if a >= p else "rules",
        }
    skill_of = sealed.get("skill_of_kind", {})
    keep = {
        skill_of.get(k.split(":", 1)[-1], skill_of.get(k, ""))
        for k, v in by_kind.items()
        if v["to"] == "rules"
    }
    # A kind the sealed set does not measure is not handed over: the skills the rules can choose
    # that no sealed case asks for with a ledger loaded stay the rules' there (FL-82).
    unmeasured = set(C.PARTS) - {"screened"} - OS.sealed_skills_with_a_ledger()
    return {
        "by_kind": by_kind,
        "rules_keep": sorted(keep - {""}),
        "rules_keep_with_a_ledger": sorted(unmeasured),
    }


def main() -> None:
    t0 = time.time()
    today = str(date.today())
    chat = _chat_stage()
    keys = [*OS.DEVELOPMENT_LEDGERS, *OS.SEALED_LEDGERS]
    held = {k: chat.held(k) for k in keys}
    views = {k: v[0] for k, v in held.items() if v is not None}
    sources = {k: v[1] for k, v in held.items() if v is not None}
    with tempfile.TemporaryDirectory(prefix="shironeko_one_") as tmp:
        cycles = {
            OS.DEVELOPMENT_CYCLE_LEDGER: _cycle(
                chat, OS.DEVELOPMENT_CYCLE_LEDGER, OS.DEVELOPMENT_CYCLE_AS_OF, Path(tmp)
            ),
            OS.SEALED_CYCLE_LEDGER: _cycle(
                chat, OS.SEALED_CYCLE_LEDGER, OS.SEALED_CYCLE_AS_OF, Path(tmp)
            ),
        }
    t_load = time.time() - t0
    dev_cycle, sealed_cycle = cycles[OS.DEVELOPMENT_CYCLE_LEDGER], cycles[OS.SEALED_CYCLE_LEDGER]
    asker = Asker(sources, cycles)
    OneIndex.shared()
    prior = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    previous_rounds = earlier(prior, today)

    # ------------------------------------------------------------ 2. fit, on development alone
    dev = OS.development_cases(
        [views[k] for k in OS.DEVELOPMENT_LEDGERS if k in views],
        dev_cycle.listed,
        dev_cycle.follow,
        dev_cycle.id,
    )
    fit_on = [c for c in dev if c.skill != "screened"]
    try:
        held_model = json.loads(INTENT_OUT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        held_model = {}
    intent = (
        Intent.load(INTENT_OUT, allowed=set(OS.SKILLS))
        if held_model.get("round") == ROUND
        else None
    )
    fitted_on = held_model.get("generated") if intent is not None else today
    if intent is None:
        rows = [
            (asker.assistant(c, router="rules").signals(c.text), T.content_words(c.text))
            for c in fit_on
        ]
        intent = Intent.fit(rows, [c.skill for c in fit_on], [c.group for c in fit_on])
        INTENT_OUT.write_text(
            json.dumps({"generated": today, "round": ROUND, **intent.to_dict()}, indent=1),
            encoding="utf-8",
        )
    t_fit = time.time() - t0 - t_load

    # ------------------------------------------------------------ 3. development, both ways
    development = {
        "assistant": OS.measure(asker.answer(dev, intent=intent, rules_keep=set()), dev),
        "parts": OS.measure(asker.answer(dev, router="rules"), dev),
    }

    # ------------------------------------------------------------ 4. the sealed set, once a round
    ps = prior.get("sealed", {})
    if ps.get("round") == ROUND and ps.get("sealed_sha256") == OS.sealed_digest():
        sealed = {
            k: ps[k]
            for k in (
                "round",
                "read_on",
                "fingerprint",
                "sealed_sha256",
                "cases",
                "assistant",
                "parts",
                "skill_of_kind",
            )
        }
    else:
        cases = OS.sealed_cases(
            [views[k] for k in OS.SEALED_LEDGERS if k in views],
            sealed_cycle.listed,
            sealed_cycle.follow,
            sealed_cycle.id,
        )
        sealed = {
            "round": ROUND,
            "read_on": today,
            "fingerprint": fingerprint(intent),
            "sealed_sha256": OS.sealed_digest(),
            "cases": len(cases),
            "assistant": OS.measure(asker.answer(cases, intent=intent, rules_keep=set()), cases),
            "parts": OS.measure(asker.answer(cases, router="rules"), cases),
            "skill_of_kind": {**{c.kind: c.skill for c in cases}, "request": "navigator"},
        }
    sealed["read_because"] = ROUNDS.get(ROUND, {})
    sealed["fingerprint_now"] = fingerprint(intent)
    changed = sealed["fingerprint_now"] != sealed["fingerprint"]
    sealed["changed_since_reading"] = changed
    sealed["since_reading"] = SINCE_READING if changed else []
    sealed["baseline"] = BASELINE
    sealed["known_since"] = known_of(sealed)
    for r in previous_rounds:
        r["known_since"] = known_of(r)

    # ------------------------------------------------------------ 5. the gate, kind by kind
    gated = gate(sealed)
    by_kind, rules_keep = gated["by_kind"], gated["rules_keep"]
    keep_loaded = gated["rules_keep_with_a_ledger"]

    # ------------------------------------------------------------ 6. as adopted, on development
    development["adopted"] = OS.measure(
        asker.answer(
            dev, intent=intent, rules_keep=set(rules_keep), rules_keep_loaded=set(keep_loaded)
        ),
        dev,
    )

    seconds = round(time.time() - t0, 1)
    parts_seconds = {}
    for name, path in (("chat", "chat.json"), ("record assistant", "assistant.json")):
        try:
            parts_seconds[name] = json.loads(
                (REPORTS / "b2b7" / "assistant" / path).read_text(encoding="utf-8")
            )["runtime_s"]
        except (OSError, ValueError, KeyError):
            parts_seconds[name] = None
    out = {
        "what": "The one assistant (C-20): its intent model fitted on development cases alone, measured beside the parts on the development cases and on the fresh sealed set read once a round, the gate that hands each kind to whichever chose better, and the assistant as adopted measured on development.",
        "why": "Phase D7 (D-33 to D-36): one entry point in place of four, kept only where it does at least as well.",
        "generated": today,
        "intent": {
            "register": "the model's own register, beside this one",
            "round": ROUND,
            "fitted_on_day": fitted_on,
            "C": intent.C,
            "cv_balanced_accuracy": intent.cv,
            "cases": intent.cases,
            "groups": intent.groups,
            "words": len(intent.words),
            "skills": intent.skills,
            "cases_by_skill": counts([c.skill for c in fit_on]),
            "fitted_on": "development cases only",
            "fitted_with": ROUNDS.get(ROUND, {}).get("fitted_with", ""),
        },
        "development": {
            "cases": len(dev),
            "asked": "every case in the context of what it is, since 15 November 2026 (FL-82)",
            **development,
        },
        "sealed": sealed,
        "previous_rounds": previous_rounds,
        "gate": {
            "rule": "a kind goes to the assistant where its sealed share correct equals or beats the parts' on the same cases; the rules keep the rest, by the skill each kind needs -- against the skills the rules can choose",
            "by_kind": by_kind,
            "to_the_assistant": sorted(k for k, v in by_kind.items() if v["to"] == "assistant"),
            "rules_keep": rules_keep,
            "rules_keep_with_a_ledger": keep_loaded,
            "with_a_ledger_because": "a kind the sealed set does not measure is not handed over: no sealed case asks about the record, or for a place in the window, with a ledger loaded",
            "adopted_on_the_sealed_set": "not given: the gate chose the hand-over on the sealed cases, so its figure there would flatter it; the two it was chosen from are the round's reading",
        },
        "cycles": {"development": dev_cycle.id, "sealed": sealed_cycle.id},
        "turns_that_failed": {"count": len(asker.failed), "kinds": sorted(set(asker.failed))},
        "seconds": {"load": round(t_load, 1), "fit": round(t_fit, 1), "all": seconds},
        "parts_seconds": parts_seconds,
        "faster_than_the_parts": all(v is not None for v in parts_seconds.values())
        and seconds < sum(parts_seconds.values()),
        "runtime_s": seconds,
    }
    OUT.write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    log_run(
        "one",
        {"sealed_round": sealed["round"], "to_the_assistant": len(out["gate"]["to_the_assistant"])},
        seconds=seconds,
    )
    sa, sp, d = sealed["assistant"], sealed["parts"], development
    print(
        f"intent: round {ROUND}, C={intent.C}, grouped CV balanced accuracy {intent.cv[str(intent.C)]}, {intent.cases} cases, {len(intent.words)} words"
    )
    print(
        f"development: assistant {d['assistant']['fully_correct']} fully correct, parts {d['parts']['fully_correct']}, as adopted {d['adopted']['fully_correct']}"
    )
    print(
        f"sealed (round {sealed['round']}, read {sealed['read_on']}; code since: {'CHANGED' if changed else 'unchanged'}): assistant {sa['fully_correct']} fully correct, skill {sa['skill_right']}, safe {sa['safe']}; parts {sp['fully_correct']}, skill {sp['skill_right']}"
    )
    print(
        f"gate: {len(out['gate']['to_the_assistant'])} of {len(by_kind)} kinds to the assistant; rules keep {rules_keep}, and with a ledger loaded {keep_loaded}"
    )
    for k in sealed["known_since"]:
        if "without_them" in k:
            w = k["without_them"]
            print(
                f"known since ({k['found']}): {k['passed_by_the_clock']} case counted right by the clock; without it the assistant {w['assistant']['fully_correct']} ({w['assistant']['correct']} of {w['assistant']['of']}), the parts {w['parts']['fully_correct']} ({w['parts']['correct']} of {w['parts']['of']})"
            )
    for r in previous_rounds:
        print(
            f"round {r['round']}, read {r['read_on']}, kept beside it: assistant {r['assistant']['fully_correct']} fully correct, parts {r['parts']['fully_correct']}; rules kept {r['gate']['rules_keep']}"
        )
    print(f"wrote {OUT} in {seconds:.0f}s (the parts' stages: {parts_seconds})")


if __name__ == "__main__":
    main()
