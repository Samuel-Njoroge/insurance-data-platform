{{
    config(
        severity='error'
    )
}}

-- Commission is a share of the premium sold, so it can never be larger. A failure
-- usually means commission_pct, a percentage, was used as a fraction.
SELECT
    agent_id,
    branch_id,
    total_premium_sold,
    estimated_commission
FROM {{ ref('fct_sales') }}
WHERE estimated_commission < 0
   OR estimated_commission > total_premium_sold
