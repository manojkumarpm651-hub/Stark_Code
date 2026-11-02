# ruff: noqa: E501
"""Does the ranking hold on every public ledger held? Phase A11, step 53.

The ranking's headline -- it beats sorting by size -- was measured on Oklahoma. Six more real,
invoice-level public ledgers are held: Los Angeles, Fulton County and Baton Rouge (Feasibility 02)
and Connecticut, the ACT Government and Urbana (phase A10). This runs on each of them exactly what a
reader's own evaluation runs (scripts/solution/b2b7_evaluate_ledger.py): the adapter, the guards
(impossible terms, a payment-selected head, maturity), a leakage check on that ledger's own data,
the known-at-time features, a time-ordered split, the calibrated model -- and the comparison that
answers the question, the model against sorting by amount, against payer history and against
random, at a fifth of the list. Oklahoma's own file runs alongside as the reference.

Every ledger is framed the way the worked example frames Oklahoma: the counterparty paid is the
'customer', and with no agreed terms published, a 30-day term is declared and recorded. Los Angeles
also publishes real due dates in two of its three systems, so it runs a second time on those alone
-- the one public ledger with terms somebody agreed.

Beyond the reader's tool, each difference from sorting by size carries a 95 % bootstrap interval
over the test invoices, so 'beats' means the interval excludes zero. So does the comparison a
sceptical reader asks for next: the model's probability against the payer's own history of
lateness alone, the ordering the tool's verdict was rewritten to name when it wins.

Before any of that, each ledger is asked whether its two dates differ at all. The first run found
Connecticut refused for 'too little on one side of the split' -- a symptom, not a cause: its
published invoice date is its payment date. The publisher's own API was asked the question of every
FY2025 line, and none of 881,646 carries an invoice date different from its payment date
(SOURCE_CHECKS), so this is the publication, not the extract. The few extracted invoices whose two
dates differ are invoices paid in several lines on different days, which the extract's grouping
gives two dates (extract_check). Phase A10 passed Connecticut because both columns exist; that its
two dates are one date is a fact about their content, which A10's rules did not read.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_public_ledgers.py"
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from datetime import date
from typing import Any

import numpy as np
import pandas as pd
from shironeko.paths import PROJECT_ROOT, REPORTS
from shironeko.runs import record as log_run

OUT = REPORTS / "b2b7" / "studies" / "public_ledgers.json"
RAW = PROJECT_ROOT / "data" / "raw" / "b2b7"
NET_TERMS = 30.0  # the worked example's declared term, for a ledger that publishes none
DRAWS = 500
SEED = 20261102
# A ledger whose invoice date is its payment date this often publishes no lateness to rank.
SAME_DAY_CEILING = 0.95
# What the publisher's own API said, asked on 2 November 2026 -- recorded, not re-asked, so the
# study needs no network and the claim keeps the question that settled it.
SOURCE_CHECKS = {
    "ct": {
        "checked": "2026-11-02",
        "endpoint": "https://data.ct.gov/resource/ajdm-rvz7.json",
        "where": "invoice_date >= '2024-07-01' AND invoice_date < '2025-07-01'",
        "lines": 881_646,
        "lines_whose_invoice_date_differs_from_the_payment_date": 0,
        "reading": "the publication's invoice date is its payment date: the extract copied what was published",
    },
}


def _tool():
    spec = importlib.util.spec_from_file_location(
        "b2b7_evaluate_ledger", PROJECT_ROOT / "scripts" / "solution" / "b2b7_evaluate_ledger.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_evaluate_ledger"] = mod
    spec.loader.exec_module(mod)
    return mod


def _csv(*parts: str) -> pd.DataFrame | None:
    p = RAW.joinpath(*parts)
    return pd.read_csv(p, dtype=str) if p.exists() else None


MAPPING = {
    "invoice_id": "invoice_id",
    "customer_id": "customer_id",
    "inv_dt": "inv_dt",
    "pay_dt": "pay_dt",
    "amount": "amount",
}


def _frame(ids, who, raw: pd.DataFrame, *, due: bool = False) -> pd.DataFrame:
    out = pd.DataFrame(
        {
            "invoice_id": ids,
            "customer_id": who,
            "inv_dt": raw.inv_dt,
            "pay_dt": raw.pay_dt,
            "amount": raw.amt,
        }
    )
    if due:
        out["due_dt"] = raw.due_dt
    return out


def ledgers(tool) -> dict[str, dict[str, Any]]:
    """Each ledger as an export the adapter reads, the counterparty paid as the customer."""
    out: dict[str, dict[str, Any]] = {}
    ex, mapping, terms = tool.oklahoma_demo()
    out["oklahoma"] = {
        "export": ex,
        "mapping": mapping,
        "net_terms": terms,
        "name": "Oklahoma, FY2019 (the reference)",
        "terms": "declared: 30 days",
    }
    if (raw := _csv("municipal", "la_invoices.csv")) is not None:
        ids = raw.vendor_id + "|" + raw.inv_num + "|" + raw.data_source
        out["la"] = {
            "export": _frame(ids, raw.vendor_id, raw),
            "mapping": MAPPING,
            "net_terms": NET_TERMS,
            "name": "Los Angeles, all three systems",
            "terms": "declared: 30 days",
        }
        # the two systems whose due dates are real terms (Feasibility 02); LADWP's are receipt + 1 day
        real = raw[raw.data_source.isin(["FMS", "HARBOR-ERP"]) & raw.due_dt.notna()].copy()
        days = (
            pd.to_datetime(real.due_dt, errors="coerce")
            - pd.to_datetime(real.inv_dt, errors="coerce")
        ).dt.days
        real = real[days.between(0, 180)]
        rid = real.vendor_id + "|" + real.inv_num + "|" + real.data_source
        out["la_real_terms"] = {
            "export": _frame(rid, real.vendor_id, real, due=True),
            "mapping": {**MAPPING, "due_dt": "due_dt"},
            "net_terms": None,
            "name": "Los Angeles, its two systems with real due dates",
            "terms": "agreed: the ledger's own due dates",
            # the same ledger run again on the invoices whose terms were agreed: an evaluation,
            # not another ledger, so it is never counted as one
            "same_ledger_as": "la",
        }
    if (raw := _csv("municipal", "fulton_invoices.csv")) is not None:
        out["fulton"] = {
            "export": _frame(
                raw.vendor_code + "|" + raw.vendor_invoice_no.fillna(""), raw.vendor_code, raw
            ),
            "mapping": MAPPING,
            "net_terms": NET_TERMS,
            "name": "Fulton County, Georgia",
            "terms": "declared: 30 days",
        }
    if (raw := _csv("municipal", "br_invoices.csv")) is not None:
        name = raw.vendor_name.fillna("").str.upper().str.strip()
        ids = name + "|" + raw.invoice_number.fillna("") + "|" + raw.vendor_zip.fillna("")
        out["br"] = {
            "export": _frame(ids, name, raw),
            "mapping": MAPPING,
            "net_terms": NET_TERMS,
            "name": "Baton Rouge, Louisiana",
            "terms": "declared: 30 days",
        }
    if (raw := _csv("open_ledgers", "ct_invoices.csv")) is not None:
        # The extract sums lines to invoices, taking the earliest line's invoice date and the
        # latest line's payment date. Where an invoice's two dates differ, it is worth knowing
        # whether that is the publication or the grouping: an invoice paid in several lines on
        # several days gets two dates from lines that each carry one.
        differ = pd.to_datetime(raw.inv_dt) != pd.to_datetime(raw.pay_dt)
        several = pd.to_numeric(raw.lines, errors="coerce") > 1
        out["ct"] = {
            "export": _frame(raw.vendor_id + "|" + raw.invoice_id, raw.vendor_id, raw),
            "mapping": MAPPING,
            "net_terms": NET_TERMS,
            "name": "State of Connecticut",
            "terms": "declared: 30 days",
            "extract_check": {
                "invoices": len(raw),
                "dates_differ": int(differ.sum()),
                "of_which_paid_in_several_lines": int((differ & several).sum()),
                "paid_more_than_30_days_after_the_invoice_date": int(
                    ((pd.to_datetime(raw.pay_dt) - pd.to_datetime(raw.inv_dt)).dt.days > 30).sum()
                ),
            },
        }
    if (raw := _csv("open_ledgers", "act_invoices.csv")) is not None:
        out["act"] = {
            "export": _frame([f"ACT-{i:06d}" for i in range(len(raw))], raw.supplier_name, raw),
            "mapping": MAPPING,
            "net_terms": NET_TERMS,
            "name": "ACT Government, Australia",
            "terms": "declared: 30 days",
        }
    if (raw := _csv("open_ledgers", "urbana_invoices.csv")) is not None:
        out["urbana"] = {
            "export": _frame(raw.vendor_id + "|" + raw.invoice_id, raw.vendor_id, raw),
            "mapping": MAPPING,
            "net_terms": NET_TERMS,
            "name": "City of Urbana, Illinois",
            "terms": "declared: 30 days",
        }
    return out


def interval(
    tool, y: np.ndarray, amt: np.ndarray, model: np.ndarray, size: np.ndarray
) -> dict[str, Any]:
    """The model's lead over sorting by size at a fifth of the list, with a bootstrap interval."""
    rng = np.random.default_rng(SEED)
    found, value = [], []
    n = len(y)
    for _ in range(DRAWS):
        i = rng.integers(0, n, n)
        if y[i].sum() in (0, n):
            continue
        found.append(tool.recall_at(y[i], model[i]) - tool.recall_at(y[i], size[i]))
        value.append(
            tool.capture_at(y[i], model[i], amt[i]) - tool.capture_at(y[i], size[i], amt[i])
        )

    def ci(xs: list[float], point: float) -> dict[str, Any]:
        lo, hi = np.percentile(xs, [2.5, 97.5])
        return {
            "lead": round(point, 4),
            "interval_95": [round(float(lo), 4), round(float(hi), 4)],
            "excludes_zero": bool(lo > 0 or hi < 0),
        }

    return {
        "late_invoices_found": ci(found, tool.recall_at(y, model) - tool.recall_at(y, size)),
        "late_value_reached": ci(
            value, tool.capture_at(y, model, amt) - tool.capture_at(y, size, amt)
        ),
        "draws": len(found),
    }


def evaluate_one(tool, key: str, spec: dict[str, Any]) -> dict[str, Any]:
    t0 = time.time()
    if spec.get("same_ledger_as"):
        out = evaluate_one(tool, key, {k: v for k, v in spec.items() if k != "same_ledger_as"})
        return {**out, "same_ledger_as": spec["same_ledger_as"]}
    try:
        frame, rep = tool.load_ledger(
            spec["export"], spec["mapping"], net_terms_default=spec["net_terms"]
        )
    except tool.LedgerLoadError as e:
        return {"ledger": spec["name"], "evaluated": False, "refused": str(e)}
    # counted, not only shared: a share rounded to two places reads 100.00 % whether or not a
    # handful of invoices differ, and the count says which it is
    paid = frame.pay_dt.notna()
    dated = int(paid.sum())
    same = int((frame.pay_dt[paid] == frame.inv_dt[paid]).sum())
    same_day = round(same / dated, 4) if dated else 0.0
    counted = {"same_day_share": same_day, "same_day_invoices": same, "paid_invoices": dated}
    if same_day >= SAME_DAY_CEILING:
        return {
            "ledger": spec["name"],
            "terms": spec["terms"],
            "rows_loaded": int(rep.rows_out),
            **counted,
            "evaluated": False,
            "refused": (
                f"its invoice date is its payment date on {same:,} of the {dated:,} paid invoices the "
                "adapter keeps: the ledger publishes no lateness to rank"
            ),
            **({"source_check": SOURCE_CHECKS[key]} if key in SOURCE_CHECKS else {}),
            **({"extract_check": spec["extract_check"]} if "extract_check" in spec else {}),
        }
    frame, guards = tool.guard(frame, net_terms_default=spec["net_terms"])
    selection = {k: v for k, v in guards.step("payment_selection").items() if k != "step"}
    leak = tool.leakage_check(frame)
    if leak.get("ran") and not leak["features_unchanged"]:
        return {
            "ledger": spec["name"],
            "evaluated": False,
            "refused": "the leakage check failed on this ledger",
            "leakage": leak,
        }
    X = tool.build_ledger_features(frame)
    tr, te, cut = tool.split_frame(X, None)
    base = {
        "ledger": spec["name"],
        "terms": spec["terms"],
        "rows_loaded": int(rep.rows_out),
        **counted,
        "payment_selection": selection,
        "leakage": leak.get("verdict", leak.get("why")),
        "maturity_days": guards.maturity_days,
        "split_date": cut,
    }
    if len(tr) < 100 or len(te) < 50 or te.late.nunique() < 2:
        return {
            **base,
            "evaluated": False,
            "refused": "too little on one side of the split to evaluate",
        }
    ev = tool.evaluate(tr, te)
    p = ev.pop("p")
    ev.pop("model")
    y, amt = te.late.to_numpy(int), te.amount.to_numpy(float)
    # payer history alone, exactly as the reader's tool orders it
    hist = te.h_late_rate.fillna(float(tr.late.mean())).to_numpy(float)
    cmp_ = ev["comparison_at_20pct_depth"]
    return {
        **base,
        "evaluated": True,
        "n_train": ev["split"]["n_train"],
        "n_test": ev["split"]["n_test"],
        "base_rate_test": ev["base_rate_test"],
        "auc": ev["auc"],
        "ece_calibrated": ev["ece_calibrated"],
        "at_a_fifth": {
            k: cmp_[k]
            for k in (
                "model_expected_late_value",
                "model_probability",
                "amount_largest_first",
                "payer_history_only",
                "random",
            )
        },
        "lead_over_size": {
            "ordering": "model_expected_late_value",
            **interval(tool, y, amt, p * amt, amt),
        },
        "lead_over_size_by_probability": interval(tool, y, amt, p, amt),
        "lead_over_payer_history": {
            "ordering": "model_probability against payer_history_only",
            **interval(tool, y, amt, p, hist),
        },
        "by_payer_history": ev["by_payer_history"],
        "verdict": ev["verdict"],
        "seconds": round(time.time() - t0, 1),
    }


def main() -> None:
    t0 = time.time()
    tool = _tool()
    results = {}
    for key, spec in ledgers(tool).items():
        print(f"{key}: {spec['name']} ...", flush=True)
        results[key] = evaluate_one(tool, key, spec)
        r = results[key]
        if r.get("evaluated"):
            lv, lf = (
                r["lead_over_size"]["late_value_reached"],
                r["lead_over_size"]["late_invoices_found"],
            )
            print(
                f"  {r['n_test']:,} test invoices, base rate {r['base_rate_test']}, AUC {r['auc']}; lead over size at a fifth: late found {lf['lead']:+.3f} {lf['interval_95']}, late value {lv['lead']:+.3f} {lv['interval_95']}  ({r['seconds']}s)",
                flush=True,
            )
        else:
            print(f"  not evaluated: {r.get('refused')}", flush=True)
    done = {k: v for k, v in results.items() if v.get("evaluated")}
    refused = {k: v.get("refused") for k, v in results.items() if not v.get("evaluated")}
    # ledgers, as distinct from evaluations: Los Angeles is run twice and is one ledger
    held = [k for k, v in results.items() if not v.get("same_ledger_as")]
    done_ledgers = [k for k in held if k in done]
    again = [k for k, v in done.items() if v.get("same_ledger_as")]

    def beats(k: str, part: str, field: str = "lead_over_size") -> bool:
        x = done[k][field][part]
        return x["excludes_zero"] and x["lead"] > 0

    history = {
        part: {
            "ledgers": len(done),
            "model_ahead_interval_clear": sum(
                beats(k, part, "lead_over_payer_history") for k in done
            ),
            "history_ahead_interval_clear": sum(
                done[k]["lead_over_payer_history"][part]["excludes_zero"]
                and done[k]["lead_over_payer_history"][part]["lead"] < 0
                for k in done
            ),
        }
        for part in ("late_invoices_found", "late_value_reached")
    }
    counts = {
        part: {
            "ledgers": len(done),
            "model_ahead_interval_clear": sum(beats(k, part) for k in done),
            "size_ahead_interval_clear": sum(
                done[k]["lead_over_size"][part]["excludes_zero"]
                and done[k]["lead_over_size"][part]["lead"] < 0
                for k in done
            ),
        }
        for part in ("late_invoices_found", "late_value_reached")
    }
    doc = {
        "what": "The ranking tested on every real public ledger held, by the same steps a reader's own evaluation runs: Oklahoma as the reference, and Los Angeles, Fulton County, Baton Rouge, Connecticut, the ACT Government and Urbana.",
        "why": "Phase A11: the owner chose on 2 November 2026 to take the no-partner branch and extend the public evidence. A ranking measured on one ledger is a finding about that ledger; held on seven it is a finding about public payment ledgers -- still not about commercial trade credit (F-6 stays open).",
        "generated": str(date.today()),
        "how": {
            "tool": "scripts/solution/b2b7_evaluate_ledger.py, the steps it runs, unchanged",
            "customer": "the counterparty paid, as the worked example frames Oklahoma",
            "terms": f"declared at {NET_TERMS:.0f} days where a ledger publishes none; Los Angeles's two systems with real due dates run apart on those",
            "depth": "a fifth of the list, the share a team is assumed to work",
            "intervals": f"{DRAWS} bootstrap draws over the test invoices; 'ahead' means the 95 % interval excludes zero",
            "dates": f"a ledger whose invoice date is its payment date on {SAME_DAY_CEILING:.0%} or more of invoices publishes no lateness, and is recorded with the share rather than evaluated",
        },
        "ledgers": results,
        "counts": counts,
        "against_payer_history": history,
        "held": len(held),
        "evaluations": len(results),
        "not_evaluated": refused,
        "in_one_line": (
            f"At a fifth of the list the model reaches more late value than sorting by size in {counts['late_value_reached']['model_ahead_interval_clear']} of {len(done)} evaluations "
            f"(sorting by size ahead in {counts['late_value_reached']['size_ahead_interval_clear']}), and finds more late invoices in {counts['late_invoices_found']['model_ahead_interval_clear']} "
            f"(size ahead in {counts['late_invoices_found']['size_ahead_interval_clear']})"
            + (
                ", every interval clear of zero"
                if all(c["model_ahead_interval_clear"] == len(done) for c in counts.values())
                else ""
            )
            + f". The evaluations are {len(done_ledgers)} public ledgers"
            + "".join(
                f" and {results[results[k]['same_ledger_as']]['ledger'].split(',')[0]} again, on its own due dates"
                for k in again
            )
            + " -- every one a public payer, so what holds is a finding about public ledgers, not commercial trade credit."
            + (
                f" {len(held) - len(done_ledgers)} of the {len(held)} ledgers held could not be evaluated: "
                + "; ".join(f"{results[k]['ledger']}, {why}" for k, why in refused.items())
                + "."
                if len(done_ledgers) < len(held)
                else ""
            )
        ),
        "what_this_does_not_answer": "whether contacting an invoice changes when it is paid (S-7), and how a commercial book behaves (F-6): every ledger here is a public body paying its suppliers.",
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
    log_run(
        "public_ledgers",
        {
            k: v
            for part, c in counts.items()
            for k, v in (
                (f"{part}_ahead", c["model_ahead_interval_clear"]),
                (f"{part}_ledgers", c["ledgers"]),
            )
        },
        seconds=time.time() - t0,
    )
    print(doc["in_one_line"])
    print(f"wrote {OUT} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
