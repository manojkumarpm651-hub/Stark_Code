# ruff: noqa: E501
"""Acquire invoice-level extracts from three more open ledgers, for phase A10 (step 49).

On 27 October 2026 the owner asked for more invoices to train on, from wherever they could be
found. The Socrata discovery API, which indexes the open-data portals of several hundred
governments, was searched for datasets whose columns carry both an invoice date and a payment date
-- the rare pair that makes lateness measurable -- and 36 were found; CKAN catalogues in the US, the
UK, Canada, Ireland and Australia, and the European data portal, were searched as well. Three new
sources pass the rules Feasibility 02 used, fixed before anything was fetched: both dates published
per invoice or per line, a payer identifiable on every row, a stated open licence, and enough
invoices to train on. Every other find, and why it was left, is in the manifest's "not_acquired".

Corrected on 2 November 2026 (phase A11, step 53): two of the three, not three. Connecticut passes
these rules on its columns and fails them on their content -- its published invoice date is its
payment date: the publisher's own API holds no FY2025 line where the two differ. Of the 571,048
invoices this script extracted, 48 have two dates, and every one is an invoice paid in several lines
on different days, to which the grouping below gave the earliest line's date and the latest payment. The rules asked whether both dates are published, never
whether they are two dates. The extract stays held and listed for the chat's training, where counts
and totals over it are still right; the ranking study records it as publishing no lateness
(scripts/studies/b2b7_public_ledgers.py).

  ct      State of Connecticut -- Open Expenditures, Ledger Current  data.ct.gov            ajdm-rvz7  Public Domain
  act     ACT Government (Australia) -- Notifiable Invoices Register www.data.act.gov.au    kzmf-7uhp  CC BY 4.0
  urbana  City of Urbana, Illinois -- Open Expenditures              illinois-edp.data.socrata.com  p34w-i7rn  Public Domain

Grouped to one row per invoice on the server where the source publishes lines, and bounded to a
mature window where the source is large, as in fs2_acquire.py. Raw extracts land in
data/raw/b2b7/open_ledgers/ and never enter git; MANIFEST.json beside them records the query, the
bytes, the rows and a sha256 for each, and is tracked.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/a10_acquire.py"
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

OUT = RAW_DATA / "b2b7" / "open_ledgers"
CAP_BYTES = 150_000_000  # per source; stop rather than quietly pull an archive
PAGE = 50_000

SOURCES = {
    "ct": {
        "name": "Open Expenditures, Ledger Current -- State of Connecticut, Office of the State Comptroller",
        "domain": "data.ct.gov",
        "id": "ajdm-rvz7",
        "licence": "Public Domain",
        "landing": "https://data.ct.gov/d/ajdm-rvz7",
        # FY2025. The ledger starts in FY2020, so the window is clear of its head, and it runs to
        # October 2026, so every invoice in it has had more than a year to be paid. Purchase-card
        # merchants are card swipes, not invoices with terms; stopped and void payments never paid.
        "select": "department, vendor_id, vendor_type, invoice_id, min(invoice_date) as inv_dt, "
        "max(payment_date) as pay_dt, sum(amount) as amt, count(*) as lines",
        "where": "invoice_date >= '2024-07-01' AND invoice_date < '2025-07-01' AND payment_status like 'Paid%' "
        "AND (vendor_type IS NULL OR vendor_type != 'P-card Merchant')",
        "group": "department, vendor_id, vendor_type, invoice_id",
        "fields": {
            "invoice_date": "Invoice Date",
            "payment_date": "Payment Date",
            "department": "The state department that paid -- the payer",
            "vendor_id": "The payee's identifier in the state's system",
        },
    },
    "act": {
        "name": "Notifiable Invoices Register -- ACT Government, Australia",
        "domain": "www.data.act.gov.au",
        "id": "kzmf-7uhp",
        "licence": "CC BY 4.0",
        "landing": "https://www.data.act.gov.au/d/kzmf-7uhp",
        # Already one row per invoice: the Government Procurement Act 2001 requires each notifiable
        # invoice to be published, from 1 July 2015. All of it is small enough to take whole.
        "select": "reporting_entity, supplier_abn, supplier_name, publish_description, "
        "date_invoice_received as inv_dt, payment_date as pay_dt, payment_amount as amt",
        "where": "date_invoice_received IS NOT NULL AND payment_date IS NOT NULL",
        "group": None,
        "fields": {
            "date_invoice_received": "The date the invoice was received by the entity",
            "payment_date": "The date the invoice was paid",
            "reporting_entity": "The ACT Government entity that paid -- the payer",
        },
    },
    "urbana": {
        "name": "Open Expenditures, Payment Details -- City of Urbana, Illinois",
        "domain": "illinois-edp.data.socrata.com",
        "id": "p34w-i7rn",
        "licence": "Public Domain",
        "landing": "https://illinois-edp.data.socrata.com/d/p34w-i7rn",
        # Every line with both dates: invoice dates run from 2018, and lines without one (before
        # the city's current system) carry nothing to measure.
        "select": "department, vendor_id, invoice_id, min(invoice_date) as inv_dt, max(payment_date) as pay_dt, "
        "sum(amount) as amt, count(*) as lines",
        "where": "invoice_date IS NOT NULL AND payment_date IS NOT NULL",
        "group": "department, vendor_id, invoice_id",
        "fields": {
            "invoice_date": "Invoice Date",
            "payment_date": "Payment Date",
            "department": "The city department that paid -- the payer",
        },
    },
}

# What else the search found, and why each was left -- so the next search starts from here.
NOT_ACQUIRED = [
    {
        "source": "Montgomery County, Maryland -- County Spending (data.montgomerycountymd.gov vpf9-6irq)",
        "why": "both dates on 3.4 million lines, 2013 to 2026, but no licence is stated, and the vendor field is encrypted",
    },
    {
        "source": "City of Moreno Valley, California -- Ledger (moreno-valley.data.socrata.com qpw5-2938)",
        "why": "both dates on 211,000 lines, no licence stated",
    },
    {
        "source": "City of Albany -- Ledger (albany.data.socrata.com eg8g-etdc)",
        "why": "both dates on 1.3 million lines, 2003 to 2018, no licence stated",
    },
    {
        "source": "Los Angeles -- Checkbook archive 2012 to 2017 (controllerdata.lacity.org 4bdv-srep)",
        "why": "both dates and agreed due dates on 4.3 million lines, but no licence is stated on the archive; the current Checkbook L.A. (CC BY 4.0) is already held",
    },
    {
        "source": "Macoupin County, Illinois; Stutsman County; Framingham, Massachusetts",
        "why": "both dates, but no licence stated, and the files stop in 2017 to 2022",
    },
    {
        "source": "State of Vermont -- Town Payment Report (data.vermont.gov ud6m-kdia)",
        "why": "payments from the state to towns and school districts: transfers between governments, not invoices for goods or services",
    },
    {
        "source": "City of West Hollywood -- Demand Registers FY2016 to FY2026 (data.weho.org)",
        "why": "one payer, the city itself, so nothing about a payer's behaviour can be learned from it",
    },
    {
        "source": "State of Alaska -- Expense Details (stateofalaska.data.socrata.com qdjq-crxc)",
        "why": "one quarter of payments, and invoice dates up to 2028: too short and too unclean to measure lateness on",
    },
    {
        "source": "Zaragoza (Registro de Facturas) and Molina de Segura (facturas pagadas), Spain",
        "why": "invoice-level registers with registration and payment dates, but neither server answered from this machine; worth fetching from inside the EU",
    },
    {
        "source": "UK councils and agencies (data.gov.uk), Dublin City Council, South Australia",
        "why": "prompt-payment statistics -- shares paid within 30 days, interest paid -- not invoices",
    },
]


def fetch(src: dict) -> tuple[pd.DataFrame, int, int]:
    """Page through a query, grouped or not. Ordered by the group keys or the row id, so pages are stable."""
    frames, total_bytes, page = [], 0, 0
    while True:
        params = {
            "$select": src["select"],
            "$where": src["where"],
            "$order": src["group"] or ":id",
            "$limit": PAGE,
            "$offset": page * PAGE,
        }
        if src["group"]:
            params["$group"] = src["group"]
        url = f"https://{src['domain']}/resource/{src['id']}.csv?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": "shironeko-research/0.1"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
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
            "grain": "one row per invoice"
            + (", grouped on the server" if src["group"] else ", as published"),
        }
        print(
            f"  wrote {path.name}: {len(df):,} invoices, {path.stat().st_size / 1e6:.1f} MB, sha256 {sha[:12]}",
            flush=True,
        )
    manifest["searched"] = {
        "on": str(date.today()),
        "how": "the Socrata discovery API (every Socrata portal), queried for invoice, payment, voucher, checkbook and expenditure datasets and filtered to those whose columns carry an invoice date and a payment date; the CKAN catalogues of data.gov.uk, open.canada.ca, data.gov.ie and data.gov.au; the European data portal in English, Spanish, French, German and Italian",
        "candidates_with_both_dates": 36,
    }
    manifest["not_acquired"] = NOT_ACQUIRED
    manifest["generated"] = str(date.today())
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {manifest_path}")


if __name__ == "__main__":
    main()
