<!-- header -->
<p align="center">
  <a href="https://lending-club-credit-risk.surge.sh"><img alt="Live report" src="https://img.shields.io/badge/live%20report-lending-club-credit-risk.surge.sh-2ea44f?style=flat-square"></a>
  <img alt="Python 3" src="https://img.shields.io/badge/Python%203-3776AB?style=flat-square&logo=python&logoColor=white"> <img alt="SQL · DuckDB" src="https://img.shields.io/badge/SQL%20·%20DuckDB-FFF000?style=flat-square&logo=duckdb&logoColor=black"> <img alt="Power BI" src="https://img.shields.io/badge/Power%20BI-F2C811?style=flat-square&logo=powerbi&logoColor=white"> <img alt="1,373,228 loans" src="https://img.shields.io/badge/1%2C373%2C228%20loans-4B8BBE?style=flat-square">
</p>

<p align="center">
  <a href="https://lending-club-credit-risk.surge.sh"><img src="report/page1_portfolio_overview.png" width="49%" alt="Page 1: portfolio"></a>
  <a href="https://lending-club-credit-risk.surge.sh"><img src="report/page2_risk_and_pricing.png" width="49%" alt="Page 2: risk and pricing"></a>
</p>

<p align="center"><b><a href="https://lending-club-credit-risk.surge.sh">Read the live report →</a></b> &nbsp;·&nbsp; <a href="powerbi/lending-club-credit-risk.pbit">Power BI template</a> · <a href="report/lending_club_report.pdf">PDF report</a></p>

# Lending Club credit risk, 2016-2018

A full analytics pipeline over **1,373,228 real loans** (US$20.9bn funded): Python
cleaning, a SQL star schema, seventeen documented queries with their results, and a
two-page Power BI report built on the same model.

The question the project answers: **does the interest rate Lending Club charged at each
risk grade actually cover the loss that grade produced?**

---

## 1. The data

| | |
|---|---|
| Source | Lending Club public loan statistics, `LoanStats_2016Q1.csv.zip` … `2018Q4.csv.zip` |
| Where | https://resources.lendingclub.com/ (linked from lendingclub.com/info/download-data.action) |
| Volume | 12 quarterly files, 1,373,228 loans, 145 raw columns, 2.9 GB uncompressed CSV |
| Period | loans issued January 2016 – December 2018 |
| Licence | Lending Club published these files for public analysis; the figures are loan-level records with borrower identifiers already removed |

Earlier quarters (2007–2015) are no longer served from that path — `2015Q1` returns HTTP 500 —
so the project covers 2016 onward. That is 12 complete vintages and three full years.

**What the public file does not contain:** loan `id` and `member_id` are blanked in the
public release, and the FICO score columns were dropped from 2016 onward. There is no
borrower-level identifier and no credit score, so risk is proxied by grade, sub-grade,
DTI, income, utilisation and credit history. This is stated again under Limitations.

## 2. Pipeline

```
data/raw/zips/*.zip ──► 01_download.py ──► data/raw/parts/*.parquet
                                     │
                                     ▼
                          02_clean.py  ──► data/clean/loans.parquet   + data/quality_report.json
                                     │
                                     ▼
                          03_build_warehouse.py  ──► data/lending_club.duckdb
                                     │                  (6 dimensions + fact_loan + v_loans)
                                     ├──► 04_run_analysis.py ──► sql/results/*.csv, report/results.md
                                     └──► 05_dashboard.py    ──► report/*.pdf, report/*.png

powerbi/queries/*.pq + powerbi/measures.dax  rebuild the same model in Power BI Desktop
```

Reproduce from scratch:

```bash
python src/01_download.py 2016Q1 2016Q2 2016Q3 2016Q4 2017Q1 2017Q2 2017Q3 2017Q4 2018Q1 2018Q2 2018Q3 2018Q4
python src/02_clean.py
python src/03_build_warehouse.py
python src/04_run_analysis.py
python src/05_dashboard.py
```

Runs on a 2 GB / 1 vCPU box: download ~30s, clean ~7s, warehouse ~12s, queries ~2s.

## 3. Cleaning decisions (and why)

| Issue in the raw file | Rows affected | Decision |
|---|---|---|
| Line 1 is a prospectus disclaimer, line 2 is the header, last 2 lines are footer totals | every file | skip line 1, drop rows with no `loan_amnt` |
| `term` = `" 36 months"`, `int_rate` = `" 23.40%"`, `revol_util` = `"45.6%"` | all | parsed to numbers |
| `emp_length` = `"10+ years"`, `"< 1 year"`, `"n/a"` | all | 10, 0.5, null |
| `issue_d` = `"Dec-2018"`, `earliest_cr_line` = `"Aug-1999"` | all | parsed to dates; credit history in months derived |
| `id`, `member_id` blank in the public release | all | a surrogate `loan_key` is generated; no de-duplication is possible on the publisher's key |
| `dti` outside 0–100 | 2,554 (0.19%) | set to null (data-entry error) |
| `revol_util` above 100% | 3,837 (0.28%) | set to null (data-entry error) |
| `annual_inc` = 0 or null | 1,665 (0.12%) | kept, excluded from ratio measures |
| `loan_status` has 8 values including "Does not meet the credit policy" variants | all | collapsed to Fully Paid / Charged Off / Default / Open, plus `resolved_flag` and `default_flag` |

Dropping every row with any null in a key field would cost 3,012 loans (0.22%), so the
rows are kept and the measures handle nulls instead. The full profile is in
`data/quality_report.json`; the checks are `sql/03_quality_checks.sql` (all PASS).

## 4. The warehouse

Star schema, grain = one funded loan.

| Table | Rows | Contents |
|---|---|---|
| `fact_loan` | 1,373,228 | keys, amounts, rate, DTI, utilisation, flags, realised outcome |
| `dim_date` | 36 | origination month, year, quarter, year-quarter |
| `dim_grade` | 35 | grade, sub-grade, numeric order, risk band |
| `dim_purpose` | 14 | purpose, reporting group |
| `dim_state` | 50 | state, Census region |
| `dim_term` | 2 | 36 / 60 months |
| `dim_borrower` | 1,969 | income band × DTI band × housing × employment band × verification |

Zero rows are lost in the joins and every dimension key is unique (`qc01`, `qc02`).

## 5. What the numbers say

**Portfolio:** 1.37M loans, $20.9bn funded, average loan $15,235, average rate 12.99%.
96.5% of the book has a known outcome (48,315 loans still open).
225,113 loans defaulted: **16.99% of resolved loans**, $3.67bn of principal charged off.
Recoveries were $415.6m — an **11.3% recovery rate**, so **loss given default is 88.7%**.
Net return across the book: **+$1.73bn, 8.28% of funded amount**.

**By grade — the central finding:**

| Grade | Avg rate | Default rate | Net return |
|---|---|---|---|
| A | 7.00% | 5.8% | 6.3% |
| B | 10.58% | 12.5% | 7.9% |
| C | 14.24% | 20.1% | 8.8% |
| D | 18.87% | 27.8% | 8.6% |
| E | 23.94% | 34.9% | **9.1%** |
| F | 27.76% | 44.3% | **5.5%** |
| G | 30.09% | 47.6% | **2.7%** |

The pricing curve holds up to grade E and then breaks. F and G charge 28–30% but return
5.5% and 2.7%, roughly a third of what E returns. Every extra point of rate at the bottom
of the book is buying more default than income.

**Other findings:**

* **Term.** 60-month loans default at 25.8% against 14.0% for 36-month, for only 3.9pp
  more interest (15.79% vs 11.90%).
* **Purpose.** Small business is the worst bucket at 24.2% (Wilson 95% lower bound 23.5%),
  then debt consolidation 18.2%; credit card is best at 14.6%.
* **DTI adds risk inside every income band.** Moving from DTI <10 to DTI 30–40 adds
  4–5pp of default in all six income bands. Income still dominates at the extremes: a
  $150k+ borrower at DTI 30–40 (15.4%) is safer than a $25–50k borrower at DTI <10 (16.3%).
* **Loan-to-income.** Borrowing <10% of annual income defaults at 10.9%; 50%+ at 24.7%.
* **Pricing is monotonic in outcome.** Default rises from 5.6% in the <8% rate band to
  37.4% in the 22%+ band, so the grade/rate curve does rank risk correctly — it just
  over-prices the tail.
* **Concentration.** The riskiest 20% of the book by grade is 21.6% of funded amount and
  carries a 31.1% default rate; the top 10% of loans by size is 23.1% of funded amount.
* **Credit history.** Longer history helps at the top (A/B: 12.2% default under 5 years of
  history vs 9.1% at 16+ years) and almost not at all at the bottom (E/F/G: 37.9% vs 36.6%).
* **Vintage trend.** 18.6% (2016), 17.0% (2017), 15.4% (2018) — but the 2018 vintages are
  still partly open, so their realised rate is a floor, not a final number.

## 6. Recommendations

1. **Cap or reprice F and G.** They are 2.4% of funded amount and 5.7% of the defaults.
   Either add 6–8pp of rate or stop originating them; at current pricing they destroy value.
2. **Charge more for 60-month term.** A 3.9pp rate premium for a term whose default rate is
   1.85× the 36-month rate is not enough. Test +2pp on 60-month or require a stronger file.
3. **Add a DTI ceiling of 30.** The 30–40 and 40+ columns are the worst cell of the grid in
   every single income band, so a DTI cap cuts loss more predictably than an income minimum.
4. **Separate underwriting for small business.** 24.2% default against 14.6% for credit-card
   loans is a different product, not a different purpose code.
5. **Collections is the cheapest lever on loss.** At an 11.3% recovery rate, five points of
   recovery is worth more than five points of rate on the whole book.
6. **Do not read the 2018 improvement as skill yet.** Wait until the 2018 vintages mature;
   today's number is censored.

## 7. Limitations

* **No FICO.** The public release drops credit score from 2016 onward; grade, DTI,
  utilisation and history carry the risk signal instead. A real underwriting model would
  need the score.
* **Right-censoring.** 3.5% of loans are still open, and the newest vintages are the least
  mature. Every default rate here is measured on resolved loans only.
* **Grade is not exogenous.** Lending Club assigned the grade using information that is not
  in this file, so "grade F defaults at 44%" is a description of their book, not proof that
  the borrowers were intrinsically that risky.
* **No loan id in the public file**, so duplicate loans cannot be detected.
* **Historical.** Data ends December 2018. It says nothing about current credit conditions.
* **Recovery timing is not modelled.** Recoveries are counted in nominal dollars, not
  discounted, so the 8.28% net return is not an IRR.

## 8. Power BI

`powerbi/` holds the model, not a screenshot of one:

* `queries/` — nine Power Query (M) queries: `RawLoans` (folder combine + header/footer
  handling), `StgLoans` (all cleaning and derived bands, defined once), six dimensions,
  and `FactLoan` (keys and numbers only).
* `measures.dax` — 38 DAX measures across volume, credit performance, profitability,
  risk mix, time intelligence and presentation helpers.
* `theme.json` — the report theme.
* `README.md` — the relationship map, sort-by columns, and the exact visual layout of both
  pages.

`powerbi/lending-club-credit-risk.pbit` is a real Power BI template: 8 tables
(`FactLoan`, `DimGrade`, `DimPurpose`, `DimState`, `DimBorrower`, `DimDate` plus a hidden
staging query), 4 relationships, 21 DAX measures across volume, credit, profitability, risk
mix and presentation, and two report pages with 15 visuals placed and bound.

Its queries read `fact_loan_2018.csv.gz` from this project's own site
(`https://lending-club-credit-risk.surge.sh/downloads/fact_loan_2018.csv.gz`) and decompress
it inside Power Query, so refresh needs no local files. The hosted extract is the **2018
vintage only** (128,412 loans) to keep a refresh quick; the full 1.37M-loan dataset is in
the code download and rebuilds with `src/01_download.py`.

`report/lending_club_report.pdf` is the rendered equivalent of both pages.

## 9. Files

```
src/01_download.py         download + stack the quarterly files
src/02_clean.py            typing, parsing, flags, derived fields, quality report
src/03_build_warehouse.py  build the DuckDB star schema
src/04_run_analysis.py     run every query, export CSV + markdown results
src/05_dashboard.py        render the two report pages (PDF + PNG)
src/06_unzip_for_powerbi.py  unpack the CSVs for Power Query
sql/01_schema.sql          star schema DDL
sql/02_analysis.sql        14 analysis queries, each with its business question
sql/03_quality_checks.sql  5 data-quality checks
sql/results/*.csv          the output of every query
report/results.md          every result as a markdown table
report/lending_club_report.pdf, report/page*.png
powerbi/                   Power Query, DAX, theme, build guide
```
