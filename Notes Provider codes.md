# Notes Provider codes

Technical reference for the provider integrations currently implemented in Manga Translate Studio. This file records code-level behavior and integration decisions; it is not the contributor workflow. Provider APIs can change, so verify current official documentation before changing request fields or assumptions.

## Shared provider contract

- Provider modules live under `src/backend/providers/` and return the shared `TranslationResult` structure. Result status distinguishes successful output, empty output, safety blocks, busy servers, exhausted quota, and other errors.
- Shared image encoding is handled by the base provider utility: images are scaled to a maximum width of 1100 pixels, JPEG encoded at quality 85, and represented as Base64 for API requests.
- Use the shared audited request path for API calls so request history, pacing, retry policy, and timeouts remain consistent. Detailed request history is opt-in; it must not store API keys or image bytes.
- Normalize and validate structured translation output through shared response helpers. Keep explicit provider reasoning summaries separate from the JSON translation result.
- Usage fields are optional. Store only values present in the provider response; missing values are not equivalent to zero.

## Google Gemini

Implementation: `src/backend/providers/gemini_provider.py`.

### Model discovery

- Lists models with `GET https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000` and the `x-goog-api-key` header.
- Filters for models that support `generateContent`, with the implementation's model-family selection rules. If discovery yields no usable models, the provider has a fallback model list.
- The catalog can change; preserve the API-based discovery and do not treat the fallback as a complete current catalog.

### Request and response

- Generates content with `POST /v1beta/models/{model}:generateContent`.
- Sends system instructions separately from user content. The user message includes the prompt and an `inline_data` JPEG part containing the Base64 image.
- Requests JSON output, uses the provider's configured safety settings, and applies the current temperature/token settings from the implementation.
- Explicit thought summaries are extracted from response parts marked `thought: true`; those parts must not be parsed as the translation JSON.
- Thinking configuration is model-dependent. The code maps supported levels by model family and requests thought output only for supported model families; Gemma 4 is excluded from the `includeThoughts` request path.

### Usage and errors

- Reads prompt, candidate, thought, and total token counts from `usageMetadata`. Cached-token count is recorded only when Gemini returns it.
- Safety feedback and unsafe finish reasons are classified separately from ordinary empty output. Quota-related 429 responses are distinguished where the response text allows it; retry only the transient statuses handled by the shared request flow.

## Ollama

Implementation: `src/backend/providers/ollama_provider.py`. The provider has distinct native-local and cloud/OpenAI-compatible request paths.

### Connection and model discovery

- Local mode uses Ollama's native daemon API (normally rooted at `http://localhost:11434`); cloud mode uses the configured Ollama Cloud endpoint and credentials.
- Model discovery uses the cloud `/v1/models` route for cloud and `/api/tags` for local, with implementation fallback behavior if discovery is unavailable.
- Keep local and cloud model catalogs separate. Switching connection type must clear the selected model until a model from that connection's catalog is selected.
- For compatible models, thinking capabilities are read from `POST /api/show`, using its `thinking.values` and `thinking.default` metadata. Treat only supported primitive metadata values as selectable options.

### Native local request

- Sends `POST /api/generate` with the model, prompt, system instruction, `stream: false`, JSON format, configured context/temperature options, and `images: [base64]`.
- The `think` request field is included only when the user's enabled/disabled choice is explicit; otherwise it is omitted so Ollama/model defaults apply.
- Reads generated text and the explicit `thinking` response field separately. Usage comes from `prompt_eval_count` and `eval_count`; cache usage is recorded from `prompt_eval_cached_count` when present.

### Cloud request

- Uses the OpenAI-compatible `/v1/chat/completions` endpoint. Messages preserve the system/user separation, and the image is sent as an `image_url` data URL alongside the prompt text.
- Requests JSON response format. When reasoning is disabled, sends `reasoning_effort: "none"`. When enabled, uses a string default reported by Ollama model metadata when available; if metadata only indicates a boolean capability, the current implementation maps it to `high`. If metadata is unavailable, it omits that parameter.
- Reads explicit summary text only from supported response message fields (`thinking`, `reasoning`, or `reasoning_content`). Usage is read from prompt/completion token fields; cached prompt tokens are used only when reported in prompt token details.
- Requests have a 120-second timeout and bounded retry count in the provider implementation.

## OpenRouter

Implementation: `src/backend/providers/openrouter_provider.py`.

### Model discovery and capability metadata

- Uses `GET https://openrouter.ai/api/v1/models` with Bearer authentication and image-input/text-output modality filters, requesting up to 1000 entries.
- Validates each model's declared architecture modalities and stores the selected model's capability metadata (including `id`, modalities, supported parameters, and reasoning metadata) with the connection profile. Avoid storing pricing payloads as capability metadata.
- Model slugs must be preserved exactly. The catalog is dynamic and can include models served by different upstream providers; do not infer support, price, or reasoning behavior solely from a model name.
- A manually selected ID can lack catalog metadata. In that case, do not invent model-specific capabilities or request-format options.

### Request and reasoning behavior

- Sends `POST /chat/completions` with Bearer authentication, separate system and user messages, and an OpenAI-compatible `image_url` JPEG data URL.
- Adds JSON response format only when the selected model's `supported_parameters` declares `response_format`.
- The reasoning UI is a binary enabled/disabled control and is always available for OpenRouter. The request sends `reasoning: {"enabled": true}` or `reasoning: {"enabled": false}`; when enabled, OpenRouter/the model determines the effort. Do not force a level such as `xhigh`.
- Mandatory-reasoning metadata prevents selecting disabled where applicable. Since OpenRouter routes requests to upstream providers and not all models expose complete metadata, UI status should not claim that a model lacks reasoning merely because metadata is absent.
- Extract explicit summary text only from documented plain-text response fields currently supported by the implementation: `message.reasoning` and `message.reasoning_summary`. Do not display opaque reasoning details, signatures, token IDs, or hidden chain-of-thought fields.

### Usage and errors

- Reads prompt, completion, and total token counts from `usage`; reads reasoning tokens from completion token details and cached tokens from prompt token details only when reported.
- Treat 429 according to the provider response; distinguish quota/credit situations where possible. A 402 response is treated as insufficient account credit. Retry bounded transient server failures; do not assume retries against an upstream provider are free.

## Integration checks to preserve

- Verify image delivery with a real image-capable selected model. Ollama native local uses `images`; Gemini uses `inline_data`; Ollama Cloud and OpenRouter use OpenAI-compatible `image_url` parts.
- Verify disabled and enabled reasoning independently. A successful `enabled` request does not guarantee the provider returns a visible summary.
- Check that model discovery updates the relevant catalog without duplicating a large list in every saved profile. Ollama local and cloud catalogs remain distinct; OpenRouter capability metadata belongs to the selected model/profile state.
- Compare usage against fields actually returned by the provider and ensure absent cache/thinking counts remain absent in the history UI.
