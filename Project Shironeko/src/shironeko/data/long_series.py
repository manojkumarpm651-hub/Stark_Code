# ruff: noqa: E501
"""The Oklahoma long series, FY2008-FY2021: fourteen fiscal years of invoices, one year at a time.

Phase A11, step 54. The five-year series (loaders.load_ok_series) is frozen -- the window's design
fingerprinted it on 27 October, and every published five-year figure rests on it -- and it holds
every payment line of every year in memory at once, which five years fit and fourteen do not on
the machine this runs on. So the long series is loaded a year at a time, by the frozen loader's
own rules, and each year is cached on its own:

  * every file is read with the columns, the dtypes and the encoding the frozen loader uses;
  * cancelled vouchers, missing dates, non-positive amounts and non-regular vouchers are dropped,
    days-to-pay held to 0-365, and a withheld payee given a key of its own that carries the year;
  * lines are summed to invoices on (fiscal year, business unit, voucher). The key carries the
    fiscal year, so no invoice spans two years and aggregating a year at a time gives exactly what
    aggregating every year at once gives. tests/library/test_long_series.py holds the two loaders
    equal, row for row, over FY2017-FY2021 -- so the rules here cannot drift from the frozen ones
    without a test failing.

What the frozen loader trusts, this one checks. A file's layout is read from its header, column
for column against a held file of that layout, and a manifest that records a different layout is
refused. And while each year is read, what deciding its comparability needs is counted: payment
lines by month, rows by file, and the voucher styles dropped.

Whether a year belongs in the series is decided by RULES, fixed on 2 November 2026 before any
older year was read, from the five held years and from the reasons FY2022-FY2027 were left out of
the five-year span. One rule was amended after reading, and AMENDMENTS says which, why, and what
it changed: a rule that only knew round caps let through a year whose every file had been cut at
a cap that was not round.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from shironeko.data.loaders import OK_SERIES_LAYOUTS, RAW
from shironeko.data.schemas import OK_SCHEMA
from shironeko.paths import INTERIM_DATA, PARQUET_COMPRESSION

SERIES = RAW / "us_ap_series"
CACHE = INTERIM_DATA / "ok_long"
LONG_YEARS = tuple(range(2008, 2022))
HELD_YEARS = (2017, 2018, 2019, 2020, 2021)

# A held file of each layout, whose header every file claiming that layout must equal.
REFERENCE_FILE = {
    "quarterly_29col": SERIES / "ok-fy2017-01.csv",
    "wide_51col": SERIES / "ok-fy2020-01.csv",
}

# Export caps: a file holding exactly one of these many rows was cut off, not finished. FY2022's
# capped month held exactly 200,000.
EXPORT_CAPS = {65_535, 65_536, 1_048_575, 1_048_576}

# Fixed before the older years were read. The bounds come from the held years -- non-regular
# vouchers were 1.3 to 2.0 % of their lines -- and from FY2022, whose stub months held 2 to 4 % of
# a normal month's lines and whose capped month held exactly 200,000.
RULES = {
    "licence": "an open licence is stated on the package",
    "layout": "every file's header equals a held file's of one layout, column for column, and every date has that layout's shape",
    "complete": "all twelve months carry payments, and none carries less than a quarter of the year's median month",
    "not_capped": "no file holds a round export cap of rows: a multiple of 100,000, or a spreadsheet's row limit",
    "same_population": "non-regular vouchers -- which the cleaning drops -- are at most 10 % of the year's lines, five times the held years' highest",
    "the_year_is_the_year": "at least 95 % of the payment lines that carry a payment date are dated within the fiscal year's own twelve months",
}
# Made after the older years were read, and recorded as such. It can only take a year out.
AMENDMENTS = {
    "not_capped": {
        "on": "2026-11-02",
        "after_reading": True,
        "now_reads": "no file holds a round export cap of rows, nor a count of rows another file in the series holds exactly",
        "why": "all eight FY2008 and FY2009 files hold exactly 311,073 or 207,382 rows -- 207,382 times one and a half is 311,073 -- and in FY2008 the third month of every quarter stops short: 44,073 lines in September against 152,240 in August, 33,314 in March against 139,272 in February. Two quarters holding one count to the row is not a coincidence; it is where the publisher's export stopped. The rule as fixed knew round caps only, and FY2008 passed it.",
        "changes": "FY2008 fails, which it passed as fixed; FY2009 failed already, on a month with no payments in it",
    },
}
NON_REGULAR_CEILING = 0.10
STUB_SHARE = 0.25
OWN_YEAR_FLOOR = 0.95

CLEANING_KEYS = [
    "payment_lines",
    "dropped_cancelled",
    "dropped_missing_dates",
    "dropped_nonpositive_amount",
    "dropped_non_regular_voucher",
    "payee_name_withheld",
]


def _manifest() -> dict:
    path = SERIES / "MANIFEST.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"files": []}


def _header(path: Path) -> list[str]:
    return list(pd.read_csv(path, nrows=0, encoding="latin-1").columns)


def layout_of(path: Path) -> str | None:
    """The layout whose held reference file has exactly this file's header, or None."""
    head = _header(path)
    for name, ref in REFERENCE_FILE.items():
        if ref.exists() and _header(ref) == head:
            return name
    return None


def header_difference(path: Path) -> dict | None:
    """Where a refused file's header first departs from the held layout it is closest to, or None
    for a file whose header matches one exactly."""
    head = _header(path)
    best = None
    for name, ref in REFERENCE_FILE.items():
        if not ref.exists():
            continue
        expected = _header(ref)
        if head == expected:
            return None
        same = sum(a == b for a, b in zip(head, expected, strict=False))
        if best is None or same > best[0]:
            i = next(
                (k for k, (a, b) in enumerate(zip(head, expected, strict=False)) if a != b),
                min(len(head), len(expected)),
            )
            best = (
                same,
                {
                    "closest_layout": name,
                    "column": i + 1,
                    "found": head[i] if i < len(head) else None,
                    "expected": expected[i] if i < len(expected) else None,
                    "columns_found": len(head),
                    "columns_expected": len(expected),
                },
            )
    return best[1] if best else None


def headers(fy: int) -> dict[str, str | None]:
    """Each of a year's files and the layout its header matches, or None: read from the headers
    alone, so a year whose files cannot be read is still decided rather than skipped."""
    return {
        f["file"]: layout_of(SERIES / f["file"])
        for f in _manifest()["files"]
        if int(f["fiscal_year"]) == fy
    }


def year_files(fy: int) -> list[tuple[Path, str]]:
    """(path, layout) for every file of a fiscal year, in the order the frozen loader reads them.

    The layout is read from each header and checked against the manifest's: a manifest naming a
    different layout is refused, and one still recording 'unread' is filled in by the header.
    """
    out: list[tuple[Path, str]] = []
    for f in _manifest()["files"]:
        if int(f["fiscal_year"]) != fy:
            continue
        path = SERIES / f["file"]
        seen = layout_of(path)
        if seen is None:
            raise ValueError(f"{f['file']}: its header matches no held layout")
        if f.get("layout") not in (None, "unread", seen):
            raise ValueError(
                f"{f['file']}: the manifest says {f['layout']}, the header says {seen}"
            )
        out.append((path, seen))
    # FY2019 was acquired first and lives in the main raw folder, as in the frozen loader
    if fy == 2019:
        for q in (1, 2, 3, 4):
            p = RAW / "us_ap" / f"ok-vendor-payments-fy2019-q{q}.csv"
            if p.exists():
                out.append((p, "quarterly_29col"))
    return sorted(out, key=lambda r: r[0].name)


def _read_year(fy: int) -> tuple[pd.DataFrame, dict, dict]:
    """One fiscal year cleaned and summed to invoices, by the frozen loader's rules."""
    files = year_files(fy)
    if not files:
        raise FileNotFoundError(f"no files held for FY{fy}; run scripts/data/ok_series_download.py")
    parts: list[pd.DataFrame] = []
    cleaning = dict.fromkeys(CLEANING_KEYS, 0)
    by_month: dict[str, int] = {}
    styles: dict[str, int] = {}
    inspection: dict = {"rows_by_file": {}, "layouts": {}}
    for path, layout in files:
        spec = OK_SERIES_LAYOUTS[layout]
        ren = spec["rename"]
        d = pd.read_csv(
            path,
            usecols=list(ren),
            dtype=str,
            low_memory=False,
            encoding="latin-1",
        ).rename(columns=ren)
        inspection["rows_by_file"][path.name] = len(d)
        inspection["layouts"][path.name] = layout
        for c in ("voucher", "bu", "vendor", "agency"):
            d[c] = d[c].astype(str).str.strip()
        pending_drops: dict[str, int] = {}
        d["vendor_masked"] = d.vendor.str.upper().str.contains("PROTECTED", na=False)
        m = d.vendor_masked
        d.loc[m, "vendor"] = f"MASKED:{fy}:" + d.loc[m, "bu"] + ":" + d.loc[m, "voucher"]
        for c in ("inv_dt", "pay_dt", "cancel_dt"):
            raw = d[c].astype(str).str.strip().replace({"": None, "nan": None})
            parsed = pd.to_datetime(raw, format=spec["date_format"], errors="coerce")
            failed = raw.notna() & parsed.isna()
            if failed.any():
                shaped = raw.where(failed).str.match(spec["date_shape"], na=False)
                unshaped = int((failed & ~shaped).sum())
                if unshaped:
                    examples = raw[failed & ~shaped].head(3).tolist()
                    raise ValueError(
                        f"{path.name}: {unshaped} {c} values do not match the layout shape "
                        f"{spec['date_shape']} (e.g. {examples}); the layout map is wrong and "
                        "rows would have been dropped silently"
                    )
                key = f"dropped_unrepresentable_{c}"
                pending_drops[key] = pending_drops.get(key, 0) + int(shaped.sum())
            d[c] = parsed
        d["amt"] = pd.to_numeric(d.amt, errors="coerce")
        d["fiscal_year"] = fy
        cleaning["payment_lines"] += len(d)
        cleaning["dropped_cancelled"] += int(d.cancel_dt.notna().sum())
        cleaning["dropped_missing_dates"] += int((d.inv_dt.isna() | d.pay_dt.isna()).sum())
        cleaning["dropped_nonpositive_amount"] += int((~(d.amt > 0)).sum())
        cleaning["dropped_non_regular_voucher"] += int((d["style"] != "REG").sum())
        cleaning["payee_name_withheld"] += int(d.vendor_masked.sum())
        for k, n in pending_drops.items():
            cleaning[k] = cleaning.get(k, 0) + n
        # payment lines by the month they were paid; a line with no payment date has no month
        for k, n in d.pay_dt.dropna().dt.to_period("M").astype(str).value_counts().items():
            by_month[k] = by_month.get(k, 0) + int(n)
        for k, n in d["style"].fillna("(none)").value_counts().items():
            styles[k] = styles.get(k, 0) + int(n)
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
    out_of_range = int((~inv.days.between(0, 365)).sum())
    if out_of_range:
        cleaning["dropped_days_out_of_range"] = out_of_range
    inv = inv[inv.days.between(0, 365)].copy()
    inv["late30"] = (inv.days > 30).astype(int)
    inv["late45"] = (inv.days > 45).astype(int)
    cleaning["invoices_kept"] = len(inv)
    inspection["payment_lines_by_month"] = dict(sorted(by_month.items()))
    inspection["voucher_styles"] = dict(sorted(styles.items(), key=lambda kv: -kv[1]))
    return inv, cleaning, inspection


def load_ok_year(fy: int, use_cache: bool = True) -> tuple[pd.DataFrame, dict]:
    """One fiscal year's invoices and its record: {"cleaning": ..., "inspection": ...}.

    Cached as data/interim/ok_long/fy<year>.parquet with the record beside it as JSON, so a year
    is read from its CSVs once."""
    pq, js = CACHE / f"fy{fy}.parquet", CACHE / f"fy{fy}.json"
    if use_cache and pq.exists() and js.exists():
        return pd.read_parquet(pq), json.loads(js.read_text(encoding="utf-8"))
    inv, cleaning, inspection = _read_year(fy)
    CACHE.mkdir(parents=True, exist_ok=True)
    inv.to_parquet(pq, index=False, compression=PARQUET_COMPRESSION)
    record = {"cleaning": cleaning, "inspection": inspection}
    js.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return pd.read_parquet(pq), record


def comparability(
    fy: int,
    record: dict | None,
    licence: str | None,
    layouts: dict[str, str | None],
    counts_elsewhere: set[int] = frozenset(),
) -> dict:
    """Each rule in RULES, decided for one year from what was counted while it was read.

    ``layouts`` is headers(fy). A year with a file whose header matches no layout is not read
    past its headers, so the rules that need its lines are recorded as not measured rather than
    passed. ``counts_elsewhere`` is every row count held by another file of the series, for the
    amended cap rule; the rule as fixed is decided too, and both are returned."""
    lic = (licence or "").lower()
    unread = sorted(f for f, lay in layouts.items() if lay is None)
    if unread or record is None:
        checks = dict.fromkeys(RULES)
        checks["licence"] = "creative commons" in lic or "public domain" in lic
        checks["layout"] = not unread
        return {
            "fiscal_year": fy,
            "passes": False,
            "passes_as_fixed": False,
            "checks": checks,
            "failed": [k for k, v in checks.items() if v is False],
            "not_measured": [k for k, v in checks.items() if v is None],
            "unread_files": unread,
            "measured": {},
        }
    c, ins = record["cleaning"], record["inspection"]
    months = ins["payment_lines_by_month"]
    start = pd.Period(f"{fy - 1}-07", "M")
    own = [str(start + i) for i in range(12)]
    volumes = [months.get(m, 0) for m in own]
    median = float(pd.Series(volumes).median())
    lines = max(c["payment_lines"], 1)
    rows = list(ins["rows_by_file"].values())
    dated = max(sum(months.values()), 1)
    round_cap = any(n in EXPORT_CAPS or (n > 0 and n % 100_000 == 0) for n in rows)
    shared = sorted({n for n in rows if n in counts_elsewhere or rows.count(n) > 1})
    checks = {
        "licence": "creative commons" in lic or "public domain" in lic,
        # reading the year at all passed the header and date-shape checks: either raises
        "layout": True,
        "complete": all(v >= STUB_SHARE * median for v in volumes) and min(volumes) > 0,
        "not_capped": not round_cap and not shared,
        "same_population": c["dropped_non_regular_voucher"] / lines <= NON_REGULAR_CEILING,
        "the_year_is_the_year": sum(volumes) / dated >= OWN_YEAR_FLOOR,
    }
    as_fixed = {**checks, "not_capped": not round_cap}
    return {
        "fiscal_year": fy,
        "passes": all(checks.values()),
        "passes_as_fixed": all(as_fixed.values()),
        "checks": checks,
        "failed": [k for k, v in checks.items() if not v],
        "not_measured": [],
        "measured": {
            "payment_lines": c["payment_lines"],
            "invoices_kept": c["invoices_kept"],
            "smallest_month_share_of_median": round(min(volumes) / median, 3) if median else None,
            "non_regular_share": round(c["dropped_non_regular_voucher"] / lines, 4),
            "own_year_share": round(sum(volumes) / dated, 4),
            "withheld_share": round(c["payee_name_withheld"] / lines, 4),
            "cancelled_share": round(c["dropped_cancelled"] / lines, 4),
            "files": len(rows),
            "largest_file_rows": max(rows) if rows else 0,
            "row_counts_shared_with_another_file": shared,
        },
    }


def load_ok_long_series(
    years: tuple[int, ...] = LONG_YEARS, validate: bool = True, use_cache: bool = True
) -> pd.DataFrame:
    """The years asked for, one row per invoice, as the frozen loader would have built them.

    Returns load_ok_series's columns, with each year's record in ``.attrs["records"]`` and its
    cleaning alone in ``.attrs["cleaning"]``, keyed as the frozen loader keys it."""
    frames, records = [], {}
    for fy in years:
        inv, rec = load_ok_year(fy, use_cache=use_cache)
        frames.append(inv)
        records[str(fy)] = rec
    out = pd.concat(frames, ignore_index=True)
    if validate:
        out = OK_SCHEMA.validate(out)
    out.attrs["records"] = records
    out.attrs["cleaning"] = {k: v["cleaning"] for k, v in records.items()}
    return out


def attach_long_history(inv: pd.DataFrame, late_col: str = "late45") -> pd.DataFrame:
    """attach_history's features for the long series, its payee history built over named payees.

    The frozen attach_history builds each history on a grid of every key against every month. A
    withheld payee's key is its own invoice -- MASKED:<year>:<unit>:<voucher> -- so over eight years
    the payee grid holds some 2.4 million single-invoice keys against 109 months: 31 GB committed on
    the first attempt, where five years had fitted. Those keys can never carry history. The one
    invoice under each is paid in or after the month it was raised, and a month's history counts
    only payments made in the months before it, so its payee features are empty whichever way they
    are built. Leaving withheld payees out of the payee grid changes the grid's size and nothing
    else; tests/library/test_long_series.py holds the result equal to attach_history's.
    """
    from shironeko.features.history import monthly_cumulative_history

    X = inv.copy()
    X["im"] = X.inv_dt.dt.to_period("M")
    ag = monthly_cumulative_history(inv, "agency", "ag", late_col)
    ve = monthly_cumulative_history(inv[~inv.vendor_masked], "vendor", "ve", late_col)
    X = X.merge(ag, left_on=["agency", "im"], right_on=["agency", "pm"], how="left").drop(
        columns="pm"
    )
    X = X.merge(ve, left_on=["vendor", "im"], right_on=["vendor", "pm"], how="left").drop(
        columns="pm"
    )
    return X


__all__ = [
    "attach_long_history",
    "LONG_YEARS",
    "HELD_YEARS",
    "RULES",
    "AMENDMENTS",
    "headers",
    "header_difference",
    "layout_of",
    "year_files",
    "load_ok_year",
    "comparability",
    "load_ok_long_series",
]
