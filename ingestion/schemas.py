from dataclasses import dataclass

from google.cloud import bigquery


@dataclass(frozen=True)
class TableSpec:
    schema: list[bigquery.SchemaField]
    partition_field: str
    cluster_fields: list[str]


def _field(name: str, field_type: str) -> bigquery.SchemaField:
    return bigquery.SchemaField(name, field_type)


TABLES: dict[str, TableSpec] = {
    "google_ads_daily": TableSpec(
        schema=[
            _field("segments_date", "DATE"),
            _field("campaign_id", "INT64"),
            _field("campaign_name", "STRING"),
            _field("impressions", "INT64"),
            _field("clicks", "INT64"),
            _field("cost_micros", "INT64"),
            _field("conversions", "FLOAT64"),
            _field("conversions_value", "FLOAT64"),
            _field("currency_code", "STRING"),
            _field("_ingested_at", "TIMESTAMP"),
        ],
        partition_field="segments_date",
        cluster_fields=["campaign_id"],
    ),
    "meta_ads_daily": TableSpec(
        schema=[
            _field("date_start", "DATE"),
            _field("campaign_id", "STRING"),
            _field("campaign_name", "STRING"),
            _field("impressions", "STRING"),
            _field("clicks", "STRING"),
            _field("spend", "STRING"),
            _field("purchases", "STRING"),
            _field("purchase_value", "STRING"),
            _field("account_currency", "STRING"),
            _field("_ingested_at", "TIMESTAMP"),
        ],
        partition_field="date_start",
        cluster_fields=["campaign_id"],
    ),
    "tiktok_ads_daily": TableSpec(
        schema=[
            _field("stat_time_day", "DATE"),
            _field("campaign_id", "STRING"),
            _field("campaign_name", "STRING"),
            _field("impressions", "INT64"),
            _field("clicks", "INT64"),
            _field("spend", "FLOAT64"),
            _field("conversion", "INT64"),
            _field("total_purchase_value", "FLOAT64"),
            _field("currency", "STRING"),
            _field("_ingested_at", "TIMESTAMP"),
        ],
        partition_field="stat_time_day",
        cluster_fields=["campaign_id"],
    ),
    "ga4_daily": TableSpec(
        schema=[
            _field("event_date", "DATE"),
            _field("session_source", "STRING"),
            _field("session_medium", "STRING"),
            _field("session_campaign", "STRING"),
            _field("sessions", "INT64"),
            _field("transactions", "INT64"),
            _field("purchase_revenue_usd", "FLOAT64"),
            _field("_ingested_at", "TIMESTAMP"),
        ],
        partition_field="event_date",
        cluster_fields=["session_source"],
    ),
    "fx_rates_daily": TableSpec(
        schema=[
            _field("rate_date", "DATE"),
            _field("currency_code", "STRING"),
            _field("rate_to_usd", "FLOAT64"),
            _field("_ingested_at", "TIMESTAMP"),
        ],
        partition_field="rate_date",
        cluster_fields=["currency_code"],
    ),
}
