{{
    config(
        materialized='table'
    )
}}

WITH payments AS (
    SELECT *
    FROM {{ ref('int_customer_payments') }}
),

policies AS (
    SELECT
        policy_id,
        product_id,
        agent_id,
        branch_id
    FROM {{ ref('fct_policies') }}
)

SELECT
    pmt.payment_id,
    pmt.policy_id,
    pmt.claim_id,
    pmt.customer_id,
    pl.product_id,
    pl.agent_id,
    pl.branch_id,
    pmt.payment_date,
    pmt.method,
    pmt.reference,
    pmt.active,
    -- Payments linked to a claim are not premium (same rule as fct_finance).
    CASE WHEN pmt.claim_id IS NULL THEN 1 ELSE 0 END AS is_premium_payment,
    pmt.amount
FROM payments pmt
LEFT JOIN policies pl
    ON pmt.policy_id = pl.policy_id
