{{
    config(
        materialized='table'
    )
}}

SELECT
    agent_id,
    first_name || ' ' || last_name AS agent_name,
    email,
    phone_number,
    hire_date,
    job_id,
    commission_pct,
    manager_id,
    department_id,
    active
FROM {{ ref('stg_agents') }}
