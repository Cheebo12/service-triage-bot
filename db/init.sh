#!/bin/sh
# Runs once, on the first start of an empty Postgres volume
# (mounted into /docker-entrypoint-initdb.d by docker-compose.yml).
#
# Creates two databases with separate users:
#   n8n     – n8n's internal data (workflows, executions, encrypted credentials)
#   triage  – application data (tickets, settings) for a least-privilege user
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" \
  -v n8n_db="$N8N_DB_NAME" -v n8n_user="$N8N_DB_USER" -v n8n_pw="$N8N_DB_PASSWORD" \
  -v app_db="$APP_DB_NAME" -v app_user="$APP_DB_USER" -v app_pw="$APP_DB_PASSWORD" <<'SQL'
CREATE USER :"n8n_user" WITH PASSWORD :'n8n_pw';
CREATE DATABASE :"n8n_db" OWNER :"n8n_user";
CREATE USER :"app_user" WITH PASSWORD :'app_pw';
CREATE DATABASE :"app_db";
REVOKE ALL ON DATABASE :"app_db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"app_db" TO :"app_user";
SQL

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$APP_DB_NAME" \
  -v app_user="$APP_DB_USER" \
  -v llm_provider="${LLM_PROVIDER:-mock}" \
  -v anthropic_model="${ANTHROPIC_MODEL:-claude-haiku-5-5}" \
  -v openai_model="${OPENAI_MODEL:-gpt-5.4-mini}" \
  -v google_model="${GOOGLE_MODEL:-gemini-3.6-flash}" \
  -v company_name="${COMPANY_NAME:-Muster Sicherheitstechnik GmbH}" \
  -v emergency_hotline="${EMERGENCY_HOTLINE:-+49 221 000000-0}" \
  -v alert_webhook_url="${ALERT_WEBHOOK_URL:-}" \
  -v retention_days="${RETENTION_DAYS:-90}" \
  -f /schema.sql

echo "init.sh: databases '$N8N_DB_NAME' and '$APP_DB_NAME' ready."
