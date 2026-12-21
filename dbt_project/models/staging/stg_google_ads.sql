with latest_delivery as (
    select
        segments_date,
        campaign_id,
        campaign_name,
        impressions,
        clicks,
        cost_micros,
        conversions,
        conversions_value,
        currency_code,
        _ingested_at
    from {{ source('raw', 'google_ads_daily') }}
    where segments_date is not null
        and campaign_id is not null
    qualify row_number() over (
        partition by segments_date, campaign_id
        order by _ingested_at desc
    ) = 1
),

typed as (
    select
        segments_date as report_date,
        'google' as platform,
        cast(campaign_id as string) as campaign_id,
        nullif(trim(campaign_name), '') as campaign_name,
        impressions,
        clicks,
        {{ micros_to_units('cost_micros') }} as spend,
        currency_code,
        conversions,
        safe_cast(conversions_value as numeric) as conversion_value,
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
