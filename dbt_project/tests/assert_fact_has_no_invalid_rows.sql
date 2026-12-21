select
    report_date,
    campaign_key,
    clicks,
    impressions,
    spend_usd
from {{ ref('fct_ad_performance') }}
where clicks > impressions
    or spend_usd < 0
