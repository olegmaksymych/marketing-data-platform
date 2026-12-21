{% set sandbox = env_var('SANDBOX_MODE', 'false') | lower == 'true' %}

{{
    config(
        materialized='table' if sandbox else 'incremental',
        incremental_strategy='insert_overwrite',
        partition_by={'field': 'report_date', 'data_type': 'date', 'granularity': 'day'},
        cluster_by=['platform', 'campaign_key'],
        on_schema_change='append_new_columns'
    )
}}

select
    report_date,
    {{ dbt_utils.generate_surrogate_key(['platform', 'campaign_id']) }} as campaign_key,
    platform,
    campaign_id,
    impressions,
    clicks,
    spend_usd,
    conversions,
    conversion_value_usd
from {{ ref('int_ad_performance_usd') }}
where is_valid_record
{% if is_incremental() %}
    and report_date >= date_sub(
        (select max(report_date) from {{ this }}),
        interval {{ var('lookback_days') }} day
    )
{% endif %}
