#!/usr/bin/env python3
"""
Builds the importable n8n workflow JSON files in workflows/ from:
  - workflows/src/*.js         (Code-node logic, unit-tested in tests/)
  - assistants/*.system.de.txt (system prompts)

Why generate instead of exporting from the n8n editor?
  - Prompts and code live in reviewable, testable files, not inside JSON strings.
  - One change to a prompt updates every workflow that uses it.
  - CI checks that the committed JSON matches the sources.

Usage:  python3 scripts/build_workflows.py          # write files
        python3 scripts/build_workflows.py --check  # exit 1 if files are stale
"""
from __future__ import annotations

import json
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "workflows" / "src"
OUT = ROOT / "workflows"
MARKER = "// ---- n8n ----"

# Fixed IDs so workflows can reference each other and credentials after import.
WF = {
    "triage": "svcTriageMain001",
    "router": "svcLlmRouter0001",
    "dashboard": "svcDashboard0001",
    "retention": "svcRetention0001",
    "email": "svcEmailIntake01",
}
CRED = {
    "app_db": {"id": "credTriageAppDb1", "name": "Triage App DB"},
    "webhook": {"id": "credWebhookToken", "name": "Triage Webhook Token"},
    "anthropic": {"id": "credAnthropic001", "name": "Anthropic API"},
    "openai": {"id": "credOpenAi000001", "name": "OpenAI API"},
    "google": {"id": "credGoogleAi0001", "name": "Google Gemini API"},
}

# Node type versions, tested against the n8n version pinned in docker-compose.yml.
V = {
    "webhook": 2.1,
    "code": 2,
    "if": 2.2,
    "switch": 3.2,
    "http": 4.2,
    "respond": 1.4,
    "postgres": 2.6,
    "execWf": 1.2,
    "execWfTrigger": 1.1,
    "schedule": 1.2,
    "imap": 2.1,
    "sticky": 1,
}


# ── helpers ───────────────────────────────────────────────────
def code_from(name: str, replacements: dict[str, str] | None = None) -> str:
    """Return a src file as n8n Code-node code (whole file, placeholders filled)."""
    text = (SRC / name).read_text(encoding="utf-8")
    assert MARKER in text, f"{name} is missing the '{MARKER}' marker"
    for key, value in (replacements or {}).items():
        text = text.replace(key, json.dumps(value, ensure_ascii=False))
    leftover = re.findall(r"__[A-Z_]+__", text)
    assert not leftover, f"unfilled placeholder {leftover} in {name}"
    return text.strip() + "\n"


def prompt(name: str) -> str:
    return (ROOT / "assistants" / name).read_text(encoding="utf-8").strip()


def node(name, type_, version, pos, params=None, **extra):
    n = {
        "parameters": params or {},
        "name": name,
        "type": type_,
        "typeVersion": version,
        "position": list(pos),
        "id": stable_uuid(f"node:{name}:{type_}"),
    }
    n.update(extra)
    return n


def stable_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"service-triage-bot/{seed}"))


def hash_str(s: str) -> int:
    # Stable across runs (Python's hash() is salted)
    h = 1469598103934665603
    for ch in s.encode():
        h = ((h ^ ch) * 1099511628211) & ((1 << 64) - 1)
    return h


def code_node(name, pos, code, **extra):
    return node(name, "n8n-nodes-base.code", V["code"], pos, {"jsCode": code}, **extra)


def pg_node(name, pos, query, replacement=None, **extra):
    options = {}
    if replacement:
        options["queryReplacement"] = replacement
    return node(
        name, "n8n-nodes-base.postgres", V["postgres"], pos,
        {"operation": "executeQuery", "query": query, "options": options},
        credentials={"postgres": CRED["app_db"]}, **extra,
    )


def sticky(name, pos, text, width=420, height=200, color=7):
    return node(name, "n8n-nodes-base.stickyNote", V["sticky"], pos,
                {"content": text, "width": width, "height": height, "color": color})


def if_node(name, pos, left, op, right=None, kind="boolean"):
    operator = {"type": kind, "operation": op}
    if op in ("true", "false", "empty", "notEmpty"):
        operator["singleValue"] = True
    cond = {"id": f"c-{hash_str(name):x}"[:12], "leftValue": left, "operator": operator}
    if right is not None:
        cond["rightValue"] = right
    return node(name, "n8n-nodes-base.if", V["if"], pos, {
        "conditions": {
            "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
            "conditions": [cond],
            "combinator": "and",
        },
        "options": {},
    })


def connect(*pairs):
    """connect(("A", "B"), ("IF", "C", 1)) → n8n connections object."""
    conns: dict = {}
    for pair in pairs:
        src, dst, out_idx = (pair + (0,))[:3]
        outs = conns.setdefault(src, {"main": []})["main"]
        while len(outs) <= out_idx:
            outs.append([])
        outs[out_idx].append({"node": dst, "type": "main", "index": 0})
    return conns


def workflow(key, name, nodes, connections, active=False, tags=None):
    return {
        "id": WF[key],
        "name": name,
        "nodes": nodes,
        "connections": connections,
        "active": active,
        "settings": {
            "executionOrder": "v1",
            "saveManualExecutions": True,
            "callerPolicy": "workflowsFromSameOwner",
            "timezone": "Europe/Berlin",
        },
        "pinData": {},
        "tags": [],
        "meta": {"templateCredsSetupCompleted": True},
        "versionId": stable_uuid(f"version:{key}"),
    }


# ── 02 LLM Router (sub-workflow) ──────────────────────────────
def build_router():
    http_common = {
        "method": "POST",
        "sendBody": True,
        "specifyBody": "json",
        "jsonBody": "={{ JSON.stringify($json.body) }}",
        "options": {"timeout": 60000},
    }
    nodes = [
        sticky("About", (-40, -260), (
            "## LLM Router\n"
            "One entry point for every model call.\n\n"
            "- **Input:** `system`, `user`, `json`, `max_tokens`, `temperature`\n"
            "- **Output:** `text`, `provider`, `model`, `tokens_in`, `tokens_out`, `latency_ms`, `error`\n"
            "- Provider comes from table `app_settings` (key `llm_provider`) — switch with "
            "`make provider P=anthropic`, no restart\n"
            "- API keys live in n8n credentials, never in workflow code\n"
            "- `mock` = keyword rules, no API key, no cost"
        ), width=520, height=230, color=5),
        node("When called by another workflow", "n8n-nodes-base.executeWorkflowTrigger",
             V["execWfTrigger"], (0, 100), {"inputSource": "passthrough"}),
        pg_node("Load settings", (220, 100),
                "SELECT json_object_agg(key, value) AS settings FROM app_settings;"),
        code_node("Build provider request", (440, 100), code_from("router-build-request.js")),
        node("Provider", "n8n-nodes-base.switch", V["switch"], (660, 100), {
            "rules": {"values": [
                {
                    "conditions": {
                        "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
                        "conditions": [{
                            "id": f"p-{p}", "leftValue": "={{ $json.provider }}", "rightValue": p,
                            "operator": {"type": "string", "operation": "equals"},
                        }],
                        "combinator": "and",
                    },
                    "renameOutput": True, "outputKey": p,
                } for p in ("anthropic", "openai", "google", "mock")
            ]},
            "options": {},
        }),
        node("Anthropic", "n8n-nodes-base.httpRequest", V["http"], (900, -140), {
            **http_common,
            "url": "={{ $json.url }}",
            "authentication": "predefinedCredentialType",
            "nodeCredentialType": "anthropicApi",
            "sendHeaders": True,
            "headerParameters": {"parameters": [{"name": "anthropic-version", "value": "2023-06-01"}]},
        }, credentials={"anthropicApi": CRED["anthropic"]},
           retryOnFail=True, maxTries=3, waitBetweenTries=3000, onError="continueRegularOutput"),
        node("OpenAI", "n8n-nodes-base.httpRequest", V["http"], (900, 20), {
            **http_common,
            "url": "={{ $json.url }}",
            "authentication": "predefinedCredentialType",
            "nodeCredentialType": "openAiApi",
        }, credentials={"openAiApi": CRED["openai"]},
           retryOnFail=True, maxTries=3, waitBetweenTries=3000, onError="continueRegularOutput"),
        node("Google Gemini", "n8n-nodes-base.httpRequest", V["http"], (900, 180), {
            **http_common,
            "url": "={{ $json.url }}",
            "authentication": "predefinedCredentialType",
            "nodeCredentialType": "googlePalmApi",
        }, credentials={"googlePalmApi": CRED["google"]},
           retryOnFail=True, maxTries=3, waitBetweenTries=3000, onError="continueRegularOutput"),
        code_node("Mock (no API key)", (900, 340), code_from("router-mock.js")),
        code_node("Normalize response", (1140, 100), code_from("router-normalize.js")),
    ]
    conns = connect(
        ("When called by another workflow", "Load settings"),
        ("Load settings", "Build provider request"),
        ("Build provider request", "Provider"),
        ("Provider", "Anthropic", 0),
        ("Provider", "OpenAI", 1),
        ("Provider", "Google Gemini", 2),
        ("Provider", "Mock (no API key)", 3),
        ("Anthropic", "Normalize response"),
        ("OpenAI", "Normalize response"),
        ("Google Gemini", "Normalize response"),
        ("Mock (no API key)", "Normalize response"),
    )
    return workflow("router", "02 · LLM Router (sub-workflow)", nodes, conns, active=True)


# ── 01 Service request triage ─────────────────────────────────
def exec_router(name, pos):
    return node(name, "n8n-nodes-base.executeWorkflow", V["execWf"], pos, {
        "workflowId": {"__rl": True, "mode": "id", "value": WF["router"]},
        "options": {"waitForSubWorkflow": True},
    })


INSERT_TICKET = """
INSERT INTO tickets (
  source, external_id, customer_name, customer_email, customer_phone, subject, body,
  category, urgency, urgency_reason, summary, missing_info, language, confidence,
  needs_human_review, routed_to, draft_reply, status, llm_provider, llm_model,
  tokens_in, tokens_out, processing_ms, triage_raw
)
SELECT
  r.source, r.external_id, r.customer_name, r.customer_email, r.customer_phone, r.subject, r.body,
  r.category, r.urgency, r.urgency_reason, r.summary, coalesce(r.missing_info, '[]'::jsonb), r.language, r.confidence,
  r.needs_human_review, r.routed_to, r.draft_reply, r.status, r.llm_provider, r.llm_model,
  r.tokens_in, r.tokens_out, r.processing_ms, r.triage_raw
FROM jsonb_populate_record(NULL::tickets, $1::jsonb) AS r
ON CONFLICT (source, external_id) WHERE external_id IS NOT NULL
  DO UPDATE SET external_id = EXCLUDED.external_id
RETURNING id, (xmax <> 0) AS duplicate;
""".strip()

LOAD_CONTEXT = """
SELECT
  (SELECT json_object_agg(key, value) FROM app_settings) AS settings,
  coalesce((SELECT team FROM routing_rules WHERE category = $1), 'Kundenservice') AS team,
  (SELECT team_email FROM routing_rules WHERE category = $1) AS team_email;
""".strip()


def build_triage():
    triage_code = code_from("build-triage-prompt.js", {"__TRIAGE_SYSTEM_PROMPT__": prompt("triage.system.de.txt")})
    reply_code = code_from("build-reply-prompt.js", {"__REPLY_SYSTEM_PROMPT__": prompt("reply-drafter.system.de.txt")})
    alert_body = (
        '={{ JSON.stringify({ text: '
        '($json._urgency === 1 ? "🚨 KRITISCH" : "⚠️ Hoch") + " · Ticket #" + $json.id + " → " + $json.routed_to '
        '+ "\\n" + ($json.summary || "") + ($json.needs_human_review ? "\\n(Bitte manuell prüfen)" : "") }) }}'
    )
    nodes = [
        sticky("About", (-60, -300), (
            "## Service request triage\n"
            "1. **Webhook** `POST /webhook/service-request` (header `X-Webhook-Token`)\n"
            "2. **Validate** input → 400 if invalid\n"
            "3. **LLM triage** → category, urgency 1–4, summary, missing info (JSON)\n"
            "4. **Parse** + validate + keyword guardrail (never trusts the model blindly)\n"
            "5. **Route** via table `routing_rules`\n"
            "6. **Draft reply** for a human to approve (skipped for spam)\n"
            "7. **Save** to Postgres, **alert** chat channel if urgency ≤ 2\n"
            "8. **Respond** with ticket number"
        ), width=560, height=250, color=5),
        node("Service request", "n8n-nodes-base.webhook", V["webhook"], (0, 100), {
            "httpMethod": "POST",
            "path": "service-request",
            "authentication": "headerAuth",
            "responseMode": "responseNode",
            "options": {"rawBody": False},
        }, credentials={"httpHeaderAuth": CRED["webhook"]}, webhookId=stable_uuid("webhook:service-request")),
        code_node("Validate input", (220, 100), code_from("normalize-input.js")),
        if_node("Valid?", (440, 100), "={{ $json.valid }}", "true"),
        node("Respond 400", "n8n-nodes-base.respondToWebhook", V["respond"], (660, 300), {
            "respondWith": "json",
            "responseBody": '={{ JSON.stringify({ ok: false, errors: $json.errors }) }}',
            "options": {"responseCode": 400},
        }),
        code_node("Build triage prompt", (660, 80), triage_code),
        exec_router("LLM: triage", (880, 80)),
        code_node("Parse triage", (1100, 80), code_from("parse-triage.js")),
        pg_node("Load context", (1320, 80), LOAD_CONTEXT, "={{ [$json.triage.category] }}"),
        if_node("Is spam?", (1540, 80), "={{ $('Parse triage').first().json.triage.category }}", "equals", "spam", kind="string"),
        code_node("Build reply prompt", (1760, 180), reply_code),
        exec_router("LLM: draft reply", (1980, 180)),
        code_node("Assemble ticket", (2200, 80), code_from("assemble-ticket.js")),
        pg_node("Save ticket", (2420, 80), INSERT_TICKET,
                "={{ [ JSON.stringify(Object.fromEntries(Object.entries($json).filter(([k]) => !k.startsWith('_')))) ] }}"),
        code_node("Merge ticket id", (2640, 80), (
            "const t = $('Assemble ticket').first().json;\n"
            "const saved = $input.first().json;\n"
            "return [{ json: { ...t, id: Number(saved.id), duplicate: saved.duplicate, _urgency: t.urgency } }];\n"
        )),
        if_node("Alert?", (2860, 80), "={{ $json._alert && !$json.duplicate }}", "true"),
        node("Send chat alert", "n8n-nodes-base.httpRequest", V["http"], (3080, -40), {
            "method": "POST",
            "url": "={{ $json._alert_url }}",
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": alert_body,
            "options": {"timeout": 10000},
        }, retryOnFail=True, maxTries=2, onError="continueRegularOutput"),
        pg_node("Mark alert sent", (3300, -40),
                "UPDATE tickets SET alert_sent = true WHERE id = $1 RETURNING id;",
                "={{ [$('Merge ticket id').first().json.id] }}", onError="continueRegularOutput"),
        node("Respond 201", "n8n-nodes-base.respondToWebhook", V["respond"], (3520, 80), {
            "respondWith": "json",
            "responseBody": (
                "={{ JSON.stringify((() => { const t = $('Merge ticket id').first().json; return {"
                " ok: true, ticket_id: t.id, duplicate: t.duplicate, category: t.category, urgency: t.urgency,"
                " routed_to: t.routed_to, needs_human_review: t.needs_human_review, summary: t.summary,"
                " missing_info: t.missing_info, provider: t.llm_provider, processing_ms: t.processing_ms }; })()) }}"
            ),
            "options": {"responseCode": 201},
        }),
    ]
    conns = connect(
        ("Service request", "Validate input"),
        ("Validate input", "Valid?"),
        ("Valid?", "Build triage prompt", 0),
        ("Valid?", "Respond 400", 1),
        ("Build triage prompt", "LLM: triage"),
        ("LLM: triage", "Parse triage"),
        ("Parse triage", "Load context"),
        ("Load context", "Is spam?"),
        ("Is spam?", "Assemble ticket", 0),
        ("Is spam?", "Build reply prompt", 1),
        ("Build reply prompt", "LLM: draft reply"),
        ("LLM: draft reply", "Assemble ticket"),
        ("Assemble ticket", "Save ticket"),
        ("Save ticket", "Merge ticket id"),
        ("Merge ticket id", "Alert?"),
        ("Alert?", "Send chat alert", 0),
        ("Alert?", "Respond 201", 1),
        ("Send chat alert", "Mark alert sent"),
        ("Mark alert sent", "Respond 201"),
    )
    return workflow("triage", "01 · Service request triage", nodes, conns, active=True)


# ── 03 Dashboard ──────────────────────────────────────────────
DASHBOARD_QUERY = """
SELECT json_build_object(
  'tickets', coalesce((
    SELECT json_agg(t ORDER BY t.status IN ('new','in_progress') DESC, t.urgency, t.created_at DESC)
    FROM (
      SELECT id, created_at, status, category, urgency, urgency_reason, summary, missing_info,
             needs_human_review, routed_to, customer_name, customer_email, customer_phone,
             subject, body, draft_reply, llm_provider, llm_model, tokens_in, tokens_out, processing_ms
      FROM tickets ORDER BY created_at DESC LIMIT 200
    ) t), '[]'::json),
  'stats', (SELECT row_to_json(s) FROM ticket_stats_7d s),
  'provider', (SELECT value FROM app_settings WHERE key = 'llm_provider')
) AS data;
""".strip()


def build_dashboard():
    nodes = [
        sticky("About", (-40, -220), (
            "## Ticket dashboard\n"
            "`GET /webhook/dashboard` → HTML page.\n\n"
            "Protected by Caddy basic auth (see Caddyfile). Refreshes every 60 s. "
            "\"Open draft in mail client\" lets a human review and send the AI draft."
        ), width=440, height=170, color=5),
        node("GET /dashboard", "n8n-nodes-base.webhook", V["webhook"], (0, 60), {
            "httpMethod": "GET", "path": "dashboard", "responseMode": "responseNode", "options": {},
        }, webhookId=stable_uuid("webhook:dashboard")),
        pg_node("Load tickets", (220, 60), DASHBOARD_QUERY),
        code_node("Render HTML", (440, 60), code_from("dashboard-html.js")),
        node("Respond HTML", "n8n-nodes-base.respondToWebhook", V["respond"], (660, 60), {
            "respondWith": "text",
            "responseBody": "={{ $json.html }}",
            "options": {"responseHeaders": {"entries": [
                {"name": "Content-Type", "value": "text/html; charset=utf-8"},
                {"name": "Cache-Control", "value": "no-store"},
                {"name": "Content-Security-Policy", "value": "default-src 'none'; style-src 'unsafe-inline'"},
            ]}},
        }),
    ]
    conns = connect(("GET /dashboard", "Load tickets"), ("Load tickets", "Render HTML"), ("Render HTML", "Respond HTML"))
    return workflow("dashboard", "03 · Ticket dashboard", nodes, conns, active=True)


# ── 04 Retention ──────────────────────────────────────────────
RETENTION_QUERY = """
WITH cfg AS (
  SELECT greatest(coalesce((SELECT value::int FROM app_settings WHERE key = 'retention_days'), 90), 7) AS days
)
UPDATE tickets SET
  customer_name = NULL, customer_email = NULL, customer_phone = NULL,
  subject = NULL, body = '[anonymisiert]', summary = NULL, urgency_reason = NULL,
  draft_reply = NULL, missing_info = '[]'::jsonb, triage_raw = NULL, external_id = NULL,
  anonymized_at = now()
WHERE anonymized_at IS NULL
  AND created_at < now() - make_interval(days => (SELECT days FROM cfg))
RETURNING id;
""".strip()


def build_retention():
    nodes = [
        sticky("About", (-40, -200), (
            "## GDPR retention\n"
            "Every night at 03:17, personal data in tickets older than `retention_days` "
            "(table `app_settings`, default 90) is anonymised. Category, urgency, team and token counts "
            "stay for statistics."
        ), width=440, height=160, color=5),
        node("Nightly 03:17", "n8n-nodes-base.scheduleTrigger", V["schedule"], (0, 40), {
            "rule": {"interval": [{"field": "cronExpression", "expression": "17 3 * * *"}]},
        }),
        pg_node("Anonymise old tickets", (220, 40), RETENTION_QUERY, alwaysOutputData=True),
        code_node("Count", (440, 40),
                  "const ids = $input.all().map(i => i.json.id).filter(Boolean);\n"
                  "return [{ json: { anonymised: ids.length, ids } }];\n"),
    ]
    conns = connect(("Nightly 03:17", "Anonymise old tickets"), ("Anonymise old tickets", "Count"))
    return workflow("retention", "04 · GDPR retention (nightly)", nodes, conns, active=True)


# ── 05 E-mail intake (inactive until IMAP is configured) ──────
def build_email():
    nodes = [
        sticky("About", (-40, -240), (
            "## E-mail intake (optional)\n"
            "Reads new e-mails from a service mailbox (IMAP) and posts each one to the "
            "triage webhook, so e-mails and web forms share one pipeline.\n\n"
            "**Setup:** create an IMAP credential, select it in *New service e-mail*, "
            "then activate this workflow."
        ), width=460, height=200, color=3),
        node("New service e-mail", "n8n-nodes-base.emailReadImap", V["imap"], (0, 40), {
            "mailbox": "INBOX",
            "postProcessAction": "read",
            "format": "resolved",
            "options": {"customEmailConfig": '["UNSEEN"]'},
        }),
        code_node("Map to request", (220, 40), code_from("email-to-request.js")),
        node("Send to triage", "n8n-nodes-base.httpRequest", V["http"], (440, 40), {
            "method": "POST",
            "url": "http://localhost:5678/webhook/service-request",
            "authentication": "genericCredentialType",
            "genericAuthType": "httpHeaderAuth",
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": "={{ JSON.stringify($json) }}",
            "options": {"timeout": 120000},
        }, credentials={"httpHeaderAuth": CRED["webhook"]}, retryOnFail=True, maxTries=3, waitBetweenTries=5000),
    ]
    conns = connect(("New service e-mail", "Map to request"), ("Map to request", "Send to triage"))
    return workflow("email", "05 · E-mail intake (IMAP)", nodes, conns, active=False)


BUILDERS = {
    "01-service-request-triage.json": build_triage,
    "02-llm-router.json": build_router,
    "03-ticket-dashboard.json": build_dashboard,
    "04-gdpr-retention.json": build_retention,
    "05-email-intake.json": build_email,
}


def main() -> int:
    check = "--check" in sys.argv
    stale = []
    for filename, builder in BUILDERS.items():
        content = json.dumps(builder(), ensure_ascii=False, indent=2) + "\n"
        path = OUT / filename
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(filename)
        else:
            path.write_text(content, encoding="utf-8")
            print(f"wrote workflows/{filename}")
    if stale:
        print("Stale workflow files (run scripts/build_workflows.py):", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
