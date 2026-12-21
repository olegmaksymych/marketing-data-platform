import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.utils.task_group import TaskGroup

PROJECT_ROOT = os.environ.get("PROJECT_ROOT", "/home/airflow/gcs/data/marketing-data-platform")
DBT_TARGET = os.environ.get("DBT_TARGET", "prod")
WORK_DIR = "/tmp/marketing_{{ ds_nodash }}"
DBT_WORK_DIR = "/tmp/dbt_{{ ds_nodash }}"
DBT_VENV = "/tmp/dbt_venv"
AD_REFRESH_DAYS = 3
FX_REFRESH_DAYS = 7

DBT_SETUP = f"""set -euo pipefail
if [ ! -x {DBT_VENV}/bin/dbt ]; then
    python -m venv {DBT_VENV}
    {DBT_VENV}/bin/pip install --quiet "dbt-bigquery>=1.9,<2.0"
fi
rm -rf {DBT_WORK_DIR}
mkdir -p {DBT_WORK_DIR}
cp -r {PROJECT_ROOT}/dbt_project/. {DBT_WORK_DIR}/
cp {DBT_WORK_DIR}/profiles.yml.example {DBT_WORK_DIR}/profiles.yml
export DBT_PROFILES_DIR={DBT_WORK_DIR}
cd {DBT_WORK_DIR}
{DBT_VENV}/bin/dbt deps
"""


def dbt_command(arguments: str) -> str:
    return f"{DBT_SETUP}{DBT_VENV}/bin/dbt {arguments} --target {DBT_TARGET}"


default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=45),
}

with DAG(
    dag_id="marketing_data_platform",
    description="Fetch ad platform data and FX rates, load BigQuery raw tables, run dbt build with tests.",
    schedule="0 6 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["marketing", "dbt", "bigquery"],
) as dag:
    with TaskGroup(group_id="extract") as extract:
        extract_ads = BashOperator(
            task_id="extract_ad_platforms",
            bash_command=(
                f"python {PROJECT_ROOT}/ingestion/generate_data.py "
                f"--end-date {{{{ ds }}}} --days {AD_REFRESH_DAYS} --out {WORK_DIR}"
            ),
        )
        extract_fx = BashOperator(
            task_id="extract_fx_rates",
            bash_command=(
                f"python {PROJECT_ROOT}/ingestion/fetch_fx_rates.py "
                f"--end-date {{{{ ds }}}} --days {FX_REFRESH_DAYS} --out {WORK_DIR}"
            ),
        )

    load_raw = BashOperator(
        task_id="load_raw_to_bigquery",
        bash_command=f"python {PROJECT_ROOT}/ingestion/load_to_bigquery.py --data-dir {WORK_DIR}",
    )

    check_freshness = BashOperator(
        task_id="check_source_freshness",
        bash_command=dbt_command("source freshness"),
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=dbt_command("build"),
    )

    cleanup = BashOperator(
        task_id="cleanup_work_dir",
        bash_command=f"rm -rf {WORK_DIR}",
        trigger_rule="all_done",
    )

    extract >> load_raw >> check_freshness >> dbt_build >> cleanup
