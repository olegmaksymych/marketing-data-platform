{% macro micros_to_units(column_name) -%}
    safe_cast(safe_divide({{ column_name }}, 1000000) as numeric)
{%- endmacro %}
