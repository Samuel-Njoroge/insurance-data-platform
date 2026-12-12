{{
    config(
        materialized='table'
    )
}}

SELECT
    product_id,
    product_name,
    product_description,
    product_type,
    min_amount,
    max_amount,
    active
FROM {{ ref('stg_products') }}
