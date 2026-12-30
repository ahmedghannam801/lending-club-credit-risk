-- =====================================================================
-- Star schema for the Lending Club credit-risk warehouse (DuckDB).
-- Grain of the fact table: one row per funded loan.
-- Written in portable ANSI SQL where possible; the few DuckDB-specific
-- conveniences (read_parquet, CREATE OR REPLACE) are marked.
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS warehouse;
SET schema 'warehouse';

-- ---------------------------------------------------------------------
-- Dimensions
-- ---------------------------------------------------------------------

-- Calendar dimension, one row per month of origination (loans are issued
-- monthly, so month grain is enough and keeps the table small).
CREATE OR REPLACE TABLE dim_date AS
SELECT
    CAST(strftime(issue_date, '%Y%m') AS INTEGER) AS date_key,
    date_trunc('month', issue_date)::DATE         AS month_start,
    year(issue_date)                              AS year,
    quarter(issue_date)                           AS quarter,
    CAST(year(issue_date) AS VARCHAR) || '-Q' || CAST(quarter(issue_date) AS VARCHAR) AS year_quarter,
    month(issue_date)                             AS month_num,
    strftime(issue_date, '%b')                    AS month_name,
    strftime(issue_date, '%Y-%m')                 AS year_month
FROM (SELECT DISTINCT issue_date FROM loans);

-- Lending Club risk grade. sub_grade is the operating grade (35 levels);
-- grade_num lets reports sort A1..G5 without string tricks.
CREATE OR REPLACE TABLE dim_grade AS
SELECT
    row_number() OVER (ORDER BY grade, sub_grade)  AS grade_key,
    grade,
    sub_grade,
    ascii(grade) - ascii('A') + 1                  AS grade_num,
    CASE
        WHEN grade IN ('A','B') THEN 'Low risk'
        WHEN grade IN ('C','D') THEN 'Medium risk'
        ELSE 'High risk'
    END                                            AS risk_band
FROM (SELECT DISTINCT grade, sub_grade FROM loans);

-- Loan purpose, grouped into the buckets used in the analysis.
CREATE OR REPLACE TABLE dim_purpose AS
SELECT
    row_number() OVER (ORDER BY purpose) AS purpose_key,
    purpose,
    CASE
        WHEN purpose = 'debt_consolidation' THEN 'Debt consolidation'
        WHEN purpose = 'credit_card'        THEN 'Credit card'
        WHEN purpose IN ('home_improvement','house') THEN 'Home'
        WHEN purpose IN ('small_business')  THEN 'Small business'
        WHEN purpose IN ('car','major_purchase','medical','moving','vacation','wedding') THEN 'Big-ticket purchase'
        ELSE 'Other'
    END AS purpose_group
FROM (SELECT DISTINCT purpose FROM loans);

-- Borrower state + US Census region.
CREATE OR REPLACE TABLE dim_state AS
SELECT
    row_number() OVER (ORDER BY addr_state) AS state_key,
    addr_state AS state,
    CASE
        WHEN addr_state IN ('CT','ME','MA','NH','RI','VT','NJ','NY','PA') THEN 'Northeast'
        WHEN addr_state IN ('IL','IN','MI','OH','WI','IA','KS','MN','MO','NE','ND','SD') THEN 'Midwest'
        WHEN addr_state IN ('DE','FL','GA','MD','NC','SC','VA','DC','WV','AL','KY','MS','TN','AR','LA','OK','TX') THEN 'South'
        WHEN addr_state IN ('AZ','CO','ID','MT','NV','NM','UT','WY','AK','CA','HI','OR','WA') THEN 'West'
        ELSE 'Other/territory'
    END AS region
FROM (SELECT DISTINCT addr_state FROM loans);

-- Loan term.
CREATE OR REPLACE TABLE dim_term AS
SELECT
    row_number() OVER (ORDER BY term_months) AS term_key,
    term_months,
    CAST(term_months AS VARCHAR) || ' months' AS term_label
FROM (SELECT DISTINCT term_months FROM loans);

-- Borrower profile dimension: the application-time attributes that are not
-- already their own dimension (income, DTI, housing, employment, verification).
CREATE OR REPLACE TABLE dim_borrower AS
SELECT
    row_number() OVER (ORDER BY income_band, dti_band, home_ownership, emp_band, verification_status) AS borrower_key,
    income_band,
    dti_band,
    home_ownership,
    emp_band,
    verification_status
FROM (
    SELECT DISTINCT
        income_band,
        dti_band,
        home_ownership,
        CASE
            WHEN emp_length_years IS NULL THEN '9. unknown'
            WHEN emp_length_years < 1    THEN '1. <1y'
            WHEN emp_length_years < 3    THEN '2. 1-3y'
            WHEN emp_length_years < 6    THEN '3. 3-6y'
            WHEN emp_length_years < 10   THEN '4. 6-10y'
            ELSE '5. 10y+'
        END AS emp_band,
        verification_status
    FROM loans
);

-- ---------------------------------------------------------------------
-- Fact table
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_loan AS
SELECT
    l.loan_key,
    d.date_key,
    g.grade_key,
    p.purpose_key,
    s.state_key,
    t.term_key,
    b.borrower_key,
    l.loan_amnt,
    l.funded_amnt,
    l.installment,
    l.int_rate_pct,
    l.rate_band,
    l.annual_inc,
    l.dti,
    l.revol_util_pct,
    l.delinq_2yrs,
    l.inq_last_6mths,
    l.open_acc,
    l.pub_rec,
    l.credit_hist_months,
    l.loan_to_income_pct,
    l.annual_interest_income,
    l.status_group,
    l.resolved_flag,
    l.default_flag,
    l.total_pymnt,
    l.total_rec_prncp,
    l.total_rec_int,
    l.recoveries,
    l.out_prncp,
    l.net_return,
    l.recovery_rate_pct
FROM loans l
JOIN dim_date     d ON d.date_key   = CAST(strftime(l.issue_date, '%Y%m') AS INTEGER)
JOIN dim_grade    g ON g.grade = l.grade AND g.sub_grade = l.sub_grade
JOIN dim_purpose  p ON p.purpose = l.purpose
JOIN dim_state    s ON s.state = l.addr_state
JOIN dim_term     t ON t.term_months = l.term_months
JOIN dim_borrower b
  ON b.income_band = l.income_band
 AND b.dti_band = l.dti_band
 AND b.home_ownership = l.home_ownership
 AND b.verification_status = l.verification_status
 AND b.emp_band = CASE
        WHEN l.emp_length_years IS NULL THEN '9. unknown'
        WHEN l.emp_length_years < 1    THEN '1. <1y'
        WHEN l.emp_length_years < 3    THEN '2. 1-3y'
        WHEN l.emp_length_years < 6    THEN '3. 3-6y'
        WHEN l.emp_length_years < 10   THEN '4. 6-10y'
        ELSE '5. 10y+' END;

-- Reporting view: the fact joined to its dimensions, one flat row per loan.
CREATE OR REPLACE VIEW v_loans AS
SELECT
    f.*,
    d.year, d.quarter, d.year_quarter, d.year_month, d.month_num, d.month_name,
    g.grade, g.sub_grade, g.grade_num, g.risk_band,
    p.purpose, p.purpose_group,
    s.state, s.region,
    t.term_label,
    b.income_band, b.dti_band, b.home_ownership, b.emp_band, b.verification_status,
    f.rate_band
FROM fact_loan f
JOIN dim_date d     ON d.date_key = f.date_key
JOIN dim_grade g    ON g.grade_key = f.grade_key
JOIN dim_purpose p  ON p.purpose_key = f.purpose_key
JOIN dim_state s    ON s.state_key = f.state_key
JOIN dim_term t     ON t.term_key = f.term_key
JOIN dim_borrower b ON b.borrower_key = f.borrower_key;
