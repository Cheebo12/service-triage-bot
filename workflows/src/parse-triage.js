// Turns the raw LLM answer into a validated triage object.
// Never trusts the model: unknown values fall back to safe defaults, and a
// keyword guardrail can raise urgency (never lower it).

const CATEGORIES = ['fault', 'quote_request', 'appointment', 'billing', 'complaint', 'general_inquiry', 'spam'];
const CONFIDENCE = ['high', 'medium', 'low'];

// Words that should never end up below "high" urgency, whatever the model says.
// Deliberately narrow: "Brandmeldeanlage" or "Einbruchmeldeanlage" alone must not trigger it.
const SAFETY_KEYWORDS = /(brandalarm|brandgeruch|\bbrennt\b|\bfeuer\b|\brauch\b|rauchentwicklung|sirene|einbruch(?!melde|schutz)|eingebrochen|sabotage|überfall|ueberfall|\bfire\b|\bsmoke\b|burglary|break-in)/i;

function extractJson(text) {
  if (!text) return null;
  let s = String(text).trim();
  // Strip ```json fences if the model added them anyway
  s = s.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '');
  try {
    return JSON.parse(s);
  } catch (_) {
    // Fall back to the first balanced {...} block
    const start = s.indexOf('{');
    if (start === -1) return null;
    let depth = 0, inString = false, escaped = false;
    for (let i = start; i < s.length; i++) {
      const c = s[i];
      if (inString) {
        if (escaped) escaped = false;
        else if (c === '\\') escaped = true;
        else if (c === '"') inString = false;
        continue;
      }
      if (c === '"') inString = true;
      else if (c === '{') depth++;
      else if (c === '}' && --depth === 0) {
        try { return JSON.parse(s.slice(start, i + 1)); } catch (_) { return null; }
      }
    }
    return null;
  }
}

function asText(v, max) {
  if (v === undefined || v === null) return null;
  const s = String(v).trim();
  return s ? s.slice(0, max) : null;
}

function validateTriage(raw, requestText) {
  const issues = [];
  const t = raw && typeof raw === 'object' ? raw : null;
  if (!t) issues.push('LLM answer was not valid JSON');

  let category = t && CATEGORIES.includes(t.category) ? t.category : null;
  if (t && !category) issues.push(`unknown category "${t.category}"`);

  let urgency = t ? Number.parseInt(t.urgency, 10) : NaN;
  if (!(urgency >= 1 && urgency <= 4)) {
    if (t) issues.push(`invalid urgency "${t.urgency}"`);
    urgency = null;
  }

  const missing = Array.isArray(t?.missing_info)
    ? t.missing_info.map((x) => asText(x, 120)).filter(Boolean).slice(0, 8)
    : [];

  const result = {
    category: category ?? 'general_inquiry',
    urgency: urgency ?? 2,                 // unknown → treat as high until a human looks
    urgency_reason: asText(t?.urgency_reason, 300),
    summary: asText(t?.summary, 600),
    missing_info: missing,
    language: /^[a-z]{2}$/.test(t?.language ?? '') ? t.language : null,
    confidence: CONFIDENCE.includes(t?.confidence) ? t.confidence : 'low',
    needs_human_review: t?.needs_human_review === true || issues.length > 0,
    guardrail: null,
    issues,
  };

  if (SAFETY_KEYWORDS.test(requestText ?? '') && result.urgency > 2 && result.category !== 'spam') {
    result.guardrail = `Safety keyword found; urgency raised from ${result.urgency} to 2.`;
    result.urgency = 2;
    result.needs_human_review = true;
  }
  return result;
}

// ---- n8n ----
const llm = $input.first().json;
const request = $('Validate input').first().json.request;
const triage = validateTriage(extractJson(llm.text), `${request.subject ?? ''}\n${request.body}`);
return [{
  json: {
    request,
    triage,
    llm: {
      provider: llm.provider, model: llm.model,
      tokens_in: llm.tokens_in ?? 0, tokens_out: llm.tokens_out ?? 0,
      raw_text: llm.text,
      error: llm.error ?? null,
    },
  },
}];
