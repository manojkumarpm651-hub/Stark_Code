# ruff: noqa: E501
"""Evaluate the work list on a ledger this project has never seen.

One entry point, so a supplier can answer the only question that matters to them -- does this
beat sorting by size on *my* book -- without a data-sharing agreement, without reading the
pipeline, and without sending anybody their data. Nothing here reaches the network.

What it runs, in order:

  1. the adapter, which maps their columns onto the canonical ledger and reports what it had to
     assume (shironeko.data.ledger_adapter)
  2. a leakage check on their own data, not on this project's fixtures: perturb the latest
     settlement and assert the earlier invoices' features are byte-for-byte unchanged
  3. the known-at-time feature build, a time-ordered split, and the calibrated model
  4. the comparison that answers the question: the model against sorting by amount, against
     payer history alone, and against random, at the depth a collections team actually works
  5. known-payer against unseen-payer performance, reported separately, because a payer with no
     history gets a prior rather than a prediction and averaging the two hides it

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution/b2b7_evaluate_ledger.py" \\
        --file ar_export.csv --template mapping.json      # write a mapping to correct
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/solution/b2b7_evaluate_ledger.py" \\
        --file ar_export.csv --mapping mapping.json --out my_result.json

``--demo`` runs the whole thing on Oklahoma's public payment file, so the output can be read
before anybody trusts it on their own ledger.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from shironeko.data.ledger_adapter import (  # noqa: E402
    LedgerLoadError,
    load_ledger,
    write_mapping_template,
)
from shironeko.data.ledger_schema import WRITE_OFF_HORIZON_DAYS  # noqa: E402
from shironeko.features.ledger import FEATURES, build_ledger_features  # noqa: E402
from shironeko.models.late_payment import LatePaymentModel  # noqa: E402
from shironeko.models.worklist import MIN_HISTORY, build_worklist  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

SEED = 42
DEPTH = 0.2  # the share of the list a team is assumed to work, matching A4's capacity_share

# A robustness check, not a defect list. Read the history before trusting the name.
#
# On 15 October these eight were called transfer-unsafe: features "growing with the calendar"
# that put the test period outside the training range so that a tree clamped. The evidence was
# the full set scoring 0.485 against 0.749 without them on Oklahoma's FY2019 file. Step 15
# re-tested it on 18 October (transfer.json) and withdrew the explanation:
#
#   * removing the four accumulating features -- the ones that can actually leave the training
#     range -- changed nothing (0.482). Removing the three cyclic ones, which cannot, recovered
#     the whole gap (0.754). The mechanism given was backwards.
#   * the FY2019 file is selected on payment date, so the invoices issued before its first
#     payment are present only because they were paid late, every one from 2017 Q3 to 2018 Q1.
#     The calendar features learned that position in the file means lateness. Remove that head
#     and hold the test set fixed, and the published set scores 0.746 and beats the subset.
#   * and the cleanest refutation came free: with the head removed, 44.1 % of test rows sit
#     outside the training range on rel_age_days -- fourteen times the 3.1 % blamed on 15 October
#     -- and the published model scores 0.756. Extrapolation was never the problem.
#
# So the defect was in the evaluation data, not in the features, and the fix is
# drop_payment_selected_head below. The subset is kept because a large gap between it and the
# full set is a useful symptom: on a clean ledger the two score alike, and a gap that size means
# the file is selected in a way the loader has not caught. FEATURES was never changed, which is
# the one decision from 15 October that survives the re-test.
TRANSFER_UNSAFE = (
    "rel_age_days",
    "open_n",
    "open_amt",
    "h_n",
    "t_n",
    "month",
    "due_dow",
    "dec_jan",
)
TRANSFERABLE = [f for f in FEATURES if f not in TRANSFER_UNSAFE]


def r(x: Any, n: int = 4) -> Any:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return None
    return round(float(x), n) if isinstance(x, (int, float, np.floating)) else x


def recall_at(y: np.ndarray, p: np.ndarray, frac: float = DEPTH) -> float:
    k = max(1, int(frac * len(y)))
    top = np.argsort(-p)[:k]
    tot = float(y.sum())
    return float(y[top].sum() / tot) if tot else float("nan")


def capture_at(y: np.ndarray, p: np.ndarray, amt: np.ndarray, frac: float = DEPTH) -> float:
    k = max(1, int(frac * len(y)))
    top = np.argsort(-p)[:k]
    tot = float((y * amt).sum())
    return float((y[top] * amt[top]).sum() / tot) if tot else float("nan")


def ece(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    idx = np.digitize(p, edges[1:-1])
    tot = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum():
            tot += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(tot)


def leakage_check(frame: pd.DataFrame) -> dict[str, Any]:
    """Prove on the reader's own data that no feature reads the future.

    The property the test suite asserts on fixtures, re-run here on their book: move the latest
    settlement later, rebuild, and require every earlier invoice's features to be identical. A
    feature that silently reads forward produces a number that looks excellent and transfers to
    nothing, so this is worth a second of compute on every file.
    """
    settled = frame[frame.pay_dt.notna()]
    if len(settled) < 10 or frame.inv_dt.nunique() < 3:
        return {"ran": False, "why": "too few settled invoices to perturb meaningfully"}

    cut = frame.inv_dt.quantile(0.6)
    early = frame.index[frame.inv_dt <= cut]
    if len(early) < 5:
        return {"ran": False, "why": "no early cohort to hold fixed"}

    before = build_ledger_features(frame).loc[early, FEATURES]
    bumped = frame.copy()
    last = bumped.pay_dt.idxmax()
    new_pay = pd.Timestamp(bumped.at[last, "pay_dt"]) + pd.to_timedelta(365, unit="D")
    bumped.at[last, "pay_dt"] = new_pay
    bumped.at[last, "days_late"] = float(
        max(0, (new_pay - pd.Timestamp(bumped.at[last, "due_dt"])).days)
    )
    bumped.loc[last, "late"] = 1
    after = build_ledger_features(bumped).loc[early, FEATURES]

    same = bool(np.allclose(before.to_numpy(float), after.to_numpy(float), equal_nan=True))
    diffs = []
    if not same:
        for c in FEATURES:
            a, b = before[c].to_numpy(float), after[c].to_numpy(float)
            if not np.allclose(a, b, equal_nan=True):
                diffs.append(c)
    return {
        "ran": True,
        "perturbed": "the latest settlement, moved 365 days later",
        "rows_held_fixed": int(len(early)),
        "features_unchanged": same,
        "features_that_moved": diffs,
        "verdict": "no leakage detected on this ledger"
        if same
        else "LEAKAGE: features of earlier invoices moved when a later payment changed",
    }


def maturity_days(frame: pd.DataFrame, cap: int = WRITE_OFF_HORIZON_DAYS) -> tuple[int, str]:
    """How long after its due date an invoice's outcome is safely observable, from the data.

    Derived rather than assumed: the 95th percentile of days_late among the invoices that did
    settle late is how long one must wait for nearly every late payment to have appeared.
    """
    late = frame.loc[frame.late == 1, "days_late"].dropna()
    if len(late) < 50:
        return cap, f"too few late invoices to estimate; using the write-off horizon of {cap} days"
    q = int(min(cap, max(30, round(float(late.quantile(0.95))))))
    return q, f"the 95th percentile of days late on this book ({q} days), capped at {cap}"


def drop_payment_selected_head(
    frame: pd.DataFrame,
    *,
    min_share: float = 0.005,
    min_head_rate: float = 0.5,
    odds_ratio: float = 3.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Remove the invoices a payment extract contains only because they were paid late.

    The mirror of mask_immature, and the defect that cost the 15 October finding. An export of
    *payments made* in a period, rather than of invoices issued in it, contains an old invoice
    only if it was settled inside the window -- so the older it is, the later it must have been
    paid. On Oklahoma's FY2019 file every invoice issued from 2017 Q3 to 2018 Q1 is late, a rate
    of exactly 1.000, and a model fitted with that head learns that an early position in the file
    means lateness. That alone took the published feature set from 0.746 to 0.485.

    Removed rather than unlabelled, unlike the tail. An immature invoice is a real invoice whose
    outcome is not yet known; a head invoice is present *because* of its outcome, so keeping it
    as history would bias its payer's record toward the late payments that happened to survive
    the window.

    The rule is deliberately conservative, because an invoice-complete ledger also has invoices
    issued before its first settlement -- the first month's, paid a few weeks later -- and those
    are not selected. It fires only when the head is a material share of the file *and* far
    later-paying than the rest. IBM's sample has 28 such invoices at an ordinary rate and is left
    alone; the FY2019 file has 55,397 at 0.640 against 0.213 and is not.

    "Far later-paying" is an odds ratio, not a rate ratio. The first version asked for the head's
    late rate to be twice the rest's, which cannot happen on a ledger that already pays late on
    average: Fulton County's base rate is 0.58, so even a head that was entirely late could reach
    only 1.7 times it, and its real head -- 4,576 invoices at 0.912 -- went undetected on the first
    new ledger the rule ever met (Feasibility 02, 19 October). Odds do not saturate: Fulton's head
    has 7.5 times the odds of the rest and Oklahoma's 6.6, while IBM's first invoices have 1.6.
    """
    settled = frame.pay_dt.notna()
    if not settled.any():
        return frame, {"dropped": False, "verdict": "no settlements, so no selection to test"}
    first = frame.loc[settled, "pay_dt"].min()
    head = (frame.inv_dt < first) & frame.late.notna()
    body = (~head) & frame.late.notna()
    share = float(head.mean())
    hr = float(frame.loc[head, "late"].mean()) if head.any() else 0.0
    br = float(frame.loc[body, "late"].mean()) if body.any() else 0.0

    def odds(p: float) -> float:
        return p / max(1.0 - p, 1e-9)

    fires = share >= min_share and hr >= min_head_rate and odds(hr) >= odds_ratio * odds(br)
    note = {
        "first_settlement": str(pd.Timestamp(first).date()),
        "head_rows": int(head.sum()),
        "head_share": r(share),
        "head_late_rate": r(hr),
        "body_late_rate": r(br),
        "head_odds_ratio": r(odds(hr) / max(odds(br), 1e-9)),
        "rule": f"head at least {min_share:.1%} of rows, late rate at least {min_head_rate:.0%} "
        f"and odds of lateness at least {odds_ratio:g} times the rest's",
        "dropped": bool(fires),
        "verdict": (
            "this looks like a payment extract, not an invoice ledger -- the invoices issued "
            "before its first settlement are there because they were paid late, and are removed"
            if fires
            else "no payment-date selection detected at the head of the file"
        ),
    }
    if not fires:
        return frame, note
    return frame[~(frame.inv_dt < first)].copy(), note


def mask_immature(frame: pd.DataFrame, days: int) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Unlabel invoices whose outcome window has not closed by the end of the extract.

    This is not tidying, it is the difference between a label and an artefact. A settled-only
    export ends on the day it was taken, so an invoice issued near the end that *would* have
    paid late is simply absent -- it had not been paid yet. Splitting by invoice date puts that
    censored tail in the test set, where it looks like a collapse in the late rate and makes any
    model appear to fail. On Oklahoma the final month of the extract carries 34,472 invoices and
    a late rate of exactly zero, which is impossible and entirely an artefact of when the file
    was cut.

    Unlabelled rather than removed, which matters and cost a wrong answer to find. Those
    invoices were issued and they are part of their payer's history and open exposure; it is
    only their outcome that is unobservable. Deleting the rows truncates every history feature
    for the payers who appear in the tail. Setting ``late`` to null keeps them in the feature
    build and out of the label, which is the same treatment open invoices already get.
    """
    obs_end = pd.to_datetime(pd.Series([frame.pay_dt.max(), frame.inv_dt.max()])).max()
    immature = (frame.due_dt + pd.to_timedelta(days, unit="D") > obs_end) & frame.late.notna()
    out = frame.copy()
    rate_immature = r(out.loc[immature, "late"].mean()) if immature.any() else None
    out.loc[immature, "late"] = np.nan
    note = {
        "observation_end": str(pd.Timestamp(obs_end).date()),
        "maturity_days": days,
        "rows_unlabelled": int(immature.sum()),
        "late_rate_unlabelled": rate_immature,
        "late_rate_remaining": r(out.loc[out.late.notna(), "late"].mean()),
        "kept_in_feature_build": True,
        "why": "their outcome window had not closed when the extract was taken, so a late "
        "payment would not yet appear in the file. They still count toward their payer's "
        "history and open exposure",
    }
    return out, note


def split_frame(X: pd.DataFrame, split: str | None) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Time-ordered split. Never random: a random split scores a model on its own future."""
    labelled = X[X.late.notna()].copy()
    cut = pd.Timestamp(split) if split else labelled.inv_dt.quantile(0.8)
    tr, te = labelled[labelled.inv_dt < cut], labelled[labelled.inv_dt >= cut]
    return tr, te, str(pd.Timestamp(cut).date())


def by_payer_history(te: pd.DataFrame, p: np.ndarray) -> dict[str, Any]:
    """Step 3's requirement: a payer with no history gets a prior, not a prediction.

    Audit 02 (F-2) measured 0.826 against 0.775 on Oklahoma. Reporting one blended number hides
    which half of a book the model actually works on, and for a supplier onboarding new
    customers that is the number that decides whether it is useful.
    """
    known = te.h_n.fillna(0) >= MIN_HISTORY
    out: dict[str, Any] = {"min_history": MIN_HISTORY}
    for name, m in (("known_payer", known), ("no_payer_history", ~known)):
        y = te.late.to_numpy(int)[m.to_numpy()]
        pp = p[m.to_numpy()]
        if len(y) < 30 or y.sum() in (0, len(y)):
            out[name] = {"n": int(m.sum()), "scorable": False, "why": "too few rows or one class"}
            continue
        out[name] = {
            "n": int(m.sum()),
            "scorable": True,
            "base_rate": r(y.mean()),
            "auc": r(roc_auc_score(y, pp)),
            "recall_at_20": r(recall_at(y, pp)),
            "basis": "prediction" if name == "known_payer" else f"prior (< {MIN_HISTORY} settled)",
        }
    a, b = out.get("known_payer", {}), out.get("no_payer_history", {})
    if a.get("scorable") and b.get("scorable"):
        out["gap_auc"] = r(a["auc"] - b["auc"])
        out["reading"] = (
            "the model works better on payers it has seen, which is expected and is the number "
            "to watch when onboarding new customers"
            if out["gap_auc"] > 0
            else "no advantage from payer history on this book, which is unusual -- check the "
            "payer key is stable across the file"
        )
    return out


def feature_drift(tr: pd.DataFrame, te: pd.DataFrame, top: int = 6) -> dict[str, Any]:
    """Which features put the test period outside the range the model was fitted on.

    A tree cannot extrapolate: asked about a value above every split it ever saw, it returns the
    answer for the highest region it knows. So a feature whose test values sit beyond the
    training range does not merely add noise, it collapses onto a constant. Worth measuring on
    any book before trusting a number from it.
    """
    rows = []
    for c in FEATURES:
        a, b = tr[c].dropna(), te[c].dropna()
        if a.empty or b.empty:
            continue
        lo, hi = float(a.min()), float(a.max())
        outside = float(((b < lo) | (b > hi)).mean())
        rows.append(
            {
                "feature": c,
                "share_of_test_outside_training_range": r(outside),
                "train_max": r(hi, 1),
                "test_max": r(float(b.max()), 1),
                "named_transfer_unsafe": c in TRANSFER_UNSAFE,
            }
        )
    rows.sort(key=lambda d: -(d["share_of_test_outside_training_range"] or 0))
    worst = [d for d in rows if (d["share_of_test_outside_training_range"] or 0) > 0.01]
    return {
        "features_with_test_outside_training_range": len(worst),
        "worst": rows[:top],
        "reading": (
            "some features put the test period beyond anything the model was fitted on, so its "
            "score there is an extrapolation rather than a prediction"
            if worst
            else "every feature's test values fall inside the training range"
        ),
    }


def evaluate(tr: pd.DataFrame, te: pd.DataFrame) -> dict[str, Any]:
    """Fit, score, and compare against every baseline rather than only the flattering one.

    Two models, because one of them may be extrapolating. The published feature set is what
    every figure in this project was computed on; the transferable subset drops the features
    whose values grow with the calendar (see TRANSFER_UNSAFE). On a book where they diverge, the
    gap is the answer rather than a detail -- so both are reported and neither is hidden.
    """
    y = te.late.to_numpy(int)
    amt = te.amount.to_numpy(float)
    rng = np.random.default_rng(SEED)
    scorable = y.sum() not in (0, len(y))

    fits: dict[str, Any] = {}
    for name, feats in (
        ("published_feature_set", list(FEATURES)),
        ("transferable_subset", TRANSFERABLE),
    ):
        mdl = LatePaymentModel(features=list(feats), seed=SEED).fit(
            tr, tr.late, tr.days_late.fillna(0), tr.inv_dt
        )
        pp = mdl.predict_proba(te)
        fits[name] = {
            "model": mdl,
            "p": pp,
            "n_features": len(feats),
            "auc": r(roc_auc_score(y, pp)) if scorable else None,
            "ece_calibrated": r(ece(y, pp)),
            "mean_predicted": r(float(pp.mean())),
        }

    # The published set is the headline, because that is what the project's figures mean.
    primary = fits["published_feature_set"]
    p = primary["p"]

    orderings = {
        "model_expected_late_value": p * amt,
        "model_probability": p,
        "transferable_expected_late_value": fits["transferable_subset"]["p"] * amt,
        "transferable_probability": fits["transferable_subset"]["p"],
        "amount_largest_first": amt,
        "payer_history_only": te.h_late_rate.fillna(float(tr.late.mean())).to_numpy(float),
        "random": rng.random(len(te)),
    }
    comparison = {
        name: {
            "auc": r(roc_auc_score(y, s)) if scorable else None,
            "late_invoices_found_at_20pct": r(recall_at(y, s)),
            "late_value_reached_at_20pct": r(capture_at(y, s, amt)),
        }
        for name, s in orderings.items()
    }
    return {
        "model": primary["model"],
        "p": p,
        "split": {"n_train": int(len(tr)), "n_test": int(len(te))},
        "base_rate_train": r(tr.late.mean()),
        "base_rate_test": r(te.late.mean()),
        "auc": primary["auc"],
        "ece_calibrated": primary["ece_calibrated"],
        "feature_sets": {
            k: {x: v[x] for x in v if x not in ("model", "p")} for k, v in fits.items()
        },
        "feature_drift": feature_drift(tr, te),
        "comparison_at_20pct_depth": comparison,
        "verdict": _verdict(comparison, fits),
        "by_payer_history": by_payer_history(te, p),
        "model_meta": primary["model"].meta,
    }


def _verdict(comparison: dict[str, Any], fits: dict[str, Any]) -> str:
    """Say which ordering actually won, including when it is one of the baselines.

    An earlier version compared the model only against sorting by size, which it beat, and
    reported success while a single history feature beat them both. A verdict that can only
    return good news is not a verdict.
    """

    def val(k: str) -> float:
        v = comparison[k]["late_value_reached_at_20pct"]
        return -9.0 if v is None else float(v)

    def found(k: str) -> float:
        v = comparison[k]["late_invoices_found_at_20pct"]
        return -9.0 if v is None else float(v)

    best_value = max(comparison, key=val)
    best_found = max(comparison, key=found)
    pub, tsf = fits["published_feature_set"]["auc"], fits["transferable_subset"]["auc"]

    parts = [
        f"on this book the most late value at a fifth of the list comes from "
        f"{best_value} ({val(best_value):.1%}), and the most late invoices from "
        f"{best_found} ({found(best_found):.1%})."
    ]
    if best_value.startswith(("payer_history", "amount_", "random")) and best_found.startswith(
        ("payer_history", "amount_", "random")
    ):
        parts.append(
            "Both are baselines, so the model is adding nothing here. Before concluding the "
            "method fails, check how the file was selected: a payment extract evaluated as if it "
            "were an invoice ledger scores like this whatever its features are worth."
        )
    if pub is not None and tsf is not None and tsf - pub > 0.02:
        # Corrected 18 October. This line used to say the gap was "the calendar-growing features
        # failing to transfer", which step 15 withdrew: the gap was a selected evaluation file.
        parts.append(
            f"The robustness subset scores {tsf:.3f} against {pub:.3f} for the published set, a "
            f"gap of {tsf - pub:+.3f}. On a clean ledger the two score alike, so a gap this size "
            "says the file is selected in a way the loader did not catch -- the calendar features "
            "are learning where an invoice sits in the extract, not how its payer behaves."
        )
    if val(best_value) > val("amount_largest_first") and best_value.startswith(
        ("model_", "transferable_")
    ):
        parts.append(
            "Whether the margin over sorting by size is worth a collector's time depends on the "
            "book's volume -- Costcase 01 breaks even around 293,500 invoices a year."
        )
    return " ".join(parts)


def oklahoma_demo() -> tuple[pd.DataFrame, dict[str, str], float]:
    """The worked example, on a public file, so the output can be read before it is trusted.

    Oklahoma publishes no due date and no terms, so this exercises the path a reader with a
    partial export will take: the assumption has to be declared, and the report records it.
    """
    from shironeko.data.loaders import load_ok

    _, df = load_ok()
    ex = df.rename(
        columns={
            "vendor": "Supplier ID",
            "inv_dt": "Invoice Date",
            "pay_dt": "Paid Date",
            "amt": "Amount",
        }
    )
    ex = ex[["Supplier ID", "Invoice Date", "Paid Date", "Amount"]].copy()
    ex.insert(0, "Doc No", [f"OK{i:08d}" for i in range(len(ex))])
    mapping = {
        "Doc No": "invoice_id",
        "Supplier ID": "customer_id",
        "Invoice Date": "inv_dt",
        "Paid Date": "pay_dt",
        "Amount": "amount",
    }
    return ex, mapping, 30.0


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate the work list on your own invoice ledger.")
    ap.add_argument("--file", help="csv, tsv, parquet or xlsx export")
    ap.add_argument("--mapping", help="json file mapping your column names to canonical ones")
    ap.add_argument("--template", help="write a mapping template for --file and exit")
    ap.add_argument(
        "--net-terms",
        type=float,
        help="declare default terms in days if your export has no due date",
    )
    ap.add_argument(
        "--split",
        help="ISO date to split train/test; default is the 80th percentile of invoice dates",
    )
    ap.add_argument(
        "--maturity",
        type=int,
        help="days after the due date before an outcome is treated as observable; default is "
        "derived from this book's own settlement lag",
    )
    ap.add_argument("--out", help="where to write the json report")
    ap.add_argument("--demo", action="store_true", help="run on Oklahoma's public payment file")
    a = ap.parse_args()

    if not a.file and not a.demo:
        ap.error("pass --file, or --demo to see a worked example")

    t0 = time.time()

    if a.template:
        raw = pd.read_csv(a.file, nrows=5, low_memory=False) if a.file else None
        if raw is None:
            ap.error("--template needs --file")
        p = write_mapping_template(list(raw.columns), a.template)
        print(f"wrote {p}. Correct it, then pass it as --mapping.")
        return

    if a.demo:
        source, mapping, net_terms = oklahoma_demo()
        label = "Oklahoma public payment file (worked example)"
    else:
        source, label = a.file, str(a.file)
        mapping = json.loads(Path(a.mapping).read_text(encoding="utf-8")) if a.mapping else {}
        mapping = mapping.get("mapping", mapping)
        mapping = {k: v for k, v in mapping.items() if v}
        net_terms = a.net_terms

    print(f"ledger: {label}")
    try:
        frame, rep = load_ledger(source, mapping, net_terms_default=net_terms)
    except LedgerLoadError as e:
        print(f"\nREFUSED: {e}")
        raise SystemExit(2) from None
    for line in rep.summary_lines():
        print("  " + line)

    # Before anything that derives a threshold from the data: the head being removed is mostly
    # very late, and leaving it in shifts the maturity percentile that the tail mask relies on.
    frame, selection = drop_payment_selected_head(frame)
    print(f"\npayment selection: {selection['verdict']}")
    if selection["dropped"]:
        print(
            f"  removed {selection['head_rows']:,} invoices issued before the first settlement "
            f"({selection['first_settlement']}): late rate {selection['head_late_rate']} against "
            f"{selection['body_late_rate']} for the rest"
        )

    leak = leakage_check(frame)
    print(f"\nleakage check: {leak.get('verdict', leak.get('why'))}")
    if leak.get("ran") and not leak["features_unchanged"]:
        print(
            "  stopping: a model fitted on leaking features would report a number it cannot repeat"
        )
        raise SystemExit(3)

    if rep.label_rows < 200:
        print(f"\n{rep.label_rows:,} settled invoices is too few to evaluate. Scoring only.")
        out = {
            "ledger": label,
            "load": rep.to_dict(),
            "leakage": leak,
            "payment_selection": selection,
            "evaluated": False,
        }
    else:
        if a.maturity:
            mdays, mwhy = a.maturity, "declared on the command line"
        else:
            mdays, mwhy = maturity_days(frame)
        frame, mature = mask_immature(frame, mdays)
        print(f"\nmaturity: {mdays} days -- {mwhy}")
        if mature["rows_unlabelled"]:
            print(
                f"  unlabelled {mature['rows_unlabelled']:,} invoices whose outcome window had "
                f"not closed by {mature['observation_end']}: late rate "
                f"{mature['late_rate_unlabelled']} against {mature['late_rate_remaining']} on "
                "the rest, and that gap is the censoring. They stay in the feature build"
            )
        X = build_ledger_features(frame)
        tr, te, cut = split_frame(X, a.split)
        print(f"\nsplit at {cut}: train {len(tr):,}, test {len(te):,}")
        if len(tr) < 100 or len(te) < 50 or te.late.nunique() < 2:
            print("  too little on one side of the split to evaluate; try --split")
            out = {
                "ledger": label,
                "load": rep.to_dict(),
                "leakage": leak,
                "payment_selection": selection,
                "evaluated": False,
            }
        else:
            ev = evaluate(tr, te)
            model = ev.pop("model")
            ev.pop("p")
            # Build the list the way a team would use it: on the invoices still open as of
            # the end of the file, not on the test rows, which are already settled.
            open_now = X[X.late.isna()]
            as_of = X.inv_dt.max()
            if len(open_now):
                wl = build_worklist(open_now, model, as_of=as_of)
                ev["worklist"] = {
                    "rows": int(len(wl)),
                    "as_of": str(as_of.date()),
                    "ranked_by": wl.ranked_by.iloc[0] if "ranked_by" in wl.columns else None,
                    "overdue": int((wl.status == "overdue").sum()),
                }
            else:
                ev["worklist"] = {
                    "rows": 0,
                    "why": "every invoice in the file is settled, so there is nothing open to "
                    "rank. On a live export the open invoices are the point of the list.",
                }
            print(
                f"\nAUC {ev['auc']} | ECE {ev['ece_calibrated']} | base rate {ev['base_rate_test']}"
            )
            fd = ev["feature_drift"]
            if fd["features_with_test_outside_training_range"]:
                print(
                    f"\nfeature drift: {fd['features_with_test_outside_training_range']} features "
                    "put the test period outside the range the model was fitted on"
                )
                for d in fd["worst"][:3]:
                    if d["share_of_test_outside_training_range"]:
                        print(
                            f"  {d['feature']:16} "
                            f"{d['share_of_test_outside_training_range']:.1%} of test rows "
                            f"outside (train max {d['train_max']:,}, test max {d['test_max']:,})"
                        )
            print("\nat a fifth of the list:             AUC    late invoices   late value")
            for name, m in ev["comparison_at_20pct_depth"].items():
                auc = f"{m['auc']:.3f}" if m["auc"] is not None else "  -  "
                print(
                    f"  {name:32} {auc}        {m['late_invoices_found_at_20pct']:.3f}"
                    f"           {m['late_value_reached_at_20pct']:.3f}"
                )
            bph = ev["by_payer_history"]
            for k in ("known_payer", "no_payer_history"):
                d = bph.get(k, {})
                if d.get("scorable"):
                    print(f"  {k:28} n={d['n']:,} AUC {d['auc']} ({d['basis']})")
            print(f"\nverdict: {ev['verdict']}")
            out = {
                "ledger": label,
                "load": rep.to_dict(),
                "leakage": leak,
                "payment_selection": selection,
                "maturity": {**mature, "chosen_because": mwhy},
                "evaluated": True,
                "split_date": cut,
                **ev,
            }

    # Stamped so a report cannot be mistaken for a stale copy of itself (record.json, A-6).
    out["generated"] = str(date.today())
    out["runtime_s"] = round(time.time() - t0, 1)
    out["what_this_does_not_answer"] = (
        "whether contacting an invoice changes when it is paid. Nothing in this file measures "
        "that, no public dataset records it, and the cost case depends on it -- see Trial 01 for "
        "the experiment that would settle it."
    )
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
        print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()
