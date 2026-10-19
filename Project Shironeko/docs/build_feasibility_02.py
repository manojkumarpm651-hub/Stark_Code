# ruff: noqa: E501
"""Build 'Feasibility-02-Three-Municipal-Ledgers.docx'.

Feasibility 01 found one real invoice-level ledger. This is the study of three more, found on 19
October 2026 by spot-checking the portals the data audit had written off, and of the columns in
Oklahoma's own files the project never read. Every figure comes from reports/b2b7/feasibility2.json
and, for step 15, reports/b2b7/transfer.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/fs2_acquire.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_feasibility2.py"
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_feasibility_02.py"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import GREY, NAVY, Doc  # noqa: E402
from shironeko.paths import PROJECT_ROOT, REPORTS  # noqa: E402

OUT = PROJECT_ROOT / "docs" / "Feasibility-02-Three-Municipal-Ledgers.docx"
F = json.loads((REPORTS / "b2b7" / "feasibility2.json").read_text(encoding="utf-8"))
_t = REPORTS / "b2b7" / "transfer.json"
T = json.loads(_t.read_text(encoding="utf-8")) if _t.exists() else {}
S = F.get("sources", {})
CH = F.get("what_changes", {})
TERMS = F.get("los_angeles_terms") or {}
OKX = F.get("oklahoma_unused_columns", {})
OKP = CH.get("premise_on_invoice_ledgers", {}).get("oklahoma_by_the_same_rule", {})

LABEL = {
    "los_angeles": "Los Angeles",
    "los_angeles_agreed_terms": "Los Angeles, agreed terms",
    "fulton_county": "Fulton County",
    "baton_rouge": "Baton Rouge",
}


def _ok_in_year() -> float:
    """Oklahoma's in-year AUC, read from the drift study rather than typed beside it."""
    d = json.loads((REPORTS / "b2b7" / "drift.json").read_text(encoding="utf-8"))
    return d["decay_by_model_age_years"]["auc"]["0"]["mean_auc"]


def _f(x, fmt="{:.3f}", none="—"):
    return none if x is None else fmt.format(x)


def build() -> None:
    doc = Doc(footer_label="Feasibility 02")
    verdicts = {LABEL.get(k, k): v["verdict"] for k, v in S.items()}
    second = CH.get("step_15_last_clause", {}).get("second_real_ledgers", [])

    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Feasibility 02", bold=True, size=24, color=NAVY, after=2)
    doc.p("Three municipal ledgers, and the columns we never read", size=13, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", "19 October 2026"),
            (
                "What this is",
                "Every model result in the project rests on one real invoice ledger, Oklahoma's, which "
                "has no due dates. On 19 October a spot-check of the portals the data audit had written "
                "off found three more that publish both an invoice date and a payment date. This asks "
                "what they are worth, with the decision rules fixed before their data was read.",
            ),
            ("Verdicts", "; ".join(f"{k}: {v}" for k, v in verdicts.items())),
            (
                "What it changes",
                f"{len(second)} of them qualify as a second real invoice-level ledger, which is what step "
                "15's last clause was waiting on a partner for. None is a commercial payer, so F-6 stays open; "
                "none records contact with the payer, so S-7 does too.",
            ),
            (
                "Reproduce",
                'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/b2b7_feasibility2.py"',
            ),
        ]
    )
    doc.page_break()

    # ---------------------------------------------------------------- 1
    doc.h1("1. How they were found, and what was fetched")
    doc.p(
        "The data audit had listed six government 'checkbook' portals as unverified and low-prospect, "
        "because a payment date alone cannot measure lateness and none had been confirmed to publish an "
        "invoice date. The two spot-checked confirmed it: Delaware's state checkbook publishes a check date "
        "only and Vermont's vendor payments a quarter-ending date only. The same search of the publishers' "
        "own metadata turned up three that publish both."
    )
    acq = F.get("acquired", {})
    doc.table(
        ["Source", "Licence", "Invoices fetched", "Size", "Fields relied on"],
        [
            [
                v.get("name", k).split(" -- ")[0],
                v.get("licence", ""),
                f"{v.get('rows', 0):,}",
                f"{(v.get('bytes') or 0) / 1e6:.1f} MB",
                "; ".join(f"{a}: {b}" for a, b in (v.get("fields") or {}).items()),
            ]
            for k, v in acq.items()
        ],
        widths_cm=(3.0, 2.0, 2.2, 1.6, 7.8),
        font_pt=7.5,
    )
    doc.p()
    doc.p(
        "Each was grouped to one row per invoice on the publisher's server, so invoices rather than line "
        "items crossed the network, and bounded to windows that are mature -- old enough that late payers "
        "have paid -- and clear of the start of each file, where a payment record holds old invoices only "
        "because they were paid late. The extracts are a feasibility sample, not the full archives. They "
        "sit in the ignored raw-data folder with a checksum each; only the manifest is tracked.",
        size=9.5,
    )

    # ---------------------------------------------------------------- 2
    doc.h1("2. The rules, fixed before the data was read")
    doc.bullets(
        [
            (f"{k.split('_')[0]} -- ", v)
            for k, v in F.get("decision_rules", {}).items()
            if k != "written"
        ]
    )

    # ---------------------------------------------------------------- 3
    doc.h1("3. The ledgers side by side")
    rows = []
    for k, v in S.items():
        m, pe = v.get("model", {}), v.get("persistence", {})
        rows.append(
            [
                LABEL.get(k, k),
                f"{v['labelled']:,}",
                f"{v['payers']:,}",
                _f(v.get("late_rate")),
                _f(v.get("median_days_to_pay"), "{:.0f}"),
                _f(pe.get("correlation")),
                _f(m.get("auc")),
                v["verdict"],
            ]
        )
    if OKP.get("ran"):
        rows.append(
            [
                "Oklahoma (reference)",
                "—",
                "—",
                "—",
                "—",
                _f(OKP.get("correlation")),
                f"{_ok_in_year():.3f} in-year",
                "the existing ledger",
            ]
        )
    doc.table(
        [
            "Ledger",
            "Labelled",
            "Payers",
            "Late rate",
            "Days to pay",
            "Persistence",
            "AUC",
            "Verdict",
        ],
        rows,
        widths_cm=(3.2, 1.8, 1.4, 1.4, 1.5, 1.7, 1.6, 4.0),
        font_pt=7.5,
    )
    doc.p()
    doc.p(
        "Persistence is the correlation of a payer's late rate between consecutive invoice years, among "
        "payers with at least ten labelled invoices in each -- the invoice-level form of the test the UK and "
        "Australian registers passed at company level. Late rate and AUC use the 30-day convention every "
        "Oklahoma result uses, except the agreed-terms row, which measures lateness against the due date.",
        size=9,
        italic=True,
        color=GREY,
    )

    for k, v in S.items():
        doc.h2(f"3.{list(S).index(k) + 1} {LABEL.get(k, k)}")
        pe, m, sel = v.get("persistence", {}), v.get("model", {}), v.get("payment_selection", {})
        bits = [
            f"{v['invoices_after_cleaning']:,} invoices after cleaning, {v['labelled']:,} with an observable outcome, "
            f"{v['payers']:,} payers, invoice dates {v['invoice_dates'][0]} to {v['invoice_dates'][1]}.",
            f"Payment selection: {sel.get('verdict', '')}"
            + (f" ({sel.get('head_rows', 0):,} invoices removed)." if sel.get("dropped") else "."),
        ]
        if pe.get("ran"):
            q = pe.get("next_period_late_rate_by_quartile", {})
            bits.append(
                f"Persistence over {pe['periods']}: {pe['correlation']:.3f} across {pe['payers']:,} payers; the worst "
                f"quartile's next-year late rate is {_f(q.get('worst'))} against {_f(q.get('best'))} for the best."
            )
        if m:
            at = m.get("at_20pct", {})
            bits.append(
                f"The work list scores AUC {m['auc']:.3f} and at a fifth of the list finds "
                f"{at['model_probability']['late_invoices_found_at_20pct']:.1%} of late invoices against "
                f"{at['amount_largest_first']['late_invoices_found_at_20pct']:.1%} for sorting by size."
            )
        if v.get("payer_key_note"):
            n = v["payer_key_note"]
            bits.append(
                f"Its payer key is a vendor name: {n['names_with_more_than_one_zip']:,} of {n['names']:,} names appear "
                f"at more than one zip code, covering {n['share_of_invoices_under_a_multi_zip_name']:.1%} of invoices."
            )
        doc.p(" ".join(bits))
        doc.p(f"Verdict: {v['verdict']}.", bold=True, size=9.5)

    # ---------------------------------------------------------------- 4
    if TERMS:
        doc.h1("4. What Los Angeles's due dates actually are")
        doc.p(
            "The field is called invoice due date in every row, and it means three different things depending "
            "on which of the city's systems wrote it. Taking the column name at its word would have reported "
            "millions of invoices with agreed terms; most of one system's are a default."
        )
        doc.table(
            ["System", "Invoices", "Due date present", "Within 2 days of invoice", "Treated as"],
            [
                [
                    s,
                    f"{b['invoices']:,}",
                    _f(b["due_date_present"], "{:.0%}"),
                    _f(b["share_within_two_days_of_invoice"], "{:.0%}"),
                    b["treated_as"],
                ]
                for s, b in TERMS.get("by_system", {}).items()
            ],
            widths_cm=(3.0, 2.2, 2.8, 3.6, 4.6),
            font_pt=8.5,
        )
        doc.p()
        doc.p(
            f"Where the terms are real -- {TERMS['invoices_with_agreed_terms']:,} invoices, "
            f"{TERMS['share_of_all_invoices']:.0%} of the extract -- lateness against the agreed due date is "
            f"{TERMS['late_against_agreed_terms']:.1%}, and on the 30-day assumption it is "
            f"{TERMS['late_on_the_30_day_assumption']:.1%}. The two labels agree on {TERMS['labels_agree']:.1%} of invoices."
        )
        bt = TERMS.get("late_rate_by_terms", {})
        if bt:
            doc.table(
                ["Agreed terms (days)", "Invoices", "Paid after the due date"],
                [[k, f"{v['invoices']:,}", _f(v["late"], "{:.1%}")] for k, v in bt.items()],
                widths_cm=(5.0, 4.0, 7.2),
                font_pt=8.5,
            )
            doc.p()
        doc.callout(
            "This is the first measurement in the project of lateness against terms someone agreed, rather than "
            "against the 30 days every Oklahoma figure assumes. It turns the size of that assumption's error from "
            "something stated as a caveat into a number.",
            label="Why it matters",
        )

    # ---------------------------------------------------------------- 5
    if OKX.get("ran"):
        doc.h1("5. The columns in our own files we never read")
        po, st, sp, od = (
            OKX["purchase_order"],
            OKX["vendor_in_state"],
            OKX["spend_category"],
            OKX["other_dates"],
        )
        doc.table(
            ["Field", "What it shows", "Late > 45 days"],
            [
                [
                    "Purchase order",
                    f"on {po['share_with_a_po']:.0%} of invoices",
                    f"{po['late45_with_po']:.1%} with, {po['late45_without_po']:.1%} without",
                ],
                [
                    "Vendor in Oklahoma",
                    f"{st['share_in_state']:.0%} of invoices",
                    f"{st['late45_in_state']:.1%} in state, {st['late45_out_of_state']:.1%} out",
                ],
                [
                    "Spend category",
                    f"{sp['categories_with_2000_plus_invoices']} categories with 2,000+ invoices",
                    f"a spread of {sp['spread_points']} points between the extremes",
                ],
                [
                    "Related voucher",
                    f"on {OKX['related_voucher_share']:.1%} of invoices",
                    "adjustments; not yet tested",
                ],
            ],
            widths_cm=(3.4, 6.4, 6.8),
            font_pt=8.5,
        )
        doc.p()
        doc.p(po["reading"] + ". " + od["reading"] + ".", size=9.5)

    # ---------------------------------------------------------------- 6
    doc.h1("6. Step 15, on a second real ledger")
    e = (T.get("designs") or {}).get("E", [])
    if e:
        doc.p(
            "Step 15's last clause asked for the published-versus-subset comparison on a second real invoice-level "
            "ledger, and had been waiting on a partner for one. Design E of the re-test runs it on these ledgers, "
            "with the rule for it fixed before its data was analysed."
        )
        doc.table(
            ["Ledger", "Cohorts", "Published", "Subset", "Gap"],
            [
                [
                    x["ledger"],
                    x["cohorts"],
                    _f(x["results"]["published"]["auc"]),
                    _f(x["results"]["transferable"]["auc"]),
                    _f(x["gap"], "{:+.3f}"),
                ]
                for x in e
            ],
            widths_cm=(5.0, 2.6, 2.6, 2.6, 2.4),
            font_pt=8.5,
        )
        doc.p()
        r6 = (T.get("verdict") or {}).get("rules", {}).get("R6_second_real_ledger")
        if r6:
            doc.p(f"R6: {r6}.", bold=True, size=9.5)
    else:
        doc.p("Design E has not been run. See b2b7_transfer.py --retest.", italic=True, color=GREY)

    # ---------------------------------------------------------------- 7
    doc.h1("7. What it changes, and what it does not")
    doc.bullets(
        [
            (
                "Step 15 -- ",
                "its last clause can close without a partner: "
                + (", ".join(second) or "none qualified")
                + ".",
            ),
            (
                "The premise -- ",
                "payer persistence, shown at company level in two registers, now has invoice-level evidence on "
                + ", ".join(
                    CH.get("premise_on_invoice_ledgers", {}).get("ledgers_where_it_holds", [])
                    or ["no new ledger"]
                )
                + ".",
            ),
            ("Agreed terms -- ", CH.get("agreed_terms", {}).get("reading", "not available")),
            ("Purchase orders -- ", CH.get("purchase_order_present", {}).get("reading", "")),
            ("F-6 -- ", CH.get("f6_commercial_b2b", "")),
            ("S-7 -- ", CH.get("s7_whether_chasing_works", "")),
        ]
    )
    doc.p()
    doc.h2("7.1 Corrections to the data audit")
    doc.bullets(CH.get("data_audit_corrections", []))

    doc.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
