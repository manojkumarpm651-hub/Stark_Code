# ruff: noqa: E501
"""Phase A5, step 10: is the raw data actually versioned, or only checked?

The step's done_when asks for raw data versioned, and the project's answer has been its manifest:
every raw file carries a sha256, and the evidence stage re-hashes all 35 of them on every run.
That is verification -- it proves the bytes on this disk are the bytes the results were computed
from. It is not versioning, which also means being able to get those bytes back.

The two come apart in a way worth measuring rather than assuming. A manifest can tell you a file
has changed and still leave you with no way to recover the version you used. So this asks, per
file, a question with four possible answers:

  retrievable            a direct URL exists and still serves a file of the recorded size
  landing page only      the manifest records where the dataset lives, not where the file is
  live export            the URL serves current data, so the recorded snapshot cannot be re-fetched
  unreachable            the URL no longer answers

Only the first is versioning. The rest are the gap DVC with a remote would close, and the point
of running this is to find out how large that gap actually is before adding a tool to close it.

Network use is small and deliberate: a one-byte ranged GET per file to read its size, and a full
download only for files under a megabyte, where the hash can be compared outright.

Writes reports/b2b7/data/provenance.json.
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/b2b7_provenance.py"
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from datetime import date

from shironeko.paths import PROJECT_ROOT, RAW_DATA, REPORTS
from shironeko.runs import record

OUT = REPORTS / "b2b7"
RAW = RAW_DATA / "b2b7"
SERIES = RAW / "us_ap_series"
UA = "shironeko-provenance/1.0 (research reproducibility check)"
SMALL = 1_000_000  # hash in full below this; size-check only above it
TIMEOUT = 60
# the manifest records folders per dataset; the evidence script holds the same mapping
FOLDERS = {"ibm_ar": "ibm_ar", "uk_ppr": "uk_ppr", "us_ap": "us_ap", "au_ptrs": "au_ptrs"}


EXPORT_HINTS = ("/export/", "/download/", "format=csv", "/csv/")


def looks_like_a_file(url: str) -> bool:
    """A URL that serves bytes, not a page about them.

    An extension is the easy case. The UK register's URL has none -- it is an export endpoint --
    and the first version of this check called it a landing page on that basis, which was wrong
    in an interesting way: it does serve a file, just not the one recorded, because it exports
    current data. Classifying it as unreachable would have hidden the more useful finding.
    """
    low = url.lower()
    tail = low.rstrip("/").rsplit("/", 1)[-1]
    if any(tail.endswith(ext) for ext in (".csv", ".xlsx", ".xls", ".zip", ".json")):
        return True
    return any(h in low for h in EXPORT_HINTS)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):  # noqa: ARG002
        return None


def resolve(url: str) -> str:
    """Follow a redirect by hand, normalising the default port out of the target.

    The Oklahoma portal answers 302 with a presigned S3 URL whose host carries ``:443``. The
    signature covers Host and was computed without the port, so urllib gets 403 where curl gets
    206. This is the same fix ok_series_discover.py carries, and the first version of this script
    did not have it -- which produced 403 on five files and would have been reported as the
    source refusing, when it was this script asking wrongly.
    """
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(
            urllib.request.Request(url, headers={"User-Agent": UA}), timeout=TIMEOUT
        ) as r:  # noqa: S310
            return r.url
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308) and (loc := e.headers.get("Location")):
            return loc.replace("s3.amazonaws.com:443/", "s3.amazonaws.com/", 1)
        raise
    except (urllib.error.URLError, OSError):
        return url


def remote_size(url: str) -> dict:
    """A one-byte ranged GET: cheap, and it works where HEAD is refused."""
    try:
        url = resolve(url)
    except (urllib.error.HTTPError, urllib.error.URLError, OSError) as e:
        return {"ok": False, "error": f"redirect: {str(e)[:140]}"}
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310
            cr = r.headers.get("Content-Range")
            if cr and "/" in cr:
                total = cr.rsplit("/", 1)[-1]
                if total.isdigit():
                    return {"ok": True, "bytes": int(total), "how": "Content-Range"}
            cl = r.headers.get("Content-Length")
            return {
                "ok": True,
                "bytes": int(cl) if cl and cl.isdigit() else None,
                "how": "Content-Length",
            }
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError) as e:
        return {"ok": False, "error": str(e)[:160]}


def remote_hash(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310
            data = r.read()
        return {"ok": True, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    except (urllib.error.URLError, urllib.error.HTTPError, OSError) as e:
        return {"ok": False, "error": str(e)[:160]}


def landing_answers(url: str | None) -> bool:
    """Is the publisher up? Separates a superseded file from a site that has gone away."""
    if not url:
        return False
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT):  # noqa: S310
            return True
    except (urllib.error.URLError, urllib.error.HTTPError, OSError):
        return False


def classify(
    recorded_bytes: int | None,
    recorded_sha: str | None,
    url: str | None,
    probe: dict,
    landing: str | None = None,
) -> tuple[str, str]:
    if not url:
        return "landing page only", "the manifest records the dataset, not this file"
    if not looks_like_a_file(url):
        return (
            "landing page only",
            "the recorded URL is a dataset page, so no file can be fetched from it",
        )
    if not probe.get("ok"):
        err = probe.get("error", "no response")
        if "404" in err and landing_answers(landing):
            return (
                "superseded",
                "the publisher is up and this file is gone, so the snapshot cannot be re-obtained from source",
            )
        return "unreachable", err
    if probe.get("sha256"):
        if probe["sha256"] == recorded_sha:
            return "retrievable", "re-downloaded and the hash matches the manifest"
        return (
            "live export",
            "re-downloaded and the hash differs, so the source serves current data",
        )
    got = probe.get("bytes")
    if got is None:
        if url and any(h in url.lower() for h in EXPORT_HINTS):
            return (
                "live export",
                "the endpoint answers and streams without a length, so it generates current data on request and the recorded snapshot cannot be asked for",
            )
        return "unreachable", "the server answered without a size"
    if recorded_bytes and got == recorded_bytes:
        return "retrievable", "the source still serves a file of exactly the recorded size"
    return "live export", f"the source serves {got:,} bytes against {recorded_bytes:,} recorded"


def check_main() -> list[dict]:
    man = json.loads((RAW / "MANIFEST.json").read_text(encoding="utf-8"))
    rows = []
    for key, ds in man["datasets"].items():
        url = ds.get("url")
        for f in ds["files"]:
            file_url = f.get("url") or (url if len(ds["files"]) == 1 else None)
            probe: dict = {}
            if file_url and looks_like_a_file(file_url):
                probe = (
                    remote_hash(file_url)
                    if (f.get("bytes") or 0) < SMALL
                    else remote_size(file_url)
                )
            state, why = classify(
                f.get("bytes"), f.get("sha256"), file_url, probe, ds.get("landing")
            )
            rows.append(
                {
                    "dataset": key,
                    "file": f["file"],
                    "recorded_bytes": f.get("bytes"),
                    "recorded_sha256": (f.get("sha256") or "")[:16],
                    "url_recorded_at": "file" if f.get("url") else ("dataset" if url else "none"),
                    "url": file_url,
                    "probe": probe,
                    "state": state,
                    "why": why,
                }
            )
            print(f"  {state:18s} {key:8s} {f['file'][:44]:46s} {why[:60]}")
    return rows


def check_series(sample_per_year: int = 1) -> list[dict]:
    """The series records a direct URL per file, so it is the case most likely to be retrievable."""
    man = json.loads((SERIES / "MANIFEST.json").read_text(encoding="utf-8"))
    by_year: dict[int, list] = {}
    for f in man["files"]:
        by_year.setdefault(int(f["fiscal_year"]), []).append(f)
    rows = []
    for fy, files in sorted(by_year.items()):
        for f in files[:sample_per_year]:
            probe = remote_size(f["url"])
            state, why = classify(
                f.get("bytes"), f.get("sha256"), f.get("url"), probe, man.get("landing")
            )
            rows.append(
                {
                    "dataset": "us_ap_series",
                    "fiscal_year": fy,
                    "file": f["file"],
                    "recorded_bytes": f.get("bytes"),
                    "url_recorded_at": "file",
                    "state": state,
                    "why": why,
                    "probe": probe,
                }
            )
            print(f"  {state:18s} series   FY{fy} {f['file'][:36]:38s} {why[:60]}")
    return rows


def retention(rows: list[dict]) -> dict:
    """What rests on the files that cannot be fetched again, stated rather than left implicit.

    Step 13 offers two ways to close: a second copy off this machine with its checksum recorded,
    or the limit said in print. The first needs a remote this project does not have, and putting
    the data somewhere is a decision for whoever owns it rather than for this script. So this is
    the second, built so a reader meets the limit next to the finding instead of having to go
    looking for it.

    The figures come from the reports rather than from this file, so a corrected number cannot
    leave a stale one behind here.
    """
    res = json.loads((REPORTS / "b2b7" / "studies" / "results.json").read_text(encoding="utf-8"))
    au_path = REPORTS / "b2b7" / "studies" / "au.json"
    au = json.loads(au_path.read_text(encoding="utf-8")) if au_path.exists() else {}
    hard_path = REPORTS / "b2b7" / "audits" / "hardening.json"
    hard = json.loads(hard_path.read_text(encoding="utf-8")) if hard_path.exists() else {}
    uk = res.get("uk", {})

    rests_on = {
        "uk_ppr": [
            f"payer persistence {uk.get('persistence_corr_late')} across consecutive reporting periods",
            f"the payment-code reform effect {hard.get('uk', {}).get('did', {}).get('fe_did_coef')} points (SE {hard.get('uk', {}).get('did', {}).get('fe_did_se')})",
            "every terms, company-size and transparency result in Behaviour 01",
        ],
        "au_ptrs": [
            f"payer persistence {au.get('persistence_corr_pct30')} across consecutive reporting periods",
            "the second-country corroboration that the persistence result is not a UK artefact",
        ],
    }
    at_risk = [r for r in rows if r["state"] in {"live export", "superseded"}]

    # The owner's decision, if one has been made, lives in the manifest's retention record and is
    # written by b2b7_retention.py. Read here rather than decided here: step 17 closes on either a
    # verified second copy or a recorded reason for not making one, and this script makes neither.
    man_path = PROJECT_ROOT / "data" / "raw" / "b2b7" / "MANIFEST.json"
    recorded = (
        json.loads(man_path.read_text(encoding="utf-8")).get("retention", {})
        if man_path.exists()
        else {}
    )
    copies = [c for c in recorded.get("second_copy", []) if c.get("verified")]
    declined = recorded.get("decision_not_to_copy")
    copied = {(c["dataset"], c["file"]) for c in copies}
    if copies and all((r["dataset"], r["file"]) in copied for r in at_risk):
        position = (
            "closed. A verified second copy of each file that cannot be re-fetched is recorded in "
            "the manifest, made at the owner's chosen destination."
        )
    elif declined:
        position = (
            f"formally accepted by the owner on {declined['date']}, with the reason recorded: "
            f"{declined['reason']}"
        )
    else:
        position = (
            "stated in print rather than mitigated. A second copy off this machine would close it "
            "properly, and where the data goes is a decision for whoever owns it -- "
            "b2b7_retention.py records either a verified copy or the decision not to make one."
        )
    return {
        # The day step 13 stated the exposure in print (phase A6, commit 3394091). Until 20
        # October this was str(date.today()), so the register re-declared the exposure every
        # time the stage ran and read as though it had been found that morning.
        "declared": "2026-10-06",
        "position": position,
        "second_copy": copies,
        "decision_not_to_copy": declined,
        "files_that_cannot_be_refetched": [
            {
                "dataset": r["dataset"],
                "file": r["file"],
                "bytes": r["recorded_bytes"],
                "state": r["state"],
                "why": r["why"],
                "what_rests_on_it": rests_on.get(r["dataset"], []),
                "copies_known_to_exist": 1 + sum((r["dataset"], r["file"]) == k for k in copied),
            }
            for r in at_risk
        ],
        "bytes_at_risk": sum(r["recorded_bytes"] or 0 for r in at_risk),
        "what_would_close_it": (
            "one copy of these two files on storage that is not this disk, with its checksum "
            "recorded in the manifest so the copy can be checked against what the results were "
            "computed from. That is also the point at which DVC with a remote would start paying, "
            "which is why phase A5 declined it 'for now' rather than outright."
        ),
        "what_it_means_if_the_disk_is_lost": (
            "the Oklahoma work survives, with one qualification: four of its five fiscal years are "
            "served by the URL the manifest recorded, and the FY2019 quarterly exports resolve to "
            "the publisher's landing page instead, so that year would have to be fetched through "
            "the portal by hand. (Corrected 18 October; this sentence used to say every Oklahoma "
            "file was still served, which the rows above contradict.) The UK and Australian findings would become "
            "unreproducible -- not wrong, but no longer checkable, and a reader would have to take "
            "the persistence correlations on trust. Those correlations are the premise of the "
            "project, so this is the exposure that matters."
        ),
        "stated_in": [
            "README, the provenance row and the persistence answer",
            "Feasibility 01, where the persistence tests are reported",
            "Summary 01, where they are explained in plain terms",
        ],
    }


def main() -> None:
    t0 = time.time()
    print("main manifest")
    main_rows = check_main()
    print("\nfiscal-year series (one file per year)")
    series_rows = check_series()
    rows = main_rows + series_rows

    counts: dict[str, int] = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    retrievable = counts.get("retrievable", 0)

    # what the project holds, against what it could get back
    man = json.loads((RAW / "MANIFEST.json").read_text(encoding="utf-8"))
    series_man = json.loads((SERIES / "MANIFEST.json").read_text(encoding="utf-8"))
    main_bytes = sum(f["bytes"] for ds in man["datasets"].values() for f in ds["files"])
    series_bytes = int(series_man["bytes"])

    doc = {
        "generated": str(date.today()),
        "what": "Phase A5: whether the raw data is versioned or only verified -- per file, can the exact bytes the results were computed from be fetched again?",
        "distinction": {
            "verified": "the manifest records a sha256 and the evidence stage re-hashes every file on every run, so a change is detectable. All 35 files pass.",
            "versioned": "the exact bytes can be fetched again. That needs a direct URL that still serves the recorded file, and it is what this checks.",
        },
        "states_meaning": {
            "retrievable": "a direct URL still serves the recorded file -- this is versioning",
            "landing page only": "the manifest records where the dataset lives, not where the file is",
            "superseded": "the publisher is up and the exact file is gone; the local copy is the only copy",
            "live export": "the URL serves current data, so the snapshot cannot be re-fetched",
            "unreachable": "no response at all",
        },
        "files_checked": len(rows),
        "states": counts,
        "retrievable_share": round(retrievable / len(rows), 3) if rows else None,
        "bytes_held": {
            "four_datasets": main_bytes,
            "series": series_bytes,
            "total": main_bytes + series_bytes,
        },
        "rows": rows,
        "retention": retention(rows),
        "runtime_s": round(time.time() - t0, 1),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "data" / "provenance.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    record(
        "b2b7_provenance",
        {
            "files_checked": len(rows),
            "retrievable": retrievable,
            "retrievable_share": doc["retrievable_share"],
        },
        seconds=time.time() - t0,
    )
    print(f"\n{json.dumps(counts)}")
    print(f"retrievable: {retrievable}/{len(rows)} files checked")
    ret = doc["retention"]
    print(
        f"retention: {len(ret['files_that_cannot_be_refetched'])} files cannot be re-fetched "
        f"({ret['bytes_at_risk'] / 1e6:.1f} MB); position: {ret['position'].split('.')[0]}"
    )
    print(f"wrote {OUT / 'data' / 'provenance.json'} in {doc['runtime_s']}s")


if __name__ == "__main__":
    main()
