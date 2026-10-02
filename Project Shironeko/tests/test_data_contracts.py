"""Data-contract tests. Skipped when the raw data is not present (it is git-ignored)."""

from __future__ import annotations

import pytest
from shironeko.paths import RAW_DATA

RAW = RAW_DATA / "b2b7"
HAVE_IBM = (RAW / "ibm_ar" / "WA_Fn-UseC_-Accounts-Receivable.csv").exists()
HAVE_UK = (RAW / "uk_ppr" / "uk-payment-practices-reports.csv").exists()
HAVE_OK = (RAW / "us_ap" / "ok-vendor-payments-fy2019-q1.csv").exists()


@pytest.mark.skipif(not HAVE_IBM, reason="IBM raw data not downloaded")
def test_ibm_loads_and_validates():
    from shironeko.data.loaders import load_ibm

    df = load_ibm()
    assert len(df) == 2466
    assert df.customerID.nunique() == 100


@pytest.mark.skipif(not HAVE_UK, reason="UK raw data not downloaded")
def test_uk_loads_and_validates():
    from shironeko.data.loaders import load_uk

    df = load_uk()
    assert len(df) > 100_000
    assert df.pct_late.between(0, 100).all()
    assert (df.groupby("cnum")["report_no"].diff().dropna() == 1).all()


@pytest.mark.skipif(not HAVE_OK, reason="Oklahoma raw data not downloaded")
def test_ok_loads_and_validates():
    from shironeko.data.loaders import load_ok

    n_lines, inv = load_ok()
    assert n_lines > 1_000_000
    assert len(inv) > 800_000
    assert (inv.pay_dt >= inv.inv_dt).all()


@pytest.mark.skipif(not HAVE_OK, reason="Oklahoma raw data not downloaded")
def test_ok_withheld_payee_names_do_not_fuse_into_one_payer():
    """Oklahoma masks 31 % of payee names. Keyed on the name as published they would form a
    single pseudo-payer nineteen times larger than the next, and every masked invoice would
    inherit a history averaged over unrelated payees."""
    from shironeko.data.loaders import load_ok

    _, inv = load_ok()
    assert inv.vendor_masked.sum() > 0, "the masking flag must be populated"
    # each withheld payee is its own unknown: one key per invoice, so history can never form
    masked = inv[inv.vendor_masked]
    assert masked.vendor.nunique() == len(masked)
    assert not masked.vendor.str.contains("PROTECTED", case=False).any()
    # and no single key may dominate the ledger
    biggest = inv.vendor.value_counts().iloc[0] / len(inv)
    assert biggest < 0.05, f"largest payer key holds {biggest:.1%} of invoices"


HAVE_AU = (RAW / "au_ptrs" / "19082026-Payment-Times-Reports-Register.xlsx").exists()


@pytest.mark.skipif(not HAVE_AU, reason="Australian register not downloaded")
def test_au_loads_and_validates():
    from shironeko.data.loaders import load_au

    df = load_au()
    assert len(df) > 80_000
    assert df.scheme.isin(["historical", "standard"]).all()
    assert (df.groupby("abn")["report_no"].diff().dropna() == 1).all()
