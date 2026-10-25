# ruff: noqa: E501
"""Loaders for the B2B-7 datasets. Each returns a cleaned, schema-validated frame.

The cleaning rules are the ones used in Feasibility 01 and Behaviour 01, moved here so the
scripts and the tests share one definition. Every loader records how many rows it dropped
and why, in the frame's ``.attrs["cleaning"]`` dict.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from shironeko.data.schemas import AU_SCHEMA, IBM_SCHEMA, OK_SCHEMA, UK_SCHEMA
from shironeko.paths import INTERIM_DATA, PARQUET_COMPRESSION, RAW_DATA

RAW = RAW_DATA / "b2b7"


def load_ibm(validate: bool = True) -> pd.DataFrame:
    p = RAW / "ibm_ar" / "WA_Fn-UseC_-Accounts-Receivable.csv"
    df = pd.read_csv(p, dtype={"invoiceNumber": str, "customerID": str})
    for c in ["PaperlessDate", "InvoiceDate", "DueDate", "SettledDate"]:
        df[c] = pd.to_datetime(df[c], format="%m/%d/%Y")
    df["late"] = (df.DaysLate > 0).astype(int)
    df = df.sort_values("InvoiceDate").reset_index(drop=True)
    df.attrs["cleaning"] = {"raw_rows": int(len(df)), "dropped": 0}
    return IBM_SCHEMA.validate(df) if validate else df


UK_RENAME = {
    "Report Id": "id",
    "Start date": "start",
    "End date": "end",
    "Filing date": "filed",
    "Company": "company",
    "Company number": "cnum",
    "Average time to pay": "avg_days",
    "% Invoices paid within 30 days": "pct_30",
    "% Invoices paid between 31 and 60 days": "pct_31_60",
    "% Invoices paid later than 60 days": "pct_60p",
    "% Invoices not paid within agreed terms": "pct_late",
    "% Invoices not paid due to dispute": "pct_dispute",
    "Shortest (or only) standard payment period": "terms_short",
    "Longest standard payment period": "terms_long",
    "Maximum contractual payment period": "terms_max",
    "E-Invoicing offered": "einv",
    "Supply-chain financing offered": "scf",
    "Participates in payment codes": "code",
    "Qualifying construction contracts in reporting period": "construction",
}


UK_CACHE_COLUMNS = (
    "cnum",
    "end",
    "avg_days",
    "pct_late",
    "code_any",
    "einv",
    "scf",
    "report_no",
    "prev_late",
)


def load_uk(validate: bool = True, use_cache: bool = True) -> pd.DataFrame:
    """Cleaned UK payment-practices reports. Cached as data/interim/uk_ppr_core.parquet."""
    cache = INTERIM_DATA / "uk_ppr_core.parquet"
    if use_cache and cache.exists():
        df = pd.read_parquet(cache)
        if set(UK_CACHE_COLUMNS).issubset(df.columns):
            return UK_SCHEMA.validate(df) if validate else df
        # stale cache from an earlier version of the pipeline: rebuild
    p = RAW / "uk_ppr" / "uk-payment-practices-reports.csv"
    df = pd.read_csv(p, usecols=list(UK_RENAME), low_memory=False).rename(columns=UK_RENAME)
    raw_rows = len(df)
    for c in ["start", "end", "filed"]:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    for c in [
        "avg_days",
        "pct_30",
        "pct_31_60",
        "pct_60p",
        "pct_late",
        "pct_dispute",
        "terms_short",
        "terms_long",
        "terms_max",
    ]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["code_any"] = (
        df.code.astype(str)
        .str.strip()
        .replace({"nan": "", "No": "", "False": "", "None": ""})
        .ne("")
        .astype(int)
    )
    for c in ["einv", "scf", "construction"]:
        df[c] = df[c].astype(str).str.lower().eq("true").astype(int)
    missing = df.avg_days.isna() | df.pct_late.isna()
    out_of_range = ~(df.avg_days.between(0, 365) & df.pct_late.between(0, 100))
    bad_date = ~df.end.between("2017-01-01", "2026-12-31")
    keep = ~(missing | out_of_range | bad_date)
    core = df[keep].copy().sort_values(["cnum", "end"])
    core["prev_late"] = core.groupby("cnum")["pct_late"].shift()
    core["prev_days"] = core.groupby("cnum")["avg_days"].shift()
    core["prev2_late"] = core.groupby("cnum")["pct_late"].shift(2)
    core["n_prev"] = core.groupby("cnum").cumcount()
    core["report_no"] = core.n_prev + 1
    core.attrs["cleaning"] = {
        "raw_rows": int(raw_rows),
        "dropped_missing": int(missing.sum()),
        "dropped_out_of_range": int((out_of_range & ~missing).sum()),
        "dropped_bad_date": int((bad_date & ~missing & ~out_of_range).sum()),
        "kept": int(len(core)),
    }
    INTERIM_DATA.mkdir(parents=True, exist_ok=True)
    core.to_parquet(cache, index=False, compression=PARQUET_COMPRESSION)
    return UK_SCHEMA.validate(core) if validate else core


OK_RENAME = {
    "TO_CHAR(A.INVOICE_DT,'DD-MON-YYYY')": "inv_dt",
    "TO_CHAR(A.PYMNT_DT,'DD-MON-YYYY')": "pay_dt",
    "TO_CHAR(A.CANCEL_DT,'DD-MON-YYYY')": "cancel_dt",
    "OCP_AGNCY_NAME": "agency",
    "NAME1": "vendor",
    "PYMNT_AMT": "amt",
    "VOUCHER_ID": "voucher",
    "VOUCHER_STYLE": "style",
    "TRANSACTION_TYPE": "ttype",
    "ACCOUNT_DESCR": "acct",
    "BUSINESS_UNIT": "bu",
}


def load_ok(validate: bool = True, use_cache: bool = True) -> tuple[int, pd.DataFrame]:
    """Oklahoma FY2019 vendor payments aggregated to vouchers (one row per invoice).

    Oklahoma withholds some payee names as "Protected Information" -- 31.3 % of invoices and
    33 % of payment value. Keying payer history on the name as published would fuse all of
    them into one pseudo-payee nineteen times larger than the next, and give every masked
    invoice a history averaged over unrelated payees. They are an unknown payee, so each gets
    its own key and carries no history, and ``vendor_masked`` marks them.

    Returns (payment_lines, invoices). Cached as data/interim/ok_invoices.parquet.
    """
    cache = INTERIM_DATA / "ok_invoices.parquet"
    if use_cache and cache.exists():
        inv = pd.read_parquet(cache)
        if not {
            "agency",
            "vendor",
            "vendor_masked",
            "inv_dt",
            "pay_dt",
            "amt",
            "days",
            "late45",
            "n_lines",
        }.issubset(inv.columns):
            inv = None
    if use_cache and cache.exists() and inv is not None:
        n_lines = int(inv.attrs.get("payment_lines", 0)) or int(inv.n_lines.sum())
        return n_lines, (OK_SCHEMA.validate(inv) if validate else inv)
    parts = []
    for q in (1, 2, 3, 4):
        d = pd.read_csv(
            RAW / "us_ap" / f"ok-vendor-payments-fy2019-q{q}.csv",
            usecols=list(OK_RENAME),
            dtype={"VOUCHER_ID": str, "BUSINESS_UNIT": str, "NAME1": str, "OCP_AGNCY_NAME": str},
            low_memory=False,
            encoding="latin-1",
        ).rename(columns=OK_RENAME)
        d["q"] = q
        parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    n_lines = len(df)
    for c in ("voucher", "bu", "vendor", "agency"):
        df[c] = df[c].astype(str).str.strip()
    # a withheld payee name is an unknown payee, not a shared one: give each its own key so
    # no history is ever computed across them (see the docstring)
    df["vendor_masked"] = df.vendor.str.upper().str.contains("PROTECTED", na=False)
    m = df.vendor_masked
    df.loc[m, "vendor"] = "MASKED:" + df.loc[m, "bu"] + ":" + df.loc[m, "voucher"]
    for c in ["inv_dt", "pay_dt", "cancel_dt"]:
        df[c] = pd.to_datetime(df[c].astype(str).str.strip(), format="%d-%b-%Y", errors="coerce")
    df["amt"] = pd.to_numeric(df.amt, errors="coerce")
    cleaning = {
        "payment_lines": int(n_lines),
        "dropped_cancelled": int(df.cancel_dt.notna().sum()),
        "dropped_missing_dates": int((df.inv_dt.isna() | df.pay_dt.isna()).sum()),
        "dropped_nonpositive_amount": int((~(df.amt > 0)).sum()),
        "dropped_non_regular_voucher": int((df["style"] != "REG").sum()),
        "payee_name_withheld": int(df.vendor_masked.sum()),
    }
    df = df[
        df.cancel_dt.isna()
        & df.inv_dt.notna()
        & df.pay_dt.notna()
        & (df.amt > 0)
        & (df["style"] == "REG")
    ]
    inv = df.groupby(["bu", "voucher"], as_index=False).agg(
        agency=("agency", "first"),
        vendor=("vendor", "first"),
        vendor_masked=("vendor_masked", "first"),
        inv_dt=("inv_dt", "min"),
        pay_dt=("pay_dt", "max"),
        amt=("amt", "sum"),
        acct=("acct", "first"),
        n_lines=("amt", "size"),
    )
    inv["days"] = (inv.pay_dt - inv.inv_dt).dt.days
    cleaning["dropped_days_out_of_range"] = int((~inv.days.between(0, 365)).sum())
    inv = inv[inv.days.between(0, 365)].copy()
    inv["late30"] = (inv.days > 30).astype(int)
    inv["late45"] = (inv.days > 45).astype(int)
    cleaning["invoices_kept"] = int(len(inv))
    inv.attrs["cleaning"] = cleaning
    inv.attrs["payment_lines"] = int(n_lines)
    INTERIM_DATA.mkdir(parents=True, exist_ok=True)
    inv.to_parquet(cache, index=False, compression=PARQUET_COMPRESSION)
    return n_lines, (OK_SCHEMA.validate(inv) if validate else inv)


# ---------------------------------------------------------------- Oklahoma back-series (A2)

# Two published layouts over FY2017-FY2022, mapped to the same columns. The differences are not
# cosmetic: the agency key, the payee column, the invoice-date column and the date format all
# change at FY2020, and a date read with the wrong format silently becomes NaT and the row is
# silently dropped. Each layout therefore states its format explicitly and the loader asserts
# that nothing was lost to parsing.
OK_SERIES_LAYOUTS = {
    "quarterly_29col": {
        "years": (2017, 2018, 2019),
        "date_format": "%d-%b-%Y",
        "date_shape": r"^\d{1,2}-[A-Za-z]{3}-\d{4}$",
        "rename": {
            "TO_CHAR(A.INVOICE_DT,'DD-MON-YYYY')": "inv_dt",
            "TO_CHAR(A.PYMNT_DT,'DD-MON-YYYY')": "pay_dt",
            "TO_CHAR(A.CANCEL_DT,'DD-MON-YYYY')": "cancel_dt",
            "OCP_AGNCY_NAME": "agency",
            "NAME1": "vendor",
            "PYMNT_AMT": "amt",
            "VOUCHER_ID": "voucher",
            "VOUCHER_STYLE": "style",
            "ACCOUNT_DESCR": "acct",
            "BUSINESS_UNIT": "bu",
        },
    },
    "wide_51col": {
        "years": (2020, 2021, 2022),
        "date_format": "%m/%d/%Y",
        "date_shape": r"^\d{1,2}/\d{1,2}/\d{4}$",
        "rename": {
            "INVOICE_DT": "inv_dt",
            "PYMNT_DT": "pay_dt",
            "CANCEL_DT": "cancel_dt",
            "AGENCYNAME": "agency",
            "VENDOR_NAME": "vendor",
            "PYMNT_AMT": "amt",
            "VOUCHER_ID": "voucher",
            "VOUCHER_STYLE": "style",
            "ACCTDESCR": "acct",
            "AGENCYNBR": "bu",
        },
    },
}


def _ok_series_files() -> list[tuple[int, Path, str]]:
    """(fiscal_year, path, layout) for every file in the series, FY2019 from its own folder."""
    out: list[tuple[int, Path, str]] = []
    series_man = RAW / "us_ap_series" / "MANIFEST.json"
    if series_man.exists():
        man = json.loads(series_man.read_text(encoding="utf-8"))
        # only the comparable span. FY2022's files are held but three of its months are stubs
        # and one is a capped export in a third format, so the manifest keeps it out.
        keep = set(man.get("comparable_years") or [2017, 2018, 2019, 2020, 2021])
        for f in man["files"]:
            if int(f["fiscal_year"]) not in keep:
                continue
            out.append((int(f["fiscal_year"]), RAW / "us_ap_series" / f["file"], f["layout"]))
    # FY2019 was acquired first and lives in the main raw folder; it is not downloaded twice
    for q in (1, 2, 3, 4):
        p = RAW / "us_ap" / f"ok-vendor-payments-fy2019-q{q}.csv"
        if p.exists():
            out.append((2019, p, "quarterly_29col"))
    return sorted(out, key=lambda r: (r[0], r[1].name))


def load_ok_series(validate: bool = True, use_cache: bool = True) -> pd.DataFrame:
    """Oklahoma vendor payments FY2017-FY2021, one row per invoice, layouts harmonised.

    Roadmap 02 phase A2. Five complete fiscal years rather than one, so base-rate drift can be
    measured instead of assumed. The span is an output of inspecting the data, not a choice:

      * FY2025-FY2027 carry no licence statement on the package.
      * FY2023 and FY2024 hold about 2 % and 6 % of FY2019's monthly volume -- partial
        publications, not a ninetyfold fall in a state's payment activity.
      * FY2022 was downloaded and then excluded: three of its twelve months are stubs of
        1,200-2,300 rows against 58,000-82,000 for the rest, and one month is a separately
        generated export with title-case headers, a BOM, ISO-8601 dates and exactly 200,000
        rows -- an export cap.

    Every exclusion and its reason is in us_ap_series/MANIFEST.json.

    Cleaning follows load_ok exactly, so a year in this series is comparable with the single
    year that produced every earlier real-data result: cancelled vouchers, missing dates,
    non-positive amounts and non-regular vouchers dropped, days-to-pay held to 0-365, and a
    withheld payee name given its own key so no history forms across unrelated payees.

    Returns a frame with fiscal_year plus the columns load_ok returns. Cached as
    data/interim/ok_series.parquet, with a per-year cleaning ledger in ``.attrs["cleaning"]``.
    """
    cache = INTERIM_DATA / "ok_series.parquet"
    if use_cache and cache.exists():
        inv = pd.read_parquet(cache)
        if {
            "fiscal_year",
            "agency",
            "vendor",
            "vendor_masked",
            "inv_dt",
            "pay_dt",
            "amt",
            "days",
        }.issubset(inv.columns):
            return OK_SCHEMA.validate(inv) if validate else inv

    files = _ok_series_files()
    if not files:
        raise FileNotFoundError(
            "no series files found; run scripts/data/ok_series_download.py first"
        )
    parts, ledger = [], {}
    for fy, path, layout in files:
        spec = OK_SERIES_LAYOUTS[layout]
        ren = spec["rename"]
        d = pd.read_csv(
            path,
            usecols=list(ren),
            dtype=str,
            low_memory=False,
            encoding="latin-1",
        ).rename(columns=ren)
        for c in ("voucher", "bu", "vendor", "agency"):
            d[c] = d[c].astype(str).str.strip()
        pending_drops: dict[str, int] = {}
        d["vendor_masked"] = d.vendor.str.upper().str.contains("PROTECTED", na=False)
        m = d.vendor_masked
        # The key carries the fiscal year because Oklahoma reuses voucher ids across years:
        # without it, 11 pairs of unrelated withheld payees shared a key over FY2017-FY2021 and
        # would have formed history across each other -- the D-1 defect in miniature, and only
        # visible once there was more than one year to collide.
        d.loc[m, "vendor"] = f"MASKED:{fy}:" + d.loc[m, "bu"] + ":" + d.loc[m, "voucher"]
        for c in ("inv_dt", "pay_dt", "cancel_dt"):
            raw = d[c].astype(str).str.strip().replace({"": None, "nan": None})
            parsed = pd.to_datetime(raw, format=spec["date_format"], errors="coerce")
            failed = raw.notna() & parsed.isna()
            if failed.any():
                # Two different things fail here and only one is an emergency. A value that does
                # not even match the layout's shape means the layout map is wrong, and every row
                # in the file is suspect -- raise. A value that matches the shape but will not
                # parse is a source data-entry error outside the representable range: FY2017 Q1
                # carries one invoice dated "06-Sep-0146". Drop those, and count them, because a
                # silent NaT is how a row disappears without anyone noticing.
                shaped = raw.where(failed).str.match(spec["date_shape"], na=False)
                unshaped = int((failed & ~shaped).sum())
                if unshaped:
                    examples = raw[failed & ~shaped].head(3).tolist()
                    raise ValueError(
                        f"{path.name}: {unshaped} {c} values do not match the layout shape "
                        f"{spec['date_shape']} (e.g. {examples}); the layout map is wrong and "
                        "rows would have been dropped silently"
                    )
                ledger_key = f"dropped_unrepresentable_{c}"
                pending_drops[ledger_key] = pending_drops.get(ledger_key, 0) + int(shaped.sum())
            d[c] = parsed
        d["amt"] = pd.to_numeric(d.amt, errors="coerce")
        d["fiscal_year"] = fy
        y = ledger.setdefault(
            str(fy),
            dict.fromkeys(
                [
                    "payment_lines",
                    "dropped_cancelled",
                    "dropped_missing_dates",
                    "dropped_nonpositive_amount",
                    "dropped_non_regular_voucher",
                    "payee_name_withheld",
                ],
                0,
            ),
        )
        y["payment_lines"] += len(d)
        y["dropped_cancelled"] += int(d.cancel_dt.notna().sum())
        y["dropped_missing_dates"] += int((d.inv_dt.isna() | d.pay_dt.isna()).sum())
        y["dropped_nonpositive_amount"] += int((~(d.amt > 0)).sum())
        y["dropped_non_regular_voucher"] += int((d["style"] != "REG").sum())
        y["payee_name_withheld"] += int(d.vendor_masked.sum())
        for k, n in pending_drops.items():
            y[k] = y.get(k, 0) + n
        parts.append(
            d[
                d.cancel_dt.isna()
                & d.inv_dt.notna()
                & d.pay_dt.notna()
                & (d.amt > 0)
                & (d["style"] == "REG")
            ].drop(columns="cancel_dt")
        )

    df = pd.concat(parts, ignore_index=True)
    inv = df.groupby(["fiscal_year", "bu", "voucher"], as_index=False).agg(
        agency=("agency", "first"),
        vendor=("vendor", "first"),
        vendor_masked=("vendor_masked", "first"),
        inv_dt=("inv_dt", "min"),
        pay_dt=("pay_dt", "max"),
        amt=("amt", "sum"),
        acct=("acct", "first"),
        n_lines=("amt", "size"),
    )
    inv["days"] = (inv.pay_dt - inv.inv_dt).dt.days
    for fy, n in inv.loc[~inv.days.between(0, 365), "fiscal_year"].value_counts().items():
        ledger[str(fy)]["dropped_days_out_of_range"] = int(n)
    inv = inv[inv.days.between(0, 365)].copy()
    inv["late30"] = (inv.days > 30).astype(int)
    inv["late45"] = (inv.days > 45).astype(int)
    for fy, n in inv.fiscal_year.value_counts().items():
        ledger[str(fy)]["invoices_kept"] = int(n)
    inv.attrs["cleaning"] = ledger
    if validate:
        inv = OK_SCHEMA.validate(inv)
    INTERIM_DATA.mkdir(parents=True, exist_ok=True)
    inv.to_parquet(cache, index=False, compression=PARQUET_COMPRESSION)
    return inv


AU_XLSX = "19082026-Payment-Times-Reports-Register.xlsx"


def load_au(validate: bool = True, use_cache: bool = True) -> pd.DataFrame:
    """Australian Payment Times Reports Register, harmonised across the two report formats.

    One row per reporting entity per period, with payment times to SMALL-BUSINESS suppliers:
    pct_30 (share of small-business invoices paid within 30 days), pct_31_60, pct_60p, the
    entity's standard/common payment terms, supply-chain-finance flag, industry division and
    a 'scheme' column ('historical' 2021-2024, 'standard' 2024-). The standard scheme also
    carries pct_within_terms, avg_days and median_days. Cached as data/interim/au_ptrs.parquet.
    """
    cache = INTERIM_DATA / "au_ptrs.parquet"
    if use_cache and cache.exists():
        df = pd.read_parquet(cache)
        if {"abn", "end", "pct_30", "pct_60p", "scheme", "terms"}.issubset(df.columns):
            return AU_SCHEMA.validate(df) if validate else df
    xlsx = RAW / "au_ptrs" / AU_XLSX
    hist = pd.read_excel(xlsx, sheet_name="Historical Reports", header=1)
    std = pd.read_excel(xlsx, sheet_name="Standard report", header=1)
    raw_rows = {"historical": int(len(hist)), "standard": int(len(std))}

    def num(x):
        return pd.to_numeric(x, errors="coerce")

    h = pd.DataFrame(
        {
            "report_id": hist["ReportId"].astype(str),
            "entity": hist["Business Name"].astype(str).str.strip(),
            "abn": hist["ABN"].astype(str).str.strip(),
            "start": pd.to_datetime(hist["Reporting Period Start Date"], errors="coerce"),
            "end": pd.to_datetime(hist["Reporting Period End Date"], errors="coerce"),
            "terms": num(hist["Standard Payment Terms"]),
            "terms_short": num(hist["Shortest Standard Payment Terms"]),
            "terms_long": num(hist["Longest Standard Payment Terms"]),
            "pct_20": num(hist.iloc[:, 23]),
            "pct_21_30": num(hist.iloc[:, 24]),
            "pct_31_60": num(hist.iloc[:, 25]),
            "pct_61_90": num(hist.iloc[:, 26]),
            "pct_91_120": num(hist.iloc[:, 27]),
            "pct_120p": num(hist.iloc[:, 28]),
            "val_pct_20": num(hist.iloc[:, 29]),
            "val_pct_21_30": num(hist.iloc[:, 30]),
            "scf": hist["Supply Chain Finance Arrangements"]
            .astype(str)
            .str.strip()
            .ne("")
            .astype(int),
            "industry": hist["Industry Division"].astype(str).str.strip(),
            "scheme": "historical",
        }
    )
    h["pct_30"] = h.pct_20 + h.pct_21_30
    h["pct_60p"] = h.pct_61_90 + h.pct_91_120 + h.pct_120p
    h["pct_within_terms"] = float("nan")
    h["avg_days"] = float("nan")
    h["median_days"] = float("nan")

    st = pd.DataFrame(
        {
            "report_id": std["ReportId"].astype(str),
            "entity": std["Business Name"].astype(str).str.strip(),
            "abn": std["ABN"].astype(str).str.strip(),
            "start": pd.to_datetime(std["Reporting Period Start Date"], errors="coerce"),
            "end": pd.to_datetime(std["Reporting Period End Date"], errors="coerce"),
            "terms": num(std["Common Payment Terms (days)"]),
            "terms_short": num(std["Common Payment Term (minimum)"]),
            "terms_long": num(std["Common Payment Term (maximum)"]),
            "pct_30": num(std["Payments 30 days or less"]),
            "pct_31_60": num(std["Payments 31 - 60 days"]),
            "pct_60p": num(std["Payments more than 60 days"]),
            "pct_within_terms": num(std.iloc[:, 19]),
            "avg_days": num(std["Average Payment Time (days)"]),
            "median_days": num(std["Median Payment Time (days)"]),
            "scf": std["Supply Chain Finance offered"]
            .astype(str)
            .str.strip()
            .str.lower()
            .eq("yes")
            .astype(int),
            "industry": std["Industry Division"].astype(str).str.strip(),
            "scheme": "standard",
        }
    )
    df = pd.concat([h, st], ignore_index=True)
    ok = df.pct_30.between(0, 100) & df.pct_60p.between(0, 100) & df.end.notna() & df.abn.ne("nan")
    cleaning = {"raw_rows": raw_rows, "dropped_invalid": int((~ok).sum())}
    df = df[ok].copy().sort_values(["abn", "end"])
    # implausible payment terms (data entry): keep the row, null the term, count it
    for c in ("terms", "terms_short", "terms_long"):
        bad = df[c] > 365
        cleaning[f"nulled_{c}_over_365"] = int(bad.sum())
        df.loc[bad, c] = float("nan")
    df["pct_late60_proxy"] = df.pct_60p
    df["prev_pct_30"] = df.groupby("abn")["pct_30"].shift()
    df["prev_pct_60p"] = df.groupby("abn")["pct_60p"].shift()
    df["report_no"] = df.groupby("abn").cumcount() + 1
    cleaning["kept"] = int(len(df))
    df.attrs["cleaning"] = cleaning
    if validate:
        df = AU_SCHEMA.validate(df)  # validate BEFORE caching so a bad frame is never cached
    INTERIM_DATA.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache, index=False, compression=PARQUET_COMPRESSION)
    return df


__all__ = [
    "load_ibm",
    "load_uk",
    "load_ok",
    "load_ok_series",
    "load_au",
    "UK_RENAME",
    "OK_RENAME",
    "OK_SERIES_LAYOUTS",
]
