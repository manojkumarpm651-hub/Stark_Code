# ruff: noqa: E501
"""Write the data manifest for the B2B-7 feasibility datasets (data/raw/b2b7/).

Records source, licence, download date, size, row count and SHA-256 for every acquired
file, as data/raw/b2b7/MANIFEST.json and a human-readable README.md beside it.
"""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import date
from pathlib import Path

from shironeko.paths import RAW_DATA

RAW = RAW_DATA / "b2b7"

SOURCES = {
    "ibm_ar": {
        "name": "IBM Watson Analytics sample: Accounts Receivable (late payment histories)",
        "publisher": "IBM (sample dataset), mirrored on GitHub",
        "url": "https://raw.githubusercontent.com/pthiagu2/DataMining/master/WA_Fn-UseC_-Accounts-Receivable.csv",
        "landing": "https://github.com/pthiagu2/DataMining",
        "licence": "IBM sample data distributed for demonstration and learning; no explicit licence on the mirror. Treat as demo data: fine for feasibility, not for redistribution or commercial claims.",
        "grain": "One row per invoice: customer, invoice/due/settled dates, amount, disputed flag, paperless flag, days to settle, days late.",
        "role": "Only labelled invoice-level dataset with due dates. Used for the invoice-level baseline and collections work-list evaluation.",
        "caveats": "Small (2,466 invoices, 100 customers), all 30-day terms, amounts around USD 60; almost certainly generated for demos. Proves the modelling pattern, not effect sizes.",
    },
    "uk_ppr": {
        "name": "UK Payment Practices and Performance Reporting (statutory reports, all published)",
        "publisher": "UK Department for Business and Trade",
        "url": "https://check-payment-practices.service.gov.uk/export/csv/",
        "landing": "https://check-payment-practices.service.gov.uk/",
        "licence": "Open Government Licence v3.0 (UK public sector information).",
        "grain": "One row per company per six-month reporting period: average time to pay, % invoices paid within 30 / 31-60 / 60+ days, % not paid within agreed terms, % disputed, standard and maximum payment terms, practices (e-invoicing, supply-chain finance, payment codes).",
        "role": "Real, large-scale payer-behaviour data. Tests whether late payment is persistent at company level and quantifies the distribution and trend.",
        "caveats": "Company-level aggregates, not invoices. Large companies only (statutory threshold). Self-reported.",
    },
    "us_ap": {
        "name": "State of Oklahoma Vendor Payments, Fiscal Year 2019 (four quarterly files)",
        "publisher": "State of Oklahoma, Office of Management and Enterprise Services, via data.ok.gov",
        "url": "https://data.ok.gov/dataset/state-of-oklahoma-vendor-payments-fy2019",
        "landing": "https://data.ok.gov/dataset/state-of-oklahoma-vendor-payments-fy2019",
        "licence": "Creative Commons Attribution (as stated on data.ok.gov).",
        "grain": "One row per payment line: agency (payer), vendor (payee), invoice date, payment date, amount, voucher, account description, fund.",
        "role": "Real invoice-level payment timing at scale (~1.1M lines, ~853k vouchers). Used for the large-sample invoice-level model with leak-free agency and vendor history.",
        "caveats": "Business-to-government, not business-to-business: the payer is a state agency under prompt-payment rules, so lateness is lower and differently motivated than in B2B. No due dates; lateness defined as days from invoice to payment. Files are organised by payment quarter, so invoices unpaid by 30 June 2019 are absent (right-censoring); the model window is restricted to invoices with 3.5+ months of observed follow-up.",
    },
    "au_ptrs": {
        "name": "Australian Payment Times Reports Register",
        "publisher": "Commonwealth of Australia, Department of the Treasury",
        "url": "https://register.paymenttimes.gov.au/files/downloads/19082026-Payment-Times-Reports-Register.xlsx",
        "landing": "https://register.paymenttimes.gov.au/data.html",
        "licence": "Creative Commons Attribution 4.0 International (per paymenttimes.gov.au copyright notice).",
        "grain": "One row per reporting entity per period: payment times to small-business suppliers (share paid within 30 days etc.).",
        "role": "Second national payer-behaviour register, and the only source that reports payment times to small businesses specifically. Corroborates UK persistence (0.87 vs 0.86), the terms effect and the transparency trend; tests the small-supplier question.",
        "caveats": "Downloaded 21 Sep 2026 after the owner accepted the register's Terms of Use. Two report formats (historical 2021-2024 with six payment-time bins; standard 2024- with within-terms share and average/median days) harmonised by the loader. 18,424 reports with empty payment-time bins (no small-business invoices that period) are excluded from payment-time statistics; one reported payment term of 611 days and 202 longest-terms over 365 days are nulled.",
    },
}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def count_rows(p: Path) -> int:
    """CSV records, not newlines: quoted fields in the UK export span lines."""
    csv.field_size_limit(1 << 30)
    with p.open(encoding="latin-1", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1


def main() -> None:
    manifest = {"generated": str(date.today()), "datasets": {}}
    # Carried forward, not regenerated. Everything else in this file is measured from the disk
    # and safe to rebuild; the retention record is a decision -- where a second copy went, or the
    # owner's reason for not making one -- and b2b7_retention.py writes it here. A rebuild that
    # dropped it would silently reopen step 17 and erase the only record of the decision.
    old = RAW / "MANIFEST.json"
    # A download date is carried forward too, for the same bytes. A file's modification time
    # is when it was last written, not when it was fetched: copying or restoring the data --
    # step 17's copy is exactly that -- would otherwise move every download to the day of the
    # copy, and the chronology's acquisition dates with it.
    fetched: dict[tuple[str, str], str] = {}
    if old.exists():
        before = json.loads(old.read_text(encoding="utf-8"))
        prior = before.get("retention")
        if prior:
            manifest["retention"] = prior
        for key, ds in before.get("datasets", {}).items():
            for f in ds.get("files", []):
                if f.get("sha256") and f.get("downloaded"):
                    fetched[(key, f["sha256"])] = f["downloaded"]
    for key, meta in SOURCES.items():
        d = RAW / key
        files = []
        for f in sorted(d.glob("*")) if d.exists() else []:
            if f.name.startswith(".") or f.suffix in {".md", ".json"}:
                continue
            digest = sha256(f)
            files.append(
                {
                    "file": f.name,
                    "bytes": f.stat().st_size,
                    "rows": count_rows(f) if f.suffix == ".csv" else None,
                    "sha256": digest,
                    "downloaded": fetched.get(
                        (key, digest), str(date.fromtimestamp(f.stat().st_mtime))
                    ),
                }
            )
        manifest["datasets"][key] = {**meta, "files": files}
    (RAW / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    lines = [
        "# B2B-7 feasibility datasets",
        "",
        f"Generated {manifest['generated']} by `scripts/data/b2b7_data_manifest.py`. Raw files are git-ignored; this manifest is not.",
        "",
    ]
    for key, meta in manifest["datasets"].items():
        lines += [
            f"## {key}: {meta['name']}",
            "",
            f"- **Publisher:** {meta['publisher']}",
            f"- **Source:** {meta['url']}",
            f"- **Licence:** {meta['licence']}",
            f"- **Grain:** {meta['grain']}",
            f"- **Role in the study:** {meta['role']}",
            f"- **Caveats:** {meta['caveats']}",
            "",
        ]
        if meta["files"]:
            lines += ["| File | Size | Rows | Downloaded | SHA-256 |", "|---|---|---|---|---|"]
            for f in meta["files"]:
                lines.append(
                    f"| {f['file']} | {f['bytes'] / 1048576:.1f} MB | {f['rows']:,} | {f['downloaded']} | `{f['sha256'][:16]}...` |"
                    if f["rows"] is not None
                    else f"| {f['file']} | {f['bytes'] / 1048576:.1f} MB | | {f['downloaded']} | `{f['sha256'][:16]}...` |"
                )
            lines.append("")
        else:
            lines += ["_No files downloaded._", ""]
    (RAW / "README.md").write_text("\n".join(lines), encoding="utf-8")
    total = sum(f["bytes"] for m in manifest["datasets"].values() for f in m["files"])
    print(
        f"manifest written: {sum(len(m['files']) for m in manifest['datasets'].values())} files, {total / 1048576:.0f} MB"
    )


if __name__ == "__main__":
    main()
