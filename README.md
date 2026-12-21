# Marketing Data Platform on GCP

An ELT pipeline for paid-media analytics orchestrated by Cloud Composer. Daily files from ad platforms, a real exchange-rate API and GA4 land in Cloud Storage and BigQuery, dbt turns them into tested marts (spend, CTR, CPC, CPA, ROAS, attribution gap, web traffic), and a Composer DAG runs everything on a schedule.

## Data sources

| Source | Type | Used for |
|---|---|---|
| Google Ads, Meta, TikTok daily stats | Synthetic, shaped like the real API exports and deliberately dirty (duplicates, restated spend, blank names, impossible values, missing days) | Spend, clicks, conversions |
| Frankfurter API (ECB reference rates) | Real API, no key | Currency conversion to USD |
| GA4 public sample dataset (`bigquery-public-data.ga4_obfuscated_sample_ecommerce`) | Real, obfuscated GA4 export | Web traffic mart, nested `event_params` with `UNNEST` |
| Synthetic GA4 daily summary | Synthetic | Attribution gap against platform-reported conversions |

## Architecture

```
generate_data.py  --\
fetch_fx_rates.py ----> daily JSONL --> GCS --> BigQuery raw.* (day partitions) --\
                                                                                   +--> dbt: staging -> intermediate -> marts
GA4 public sample (BigQuery, US) -------------------------------------------------/

Cloud Composer (Airflow): extract -> load raw -> source freshness -> dbt build -> cleanup
```

## Stack

Python, Cloud Composer (Airflow), BigQuery, Cloud Storage, dbt (dbt-bigquery, dbt_utils), Terraform, SQL.

## Data model

| Layer | Models | Purpose |
|---|---|---|
| raw | `google_ads_daily`, `meta_ads_daily`, `tiktok_ads_daily`, `ga4_daily`, `fx_rates_daily` | Source-shaped tables, partitioned by date and clustered |
| staging | `stg_*` | Latest delivery per day and key, typed columns, validity flag, FX rates forward-filled over weekends |
| intermediate | `int_ad_performance_usd` | Platforms unioned, spend and revenue converted to USD at the daily rate |
| marts | `fct_ad_performance`, `dim_campaign` | Incremental fact (insert_overwrite, partitioned, clustered) and campaign dimension |
| marts | `mart_marketing_roas`, `mart_attribution_gap`, `mart_web_traffic_daily` | Marketing KPIs, platform vs GA4 comparison, real GA4 traffic |
| marts | `dq_rejected_ad_rows` | Rows excluded from the fact table, with the reason |

## Data quality

- Source tests and freshness checks (`dbt source freshness`)
- Uniqueness of the grain in every layer, `not_null`, `accepted_values`, `relationships`, `accepted_range`
- Singular tests: no invalid rows in the fact table, every row has an FX rate, no date gaps per campaign (warn severity)
- Invalid rows are quarantined in `dq_rejected_ad_rows` instead of being dropped silently

## Quick start without billing (BigQuery sandbox)

The whole data flow runs in the free BigQuery sandbox: no billing account, no card. The sandbox limits you to 10 GiB of storage, 1 TiB of queries a month, a 60-day expiry on tables and partitions, and no DML or streaming. The project adapts to this with `SANDBOX_MODE=true`:

- `load_to_bigquery.py` loads daily files straight from disk, without Cloud Storage
- `fct_ad_performance` is built as a table instead of an incremental model (incremental `insert_overwrite` needs DML)
- `mart_web_traffic_daily` is not partitioned, because the GA4 sample dates are older than the partition expiry
- Keep the history under 60 days (`--days 45`) so partitions are not expired right after loading

The project must not be linked to a billing account. Use a new project or run `gcloud billing projects unlink <PROJECT_ID>`.

```powershell
gcloud auth login
gcloud auth application-default login
gcloud auth application-default set-quota-project <PROJECT_ID>
gcloud config set project <PROJECT_ID>

python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:GCP_PROJECT = "<PROJECT_ID>"
$env:BQ_LOCATION = "US"
$env:SANDBOX_MODE = "true"

python ingestion/generate_data.py --days 45
python ingestion/fetch_fx_rates.py --days 45
python ingestion/load_to_bigquery.py

mkdir $HOME\.dbt
copy dbt_project\profiles.yml.example $HOME\.dbt\profiles.yml
cd dbt_project
dbt deps
dbt source freshness
dbt build
dbt docs generate
dbt docs serve
```

The sandbox deletes tables after 60 days. Everything is reproducible from the scripts in this repository, so re-run the commands above to rebuild.

## Local Airflow (Docker)

The same DAG runs locally in a single-container Airflow, which is free and good for development.

```powershell
cd orchestration
copy .env.example .env      # set GCP_PROJECT and the path to application_default_credentials.json
docker compose up
docker compose logs airflow | findstr /i password
```

Open http://localhost:8080, sign in as `admin` with the password from the log, unpause `marketing_data_platform` and trigger it. Load the history first with the commands above, because the DAG only refreshes the last 3 days of ad data and 7 days of FX rates.

## Deploy to Cloud Composer

This step needs an active billing account. Cloud Composer has no free tier and bills while the environment exists, even when no DAG runs. A small Composer 3 environment is commonly measured at roughly $12 to $17 per day, so create it for a short session and destroy it afterwards. Check current prices on the Google Cloud pricing page and set a budget alert first.

```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project <PROJECT_ID>

cd terraform
cp terraform.tfvars.example terraform.tfvars      # set project_id
terraform init
terraform apply                                  # the Composer environment takes a while to create
```

If `image_version` is rejected, list valid values with `gcloud composer image-versions list --location=us-central1` and set the variable. Use an Airflow 2 image: the DAG imports from `airflow.operators.bash`.

Upload the DAG and the project code (the DAG reads the code from the environment bucket):

```bash
BUCKET=$(terraform output -raw composer_bucket)
DAGS=$(terraform output -raw dag_gcs_prefix)
cd ..
gcloud storage cp orchestration/marketing_pipeline_dag.py "$DAGS/"
gcloud storage rsync --recursive \
  --exclude="venv/.*|\.git/.*|data/.*|terraform/.*|dbt_project/(target|dbt_packages|logs)/.*" \
  . "$BUCKET/data/marketing-data-platform"
terraform -chdir=terraform output airflow_uri
```

Load the history first with the initial backfill below, because the DAG only refreshes the last 3 days of ad data and 7 days of FX rates. Then open the Airflow URI, unpause `marketing_data_platform` and trigger it.

## Initial backfill (from your machine)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env && set -a && source .env && set +a   # GCS_BUCKET = terraform output raw_bucket

python ingestion/generate_data.py --days 90
python ingestion/fetch_fx_rates.py --days 90
python ingestion/load_to_bigquery.py
```

## Run dbt locally

```bash
mkdir -p ~/.dbt && cp dbt_project/profiles.yml.example ~/.dbt/profiles.yml
cd dbt_project
dbt deps
dbt source freshness
dbt build
dbt docs generate && dbt docs serve
```

## Tear down

```bash
terraform -chdir=terraform destroy
gcloud storage ls | grep composer        # remove any leftover environment bucket
```

Confirm in the Cloud Console that no Composer environment or leftover bucket remains.

## Cost control

- Composer environment is created for a session and destroyed afterwards, with a billing budget alert
- Raw tables are day-partitioned and clustered, the fact table is partitioned by `report_date` and clustered by `platform` and `campaign_key`
- Incremental loads rebuild only the last `lookback_days` partitions
- `maximum_bytes_billed` is set in the dbt profile
- Raw bucket objects expire after 30 days

## Ideas to extend

- GitHub Actions: `dbt build` on a slim CI dataset for every pull request
- Run dbt in a container (KubernetesPodOperator or Cloud Run job) instead of a virtualenv on the worker
- Looker Studio dashboard on the marts
- Elementary or Great Expectations for anomaly detection
