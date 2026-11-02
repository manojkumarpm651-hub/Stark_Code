"""Contract tests for the Oklahoma fiscal-year back-series (Roadmap 02, phase A2).

Skipped when the series is not downloaded. The point of these is the harmonisation: two
published layouts with different agency keys, payee columns, invoice-date columns and date
formats have to produce one comparable frame, and the ways that goes wrong are all silent --
a date parsed with the wrong format becomes NaT and its row is dropped without complaint.
"""

from __future__ import annotations

import json

import pytest
from shironeko.paths import INTERIM_DATA, RAW_DATA

SERIES = RAW_DATA / "b2b7" / "us_ap_series"
# Guard on the DATA, not the manifest. The manifest is committed -- it is the provenance record
# for 28 checksums -- so testing for it would make CI believe 2.18 GB of git-ignored CSV was
# present and then fail inside pandas. The same mistake in reverse as Audit 02's S-3.
HAVE_SERIES = any(SERIES.glob("ok-fy*.csv"))
pytestmark = pytest.mark.skipif(
    not HAVE_SERIES,
    reason="back-series CSVs not downloaded; the manifest alone is not enough",
)


@pytest.fixture(scope="module")
def series():
    from shironeko.data.loaders import load_ok_series

    return load_ok_series()


@pytest.fixture(scope="module")
def manifest():
    return json.loads((SERIES / "MANIFEST.json").read_text(encoding="utf-8"))


def test_manifest_records_what_was_excluded_and_why(manifest):
    """A span chosen by the data has to say what it left out, or it is just a span."""
    assert {2017, 2018, 2020, 2021, 2022} <= set(manifest["fiscal_years_downloaded"])
    assert "2019" in manifest["fiscal_years_already_held"]
    assert manifest["comparable_years"] == [2017, 2018, 2019, 2020, 2021]
    # Phase A11 fetched FY2008-FY2016 for the long series. They are held and none joins the
    # comparable span: the long series judges them by its own rules, and the manifest says where.
    older = set(range(2008, 2017))
    assert older <= set(manifest["fiscal_years_downloaded"])
    assert not older & set(manifest["comparable_years"])
    assert "long_series.json" in manifest["long_series"]
    for fy in ("2022", "2023", "2024", "2025", "2026", "2027"):
        assert manifest["fiscal_years_excluded"][fy], f"FY{fy} excluded with no reason"
    assert "licence" in manifest["fiscal_years_excluded"]["2025"]
    assert "partial" in manifest["fiscal_years_excluded"]["2023"]
    # FY2022 was downloaded and then disqualified; the reason has to survive in writing
    assert "200,000" in manifest["fiscal_years_excluded"]["2022"]
    assert any(f["fiscal_year"] == 2022 for f in manifest["files"]), "files kept as evidence"


def test_every_downloaded_file_matches_its_expected_size(manifest):
    bad = [f for f in manifest["files"] if f["bytes"] != f["expected_bytes"]]
    assert not bad, f"size mismatch: {[f['file'] for f in bad]}"
    assert all(len(f["sha256"]) == 64 for f in manifest["files"])


def test_series_spans_five_contiguous_complete_fiscal_years(series):
    """Five, not the six first planned: FY2022 was downloaded and then excluded."""
    years = sorted(series.fiscal_year.unique())
    assert years == [2017, 2018, 2019, 2020, 2021]
    assert 2022 not in years, "FY2022 is held on disk but must not be loaded"
    assert len(series) > 4_000_000


def test_both_layouts_produce_the_same_columns(series):
    """The harmonisation is the whole job: a column present for one layout and not the other
    would make every cross-year comparison a comparison of two different things."""
    required = {
        "fiscal_year",
        "agency",
        "vendor",
        "vendor_masked",
        "inv_dt",
        "pay_dt",
        "amt",
        "days",
        "late30",
        "late45",
        "n_lines",
    }
    assert required <= set(series.columns)
    for fy in sorted(series.fiscal_year.unique()):
        s = series[series.fiscal_year == fy]
        for col in required:
            assert s[col].notna().any(), f"FY{fy} has no values at all in {col}"


def test_dates_parsed_in_every_year(series):
    """A wrong date format yields NaT, and NaT rows are dropped. Both layouts must survive."""
    assert series.inv_dt.notna().all()
    assert series.pay_dt.notna().all()
    assert (series.pay_dt >= series.inv_dt).all()
    # each fiscal year's invoices must actually fall in plausible calendar time for it
    for fy in sorted(series.fiscal_year.unique()):
        s = series[series.fiscal_year == fy]
        # a US state fiscal year runs July (fy-1) to June (fy); allow older invoice dates
        assert s.pay_dt.dt.year.between(fy - 2, fy + 1).mean() > 0.95, f"FY{fy} payment dates stray"


def test_the_layout_boundary_is_not_a_volume_cliff(series):
    """FY2022, FY2023 and FY2024 were excluded for partial months. Whatever remains must not
    have a cliff of that kind, or the series is not comparable either."""
    counts = series.fiscal_year.value_counts().sort_index()
    smallest, largest = counts.min(), counts.max()
    assert smallest / largest > 0.5, f"volume varies too much across years: {counts.to_dict()}"


def test_withheld_payees_do_not_fuse_in_any_year(series):
    """The D-1 fix has to hold across the whole series, not just the year it was found in."""
    masked = series[series.vendor_masked]
    assert len(masked) > 0
    assert masked.vendor.nunique() == len(masked)
    biggest = series.vendor.value_counts().iloc[0] / len(series)
    assert biggest < 0.05, f"largest payer key holds {biggest:.1%} of invoices"


def test_cleaning_ledger_is_per_year(series):
    ledger = series.attrs.get("cleaning") or {}
    assert set(ledger) == {"2017", "2018", "2019", "2020", "2021"}
    for fy, rec in ledger.items():
        assert rec["payment_lines"] > rec["invoices_kept"] > 0, fy
        assert "payee_name_withheld" in rec
    # the out-of-range source dates are counted, not silently dropped
    assert sum(v for rec in ledger.values() for k, v in rec.items() if "unrepresentable" in k) > 0


def test_cache_round_trips(series):
    """The parquet cache must carry the same frame, or a second run silently analyses a
    different dataset from the first."""
    from shironeko.data.loaders import load_ok_series

    assert (INTERIM_DATA / "ok_series.parquet").exists()
    again = load_ok_series()
    assert len(again) == len(series)
    assert sorted(again.fiscal_year.unique()) == sorted(series.fiscal_year.unique())
    assert again.late45.mean() == pytest.approx(series.late45.mean())
