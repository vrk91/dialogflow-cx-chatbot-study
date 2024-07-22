/**
 * Chatbot Infrastructure — Study Notes
 *
 * Learning: What infrastructure does this chatbot need?
 * - Pub/Sub topic: the queue between fulfillment and ticket processor
 * - Pub/Sub DLQ: where messages go after 5 failed delivery attempts
 * - Cloud Functions gen2 (fulfillment): handles Dialogflow webhooks
 * - Cloud Functions gen2 (processor): triggered by Pub/Sub
 * - Firestore: stores tickets in a NoSQL document structure
 *
 * Cloud Functions gen2 vs gen1:
 * - Gen2 is built on Cloud Run — supports min instances (avoids cold starts)
 * - Better VPC connectivity
 * - Supports larger instances and longer timeouts
 */

resource "google_pubsub_topic" "support_events" {
  project                    = var.project_id
  name                       = "chatbot-support-events"
  message_retention_duration = "86400s"  # 24h — keep unprocessed messages
}

resource "google_pubsub_topic" "dead_letter" {
  project = var.project_id
  name    = "chatbot-support-events-dlq"
}

resource "google_pubsub_subscription" "processor_sub" {
  project = var.project_id
  name    = "ticket-processor-subscription"
  topic   = google_pubsub_topic.support_events.name

  ack_deadline_seconds = 60  # 60s to process each message before retry

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.dead_letter.id
    max_delivery_attempts = 5  # 5 failures → DLQ
  }

  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "300s"  # Exponential backoff up to 5 minutes
  }
}

resource "google_cloudfunctions2_function" "fulfillment" {
  project  = var.project_id
  name     = "dialogflow-fulfillment"
  location = var.region

  build_config {
    runtime     = "python312"
    entry_point = "dialogflow_fulfillment"
    source {
      storage_source {
        bucket = var.source_bucket
        object = "fulfillment.zip"
      }
    }
  }

  service_config {
    min_instance_count    = 1    # Avoid cold starts on first message
    max_instance_count    = 100
    available_memory      = "256M"
    timeout_seconds       = 10   # Dialogflow requires response in < 30s
    service_account_email = var.fulfillment_sa_email

    environment_variables = {
      PROJECT_ID   = var.project_id
      PUBSUB_TOPIC = google_pubsub_topic.support_events.name
    }
  }
}

variable "project_id"         { type = string }
variable "region"             { type = string; default = "us-central1" }
variable "source_bucket"      { type = string }
variable "fulfillment_sa_email" { type = string }
