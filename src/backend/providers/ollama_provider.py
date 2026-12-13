import time
import requests
from src.backend.providers.base_provider import (
    BaseAIProvider, 
    TranslationResult, 
    ProviderStatus,
    DailyQuotaExceeded
)
from src.backend.request_logger import post_json_with_audit

# Standard transient HTTP status codes eligible for automatic retries
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class OllamaProvider(BaseAIProvider):
    """
    Provider implementation for Ollama API instances.
    
    Supports both:
    1. Local native daemon (e.g., http://localhost:11434 via /api/generate)
    2. Cloud / OpenAI-compatible reverse proxies (e.g., https://ollama.com/v1 via /chat/completions)
    """

    display_name = "Ollama"
    requires_endpoint = True
    has_lan_mode = True
    is_primary_secret = False
    primary_placeholder = "https://ollama.com/v1"
    secondary_placeholder = "Enter Ollama Cloud API Key..."
    default_endpoint = "http://localhost:11434"
    default_cloud_endpoint = "https://ollama.com/v1"
    default_models = ["gemma4:31b-cloud"]

    def __init__(self):
        super().__init__("ollama")

    @staticmethod
    def normalize_url(url: str, default: str = "https://ollama.com/v1") -> str:
        """
        Normalizes and formats the target endpoint URL.
        
        Ensures a proper protocol scheme (http:// for local subnets, https:// otherwise)
        and strips trailing slashes to guarantee consistent route concatenation.
        """
        clean = url.strip() if url else default
        if not clean:
            clean = default
            
        if not clean.startswith("http://") and not clean.startswith("https://"):
            # Automatically assign plain HTTP to standard loopback and private subnets
            if any(local in clean.lower() for local in ("localhost", "127.0.0.1", "192.168.", "10.", "172.")):
                clean = f"http://{clean}"
            else:
                clean = f"https://{clean}"
                
        return clean.rstrip("/")

    def get_thinking_capabilities(self, endpoint_url: str, model: str, token: str = "") -> dict:
        """Return Ollama's model-declared thinking choices; never infer support."""
        base_url = self.normalize_url(endpoint_url, self.default_endpoint)
        root_url = base_url[:-3] if base_url.endswith("/v1") else base_url
        headers = {"Authorization": f"Bearer {token.strip()}"} if token.strip() else {}
        response = requests.post(
            f"{root_url}/api/show", headers=headers, json={"model": model}, timeout=5
        )
        response.raise_for_status()
        data = response.json()
        metadata = data.get("thinking")
        if not isinstance(metadata, dict):
            return {"values": [], "default": None}
        values = metadata.get("values")
        if not isinstance(values, list):
            values = []
        # Only accept the documented primitive values returned by /api/show.
        values = [v for v in values if isinstance(v, (str, bool)) and (not isinstance(v, str) or v.strip())]
        default = metadata.get("default")
        if not isinstance(default, (str, bool)):
            default = None
        return {"values": values, "default": default}

    def test_and_fetch_models(self, key_or_url: str, auth_token: str = "") -> tuple[bool, list[str], str]:
        """
        Validates connectivity and queries available models from the target Ollama instance.
        
        Probes both the OpenAI-compatible (/v1/models) endpoint and the native daemon endpoint (/api/tags).
        
        Returns:
            tuple[bool, list[str], str]: (success_flag, list_of_model_names, status_message)
        """
        base_url = self.normalize_url(key_or_url)
        token = auth_token.strip()
        headers = {"Authorization": f"Bearer {token}"} if token else {}

        try:
            # 1. Probe cloud or proxy endpoint if explicitly specified as /v1
            if base_url.endswith("/v1"):
                res = requests.get(f"{base_url}/models", headers=headers, timeout=10)
                if res.status_code == 200:
                    models = [m.get("id") for m in res.json().get("data", []) if m.get("id")]
                    if models:
                        return True, models, "Connected to Ollama Cloud (/v1)."
                elif res.status_code in (401, 403):
                    return False, [], "Invalid or missing Ollama Cloud API Key."

            # Determine clean base URL without trailing /v1 for native endpoints
            root_url = base_url[:-3] if base_url.endswith("/v1") else base_url

            # 2. Probe native local Ollama daemon (/api/tags)
            try:
                res_local = requests.get(f"{root_url}/api/tags", headers=headers, timeout=8)
                if res_local.status_code == 200:
                    models = [m.get("name") for m in res_local.json().get("models", []) if m.get("name")]
                    if models:
                        return True, models, "Connected to Local Ollama."
            except Exception:
                pass

            # 3. Fallback attempt against /v1/models or /models route
            for probe_path in (f"{root_url}/v1/models", f"{root_url}/models"):
                try:
                    res_fb = requests.get(probe_path, headers=headers, timeout=8)
                    if res_fb.status_code == 200:
                        models = [m.get("id") for m in res_fb.json().get("data", []) if m.get("id")]
                        if models:
                            return True, models, "Connected to Ollama."
                except Exception:
                    continue

            return False, [], f"Could not retrieve models from {base_url}."
            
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
        ollama_thinking=None,
        system_prompt: str = "",
        response_mode: str = "translation",
        request_audit=None,
    ) -> TranslationResult:
        """
        Executes a multimodal translation inference request via Ollama.
        
        Dispatches payload based on endpoint type:
        - OpenAI-compatible JSON schema mode for endpoints ending in '/v1'
        - Native Ollama /api/generate mode with Base64 image payload for local daemons
        
        Returns:
            TranslationResult: Standardized container holding status, parsed bubbles, and telemetry.
        """
        b64_img = self.encode_image(image_path)
        base_url = self.normalize_url(endpoint_url)
        request_count = 0
        usage_info = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0, "request_count": 0}
        
        headers = {"Content-Type": "application/json"}
        if token.strip():
            headers["Authorization"] = f"Bearer {token.strip()}"

        max_retries = 2
        for attempt in range(max_retries + 1):
            try:
                # Execution Branch A: OpenAI-compatible API format (/v1/chat/completions)
                if base_url.endswith("/v1"):
                    url = f"{base_url}/chat/completions"
                    payload = {
                        "model": model,
                        "messages": ([{"role": "system", "content": system_prompt}] if system_prompt.strip() else []) + [{
                            "role": "user",
                            "content": ([{"type": "text", "text": prompt}] if prompt.strip() else []) + [
                                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}}
                            ]
                        }],
                        "temperature": 0.2,
                        "response_format": {"type": "json_object"}
                    }
                    if ollama_thinking is False:
                        payload["reasoning_effort"] = "none"
                    elif ollama_thinking is True:
                        # Use the model-declared default effort without selecting an arbitrary level.
                        try:
                            thinking_caps = self.get_thinking_capabilities(base_url, model, token)
                            default_effort = thinking_caps.get("default")
                            values = thinking_caps.get("values", [])
                            if isinstance(default_effort, str):
                                payload["reasoning_effort"] = default_effort
                            elif isinstance(default_effort, bool) and values and all(isinstance(v, bool) for v in values):
                                # Compatibility aliases map to on/off for boolean-only models.
                                payload["reasoning_effort"] = "high"
                        except Exception:
                            # If capability metadata is unavailable, let Ollama use its default.
                            pass
                    request_count += 1
                    usage_info["request_count"] = request_count
                    res = post_json_with_audit(
                        requests.post, url, request_audit=request_audit, attempt=attempt + 1,
                        headers=headers, json=payload, timeout=120
                    )
                    
                    # Handle rate limits and distinguish from exhausted monthly/credit quota
                    if res.status_code == 429:
                        body_err = res.text.lower()
                        if any(term in body_err for term in ("insufficient_quota", "quota_exceeded", "credit", "billing", "monthly")) and "rate limit" not in body_err:
                            raise DailyQuotaExceeded(
                                "Monthly or credit quota exhausted on Ollama Cloud.",
                                request_count=request_count,
                            )
                        
                        if attempt < max_retries:
                            time.sleep(6 * (attempt + 1))
                            continue
                        return TranslationResult(
                            status=ProviderStatus.SERVER_BUSY,
                            usage=usage_info,
                            message="Rate limit reached (429). Retry in a few moments.",
                            raw_error=res.text[:120]
                        )

                    # Non-retryable client errors
                    if res.status_code in (400, 401, 403, 404):
                        return TranslationResult(
                            status=ProviderStatus.ERROR,
                            usage=usage_info,
                            message=f"Client error ({res.status_code}): Check API key or selected model.",
                            raw_error=res.text[:200]
                        )
                        
                    # Handle transient server errors
                    if res.status_code in RETRYABLE_STATUS_CODES:
                        if attempt < max_retries:
                            time.sleep(4 * (attempt + 1))
                            continue
                        return TranslationResult(
                            status=ProviderStatus.SERVER_BUSY,
                            usage=usage_info,
                            message=f"Ollama server busy or unavailable ({res.status_code}).",
                            raw_error=res.text[:120]
                        )
                        
                    res.raise_for_status()
                    res_json = res.json()

                    choices = res_json.get("choices", [])
                    if not choices:
                        return TranslationResult(
                            status=ProviderStatus.ERROR,
                            usage=usage_info,
                            message="Ollama returned empty completion choices.",
                            raw_error="choices=[]"
                        )

                    raw_text = choices[0].get("message", {}).get("content", "")
                    message_data = choices[0].get("message", {}) or {}
                    thinking_summary = "\n\n".join(
                        str(message_data.get(key, "")).strip()
                        for key in ("thinking", "reasoning", "reasoning_content")
                        if str(message_data.get(key, "")).strip()
                    ).strip()
                    parsed = self.clean_json_response(raw_text)
                    bubbles = self.normalize_result_entities(parsed, response_mode)

                    u = res_json.get("usage", {}) or {}
                    p_tok = u.get("prompt_tokens", 0)
                    c_tok = u.get("completion_tokens", 0)
                    usage_info = {
                        "prompt_tokens": p_tok,
                        "output_tokens": c_tok,
                        "total_tokens": p_tok + c_tok,
                        "request_count": request_count,
                    }
                    prompt_details = u.get("prompt_tokens_details", {}) or {}
                    if "cached_tokens" in prompt_details:
                        usage_info["cache_tokens"] = prompt_details.get("cached_tokens", 0)

                # Execution Branch B: Native Ollama daemon format (/api/generate)
                else:
                    url = f"{base_url}/api/generate"
                    payload = {
                        "model": model,
                        "prompt": prompt,
                        "system": system_prompt,
                        "images": [b64_img],
                        "stream": False,
                        "format": "json",
                        "options": {"num_ctx": 8192, "temperature": 0.2}
                    }
                    # Omitting the native `think` field preserves the model's configured default.
                    if ollama_thinking is not None:
                        payload["think"] = ollama_thinking
                    request_count += 1
                    usage_info["request_count"] = request_count
                    res = post_json_with_audit(
                        requests.post, url, request_audit=request_audit, attempt=attempt + 1,
                        headers=headers, json=payload, timeout=120
                    )

                    # Non-retryable client errors
                    if res.status_code in (400, 401, 403, 404):
                        return TranslationResult(
                            status=ProviderStatus.ERROR,
                            usage=usage_info,
                            message=f"Local Ollama error ({res.status_code}): Check endpoint or model installation.",
                            raw_error=res.text[:200]
                        )
                    
                    if res.status_code in RETRYABLE_STATUS_CODES:
                        if attempt < max_retries:
                            time.sleep(4 * (attempt + 1))
                            continue
                        return TranslationResult(
                            status=ProviderStatus.SERVER_BUSY,
                            usage=usage_info,
                            message=f"Local Ollama instance busy or unresponsive ({res.status_code}).",
                            raw_error=res.text[:120]
                        )
                        
                    res.raise_for_status()
                    res_json = res.json()

                    if "error" in res_json:
                        return TranslationResult(
                            status=ProviderStatus.ERROR,
                            usage=usage_info,
                            message=f"Ollama daemon error: {res_json['error']}",
                            raw_error=str(res_json["error"])
                        )

                    raw_text = res_json.get("response", "{}")
                    thinking_summary = str(res_json.get("thinking", "") or "").strip()
                    parsed = self.clean_json_response(raw_text)
                    bubbles = self.normalize_result_entities(parsed, response_mode)

                    p_tok = res_json.get("prompt_eval_count", 0)
                    c_tok = res_json.get("eval_count", 0)
                    usage_info = {
                        "prompt_tokens": p_tok,
                        "output_tokens": c_tok,
                        "total_tokens": p_tok + c_tok,
                        "request_count": request_count,
                    }
                    if "prompt_eval_cached_count" in res_json:
                        usage_info["cache_tokens"] = res_json.get("prompt_eval_cached_count", 0)

                # Validate whether text entities were extracted
                if not bubbles:
                    return TranslationResult(
                        status=ProviderStatus.EMPTY,
                        bubbles=[],
                        usage=usage_info,
                        message="No text detected on this page (silent panel).",
                        thinking_summary=thinking_summary,
                    )

                return TranslationResult(
                    status=ProviderStatus.SUCCESS,
                    bubbles=bubbles,
                    usage=usage_info,
                    message=f"Successfully extracted {len(bubbles)} dialogue(s).",
                    thinking_summary=thinking_summary,
                )

            except DailyQuotaExceeded:
                raise
                
            except requests.exceptions.Timeout:
                # Handle inference timeouts when the local GPU/CPU is saturated
                if attempt < max_retries:
                    time.sleep(4 * (attempt + 1))
                    continue
                return TranslationResult(
                    status=ProviderStatus.SERVER_BUSY,
                    usage=usage_info,
                    message="Ollama request timed out (>120s). Local engine is saturated, retry later.",
                    raw_error="Read timed out (120s)"
                )
                
            except Exception as e:
                if attempt == max_retries:
                    return TranslationResult(
                        status=ProviderStatus.ERROR,
                        usage=usage_info,
                        message=f"Ollama execution failed: {str(e)}",
                        raw_error=str(e)
                    )
                time.sleep(3)

        return TranslationResult(status=ProviderStatus.ERROR, message="Unexpected termination in Ollama provider.")
