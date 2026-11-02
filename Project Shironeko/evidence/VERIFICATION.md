# Verification log

Generated 2026-11-02. 71/71 files verified, 7.03 GB total — 529.7 MB across the four datasets and 6.50 GB in the fiscal-year series. Machine-readable form, including every series checksum: `verification.json`.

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

## The fiscal-year series

64 files acquired for phase A2 under Creative Commons Attribution. Attribute: State of Oklahoma vendor payments, Office of Management and Enterprise Services. Checksums for each are in `verification.json` rather than listed here; what matters at this level is which years are in the study and which are not.

| Fiscal year | Files | Bytes | Layout | In the study |
|---|---:|---:|---|---|
| FY2008 | 4 | 375,850,187 | `quarterly_29col` | **no** |
| FY2009 | 4 | 314,439,456 | `quarterly_29col` | **no** |
| FY2010 | 4 | 695,113,116 | `quarterly_29col` | **no** |
| FY2011 | 4 | 606,904,912 | `quarterly_29col` | **no** |
| FY2012 | 4 | 463,458,246 | `quarterly_29col` | **no** |
| FY2013 | 4 | 453,019,057 | `quarterly_29col` | **no** |
| FY2014 | 4 | 455,664,907 | `quarterly_29col` | **no** |
| FY2015 | 4 | 461,231,092 | `quarterly_29col` | **no** |
| FY2016 | 4 | 500,727,055 | `quarterly_29col` | **no** |
| FY2017 | 4 | 422,352,308 | `quarterly_29col` | yes |
| FY2018 | 4 | 411,034,521 | `quarterly_29col` | yes |
| FY2020 | 4 | 561,044,654 | `wide_51col` | yes |
| FY2021 | 4 | 470,459,110 | `wide_51col` | yes |
| FY2022 | 12 | 310,332,828 | `wide_51col` | **no** |
| FY2019 | — | — | `quarterly_29col` | yes, held in the main manifest |

**FY2022 is held and excluded.** Downloaded, then excluded on inspection. Three of its twelve months are partial stubs (October 1,385 rows, November 1,244, December 2,236, against 58,000-82,000 for the other months), and one -- month 06, December 2021 -- is a differently generated export: title-case column names, a UTF-8 BOM, ISO-8601 invoice and payment dates alongside MM/DD/YYYY cancellation dates, and exactly 200,000 rows, which is an export cap rather than a month. Reading it needs a third layout that nothing else in the series uses. The files are kept on disk as evidence; the loader does not read them.

**FY2023 was never downloaded.** Partial publication: about 2 % of FY2019 monthly volume

**FY2024 was never downloaded.** Partial publication: about 6 % of FY2019 monthly volume

**FY2025 was never downloaded.** No licence stated on the package

**FY2026 was never downloaded.** No licence stated on the package

**FY2027 was never downloaded.** No licence stated on the package

The years disqualified on inspection are kept on disk rather than deleted, because the evidence for a disqualification is the file that was disqualified. The years ruled out at discovery were never fetched, so there is nothing to keep. Of the 6.50 GB, 1.86 GB is in the study.

## What loading them produces

| Dataset | Rows after loading | Columns | Profile |
|---|---:|---:|---|
| UK Payment Practices and Performance Reporting | 105,445 | 25 | `profiles/uk_ppr.json` |
| State of Oklahoma vendor payments, FY2019 | 852,604 | 13 | `profiles/us_ap.json` |
| IBM Watson Analytics accounts-receivable sample | 2,466 | 13 | `profiles/ibm_ar.json` |
| Australian Payment Times Reports Register | 84,456 | 28 | `profiles/au_ptrs.json` |
| State of Oklahoma vendor payments, FY2017–FY2021 | 4,190,792 | 14 | `profiles/us_ap_series.json` |

Row counts differ from the download counts because each loader drops what it cannot use and records why in its cleaning ledger — cancelled vouchers, missing dates, non-positive amounts, reports with empty payment-time bins. Every profile carries that ledger, so nothing is dropped silently.

### The series, by fiscal year

| Fiscal year | Invoices | Payees | Late rate | Withheld payee share |
|---|---:|---:|---:|---:|
| FY2017 | 915,914 | 417,357 | 0.1195 | 0.3741 |
| FY2018 | 889,295 | 402,248 | 0.1184 | 0.3687 |
| FY2019 | 852,604 | 328,372 | 0.1291 | 0.3133 |
| FY2020 | 801,991 | 311,132 | 0.1461 | 0.3157 |
| FY2021 | 730,988 | 275,523 | 0.1439 | 0.3157 |

Read through `load_ok_series`, which is what proves the two published layouts harmonise into one frame rather than merely that the files are intact.
