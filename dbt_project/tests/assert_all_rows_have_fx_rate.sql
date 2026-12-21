select
    report_date,
    platform,
    campaign_id,
    currency_code
from {{ ref('int_ad_performance_usd') }}
where spend_local is not null
    and spend_usd is null
