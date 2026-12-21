with ga4 as (
    select
        report_date,
        platform,
        sum(sessions) as ga4_sessions,
        sum(transactions) as ga4_transactions,
        sum(purchase_revenue_usd) as ga4_revenue_usd
    from {{ ref('stg_ga4_daily') }}
    group by report_date, platform
)

select
    roas.report_date,
    roas.platform,
    roas.conversions as platform_conversions,
    ga4.ga4_transactions,
    roas.revenue_usd as platform_revenue_usd,
    ga4.ga4_revenue_usd,
    safe_divide(roas.conversions - ga4.ga4_transactions, roas.conversions) as conversion_overreport_share,
    safe_divide(roas.revenue_usd - ga4.ga4_revenue_usd, roas.revenue_usd) as revenue_overreport_share
from {{ ref('mart_marketing_roas') }} as roas
left join ga4
    on roas.report_date = ga4.report_date
    and roas.platform = ga4.platform
