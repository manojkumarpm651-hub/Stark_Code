# ruff: noqa: E501
"""Australian Payment Times Reports Register: corroboration of the UK findings.

Payment times of large Australian entities to SMALL-BUSINESS suppliers, 2020-2026.
Tests: persistence (Feasibility 01, Test 1), terms and supply-chain finance (Behaviour 01,
M9/M10), the small-supplier question (M7), and the transparency trend (M11).
Writes reports/b2b7/studies/au.json and reports/figures/b2b7/studies/au1_register.png.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_au.py"
"""

from __future__ import annotations

import json
import warnings
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from shironeko.data.loaders import load_au  # noqa: E402
from shironeko.paths import FIGURES, REPORTS  # noqa: E402

warnings.filterwarnings("ignore")
FIG = FIGURES / "b2b7"
OUT = REPORTS / "b2b7"
NAVY, GREY, GOLD, RED = "#1F3864", "#8A8A8A", "#C99A2E", "#B3392F"


def r(x, n=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def main() -> None:
    df = load_au()
    n_loaded = len(df)
    # reports whose payment-time bins are empty describe periods with no small-business
    # invoices, not entities that paid nobody; drop them from the payment-time statistics
    binsum = df.pct_30.fillna(0) + df.pct_31_60.fillna(0) + df.pct_60p.fillna(0)
    empty = binsum < 90
    df = df[~empty].copy().sort_values(["abn", "end"])
    df["prev_pct_30"] = df.groupby("abn")["pct_30"].shift()
    df["prev_pct_60p"] = df.groupby("abn")["pct_60p"].shift()
    df["report_no"] = df.groupby("abn").cumcount() + 1
    df["year"] = df.end.dt.year

    pp = df.dropna(subset=["prev_pct_30", "prev_pct_60p"])
    q = pd.qcut(pp.prev_pct_30.rank(method="first"), 4, labels=["Q1", "Q2", "Q3", "Q4"])
    quart_30 = pp.groupby(q, observed=True)["pct_30"].median().round(1).tolist()
    q2 = pd.qcut(pp.prev_pct_60p.rank(method="first"), 4, labels=["Q1", "Q2", "Q3", "Q4"])
    quart_60 = pp.groupby(q2, observed=True)["pct_60p"].median().round(1).tolist()

    tb = pd.cut(df.terms, [-1, 30, 60, 1000], labels=["<=30", "31-60", ">60"])
    by_terms = (
        df.groupby(tb, observed=True)
        .agg(n=("abn", "size"), pct_30=("pct_30", "median"), pct_60p=("pct_60p", "median"))
        .round(1)
    )
    by_scf = (
        df.groupby("scf")
        .agg(
            n=("abn", "size"),
            pct_30=("pct_30", "median"),
            pct_60p=("pct_60p", "median"),
            terms=("terms", "median"),
        )
        .round(1)
    )
    by_year = (
        df.groupby("year")
        .agg(n=("abn", "size"), med_pct_30=("pct_30", "median"), mean_pct_60p=("pct_60p", "mean"))
        .round(1)
    )
    by_rep = (
        df[df.report_no <= 10]
        .groupby("report_no")
        .agg(n=("abn", "size"), med_pct_30=("pct_30", "median"), mean_pct_60p=("pct_60p", "mean"))
        .round(1)
    )
    std = df[df.scheme == "standard"]
    ind = (
        df.groupby("industry")
        .agg(n=("abn", "size"), pct_30=("pct_30", "median"), pct_60p=("pct_60p", "median"))
        .query("n >= 500")
        .sort_values("pct_60p", ascending=False)
        .round(1)
    )

    res = {
        "reports_loaded": int(n_loaded),
        "reports_with_empty_bins_dropped": int(empty.sum()),
        "reports_used": int(len(df)),
        "entities": int(df.abn.nunique()),
        "period_min": str(df.end.min().date()),
        "period_max": str(df.end.max().date()),
        "by_scheme": {k: int(v) for k, v in df.scheme.value_counts().items()},
        "pct_30_median": r(df.pct_30.median(), 1),
        "pct_30_quartiles": df.pct_30.quantile([0.25, 0.5, 0.75]).round(1).tolist(),
        "pct_60p_median": r(df.pct_60p.median(), 1),
        "pct_60p_mean": r(df.pct_60p.mean(), 1),
        "pct_60p_p90": r(df.pct_60p.quantile(0.9), 1),
        "share_reports_60p_ge10": r((df.pct_60p >= 10).mean()),
        "standard_scheme": {
            "n": int(len(std)),
            "pct_within_terms_median": r(std.pct_within_terms.median(), 1),
            "pct_late_proxy_median": r(100 - std.pct_within_terms.median(), 1),
            "avg_days_median": r(std.avg_days.median(), 1),
            "median_days_median": r(std.median_days.median(), 1),
        },
        "persistence_n": int(len(pp)),
        "persistence_corr_pct30": r(pp.prev_pct_30.corr(pp.pct_30)),
        "persistence_corr_pct60p": r(pp.prev_pct_60p.corr(pp.pct_60p)),
        "persistence_abs_change_median_pct30": r((pp.pct_30 - pp.prev_pct_30).abs().median(), 1),
        "quartiles_next_pct30_by_prev": quart_30,
        "quartiles_next_pct60p_by_prev": quart_60,
        "by_terms": {str(k): v for k, v in by_terms.to_dict("index").items()},
        "by_scf": {str(int(k)): v for k, v in by_scf.to_dict("index").items()},
        "by_year": {int(k): v for k, v in by_year.to_dict("index").items()},
        "by_report_no": {int(k): v for k, v in by_rep.to_dict("index").items()},
        "industry_slowest": {k: v for k, v in ind.head(5).to_dict("index").items()},
        "industry_fastest": {k: v for k, v in ind.tail(3).to_dict("index").items()},
        "terms_median": r(df.terms.median(), 0),
        "cleaning": df.attrs.get("cleaning", {}),
    }
    # Stamped so a report cannot be mistaken for a stale copy of itself (record.json, A-6).
    res["generated"] = str(date.today())
    (OUT / "studies" / "au.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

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
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 2.9))
    bars = axes[0].bar(
        ["Q1\nworst", "Q2", "Q3", "Q4\nbest"], quart_30, color=[RED, GOLD, NAVY, NAVY], width=0.6
    )
    for b, v in zip(bars, quart_30, strict=True):
        axes[0].text(
            b.get_x() + b.get_width() / 2, b.get_height() + 1, f"{v:.0f}", ha="center", fontsize=8
        )
    axes[0].set_ylim(0, 110)
    axes[0].set_ylabel("% small-business invoices paid within 30 d")
    axes[0].set_xlabel("quartile of previous report")
    axes[0].set_title(f"Persistence (r = {res['persistence_corr_pct30']:.2f})")
    ys = sorted(res["by_year"])
    axes[1].plot(ys, [res["by_year"][y]["med_pct_30"] for y in ys], marker="o", color=NAVY, lw=2)
    axes[1].set_ylim(0, 100)
    axes[1].set_ylabel("median % paid within 30 d")
    axes[1].set_title("By reporting year")
    axes[1].set_xticks(ys)
    labels = list(res["by_terms"].keys())
    axes[2].bar(
        range(len(labels)), [res["by_terms"][k]["pct_30"] for k in labels], color=[NAVY, GOLD, RED]
    )
    axes[2].set_xticks(range(len(labels)))
    axes[2].set_xticklabels([f"terms {k} d" for k in labels])
    axes[2].set_ylabel("median % paid within 30 d")
    axes[2].set_title("By standard payment terms")
    axes[2].set_ylim(0, 100)
    fig.suptitle(
        f"Australian register: {res['reports_used']:,} reports, {res['entities']:,} entities, payments to small businesses",
        fontsize=10,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "au1_register.png", dpi=200)
    plt.close(fig)
    print(
        f"saved au.json: {res['reports_used']:,} reports; persistence {res['persistence_corr_pct30']}; by terms {res['by_terms']}; by year {[(y, res['by_year'][y]['med_pct_30']) for y in ys]}; scf {res['by_scf']}"
    )


if __name__ == "__main__":
    main()
