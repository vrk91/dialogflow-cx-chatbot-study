"""
Pub/Sub Ticket Processor — Study Notes

Learning: Why use Pub/Sub instead of calling the CRM directly from the fulfillment function?

1. Decoupling: If the CRM is slow or down, the chatbot still responds fast
2. Retry: Pub/Sub retries failed messages automatically (up to max_delivery_attempts)
3. Dead letter: After N failures, message goes to DLQ for manual inspection
4. Fan-out: Easy to add more subscribers (analytics, notifications) without changing the chatbot

This is the "async processing" pattern — chatbot publishes, this function consumes.
"""

import functions_framework
import base64
import json
from google.cloud import firestore
import requests
import os
import logging

logger = logging.getLogger(__name__)
db = firestore.Client()


@functions_framework.cloud_event
def process_ticket(cloud_event):
    """
    Triggered by Pub/Sub message.
    Writes to Firestore and pushes to CRM webhook.
    If either fails, raises an exception so Pub/Sub retries.
    """
    # Decode the Pub/Sub message
    message_data = base64.b64decode(cloud_event.data["message"]["data"])
    ticket = json.loads(message_data)

    logger.info(f"Processing ticket for account: {ticket.get('account_id')}")

    # Write to Firestore — creates a permanent record
    ticket_ref = db.collection("support_tickets").document()
    ticket_ref.set({
        **ticket,
        "ticket_id":  ticket_ref.id,
        "status":     "open",
        "created_at": firestore.SERVER_TIMESTAMP,
    })
    logger.info(f"Firestore ticket created: {ticket_ref.id}")

    # Push to CRM (mock endpoint for study purposes)
    crm_url = os.environ.get("CRM_WEBHOOK_URL", "https://httpbin.org/post")
    resp = requests.post(
        crm_url,
        json={**ticket, "ticket_id": ticket_ref.id},
        timeout=10
    )

    if resp.status_code not in (200, 201):
        # Raise so Pub/Sub retries — eventually goes to DLQ
        raise RuntimeError(
            f"CRM push failed with status {resp.status_code}. "
            f"Pub/Sub will retry."
        )

    logger.info("Ticket successfully pushed to CRM")
