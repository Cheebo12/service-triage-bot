# Service Triage Bot – common tasks. Run `make help`.
SHELL := /bin/bash
COMPOSE := docker compose
PSQL := $(COMPOSE) exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$$POSTGRES_USER" -d "$$APP_DB_NAME"'

.DEFAULT_GOAL := help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

secrets: ## Create .env from .env.example with random passwords and keys
	@test -f .env && { echo ".env already exists – not overwriting."; exit 1; } || true
	@cp .env.example .env
	@for k in POSTGRES_PASSWORD N8N_DB_PASSWORD APP_DB_PASSWORD N8N_ENCRYPTION_KEY N8N_RUNNERS_AUTH_TOKEN TRIAGE_WEBHOOK_TOKEN; do \
		v=$$(openssl rand -hex 24); sed -i.bak "s|^$$k=.*|$$k=$$v|" .env; done; rm -f .env.bak
	@echo "Created .env. Next: make dashboard-password, then make up."

dashboard-password: ## Set the dashboard login password (writes a bcrypt hash to .env)
	@read -rsp "Dashboard password: " pw; echo; \
	hash=$$(docker run --rm caddy:2-alpine caddy hash-password --plaintext "$$pw"); \
	esc=$$(printf '%s' "$$hash" | sed 's/\$$/$$$$/g'); \
	sed -i.bak "s|^DASHBOARD_PASSWORD_HASH=.*|DASHBOARD_PASSWORD_HASH=$$esc|" .env && rm -f .env.bak; \
	echo "Saved. Restart Caddy to apply: docker compose restart caddy"

up: ## Start everything
	$(COMPOSE) up -d
	@echo "Waiting for n8n…"; until $(COMPOSE) exec -T n8n wget -qO- http://localhost:5678/healthz >/dev/null 2>&1; do sleep 2; done; echo "n8n is up."

bootstrap: ## Import credentials + workflows, publish them, restart n8n
	$(COMPOSE) exec -T n8n sh /bootstrap.sh
	$(COMPOSE) restart n8n

down: ## Stop everything (data is kept)
	$(COMPOSE) down

logs: ## Follow n8n logs
	$(COMPOSE) logs -f n8n

build: ## Rebuild workflow JSON from workflows/src and assistants/
	python3 scripts/build_workflows.py

test: ## Run unit tests and check the workflow JSON is up to date
	node --test tests/*.test.mjs
	python3 scripts/build_workflows.py --check

eval: ## Send the 24 labelled samples and score the results
	python3 scripts/send_samples.py --report docs/eval-results.md

provider: ## Switch LLM provider at runtime: make provider P=anthropic|openai|google|mock
	@case "$(P)" in anthropic|openai|google|mock) ;; *) echo "Usage: make provider P=anthropic|openai|google|mock"; exit 1;; esac
	@echo "UPDATE app_settings SET value='$(P)', updated_at=now() WHERE key='llm_provider';" | $(PSQL)
	@echo "Provider is now $(P)."

model: ## Change a setting: make model K=anthropic_model V=claude-haiku-5-5
	@test -n "$(K)" -a -n "$(V)" || { echo "Usage: make model K=<key> V=<value>"; exit 1; }
	@case "$(K)$(V)" in *"'"*) echo "Quotes are not allowed."; exit 1;; esac
	@echo "UPDATE app_settings SET value='$(V)', updated_at=now() WHERE key='$(K)';" | $(PSQL)

settings: ## Show runtime settings
	@echo "SELECT key, value FROM app_settings ORDER BY key;" | $(PSQL)

tickets: ## Show the 20 newest tickets
	@echo "SELECT id, created_at::timestamp(0), urgency AS u, category, routed_to, needs_human_review AS review, left(summary, 60) AS summary FROM tickets ORDER BY id DESC LIMIT 20;" | $(PSQL)

backup: ## Dump both databases to ./backups (keep N8N_ENCRYPTION_KEY with them!)
	@mkdir -p backups
	$(COMPOSE) exec -T postgres sh -c 'pg_dump -U "$$POSTGRES_USER" -Fc "$$N8N_DB_NAME"' > backups/n8n-$$(date +%F-%H%M).dump
	$(COMPOSE) exec -T postgres sh -c 'pg_dump -U "$$POSTGRES_USER" -Fc "$$APP_DB_NAME"' > backups/triage-$$(date +%F-%H%M).dump
	@find backups -name '*.dump' -mtime +14 -delete
	@ls -lh backups | tail -4

.PHONY: help secrets dashboard-password up bootstrap down logs build test eval provider model settings tickets backup
