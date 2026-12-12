{{
    config(
        materialized='table'
    )
}}

WITH policies AS (
    SELECT *
    FROM {{ ref('int_branch_policies') }}
),


products AS (
    SELECT
        product_id,
        product_type
    FROM {{ ref('dim_products') }}
)

SELECT
    pl.policy_id,
    pl.policy_number,
    pl.customer_id,
    pr.product_id,
    pl.agent_id,
    pl.beneficiary_id,
    pl.branch_id,
    pl.issue_date,
    pl.expiry_date,
    DATE_TRUNC('month', pl.issue_date) AS issue_month,
    pl.policy_status,
    pl.active,
    CASE WHEN pl.policy_status = 'Active' THEN 1 ELSE 0 END AS is_active_policy,
    CASE WHEN pl.expiry_date < CURRENT_DATE THEN 1 ELSE 0 END AS is_expired,
    pl.premium_amount,
    pl.sum_assured,
    DATE_DIFF('day', pl.issue_date, COALESCE(pl.expiry_date, CURRENT_DATE)) AS policy_term_days
FROM policies pl
LEFT JOIN products pr
    ON pl.product_type = pr.product_type
