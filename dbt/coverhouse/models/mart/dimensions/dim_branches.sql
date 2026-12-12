{{
    config(
        materialized='table'
    )
}}

SELECT
    branch_id,
    branch_name,
    address,
    city,
    state,
    zip_code,
    active
FROM {{ ref('stg_branches') }}
