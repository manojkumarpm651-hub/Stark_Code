"""Shared fixtures for the operating cycle's tests: a generated ledger, exported as a team would.

The generator knows every invoice's future; an export taken on a day does not. ``exporter`` writes
the ledger as it would have been exported on a given day, under a stranger's column names, with
the mapping a team would have corrected. ``cycle_run`` runs the tool twice on it, a month apart,
into a store outside the repository, and is shared because a cycle trains a model.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from shironeko.synth.ledger import LedgerParams, as_exported, generate_ledger

EXPORT_NAMES = {
    "invoice_id": "Document No",
    "customer_id": "Account No",
    "inv_dt": "Invoice Date",
    "due_dt": "Net Due Date",
    "amount": "Gross Amount",
    "pay_dt": "Clearing Date",
    "disputed": "Dispute Flag",
    "written_off": "Written Off",
}
FIRST, SECOND = "2024-12-31", "2025-01-31"


@pytest.fixture(scope="session")
def generated():
    inv, _, _ = generate_ledger(LedgerParams(n_customers=100, months=18, seed=11))
    return inv


@pytest.fixture(scope="session")
def exporter(generated, tmp_path_factory):
    """exporter(day, name=None, transform=None) -> (export path, mapping path)."""
    root = tmp_path_factory.mktemp("exports")
    mapping = root / "mapping.json"
    mapping.write_text(
        json.dumps({"mapping": {v: k for k, v in EXPORT_NAMES.items()}}), encoding="utf-8"
    )

    def write(day: str, *, name: str | None = None, transform=None) -> tuple[Path, Path]:
        e = as_exported(generated, day).rename(columns=EXPORT_NAMES)[list(EXPORT_NAMES.values())]
        if transform is not None:
            e = transform(e)
        f = root / (name or f"export_{day}.csv")
        e.to_csv(f, index=False)
        return f, mapping

    return write


@pytest.fixture(scope="session")
def cycle_run(exporter, tmp_path_factory):
    """Two cycles a month apart on the generated ledger, in one store."""
    from shironeko.cycle import run_cycle

    store = tmp_path_factory.mktemp("cycle_run") / "store"
    exports, reports = [], []
    for day in (FIRST, SECOND):
        f, mapping = exporter(day)
        exports.append(f)
        reports.append(run_cycle(f, mapping, store))
    return SimpleNamespace(store=store, exports=exports, mapping=mapping, reports=reports)
