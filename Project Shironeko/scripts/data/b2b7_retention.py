# ruff: noqa: E501
"""Step 17: close the data-retention exposure, or record the owner's decision not to.

Two of the twelve acquired files cannot be fetched again -- the UK register serves a live export
and the Australian file is gone from a publisher that is still up -- and the persistence
correlations the whole project rests on sit in them, in one place, on one machine. Step 13
declared that in print rather than mitigating it, because the mitigation needs a destination and
where somebody's data goes is not a decision for a script.

This is the mechanism for whichever decision the owner makes. It never picks a destination.

    # make a second copy wherever the owner chooses, verified against the recorded checksums
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/b2b7_retention.py" --copy-to "E:/backup/shironeko"

    # or record the decision not to, with its reason
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/b2b7_retention.py" --decline "the reason"

    # with neither, report what is at risk and the current state
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/b2b7_retention.py"

Either decision is written to the retention record in data/raw/b2b7/MANIFEST.json, which the
manifest generator carries forward across rebuilds, and provenance.json reads it from there. A
copy is recorded only once its checksum has been verified at the destination: an unverified copy
is a second place the data might be, which is not the same as a second copy of it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import date
from pathlib import Path

from shironeko.paths import PROJECT_ROOT, REPORTS

RAW = PROJECT_ROOT / "data" / "raw" / "b2b7"
MANIFEST = RAW / "MANIFEST.json"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def at_risk() -> list[dict]:
    """The files that cannot be re-fetched, read from provenance rather than listed here."""
    prov = json.loads((REPORTS / "b2b7" / "data" / "provenance.json").read_text(encoding="utf-8"))
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    out = []
    for f in prov["retention"]["files_that_cannot_be_refetched"]:
        rec = next(
            (x for x in man["datasets"][f["dataset"]]["files"] if x["file"] == f["file"]), None
        )
        out.append(
            {
                "dataset": f["dataset"],
                "file": f["file"],
                "source": RAW / f["dataset"] / f["file"],
                "sha256": rec["sha256"] if rec else None,
                "bytes": rec["bytes"] if rec else None,
            }
        )
    return out


def _write_retention(update: dict) -> None:
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ret = man.get("retention", {})
    ret.update(update)
    man["retention"] = ret
    MANIFEST.write_text(json.dumps(man, indent=2), encoding="utf-8")


def copy_to(dest: Path) -> int:
    files = at_risk()
    copies = []
    for f in files:
        src = f["source"]
        if not src.exists():
            print(f"REFUSED: {src} is not on disk, so there is nothing to copy from")
            return 2
        got = sha256(src)
        if got != f["sha256"]:
            # The local copy no longer matches what was recorded at acquisition. Copying it would
            # duplicate a corruption and record it as a backup.
            print(
                f"REFUSED: {src.name} does not match its recorded checksum; not copying a corrupt file"
            )
            return 3
        out = dest / f["dataset"] / f["file"]
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out)
        if sha256(out) != f["sha256"]:
            print(f"REFUSED: the copy at {out} does not verify; nothing recorded")
            return 4
        copies.append(
            {
                "dataset": f["dataset"],
                "file": f["file"],
                "copied_to": str(out),
                "sha256": f["sha256"],
                "verified": True,
                "date": str(date.today()),
            }
        )
        print(f"copied and verified {f['dataset']}/{f['file']} -> {out}")
    _write_retention({"second_copy": copies})
    print(f"recorded {len(copies)} verified copies in {MANIFEST}")
    return 0


def decline(reason: str) -> int:
    if len(reason.strip()) < 15:
        print("REFUSED: a decision not to copy needs its reason written down, not a placeholder")
        return 2
    _write_retention(
        {
            "decision_not_to_copy": {
                "date": str(date.today()),
                "reason": reason.strip(),
                "files_left_single_copy": [f"{f['dataset']}/{f['file']}" for f in at_risk()],
            }
        }
    )
    print(f"recorded the decision not to copy in {MANIFEST}")
    return 0


def report() -> int:
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    ret = man.get("retention", {})
    print("files that cannot be re-fetched:")
    for f in at_risk():
        print(
            f"  {f['dataset']}/{f['file']}  {int(f['bytes'] or 0) / 1e6:.1f} MB  sha256 {str(f['sha256'])[:12]}"
        )
    if ret.get("second_copy"):
        print(f"state: closed -- {len(ret['second_copy'])} verified second copies recorded")
    elif ret.get("decision_not_to_copy"):
        print(f"state: accepted -- {ret['decision_not_to_copy']['reason']}")
    else:
        print(
            "state: open -- neither a second copy nor a decision is recorded. Run with --copy-to DIR or --decline REASON."
        )
    return 0


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Close or formally accept the data-retention exposure."
    )
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--copy-to", type=Path, help="directory to hold a verified second copy")
    g.add_argument("--decline", help="the reason for not making a second copy")
    a = ap.parse_args()
    if a.copy_to:
        sys.exit(copy_to(a.copy_to))
    if a.decline:
        sys.exit(decline(a.decline))
    sys.exit(report())


if __name__ == "__main__":
    main()
