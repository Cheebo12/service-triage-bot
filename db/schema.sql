-- Application schema for the Service Triage Bot.
-- Run by db/init.sh with psql variables (-v name=value).
-- Safe to run again: every statement is idempotent.

-- ── Tickets ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS tickets (
    id                  BIGSERIAL PRIMARY KEY,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    source              TEXT        NOT NULL DEFAULT 'webhook',   -- webhook | email | form
    external_id         TEXT,                                      -- e.g. e-mail Message-ID, for de-duplication
    customer_name       TEXT,
    customer_email      TEXT,
    customer_phone      TEXT,
    subject             TEXT,
    body                TEXT        NOT NULL,

    category            TEXT        NOT NULL,
    urgency             SMALLINT    NOT NULL CHECK (urgency BETWEEN 1 AND 4),
    urgency_reason      TEXT,
    summary             TEXT,
    missing_info        JSONB       NOT NULL DEFAULT '[]'::jsonb,
    language            TEXT,
    confidence          TEXT,
    needs_human_review  BOOLEAN     NOT NULL DEFAULT false,
    routed_to           TEXT        NOT NULL,
    alert_sent          BOOLEAN     NOT NULL DEFAULT false,

    draft_reply         TEXT,
    status              TEXT        NOT NULL DEFAULT 'new'
                        CHECK (status IN ('new', 'in_progress', 'answered', 'closed', 'spam')),

    llm_provider        TEXT,
    llm_model           TEXT,
    tokens_in           INTEGER,
    tokens_out          INTEGER,
    processing_ms       INTEGER,
    triage_raw          JSONB,

    anonymized_at       TIMESTAMPTZ
);

CREATE UNIQUE INDEX IF NOT EXISTS tickets_external_id_uq ON tickets (source, external_id)
    WHERE external_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS tickets_created_at_idx ON tickets (created_at DESC);
CREATE INDEX IF NOT EXISTS tickets_open_idx ON tickets (urgency, created_at)
    WHERE status IN ('new', 'in_progress');

-- ── Settings (non-secret configuration, editable at runtime) ─
-- API keys live in n8n's encrypted credential store, never here.
CREATE TABLE IF NOT EXISTS app_settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    description TEXT,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO app_settings (key, value, description) VALUES
    ('llm_provider',      :'llm_provider',      'mock | anthropic | openai | google'),
    ('anthropic_model',   :'anthropic_model',   'Anthropic model ID'),
    ('openai_model',      :'openai_model',      'OpenAI model ID'),
    ('google_model',      :'google_model',      'Google Gemini model ID'),
    ('company_name',      :'company_name',      'Used in reply drafts'),
    ('emergency_hotline', :'emergency_hotline', 'Shown in replies to critical requests'),
    ('alert_webhook_url', :'alert_webhook_url', 'Slack/Teams/Mattermost incoming webhook; empty = off'),
    ('retention_days',    :'retention_days',    'Anonymise personal data after N days')
ON CONFLICT (key) DO NOTHING;

-- ── Routing rules (category → team), editable without touching workflows
CREATE TABLE IF NOT EXISTS routing_rules (
    category    TEXT PRIMARY KEY,
    team        TEXT NOT NULL,
    team_email  TEXT
);

INSERT INTO routing_rules (category, team, team_email) VALUES
    ('fault',           'Technischer Service', 'service@example.com'),
    ('quote_request',   'Vertrieb',            'vertrieb@example.com'),
    ('appointment',     'Disposition',         'dispo@example.com'),
    ('billing',         'Buchhaltung',         'buchhaltung@example.com'),
    ('complaint',       'Qualitätsmanagement', 'qm@example.com'),
    ('general_inquiry', 'Kundenservice',       'kundenservice@example.com'),
    ('spam',            'Kein Team (Spam)',    NULL)
ON CONFLICT (category) DO NOTHING;

-- ── Reporting view used by the dashboard ────────────────────
CREATE OR REPLACE VIEW ticket_stats_7d AS
SELECT
    count(*)                                         AS total,
    count(*) FILTER (WHERE urgency = 1)              AS critical,
    count(*) FILTER (WHERE needs_human_review)       AS needs_review,
    count(*) FILTER (WHERE status IN ('new','in_progress')) AS open,
    round(avg(processing_ms))::int                   AS avg_processing_ms,
    coalesce(sum(tokens_in), 0)                      AS tokens_in,
    coalesce(sum(tokens_out), 0)                     AS tokens_out
FROM tickets
WHERE created_at > now() - interval '7 days';

-- ── Least-privilege access for the app user ─────────────────
-- Can read/insert/update tickets and read config. Cannot drop tables
-- or delete rows (anonymisation is an UPDATE, not a DELETE).
GRANT USAGE ON SCHEMA public TO :"app_user";
GRANT SELECT, INSERT, UPDATE ON tickets TO :"app_user";
GRANT USAGE, SELECT ON SEQUENCE tickets_id_seq TO :"app_user";
GRANT SELECT ON app_settings, routing_rules, ticket_stats_7d TO :"app_user";
GRANT UPDATE (value, updated_at) ON app_settings TO :"app_user";
