with latest_delivery as (
    select
        stat_time_day,
        campaign_id,
        campaign_name,
        impressions,
        clicks,
        spend,
        conversion,
        total_purchase_value,
        currency,
        _ingested_at
    from {{ source('raw', 'tiktok_ads_daily') }}
    where stat_time_day is not null
        and campaign_id is not null
    qualify row_number() over (
        partition by stat_time_day, campaign_id
        order by _ingested_at desc
    ) = 1
),

typed as (
    select
        stat_time_day as report_date,
        'tiktok' as platform,
        campaign_id,
        nullif(trim(campaign_name), '') as campaign_name,
        impressions,
        clicks,
        safe_cast(spend as numeric) as spend,
        currency as currency_code,
        cast(conversion as float64) as conversions,
        safe_cast(total_purchase_value as numeric) as conversion_value,
        _ingested_at as ingested_at
    from latest_delivery
)

select
    report_date,
    platform,
    campaign_id,
    campaign_name,
    impressions,
    clicks,
    spend,
    currency_code,
    conversions,
    conversion_value,
    {{ is_valid_ad_row('impressions', 'clicks', 'spend') }} as is_valid_record,
    ingested_at
from typed
