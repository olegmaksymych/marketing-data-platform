select
    {{ dbt_utils.generate_surrogate_key(['platform', 'campaign_id']) }} as campaign_key,
    platform,
    campaign_id,
    array_agg(campaign_name ignore nulls order by report_date desc limit 1)[safe_offset(0)] as campaign_name,
    max(currency_code) as currency_code,
    min(report_date) as first_seen_date,
    max(report_date) as last_seen_date
from {{ ref('int_ad_performance_usd') }}
group by platform, campaign_id
