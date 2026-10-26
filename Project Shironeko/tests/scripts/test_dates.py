"""Dates the project records about itself: each one the day it claims to be.

Two ways a date went wrong, both found on 26 October 2026. The closure stage pinned the date it
stamped its register with to 7 October, so every later regeneration claimed a day it was not
made on. And the data manifest took each file's download date from its modification time, so
copying or restoring the raw data -- step 17's copy is exactly that -- would have moved every
download to the day of the copy, and the chronology's acquisition dates with it.
"""

from __future__ import annotations

import json
import re
from datetime import date

import pytest
from shironeko.paths import PROJECT_ROOT, RAW_DATA, REPORTS

SCRIPTS = PROJECT_ROOT / "scripts"
TODAY = re.compile(r"\bdate\.today\(\)|\bTimestamp\.today\(\)")


def test_no_stage_stamps_its_register_with_a_date_other_than_today():
    """Whatever a stage writes as 'generated' is today's date, directly or through a name it
    assigned from today's date -- never a constant."""
    for f in sorted(SCRIPTS.rglob("*.py")):
        text = f.read_text(encoding="utf-8")
        # A stage stamps its register in the dictionary it writes; an item assignment fills in
        # someone else's entry (Record 01's inventory), and a dictionary under the key --
        # closure's evidence class -- is not a date
        for m in re.finditer(r"[\"']generated[\"']\s*:\s*+(?!\{)([^,\n]+)", text):
            expr = m.group(1)
            # today's date, or another register's own date read back (Record 01's inventory)
            if TODAY.search(expr) or re.search(r"[\"']generated[\"']", expr):
                continue
            names = re.findall(r"\b([A-Za-z_]\w*)\b", expr)
            assigned = [
                n for n in names if re.search(rf"^\s*{n}\s*=\s*.*{TODAY.pattern}", text, re.M)
            ]
            assert assigned, f"{f.relative_to(PROJECT_ROOT)}: 'generated' is {expr.strip()!r}"


def test_every_register_is_dated_and_none_from_the_future():
    today = str(date.today())
    for f in sorted((REPORTS / "b2b7").rglob("*.json")):
        generated = json.loads(f.read_text(encoding="utf-8")).get("generated")
        assert generated, f"{f.relative_to(REPORTS)} states no date"
        assert date.fromisoformat(generated) and generated <= today, f.relative_to(REPORTS)


def test_a_download_date_is_the_fetch_not_the_last_write():
    """The manifest carries each file's download date forward by its bytes, and the evidence
    folder, which re-hashes every file, records the same day for each."""
    manifest = RAW_DATA / "b2b7" / "MANIFEST.json"
    evidence = PROJECT_ROOT / "evidence" / "verification.json"
    if not manifest.exists() or not evidence.exists():
        pytest.skip("no raw-data manifest on this machine")
    m = json.loads(manifest.read_text(encoding="utf-8"))
    by_hash = {f["sha256"]: f["downloaded"] for ds in m["datasets"].values() for f in ds["files"]}
    for f in json.loads(evidence.read_text(encoding="utf-8"))["files"]:
        assert by_hash.get(f["manifest_sha256"]) == f["downloaded"], f["file"]
        assert f["downloaded"] <= m["generated"]
    source = (SCRIPTS / "data" / "b2b7_data_manifest.py").read_text(encoding="utf-8")
    assert "fetched.get(" in source, "a rebuilt manifest must keep the dates it already holds"
