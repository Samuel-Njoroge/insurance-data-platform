{{
    config(
        materialized='table'
    )
}}

SELECT
    customer_id,
    national_id,
    first_name || ' ' || last_name AS customer_name,
    email,
    phone_number,
    date_of_birth,
    gender,
    city,
    state,
    active
FROM {{ ref('stg_customers') }}
