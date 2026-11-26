// LLM Router: turns a provider-neutral request into the provider's API format.
// Input:  { system, user, json, max_tokens, temperature, purpose }
// Output: { provider, model, url, body, call }
// API keys are NOT handled here: each HTTP node uses an n8n credential.

const PROVIDERS = ['mock', 'anthropic', 'openai', 'google'];

function buildProviderRequest(call, settings) {
  const provider = PROVIDERS.includes(call.provider_override)
    ? call.provider_override
    : PROVIDERS.includes(settings.llm_provider) ? settings.llm_provider : 'mock';
  const maxTokens = Math.min(Number(call.max_tokens) || 800, 4000);
  const temperature = Number.isFinite(call.temperature) ? call.temperature : 0;

  if (provider === 'anthropic') {
    const model = settings.anthropic_model || 'claude-haiku-5-5';
    return {
      provider, model,
      url: 'https://api.anthropic.com/v1/messages',
      body: {
        model, max_tokens: maxTokens, temperature,
        system: call.system,
        messages: [{ role: 'user', content: call.user }],
      },
    };
  }

  if (provider === 'openai') {
    const model = settings.openai_model || 'gpt-5.4-mini';
    // Current OpenAI models expect max_completion_tokens and may reject a custom temperature.
    const body = {
      model, max_completion_tokens: maxTokens,
      messages: [
        { role: 'system', content: call.system },
        { role: 'user', content: call.user },
      ],
    };
    if (call.json) body.response_format = { type: 'json_object' };
    return { provider, model, url: 'https://api.openai.com/v1/chat/completions', body };
  }

  if (provider === 'google') {
    const model = settings.google_model || 'gemini-3.6-flash';
    const generationConfig = { maxOutputTokens: maxTokens, temperature };
    if (call.json) generationConfig.responseMimeType = 'application/json';
    return {
      provider, model,
      url: `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`,
      body: {
        systemInstruction: { parts: [{ text: call.system }] },
        contents: [{ role: 'user', parts: [{ text: call.user }] }],
        generationConfig,
      },
    };
  }

  return { provider: 'mock', model: 'keyword-rules', url: null, body: null };
}

// ---- n8n ----
const call = $('When called by another workflow').first().json;
const settings = $input.first().json.settings ?? {};
return [{ json: { ...buildProviderRequest(call, settings), call, started: Date.now() } }];
