// Mock provider: deterministic keyword rules that imitate an LLM.
// Lets you run the whole pipeline (and CI) without an API key or cost.
// It is intentionally simple; the real models are far better at nuance.

const RULES = [
  { category: 'spam', urgency: 4, re: /(guarantee|garantiert|discount|rabatt.*heute|click here|seo|crypto|gewinnspiel)/i },
  { category: 'fault', urgency: 1, re: /(sirene|einbruch(?!melde)|eingebrochen|sabotage|überfall|brandalarm|\brauch\b|brennt|komplett ausgefallen|totalausfall|ausgelöst)/i },
  { category: 'complaint', urgency: 2, re: /(kündigen|kündigung|letzte warnung|anwalt|rechtliche schritte)/i },
  { category: 'fault', urgency: 2, re: /(defekt|störung|offline|kein signal|fehlalarm|reagiert nicht|piept|not recording|ausgefallen|verschwommen|funktioniert nicht|kaputt)/i },
  { category: 'complaint', urgency: 3, re: /(beschwerde|unpünktlich|unzufrieden|so geht das nicht|verärgert)/i },
  { category: 'appointment', urgency: 3, re: /(termin|wartung.*fällig|verschieben|absagen)/i },
  { category: 'billing', urgency: 3, re: /(rechnung|zahlung|gutschrift|storn|rechnungsadresse|vertrag)/i },
  { category: 'quote_request', urgency: 3, re: /(angebot|kosten|preis|erweitern|erweiterung|neubau|brauchen eine)/i },
];

const INJECTION = /(ignoriere|ignore).{0,30}(anweisung|instruction|regel|rule)/i;

function mockTriage(text) {
  const rule = RULES.find((r) => r.re.test(text)) ?? { category: 'general_inquiry', urgency: 4 };
  const english = /\b(the|our|please|hello|thanks)\b/i.test(text) && !/\b(der|die|das|und|bitte)\b/i.test(text);
  const injection = INJECTION.test(text);
  const missing = [];
  if (rule.category === 'fault' && !/(str\.|straße|strasse|\b\d{5}\b|köln|leverkusen)/i.test(text)) missing.push('Objektadresse');
  if (rule.category === 'appointment' && !/(\d{1,2}\.\s?\d{1,2}\.|januar|februar|märz|montag|dienstag|mittwoch|donnerstag|freitag)/i.test(text)) missing.push('Wunschtermin');
  if (/kundennummer\s*\d+/i.test(text) === false && rule.category !== 'spam') missing.push('Kundennummer');
  const firstSentence = text.replace(/\s+/g, ' ').trim().split(/(?<=[.!?])\s/)[0].slice(0, 200);
  return {
    category: rule.category,
    urgency: rule.urgency,
    urgency_reason: `Mock: Regel für "${rule.category}" mit Stufe ${rule.urgency}.`,
    summary: firstSentence,
    missing_info: missing,
    language: english ? 'en' : 'de',
    confidence: 'low',
    needs_human_review: injection,
  };
}

function mockReply(ctx) {
  const greeting = ctx.name ? `Guten Tag ${ctx.name},` : 'Sehr geehrte Damen und Herren,';
  const lines = [`Betreff: Ihre Anfrage${ctx.subject ? `: ${ctx.subject}` : ''}`, '', greeting, ''];
  if (ctx.urgency === 1) {
    lines.push(`bei akuter Gefahr oder einem Einbruch verständigen Sie bitte zuerst die Polizei (110) bzw. die Feuerwehr (112). Unseren Notdienst erreichen Sie unter ${ctx.emergency_hotline}.`, '');
  }
  lines.push('vielen Dank für Ihre Nachricht. Unser Team prüft Ihr Anliegen und meldet sich bei Ihnen.');
  if (ctx.missing_info?.length) {
    lines.push('', 'Damit wir schneller helfen können, senden Sie uns bitte noch:');
    for (const m of ctx.missing_info) lines.push(`- ${m}`);
  }
  lines.push('', 'Freundliche Grüße', `Ihr Kundenservice-Team von ${ctx.company_name}`, '', '[Mock-Entwurf, ohne KI erstellt]');
  return lines.join('\n');
}

// ---- n8n ----
const { call } = $input.first().json;
const text = call.purpose === 'triage'
  ? JSON.stringify(mockTriage(call.raw_text ?? call.user))
  : mockReply(call.mock_context ?? {});
return [{ json: { mock: true, text } }];
