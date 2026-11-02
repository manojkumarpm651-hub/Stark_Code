# ruff: noqa: E501
"""Download the comparable Oklahoma back-series: FY2017-FY2022, excluding what is not usable.

Roadmap 02 phase A2. The span is an output of the discovery step, not an assumption:

  * FY2008-FY2024 are all published under Creative Commons Attribution. FY2025-FY2027 carry no
    licence statement, so they are excluded rather than assumed open.
  * FY2023 and FY2024 hold roughly 2 % and 6 % of FY2019's monthly volume. A state's accounts
    payable did not fall ninetyfold; those packages are partial publications, and splicing them
    into a drift series would read as a collapse in payment activity that never happened. They
    are excluded, and the exclusion is recorded.
  * FY2019 is already held under data/raw/b2b7/us_ap/, so it is not downloaded twice. The
    series loader reads it from there.

That leaves FY2017, FY2018, FY2020, FY2021 and FY2022 to fetch: 28 files, about 2.18 GB.
FY2022 was then excluded on inspection -- see EXCLUDED below -- so the comparable span is
FY2017-FY2021, five complete fiscal years across both layouts.
Phase A11 (2 November 2026, on the owner's choice to extend the public evidence) adds FY2008-FY2016,
found by ok_series_discover_older.py: 36 quarterly files, 4.3 GB, the same licence. Their layout is
read from each file's header, column for column against a held file's (shironeko.data.long_series
.layout_of), not assumed from the year -- one FY2012 file names its first column 'Z' and is
recorded 'unmatched'. They do not join the comparable span: the five-year series and every figure
on it are unchanged, and the long series decides each older year by its own rules
(reports/b2b7/studies/long_series.json).

Resumable -- a file already present at the expected size is skipped -- and every file is
hashed as it is written, into us_ap_series/MANIFEST.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/ok_series_download.py"
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import date

from ok_series_discover import resolve
from shironeko.data.long_series import layout_of
from shironeko.paths import RAW_DATA

SERIES = RAW_DATA / "b2b7" / "us_ap_series"
UA = {"User-Agent": "Mozilla/5.0 (Shironeko research; CC-BY data)"}

OLDER = [str(y) for y in range(2008, 2017)]  # phase A11
WANTED = [*OLDER, "2017", "2018", "2020", "2021", "2022"]
ALREADY_HELD = {"2019": "data/raw/b2b7/us_ap/ -- acquired 18 September 2026, in the main manifest"}
# Fiscal years whose files are held but which are NOT part of the comparable span. FY2022 was
# downloaded before its months were counted, and the count disqualified it.
COMPARABLE_YEARS = [2017, 2018, 2019, 2020, 2021]
EXCLUDED = {
    "2022": (
        "downloaded, then excluded on inspection. Three of its twelve months are partial stubs "
        "(October 1,385 rows, November 1,244, December 2,236, against 58,000-82,000 for the "
        "other months), and one -- month 06, December 2021 -- is a differently generated export: "
        "title-case column names, a UTF-8 BOM, ISO-8601 invoice and payment dates alongside "
        "MM/DD/YYYY cancellation dates, and exactly 200,000 rows, which is an export cap rather "
        "than a month. Reading it needs a third layout that nothing else in the series uses. The "
        "files are kept on disk as evidence; the loader does not read them."
    ),
    "2023": "partial publication: about 2 % of FY2019 monthly volume",
    "2024": "partial publication: about 6 % of FY2019 monthly volume",
    "2025": "no licence stated on the package",
    "2026": "no licence stated on the package",
    "2027": "no licence stated on the package",
}
LAYOUTS = {
    "quarterly_29col": {
        "years": ["2017", "2018", "2019"],
        "columns": 29,
        "agency_key": "BUSINESS_UNIT",
        "vendor_column": "NAME1",
        "invoice_date_column": "TO_CHAR(A.INVOICE_DT,'DD-MON-YYYY')",
        "date_format": "DD-MON-YYYY",
    },
    "wide_51col": {
        "years": ["2020", "2021", "2022"],  # FY2022 held but not in the comparable span
        "columns": 51,
        "agency_key": "AGENCYNBR",
        "vendor_column": "VENDOR_NAME",
        "invoice_date_column": "INVOICE_DT",
        "date_format": "MM/DD/YYYY",
    },
}


def download(url: str, dest) -> tuple[int, str]:
    """Stream to disk, hashing as it goes. Returns (bytes, sha256)."""
    h, n = hashlib.sha256(), 0
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(resolve(url), headers=UA)
    with urllib.request.urlopen(req, timeout=900) as r, tmp.open("wb") as fh:  # noqa: S310
        while chunk := r.read(1 << 20):
            fh.write(chunk)
            h.update(chunk)
            n += len(chunk)
    tmp.replace(dest)
    return n, h.hexdigest()


def main() -> None:
    disc = json.loads((SERIES / "DISCOVERY.json").read_text(encoding="utf-8"))
    older = SERIES / "DISCOVERY_OLDER.json"
    if older.exists():
        disc["years"] |= json.loads(older.read_text(encoding="utf-8"))["years"]
    SERIES.mkdir(parents=True, exist_ok=True)
    planned = [(fy, f) for fy in WANTED for f in disc["years"][fy]["files"]]
    total = sum(f["bytes"] or 0 for _, f in planned)
    print(f"{len(planned)} files, {total / 1e9:.2f} GB, FY{', FY'.join(WANTED)}\n")

    files, done_bytes = [], 0
    # the portal's resource "name" is a human title, not a filename, and the URL basenames are
    # inconsistent (one FY2022 month carries a "-success" build suffix). Name the local copies
    # deterministically by year and ordinal; provenance stays in source_name and url below.
    ordinals = {fy: 0 for fy in WANTED}
    for fy, f in planned:
        ordinals[fy] += 1
        dest = SERIES / f"ok-fy{fy}-{ordinals[fy]:02d}.csv"
        if dest.exists() and dest.stat().st_size == f["bytes"]:
            size, digest, state = (
                dest.stat().st_size,
                hashlib.sha256(dest.read_bytes()).hexdigest(),
                "already present",
            )
        else:
            size, digest = download(f["url"], dest)
            state = "downloaded" if size == (f["bytes"] or size) else "SIZE MISMATCH"
        done_bytes += size
        files.append(
            {
                "fiscal_year": int(fy),
                "file": dest.name,
                "source_name": f["name"],
                "url": f["url"],
                "bytes": size,
                "expected_bytes": f["bytes"],
                "sha256": digest,
                "layout": (layout_of(dest) or "unmatched")
                if fy in OLDER
                else next((k for k, v in LAYOUTS.items() if fy in v["years"]), "unread"),
                "state": state,
            }
        )
        print(
            f"  FY{fy}  {dest.name[:44]:46s} {size / 1e6:7.1f} MB  {state}"
            f"   [{done_bytes / 1e9:.2f}/{total / 1e9:.2f} GB]"
        )

    man = {
        "generated": str(date.today()),
        "name": "State of Oklahoma Vendor Payments, fiscal-year back-series",
        "publisher": "Oklahoma Office of Management and Enterprise Services",
        "landing": "https://data.ok.gov/dataset?q=vendor+payments",
        "licence": "Creative Commons Attribution. Attribute: State of Oklahoma vendor payments, Office of Management and Enterprise Services.",
        "fiscal_years_downloaded": [int(y) for y in WANTED],
        "fiscal_years_already_held": ALREADY_HELD,
        "fiscal_years_excluded": EXCLUDED,
        "comparable_span": "FY2017-FY2021, five fiscal years",
        "comparable_years": COMPARABLE_YEARS,
        "long_series": (
            "FY2008-FY2016 are held for the long series (phase A11, step 54), which decides each "
            "year by rules fixed before it was read: reports/b2b7/studies/long_series.json. Their "
            "layouts are read from their headers. The comparable span above is unchanged."
        ),
        "layouts": LAYOUTS,
        "bytes": sum(f["bytes"] for f in files),
        "files": files,
    }
    (SERIES / "MANIFEST.json").write_text(json.dumps(man, indent=2), encoding="utf-8")
    bad = [f for f in files if f["state"] == "SIZE MISMATCH"]
    print(f"\n{len(files)} files, {man['bytes'] / 1e9:.2f} GB")
    print(f"size mismatches: {len(bad)}" + (f" -- {[f['file'] for f in bad]}" if bad else ""))
    print(f"wrote {SERIES / 'MANIFEST.json'}")


if __name__ == "__main__":
    main()
