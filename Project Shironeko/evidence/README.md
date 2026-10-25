# Evidence

Proof of the data this project required and used.

The raw data is **529.7 MB across 7 files** and is deliberately never committed: it is large, it is obtainable from its publishers, and one of the four sources must not be redistributed. What *is* committed is everything needed to verify it without holding it — a checksum per file, a column-level profile of what each one contains after the project's own loader has read it, and a small licensed extract from the three sources whose licence permits one.

All figures below are generated from `verification.json` on 2026-10-23.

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

## The figures each phase published, and where each came from

Phase A1 required **no new data** — both its steps correct something already published using analysis already run. Phase A2 required 2.18 GB of it. Either way the point is the same: every figure traces back to the file and key it came from, so a claim in a document can be followed to the data instead of taken on trust.

Until Audit 03 (V-4) this section covered A1 alone, and so did the checksums: the folder proved the data behind the oldest phase and none of the series every finding since rests on. A folder whose job is to say which data was used had stopped covering the data being used.

### Step 9 behaviour 01 m10 correction

- **Source dataset** — UK Payment Practices and Performance Reporting
- **New data required** — none
- **Why it was still wrong** — scripts/documents/build_behaviour_01.py read behaviour.json and results.json only. The difference-in-differences correction has been in hardening.json since 20 September 2026 and the document builder never imported it, so the prose could not have reflected it.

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

### Step 2 phase a2 the series

- **Source dataset** — us_ap_series
- **New data required** — 28 files, 2.18 GB, acquired 3 October 2026 under the same CC-BY licence as FY2019

| Figure | Value | Traced to |
|---|---|---|
| invoices in the series | `4190792` | `drift.json -> sum(per_year[].invoices)` |
| late45 min | `0.1184` | `drift.json -> drift.late45_min` |
| late45 max | `0.1461` | `drift.json -> drift.late45_max` |
| auc in year | `0.833` | `drift.json -> decay_by_model_age_years.auc['0'].mean_auc` |
| auc one year later | `0.698` | `drift.json -> decay_by_model_age_years.auc['1'].mean_auc` |
| agency history auc lost | `0.195` | `drift.json -> what_decays.agency_history_lost` |
| payee history auc lost | `0.054` | `drift.json -> what_decays.payee_history_lost` |

### Step 5 phase a3 the monitor

- **Source dataset** — us_ap_series
- **New data required** — none; the thresholds are read from the A2 measurements

| Figure | Value | Traced to |
|---|---|---|
| base rate alert relative | `0.119` | `drift.json -> recommendations.base_rate_alert_relative` |
| top decile gap after one year | `0.047` | `drift.json -> decay_by_model_age_years.top_decile_gap['1'].mean_gap` |
| trained on fiscal year | `2018` | `monitor.json -> trained_on_fiscal_year` |
| quiet in the training year | `True` | `monitor.json -> self_check.quiet_in_the_training_year` |
| calibration alarm years | `[2019, 2020, 2021]` | `monitor.json -> self_check.calibration_alarm_years` |
| base rate alarm years | `[2020, 2021]` | `monitor.json -> self_check.base_rate_alarm_years` |

### Step 8 phase a3 the ci fixture

- **Source dataset** — us_ap (FY2019)
- **New data required** — none; cut from data already held

| Figure | Value | Traced to |
|---|---|---|
| rows | `67820` | `tests/fixtures/ok_fy2019_sample.json -> rows` |
| sha256 | `24d21670c050a86b6070dc1b816a3dc129b4fb46467fbebb2c37fc320bba5ffc` | `tests/fixtures/ok_fy2019_sample.json -> sha256` |
| late45 rate | `0.127` | `the fixture metadata` |
| withheld payee share | `0.33` | `the fixture metadata` |
| anonymisation | `Payee, agency and account identifiers are salted sha256 hashes truncated to 10 characters. No payee name is committed. Dates, amounts and the withheld-payee flag are unchanged, because the label and every rate depend on them.` | `the fixture metadata` |
