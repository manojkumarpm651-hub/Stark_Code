# ruff: noqa: E501
"""Loaders for the three B2B-7 datasets. Each returns a cleaned, schema-validated frame.

The cleaning rules are the ones used in Feasibility 01 and Behaviour 01, moved here so the
scripts and the tests share one definition. Every loader records how many rows it dropped
and why, in the frame's ``.attrs["cleaning"]`` dict.
"""

from __future__ import annotations

import pandas as pd

from shironeko.data.schemas import IBM_SCHEMA, OK_SCHEMA, UK_SCHEMA
from shironeko.paths import INTERIM_DATA, RAW_DATA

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
    core.to_parquet(cache, index=False)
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

    Returns (payment_lines, invoices). Cached as data/interim/ok_invoices.parquet.
    """
    cache = INTERIM_DATA / "ok_invoices.parquet"
    if use_cache and cache.exists():
        inv = pd.read_parquet(cache)
        if not {
            "agency",
            "vendor",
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
    for c in ["inv_dt", "pay_dt", "cancel_dt"]:
        df[c] = pd.to_datetime(df[c].astype(str).str.strip(), format="%d-%b-%Y", errors="coerce")
    df["amt"] = pd.to_numeric(df.amt, errors="coerce")
    cleaning = {
        "payment_lines": int(n_lines),
        "dropped_cancelled": int(df.cancel_dt.notna().sum()),
        "dropped_missing_dates": int((df.inv_dt.isna() | df.pay_dt.isna()).sum()),
        "dropped_nonpositive_amount": int((~(df.amt > 0)).sum()),
        "dropped_non_regular_voucher": int((df["style"] != "REG").sum()),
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
    inv.to_parquet(cache, index=False)
    return n_lines, (OK_SCHEMA.validate(inv) if validate else inv)


__all__ = ["load_ibm", "load_uk", "load_ok", "UK_RENAME", "OK_RENAME"]
