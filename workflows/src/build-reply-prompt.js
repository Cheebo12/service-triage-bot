// Builds the input for the LLM Router sub-workflow (reply-draft step).
// __REPLY_SYSTEM_PROMPT__ is replaced at build time with
// assistants/reply-drafter.system.de.txt.

const REPLY_SYSTEM_PROMPT = __REPLY_SYSTEM_PROMPT__;

const CATEGORY_DE = {
  fault: 'Störung', quote_request: 'Angebotsanfrage', appointment: 'Termin',
  billing: 'Rechnung / Vertrag', complaint: 'Beschwerde',
  general_inquiry: 'Allgemeine Anfrage', spam: 'Spam',
};

function escapeTags(text) {
  return String(text ?? '').replace(/<\/?\s*anfrage\s*>/gi, '[tag entfernt]');
}

function fillPlaceholders(template, settings) {
  return template
    .replaceAll('{{COMPANY_NAME}}', settings.company_name || 'unserem Unternehmen')
    .replaceAll('{{EMERGENCY_HOTLINE}}', settings.emergency_hotline || '(Notdienstnummer siehe Website)');
}

function buildReplyPrompt(request, triage, settings) {
  const analysis = [
    `Kategorie: ${CATEGORY_DE[triage.category] ?? triage.category}`,
    `Dringlichkeit: ${triage.urgency} (1 = kritisch, 4 = niedrig)`,
    `Zusammenfassung: ${triage.summary ?? '-'}`,
    `Fehlende Angaben: ${triage.missing_info.length ? triage.missing_info.join('; ') : 'keine'}`,
    `Sprache der Anfrage: ${triage.language ?? 'de'}`,
    `Name des Absenders: ${request.customer_name ?? 'unbekannt'}`,
  ].join('\n');

  const original = [request.subject ? `Betreff: ${request.subject}` : null, request.body]
    .filter(Boolean).join('\n');

  return {
    purpose: 'reply',
    json: false,
    max_tokens: 600,
    temperature: 0.3,
    system: fillPlaceholders(REPLY_SYSTEM_PROMPT, settings),
    user: `VORANALYSE\n${analysis}\n\n<anfrage>\n${escapeTags(original)}\n</anfrage>`,
    // used by the mock provider only
    mock_context: {
      category: triage.category, urgency: triage.urgency, missing_info: triage.missing_info,
      name: request.customer_name, subject: request.subject, language: triage.language,
      company_name: settings.company_name, emergency_hotline: settings.emergency_hotline,
    },
  };
}

// ---- n8n ----
const { request, triage } = $('Parse triage').first().json;
const settings = $('Load context').first().json.settings ?? {};
return [{ json: buildReplyPrompt(request, triage, settings) }];
