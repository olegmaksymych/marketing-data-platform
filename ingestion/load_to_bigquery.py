import argparse
import logging
import os
from datetime import date
from pathlib import Path

from google.cloud import bigquery, storage

from schemas import TABLES

LOGGER = logging.getLogger("load_to_bigquery")


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Environment variable {name} is required")
    return value


def ensure_dataset(client: bigquery.Client, dataset_id: str, location: str) -> None:
    dataset = bigquery.Dataset(f"{client.project}.{dataset_id}")
    dataset.location = location
    client.create_dataset(dataset, exists_ok=True)


def ensure_tables(client: bigquery.Client, dataset_id: str) -> None:
    for name, spec in TABLES.items():
        table = bigquery.Table(f"{client.project}.{dataset_id}.{name}", schema=spec.schema)
        table.time_partitioning = bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY, field=spec.partition_field
        )
        table.clustering_fields = spec.cluster_fields
        client.create_table(table, exists_ok=True)


def upload_file(bucket: storage.Bucket, path: Path, table: str) -> str:
    blob_name = f"raw/{table}/dt={path.stem}/data.jsonl"
    bucket.blob(blob_name).upload_from_filename(str(path))
    return f"gs://{bucket.name}/{blob_name}"


def partition_destination(client: bigquery.Client, dataset_id: str, table: str, day: date) -> str:
    return f"{client.project}.{dataset_id}.{table}${day:%Y%m%d}"


def build_job_config(table: str) -> bigquery.LoadJobConfig:
    spec = TABLES[table]
    return bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        schema=spec.schema,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        time_partitioning=bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY, field=spec.partition_field
        ),
        clustering_fields=spec.cluster_fields,
    )


def load_partition_from_uri(client: bigquery.Client, dataset_id: str, table: str, day: date, uri: str) -> None:
    destination = partition_destination(client, dataset_id, table, day)
    client.load_table_from_uri(uri, destination, job_config=build_job_config(table)).result()


def load_partition_from_file(client: bigquery.Client, dataset_id: str, table: str, day: date, path: Path) -> None:
    destination = partition_destination(client, dataset_id, table, day)
    with open(path, "rb") as source:
        client.load_table_from_file(source, destination, job_config=build_job_config(table)).result()


def iter_partition_files(data_dir: Path, since: date | None):
    for table in TABLES:
        for path in sorted((data_dir / table).glob("*.jsonl")):
            day = date.fromisoformat(path.stem)
            if since is None or day >= since:
                yield table, day, path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load daily JSONL files into BigQuery raw tables.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--since", type=date.fromisoformat, default=None)
    parser.add_argument(
        "--no-gcs",
        action="store_true",
        help="Load directly from local files without Cloud Storage (BigQuery sandbox mode).",
    )
    return parser.parse_args()


def is_sandbox_mode(args: argparse.Namespace) -> bool:
    return args.no_gcs or os.environ.get("SANDBOX_MODE", "false").lower() == "true"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    sandbox = is_sandbox_mode(args)
    project = require_env("GCP_PROJECT")
    location = os.environ.get("BQ_LOCATION", "US")
    dataset_id = os.environ.get("RAW_DATASET", "raw")

    bq_client = bigquery.Client(project=project, location=location)
    bucket = None if sandbox else storage.Client(project=project).bucket(require_env("GCS_BUCKET"))

    ensure_dataset(bq_client, dataset_id, location)
    ensure_tables(bq_client, dataset_id)

    loaded = 0
    for table, day, path in iter_partition_files(args.data_dir, args.since):
        if sandbox:
            load_partition_from_file(bq_client, dataset_id, table, day, path)
        else:
            uri = upload_file(bucket, path, table)
            load_partition_from_uri(bq_client, dataset_id, table, day, uri)
        loaded += 1
        LOGGER.info("Loaded %s partition %s", table, day)
    LOGGER.info("Finished: %d partitions loaded (%s)", loaded, "local files" if sandbox else "via Cloud Storage")


if __name__ == "__main__":
    main()
