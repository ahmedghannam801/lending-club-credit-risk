# Power BI build guide

The report is two pages: **Portfolio overview** and **Risk and pricing**.
Their rendered output is in `report/` (PDF + PNG), produced from the same
warehouse the model uses, so the numbers on the page are the numbers in the data.

## Why there is no .pbix in this repository

Power BI Desktop is Windows-only and this project was built headlessly on Linux.
A .pbix is a compiled binary; a hand-made one would not open. Everything needed
to rebuild the exact model is here instead: every Power Query query, every DAX
measure, the relationship map, and the theme. Rebuilding takes about 15 minutes
and then `File > Save as` produces the .pbix.

## Steps

1. `python src/01_download.py 2016Q1 ... 2018Q4` then `python src/06_unzip_for_powerbi.py`
   so the quarterly CSVs sit in `data/raw/csv/`.
2. Power BI Desktop > **Get data > Text/CSV > Folder** on `data/raw/csv`.
3. Open the Power Query editor and replace the generated queries with the nine
   files in `queries/` (Advanced Editor > paste). Load order does not matter:
   `RawLoans` > `StgLoans` > dimensions > `FactLoan`.
   Change the folder path in `RawLoans` to your own.
4. Close and apply. Then create the relationships below in Model view
   (all single-direction, one-to-many, from dimension to fact).
5. Mark `DimDate` as the date table (`Table tools > Mark as date table > Date`).
6. Load `theme.json` (View > Themes > Browse for themes).
7. Paste `measures.dax` into a new measure table `_Measures`
   (Model view > New measure, or use Tabular Editor to import the whole file).
8. Build the two pages using the visual list below.

## Relationships

| From (one side) | To (many side) | Column | Cardinality |
|---|---|---|---|
| DimDate[DateKey] | FactLoan[DateKey] | origination month | 1:* |
| DimGrade[GradeKey] | FactLoan[GradeKey] | A1..G5 | 1:* |
| DimPurpose[PurposeKey] | FactLoan[PurposeKey] | loan purpose | 1:* |
| DimState[StateKey] | FactLoan[StateKey] | borrower state | 1:* |
| DimTerm[TermKey] | FactLoan[TermKey] | 36 / 60 months | 1:* |
| DimBorrower[BorrowerKey] | FactLoan[BorrowerKey] | income/DTI/housing/employment/verification | 1:* |

Sort-by columns (Model view > Column > Sort by column):

| Column | Sort by |
|---|---|
| DimGrade[sub_grade] | DimGrade[GradeNum] |
| DimGrade[RiskBand] | DimGrade[GradeNum] |
| DimDate[MonthName] | DimDate[MonthNum] |
| DimDate[YearQuarter] | DimDate[YearMonth] |

## Page 1 - Portfolio overview

| Visual | Fields |
|---|---|
| 5 cards | Loans, Funded Amount, Average Interest Rate, Default Rate, DISTINCTCOUNT(DimDate[YearQuarter]) |
| Clustered column | Axis DimDate[YearQuarter], Values Funded Amount |
| Line | Axis DimDate[YearQuarter], Values Default Rate |
| Line + column combo | Axis DimDate[YearMonth], Column Funded Amount, Line Funded Rolling 3M |
| Donut | Legend DimTerm[TermLabel], Values Loans |
| Bar (horizontal) | Axis DimState[State], Values Funded Amount, filter Top N 10 by Funded Amount |
| Slicer | DimDate[Year], DimGrade[RiskBand] |

## Page 2 - Risk and pricing

| Visual | Fields |
|---|---|
| Line and clustered column | Axis DimGrade[grade], Column Default Rate, Line Average Interest Rate |
| Column | Axis DimGrade[grade], Values Net Return % (conditional colour by Traffic Light measure) |
| Bar (horizontal) | Axis DimPurpose[PurposeGroup], Values Default Rate, filter Loans >= 5000 |
| Matrix (heat map) | Rows DimBorrower[IncomeBand], Columns DimBorrower[DtiBand], Values Default Rate, background colour scale |
| Line | Axis FactLoan[RateBand] (or a rate-band dimension), Values Default Rate |
| Card | Recovery Rate, Loss Given Default, Expected Loss % |

## Modelling notes

* The fact table carries no descriptive text: every attribute is a dimension
  key. That keeps the model small and the filter directions single.
* `Default Rate` divides by resolved loans only. Loans still open have no
  outcome yet, and including them understates the rate, which is why the
  separate `Default Rate (All Loans)` measure exists for the "as reported" view.
* Post-origination columns (payments, recoveries, balances) are in the fact for
  realised-outcome analysis only. They must never be used as risk drivers: a
  model that trains on them leaks the outcome.
