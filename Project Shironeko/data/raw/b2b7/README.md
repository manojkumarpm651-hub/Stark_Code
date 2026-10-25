# B2B-7 feasibility datasets

Generated 2026-10-22 by `scripts/data/b2b7_data_manifest.py`. Raw files are git-ignored; this manifest is not.

## ibm_ar: IBM Watson Analytics sample: Accounts Receivable (late payment histories)

- **Publisher:** IBM (sample dataset), mirrored on GitHub
- **Source:** https://raw.githubusercontent.com/pthiagu2/DataMining/master/WA_Fn-UseC_-Accounts-Receivable.csv
- **Licence:** IBM sample data distributed for demonstration and learning; no explicit licence on the mirror. Treat as demo data: fine for feasibility, not for redistribution or commercial claims.
- **Grain:** One row per invoice: customer, invoice/due/settled dates, amount, disputed flag, paperless flag, days to settle, days late.
- **Role in the study:** Only labelled invoice-level dataset with due dates. Used for the invoice-level baseline and collections work-list evaluation.
- **Caveats:** Small (2,466 invoices, 100 customers), all 30-day terms, amounts around USD 60; almost certainly generated for demos. Proves the modelling pattern, not effect sizes.

| File | Size | Rows | Downloaded | SHA-256 |
|---|---|---|---|---|
| WA_Fn-UseC_-Accounts-Receivable.csv | 0.2 MB | 2,466 | 2026-09-18 | `f5d488eaa4c1cc84...` |

## uk_ppr: UK Payment Practices and Performance Reporting (statutory reports, all published)

- **Publisher:** UK Department for Business and Trade
- **Source:** https://check-payment-practices.service.gov.uk/export/csv/
- **Licence:** Open Government Licence v3.0 (UK public sector information).
- **Grain:** One row per company per six-month reporting period: average time to pay, % invoices paid within 30 / 31-60 / 60+ days, % not paid within agreed terms, % disputed, standard and maximum payment terms, practices (e-invoicing, supply-chain finance, payment codes).
- **Role in the study:** Real, large-scale payer-behaviour data. Tests whether late payment is persistent at company level and quantifies the distribution and trend.
- **Caveats:** Company-level aggregates, not invoices. Large companies only (statutory threshold). Self-reported.

| File | Size | Rows | Downloaded | SHA-256 |
|---|---|---|---|---|
| uk-payment-practices-reports.csv | 97.9 MB | 114,986 | 2026-09-18 | `a294f0209db09cc3...` |

## us_ap: State of Oklahoma Vendor Payments, Fiscal Year 2019 (four quarterly files)

- **Publisher:** State of Oklahoma, Office of Management and Enterprise Services, via data.ok.gov
- **Source:** https://data.ok.gov/dataset/state-of-oklahoma-vendor-payments-fy2019
- **Licence:** Creative Commons Attribution (as stated on data.ok.gov).
- **Grain:** One row per payment line: agency (payer), vendor (payee), invoice date, payment date, amount, voucher, account description, fund.
- **Role in the study:** Real invoice-level payment timing at scale (~1.1M lines, ~853k vouchers). Used for the large-sample invoice-level model with leak-free agency and vendor history.
- **Caveats:** Business-to-government, not business-to-business: the payer is a state agency under prompt-payment rules, so lateness is lower and differently motivated than in B2B. No due dates; lateness defined as days from invoice to payment. Files are organised by payment quarter, so invoices unpaid by 30 June 2019 are absent (right-censoring); the model window is restricted to invoices with 3.5+ months of observed follow-up.

| File | Size | Rows | Downloaded | SHA-256 |
|---|---|---|---|---|
| ok-vendor-payments-fy2019-q1.csv | 93.7 MB | 286,185 | 2026-09-18 | `caade1a9025e2431...` |
| ok-vendor-payments-fy2019-q2.csv | 96.3 MB | 295,407 | 2026-09-18 | `c292825d4bb09307...` |
| ok-vendor-payments-fy2019-q3.csv | 93.8 MB | 284,847 | 2026-09-18 | `05d44c36b885300f...` |
| ok-vendor-payments-fy2019-q4.csv | 99.6 MB | 305,653 | 2026-09-18 | `6d785bab32d78339...` |

## au_ptrs: Australian Payment Times Reports Register

- **Publisher:** Commonwealth of Australia, Department of the Treasury
- **Source:** https://register.paymenttimes.gov.au/files/downloads/19082026-Payment-Times-Reports-Register.xlsx
- **Licence:** Creative Commons Attribution 4.0 International (per paymenttimes.gov.au copyright notice).
- **Grain:** One row per reporting entity per period: payment times to small-business suppliers (share paid within 30 days etc.).
- **Role in the study:** Second national payer-behaviour register, and the only source that reports payment times to small businesses specifically. Corroborates UK persistence (0.87 vs 0.86), the terms effect and the transparency trend; tests the small-supplier question.
- **Caveats:** Downloaded 21 Sep 2026 after the owner accepted the register's Terms of Use. Two report formats (historical 2021-2024 with six payment-time bins; standard 2024- with within-terms share and average/median days) harmonised by the loader. 18,424 reports with empty payment-time bins (no small-business invoices that period) are excluded from payment-time statistics; one reported payment term of 611 days and 202 longest-terms over 365 days are nulled.

| File | Size | Rows | Downloaded | SHA-256 |
|---|---|---|---|---|
| 19082026-Payment-Times-Reports-Register.xlsx | 23.7 MB | | 2026-09-20 | `cbe3957ca3527f2d...` |
