# Dialogflow CX Chatbot — Self Learning Project

> ⚠️ **Learning Project** — Personal study of building AI chatbots on GCP
> using Dialogflow CX, Cloud Functions (Python), and Pub/Sub. Not production code.
> Mock APIs used in place of real backends.

## Architecture I Studied

```
User → Dialogflow CX → Cloud Functions (webhook)
                              ↓
                         Pub/Sub Topic
                              ↓
                    Cloud Functions (subscriber)
                         ↙        ↘
                   Firestore      CRM webhook (mock)
```

## What Each Piece Does

| Component | Role |
|-----------|------|
| Dialogflow CX | NLP — understands intent and extracts parameters |
| Cloud Functions (fulfillment) | Webhook — fetches data, publishes to Pub/Sub |
| Pub/Sub | Decouples chatbot response from slow CRM operations |
| Cloud Functions (processor) | Subscriber — writes to Firestore, pushes to CRM |
| Firestore | Permanent ticket record storage |
| Dead Letter Queue | Catches failed messages after 5 retry attempts |

## Key Things I Learned

**Why async (Pub/Sub) instead of direct CRM call?**
Dialogflow requires a webhook response in < 30 seconds. CRM APIs can be slow.
Publishing to Pub/Sub is fast (<100ms), so the chatbot responds immediately
while the ticket is processed in the background.

**min_instance_count = 1 on fulfillment function:**
Cold starts add 2-5 seconds to the first request. With Dialogflow's 30s limit,
that's a significant chunk. Keeping one warm instance eliminates this.

## Local Testing
```bash
cd functions/fulfillment
pip install -r requirements.txt
functions-framework --target dialogflow_fulfillment --debug

# Test with curl
curl -X POST http://localhost:8080 \
  -H "Content-Type: application/json" \
  -d '{"fulfillmentInfo":{"tag":"get_account_status"},"sessionInfo":{"parameters":{"account_id":"ACC-123"}}}'
```
