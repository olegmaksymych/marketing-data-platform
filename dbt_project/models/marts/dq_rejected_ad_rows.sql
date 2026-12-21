select
    report_date,
    platform,
    campaign_id,
    impressions,
    clicks,
    spend_local,
    currency_code,
    case
        when clicks > impressions then 'clicks_exceed_impressions'
        when spend_local < 0 then 'negative_spend'
        when impressions < 0 or clicks < 0 then 'negative_volume'
        else 'missing_required_value'
    end as rejection_reason,
    ingested_at
from {{ ref('int_ad_performance_usd') }}
where not is_valid_record
