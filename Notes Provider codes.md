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

## Anthropic (Under Research)

The Claude integration is currently an unavailable scaffold in `src/backend/providers/anthropic_provider.py`. This section records a proposed implementation for `AnthropicProvider.execute_translation()` based on the result handling already used by Gemini.

### Messages API request

- Send non-streaming requests to `POST https://api.anthropic.com/v1/messages` with `x-api-key` and `anthropic-version`. Set `model` and `max_tokens` and pass system instructions through the top-level `system` field. Put the page image and task text in the user message. [Messages API reference](https://platform.claude.com/docs/en/api/messages/create)
- Send the image as a content block of type `image` with a `base64` source. The declared `media_type` must match the encoded bytes. The shared `encode_image()` re-encodes the page as JPEG, so use `image/jpeg` for its output. If an implementation passes through PNG or WebP bytes, send the corresponding media type. Treat a format mismatch as an invalid request. [Vision guide](https://platform.claude.com/docs/en/build-with-claude/vision)
- Use `post_json_with_audit()` to record each attempt through the existing audit path. Keep retries bounded, allow the worker to enforce provider pacing, and exclude credentials and image bytes from diagnostics.

### Map API outcomes to `ProviderStatus`

| API outcome | Detection | Application result |
| --- | --- | --- |
| Safety refusal | HTTP 200 with `stop_reason == "refusal"` | `SAFETY_BLOCKED`. Use `stop_details.explanation` if present and suitable for display. Ignore any partial translation. |
| Possible content filtering error | HTTP 400 with a verified safety error from Anthropic | `SAFETY_BLOCKED` only when the error can be positively identified as moderation. Phrases such as “content filtering” and “usage policy” are research leads, not a stable API contract. An ordinary 400 is `ERROR`. |
| Temporary rate limit or overload | HTTP 429 or 529 | Apply bounded retries. Honor a valid `retry-after` header. Return `SERVER_BUSY` after transient retries are exhausted. |
| Billing or spend cap | A 429 that the documented response identifies as a spend cap | `ERROR` with a billing message. This is distinct from a transient rate limit and the app's daily request quota. |
| Other temporary server failures | HTTP 500, 502, 503 or 504 | Retry under the same bounded policy and return `SERVER_BUSY` if the failures persist. |
| Authentication, permission or resource error | HTTP 401, 403 or 404 | `ERROR`. Distinguish a rejected key, an access restriction and a missing model or resource. |
| Truncated generation | `max_tokens` or `model_context_window_exceeded` | `ERROR`. The JSON may be incomplete. |
| Normal completion | `end_turn` | Parse the text blocks. Return `SUCCESS` for valid entities or `EMPTY` for a valid response that explicitly contains an empty list. Malformed JSON or an invalid result shape is `ERROR`. |

### Refusals and batch behavior

- For a non-streaming Messages response, check `stop_reason` before parsing any text blocks. A response with HTTP 200 and `stop_reason: "refusal"` can include partial output or a refusal message. Return `SAFETY_BLOCKED` and keep that text out of page results. If streaming is added later, read the final stop reason from `message_delta` before committing any output. [Refusals](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback) · [Streaming refusals](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/handle-streaming-refusals)
- `end_turn` describes how generation ended. It does not certify the translation. A plain-text apology or an invalid payload should produce `ERROR`. If a refusal appears inside a valid translation object, treat detection as an open research item. Avoid blanket keyword rules that could mistake a character's dialogue for a refusal. [Stop reasons](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- Anthropic documents the message `Output blocked by content filtering policy`, which generally relates to reproducing existing material. Its support article does not guarantee HTTP 400 or a stable error code. Confirm the structured error with a sanitized response fixture before classifying this case automatically. [Content filtering note](https://privacy.claude.com/en/articles/9205721-why-am-i-receiving-an-output-blocked-by-content-filtering-policy-error) · [API errors](https://platform.claude.com/docs/en/api/errors)
- In the current app, a provider safety result ends the page request. For a single page, `TranslatorPanel` marks it as blocked and shows a warning. For a batch, `on_batch_page_finished()` marks the page and records the failure. The Claude-only confirmation intercepts scheduling when unsent pages remain.

### Account enforcement and proposed batch safeguards

Anthropic reports banning **11.4 million accounts from January through June 2026**. Its transparency report describes enforcement across several policies and lists warnings, suspensions, and termination as possible responses. The published count is aggregate and does not identify how many bans involved the Claude API, manga translation, or a particular number of refusals. The report covers the stated six-month period and provides no current ban rate or safe refusal threshold. [Anthropic System Trust and Reporting](https://www.anthropic.com/transparency/system-trust-reporting) · [Anthropic Usage Policy](https://www.anthropic.com/legal/aup)

Batch behavior prepared for the Claude integration:

1. Pause the batch after the first confirmed policy refusal, before the next page is sent. Mark the affected page, preserve completed translations and pending pages, and tell the user why the batch paused. Treat this threshold as a Studio safeguard rather than a provider rule.
2. Keep automatic retries limited to transient service failures. Do not resend a refused page or automatically route it to another model or provider. Leave pending work available for review and resume only on explicit user action.
3. Keep ambiguous output and unclassified HTTP errors separate from confirmed refusals. Report them as errors without claiming that Anthropic took action against the account. The refusal signal describes the request outcome. Account restrictions require a separate signal.
4. Before enabling the provider, verify the pause with sanitized response fixtures. Confirm that a refusal prevents the next queued request, that Yes dispatches only pending pages, and that No stops and restores the pending page states. Cover transient failures and ordinary client errors separately.

### Proposed request and response flow

The following excerpt illustrates the proposed flow. `is_confirmed_spend_cap()` and `is_confirmed_safety_error()` are placeholders for classifications to verify against documented or captured responses before implementation.

```python
CLAUDE_RETRYABLE_CODES = {429, 500, 502, 503, 504, 529}

for attempt in range(max_retries + 1):
    response = post_json_with_audit(
        requests.post, url, request_audit=request_audit, attempt=attempt + 1,
        headers=headers, json=payload, timeout=90,
    )
    status_code = response.status_code
    request_count = attempt + 1
    if status_code == 429 and is_confirmed_spend_cap(response):
        return TranslationResult(
            status=ProviderStatus.ERROR,
            usage={"request_count": request_count},
            message="Anthropic API spend cap reached.",
        )
    if status_code not in CLAUDE_RETRYABLE_CODES:
        break
    if attempt == max_retries:
        return TranslationResult(
            status=ProviderStatus.SERVER_BUSY,
            usage={"request_count": request_count},
            message=f"Anthropic is temporarily unavailable (HTTP {status_code}).",
        )
    retry_after = response.headers.get("retry-after", "")
    delay = int(retry_after) if retry_after.isascii() and retry_after.isdecimal() else 6 * request_count
    # Give control back to the caller if the wait exceeds the worker's retry budget.
    if delay > max_retry_wait:
        return TranslationResult(
            status=ProviderStatus.SERVER_BUSY,
            usage={"request_count": request_count},
            message=f"Anthropic requested a retry after {delay} seconds.",
        )
    time.sleep(delay)

if not response.ok:
    safety_block = status_code == 400 and is_confirmed_safety_error(response)
    return TranslationResult(
        status=ProviderStatus.SAFETY_BLOCKED if safety_block else ProviderStatus.ERROR,
        usage={"request_count": request_count},
        message="Anthropic blocked the request." if safety_block else f"Anthropic returned HTTP {status_code}.",
        raw_error=f"HTTP {status_code}",
    )
```

Handle `requests` exceptions and invalid API JSON in the provider. A timeout may be transient, while invalid response JSON is an error. Preserve the number of attempts even when the response has no usage data. For a valid Messages response, process usage and the stop reason before parsing the translation:

```python
meta = res_json.get("usage") or {}
usage = {"request_count": request_count}
if "input_tokens" in meta:
    usage["prompt_tokens"] = (
        meta["input_tokens"]
        + (meta.get("cache_read_input_tokens") or 0)
        + (meta.get("cache_creation_input_tokens") or 0)
    )
if "output_tokens" in meta:
    usage["output_tokens"] = meta["output_tokens"]
if "prompt_tokens" in usage and "output_tokens" in usage:
    usage["total_tokens"] = usage["prompt_tokens"] + usage["output_tokens"]
if meta.get("cache_read_input_tokens") is not None:
    usage["cache_tokens"] = meta["cache_read_input_tokens"]

stop_reason = res_json.get("stop_reason")
result_data = {
    "usage": usage,
    "debug_response": res_json,
    "raw_error": f"stop_reason={stop_reason}",
}
if stop_reason == "refusal":
    details = res_json.get("stop_details") or {}
    return TranslationResult(
        status=ProviderStatus.SAFETY_BLOCKED,
        message=details.get("explanation") or "Claude refused the request.",
        **result_data,
    )
if stop_reason in {"max_tokens", "model_context_window_exceeded"}:
    return TranslationResult(
        status=ProviderStatus.ERROR,
        message="Claude stopped before completing the response.",
        **result_data,
    )
if stop_reason != "end_turn":
    return TranslationResult(
        status=ProviderStatus.ERROR,
        message="Claude returned an unexpected stop reason.",
        **result_data,
    )

blocks = res_json.get("content") or []
text = "".join(
    block["text"] for block in blocks
    if isinstance(block, dict) and block.get("type") == "text"
    and isinstance(block.get("text"), str)
).strip()
thinking_summary = "\n\n".join(
    block["thinking"].strip() for block in blocks
    if isinstance(block, dict) and block.get("type") == "thinking"
    and isinstance(block.get("thinking"), str) and block["thinking"].strip()
)

try:
    parsed = self.clean_json_response(text)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("bubbles"), list):
        raise ValueError("Missing or invalid bubbles list.")
    bubbles = self.normalize_result_entities(parsed, response_mode)
    if parsed["bubbles"] and not bubbles:
        raise ValueError("The bubbles list contains no valid entities.")
except ValueError:
    return TranslationResult(
        status=ProviderStatus.ERROR,
        message="Claude returned invalid translation JSON.",
        usage=usage,
        debug_response=res_json,
    )

return TranslationResult(
    status=ProviderStatus.SUCCESS if bubbles else ProviderStatus.EMPTY,
    bubbles=bubbles,
    usage=usage,
    message=f"Extracted {len(bubbles)} text entities." if bubbles else "No text detected on this page.",
    debug_response=res_json,
    thinking_summary=thinking_summary,
)
```

### Usage, reasoning and follow-up

- Compute total input from uncached input, cache reads and cache writes. Report a cache read count of zero when explicitly provided. Omit `thought_tokens` unless Anthropic returns a separate count, since thinking already contributes to `output_tokens`. [Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) · [Messages API usage examples](https://platform.claude.com/docs/en/build-with-claude/working-with-messages)
- Use the `thinking` text as a display summary only when the selected model documents and returns it as such. Keep text blocks as the sole input to the translation parser. Never display signatures or redacted thinking, and keep raw responses in the existing debug path with its normal privacy controls.
- The app currently parses provider response text with `clean_json_response()` and normalizes entities locally. Gemini requests a JSON MIME type and supported providers request JSON-object mode. For Claude, evaluate `output_config.format` with JSON Schema for supported models. Keep the refusal and truncation checks even with a schema. [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
- Before enabling Claude, verify media handling, refusal and HTTP 400 fixtures, transient versus spend-cap 429 responses, 529 retry behavior, cache counts, malformed and truncated JSON, and explicit empty pages. Verify thinking summary support before wiring the reasoning selector.

## Integration checks to preserve

- Verify image delivery with a real image-capable selected model. Ollama native local uses `images`; Gemini uses `inline_data`; Ollama Cloud and OpenRouter use OpenAI-compatible `image_url` parts.
- Verify disabled and enabled reasoning independently. A successful `enabled` request does not guarantee the provider returns a visible summary.
- Check that model discovery updates the relevant catalog without duplicating a large list in every saved profile. Ollama local and cloud catalogs remain distinct; OpenRouter capability metadata belongs to the selected model/profile state.
- Compare usage against fields actually returned by the provider and ensure absent cache/thinking counts remain absent in the history UI.
