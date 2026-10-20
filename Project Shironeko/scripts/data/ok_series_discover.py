# ruff: noqa: E501
"""Discover the Oklahoma vendor-payment back-series: every file, its real size, and its layout.

Roadmap 02 phase A2. The portal's own size metadata is unreliable (it reports 0 for the older
packages and implausibly small totals for the newer ones), so every resource is measured with
a HEAD request before anything is downloaded. Licence is read per package and recorded: the
FY2025-FY2027 packages carry no licence statement, so they are listed and excluded rather
than quietly assumed to be open like the rest.

Writes data/raw/b2b7/us_ap_series/DISCOVERY.json. Downloads nothing.

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/ok_series_discover.py"
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import date

from shironeko.paths import RAW_DATA

API = "https://data.ok.gov/api/3/action/package_show?id="
OUT = RAW_DATA / "b2b7" / "us_ap_series"
UA = {"User-Agent": "Mozilla/5.0 (Shironeko research; CC-BY data)"}

# Fiscal years wanted, and the package slug for each -- the portal is not consistent about them.
SLUGS = {
    2017: "state-of-oklahoma-vendor-payments-fiscal-year-2017",
    2018: "state-of-oklahoma-vendor-payments-fiscal-year-2018",
    2019: "state-of-oklahoma-vendor-payments-fiscal-year-2019",
    2020: "state-of-oklahoma-vendor-payments-fy-2020",
    2021: "state-of-oklahoma-vendor-payments-fiscal-year-2021",
    2022: "state-of-oklahoma-vendor-payments-fy2022",
    2023: "state-of-oklahoma-vendor-payments-fiscal-year-2023",
    2024: "state-of-oklahoma-vendor-payments-fiscal-year-2024",
}
# listed so the licence gap is on the record, not silently skipped
EXCLUDED = {
    2025: "state-of-oklahoma-vendor-payments-fiscal-year-2025",
    2026: "state-of-oklahoma-vendor-payments-fiscal-year-2026",
    2027: "state-of-oklahoma-vendor-payments-fiscal-year-2027",
}


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310 -- fixed https host
        return json.load(r)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):  # noqa: D102
        return None


def resolve(url: str) -> str:
    """Follow the portal's redirect by hand, normalising the default port out of the target.

    The portal answers 302 with a presigned S3 URL whose host is written ``s3.amazonaws.com:443``.
    The signature covers the Host header, and it was computed without the port, so urllib --
    which sends Host exactly as written -- gets 403 where curl, which drops the default port,
    gets 206. Dropping ``:443`` here is the whole fix, and it is why these files cannot be
    fetched with a plain urlopen.
    """
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(urllib.request.Request(url, headers=UA), timeout=120) as r:  # noqa: S310
            return r.url
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308) and (loc := e.headers.get("Location")):
            return loc.replace("s3.amazonaws.com:443/", "s3.amazonaws.com/", 1)
        raise


def head_size(url: str) -> int | None:
    """Real byte count without downloading: a one-byte ranged GET, whose Content-Range has it.

    HEAD is refused outright -- the presigned signature is method-specific -- so a GET with a
    one-byte Range is the only way to ask.
    """
    req = urllib.request.Request(resolve(url), headers={**UA, "Range": "bytes=0-0"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310
            if cr := r.headers.get("Content-Range"):
                return int(cr.rsplit("/", 1)[-1])
            n = r.headers.get("Content-Length")
            return int(n) if n and n != "1" else None
    except Exception:  # noqa: BLE001 -- a missing size is data, not a failure
        return None


def main() -> None:
    years, total = {}, 0
    for fy, slug in SLUGS.items():
        pkg = get_json(API + slug)["result"]
        res = [r for r in pkg["resources"] if (r.get("format") or "").upper() == "CSV"]
        files = []
        for r in sorted(res, key=lambda x: x["name"].lower()):
            size = head_size(r["url"])
            total += size or 0
            files.append({"name": r["name"], "url": r["url"], "bytes": size})
        layout = "monthly" if len(files) > 6 else "quarterly"
        years[str(fy)] = {
            "slug": slug,
            "licence": pkg.get("license_title") or pkg.get("license_id"),
            "layout": layout,
            "n_files": len(files),
            "bytes": sum(f["bytes"] or 0 for f in files),
            "files": files,
        }
        print(
            f"  FY{fy}  {layout:9s} {len(files):2d} files  "
            f"{years[str(fy)]['bytes'] / 1e6:8.1f} MB  licence={years[str(fy)]['licence']}"
        )

    excluded = {}
    for fy, slug in EXCLUDED.items():
        pkg = get_json(API + slug)["result"]
        excluded[str(fy)] = {
            "slug": slug,
            "licence": pkg.get("license_title") or pkg.get("license_id") or None,
            "n_files": len(
                [r for r in pkg["resources"] if (r.get("format") or "").upper() == "CSV"]
            ),
            "reason": "no licence stated on the package; not treated as open like FY2008-FY2024",
        }
        print(f"  FY{fy}  EXCLUDED  licence={excluded[str(fy)]['licence']}")

    doc = {
        "generated": str(date.today()),
        "source": "https://data.ok.gov -- State of Oklahoma Vendor Payments",
        "publisher": "Oklahoma Office of Management and Enterprise Services",
        "years": years,
        "excluded": excluded,
        "total_bytes": total,
        "total_files": sum(y["n_files"] for y in years.values()),
        "layouts": sorted({y["layout"] for y in years.values()}),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "DISCOVERY.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(
        f"\n{doc['total_files']} files across {len(years)} fiscal years, "
        f"{total / 1e9:.2f} GB, layouts: {', '.join(doc['layouts'])}"
    )
    print(f"wrote {OUT / 'DISCOVERY.json'}")


if __name__ == "__main__":
    main()
