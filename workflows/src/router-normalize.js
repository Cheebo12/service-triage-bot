// LLM Router: converts each provider's response into one common shape.
// Output: { text, provider, model, tokens_in, tokens_out, stop_reason, latency_ms, error }

function normalizeResponse(provider, res) {
  res = res ?? {};
  if (res.error) {
    const msg = typeof res.error === 'string' ? res.error : res.error.message ?? JSON.stringify(res.error);
    return { text: '', tokens_in: 0, tokens_out: 0, stop_reason: 'error', error: msg };
  }
  if (provider === 'anthropic') {
    const text = (res.content ?? []).filter((b) => b.type === 'text').map((b) => b.text).join('');
    return {
      text, stop_reason: res.stop_reason ?? null,
      tokens_in: res.usage?.input_tokens ?? 0, tokens_out: res.usage?.output_tokens ?? 0,
    };
  }
  if (provider === 'openai') {
    const choice = res.choices?.[0];
    return {
      text: choice?.message?.content ?? '', stop_reason: choice?.finish_reason ?? null,
      tokens_in: res.usage?.prompt_tokens ?? 0, tokens_out: res.usage?.completion_tokens ?? 0,
    };
  }
  if (provider === 'google') {
    const cand = res.candidates?.[0];
    const text = (cand?.content?.parts ?? []).filter((p) => !p.thought).map((p) => p.text ?? '').join('');
    return {
      text, stop_reason: cand?.finishReason ?? null,
      tokens_in: res.usageMetadata?.promptTokenCount ?? 0,
      tokens_out: res.usageMetadata?.candidatesTokenCount ?? 0,
    };
  }
  // mock
  return { text: res.text ?? '', tokens_in: 0, tokens_out: 0, stop_reason: 'mock' };
}

// ---- n8n ----
const req = $('Build provider request').first().json;
const out = normalizeResponse(req.provider, $input.first().json);
return [{
  json: {
    ...out,
    provider: req.provider,
    model: req.model,
    latency_ms: Date.now() - req.started,
    error: out.error ?? null,
  },
}];
