{% macro is_valid_ad_row(impressions, clicks, spend) -%}
    coalesce(
        {{ impressions }} >= 0
        and {{ clicks }} >= 0
        and {{ clicks }} <= {{ impressions }}
        and {{ spend }} >= 0,
        false
    )
{%- endmacro %}
