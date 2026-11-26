#!/bin/sh
# Runs INSIDE the n8n container (via `make bootstrap`):
#   1. creates/updates n8n credentials from environment variables
#      (stored encrypted with N8N_ENCRYPTION_KEY; the plain-text file is deleted)
#   2. imports the workflows from /workflows
#   3. publishes (activates) the workflows that should run
# Safe to run again, e.g. after rotating an API key or changing a workflow.
set -eu

: "${APP_DB_NAME:?}" "${APP_DB_USER:?}" "${APP_DB_PASSWORD:?}" "${TRIAGE_WEBHOOK_TOKEN:?}"
WORKFLOW_DIR="${WORKFLOW_DIR:-/workflows}"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
CREDS="$TMP/credentials.json"

# Build the credentials file with node (always present in the n8n image) so
# that special characters in secrets are JSON-escaped correctly.
node - "$CREDS" <<'JS'
const fs = require('fs');
const e = process.env;
const placeholder = (v) => (v && v.trim() ? v.trim() : 'not-configured');
const creds = [
  {
    id: 'credTriageAppDb1', name: 'Triage App DB', type: 'postgres',
    data: {
      host: e.APP_DB_HOST || 'postgres', port: Number(e.APP_DB_PORT || 5432),
      database: e.APP_DB_NAME, user: e.APP_DB_USER, password: e.APP_DB_PASSWORD,
      ssl: 'disable', allowUnauthorizedCerts: false,
    },
  },
  {
    id: 'credWebhookToken', name: 'Triage Webhook Token', type: 'httpHeaderAuth',
    data: { name: 'X-Webhook-Token', value: e.TRIAGE_WEBHOOK_TOKEN },
  },
  { id: 'credAnthropic001', name: 'Anthropic API', type: 'anthropicApi', data: { apiKey: placeholder(e.ANTHROPIC_API_KEY) } },
  { id: 'credOpenAi000001', name: 'OpenAI API', type: 'openAiApi', data: { apiKey: placeholder(e.OPENAI_API_KEY) } },
  {
    id: 'credGoogleAi0001', name: 'Google Gemini API', type: 'googlePalmApi',
    data: { host: 'https://generativelanguage.googleapis.com', apiKey: placeholder(e.GOOGLE_API_KEY) },
  },
];
fs.writeFileSync(process.argv[2], JSON.stringify(creds), { mode: 0o600 });
const configured = ['ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'GOOGLE_API_KEY'].filter((k) => (e[k] || '').trim());
console.log(`bootstrap: API keys configured: ${configured.length ? configured.join(', ') : 'none (mock provider only)'}`);
JS

echo "bootstrap: importing credentials"
n8n import:credentials --input="$CREDS"

echo "bootstrap: importing workflows"
n8n import:workflow --separate --input="$WORKFLOW_DIR"

# Workflows marked "active": true in their JSON are published.
# Sub-workflows go first: n8n refuses to publish a workflow whose
# sub-workflows are not published yet.
publish_ids() {
  node -e '
    const fs = require("fs"), path = require("path"), dir = process.argv[1];
    const wfs = fs.readdirSync(dir).filter((f) => f.endsWith(".json"))
      .map((f) => JSON.parse(fs.readFileSync(path.join(dir, f), "utf8")))
      .filter((w) => w.active);
    const callsOthers = (w) => w.nodes.some((n) => n.type === "n8n-nodes-base.executeWorkflow");
    wfs.sort((a, b) => callsOthers(a) - callsOthers(b));
    console.log(wfs.map((w) => w.id).join("\n"));
  ' "$WORKFLOW_DIR"
}
for id in $(publish_ids); do
  echo "bootstrap: publishing $id"
  n8n publish:workflow --id="$id"
done

echo "bootstrap: done. Restart n8n to load the changes: docker compose restart n8n"
