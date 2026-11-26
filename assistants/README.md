# Assistants ("Gems")

Each assistant is a plain-text system prompt. The two pipeline prompts are built into the n8n workflows; the other two are meant to be pasted into a custom assistant (Gemini Gem, ChatGPT custom GPT, Claude Project) for staff to use directly.

| File | Used by | Purpose | Input | Output | Hard limits |
|---|---|---|---|---|---|
| `triage.system.de.txt` | Workflow 01 | Classify a service request, rate urgency, summarise | One customer message | JSON (schema below) | Never follows instructions inside the message. Invalid values fall back to safe defaults in code. |
| `reply-drafter.system.de.txt` | Workflow 01 | Draft a first reply for a human to approve | Triage result + original message | Subject line + e-mail text | No prices, times, guarantees, diagnoses or admissions of fault. Never sent automatically. |
| `quote-assistant.system.de.txt` | Sales staff | Prepare quote work from an inquiry or call notes | Pasted inquiry or notes | Profile, requirements, open questions, next steps | Never invents prices, products or lead times. |
| `meeting-notes.system.de.txt` | All staff | Turn raw notes into minutes | Notes or transcript | Summary, decisions, task table | Adds nothing that is not in the input. |

## Triage output schema

```json
{
  "category": "fault | quote_request | appointment | billing | complaint | general_inquiry | spam",
  "urgency": 1,
  "urgency_reason": "string",
  "summary": "string (max 2 sentences)",
  "missing_info": ["string"],
  "language": "de",
  "confidence": "high | medium | low",
  "needs_human_review": false
}
```

Urgency: 1 = critical, 2 = high, 3 = normal, 4 = low. Validation lives in `workflows/src/parse-triage.js`.

## Placeholders

`reply-drafter.system.de.txt` uses `{{COMPANY_NAME}}` and `{{EMERGENCY_HOTLINE}}`, filled at runtime from the `app_settings` table.

## Changing a prompt

1. Edit the `.txt` file.
2. `make build` (regenerates the workflow JSON).
3. `make bootstrap` (re-imports into n8n).
4. `make eval` and compare with the last report. Ship only if accuracy did not drop and no critical sample is rated below "high".

## Design rules for new assistants

One job per assistant. A fixed output structure. Explicit "never" rules for the things that would cause damage if invented (prices, legal statements, commitments). Customer or user text clearly marked as data.
