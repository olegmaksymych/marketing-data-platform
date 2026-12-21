{% set sandbox = env_var('SANDBOX_MODE', 'false') | lower == 'true' %}

{{
    config(
        partition_by=none if sandbox else {'field': 'event_date', 'data_type': 'date', 'granularity': 'day'},
        cluster_by=['first_user_source']
    )
}}

select
    event_date,
    first_user_source,
    first_user_medium,
    device_category,
    count(distinct user_pseudo_id) as users,
    count(distinct concat(user_pseudo_id, '-', cast(ga_session_id as string))) as sessions,
    count(distinct if(event_name = 'purchase', transaction_id, null)) as purchases,
    sum(if(event_name = 'purchase', purchase_revenue_usd, 0)) as revenue_usd,
    safe_divide(
        count(distinct if(event_name = 'purchase', transaction_id, null)),
        count(distinct concat(user_pseudo_id, '-', cast(ga_session_id as string)))
    ) as session_conversion_rate
from {{ ref('stg_ga4_events') }}
group by event_date, first_user_source, first_user_medium, device_category
