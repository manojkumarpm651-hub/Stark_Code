"""Contract tests for Feasibility 02 and the municipal ledgers.

The functions are tested on small constructed frames, so the tests need neither the network nor
the raw extracts. The things guarded are the ones that would mislead quietly: a system-default
due date read as an agreed term, a persistence statistic that cannot tell stable payers from
random ones, a verdict that does not follow from its own rules, and raw data reaching git.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from shironeko.paths import PROJECT_ROOT, REPORTS

F2 = REPORTS / "b2b7" / "studies" / "feasibility2.json"
VERDICTS = {
    "feasible: a second real invoice-level ledger",
    "feasible with conditions",
    "not feasible",
}


@pytest.fixture(scope="module")
def f2():
    path = PROJECT_ROOT / "scripts" / "studies" / "b2b7_feasibility2.py"
    spec = importlib.util.spec_from_file_location("b2b7_feasibility2", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["b2b7_feasibility2"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def report():
    if not F2.exists():
        pytest.skip("feasibility2.json not present")
    return json.loads(F2.read_text(encoding="utf-8"))


def _la_raw():
    """Three systems, as Los Angeles has: real 30-day terms, a receipt-plus-one default, none."""
    inv = pd.Timestamp("2023-07-03")
    rows = []
    for i in range(30):
        rows.append(
            (
                "V1",
                f"F{i}",
                "FMS",
                inv,
                inv + pd.to_timedelta(30, unit="D"),
                inv + pd.to_timedelta(28, unit="D"),
                "100",
            )
        )
        rows.append(
            (
                "V2",
                f"W{i}",
                "LADWP",
                inv,
                inv + pd.to_timedelta(1, unit="D"),
                inv + pd.to_timedelta(14, unit="D"),
                "50",
            )
        )
        rows.append(("V3", f"N{i}", "FMS", inv, pd.NaT, inv + pd.to_timedelta(20, unit="D"), "75"))
    d = pd.DataFrame(
        rows, columns=["vendor_id", "inv_num", "data_source", "inv_dt", "due_dt", "pay_dt", "amt"]
    )
    return d.astype({"inv_dt": str, "due_dt": str, "pay_dt": str})


def test_a_system_default_due_date_is_not_read_as_terms(f2):
    """D5. LADWP writes receipt + 1 day into the due-date field; taking the column name at its word
    would have reported its invoices as carrying agreed terms."""
    terms = f2.la_terms(_la_raw())
    assert terms["by_system"]["LADWP"]["treated_as"].startswith("no terms")
    assert terms["by_system"]["FMS"]["treated_as"] == "agreed terms"


def test_the_agreed_terms_frame_holds_only_real_terms(f2):
    real = f2.la_frames(_la_raw())["real_terms"]
    assert set(real.invoice_id.str.split("|").str[-1]) == {"FMS"}
    assert not real.invoice_id.str.contains("LADWP").any()
    assert real.due_dt.notna().all()


def test_absurd_due_dates_cannot_reach_the_schema(f2):
    """A due date in 2049 derives terms the schema rejects, and nobody agreed to them."""
    raw = _la_raw()
    raw.loc[0, "due_dt"] = "2049-12-24"
    real = f2.la_frames(raw)["real_terms"]
    t = (pd.to_datetime(real.due_dt) - pd.to_datetime(real.inv_dt)).dt.days
    assert t.between(0, 180).all()


def test_persistence_tells_stable_payers_from_random_ones(f2):
    rng = np.random.default_rng(1)

    def ledger(stable: bool):
        rows = []
        for v in range(80):
            p = rng.uniform(0.02, 0.9)
            for yr in (2022, 2023):
                q = p if stable else rng.uniform(0.02, 0.9)
                for _ in range(15):
                    rows.append((f"V{v}", pd.Timestamp(f"{yr}-03-01"), float(rng.random() < q)))
        return pd.DataFrame(rows, columns=["customer_id", "inv_dt", "late"])

    s, n = f2.persistence(ledger(True)), f2.persistence(ledger(False))
    assert s["holds"] and s["correlation"] > 0.6
    assert not n["holds"] and abs(n["correlation"]) < 0.3


def test_a_name_spanning_two_zips_is_measured_not_ignored(f2):
    raw = pd.DataFrame(
        {
            "vendor_name": ["acme llc", "ACME LLC ", "Beta Co"],
            "vendor_zip": ["70801", "70802", "70803"],
            "invoice_number": ["1", "2", "3"],
            "inv_dt": ["2023-01-01"] * 3,
            "pay_dt": ["2023-01-20"] * 3,
            "amt": ["10", "20", "30"],
        }
    )
    _, note = f2.br_frame(raw)
    assert note["names"] == 2, "names are normalised before counting"
    assert note["names_with_more_than_one_zip"] == 1


def test_every_verdict_follows_from_its_rules(report):
    for k, v in report["sources"].items():
        assert v["verdict"] in VERDICTS, k
        r = v["rules"]
        if v["verdict"].startswith("feasible: a second"):
            assert r["D1_usable"] and r["D2_premise"] and r["D3_model"], k
        if v["verdict"] == "not feasible":
            assert not (r["D1_usable"] and (r["D2_premise"] or r["D3_model"])), k


def test_the_rules_were_fixed_before_the_data(report):
    rules = report["decision_rules"]
    assert "before" in rules["written"]
    assert {"D1_usable_ledger", "D2_premise", "D3_model", "D4_second_ledger", "D5_terms"} <= set(
        rules
    )


def test_no_new_ledger_claims_to_close_f6(report):
    """Every one is a government payer. A study that let them close F-6 would be the project's own
    claim overstated by a convenient source."""
    assert "still open" in report["what_changes"]["f6_commercial_b2b"]
    assert "still open" in report["what_changes"]["s7_whether_chasing_works"]


def test_every_extract_is_checksummed(report):
    for k, v in report.get("acquired", {}).items():
        assert v.get("sha256") and len(v["sha256"]) == 64, k
        assert v.get("licence"), k


def test_raw_extracts_never_reach_git():
    """The standing rule: raw data stays out of the repository, the manifest goes in."""
    root = PROJECT_ROOT.parent
    for name, ignored in (
        ("Project Shironeko/data/raw/b2b7/municipal/la_invoices.csv", True),
        ("Project Shironeko/data/raw/b2b7/municipal/MANIFEST.json", False),
    ):
        rc = subprocess.run(["git", "check-ignore", "-q", name], cwd=root).returncode
        assert (rc == 0) == ignored, name
