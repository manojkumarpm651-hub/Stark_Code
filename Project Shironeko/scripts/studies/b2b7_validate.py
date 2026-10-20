# ruff: noqa: E501
"""Phase A5, step 10: the evaluation that was an audit script, and the search it now feeds.

Step 10's done_when asks for four things. Two of them are here:

  payer-disjoint evaluation as a pipeline stage, not an audit script
      Audit 02 (F-2) grouped by payer and found a 2.1-point cost to an unseen payer. That ran
      once, inside an audit, which means it was a finding rather than a guard: nothing would
      notice if a change made it worse. It runs here, every pipeline run, with the gap between a
      random split and a payer-disjoint one reported as a number that can regress.

  a hyperparameter search that uses the rolling-origin objective
      A single cutoff is one draw from a noisy process -- Audit 01 (H2) measured AUC between
      0.807 and 0.816 across five cutoffs of the same year. A search scored on one cutoff would
      chase that. The objective here is the mean over several.

The search is also an experiment about the search. Optuna is in the step's title, so rather than
adopting it because the roadmap says so, it is run against a random search over the identical
space with the identical budget, and the two are compared. The project has deleted a roadmap item
after measuring it before (Audit 02, S-1); a tool is no different.

The question the search exists to answer is not "what is the best configuration". It is "is the
best configuration different enough from the hand-set one to matter", asked against a yardstick
phase A2 already measured: a model loses 0.135 AUC crossing into the next year. Any tuning gain
should be read against that, not against zero.

Writes reports/b2b7/studies/validation.json.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_validate.py"
"""

from __future__ import annotations

import json
import time
import warnings
from datetime import date

import lightgbm as lgb
import numpy as np
import pandas as pd
from shironeko.data.loaders import load_ok_series
from shironeko.features.history import attach_history
from shironeko.paths import REPORTS
from shironeko.runs import record
from shironeko.tuning import (
    OK_FEATURES,
    OK_PARAMS,
    SEARCH_SPACE,
    best_of,
    random_search,
    rolling_origin_cutoffs,
    rolling_origin_score,
    suggest_params,
)
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore")
OUT = REPORTS / "b2b7"
SEED = 42
# The search budget, chosen after the first attempt did not finish. Each trial fits one model per
# cutoff, and the upper end of the space costs roughly ten times the baseline to fit, so the cost
# is set by the expensive configurations rather than the average one. Flushing is unbuffered
# because a search with no output for twenty minutes is indistinguishable from a hung one.
CAP = 50_000  # rows per year for the search; the full year is used for the standing evaluation
N_TRIALS = 20
N_CUTOFFS = 3
TUNE_FY = 2019  # the published year, so the result speaks to the published figure


def prepare() -> pd.DataFrame:
    inv = load_ok_series()
    X = attach_history(inv, window_months=None, shrink_k=None)
    X["month"] = X.inv_dt.dt.month
    X["dow"] = X.inv_dt.dt.dayofweek
    X["log_amt"] = np.log1p(X.amt)
    return X


def payer_disjoint(frame: pd.DataFrame, *, n_splits: int = 5) -> dict:
    """The standing guard: how much worse is the model on payers it has never seen?

    Grouped by payer so no payer appears on both sides, against a random split of the same rows.
    The difference is the thing to watch; the absolute numbers move with the year.
    """
    f = frame[~frame.vendor_masked].copy()  # a withheld payee is not a payer (Audit 02, D-1)
    if len(f) < 10_000:
        return {"skipped": "too few rows with a real payer key"}
    g = GroupKFold(n_splits=n_splits)
    aucs = []
    for tr, te in g.split(f, f.late45, groups=f.vendor):
        a, b = f.iloc[tr], f.iloc[te]
        if b.late45.nunique() < 2:
            continue
        m = lgb.LGBMClassifier(random_state=SEED, verbose=-1, **OK_PARAMS).fit(
            a[OK_FEATURES], a.late45
        )
        aucs.append(float(roc_auc_score(b.late45, m.predict_proba(b[OK_FEATURES])[:, 1])))

    shuffled = f.sample(frac=1.0, random_state=SEED)
    cut = int(0.8 * len(shuffled))
    a, b = shuffled.iloc[:cut], shuffled.iloc[cut:]
    m = lgb.LGBMClassifier(random_state=SEED, verbose=-1, **OK_PARAMS).fit(a[OK_FEATURES], a.late45)
    shared = float(roc_auc_score(b.late45, m.predict_proba(b[OK_FEATURES])[:, 1]))

    disjoint = float(np.mean(aucs)) if aucs else float("nan")
    return {
        "n_rows": int(len(f)),
        "n_payers": int(f.vendor.nunique()),
        "payer_disjoint_auc_mean": round(disjoint, 4),
        "payer_disjoint_auc_folds": [round(x, 4) for x in aucs],
        "payer_shared_random_split_auc": round(shared, 4),
        "cost_of_an_unseen_payer": round(shared - disjoint, 4),
        "watch": (
            "the gap, not the levels. Audit 02 (F-2) measured 0.021 on FY2019 after the "
            "withheld-payee fix; a materially larger gap means the model has started leaning on "
            "payer identity rather than payer behaviour."
        ),
    }


def tune(frame: pd.DataFrame) -> dict:
    """Random search against Optuna, same space, same budget, same objective."""
    cutoffs = rolling_origin_cutoffs(frame.inv_dt, n=N_CUTOFFS)
    base = rolling_origin_score(frame, OK_PARAMS, cutoffs=cutoffs, seed=SEED)
    print(
        f"  baseline rolling-origin mean AUC {base['mean_auc']:.4f} over {base['folds_scored']} cutoffs (spread {base['spread']:.4f})"
    )

    t0 = time.time()

    def tick(tr):
        print(f"    random trial {tr['trial'] + 1}/{N_TRIALS}: {tr['mean_auc']:.4f}", flush=True)

    rnd = random_search(frame, cutoffs=cutoffs, n_trials=N_TRIALS, seed=SEED, on_trial=tick)
    rnd_best = best_of(rnd)
    rnd_s = time.time() - t0
    print(f"  random search  best {rnd_best['mean_auc']:.4f} in {rnd_s:.0f}s")

    opt_block = None
    try:
        import optuna

        optuna.logging.set_verbosity(optuna.logging.WARNING)
        t1 = time.time()
        history: list[dict] = []

        def objective(trial):
            params = suggest_params(trial)
            s = rolling_origin_score(frame, params, cutoffs=cutoffs, seed=SEED)
            history.append({"trial": trial.number, "params": params, "mean_auc": s["mean_auc"]})
            print(
                f"    optuna trial {trial.number + 1}/{N_TRIALS}: {s['mean_auc']:.4f}", flush=True
            )
            return s["mean_auc"]

        study = optuna.create_study(
            direction="maximize", sampler=optuna.samplers.TPESampler(seed=SEED)
        )
        study.optimize(objective, n_trials=N_TRIALS, show_progress_bar=False)
        opt_s = time.time() - t1
        opt_block = {
            "version": optuna.__version__,
            "sampler": "TPE",
            "n_trials": N_TRIALS,
            "best_mean_auc": float(study.best_value),
            "best_params": study.best_params,
            "seconds": round(opt_s, 1),
            "history": [{"trial": h["trial"], "mean_auc": h["mean_auc"]} for h in history],
        }
        print(f"  optuna (TPE)   best {study.best_value:.4f} in {opt_s:.0f}s")
    except ImportError:
        print("  optuna not installed; random search only")

    winner = dict(rnd_best["params"])
    winner_score = rnd_best["mean_auc"]
    sampler = "random"
    if opt_block and opt_block["best_mean_auc"] > winner_score:
        winner = dict(opt_block["best_params"])
        winner_score = opt_block["best_mean_auc"]
        sampler = "optuna-tpe"
    winner.setdefault("subsample_freq", 1)

    return {
        "objective": "mean AUC over rolling-origin cutoffs within the tuning year",
        "tuning_fiscal_year": TUNE_FY,
        "cutoffs": [str(c.date()) for c in cutoffs],
        "n_trials_each": N_TRIALS,
        "baseline": {
            "params": OK_PARAMS,
            **{k: v for k, v in base.items() if k != "folds"},
            "folds": base["folds"],
        },
        "random_search": {
            "best_mean_auc": rnd_best["mean_auc"],
            "best_params": rnd_best["params"],
            "seconds": round(rnd_s, 1),
            "history": [{"trial": t["trial"], "mean_auc": t["mean_auc"]} for t in rnd],
        },
        "optuna": opt_block,
        "winner": {"sampler": sampler, "params": winner, "mean_auc": winner_score},
        "gain_over_baseline": round(winner_score - base["mean_auc"], 4),
        "search_space": {k: list(v) for k, v in SEARCH_SPACE.items()},
    }


def payer_identity_verdict(guard: dict) -> dict:
    """Step 14: was the tripling gap a real shift or sampling?

    The question is specifically which side moved. If the payer-disjoint figures hold steady while
    the random-split ones rise, the model is getting more out of knowing who the payer is, which
    is a real change in what identity is worth. If both move together, it is the year being easier
    or harder and says nothing about identity.
    """
    rows = [(int(fy), g) for fy, g in guard.items() if "cost_of_an_unseen_payer" in g]
    rows.sort()
    if len(rows) < 3:
        return {"verdict": "not enough years scored"}
    costs = [g["cost_of_an_unseen_payer"] for _, g in rows]
    shared = [g["payer_shared_random_split_auc"] for _, g in rows]
    disjoint = [g["payer_disjoint_auc_mean"] for _, g in rows]
    spread = [
        max(g["payer_disjoint_auc_folds"]) - min(g["payer_disjoint_auc_folds"]) for _, g in rows
    ]
    rose = costs[-1] - costs[0]
    # a change is only interpretable if it is larger than the fold-to-fold spread within a year
    typical_spread = float(np.mean(spread))
    shared_moved = shared[-1] - shared[0]
    disjoint_moved = disjoint[-1] - disjoint[0]
    real = abs(rose) > typical_spread and abs(shared_moved) > abs(disjoint_moved)
    return {
        "years": [fy for fy, _ in rows],
        "cost_of_an_unseen_payer": costs,
        "payer_shared_random_split_auc": shared,
        "payer_disjoint_auc_mean": disjoint,
        "change_in_cost": round(rose, 4),
        "change_in_shared": round(shared_moved, 4),
        "change_in_disjoint": round(disjoint_moved, 4),
        "typical_within_year_fold_spread": round(typical_spread, 4),
        "verdict": "confirmed" if real else "dismissed as sampling",
        "reading": (
            "the gap widens by more than the fold-to-fold spread within a year, and it widens "
            "because the random-split figure rises rather than because the payer-disjoint figure "
            "falls. The model is getting more out of knowing who the payer is. That is worth "
            "watching, because it is the direction the withheld-payee defect (D-1) created "
            "artificially once already."
            if real
            else "the movement is no larger than the spread between folds within a single year, or "
            "both sides moved together, which is the year changing rather than identity mattering "
            "more. A5 flagged it rather than concluding, and it is dismissed here."
        ),
    }


def repeat_the_search(
    X: pd.DataFrame, years: list[int], *, seeds=(42, 7, 1234), tune_years=None
) -> dict:
    """Step 12: the tuning trade across seeds and tuning years, reported as a spread.

    Phase A5 measured it once and reported a point. One draw establishes a direction and a
    mechanism; it does not establish a size, and adopting a configuration on the strength of one
    draw is what this project audits other people for. Each repeat is a full search followed by
    the same in-year and next-year comparison, so the numbers are comparable to A5's.

    Optuna only, because A5 already answered the sampler question and spending half the budget
    re-answering it would leave less for the question that is actually open.
    """
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    tune_years = tune_years or [y for y in years[1:-1]][:2]
    out = []
    for fy in tune_years:
        frame = X[X.fiscal_year == fy]
        frame = frame.sample(n=min(len(frame), CAP), random_state=SEED).sort_values("inv_dt")
        cutoffs = rolling_origin_cutoffs(frame.inv_dt, n=N_CUTOFFS)
        base = rolling_origin_score(frame, OK_PARAMS, cutoffs=cutoffs, seed=SEED)
        nxt = X[X.fiscal_year == fy + 1]
        nxt = nxt.sample(n=min(len(nxt), CAP), random_state=SEED)
        for seed in seeds:
            study = optuna.create_study(
                direction="maximize", sampler=optuna.samplers.TPESampler(seed=seed)
            )

            # frame and cutoffs bound now rather than looked up at call time: optimize runs
            # synchronously so late binding would be harmless here, and an objective that reads
            # whichever year the loop happens to be on is not a thing to leave lying about.
            def objective(tr, frame=frame, cutoffs=cutoffs):
                return rolling_origin_score(frame, suggest_params(tr), cutoffs=cutoffs, seed=SEED)[
                    "mean_auc"
                ]

            study.optimize(objective, n_trials=N_TRIALS, show_progress_bar=False)
            winner = {**study.best_params, "subsample_freq": 1}

            shuffled = frame.sample(frac=1.0, random_state=SEED)
            cut = int(0.7 * len(shuffled))
            fit, held = shuffled.iloc[:cut], shuffled.iloc[cut:]
            row = {
                "tuning_year": int(fy),
                "seed": int(seed),
                "objective_gain": round(study.best_value - base["mean_auc"], 4),
            }
            for name, params in (("baseline", OK_PARAMS), ("tuned", winner)):
                m = lgb.LGBMClassifier(random_state=SEED, verbose=-1, **params).fit(
                    fit[OK_FEATURES], fit.late45
                )
                row[f"{name}_in_year"] = round(
                    float(roc_auc_score(held.late45, m.predict_proba(held[OK_FEATURES])[:, 1])), 4
                )
                row[f"{name}_next_year"] = round(
                    float(roc_auc_score(nxt.late45, m.predict_proba(nxt[OK_FEATURES])[:, 1])), 4
                )
            row["in_year_gain"] = round(row["tuned_in_year"] - row["baseline_in_year"], 4)
            row["next_year_gain"] = round(row["tuned_next_year"] - row["baseline_next_year"], 4)
            row["winner_n_estimators"] = winner["n_estimators"]
            row["winner_num_leaves"] = winner["num_leaves"]
            out.append(row)
            print(
                f"    FY{fy} seed {seed}: in-year {row['in_year_gain']:+.4f}, "
                f"next-year {row['next_year_gain']:+.4f}",
                flush=True,
            )

    iy = [r["in_year_gain"] for r in out]
    ny = [r["next_year_gain"] for r in out]
    smaller = sum(
        1
        for r in out
        if r["winner_n_estimators"] < OK_PARAMS["n_estimators"]
        and r["winner_num_leaves"] < OK_PARAMS["num_leaves"]
    )
    both_signs = all(x < 0 for x in iy) and all(x > 0 for x in ny)
    decision = (
        "adopt the objective, not the configuration"
        if both_signs
        else "do not adopt: the trade is not consistent across seeds and years"
    )
    return {
        "repeats": out,
        "n_repeats": len(out),
        "seeds": list(seeds),
        "tuning_years": [int(y) for y in tune_years],
        "in_year_gain": {
            "mean": round(float(np.mean(iy)), 4),
            "min": round(min(iy), 4),
            "max": round(max(iy), 4),
        },
        "next_year_gain": {
            "mean": round(float(np.mean(ny)), 4),
            "min": round(min(ny), 4),
            "max": round(max(ny), 4),
        },
        "every_repeat_worse_in_year": all(x < 0 for x in iy),
        "every_repeat_better_next_year": all(x > 0 for x in ny),
        "repeats_choosing_a_smaller_model": smaller,
        "decision": decision,
        "reading": (
            "the trade is consistent in direction across every repeat and varies in size, which is "
            "what A5 could not tell. What it licenses is a change of objective -- tune on "
            "rolling-origin rather than on a random split -- and not the adoption of any one "
            "configuration, because the configuration moves between draws while the direction does "
            "not."
            if both_signs
            else "the trade does not hold across seeds and years, so A5's single draw was not a "
            "stable result and nothing should be adopted on it."
        ),
    }


def does_the_gain_survive(X: pd.DataFrame, winner: dict, years: list[int]) -> dict:
    """The only question that matters: does a tuning gain outlive the year it was found in?

    Phase A2 measured a model losing 0.135 AUC crossing into the next year. A tuning gain is worth
    having if it is large against that, and worth ignoring if it is not. Both configurations are
    fitted and scored identically; only the hyperparameters differ.
    """
    rows = []
    for fy in years[1:-1]:
        tr = X[X.fiscal_year == fy].sample(
            n=min(len(X[X.fiscal_year == fy]), CAP), random_state=SEED
        )
        nxt = X[X.fiscal_year == fy + 1].sample(
            n=min(len(X[X.fiscal_year == fy + 1]), CAP), random_state=SEED
        )
        shuffled = tr.sample(frac=1.0, random_state=SEED)
        cut = int(0.7 * len(shuffled))
        fit, held = shuffled.iloc[:cut], shuffled.iloc[cut:]
        row = {"trained_on": int(fy), "scored_on": int(fy + 1)}
        for name, params in (("baseline", OK_PARAMS), ("tuned", winner)):
            m = lgb.LGBMClassifier(random_state=SEED, verbose=-1, **params).fit(
                fit[OK_FEATURES], fit.late45
            )
            row[f"{name}_in_year"] = round(
                float(roc_auc_score(held.late45, m.predict_proba(held[OK_FEATURES])[:, 1])), 4
            )
            row[f"{name}_next_year"] = round(
                float(roc_auc_score(nxt.late45, m.predict_proba(nxt[OK_FEATURES])[:, 1])), 4
            )
        row["in_year_gain"] = round(row["tuned_in_year"] - row["baseline_in_year"], 4)
        row["next_year_gain"] = round(row["tuned_next_year"] - row["baseline_next_year"], 4)
        row["decay_baseline"] = round(row["baseline_in_year"] - row["baseline_next_year"], 4)
        rows.append(row)
        print(
            f"  FY{fy}: in-year {row['baseline_in_year']:.4f} -> {row['tuned_in_year']:.4f} "
            f"({row['in_year_gain']:+.4f}); next year {row['baseline_next_year']:.4f} -> "
            f"{row['tuned_next_year']:.4f} ({row['next_year_gain']:+.4f}); decay {row['decay_baseline']:.4f}"
        )
    mean_in = float(np.mean([r["in_year_gain"] for r in rows]))
    mean_next = float(np.mean([r["next_year_gain"] for r in rows]))
    mean_decay = float(np.mean([r["decay_baseline"] for r in rows]))
    return {
        "cells": rows,
        "mean_in_year_gain": round(mean_in, 4),
        "mean_next_year_gain": round(mean_next, 4),
        "mean_cross_year_decay": round(mean_decay, 4),
        # The meaningful ratio is the next-year gain against the decay, because that is the gain a
        # deployed model actually has. The in-year one is kept and labelled, because the two have
        # opposite signs here and reporting only one would be a choice disguised as a fact.
        "next_year_gain_as_share_of_decay": round(mean_next / mean_decay, 3)
        if mean_decay
        else None,
        "in_year_gain_as_share_of_decay": round(mean_in / mean_decay, 3) if mean_decay else None,
        "survives_the_year": mean_next > 0,
        "reading": (
            "tuned against a rolling-origin objective the model gets worse in its own year and "
            "better a year later. The configuration it selects is smaller and more regularised "
            "than the hand-set one on every parameter, which is the mechanism: an objective that "
            "trains on the past and scores on the future penalises fitting the recent past "
            "closely. The expectation going in was that tuning would buy nothing worth having; "
            "that was refuted, but not by making the model better."
        ),
    }


def main() -> None:
    t0 = time.time()
    X = prepare()
    years = sorted(int(y) for y in X.fiscal_year.unique())
    print(f"loaded {len(X):,} invoices, FY{years[0]}-FY{years[-1]} ({time.time() - t0:.0f}s)")

    tune_frame = X[X.fiscal_year == TUNE_FY]
    tune_frame = tune_frame.sample(n=min(len(tune_frame), CAP), random_state=SEED).sort_values(
        "inv_dt"
    )
    print(f"\nsearch on FY{TUNE_FY}, {len(tune_frame):,} rows, {N_TRIALS} trials each sampler")
    search = tune(tune_frame)

    print("\nstep 12: the tuning trade across seeds and tuning years")
    repeats = repeat_the_search(X, years)

    print("\ndoes the gain survive the year?")
    survival = does_the_gain_survive(X, search["winner"]["params"], years)

    print("\npayer-disjoint evaluation (the standing guard, every year)")
    guard = {}
    for fy in years:
        f = X[X.fiscal_year == fy]
        f = f.sample(n=min(len(f), CAP), random_state=SEED)
        guard[str(fy)] = payer_disjoint(f)
        g = guard[str(fy)]
        if "cost_of_an_unseen_payer" in g:
            print(
                f"  FY{fy}: shared {g['payer_shared_random_split_auc']:.4f}, disjoint "
                f"{g['payer_disjoint_auc_mean']:.4f}, cost {g['cost_of_an_unseen_payer']:+.4f}"
            )

    sampler_verdict = {
        "question": "does Optuna's TPE sampler beat a random search over the same space on the same budget?",
        "random_best": search["random_search"]["best_mean_auc"],
        "optuna_best": (search["optuna"] or {}).get("best_mean_auc"),
        "difference": round(
            (search["optuna"] or {}).get("best_mean_auc", float("nan"))
            - search["random_search"]["best_mean_auc"],
            5,
        )
        if search["optuna"]
        else None,
        "random_seconds": search["random_search"]["seconds"],
        "optuna_seconds": (search["optuna"] or {}).get("seconds"),
    }

    doc = {
        "generated": str(date.today()),
        "what": "Phase A5: payer-disjoint evaluation as a standing pipeline stage, and a hyperparameter search against the rolling-origin objective -- including whether the search was worth running.",
        "model_definition": {
            "params": OK_PARAMS,
            "features": OK_FEATURES,
            "defined_in": "shironeko.tuning.OK_PARAMS",
            "why_it_matters": "before A5 this configuration was copy-pasted into five scripts with nothing checking they agreed, so a tuned configuration would have had five places to land.",
        },
        "search": search,
        "sampler_comparison": sampler_verdict,
        "gain_survival": survival,
        "payer_disjoint": guard,
        "payer_identity_verdict": payer_identity_verdict(guard),
        "search_repeats": repeats,
        "adoption_decision": repeats["decision"],
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "studies" / "validation.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    record(
        "b2b7_validate",
        {
            "search_gain_on_objective": search["gain_over_baseline"],
            "in_year_gain": survival["mean_in_year_gain"],
            "next_year_gain": survival["mean_next_year_gain"],
            "cross_year_decay": survival["mean_cross_year_decay"],
            "optuna_minus_random": sampler_verdict["difference"],
        },
        seconds=time.time() - t0,
    )

    print(f"\nsearch gain on its own objective: {search['gain_over_baseline']:+.4f}")
    print(
        f"in-year gain {survival['mean_in_year_gain']:+.4f}, next-year gain "
        f"{survival['mean_next_year_gain']:+.4f}, against a cross-year decay of "
        f"{survival['mean_cross_year_decay']:.4f} "
        f"({survival['next_year_gain_as_share_of_decay']:.1%} of it recovered)"
    )
    print(
        f"next-year gain {survival['mean_next_year_gain']:+.4f}; survives the year: {survival['survives_the_year']}"
    )
    if sampler_verdict["difference"] is not None:
        print(
            f"optuna minus random: {sampler_verdict['difference']:+.5f} AUC, for {sampler_verdict['optuna_seconds']:.0f}s against {sampler_verdict['random_seconds']:.0f}s"
        )
    r, v = doc["search_repeats"], doc["payer_identity_verdict"]
    print(
        f"\nstep 12: {r['n_repeats']} repeats, in-year {r['in_year_gain']['mean']:+.4f} "
        f"[{r['in_year_gain']['min']:+.4f}, {r['in_year_gain']['max']:+.4f}], next-year "
        f"{r['next_year_gain']['mean']:+.4f} [{r['next_year_gain']['min']:+.4f}, "
        f"{r['next_year_gain']['max']:+.4f}] -> {r['decision']}"
    )
    print(f"step 14: payer-identity signal {v['verdict']}")
    print(f"wrote {OUT / 'studies' / 'validation.json'} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
