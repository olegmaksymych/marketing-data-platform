import argparse
import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API_URL = "https://api.frankfurter.dev/v1"
QUOTE_CURRENCY = "USD"
DEFAULT_CURRENCIES = ("EUR", "GBP")
REQUEST_TIMEOUT_SECONDS = 30
RETRY_ATTEMPTS = 4
RETRY_BACKOFF_SECONDS = 2
RETRYABLE_STATUSES = (429, 500, 502, 503, 504)
LEADING_DAYS_FOR_WEEKENDS = 7
TABLE_NAME = "fx_rates_daily"

LOGGER = logging.getLogger("fetch_fx_rates")


def build_session() -> requests.Session:
    retry = Retry(
        total=RETRY_ATTEMPTS,
        backoff_factor=RETRY_BACKOFF_SECONDS,
        status_forcelist=RETRYABLE_STATUSES,
        allowed_methods=("GET",),
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def fetch_timeseries(session: requests.Session, base: str, start: date, end: date) -> dict[str, float]:
    url = f"{API_URL}/{start.isoformat()}..{end.isoformat()}"
    response = session.get(
        url,
        params={"base": base, "symbols": QUOTE_CURRENCY},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    if response.status_code == 404:
        LOGGER.warning("No published rates for %s between %s and %s", base, start, end)
        return {}
    response.raise_for_status()
    payload = response.json()
    return {day: quotes[QUOTE_CURRENCY] for day, quotes in payload.get("rates", {}).items()}


def build_rows(currency: str, rates_by_day: dict[str, float], ingested_at: datetime) -> dict[str, list[dict]]:
    rows_by_day: dict[str, list[dict]] = {}
    for day, rate in rates_by_day.items():
        rows_by_day.setdefault(day, []).append(
            {
                "rate_date": day,
                "currency_code": currency,
                "rate_to_usd": rate,
                "_ingested_at": ingested_at.isoformat(),
            }
        )
    return rows_by_day


def write_partitions(rows_by_day: dict[str, list[dict]], out_dir: Path) -> None:
    table_dir = out_dir / TABLE_NAME
    table_dir.mkdir(parents=True, exist_ok=True)
    for day, rows in sorted(rows_by_day.items()):
        with open(table_dir / f"{day}.jsonl", "w", encoding="utf-8") as handle:
            handle.writelines(json.dumps(row) + "\n" for row in rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch ECB reference exchange rates (to USD) from the Frankfurter API.")
    parser.add_argument("--end-date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--days", type=int, default=97)
    parser.add_argument("--currencies", nargs="+", default=list(DEFAULT_CURRENCIES))
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    start = args.end_date - timedelta(days=args.days + LEADING_DAYS_FOR_WEEKENDS)
    ingested_at = datetime.now(timezone.utc)
    session = build_session()

    rows_by_day: dict[str, list[dict]] = {}
    for currency in args.currencies:
        rates = fetch_timeseries(session, currency, start, args.end_date)
        for day, rows in build_rows(currency, rates, ingested_at).items():
            rows_by_day.setdefault(day, []).extend(rows)
        LOGGER.info("Fetched %d daily rates for %s", len(rates), currency)

    write_partitions(rows_by_day, args.out)
    LOGGER.info("Wrote %d daily files to %s", len(rows_by_day), args.out / TABLE_NAME)


if __name__ == "__main__":
    main()
