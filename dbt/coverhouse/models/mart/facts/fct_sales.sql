{{
    config(
        materialized='table'
    )
}}

WITH agents AS (
    SELECT
        agent_id,
        commission_pct
    FROM {{ ref('dim_agents') }}
),

agent_policies AS (
    SELECT
        agent_id,
        branch_id,
        COUNT(policy_id) AS policies_sold,
        SUM(is_active_policy) AS active_policies_sold,
        SUM(premium_amount) AS total_premium_sold,
        AVG(premium_amount) AS avg_premium_per_policy
    FROM {{ ref('fct_policies') }}
    GROUP BY agent_id, branch_id
)

SELECT
    agtp.agent_id,
    agtp.branch_id,
    agtp.policies_sold,
    agtp.active_policies_sold,
    agtp.total_premium_sold,
    agtp.avg_premium_per_policy,
    ROUND(
        -- commission_pct is a percentage: 7.5 means 7.5%.
        agtp.total_premium_sold * COALESCE(ag.commission_pct, 0) / 100.0,
        2
    )::DECIMAL(18, 2) AS estimated_commission
FROM agent_policies agtp
LEFT JOIN agents ag
    ON agtp.agent_id = ag.agent_id
