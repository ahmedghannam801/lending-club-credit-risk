"""
02 - Clean and standardise the raw Lending Club files into one loan-level table.

Input  : data/raw/parts/*.parquet   (one file per origination quarter)
Output : data/clean/loans.parquet   (one row per loan, typed and derived fields)
         data/quality_report.json   (what was wrong with the raw data)

Cleaning decisions (all deliberate, each one justified in the README):
  * money columns arrive as text with spaces/percent signs -> parsed to numbers
  * term " 36 months" -> 36 ; int_rate " 23.40%" -> 23.40 ; revol_util "45.6%" -> 45.6
  * emp_length "10+ years" -> 10, "< 1 year" -> 0.5, "n/a"/null -> null
  * issue_d "Dec-2018" and earliest_cr_line "Aug-1999" -> real dates;
    credit_hist_months derived from the two
  * loan_status collapsed into a status_group, and two flags:
      resolved_flag = outcome already known (Fully Paid / Charged Off / Default)
      default_flag  = 1 when the loan was charged off or defaulted
  * the public release has no loan id and no FICO score from 2016 onward;
    a per-file part_row is generated here and the warehouse assigns the final
    loan_key, because row numbers restart in every quarterly file
  * dti outside 0-100 and revolving utilisation above 100% are treated as
    data-entry errors and set to null (2,554 and 3,837 rows, 0.5% of the book)
  * post-origination columns (payments, recoveries, balances) are kept, but only
    for realised-outcome analysis; they are never used as risk drivers
"""
import json, pathlib
import duckdb

ROOT = pathlib.Path(__file__).resolve().parents[1]
PARTS = ROOT / "data" / "raw" / "parts"
CLEAN = ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)

COLS = """
    loan_amnt, funded_amnt, term, int_rate, installment, grade, sub_grade,
    emp_length, home_ownership, annual_inc, verification_status, issue_d,
    loan_status, purpose, addr_state, dti, delinq_2yrs, earliest_cr_line,
    inq_last_6mths, open_acc, pub_rec, revol_bal, revol_util, total_acc,
    mort_acc, mths_since_last_delinq, application_type, initial_list_status,
    total_pymnt, total_rec_prncp, total_rec_int, recoveries,
    collection_recovery_fee, out_prncp, last_pymnt_d, last_pymnt_amnt,
    debt_settlement_flag, source_file
"""

CLEAN_SQL = f"""
CREATE OR REPLACE TABLE clean AS
SELECT
    row_number() OVER ()                                   AS part_row,
    strptime(issue_d, '%b-%Y')::DATE                        AS issue_date,
    CAST(regexp_extract(term, '(\\d+)') AS INTEGER)         AS term_months,
    TRY_CAST(replace(int_rate, '%', '') AS DECIMAL(6,2))    AS int_rate_pct,
    grade,
    sub_grade,
    TRIM(purpose)                                           AS purpose,
    addr_state,
    CASE WHEN home_ownership IN ('MORTGAGE','RENT','OWN')
         THEN home_ownership ELSE 'OTHER' END               AS home_ownership,
    verification_status,
    CASE WHEN application_type = 'Joint App' THEN 'Joint' ELSE 'Individual' END AS application_type,
    CASE
        WHEN emp_length IS NULL OR emp_length IN ('n/a','None') THEN NULL
        WHEN emp_length = '< 1 year' THEN 0.5
        WHEN emp_length = '10+ years' THEN 10
        ELSE TRY_CAST(regexp_extract(emp_length, '(\\d+)') AS DECIMAL(4,1))
    END                                                     AS emp_length_years,
    loan_amnt, funded_amnt, installment, annual_inc,
    CASE WHEN dti BETWEEN 0 AND 100 THEN dti END             AS dti,
    delinq_2yrs, inq_last_6mths, open_acc, pub_rec, revol_bal,
    CASE WHEN TRY_CAST(replace(revol_util, '%', '') AS DECIMAL(6,2)) BETWEEN 0 AND 100
         THEN TRY_CAST(replace(revol_util, '%', '') AS DECIMAL(6,2)) END AS revol_util_pct,
    total_acc, mort_acc, mths_since_last_delinq,
    strptime(earliest_cr_line, '%b-%Y')::DATE               AS earliest_cr_line_date,
    date_diff('month', strptime(earliest_cr_line, '%b-%Y')::DATE,
              strptime(issue_d, '%b-%Y')::DATE)             AS credit_hist_months,
    initial_list_status,
    loan_status,
    CASE
        WHEN loan_status LIKE 'Fully Paid%'  THEN 'Fully Paid'
        WHEN loan_status LIKE 'Charged Off%' THEN 'Charged Off'
        WHEN loan_status = 'Default'         THEN 'Default'
        ELSE 'Open'
    END                                                     AS status_group,
    CASE WHEN loan_status LIKE 'Fully Paid%'
           OR loan_status LIKE 'Charged Off%'
           OR loan_status = 'Default' THEN 1 ELSE 0 END      AS resolved_flag,
    CASE WHEN loan_status LIKE 'Charged Off%'
           OR loan_status = 'Default' THEN 1 ELSE 0 END      AS default_flag,
    total_pymnt, total_rec_prncp, total_rec_int, recoveries,
    collection_recovery_fee, out_prncp,
    TRY_CAST(strptime(last_pymnt_d, '%b-%Y') AS DATE)       AS last_pymnt_date,
    last_pymnt_amnt, debt_settlement_flag,
    source_file                                             AS vintage_quarter
FROM raw
"""

DERIVE_SQL = """
CREATE OR REPLACE TABLE loans AS
SELECT *,
    CASE WHEN annual_inc > 0 THEN ROUND(loan_amnt / annual_inc * 100, 2) END      AS loan_to_income_pct,
    CASE WHEN annual_inc > 0 THEN ROUND(installment * 12 / annual_inc * 100, 2) END AS installment_to_income_pct,
    CASE
        WHEN annual_inc <  25000 THEN '1. <25k'
        WHEN annual_inc <  50000 THEN '2. 25-50k'
        WHEN annual_inc <  75000 THEN '3. 50-75k'
        WHEN annual_inc < 100000 THEN '4. 75-100k'
        WHEN annual_inc < 150000 THEN '5. 100-150k'
        WHEN annual_inc IS NULL  THEN '9. unknown'
        ELSE '6. 150k+' END                                        AS income_band,
    CASE
        WHEN dti IS NULL   THEN '9. unknown'
        WHEN dti <  10     THEN '1. <10'
        WHEN dti <  20     THEN '2. 10-20'
        WHEN dti <  30     THEN '3. 20-30'
        WHEN dti <  40     THEN '4. 30-40'
        ELSE '5. 40+' END                                          AS dti_band,
    CASE
        WHEN int_rate_pct <  8 THEN '1. <8%'
        WHEN int_rate_pct < 11 THEN '2. 8-11%'
        WHEN int_rate_pct < 14 THEN '3. 11-14%'
        WHEN int_rate_pct < 18 THEN '4. 14-18%'
        WHEN int_rate_pct < 22 THEN '5. 18-22%'
        WHEN int_rate_pct IS NULL THEN '9. unknown'
        ELSE '6. 22%+' END                                         AS rate_band,
    ROUND(int_rate_pct * loan_amnt / 100, 2)                       AS annual_interest_income,
    ROUND(total_pymnt - funded_amnt, 2)                            AS net_return,
    CASE WHEN default_flag = 1 THEN ROUND(recoveries / NULLIF(funded_amnt,0) * 100, 2) END AS recovery_rate_pct
FROM clean
"""

QUALITY_SQL = """
SELECT
    (SELECT count(*) FROM loans)                                            AS loans,
    (SELECT count(DISTINCT vintage_quarter) FROM loans)                     AS vintages,
    (SELECT min(issue_date) FROM loans)                                     AS first_issue,
    (SELECT max(issue_date) FROM loans)                                     AS last_issue,
    (SELECT sum(resolved_flag) FROM loans)                                  AS resolved_loans,
    (SELECT round(avg(default_flag) * 100, 2) FROM loans WHERE resolved_flag = 1) AS default_rate_resolved_pct,
    (SELECT round(avg(default_flag) * 100, 2) FROM loans)                   AS default_rate_all_pct,
    (SELECT count(*) FROM loans WHERE annual_inc <= 0 OR annual_inc IS NULL) AS invalid_income,
    (SELECT count(*) FROM loans WHERE dti < 0 OR dti > 100)                 AS invalid_dti,
    (SELECT count(*) FROM loans WHERE int_rate_pct <= 0 OR int_rate_pct > 40) AS invalid_rate,
    (SELECT count(*) FROM loans WHERE credit_hist_months < 0)               AS invalid_credit_history,
    (SELECT count(*) FROM loans WHERE issue_date IS NULL)                   AS missing_issue_date,
    (SELECT count(*) FROM loans WHERE loan_amnt <= 0 OR installment <= 0)   AS invalid_amounts,
    (SELECT count(*) FROM loans WHERE revol_util_pct > 100)                 AS revol_util_over_100
"""

NULLS_SQL = """
SELECT column_name,
       round(sum(CASE WHEN nulls > 0 THEN 1 ELSE 0 END) * 100.0 / count(*), 2) AS pct_columns_with_nulls
FROM (
  SELECT * FROM (SUMMARIZE SELECT * FROM loans)
)
GROUP BY 1 ORDER BY 1
"""


def main() -> None:
    # 2 GB box, 1 core: clean one vintage at a time, then stream the union out.
    con = duckdb.connect(config={"memory_limit": "900MB", "threads": 1})
    con.execute("SET preserve_insertion_order=false")
    partdir = CLEAN / "parts"
    partdir.mkdir(parents=True, exist_ok=True)
    for src in sorted(PARTS.glob("*.parquet")):
        dst = partdir / src.name
        if dst.exists():
            continue
        con.execute(f"CREATE OR REPLACE VIEW raw AS SELECT {COLS} FROM read_parquet('{src}')")
        con.execute(CLEAN_SQL)
        con.execute(DERIVE_SQL)
        con.execute(f"COPY loans TO '{dst}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        print("  cleaned", src.stem, flush=True)
    out = CLEAN / "loans.parquet"
    con.execute("DROP TABLE IF EXISTS loans")
    con.execute("DROP VIEW IF EXISTS loans")
    con.execute(f"CREATE OR REPLACE VIEW loans AS SELECT * FROM read_parquet('{partdir}/*.parquet')")
    con.execute(f"COPY loans TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    q = con.execute(QUALITY_SQL).df().to_dict(orient="records")[0]
    per_col = con.execute("""
        SELECT column_name, round(null_percentage, 2) AS null_pct, approx_unique AS approx_distinct
        FROM (SUMMARIZE SELECT * FROM loans) ORDER BY null_percentage DESC
    """).df()
    report = {
        "source": "https://resources.lendingclub.com/LoanStats_YYYYQn.csv.zip",
        "rows": int(q["loans"]),
        "vintages": int(q["vintages"]),
        "issue_date_range": [str(q["first_issue"]), str(q["last_issue"])],
        "resolved_loans": int(q["resolved_loans"]),
        "default_rate_resolved_pct": float(q["default_rate_resolved_pct"]),
        "default_rate_all_pct": float(q["default_rate_all_pct"]),
        "invalid": {
            "income_zero_or_null": int(q["invalid_income"]),
            "dti_out_of_range": int(q["invalid_dti"]),
            "interest_rate_out_of_range": int(q["invalid_rate"]),
            "credit_history_negative": int(q["invalid_credit_history"]),
            "missing_issue_date": int(q["missing_issue_date"]),
            "amounts_non_positive": int(q["invalid_amounts"]),
            "revolving_utilisation_over_100": int(q["revol_util_over_100"]),
        },
        "columns_with_nulls": per_col.to_dict(orient="records"),
    }
    (ROOT / "data" / "quality_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "columns_with_nulls"}, indent=2))
    print("\nworst null columns:")
    print(per_col.head(12).to_string(index=False))
    print(f"\nsaved {out}")


if __name__ == "__main__":
    main()
