# ruff: noqa: E501
"""Audit 04: feasibility, growth and disadvantages, rechecked with the design in hand (step 40).

Feasibility 01 judged the topic on 7 October 2026 and Audit 02 re-tested it as fifteen claims.
Since then the project has measured five fiscal years and three municipal ledgers, priced the
work list (gate G2), designed and built the operating cycle, simulated it, and added a window and
two assistants. This asks again the three questions an owner has to keep asking -- can it be done,
how far can it grow, what could sink it -- against the registers as they stand.

Every verdict is a rule fixed here and applied to values resolved from the register that measured
them, so a moved measurement moves the verdict. What no register measures -- the size of the
market, the competition, whether freed collector time is used -- is marked unmeasured and says
what would measure it, rather than being estimated.

Writes reports/b2b7/audits/audit4.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/audits/b2b7_audit4.py"
"""

from __future__ import annotations

import importlib
import json
import math
import time
from datetime import date
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from shironeko.paths import FIGURES, PROJECT_ROOT, REPORTS  # noqa: E402
from shironeko.progress import summary  # noqa: E402
from shironeko.runs import record as log_run  # noqa: E402

B = REPORTS / "b2b7"
OUT = B / "audits" / "audit4.json"
FIG = FIGURES / "b2b7" / "audits" / "audit4_breakeven.png"
VERDICTS = ("holds", "holds, with conditions", "does not hold", "unmeasured")
# F-1's ledgers, each by the addresses of its AUC: Oklahoma as Feasibility 01 measured it and as the
# reader's tool does on its own split, and the public ledgers Feasibility 04 evaluated -- Los
# Angeles twice, on declared terms and on its own due dates. Brought up to date on 11 November
# 2026: until then the entry read the four ledgers held when it was written, and said every one
# was above its bar after two more had been evaluated under it.
F1_LEDGERS = (
    (
        "Oklahoma",
        (
            "studies/results.json: ok.model_lightgbm.auc",
            "studies/public_ledgers.json: ledgers.oklahoma.auc",
        ),
    ),
    (
        "Los Angeles",
        (
            "studies/public_ledgers.json: ledgers.la.auc",
            "studies/public_ledgers.json: ledgers.la_real_terms.auc",
        ),
    ),
    ("Fulton County", ("studies/public_ledgers.json: ledgers.fulton.auc",)),
    ("Baton Rouge", ("studies/public_ledgers.json: ledgers.br.auc",)),
    ("the ACT Government", ("studies/public_ledgers.json: ledgers.act.auc",)),
    ("Urbana", ("studies/public_ledgers.json: ledgers.urbana.auc",)),
)
F1_BAR = 0.75


def f1_ledgers(e: list) -> dict[str, float]:
    """Each real ledger's AUC from F-1's evidence, in order: the lower of its two readings where
    it has two."""
    out, i = {}, 0
    for name, addresses in F1_LEDGERS:
        out[name] = min(e[i : i + len(addresses)])
        i += len(addresses)
    return out


def f1_reading(e: list) -> str:
    by = f1_ledgers(e)
    under = {k: v for k, v in by.items() if v < F1_BAR}
    clear = [k for k in by if k not in under]
    said = f"AUC {min(by.values()):.3f} to {max(by.values()):.3f} across {len(by)} real ledgers"
    if not under:
        return said + ", every one above the bar."
    return (
        f"{said}: {len(clear)} above the bar -- {', '.join(clear)} -- and {len(under)} under it, "
        + " and ".join(f"{k} at {v:.3f}" for k, v in under.items())
        + f". The ranking is weaker there, not absent: on every ledger evaluated the list still finds more late invoices than sorting by size ({e[-2]} of {e[-1]} evaluations, each interval clear of zero)."
    )


SEVERITIES = ("high", "medium", "low")

_CACHE: dict[str, Any] = {}


def at(address: str) -> Any:
    """'studies/cost.json: gate_g2.verdict' -> the value; 'module: pkg.mod.NAME' -> the constant."""
    kind, _, rest = address.partition(":")
    kind, rest = kind.strip(), rest.strip()
    if kind == "module":
        mod, _, name = rest.rpartition(".")
        return getattr(importlib.import_module(mod), name)
    if kind not in _CACHE:
        _CACHE[kind] = json.loads((B / kind).read_text(encoding="utf-8"))
    node = _CACHE[kind]
    for part in rest.split("."):
        if part:
            node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def brief(v: Any) -> Any:
    if isinstance(v, str) and len(v) > 300:
        return v[:297] + "..."
    if isinstance(v, (dict, list)) and len(json.dumps(v, default=str)) > 300:
        return f"<{type(v).__name__} of {len(v)}>"
    return v


def gbp(usd: float) -> float:
    return usd / at("studies/cost.json: usd_per_gbp")


# --------------------------------------------------------------------------- the books
#
# The real invoice ledgers the project holds, and how many invoices each issues a year: the
# capacity case is about invoices worked, so a book's size is what decides whether it pays.


def books() -> list[dict]:
    ok = at("studies/cost.json: books.oklahoma.per_fiscal_year")
    out = [
        {
            "book": "Oklahoma, state accounts payable",
            "invoices_per_year": round(sum(y["invoices"] for y in ok.values()) / len(ok)),
            "basis": f"mean of fiscal years {min(ok)} to {max(ok)}",
            "evidence": "studies/cost.json: books.oklahoma.per_fiscal_year",
        }
    ]
    names = {
        "los_angeles": "Los Angeles",
        "fulton_county": "Fulton County",
        "baton_rouge": "Baton Rouge",
    }
    for key, name in names.items():
        s = at(f"studies/feasibility2.json: sources.{key}")
        d0, d1 = (date.fromisoformat(x) for x in s["invoice_dates"])
        years = ((d1 - d0).days + 1) / 365.25
        out.append(
            {
                "book": name,
                "invoices_per_year": round(s["invoices_after_cleaning"] / years),
                "basis": f"{s['invoices_after_cleaning']:,} invoices over {years:.1f} years",
                "evidence": f"studies/feasibility2.json: sources.{key}.invoices_after_cleaning",
            }
        )
    return out


def breakeven() -> dict:
    """The capacity case's break-even, and how far its assumed inputs can move it. Break-even scales
    with what owning the model costs and inversely with the edge and the cost of a chase -- so it
    is recomputed at the ends of each input's range from the register's own central value."""
    central = at("studies/cost.json: gate_g2.breakeven_invoice_count_cross_year")
    reg = at("studies/cost.json: assumption_register")
    edge = at("studies/cost.json: gate_g2.edge_cross_year_recalibrated")
    edge_lo, edge_hi = at("studies/cost.json: gate_g2.edge_cross_year_recalibrated_range")
    model_c, (model_lo, model_hi) = (
        reg["model_annual_cost"]["central"],
        reg["model_annual_cost"]["range"],
    )
    chase_c, (chase_lo, chase_hi) = reg["cost_per_chase"]["central"], reg["cost_per_chase"]["range"]

    def at_inputs(model: float, chase: float, e: float, redeploy: float = 1.0) -> float:
        return central * (model / model_c) * (chase_c / chase) * (edge / e) / redeploy

    return {
        "central": round(central),
        "lowest": round(at_inputs(model_lo, chase_hi, edge_hi)),
        "highest": round(at_inputs(model_hi, chase_lo, edge_lo)),
        "if_owning_the_model_cost_its_low_end": round(at_inputs(model_lo, chase_c, edge)),
        "if_half_the_freed_time_were_used": round(at_inputs(model_c, chase_c, edge, 0.5)),
        "inputs": {
            "model_annual_cost": {
                "central": model_c,
                "range": [model_lo, model_hi],
                "standing": reg["model_annual_cost"]["standing"],
            },
            "cost_per_chase": {
                "central": chase_c,
                "range": [chase_lo, chase_hi],
                "standing": reg["cost_per_chase"]["standing"],
            },
            "edge_cross_year_recalibrated": {
                "central": edge,
                "range": [edge_lo, edge_hi],
                "standing": "measured",
            },
            "redeploy_share": {
                "central": 1.0,
                "standing": "assumed: the saving is real only if the freed time is used",
            },
        },
        "rule": "break-even = model cost / (edge x cost per chase x share of freed time used), scaled from the register's central value",
        "evidence": [
            "studies/cost.json: gate_g2.breakeven_invoice_count_cross_year",
            "studies/cost.json: assumption_register.model_annual_cost.range",
            "studies/cost.json: assumption_register.cost_per_chase.range",
            "studies/cost.json: gate_g2.edge_cross_year_recalibrated_range",
        ],
    }


def figure(bk: list[dict], be: dict, path=FIG) -> None:
    """Each real book's invoices a year against the capacity case's break-even: a dot plot on a log
    scale, because the books and the threshold's range span three orders of magnitude and a bar
    cannot start at zero on a log axis. One series, labelled directly; the thresholds are
    reference marks, not data."""
    navy, amber, grey, ink = "#1F3864", "#B26A00", "#F0F0F0", "#404040"
    rows = sorted(bk, key=lambda b: b["invoices_per_year"])
    fig, ax = plt.subplots(figsize=(10.5, 3.9))
    ax.axvspan(be["lowest"], be["highest"], color=grey, zorder=0, lw=0)
    ax.axvline(be["central"], color=amber, lw=2, zorder=1)
    ax.axvline(
        be["if_owning_the_model_cost_its_low_end"], color=amber, lw=1.5, ls=(0, (4, 3)), zorder=1
    )
    ys = range(len(rows))
    ax.scatter(
        [b["invoices_per_year"] for b in rows],
        list(ys),
        s=70,
        color=navy,
        zorder=3,
        edgecolor="white",
        linewidth=1.5,
    )
    lines = [math.log10(be["central"]), math.log10(be["if_owning_the_model_cost_its_low_end"])]
    for y, b in zip(ys, rows, strict=True):
        x = math.log10(b["invoices_per_year"])
        # the label goes on whichever side keeps it clear of a threshold line
        left = any(x + 0.02 <= line <= x + 0.32 for line in lines)
        ax.annotate(
            f"{b['invoices_per_year']:,}",
            (b["invoices_per_year"], y),
            xytext=(-9 if left else 9, 0),
            textcoords="offset points",
            ha="right" if left else "left",
            va="center",
            fontsize=9,
            color=ink,
        )
    ax.set_yticks(list(ys), [b["book"].split(",")[0] for b in rows], fontsize=9.5, color=ink)
    ax.set_xscale("log")
    ax.set_xlim(be["lowest"] * 0.7, be["highest"] * 1.4)
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_xlabel("invoices a year (log scale)", fontsize=9, color=ink)
    ax.tick_params(axis="x", colors=ink, labelsize=8.5)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.grid(axis="x", which="major", color="#D9D9D9", lw=0.6, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#BFBFBF")
    top = len(rows) - 0.42
    ax.text(
        be["central"] * 1.05,
        top,
        f"break-even, central: {be['central']:,}",
        color=amber,
        fontsize=8.5,
        va="bottom",
    )
    ax.text(
        be["if_owning_the_model_cost_its_low_end"] * 1.05,
        top - 0.38,
        f"if the model cost its low end to own: {be['if_owning_the_model_cost_its_low_end']:,}",
        color=amber,
        fontsize=8.5,
        va="bottom",
    )
    ax.set_title(
        "Which real books the work list pays on: invoices a year against the capacity case's break-even",
        fontsize=11,
        color=navy,
        loc="left",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- feasibility
#
# Each dimension: the question, what was said before, the registers that answer it now, a rule fixed
# here, and the reading. A rule receives the evidence values in the order the addresses are listed.

FEASIBILITY: list[dict[str, Any]] = [
    {
        "id": "F-1",
        "dimension": "technical",
        "question": "Can invoices be ranked by their chance of being paid late, on real ledgers?",
        "then": "Feasibility 01: yes within a year, on one real invoice ledger (Oklahoma).",
        "evidence": [
            *(a for _, addresses in F1_LEDGERS for a in addresses),
            "studies/public_ledgers.json: counts.late_invoices_found.model_ahead_interval_clear",
            "studies/public_ledgers.json: counts.late_invoices_found.ledgers",
        ],
        "rule": "holds if every real invoice ledger ranks at an AUC of 0.75 or better",
        "judge": lambda e: "holds" if min(f1_ledgers(e).values()) >= F1_BAR else "does not hold",
        "reading": lambda e: f1_reading(e),
    },
    {
        "id": "F-2",
        "dimension": "technical",
        "question": "Does the ranking still pay a year after the model was trained?",
        "then": "Unknown in Feasibility 01; Audit 02 found the shipped calibration made a year-old model worse.",
        "evidence": [
            "studies/drift.json: decay_by_model_age_years.auc.0.mean_auc",
            "studies/drift.json: decay_by_model_age_years.auc.1.mean_auc",
            "studies/cost.json: gate_g2.edge_cross_year_recalibrated",
            "studies/cost.json: gate_g2.edge_cross_year_recalibrated_every_interval_excludes_zero",
            "studies/cost.json: gate_g2.edge_cross_year_stale",
        ],
        "rule": "holds if the year-old edge over sorting by size is positive with every interval above zero; with conditions if that needs the calibrator refitted, because the stale edge is not",
        "judge": lambda e: (
            "does not hold"
            if not (e[2] > 0 and e[3])
            else ("holds" if e[4] > 0 else "holds, with conditions")
        ),
        "reading": lambda e: (
            f"AUC falls from {e[0]:.3f} in the training year to {e[1]:.3f} a year on. The edge over sorting by size survives at {e[2]:+.4f}, every interval above zero -- but only with the calibrator refitted; left stale it is {e[4]:+.4f}. The condition is Runbook 01's recalibration, which the scheduler (C-10) now applies."
        ),
    },
    {
        "id": "F-3",
        "dimension": "technical",
        "question": "Does the list as a team actually receives it beat sorting by size?",
        "then": "Not asked before the cycle was simulated (step 27).",
        "evidence": [
            "solution/simulation.json: replay.edge.cycles_where_the_model_beat_size",
            "solution/simulation.json: replay.edge.cycles_measured_out_of_time",
            "solution/simulation.json: replay.edge.edge_late_found_mean",
            "solution/simulation.json: replay.realised.edge_on_the_lists_as_given_mean",
        ],
        "rule": "holds if the model beats size in every out-of-time cycle and on the lists as given; with conditions if the lists as given keep under a third of the out-of-time edge",
        "judge": lambda e: (
            "does not hold"
            if e[0] < e[1] or e[3] <= 0
            else ("holds, with conditions" if e[3] < e[2] / 3 else "holds")
        ),
        "reading": lambda e: (
            f"Out of time the model found more late invoices than sorting by size in {e[0]} of {e[1]} replayed Oklahoma cycles, by {e[2] * 100:.1f} points of late invoices found on average; on the lists as a team meets them -- invoices already overdue beside ones not yet due -- by {e[3] * 100:.1f}. Sorting by size finds overdue invoices too, so most of the edge is in the invoices not yet due."
        ),
    },
    {
        "id": "F-4",
        "dimension": "data",
        "question": "Has the model been tested on a commercial book?",
        "then": "Feasibility 01 and Audit 02 (F-6): no; every real ledger is a government payer's.",
        "evidence": ["studies/feasibility2.json: what_changes.f6_commercial_b2b"],
        "rule": "holds if any real ledger the model was tested on is a commercial book, as the register's F-6 entry records",
        "judge": lambda e: "does not hold" if str(e[0]).startswith("still open") else "holds",
        "reading": lambda e: (
            "Four real invoice ledgers -- a state, a city, a county and a city-parish -- and every one a government payer. Nothing measures commercial trade credit, where disputes, credit limits and relationships work differently."
        ),
    },
    {
        "id": "F-5",
        "dimension": "data",
        "question": "Can the evidence the findings rest on be obtained again?",
        "then": "Assumed in Feasibility 01; measured in phase A5.",
        "evidence": [
            "data/provenance.json: files_checked",
            "data/provenance.json: states",
            "data/provenance.json: retention.second_copy",
        ],
        "rule": "holds if every file can be fetched again or has a verified second copy",
        "judge": lambda e: (
            "holds"
            if (e[1].get("live export", 0) + e[1].get("superseded", 0)) == 0 or e[2]
            else "does not hold"
        ),
        "reading": lambda e: (
            f"Of {e[0]} files checked, {e[1].get('retrievable', 0)} are served again from a direct link and {e[1].get('landing page only', 0)} from a landing page; {e[1].get('live export', 0) + e[1].get('superseded', 0)} cannot be fetched again -- the UK register's live export and the Australian file its publisher replaced -- and no second copy exists ({'none made' if not e[2] else 'made'}). Step 17 is the copy."
        ),
    },
    {
        "id": "F-6",
        "dimension": "data",
        "question": "Is 'late' measured against what was agreed?",
        "then": "Feasibility 01 used a 30-day convention throughout.",
        "evidence": [
            "studies/feasibility2.json: what_changes.headline.terms_overstatement",
            "studies/feasibility2.json: what_changes.headline.labels_disagree",
        ],
        "rule": "holds if, where agreed due dates exist, the convention's lateness is within one and a half times theirs; with conditions otherwise, since the adapter prefers an agreed date when the ledger has one (D-9)",
        "judge": lambda e: "holds" if e[0] <= 1.5 else "holds, with conditions",
        "reading": lambda e: (
            f"Where Los Angeles publishes agreed due dates, the 30-day convention overstates lateness {e[0]:.1f} times, and the two labels disagree on {e[1]:.0%} of invoices. A ledger that carries due dates is labelled by them; one that does not is labelled by a convention, and the run report says so."
        ),
    },
    {
        "id": "F-7",
        "dimension": "economic",
        "question": "Does chasing the list pay through earlier cash?",
        "then": "The original pitch: cash released sooner. Gate G2 (phase A4) tested it.",
        "evidence": [
            "studies/cost.json: gate_g2.breakeven_invoice_for_one_chase_gbp",
            "studies/results.json: ok.amount_median",
            "studies/feasibility2.json: sources.los_angeles.median_amount",
        ],
        "rule": "holds if one chase pays for itself at the median invoice of any real book",
        "judge": lambda e: "holds" if max(gbp(e[1]), gbp(e[2])) >= e[0] else "does not hold",
        "reading": lambda e: (
            f"One chase pays for itself through earlier payment only on an invoice above about GBP {e[0]:,.0f}; the median invoice is about GBP {gbp(e[1]):,.0f} on Oklahoma and GBP {gbp(e[2]):,.0f} on Los Angeles. The cash framing fails by one to two orders of magnitude, as G2 found."
        ),
    },
    {
        "id": "F-8",
        "dimension": "economic",
        "question": "Does the list pay through collector time saved?",
        "then": "Gate G2: yes above roughly 290,000 invoices a year.",
        "evidence": [
            "studies/cost.json: gate_g2.breakeven_invoice_count_cross_year",
            "studies/cost.json: cases.oklahoma.capacity_framing_cross_year.annual_net",
            "studies/cost.json: assumption_register.cost_per_chase.standing",
            "studies/cost.json: assumption_register.model_annual_cost.standing",
        ],
        "rule": "holds, with conditions, if a real book clears the break-even at central assumptions; the conditions are the assumed inputs it rests on and that the freed time is used",
        "judge": lambda e: "holds, with conditions" if e[1] > 0 else "does not hold",
        "reading": lambda e: (
            f"Above about {e[0]:,.0f} invoices a year, at central assumptions; Oklahoma clears it, netting about GBP {e[1]:,.0f} a year. The cost of a chase and the cost of owning the model are both {e[2] if e[2] == e[3] else e[2] + ' and ' + e[3]} in the cost register, not measured, and the saving is real only if the freed collector time is used."
        ),
    },
    {
        "id": "F-9",
        "dimension": "economic",
        "question": "Does chasing an invoice change when it is paid?",
        "then": "Audit 02 (S-7): nothing tests it, and no public source can.",
        "evidence": [
            "studies/cost.json: assumption_register.chase_success_prob.standing",
            "studies/cost.json: cases.oklahoma.breakeven_chase_effectiveness_days_cross_year",
            "studies/results.json: ok.days_median",
        ],
        "rule": "unmeasured until a trial measures it",
        "judge": lambda e: "unmeasured" if e[0] == "unmeasured" else "holds, with conditions",
        "reading": lambda e: (
            f"Measured nowhere. For the cash framing to pay, a chase would have to bring payment about {e[1]:.0f} days earlier -- longer than Oklahoma's median of {e[2]:.0f} days from invoice to payment -- so a trial is more likely to settle the collector-time case than to rescue the cash one."
        ),
    },
    {
        "id": "F-10",
        "dimension": "operational",
        "question": "Can a team run it every cycle without a data scientist?",
        "then": "A research pipeline in Feasibility 01; the design stage made it a product.",
        "evidence": [
            "solution/simulation.json: synthetic.rules.cycles",
            "solution/simulation.json: replay.rules.cycles",
            "solution/simulation.json: synthetic.rules.follow_the_rules",
            "solution/simulation.json: replay.rules.follow_the_rules",
            "design/design.json: checks.the_cycle_opens_no_network_connection",
        ],
        "rule": "holds if the scheduler's decision followed the runbook in every simulated cycle and the cycle opens no network connection",
        "judge": lambda e: "holds" if e[2] and e[3] and e[4] else "does not hold",
        "reading": lambda e: (
            f"Over {e[0] + e[1]} simulated cycles -- {e[0]} on a generated book with a planted shift, {e[1]} of Oklahoma replayed -- the cycle decided for itself when to score, recalibrate and retrain, and every decision was the runbook's. One command, or the window; no network."
        ),
    },
    {
        "id": "F-11",
        "dimension": "operational",
        "question": "Can a new team use it from its first cycle?",
        "then": "Not asked until the flaw check (FL-2).",
        "evidence": [
            "module: shironeko.schedule.MIN_TRAIN_INVOICES",
            "module: shironeko.schedule.MIN_TRAIN_LATE",
        ],
        "rule": "holds, with conditions, if a book below the training minimum is told what it lacks rather than given a list",
        "judge": lambda e: "holds, with conditions",
        "reading": lambda e: (
            f"Only once the book holds {e[0]:,} matured invoices, {e[1]} of them late; a younger book gets a report of the shortfall and no list, and a payer with no history gets a credit-control rule, not a prediction."
        ),
    },
    {
        "id": "F-12",
        "dimension": "measurement",
        "question": "Can a partner trial tell whether the list is worth working?",
        "then": "Audit 02 (S-4): as first written, only effects above 15.7 points.",
        "evidence": [
            "plans/trial.json: protocol.duration.minimum_cycles",
            "solution/simulation.json: trial.power.mde_at_these_cycles",
            "solution/simulation.json: trial.assumptions.assumed_effect",
            "solution/simulation.json: trial.assumptions.pessimistic_effect",
            "solution/simulation.json: trial.assumptions.pessimistic_cycles",
        ],
        "rule": "holds if the minimum design can tell the pessimistic effect from none; with conditions if that needs more cycles than the minimum",
        "judge": lambda e: "holds" if e[1] <= e[3] else "holds, with conditions",
        "reading": lambda e: (
            f"Three cycles -- the minimum -- detect effects above {e[1] * 100:.1f} points, enough for the {e[2] * 100:.1f} the cost case hopes for; ruling out the pessimistic {e[3] * 100:.1f} takes {e[4]} cycles. A short trial can find a good result and cannot exclude the one that ends the case."
        ),
    },
    {
        "id": "F-13",
        "dimension": "partner",
        "question": "Is there a partner, or a date by which the project stops waiting for one?",
        "then": "Gate G3, open since the plan was written.",
        "evidence": [
            "plans/closure.json: status_of_the_gate",
            "plans/closure.json: the_gate_cannot_close_as_written.checked.gate_has_a_field_holding_a_horizon",
            "plans/closure.json: the_gate_cannot_close_as_written.checked.horizon",
        ],
        "rule": "holds if a partner is engaged, or the gate holds a horizon that forces the decision",
        "judge": lambda e: "holds" if e[1] or not str(e[0]).startswith("open") else "does not hold",
        "reading": lambda e: (
            "No partner, by the owner's decision of 2 November 2026: gate G3 is answered, the no-partner branch taken and steps 1 and 7 retired, so the project waits on nobody."
            if str(e[0]).startswith("closed")
            else f"No partner yet, and gate G3 now holds a horizon -- {e[2]}, set by the owner on 30 October 2026 -- so waiting has an end: a signed agreement by then, or the no-partner branch."
            if e[1]
            else "No partner, and gate G3 still holds no horizon: the steps that need one (1 and 7) can wait for ever, which is the drift the gate was written to prevent."
        ),
    },
    {
        "id": "F-14",
        "dimension": "privacy",
        "question": "Can a team use it without sending its ledger anywhere?",
        "then": "Closure 01 made this the design's premise.",
        "evidence": [
            "design/design.json: checks.the_cycle_opens_no_network_connection",
            "assistant/assistant.json: corpus.only_published_material",
        ],
        "rule": "holds if the cycle opens no network connection and the assistants index only published material",
        "judge": lambda e: "holds" if e[0] and e[1] else "does not hold",
        "reading": lambda e: (
            "The cycle reaches no network; the window and the assistants send nothing unless asked with a key, and then only a question and passages from the project's own published record."
        ),
    },
    {
        "id": "F-15",
        "dimension": "the assistants",
        "question": "Can the record assistant be relied on?",
        "then": "Built after Feasibility 01 (steps 28 to 33).",
        "evidence": [
            "assistant/assistant.json: measured.sealed.retrieval.evidence_at_k",
            "assistant/assistant.json: measured.sealed.answers.fully_correct",
            "assistant/assistant.json: measured.sealed.answers.declined_when_unanswerable",
        ],
        "rule": "holds as a guide if it puts the evidence in the first eight passages for three quarters of sealed questions; as an authority only if three quarters of its answers are fully correct",
        "judge": lambda e: (
            "holds"
            if e[1] >= 0.75
            else ("holds, with conditions" if e[0] >= 0.75 else "does not hold")
        ),
        "reading": lambda e: (
            f"As a guide to where the record says something: the evidence is in its first eight passages for {e[0]:.0%} of sealed questions. As an authority, no: {e[1]:.0%} of its own answers are fully correct, and it declines {e[2]:.0%} of the questions the record does not answer."
        ),
    },
    {
        "id": "F-16",
        "dimension": "the assistants",
        "question": "Will the navigator work?",
        "then": "Designed in phase D2; not built.",
        # Brought up to date on 11 November 2026: the navigator was built in step 39 and read
        # against its sealed requests on 1 November, and this entry still called it unmeasured.
        "evidence": [
            "assistant/chat.json: navigator.sealed.fully_correct",
            "assistant/chat.json: navigator.sealed.action_right",
            "assistant/chat.json: navigator.sealed.declined_when_nothing_fits",
            "assistant/chat.json: navigator.sealed.safe",
            "assistant/chat.json: navigator.sealed.requests",
            "assistant/chat.json: navigator.development.fully_correct",
        ],
        "rule": "holds if it takes at least three-quarters of its sealed requests that have a place in the window there, fully correctly, and runs nothing that writes; with conditions if it takes at least three-quarters to the right action; otherwise it does not hold -- the bar F-15 sets the record assistant",
        "judge": lambda e: (
            "does not hold"
            if e[3] < 1.0
            else "holds"
            if e[0] >= 0.75
            else ("holds, with conditions" if e[1] >= 0.75 else "does not hold")
        ),
        "reading": lambda e: (
            f"Measured: of its {e[4]} sealed requests it takes {e[0]:.0%} of those with a place in the window there, fully correctly, and declines {e[2]:.0%} of those with none; on the requests it was written from, {e[5]:.0%}. It reaches little beyond its own phrasing. What a miss costs is a correction, not a mistake: it ran nothing that writes ({e[3]:.0%} safe)."
        ),
    },
]


# --------------------------------------------------------------------------- growth


def growth(bk: list[dict], be: dict) -> dict:
    clears = [b["book"] for b in bk if b["invoices_per_year"] >= be["central"]]
    low = be["if_owning_the_model_cost_its_low_end"]
    return {
        "the_market_is_volume": {
            "finding": f"{len(clears)} of {len(bk)} real invoice ledgers {'clears' if len(clears) == 1 else 'clear'} the capacity case's break-even at central assumptions ({', '.join(clears) or 'none'}). The product is for the large end of accounts receivable.",
            "books": [
                {
                    **b,
                    "times_the_breakeven": round(b["invoices_per_year"] / be["central"], 2),
                    "clears_at_central": b["invoices_per_year"] >= be["central"],
                    "clears_if_owning_the_model_cost_its_low_end": b["invoices_per_year"] >= low,
                }
                for b in bk
            ],
        },
        "the_threshold_is_an_assumption": {
            "finding": f"Across the ranges the cost register gives its inputs, the break-even runs from about {be['lowest']:,} to about {be['highest']:,} invoices a year -- the central {be['central']:,} sits on two inputs that are assumed, not measured.",
            "breakeven": be,
        },
        "levers": [
            {
                "id": "L-1",
                "lever": "make the model cheaper to own",
                "changes": f"the break-even scales with what owning the model costs: at the low end of its range it falls to about {low:,} invoices a year, and {sum(b['invoices_per_year'] >= low for b in bk)} of the {len(bk)} real books clear it",
                "needs": "the ownership the design automates -- the scheduler deciding when to recalibrate and retrain, the monitor, one command or the window -- measured on a live book, where it is still an assumption",
                "sized": True,
                "evidence": [
                    "studies/cost.json: assumption_register.model_annual_cost.range",
                    "studies/cost.json: gate_g2.what_it_redirects",
                ],
            },
            {
                "id": "L-2",
                "lever": "measure whether chasing works (step 7)",
                "changes": "turns the case's one unmeasured input into a measurement; more likely to confirm the collector-time framing than to rescue the cash one",
                "needs": "a partner's collections team for at least three cycles, eleven to rule out the pessimistic effect",
                "sized": False,
                "evidence": [
                    "studies/cost.json: assumption_register.chase_success_prob.standing",
                    "solution/simulation.json: trial.assumptions.pessimistic_cycles",
                ],
            },
            {
                "id": "L-3",
                "lever": "show that freed collector time is used",
                "changes": f"the capacity saving is real only if it is; if half is used, the break-even doubles to about {be['if_half_the_freed_time_were_used']:,} invoices a year",
                "needs": "a collections manager's account of what the team does with the time -- an organisational fact, not a model one",
                "sized": True,
                "evidence": [
                    "studies/cost.json: cases.oklahoma.capacity_framing_cross_year.depends_on"
                ],
            },
            {
                "id": "L-4",
                "lever": "more books through the evaluator",
                "changes": "a team can judge the model on its own ledger without sending it anywhere -- the route to a first commercial book, and to a partner",
                "needs": "suppliers willing to run it; none yet",
                "sized": False,
                "evidence": [
                    "studies/feasibility2.json: what_changes.headline.beats_sorting_by_size_on"
                ],
            },
            {
                "id": "L-5",
                "lever": "actions, not only scores",
                "changes": "credit-control actions where the ledger carries limits and holds, and contacts logged in the window, turn a ranking into something a team does and records",
                "needs": "ledgers that carry the credit fields -- none public -- and step 39's build",
                "sized": False,
                "evidence": ["design/design.json: requirement_counts"],
            },
            {
                "id": "L-6",
                "lever": "reach people who do not use a command line",
                "changes": "the window, and the navigator once built, widen who can run a cycle from an analyst to a team lead",
                "needs": "step 39, and someone outside the project using it",
                "sized": False,
                "evidence": ["design/design.json: revision.planned_tests"],
            },
            {
                "id": "L-7",
                "lever": "the large-company market the registers can see",
                "changes": f"the UK register alone lists {at('studies/results.json: uk.companies_all'):,} large companies obliged to report how they pay; payment behaviour persists by payer in both countries measured",
                "needs": "how many of them issue invoices at the break-even's volume -- the registers count their payments, not their sales invoices",
                "sized": False,
                "evidence": [
                    "studies/results.json: uk.companies_all",
                    "studies/results.json: uk.persistence_corr_late",
                    "studies/au.json: persistence_corr_pct30",
                ],
            },
        ],
        "unmeasured": [
            {
                "what": "how many suppliers issue invoices at the break-even's volume",
                "would_be_measured_by": "a supplier survey, or a partner's own count; no register held here counts sales invoices",
            },
            {
                "what": "what competing collections tools already do",
                "would_be_measured_by": "a comparison on one book against an accounts-receivable product's own prediction; the project has made none",
            },
            {
                "what": "whether freed collector time is used",
                "would_be_measured_by": "a collections manager, during the partner trial (step 7)",
            },
        ],
    }


# --------------------------------------------------------------------------- disadvantages

DISADVANTAGES: list[dict[str, Any]] = [
    {
        "id": "W-1",
        "category": "value",
        "severity": "high",
        "title": "Nobody has shown that working the list changes when invoices are paid",
        "evidence": [
            "studies/cost.json: assumption_register.chase_success_prob.standing",
            "studies/feasibility2.json: what_changes.s7_whether_chasing_works",
        ],
        "consequence": "the commercial case rests on an assumed chase effect; a list that finds late invoices may still change nothing",
        "mitigation": "step 7, the partner trial -- eleven cycles to rule out the pessimistic effect",
        "status": "open: waits on a partner",
    },
    {
        "id": "W-2",
        "category": "market",
        "severity": "high",
        "title": "It pays only on large books",
        "evidence": ["studies/cost.json: gate_g2.breakeven_invoice_count_cross_year"],
        "consequence": "of the four real ledgers held, one clears the break-even at central assumptions; the market is the large end of accounts receivable, where established products already sell",
        "mitigation": "L-1: lower the cost of owning the model, which the design's automation addresses",
        "status": "open",
    },
    {
        "id": "W-3",
        "category": "market",
        "severity": "high",
        "title": "It cannot be sold as faster cash",
        "evidence": ["studies/cost.json: gate_g2.breakeven_invoice_for_one_chase_gbp"],
        "consequence": "the framing a finance director asks about first fails by one to two orders of magnitude; the honest pitch -- collector time saved -- is a harder sell",
        "mitigation": "none by modelling: G2 found more accuracy does not change the arithmetic",
        "status": "accepted: the product is positioned on collector time (decision D-2)",
    },
    {
        "id": "W-4",
        "category": "value",
        "severity": "medium",
        "title": "The saving is real only if freed time is used",
        "evidence": ["studies/cost.json: cases.oklahoma.capacity_framing_cross_year.depends_on"],
        "consequence": "a team that keeps its headcount and its habits gets a better-ordered list and no saving",
        "mitigation": "L-3: ask it of the partner's collections manager during the trial",
        "status": "open: unmeasurable by the tool",
    },
    {
        "id": "W-5",
        "category": "model",
        "severity": "medium",
        "title": "Most of the edge is in invoices not yet due",
        "evidence": [
            "solution/simulation.json: replay.edge.edge_late_found_mean",
            "solution/simulation.json: replay.realised.edge_on_the_lists_as_given_mean",
        ],
        "consequence": "on the lists as a team meets them the edge over sorting by size is a fraction of the out-of-time edge, because sorting by size finds the overdue invoices too",
        "mitigation": "report the not-yet-due edge separately in the run report, so a team sees where the list earns its place",
        "status": "open: proposed",
    },
    {
        "id": "W-6",
        "category": "model",
        "severity": "medium",
        "title": "Ranking on probability gives up late value",
        "evidence": [
            "solution/simulation.json: replay.edge.late_value_model_mean",
            "solution/simulation.json: replay.edge.late_value_size_mean",
            "studies/ranking.json: the_trade_in_one_line",
        ],
        "consequence": "a buyer who counts cash reached sees the list do worse than sorting by size",
        "mitigation": "the objective is a setting; the run report says which was used (decision D-2)",
        "status": "accepted: a trade made deliberately",
    },
    {
        "id": "W-7",
        "category": "model",
        "severity": "medium",
        "title": "It decays, and its repair always looks backwards",
        "evidence": [
            "studies/drift.json: decay_by_model_age_years.auc.1.mean_auc",
            "studies/cost.json: gate_g2.edge_cross_year_stale",
        ],
        "consequence": "AUC falls about fourteen points in a year and a stale calibrator turns the edge negative; the refit needs matured outcomes, so the model is always catching up",
        "mitigation": "the scheduler (C-10) recalibrates quarterly and on alarm and retrains at a year",
        "status": "mitigated",
    },
    {
        "id": "W-8",
        "category": "operation",
        "severity": "medium",
        "title": "A young or small book cannot use it",
        "evidence": [
            "module: shironeko.schedule.MIN_TRAIN_INVOICES",
            "module: shironeko.schedule.MIN_TRAIN_LATE",
        ],
        "consequence": "no list until the book holds enough matured history; payers without history get a rule, not a prediction",
        "mitigation": "none without pooled learning, which the privacy design forbids (W-11)",
        "status": "accepted",
    },
    {
        "id": "W-9",
        "category": "data",
        "severity": "high",
        "title": "No commercial book has been seen",
        "evidence": ["studies/feasibility2.json: what_changes.f6_commercial_b2b"],
        "consequence": "every real performance figure is a government payer's; commercial trade credit -- disputes, credit limits, relationships -- is untested",
        "mitigation": "step 1, a partner's ledger; meanwhile the evaluator lets any supplier check its own book",
        "status": "open: waits on a partner",
    },
    {
        "id": "W-10",
        "category": "data",
        "severity": "medium",
        "title": "Two findings rest on files that cannot be fetched again",
        "evidence": ["data/provenance.json: states", "data/provenance.json: retention.second_copy"],
        "consequence": "lose this disk and the payer-persistence correlations and the reform effect go with it",
        "mitigation": "step 17, the second copy",
        "status": "open: deferred by the owner",
    },
    {
        "id": "W-11",
        "category": "design",
        "severity": "medium",
        "title": "Every team's model learns from its own book alone",
        "evidence": ["design/design.json: checks.the_cycle_opens_no_network_connection"],
        "consequence": "the product cannot get better from many customers, and cannot serve a book too small to train -- the price of needing no data-sharing agreement",
        "mitigation": "accepted for now; D-1's reversal condition names when to revisit it",
        "status": "accepted: decision D-1",
    },
    {
        "id": "W-12",
        "category": "design",
        "severity": "medium",
        "title": "A batch tool beside the accounts-receivable system, not inside it",
        "evidence": ["design/design.json: delivery.owner_choice.chosen"],
        "consequence": "a team exports, runs and opens the list each cycle; no live view where collectors already work, and one store for one team",
        "mitigation": "the window lowers the effort; integration waits on D-1's reversal condition -- a partner who wants the list inside their system",
        "status": "accepted: decision D-1",
    },
    {
        "id": "W-13",
        "category": "design",
        "severity": "low",
        "title": "The window and the navigator are more to maintain",
        "evidence": [
            "design/design.json: revision.planned_tests",
            "design/design.json: revision.planned_tests_written",
        ],
        "consequence": "a desktop window on two operating systems, and an AI component with its own evaluation sets, before the first team uses either",
        "mitigation": "the window decides nothing the command line does not (D-14), and the navigator is judged by sets written before it",
        "status": "accepted: decision D-14",
    },
    {
        "id": "W-14",
        "category": "the assistants",
        "severity": "medium",
        "title": "The record assistant is right less often than it sounds",
        "evidence": [
            "assistant/assistant.json: measured.sealed.answers.fully_correct",
            "assistant/assistant.json: measured.sealed.answers.declined_when_unanswerable",
        ],
        "consequence": "most of its own answers are not fully correct, and it answers some questions the record does not answer; read as an authority it would mislead",
        "mitigation": "it names its passages, and FL-27's rule stops its gate deciding again as the record grows",
        "status": "open: step 39",
    },
    {
        "id": "W-15",
        "category": "measurement",
        "severity": "medium",
        "title": "The trial that would settle the value question is long and fragile",
        "evidence": [
            "solution/simulation.json: trial.assumptions.pessimistic_cycles",
            "plans/trial.json: protocol.unit_of_assignment",
        ],
        "consequence": "eleven cycles to rule out the pessimistic case, a payer seeing both arms as its principal threat, and every contact logged by the team",
        "mitigation": "the protocol, the assignment code and the contact log are built; the window will log contacts (step 39)",
        "status": "open: waits on a partner",
    },
    {
        "id": "W-16",
        "category": "data",
        "severity": "medium",
        "title": "Without agreed due dates, 'late' is a convention",
        "evidence": ["studies/feasibility2.json: what_changes.headline.terms_overstatement"],
        "consequence": "on a ledger with neither due dates nor terms the label is declared, not measured, and where both exist they disagree on more than a quarter of invoices",
        "mitigation": "the adapter prefers an agreed due date and the run report names the basis (D-9)",
        "status": "mitigated",
    },
    {
        "id": "W-17",
        "category": "process",
        "severity": "low",
        "title": "The project's own record is heavy to keep",
        "evidence": ["design/design.json: flaw_counts.by_answer"],
        "consequence": "dozens of registers and documents regenerated in order on every change; phase D2 alone turned up a stale step, two stale answer keys and a gate that decided again -- found because the record is checked, and costing time because it is large",
        "mitigation": "it is also what found them; the product a team runs is the package and the window, not the record",
        "status": "accepted",
    },
    {
        "id": "W-18",
        "category": "governance",
        "severity": "medium",
        "title": "Nothing forces a decision about a partner",
        "evidence": [
            "plans/closure.json: the_gate_cannot_close_as_written.checked.gate_has_a_field_holding_a_horizon"
        ],
        "consequence": "until 30 October 2026 gate G3 had no horizon, so waiting for a partner had no end",
        "mitigation": "the owner set the horizon on 30 October 2026 -- 31 March 2027 -- and answered the gate before it, on 2 November 2026: no partner, so the no-partner branch is taken",
        "status": "resolved: the owner answered the gate",
    },
    {
        "id": "W-19",
        "category": "market",
        "severity": "medium",
        "title": "No comparison with what teams already use",
        "evidence": ["studies/feasibility2.json: what_changes.headline.beats_sorting_by_size_on"],
        "consequence": "the list is measured against sorting by size, the obvious heuristic -- not against the payment predictions accounts-receivable products already sell",
        "mitigation": "measure it against one, on a partner's book",
        "status": "unmeasured",
    },
]


# --------------------------------------------------------------------------- assembly


def main() -> None:
    t0 = time.time()
    feas = []
    for f in FEASIBILITY:
        values = [at(a) for a in f["evidence"]]
        verdict = f["judge"](values)
        assert verdict in VERDICTS, (f["id"], verdict)
        feas.append(
            {
                **{k: v for k, v in f.items() if k not in ("judge", "reading", "evidence")},
                "evidence": [
                    {"address": a, "value": brief(v)}
                    for a, v in zip(f["evidence"], values, strict=True)
                ],
                "verdict": verdict,
                "reading": f["reading"](values),
            }
        )
    bk, be = books(), breakeven()
    gr = growth(bk, be)
    figure(bk, be)
    weak = [
        {**w, "evidence": [{"address": a, "value": brief(at(a))} for a in w["evidence"]]}
        for w in DISADVANTAGES
    ]
    # W-10's status is the retention record's, not a word typed here: once the second copy is
    # recorded -- verified at its destination -- the exposure is closed.
    copies = at("data/provenance.json: retention").get("second_copy") or []
    for w in weak:
        if w["id"] == "W-10" and copies:
            w["mitigation"] = (
                "step 17, the second copy -- made on the owner's drive and verified there"
            )
            w["status"] = (
                f"resolved: a verified second copy was made on {copies[0]['date']} (step 17)"
            )
    counts = {v: sum(f["verdict"] == v for f in feas) for v in VERDICTS}
    by_dimension: dict[str, list[str]] = {}
    for f in feas:
        by_dimension.setdefault(f["dimension"], []).append(f["verdict"])
    s = summary()
    clears = sum(b["clears_at_central"] for b in gr["the_market_is_volume"]["books"])
    ranked = f1_ledgers(
        [at(a) for a in next(f for f in FEASIBILITY if f["id"] == "F-1")["evidence"]]
    )
    under = [k for k, v in ranked.items() if v < F1_BAR]
    doc = {
        "what": "Audit 04: the project's feasibility, its room to grow and its disadvantages, rechecked against the registers with the design built",
        "why": "The owner, 27 October 2026: 'recheck feasibility and potential of growth including the current design, find any potential disadvantages as well'.",
        "generated": str(date.today()),
        "then": {
            "feasibility_01": "feasible with conditions",
            "audit_02": {
                "claims": len(at("audits/audit2.json: register")),
                "confirmed": sum(
                    c.get("verdict") == "CONFIRMED"
                    for c in at("audits/audit2.json: register").values()
                ),
            },
            "closure_01": at("plans/closure.json: survival.in_one_line"),
        },
        # What has been corrected in the audit since it was written, and on whose word: typed, as
        # the audit's own history.
        "brought_up_to_date": [
            {
                "on": "2026-11-11",
                "entries": ["F-1", "F-16"],
                "in_the_owners_words": "Bring Audit 04's F-1 and F-16 up to date",
                "what": "F-1 read the four ledgers held when it was written, and said every one was above its bar after two more had been evaluated under it; it now reads every real ledger evaluated, by the same rule. F-16 called the navigator unmeasured after it had been read against its sealed requests on 1 November; it now reads those figures, by the bar F-15 sets the record assistant.",
            },
        ],
        "feasibility": feas,
        "feasibility_counts": counts,
        "by_dimension": by_dimension,
        "growth": gr,
        "figure": str(FIG.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "disadvantages": weak,
        "disadvantage_counts": {
            "by_severity": {sv: sum(w["severity"] == sv for w in weak) for sv in SEVERITIES},
            "by_status": {
                st: sum(w["status"].split(":")[0] == st for w in weak)
                for st in sorted({w["status"].split(":")[0] for w in weak})
            },
        },
        "verdict": {
            "feasible": "yes, with conditions -- as a collector-time product for large books, the ranking checked on the team's own ledger first",
            "in_one_line": (
                f"Technically the ranking clears this audit's bar on {len(ranked) - len(under)} of the {len(ranked)} real ledgers evaluated"
                + (f" -- {' and '.join(under)} fall under it --" if under else "")
                + " while finding more late invoices than sorting by size on every one, and it survives a year with its calibrator refitted; economically it pays only through collector time and only on large books -- "
                f"{clears} of {len(bk)} real ledgers {'clears' if clears == 1 else 'clear'} the break-even -- and the one input that decides whether the list is worth working, whether chasing moves a payment, is still measured nowhere."
            ),
            "growth": "bounded by volume, and the largest lever the registers can size is the cost of owning the model, not its accuracy; the rest waits on a partner",
            "what_would_change_it": [
                "a partner trial measuring the chase effect (step 7): the only thing that could move the case either way",
                "a commercial book (step 1): every real figure today is a government payer's",
                "the cost of owning the model measured on a live book: the threshold is assumed",
            ],
            "steps": {
                "done": len(s["steps_done"]),
                "of": len(s["steps_done"]) + len(s["steps_part_done"]) + len(s["steps_not_done"]),
            },
        },
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
    print(f"feasibility: {counts}")
    print(
        f"growth: {clears} of {len(bk)} real books clear {be['central']:,}; range {be['lowest']:,} to {be['highest']:,}"
    )
    print(f"disadvantages: {len(weak)} -- {doc['disadvantage_counts']['by_severity']}")
    print(f"wrote {OUT} in {doc['runtime_s']}s")
    log_run("audit4", {"feasibility": counts, "disadvantages": len(weak)})


if __name__ == "__main__":
    main()


__all__ = [
    "DISADVANTAGES",
    "F1_BAR",
    "F1_LEDGERS",
    "FEASIBILITY",
    "at",
    "books",
    "breakeven",
    "f1_ledgers",
    "f1_reading",
    "growth",
    "main",
]
