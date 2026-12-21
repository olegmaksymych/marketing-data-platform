with unioned as (
    select
        report_date, platform, campaign_id, campaign_name, impressions, clicks,
        spend, currency_code, conversions, conversion_value, is_valid_record, ingested_at
    from {{ ref('stg_google_ads') }}

    union all

    select
        report_date, platform, campaign_id, campaign_name, impressions, clicks,
        spend, currency_code, conversions, conversion_value, is_valid_record, ingested_at
    from {{ ref('stg_meta_ads') }}

    union all

    select
        report_date, platform, campaign_id, campaign_name, impressions, clicks,
        spend, currency_code, conversions, conversion_value, is_valid_record, ingested_at
    from {{ ref('stg_tiktok_ads') }}
),

fx_rates as (
    select
        rate_date,
        currency_code,
        rate_to_usd
    from {{ ref('stg_fx_rates') }}
)

select
    unioned.report_date,
    unioned.platform,
    unioned.campaign_id,
    unioned.campaign_name,
    unioned.impressions,
    unioned.clicks,
    unioned.spend as spend_local,
    unioned.currency_code,
    round(unioned.spend * fx_rates.rate_to_usd, 4) as spend_usd,
    unioned.conversions,
    round(unioned.conversion_value * fx_rates.rate_to_usd, 4) as conversion_value_usd,
    unioned.is_valid_record,
    unioned.ingested_at
from unioned
left join fx_rates
    on unioned.currency_code = fx_rates.currency_code
    and unioned.report_date = fx_rates.rate_date
