# ruff: noqa: E501
"""Discover the Oklahoma vendor-payment years before FY2017: each package, its licence, every file
and its real size -- the step before acquiring them (phase A11).

The first discovery (ok_series_discover.py) listed FY2017-FY2024 by their known package names. The
roadmap's data audit had verified the series runs back to FY2008, but those older packages were
never listed, so their names are found here by the portal's own search rather than guessed. Every
resource is measured with a HEAD request, because the portal's size metadata reports 0 for the
older packages. Downloads nothing.

Writes data/raw/b2b7/us_ap_series/DISCOVERY_OLDER.json.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/ok_series_discover_older.py"
"""

from __future__ import annotations

import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from shironeko.paths import RAW_DATA

sys.path.insert(0, str(Path(__file__).parent))

SEARCH = "https://data.ok.gov/api/3/action/package_search?rows=100&q="
OUT = RAW_DATA / "b2b7" / "us_ap_series" / "DISCOVERY_OLDER.json"
UA = {"User-Agent": "Mozilla/5.0 (Shironeko research; CC-BY data)"}
YEARS = range(2008, 2017)


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310 -- fixed https host
        return json.load(r)


def size(url: str) -> int | None:
    """The resource's real size, the way the first discovery measures it: the portal's redirect
    followed by hand and a one-byte ranged GET, because HEAD is refused by the presigned URL."""
    from ok_series_discover import head_size  # noqa: PLC0415 -- the same measurement, not a copy

    return head_size(url)


def fiscal_year(title: str) -> int | None:
    m = re.search(r"(?:fiscal year|fy)\s*-?\s*(20\d\d)", title, re.I)
    return int(m.group(1)) if m else None


def main() -> None:
    found: dict[int, dict] = {}
    for q in ("vendor payments", "state of oklahoma vendor payments fiscal year"):
        res = get_json(SEARCH + urllib.parse.quote(q))["result"]["results"]
        for pkg in res:
            fy = fiscal_year(pkg.get("title", ""))
            if fy not in YEARS or "vendor payment" not in pkg.get("title", "").lower():
                continue
            files = []
            for r in pkg.get("resources", []):
                if (r.get("format") or "").lower() not in ("csv", "") and not r.get(
                    "url", ""
                ).lower().endswith(".csv"):
                    continue
                files.append(
                    {"name": r.get("name"), "url": r.get("url"), "bytes": size(r.get("url", ""))}
                )
            found[fy] = {
                "slug": pkg.get("name"),
                "title": pkg.get("title"),
                "licence": pkg.get("license_title"),
                "n_files": len(files),
                "bytes": sum(f["bytes"] or 0 for f in files),
                "unknown_sizes": sum(f["bytes"] is None for f in files),
                "files": files,
            }
    doc = {
        "generated": str(date.today()),
        "source": "https://data.ok.gov -- State of Oklahoma Vendor Payments, by the portal's own search",
        "years_wanted": list(YEARS),
        "years": {str(k): v for k, v in sorted(found.items())},
        "not_found": [y for y in YEARS if y not in found],
        "total_bytes": sum(v["bytes"] for v in found.values()),
        "total_files": sum(v["n_files"] for v in found.values()),
    }
    OUT.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    for y, v in sorted(found.items()):
        print(
            f"FY{y}: {v['n_files']} files, {v['bytes'] / 1e6:,.0f} MB ({v['unknown_sizes']} sizes unknown), licence {v['licence']}"
        )
    print(f"not found: {doc['not_found']}; wrote {OUT}")


if __name__ == "__main__":
    main()
