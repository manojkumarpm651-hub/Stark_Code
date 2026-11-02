# ruff: noqa: E501
"""The Oklahoma long series: how a model ages over the years the publisher kept, and what five
years could not show. Phase A11, step 54.

Gate G1's drift study (b2b7_drift.py) measured the base rate, a model's decay and its calibration
over FY2017-FY2021: four year-on-year moves, and a model at most four years old. Every cross-year
finding since -- agency history decays, payee history transfers, calibration drifts where ranking
holds -- rests on those four moves. The publisher kept the series back to FY2008, under the same
licence and in the same 29-column layout as FY2017-FY2019, and this reads all nine older years.

Which of them join is not this script's choice. Each is judged by the rules in
shironeko.data.long_series, fixed on 2 November 2026 before any of them was read; the one rule
amended after reading is recorded with what it changed. The five-year series is not touched: its
loader is frozen, its span is unchanged, and every figure published on it stands.

What it answers -- the drift study's questions, over the long series:
  L1  which of the nine older years join, and why each that does not is left out
  L2  how much the late rate moves year to year, against the five-year figures
  L3  whether the years acquired splice onto the years held: the move at FY2016-FY2017 against
      every other, and the layout boundary at FY2019-FY2020 read again against more moves
  L4  how fast ranking decays with a model's age, now up to the series' length
  L5  how fast calibration decays over the same ages
  L6  payer turnover, once the series is long enough for 'new' to mean new
  L7  which history transfers across years, on every consecutive pair rather than four
  L8  whether the five-year recommendations survive: the alert threshold, the retraining interval

The drift study's features, parameters, label (paid more than 45 days after the invoice date),
cap of rows per year, seed and fit/score halves, so a difference between the two is the span,
not the method.

Writes reports/b2b7/studies/long_series.json and reports/figures/b2b7/studies/long1_*.png.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_long_series.py"
"""

from __future__ import annotations

import json
import time
import warnings
from datetime import date

import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from shironeko.data.long_series import (  # noqa: E402
    AMENDMENTS,
    HELD_YEARS,
    LONG_YEARS,
    RULES,
    SERIES,
    attach_long_history,
    comparability,
    header_difference,
    headers,
    load_ok_long_series,
    load_ok_year,
)
from shironeko.paths import FIGURES, REPORTS  # noqa: E402
from shironeko.runs import record as log_run  # noqa: E402
from shironeko.tuning import OK_FEATURES, OK_PARAMS  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

warnings.filterwarnings("ignore")
FIG = FIGURES / "b2b7" / "studies"
OUT = REPORTS / "b2b7" / "studies" / "long_series.json"
DRIFT = REPORTS / "b2b7" / "studies" / "drift.json"
SEED = 42  # the drift study's
PER_YEAR_CAP = 120_000  # the drift study's
FEATS = OK_FEATURES
EXO = ["log_amt", "n_lines", "month", "dow"]
AG = ["ag_n", "ag_mean_days", "ag_late_rate"]
VE = ["ve_n", "ve_mean_days", "ve_late_rate"]
NAVY, GREY, GOLD, RED = "#1F3864", "#8A8A8A", "#C99A2E", "#B3392F"


def r(x, n=4):
    if x is None:
        return None
    if isinstance(x, float) and (np.isnan(x) or np.isinf(x)):
        return None
    return round(float(x), n)


def top_decile_gap(y, p, frac=0.1):
    k = max(1, int(frac * len(y)))
    t = np.argsort(-p)[:k]
    return float(p[t].mean() - y[t].mean())


def gbm(seed=SEED):
    return lgb.LGBMClassifier(**OK_PARAMS, random_state=seed, verbose=-1)


def decide() -> tuple[list[dict], dict]:
    """L1: every year of FY2008-FY2021 judged by the rules, and each readable year's record."""
    older = json.loads((SERIES / "DISCOVERY_OLDER.json").read_text(encoding="utf-8"))["years"]
    man = json.loads((SERIES / "MANIFEST.json").read_text(encoding="utf-8"))
    records, layouts = {}, {}
    for fy in LONG_YEARS:
        layouts[fy] = headers(fy)
        unreadable = any(v is None for v in layouts[fy].values())
        records[fy] = None if unreadable else load_ok_year(fy)[1]
    decisions = []
    for fy in LONG_YEARS:
        elsewhere = {
            n
            for y, rec in records.items()
            if y != fy and rec
            for n in rec["inspection"]["rows_by_file"].values()
        }
        licence = older[str(fy)]["licence"] if str(fy) in older else man.get("licence")
        c = comparability(fy, records[fy], licence, layouts[fy], elsewhere)
        if c.get("unread_files"):
            # where each refused header departs from the layout it is closest to, recorded so the
            # document reports what the file says rather than what someone remembers it saying
            c["header_differences"] = {f: header_difference(SERIES / f) for f in c["unread_files"]}
        decisions.append(c)
    return decisions, records


def months_text(periods: list[pd.Period]) -> str:
    """'August and December 2008, June 2009': months grouped under their year, in order."""

    def joined(xs: list[str]) -> str:
        return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]

    by_year: dict[int, list[str]] = {}
    for p in periods:
        by_year.setdefault(p.year, []).append(p.strftime("%B"))
    return ", ".join(f"{joined(ms)} {y}" for y, ms in by_year.items())


def why_out(c: dict, rec: dict | None) -> dict[str, str]:
    """For a year left out, one clause per rule it failed, from its own counts."""
    if c["checks"].get("layout") is False:
        diffs = c.get("header_differences", {})
        where = "; ".join(
            f"{f} names column {d['column']} '{d['found']}' where {d['closest_layout']} has '{d['expected']}'"
            for f, d in diffs.items()
            if d
        )
        return {
            "layout": "not read past its headers: "
            + (where or f"{', '.join(c['unread_files'])} matches no held layout, column for column")
        }
    m, parts = c["measured"], {}
    if "not_capped" in c["failed"]:
        parts["not_capped"] = (
            f"its files stop at a row count another file holds exactly ({', '.join(f'{n:,}' for n in m['row_counts_shared_with_another_file'])}): an export cap"
        )
    if "complete" in c["failed"]:
        fy = c["fiscal_year"]
        months = rec["inspection"]["payment_lines_by_month"] if rec else {}
        own = [pd.Period(f"{fy - 1}-07", "M") + i for i in range(12)]
        vols = {mo: months.get(str(mo), 0) for mo in own}
        median = float(np.median(list(vols.values())))
        empty = [mo for mo, v in vols.items() if v == 0]
        double = [mo for mo, v in vols.items() if median and v > 2 * median]
        parts["complete"] = (
            f"no payments at all in {months_text(empty)}"
            if empty
            else f"its smallest month holds {m['smallest_month_share_of_median']:.0%} of its median month's lines"
        ) + (
            f", while {months_text(double)} carry more than twice a median month's lines"
            if double
            else ""
        )
    if "same_population" in c["failed"]:
        styles = rec["inspection"]["voucher_styles"] if rec else {}
        other = next((k for k in styles if k != "REG"), "?")
        parts["same_population"] = (
            f"{m['non_regular_share']:.0%} of its lines are not regular vouchers -- mostly style '{other}', {styles.get(other, 0):,} lines -- against at most 2 % in the held years"
        )
    if "the_year_is_the_year" in c["failed"]:
        parts["the_year_is_the_year"] = (
            f"only {m['own_year_share']:.0%} of its dated lines fall in its own fiscal year"
        )
    if "licence" in c["failed"]:
        parts["licence"] = "no open licence is stated"
    return parts


def main() -> None:
    t0 = time.time()
    FIG.mkdir(parents=True, exist_ok=True)
    R: dict = {}
    drift = json.loads(DRIFT.read_text(encoding="utf-8"))

    # ---- L1: which years join
    decisions, records = decide()
    series = [c["fiscal_year"] for c in decisions if c["passes"]]
    as_fixed = [c["fiscal_year"] for c in decisions if c["passes_as_fixed"]]
    for c in decisions:
        if not c["passes"]:
            c["why_left_out_by_rule"] = why_out(c, records[c["fiscal_year"]])
            c["why_left_out"] = "; ".join(c["why_left_out_by_rule"].values())
    R["rules"], R["amendments"], R["comparability"] = RULES, AMENDMENTS, decisions
    R["series_years"] = series
    R["series_years_by_the_rules_as_fixed"] = as_fixed
    older_in = [fy for fy in series if fy not in HELD_YEARS]
    held_out = [fy for fy in HELD_YEARS if fy not in series]
    print(
        f"L1 series: FY{series[0]}-FY{series[-1]}, {len(series)} years; older years in {older_in}; held years out {held_out}"
    )
    for c in decisions:
        if not c["passes"]:
            print(f"   FY{c['fiscal_year']} out: {c['why_left_out']}")

    # descriptive figures for every year that could be read, in the series or not
    per_year = []
    five = {y["fiscal_year"]: y for y in drift["per_year"]}
    for fy in LONG_YEARS:
        if records[fy] is None:
            continue
        s = load_ok_year(fy)[0]
        per_year.append(
            {
                "fiscal_year": fy,
                "in_series": fy in series,
                "invoices": int(len(s)),
                "payees": int(s.loc[~s.vendor_masked, "vendor"].nunique()),
                "agencies": int(s.agency.nunique()),
                "withheld_payee_share": r(float(s.vendor_masked.mean())),
                "late45_rate": r(float(s.late45.mean())),
                "late30_rate": r(float(s.late30.mean())),
                "days_median": r(float(s.days.median()), 1),
                "days_p90": r(float(s.days.quantile(0.9)), 1),
                "amt_median": r(float(s.amt.median()), 2),
                "value_total": r(float(s.amt.sum()), 0),
            }
        )
        del s
    R["per_year"] = per_year
    # the held years, read by the long loader, against the five-year study's own counts
    R["held_years_match_the_five_year_study"] = all(
        y["invoices"] == five[y["fiscal_year"]]["invoices"]
        and y["late45_rate"] == five[y["fiscal_year"]]["late45_rate"]
        for y in per_year
        if y["fiscal_year"] in five
    )

    # ---- L2: the base rate, year by year, over consecutive years of the series
    rate = {y["fiscal_year"]: y["late45_rate"] for y in per_year if y["in_series"]}
    pairs = [(a, a + 1) for a in series if a + 1 in rate]
    deltas = np.array([rate[b] - rate[a] for a, b in pairs])
    rel = np.array([(rate[b] - rate[a]) / rate[a] for a, b in pairs])
    rates = np.array([rate[fy] for fy in series])
    R["drift"] = {
        "transitions": [f"FY{a}->FY{b}" for a, b in pairs],
        "late45_min": r(rates.min()),
        "late45_max": r(rates.max()),
        "late45_range_pts": r((rates.max() - rates.min()) * 100, 2),
        "yoy_abs_change_pts": [r(d * 100, 2) for d in deltas],
        "yoy_relative_change": [r(x, 3) for x in rel],
        "mean_abs_yoy_pts": r(float(np.abs(deltas).mean() * 100), 2),
        "max_abs_yoy_pts": r(float(np.abs(deltas).max() * 100), 2),
        "monotone": bool(np.all(deltas > 0) or np.all(deltas < 0)),
        "five_year": {
            k: drift["drift"][k]
            for k in ("late45_range_pts", "mean_abs_yoy_pts", "max_abs_yoy_pts")
        },
    }
    print(
        f"L2 late45 {[rate[fy] for fy in series]}; mean |YoY| {R['drift']['mean_abs_yoy_pts']} pts over {len(pairs)} moves (five-year {drift['drift']['mean_abs_yoy_pts']})"
    )

    # ---- L3: the splice, and the layout boundary read against more moves
    move = {f"FY{a}->FY{b}": abs(d) * 100 for (a, b), d in zip(pairs, deltas, strict=True)}

    def boundary(name: str, between: str) -> dict:
        if between not in move:
            return {"between": between, "measured": False}
        others = [v for k, v in move.items() if k != between]
        return {
            "between": between,
            "what": name,
            "change_pts": r(move[between], 2),
            "largest_other_pts": r(max(others), 2) if others else None,
            "mean_other_pts": r(float(np.mean(others)), 2) if others else None,
            "rank_among_moves": int(sorted(move.values(), reverse=True).index(move[between]) + 1),
            "moves": len(move),
            "is_the_largest": bool(others) and move[between] > max(others),
        }

    R["splice"] = boundary("the years acquired meet the years held", "FY2016->FY2017")
    if not R["splice"].get("measured", True):
        # FY2016 is left out, so the years acquired meet the years held across a gap: read the
        # two-year move over it against every other two-year move the series has
        two = {
            f"FY{a}->FY{a + 2}": abs(rate[a + 2] - rate[a]) * 100 for a in series if a + 2 in rate
        }
        across = "FY2015->FY2017"
        if across in two:
            others = [v for k, v in two.items() if k != across]
            R["splice"] = {
                "between": across,
                "what": "the years acquired meet the years held across FY2016, which the rules left out: the two-year move over the gap, against every other two-year move",
                "change_pts": r(two[across], 2),
                "largest_other_pts": r(max(others), 2) if others else None,
                "mean_other_pts": r(float(np.mean(others)), 2) if others else None,
                "rank_among_moves": int(sorted(two.values(), reverse=True).index(two[across]) + 1),
                "moves": len(two),
                "is_the_largest": bool(others) and two[across] > max(others),
                "two_year_moves_pts": {k: r(v, 2) for k, v in two.items()},
            }
    R["layout_boundary"] = {
        **boundary("the publication's layout changes", "FY2019->FY2020"),
        "five_year_reading": drift["layout_boundary"]["reading"],
    }
    print(
        f"L3 splice {R['splice']}; layout boundary rank {R['layout_boundary'].get('rank_among_moves')} of {len(move)}"
    )

    # ---- features once, over the series, for every model below
    inv = load_ok_long_series(tuple(series))
    print(f"loaded {len(inv):,} invoices over {len(series)} years ({time.time() - t0:.0f}s)")
    X = attach_long_history(
        inv[
            [
                "fiscal_year",
                "agency",
                "vendor",
                "vendor_masked",
                "inv_dt",
                "pay_dt",
                "amt",
                "n_lines",
                "days",
                "late30",
                "late45",
            ]
        ]
    )
    X["month"] = X.inv_dt.dt.month
    X["dow"] = X.inv_dt.dt.dayofweek
    X["log_amt"] = np.log1p(X.amt)
    # payer turnover needs the invoices; the models need only the features
    turnover, seen = [], set()
    for fy in series:
        s = inv[(inv.fiscal_year == fy) & (~inv.vendor_masked)]
        payees = set(s.vendor.unique())
        new = payees - seen
        is_new = s.vendor.isin(new)
        turnover.append(
            {
                "fiscal_year": int(fy),
                "payees": len(payees),
                "new_payees": len(new),
                "new_payee_share_of_payees": r(len(new) / max(len(payees), 1), 3),
                "invoice_share_from_new_payees": r(float(is_new.mean()), 3),
                "late45_rate_new_payees": r(float(s.loc[is_new, "late45"].mean()))
                if is_new.any()
                else None,
                "late45_rate_returning": r(float(s.loc[~is_new, "late45"].mean()))
                if (~is_new).any()
                else None,
            }
        )
        seen |= payees
    del inv
    fit_half, score_half = {}, {}
    for fy in series:
        s = X[X.fiscal_year == fy]
        s = s.sample(n=min(len(s), PER_YEAR_CAP), random_state=SEED)
        half = len(s) // 2
        fit_half[fy], score_half[fy] = s.iloc[:half], s.iloc[half:]
    del X
    print(f"features built ({time.time() - t0:.0f}s)")

    # ---- L4 and L5: train on each year, score every year
    auc_m, gap_m = [], []
    for tr in series:
        m = gbm().fit(fit_half[tr][FEATS], fit_half[tr].late45)
        ra, rg = {"trained_on": tr}, {"trained_on": tr}
        for te in series:
            sc = score_half[te]
            p = m.predict_proba(sc[FEATS])[:, 1]
            y = sc.late45.to_numpy()
            ra[str(te)] = r(roc_auc_score(y, p), 3)
            rg[str(te)] = r(top_decile_gap(y, p), 3)
        auc_m.append(ra)
        gap_m.append(rg)
        print(f"L4 trained FY{tr}: " + " ".join(str(ra[str(te)]) for te in series), flush=True)
    R["auc_matrix"], R["top_decile_gap_matrix"] = auc_m, gap_m

    def by_age(mat: list[dict], key: str, forward: bool = True) -> dict:
        out: dict[int, list[float]] = {}
        for row in mat:
            for fy in series:
                age = fy - row["trained_on"]
                if (age >= 0) == forward or age == 0:
                    out.setdefault(abs(age), []).append(row[str(fy)])
        return {
            str(a): {"n": len(v), f"mean_{key}": r(float(np.mean(v)), 3)}
            for a, v in sorted(out.items())
        }

    # The drift study's calibration reading averages signed gaps, so a year that over-states and
    # a year that under-states cancel. Over four pairs that rode one rise it read as drift; over
    # more pairs the signs follow the base rate's moves. The size of the miss, whatever its
    # direction, is read beside it -- for both series, the five-year one from its own matrix.
    def absolute(mat: list[dict]) -> list[dict]:
        return [{k: (v if k == "trained_on" else abs(v)) for k, v in row.items()} for row in mat]

    decay = {
        "auc": by_age(auc_m, "auc"),
        "top_decile_gap": by_age(gap_m, "gap"),
        "top_decile_gap_absolute": by_age(absolute(gap_m), "abs_gap"),
    }
    R["decay_by_model_age_years"] = decay
    # a model scored on years before the one it learned from: the same distance, run backwards
    R["decay_backwards_in_time"] = {"auc": by_age(auc_m, "auc", forward=False)}
    ages = sorted(int(a) for a in decay["auc"])
    later = [a for a in ages if a >= 1]
    slope = (
        float(np.polyfit(later, [decay["auc"][str(a)]["mean_auc"] for a in later], 1)[0])
        if len(later) >= 3
        else None
    )
    five_decay = drift["decay_by_model_age_years"]
    five_years = [y["fiscal_year"] for y in drift["per_year"]]
    five_abs: dict[int, list[float]] = {}
    for row in absolute(drift["top_decile_gap_matrix"]):
        for fy in five_years:
            age = fy - row["trained_on"]
            if age >= 0:
                five_abs.setdefault(age, []).append(row[str(fy)])
    five_decay_abs = {str(a): r(float(np.mean(v)), 3) for a, v in sorted(five_abs.items())}
    R["five_year_top_decile_gap_absolute_by_age"] = five_decay_abs
    R["ageing"] = {
        "oldest_model_years": max(ages),
        "five_year_oldest_model_years": max(int(a) for a in five_decay["auc"]),
        "auc_in_year": decay["auc"]["0"]["mean_auc"],
        "auc_one_year_later": decay["auc"].get("1", {}).get("mean_auc"),
        "auc_oldest": decay["auc"][str(max(ages))]["mean_auc"],
        "auc_change_per_further_year_after_the_first": r(slope, 4),
        "five_year_auc_in_year": five_decay["auc"]["0"]["mean_auc"],
        "five_year_auc_one_year_later": five_decay["auc"]["1"]["mean_auc"],
        "gap_in_year": decay["top_decile_gap"]["0"]["mean_gap"],
        "gap_one_year_later": decay["top_decile_gap"].get("1", {}).get("mean_gap"),
        "gap_oldest": decay["top_decile_gap"][str(max(ages))]["mean_gap"],
        "five_year_gap_in_year": five_decay["top_decile_gap"]["0"]["mean_gap"],
        "five_year_gap_one_year_later": five_decay["top_decile_gap"]["1"]["mean_gap"],
        "abs_gap_in_year": decay["top_decile_gap_absolute"]["0"]["mean_abs_gap"],
        "abs_gap_one_year_later": decay["top_decile_gap_absolute"].get("1", {}).get("mean_abs_gap"),
        "abs_gap_oldest": decay["top_decile_gap_absolute"][str(max(ages))]["mean_abs_gap"],
        "five_year_abs_gap_in_year": five_decay_abs["0"],
        "five_year_abs_gap_one_year_later": five_decay_abs.get("1"),
    }
    print(f"L4/L5 {R['ageing']}")

    # ---- L6: payer turnover
    R["payer_turnover"] = turnover
    steady = [t["invoice_share_from_new_payees"] for t in turnover[3:]]
    gaps = [fy for fy in range(series[0], series[-1] + 1) if fy not in series]
    R["gaps"] = {
        "years": gaps,
        "what_they_do": "a year left out contributes no invoices and no history: a payee or agency seen only in it is new the year after, and its payments are missing from every later year's history features",
    }
    R["turnover_summary"] = {
        "first_years_skipped": 3,
        "why": "every payee is new in the first year of any series, and most still are in its second and third, so 'new' means new only once the series has a few years of memory",
        "mean_invoice_share_from_new_payees": r(float(np.mean(steady)), 3) if steady else None,
        "range": [r(min(steady), 3), r(max(steady), 3)] if steady else None,
    }

    # ---- L7: which history transfers, on every consecutive pair
    subsets = {
        "exogenous_only": EXO,
        "exogenous_plus_agency": EXO + AG,
        "exogenous_plus_payee": EXO + VE,
        "everything": EXO + AG + VE,
    }
    by_subset = {}
    for name, feats in subsets.items():
        own, nxt = [], []
        for fy in series:
            m = gbm().fit(fit_half[fy][feats], fit_half[fy].late45)
            o = score_half[fy]
            own.append(roc_auc_score(o.late45, m.predict_proba(o[feats])[:, 1]))
            if fy + 1 in score_half:
                te = score_half[fy + 1]
                nxt.append(roc_auc_score(te.late45, m.predict_proba(te[feats])[:, 1]))
        by_subset[name] = {
            "in_year_auc": r(float(np.mean(own)), 3),
            "one_year_later_auc": r(float(np.mean(nxt)), 3),
            "auc_lost": r(float(np.mean(own) - np.mean(nxt)), 3),
            "pairs": len(nxt),
        }
    five_wd = drift["what_decays"]
    R["what_decays"] = {
        "by_feature_set": by_subset,
        "agency_history_lost": by_subset["exogenous_plus_agency"]["auc_lost"],
        "payee_history_lost": by_subset["exogenous_plus_payee"]["auc_lost"],
        "five_year_agency_history_lost": five_wd["agency_history_lost"],
        "five_year_payee_history_lost": five_wd["payee_history_lost"],
        "the_five_year_reading_holds": bool(
            by_subset["exogenous_plus_agency"]["auc_lost"]
            > 2 * by_subset["exogenous_plus_payee"]["auc_lost"]
        ),
    }
    print(
        f"L7 agency lost {R['what_decays']['agency_history_lost']} vs payee {R['what_decays']['payee_history_lost']} (five-year {five_wd['agency_history_lost']} vs {five_wd['payee_history_lost']})"
    )

    # ---- L8: the five-year recommendations, re-derived the same way
    p90 = float(np.percentile(np.abs(rel), 90)) if len(rel) else 0.0
    rec5 = drift["recommendations"]
    one, fresh = R["ageing"]["auc_one_year_later"], R["ageing"]["auc_in_year"]
    g1, g0 = R["ageing"]["gap_one_year_later"], R["ageing"]["gap_in_year"]
    R["recommendations"] = {
        "base_rate_alert_relative": r(max(p90, 0.10), 3),
        "base_rate_alert_basis": f"the 90th percentile of observed year-on-year relative change over {len(rel)} transitions, floored at 10 %",
        "five_year_base_rate_alert_relative": rec5["base_rate_alert_relative"],
        "retrain_interval_years": 1 if (one is not None and fresh - one > 0.01) else 2,
        "five_year_retrain_interval_years": rec5["retrain_interval_years"],
        "calibration_is_the_binding_constraint": bool(g1 is not None and abs(g1) - abs(g0) > 0.02),
        "five_year_calibration_is_the_binding_constraint": rec5[
            "calibration_is_the_binding_constraint"
        ],
        # the same threshold read on the size of the miss rather than its signed average
        "calibration_binds_by_the_size_of_the_miss": bool(
            R["ageing"]["abs_gap_one_year_later"] is not None
            and R["ageing"]["abs_gap_one_year_later"] - R["ageing"]["abs_gap_in_year"] > 0.02
        ),
        "five_year_calibration_binds_by_the_size_of_the_miss": bool(
            five_decay_abs.get("1") is not None and five_decay_abs["1"] - five_decay_abs["0"] > 0.02
        ),
    }
    # By the drift study's own rules, strictly; and with calibration read by the size of its miss,
    # which is the reading a signed average cannot cancel. Both are kept, and the line says which.
    R["recommendations"]["hold_when_calibration_is_read_by_the_size_of_the_miss"] = (
        R["recommendations"]["retrain_interval_years"] == rec5["retrain_interval_years"]
        and R["recommendations"]["calibration_binds_by_the_size_of_the_miss"]
        == R["recommendations"]["five_year_calibration_binds_by_the_size_of_the_miss"]
        and R["recommendations"]["base_rate_alert_relative"]
        <= rec5["base_rate_alert_relative"] * 1.5
    )
    R["recommendations"]["the_five_year_recommendations_hold"] = (
        R["recommendations"]["retrain_interval_years"] == rec5["retrain_interval_years"]
        and R["recommendations"]["calibration_is_the_binding_constraint"]
        == rec5["calibration_is_the_binding_constraint"]
        and R["recommendations"]["base_rate_alert_relative"]
        <= rec5["base_rate_alert_relative"] * 1.5
    )

    # ---- the figure: the base rate, ranking with age, calibration with age
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.4))
    ax = axes[0]
    for y in per_year:
        ax.plot(
            y["fiscal_year"],
            y["late45_rate"],
            "o",
            color=NAVY if y["in_series"] else GREY,
            mfc=NAVY if y["in_series"] else "white",
            ms=7,
        )
    ax.plot(series, [rate[fy] for fy in series], "-", color=NAVY, lw=1.6)
    ax.axvline(2016.5, color=GOLD, ls=":", lw=1.4)
    ax.text(2016.55, ax.get_ylim()[1], " held from here", fontsize=7.5, color=GOLD, va="top")
    ax.set_xlabel("fiscal year  (hollow: read, and left out by the rules)")
    ax.set_ylabel("share of invoices paid after 45 days")
    ax.set_title("L1-L2: the base rate over the long series")
    ax = axes[1]
    ax.plot(
        ages,
        [decay["auc"][str(a)]["mean_auc"] for a in ages],
        "o-",
        color=NAVY,
        lw=2,
        label=f"long series, FY{series[0]}-FY{series[-1]}",
    )
    a5 = sorted(int(a) for a in five_decay["auc"])
    ax.plot(
        a5,
        [five_decay["auc"][str(a)]["mean_auc"] for a in a5],
        "s--",
        color=GOLD,
        lw=1.6,
        label="five-year series",
    )
    ax.set_xlabel("model age (years)")
    ax.set_ylabel("mean AUC")
    ax.set_title("L4: ranking with a model's age")
    ax.legend(fontsize=8, frameon=False)
    ax = axes[2]
    ax.plot(
        ages,
        [decay["top_decile_gap"][str(a)]["mean_gap"] for a in ages],
        "o-",
        color=RED,
        lw=2,
        label="long series",
    )
    ax.plot(
        a5,
        [five_decay["top_decile_gap"][str(a)]["mean_gap"] for a in a5],
        "s--",
        color=GOLD,
        lw=1.6,
        label="five-year series",
    )
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set_xlabel("model age (years)")
    ax.set_ylabel("top-decile predicted minus observed")
    ax.set_title("L5: calibration with a model's age")
    ax.legend(fontsize=8, frameon=False)
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "long1_base_rate_ageing.png", dpi=150)
    plt.close(fig)

    left_out = [c for c in decisions if not c["passes"]]
    R["in_one_line"] = (
        f"Of the nine older years, {len(older_in)} join the series and {len([c for c in left_out if c['fiscal_year'] not in HELD_YEARS])} are left out by rules fixed before they were read, "
        f"so the long series is FY{series[0]}-FY{series[-1]}"
        + (f" without FY{', FY'.join(str(g) for g in gaps)}" if gaps else "")
        + f": {len(series)} years, {len(pairs)} year-on-year moves and models up to {max(ages)} years old, against five, four and four. "
        f"A model loses {r((fresh - one) * 100, 1)} AUC points in its first year and "
        + (
            f"{abs(slope) * 100:.1f} a year after that"
            if slope is not None and slope < 0
            else "nothing measurable after that"
        )
        + f"; the late rate moves {R['drift']['mean_abs_yoy_pts']} points a year on average, and the five-year recommendations "
        + (
            "hold."
            if R["recommendations"]["the_five_year_recommendations_hold"]
            else "hold once calibration is read by the size of its miss: its signed gaps cancel over years that move the base rate opposite ways, and by size the miss grows from "
            f"{R['ageing']['abs_gap_in_year']} to {R['ageing']['abs_gap_one_year_later']} in a model's first year, as it did over five."
            if R["recommendations"]["hold_when_calibration_is_read_by_the_size_of_the_miss"]
            else "do not all hold."
        )
    )
    R["what"] = (
        "The Oklahoma vendor-payment series extended back from FY2017 to FY2008, each older year judged by rules fixed before it was read, and the drift study's questions asked again over the years that pass."
    )
    R["why"] = (
        "Phase A11, step 54: with no partner, the owner chose to extend the public evidence, and the longest public record the project holds was four year-on-year moves long."
    )
    R["generated"] = str(date.today())
    R["method"] = {
        "label": "paid more than 45 days after the invoice date (late45), as in the drift study",
        "features": FEATS,
        "rows_per_year": PER_YEAR_CAP,
        "seed": SEED,
        "fit_and_score": "each year split in two; a model is fitted on one year's first half and scored on every year's second half, its own included",
        "history": "expanding, from the first year of the series -- so the held years' features here know the older years, and their in-year AUC need not equal the five-year study's. Built by shironeko.data.long_series.attach_long_history: attach_history's own steps, the payee grid over named payees only, held equal to attach_history by test",
        "loader": "shironeko.data.long_series, held equal to the frozen five-year loader over the held years by tests/library/test_long_series.py",
    }
    R["runtime_s"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(R, indent=2, default=str), encoding="utf-8")
    log_run(
        "long_series",
        {
            "years": len(series),
            "first_year": series[0],
            "oldest_model_years": max(ages),
            "auc_in_year": fresh,
            "auc_one_year_later": one,
            "mean_abs_yoy_pts": R["drift"]["mean_abs_yoy_pts"],
        },
        seconds=time.time() - t0,
    )
    print(R["in_one_line"])
    print(f"wrote {OUT} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
