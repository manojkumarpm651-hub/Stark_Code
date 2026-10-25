# ruff: noqa: E501
"""Build the committed real-data fixture that lets CI test the real path.

Roadmap 02 phase A3, step 8. Audit 02 (S-3) found that none of the real-data tests runs in
continuous integration, because the raw data is git-ignored, so a green badge covers the
synthetic and document tests and nothing else. A loader regression on real data is invisible
until someone runs the pipeline by hand.

This cuts a small fixture out of the real Oklahoma ledger through the real loader, so what CI
exercises is the same code path, on the same shape of data, with real distributions:

  * one fiscal year (FY2019), a contiguous window, so history features have something to read
  * payee and agency identifiers replaced by a salted hash. Oklahoma is Creative Commons
    Attribution and the names could be republished, but a fixture does not need them: hashing
    keeps the grouping behaviour the history features depend on while putting no payee names
    into the repository. The withheld-payee flag survives, so the D-1 invariant stays testable.
  * amounts rounded to the nearest cent and dates kept as they are, because the label and every
    rate-like metric depend on them
  * parquet, deterministic, and its own sha256 recorded so a silent change to the fixture
    cannot quietly move the metric floor

    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/build_ci_fixture.py"
"""

from __future__ import annotations

import hashlib
import json
from datetime import date

import numpy as np
import pandas as pd
from shironeko.data.loaders import load_ok
from shironeko.paths import PARQUET_COMPRESSION, PROJECT_ROOT

OUT = PROJECT_ROOT / "tests" / "fixtures"
PARQUET = OUT / "ok_fy2019_sample.parquet"
META = OUT / "ok_fy2019_sample.json"
# a window long enough for history to accumulate, short enough to commit
WINDOW = ("2018-10-01", "2019-03-31")
TARGET_PAYEES = 2500
SALT = b"shironeko-ci-fixture-v1"
SEED = 42


def hashed(series: pd.Series, prefix: str) -> pd.Series:
    """Stable short id per distinct value. Salted, so it is not reversible by rainbow table."""
    uniq = {
        v: f"{prefix}{hashlib.sha256(SALT + str(v).encode()).hexdigest()[:10]}"
        for v in series.unique()
    }
    return series.map(uniq)


def main() -> None:
    _, inv = load_ok()
    win = inv[(inv.inv_dt >= WINDOW[0]) & (inv.inv_dt <= WINDOW[1])].copy()

    # keep whole payees rather than random rows: sampling rows would shred the history the
    # features exist to read, and the fixture would test a distribution that never occurs
    rng = np.random.default_rng(SEED)
    real = win.loc[~win.vendor_masked, "vendor"].value_counts()
    eligible = real[real >= 4].index.to_numpy()
    chosen = set(rng.choice(eligible, size=min(TARGET_PAYEES, len(eligible)), replace=False))
    keep = win.vendor.isin(chosen) | win.vendor_masked
    fx = win[keep].copy()
    # hold the withheld share near the real one without letting them dominate the fixture
    masked_cap = int(0.33 * len(fx[~fx.vendor_masked]) / (1 - 0.33))
    masked_rows = fx[fx.vendor_masked]
    if len(masked_rows) > masked_cap:
        drop = masked_rows.sample(n=len(masked_rows) - masked_cap, random_state=SEED).index
        fx = fx.drop(index=drop)

    fx["vendor"] = hashed(fx.vendor, "V")
    fx["agency"] = hashed(fx.agency, "A")
    fx["acct"] = hashed(fx.acct.astype(str), "C")
    fx = fx.drop(columns=[c for c in ("bu", "voucher") if c in fx.columns])
    fx["amt"] = fx.amt.round(2)
    fx = fx.sort_values(["inv_dt", "vendor"]).reset_index(drop=True)

    OUT.mkdir(parents=True, exist_ok=True)
    fx.to_parquet(PARQUET, index=False, compression=PARQUET_COMPRESSION)
    digest = hashlib.sha256(PARQUET.read_bytes()).hexdigest()

    meta = {
        "generated": str(date.today()),
        "what": "A real-data fixture so CI exercises the loader, feature and model path rather than only synthetic data (Audit 02, S-3).",
        "derived_from": "State of Oklahoma vendor payments FY2019, via shironeko.data.loaders.load_ok",
        "attribution": "State of Oklahoma vendor payments, Office of Management and Enterprise Services, licensed Creative Commons Attribution.",
        "anonymisation": "Payee, agency and account identifiers are salted sha256 hashes truncated to 10 characters. No payee name is committed. Dates, amounts and the withheld-payee flag are unchanged, because the label and every rate depend on them.",
        "window": {"from": WINDOW[0], "to": WINDOW[1]},
        "rows": int(len(fx)),
        "payees": int(fx.loc[~fx.vendor_masked, "vendor"].nunique()),
        "agencies": int(fx.agency.nunique()),
        "withheld_payee_share": round(float(fx.vendor_masked.mean()), 4),
        "late45_rate": round(float(fx.late45.mean()), 4),
        "late30_rate": round(float(fx.late30.mean()), 4),
        "days_median": float(fx.days.median()),
        "inv_dt_range": [str(fx.inv_dt.min().date()), str(fx.inv_dt.max().date())],
        "bytes": PARQUET.stat().st_size,
        "sha256": digest,
        "columns": sorted(fx.columns),
        "rebuild": 'Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/data/build_ci_fixture.py"',
    }
    META.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(
        f"{len(fx):,} invoices, {meta['payees']:,} payees, {meta['agencies']} agencies, "
        f"{PARQUET.stat().st_size / 1e6:.2f} MB"
    )
    print(
        f"late45 {meta['late45_rate']:.4f}  late30 {meta['late30_rate']:.4f}  "
        f"withheld {meta['withheld_payee_share']:.3f}  days median {meta['days_median']:.0f}"
    )
    print(f"sha256 {digest[:24]}...")
    print(f"wrote {PARQUET} and {META}")


if __name__ == "__main__":
    main()
