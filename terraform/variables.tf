variable "project_id" {
  description = "GCP project that hosts the platform."
  type        = string
}

variable "region" {
  description = "Region for Cloud Composer. Keep it in the US so it matches the BigQuery location used for the public GA4 dataset."
  type        = string
  default     = "us-central1"
}

variable "bq_location" {
  description = "BigQuery and Cloud Storage location. The public GA4 sample dataset is in the US."
  type        = string
  default     = "US"
}

variable "environment_name" {
  description = "Name of the Cloud Composer environment."
  type        = string
  default     = "marketing-composer"
}

variable "image_version" {
  description = "Composer image. List valid values with: gcloud composer image-versions list --location=<region>"
  type        = string
  default     = "composer-3-airflow-2"
}
