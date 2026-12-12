{{
    config(
        materialized='table'
    )
}}

WITH endorsements AS (
    SELECT *
    FROM {{ ref('stg_policy_endorsements') }}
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
    en.policy_endorsement_id,
    en.policy_id,
    pl.customer_id,
    pl.product_id,
    pl.agent_id,
    pl.branch_id,
    en.endorsement_date,
    en.endorsement_type,
    en.old_value,
    en.new_value,
    en.approved_by,
    en.active,
    en.premium_adjustment
FROM endorsements en
LEFT JOIN policies pl
    ON en.policy_id = pl.policy_id
