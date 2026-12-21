{{ config(severity='warn') }}

with bounds as (
    select
        platform,
        campaign_id,
        min(report_date) as first_date,
        max(report_date) as last_date
    from {{ ref('fct_ad_performance') }}
    group by platform, campaign_id
),

expected as (
    select
        bounds.platform,
        bounds.campaign_id,
        expected_date
    from bounds
    cross join unnest(generate_date_array(bounds.first_date, bounds.last_date)) as expected_date
)

select
    expected.platform,
    expected.campaign_id,
    expected.expected_date as missing_date
from expected
left join {{ ref('fct_ad_performance') }} as fact
    on expected.platform = fact.platform
    and expected.campaign_id = fact.campaign_id
    and expected.expected_date = fact.report_date
where fact.report_date is null
