# ruff: noqa: E501
"""B2B-7 feasibility analysis: invoice-overdue prediction and collections prioritisation.

Loads the acquired public datasets, profiles them, tests the core assumption (payer
behaviour persists), trains leak-free baselines with time-based splits, and evaluates the
model as a collections work-list. Writes reports/b2b7/studies/results.json and figures to
reports/figures/b2b7/studies/. The feasibility document is built from that JSON.

Run:
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_feasibility.py"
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
from shironeko.data.loaders import load_ibm, load_ok, load_uk  # noqa: E402
from shironeko.paths import FIGURES, RAW_DATA, REPORTS  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    mean_absolute_error,
    roc_auc_score,
)  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

warnings.filterwarnings("ignore")
RAW = RAW_DATA / "b2b7"
FIG = FIGURES / "b2b7"
OUT = REPORTS / "b2b7"
FIG.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
SEED = 42
NAVY, GREY, GOLD, RED = "#1F3864", "#8A8A8A", "#C99A2E", "#B3392F"

RESULTS: dict = {}


def r(x, n=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def evaluate_ranking(y, p, amt, k_frac=0.2):
    """Classification metrics plus work-list capture at the top k% of the list."""
    y = np.asarray(y)
    p = np.asarray(p, dtype=float)
    amt = np.asarray(amt, dtype=float)
    k = int(k_frac * len(y))
    order_model = np.argsort(-(p * amt))
    order_amt = np.argsort(-amt)
    late_amt = amt * y
    total = late_amt.sum()
    top = np.argsort(-p)[:k]
    # fairer value view for heavy-tailed portfolios: cap amounts at the 95th percentile
    cap = np.minimum(amt, np.quantile(amt, 0.95))
    late_cap = cap * y
    order_model_cap = np.argsort(-(p * cap))
    order_cap = np.argsort(-cap)
    return {
        "recall_at_20": r(y[top].sum() / y.sum()),
        "capture_top20_model_capped": r(late_cap[order_model_cap[:k]].sum() / late_cap.sum()),
        "capture_top20_amount_capped": r(late_cap[order_cap[:k]].sum() / late_cap.sum()),
        "auc": r(roc_auc_score(y, p)),
        "pr_auc": r(average_precision_score(y, p)),
        "brier": r(brier_score_loss(y, p)),
        "base_rate": r(y.mean()),
        "precision_at_20": r(y[top].mean()),
        "lift_at_20": r(y[top].mean() / y.mean(), 2),
        "capture_top20_model": r(late_amt[order_model[:k]].sum() / total),
        "capture_top20_amount": r(late_amt[order_amt[:k]].sum() / total),
        "capture_top20_random": 0.2,
    }


def capture_curve(y, p, amt, cap_q=None):
    y = np.asarray(y)
    p = np.asarray(p, dtype=float)
    amt = np.asarray(amt, dtype=float)
    if cap_q is not None:
        amt = np.minimum(amt, np.quantile(amt, cap_q))
    late_amt = amt * y
    total = late_amt.sum()
    xs = np.linspace(0.02, 1.0, 50)
    out = {"x": xs.tolist()}
    for name, order in (("model", np.argsort(-(p * amt))), ("amount", np.argsort(-amt))):
        cum = np.cumsum(late_amt[order]) / total
        out[name] = [float(cum[min(int(f * len(y)) - 1, len(y) - 1)]) for f in xs]
    return out


# ============================================================================ IBM


def run_ibm():
    df = load_ibm()

    # known-at-time customer history: only invoices settled before this invoice was raised
    rows = []
    for _, g in df.groupby("customerID"):
        g = g.sort_values("InvoiceDate")
        for i, row in g.iterrows():
            h = g[g.SettledDate <= row.InvoiceDate]
            open_inv = g[(g.InvoiceDate < row.InvoiceDate) & (g.SettledDate > row.InvoiceDate)]
            rows.append(
                {
                    "idx": i,
                    "h_n": len(h),
                    "h_late_rate": h.late.mean() if len(h) else np.nan,
                    "h_days_late": h.DaysLate.mean() if len(h) else np.nan,
                    "h_days_settle": h.DaysToSettle.mean() if len(h) else np.nan,
                    "h_last_late": h.sort_values("SettledDate").late.iloc[-1] if len(h) else np.nan,
                    "open_n": len(open_inv),
                    "open_amt": open_inv.InvoiceAmount.sum(),
                }
            )
    hist = pd.DataFrame(rows).set_index("idx").sort_index()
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
    cut = pd.Timestamp("2013-07-01")
    tr, te = X[X.InvoiceDate < cut], X[X.InvoiceDate >= cut]
    Xtr, Xte = tr[feats].fillna(-1), te[feats].fillna(-1)

    lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5)).fit(Xtr, tr.late)
    gbm = lgb.LGBMClassifier(
        n_estimators=300,
        learning_rate=0.03,
        num_leaves=15,
        min_child_samples=20,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        random_state=SEED,
        verbose=-1,
    ).fit(Xtr, tr.late)
    p_gbm = gbm.predict_proba(Xte)[:, 1]

    # persistence quartiles (all invoices with history)
    sub = X.dropna(subset=["h_late_rate"])
    q = pd.qcut(sub.h_late_rate.rank(method="first"), 4, labels=["Q1", "Q2", "Q3", "Q4"])
    quart = sub.groupby(q, observed=True)["late"].mean().round(3).tolist()

    # days-late regression among late invoices (how late, not just whether)
    late_tr, late_te = tr[tr.late == 1], te[te.late == 1]
    reg = lgb.LGBMRegressor(
        n_estimators=200,
        learning_rate=0.05,
        num_leaves=7,
        min_child_samples=20,
        random_state=SEED,
        verbose=-1,
    ).fit(late_tr[feats].fillna(-1), late_tr.DaysLate)
    mae_model = mean_absolute_error(late_te.DaysLate, reg.predict(late_te[feats].fillna(-1)))
    mae_naive = mean_absolute_error(
        late_te.DaysLate, np.full(len(late_te), late_tr.DaysLate.median())
    )

    RESULTS["ibm"] = {
        "rows": int(len(df)),
        "customers": int(df.customerID.nunique()),
        "countries": int(df.countryCode.nunique()),
        "date_min": str(df.InvoiceDate.min().date()),
        "date_max": str(df.InvoiceDate.max().date()),
        "terms_days": int(df.assign(t=(df.DueDate - df.InvoiceDate).dt.days).t.mode()[0]),
        "late_rate": r(df.late.mean()),
        "days_late_mean_when_late": r(df.loc[df.late == 1, "DaysLate"].mean(), 1),
        "days_late_median_when_late": r(df.loc[df.late == 1, "DaysLate"].median(), 1),
        "amount_median": r(df.InvoiceAmount.median(), 2),
        "late_rate_disputed": r(df[df.Disputed == "Yes"].late.mean()),
        "late_rate_not_disputed": r(df[df.Disputed == "No"].late.mean()),
        "late_rate_paper": r(df[df.PaperlessBill == "Paper"].late.mean()),
        "late_rate_electronic": r(df[df.PaperlessBill == "Electronic"].late.mean()),
        "persistence_corr": r(sub.h_late_rate.corr(sub.late)),
        "persistence_quartiles": quart,
        "split_cutoff": str(cut.date()),
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "late_rate_train": r(tr.late.mean()),
        "late_rate_test": r(te.late.mean()),
        "model_prior_rate_only": evaluate_ranking(
            te.late, te.h_late_rate.fillna(tr.late.mean()), te.InvoiceAmount
        ),
        "model_logistic": evaluate_ranking(te.late, lr.predict_proba(Xte)[:, 1], te.InvoiceAmount),
        "model_lightgbm": evaluate_ranking(te.late, p_gbm, te.InvoiceAmount),
        "top_features": pd.Series(gbm.feature_importances_, index=feats)
        .sort_values(ascending=False)
        .head(6)
        .index.tolist(),
        "days_late_mae_model": r(mae_model, 1),
        "days_late_mae_naive": r(mae_naive, 1),
        "capture_curve": capture_curve(te.late, p_gbm, te.InvoiceAmount),
    }


# ============================================================================ UK PPR


def run_uk():
    core = load_uk()
    n_all = core.attrs.get("cleaning", {}).get("raw_rows", 114986)
    c_all = 10249  # companies in the raw export (see data/raw/b2b7/README.md)
    core = core.sort_values(["cnum", "end"]).copy()
    pp = core.dropna(subset=["prev_late", "prev_days"]).copy()
    q = pd.qcut(pp.prev_late.rank(method="first"), 4, labels=["Q1", "Q2", "Q3", "Q4"])
    quart = pp.groupby(q, observed=True)["pct_late"].median().round(1).tolist()

    # company-level model: predict next-period pct_late; time split on period end
    feats = [
        "prev_late",
        "prev_days",
        "prev2_late",
        "n_prev",
        "terms_short",
        "terms_long",
        "terms_max",
        "einv",
        "scf",
        "code_any",
        "construction",
        "pct_dispute_prev",
    ]
    pp["pct_dispute_prev"] = pp.groupby("cnum")["pct_dispute"].shift()
    cut = pd.Timestamp("2024-07-01")
    tr, te = pp[pp.end < cut], pp[pp.end >= cut]
    Xtr, Xte = tr[feats].fillna(-1), te[feats].fillna(-1)
    reg = lgb.LGBMRegressor(
        n_estimators=400,
        learning_rate=0.03,
        num_leaves=31,
        min_child_samples=50,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        random_state=SEED,
        verbose=-1,
    ).fit(Xtr, tr.pct_late)
    pred = reg.predict(Xte)
    mae_model = mean_absolute_error(te.pct_late, pred)
    mae_persist = mean_absolute_error(te.pct_late, te.prev_late)
    mae_mean = mean_absolute_error(te.pct_late, np.full(len(te), tr.pct_late.mean()))
    # as a classifier: will >= 25% of invoices be paid late next period?
    y = (te.pct_late >= 25).astype(int)
    auc_model = roc_auc_score(y, pred)
    auc_persist = roc_auc_score(y, te.prev_late)

    by_year = (
        core.groupby(core.end.dt.year)
        .agg(n=("id", "size"), med_days=("avg_days", "median"), mean_late=("pct_late", "mean"))
        .round(1)
    )

    RESULTS["uk"] = {
        "reports_all": int(n_all),
        "companies_all": int(c_all),
        "reports_usable": int(len(core)),
        "companies_usable": int(core.cnum.nunique()),
        "period_min": str(core.end.min().date()),
        "period_max": str(core.end.max().date()),
        "avg_days_median": r(core.avg_days.median(), 1),
        "avg_days_p90": r(core.avg_days.quantile(0.9), 1),
        "pct_late_median": r(core.pct_late.median(), 1),
        "pct_late_mean": r(core.pct_late.mean(), 1),
        "pct_late_p90": r(core.pct_late.quantile(0.9), 1),
        "share_reports_late_ge25": r((core.pct_late >= 25).mean()),
        "share_reports_late_ge50": r((core.pct_late >= 50).mean()),
        "pct_60plus_median": r(core.pct_60p.median(), 1),
        "pct_dispute_mean": r(core.pct_dispute.mean(), 2),
        "terms_short_mode": int(core.terms_short.mode()[0]),
        "by_year": {int(k): v for k, v in by_year.to_dict("index").items()},
        "persistence_n": int(len(pp)),
        "persistence_corr_late": r(pp.prev_late.corr(pp.pct_late)),
        "persistence_corr_days": r(pp.prev_days.corr(pp.avg_days)),
        "persistence_abs_change_median": r((pp.pct_late - pp.prev_late).abs().median(), 1),
        "persistence_quartiles": quart,
        "median_late_einv": {
            str(k): float(v) for k, v in core.groupby("einv")["pct_late"].median().to_dict().items()
        },
        "median_late_code": {
            str(k): float(v)
            for k, v in core.groupby("code_any")["pct_late"].median().to_dict().items()
        },
        "corr_terms_days": r(core.terms_short.corr(core.avg_days)),
        "split_cutoff": str(cut.date()),
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "mae_model": r(mae_model, 1),
        "mae_persistence": r(mae_persist, 1),
        "mae_mean_baseline": r(mae_mean, 1),
        "auc_ge25_model": r(auc_model),
        "auc_ge25_persistence": r(auc_persist),
        "pct_late_hist": np.histogram(core.pct_late, bins=20, range=(0, 100))[0].tolist(),
    }


# ============================================================================ Oklahoma


# load_ok now lives in shironeko.data.loaders (schema-validated, cached); imported above.


def history_features(inv: pd.DataFrame, key: str, prefix: str) -> pd.DataFrame:
    """Leak-free history: stats over invoices PAID before the start of the invoice's month."""
    h = inv[[key, "pay_dt", "days", "late45", "amt"]].copy()
    h["pm"] = h.pay_dt.dt.to_period("M")
    agg = (
        h.groupby([key, "pm"])
        .agg(n=("days", "size"), days_sum=("days", "sum"), late_sum=("late45", "sum"))
        .reset_index()
    )
    agg = agg.sort_values([key, "pm"])
    for c in ("n", "days_sum", "late_sum"):
        agg[c] = agg.groupby(key)[c].cumsum()
    agg["pm"] = agg.pm + 1  # stats become usable from the following month
    months = pd.period_range(h.pm.min(), h.pm.max() + 1, freq="M")
    full = agg.set_index([key, "pm"]).reindex(
        pd.MultiIndex.from_product([agg[key].unique(), months], names=[key, "pm"])
    )
    full = full.groupby(level=0).ffill().reset_index()
    full[f"{prefix}_n"] = full.n
    full[f"{prefix}_mean_days"] = full.days_sum / full.n
    full[f"{prefix}_late45_rate"] = full.late_sum / full.n
    return full[[key, "pm", f"{prefix}_n", f"{prefix}_mean_days", f"{prefix}_late45_rate"]]


def run_ok():
    n_lines, inv = load_ok()
    inv["im"] = inv.inv_dt.dt.to_period("M")
    ag = history_features(inv, "agency", "ag")
    ve = history_features(inv, "vendor", "ve")
    X = inv.merge(ag, left_on=["agency", "im"], right_on=["agency", "pm"], how="left").drop(
        columns="pm"
    )
    X = X.merge(ve, left_on=["vendor", "im"], right_on=["vendor", "pm"], how="left").drop(
        columns="pm"
    )
    X["month"] = X.inv_dt.dt.month
    X["dow"] = X.inv_dt.dt.dayofweek
    X["log_amt"] = np.log1p(X.amt)
    top_acct = X.acct.value_counts().head(30).index
    X["acct_c"] = X.acct.where(X.acct.isin(top_acct), "other").astype("category")
    X["agency_c"] = X.agency.astype("category")

    # scoring window: invoices with >= 3.5 months of observed follow-up before the data ends (2019-06-30)
    win = X[(X.inv_dt >= "2018-11-01") & (X.inv_dt <= "2019-03-15")].copy()
    cut = pd.Timestamp("2019-01-01")
    tr, te = win[win.inv_dt < cut], win[win.inv_dt >= cut]
    feats = [
        "log_amt",
        "n_lines",
        "month",
        "dow",
        "ag_n",
        "ag_mean_days",
        "ag_late45_rate",
        "ve_n",
        "ve_mean_days",
        "ve_late45_rate",
        "acct_c",
        "agency_c",
    ]
    gbm = lgb.LGBMClassifier(
        n_estimators=400,
        learning_rate=0.05,
        num_leaves=63,
        min_child_samples=100,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        random_state=SEED,
        verbose=-1,
    )
    gbm.fit(tr[feats], tr.late45, categorical_feature=["acct_c", "agency_c"])
    p = gbm.predict_proba(te[feats])[:, 1]
    # history-only baselines
    p_ag = te.ag_late45_rate.fillna(tr.late45.mean())
    p_ve = te.ve_late45_rate.fillna(tr.late45.mean())

    # persistence quartiles on the window (agency history vs outcome)
    sub = win.dropna(subset=["ag_late45_rate"])
    q = pd.qcut(sub.ag_late45_rate.rank(method="first"), 4, labels=["Q1", "Q2", "Q3", "Q4"])
    quart = sub.groupby(q, observed=True)["late45"].mean().round(3).tolist()
    subv = win.dropna(subset=["ve_late45_rate"])
    qv = pd.qcut(subv.ve_late45_rate.rank(method="first"), 4, labels=["Q1", "Q2", "Q3", "Q4"])
    quart_v = subv.groupby(qv, observed=True)["late45"].mean().round(3).tolist()

    by_agency = (
        inv.groupby("agency").agg(n=("days", "size"), late45=("late45", "mean")).query("n >= 2000")
    )

    RESULTS["ok"] = {
        "payment_lines": int(n_lines),
        "invoices": int(len(inv)),
        "vendors": int(inv.vendor.nunique()),
        "agencies": int(inv.agency.nunique()),
        "inv_min": str(inv.inv_dt.min().date()),
        "inv_max": str(inv.inv_dt.max().date()),
        "pay_min": str(inv.pay_dt.min().date()),
        "pay_max": str(inv.pay_dt.max().date()),
        "days_median": r(inv.days.median(), 0),
        "days_mean": r(inv.days.mean(), 1),
        "days_p90": r(inv.days.quantile(0.9), 0),
        "share_gt30": r(inv.late30.mean()),
        "share_gt45": r(inv.late45.mean()),
        "value_share_gt30": r(inv.loc[inv.late30 == 1, "amt"].sum() / inv.amt.sum()),
        "amount_median": r(inv.amt.median(), 0),
        "agency_late45_min": r(by_agency.late45.min()),
        "agency_late45_max": r(by_agency.late45.max()),
        "agencies_ge2000": int(len(by_agency)),
        "persistence_quartiles_agency": quart,
        "persistence_quartiles_vendor": quart_v,
        "window": "2018-11-01 to 2019-03-15",
        "split_cutoff": str(cut.date()),
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "late45_train": r(tr.late45.mean()),
        "late45_test": r(te.late45.mean()),
        "model_agency_history_only": evaluate_ranking(te.late45, p_ag, te.amt),
        "model_vendor_history_only": evaluate_ranking(te.late45, p_ve, te.amt),
        "model_lightgbm": evaluate_ranking(te.late45, p, te.amt),
        "top_features": pd.Series(gbm.feature_importances_, index=feats)
        .sort_values(ascending=False)
        .head(6)
        .index.tolist(),
        "capture_curve": capture_curve(te.late45, p, te.amt),
        "capture_curve_capped": capture_curve(te.late45, p, te.amt, cap_q=0.95),
        "days_hist": np.histogram(inv.days.clip(upper=120), bins=24, range=(0, 120))[0].tolist(),
    }


# ============================================================================ figures


def make_figures():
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

    # 1. persistence across three datasets
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 2.9))
    panels = [
        (
            "IBM invoices (n=2,466)",
            [x * 100 for x in RESULTS["ibm"]["persistence_quartiles"]],
            "% of invoices late",
        ),
        (
            "UK large companies (n=95,899 periods)",
            RESULTS["uk"]["persistence_quartiles"],
            "median % invoices paid late",
        ),
        (
            "Oklahoma invoices (n=305,387)",
            [x * 100 for x in RESULTS["ok"]["persistence_quartiles_agency"]],
            "% of invoices paid after 45 days",
        ),
    ]
    for ax, (title, vals, ylab) in zip(axes, panels, strict=True):
        bars = ax.bar(
            ["Q1\nbest", "Q2", "Q3", "Q4\nworst"], vals, color=[NAVY, NAVY, GOLD, RED], width=0.6
        )
        ax.set_title(title)
        ax.set_ylabel(ylab)
        for b, v in zip(bars, vals, strict=True):
            ax.text(
                b.get_x() + b.get_width() / 2,
                b.get_height() + 1,
                f"{v:.0f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
        ax.set_ylim(0, max(vals) * 1.25)
    for ax in axes:
        ax.set_xlabel("quartile of prior late-payment behaviour")
    fig.suptitle(
        "Late payment in the next period, by quartile of the payer's prior behaviour",
        fontsize=10,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "fig1_persistence.png", dpi=200)
    plt.close(fig)

    # 2. work-list capture curves
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.4))
    for ax, key, curve, title in zip(
        axes,
        ("ibm", "ok"),
        ("capture_curve", "capture_curve_capped"),
        ("IBM invoices (test period)", "Oklahoma invoices (test period; amounts capped at p95)"),
        strict=True,
    ):
        cc = RESULTS[key][curve]
        x = [v * 100 for v in cc["x"]]
        ax.plot(
            x, [v * 100 for v in cc["model"]], color=NAVY, lw=2, label="model: p(late) x amount"
        )
        ax.plot(x, [v * 100 for v in cc["amount"]], color=GOLD, lw=2, label="largest amount first")
        ax.plot([0, 100], [0, 100], color=GREY, lw=1, ls="--", label="random")
        ax.axvline(20, color=GREY, lw=0.8, ls=":")
        ax.set_xlabel("% of work list worked (top of list first)")
        ax.set_ylabel("% of late-invoice value captured")
        ax.set_title(title)
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 100)
        ax.legend(loc="lower right", frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "fig2_capture.png", dpi=200)
    plt.close(fig)

    # 3. UK distribution and trend
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.0))
    hist = RESULTS["uk"]["pct_late_hist"]
    axes[0].bar(np.arange(0, 100, 5) + 2.5, hist, width=4.6, color=NAVY)
    axes[0].set_xlabel("% of invoices not paid within agreed terms (per report)")
    axes[0].set_ylabel("reports")
    axes[0].set_title("UK: distribution across 105k statutory reports")
    axes[0].axvline(RESULTS["uk"]["pct_late_median"], color=RED, lw=1.2, ls="--")
    axes[0].text(
        RESULTS["uk"]["pct_late_median"] + 1.5,
        max(hist) * 0.9,
        f"median {RESULTS['uk']['pct_late_median']:.0f}%",
        color=RED,
        fontsize=8,
    )
    yrs = RESULTS["uk"]["by_year"]
    ys = sorted(int(y) for y in yrs)
    axes[1].plot(ys, [yrs[y]["mean_late"] for y in ys], color=NAVY, lw=2, marker="o", ms=4)
    axes[1].set_title("UK: mean % paid late, by reporting year")
    axes[1].set_ylabel("% invoices paid late (mean)")
    axes[1].set_ylim(0, 40)
    axes[1].set_xticks(ys)
    axes[1].tick_params(axis="x", labelrotation=45)
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "fig3_uk.png", dpi=200)
    plt.close(fig)

    # 4. Oklahoma days-to-pay
    fig, ax = plt.subplots(figsize=(6.4, 2.8))
    h = RESULTS["ok"]["days_hist"]
    ax.bar(np.arange(0, 120, 5) + 2.5, [v / 1000 for v in h], width=4.6, color=NAVY)
    ax.axvline(30, color=GOLD, lw=1.2, ls="--")
    ax.axvline(45, color=RED, lw=1.2, ls="--")
    ax.text(31, max(h) / 1000 * 0.9, "30 d", color=GOLD, fontsize=8)
    ax.text(46, max(h) / 1000 * 0.75, "45 d", color=RED, fontsize=8)
    ax.set_xlabel("days from invoice date to payment date (capped at 120)")
    ax.set_ylabel("invoices (thousands)")
    ax.set_title(f"Oklahoma: days to pay, {RESULTS['ok']['invoices']:,} invoices")
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "fig4_ok_days.png", dpi=200)
    plt.close(fig)


def main():
    run_ibm()
    print("ibm done")
    run_uk()
    print("uk done")
    run_ok()
    print("ok done")
    make_figures()
    # Stamped so a report cannot be mistaken for a stale copy of itself (record.json, A-6).
    RESULTS["generated"] = str(date.today())
    (OUT / "studies" / "results.json").write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")
    print(f"saved {OUT / 'studies' / 'results.json'}")
    for k in ("ibm", "uk", "ok"):
        m = RESULTS[k].get("model_lightgbm") or {}
        print(
            k,
            {
                kk: m.get(kk)
                for kk in (
                    "auc",
                    "pr_auc",
                    "lift_at_20",
                    "capture_top20_model",
                    "capture_top20_amount",
                )
            },
        )
    print(
        "uk",
        {
            k: RESULTS["uk"][k]
            for k in (
                "mae_model",
                "mae_persistence",
                "mae_mean_baseline",
                "auc_ge25_model",
                "auc_ge25_persistence",
            )
        },
    )


if __name__ == "__main__":
    main()
