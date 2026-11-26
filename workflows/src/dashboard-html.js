// Renders the ticket dashboard as a single self-contained HTML page.

const CATEGORY_DE = {
  fault: 'Störung', quote_request: 'Angebot', appointment: 'Termin', billing: 'Rechnung',
  complaint: 'Beschwerde', general_inquiry: 'Anfrage', spam: 'Spam',
};
const URGENCY = { 1: ['Kritisch', 'u1'], 2: ['Hoch', 'u2'], 3: ['Normal', 'u3'], 4: ['Niedrig', 'u4'] };

function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function fmtDate(iso) {
  try {
    return new Date(iso).toLocaleString('de-DE', { timeZone: 'Europe/Berlin', dateStyle: 'short', timeStyle: 'short' });
  } catch (_) { return iso; }
}

function mailtoLink(t) {
  if (!t.customer_email || !t.draft_reply) return '';
  const lines = t.draft_reply.split('\n');
  let subject = `Ihre Anfrage #${t.id}`;
  if (/^Betreff:/i.test(lines[0])) { subject = lines.shift().replace(/^Betreff:\s*/i, ''); while (lines[0] === '') lines.shift(); }
  return `mailto:${encodeURIComponent(t.customer_email)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(lines.join('\n'))}`;
}

function renderTicket(t) {
  const [uLabel, uClass] = URGENCY[t.urgency] ?? ['?', 'u3'];
  const missing = (t.missing_info ?? []).map((m) => `<li>${esc(m)}</li>`).join('');
  const mail = mailtoLink(t);
  return `
  <details class="ticket ${uClass}${t.needs_human_review ? ' review' : ''}">
    <summary>
      <span class="badge ${uClass}">${uLabel}</span>
      <span class="cat">${esc(CATEGORY_DE[t.category] ?? t.category)}</span>
      <span class="subj">${esc(t.subject ?? t.summary ?? '(ohne Betreff)')}</span>
      ${t.needs_human_review ? '<span class="flag" title="Bitte manuell prüfen">Prüfen</span>' : ''}
      <span class="meta">#${t.id} · ${esc(t.routed_to)} · ${esc(fmtDate(t.created_at))}</span>
    </summary>
    <div class="body">
      <p class="summary">${esc(t.summary ?? '')}</p>
      ${t.urgency_reason ? `<p class="reason"><b>Begründung:</b> ${esc(t.urgency_reason)}</p>` : ''}
      ${missing ? `<p><b>Fehlende Angaben:</b></p><ul>${missing}</ul>` : ''}
      <p class="who"><b>Absender:</b> ${esc(t.customer_name ?? '–')} ${t.customer_email ? `&lt;${esc(t.customer_email)}&gt;` : ''} ${t.customer_phone ? '· ' + esc(t.customer_phone) : ''}</p>
      <div class="cols">
        <div><h4>Originalnachricht</h4><pre>${esc(t.body)}</pre></div>
        <div><h4>Antwortentwurf</h4><pre>${esc(t.draft_reply ?? '– kein Entwurf –')}</pre>
          ${mail ? `<a class="btn" href="${esc(mail)}">Entwurf im Mailprogramm öffnen</a>` : ''}</div>
      </div>
      <p class="tech">Modell: ${esc(t.llm_provider)} / ${esc(t.llm_model)} · ${t.tokens_in ?? 0}+${t.tokens_out ?? 0} Tokens · ${t.processing_ms ?? 0} ms</p>
    </div>
  </details>`;
}

function renderDashboard(data) {
  const tickets = data.tickets ?? [];
  const s = data.stats ?? {};
  const open = tickets.filter((t) => t.status === 'new' || t.status === 'in_progress');
  return `<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Service-Triage</title>
<meta http-equiv="refresh" content="60">
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1d2430;--mute:#667085;--line:#e4e7ec;--u1:#c0262d;--u2:#d9730d;--u3:#2f6fbf;--u4:#8a94a6}
@media (prefers-color-scheme:dark){:root{--bg:#12151b;--card:#1b2029;--ink:#e6e9ef;--mute:#98a2b3;--line:#2b3340}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{padding:20px 24px;border-bottom:1px solid var(--line);display:flex;flex-wrap:wrap;gap:16px;align-items:baseline;justify-content:space-between}
h1{font-size:20px;margin:0}.prov{color:var(--mute);font-size:13px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;padding:16px 24px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}.stat b{display:block;font-size:24px}.stat span{color:var(--mute);font-size:13px}
main{padding:0 24px 40px;max-width:1200px}
.ticket{background:var(--card);border:1px solid var(--line);border-left:5px solid var(--u3);border-radius:10px;margin:10px 0}
.ticket.u1{border-left-color:var(--u1)}.ticket.u2{border-left-color:var(--u2)}.ticket.u4{border-left-color:var(--u4)}
summary{cursor:pointer;padding:12px 14px;display:flex;flex-wrap:wrap;gap:10px;align-items:center;list-style:none}
summary::-webkit-details-marker{display:none}
.badge{color:#fff;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:600;background:var(--u3)}
.badge.u1{background:var(--u1)}.badge.u2{background:var(--u2)}.badge.u4{background:var(--u4)}
.cat{font-weight:600}.subj{flex:1;min-width:200px}.meta{color:var(--mute);font-size:13px}
.flag{background:#fef0c7;color:#93370d;border-radius:6px;padding:1px 8px;font-size:12px;font-weight:600}
.body{padding:0 14px 14px;border-top:1px solid var(--line)}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:800px){.cols{grid-template-columns:1fr}}
pre{white-space:pre-wrap;font:13px/1.5 ui-monospace,Menlo,Consolas,monospace;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px;margin:0}
h4{margin:12px 0 6px;font-size:13px;color:var(--mute);text-transform:uppercase;letter-spacing:.04em}
.btn{display:inline-block;margin-top:8px;padding:6px 12px;border-radius:8px;background:var(--u3);color:#fff;text-decoration:none;font-size:13px}
.tech{color:var(--mute);font-size:12px}h2{font-size:16px;margin:24px 0 4px}.empty{color:var(--mute)}
</style></head><body>
<header><h1>Service-Triage</h1><span class="prov">KI-Anbieter: <b>${esc(data.provider ?? '?')}</b> · aktualisiert ${esc(fmtDate(new Date().toISOString()))}</span></header>
<section class="stats">
  <div class="stat"><b>${s.total ?? 0}</b><span>Anfragen (7 Tage)</span></div>
  <div class="stat"><b style="color:var(--u1)">${s.critical ?? 0}</b><span>Kritisch</span></div>
  <div class="stat"><b>${s.open ?? 0}</b><span>Offen</span></div>
  <div class="stat"><b>${s.needs_review ?? 0}</b><span>Manuell prüfen</span></div>
  <div class="stat"><b>${s.avg_processing_ms != null ? (s.avg_processing_ms / 1000).toFixed(1) + ' s' : '–'}</b><span>Ø Bearbeitung</span></div>
</section>
<main>
  <h2>Offen (${open.length})</h2>
  ${open.length ? open.map(renderTicket).join('') : '<p class="empty">Keine offenen Anfragen.</p>'}
  <h2>Zuletzt erledigt / Spam</h2>
  ${tickets.filter((t) => !open.includes(t)).slice(0, 30).map(renderTicket).join('') || '<p class="empty">–</p>'}
</main></body></html>`;
}

// ---- n8n ----
return [{ json: { html: renderDashboard($input.first().json.data ?? {}) } }];
