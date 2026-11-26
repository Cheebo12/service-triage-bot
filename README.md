# Service Triage Bot

**Self-hosted AI triage for customer service requests at a security-technology company.**

Every incoming request (web form or e-mail) is classified, rated for urgency, routed to the right team and given a reply draft that a human approves. Critical faults ping the team chat immediately.

Built with **n8n**, **Postgres** and **Caddy** in Docker. Runs locally with Docker, is ready to deploy on a small EU server (~€5/month, see the deployment guide), and switches between **Google Gemini, Anthropic and OpenAI** at runtime, without a restart.

![Ticket dashboard with Gemini triage](docs/img/dashboard.png)

---

## Why this project

Service desks in physical security get a mix of messages: a burglar alarm going off in an empty warehouse, a quote request for a new building, a duplicate invoice, spam. Reading and sorting them by hand is slow, and an urgent fault can sit between two billing questions.

This bot does the first pass in a few seconds and leaves every customer-facing decision to a person.

## What it does

```mermaid
flowchart LR
    A[Web form / webhook] --> V[Validate]
    E[E-mail inbox<br/>IMAP] --> A
    V --> T[LLM triage<br/>category · urgency · summary · missing info]
    T --> P[Parse + validate<br/>+ safety-keyword guardrail]
    P --> R[Route via<br/>routing_rules table]
    R --> D[LLM reply draft<br/>human approves]
    D --> S[(Postgres<br/>tickets)]
    S --> X{urgency ≤ 2?}
    X -- yes --> C[Teams / Slack alert]
    S --> DB[Dashboard]
    subgraph Router[LLM Router sub-workflow]
      direction TB
      L1[Gemini] ~~~ L2[Anthropic] ~~~ L3[OpenAI] ~~~ L4[Mock]
    end
    T -.-> Router
    D -.-> Router
```

| Workflow | Purpose |
|---|---|
| `01 · Service request triage` | Webhook → validate → triage → route → draft → save → alert → respond |
| `02 · LLM Router` | One sub-workflow for every model call; the provider is read from the database |
| `03 · Ticket dashboard` | HTML dashboard with "open draft in mail client" |
| `04 · GDPR retention` | Nightly anonymisation of personal data after 90 days |
| `05 · E-mail intake` | IMAP mailbox → same triage pipeline (activate after adding credentials) |

![Main workflow in n8n](docs/img/workflow-triage.png)
![LLM router sub-workflow](docs/img/workflow-router.png)

## Example: a critical request, handled by Gemini

**Customer writes:**
> Heute früh war die Kamera am Hintereingang tot und das Kabel am Gehäuse sieht durchgeschnitten aus. Die Alarmanlage meldet außerdem Sabotage. Wir öffnen um 10 Uhr, bitte schnell Rückmeldung.

**The system returns in ~3 seconds:**
- **Category / urgency:** Störung · **Kritisch** → Technischer Service
- **Reason:** Sabotageverdacht und durchtrenntes Kabel bei gleichzeitiger Sabotagemeldung der Alarmanlage.
- **Missing info:** Objektadresse, ob die Polizei bereits alarmiert wurde
- **Reply draft:** opens with the emergency numbers (110 + company hotline), asks only for the missing details, and makes no promises about times or costs. A person reviews and sends it.

Cost: about 2,300 tokens per request (triage + draft) with `gemini-3.5-flash-lite`.

## Custom Gems in Gemini

Two of the assistants from [`assistants/`](assistants/), set up as Gems for staff to use directly:

| Quote assistant | Meeting notes |
|---|---|
| ![Gem preparing a quote request](docs/img/gem-quote-assistant.jpeg) | ![Gem writing meeting minutes](docs/img/gem-meeting-notes.jpeg) |
| Turns an inquiry or call notes into requirements, prioritised questions for the callback, norm hints to check, and next steps. Never invents prices. | Turns raw notes into minutes with a task table. Marks missing owners as "offen" and conflicting statements as "Klären:". |

## How it maps to the role

| Job requirement | Where it is in this repo |
|---|---|
| Turn business problems into working solutions | Service-desk triage for a security company, end to end, with a [roadmap for leadership](docs/ROADMAP.md) |
| Self-hosted environment, data sovereignty | `docker-compose.yml`: EU server, telemetry off, isolated database network, [deployment guide](docs/DEPLOYMENT.md), GDPR retention workflow |
| Workflows with n8n | 5 workflows, generated from tested source files |
| APIs and webhooks | Authenticated webhook in; Gemini / Anthropic / OpenAI APIs out; chat webhooks for alerts |
| Custom assistants ("Gems") | [`assistants/`](assistants/) with purpose and limits for each, two of them live as Gems (above) |
| Prompt library, "AI buddy" | [`prompt-library/`](prompt-library/) and a [3-minute user guide](docs/USER_GUIDE.md), both in German for non-technical staff |
| Advising leadership | [`docs/ROADMAP.md`](docs/ROADMAP.md): costs, risks, pilot plan with success criteria |

## Quick start (local, no API key needed)

Requirements: Docker with Compose, `make`, `openssl`, Python 3. Run each command separately.

```bash
git clone https://github.com/Cheebo12/service-triage-bot.git
cd service-triage-bot
make secrets               # creates .env with random passwords; starts in free "mock" mode
make dashboard-password    # choose a dashboard password
make up                    # Postgres, n8n, Caddy
make bootstrap             # import credentials + workflows, publish, restart n8n
```

1. Open **https://localhost** (accept the local certificate) and create the n8n owner account.
2. Send a request:

```bash
TOKEN=$(grep ^TRIAGE_WEBHOOK_TOKEN .env | cut -d= -f2)
curl -k https://localhost/webhook/service-request \
  -H "X-Webhook-Token: $TOKEN" -H "Content-Type: application/json" \
  -d '{"name":"Markus Weber","subject":"ALARM Lager","message":"Seit 15 Minuten geht die Sirene, Zentrale zeigt Einbruch Zone 4. Niemand vor Ort."}'
```

3. Open **https://localhost/webhook/dashboard** (user `service` + your dashboard password).

### Use a real model

Put a key in `.env` (e.g. `GOOGLE_API_KEY=...`, free from [Google AI Studio](https://aistudio.google.com)), then:

```bash
docker compose up -d n8n
make bootstrap
make provider P=google                              # or anthropic / openai / mock
make model K=google_model V=gemini-3.5-flash-lite   # any model your key can use
```

Switching provider or model takes effect on the next request, with no restart.

For a real server see **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**.

## Design decisions

**The model is never trusted blindly.** Its JSON is parsed defensively and checked against a schema. Unknown categories or urgencies fall back to "high + needs human review". A keyword guardrail (`Brand`, `Rauch`, `Einbruch`, `Sirene`, …) can raise urgency but never lower it.

**Failure doesn't lose requests.** If the AI API is down, rate-limited or misconfigured, the request is still saved, rated "high" and flagged for a human. The API error is stored on the ticket for debugging. (Tested for real: on Gemini's free tier I hit rate limits and a retired model ID; every request still landed on the dashboard.)

**No automatic replies to customers.** The drafter is told never to promise times, prices or fixes, and drafts only reach customers after a person opens and sends them.

**Prompt injection.** Customer text is wrapped in delimiters the customer cannot close, the system prompt treats it as data, and suspicious messages are flagged. Sample `S21` tests this.

**Secrets stay in n8n's encrypted credential store.** Workflows cannot read environment variables (`N8N_BLOCK_ENV_ACCESS_IN_NODE=true`). Non-secret settings (provider, model IDs, company name, alert URL) live in an `app_settings` table, so they change without touching workflows.

**Least privilege.** n8n's internal data and the ticket data are in separate databases. The app user can insert and update tickets but cannot delete rows or change the schema. Postgres has no internet access and no published port.

**Code nodes are real, tested code.** The logic lives in `workflows/src/*.js` with 18 unit tests. `scripts/build_workflows.py` inlines code and prompts into the n8n JSON, and CI fails if the committed JSON is out of date. Prompts are edited as plain text files, not inside JSON strings.

**Provider-neutral.** One router sub-workflow translates a neutral request into each provider's API format and back, and records tokens and latency. A `mock` provider (keyword rules) makes the pipeline runnable for free and in CI.

## Evaluation

`sample-data/requests.json` has 24 labelled German and English requests, including edge cases: mixed topics, an injection attempt, an English customer, an escalating complaint.

```bash
make eval                                    # all samples, report in docs/eval-results.md
python3 scripts/send_samples.py --delay 20   # free API tiers: stay under rate limits
```

The script exits non-zero if category accuracy is below 80 % or any critical request is rated below "high", so it can gate prompt or model changes.

The [mock results](docs/eval-results-mock.md) are 100 % because the mock rules were written against these samples; they only prove the pipeline works. Real-model results are in [docs/eval-results.md](docs/eval-results.md).

## Project structure

```
├── docker-compose.yml        n8n, Postgres 17, Caddy (HTTPS)
├── Caddyfile                 TLS, security headers, dashboard basic auth
├── Makefile                  make help
├── .env.example
├── assistants/               system prompts ("Gems") + README with purpose and limits
├── db/                       init script + schema (tickets, settings, routing rules)
├── docs/
│   ├── USER_GUIDE.md         for service staff (German)
│   ├── ROADMAP.md            for management (German): costs, risks, pilot plan
│   ├── DEPLOYMENT.md         EU server setup, backups, updates, security checklist
│   └── img/
├── prompt-library/           prompt templates for staff (German)
├── sample-data/              24 labelled test requests
├── scripts/
│   ├── build_workflows.py    builds workflows/*.json from src + prompts
│   ├── bootstrap.sh          creates credentials, imports and publishes workflows
│   └── send_samples.py       evaluation runner
├── tests/                    unit tests for the Code-node logic (node --test)
└── workflows/
    ├── src/                  Code-node logic (testable JavaScript)
    └── 0*.json               importable n8n workflows (generated)
```

## Limitations and next steps

- Tested end to end with **mock** and **Google Gemini**. The Anthropic and OpenAI integrations follow each provider's documented API format and are unit-tested, but haven't been run with a real key yet.
- Free API tiers are for testing only: rate limits apply, and providers may use the data. Production needs a paid tier with a data processing agreement (AVV/DPA).
- Chat alerts use the Slack/Mattermost message format. Microsoft Teams or Discord need a small change in the *Send chat alert* node.
- Tickets live in their own table. In a company setting the next step is creating them in the existing ticket system or ERP via API (see roadmap, phase 2).
- The dashboard is read-only; status changes happen in the database or a follow-up workflow.
- Model IDs change often. Check them against your provider's model list (the deployment guide shows how).

## Tested with

n8n 2.49.6 in Docker, Postgres 17, Node 24, Python 3.12, Google Gemini (`gemini-3.5-flash-lite`), on Ubuntu (WSL).

## License

MIT
