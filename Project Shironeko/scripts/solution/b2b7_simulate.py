# ruff: noqa: E501
"""Step 27: run the cycle many times -- a generated series, a replayed real one, and the trial.

A unit test proves a rule; it cannot show what the rules do together over two years of cycles:
whether the scheduler refits and retrains when it should, whether the list keeps its edge over
sorting by size as the base rate moves, and whether the trial could find the effect it is looking
for. This runs the operating cycle (shironeko.cycle) the way a team would, once a month:

  synthetic  the generated ledger, exported month by month, with a base-rate drop planted half-way
             through -- the kind of shift that broke the frozen calibrator in Audit 02 (F-1)
  replay     Oklahoma's five fiscal years, replayed month by month on a fixed tenth of its payees:
             a real book's drift, which nobody planted
  trial      Trial 01's analysis on an effect planted at the size the cost case assumes -- through
             the cycles end to end, and across generated trials for its power

At every cycle the scheduler's decision is checked against Runbook 01's rules, restated here
independently of shironeko.schedule, and against what the cycle then did. The list's edge over
sorting by size is measured each cycle on invoices the model had not seen.

The replay computes the known-at-time features once: an invoice's features depend only on what
had happened by its own date, so they cannot change as the as-of date moves past it. One cycle is
checked against a fresh build to show it.

Writes reports/b2b7/solution/simulation.json and three figures in reports/figures/b2b7/solution/.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution/b2b7_simulate.py"
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import time
import zlib
from datetime import date
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from scipy import stats  # noqa: E402
from shironeko.cycle import cycle_on_frame, run_cycle  # noqa: E402
from shironeko.cycles import CycleStore  # noqa: E402
from shironeko.data.guards import (  # noqa: E402
    as_of_view,
    bound_terms,
    drop_payment_selected_head,
    guard,
)
from shironeko.data.ledger_adapter import load_ledger  # noqa: E402
from shironeko.data.loaders import load_ok_series  # noqa: E402
from shironeko.features.ledger import FEATURES, build_ledger_features  # noqa: E402
from shironeko.measure import Z_A, analyse, estimate, mde_rate  # noqa: E402
from shironeko.paths import FIGURES, REPORTS  # noqa: E402
from shironeko.runs import record  # noqa: E402
from shironeko.synth.ledger import LedgerParams, as_exported, generate_ledger  # noqa: E402

OUT = REPORTS / "b2b7" / "solution" / "simulation.json"
FIG = FIGURES / "b2b7" / "solution"
SEED = 42

# the generated series: two years of monthly cycles after a year of history, with the base rate
# dropping by two fifths of its late invoices half-way through
SYN = {"n_customers": 400, "months": 36, "seed": 7, "start": "2024-01-01"}
SYN_FIRST, SYN_LAST = "2024-12-31", "2026-12-31"
SHIFT_DATE, SHIFT_SHARE = "2025-07-01", 0.40

# the replay: a fixed tenth of Oklahoma's payees, monthly from a year into the series to six
# months before its end, so the last cycles' outcomes have time to arrive
REPLAY_SHARE = 0.10
REPLAY_FIRST, REPLAY_LAST = "2017-06-30", "2020-12-31"
REPLAY_TERMS = 30.0  # Oklahoma publishes no due date: the project's thirty-day convention

# the trial, from Trial 01 (reports/b2b7/plans/trial.json); read from the register where it exists
TRIAL = REPORTS / "b2b7" / "plans" / "trial.json"
REPLICATES = 400

NAMES = {
    "invoice_id": "Document No",
    "customer_id": "Account No",
    "inv_dt": "Invoice Date",
    "due_dt": "Net Due Date",
    "amount": "Gross Amount",
    "pay_dt": "Clearing Date",
    "disputed": "Dispute Flag",
    "written_off": "Written Off",
}

# colours, from the dataviz reference palette: the model is the series that matters, sorting by
# size is context (emphasis form); ink and hairlines are text and chrome tokens
BLUE, GREY = "#2a78d6", "#898781"
INK, INK2, GRID, AXIS = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7"


def r(x: Any, n: int = 4) -> Any:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return None
    return round(float(x), n) if isinstance(x, (int, float, np.floating)) else x


def month_ends(first: str, last: str) -> list[pd.Timestamp]:
    return list(pd.date_range(first, last, freq="ME"))


def log(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------- the runbook, restated
def expected_action(dec: dict[str, Any]) -> str:
    """Runbook 01's responses, restated from its text rather than imported, for checking."""
    i = dec["inputs"]
    if i["model_age_days"] is None:
        n, late = i["matured"]
        need_n, need_late = i["min_train"]
        return "train" if n >= need_n and late >= need_late else "cannot train yet"
    if i["model_age_days"] >= i["retrain_every_days"]:
        return "retrain"

    def confirmed(name: str) -> bool:
        c = dec["checks"].get(name)
        if (
            not c
            or c["value"] is None
            or c["threshold"] is None
            or abs(c["value"]) < c["threshold"]
        ):
            return False
        se = c["sampling_error"]
        return se is None or abs(c["value"]) > i["confirm_sigmas"] * se

    if (
        i["last_action"] == "recalibrate"
        and "top_decile_calibration" in (i["last_because"] or [])
        and confirmed("top_decile_calibration")
    ):
        return "retrain"
    if confirmed("base_rate_vs_calibration") or confirmed("top_decile_calibration"):
        return "recalibrate"
    if (
        i["calibrator_age_days"] is not None
        and i["calibrator_age_days"] >= i["recalibrate_every_days"]
    ):
        return "recalibrate"
    return "score"


def check_cycles(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Each decision against the restated rules, and each next cycle against what this one did."""
    disagree, not_acted = [], []
    for k, rec in enumerate(records):
        dec = rec["decision"]
        want = expected_action(dec)
        if want != dec["action"]:
            disagree.append({"cycle": rec["cycle_id"], "decided": dec["action"], "rules_say": want})
        if k + 1 < len(records):
            nxt = records[k + 1]["decision"]["inputs"]
            gap = (pd.Timestamp(records[k + 1]["as_of"]) - pd.Timestamp(rec["as_of"])).days
            age, cal = dec["inputs"]["model_age_days"], dec["inputs"]["calibrator_age_days"]
            if dec["action"] in ("train", "retrain"):
                ok = nxt["model_age_days"] == gap and nxt["calibrator_age_days"] == gap
            elif dec["action"] == "recalibrate":
                ok = nxt["model_age_days"] == age + gap and nxt["calibrator_age_days"] == gap
            elif dec["action"] == "score":
                ok = nxt["model_age_days"] == age + gap and nxt["calibrator_age_days"] == cal + gap
            else:  # cannot train yet: still no model
                ok = nxt["model_age_days"] is None
            if not ok:
                not_acted.append(
                    {"cycle": rec["cycle_id"], "decided": dec["action"], "next_inputs": nxt}
                )
    return {
        "cycles": len(records),
        "follow_the_rules": not disagree,
        "disagreements": disagree,
        "acted_on": not not_acted,
        "not_acted_on": not_acted,
        "actions": {
            a: sum(x["decision"]["action"] == a for x in records)
            for a in ("train", "cannot train yet", "score", "recalibrate", "retrain")
        },
    }


def cycle_row(rec: dict[str, Any]) -> dict[str, Any]:
    """One cycle, compactly: what it decided on, what it did, and its edge."""
    dec = rec["decision"]
    checks = {
        name: {
            k: r(v) if isinstance(v, float) else v
            for k, v in c.items()
            if k in ("value", "threshold", "sampling_error", "alarm", "acts")
        }
        for name, c in dec.get("checks", {}).items()
        if name in ("base_rate_vs_calibration", "top_decile_calibration", "prediction_psi")
    }
    e = rec.get("edge_over_size") or {}
    return {
        "cycle_id": rec["cycle_id"],
        "as_of": rec["as_of"],
        "action": dec["action"],
        "because": dec.get("because", []),
        "unconfirmed": dec.get("unconfirmed", []),
        "rules_say": expected_action(dec),
        "model_age_days": dec["inputs"]["model_age_days"],
        "calibrator_age_days": dec["inputs"]["calibrator_age_days"],
        "checks": checks,
        "maturity_days": rec.get("maturity_days"),
        "list_rows": rec.get("list_rows", 0),
        "edge_over_size": {
            k: e.get(k)
            for k in (
                "measured",
                "n",
                "late_rate",
                "late_found_model",
                "late_found_size",
                "edge_late_found",
                "late_value_model",
                "late_value_size",
                "edge_late_value",
                "basis",
                "why",
            )
            if k in e
        },
    }


def edge_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    measured = [x["edge_over_size"] for x in rows if x["edge_over_size"].get("measured")]
    out_of_time = [e for e in measured if e.get("basis", "").startswith("out of time:")]
    edges = np.array([e["edge_late_found"] for e in out_of_time], dtype=float)
    return {
        "cycles_measured": len(measured),
        "cycles_measured_out_of_time": len(out_of_time),
        "edge_late_found_mean": r(edges.mean()) if len(edges) else None,
        "edge_late_found_min": r(edges.min()) if len(edges) else None,
        "edge_late_found_max": r(edges.max()) if len(edges) else None,
        "cycles_where_the_model_beat_size": int((edges > 0).sum()),
        "late_value_model_mean": r(np.mean([e["late_value_model"] for e in out_of_time]))
        if out_of_time
        else None,
        "late_value_size_mean": r(np.mean([e["late_value_size"] for e in out_of_time]))
        if out_of_time
        else None,
    }


def realised_on_lists(store: CycleStore, frame: pd.DataFrame, maturity: int) -> dict[str, Any]:
    """The lists as given, against what then happened: late invoices in the top fifth, by rank and by size."""
    joined = store.join_outcomes(frame, maturity)
    known = joined[joined.outcome != "unknown"]
    per = []
    for cid, g in known.groupby("cycle_id"):
        y = (g.outcome == "late").to_numpy(float)
        if len(g) < 50 or y.sum() in (0, len(y)):
            continue
        k = max(1, int(0.2 * len(g)))
        by_rank = y[np.argsort(g["rank"].to_numpy(), kind="stable")[:k]].sum() / y.sum()
        by_size = y[np.argsort(-g.amount.to_numpy(float), kind="stable")[:k]].sum() / y.sum()
        per.append(
            {
                "cycle_id": cid,
                "rows_with_outcome": int(len(g)),
                "late_found_by_rank": r(by_rank),
                "late_found_by_size": r(by_size),
            }
        )
    d = (
        np.array([p["late_found_by_rank"] - p["late_found_by_size"] for p in per])
        if per
        else np.array([])
    )
    return {
        "lists_with_outcomes": len(per),
        "rows_with_outcomes": int(len(known)),
        "edge_on_the_lists_as_given_mean": r(d.mean()) if len(d) else None,
        "note": "every row each list put in front of a collector, joined to its outcome once mature. A list mixes invoices already overdue with ones not yet due, so this is the list as a team meets it, not an out-of-time test of the model",
        "per_cycle": per,
    }


# ---------------------------------------------------------------- the generated series
def plant_shift(inv: pd.DataFrame, rng: np.random.Generator) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Make two fifths of the late invoices issued after the shift date pay on time instead."""
    inv = inv.copy()
    when = pd.Timestamp(SHIFT_DATE)
    before = inv[inv.inv_dt < when].late.mean()
    candidates = (inv.inv_dt >= when) & (inv.late == 1) & (inv.written_off == 0)
    flip = candidates & (rng.random(len(inv)) < SHIFT_SHARE)
    early = pd.to_timedelta(rng.integers(0, 6, int(flip.sum())), unit="D")
    paid = (inv.loc[flip, "due_dt"] - early).where(
        lambda s: s > inv.loc[flip, "inv_dt"], inv.loc[flip, "due_dt"]
    )
    inv.loc[flip, "pay_dt"] = paid
    inv.loc[flip, ["days_late", "late"]] = 0
    after = inv[inv.inv_dt >= when].late.mean()
    return inv, {
        "date": SHIFT_DATE,
        "share_of_late_invoices_made_on_time": SHIFT_SHARE,
        "late_rate_before": r(before),
        "late_rate_after": r(after),
        "relative_change": r((after - before) / before),
        "why": "the base rate moving under a fitted calibrator is the failure Audit 02 (F-1) measured on Oklahoma, where it fell by a fifth inside one quarter",
    }


def synthetic(work: Path) -> dict[str, Any]:
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    inv, _, _ = generate_ledger(
        LedgerParams(
            n_customers=SYN["n_customers"],
            months=SYN["months"],
            seed=SYN["seed"],
            start=SYN["start"],
        )
    )
    inv, shift = plant_shift(inv, rng)
    mapping = work / "mapping.json"
    mapping.write_text(json.dumps({"mapping": {v: k for k, v in NAMES.items()}}), encoding="utf-8")
    store_dir = work / "synthetic_store"
    last_frame = None
    for as_of in month_ends(SYN_FIRST, SYN_LAST):
        f = work / f"export_{as_of:%Y%m%d}.csv"
        as_exported(inv, as_of).rename(columns=NAMES)[list(NAMES.values())].to_csv(f, index=False)
        rep = run_cycle(f, mapping, store_dir)
        e = rep.edge_over_size or {}
        log(
            f"  synthetic {rep.as_of}: {rep.decision['action'] if rep.decision else rep.status:<16} edge {e.get('edge_late_found', '-')}"
        )
        last_export = f
    store = CycleStore(store_dir)
    records = store.cycles()
    rows = [cycle_row(x) for x in records]
    frame, _ = load_ledger(last_export, {v: k for k, v in NAMES.items()})
    last_frame, _ = guard(frame)
    return {
        "what": "the generated ledger, exported at each month end and run through the cycle command's own function",
        "ledger": {**SYN, "invoices": int(len(inv))},
        "shift": shift,
        "cycles": rows,
        "rules": check_cycles(records),
        "edge": edge_summary(rows),
        "realised": realised_on_lists(store, last_frame, int(records[-1]["maturity_days"])),
        "runtime_s": round(time.time() - t0, 1),
    }


# ---------------------------------------------------------------- the replay
def replay(work: Path) -> dict[str, Any]:
    t0 = time.time()
    df = load_ok_series()
    pick = df.vendor.map(lambda v: zlib.crc32(str(v).encode("utf-8")) % 1000 < REPLAY_SHARE * 1000)
    ex = df.loc[pick, ["vendor", "inv_dt", "pay_dt", "amt"]].sort_values(
        ["inv_dt", "vendor"], kind="stable"
    )
    ex = ex.reset_index(drop=True).rename(columns={"vendor": "customer_id", "amt": "amount"})
    ex.insert(0, "invoice_id", [f"OK{i:08d}" for i in range(len(ex))])
    frame, load = load_ledger(ex, None, net_terms_default=REPLAY_TERMS)
    log(
        f"  replay: {len(frame):,} invoices from {frame.customer_id.nunique():,} payees ({REPLAY_SHARE:.0%} of the series')"
    )

    # the features once, on the series guarded the way every cycle will guard it
    bounded, _ = bound_terms(frame, net_terms_default=REPLAY_TERMS)
    headless, selection = drop_payment_selected_head(bounded)
    feats = build_ledger_features(headless)[
        [c for c in FEATURES if c not in ("amount", "terms", "disputed")]
    ]
    log(f"  replay: features built once on {len(feats):,} invoices ({time.time() - t0:.0f}s)")

    # and checked once against a fresh build on a cycle's own view
    probe_day = pd.Timestamp("2019-06-30")
    probe, _ = guard(as_of_view(frame, probe_day), as_of=probe_day, net_terms_default=REPLAY_TERMS)
    fresh = build_ledger_features(probe)[feats.columns]
    same = bool(
        np.allclose(fresh.to_numpy(float), feats.loc[probe.index].to_numpy(float), equal_nan=True)
    )

    store = CycleStore(work / "replay_store")
    for as_of in month_ends(REPLAY_FIRST, REPLAY_LAST):
        view = as_of_view(frame, as_of)
        digest = hashlib.sha256(
            f"oklahoma replay {REPLAY_SHARE} {as_of:%Y-%m-%d}".encode()
        ).hexdigest()
        rep = cycle_on_frame(
            store,
            view,
            load,
            digest=digest,
            export_name=f"Oklahoma FY2017-FY2021, {REPLAY_SHARE:.0%} of payees, as exported on {as_of:%Y-%m-%d}",
            as_of=as_of,
            net_terms_default=REPLAY_TERMS,
            features=feats,
            write_files=False,
        )
        e = rep.edge_over_size or {}
        log(
            f"  replay {rep.as_of}: {rep.decision['action'] if rep.decision else rep.status:<16} edge {e.get('edge_late_found', '-')}"
        )
    records = store.cycles()
    rows = [cycle_row(x) for x in records]
    final, _ = guard(frame, net_terms_default=REPLAY_TERMS)
    return {
        "what": "Oklahoma's five fiscal years replayed month by month: each cycle sees the series as an export taken that day would have shown it",
        "source": {
            "series": "Oklahoma accounts payable, FY2017 to FY2021 (load_ok_series)",
            "payees_sampled": REPLAY_SHARE,
            "how_sampled": "a fixed tenth of payee keys by checksum, so every run replays the same book",
            "invoices": int(len(frame)),
            "payees": int(frame.customer_id.nunique()),
            "terms": f"none published: the project's {REPLAY_TERMS:g}-day convention, declared",
            "payment_selected_head": selection,
        },
        "features_computed_once_match_a_fresh_build": same,
        "cycles": rows,
        "rules": check_cycles(records),
        "edge": edge_summary(rows),
        "realised": realised_on_lists(store, final, int(records[-1]["maturity_days"])),
        "runtime_s": round(time.time() - t0, 1),
    }


# ---------------------------------------------------------------- the trial
def trial_assumptions() -> dict[str, Any]:
    try:
        t = json.loads(TRIAL.read_text(encoding="utf-8"))
        central = next(
            s for s in t["would_it_settle_a4s_question"]["scenarios"] if s["scenario"] == "central"
        )
        pessimistic = next(
            s
            for s in t["would_it_settle_a4s_question"]["scenarios"]
            if s["scenario"] == "pessimistic"
        )
        return {
            "control_rate": float(t["assumptions"]["control_rate"]),
            "per_arm_per_cycle": int(t["assumptions"]["invoices_per_arm_per_cycle"]),
            "cycles": int(t["protocol"]["duration"]["minimum_cycles"]),
            "assumed_effect": float(central["implied_rate_effect_pts"]),
            "pessimistic_effect": float(pessimistic["implied_rate_effect_pts"]),
            "pessimistic_cycles": int(pessimistic["cycles_needed"]),
            "source": "reports/b2b7/plans/trial.json",
        }
    except (OSError, KeyError, StopIteration, ValueError):
        return {
            "control_rate": 0.494,
            "per_arm_per_cycle": 158,
            "cycles": 3,
            "assumed_effect": 0.1235,
            "pessimistic_effect": 0.0494,
            "pessimistic_cycles": 11,
            "source": "Trial 01's figures, pinned",
        }


def _rows(effect: float, a: dict[str, Any], cycles: int, rng: np.random.Generator) -> pd.DataFrame:
    """One trial's analysable rows: payers with their own late shares, arms balanced within payer."""
    n = cycles * 2 * a["per_arm_per_cycle"]
    payers = max(60, n // 4)
    payer = rng.integers(0, payers, n)
    base = rng.uniform(a["control_rate"] - 0.2, a["control_rate"] + 0.2, payers)[payer]
    order = pd.Series(rng.random(n)).groupby(payer).rank(method="first").to_numpy()
    flip = rng.integers(0, 2, payers)[payer]
    arm = np.where((order + flip) % 2 == 0, "contact", "hold")
    late = rng.random(n) < (base - effect * (arm == "contact")).clip(0, 1)
    return pd.DataFrame(
        {"customer_id": payer.astype(str), "arm": arm, "days_late": np.where(late, 20.0, 0.0)}
    )


def analytic_power(p0: float, effect: float, n: float) -> float:
    if effect <= 0:
        return 0.05
    p1 = p0 - effect
    return float(stats.norm.cdf(effect * np.sqrt(n) / np.sqrt(p0 * (1 - p0) + p1 * (1 - p1)) - Z_A))


def trial_power(a: dict[str, Any]) -> dict[str, Any]:
    rng = np.random.default_rng(SEED)
    n = a["cycles"] * a["per_arm_per_cycle"]
    mde = mde_rate(a["control_rate"], n)
    grid = sorted(
        {0.0, 0.03, 0.05, round(mde, 4), a["pessimistic_effect"], a["assumed_effect"], 0.15}
    )
    curve = []
    for eff in grid:
        res = [estimate(_rows(eff, a, a["cycles"], rng)) for _ in range(REPLICATES)]
        est = np.array([x["effect_pts"] for x in res])
        cover = np.mean([x["ci95"][0] <= eff <= x["ci95"][1] for x in res])
        curve.append(
            {
                "planted_effect": r(eff),
                "detected": r(np.mean([x["significant"] for x in res])),
                "analytic_power": r(analytic_power(a["control_rate"], eff, n)),
                "mean_estimate": r(est.mean()),
                "ci_coverage": r(cover),
            }
        )
    pess = [
        estimate(_rows(a["pessimistic_effect"], a, a["pessimistic_cycles"], rng))["significant"]
        for _ in range(REPLICATES)
    ]
    at = next(c for c in curve if c["planted_effect"] == r(a["assumed_effect"]))
    return {
        "replicates": REPLICATES,
        "cycles": a["cycles"],
        "per_arm": n,
        "mde_at_these_cycles": r(mde),
        "curve": curve,
        "at_the_assumed_effect": at,
        "false_positive_rate": next(c["detected"] for c in curve if c["planted_effect"] == 0.0),
        "pessimistic_at_its_own_cycles": {
            "cycles": a["pessimistic_cycles"],
            "detected": r(np.mean(pess)),
        },
    }


def trial_end_to_end(work: Path, a: dict[str, Any]) -> dict[str, Any]:
    """Three trial cycles through the tool, the effect planted in the future of the contact arm."""
    t0 = time.time()
    rng = np.random.default_rng(SEED + 1)
    inv, _, _ = generate_ledger(LedgerParams(n_customers=700, months=24, seed=21))
    mapping = work / "trial_mapping.json"
    mapping.write_text(json.dumps({"mapping": {v: k for k, v in NAMES.items()}}), encoding="utf-8")
    store_dir = work / "trial_store"
    top_k = int(np.ceil(2 * a["per_arm_per_cycle"] / 0.9))
    days = month_ends("2024-12-31", "2025-12-31")
    trial_days = set(days[1:4])
    planted = []
    last_export = None
    for as_of in days:
        f = work / f"trial_export_{as_of:%Y%m%d}.csv"
        as_exported(inv, as_of).rename(columns=NAMES)[list(NAMES.values())].to_csv(f, index=False)
        rep = run_cycle(f, mapping, store_dir, trial_top_k=top_k if as_of in trial_days else 0)
        last_export = f
        if as_of not in trial_days:
            continue
        lst = CycleStore(store_dir).list_of(rep.cycle_id).set_index("invoice_id")
        arm = lst.arm.reindex(inv.invoice_id).fillna("").to_numpy()
        trial = np.isin(arm, ["contact", "hold"])
        late_future = ((inv.pay_dt > inv.due_dt) | (inv.written_off == 1)).to_numpy()
        share = float(late_future[trial].mean())
        can = (
            (arm == "contact")
            & late_future
            & (inv.due_dt > as_of + pd.Timedelta(1, unit="D")).to_numpy()
        )
        # flip enough of the late contact invoices that can still be paid on time to lower the
        # contact arm's late share by the assumed effect, in expectation
        q = min(1.0, a["assumed_effect"] * int((arm == "contact").sum()) / max(int(can.sum()), 1))
        flip = can & (rng.random(len(inv)) < q)
        when = (inv.due_dt - pd.to_timedelta(rng.integers(0, 6, len(inv)), unit="D")).clip(
            lower=as_of + pd.Timedelta(1, unit="D")
        )
        inv.loc[flip, "pay_dt"] = when[flip]
        inv.loc[flip, "written_off"] = 0
        planted.append(
            {
                "cycle_id": rep.cycle_id,
                "assigned": int(trial.sum()),
                "late_share_in_the_trial": r(share),
                "flip_probability": r(q),
                "contact_invoices_made_on_time": int(flip.sum()),
            }
        )
        log(
            f"  trial {rep.as_of}: {int(trial.sum())} assigned, {int(flip.sum())} contact invoices made on time"
        )
    store = CycleStore(store_dir)
    frame, _ = load_ledger(last_export, {v: k for k, v in NAMES.items()})
    frame, _ = guard(frame)
    res = analyse(store, frame, grace_days=0, min_cycles=a["cycles"])
    prim = res.get("primary", {})
    recovered = bool(
        res.get("reported")
        and prim.get("significant")
        and prim["ci95"][0] <= a["assumed_effect"] <= prim["ci95"][1]
    )
    return {
        "what": "three cycles with the trial on, through the cycle command's own function; after each, the planted effect is written into the future of the contact arm, and later cycles let the outcomes mature",
        "top_k_per_cycle": top_k,
        "planted": planted,
        "analysis": res,
        "recovered": recovered,
        "runtime_s": round(time.time() - t0, 1),
    }


# ---------------------------------------------------------------- figures
def _style(ax) -> None:
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)
        ax.spines[s].set_linewidth(0.8)
    ax.tick_params(colors=INK2, labelsize=8.5, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8, linestyle="-")
    ax.set_axisbelow(True)


def figure_edge(syn: dict[str, Any], rep: dict[str, Any], path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), sharey=True)
    for ax, sim, title in (
        (axes[0], syn, "Generated series, base rate dropped half-way"),
        (axes[1], rep, "Oklahoma replay, a tenth of payees"),
    ):
        _style(ax)
        rows = [x for x in sim["cycles"] if x["edge_over_size"].get("measured")]
        t = pd.to_datetime([x["as_of"] for x in rows])
        m = [x["edge_over_size"]["late_found_model"] for x in rows]
        s = [x["edge_over_size"]["late_found_size"] for x in rows]
        ax.plot(t, s, color=GREY, lw=2, solid_capstyle="round", label="sorting by size")
        ax.plot(
            t,
            m,
            color=BLUE,
            lw=2,
            solid_capstyle="round",
            marker="o",
            ms=4.5,
            mec="white",
            mew=1.5,
            label="the model's list",
        )
        if t.size:
            ax.annotate(
                f"{m[-1]:.0%}",
                (t[-1], m[-1]),
                xytext=(6, 0),
                textcoords="offset points",
                color=INK,
                fontsize=8.5,
                va="center",
            )
            ax.annotate(
                f"{s[-1]:.0%}",
                (t[-1], s[-1]),
                xytext=(6, 0),
                textcoords="offset points",
                color=INK2,
                fontsize=8.5,
                va="center",
            )
        acts = {
            "train": ("^", "trained"),
            "retrain": ("^", "trained"),
            "recalibrate": ("o", "calibrator refitted"),
        }
        for x in sim["cycles"]:
            if x["action"] in acts:
                mk, _ = acts[x["action"]]
                ax.plot(
                    pd.Timestamp(x["as_of"]),
                    0.03,
                    marker=mk,
                    ms=7,
                    color=INK2,
                    mfc=INK2 if mk == "^" else "white",
                    mew=1.4,
                    clip_on=False,
                    ls="none",
                )
        if sim is syn:
            sd = pd.Timestamp(SHIFT_DATE)
            ax.axvline(sd, color=AXIS, lw=0.8)
            ax.text(
                sd,
                0.97,
                " base rate drops",
                color=INK2,
                fontsize=8,
                va="top",
                transform=ax.get_xaxis_transform(),
            )
        ax.set_title(title, loc="left", fontsize=10, color=INK)
        ax.set_ylim(0, 1)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    axes[0].set_ylabel("late invoices found in the top fifth", color=INK2, fontsize=9)
    handles = [
        plt.Line2D(
            [], [], color=BLUE, lw=2, marker="o", ms=4.5, mec="white", label="the model's list"
        ),
        plt.Line2D([], [], color=GREY, lw=2, label="sorting by size"),
        plt.Line2D([], [], color=INK2, marker="^", ls="none", ms=7, label="trees trained"),
        plt.Line2D(
            [],
            [],
            color=INK2,
            marker="o",
            mfc="white",
            ls="none",
            ms=7,
            mew=1.4,
            label="calibrator refitted",
        ),
    ]
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=4,
        frameon=False,
        fontsize=9,
        bbox_to_anchor=(0.5, 1.01),
    )
    fig.suptitle(
        "The list's edge over sorting by size, cycle by cycle, on invoices the model had not seen",
        x=0.01,
        ha="left",
        y=1.07,
        fontsize=11.5,
        color=INK,
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def figure_checks(syn: dict[str, Any], path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.8))
    for ax, name, title in (
        (
            axes[0],
            "base_rate_vs_calibration",
            "C1: base rate against the calibrated rate (relative)",
        ),
        (axes[1], "top_decile_calibration", "C3: top decile, predicted minus observed"),
    ):
        _style(ax)
        rows = [
            x
            for x in syn["cycles"]
            if name in x["checks"] and x["checks"][name]["value"] is not None
        ]
        if not rows:
            continue
        t = pd.to_datetime([x["as_of"] for x in rows])
        v = np.array([x["checks"][name]["value"] for x in rows])
        se = np.array([x["checks"][name]["sampling_error"] or 0 for x in rows])
        th = rows[-1]["checks"][name]["threshold"]
        ax.fill_between(t, v - 2 * se, v + 2 * se, color=BLUE, alpha=0.10, lw=0)
        ax.plot(t, v, color=BLUE, lw=2)
        for x, tt, vv in zip(rows, t, v, strict=True):
            c = x["checks"][name]
            ax.plot(
                tt,
                vv,
                marker="o",
                ms=6,
                color=BLUE,
                mfc=BLUE if c["acts"] else "white",
                mew=1.6,
                ls="none",
            )
        for sgn in (1, -1):
            ax.axhline(sgn * th, color=AXIS, lw=0.8)
        ax.text(t[0], th, f" threshold {th:g}", color=INK2, fontsize=8, va="bottom")
        ax.axhline(0, color=GRID, lw=0.8)
        ax.set_title(title, loc="left", fontsize=10, color=INK)
    handles = [
        plt.Line2D([], [], color=BLUE, lw=2, label="the check's reading"),
        plt.Rectangle(
            (0, 0), 1, 1, color=BLUE, alpha=0.10, label="two sampling errors either side"
        ),
        plt.Line2D([], [], color=BLUE, marker="o", ls="none", ms=6, label="beyond both: acted on"),
        plt.Line2D(
            [],
            [],
            color=BLUE,
            marker="o",
            mfc="white",
            ls="none",
            ms=6,
            mew=1.6,
            label="inside them: reported only",
        ),
    ]
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=4,
        frameon=False,
        fontsize=9,
        bbox_to_anchor=(0.5, 1.02),
    )
    fig.suptitle(
        "The two checks that may act, on the generated series: an alarm acts only beyond twice its own sampling error",
        x=0.01,
        ha="left",
        y=1.08,
        fontsize=11.5,
        color=INK,
    )
    fig.tight_layout()
    fig.savefig(path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def figure_trial(power: dict[str, Any], a: dict[str, Any], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    _style(ax)
    c = power["curve"]
    x = [p["planted_effect"] for p in c]
    ax.plot(x, [p["analytic_power"] for p in c], color=GREY, lw=2, label="Trial 01's power formula")
    ax.plot(
        x,
        [p["detected"] for p in c],
        color=BLUE,
        lw=2,
        marker="o",
        ms=6,
        mec="white",
        mew=1.5,
        label="share of generated trials that found it",
    )
    ax.axhline(0.8, color=AXIS, lw=0.8)
    ax.text(x[0], 0.8, " stated power 0.8", color=INK2, fontsize=8, va="bottom")
    for eff, lab in (
        (power["mde_at_these_cycles"], "smallest effect\nthree cycles detect"),
        (a["assumed_effect"], "the effect the\ncost case assumes"),
        (a["pessimistic_effect"], "the pessimistic\ncase"),
    ):
        ax.axvline(eff, color=GRID, lw=0.8)
        ax.text(eff, 0.06, f" {lab}", color=INK2, fontsize=8, va="bottom")
    ax.set_xlabel(
        "effect planted: fall in the share paid late, contact against hold", color=INK2, fontsize=9
    )
    ax.set_ylabel("detected at p < 0.05", color=INK2, fontsize=9)
    ax.set_ylim(0, 1.02)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    ax.set_title(
        f"Trial 01 at {a['cycles']} cycles of {a['per_arm_per_cycle']} invoices per arm: {power['replicates']} generated trials per effect",
        loc="left",
        fontsize=10.5,
        color=INK,
    )
    fig.tight_layout()
    fig.savefig(path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    t0 = time.time()
    work = Path(tempfile.mkdtemp(prefix="shironeko_sim_"))
    try:
        log("generated series")
        syn = synthetic(work)
        log("trial, end to end")
        a = trial_assumptions()
        e2e = trial_end_to_end(work, a)
        log("trial power")
        power = trial_power(a)
        log("Oklahoma replay")
        rep = replay(work)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    at = power["at_the_assumed_effect"]
    recovers = bool(e2e["recovered"] and at["detected"] >= 0.8)
    follow = all(x["rules"]["follow_the_rules"] and x["rules"]["acted_on"] for x in (syn, rep))
    paths = {
        "edge": FIG / "simulation1_edge.png",
        "checks": FIG / "simulation2_checks.png",
        "trial": FIG / "simulation3_trial.png",
    }
    figure_edge(syn, rep, paths["edge"])
    figure_checks(syn, paths["checks"])
    figure_trial(power, a, paths["trial"])
    doc = {
        "what": "Step 27: the operating cycle run many times -- a generated series with a planted base-rate drop, Oklahoma's real series replayed month by month, and Trial 01's analysis on a planted effect.",
        "why": "A unit test proves a rule; it cannot show what the rules do together over two years of cycles.",
        "generated": str(date.today()),
        "synthetic": syn,
        "replay": rep,
        "decisions_follow_the_rules": follow,
        "trial": {
            "assumptions": a,
            "power": power,
            "end_to_end": e2e,
            "recovers_the_planted_effect": recovers,
            "reading": (
                f"planted at the {a['assumed_effect']:.1%} the cost case assumes, the effect was found in "
                f"{at['detected']:.0%} of {power['replicates']} generated trials (Trial 01 promised {0.8:.0%}), "
                f"and through the cycles end to end the analysis estimated "
                f"{e2e['analysis'].get('primary', {}).get('effect_pts', float('nan')):.1%}"
                f" with an interval {'that covers' if e2e['recovered'] else 'that misses'} it"
            ),
        },
        "figures": {
            k: str(v.relative_to(REPORTS.parent)).replace("\\", "/") for k, v in paths.items()
        },
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
    record(
        "b2b7_simulate",
        {
            "synthetic_cycles": len(syn["cycles"]),
            "replay_cycles": len(rep["cycles"]),
            "decisions_follow_the_rules": follow,
            "synthetic_edge_mean": syn["edge"]["edge_late_found_mean"],
            "replay_edge_mean": rep["edge"]["edge_late_found_mean"],
            "trial_detected_at_assumed_effect": at["detected"],
            "trial_recovered_end_to_end": e2e["recovered"],
        },
        seconds=time.time() - t0,
    )
    log(
        f"\nsynthetic: {len(syn['cycles'])} cycles, actions {syn['rules']['actions']}, rules followed {syn['rules']['follow_the_rules']}, acted on {syn['rules']['acted_on']}"
    )
    log(
        f"  edge (late found, model minus size): mean {syn['edge']['edge_late_found_mean']}, min {syn['edge']['edge_late_found_min']}"
    )
    log(
        f"replay: {len(rep['cycles'])} cycles, actions {rep['rules']['actions']}, rules followed {rep['rules']['follow_the_rules']}, acted on {rep['rules']['acted_on']}"
    )
    log(
        f"  edge: mean {rep['edge']['edge_late_found_mean']}, min {rep['edge']['edge_late_found_min']}; features reused match a fresh build: {rep['features_computed_once_match_a_fresh_build']}"
    )
    log(f"trial: {doc['trial']['reading']}")
    log(f"wrote {OUT} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
