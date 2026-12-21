import argparse
import json
import random
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DUPLICATE_RATE = 0.02
RESTATED_SHARE = 0.5
RESTATEMENT_FACTOR = 1.03
BLANK_NAME_RATE = 0.01
CLICKS_OVER_IMPRESSIONS_RATE = 0.005
NEGATIVE_SPEND_RATE = 0.003
MISSING_DAY_RATE = 0.005
INGEST_HOUR_UTC = 6
REDELIVERY_DELAY = timedelta(hours=1)
WEEKEND_FACTOR = {5: 0.85, 6: 0.8}
FX_TO_USD = {"USD": 1.0, "EUR": 1.09, "GBP": 1.27}
GA4_CAPTURE_RATE = (0.6, 0.9)
GA4_SESSION_RATE = 0.85
GA4_SOURCE = {"google": ("google", "cpc"), "meta": ("facebook", "paid_social"), "tiktok": ("tiktok", "paid_social")}
TABLE_BY_PLATFORM = {"google": "google_ads_daily", "meta": "meta_ads_daily", "tiktok": "tiktok_ads_daily"}


@dataclass(frozen=True)
class Campaign:
    platform: str
    campaign_id: int
    name: str
    currency: str
    daily_spend: float
    cpm: float
    ctr: float
    conversion_rate: float
    order_value: float


@dataclass
class Record:
    campaign: Campaign
    report_date: date
    campaign_name: str | None
    impressions: int
    clicks: int
    spend: float
    conversions: float
    value: float
    ingested_at: datetime


CAMPAIGNS = [
    Campaign("google", 1001, "Brand Search", "EUR", 150, 8.0, 0.050, 0.025, 60),
    Campaign("google", 1002, "Generic Search", "EUR", 320, 14.0, 0.028, 0.018, 70),
    Campaign("google", 1003, "Shopping", "EUR", 260, 11.0, 0.020, 0.030, 75),
    Campaign("google", 1004, "YouTube Awareness", "EUR", 200, 6.0, 0.006, 0.010, 55),
    Campaign("meta", 2001, "Prospecting Lookalike", "USD", 380, 12.0, 0.012, 0.020, 65),
    Campaign("meta", 2002, "Retargeting", "USD", 140, 18.0, 0.020, 0.050, 68),
    Campaign("meta", 2003, "Reels Video", "USD", 220, 7.0, 0.009, 0.012, 58),
    Campaign("meta", 2004, "Catalog Sales", "USD", 300, 13.0, 0.018, 0.035, 72),
    Campaign("tiktok", 3001, "Spark Ads", "GBP", 170, 5.0, 0.008, 0.010, 50),
    Campaign("tiktok", 3002, "In-Feed Conversion", "GBP", 210, 6.5, 0.011, 0.020, 52),
    Campaign("tiktok", 3003, "Creator Collab", "GBP", 120, 4.5, 0.010, 0.015, 49),
]


def build_daily_record(campaign: Campaign, day: date, rng: random.Random) -> Record:
    weekend = WEEKEND_FACTOR.get(day.weekday(), 1.0)
    spend = campaign.daily_spend * weekend * rng.uniform(0.8, 1.2)
    impressions = int(spend / campaign.cpm * 1000)
    clicks = int(impressions * campaign.ctr * rng.uniform(0.85, 1.15))
    conversions = clicks * campaign.conversion_rate * rng.uniform(0.8, 1.2)
    value = conversions * campaign.order_value * rng.uniform(0.9, 1.1)
    ingested_at = datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    return Record(
        campaign=campaign,
        report_date=day,
        campaign_name=campaign.name,
        impressions=impressions,
        clicks=clicks,
        spend=spend,
        conversions=conversions,
        value=value,
        ingested_at=ingested_at.replace(hour=INGEST_HOUR_UTC),
    )


def inject_defects(record: Record, rng: random.Random) -> list[Record]:
    damaged = replace(record)
    if rng.random() < BLANK_NAME_RATE:
        damaged.campaign_name = rng.choice([None, "", "  "])
    if rng.random() < CLICKS_OVER_IMPRESSIONS_RATE:
        damaged.clicks = damaged.impressions + rng.randint(1, 50)
    if rng.random() < NEGATIVE_SPEND_RATE:
        damaged.spend = -abs(damaged.spend) * 0.1
    records = [damaged]
    if rng.random() < DUPLICATE_RATE:
        redelivered = replace(damaged, ingested_at=damaged.ingested_at + REDELIVERY_DELAY)
        if rng.random() < RESTATED_SHARE:
            redelivered.spend = damaged.spend * RESTATEMENT_FACTOR
        records.append(redelivered)
    return records


def format_google(r: Record) -> dict:
    return {
        "segments_date": r.report_date.isoformat(),
        "campaign_id": r.campaign.campaign_id,
        "campaign_name": r.campaign_name,
        "impressions": r.impressions,
        "clicks": r.clicks,
        "cost_micros": int(round(r.spend * 1_000_000)),
        "conversions": round(r.conversions, 2),
        "conversions_value": round(r.value, 2),
        "currency_code": r.campaign.currency,
        "_ingested_at": r.ingested_at.isoformat(),
    }


def format_meta(r: Record) -> dict:
    return {
        "date_start": r.report_date.isoformat(),
        "campaign_id": str(r.campaign.campaign_id),
        "campaign_name": r.campaign_name,
        "impressions": str(r.impressions),
        "clicks": str(r.clicks),
        "spend": f"{r.spend:.2f}",
        "purchases": f"{r.conversions:.2f}",
        "purchase_value": f"{r.value:.2f}",
        "account_currency": r.campaign.currency,
        "_ingested_at": r.ingested_at.isoformat(),
    }


def format_tiktok(r: Record) -> dict:
    return {
        "stat_time_day": r.report_date.isoformat(),
        "campaign_id": str(r.campaign.campaign_id),
        "campaign_name": r.campaign_name,
        "impressions": r.impressions,
        "clicks": r.clicks,
        "spend": round(r.spend, 2),
        "conversion": int(round(r.conversions)),
        "total_purchase_value": round(r.value, 2),
        "currency": r.campaign.currency,
        "_ingested_at": r.ingested_at.isoformat(),
    }


def format_ga4(r: Record, rng: random.Random) -> dict:
    capture = rng.uniform(*GA4_CAPTURE_RATE)
    source, medium = GA4_SOURCE[r.campaign.platform]
    return {
        "event_date": r.report_date.isoformat(),
        "session_source": source,
        "session_medium": medium,
        "session_campaign": r.campaign.name.lower().replace(" ", "_"),
        "sessions": int(r.clicks * GA4_SESSION_RATE),
        "transactions": int(round(r.conversions * capture)),
        "purchase_revenue_usd": round(r.value * capture * FX_TO_USD[r.campaign.currency], 2),
        "_ingested_at": r.ingested_at.isoformat(),
    }


FORMATTERS = {"google": format_google, "meta": format_meta, "tiktok": format_tiktok}


def write_partitions(buffers: dict, out_dir: Path) -> None:
    for (table, day), rows in sorted(buffers.items()):
        table_dir = out_dir / table
        table_dir.mkdir(parents=True, exist_ok=True)
        with open(table_dir / f"{day.isoformat()}.jsonl", "w", encoding="utf-8") as handle:
            handle.writelines(json.dumps(row) + "\n" for row in rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthetic ad platform and GA4 daily data.")
    parser.add_argument("--end-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rng = random.Random(args.seed)
    days = [args.end_date - timedelta(days=offset) for offset in range(args.days - 1, -1, -1)]
    buffers: dict = defaultdict(list)
    for day in days:
        for campaign in CAMPAIGNS:
            if rng.random() < MISSING_DAY_RATE:
                continue
            clean = build_daily_record(campaign, day, rng)
            buffers[("ga4_daily", day)].append(format_ga4(clean, rng))
            table = TABLE_BY_PLATFORM[campaign.platform]
            for record in inject_defects(clean, rng):
                buffers[(table, day)].append(FORMATTERS[campaign.platform](record))
    write_partitions(buffers, args.out)
    totals = defaultdict(int)
    for (table, _), rows in buffers.items():
        totals[table] += len(rows)
    for table, count in sorted(totals.items()):
        print(f"{table}: {count} rows across {args.days} daily files")


if __name__ == "__main__":
    main()
