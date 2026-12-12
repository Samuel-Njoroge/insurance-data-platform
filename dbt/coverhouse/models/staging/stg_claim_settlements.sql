{{
    config(
        materialized='incremental',
        unique_key='claim_settlement_id'
    )
}}

SELECT
    created_at,
    created_by,
    updated_at,
    updated_by,
    claim_settlement_id,
    claim_id,
    settlement_amount,
    settlement_date,
    method,
    reference,
    approved_by,
    status,
    active
FROM {{ source('raw', 'raw_claim_settlements') }}
