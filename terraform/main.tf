locals {
  required_apis = [
    "composer.googleapis.com",
    "bigquery.googleapis.com",
    "storage.googleapis.com",
    "iam.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ]

  composer_roles = [
    "roles/composer.worker",
    "roles/bigquery.dataEditor",
    "roles/bigquery.jobUser",
    "roles/storage.objectAdmin",
  ]
}

resource "google_project_service" "apis" {
  for_each           = toset(local.required_apis)
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_service_account" "composer" {
  project      = var.project_id
  account_id   = "composer-marketing"
  display_name = "Composer service account for the marketing data platform"
  depends_on   = [google_project_service.apis]
}

resource "google_project_iam_member" "composer" {
  for_each = toset(local.composer_roles)
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.composer.email}"
}

resource "google_storage_bucket" "raw" {
  project                     = var.project_id
  name                        = "${var.project_id}-marketing-raw"
  location                    = var.bq_location
  uniform_bucket_level_access = true
  force_destroy               = true

  lifecycle_rule {
    condition {
      age = 30
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_composer_environment" "main" {
  project = var.project_id
  name    = var.environment_name
  region  = var.region

  config {
    environment_size = "ENVIRONMENT_SIZE_SMALL"

    software_config {
      image_version = var.image_version

      env_variables = {
        GCP_PROJECT = var.project_id
        GCS_BUCKET  = google_storage_bucket.raw.name
        BQ_LOCATION = var.bq_location
        RAW_DATASET = "raw"
      }
    }

    node_config {
      service_account = google_service_account.composer.email
    }
  }

  depends_on = [google_project_iam_member.composer]
}
