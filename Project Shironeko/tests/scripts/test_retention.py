"""Contract tests for step 17's retention mechanism.

Run against a temporary manifest and stand-in files, never the real ones: exercising --copy-to on
the real manifest would record a backup the owner did not choose, which is precisely the decision
this mechanism exists to leave with them.

The properties worth guarding are the refusals. A copy is only a backup if it matches what the
results were computed from, so a corrupt source must not be duplicated, a copy that does not
verify must not be recorded, and a decision not to copy must carry a reason rather than a
placeholder.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys

import pytest
from shironeko.paths import PROJECT_ROOT


@pytest.fixture
def ret(tmp_path, monkeypatch):
    path = PROJECT_ROOT / "scripts" / "data" / "b2b7_retention.py"
    spec = importlib.util.spec_from_file_location("b2b7_retention", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_retention"] = mod
    spec.loader.exec_module(mod)

    raw = tmp_path / "raw"
    (raw / "uk_ppr").mkdir(parents=True)
    src = raw / "uk_ppr" / "register.csv"
    src.write_bytes(b"company,pct_late\nA,20\nB,35\n")
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    manifest = raw / "MANIFEST.json"
    manifest.write_text(
        json.dumps(
            {
                "datasets": {
                    "uk_ppr": {
                        "files": [
                            {"file": "register.csv", "sha256": digest, "bytes": src.stat().st_size}
                        ]
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(mod, "RAW", raw)
    monkeypatch.setattr(mod, "MANIFEST", manifest)
    monkeypatch.setattr(
        mod,
        "at_risk",
        lambda: [
            {
                "dataset": "uk_ppr",
                "file": "register.csv",
                "source": src,
                "sha256": digest,
                "bytes": src.stat().st_size,
            }
        ],
    )
    mod._src, mod._manifest = src, manifest
    return mod


def _retention(mod) -> dict:
    return json.loads(mod._manifest.read_text(encoding="utf-8")).get("retention", {})


def test_a_verified_copy_is_recorded(ret, tmp_path):
    assert ret.copy_to(tmp_path / "backup") == 0
    rec = _retention(ret)["second_copy"]
    assert len(rec) == 1 and rec[0]["verified"] is True
    assert (tmp_path / "backup" / "uk_ppr" / "register.csv").exists()


def test_a_corrupt_source_is_not_duplicated(ret, tmp_path):
    """Copying a file that no longer matches its recorded checksum would turn one corruption
    into two and call the second one a backup."""
    ret._src.write_bytes(b"tampered")
    assert ret.copy_to(tmp_path / "backup") != 0
    assert not _retention(ret).get("second_copy")
    assert not (tmp_path / "backup" / "uk_ppr" / "register.csv").exists()


def test_a_decision_needs_a_reason(ret):
    assert ret.decline("no") != 0, "a placeholder is not a reason"
    assert not _retention(ret).get("decision_not_to_copy")
    assert ret.decline("the owner keeps an offline archive and accepts the single local copy") == 0
    d = _retention(ret)["decision_not_to_copy"]
    assert d["reason"].startswith("the owner keeps") and d["files_left_single_copy"]


def test_the_record_survives_a_manifest_rebuild():
    """The manifest generator rebuilds everything it measures from disk; the retention record is
    a decision, not a measurement, so the generator must carry it forward rather than drop it."""
    src = (PROJECT_ROOT / "scripts" / "data" / "b2b7_data_manifest.py").read_text(encoding="utf-8")
    assert 'get("retention")' in src and 'manifest["retention"]' in src
