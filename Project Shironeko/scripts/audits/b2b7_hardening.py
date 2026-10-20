# ruff: noqa: E501
"""B2B-7 hardening: closes the methodological loopholes found in the audit.

Each block answers one loophole from Audit 01 with a standard tool:
  H1  single point estimates          -> bootstrap 95% confidence intervals
  H2  one arbitrary time cutoff       -> rolling-origin evaluation over several cutoffs
  H3  one arbitrary label (45 days)   -> label sensitivity at 30 / 45 / 60 days
  H4  uncalibrated probabilities      -> reliability curve, ECE, isotonic recalibration
  H5  censoring by payment quarter    -> Kaplan-Meier tail on a fully-followed cohort, Cox PH
  H6  inflated variance decomposition -> 5-fold cross-fitted group-mean R^2
  H7  correlational 'codes work'      -> difference-in-differences around the July 2021 reform
  H8  cohort/calendar confound        -> within-company regression with year effects
  H9  single random seed              -> seed stability
  H10 silent distribution shift       -> population stability index, train vs test
  H11 no record of what was dropped   -> cleaning ledger from the validated loaders

Writes reports/b2b7/audits/hardening.json and reports/figures/b2b7/audits/hard*.png.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/audits/b2b7_hardening.py"
"""

from __future__ import annotations

import json
import warnings
from datetime import date

import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.api as sm  # noqa: E402
from lifelines import CoxPHFitter, KaplanMeierFitter  # noqa: E402
from shironeko.data.loaders import load_ibm, load_ok, load_uk  # noqa: E402
from shironeko.features.history import attach_history, ibm_known_at_time_history  # noqa: E402
from shironeko.paths import FIGURES, REPORTS  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

warnings.filterwarnings("ignore")
FIG = FIGURES / "b2b7"
OUT = REPORTS / "b2b7"
SEED = 42
NAVY, GREY, GOLD, RED = "#1F3864", "#8A8A8A", "#C99A2E", "#B3392F"
RES: dict = {}
rng = np.random.default_rng(SEED)


def r(x, n=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def recall_at(y, p, frac=0.2):
    k = int(frac * len(y))
    top = np.argsort(-p)[:k]
    return y[top].sum() / y.sum()


def capture_capped(y, p, amt, frac=0.2, q=0.95):
    cap = np.minimum(amt, np.quantile(amt, q))
    late = cap * y
    k = int(frac * len(y))
    return late[np.argsort(-(p * cap))[:k]].sum() / late.sum()


def ece(y, p, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    out, rows = 0.0, []
    for b in range(bins):
        m = idx == b
        if m.sum() == 0:
            continue
        conf, acc = p[m].mean(), y[m].mean()
        out += m.mean() * abs(conf - acc)
        rows.append({"bin": b, "n": int(m.sum()), "pred": r(conf), "actual": r(acc)})
    return out, rows


def psi(a, b, bins=10):
    edges = np.quantile(a, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    pa = np.histogram(a, edges)[0] / len(a)
    pb = np.histogram(b, edges)[0] / len(b)
    pa, pb = np.clip(pa, 1e-6, None), np.clip(pb, 1e-6, None)
    return float(np.sum((pb - pa) * np.log(pb / pa)))


def gbm(seed=SEED, **kw):
    params = dict(
        n_estimators=400,
        learning_rate=0.05,
        num_leaves=63,
        min_child_samples=100,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        random_state=seed,
        verbose=-1,
    )
    params.update(kw)
    return lgb.LGBMClassifier(**params)


# ============================================================================ Oklahoma frame


def ok_frame(window_months=None, shrink_k=None):
    _, inv = load_ok()
    X = attach_history(inv, window_months=window_months, shrink_k=shrink_k)
    X["late30"] = (X.days > 30).astype(int)
    X["late60"] = (X.days > 60).astype(int)
    X["month"] = X.inv_dt.dt.month
    X["dow"] = X.inv_dt.dt.dayofweek
    X["log_amt"] = np.log1p(X.amt)
    top_acct = X.acct.value_counts().head(30).index
    X["acct_c"] = X.acct.where(X.acct.isin(top_acct), "other").astype("category")
    X["agency_c"] = X.agency.astype("category")
    feats = [
        "log_amt",
        "n_lines",
        "month",
        "dow",
        "ag_n",
        "ag_mean_days",
        "ag_late_rate",
        "ve_n",
        "ve_mean_days",
        "ve_late_rate",
        "acct_c",
        "agency_c",
    ]
    return inv, X, feats


def fit_predict(X, feats, cut, start="2018-11-01", end="2019-03-15", label="late45", seed=SEED):
    win = X[(X.inv_dt >= start) & (X.inv_dt <= end)]
    tr, te = win[win.inv_dt < cut], win[win.inv_dt >= cut]
    m = gbm(seed).fit(tr[feats], tr[label], categorical_feature=["acct_c", "agency_c"])
    return tr, te, m.predict_proba(te[feats])[:, 1]


def run_ok():
    inv, X, feats = ok_frame()
    cut = pd.Timestamp("2019-01-01")
    tr, te, p = fit_predict(X, feats, cut)
    y, amt = te.late45.values, te.amt.values

    # H1 bootstrap CIs
    boots = {"auc": [], "recall20": [], "capture_capped": []}
    idx = np.arange(len(y))
    for _ in range(300):
        s = rng.choice(idx, len(idx), replace=True)
        if y[s].sum() == 0:
            continue
        boots["auc"].append(roc_auc_score(y[s], p[s]))
        boots["recall20"].append(recall_at(y[s], p[s]))
        boots["capture_capped"].append(capture_capped(y[s], p[s], amt[s]))
    ci = {
        k: {"point": r(np.mean(v)), "lo": r(np.percentile(v, 2.5)), "hi": r(np.percentile(v, 97.5))}
        for k, v in boots.items()
    }

    # H2 rolling-origin cutoffs
    rolling = []
    for c in ("2018-12-15", "2019-01-01", "2019-01-15", "2019-02-01", "2019-02-15"):
        tr_, te_, p_ = fit_predict(X, feats, pd.Timestamp(c))
        rolling.append(
            {
                "cutoff": c,
                "n_train": int(len(tr_)),
                "n_test": int(len(te_)),
                "base_rate": r(te_.late45.mean()),
                "auc": r(roc_auc_score(te_.late45, p_)),
                "recall20": r(recall_at(te_.late45.values, p_)),
                "capture_capped": r(capture_capped(te_.late45.values, p_, te_.amt.values)),
            }
        )

    # H3 label sensitivity (history features stay defined on >45 d; only the target changes)
    labels = []
    for lab in ("late30", "late45", "late60"):
        tr_, te_, p_ = fit_predict(X, feats, cut, label=lab)
        labels.append(
            {
                "label": lab,
                "base_rate": r(te_[lab].mean()),
                "auc": r(roc_auc_score(te_[lab], p_)),
                "recall20": r(recall_at(te_[lab].values, p_)),
            }
        )

    # H4 calibration: reliability on test; isotonic fitted on the last 20% of train by date
    e0, bins0 = ece(y, p)
    tr_sorted = tr.sort_values("inv_dt")
    n_val = int(0.2 * len(tr_sorted))
    fit_part, val_part = tr_sorted.iloc[:-n_val], tr_sorted.iloc[-n_val:]
    m2 = gbm().fit(fit_part[feats], fit_part.late45, categorical_feature=["acct_c", "agency_c"])
    iso = IsotonicRegression(out_of_bounds="clip").fit(
        m2.predict_proba(val_part[feats])[:, 1], val_part.late45
    )
    p_iso = iso.predict(m2.predict_proba(te[feats])[:, 1])
    e1, bins1 = ece(y, p_iso)
    calib = {
        "ece_raw": r(e0),
        "ece_isotonic": r(e1),
        "auc_isotonic": r(roc_auc_score(y, p_iso)),
        "bins_raw": bins0,
        "bins_isotonic": bins1,
        "mean_pred_raw": r(p.mean()),
        "mean_pred_iso": r(p_iso.mean()),
        "base_rate": r(y.mean()),
    }

    # H5 censoring: Kaplan-Meier on a cohort with ~8 months of follow-up (invoices dated Nov 2018)
    cohort = inv[(inv.inv_dt >= "2018-11-01") & (inv.inv_dt <= "2018-11-30")]
    kmf = KaplanMeierFitter().fit(cohort.days, event_observed=np.ones(len(cohort)))
    sf = {
        int(t): r(float(kmf.survival_function_at_times(t).iloc[0]))
        for t in (30, 45, 60, 90, 105, 150, 200)
    }
    # Cox PH on a subsample of the scoring window with history covariates
    sub = te.sample(min(60000, len(te)), random_state=SEED)[
        ["days", "log_amt", "ag_mean_days", "ag_late_rate", "ve_mean_days", "ve_late_rate"]
    ].fillna(-1)
    sub["event"] = 1
    cph = CoxPHFitter(penalizer=0.01).fit(sub, duration_col="days", event_col="event")
    surv = {
        "cohort_n": int(len(cohort)),
        "km_survival": sf,
        "share_paid_after_105d_in_cohort": r(
            1 - float(kmf.survival_function_at_times(105).iloc[0])
            if False
            else float(kmf.survival_function_at_times(105).iloc[0])
        ),
        "cox_concordance": r(cph.concordance_index_),
        "cox_hazard_ratios": {k: r(float(np.exp(v)), 3) for k, v in cph.params_.items()},
    }

    # H6 cross-fitted variance decomposition
    def crossfit_r2(y_s, g_s, min_n, folds=5):
        df = pd.DataFrame({"y": y_s.values, "g": g_s.values})
        counts = df.g.map(df.g.value_counts())
        df = df[counts >= min_n].reset_index(drop=True)
        fold = rng.integers(0, folds, len(df))
        pred = np.full(len(df), np.nan)
        for f in range(folds):
            means = df[fold != f].groupby("g")["y"].mean()
            pred[fold == f] = (
                df.loc[fold == f, "g"].map(means).fillna(df[fold != f].y.mean()).values
            )
        return float(1 - ((df.y - pred) ** 2).sum() / ((df.y - df.y.mean()) ** 2).sum())

    inv["pair"] = inv.agency.astype(str) + "|" + inv.vendor.astype(str)
    var = {
        "agency_r2_crossfit": r(crossfit_r2(inv.late45, inv.agency, 200)),
        "vendor_r2_crossfit": r(crossfit_r2(inv.late45, inv.vendor, 20)),
        "pair_r2_crossfit": r(crossfit_r2(inv.late45, inv.pair, 20)),
    }

    # H9 seed stability
    seeds = []
    for s in (1, 7, 42, 99, 2024):
        _, te_, p_ = fit_predict(X, feats, cut, seed=s)
        seeds.append(r(roc_auc_score(te_.late45, p_)))
    # H10 drift: PSI of predictions and key features, train vs test
    p_tr = (
        gbm()
        .fit(tr[feats], tr.late45, categorical_feature=["acct_c", "agency_c"])
        .predict_proba(tr[feats])[:, 1]
    )
    drift = {
        "psi_predictions": r(psi(p_tr, p)),
        "psi_log_amt": r(psi(tr.log_amt.values, te.log_amt.values)),
        "psi_ag_late_rate": r(
            psi(tr.ag_late_rate.fillna(-1).values, te.ag_late_rate.fillna(-1).values)
        ),
        "psi_ve_mean_days": r(
            psi(tr.ve_mean_days.fillna(-1).values, te.ve_mean_days.fillna(-1).values)
        ),
        "base_rate_train": r(tr.late45.mean()),
        "base_rate_test": r(te.late45.mean()),
        "share_no_agency_history_train": r(tr.ag_n.isna().mean()),
        "share_no_agency_history_test": r(te.ag_n.isna().mean()),
        "share_no_vendor_history_train": r(tr.ve_n.isna().mean()),
        "share_no_vendor_history_test": r(te.ve_n.isna().mean()),
        "median_agency_history_n_train": r(tr.ag_n.median(), 0),
        "median_agency_history_n_test": r(te.ag_n.median(), 0),
    }

    # H12 trailing-window history: does it remove the drift, and what does it cost?
    windows = []
    for wm, sk in ((None, None), (3, None), (6, None), (3, 20), (None, 20)):
        _, Xw, fw = ok_frame(window_months=wm, shrink_k=sk)
        trw, tew, pw = fit_predict(Xw, fw, cut)
        windows.append(
            {
                "window_months": wm,
                "shrink_k": sk,
                "auc": r(roc_auc_score(tew.late45, pw)),
                "recall20": r(recall_at(tew.late45.values, pw)),
                "psi_ag_late_rate": r(
                    psi(trw.ag_late_rate.fillna(-1).values, tew.ag_late_rate.fillna(-1).values)
                ),
                "psi_ve_mean_days": r(
                    psi(trw.ve_mean_days.fillna(-1).values, tew.ve_mean_days.fillna(-1).values)
                ),
                "share_no_vendor_history_test": r(tew.ve_n.isna().mean()),
            }
        )

    RES["ok"] = {
        "windows": windows,
        "n_test": int(len(te)),
        "ci": ci,
        "rolling": rolling,
        "labels": labels,
        "calibration": calib,
        "survival": surv,
        "variance_crossfit": var,
        "seed_aucs": seeds,
        "seed_auc_range": r(max(seeds) - min(seeds)),
        "drift": drift,
        "cleaning": inv.attrs.get("cleaning", {}),
    }
    return calib, sf, rolling


# ============================================================================ IBM


def run_ibm():
    df = load_ibm()
    hist = ibm_known_at_time_history(df)
    X = pd.concat([df, hist], axis=1)
    X["disputed"] = (X.Disputed == "Yes").astype(int)
    X["paper"] = (X.PaperlessBill == "Paper").astype(int)
    X["month"] = X.InvoiceDate.dt.month
    X["dow"] = X.InvoiceDate.dt.dayofweek
    X = pd.concat([X, pd.get_dummies(X.countryCode, prefix="c", dtype=int)], axis=1)
    feats = [
        "InvoiceAmount",
        "disputed",
        "paper",
        "month",
        "dow",
        "h_n",
        "h_late_rate",
        "h_days_late",
        "h_days_settle",
        "h_last_late",
        "open_n",
        "open_amt",
    ] + [c for c in X if c.startswith("c_")]

    def fit(cut, seed=SEED):
        tr, te = X[X.InvoiceDate < cut], X[X.InvoiceDate >= cut]
        m = lgb.LGBMClassifier(
            n_estimators=300,
            learning_rate=0.03,
            num_leaves=15,
            min_child_samples=20,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            random_state=seed,
            verbose=-1,
        ).fit(tr[feats].fillna(-1), tr.late)
        return tr, te, m.predict_proba(te[feats].fillna(-1))[:, 1]

    tr, te, p = fit(pd.Timestamp("2013-07-01"))
    y = te.late.values
    boots = {"auc": [], "recall20": []}
    idx = np.arange(len(y))
    for _ in range(500):
        s = rng.choice(idx, len(idx), replace=True)
        boots["auc"].append(roc_auc_score(y[s], p[s]))
        boots["recall20"].append(recall_at(y[s], p[s]))
    ci = {
        k: {"point": r(np.mean(v)), "lo": r(np.percentile(v, 2.5)), "hi": r(np.percentile(v, 97.5))}
        for k, v in boots.items()
    }
    rolling = []
    for c in ("2013-04-01", "2013-07-01", "2013-09-01"):
        tr_, te_, p_ = fit(pd.Timestamp(c))
        rolling.append(
            {
                "cutoff": c,
                "n_train": int(len(tr_)),
                "n_test": int(len(te_)),
                "auc": r(roc_auc_score(te_.late, p_)),
                "recall20": r(recall_at(te_.late.values, p_)),
            }
        )
    e0, bins0 = ece(y, p)
    seeds = [
        r(roc_auc_score(te.late, fit(pd.Timestamp("2013-07-01"), seed=s)[2]))
        for s in (1, 7, 42, 99, 2024)
    ]
    RES["ibm"] = {
        "n_test": int(len(te)),
        "ci": ci,
        "rolling": rolling,
        "ece_raw": r(e0),
        "bins_raw": bins0,
        "seed_aucs": seeds,
        "seed_auc_range": r(max(seeds) - min(seeds)),
    }


# ============================================================================ UK


def within(df: pd.DataFrame, cols: list[str], by: str) -> pd.DataFrame:
    """Company fixed effects by demeaning every column within company."""
    return df[cols] - df.groupby(by)[cols].transform("mean")


def run_uk():
    core = load_uk()
    core = core.copy()
    core["year"] = core.end.dt.year

    # H7 difference-in-differences around the Prompt Payment Code reform (effective 1 July 2021)
    d = core[(core.end <= "2021-06-30") | (core.end >= "2022-01-01")].copy()
    d["post"] = (d.end >= "2022-01-01").astype(int)
    d["treat_post"] = d.code_any * d.post
    means = d.groupby(["code_any", "post"])["pct_late"].mean().unstack()
    raw_did = float((means.loc[1, 1] - means.loc[1, 0]) - (means.loc[0, 1] - means.loc[0, 0]))
    year_d = pd.get_dummies(d.year, prefix="y", drop_first=True, dtype=float)
    d = pd.concat([d, year_d], axis=1)
    cols = ["pct_late", "code_any", "treat_post"] + list(
        year_d.columns
    )  # post absorbed by year effects
    w = within(d, cols, "cnum")
    Xd = w.drop(columns=["pct_late"])
    Xd = Xd.loc[:, Xd.std() > 1e-9]
    fe = sm.OLS(w.pct_late, Xd).fit(
        cov_type="cluster", cov_kwds={"groups": d.cnum.astype("category").cat.codes.values}
    )
    did = {
        "n_reports": int(len(d)),
        "companies": int(d.cnum.nunique()),
        "means": {f"code{c}_post{p}": r(means.loc[c, p], 1) for c in (0, 1) for p in (0, 1)},
        "raw_did": r(raw_did, 2),
        "fe_did_coef": r(fe.params.get("treat_post", np.nan), 2),
        "fe_did_se": r(fe.bse.get("treat_post", np.nan), 2),
        "fe_did_p": r(fe.pvalues.get("treat_post", np.nan), 4),
        "fe_code_coef_pre": r(fe.params.get("code_any", np.nan), 2),
    }

    # H8 cohort vs calendar: within-company, report number and year effects together
    c2 = core[core.report_no <= 14].copy()
    year_d = pd.get_dummies(c2.year, prefix="y", drop_first=True, dtype=float)
    c2 = pd.concat([c2, year_d], axis=1)
    cols = ["pct_late", "report_no"] + list(year_d.columns)
    w = within(c2, cols, "cnum")
    Xc = w.drop(columns=["pct_late"])
    Xc = Xc.loc[:, Xc.std() > 1e-9]
    fe2 = sm.OLS(w.pct_late, Xc).fit(
        cov_type="cluster", cov_kwds={"groups": c2.cnum.astype("category").cat.codes.values}
    )
    naive = sm.OLS(c2.pct_late, sm.add_constant(c2.report_no.astype(float))).fit()
    cohort = {
        "naive_slope_per_report": r(naive.params["report_no"], 3),
        "fe_slope_per_report_net_of_year": r(fe2.params.get("report_no", np.nan), 3),
        "fe_slope_se": r(fe2.bse.get("report_no", np.nan), 3),
        "fe_slope_p": r(fe2.pvalues.get("report_no", np.nan), 4),
        "year_effects": {k: r(v, 2) for k, v in fe2.params.items() if k.startswith("y_")},
    }

    RES["uk"] = {"did": did, "cohort": cohort, "cleaning": core.attrs.get("cleaning", {})}


# ============================================================================ figures


def make_figures(calib, sf, rolling):
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "bold",
            "axes.titlesize": 10,
        }
    )
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.0))
    # calibration
    for rows, c, lab in (
        (calib["bins_raw"], NAVY, f"raw (ECE {calib['ece_raw']:.3f})"),
        (calib["bins_isotonic"], GOLD, f"isotonic (ECE {calib['ece_isotonic']:.3f})"),
    ):
        axes[0].plot(
            [b["pred"] for b in rows],
            [b["actual"] for b in rows],
            marker="o",
            color=c,
            lw=1.8,
            label=lab,
        )
    axes[0].plot([0, 1], [0, 1], ls="--", color=GREY, lw=1)
    axes[0].set_xlim(0, 0.8)
    axes[0].set_ylim(0, 0.8)
    axes[0].set_xlabel("predicted probability")
    axes[0].set_ylabel("observed share late")
    axes[0].set_title("Oklahoma: calibration")
    axes[0].legend(frameon=False, fontsize=7.5)
    # rolling
    xs = [x["cutoff"][5:] for x in rolling]
    axes[1].plot(xs, [x["auc"] for x in rolling], marker="o", color=NAVY, lw=2, label="AUC")
    axes[1].plot(
        xs, [x["recall20"] for x in rolling], marker="s", color=GOLD, lw=2, label="recall@20%"
    )
    axes[1].set_ylim(0.4, 0.9)
    axes[1].set_xlabel("train/test cutoff (2018-19)")
    axes[1].set_title("Oklahoma: stability across cutoffs")
    axes[1].legend(frameon=False, fontsize=8)
    axes[1].tick_params(axis="x", labelrotation=45)
    # KM tail
    ts = sorted(sf)
    axes[2].plot(ts, [sf[t] * 100 for t in ts], marker="o", color=RED, lw=2)
    axes[2].axvline(105, color=GREY, ls=":", lw=1)
    axes[2].text(107, 20, "cut-off\nfollow-up", fontsize=7.5, color=GREY)
    axes[2].set_xlabel("days since invoice")
    axes[2].set_ylabel("% still unpaid (Nov-2018 cohort)")
    axes[2].set_title("Oklahoma: unpaid tail")
    axes[2].set_ylim(0, 30)
    fig.tight_layout()
    fig.savefig(FIG / "audits" / "hard1_calibration_stability_tail.png", dpi=200)
    plt.close(fig)


def main():
    calib, sf, rolling = run_ok()
    print("ok done")
    run_ibm()
    print("ibm done")
    run_uk()
    print("uk done")
    make_figures(calib, sf, rolling)
    # Stamped so a report cannot be mistaken for a stale copy of itself (record.json, A-6).
    RES["generated"] = str(date.today())
    (OUT / "audits" / "hardening.json").write_text(json.dumps(RES, indent=2), encoding="utf-8")
    print("saved hardening.json")
    o = RES["ok"]
    print("OK CI:", o["ci"])
    print("OK rolling:", [(x["cutoff"], x["auc"], x["recall20"]) for x in o["rolling"]])
    print(
        "OK labels:", [(x["label"], x["base_rate"], x["auc"], x["recall20"]) for x in o["labels"]]
    )
    print(
        "OK calib ECE raw/iso:",
        o["calibration"]["ece_raw"],
        o["calibration"]["ece_isotonic"],
        " mean pred raw/iso/base:",
        o["calibration"]["mean_pred_raw"],
        o["calibration"]["mean_pred_iso"],
        o["calibration"]["base_rate"],
    )
    print("OK KM:", o["survival"]["km_survival"], " cox c-index:", o["survival"]["cox_concordance"])
    print(
        "OK variance crossfit:",
        o["variance_crossfit"],
        " seeds:",
        o["seed_aucs"],
        " drift:",
        o["drift"],
    )
    print(
        "IBM CI:",
        RES["ibm"]["ci"],
        " rolling:",
        [(x["cutoff"], x["auc"]) for x in RES["ibm"]["rolling"]],
        " ECE:",
        RES["ibm"]["ece_raw"],
    )
    print("UK DiD:", RES["uk"]["did"])
    print("UK cohort:", RES["uk"]["cohort"])


if __name__ == "__main__":
    main()
