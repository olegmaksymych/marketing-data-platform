output "airflow_uri" {
  description = "Airflow web interface."
  value       = google_composer_environment.main.config[0].airflow_uri
}

output "dag_gcs_prefix" {
  description = "Cloud Storage folder for DAG files."
  value       = google_composer_environment.main.config[0].dag_gcs_prefix
}

output "composer_bucket" {
  description = "Environment bucket. The project code is uploaded to its data/ folder."
  value       = trimsuffix(google_composer_environment.main.config[0].dag_gcs_prefix, "/dags")
}

output "raw_bucket" {
  description = "Bucket for raw daily files."
  value       = google_storage_bucket.raw.name
}
