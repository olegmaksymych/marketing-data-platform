with latest_delivery as (
    select
        date_start,
        campaign_id,
        campaign_name,
        impressions,
        clicks,
        spend,
        purchases,
        purchase_value,
        account_currency,
        _ingested_at
    from {{ source('raw', 'meta_ads_daily') }}
    where date_start is not null
        and campaign_id is not null
    qualify row_number() over (
        partition by date_start, campaign_id
        order by _ingested_at desc
    ) = 1
),

typed as (
    select
        date_start as report_date,
        'meta' as platform,
        campaign_id,
        nullif(trim(campaign_name), '') as campaign_name,
        safe_cast(impressions as int64) as impressions,
        safe_cast(clicks as int64) as clicks,
        safe_cast(spend as numeric) as spend,
        account_currency as currency_code,
        safe_cast(purchases as float64) as conversions,
        safe_cast(purchase_value as numeric) as conversion_value,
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
