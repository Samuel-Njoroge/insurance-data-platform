{{
    config(
        materialized='table'
    )
}}

SELECT
    beneficiary_id,
    policy_id,
    first_name || ' ' || last_name AS beneficiary_name,
    email,
    phone_number,
    active
FROM {{ ref('stg_beneficiaries') }}
