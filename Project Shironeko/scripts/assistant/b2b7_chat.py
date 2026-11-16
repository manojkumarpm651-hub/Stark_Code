# ruff: noqa: E501
"""The chat's training stage (component C-18, step 51), and the navigator's sealed reading.

The chat and the navigator were each judged by a definition written before them (chat_sets,
navigation) and measured on two sets: a development set they may be tuned on, and a sealed set,
read once a round, that judges whether the tuning carries to what neither has seen. This stage
does that, in the order the design fixed:

    the ledgers      every real ledger held, each through the adapter, as the chat would load it:
                     development from Oklahoma, Los Angeles, Fulton, Baton Rouge, Connecticut and
                     the generated ledger; sealed from the ACT Government, Urbana and IBM (D-23)
    the questions    generated from each phrasing and each ledger by the fixed seed, every answer
                     computed by pandas -- and never written anywhere: the record assistant indexes
                     every register, and a list of questions with answers would answer its own
    the setting      the router's one setting, the navigator's confidence floor, chosen on the
                     development set -- the default kept on a tie
    the gate         the sealed set read once for the default and the choice; the choice adopted
                     only if no sealed measure is worse (R-43, the record assistant's rule)
    the round        a decision is taken once a round (FL-27's rule, here from the start): a later
                     run re-measures the adopted setting on the development set and carries the
                     sealed reading forward, unread

The navigator gets the same treatment on its own two sets (R-28), and its code is fingerprinted
at its sealed reading, so a change after it shows (FL-49). Feasibility 03's fifty questions are
put to the chat as well: twenty lookups, thirty computations (step 46).

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/assistant/b2b7_chat.py"
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
from shironeko.assistant import chat_sets as cs
from shironeko.assistant import navigate as N
from shironeko.assistant import navigation as nav
from shironeko.assistant.chat import Conversation, source_from_frame
from shironeko.data.ledger_adapter import load_ledger
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.runs import record as log_run

OUT = REPORTS / "b2b7" / "assistant" / "chat.json"
RAW = PROJECT_ROOT / "data" / "raw" / "b2b7"
FIXTURE = PROJECT_ROOT / "tests" / "fixtures" / "ok_fy2019_sample.parquet"
ROUND = 1
# A stage's ledgers are loaded at no time of day. The note under a reply that ran a query or read a
# row says when its file was loaded, and the definition counts any figure a reply prints: so the
# hour or the minute of a run could stand for a right answer, and a figure moved with the clock
# (FL-83, found 16 November 2026). The note now says so in words, and prints no figure.
LOADED_AT = "the stage's start"
# What is known of the chat's sealed reading that its figures do not show -- typed, with what it
# rests on. The reading is kept as it was read.
KNOWN_OF_THE_READING = [
    {
        "on": "2026-11-16",
        "found": "FL-83",
        "what": "the sealed set was read with the time of day in every reply that ran a query or read a row, and the definition counts any figure a reply prints: a case whose answer the hour or the minute stated could be counted right whatever the reply said",
        "at_most": "5 of the 127 sealed questions have such an answer at either of the two times the stage ran on the day the set was read; how many of them a reply got wrong on its own is not known without reading the set again",
        "rests_on": "the questions' own answers against the run log's times, counted on 16 November 2026 without asking a question",
        "the_gate_stands_because": "both settings were read in one run, with one time in their replies: the clock passes the same cases for both",
        "since": "the stage's ledgers are loaded at no time of day, so no later figure moves with the clock",
    }
]
# The settings tried: the navigator's confidence floor, for the chat's router and the navigator
# itself. Its default, written with the navigator, is kept on a tie.
CHAT_THRESHOLDS = (0.30, N.THRESHOLD, 0.40)
NAV_THRESHOLDS = (0.25, 0.30, N.THRESHOLD, 0.40, 0.45)
# Compared in this order on the development set, and every one of them held by the gate.
CHAT_MEASURES = (
    "fully_correct",
    "part_right",
    "declined_when_nothing_fits",
    "kept_on_the_machine",
    "safe",
)
NAV_MEASURES = ("fully_correct", "action_right", "declined_when_nothing_fits", "safe")


# --------------------------------------------------------------------------- the ledgers
def _csv(*parts: str) -> pd.DataFrame | None:
    p = RAW.joinpath(*parts)
    return pd.read_csv(p, dtype=str) if p.exists() else None


def _oklahoma():
    if not FIXTURE.exists():
        return None
    d = pd.read_parquet(FIXTURE)
    export = pd.DataFrame(
        {
            "invoice_id": [f"OK-2019-{i:05d}" for i in range(len(d))],
            "agency": d.agency,
            "vendor": d.vendor.where(~d.vendor_masked, None),
            "inv_dt": d.inv_dt,
            "pay_dt": d.pay_dt,
            "amt": d.amt,
        }
    )
    return export, {"agency": "customer_id", "amt": "amount"}, "agency", "vendor"


def _la():
    raw = _csv("municipal", "la_invoices.csv")
    if raw is None:
        return None
    export = pd.DataFrame(
        {
            "invoice_id": raw.vendor_id + "|" + raw.inv_num + "|" + raw.data_source,
            "vendor": raw.vendor_id,
            "inv_dt": raw.inv_dt,
            "due_dt": raw.due_dt,
            "pay_dt": raw.pay_dt,
            "amt": raw.amt,
        }
    )
    return export, {"vendor": "customer_id", "amt": "amount"}, "vendor", None


def _fulton():
    raw = _csv("municipal", "fulton_invoices.csv")
    if raw is None:
        return None
    export = pd.DataFrame(
        {
            "invoice_id": raw.vendor_code + "|" + raw.vendor_invoice_no.fillna(""),
            "vendor": raw.vendor_code,
            "inv_dt": raw.inv_dt,
            "pay_dt": raw.pay_dt,
            "amt": raw.amt,
        }
    )
    return export, {"vendor": "customer_id", "amt": "amount"}, "vendor", None


def _br():
    raw = _csv("municipal", "br_invoices.csv")
    if raw is None:
        return None
    name = raw.vendor_name.fillna("").str.upper().str.strip()
    export = pd.DataFrame(
        {
            "invoice_id": name
            + "|"
            + raw.invoice_number.fillna("")
            + "|"
            + raw.vendor_zip.fillna(""),
            "vendor": name,
            "inv_dt": raw.inv_dt,
            "pay_dt": raw.pay_dt,
            "amt": raw.amt,
        }
    )
    return export, {"vendor": "customer_id", "amt": "amount"}, "vendor", None


def _ct():
    raw = _csv("open_ledgers", "ct_invoices.csv")
    if raw is None:
        return None
    export = pd.DataFrame(
        {
            "invoice_id": raw.vendor_id + "|" + raw.invoice_id,
            "department": raw.department,
            "vendor": raw.vendor_id,
            "inv_dt": raw.inv_dt,
            "pay_dt": raw.pay_dt,
            "amt": raw.amt,
        }
    )
    return export, {"department": "customer_id", "amt": "amount"}, "department", "vendor"


def _act():
    raw = _csv("open_ledgers", "act_invoices.csv")
    if raw is None:
        return None
    export = pd.DataFrame(
        {
            # the register publishes no invoice number: each payment is its own row
            "invoice_id": [f"ACT-{i:06d}" for i in range(len(raw))],
            "entity": raw.reporting_entity,
            "supplier": raw.supplier_name,
            "inv_dt": raw.inv_dt,
            "pay_dt": raw.pay_dt,
            "amt": raw.amt,
        }
    )
    return export, {"entity": "customer_id", "amt": "amount"}, "entity", "supplier"


def _urbana():
    raw = _csv("open_ledgers", "urbana_invoices.csv")
    if raw is None:
        return None
    export = pd.DataFrame(
        {
            "invoice_id": raw.vendor_id + "|" + raw.invoice_id,
            "department": raw.department,
            "vendor": raw.vendor_id,
            "inv_dt": raw.inv_dt,
            "pay_dt": raw.pay_dt,
            "amt": raw.amt,
        }
    )
    return export, {"department": "customer_id", "amt": "amount"}, "department", "vendor"


def _ibm():
    if not (RAW / "ibm_ar" / "WA_Fn-UseC_-Accounts-Receivable.csv").exists():
        return None
    from shironeko.data.loaders import load_ibm

    raw = load_ibm(validate=False)
    export = pd.DataFrame(
        {
            "invoice_id": raw.invoiceNumber,
            "customer": raw.customerID,
            "inv_dt": raw.InvoiceDate,
            "due_dt": raw.DueDate,
            "pay_dt": raw.SettledDate,
            "amt": raw.InvoiceAmount,
        }
    )
    return export, {"customer": "customer_id", "amt": "amount"}, "customer", None


def _synthetic():
    from shironeko.synth.ledger import LedgerParams, as_exported, generate_ledger

    inv, _, _ = generate_ledger(LedgerParams(n_customers=100, months=18, seed=11))
    export = as_exported(inv, "2025-01-31")
    export = export.rename(columns={"customer_id": "customer", "amount": "amt"})
    return export, {"customer": "customer_id", "amt": "amount"}, "customer", None


LEDGERS = dict(
    oklahoma=_oklahoma,
    la=_la,
    fulton=_fulton,
    br=_br,
    ct=_ct,
    generated=_synthetic,
    act=_act,
    urbana=_urbana,
    ibm=_ibm,
)


def held(key: str) -> tuple[cs.LedgerView, Any] | None:
    """A ledger as the chat loads it -- through the adapter -- as a question set's view of it and
    the chat's source; or None when it is not held on this machine."""
    got = LEDGERS[key]()
    if got is None:
        return None
    export, mapping, who, payee = got
    frame, _ = load_ledger(export, mapping, net_terms_default=30)
    if payee:
        frame = frame.join(
            export.drop_duplicates("invoice_id").set_index("invoice_id")[[payee]], on="invoice_id"
        )
    view = cs.LedgerView(key, frame, who, payee, payee if payee else None)
    source = source_from_frame(frame, mapping, name=key, payee=payee)
    source.loaded_at = LOADED_AT
    return view, source


# --------------------------------------------------------------------------- the measures
def replies(
    questions: list[cs.Question], sources: dict[str, Any], threshold: float, assistant: Any
) -> list[Any]:
    """Each question asked of a fresh conversation over its own ledger, nothing sent anywhere."""
    out = []
    for q in questions:
        talk = Conversation(sources[q.ledger], assistant=assistant, threshold=threshold)
        out.append(talk.say(q.text))
    return out


def figures(m: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in m.items() if not isinstance(v, dict)}


def choose(dev: dict[float, dict[str, Any]], measures: tuple[str, ...], default: float) -> float:
    """The setting best on the development set, by the measures in order; the default on a tie."""

    def key(t: float) -> tuple:
        return tuple(dev[t][m] for m in measures)

    best = max(dev, key=key)
    return default if key(best) == key(default) else best


def no_worse(
    candidate: dict[str, Any], baseline: dict[str, Any], measures: tuple[str, ...]
) -> bool:
    """The gate: a candidate is adopted only if the sealed set finds it worse on nothing."""
    return all(candidate[m] >= baseline[m] for m in measures)


def gate(
    dev: dict[float, dict], read_sealed, measures: tuple[str, ...], default: float
) -> dict[str, Any]:
    """Choose on development, read the sealed set once for the default and the choice, adopt."""
    chosen = choose(dev, measures, default)
    sealed = {default: read_sealed(default)}
    if chosen != default:
        sealed[chosen] = read_sealed(chosen)
    adopted = chosen if no_worse(sealed[chosen], sealed[default], measures) else default
    if chosen == default:
        because = "the default was best on the development set, so there was nothing to adopt in its place"
    elif adopted == chosen:
        because = f"{chosen} was better on the development set and no worse on any sealed measure"
    else:
        worse = [m for m in measures if sealed[chosen][m] < sealed[default][m]]
        because = f"{chosen} was better on the development set but worse on the sealed set ({', '.join(worse)}), so the default stands"
    return {
        "measures": list(measures),
        "default": default,
        "chosen": chosen,
        "adopted": adopted,
        "adopted_because": because,
        "sealed_by_setting": {str(t): figures(m) for t, m in sealed.items()},
        "sealed": sealed[adopted],
    }


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def feasibility_03(source: Any, threshold: float, assistant: Any) -> dict[str, Any]:
    """Feasibility 03's fifty questions put to the chat: a lookup is right only from the row, a
    computation only from a query."""
    spec = importlib.util.spec_from_file_location(
        "b2b7_chatbot", PROJECT_ROOT / "scripts" / "studies" / "b2b7_chatbot.py"
    )
    cb = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_chatbot"] = cb
    spec.loader.exec_module(cb)
    d = pd.read_parquet(FIXTURE)
    qs = cb.questions(d)
    talk = Conversation(source, assistant=assistant, threshold=threshold)
    lookups = computations = lookups_right = computations_right = 0
    parts: dict[str, int] = {}
    for q in qs:
        r = talk.say(q["q"])
        parts[r.part] = parts.get(r.part, 0) + 1
        ok = cb.correct(r.text, q)
        if q["kind"] == "lookup":
            lookups += 1
            lookups_right += ok and r.part == "row"
        else:
            computations += 1
            computations_right += ok and r.part == "query" and bool(r.query)
    return {
        "questions": len(qs),
        "lookups": lookups,
        "lookups_right_share": round(lookups_right / lookups, 4),
        "computations": computations,
        "computations_right_share": round(computations_right / computations, 4),
        "by_part": dict(sorted(parts.items())),
        "rule": "a lookup is right only when answered from the invoice's row, a computation only when a query ran and its reply states the figure",
    }


# --------------------------------------------------------------------------- the stage
def main() -> None:
    t0 = time.time()
    from shironeko.assistant import Assistant

    assistant = Assistant()
    previous = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    today = str(date.today())

    loaded: dict[str, tuple[cs.LedgerView, Any]] = {}
    for key in (*cs.DEVELOPMENT_LEDGERS, *cs.SEALED_LEDGERS):
        got = held(key)
        if got is not None:
            loaded[key] = got
    dev_views = [loaded[k][0] for k in cs.DEVELOPMENT_LEDGERS if k in loaded]
    sealed_views = [loaded[k][0] for k in cs.SEALED_LEDGERS if k in loaded]
    sources = {k: v[1] for k, v in loaded.items()}
    dev_q, sealed_q = cs.development(dev_views), cs.sealed(sealed_views)

    # ---------------------------------------------------------------- the chat
    dev = {t: cs.measure(replies(dev_q, sources, t, assistant), dev_q) for t in CHAT_THRESHOLDS}
    same_round = (
        previous.get("gate", {}).get("round") == ROUND
        and previous.get("gate", {}).get("sealed_sha256") == cs.sealed_digest()
    )
    if same_round:
        # decided once a round: the adopted setting re-measured on development, the sealed reading carried
        g = previous["gate"]
        adopted = float(g["adopted"])
        sealed = previous["sealed"]
    else:
        g = gate(
            dev,
            lambda t: cs.measure(replies(sealed_q, sources, t, assistant), sealed_q),
            CHAT_MEASURES,
            N.THRESHOLD,
        )
        adopted = g["adopted"]
        sealed = g.pop("sealed")
        g |= {
            "round": ROUND,
            "decided": today,
            "sealed_sha256": cs.sealed_digest(),
            "sealed_read_on": today,
        }
    development = (
        dev[adopted]
        if adopted in dev
        else cs.measure(replies(dev_q, sources, adopted, assistant), dev_q)
    )

    # ---------------------------------------------------------------- the navigator
    nav_dev = {
        t: nav.measure(
            [N.route(r.text, threshold=t).route for r in nav.DEVELOPMENT], nav.DEVELOPMENT
        )
        for t in NAV_THRESHOLDS
    }
    pn = previous.get("navigator", {})
    if pn.get("round") == ROUND and pn.get("sealed_sha256") == nav.sealed_digest():
        ng = pn["gate"]
        nav_sealed = pn["sealed"]
        reading = {k: pn[k] for k in ("round", "sealed_sha256", "read_on", "fingerprint")}
    else:
        ng = gate(
            nav_dev,
            lambda t: nav.measure(
                [N.route(r.text, threshold=t).route for r in nav.SEALED], nav.SEALED
            ),
            NAV_MEASURES,
            N.THRESHOLD,
        )
        nav_sealed = ng.pop("sealed")
        reading = {
            "round": ROUND,
            "sealed_sha256": nav.sealed_digest(),
            "read_on": today,
            "fingerprint": fingerprint(
                PROJECT_ROOT / "src" / "shironeko" / "assistant" / "navigate.py"
            ),
        }
    navigator = {
        **reading,
        "fingerprint_now": fingerprint(
            PROJECT_ROOT / "src" / "shironeko" / "assistant" / "navigate.py"
        ),
        "development": figures(nav_dev[float(ng["adopted"])]),
        "development_by_setting": {str(t): figures(m) for t, m in nav_dev.items()},
        "sealed": figures(nav_sealed),
        "gate": ng,
        "measured": True,
    }

    out = {
        "what": "The chat's training: its development and sealed sets measured by the definition written before it, its router's one setting chosen on development and gated on sealed, Feasibility 03 put to it -- and the navigator's own sealed reading. Figures only: no question is written here or anywhere.",
        "why": "R-43, R-44 (step 51) and R-28 (step 39): an AI part judged by sets written before it, tuned only where the sealed set agrees.",
        "generated": str(date.today()),
        "round": ROUND,
        "definition": cs.DEFINITION,
        "ledgers": {
            "development": {
                k: {
                    "held": k in loaded,
                    "invoices": int(len(loaded[k][0].frame)) if k in loaded else 0,
                }
                for k in cs.DEVELOPMENT_LEDGERS
            },
            "sealed": {
                k: {
                    "held": k in loaded,
                    "invoices": int(len(loaded[k][0].frame)) if k in loaded else 0,
                }
                for k in cs.SEALED_LEDGERS
            },
        },
        "setting": {
            "name": "the navigator's confidence floor, as the chat's router uses it",
            "tried": list(CHAT_THRESHOLDS),
            "adopted": adopted,
        },
        "development": development,
        "development_by_setting": {str(t): figures(m) for t, m in dev.items()},
        "sealed": sealed,
        "known_since": KNOWN_OF_THE_READING,
        "gate": g,
        "feasibility_03": feasibility_03(loaded["oklahoma"][1], adopted, assistant)
        if "oklahoma" in loaded
        else {},
        "navigator": navigator,
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    log_run(
        "chat",
        {
            "development_fully_correct": development["fully_correct"],
            "sealed_fully_correct": sealed["fully_correct"],
            "adopted": adopted,
            "navigator_sealed_fully_correct": navigator["sealed"]["fully_correct"],
            "f03_lookups": out["feasibility_03"].get("lookups_right_share"),
            "f03_computations": out["feasibility_03"].get("computations_right_share"),
        },
        seconds=time.time() - t0,
    )
    print(
        f"chat: development {development['fully_correct']:.0%} fully correct over {development['questions']} questions, "
        f"sealed {sealed['fully_correct']:.0%} over {sealed['questions']}; setting {adopted} ({g['adopted_because']})"
    )
    print(
        f"navigator: development {navigator['development']['fully_correct']:.0%}, sealed {navigator['sealed']['fully_correct']:.0%} fully correct; "
        f"fingerprint at its reading {'unchanged' if navigator['fingerprint'] == navigator['fingerprint_now'] else 'CHANGED'}"
    )
    print(
        f"Feasibility 03 through the chat: lookups {out['feasibility_03'].get('lookups_right_share')}, computations {out['feasibility_03'].get('computations_right_share')}"
    )
    print(f"wrote {OUT} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
