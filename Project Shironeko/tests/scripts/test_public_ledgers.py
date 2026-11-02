"""Step 53's study holds: every public ledger held is evaluated or says why, every lead over
sorting by size carries its interval and 'ahead' means the interval clears zero, and a ledger
whose two dates are one date is refused for that reason -- not for the symptom the split reports.

The last is the test the study's first run lacked: Connecticut was refused for 'too little on one
side of the split', which was true and explained nothing. Its invoice date is its payment date.
"""

from __future__ import annotations

import importlib.util
import json
import sys

import pandas as pd
import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

OUT = REPORTS / "b2b7" / "studies" / "public_ledgers.json"
RAW = PROJECT_ROOT / "data" / "raw" / "b2b7"


@pytest.fixture(scope="module")
def study():
    """Import scripts/studies/b2b7_public_ledgers.py by path; it is a script, not a module."""
    path = PROJECT_ROOT / "scripts" / "studies" / "b2b7_public_ledgers.py"
    spec = importlib.util.spec_from_file_location("b2b7_public_ledgers", path)
    m = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_public_ledgers"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def reg():
    if not OUT.exists():
        pytest.skip("public_ledgers.json has not been generated")
    return json.loads(OUT.read_text(encoding="utf-8"))


def _datasets(folder: str) -> set[str]:
    p = RAW / folder / "MANIFEST.json"
    return (
        set(json.loads(p.read_text(encoding="utf-8")).get("datasets", {})) if p.exists() else set()
    )


def test_every_public_ledger_held_is_evaluated_or_says_why(reg):
    held = {"oklahoma"} | _datasets("municipal") | _datasets("open_ledgers")
    assert held <= set(reg["ledgers"]), f"held but never run: {sorted(held - set(reg['ledgers']))}"
    for key, v in reg["ledgers"].items():
        if not v.get("evaluated"):
            assert v.get("refused"), f"{key} was not evaluated and does not say why"
            continue
        for part in ("late_invoices_found", "late_value_reached"):
            x = v["lead_over_size"][part]
            lo, hi = x["interval_95"]
            assert lo <= hi, (key, part)
            assert x["excludes_zero"] == (lo > 0 or hi < 0), (key, part)
    assert reg["not_evaluated"] == {
        k: v["refused"] for k, v in reg["ledgers"].items() if not v.get("evaluated")
    }


def test_the_counts_are_the_ledgers_own_intervals(reg):
    assert reg["evaluations"] == len(reg["ledgers"])
    assert reg["held"] == sum(not v.get("same_ledger_as") for v in reg["ledgers"].values()), (
        "a ledger run twice is one ledger"
    )
    done = {k: v for k, v in reg["ledgers"].items() if v.get("evaluated")}
    for part, c in reg["counts"].items():
        assert c["ledgers"] == len(done)
        ahead = [
            k
            for k, v in done.items()
            if v["lead_over_size"][part]["excludes_zero"] and v["lead_over_size"][part]["lead"] > 0
        ]
        behind = [
            k
            for k, v in done.items()
            if v["lead_over_size"][part]["excludes_zero"] and v["lead_over_size"][part]["lead"] < 0
        ]
        assert c["model_ahead_interval_clear"] == len(ahead), part
        assert c["size_ahead_interval_clear"] == len(behind), part


def _same_day_export(n: int = 900) -> pd.DataFrame:
    days = pd.date_range("2023-01-02", periods=n, freq="D")
    return pd.DataFrame(
        {
            "invoice_id": [f"INV-{i:05d}" for i in range(n)],
            "customer_id": [f"C{i % 40:03d}" for i in range(n)],
            "inv_dt": days.strftime("%Y-%m-%d"),
            "pay_dt": days.strftime("%Y-%m-%d"),
            "amount": [f"{100 + (i * 37) % 900}.00" for i in range(n)],
        }
    )


def test_a_ledger_whose_two_dates_are_one_date_is_refused_for_that_reason(study):
    tool = study._tool()
    spec = {
        "export": _same_day_export(),
        "mapping": study.MAPPING,
        "net_terms": study.NET_TERMS,
        "name": "a ledger whose invoice date is its payment date",
        "terms": "declared: 30 days",
    }
    r = study.evaluate_one(tool, "synthetic", spec)
    assert r["evaluated"] is False
    assert r["same_day_share"] == 1.0
    assert "publishes no lateness" in r["refused"], r["refused"]
    assert "split" not in r["refused"], "refused for the symptom, not the cause"
    assert "source_check" not in r, "only a ledger whose publisher was asked carries a check"


def test_connecticut_carries_the_question_its_publisher_answered(reg):
    ct = reg["ledgers"].get("ct")
    if ct is None:
        pytest.skip("Connecticut's extract is not held here")
    assert ct["evaluated"] is False and ct["same_day_share"] >= 0.95
    check = ct["source_check"]
    assert check["lines"] > 0
    assert check["lines_whose_invoice_date_differs_from_the_payment_date"] == 0
    assert ct["same_day_invoices"] <= ct["paid_invoices"]
    extract = ct["extract_check"]
    assert extract["of_which_paid_in_several_lines"] == extract["dates_differ"], (
        "every invoice with two dates is one the grouping gave them"
    )


def test_every_evaluated_ledger_carries_dates_that_differ(reg):
    for key, v in reg["ledgers"].items():
        if v.get("evaluated"):
            assert v["same_day_share"] < 0.95, key
