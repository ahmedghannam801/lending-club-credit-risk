-- =====================================================================
-- Data-quality checks. Each row should read PASS or FAIL.
-- =====================================================================
SET schema 'warehouse';

-- @query: qc01_row_integrity
-- @question: Does the fact table keep every loan exactly once, and do the joins hold?
SELECT
    (SELECT count(*) FROM loans)                                  AS source_loans,
    (SELECT count(*) FROM fact_loan)                              AS fact_rows,
    (SELECT count(*) FROM loans) - (SELECT count(*) FROM fact_loan) AS lost_in_join,
    CASE WHEN (SELECT count(*) FROM loans) = (SELECT count(*) FROM fact_loan) THEN 'PASS' ELSE 'FAIL' END AS result;

-- @query: qc02_key_uniqueness
-- @question: Are the dimension keys unique (no fan-out on join)?
SELECT 'dim_date' AS dim, count(*) AS rows, count(DISTINCT date_key) AS distinct_keys FROM dim_date
UNION ALL SELECT 'dim_grade',    count(*), count(DISTINCT grade_key)    FROM dim_grade
UNION ALL SELECT 'dim_purpose',  count(*), count(DISTINCT purpose_key)  FROM dim_purpose
UNION ALL SELECT 'dim_state',    count(*), count(DISTINCT state_key)    FROM dim_state
UNION ALL SELECT 'dim_term',     count(*), count(DISTINCT term_key)     FROM dim_term
UNION ALL SELECT 'dim_borrower', count(*), count(DISTINCT borrower_key) FROM dim_borrower
UNION ALL SELECT 'fact_loan',    count(*), count(DISTINCT loan_key)     FROM fact_loan;

-- @query: qc03_range_checks
-- @question: Are there impossible values left in the fact table?
SELECT
    count(*) FILTER (WHERE loan_amnt <= 0 OR funded_amnt <= 0)        AS non_positive_amounts,
    count(*) FILTER (WHERE int_rate_pct <= 0 OR int_rate_pct > 40)    AS impossible_rates,
    count(*) FILTER (WHERE dti < 0 OR dti > 100)                      AS impossible_dti,
    count(*) FILTER (WHERE annual_inc < 0)                            AS negative_income,
    count(*) FILTER (WHERE credit_hist_months < 0)                    AS negative_credit_history,
    count(*) FILTER (WHERE default_flag NOT IN (0,1))                 AS bad_default_flag
FROM fact_loan;

-- @query: qc04_status_distribution
-- @question: What share of the book has a known outcome?
SELECT status_group, count(*) AS loans, round(count(*) * 100.0 / sum(count(*)) OVER (), 2) AS pct
FROM fact_loan GROUP BY 1 ORDER BY 2 DESC;

-- @query: qc05_null_impact
-- @question: How much of the book would be lost if nulls were dropped row-wise?
SELECT
    count(*)                                                          AS rows_total,
    count(*) FILTER (WHERE dti IS NULL)                               AS dti_null,
    count(*) FILTER (WHERE annual_inc IS NULL OR annual_inc <= 0)     AS income_null_or_zero,
    count(*) FILTER (WHERE revol_util_pct IS NULL)                    AS revol_util_null,
    count(*) FILTER (WHERE dti IS NULL OR annual_inc IS NULL OR annual_inc <= 0
                        OR revol_util_pct IS NULL)                    AS any_key_null,
    round(count(*) FILTER (WHERE dti IS NULL OR annual_inc IS NULL OR annual_inc <= 0
                        OR revol_util_pct IS NULL) * 100.0 / count(*), 2) AS any_key_null_pct
FROM fact_loan;
