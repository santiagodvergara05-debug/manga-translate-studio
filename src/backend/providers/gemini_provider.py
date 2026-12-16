import time
import requests
from src.backend.providers.base_provider import (
    BaseAIProvider, 
    TranslationResult, 
    ProviderStatus, 
    DailyQuotaExceeded
)
from src.backend.request_logger import post_json_with_audit

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

# The 4 official harm categories configurable in Google Gemini API
SAFETY_SETTINGS_BLOCK_NONE = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
]

# Official BlockedReason enums (Input / Prompt Feedback)
PROMPT_BLOCK_REASONS = {
    "SAFETY": "Image flagged by Gemini safety threshold.",
    "PROHIBITED_CONTENT": "Image flagged for prohibited content policy.",
    "BLOCKLIST": "Terms matched a restricted blocklist.",
    "MODEL_ARMOR": "Blocked by Google Model Armor security layer.",
    "JAILBREAK": "Blocked by jailbreak detection heuristic.",
    "BLOCKED_REASON_UNSPECIFIED": "Blocked by Google for an unspecified reason.",
    "OTHER": "Blocked due to unsupported language or region constraint.",
}

# Official FinishReason enums (Output / Response Candidates)
UNSAFE_FINISH_REASONS = {
    "SAFETY": "Output text triggered Gemini safety filter.",
    "PROHIBITED_CONTENT": "Output text contained prohibited content.",
    "SPII": "Output blocked due to Sensitive Personally Identifiable Information.",
    "RECITATION": "Output blocked due to source text recitation restriction.",
}


class GeminiProvider(BaseAIProvider):
    """Provider implementation for Google Gemini Vision REST API endpoints."""

    # UI label only. Internal provider routing continues to use provider_id="gemini".
    display_name = "Google (Gemini)"
    requires_endpoint = False
    has_lan_mode = False
    is_primary_secret = True
    primary_placeholder = "Enter Gemini API Key..."
    default_models = ["gemini-3.1-flash-lite", "gemini-1.5-flash", "gemini-1.5-pro"]
    
    def __init__(self):
        super().__init__("gemini")

    @staticmethod
    def supported_thinking_levels(model: str) -> list[str]:
        """Returns documented Gemini 3 thinking levels for a model ID."""
        model_id = model.lower().replace("models/", "").strip()
        if model_id.startswith("gemma-4-"):
            return ["minimal", "high"]
        if "gemini-3.1-pro" in model_id:
            return ["low", "medium", "high"]
        if "gemini-3-pro-preview" in model_id:
            return ["low", "high"]
        if any(version in model_id for version in ("gemini-3.8-flash", "gemini-3.7-flash")):
            return ["low", "medium", "high"]
        if any(version in model_id for version in (
            "gemini-3.1-flash-lite", "gemini-3.6-flash", "gemini-3.5-flash",
            "gemini-3-flash-preview",
        )):
            return ["minimal", "low", "medium", "high"]
        return []

    def test_and_fetch_models(self, key_or_url: str, auth_token: str = "") -> tuple[bool, list[str], str]:
        """
        Validates API key connectivity and fetches available vision-capable Gemini models.
        
        Returns:
            tuple[bool, list[str], str]: (success_flag, list_of_model_names, status_message)
        """
        key = key_or_url.strip()
        if not key:
            return False, [], "Please provide a valid Gemini API Key."

        url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000"
        headers = {"x-goog-api-key": key}

        try:
            res = requests.get(url, headers=headers, timeout=12)
            if res.status_code in (400, 403):
                return False, [], "Invalid API Key or unauthorized access by Google."
            res.raise_for_status()

            raw_models = res.json().get("models", [])
            supported = []
            for m in raw_models:
                name = m.get("name", "").replace("models/", "")
                methods = m.get("supportedGenerationMethods", [])
                if "generateContent" in methods and (
                    "flash" in name or "pro" in name or name.startswith("gemma-4-")
                ):
                    supported.append(name)

            supported.sort(key=lambda x: (not ("flash" in x), x))
            return True, supported or list(self.default_models), "Connected successfully to Google Gemini."
        except Exception as e:
            return False, [], f"Connection error: {str(e)}"

    def execute_translation(
        self,
        image_path: str,
        prompt: str,
        model: str,
        api_key: str = "",
        endpoint_url: str = "",
        token: str = "",
        thinking_level: str = "minimal",
        system_prompt: str = "",
        response_mode: str = "translation",
        request_audit=None,
    ) -> TranslationResult:
        """
        Executes a multimodal vision inference request against Google Gemini generateContent.
        
        Returns:
            TranslationResult: Standardized container holding status, parsed dialogues, and telemetry.
        """
        b64_img = self.encode_image(image_path)
        usage_info = {
            "prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0,
            "request_count": 0, "rpd_request_count": 0,
        }
        max_retries = 2

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {
            "x-goog-api-key": api_key.strip(),
            "Content-Type": "application/json"
        }
        user_parts = []
        if prompt.strip():
            user_parts.append({"text": prompt})
        user_parts.append({"inline_data": {"mime_type": "image/jpeg", "data": b64_img}})
        payload = {
            "contents": [{"parts": user_parts}],
            "safetySettings": SAFETY_SETTINGS_BLOCK_NONE,
            "generationConfig": {
                "response_mime_type": "application/json",
                "temperature": 0.2,
                "maxOutputTokens": 8192
            }
        }
        if system_prompt.strip():
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}
        # Gemini 3 supports configurable thinking and optional provider summaries.
        supported_levels = self.supported_thinking_levels(model)
        if supported_levels:
            level = thinking_level.lower().strip()
            payload["generationConfig"]["thinkingConfig"] = {
                "thinkingLevel": level if level in supported_levels else supported_levels[0],
            }
            # Gemini supports requested thought summaries. Gemma 4 documents the
            # thinking toggle, but not this summary flag; its raw response is logged.
            if not model.lower().startswith("gemma-4-"):
                payload["generationConfig"]["thinkingConfig"]["includeThoughts"] = True

        for attempt in range(max_retries + 1):
            try:
                usage_info["request_count"] += 1
                res = post_json_with_audit(
                    requests.post, url, request_audit=request_audit, attempt=attempt + 1,
                    headers=headers, json=payload, timeout=90
                )
                # Count every HTTP response, including rejected or retried requests.
                usage_info["rpd_request_count"] += 1

                # Handle HTTP 429 (Rate limits vs Daily quota exhaustion)
                if res.status_code == 429:
                    body_err = res.text.lower()
                    # Distinguish permanent daily request limits (RPD) from transient burst limits (RPM)
                    if any(term in body_err for term in ("per day", "perday", "daily")):
                        raise DailyQuotaExceeded(
                            "Daily request limit exhausted for Gemini (RPD).",
                            request_count=usage_info["request_count"],
                            rpd_request_count=usage_info["rpd_request_count"],
                        )
                    
                    if attempt < max_retries:
                        time.sleep(8 * (attempt + 1))
                        continue
                    return TranslationResult(
                        status=ProviderStatus.SERVER_BUSY,
                        usage=usage_info,
                        message="Rate limit reached (429). Retry in a few minutes.",
                        raw_error=res.text[:120]
                    )

                # Transient server errors (500 / 502 / 503 / 504)
                if res.status_code in RETRYABLE_STATUS_CODES:
                    if attempt < max_retries:
                        time.sleep(5 * (attempt + 1))
                        continue
                    return TranslationResult(
                        status=ProviderStatus.SERVER_BUSY,
                        usage=usage_info,
                        message=f"Google servers unavailable ({res.status_code}). Temporary overload, retry later.",
                        raw_error=res.text[:120]
                    )

                # HTTP rejections reported by the API still count toward the local RPD.
                if res.status_code in (400, 401, 403, 404):
                    return TranslationResult(
                        status=ProviderStatus.ERROR,
                        usage=usage_info,
                        message=f"Client error ({res.status_code}): Check API key or payload parameters.",
                        raw_error=res.text[:200]
                    )

                res.raise_for_status()
                res_json = res.json()

                # Parse token consumption metadata
                meta = res_json.get("usageMetadata", {})
                p_tok = meta.get("promptTokenCount", 0)
                c_tok = meta.get("candidatesTokenCount", 0)
                thought_tokens = meta.get("thoughtsTokenCount", 0)
                usage_info.update({
                    "prompt_tokens": p_tok,
                    "output_tokens": c_tok,
                    "thought_tokens": thought_tokens,
                    "total_tokens": meta.get("totalTokenCount", p_tok + c_tok + thought_tokens),
                })
                if "cachedContentTokenCount" in meta:
                    usage_info["cache_tokens"] = meta.get("cachedContentTokenCount", 0)

                # 1. Evaluation of input prompt feedback (BlockedReason enum)
                prompt_feedback = res_json.get("promptFeedback", {})
                block_reason = prompt_feedback.get("blockReason")
                if block_reason:
                    reason_desc = PROMPT_BLOCK_REASONS.get(block_reason, f"Blocked: {block_reason}")
                    return TranslationResult(
                        status=ProviderStatus.SAFETY_BLOCKED,
                        usage=usage_info,
                        message=f"Gemini input rejected: {reason_desc} Switch LLM provider.",
                        raw_error=f"promptFeedback.blockReason={block_reason}",
                        debug_response=res_json,
                    )

                # 2. Candidates existence validation
                candidates = res_json.get("candidates", [])
                if not candidates:
                    return TranslationResult(
                        status=ProviderStatus.SAFETY_BLOCKED,
                        usage=usage_info,
                        message="Gemini returned 0 candidates (image filtered pre-generation). Switch LLM provider.",
                        raw_error="candidates=[]",
                        debug_response=res_json,
                    )

                cand = candidates[0]
                finish_reason = cand.get("finishReason", "")

                # 3. Evaluation of output finish reason (FinishReason enum)
                if finish_reason in UNSAFE_FINISH_REASONS:
                    reason_desc = UNSAFE_FINISH_REASONS[finish_reason]
                    return TranslationResult(
                        status=ProviderStatus.SAFETY_BLOCKED,
                        usage=usage_info,
                        message=f"Generation halted: {reason_desc} Switch LLM provider.",
                        raw_error=f"finishReason={finish_reason}",
                        debug_response=res_json,
                    )

                if finish_reason and finish_reason not in ("STOP", ""):
                    return TranslationResult(
                        status=ProviderStatus.ERROR,
                        usage=usage_info,
                        message=f"Unexpected finishReason: {finish_reason}",
                        raw_error=f"finishReason={finish_reason}",
                        debug_response=res_json,
                    )

                # Keep provider-returned thought summaries separate from translation JSON.
                parts = (cand.get("content") or {}).get("parts", [])
                thinking_summary = "\n\n".join(
                    str(part.get("text", "")).strip()
                    for part in parts
                    if part.get("thought") is True and str(part.get("text", "")).strip()
                ).strip()
                text_parts = [p.get("text", "") for p in parts if "text" in p and not p.get("thought", False)]
                raw_text = "".join(text_parts).strip()

                parsed_dict = self.clean_json_response(raw_text)
                bubbles = self.normalize_result_entities(parsed_dict, response_mode)

                if not bubbles:
                    return TranslationResult(
                        status=ProviderStatus.EMPTY,
                        bubbles=[],
                        usage=usage_info,
                        message="No text detected on this page (silent panel).",
                        debug_response=res_json,
                        thinking_summary=thinking_summary,
                    )

                return TranslationResult(
                    status=ProviderStatus.SUCCESS,
                    bubbles=bubbles,
                    usage=usage_info,
                    message=f"Successfully extracted {len(bubbles)} dialogue(s).",
                    debug_response=res_json,
                    thinking_summary=thinking_summary,
                )

            except DailyQuotaExceeded:
                raise
            except requests.exceptions.Timeout:
                # Handle socket or read timeouts when remote infrastructure is congested
                if attempt < max_retries:
                    time.sleep(4 * (attempt + 1))
                    continue
                return TranslationResult(
                    status=ProviderStatus.SERVER_BUSY,
                    usage=usage_info,
                    message="Google server timed out (>90s). Infrastructure congested, retry later.",
                    raw_error="Read timed out (90s)"
                )
            except Exception as e:
                if attempt == max_retries:
                    return TranslationResult(
                        status=ProviderStatus.ERROR,
                        usage=usage_info,
                        message=f"Extraction failed: {str(e)}",
                        raw_error=str(e)
                    )
                time.sleep(3)

        return TranslationResult(status=ProviderStatus.ERROR, message="Unexpected loop termination.")
