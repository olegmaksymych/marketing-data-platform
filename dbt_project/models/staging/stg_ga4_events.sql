select
    parse_date('%Y%m%d', event_date) as event_date,
    timestamp_micros(event_timestamp) as event_timestamp,
    event_name,
    user_pseudo_id,
    (
        select value.int_value
        from unnest(event_params)
        where key = 'ga_session_id'
    ) as ga_session_id,
    coalesce(traffic_source.source, '(not set)') as first_user_source,
    coalesce(traffic_source.medium, '(not set)') as first_user_medium,
    coalesce(device.category, '(not set)') as device_category,
    ecommerce.transaction_id as transaction_id,
    ecommerce.purchase_revenue_in_usd as purchase_revenue_usd
from {{ source('ga4_public', 'events') }}
where _table_suffix between '20201101' and '20210131'
