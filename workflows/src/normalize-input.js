// Validates and cleans an incoming service request.
// Accepts the webhook body (JSON or form fields) in German or English field names.

const MAX_MESSAGE = 10000;
const MIN_MESSAGE = 10;

function clean(value, max) {
  if (value === undefined || value === null) return null;
  const s = String(value)
    .replace(/\u0000/g, '')
    .replace(/[\u0001-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, ' ')
    .trim();
  if (!s) return null;
  return max ? s.slice(0, max) : s;
}

function pick(body, keys) {
  for (const k of keys) {
    if (body[k] !== undefined && body[k] !== null && String(body[k]).trim() !== '') return body[k];
  }
  return null;
}

function normalizeRequest(body) {
  body = body && typeof body === 'object' ? body : {};
  const message = clean(pick(body, ['message', 'nachricht', 'body', 'text', 'anfrage']), MAX_MESSAGE);
  const email = clean(pick(body, ['email', 'e-mail', 'mail']), 254);
  const errors = [];

  if (!message || message.length < MIN_MESSAGE) {
    errors.push(`"message" is required (at least ${MIN_MESSAGE} characters).`);
  }
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errors.push('"email" is not a valid e-mail address.');
  }

  const source = clean(pick(body, ['source', 'quelle']), 20) || 'webhook';

  return {
    valid: errors.length === 0,
    errors,
    request: {
      source: ['webhook', 'email', 'form'].includes(source) ? source : 'webhook',
      external_id: clean(pick(body, ['external_id', 'message_id']), 500),
      customer_name: clean(pick(body, ['name', 'customer_name', 'kunde']), 200),
      customer_email: email,
      customer_phone: clean(pick(body, ['phone', 'telefon']), 50),
      subject: clean(pick(body, ['subject', 'betreff']), 300),
      body: message,
      received_at: new Date().toISOString(),
    },
  };
}

// ---- n8n ----
const body = $input.first().json.body ?? $input.first().json;
return [{ json: normalizeRequest(body) }];
