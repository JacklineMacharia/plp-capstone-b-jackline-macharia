-- PesaPap capstone (Track B): every SQL query used in notebooks/03_analysis.ipynb and src/build_reports.py.
-- Dialect: SQLite 3.25+. Each query starts with an id in square brackets and the business question it answers.
--
-- Definitions used throughout
--   successful transaction : status = 'Success' (view ok_txn)
--   net revenue            : amount x the product's fee_pct / 100 (fee percentages are assumptions)
--   activated user         : a user with at least one successful transaction
--   as-of date             : the latest transaction date in the data
--   churned user           : an activated user with no successful transaction in the last 30 days before the as-of date
--   day-90 retained        : a successful transaction 61 to 90 days after signup
--
-- Required SQL features: JOIN [q1, q3, q6], GROUP BY with HAVING [q2, q3, q7], window functions [q3, q4, q5, q7, q8, q10].


-- [setup] Business question: how do we analyse only successful payments, with the revenue each one earns?
CREATE VIEW IF NOT EXISTS ok_txn AS
SELECT t.txn_id,
       t.user_id,
       t.txn_date,
       t.product,
       t.amount,
       ROUND(t.amount * p.fee_pct / 100.0, 2) AS net_revenue_kes
FROM transactions AS t
JOIN products     AS p ON p.product = t.product
WHERE t.status = 'Success';


-- [v1] Business question: did the clean data load completely, and do all links between tables resolve?
SELECT 'users' AS table_name,
       COUNT(*) AS row_count,
       SUM(acquisition_channel NOT IN (SELECT acquisition_channel FROM channels)) AS broken_links
FROM users
UNION ALL
SELECT 'transactions',
       COUNT(*),
       SUM(user_id NOT IN (SELECT user_id FROM users)) + SUM(product NOT IN (SELECT product FROM products))
FROM transactions
UNION ALL
SELECT 'rejected_transactions', COUNT(*), 0 FROM rejected_transactions
UNION ALL
SELECT 'products', COUNT(*), 0 FROM products
UNION ALL
SELECT 'channels', COUNT(*), 0 FROM channels;


-- [q0] Business question: how many records did cleaning set aside, and why?
SELECT reject_reason,
       COUNT(*)                                                 AS rows_rejected,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)       AS pct_of_rejected
FROM rejected_transactions
GROUP BY reject_reason
ORDER BY rows_rejected DESC;


-- [q1] Business question: which acquisition channels earn back what they cost? Compares net revenue per sign-up
-- with the cost per sign-up (payback ratio above 1 means the channel has paid for itself so far).
SELECT u.acquisition_channel                                         AS channel,
       COUNT(*)                                                      AS signups,
       SUM(COALESCE(s.txns, 0) > 0)                                  AS activated_users,
       ROUND(100.0 * SUM(COALESCE(s.txns, 0) > 0) / COUNT(*), 1)     AS activation_rate_pct,
       ROUND(AVG(COALESCE(s.net_revenue_kes, 0)), 1)                 AS net_revenue_per_signup_kes,
       c.cost_per_signup_kes                                         AS cost_per_signup_kes,
       ROUND(AVG(COALESCE(s.net_revenue_kes, 0)) / c.cost_per_signup_kes, 2) AS payback_ratio
FROM users    AS u
JOIN channels AS c ON c.acquisition_channel = u.acquisition_channel
LEFT JOIN (
    SELECT user_id, COUNT(*) AS txns, SUM(net_revenue_kes) AS net_revenue_kes
    FROM ok_txn
    GROUP BY user_id
) AS s ON s.user_id = u.user_id
GROUP BY u.acquisition_channel, c.cost_per_signup_kes
ORDER BY payback_ratio DESC;


-- [q2] Business question: which counties have the weakest activation, revenue and retention? Only counties with
-- at least 500 sign-ups are shown (HAVING), so small groups do not distort the comparison.
WITH as_of AS (
    SELECT MAX(txn_date) AS as_of_date FROM transactions
),
per_user AS (
    SELECT u.user_id,
           u.county,
           COUNT(o.txn_id)                  AS txns,
           COALESCE(SUM(o.net_revenue_kes), 0) AS net_revenue_kes,
           MAX(o.txn_date)                  AS last_txn_date
    FROM users AS u
    LEFT JOIN ok_txn AS o ON o.user_id = u.user_id
    GROUP BY u.user_id, u.county
)
SELECT county,
       COUNT(*)                                                         AS signups,
       ROUND(100.0 * SUM(txns > 0) / COUNT(*), 1)                       AS activation_rate_pct,
       ROUND(AVG(net_revenue_kes), 1)                                   AS net_revenue_per_signup_kes,
       SUM(txns > 0)                                                    AS activated_users,
       SUM(txns > 0 AND julianday((SELECT as_of_date FROM as_of)) - julianday(last_txn_date) > 30) AS churned_users,
       ROUND(100.0 * SUM(txns > 0 AND julianday((SELECT as_of_date FROM as_of)) - julianday(last_txn_date) > 30)
             / SUM(txns > 0), 1)                                        AS churn_rate_pct
FROM per_user
GROUP BY county
HAVING COUNT(*) >= 500
ORDER BY churn_rate_pct DESC;


-- [q3] Business question: which products carry the volume and the revenue? Keeps products with more than
-- 1,000 successful transactions and shows each product's share of payment value and of net revenue.
SELECT o.product,
       p.category,
       p.fee_pct,
       COUNT(*)                                                       AS transactions,
       ROUND(SUM(o.amount))                                           AS gpv_kes,
       ROUND(100.0 * SUM(o.amount) / SUM(SUM(o.amount)) OVER (), 1)   AS pct_of_gpv,
       ROUND(SUM(o.net_revenue_kes))                                  AS net_revenue_kes,
       ROUND(100.0 * SUM(o.net_revenue_kes) / SUM(SUM(o.net_revenue_kes)) OVER (), 1) AS pct_of_net_revenue,
       ROUND(AVG(o.amount))                                           AS avg_txn_value_kes
FROM ok_txn   AS o
JOIN products AS p ON p.product = o.product
GROUP BY o.product, p.category, p.fee_pct
HAVING COUNT(*) > 1000
ORDER BY net_revenue_kes DESC;


-- [q4] Business question: how are monthly active users and net revenue moving, and is revenue growing month on month?
-- The last month is partial (the data stops on the as-of date), so it is flagged and growth uses revenue per day.
WITH monthly AS (
    SELECT strftime('%Y-%m', txn_date)           AS month,
           COUNT(DISTINCT user_id)               AS active_users,
           COUNT(*)                              AS transactions,
           ROUND(SUM(amount))                    AS gpv_kes,
           ROUND(SUM(net_revenue_kes))           AS net_revenue_kes,
           COUNT(DISTINCT txn_date)              AS days_with_data,
           CAST(strftime('%d', date(strftime('%Y-%m', txn_date) || '-01', '+1 month', '-1 day')) AS INTEGER) AS days_in_month
    FROM ok_txn
    GROUP BY strftime('%Y-%m', txn_date)
),
with_prev AS (
    SELECT *,
           ROUND(1.0 * net_revenue_kes / days_with_data, 1)                                AS revenue_per_day_kes,
           LAG(ROUND(1.0 * net_revenue_kes / days_with_data, 1)) OVER (ORDER BY month)      AS prev_revenue_per_day_kes
    FROM monthly
)
SELECT month,
       active_users,
       transactions,
       gpv_kes,
       net_revenue_kes,
       revenue_per_day_kes,
       ROUND(100.0 * (revenue_per_day_kes - prev_revenue_per_day_kes) / prev_revenue_per_day_kes, 1) AS mom_growth_pct,
       CASE WHEN prev_revenue_per_day_kes IS NULL                  THEN 'First month'
            WHEN revenue_per_day_kes > prev_revenue_per_day_kes * 1.05 THEN 'Growth'
            WHEN revenue_per_day_kes < prev_revenue_per_day_kes * 0.95 THEN 'Decline'
            ELSE 'Flat (within 5%)' END                            AS trend,
       CASE WHEN days_with_data < days_in_month THEN 'Partial month' ELSE 'Full month' END AS coverage
FROM with_prev
ORDER BY month;


-- [q5] Business question: how do counties rank on net revenue per sign-up? RANK() gives tied counties the same position.
SELECT county,
       signups,
       net_revenue_per_signup_kes,
       RANK() OVER (ORDER BY net_revenue_per_signup_kes DESC) AS revenue_rank
FROM (
    SELECT u.county,
           COUNT(DISTINCT u.user_id)                          AS signups,
           ROUND(1.0 * COALESCE(SUM(o.net_revenue_kes), 0) / COUNT(DISTINCT u.user_id), 1) AS net_revenue_per_signup_kes
    FROM users AS u
    LEFT JOIN ok_txn AS o ON o.user_id = u.user_id
    GROUP BY u.county
) AS by_county
ORDER BY revenue_rank;


-- [q6] Business question: of the users each channel brings in, how many are still transacting 61 to 90 days after
-- signing up (day-90 retention)? Also returns the counts needed for a significance test.
WITH retained AS (
    SELECT DISTINCT u.user_id
    FROM users  AS u
    JOIN ok_txn AS o ON o.user_id = u.user_id
    WHERE julianday(o.txn_date) - julianday(u.signup_date) BETWEEN 61 AND 90
)
SELECT u.acquisition_channel                                    AS channel,
       COUNT(*)                                                 AS signups,
       COUNT(r.user_id)                                         AS retained_day90,
       COUNT(*) - COUNT(r.user_id)                              AS not_retained_day90,
       ROUND(100.0 * COUNT(r.user_id) / COUNT(*), 1)            AS day90_retention_pct
FROM users AS u
LEFT JOIN retained AS r ON r.user_id = u.user_id
GROUP BY u.acquisition_channel
ORDER BY day90_retention_pct DESC;


-- [q7] Business question: where is churn concentrated? Shows churned users by county and channel and each group's
-- share of all churn. Only groups with at least 60 activated users are shown (HAVING).
WITH as_of AS (
    SELECT MAX(txn_date) AS as_of_date FROM transactions
),
per_user AS (
    SELECT u.user_id,
           u.county,
           u.acquisition_channel,
           MAX(o.txn_date) AS last_txn_date
    FROM users AS u
    JOIN ok_txn AS o ON o.user_id = u.user_id          -- activated users only
    GROUP BY u.user_id, u.county, u.acquisition_channel
),
flagged AS (
    SELECT *,
           CASE WHEN julianday((SELECT as_of_date FROM as_of)) - julianday(last_txn_date) > 30 THEN 1 ELSE 0 END AS churned
    FROM per_user
)
SELECT county,
       acquisition_channel                                               AS channel,
       COUNT(*)                                                          AS activated_users,
       SUM(churned)                                                      AS churned_users,
       ROUND(100.0 * SUM(churned) / COUNT(*), 1)                         AS churn_rate_pct,
       ROUND(100.0 * SUM(churned) / SUM(SUM(churned)) OVER (), 1)        AS share_of_all_churn_pct
FROM flagged
GROUP BY county, acquisition_channel
HAVING COUNT(*) >= 60
ORDER BY churn_rate_pct DESC;


-- [q8] Business question: for each signup month, what share of users is still transacting in each later month, and
-- which cells are incomplete because the data covers only part of that month? LAG gives the change from the previous month.
WITH cohorts AS (
    SELECT strftime('%Y-%m', signup_date) AS cohort_month, COUNT(*) AS cohort_size
    FROM users
    GROUP BY strftime('%Y-%m', signup_date)
),
activity AS (
    SELECT DISTINCT strftime('%Y-%m', u.signup_date) AS cohort_month,
                    u.user_id,
                    strftime('%Y-%m', o.txn_date)    AS activity_month
    FROM users  AS u
    JOIN ok_txn AS o ON o.user_id = u.user_id
),
offsets (month_offset) AS (
    VALUES (0), (1), (2), (3), (4), (5), (6), (7), (8), (9)
),
data_window AS (
    SELECT strftime('%Y-%m', MIN(txn_date)) AS first_month,
           strftime('%Y-%m', MAX(txn_date)) AS last_month,
           CAST(strftime('%d', MAX(txn_date)) AS INTEGER) AS last_day,
           CAST(strftime('%d', date(strftime('%Y-%m', MAX(txn_date)) || '-01', '+1 month', '-1 day')) AS INTEGER) AS days_in_last_month
    FROM transactions
),
grid AS (
    SELECT c.cohort_month, c.cohort_size, o.month_offset,
           strftime('%Y-%m', date(c.cohort_month || '-01', '+' || o.month_offset || ' month')) AS activity_month
    FROM cohorts AS c
    CROSS JOIN offsets AS o
),
retained AS (
    SELECT g.cohort_month, g.cohort_size, g.month_offset, g.activity_month,
           COUNT(DISTINCT a.user_id) AS retained_users
    FROM grid AS g
    LEFT JOIN activity AS a ON a.cohort_month = g.cohort_month AND a.activity_month = g.activity_month
    GROUP BY g.cohort_month, g.cohort_size, g.month_offset, g.activity_month
),
flagged AS (
    SELECT r.*,
           CASE WHEN r.activity_month > w.last_month THEN 'Not observed'
                WHEN r.activity_month = w.last_month AND w.last_day < w.days_in_last_month THEN 'Incomplete (partial month)'
                ELSE 'Complete' END AS cell_status
    FROM retained AS r
    CROSS JOIN data_window AS w
),
rates AS (
    SELECT *,
           CASE WHEN cell_status = 'Not observed' THEN NULL
                ELSE ROUND(100.0 * retained_users / cohort_size, 1) END AS retention_pct
    FROM flagged
)
SELECT cohort_month,
       cohort_size,
       month_offset,
       activity_month,
       retained_users,
       retention_pct,
       ROUND(retention_pct - LAG(retention_pct) OVER (PARTITION BY cohort_month ORDER BY month_offset), 1) AS change_pp,
       cell_status
FROM rates
ORDER BY cohort_month, month_offset;


-- [q9] Business question: how many users fall into each RFM segment, and how much revenue does each hold?
-- Recency = days since the last successful transaction, frequency = number of them, monetary = net revenue.
WITH as_of AS (
    SELECT MAX(txn_date) AS as_of_date FROM transactions
),
rfm_base AS (
    SELECT u.user_id,
           CAST(julianday((SELECT as_of_date FROM as_of)) - julianday(MAX(o.txn_date)) AS INTEGER) AS recency_days,
           COUNT(o.txn_id)                       AS frequency,
           COALESCE(SUM(o.net_revenue_kes), 0)   AS net_revenue_kes
    FROM users AS u
    LEFT JOIN ok_txn AS o ON o.user_id = u.user_id
    GROUP BY u.user_id
),
rfm_scored AS (
    SELECT *,
           CASE WHEN frequency = 0 THEN 0 WHEN recency_days <= 30 THEN 3 WHEN recency_days <= 90 THEN 2 ELSE 1 END AS r_score,
           CASE WHEN frequency = 0 THEN 0 WHEN frequency >= 20 THEN 3 WHEN frequency >= 8 THEN 2 ELSE 1 END       AS f_score,
           CASE WHEN frequency = 0 THEN 0 WHEN net_revenue_kes >= 400 THEN 3 WHEN net_revenue_kes >= 150 THEN 2 ELSE 1 END AS m_score
    FROM rfm_base
),
rfm_segments AS (
    SELECT *,
           CASE WHEN frequency = 0                                THEN 'Never transacted'
                WHEN r_score = 3 AND f_score >= 2                 THEN 'Champions'
                WHEN r_score = 3                                  THEN 'New / building'
                WHEN r_score = 2 AND f_score >= 2                 THEN 'Loyal, cooling'
                WHEN r_score = 1 AND f_score >= 2                 THEN 'At risk'
                WHEN r_score = 2                                  THEN 'Low engagement'
                ELSE 'Lost' END AS segment
    FROM rfm_scored
)
SELECT segment,
       COUNT(*)                                                         AS users,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM rfm_segments), 1) AS pct_of_users,
       ROUND(AVG(recency_days))                                         AS avg_recency_days,
       ROUND(AVG(frequency), 1)                                         AS avg_transactions,
       ROUND(SUM(net_revenue_kes))                                      AS net_revenue_kes,
       ROUND(100.0 * SUM(net_revenue_kes) / (SELECT SUM(net_revenue_kes) FROM rfm_segments), 1) AS pct_of_net_revenue
FROM rfm_segments
GROUP BY segment
ORDER BY net_revenue_kes DESC;


-- [q10] Business question: how concentrated is revenue? Splits users into ten equal groups by net revenue (NTILE)
-- and shows how much of the total each tenth earns.
WITH per_user AS (
    SELECT u.user_id, COALESCE(SUM(o.net_revenue_kes), 0) AS net_revenue_kes
    FROM users AS u
    LEFT JOIN ok_txn AS o ON o.user_id = u.user_id
    GROUP BY u.user_id
),
tenths AS (
    SELECT *, NTILE(10) OVER (ORDER BY net_revenue_kes DESC, user_id) AS revenue_tenth
    FROM per_user
)
SELECT revenue_tenth,
       COUNT(*)                                                                  AS users,
       ROUND(SUM(net_revenue_kes))                                               AS net_revenue_kes,
       ROUND(100.0 * SUM(net_revenue_kes) / SUM(SUM(net_revenue_kes)) OVER (), 1) AS pct_of_net_revenue,
       ROUND(100.0 * SUM(SUM(net_revenue_kes)) OVER (ORDER BY revenue_tenth) / SUM(SUM(net_revenue_kes)) OVER (), 1) AS cumulative_pct
FROM tenths
GROUP BY revenue_tenth
ORDER BY revenue_tenth;


-- [q11] Business question: for each user, what are their channel, county, net revenue and day-90 retention?
-- User-level values are needed for the significance tests (they are used in the notebook but never published).
SELECT u.user_id,
       u.acquisition_channel                       AS channel,
       u.county,
       COALESCE(SUM(o.net_revenue_kes), 0)         AS net_revenue_kes,
       COUNT(o.txn_id)                             AS payments,
       MAX(CASE WHEN julianday(o.txn_date) - julianday(u.signup_date) BETWEEN 61 AND 90 THEN 1 ELSE 0 END) AS retained_day90
FROM users AS u
LEFT JOIN ok_txn AS o ON o.user_id = u.user_id
GROUP BY u.user_id, u.acquisition_channel, u.county;


-- [d1] Business question: what is the monthly activity of each county and channel? (Aggregated table that feeds the
-- Looker Studio dashboard: no user-level data. Each user belongs to exactly one county and channel, so sums across
-- county and channel give correct totals for a month.)
WITH activity AS (
    SELECT strftime('%Y-%m', o.txn_date)    AS month,
           u.county,
           u.acquisition_channel            AS channel,
           COUNT(DISTINCT o.user_id)        AS active_users,
           COUNT(*)                         AS payments,
           ROUND(SUM(o.amount))             AS gpv_kes,
           ROUND(SUM(o.net_revenue_kes), 2) AS net_revenue_kes
    FROM ok_txn AS o
    JOIN users  AS u ON u.user_id = o.user_id
    GROUP BY strftime('%Y-%m', o.txn_date), u.county, u.acquisition_channel
),
signups AS (
    SELECT strftime('%Y-%m', signup_date) AS month,
           county,
           acquisition_channel            AS channel,
           COUNT(*)                       AS signups
    FROM users
    GROUP BY strftime('%Y-%m', signup_date), county, acquisition_channel
),
combined AS (
    SELECT month, county, channel, 0 AS signups, active_users, payments, gpv_kes, net_revenue_kes FROM activity
    UNION ALL
    SELECT month, county, channel, signups, 0, 0, 0, 0 FROM signups
)
SELECT month,
       month || '-01'                                         AS month_start,
       CAST(REPLACE(month, '-', '') || '01' AS INTEGER)       AS month_yyyymmdd,
       county,
       channel,
       SUM(signups)         AS signups,
       SUM(active_users)    AS active_users,
       SUM(payments)        AS payments,
       SUM(gpv_kes)         AS gpv_kes,
       SUM(net_revenue_kes) AS net_revenue_kes
FROM combined
GROUP BY month, county, channel
ORDER BY month, county, channel;
