{{
    config(
        materialized='table'
    )
}}

WITH settlements AS (
    SELECT *
    FROM {{ ref('int_beneficiary_settlements') }}
),

policies AS (
    SELECT
        policy_id,
        customer_id,
        product_id,
        agent_id,
        branch_id
    FROM {{ ref('fct_policies') }}
)

SELECT
    stl.claim_settlement_id,
    stl.claim_id,
    stl.policy_id,
    pl.customer_id,
    pl.product_id,
    pl.agent_id,
    stl.beneficiary_id,
    pl.branch_id,
    stl.settlement_date,
    stl.settlement_method,
    stl.reference,
    stl.approved_by,
    stl.settlement_status,
    stl.active,
    stl.settlement_amount
FROM settlements stl
LEFT JOIN policies pl
    ON stl.policy_id = pl.policy_id
