# Verification log

Generated 2026-10-02. 7/7 files verified, 529.7 MB total. Machine-readable form: `verification.json`.

## Checksums

### `WA_Fn-UseC_-Accounts-Receivable.csv`

- dataset: `ibm_ar`
- state: **VERIFIED**
- bytes: manifest `220,450` / actual `220,450`
- sha256 (manifest): `f5d488eaa4c1cc843b478b6f1068c553c5394aab4b64d587e4b9ad811d845c19`
- sha256 (recomputed): `f5d488eaa4c1cc843b478b6f1068c553c5394aab4b64d587e4b9ad811d845c19`
- rows at download: `2466`

### `uk-payment-practices-reports.csv`

- dataset: `uk_ppr`
- state: **VERIFIED**
- bytes: manifest `102,679,245` / actual `102,679,245`
- sha256 (manifest): `a294f0209db09cc3730071fea700e73c33618dc78d4ce4736ea80e6f5097ef6f`
- sha256 (recomputed): `a294f0209db09cc3730071fea700e73c33618dc78d4ce4736ea80e6f5097ef6f`
- rows at download: `114986`

### `ok-vendor-payments-fy2019-q1.csv`

- dataset: `us_ap`
- state: **VERIFIED**
- bytes: manifest `98,266,326` / actual `98,266,326`
- sha256 (manifest): `caade1a9025e24315359261f27b64b95ecd473f10417f15ed59009b0495014a6`
- sha256 (recomputed): `caade1a9025e24315359261f27b64b95ecd473f10417f15ed59009b0495014a6`
- rows at download: `286185`

### `ok-vendor-payments-fy2019-q2.csv`

- dataset: `us_ap`
- state: **VERIFIED**
- bytes: manifest `100,926,942` / actual `100,926,942`
- sha256 (manifest): `c292825d4bb093077919403764a33e4908ce6fc3207f93d33aa5ca079cf6c2c7`
- sha256 (recomputed): `c292825d4bb093077919403764a33e4908ce6fc3207f93d33aa5ca079cf6c2c7`
- rows at download: `295407`

### `ok-vendor-payments-fy2019-q3.csv`

- dataset: `us_ap`
- state: **VERIFIED**
- bytes: manifest `98,315,413` / actual `98,315,413`
- sha256 (manifest): `05d44c36b885300f5c9aa8c34504320defddc87578fd4b9a6bb6446396d2a44d`
- sha256 (recomputed): `05d44c36b885300f5c9aa8c34504320defddc87578fd4b9a6bb6446396d2a44d`
- rows at download: `284847`

### `ok-vendor-payments-fy2019-q4.csv`

- dataset: `us_ap`
- state: **VERIFIED**
- bytes: manifest `104,431,101` / actual `104,431,101`
- sha256 (manifest): `6d785bab32d78339457fdf0957b1c54d793c3b92f627d60279b23d74a3037a5b`
- sha256 (recomputed): `6d785bab32d78339457fdf0957b1c54d793c3b92f627d60279b23d74a3037a5b`
- rows at download: `305653`

### `19082026-Payment-Times-Reports-Register.xlsx`

- dataset: `au_ptrs`
- state: **VERIFIED**
- bytes: manifest `24,866,590` / actual `24,866,590`
- sha256 (manifest): `cbe3957ca3527f2d81e2402b4b71695c0423be77061b8d09487cff68fbc46866`
- sha256 (recomputed): `cbe3957ca3527f2d81e2402b4b71695c0423be77061b8d09487cff68fbc46866`
- rows at download: `None`

## What loading them produces

| Dataset | Rows after loading | Columns | Profile |
|---|---:|---:|---|
| UK Payment Practices and Performance Reporting | 105,445 | 25 | `profiles/uk_ppr.json` |
| State of Oklahoma vendor payments, FY2019 | 852,604 | 13 | `profiles/us_ap.json` |
| IBM Watson Analytics accounts-receivable sample | 2,466 | 13 | `profiles/ibm_ar.json` |
| Australian Payment Times Reports Register | 84,456 | 28 | `profiles/au_ptrs.json` |

Row counts differ from the download counts because each loader drops what it cannot use and records why in its cleaning ledger — cancelled vouchers, missing dates, non-positive amounts, reports with empty payment-time bins. Every profile carries that ledger, so nothing is dropped silently.
