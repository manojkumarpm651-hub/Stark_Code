"""Step 54's long series holds: the year-at-a-time loader gives the frozen loader's rows for the
held years, a file whose header matches no held layout is refused, each rule can fail a year, and
the five-year span every published figure rests on is untouched.

The first test is what lets the long series exist at all without changing loaders.py, which the
window's design fingerprinted: two loaders with one set of rules is a drift waiting to happen,
unless something fails the moment they disagree.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from shironeko.data import long_series as ls
from shironeko.paths import REPORTS

LONG = REPORTS / "b2b7" / "studies" / "long_series.json"
KEY = ["fiscal_year", "bu", "voucher"]
CC = "Creative Commons Attribution"


def _held_years_on_disk() -> bool:
    try:
        return all(ls.year_files(fy) for fy in ls.HELD_YEARS)
    except (FileNotFoundError, ValueError):
        return False


def test_the_long_loader_gives_the_frozen_loaders_rows_for_the_held_years():
    if not (ls.SERIES / "MANIFEST.json").exists() or not _held_years_on_disk():
        pytest.skip("the Oklahoma series is not held here")
    from shironeko.data.loaders import load_ok_series

    frozen = load_ok_series(validate=False)
    long = ls.load_ok_long_series(ls.HELD_YEARS, validate=False)
    cols = list(frozen.columns)
    assert set(cols) <= set(long.columns)
    a = long[cols].sort_values(KEY).reset_index(drop=True)
    b = frozen.sort_values(KEY).reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b, check_dtype=False)


def _with_withheld_payees(n: int = 4000, seed: int = 7) -> pd.DataFrame:
    """Invoices over two years, a third of them under a withheld payee keyed to its own invoice."""
    rng = np.random.default_rng(seed)
    inv_dt = pd.Timestamp("2019-07-01") + pd.to_timedelta(rng.integers(0, 700, n), unit="D")
    days = rng.integers(0, 120, n)
    masked = rng.random(n) < 0.3
    named = [f"V{i:03d}" for i in rng.integers(0, 150, n)]
    return pd.DataFrame(
        {
            "fiscal_year": 2020,
            "agency": [f"A{i}" for i in rng.integers(0, 12, n)],
            "vendor": [
                f"MASKED:2020:{i:05d}:{i:08d}" if m else v
                for i, (m, v) in enumerate(zip(masked, named, strict=True))
            ],
            "vendor_masked": masked,
            "inv_dt": inv_dt,
            "pay_dt": inv_dt + pd.to_timedelta(days, unit="D"),
            "days": days,
            "late45": (days > 45).astype(int),
        }
    )


def test_the_long_history_is_attach_historys_own():
    """Leaving withheld payees out of the payee grid changes its size and nothing else."""
    from shironeko.features.history import attach_history

    inv = _with_withheld_payees()
    pd.testing.assert_frame_equal(ls.attach_long_history(inv), attach_history(inv))


def test_the_long_history_is_attach_historys_own_on_a_real_year():
    if not (ls.CACHE / "fy2019.parquet").exists():
        pytest.skip("no cached year of the series here")
    from shironeko.features.history import attach_history

    inv = ls.load_ok_year(2019)[0]
    cols = ["agency", "vendor", "vendor_masked", "inv_dt", "pay_dt", "amt", "days", "late45"]
    pd.testing.assert_frame_equal(ls.attach_long_history(inv[cols]), attach_history(inv[cols]))


def test_a_file_whose_header_matches_no_held_layout_is_refused(tmp_path, monkeypatch):
    ref = tmp_path / "reference.csv"
    ref.write_text("BUSINESS_UNIT,VOUCHER_ID,PYMNT_AMT\n01000,1,2.5\n", encoding="latin-1")
    monkeypatch.setattr(ls, "REFERENCE_FILE", {"quarterly_29col": ref})
    same = tmp_path / "same.csv"
    same.write_text("BUSINESS_UNIT,VOUCHER_ID,PYMNT_AMT\n01000,2,3.5\n", encoding="latin-1")
    damaged = tmp_path / "damaged.csv"
    damaged.write_text("Z,VOUCHER_ID,PYMNT_AMT\n01000,3,4.5\n", encoding="latin-1")
    reordered = tmp_path / "reordered.csv"
    reordered.write_text("VOUCHER_ID,BUSINESS_UNIT,PYMNT_AMT\n4,01000,5.5\n", encoding="latin-1")
    assert ls.layout_of(same) == "quarterly_29col"
    assert ls.layout_of(damaged) is None
    assert ls.layout_of(reordered) is None, "column for column, not a set of names"


def _year(fy: int = 2015, per_month: int = 100_000) -> dict:
    start = pd.Period(f"{fy - 1}-07", "M")
    months = {str(start + i): per_month for i in range(12)}
    lines = sum(months.values())
    return {
        "cleaning": {
            "payment_lines": lines,
            "invoices_kept": lines // 2,
            "dropped_non_regular_voucher": lines // 100,
            "payee_name_withheld": lines // 4,
            "dropped_cancelled": lines // 100,
        },
        "inspection": {
            "payment_lines_by_month": months,
            "rows_by_file": {"q1": 300_011, "q2": 299_987, "q3": 300_042, "q4": 299_960},
        },
    }


def _decide(
    record: dict, *, licence: str = CC, elsewhere: set[int] = frozenset(), unread: bool = False
) -> dict:
    layouts = {
        f: (None if unread and f == "q4" else "quarterly_29col")
        for f in record["inspection"]["rows_by_file"]
    }
    return ls.comparability(2015, record, licence, layouts, elsewhere)


def test_comparability_fails_a_stub_month_a_capped_file_and_another_population():
    assert _decide(_year())["passes"], "a whole, uncapped year of regular vouchers passes"

    stub = _year()
    stub["inspection"]["payment_lines_by_month"]["2015-03"] = 2_000
    assert _decide(stub)["failed"] == ["complete"]

    empty = _year()
    del empty["inspection"]["payment_lines_by_month"]["2014-08"]
    assert "complete" in _decide(empty)["failed"]

    round_cap = _year()
    round_cap["inspection"]["rows_by_file"]["q2"] = 300_000
    r = _decide(round_cap)
    assert r["failed"] == ["not_capped"] and not r["passes_as_fixed"]

    # the amendment: a count two files share to the row is a cap, round or not
    shared = _year()
    shared["inspection"]["rows_by_file"].update(q1=311_073, q3=311_073)
    r = _decide(shared)
    assert r["failed"] == ["not_capped"] and r["passes_as_fixed"], "the rule as fixed missed it"
    r = _decide(_year(), elsewhere={300_042})
    assert r["failed"] == ["not_capped"], "a count held by a file of another year is a cap too"

    other = _year()
    other["cleaning"]["dropped_non_regular_voucher"] = int(0.3 * other["cleaning"]["payment_lines"])
    assert _decide(other)["failed"] == ["same_population"]

    assert _decide(_year(), licence="")["failed"] == ["licence"]


def test_a_year_that_cannot_be_read_is_decided_and_not_passed():
    r = _decide(_year(), unread=True)
    assert r["passes"] is False and r["checks"]["layout"] is False
    assert r["unread_files"] == ["q4"]
    assert {"complete", "not_capped", "same_population"} <= set(r["not_measured"])
    r = ls.comparability(2015, None, CC, {"q1": "quarterly_29col"})
    assert r["passes"] is False, "a year with no record of its lines is never passed"


def test_the_rules_were_fixed_first_and_every_year_is_decided():
    if not LONG.exists():
        pytest.skip("long_series.json has not been generated")
    reg = json.loads(LONG.read_text(encoding="utf-8"))
    assert reg["rules"] == ls.RULES
    assert reg["amendments"] == ls.AMENDMENTS
    assert all(a["after_reading"] for a in reg["amendments"].values()), "an amendment says when"
    decided = {c["fiscal_year"]: c for c in reg["comparability"]}
    assert set(decided) == set(ls.LONG_YEARS)
    assert reg["series_years"] == sorted(fy for fy, c in decided.items() if c["passes"])


def test_the_five_year_span_is_unchanged():
    path = ls.SERIES / "MANIFEST.json"
    if not path.exists():
        pytest.skip("the series manifest is not held here")
    man = json.loads(path.read_text(encoding="utf-8"))
    assert man["comparable_years"] == list(ls.HELD_YEARS)
    assert not any(f.get("layout") == "unread" for f in man["files"]), "every file's layout is read"
