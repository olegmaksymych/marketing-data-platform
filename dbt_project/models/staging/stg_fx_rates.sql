with source as (
    select
        rate_date,
        currency_code,
        rate_to_usd,
        _ingested_at
    from {{ source('raw', 'fx_rates_daily') }}
    where rate_date is not null
    qualify row_number() over (
        partition by rate_date, currency_code
        order by _ingested_at desc
    ) = 1
),

bounds as (
    select
        min(rate_date) as first_date,
        greatest(max(rate_date), current_date()) as last_date
    from source
),

calendar as (
    select calendar_date
    from bounds
    cross join unnest(generate_date_array(bounds.first_date, bounds.last_date)) as calendar_date
),

currencies as (
    select distinct currency_code
    from source
),

grid as (
    select
        calendar.calendar_date as rate_date,
        currencies.currency_code
    from calendar
    cross join currencies
),

forward_filled as (
    select
        grid.rate_date,
        grid.currency_code,
        last_value(safe_cast(source.rate_to_usd as numeric) ignore nulls) over (
            partition by grid.currency_code
            order by grid.rate_date
            rows between unbounded preceding and current row
        ) as rate_to_usd
    from grid
    left join source
        on grid.rate_date = source.rate_date
        and grid.currency_code = source.currency_code
)

select
    rate_date,
    currency_code,
    rate_to_usd
from forward_filled

union all

select
    calendar_date as rate_date,
    'USD' as currency_code,
    cast(1 as numeric) as rate_to_usd
from calendar
