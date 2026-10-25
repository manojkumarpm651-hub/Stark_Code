# ruff: noqa: E501
"""Measuring whether chasing works: Trial 01's assignment and analysis, in code (component C-9).

Nothing in this project, and nothing in any public dataset, shows that contacting a payer about an
invoice changes when it is paid (Audit 02, S-7). The whole cost case rests on it. Trial 01 wrote
the experiment that would settle it before any partner existed; this module is that experiment,
so a team that runs the tool can run the trial on its own cycles.

  assign            the top of each list is randomised to contact or hold, invoice by invoice,
                    within each payer; giants are never held (FL-5); a random tenth of payers is
                    held out entirely, which is how the protocol detects spillover
  read_contact_log  the team's record of every contact, validated against its contract
  analyse           the analysis Trial 01 fixed before any data, run once, after the final cycle
                    has matured -- with compliance beside the intention-to-treat estimate (FL-5)
                    and, for a result that is not significant, the smallest effect the sample
                    could have detected (FL-11)

The analysis is the one the protocol fixed: a two-proportion comparison of the share of invoices
paid later than terms plus the team's grace period, contact against hold, stratified by payer
(Cochran-Mantel-Haenszel, with the Mantel-Haenszel risk difference and Sato's variance, which
stays valid when most payers contribute one invoice to each arm). Disputed invoices are excluded
by a rule written before the data. Nothing is promoted to primary afterwards.

    from shironeko.measure import assign, analyse
"""

from __future__ import annotations

import json
import zlib
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

# The trial's error rates, fixed by Trial 01's protocol.
ALPHA = 0.05
POWER = 0.80
Z_A = stats.norm.ppf(1 - ALPHA / 2)
Z_B = stats.norm.ppf(POWER)

CONTACT_EVENTS = ("reminder", "call", "escalation", "promise_to_pay")
ARMS = ("contact", "hold")
HELD_OUT = "held-out payer"
# The protocol's spillover check: hold a random tenth of payers entirely out of the chasing list.
HOLDOUT_PAYER_SHARE = 0.10
CONTACT_LOG_COLUMNS = ("invoice_id", "customer_id", "event_dt", "event", "arm", "cycle_id")
NOT_EVIDENCE = "not evidence of no effect"
ANALYSIS_FILE = "trial_analysis.json"


class ContactLogError(ValueError):
    """A contact log the analysis cannot use, and why."""


# ---------------------------------------------------------------- power (moved from Trial 01)
def n_per_arm_rate(p_control: float, effect_pts: float) -> float:
    """Invoices per arm for a two-proportion test at the stated alpha and power.

    ``effect_pts`` is an absolute reduction in the share going late, so an effect of 0.05 against
    a control rate of 0.49 means 49 % falling to 44 %.
    """
    p1 = p_control
    p2 = max(1e-6, min(1 - 1e-6, p_control - effect_pts))
    if p1 == p2:
        return float("inf")
    return float((Z_A + Z_B) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p1 - p2) ** 2)


def mde_rate(p_control: float, n_per_arm: float) -> float:
    """The smallest absolute rate difference this many invoices could detect. Solved numerically
    because the variance term depends on the effect being solved for."""
    lo, hi = 1e-5, p_control - 1e-5
    for _ in range(200):
        mid = (lo + hi) / 2
        if n_per_arm_rate(p_control, mid) > n_per_arm:
            lo = mid
        else:
            hi = mid
    return float((lo + hi) / 2)


# ---------------------------------------------------------------- assignment
def _rng(seed: int, cycle_id: str) -> np.random.Generator:
    return np.random.default_rng([int(seed), zlib.crc32(cycle_id.encode("utf-8"))])


def assign(
    worklist: pd.DataFrame,
    *,
    top_k: int,
    seed: int,
    cycle_id: str,
    holdout_share: float = HOLDOUT_PAYER_SHARE,
    grace_days: float = 0.0,
    exclude: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Randomise the top ``top_k`` rows of a list to contact or hold, within each payer.

    Returns the list with ``arm`` ('contact', 'hold', 'held-out payer', or empty outside the
    trial), ``trial_seed`` and ``trial_cycle``. The same list, seed and cycle give the same arms.

    Giants -- the invoices the list flags by size -- are never held (FL-5): holding a large
    invoice to measure an effect can cost more than the trial is worth. They stay outside the
    trial and are chased as usual, and their payers are never the ones held out.

    Only an invoice that can still be paid within its terms plus ``grace_days`` is assigned
    (FL-14). One already past that point when the list is made is late whatever a collector
    does: randomising it spends the trial's sample on rows that cannot respond and pulls the
    contrast toward zero. ``top_k`` counts the invoices that can still respond.

    Nor is an invoice the analysis will drop by its own rule, written before the data -- a
    disputed one (FL-15). Disputes raise an invoice's score, so they crowd the top of the list:
    in the first end-to-end simulation more than half of the assigned invoices were disputed and
    the analysis then excluded them. ``exclude`` names them; they are chased as usual.
    """
    w = worklist.sort_values("rank").copy()
    w["arm"] = ""
    w["trial_seed"] = int(seed)
    w["trial_cycle"] = cycle_id
    if top_k <= 0 or w.empty:
        return w
    rng = _rng(seed, cycle_id)
    giant_all = w.giant.astype(bool) if "giant" in w.columns else pd.Series(False, index=w.index)
    can_respond = (
        pd.to_numeric(w.days_to_due, errors="coerce") >= -float(grace_days)
        if "days_to_due" in w.columns
        else pd.Series(True, index=w.index)
    )
    excluded = w.invoice_id.astype(str).isin({str(x) for x in (exclude or ())})
    eligible = w[~giant_all & can_respond & ~excluded].head(int(top_k))
    if eligible.empty:
        return w
    # the slice of the list the trial reaches, down to its last assigned invoice
    top = w[w["rank"] <= eligible["rank"].max()]
    giant = giant_all.loc[top.index]
    payers = sorted(eligible.customer_id.astype(str).unique())
    with_giant = set(top.loc[giant, "customer_id"].astype(str))
    candidates = [p for p in payers if p not in with_giant]
    n_out = int(round(holdout_share * len(candidates)))
    held_out = set(rng.choice(candidates, size=n_out, replace=False)) if n_out else set()
    for payer in payers:
        idx = eligible.index[eligible.customer_id.astype(str) == payer]
        if payer in held_out:
            w.loc[idx, "arm"] = HELD_OUT
            continue
        n = len(idx)
        labels = np.array(["contact", "hold"] * ((n + 1) // 2))[:n]
        if n % 2 and rng.random() < 0.5:
            # which arm takes the odd invoice is itself random, or contact would always get it
            labels = np.where(labels == "contact", "hold", "contact")
        w.loc[idx, "arm"] = rng.permutation(labels)
    return w


# ---------------------------------------------------------------- the contact log
def read_contact_log(path: Path | str, *, held: set[str] | None = None) -> pd.DataFrame:
    """The team's contact log, validated against the contact_log contract.

    Refuses an event outside the four the log accepts, and -- when ``held`` names the invoices
    the store's lists ever carried -- a contact about an invoice no list ever held.
    """
    p = Path(path)
    log = pd.read_excel(p) if p.suffix.lower() in (".xlsx", ".xls") else pd.read_csv(p)
    log.columns = [str(c).strip().lower() for c in log.columns]
    missing = [c for c in CONTACT_LOG_COLUMNS if c not in log.columns]
    if missing:
        raise ContactLogError(
            f"{p.name} is missing {missing}; a contact log carries {list(CONTACT_LOG_COLUMNS)}"
        )
    log["event"] = log.event.astype(str).str.strip().str.lower().str.replace(" ", "_")
    bad = sorted(set(log.event) - set(CONTACT_EVENTS))
    if bad:
        raise ContactLogError(
            f"{p.name} records events the log does not accept: {bad}. The four it accepts are "
            f"{', '.join(CONTACT_EVENTS)}."
        )
    log["invoice_id"] = log.invoice_id.astype(str)
    log["customer_id"] = log.customer_id.astype(str)
    log["arm"] = log.arm.fillna("").astype(str).str.strip().str.lower()
    log["event_dt"] = pd.to_datetime(log.event_dt, errors="coerce")
    if held is not None:
        stray = sorted(set(log.invoice_id) - set(held))
        if stray:
            raise ContactLogError(
                f"{p.name} records contacts about {len(stray)} invoices no list ever held, "
                f"for example {stray[:3]}; a contact log covers the invoices the lists put in front of collectors."
            )
    return log


# ---------------------------------------------------------------- the analysis
def _two_props(a: int, n1: int, c: int, n0: int) -> dict[str, Any]:
    p1, p0 = a / n1 if n1 else np.nan, c / n0 if n0 else np.nan
    se = np.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0) if n1 and n0 else np.nan
    return {"rate_1": p1, "rate_0": p0, "difference": p1 - p0, "se": se}


def estimate(rows: pd.DataFrame, *, grace_days: float = 0.0) -> dict[str, Any]:
    """Trial 01's primary analysis on rows with ``arm``, ``customer_id`` and ``days_late``.

    The effect is reported as the hold arm's late share minus the contact arm's, so a positive
    effect means chasing reduced lateness -- the sign Trial 01's power tables use.
    """
    r = rows.copy()
    r["y"] = (r.days_late.astype(float) > float(grace_days)).astype(int)
    arms = r[r.arm.isin(ARMS)]
    n_c, n_h = int((arms.arm == "contact").sum()), int((arms.arm == "hold").sum())
    late_c = int(arms.loc[arms.arm == "contact", "y"].sum())
    late_h = int(arms.loc[arms.arm == "hold", "y"].sum())

    # Cochran-Mantel-Haenszel across payers, and the Mantel-Haenszel risk difference with Sato's
    # variance. Arm 1 is hold, arm 0 is contact, so the difference is the effect of chasing. A
    # payer with invoices in only one arm carries no within-payer contrast and drops out.
    t = arms.groupby(["customer_id", "arm"]).y.agg(["sum", "count"]).unstack("arm", fill_value=0)

    def cell(stat: str, arm: str) -> pd.Series:
        return (
            t[(stat, arm)].astype(float)
            if (stat, arm) in t.columns
            else pd.Series(0.0, index=t.index)
        )

    n1, a = cell("count", "hold"), cell("sum", "hold")
    n0, cc = cell("count", "contact"), cell("sum", "contact")
    both = (n1 > 0) & (n0 > 0)
    n1, a, n0, cc = n1[both], a[both], n0[both], cc[both]
    nk = n1 + n0
    strata = int(both.sum())
    den_w = float((n1 * n0 / nk).sum())
    num_rd = float(((a * n0 - cc * n1) / nk).sum())
    sum_p = float(((n1 * n1 * cc - n0 * n0 * a + n1 * n0 * (n0 - n1) / 2) / nk**2).sum())
    sum_q = float(((a * (n0 - cc) + cc * (n1 - a)) / (2 * nk)).sum())
    m1 = a + cc
    cmh_num = float((a - n1 * m1 / nk).sum())
    cmh_var = float(
        (n1 * n0 * m1 * (nk - m1) / (nk**2 * (nk - 1).clip(lower=1))).where(nk > 1, 0.0).sum()
    )
    out: dict[str, Any] = {
        "grace_days": float(grace_days),
        "n_contact": n_c,
        "n_hold": n_h,
        "late_share_contact": round(late_c / n_c, 4) if n_c else None,
        "late_share_hold": round(late_h / n_h, 4) if n_h else None,
        "payers_in_both_arms": strata,
    }
    if not den_w:
        out.update({"estimable": False, "why": "no payer has invoices in both arms"})
        return out
    rd = num_rd / den_w
    var = (rd * sum_p + sum_q) / den_w**2
    se = float(np.sqrt(max(var, 0.0)))
    chi2 = cmh_num**2 / cmh_var if cmh_var > 0 else 0.0
    p = float(stats.chi2.sf(chi2, 1))
    control = late_h / n_h if n_h else 0.5
    mde = mde_rate(min(max(control, 0.01), 0.99), min(n_c, n_h))
    significant = p < ALPHA
    out.update(
        {
            "estimable": True,
            "effect_pts": round(rd, 4),
            "ci95": [round(rd - 1.96 * se, 4), round(rd + 1.96 * se, 4)],
            "se": round(se, 4),
            "cmh_chi2": round(chi2, 4),
            "p_value": round(p, 6),
            "significant": bool(significant),
            "mde_pts": round(mde, 4),
            "reading": (
                f"chasing the listed invoices changed the share paid late by {rd:+.1%} points "
                f"(95 % interval {rd - 1.96 * se:+.1%} to {rd + 1.96 * se:+.1%}), p = {p:.3g}"
                if significant
                else f"no significant effect (p = {p:.3g}). The smallest effect this sample could "
                f"have detected is {mde:.1%} points, so an effect below that is possible: this is "
                f"{NOT_EVIDENCE}"
            ),
        }
    )
    return out


def _compliance(trial: pd.DataFrame, logs: list[pd.DataFrame]) -> dict[str, Any]:
    if not logs:
        return {
            "measured": False,
            "why": "no contact log in the store's contacts folder, so whether held invoices were "
            "contacted anyway cannot be known; the estimate is intention-to-treat either way",
        }
    contacted = set(pd.concat(logs).invoice_id.astype(str))
    hold = trial[trial.arm == "hold"]
    contact = trial[trial.arm == "contact"]
    held_out = trial[trial.arm == HELD_OUT]

    def share(d: pd.DataFrame) -> float | None:
        return round(float(d.invoice_id.astype(str).isin(contacted).mean()), 4) if len(d) else None

    return {
        "measured": True,
        "held_invoices_contacted_anyway": share(hold),
        "contact_invoices_contacted": share(contact),
        "held_out_payer_invoices_contacted": share(held_out),
        "reading": "the primary estimate stays intention-to-treat: invoices are analysed in the "
        "arm they were assigned to, whatever the collectors did",
    }


def _spillover(trial: pd.DataFrame, grace_days: float) -> dict[str, Any]:
    y = (trial.days_late.astype(float) > grace_days).astype(int)
    hold, out = trial.arm == "hold", trial.arm == HELD_OUT
    if not hold.any() or not out.any():
        return {
            "measured": False,
            "why": "no held-out payers matured, so spillover cannot be estimated",
        }
    t = _two_props(int(y[out].sum()), int(out.sum()), int(y[hold].sum()), int(hold.sum()))
    d, se = float(t["difference"]), float(t["se"])
    return {
        "measured": True,
        "late_share_held_out_payers": round(float(t["rate_1"]), 4),
        "late_share_held_within_chased_payers": round(float(t["rate_0"]), 4),
        "estimate_pts": round(d, 4),
        "ci95": [round(d - 1.96 * se, 4), round(d + 1.96 * se, 4)],
        "reading": "held invoices of chased payers against invoices of payers never chased: a "
        "positive difference means chasing one invoice moved its payer's other invoices too, "
        "which biases the primary estimate toward zero",
    }


def analyse(
    store,
    ledger: pd.DataFrame,
    *,
    grace_days: float,
    min_cycles: int = 3,
    maturity_days: int | None = None,
) -> dict[str, Any]:
    """Trial 01's primary endpoint, run once, after the final trial cycle has matured.

    Refuses -- with no p-value -- before ``min_cycles`` trial cycles have matured, or while any
    trial cycle is still open, because the protocol allows one look and an interim one could
    stop the trial on noise.
    """
    done = store.root / ANALYSIS_FILE
    if done.exists():
        prior = json.loads(done.read_text(encoding="utf-8"))
        return {
            **prior,
            "note": "already run; the protocol allows one look, so this is that result",
        }
    records = store.cycles()
    if maturity_days is None:
        maturity_days = next(
            (r["maturity_days"] for r in reversed(records) if r.get("maturity_days")), 180
        )
    joined = store.join_outcomes(ledger, maturity_days)
    trial = joined[
        joined.get("arm", pd.Series("", index=joined.index)).fillna("").isin([*ARMS, HELD_OUT])
    ]
    by_cycle = trial.groupby("cycle_id").outcome.apply(lambda s: bool((s != "unknown").all()))
    matured, waiting = int(by_cycle.sum()), int((~by_cycle).sum())
    base = {
        "trial_cycles": int(len(by_cycle)),
        "matured_cycles": matured,
        "min_cycles": int(min_cycles),
    }
    if matured < min_cycles:
        return {
            **base,
            "reported": False,
            "refused": f"{matured} trial cycles have matured and the protocol needs {min_cycles} before "
            "the one analysis it allows. No result is reported until then.",
        }
    if waiting:
        return {
            **base,
            "reported": False,
            "refused": f"{waiting} trial cycles have not matured. The analysis runs once, after the final "
            "cycle matures; an interim look could stop the trial on noise.",
        }
    # the exclusion rule, written before the data: disputed invoices are out
    disputed = (
        set(ledger.loc[ledger.disputed == 1, "invoice_id"].astype(str))
        if "disputed" in ledger
        else set()
    )
    excluded = trial.invoice_id.astype(str).isin(disputed)
    rows = trial[~excluded]
    held = set(joined.invoice_id.astype(str))
    logs = [read_contact_log(p, held=held) for p in store.contact_logs()]
    result = {
        **base,
        "reported": True,
        "primary": estimate(rows[rows.arm.isin(ARMS)], grace_days=grace_days),
        "excluded_disputed": int(excluded.sum()),
        "compliance": _compliance(rows, logs),
        "spillover": _spillover(rows, float(grace_days)),
        "exploratory_only": ["segment", "size band", "payer tenure"],
        "plan": "Trial 01's analysis, fixed before any data: two-proportion, stratified by payer; disputed invoices excluded; nothing promoted to primary afterwards",
    }
    done.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    return result


__all__ = [
    "ALPHA",
    "ARMS",
    "CONTACT_EVENTS",
    "ContactLogError",
    "HELD_OUT",
    "NOT_EVIDENCE",
    "POWER",
    "analyse",
    "assign",
    "estimate",
    "mde_rate",
    "n_per_arm_rate",
    "read_contact_log",
]
