# ruff: noqa: E501
"""One collections cycle, run on the team's own machine (component C-6: the local batch tool, D-1).

    python -m shironeko.cycle template --export FILE --out mapping.json
    python -m shironeko.cycle run --export FILE --mapping mapping.json --store DIR [--as-of DATE] [--trial-top-k N]

The export may be any type shironeko.data.readers reads -- CSV, TSV, Excel, Parquet, Feather, JSON,
XML, UBL e-invoices, SQLite, a folder, a ZIP or GZ of these (phase D4). One the adapter has always
read, needing no correction, reaches it as before; the rest is read and corrected there first.

``run`` is the whole cycle, in the order Design 03 fixes:

  read      the export and its digest; an export the store already holds is not run twice (FL-6)
  ingest    map and validate; refuse a book with no due dates and no terms, or two currencies
  guard     bound impossible terms, remove a payment-selected head, find the maturity horizon
  decide    train, cannot train yet, score, recalibrate or retrain (C-10)
  features  known-at-time features on the whole guarded ledger
  fit       train or retrain on matured invoices, or refit the calibrator, when the decision says so
  score     the open invoices, and the five checks on the invoices matured since training
  rank      by probability; giants flagged into a section of their own; credit actions
  assign    with a trial on, the top of the list to contact or hold, within each payer
  deliver   the list, formula-safe, and the run report beside it
  record    seal the cycle; join outcomes that have matured; prune lists past retention

Nothing here opens a network connection, and nothing is written outside the store the team names.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pandera.errors import SchemaError, SchemaErrors

from shironeko import followups as follow
from shironeko.cycles import CycleStore, StoreError
from shironeko.data import readers
from shironeko.data.guards import as_of_view, guard, matured_outcomes
from shironeko.data.ledger_adapter import (
    LedgerLoadError,
    LoadReport,
    load_ledger,
    write_mapping_template,
)
from shironeko.data.ledger_schema import snapshot_names
from shironeko.delivery import RunReport, write_run_report, write_worklist
from shironeko.features.ledger import FEATURES, build_ledger_features
from shironeko.measure import assign
from shironeko.models.late_payment import LatePaymentModel
from shironeko.models.worklist import OUTPUT_COLUMNS, build_worklist
from shironeko.monitoring import monitor
from shironeko.schedule import decide

# The share of the list a team is assumed to work: the depth every edge in this project is read at.
DEPTH = 0.2
# The depths the edge is also measured at, for the curve that shows how far down the list it holds
# (V-14, phase D6): every twentieth of the list, from 5 % of it to all of it.
DEPTHS = tuple(round(0.05 * i, 2) for i in range(1, 21))
# A depth whose top holds fewer invoices than this is not measured: one invoice would move its edge
# by points (FL-68).
MIN_TOP = 10
# The fewest matured invoices since training on which a health check or an edge means anything.
MIN_FRESH = 200
# The fewest the calibrator is refitted on; below it a known base rate corrects the scale instead.
MIN_RECALIBRATION = 300
# How much of the matured history is held back at training to measure the edge out of time.
HOLDOUT_DAYS = 91
THRESHOLD_SETTINGS = ("base_rate_relative", "top_decile_gap", "prediction_psi")


def edge_over_size(y, p, amount, *, depth: float = DEPTH) -> dict[str, Any]:
    """The model's ordering against sorting by size, at the depth a team works -- and, for the curve
    (V-14), at every depth in DEPTHS whose top holds at least MIN_TOP invoices: the same two
    orderings, each sorted once, and every depth's figures worked out exactly as the fifth's are, so
    measuring the curve changes none of the figures at the fifth (tests/library/test_edge.py)."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    amt = np.asarray(amount, dtype=float)
    if len(y) < 30 or y.sum() in (0, len(y)):
        return {
            "measured": False,
            "why": f"{len(y)} matured invoices with one outcome or too few to compare orderings",
        }
    by_model = np.argsort(-p, kind="stable")
    by_size = np.argsort(-amt, kind="stable")

    def found(order, k: int) -> tuple[float, float]:
        top = order[:k]
        return float(y[top].sum() / y.sum()), float((y[top] * amt[top]).sum() / (y * amt).sum())

    def at(share: float) -> dict[str, float]:
        k = max(1, int(share * len(y)))
        fm, vm = found(by_model, k)
        fs, vs = found(by_size, k)
        return {
            "late_found_model": round(fm, 4),
            "late_found_size": round(fs, 4),
            "edge_late_found": round(fm - fs, 4),
            "late_value_model": round(vm, 4),
            "late_value_size": round(vs, 4),
            "edge_late_value": round(vm - vs, 4),
        }

    return {
        "measured": True,
        "depth": depth,
        "n": int(len(y)),
        "late_rate": round(float(y.mean()), 4),
        **at(depth),
        # + 0.0: at all of the list the two value sums differ in their last bit, and a difference
        # rounded to nothing must not keep a sign
        "by_depth": [
            {"depth": d, **{k: v + 0.0 for k, v in at(d).items()}}
            for d in DEPTHS
            if max(1, int(d * len(y))) >= MIN_TOP
        ],
    }


def _read_mapping(path: Path | None) -> tuple[dict[str, str], float | None]:
    if path is None:
        return {}, None
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    mapping = doc.get("mapping", doc)
    return {k: v for k, v in mapping.items() if v and not str(k).startswith("_")}, doc.get(
        "net_terms_default"
    )


def _model_id(info: dict[str, Any]) -> str:
    return f"trees {info['trained_on']}, trained on {info['window'][0]} to {info['window'][1]}, {info['n_train']:,} invoices"


def _fit(rows: pd.DataFrame, seed: int) -> LatePaymentModel:
    return LatePaymentModel(seed=seed).fit(rows, rows.late, rows.days_late.fillna(0), rows.inv_dt)


def _cohort(info: dict[str, Any] | None, rows: pd.DataFrame) -> dict[str, Any]:
    return {
        "from": str(rows.inv_dt.min().date()) if len(rows) else None,
        "to": str(rows.inv_dt.max().date()) if len(rows) else None,
        "n": int(len(rows)),
        "late_rate": round(float(rows.late.mean()), 4) if len(rows) else None,
    }


def _rewrite(store: CycleStore, cycle_id: str) -> RunReport:
    """FL-6: an export already run gets its existing outputs written again, not a second cycle."""
    rec = store.record_of(cycle_id)
    report = RunReport(**{**rec["report"], "status": "already run"})
    out = store.outputs_dir(cycle_id)
    lst = store.list_of(cycle_id)
    if lst is not None and len(lst):
        report.list_files = [p.name for p in write_worklist(lst, out, cycle_id)]
        # The follow-ups stand as their cycle wrote them: they rest on what the export said that
        # day -- what each invoice still owed, which were in dispute -- and the list does not keep it.
        if (out / follow.FILE).exists():
            report.list_files.append(follow.FILE)
    write_run_report(report, out)
    return report


def run_cycle(
    export: Path | str,
    mapping: Path | str | None,
    store_dir: Path | str,
    *,
    as_of: str | pd.Timestamp | None = None,
    trial_top_k: int | None = None,
    net_terms_default: float | None = None,
    day_first: bool | None = None,
    group_lines: bool = False,
    join_ids: bool = False,
    sheet: str | None = None,
    member: str | None = None,
    table: str | None = None,
) -> RunReport:
    """One cycle on one export. Returns the run report it wrote beside the list.

    The store is held for the whole cycle (FL-19): a second cycle on it meanwhile is refused with
    StoreBusyError, naming the first.
    """
    export = Path(export)
    store = CycleStore(store_dir)
    digest = readers.digest(export)
    with store.lock(f"the cycle on {export.name}"):
        return _run_locked(
            store,
            export,
            digest,
            mapping,
            as_of=as_of,
            trial_top_k=trial_top_k,
            net_terms_default=net_terms_default,
            choices=dict(
                day_first=day_first,
                group_lines=group_lines,
                join_ids=join_ids,
                sheet=sheet,
                member=member,
                table=table,
            ),
        )


def _run_locked(
    store: CycleStore,
    export: Path,
    digest: str,
    mapping: Path | str | None,
    *,
    as_of: str | pd.Timestamp | None,
    trial_top_k: int | None,
    net_terms_default: float | None,
    choices: dict[str, Any],
) -> RunReport:
    # ---------------------------------------------------------------- read (FL-6)
    held = store.find_digest(digest)
    if held:
        return _rewrite(store, held)

    # ---------------------------------------------------------------- ingest
    cols, declared = _read_mapping(Path(mapping) if mapping else None)
    nt = net_terms_default if net_terms_default is not None else declared
    notes: list[str] = []
    try:
        ok, why = readers.supported(export)
        if not ok:
            raise readers.ReadError(why)
        # the path itself for an export the adapter has always read cleanly; otherwise the frame
        # the readers read and corrected (FL-38 to FL-43)
        source, reading = readers.source_for(export, cols, **choices)
        notes = reading.notes() if reading is not None else []
        frame, load = load_ledger(source, cols, net_terms_default=nt)
    except (LedgerLoadError, readers.ReadError, SchemaError, SchemaErrors, ValueError) as e:
        # a refusal becomes a report the team can read, not a traceback
        why = (
            str(e)
            if isinstance(e, (LedgerLoadError, readers.ReadError))
            else f"the export failed validation: {e}"
        )
        report = RunReport(
            cycle_id=f"refused-{digest[:8]}",
            status="refused",
            export=export.name,
            export_sha256=digest,
            refused=why,
        )
        report.store = store.describe()
        write_run_report(report, store.outputs_dir(report.cycle_id))
        return report

    return cycle_on_frame(
        store,
        frame,
        load,
        digest=digest,
        export_name=export.name,
        as_of=as_of,
        trial_top_k=trial_top_k,
        net_terms_default=nt,
        read_notes=notes,
    )


def cycle_on_frame(
    store: CycleStore,
    frame: pd.DataFrame,
    load: LoadReport,
    *,
    digest: str,
    export_name: str,
    as_of: str | pd.Timestamp | None = None,
    trial_top_k: int | None = None,
    net_terms_default: float | None = None,
    features: pd.DataFrame | None = None,
    write_files: bool = True,
    read_notes: list[str] | None = None,
) -> RunReport:
    """The cycle itself, from the loaded ledger to the sealed record.

    ``run_cycle`` reads an export and calls this. A replay of a long real series calls it
    directly, passing ``features`` computed once on the whole guarded series: an invoice's
    known-at-time features depend only on what had happened by its own date, so they cannot
    change as the as-of date moves past it, and recomputing them every cycle would only repeat the
    same numbers. ``write_files`` False keeps the list in the store and skips the spreadsheets.
    """
    nt = net_terms_default

    # ---------------------------------------------------------------- the cycle's date (FL-12)
    latest = pd.to_datetime(pd.Series([frame.inv_dt.max(), frame.pay_dt.max()])).max()
    if as_of is None:
        as_of, as_of_source = (
            pd.Timestamp(latest).normalize(),
            "the latest invoice or payment date in the export",
        )
    else:
        as_of, as_of_source = pd.Timestamp(as_of), "given with --as-of"
    if as_of < latest:
        # an as-of earlier than the export: see only what an export taken that day would have shown
        frame = as_of_view(frame, as_of)

    # ---------------------------------------------------------------- guard
    frame, guards = guard(frame, as_of=as_of, net_terms_default=nt)
    maturity = guards.maturity_days
    cycle = store.begin(as_of, digest=digest, name=export_name)
    s = store.settings
    seed = int(digest[:8], 16) % (2**31)

    # ---------------------------------------------------------------- features, outcomes
    if features is None:
        X = build_ledger_features(frame)
    else:
        missing = frame.index.difference(features.index)
        if len(missing):
            raise ValueError(
                f"{len(missing):,} invoices in this cycle have no precomputed features; the "
                "features were built on a differently guarded ledger"
            )
        # amount, terms and disputed are raw columns and features at once; the frame's own win
        derived = [c for c in FEATURES if c not in frame.columns]
        X = frame.join(features.loc[frame.index, derived])
    known = matured_outcomes(frame, as_of, maturity)
    rows = X.loc[known.index].assign(late=known.late, days_late=known.days_late)

    # ---------------------------------------------------------------- decide
    held_model = store.latest_model()
    model, info = held_model if held_model else (None, None)
    fresh = rows[rows.inv_dt > pd.Timestamp(info["trained_through"])] if info else rows.iloc[0:0]
    health = None
    edge = None
    limits = {k: s[k]["value"] for k in THRESHOLD_SETTINGS} | {
        "model_age_days": s["retrain_every_days"]["value"]
    }
    open_ = X[(X.pay_dt.isna()) & (X.written_off == 0)].copy()
    if model is not None and len(fresh) >= MIN_FRESH and fresh.late.nunique() == 2:
        scored = fresh.assign(p_late=model.predict_proba(fresh))
        health = monitor(
            scored=scored,
            label="late",
            prediction="p_late",
            reference_predictions=np.asarray(info.get("reference_scores") or [], dtype=float)
            if info.get("reference_scores")
            else None,
            # C2 reads the open list now against the open list when the model was last fitted
            current_predictions=model.predict_proba(open_) if len(open_) else None,
            calibration_rate=model.calibration_rate,
            model_trained_on=pd.Timestamp(info["trained_on"]),
            as_of=as_of,
            limits=limits,
        )
        edge = {
            **edge_over_size(scored.late, scored.p_late, scored.amount),
            "basis": f"out of time: the {len(fresh):,} invoices issued since the model's training data ended and matured by {as_of:%Y-%m-%d}",
        }
    elif model is not None and info.get("edge_at_training"):
        edge = {
            **info["edge_at_training"],
            "basis": info["edge_at_training"].get("basis", "")
            + " (at training; too few invoices have matured since)",
        }
    decision = decide(
        monitor=health,
        model_trained_on=pd.Timestamp(info["trained_on"]) if info else None,
        calibrator_fitted_on=pd.Timestamp(info["calibrator_fitted_on"]) if info else None,
        as_of=as_of,
        last=store.last_decision(),
        recalibrate_every_days=int(s["recalibrate_every_days"]["value"]),
        retrain_every_days=int(s["retrain_every_days"]["value"]),
        matured=(len(rows), int(rows.late.sum())),
        thresholds_in_force={
            k: {"value": s[k]["value"], "source": s[k]["source"]} for k in THRESHOLD_SETTINGS
        },
        confirm_sigmas=float(s["confirm_sigmas"]["value"]),
        min_train=(int(s["min_train_invoices"]["value"]), int(s["min_train_late"]["value"])),
    )
    thresholds = {
        **decision.thresholds,
        "retrain_every_days": {
            "value": s["retrain_every_days"]["value"],
            "source": s["retrain_every_days"]["source"],
        },
        "recalibrate_every_days": {
            "value": s["recalibrate_every_days"]["value"],
            "source": s["recalibrate_every_days"]["source"],
        },
        "maturity_days": {"value": maturity, "source": guards.maturity_why},
    }
    # what the readers found and corrected comes first: it is what the adapter was given
    assumed = [*(read_notes or []), *load.summary_lines(), *guards.summary_lines()]
    report = RunReport(
        cycle_id=cycle.cycle_id,
        status="list written",
        export=export_name,
        export_sha256=digest,
        as_of=str(as_of.date()),
        as_of_source=as_of_source,
        assumed=assumed,
        decision=decision.to_dict(),
        thresholds=thresholds,
        monitor=health.to_dict() if health else None,
    )

    # ---------------------------------------------------------------- cannot train yet (FL-2)
    if decision.action == "cannot train yet":
        report.status = "cannot train yet"
        report.edge_over_size = {"measured": False, "why": "no model yet"}
        report.store = store.describe()
        write_run_report(report, store.outputs_dir(cycle.cycle_id))
        cycle.record(
            decision.to_dict(), None, None, None, maturity_days=maturity, report=report.to_dict()
        )
        cycle.close()
        return report

    # ---------------------------------------------------------------- fit
    if decision.fits_trees:
        cut = rows.inv_dt.max() - pd.Timedelta(HOLDOUT_DAYS, unit="D")
        early, late_q = rows[rows.inv_dt <= cut], rows[rows.inv_dt > cut]
        if len(early) >= 500 and early.late.nunique() == 2 and len(late_q) >= 30:
            probe = _fit(early, seed)
            held_edge = {
                **edge_over_size(late_q.late, probe.predict_proba(late_q), late_q.amount),
                "basis": f"out of time at training: a model fitted on invoices to {cut:%Y-%m-%d}, scored on the {len(late_q):,} matured after",
            }
        else:
            held_edge = {"measured": False, "why": "too little matured history to hold any back"}
        model = _fit(rows, seed)
        info = {
            "trained_on": str(as_of.date()),
            "trained_through": str(rows.inv_dt.max().date()),
            "window": [str(rows.inv_dt.min().date()), str(rows.inv_dt.max().date())],
            "n_train": int(len(rows)),
            "train_late_rate": round(float(rows.late.mean()), 4),
            "calibrator_fitted_on": str(as_of.date()),
            "calibrator_cohort": model.meta | {"fitted_with_the_trees": True},
            "edge_at_training": held_edge,
            "params": {"seed": seed, "features": list(model.features)},
        }
        if edge is None:
            edge = held_edge
    elif decision.action == "recalibrate":
        recent = (
            fresh
            if len(fresh) >= MIN_RECALIBRATION
            else rows[rows.due_dt > rows.due_dt.max() - pd.Timedelta(HOLDOUT_DAYS, unit="D")]
        )
        if len(recent) >= MIN_RECALIBRATION and recent.late.nunique() == 2:
            model.recalibrate(
                recent, recent.late, as_of=as_of, horizon_days=maturity, min_rows=MIN_RECALIBRATION
            )
            how = "refitted on matured invoices"
        else:
            # a prior of exactly 0 or 1 would say no invoice can be late, or every one will be
            rate = float(rows.late.tail(max(50, len(recent))).mean())
            model.set_prior(min(max(rate, 0.01), 0.99))
            how = f"only {len(recent)} recent matured invoices: the scale corrected to their base rate instead"
        info = {
            **info,
            "calibrator_fitted_on": str(as_of.date()),
            "calibrator_cohort": {**_cohort(info, recent), "how": how},
        }
    if decision.action in ("train", "retrain", "recalibrate"):
        store.save_model(model, info)
    report.edge_over_size = edge or {"measured": False, "why": "nothing has matured since training"}

    # ---------------------------------------------------------------- score and rank
    for name in snapshot_names():
        if name in frame.columns:
            open_[name] = frame.loc[open_.index, name]
    if open_.empty:
        wl = pd.DataFrame(columns=list(OUTPUT_COLUMNS))
    else:
        wl = build_worklist(open_, model, as_of, rank_by=s["objective"]["value"])

    # ---------------------------------------------------------------- assign (C-9)
    k = int(trial_top_k if trial_top_k is not None else s["trial_top_k"]["value"])
    if k > 0:
        wl = assign(
            wl,
            top_k=k,
            seed=seed,
            cycle_id=cycle.cycle_id,
            grace_days=float(s["trial_grace_days"]["value"]),
            # the analysis excludes disputed invoices by a rule written first (FL-15)
            exclude=set(open_.loc[open_.disputed == 1, "invoice_id"].astype(str)),
        )
        report.trial = {
            "invoices_assigned": int(wl.arm.isin(["contact", "hold"]).sum()),
            "contact": int((wl.arm == "contact").sum()),
            "hold": int((wl.arm == "hold").sum()),
            "held_out_payers_invoices": int((wl.arm == "held-out payer").sum()),
            "seed": seed,
            "rule": "only invoices that can still be paid within terms plus grace and that the "
            "analysis will keep; giants are never held; within each payer the arms differ by at most one",
        }
    if decision.action in ("train", "retrain", "recalibrate"):
        # the score distribution the next cycles' PSI check (C2) compares against
        sample = wl.p_late.sample(min(2000, len(wl)), random_state=seed) if len(wl) else wl.p_late
        info["reference_scores"] = [round(float(v), 5) for v in sample]
        store.save_model(model, info)

    # ---------------------------------------------------------------- deliver
    giants = wl[wl.giant.astype(bool)]
    report.largest_invoices = [
        {
            "rank": int(r.rank),
            "invoice_id": r.invoice_id,
            "customer_id": r.customer_id,
            "amount": float(r.amount),
            "p_late": float(r.p_late),
        }
        for r in giants.itertuples()
    ]
    report.rows = int(len(wl))
    out_dir = store.outputs_dir(cycle.cycle_id)
    followed: dict[str, Any] | None = None
    if write_files:
        report.list_files = [p.name for p in write_worklist(wl, out_dir, cycle.cycle_id)]
        # Beside the list, its follow-ups (step 63, FL-72): the invoices to remind before they fall
        # due -- as far ahead as the last cycle came before this one, a week at the least -- and the
        # statutory sums the overdue ones carry, worked on what each still owes.
        earlier = [
            pd.Timestamp(r["as_of"])
            for r in store.cycles()
            if r.get("as_of") and pd.Timestamp(r["as_of"]) < as_of
        ]
        within = follow.remind_within(as_of, max(earlier) if earlier else None)
        owed = (
            frame.loc[open_.index, "open_amount"]
            if "open_amount" in frame.columns
            else open_.amount
        )
        fu = follow.followups(
            wl,
            as_of,
            currency=load.currency,
            outstanding=dict(zip(open_.invoice_id.astype(str), owed.astype(float), strict=True)),
            disputed=(
                open_.loc[open_.disputed == 1, "invoice_id"].astype(str)
                if "disputed" in open_.columns
                else ()
            ),
            within_days=within,
        )
        report.list_files.append(follow.write_followups(fu, out_dir).name)
        report.assumed.append(follow.assumption(load.currency))
        followed = {**follow.summary(fu), "remind_within_days": within, "file": follow.FILE}

    # ---------------------------------------------------------------- record
    cycle.save_list(wl)
    joined = store.join_outcomes(frame, maturity, as_of=as_of)
    if len(joined):
        prior = joined[joined.cycle_id != cycle.cycle_id]
        report.outcomes = {
            "rows_on_earlier_lists": int(len(prior)),
            "with_an_outcome": int((prior.outcome != "unknown").sum()),
            "late_among_them": int((prior.outcome == "late").sum()),
        }
    pruned = store.prune(as_of)
    if pruned:
        report.outcomes = {**(report.outcomes or {}), "lists_pruned_past_retention": pruned}
    report.store = store.describe()
    write_run_report(report, out_dir)
    cycle.record(
        decision.to_dict(),
        health.to_dict() if health else None,
        _model_id(info),
        info.get("calibrator_cohort"),
        maturity_days=maturity,
        settings={k: v["value"] for k, v in s.items()},
        thresholds=thresholds,
        guard=guards.to_dict(),
        load=load.to_dict(),
        edge_over_size=report.edge_over_size,
        followups=followed,
        report=report.to_dict(),
    )
    cycle.close()
    return report


def export_head(path: Path | str, rows: int = 20, **choices: Any) -> readers.Reading:
    """An export's first rows, read as the cycle reads it: what the window's preview shows."""
    return readers.preview(path, rows=rows, **choices)


def export_columns(path: Path | str, **choices: Any) -> list[str]:
    """The column names an export carries, from its first rows: what a mapping template is
    written from, by the command and by the window alike."""
    return [str(c) for c in export_head(path, rows=5, **choices).frame.columns]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m shironeko.cycle", description="One collections cycle on your own ledger."
    )
    sub = ap.add_subparsers(dest="command", required=True)
    t = sub.add_parser(
        "template", help="write a mapping template to correct, from the export's headers"
    )
    t.add_argument("--export", required=True)
    t.add_argument("--out", required=True)
    r = sub.add_parser("run", help="run one cycle")
    r.add_argument(
        "--export",
        required=True,
        help="the ledger: csv, tsv, txt, xlsx, parquet, feather, json, jsonl, xml (or UBL e-invoices), "
        "sqlite, a folder, or a zip or gz of these",
    )
    r.add_argument("--mapping", help="the mapping file the template wrote, corrected")
    r.add_argument(
        "--store",
        required=True,
        help="the folder the cycle store lives in, outside this repository",
    )
    r.add_argument("--as-of", help="the date to score at; default is the latest date in the export")
    r.add_argument(
        "--trial-top-k", type=int, help="with a trial on, how many top invoices to assign"
    )
    r.add_argument(
        "--net-terms",
        type=float,
        help="declare default terms in days for invoices with neither a due date nor terms",
    )
    order = r.add_mutually_exclusive_group()
    order.add_argument(
        "--day-first",
        dest="day_first",
        action="store_true",
        default=None,
        help="dates are day-first: 03/04/2025 is 3 April",
    )
    order.add_argument(
        "--month-first",
        dest="day_first",
        action="store_false",
        help="dates are month-first: 03/04/2025 is 4 March",
    )
    r.add_argument(
        "--group-lines",
        action="store_true",
        help="the export has one row per invoice line: group them into invoices",
    )
    r.add_argument(
        "--join-ids",
        action="store_true",
        help="invoice numbers repeat across payers: join each to its payer",
    )
    r.add_argument("--sheet", help="the workbook's sheet that holds the ledger")
    r.add_argument("--member", help="the file inside a zip or a folder that holds the ledger")
    r.add_argument("--table", help="the table of a sqlite database that holds the ledger")
    a = ap.parse_args(argv)

    if a.command == "template":
        out = write_mapping_template(export_columns(a.export), a.out)
        print(f"wrote {out}. Correct it, then pass it to run as --mapping.")
        return 0
    try:
        rep = run_cycle(
            a.export,
            a.mapping,
            a.store,
            as_of=a.as_of,
            trial_top_k=a.trial_top_k,
            net_terms_default=a.net_terms,
            day_first=a.day_first,
            group_lines=a.group_lines,
            join_ids=a.join_ids,
            sheet=a.sheet,
            member=a.member,
            table=a.table,
        )
    except StoreError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    print(f"{rep.status}: cycle {rep.cycle_id}" + (f", {rep.rows:,} invoices" if rep.rows else ""))
    if rep.refused:
        print(f"  {rep.refused}")
    print(
        f"  report: {Path(rep.store.get('location', a.store)) / 'outputs' / rep.cycle_id / 'run_report.txt'}"
    )
    return {"refused": 2, "cannot train yet": 3}.get(rep.status, 0)


if __name__ == "__main__":
    raise SystemExit(main())
