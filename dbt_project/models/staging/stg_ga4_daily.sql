with latest_delivery as (
    select
        event_date,
        session_source,
        session_medium,
        session_campaign,
        sessions,
        transactions,
        purchase_revenue_usd,
        _ingested_at
    from {{ source('raw', 'ga4_daily') }}
    where event_date is not null
    qualify row_number() over (
        partition by event_date, session_source, session_campaign
        order by _ingested_at desc
    ) = 1
)

select
    event_date as report_date,
    case lower(session_source)
        when 'google' then 'google'
        when 'facebook' then 'meta'
        when 'tiktok' then 'tiktok'
    end as platform,
    lower(session_source) as session_source,
    lower(session_medium) as session_medium,
    lower(session_campaign) as session_campaign,
    sessions,
    transactions,
    safe_cast(purchase_revenue_usd as numeric) as purchase_revenue_usd,
    _ingested_at as ingested_at
from latest_delivery
