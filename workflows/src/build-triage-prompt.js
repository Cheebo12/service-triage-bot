// Builds the input for the LLM Router sub-workflow (triage step).
// __TRIAGE_SYSTEM_PROMPT__ is replaced at build time with the contents of
// assistants/triage.system.de.txt (see scripts/build_workflows.py).

const TRIAGE_SYSTEM_PROMPT = __TRIAGE_SYSTEM_PROMPT__;

// Neutralise any tag the customer types that could close our delimiter.
function escapeTags(text) {
  return String(text ?? '').replace(/<\/?\s*anfrage\s*>/gi, '[tag entfernt]');
}

function buildTriagePrompt(request) {
  const parts = [];
  if (request.subject) parts.push(`Betreff: ${request.subject}`);
  if (request.customer_name) parts.push(`Absender: ${request.customer_name}`);
  parts.push('', request.body);
  return {
    purpose: 'triage',
    json: true,
    max_tokens: 700,
    temperature: 0,
    system: TRIAGE_SYSTEM_PROMPT,
    user: `<anfrage>\n${escapeTags(parts.join('\n'))}\n</anfrage>`,
    // passed through for the mock provider only
    raw_text: `${request.subject ?? ''}\n${request.body}`,
  };
}

// ---- n8n ----
return [{ json: buildTriagePrompt($input.first().json.request) }];
