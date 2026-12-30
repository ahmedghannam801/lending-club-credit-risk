-- =====================================================================
-- Analysis queries against the star schema.
-- Every block starts with "@query:" (name used for the CSV export) and
-- "@question:" (the business question it answers).
-- Run with: python src/04_run_analysis.py
-- =====================================================================
SET schema 'warehouse';

-- @query: q01_portfolio_by_vintage
-- @question: How did origination volume, pricing and realised default rate move quarter by quarter?
SELECT
    year_quarter,
    count(*)                                                          AS loans,
    round(sum(funded_amnt) / 1e6, 1)                                  AS funded_mm,
    round(avg(int_rate_pct), 2)                                       AS avg_rate_pct,
    round(avg(loan_amnt), 0)                                          AS avg_loan,
    round(sum(resolved_flag) * 100.0 / count(*), 1)                   AS resolved_pct,
    round(avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100, 2) AS default_rate_pct
FROM v_loans
GROUP BY 1
ORDER BY 1;

-- @query: q02_grade_risk_and_margin
-- @question: Does the interest charged at each grade cover the loss that grade actually produces?
-- Comparing an annual rate to a lifetime default rate would flatter every grade, so this
-- query uses realised money instead: interest actually collected and net return per funded
-- dollar on resolved loans, against expected loss = PD x (1 - recovery).
SELECT
    grade,
    count(*)                                                          AS loans,
    round(sum(funded_amnt) / 1e6, 1)                                  AS funded_mm,
    round(avg(int_rate_pct), 2)                                       AS avg_rate_pct,
    round(avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100, 2) AS default_rate_pct,
    round(avg(CASE WHEN resolved_flag = 1 THEN recovery_rate_pct END), 2)  AS avg_recovery_pct,
    round(avg(CASE WHEN resolved_flag = 1
                   THEN default_flag * (1 - coalesce(recovery_rate_pct, 0) / 100) END) * 100, 2) AS expected_loss_pct,
    round(sum(total_rec_int) / sum(funded_amnt) * 100, 2)             AS interest_collected_pct,
    round(avg(CASE WHEN resolved_flag = 1 THEN net_return / funded_amnt * 100 END), 2) AS net_return_pct
FROM v_loans
GROUP BY 1
ORDER BY 1;

-- @query: q03_purpose_risk
-- @question: Which loan purposes default most, once small-sample purposes are filtered out?
-- Wilson 95% lower bound is used so a 400-loan purpose cannot outrank a 400k-loan one on noise.
WITH p AS (
    SELECT purpose_group, count(*) AS loans, sum(default_flag) AS defaults,
           avg(default_flag) AS p
    FROM v_loans WHERE resolved_flag = 1 GROUP BY 1
)
SELECT
    purpose_group,
    loans,
    defaults,
    round(p * 100, 2) AS default_rate_pct,
    round(((p + 1.9208 / loans - 1.96 * sqrt(p * (1 - p) / loans + 0.9604 / (loans * loans)))
           / (1 + 3.8416 / loans)) * 100, 2) AS wilson_lower_pct,
    round(avg_rate, 2) AS avg_rate_pct
FROM (
    SELECT p.*, (SELECT avg(int_rate_pct) FROM v_loans v WHERE v.purpose_group = p.purpose_group) AS avg_rate
    FROM p WHERE loans >= 5000
)
ORDER BY wilson_lower_pct DESC;

-- @query: q04_term_comparison
-- @question: Do 60-month loans earn their extra risk?
SELECT
    term_label,
    count(*)                                                          AS loans,
    round(avg(loan_amnt), 0)                                          AS avg_loan,
    round(avg(int_rate_pct), 2)                                       AS avg_rate_pct,
    round(avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100, 2) AS default_rate_pct,
    round(avg(CASE WHEN resolved_flag = 1 THEN recovery_rate_pct END), 2)  AS avg_recovery_pct
FROM v_loans
GROUP BY 1
ORDER BY 1;

-- @query: q05_income_dti_matrix
-- @question: Where in the income/DTI grid does default risk concentrate?
SELECT
    income_band,
    round(avg(CASE WHEN dti_band = '1. <10'  THEN default_flag END) * 100, 1) AS dti_lt10,
    round(avg(CASE WHEN dti_band = '2. 10-20' THEN default_flag END) * 100, 1) AS dti_10_20,
    round(avg(CASE WHEN dti_band = '3. 20-30' THEN default_flag END) * 100, 1) AS dti_20_30,
    round(avg(CASE WHEN dti_band = '4. 30-40' THEN default_flag END) * 100, 1) AS dti_30_40,
    round(avg(CASE WHEN dti_band = '5. 40+'   THEN default_flag END) * 100, 1) AS dti_40plus,
    count(*) AS loans
FROM v_loans
WHERE resolved_flag = 1
GROUP BY 1
ORDER BY 1;

-- @query: q06_state_risk
-- @question: Which states carry the most funded volume, and are the riskiest ones priced for it?
SELECT
    state,
    region,
    count(*)                                                          AS loans,
    round(sum(funded_amnt) / 1e6, 1)                                  AS funded_mm,
    round(avg(int_rate_pct), 2)                                       AS avg_rate_pct,
    round(avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100, 2) AS default_rate_pct
FROM v_loans
GROUP BY 1, 2
HAVING count(*) >= 10000
ORDER BY funded_mm DESC
LIMIT 15;

-- @query: q07_rate_band_risk
-- @question: Is the risk-based pricing curve actually monotonic in realised default?
SELECT
    rate_band,
    count(*)                                                          AS loans,
    round(sum(funded_amnt) / 1e6, 1)                                  AS funded_mm,
    round(avg(int_rate_pct), 2)                                       AS avg_rate_pct,
    round(avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100, 2) AS default_rate_pct
FROM v_loans
GROUP BY 1
ORDER BY 1;

-- @query: q08_credit_history_by_grade
-- @question: Does a long credit history offset a weak grade?
SELECT
    CASE
        WHEN credit_hist_months IS NULL THEN 'unknown'
        WHEN credit_hist_months < 60    THEN '1. <5y'
        WHEN credit_hist_months < 120   THEN '2. 5-10y'
        WHEN credit_hist_months < 200   THEN '3. 10-16y'
        ELSE '4. 16y+'
    END AS credit_history_band,
    round(avg(CASE WHEN grade IN ('A','B') THEN default_flag END) * 100, 2) AS low_risk_grade,
    round(avg(CASE WHEN grade IN ('C','D') THEN default_flag END) * 100, 2) AS medium_risk_grade,
    round(avg(CASE WHEN grade IN ('E','F','G') THEN default_flag END) * 100, 2) AS high_risk_grade,
    count(*) AS loans
FROM v_loans
WHERE resolved_flag = 1
GROUP BY 1
ORDER BY 1;

-- @query: q09_loan_to_income
-- @question: How much does borrowing multiple of income add to default risk?
SELECT
    CASE
        WHEN loan_to_income_pct IS NULL THEN 'unknown'
        WHEN loan_to_income_pct < 10    THEN '1. <10%'
        WHEN loan_to_income_pct < 20    THEN '2. 10-20%'
        WHEN loan_to_income_pct < 30    THEN '3. 20-30%'
        WHEN loan_to_income_pct < 50    THEN '4. 30-50%'
        ELSE '5. 50%+'
    END AS loan_to_income_band,
    count(*)                                                          AS loans,
    round(avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100, 2) AS default_rate_pct,
    round(avg(int_rate_pct), 2)                                       AS avg_rate_pct
FROM v_loans
GROUP BY 1
ORDER BY 1;

-- @query: q10_rolling_origination
-- @question: What did the monthly origination trend look like, and how did the risk mix shift with it?
WITH m AS (
    SELECT year_month,
           sum(funded_amnt) AS funded,
           avg(CASE WHEN grade IN ('E','F','G') THEN 1.0 ELSE 0 END) * 100 AS high_risk_share
    FROM v_loans GROUP BY 1
)
SELECT
    year_month,
    round(funded / 1e6, 1)                                            AS funded_mm,
    round(avg(funded) OVER (ORDER BY year_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) / 1e6, 1) AS rolling_3m_funded_mm,
    round(high_risk_share, 1)                                         AS high_risk_share_pct
FROM m
ORDER BY year_month;

-- @query: q11_purpose_rank_by_term
-- @question: Within each term, which purposes rank worst on default?
SELECT
    term_label,
    purpose_group,
    loans,
    default_rate_pct,
    rank() OVER (PARTITION BY term_label ORDER BY default_rate_pct DESC) AS risk_rank
FROM (
    SELECT term_label, purpose_group, count(*) AS loans,
           round(avg(CASE WHEN resolved_flag = 1 THEN default_flag END) * 100, 2) AS default_rate_pct
    FROM v_loans
    WHERE resolved_flag = 1
    GROUP BY 1, 2
    HAVING count(*) >= 1000
)
ORDER BY term_label, risk_rank;

-- @query: q12_risk_mix_by_year
-- @question: Did the book get riskier over the three years of originations?
SELECT
    year,
    count(*)                                                          AS loans,
    round(sum(funded_amnt) / 1e6, 1)                                  AS funded_mm,
    round(sum(CASE WHEN risk_band = 'Low risk'    THEN funded_amnt END) / sum(funded_amnt) * 100, 1) AS low_risk_pct,
    round(sum(CASE WHEN risk_band = 'Medium risk' THEN funded_amnt END) / sum(funded_amnt) * 100, 1) AS medium_risk_pct,
    round(sum(CASE WHEN risk_band = 'High risk'   THEN funded_amnt END) / sum(funded_amnt) * 100, 1) AS high_risk_pct,
    round(avg(int_rate_pct), 2)                                       AS avg_rate_pct
FROM v_loans
GROUP BY 1
ORDER BY 1;

-- @query: q13_chargeoff_severity
-- @question: When a loan charges off, how much is actually recovered, by grade?
SELECT
    grade,
    count(*) FILTER (WHERE default_flag = 1)                          AS charged_off_loans,
    round(sum(funded_amnt) FILTER (WHERE default_flag = 1) / 1e6, 1)  AS charged_off_mm,
    round(avg(recovery_rate_pct) FILTER (WHERE default_flag = 1), 2)  AS avg_recovery_pct,
    round(sum(recoveries) FILTER (WHERE default_flag = 1) / 1e6, 1)   AS recovered_mm,
    round(avg(net_return) FILTER (WHERE resolved_flag = 1), 0)        AS avg_net_return_per_loan
FROM v_loans
GROUP BY 1
ORDER BY 1;

-- @query: q14_concentration
-- @question: How concentrated is the book, and how much of it sits in the riskiest 20% of borrowers?
WITH ranked AS (
    SELECT funded_amnt,
           ntile(100) OVER (ORDER BY loan_amnt DESC) AS pct_bucket,
           ntile(5)   OVER (ORDER BY grade_num DESC) AS risk_quintile,
           default_flag, resolved_flag
    FROM v_loans
)
SELECT
    'top 1% of loans'  AS segment, round(sum(CASE WHEN pct_bucket = 1  THEN funded_amnt END) / sum(funded_amnt) * 100, 1) AS share_of_funded_pct,
    round(avg(CASE WHEN pct_bucket = 1 AND resolved_flag = 1 THEN default_flag END) * 100, 2) AS default_rate_pct
FROM ranked
UNION ALL
SELECT 'top 10% of loans', round(sum(CASE WHEN pct_bucket <= 10 THEN funded_amnt END) / sum(funded_amnt) * 100, 1),
       round(avg(CASE WHEN pct_bucket <= 10 AND resolved_flag = 1 THEN default_flag END) * 100, 2) FROM ranked
UNION ALL
SELECT 'riskiest 20% (by grade)', round(sum(CASE WHEN risk_quintile = 1 THEN funded_amnt END) / sum(funded_amnt) * 100, 1),
       round(avg(CASE WHEN risk_quintile = 1 AND resolved_flag = 1 THEN default_flag END) * 100, 2) FROM ranked;
