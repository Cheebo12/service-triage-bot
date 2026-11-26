// Combines request, triage, routing and draft into one ticket row.
// Runs after either branch of "Is spam?", so the draft may be absent.

function assembleTicket({ request, triage, llm, context, draft, startedAt, now }) {
  const team = context.team ?? 'Kundenservice';
  const tokensIn = (llm.tokens_in ?? 0) + (draft?.tokens_in ?? 0);
  const tokensOut = (llm.tokens_out ?? 0) + (draft?.tokens_out ?? 0);
  const alertUrl = (context.settings?.alert_webhook_url ?? '').trim();

  return {
    source: request.source,
    external_id: request.external_id,
    customer_name: request.customer_name,
    customer_email: request.customer_email,
    customer_phone: request.customer_phone,
    subject: request.subject,
    body: request.body,
    category: triage.category,
    urgency: triage.urgency,
    urgency_reason: triage.urgency_reason,
    summary: triage.summary,
    missing_info: triage.missing_info,
    language: triage.language,
    confidence: triage.confidence,
    needs_human_review: triage.needs_human_review,
    routed_to: team,
    draft_reply: draft?.text?.trim() || null,
    status: triage.category === 'spam' ? 'spam' : 'new',
    llm_provider: llm.provider,
    llm_model: llm.model,
    tokens_in: tokensIn,
    tokens_out: tokensOut,
    processing_ms: Math.max(0, now - startedAt),
    triage_raw: { llm_text: llm.raw_text, llm_error: llm.error ?? null, issues: triage.issues, guardrail: triage.guardrail },
    // not stored; drives the alert branch
    _alert: triage.urgency <= 2 && triage.category !== 'spam' && alertUrl !== '',
    _alert_url: alertUrl,
    _team_email: context.team_email ?? null,
  };
}

// ---- n8n ----
const parsed = $('Parse triage').first().json;
const context = $('Load context').first().json;
const fromDraft = $input.first().json;
const draft = typeof fromDraft.text === 'string' ? fromDraft : null;
const startedAt = Date.parse($('Validate input').first().json.request.received_at);
return [{ json: assembleTicket({ ...parsed, context, draft, startedAt, now: Date.now() }) }];
