"""The cycle store (C-8): sealed records, one cycle per export, outcomes joined only once mature."""

from __future__ import annotations

import json

import pandas as pd
import pytest
from shironeko.cycles import (
    CycleStore,
    DuplicateExportError,
    SealedCycleError,
    StoreError,
    sha256_of,
)
from shironeko.paths import PROJECT_ROOT


def _export(tmp_path, name="export.csv", body="a,b\n1,2\n"):
    f = tmp_path / name
    f.write_text(body, encoding="utf-8")
    return f


def _ledger() -> pd.DataFrame:
    """Three invoices: A paid late, B never paid, C paid on time."""
    return pd.DataFrame(
        {
            "invoice_id": ["A", "B", "C"],
            "customer_id": ["P1", "P1", "P2"],
            "inv_dt": pd.to_datetime(["2024-12-11", "2025-01-30", "2025-01-02"]),
            "due_dt": pd.to_datetime(["2025-01-10", "2025-03-01", "2025-02-01"]),
            "pay_dt": pd.to_datetime(["2025-01-20", None, "2025-01-30"]),
            "written_off": 0,
            "disputed": 0,
            "amount": [100.0, 200.0, 300.0],
        }
    )


def _seal(store, as_of, export, rows=("A", "B", "C")):
    c = store.begin(pd.Timestamp(as_of), export)
    c.record({"action": "score"}, None, "model", None)
    lst = pd.DataFrame(
        {
            "rank": range(1, len(rows) + 1),
            "invoice_id": list(rows),
            "customer_id": "P",
            "p_late": 0.5,
        }
    )
    c.save_list(lst)
    return c, c.close()


def test_a_cycle_records_its_ledger_digest_model_and_decision(cycle_run):
    store = CycleStore(cycle_run.store)
    recs = store.cycles()
    assert len(recs) == 2
    first = recs[0]
    assert first["sealed"] is True
    assert first["ledger_sha256"] == sha256_of(cycle_run.exports[0])
    assert first["model_id"].startswith("trees ")
    assert first["calibrator_cohort"]
    assert first["decision"]["action"] == "train"
    assert recs[1]["decision"]["action"] in ("score", "recalibrate", "retrain")
    assert (cycle_run.store / "cycles" / first["cycle_id"] / "list.parquet").exists()


def test_a_closed_cycle_is_never_rewritten(tmp_path):
    store = CycleStore(tmp_path / "store")
    cycle, rec = _seal(store, "2025-01-31", _export(tmp_path))
    written = (store.root / "cycles" / rec["cycle_id"] / "cycle.json").read_text(encoding="utf-8")
    with pytest.raises(SealedCycleError):
        cycle.record({"action": "retrain"}, None, "other", None)
    with pytest.raises(SealedCycleError):
        cycle.save_list(pd.DataFrame({"rank": [1]}))
    with pytest.raises(SealedCycleError):
        cycle.close()
    assert (store.root / "cycles" / rec["cycle_id"] / "cycle.json").read_text(
        encoding="utf-8"
    ) == written


def test_the_stores_cached_records_are_what_a_fresh_read_finds(tmp_path):
    """cycles() reads the sealed records once (23 October 2026); it must answer as re-reading the
    disk every time did -- a new cycle seen at once, and nothing a caller edits kept."""
    store = CycleStore(tmp_path / "store")
    assert store.cycles() == []
    _seal(store, "2025-01-31", _export(tmp_path, "a.csv"))
    given = store.cycles()
    given[0]["decision"]["action"] = "edited by a caller"
    given.clear()
    assert store.cycles()[0]["decision"] == {"action": "score"}
    _seal(store, "2025-02-28", _export(tmp_path, "b.csv", "a,b\n3,4\n"))
    assert [r["as_of"] for r in store.cycles()] == ["2025-01-31", "2025-02-28"]
    assert store.cycles() == CycleStore(tmp_path / "store").cycles()


def test_past_lists_join_to_outcomes_only_once_mature(tmp_path):
    store = CycleStore(tmp_path / "store")
    _seal(store, "2025-01-31", _export(tmp_path))
    ledger = _ledger()

    early = store.join_outcomes(ledger, 30, as_of=pd.Timestamp("2025-02-15")).set_index(
        "invoice_id"
    )
    assert early.loc["A", "outcome"] == "late", "A is 30 days past due and was paid late"
    assert early.loc["B", "outcome"] == "unknown", "B is inside its horizon: unknown, not on time"
    assert early.loc["C", "outcome"] == "unknown", "C has paid, but the horizon has not passed"

    later = store.join_outcomes(ledger, 30, as_of=pd.Timestamp("2025-04-15")).set_index(
        "invoice_id"
    )
    assert later.loc["B", "outcome"] == "late", (
        "still unpaid past the horizon is itself the outcome"
    )
    assert later.loc["C", "outcome"] == "paid"


def test_the_store_refuses_a_root_inside_the_repository():
    target = PROJECT_ROOT / "anything"
    with pytest.raises(StoreError, match="inside the repository"):
        CycleStore(target)
    assert not target.exists(), "a refused store leaves nothing behind"


def test_the_same_export_twice_is_refused(tmp_path):
    store = CycleStore(tmp_path / "store")
    export = _export(tmp_path)
    _, rec = _seal(store, "2025-01-31", export)
    record = store.root / "cycles" / rec["cycle_id"] / "cycle.json"
    before = record.read_text(encoding="utf-8")
    with pytest.raises(DuplicateExportError) as e:
        store.begin(pd.Timestamp("2025-02-28"), export)
    assert e.value.cycle_id == rec["cycle_id"]
    assert record.read_text(encoding="utf-8") == before
    assert len(store.cycles()) == 1


def test_lists_past_retention_are_pruned_once_their_outcomes_join(tmp_path):
    store = CycleStore(tmp_path / "store")
    assert store.value("retention_days") == 730
    _, rec = _seal(store, "2023-01-31", _export(tmp_path), rows=("A", "C"))
    d = store.root / "cycles" / rec["cycle_id"]
    ledger = _ledger()
    long_after = pd.Timestamp("2025-04-01")  # past C's horizon, and 791 days on

    assert store.prune(long_after) == [], "not before its outcomes have joined"
    assert (d / "list.parquet").exists()

    store.join_outcomes(ledger, 30, as_of=long_after)
    assert json.loads((d / "joined.json").read_text(encoding="utf-8"))["rows"] == 2
    assert store.prune(pd.Timestamp("2024-12-01")) == [], "and not inside the retention period"
    assert store.prune(long_after) == [rec["cycle_id"]]
    assert not (d / "list.parquet").exists()
    assert (d / "cycle.json").exists(), "the record outlives the list"


def test_a_second_cycle_on_a_busy_store_is_refused(tmp_path, exporter):
    """FL-19. A cycle holds the store from its start until it is sealed or fails: a second one
    meanwhile is refused, naming the first, and once the first is done the second runs."""
    from shironeko.cycle import run_cycle
    from shironeko.cycles import LOCK_FILE, StoreBusyError

    store = CycleStore(tmp_path / "store")
    f, mapping = exporter("2024-12-31", name="busy.csv")
    with store.lock("the cycle on first.csv"):
        assert (store.root / LOCK_FILE).exists()
        assert store.lock_holder()["cycle"] == "the cycle on first.csv"
        with pytest.raises(StoreBusyError, match="first.csv"):
            run_cycle(f, mapping, store.root)
    assert store.lock_holder() is None
    report = run_cycle(f, mapping, store.root)
    assert report.status in ("list written", "cannot train yet")
    assert store.lock_holder() is None  # released however the cycle ended


def test_a_lock_older_than_a_day_is_reported_as_stale_and_never_cleared(tmp_path):
    from shironeko.cycles import LOCK_FILE, StoreBusyError

    store = CycleStore(tmp_path / "store")
    (store.root / LOCK_FILE).write_text(
        json.dumps({"cycle": "a run that stopped", "since": "2026-01-01T00:00:00+00:00"}),
        encoding="utf-8",
    )
    assert store.lock_holder()["stale"]
    with pytest.raises(StoreBusyError, match="stale"), store.lock("another"):
        pass
    assert (store.root / LOCK_FILE).exists()
