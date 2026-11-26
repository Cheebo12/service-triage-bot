# Deploying on an EU server

Tested target: a small Ubuntu 24.04 VM in a German data centre (e.g. Hetzner CX22 in Falkenstein or Nuremberg, ~€5/month). Any provider with Docker works the same way.

## 1. Server basics (once)

```bash
# as root on the new server
adduser deploy && usermod -aG sudo deploy
rsync --archive --chown=deploy:deploy ~/.ssh /home/deploy

# SSH: keys only, no root login
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/; s/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
systemctl restart ssh

# Firewall: only SSH and HTTPS
ufw allow OpenSSH && ufw allow 80,443/tcp && ufw enable

# Automatic security updates
apt update && apt install -y unattended-upgrades && dpkg-reconfigure -plow unattended-upgrades

# Docker
curl -fsSL https://get.docker.com | sh && usermod -aG docker deploy
```

Note: Docker publishes ports past `ufw`. Only Caddy publishes ports (80/443) in `docker-compose.yml`; Postgres and n8n are reachable only inside Docker networks.

## 2. DNS

Point an A record (e.g. `triage.example.de`) at the server's IP. Caddy fetches the TLS certificate automatically on first start.

## 3. Install

```bash
# as deploy
git clone https://github.com/Cheebo12/service-triage-bot.git && cd service-triage-bot
make secrets                # creates .env with random passwords
nano .env                   # DOMAIN, ACME_EMAIL, API keys, COMPANY_NAME, ALERT_WEBHOOK_URL
make dashboard-password     # login for the dashboard
make up                     # start Postgres, n8n, Caddy
make bootstrap              # credentials + workflows, then restart n8n
```

Open `https://<DOMAIN>` and create the n8n owner account **immediately** (the first visitor becomes the owner).

## 4. Verify

```bash
make eval                   # runs the 24 labelled samples, writes docs/eval-results.md
make tickets                # newest tickets in the terminal
```

Then open `https://<DOMAIN>/webhook/dashboard`.

## 5. Backups

`make backup` dumps both databases to `./backups` and keeps 14 days. Run it nightly:

```bash
crontab -e
# 30 2 * * * cd /home/deploy/service-triage-bot && make backup >> backups/backup.log 2>&1
```

Copy `backups/` off the server (e.g. Hetzner Storage Box via `rsync` or `restic`).
**Store `N8N_ENCRYPTION_KEY` separately** (password manager). Without it, restored n8n credentials cannot be decrypted.

Restore test, at least once:

```bash
docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$APP_DB_NAME" --clean' < backups/triage-<date>.dump
```

## 6. Updates

```bash
git pull
# bump N8N_VERSION in .env (or docker-compose.yml) after reading the n8n release notes
docker compose pull && docker compose up -d
make bootstrap              # only if workflows changed
make eval                   # check nothing regressed
```

## 7. Changing things later

| What | How | Restart? |
|---|---|---|
| LLM provider | `make provider P=anthropic` | no |
| Model ID | `make model K=anthropic_model V=<id>` | no |
| Team for a category | `UPDATE routing_rules …` (via `docker compose exec postgres psql`) | no |
| Alert channel | `make model K=alert_webhook_url V=https://…` | no |
| API key | edit `.env`, `docker compose up -d n8n`, `make bootstrap` | yes (bootstrap does it) |
| Prompt | edit `assistants/*.txt`, `make build`, `make bootstrap`, `make eval` | yes (bootstrap does it) |

## Security checklist

- [ ] n8n owner account created with a strong password and 2FA enabled (n8n → Settings → Personal)
- [ ] `.env` is `chmod 600` and not in git
- [ ] `TRIAGE_WEBHOOK_TOKEN` shared only with the systems that send requests
- [ ] Dashboard password set (`make dashboard-password`)
- [ ] Data processing agreement (AVV/DPA) signed with the LLM provider
- [ ] Backups copied off the server and restore tested
- [ ] Error workflow configured in n8n (Settings → Error workflow) to notify you of failures
