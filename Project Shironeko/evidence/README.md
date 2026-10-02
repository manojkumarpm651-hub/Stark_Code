# Evidence

Proof of the data this project required and used.

The raw data is **529.7 MB across 7 files** and is deliberately never committed: it is large, it is obtainable from its publishers, and one of the four sources must not be redistributed. What *is* committed is everything needed to verify it without holding it — a checksum per file, a column-level profile of what each one contains after the project's own loader has read it, and a small licensed extract from the three sources whose licence permits one.

All figures below are generated from `verification.json` on 2026-10-02.

## Verification

**7 of 7 files verified**. Each file was re-hashed at generation time and compared with `data/raw/b2b7/MANIFEST.json`, which recorded it at download.

| File | Bytes | SHA-256 matches | Downloaded | State |
|---|---:|:---:|---|---|
| `WA_Fn-UseC_-Accounts-Receivable.csv` | 220,450 | yes | 2026-09-18 | VERIFIED |
| `uk-payment-practices-reports.csv` | 102,679,245 | yes | 2026-09-18 | VERIFIED |
| `ok-vendor-payments-fy2019-q1.csv` | 98,266,326 | yes | 2026-09-18 | VERIFIED |
| `ok-vendor-payments-fy2019-q2.csv` | 100,926,942 | yes | 2026-09-18 | VERIFIED |
| `ok-vendor-payments-fy2019-q3.csv` | 98,315,413 | yes | 2026-09-18 | VERIFIED |
| `ok-vendor-payments-fy2019-q4.csv` | 104,431,101 | yes | 2026-09-18 | VERIFIED |
| `19082026-Payment-Times-Reports-Register.xlsx` | 24,866,590 | yes | 2026-09-20 | VERIFIED |

Re-run the check at any time — it reads the raw data and writes this folder:

```powershell
..\Dependencies\.venv\Scripts\python.exe scripts\b2b7_evidence.py
..\Dependencies\.venv\Scripts\python.exe scripts\b2b7_evidence_readme.py
```

## The four sources

### UK Payment Practices and Performance Reporting

- **Grain** — one row per company per six-month reporting period
- **After loading** — 105,445 rows, 25 columns
- **Why the project needs it** — The only large real source of payer behaviour over time. Establishes that lateness persists, and measures the terms, payment-code and transparency effects.
- **Profile** — [`profiles/uk_ppr.json`](profiles/uk_ppr.json)
- **Extract** — [`samples/uk_ppr_sample.csv`](<samples/uk_ppr_sample.csv>), 25 rows
- **Licence and attribution** — Contains public sector information licensed under the Open Government Licence v3.0. Source: UK Department for Business and Trade, Payment Practices and Performance Reporting.

### State of Oklahoma vendor payments, FY2019

- **Grain** — one row per invoice (payment lines aggregated to vouchers)
- **After loading** — 852,604 rows, 13 columns
- **Why the project needs it** — The only large real invoice-level source. Every real-data model result, calibration finding and unseen-payer figure comes from it.
- **Profile** — [`profiles/us_ap.json`](profiles/us_ap.json)
- **Extract** — [`samples/us_ap_sample.csv`](<samples/us_ap_sample.csv>), 25 rows
- **Licence and attribution** — State of Oklahoma vendor payments, Office of Management and Enterprise Services, licensed Creative Commons Attribution.

### Australian Payment Times Reports Register

- **Grain** — one row per reporting entity per period
- **After loading** — 84,456 rows, 28 columns
- **Why the project needs it** — Independent replication of the UK findings in a second country and scheme, and the only source built to detect late payment to small business.
- **Profile** — [`profiles/au_ptrs.json`](profiles/au_ptrs.json)
- **Extract** — [`samples/au_ptrs_sample.csv`](<samples/au_ptrs_sample.csv>), 21 rows
- **Licence and attribution** — Payment Times Reports Register, Australian Government Department of the Treasury, licensed CC BY 4.0.

### IBM Watson Analytics accounts-receivable sample

- **Grain** — one row per invoice
- **After loading** — 2,466 rows, 13 columns
- **Why the project needs it** — The only invoice-level source with a real agreed due date and a dispute flag. Proves the modelling pattern; its effect sizes are evidence of nothing.
- **Profile** — [`profiles/ibm_ar.json`](profiles/ibm_ar.json)
- **Extract** — none published. Our own manifest classifies this as demonstration data not for redistribution, so no rows are published here -- only its checksum and a profile of what it contains.

## What is deliberately not here

- **The raw files.** 529.7 MB, obtainable from the publishers recorded in the manifest, and git is the wrong place for them. The checksums above are what make the committed results checkable.
- **Any extract of the IBM sample.** Our own manifest classifies it as demonstration data with no licence stated on the mirror it came from, so it gets a checksum and a profile and no rows. A profile describes; an extract redistributes.
- **Interim caches and the trained model.** Regenerable from the raw data by one command, and so not evidence of anything the pipeline does not already prove.

## Phase A1: the figures it used, and where each came from

Phase A1 of Roadmap 02 required **no new data**. Both of its steps correct something already published using analysis already run, and `a1_inputs.json` traces every figure back to the file and key it came from.

### Step 9 behaviour 01 m10 correction

- **Source dataset** — UK Payment Practices and Performance Reporting
- **New data required** — none
- **Why it was still wrong** — docs/build_behaviour_01.py read behaviour.json and results.json only. The difference-in-differences correction has been in hardening.json since 20 September 2026 and the document builder never imported it, so the prose could not have reflected it.

| Figure | Value | Traced to |
|---|---|---|
| raw signatory gap pts | `8.0` | `hardening.json -> uk.did.means (code0_post0 - code1_post0)` |
| median late signatory pct | `12.0` | `behaviour.json -> uk.practices_median_late.code_any['1']` |
| median late non signatory pct | `21.0` | `behaviour.json -> uk.practices_median_late.code_any['0']` |
| did effect pts | `-2.41` | `hardening.json -> uk.did.fe_did_coef` |
| did standard error | `0.53` | `hardening.json -> uk.did.fe_did_se` |
| pre reform code coefficient | `1.03` | `hardening.json -> uk.did.fe_code_coef_pre` |
| reports in did | `99308` | `hardening.json -> uk.did.n_reports` |
| companies in did | `9537` | `hardening.json -> uk.did.companies` |
| overstatement factor | `3.32` | `derived from the two above` |

### Step 3 unseen payer reporting

- **Source dataset** — State of Oklahoma vendor payments, FY2019
- **New data required** — none
- **Why it was still wrong** — The work list quotes one performance figure for a book containing two populations. The first measurement of the gap was also wrong, because withheld payee names were fusing into one payer (Audit 02, D-1), which has since been fixed in the loader.

| Figure | Value | Traced to |
|---|---|---|
| share scored rows with payer history | `0.628` | `audit2.json -> f2` |
| auc known payers | `0.826` | `audit2.json -> f2` |
| auc unseen payers | `0.775` | `audit2.json -> f2` |
| base rate known | `0.116` | `audit2.json -> f2` |
| base rate unseen | `0.088` | `audit2.json -> f2` |
| auc cost of payer disjointness | `0.021` | `audit2.json -> f2` |
| payer disjoint auc mean | `0.818` | `audit2.json -> f2` |
| payer disjoint auc folds | `[0.824, 0.835, 0.816, 0.806, 0.808]` | `audit2.json -> f2` |
