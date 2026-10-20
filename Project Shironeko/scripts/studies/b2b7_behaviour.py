# ruff: noqa: E501
"""B2B-7 behavioural analysis: the payer psychology matrix.

Tests, on the three acquired datasets, the signatures that deliberate payment-timing
behaviour would leave in data: deadline hugging just before penalty thresholds, payment-run
cadence, month-end and fiscal-year-end batching, amount and supplier-power effects, disputes
as delay, long-terms stretching, transparency (being observed) effects, and payer
segmentation into behavioural types. Writes reports/b2b7/studies/behaviour.json and figures
reports/figures/b2b7/studies/beh*.png.

Run after scripts/studies/b2b7_feasibility.py (reuses its Oklahoma loader):
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_behaviour.py"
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
from shironeko.data.loaders import load_ok, load_uk  # noqa: E402
from shironeko.paths import FIGURES, RAW_DATA, REPORTS  # noqa: E402

warnings.filterwarnings("ignore")
RAW = RAW_DATA / "b2b7"
FIG = FIGURES / "b2b7"
OUT = REPORTS / "b2b7"
NAVY, GREY, GOLD, RED, GREEN = "#1F3864", "#8A8A8A", "#C99A2E", "#B3392F", "#3A7D44"
RES: dict = {}


def r(x, n=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def between_group_r2(y: pd.Series, g: pd.Series, min_n: int) -> float:
    """Share of variance in y explained by group means (groups with at least min_n rows)."""
    df = pd.DataFrame({"y": y.values, "g": g.values})
    counts = df.g.map(df.g.value_counts())
    df = df[counts >= min_n]
    if df.empty:
        return float("nan")
    means = df.groupby("g")["y"].transform("mean")
    return float(1 - ((df.y - means) ** 2).sum() / ((df.y - df.y.mean()) ** 2).sum())


# ============================================================================ Oklahoma


def run_ok():
    _, inv = load_ok()
    n = len(inv)
    d = inv.days.astype(int)

    # 1. deadline effect: 1-day histogram 0..90 and bunching just before 30 and 45
    hist = np.bincount(d.clip(upper=91), minlength=92)[:91].tolist()

    def mass(a, b):
        return int(((d >= a) & (d <= b)).sum())

    weekly = [hist[k] for k in (7, 14, 21, 28, 35, 42)]
    neighbours = [hist[k] for k in (6, 8, 13, 15, 20, 22, 27, 29, 34, 36, 41, 43)]
    weekly_periodicity = (sum(weekly) / len(weekly)) / max(1, sum(neighbours) / len(neighbours))
    bunch_45 = mass(43, 45) / max(1, (mass(40, 42) + mass(46, 48)) / 2)
    bunch_30 = mass(28, 30) / max(1, (mass(25, 27) + mass(31, 33)) / 2)
    drop_after_45 = mass(46, 48) / max(1, mass(43, 45))

    # 2. payment-run cadence: weekday and day-of-month of the payment date
    dow = inv.pay_dt.dt.dayofweek.value_counts().reindex(range(7), fill_value=0)
    dom = inv.pay_dt.dt.day.value_counts().reindex(range(1, 32), fill_value=0)
    last5 = inv.pay_dt.dt.day >= (inv.pay_dt.dt.days_in_month - 4)
    first5 = inv.pay_dt.dt.day <= 5

    # 3. fiscal-year-end: payments by month (FY2019 = Jul 2018 .. Jun 2019)
    pm = inv.pay_dt.dt.to_period("M")
    by_month = inv.groupby(pm).agg(
        n=("days", "size"),
        value=("amt", "sum"),
        mean_days=("days", "mean"),
        late45=("late45", "mean"),
    )
    by_month.index = by_month.index.astype(str)
    june = by_month.loc["2019-06"] if "2019-06" in by_month.index else None

    # 4. amount effect
    inv["amt_decile"] = pd.qcut(inv.amt.rank(method="first"), 10, labels=False) + 1
    by_amt = (
        inv.groupby("amt_decile")
        .agg(
            n=("days", "size"),
            med_amt=("amt", "median"),
            med_days=("days", "median"),
            late45=("late45", "mean"),
        )
        .round(3)
    )

    # 5. supplier power, one row per supplier: suppliers with >= 10 invoices, grouped into
    #    deciles of their annual billing. Invoice-weighted deciles were distorted by a few
    #    giant payees that hold a large share of all invoices.
    v = inv.groupby("vendor").agg(
        n=("days", "size"),
        value=("amt", "sum"),
        late45=("late45", "mean"),
        med_days=("days", "median"),
    )
    top_vendors = v.sort_values("n", ascending=False).head(3)
    top_vendor_share = r(top_vendors.n.sum() / n)
    v10 = v[v.n >= 10].copy()
    v10["decile"] = pd.qcut(v10.value.rank(method="first"), 10, labels=False) + 1
    by_vendor = (
        v10.groupby("decile")
        .agg(
            vendors=("n", "size"),
            med_value=("value", "median"),
            late45=("late45", "mean"),
            med_days=("med_days", "median"),
        )
        .round(3)
    )
    small_vs_large = {
        "decile1_late45": r(by_vendor.loc[1, "late45"]),
        "decile10_late45": r(by_vendor.loc[10, "late45"]),
        "vendors_with_10plus": int(len(v10)),
    }

    # 6. agency concentration of lateness
    ag = (
        inv.groupby("agency")
        .agg(n=("days", "size"), late_n=("late45", "sum"), late45=("late45", "mean"))
        .sort_values("late_n", ascending=False)
    )
    top10 = ag.head(max(1, len(ag) // 10))
    conc = {
        "agencies": int(len(ag)),
        "top10pct_agencies_share_of_late_invoices": r(top10.late_n.sum() / ag.late_n.sum()),
        "top10pct_agencies_share_of_all_invoices": r(top10.n.sum() / ag.n.sum()),
    }

    # 7. is lateness a payer policy or a relationship? variance explained by payer vs payee vs pair
    inv["pair"] = inv.agency.astype(str) + "|" + inv.vendor.astype(str)
    var = {
        "agency_r2": r(between_group_r2(inv.late45, inv.agency, 200)),
        "vendor_r2": r(between_group_r2(inv.late45, inv.vendor, 20)),
        "pair_r2": r(between_group_r2(inv.late45, inv.pair, 20)),
        "days_agency_r2": r(between_group_r2(inv.days, inv.agency, 200)),
        "days_vendor_r2": r(between_group_r2(inv.days, inv.vendor, 20)),
    }

    # 8. how cheap is being late? statutory interest at the FY2027 rate on the median late invoice
    late = inv[inv.late45 == 1]
    med_late_amt = float(late.amt.median())
    med_days_over = float((late.days - 45).median())
    interest = med_late_amt * 0.0368 * med_days_over / 365

    RES["ok"] = {
        "invoices": int(n),
        "days_hist_1d": hist,
        "bunching_index_45": r(bunch_45, 2),
        "weekly_periodicity": r(weekly_periodicity, 2),
        "bunching_index_30": r(bunch_30, 2),
        "drop_ratio_after_45": r(drop_after_45, 2),
        "share_43_45": r(mass(43, 45) / n),
        "share_46_48": r(mass(46, 48) / n),
        "share_0_7": r(mass(0, 7) / n),
        "pay_dow": dow.tolist(),
        "pay_dow_top2_share": r(dow.sort_values(ascending=False).head(2).sum() / n),
        "pay_dom": dom.tolist(),
        "share_last5_days": r(last5.mean()),
        "share_first5_days": r(first5.mean()),
        "expected_5day_share": r(5 / 30.4),
        "by_month": {
            k: {kk: r(vv, 3) for kk, vv in v.items()} for k, v in by_month.to_dict("index").items()
        },
        "june_share_of_value": r(june.value / by_month.value.sum()) if june is not None else None,
        "june_share_of_count": r(june.n / by_month.n.sum()) if june is not None else None,
        "top3_vendors_share_of_invoices": top_vendor_share,
        "small_vs_large_suppliers": small_vs_large,
        "by_amount_decile": {int(k): v for k, v in by_amt.to_dict("index").items()},
        "by_vendor_decile": {int(k): v for k, v in by_vendor.to_dict("index").items()},
        "concentration": conc,
        "variance": var,
        "median_late_amount": r(med_late_amt, 0),
        "median_days_over_45": r(med_days_over, 0),
        "statutory_interest_on_median_late_invoice_usd": r(interest, 2),
        "interest_rate_fy2027": 0.0368,
    }
    return inv


# ============================================================================ IBM


def run_ibm():
    p = RAW / "ibm_ar" / "WA_Fn-UseC_-Accounts-Receivable.csv"
    df = pd.read_csv(p, dtype={"invoiceNumber": str, "customerID": str})
    for c in ["InvoiceDate", "DueDate", "SettledDate"]:
        df[c] = pd.to_datetime(df[c], format="%m/%d/%Y")
    df["late"] = (df.DaysLate > 0).astype(int)
    d = df.DaysToSettle.astype(int)
    hist = np.bincount(d.clip(upper=76), minlength=77)[:76].tolist()

    timing = {
        "early_lt_30": r((d < 30).mean()),
        "on_due_30": r((d == 30).mean()),
        "grace_31_37": r(((d >= 31) & (d <= 37)).mean()),
        "late_38_plus": r((d >= 38).mean()),
        "mass_28_30_vs_25_27": r(
            ((d >= 28) & (d <= 30)).sum() / max(1, ((d >= 25) & (d <= 27)).sum()), 2
        ),
    }

    # disputes as delay
    disp = (
        df.groupby("Disputed")
        .agg(
            n=("late", "size"),
            late=("late", "mean"),
            days_late_mean=("DaysLate", "mean"),
            days_settle_med=("DaysToSettle", "median"),
        )
        .round(3)
    )
    cust = df.groupby("customerID").agg(
        n=("late", "size"),
        late=("late", "mean"),
        dispute=("Disputed", lambda s: (s == "Yes").mean()),
        days_late=("DaysLate", "mean"),
        settle_std=("DaysToSettle", "std"),
        paper=("PaperlessBill", lambda s: (s == "Paper").mean()),
    )
    dispute_corr = r(cust.dispute.corr(cust.late))

    # customer typology
    def kind(row):
        if row.late < 0.15:
            return "Reliable"
        if row.late >= 0.5:
            return "Chronic, consistent lag" if row.settle_std <= 8 else "Chronic, erratic"
        return "Occasional"

    cust["type"] = cust.apply(kind, axis=1)
    typ = cust.type.value_counts()
    typ_stats = (
        cust.groupby("type")
        .agg(
            customers=("n", "size"),
            late=("late", "mean"),
            days_late=("days_late", "mean"),
            settle_std=("settle_std", "mean"),
        )
        .round(2)
    )

    # month effect (two years pooled)
    by_month = df.groupby(df.InvoiceDate.dt.month)["late"].mean().round(3)

    RES["ibm"] = {
        "settle_hist": hist,
        "timing": timing,
        "disputed": {k: v for k, v in disp.to_dict("index").items()},
        "customer_dispute_late_corr": dispute_corr,
        "typology_counts": {k: int(v) for k, v in typ.items()},
        "typology_stats": {k: v for k, v in typ_stats.to_dict("index").items()},
        "late_by_invoice_month": {int(k): v for k, v in by_month.items()},
        "paper_late": r(df[df.PaperlessBill == "Paper"].late.mean()),
        "electronic_late": r(df[df.PaperlessBill == "Electronic"].late.mean()),
    }


# ============================================================================ UK


def run_uk():
    core = load_uk().sort_values(["cnum", "end"]).copy()

    # terms buckets: do long-terms companies also pay late beyond them?
    tb = pd.cut(core.terms_short, [-1, 30, 60, 1000], labels=["<=30", "31-60", ">60"])
    by_terms = (
        core.groupby(tb, observed=True)
        .agg(
            n=("id", "size"),
            med_avg_days=("avg_days", "median"),
            med_pct_late=("pct_late", "median"),
            med_pct_60p=("pct_60p", "median"),
        )
        .round(1)
    )

    # practices
    prac = {}
    for col in ("scf", "einv", "code_any"):
        g = core.groupby(col)["pct_late"].median()
        prac[col] = {str(int(k)): float(v) for k, v in g.items()}
    # disputes
    dispute_corr = r(core.pct_dispute.corr(core.pct_late))
    disp_split = {
        "no_disputes": r(core[core.pct_dispute == 0].pct_late.median(), 1),
        "some_disputes": r(core[core.pct_dispute > 0].pct_late.median(), 1),
    }

    # transparency effect: lateness by report number (within-company)
    by_rep = (
        core[core.report_no <= 12]
        .groupby("report_no")
        .agg(n=("id", "size"), mean_late=("pct_late", "mean"), med_late=("pct_late", "median"))
        .round(1)
    )
    # paired first-vs-second report change
    firsts = core[core.report_no == 1].set_index("cnum").pct_late
    seconds = core[core.report_no == 2].set_index("cnum").pct_late
    paired = pd.concat([firsts, seconds], axis=1, keys=["r1", "r2"]).dropna()
    first_second = {
        "n": int(len(paired)),
        "mean_r1": r(paired.r1.mean(), 1),
        "mean_r2": r(paired.r2.mean(), 1),
        "share_improved": r((paired.r2 < paired.r1).mean()),
        "share_worsened": r((paired.r2 > paired.r1).mean()),
    }
    # bad-report reaction: companies whose report was >= 50% late: next report
    bad = core[(core.pct_late >= 50)].copy()
    nxt = core.groupby("cnum")["pct_late"].shift(-1)
    core["next_late"] = nxt
    bad_next = core[(core.pct_late >= 50) & core.next_late.notna()]
    reaction = {
        "n": int(len(bad_next)),
        "mean_this": r(bad_next.pct_late.mean(), 1),
        "mean_next": r(bad_next.next_late.mean(), 1),
        "share_improved": r((bad_next.next_late < bad_next.pct_late).mean()),
    }

    # typology of companies with >= 4 reports: level and trend
    def slope(g):
        if len(g) < 4:
            return np.nan
        x = np.arange(len(g))
        return float(np.polyfit(x, g.values, 1)[0])

    comp = core.groupby("cnum").agg(
        n=("id", "size"),
        mean_late=("pct_late", "mean"),
        mean_days=("avg_days", "mean"),
        terms=("terms_short", "median"),
    )
    comp["slope"] = core.groupby("cnum")["pct_late"].apply(slope)
    comp = comp[comp.n >= 4].copy()

    def ctype(row):
        if row.slope <= -2:
            return "Improving"
        if row.slope >= 2:
            return "Worsening"
        if row.mean_late < 10:
            return "Prompt"
        if row.mean_late >= 40:
            return "Chronic late"
        return "Steady middle"

    comp["type"] = comp.apply(ctype, axis=1)
    typ = comp.type.value_counts()
    typ_stats = (
        comp.groupby("type")
        .agg(
            companies=("n", "size"),
            mean_late=("mean_late", "mean"),
            mean_days=("mean_days", "mean"),
            slope=("slope", "mean"),
        )
        .round(1)
    )

    # claimed-perfect reports
    zero_share = r((core.pct_late == 0).mean())

    RES["uk"] = {
        "by_terms": {str(k): v for k, v in by_terms.to_dict("index").items()},
        "practices_median_late": prac,
        "dispute_corr": dispute_corr,
        "dispute_split": disp_split,
        "by_report_no": {int(k): v for k, v in by_rep.to_dict("index").items()},
        "first_second": first_second,
        "bad_report_reaction": reaction,
        "typology_counts": {k: int(v) for k, v in typ.items()},
        "typology_stats": {k: v for k, v in typ_stats.to_dict("index").items()},
        "companies_typed": int(len(comp)),
        "zero_late_report_share": zero_share,
        "bad_reports_n": int(len(bad)),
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
    ok, ibm, uk = RES["ok"], RES["ibm"], RES["uk"]

    # beh1: deadline effect
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.0))
    h = ok["days_hist_1d"]
    axes[0].bar(range(len(h)), [v / 1000 for v in h], width=0.9, color=NAVY)
    for x, c, lab in ((30, GOLD, "30 d: interest clock"), (45, RED, "45 d: statutory deadline")):
        axes[0].axvline(x, color=c, lw=1.2, ls="--")
        axes[0].text(x + 0.8, max(h) / 1000 * (0.85 if x == 30 else 0.65), lab, color=c, fontsize=8)
    axes[0].set_xlim(0, 90)
    axes[0].set_xlabel("days from invoice to payment (1-day bins)")
    axes[0].set_ylabel("invoices (thousands)")
    axes[0].set_title("Oklahoma: no pile-up before the deadline")
    h2 = ibm["settle_hist"]
    axes[1].bar(range(len(h2)), h2, width=0.9, color=NAVY)
    axes[1].axvline(30, color=RED, lw=1.2, ls="--")
    axes[1].text(31, max(h2) * 0.85, "due date (30 d)", color=RED, fontsize=8)
    axes[1].set_xlim(0, 75)
    axes[1].set_xlabel("days from invoice to settlement")
    axes[1].set_ylabel("invoices")
    axes[1].set_title("IBM: settlement relative to the due date")
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "beh1_deadline.png", dpi=200)
    plt.close(fig)

    # beh2: cadence (weekday, day of month) and fiscal calendar
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 2.8))
    axes[0].bar(
        ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        [v / 1000 for v in ok["pay_dow"]],
        color=NAVY,
    )
    axes[0].set_title("Payments by weekday")
    axes[0].set_ylabel("invoices (thousands)")
    dom = ok["pay_dom"]
    axes[1].bar(
        range(1, 32),
        [v / 1000 for v in dom],
        color=[RED if i >= 27 else NAVY for i in range(1, 32)],
    )
    axes[1].set_title("Payments by day of month")
    axes[1].set_xlabel("day of month")
    months = list(ok["by_month"].keys())
    vals = [ok["by_month"][m]["value"] / 1e9 for m in months]
    axes[2].bar(
        range(len(months)), vals, color=[RED if m.endswith("-06") else NAVY for m in months]
    )
    axes[2].set_xticks(range(len(months)))
    axes[2].set_xticklabels([m[2:].replace("-", "/") for m in months], rotation=60, fontsize=7)
    axes[2].set_title("Value paid by month (FY ends June)")
    axes[2].set_ylabel("USD billions")
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "beh2_calendar.png", dpi=200)
    plt.close(fig)

    # beh3: amount and supplier power
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 2.9))
    ad = ok["by_amount_decile"]
    axes[0].plot(
        range(1, 11), [ad[k]["late45"] * 100 for k in sorted(ad)], marker="o", color=NAVY, lw=2
    )
    axes[0].set_xticks(range(1, 11))
    axes[0].set_xlabel("invoice amount decile (1 = smallest)")
    axes[0].set_ylabel("% paid after 45 days")
    a1, a10 = ad[min(ad, key=int)]["late45"], ad[max(ad, key=int)]["late45"]
    axes[0].set_title(
        "Bigger invoices wait longer" if a10 - a1 > 0.02 else "Invoice size makes little difference"
    )
    vd = ok["by_vendor_decile"]
    axes[1].plot(
        range(1, 11), [vd[k]["late45"] * 100 for k in sorted(vd)], marker="o", color=GOLD, lw=2
    )
    axes[1].set_xticks(range(1, 11))
    axes[1].set_xlabel(
        "supplier decile by annual billing (1 = smallest; suppliers with 10+ invoices)"
    )
    axes[1].set_ylabel("% paid after 45 days")
    v1, v10_ = vd[min(vd, key=int)]["late45"], vd[max(vd, key=int)]["late45"]
    axes[1].set_title(
        "Small suppliers wait longer than the largest"
        if v1 - v10_ > 0.02
        else "No penalty for being a small supplier"
    )
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "beh3_amount_power.png", dpi=200)
    plt.close(fig)

    # beh4: UK transparency and terms
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 2.9))
    br = uk["by_report_no"]
    ks = sorted(br)
    axes[0].plot(ks, [br[k]["mean_late"] for k in ks], marker="o", color=NAVY, lw=2, label="mean")
    axes[0].plot(ks, [br[k]["med_late"] for k in ks], marker="s", color=GOLD, lw=2, label="median")
    axes[0].set_xlabel("company's n-th published report")
    axes[0].set_ylabel("% invoices paid late")
    axes[0].set_title("UK: lateness falls the longer a company is observed")
    axes[0].set_ylim(0, 35)
    axes[0].legend(frameon=False, fontsize=8)
    bt = uk["by_terms"]
    labels = list(bt.keys())
    x = np.arange(len(labels))
    axes[1].bar(
        x - 0.2,
        [bt[k]["med_pct_late"] for k in labels],
        width=0.4,
        color=NAVY,
        label="% paid late (median)",
    )
    axes[1].bar(
        x + 0.2,
        [bt[k]["med_avg_days"] for k in labels],
        width=0.4,
        color=GOLD,
        label="avg days to pay (median)",
    )
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([f"terms {k} days" for k in labels])
    axes[1].set_title("UK: long terms do not buy punctuality")
    axes[1].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "beh4_uk.png", dpi=200)
    plt.close(fig)

    # beh5: typologies
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 2.9))
    for ax, key, title, order in (
        (
            axes[0],
            "ibm",
            "IBM: 100 customers by behaviour",
            ["Reliable", "Occasional", "Chronic, consistent lag", "Chronic, erratic"],
        ),
        (
            axes[1],
            "uk",
            f"UK: {uk['companies_typed']:,} companies with 4+ reports",
            ["Prompt", "Steady middle", "Chronic late", "Improving", "Worsening"],
        ),
    ):
        counts = RES[key]["typology_counts"]
        vals = [counts.get(o, 0) for o in order]
        colors = (
            [GREEN, NAVY, RED, GOLD, GREY][: len(order)]
            if key == "uk"
            else [GREEN, NAVY, GOLD, RED]
        )
        bars = ax.barh(order[::-1], vals[::-1], color=colors[::-1])
        for b, v in zip(bars, vals[::-1], strict=True):
            ax.text(
                b.get_width() + max(vals) * 0.01,
                b.get_y() + b.get_height() / 2,
                f"{v:,} ({v / sum(vals):.0%})",
                va="center",
                fontsize=8,
            )
        ax.set_xlim(0, max(vals) * 1.3)
        ax.set_title(title)
        ax.tick_params(axis="y", labelsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "studies" / "beh5_typology.png", dpi=200)
    plt.close(fig)


def main():
    run_ok()
    print("ok done")
    run_ibm()
    print("ibm done")
    run_uk()
    print("uk done")
    make_figures()
    # Stamped so a report cannot be mistaken for a stale copy of itself (record.json, A-6).
    RES["generated"] = str(date.today())
    (OUT / "studies" / "behaviour.json").write_text(json.dumps(RES, indent=2), encoding="utf-8")
    print("saved behaviour.json")
    o = RES["ok"]
    print(
        "OK bunching@45:",
        o["bunching_index_45"],
        " bunching@30:",
        o["bunching_index_30"],
        " drop after 45:",
        o["drop_ratio_after_45"],
        " top2 weekdays:",
        o["pay_dow_top2_share"],
        " last5 days:",
        o["share_last5_days"],
        " june value share:",
        o["june_share_of_value"],
    )
    print("OK variance:", o["variance"], " concentration:", o["concentration"])
    print(
        "OK suppliers:",
        o["small_vs_large_suppliers"],
        " top3 vendors share:",
        o["top3_vendors_share_of_invoices"],
    )
    print(
        "OK interest on median late invoice: $",
        o["statutory_interest_on_median_late_invoice_usd"],
        " (median late amt",
        o["median_late_amount"],
        ", days over 45:",
        o["median_days_over_45"],
        ")",
    )
    print(
        "IBM timing:",
        RES["ibm"]["timing"],
        " typology:",
        RES["ibm"]["typology_counts"],
        " dispute-late corr:",
        RES["ibm"]["customer_dispute_late_corr"],
    )
    u = RES["uk"]
    print("UK terms:", u["by_terms"])
    print(
        "UK practices:",
        u["practices_median_late"],
        " dispute corr:",
        u["dispute_corr"],
        u["dispute_split"],
    )
    print("UK first->second:", u["first_second"], " bad-report reaction:", u["bad_report_reaction"])
    print("UK typology:", u["typology_counts"], " zero-late share:", u["zero_late_report_share"])


if __name__ == "__main__":
    main()
