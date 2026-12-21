{{
    config(
        partition_by={'field': 'report_date', 'data_type': 'date', 'granularity': 'day'},
        cluster_by=['platform']
    )
}}

with daily as (
    select
        report_date,
        platform,
        sum(impressions) as impressions,
        sum(clicks) as clicks,
        sum(spend_usd) as spend_usd,
        sum(conversions) as conversions,
        sum(conversion_value_usd) as revenue_usd
    from {{ ref('fct_ad_performance') }}
    group by report_date, platform
)

select
    report_date,
    platform,
    impressions,
    clicks,
    spend_usd,
    conversions,
    revenue_usd,
    safe_divide(clicks, impressions) as ctr,
    safe_divide(spend_usd, clicks) as cpc_usd,
    safe_divide(spend_usd, conversions) as cpa_usd,
    safe_divide(revenue_usd, spend_usd) as roas,
    safe_divide(
        sum(revenue_usd) over (partition by platform order by report_date rows between 6 preceding and current row),
        sum(spend_usd) over (partition by platform order by report_date rows between 6 preceding and current row)
    ) as roas_7d
from daily
