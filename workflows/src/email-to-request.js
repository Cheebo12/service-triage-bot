// Maps an e-mail from the IMAP trigger to the webhook's request format.

function parseFrom(from) {
  // "Max Muster <max@example.com>" → { name, email }
  const s = String(from ?? '');
  const m = s.match(/^\s*"?([^"<]*?)"?\s*<([^>]+)>\s*$/);
  if (m) return { name: m[1].trim() || null, email: m[2].trim() };
  return { name: null, email: s.trim() || null };
}

function stripQuotedReply(text) {
  // Cut at the usual "On ... wrote:" / "Am ... schrieb" markers and quoted lines
  const lines = String(text ?? '').split(/\r?\n/);
  const out = [];
  for (const line of lines) {
    if (/^(Am .* schrieb .*:|On .* wrote:|-----\s*Original|Von:\s|From:\s)/.test(line.trim())) break;
    if (/^>/.test(line)) continue;
    out.push(line);
  }
  return out.join('\n').trim();
}

function emailToRequest(mail) {
  const from = parseFrom(mail.from);
  return {
    source: 'email',
    external_id: mail.messageId ?? mail['message-id'] ?? null,
    name: from.name,
    email: from.email,
    subject: mail.subject ?? null,
    message: stripQuotedReply(mail.textPlain ?? mail.text ?? mail.textHtml?.replace(/<[^>]+>/g, ' ') ?? ''),
  };
}

// ---- n8n ----
return $input.all().map((item) => ({ json: emailToRequest(item.json) }));
