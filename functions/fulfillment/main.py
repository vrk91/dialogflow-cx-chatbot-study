"""
Dialogflow CX Webhook Fulfillment — Study Notes

Learning: Dialogflow CX calls this Cloud Function (webhook) when it needs
to fetch real data or take an action. The function receives a JSON payload
with the detected intent and parameters, and returns a text response.

Key things I learned:
- fulfillmentInfo.tag tells you WHICH flow/page triggered the webhook
- sessionInfo.parameters contains entities extracted from the user's message
- You must return the response in Dialogflow's specific JSON format
- Cloud Functions gen2 is recommended for lower cold-start latency
"""

import functions_framework
from google.cloud import pubsub_v1
import json
import requests
import os

# Initialize Pub/Sub publisher at module level (not inside handler)
# so it's reused across warm invocations — reduces latency
publisher = pubsub_v1.PublisherClient()
TOPIC_PATH = publisher.topic_path(
    os.environ["PROJECT_ID"],
    os.environ["PUBSUB_TOPIC"]
)


@functions_framework.http
def dialogflow_fulfillment(request):
    """Main webhook handler — routes to the right intent handler."""
    req = request.get_json(silent=True)

    tag = req.get("fulfillmentInfo", {}).get("tag", "")
    params = req.get("sessionInfo", {}).get("parameters", {})

    # Route by tag (set in Dialogflow CX flow designer)
    handlers = {
        "get_account_status": handle_account_status,
        "create_support_ticket": handle_ticket_creation,
        "escalate_to_human": handle_escalation,
    }

    handler = handlers.get(tag)
    if handler:
        return handler(params)

    return build_response("I'm not sure how to help with that. Can you rephrase?")


def handle_account_status(params):
    """Fetch account status from a mock API."""
    account_id = params.get("account_id")
    if not account_id:
        return build_response("What's your account ID? I'll look it up.")

    # In study: using httpbin as a mock API stand-in
    # In real usage: call your actual backend API here
    try:
        resp = requests.get(
            f"{os.environ.get('API_URL', 'https://httpbin.org/get')}",
            params={"account_id": account_id},
            timeout=5
        )
        if resp.status_code == 200:
            return build_response(
                f"I found account {account_id}. Status: Active. "
                f"Is there anything else you need?"
            )
    except requests.Timeout:
        return build_response("The account service is slow right now. Try again in a moment.")

    return build_response("I couldn't find that account. Double-check the ID?")


def handle_ticket_creation(params):
    """Create a support ticket via Pub/Sub (async)."""
    ticket = {
        "account_id": params.get("account_id", "unknown"),
        "issue":      params.get("issue_summary", "No summary provided"),
        "priority":   params.get("priority", "medium"),
        "source":     "chatbot"
    }

    # Publish to Pub/Sub — the subscriber Cloud Function handles CRM integration
    # Async pattern means the chatbot responds immediately without waiting for CRM
    future = publisher.publish(TOPIC_PATH, json.dumps(ticket).encode("utf-8"))
    msg_id = future.result()

    return build_response(
        f"Support ticket created! Reference: {msg_id[:8].upper()}. "
        f"Expect a reply within 4 hours."
    )


def handle_escalation(params):
    return build_response(
        "Connecting you to a live agent now. Estimated wait: under 5 minutes."
    )


def build_response(text: str) -> dict:
    """Build a Dialogflow CX webhook response payload."""
    return {
        "fulfillmentResponse": {
            "messages": [{"text": {"text": [text]}}]
        }
    }
