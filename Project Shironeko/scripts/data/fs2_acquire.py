# ruff: noqa: E501
"""Acquire invoice-level extracts from three municipal checkbooks, for Feasibility 02.

Found on 19 October 2026 while spot-checking the government portals the data audit had listed as
low-prospect. Those two (Delaware, Vermont) publish no invoice date and are unusable; three others
publish both an invoice date and a payment date, which is the rare pair that makes lateness
measurable. Verified against each publisher's own field definitions before anything was fetched.

  la      Los Angeles, City Controller -- Checkbook L.A.   controllerdata.lacity.org  pggv-e4fn  CC BY 4.0
  fulton  Fulton County, Georgia -- Vendor Payments        data.fultoncountyga.gov    mxhc-krcg  CC BY 4.0
  br      City of Baton Rouge / Parish of East Baton Rouge data.brla.gov              7qhq-wwsg  Public Domain

Grouped to one row per invoice on the server, so what crosses the network is invoices rather than
millions of line items, and bounded to windows chosen to be *mature* (old enough that late payers
have paid) and clear of the start of each file (where a payment record contains old invoices only
because they were paid late -- the selection that cost the 15 October finding). The windows are a
feasibility sample, not the full archives; the full Los Angeles pull is a separate decision.

Raw extracts land in data/raw/b2b7/municipal/ and never enter git; MANIFEST.json beside them
records the query, the bytes, the rows and a sha256 for each, and is tracked.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/fs2_acquire.py"
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import date

import pandas as pd
from shironeko.paths import RAW_DATA

OUT = RAW_DATA / "b2b7" / "municipal"
CAP_BYTES = 150_000_000  # per source; stop rather than quietly pull an archive
PAGE = 50_000

SOURCES = {
    "la": {
        "name": "Checkbook L.A. -- City of Los Angeles, Office of the Controller",
        "domain": "controllerdata.lacity.org",
        "id": "pggv-e4fn",
        "licence": "CC BY 4.0",
        "landing": "https://controllerdata.lacity.org/d/pggv-e4fn",
        # FY2023-FY2024. The file starts in FY2018, so this window is clear of its head, and the
        # data runs to October 2026, so every invoice in it has had two years to be paid.
        "select": "vendor_id, inv_num, data_source, min(inv_date) as inv_dt, max(invoice_due_date) as due_dt, "
        "max(transaction_date) as pay_dt, sum(dollar_amount) as amt, count(*) as lines",
        "where": "payment_status='PAID' AND inv_date >= '2022-07-01' AND inv_date < '2024-07-01'",
        "group": "vendor_id, inv_num, data_source",
        "fields": {
            "inv_date": "Invoice Receipt Date",
            "invoice_due_date": "Invoice due date -- a real term in FMS and Harbor ERP, a system default (receipt + 1 day) for 82 % of LADWP invoices",
            "transaction_date": "Transaction Date -- behaves as the payment date on PAID rows",
        },
    },
    "fulton": {
        "name": "Vendor Payments -- Fulton County Government, Georgia",
        "domain": "data.fultoncountyga.gov",
        "id": "mxhc-krcg",
        "licence": "CC BY 4.0",
        "landing": "https://data.fultoncountyga.gov/d/mxhc-krcg",
        # Disbursements start January 2022, so invoices received before then are present only if
        # paid after it. All are fetched and the head is removed in the study, where the evaluator's
        # own check can be seen to catch it on data it has never met.
        "select": "vendor_code, vendor_invoice_no, min(vendor_invoice_date) as inv_dt, max(disb_date) as pay_dt, "
        "sum(amount) as amt, count(*) as lines",
        "where": "vendor_invoice_date >= '2019-01-01' AND vendor_invoice_date < '2026-07-01'",
        "group": "vendor_code, vendor_invoice_no",
        "fields": {
            "vendor_invoice_date": "The date the invoice was received from the vendor",
            "disb_date": "The date on which the payment was made",
            "vendor_code": "An internally generated code uniquely identifying each vendor",
        },
    },
    "br": {
        "name": "Open Checkbook BR -- City of Baton Rouge / Parish of East Baton Rouge",
        "domain": "data.brla.gov",
        "id": "7qhq-wwsg",
        "licence": "Public Domain",
        "landing": "https://data.brla.gov/d/7qhq-wwsg",
        # Check dates start in 2018, so invoices from 2019 on are clear of the head; mid-2025 keeps
        # the window mature. No vendor identifier is published -- only a name -- so zip is grouped
        # in too, to measure how often one name spans more than one vendor.
        "select": "vendor_name, vendor_zip, invoice_number, min(invoice_date) as inv_dt, max(check_date) as pay_dt, "
        "sum(line_item_amount) as amt, count(*) as lines",
        "where": "check_date IS NOT NULL AND invoice_date >= '2019-01-01' AND invoice_date < '2025-07-01'",
        "group": "vendor_name, vendor_zip, invoice_number",
        "fields": {
            "invoice_date": "The date the invoice was issued to the City-Parish for processing and payment",
            "check_date": "The date the check was issued to the vendor",
            "vendor_name": "The name of the vendor paid -- no vendor identifier is published",
        },
    },
}


def fetch(src: dict) -> tuple[pd.DataFrame, int, int]:
    """Page through a grouped query. Ordered by the group keys, so pages are stable."""
    frames, total_bytes, page = [], 0, 0
    while True:
        params = {
            "$select": src["select"],
            "$where": src["where"],
            "$group": src["group"],
            "$order": src["group"],
            "$limit": PAGE,
            "$offset": page * PAGE,
        }
        url = f"https://{src['domain']}/resource/{src['id']}.csv?" + urllib.parse.urlencode(params)
        for attempt in range(4):
            try:
                with urllib.request.urlopen(url, timeout=600) as r:
                    raw = r.read()
                break
            except Exception as e:  # noqa: BLE001 -- transient network errors are retried, then raised
                if attempt == 3:
                    raise
                print(f"    retry {attempt + 1} after {e}", flush=True)
                time.sleep(5 * (attempt + 1))
        total_bytes += len(raw)
        df = pd.read_csv(io.BytesIO(raw), dtype=str)
        frames.append(df)
        print(f"    page {page}: {len(df):,} rows, {total_bytes / 1e6:.1f} MB so far", flush=True)
        if total_bytes > CAP_BYTES:
            raise SystemExit(
                f"stopped: over the {CAP_BYTES / 1e6:.0f} MB cap -- a decision for the owner, not this script"
            )
        if len(df) < PAGE:
            break
        page += 1
    return pd.concat(frames, ignore_index=True), total_bytes, page + 1


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "MANIFEST.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest_path.exists()
        else {"datasets": {}}
    )
    only = sys.argv[1:] or list(SOURCES)
    for key in only:
        src = SOURCES[key]
        print(f"{key}: {src['name']}", flush=True)
        t0 = time.time()
        df, nbytes, pages = fetch(src)
        path = OUT / f"{key}_invoices.csv"
        df.to_csv(path, index=False)
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest["datasets"][key] = {
            **{k: v for k, v in src.items() if k not in ("select", "where", "group")},
            "query": {"select": src["select"], "where": src["where"], "group": src["group"]},
            "file": path.name,
            "rows": int(len(df)),
            "bytes": path.stat().st_size,
            "bytes_transferred": nbytes,
            "pages": pages,
            "sha256": sha,
            "fetched": str(date.today()),
            "seconds": round(time.time() - t0, 1),
            "grain": "one row per invoice, grouped on the server",
        }
        print(
            f"  wrote {path.name}: {len(df):,} invoices, {path.stat().st_size / 1e6:.1f} MB, sha256 {sha[:12]}",
            flush=True,
        )
    manifest["generated"] = str(date.today())
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {manifest_path}")


if __name__ == "__main__":
    main()
