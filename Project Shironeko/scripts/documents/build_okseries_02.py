# ruff: noqa: E501
"""Build 'OKSeries-02-The-Long-Series.docx'.

Phase A11, step 54. The Oklahoma vendor-payment series taken back from FY2017 to FY2008: which of
the nine older years could be read as the held ones are, by rules fixed before they were read; what
the publisher's files turned out to hold; and the drift study's questions asked again over the
years that pass -- how a model ages when it can be up to eight years old rather than four.

Every figure is read from reports/b2b7/studies/long_series.json (scripts/studies/b2b7_long_series.py),
the five-year figures beside them from drift.json, and the publication's own labels from the
series manifest.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_long_series.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_okseries_02.py"
"""

from __future__ import annotations

import json
import re

from shironeko.docstyle import GREY, NAVY, Doc, when
from shironeko.paths import FIGURES, PROJECT_ROOT, RAW_DATA, REPORTS

OUT = PROJECT_ROOT / "docs" / "studies" / "OKSeries-02-The-Long-Series.docx"
B = REPORTS / "b2b7"
FIG = FIGURES / "b2b7"
MANIFEST = RAW_DATA / "b2b7" / "us_ap_series" / "MANIFEST.json"


def _load(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


L = _load(B / "studies" / "long_series.json")
D = _load(B / "studies" / "drift.json")
M = _load(MANIFEST)

RULE_NAMES = {
    "licence": "Licence",
    "layout": "Layout",
    "complete": "Every month",
    "not_capped": "Not capped",
    "same_population": "Same population",
    "the_year_is_the_year": "Its own year",
}


def item(lead: str, rest: str) -> tuple[str, str]:
    """A list item as Doc renders it: the bold lead carries its own full stop, the rest a capital."""
    rest = rest[0].upper() + rest[1:]
    return (f"{lead}. ", rest if rest.endswith(".") else rest + ".")


def years(xs: list[int]) -> str:
    named = [f"FY{x}" for x in xs]
    return named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]


def mislabelled() -> list[tuple[int, str, str]]:
    """Files whose published name carries another fiscal year than the package they sit in."""
    out = []
    for f in M.get("files", []):
        name = f.get("url", "").rsplit("/", 1)[-1]
        m = re.search(r"fy(20\d\d)", name)
        if m and int(m.group(1)) != int(f["fiscal_year"]):
            out.append((int(f["fiscal_year"]), f["file"], name))
    return out


def build() -> None:
    series = L["series_years"]
    comp = {c["fiscal_year"]: c for c in L["comparability"]}
    per_year = {y["fiscal_year"]: y for y in L["per_year"]}
    ageing, drift, rec = L["ageing"], L["drift"], L["recommendations"]
    decay = L["decay_by_model_age_years"]
    five = D.get("decay_by_model_age_years", {})
    five_abs = L.get("five_year_top_decile_gap_absolute_by_age", {})
    gaps = L.get("gaps", {}).get("years", [])
    older = [fy for fy in comp if fy < 2017]
    joined = [fy for fy in older if comp[fy]["passes"]]
    invoices = sum(per_year[fy]["invoices"] for fy in series)

    doc = Doc(footer_label="OKSeries 02")
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("OKSeries 02", bold=True, size=24, color=NAVY, after=2)
    doc.p("The long series: how a model ages", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", when(L["generated"])),
            (
                "What this is",
                f"The Oklahoma vendor-payment series taken back from FY2017 to FY2008. All {len(older)} older years "
                f"were fetched and read; {len(joined)} pass rules fixed before they were read, so the long series "
                f"is FY{series[0]}-FY{series[-1]}"
                + (f" without FY{', FY'.join(str(g) for g in gaps)}" if gaps else "")
                + f": {len(series)} fiscal years and {invoices:,} invoices. The drift study's questions are "
                "asked again over it, by the drift study's own method.",
            ),
            ("The headline", L["in_one_line"]),
            (
                "What it is not (F-6)",
                "A study of commercial trade credit. The payer is a state government on statutory terms, the "
                "files publish no due date, and lateness is measured from the invoice date. Each of these "
                "qualifies every number below exactly as it qualified OKSeries 01's.",
            ),
            (
                "What did not change",
                "The five-year series and every figure published on it. Its loader is frozen, its span is "
                "FY2017-FY2021 as before, and the long series is loaded by a second loader that a test holds "
                "equal to it, row for row, over the five years they share.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/studies/b2b7_long_series.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. Nine older years, judged before they were read")
    doc.p(
        "The publisher kept the series back to FY2008 under the licence the held years carry, in the "
        "29-column quarterly layout FY2017 to FY2019 use. That makes the older years look comparable; it "
        "does not make them so. Each was therefore judged by six rules fixed on 2 November 2026 before any "
        "of its lines was read, their bounds taken from the five held years and from the reasons FY2022 to "
        "FY2027 were left out of the five-year span:"
    )
    doc.numbered([item(RULE_NAMES.get(k, k), v) for k, v in L["rules"].items()])
    for name, a in L.get("amendments", {}).items():
        doc.callout(
            f"One rule was amended after the years were read. It now reads: {a['now_reads']}. Why: {a['why']} "
            f"What it changed: {a['changes']}. An amendment that can only take a year out cannot flatter "
            "a result, and it is recorded here rather than folded into the rule.",
            label=f"Amended after reading: {RULE_NAMES.get(name, name)}",
        )
    doc.table(
        ["Year", "Verdict", "Invoices", "Late > 45 d", "Why it is out"],
        [
            [
                f"FY{fy}",
                "in" if c["passes"] else "out",
                f"{per_year[fy]['invoices']:,}" if fy in per_year else "--",
                f"{per_year[fy]['late45_rate']:.3f}" if fy in per_year else "--",
                c.get("why_left_out", ""),
            ]
            for fy, c in sorted(comp.items())
        ],
        widths_cm=(1.5, 1.4, 2.0, 1.9, 10.0),
        font_pt=7.5,
    )
    doc.p(
        "A year that is out is still described where it could be read: its invoices and late rate are "
        "shown so that nothing is hidden, and used nowhere below.",
        size=8.5,
        italic=True,
        color=GREY,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. What the publisher's files hold")
    facts = []
    capped = [
        fy for fy, c in comp.items() if c["measured"].get("row_counts_shared_with_another_file")
    ]
    if capped:
        counts = sorted(
            {
                n
                for fy in capped
                for n in comp[fy]["measured"]["row_counts_shared_with_another_file"]
            }
        )
        facts.append(
            (
                "Export caps",
                f"Every file of {years(capped)} holds exactly "
                + " or ".join(f"{n:,}" for n in counts)
                + " rows, and in each quarter the last month stops short: the export was cut at a row "
                "count, not at the end of the quarter.",
            )
        )
    wrong = mislabelled()
    if wrong:

        def whose(fy: int) -> str:
            share = comp.get(fy, {}).get("measured", {}).get("own_year_share")
            if share is None:
                return (
                    f"FY{fy} was refused on another file's header, so this one's dates were not read and "
                    "whose year it holds is not known"
                )
            return (
                f"{share:.0%} of FY{fy}'s dated lines fall in its own twelve months, so the content is "
                "the package's and only the name is wrong"
            )

        facts.append(
            (
                "Files under another year's name",
                "; ".join(
                    f"the FY{fy} package's file {int(f[-6:-4])} is published as {name}: {whose(fy)}"
                    for fy, f, name in wrong
                )
                + ". A reader who trusted the names would load a year twice, or not at all.",
            )
        )
    refused = [
        (fy, f, d)
        for fy, c in comp.items()
        for f, d in c.get("header_differences", {}).items()
        if d
    ]
    if refused:
        facts.append(
            (
                "A damaged header",
                "; ".join(
                    f"FY{fy}'s {f} names column {d['column']} '{d['found']}' where every held file of its "
                    f"layout has '{d['expected']}'"
                    for fy, f, d in refused
                )
                + ". The rows under it may well be what the name should say, and a loader that trusted a "
                "list of names would have read them. This one reads headers column for column, refused the "
                "file, and the year is out rather than repaired after reading.",
            )
        )
    other = [fy for fy, c in comp.items() if "same_population" in c["failed"]]
    if other:
        facts.append(
            (
                "A voucher style the held years barely use",
                "; ".join(
                    f"FY{fy}: "
                    + comp[fy]
                    .get("why_left_out_by_rule", {})
                    .get("same_population", comp[fy]["why_left_out"])
                    for fy in other
                )
                + ". The cleaning keeps regular vouchers only, as the five-year study's does, so those lines "
                "would be dropped -- which leaves a year whose population is defined by what was removed from it.",
            )
        )
    gappy = [fy for fy, c in comp.items() if "complete" in c["failed"]]
    if gappy:
        facts.append(
            (
                "Missing and crowded months",
                "; ".join(
                    f"FY{fy}: "
                    + comp[fy]
                    .get("why_left_out_by_rule", {})
                    .get("complete", comp[fy]["why_left_out"])
                    for fy in gappy
                ),
            )
        )
    words = {
        1: "one thing",
        2: "two things",
        3: "three things",
        4: "four things",
        5: "five things",
        6: "six things",
    }
    doc.p(
        f"Reading the older years found {words.get(len(facts), f'{len(facts)} things')} about the publication "
        "itself, each of which anyone using this series should know before they use it:"
    )
    doc.numbered([item(lead, rest) for lead, rest in facts])

    # ---------------------------------------------------------------- 3
    doc.h1("3. The base rate over the long series")
    doc.table(
        [
            "Year",
            "Invoices",
            "Payees",
            "Agencies",
            "Withheld",
            "Late > 45 d",
            "Late > 30 d",
            "Median days",
        ],
        [
            [
                f"FY{fy}",
                f"{per_year[fy]['invoices']:,}",
                f"{per_year[fy]['payees']:,}",
                f"{per_year[fy]['agencies']:,}",
                f"{per_year[fy]['withheld_payee_share']:.1%}",
                f"{per_year[fy]['late45_rate']:.3f}",
                f"{per_year[fy]['late30_rate']:.3f}",
                f"{per_year[fy]['days_median']:.0f}",
            ]
            for fy in series
        ],
        widths_cm=(1.6, 2.2, 2.0, 1.9, 1.9, 2.1, 2.1, 2.1),
        font_pt=8,
    )
    doc.p()
    f5 = drift["five_year"]
    doc.p(
        f"Over the {len(drift['transitions'])} year-on-year moves the series holds, the late rate moves "
        f"{drift['mean_abs_yoy_pts']:.2f} points a year on average and {drift['max_abs_yoy_pts']:.2f} at most, "
        f"across a range of {drift['late45_range_pts']:.2f} points; the five-year series measured "
        f"{f5['mean_abs_yoy_pts']:.2f}, {f5['max_abs_yoy_pts']:.2f} and {f5['late45_range_pts']:.2f}. "
        + ("It is not monotone." if not drift["monotone"] else "It moves one way throughout.")
    )
    sp, lb = L.get("splice", {}), L.get("layout_boundary", {})
    if sp.get("change_pts") is not None:
        doc.p(
            f"Where the years acquired meet the years held ({sp['between'].replace('->', ' to ')}), the late rate "
            f"moves {sp['change_pts']:.2f} points, against a mean of {sp['mean_other_pts']:.2f} and a largest of "
            f"{sp['largest_other_pts']:.2f} over the series' other moves of the same span"
            + (
                ": the splice adds no step of its own."
                if not sp["is_the_largest"]
                else ": the largest such move, so the splice cannot be separated from a change in the data."
            )
        )
    if lb.get("change_pts") is not None:
        doc.callout(
            f"OKSeries 01 reported the FY2020 move -- {lb['change_pts']:.2f} points, where the state changed how it "
            "publishes the file -- as both behaviour and publication, because it was larger than every other move "
            f"the five years held. Over the long series it ranks {lb['rank_among_moves']} of {lb['moves']} "
            + (
                "and is still the largest, so that reading stands: it cannot be told apart from the layout change."
                if lb["is_the_largest"]
                else "and is no longer the largest, so a move of that size is within what the series does in ordinary years."
            ),
            label="The layout boundary, read against more moves",
        )
    doc.figure(
        FIG / "studies" / "long1_base_rate_ageing.png",
        "The base rate by year (hollow: read, and left out by the rules), and ranking and calibration by a "
        "model's age over the long series beside the five-year series. Generated by b2b7_long_series.py.",
        skip_missing=True,
    )

    # ---------------------------------------------------------------- 4
    doc.h1("4. How a model ages")
    doc.p(
        "One model per year, fitted on half of that year's invoices and scored on the other half of every "
        "year -- its own included -- with the drift study's features, parameters, cap of rows per year and "
        "seed. History is expanding from the first year of the series, so the held years' features here know "
        "the older years, and their in-year figures need not equal OKSeries 01's."
    )
    ys = [str(fy) for fy in series]
    doc.table(
        ["Trained on", *[f"FY{y[2:]}" for y in ys]],
        [[f"FY{row['trained_on']}", *[f"{row[y]:.3f}" for y in ys]] for row in L["auc_matrix"]],
        widths_cm=(2.2, *(1.8 for _ in ys)),
        font_pt=7.5,
    )
    first_year = ys[0]
    into_first = [
        row[first_year] for row in L["auc_matrix"] if str(row["trained_on"]) != first_year
    ]
    elsewhere = [row[y] for row in L["auc_matrix"] for y in ys[1:] if y != str(row["trained_on"])]
    if into_first and elsewhere:
        doc.p(
            f"Read the first column with care. FY{first_year} is the series' first year, so its invoices' history "
            "covers months where every later year's covers years, and a model fitted on long histories "
            f"extrapolates when it meets short ones: models trained on later years score FY{first_year} at "
            f"{sum(into_first) / len(into_first):.3f} on average, against {sum(elsewhere) / len(elsewhere):.3f} "
            "for every other year they did not learn from. A model is never deployed backwards in time, and the "
            "ageing below counts forward pairs only.",
            size=9.5,
            italic=True,
            color=GREY,
        )
    doc.p()
    doc.table(
        [
            "Model age",
            "Pairs",
            "Mean AUC",
            "Five-year AUC",
            "Top-decile gap",
            "Five-year gap",
            "Size of miss",
            "Five-year size",
        ],
        [
            [
                "same year" if a == "0" else f"{a} year{'s' if a != '1' else ''}",
                str(decay["auc"][a]["n"]),
                f"{decay['auc'][a]['mean_auc']:.3f}",
                f"{five['auc'][a]['mean_auc']:.3f}" if a in five.get("auc", {}) else "--",
                f"{decay['top_decile_gap'][a]['mean_gap']:+.3f}",
                f"{five['top_decile_gap'][a]['mean_gap']:+.3f}"
                if a in five.get("top_decile_gap", {})
                else "--",
                f"{decay['top_decile_gap_absolute'][a]['mean_abs_gap']:.3f}",
                f"{five_abs[a]:.3f}" if a in five_abs else "--",
            ]
            for a in sorted(decay["auc"], key=int)
        ],
        widths_cm=(2.0, 1.2, 1.7, 2.0, 2.2, 2.2, 2.2, 2.3),
        font_pt=8,
    )
    doc.p()
    slope = ageing.get("auc_change_per_further_year_after_the_first")
    first = (ageing["auc_in_year"] - ageing["auc_one_year_later"]) * 100
    doc.p(
        f"A model loses {first:.1f} AUC points in its first year -- {ageing['auc_in_year']:.3f} in its own year, "
        f"{ageing['auc_one_year_later']:.3f} a year on -- and the five-year series measured "
        f"{(ageing['five_year_auc_in_year'] - ageing['five_year_auc_one_year_later']) * 100:.1f}. After the first "
        "year, "
        + (
            f"it loses {abs(slope) * 100:.2f} points a further year on a straight line through every later age, "
            f"to {ageing['auc_oldest']:.3f} at {ageing['oldest_model_years']} years."
            if slope is not None and slope < -0.001
            else f"it holds: the line through every later age moves {slope * 100:+.2f} points a year, and a model "
            f"{ageing['oldest_model_years']} years old scores {ageing['auc_oldest']:.3f}."
            if slope is not None
            else "the series is too short to say."
        )
        + f" The five-year series could see a model {ageing['five_year_oldest_model_years']} years old; this one "
        f"sees {ageing['oldest_model_years']}."
    )
    doc.p(
        f"Calibration moves the same way: the top tenth of the list over-states its late rate by "
        f"{ageing['gap_in_year']:+.3f} in its own year, {ageing['gap_one_year_later']:+.3f} a year on and "
        f"{ageing['gap_oldest']:+.3f} at {ageing['oldest_model_years']} years -- the five-year series measured "
        f"{ageing['five_year_gap_in_year']:+.3f} and {ageing['five_year_gap_one_year_later']:+.3f} for the first two."
    )
    if ageing.get("abs_gap_one_year_later") is not None:
        doc.p(
            "Those are averages of signed gaps, the drift study's own reading, so a year that over-states and "
            "a year that under-states cancel -- and the sign of a year's miss follows the way the base rate "
            "moved, up in one pair and down in the next. Read by its size, whichever way it points, the top "
            f"tenth misses by {ageing['abs_gap_in_year']:.3f} in its own year, {ageing['abs_gap_one_year_later']:.3f} "
            f"a year on and {ageing['abs_gap_oldest']:.3f} at {ageing['oldest_model_years']} years; over the "
            f"five-year series, {ageing['five_year_abs_gap_in_year']:.3f} and "
            f"{ageing['five_year_abs_gap_one_year_later']:.3f}. That is why the runbook refreshes the "
            "calibration on a matured cohort rather than waiting for the base rate to settle: the miss is "
            "there every year, and only its direction changes."
        )

    # ---------------------------------------------------------------- 5
    wd = L["what_decays"]
    doc.h1("5. What decays")
    doc.p(
        "The same four feature sets the drift study compared, each fitted on one year and scored on its own "
        f"year and the next, over every consecutive pair the series holds -- {wd['by_feature_set']['everything']['pairs']} "
        "of them, where the five-year series had four."
    )
    labels = {
        "exogenous_only": "Amount, lines, month, weekday",
        "exogenous_plus_agency": "... and the agency's history",
        "exogenous_plus_payee": "... and the payee's history",
        "everything": "Everything",
    }
    five_wd = D.get("what_decays", {}).get("by_feature_set", {})
    doc.table(
        ["Features", "In-year AUC", "A year on", "Lost", "Five-year lost"],
        [
            [
                labels[k],
                f"{v['in_year_auc']:.3f}",
                f"{v['one_year_later_auc']:.3f}",
                f"{v['auc_lost']:.3f}",
                f"{five_wd[k]['auc_lost']:.3f}" if k in five_wd else "--",
            ]
            for k, v in wd["by_feature_set"].items()
        ],
        widths_cm=(5.6, 2.6, 2.6, 2.4, 3.0),
        font_pt=8.5,
    )
    doc.p()
    doc.p(
        f"The agency's history loses {wd['agency_history_lost']:.3f} a year on and the payee's {wd['payee_history_lost']:.3f}; "
        f"the five-year series measured {wd['five_year_agency_history_lost']:.3f} and {wd['five_year_payee_history_lost']:.3f}. "
        + (
            "The reading OKSeries 01 gave holds over the longer series: payee history transfers across years and "
            "agency history does not, so a cross-year model is a payer model."
            if wd["the_five_year_reading_holds"]
            else "The reading OKSeries 01 gave does not hold as strongly over the longer series: the agency's history "
            "loses less than twice what the payee's does."
        )
    )

    # ---------------------------------------------------------------- 6
    doc.h1("6. Payers new to the series")
    ts = L.get("turnover_summary", {})
    doc.table(
        [
            "Year",
            "Payees",
            "New payees",
            "Invoices from new payees",
            "Late, new",
            "Late, returning",
        ],
        [
            [
                f"FY{t['fiscal_year']}",
                f"{t['payees']:,}",
                f"{t['new_payees']:,}",
                f"{t['invoice_share_from_new_payees']:.1%}",
                f"{t['late45_rate_new_payees']:.3f}"
                if t["late45_rate_new_payees"] is not None
                else "--",
                f"{t['late45_rate_returning']:.3f}"
                if t["late45_rate_returning"] is not None
                else "--",
            ]
            for t in L["payer_turnover"]
        ],
        widths_cm=(1.8, 2.2, 2.4, 3.8, 2.4, 2.8),
        font_pt=8.5,
    )
    doc.p()
    if ts.get("mean_invoice_share_from_new_payees") is not None:
        doc.p(
            f"{ts['why'][0].upper()}{ts['why'][1:]}. From the series' fourth year on, payees never seen before send "
            f"{ts['mean_invoice_share_from_new_payees']:.1%} of a year's invoices on average "
            f"({ts['range'][0]:.1%} to {ts['range'][1]:.1%}): the share of a book a model meets with no history of "
            "its own, in a public ledger where payees come and go every year."
            + (
                f" A year left out (FY{', FY'.join(str(g) for g in gaps)}) contributes no history, so a payee seen "
                "only in it counts as new the year after."
                if gaps
                else ""
            )
        )

    # ---------------------------------------------------------------- 7
    doc.h1("7. The five-year recommendations, tested")
    doc.p(
        "Gate G1's study set three things from the five years: an alert threshold for the base rate, a "
        "retraining interval, and which of ranking and calibration binds. The same rules, applied to the "
        "long series:"
    )
    doc.table(
        ["Recommendation", "Five-year series", "Long series"],
        [
            [
                "Alert when the base rate moves by more than",
                f"{rec['five_year_base_rate_alert_relative']:.1%} relative",
                f"{rec['base_rate_alert_relative']:.1%} relative",
            ],
            [
                "Retrain every",
                f"{rec['five_year_retrain_interval_years']} year",
                f"{rec['retrain_interval_years']} year{'s' if rec['retrain_interval_years'] != 1 else ''}",
            ],
            [
                "Calibration binds before ranking (signed gaps, the drift study's reading)",
                "yes" if rec["five_year_calibration_is_the_binding_constraint"] else "no",
                "yes" if rec["calibration_is_the_binding_constraint"] else "no",
            ],
            [
                "... read on the size of the miss",
                "yes" if rec.get("five_year_calibration_binds_by_the_size_of_the_miss") else "no",
                "yes" if rec.get("calibration_binds_by_the_size_of_the_miss") else "no",
            ],
        ],
        widths_cm=(7.0, 4.8, 4.8),
        font_pt=9,
    )
    doc.p()
    doc.p(
        "The recommendations hold over the long series."
        if rec["the_five_year_recommendations_hold"]
        else "By the drift study's own rules one reading moves -- calibration's signed gap a year on. Read by the "
        "size of its miss, calibration binds before ranking as it did over five years, and every recommendation "
        "holds: the runbook stands as written."
        if rec.get("hold_when_calibration_is_read_by_the_size_of_the_miss")
        else "Not every recommendation holds over the long series; the table says which moved, and the runbook's "
        "thresholds are the five-year ones until a change to them is made deliberately.",
        bold=True,
    )
    doc.p(rec["base_rate_alert_basis"].capitalize() + ".", size=9, color=GREY)

    # ---------------------------------------------------------------- 8
    doc.h1("8. What it is not")
    doc.bullets(
        [
            "Commercial trade credit (F-6): a state government paying its suppliers, on statutory terms, with "
            "lateness measured from the invoice date because no due date is published.",
            f"Fourteen years. The publisher holds fourteen; {len(series)} pass the rules, and "
            + (
                f"FY{', FY'.join(str(g) for g in gaps)} is missing from the middle of them."
                if gaps
                else "they are consecutive."
            ),
            "A change to the five-year study. Every figure in OKSeries 01 stands; where this document reads a "
            "five-year figure again over more years, it says so beside the number.",
            "Evidence that chasing works (S-7). Nothing in a record of payments says what anyone did to bring them about.",
        ]
    )
    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
