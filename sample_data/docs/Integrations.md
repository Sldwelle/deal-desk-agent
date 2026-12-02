# Integrations
## Supported tools
Acme Platform integrates natively with Salesforce, HubSpot, Slack, and Zendesk. All other tools connect through the REST API or Zapier.
## API rate limits
The REST API allows 100 requests per minute per workspace. Enterprise workspaces can request raised limits.
## Webhooks
Webhooks fire on ticket creation, status change, and customer reply. Failed deliveries retry 5 times with exponential backoff.
