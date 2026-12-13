"""OpenRouter multimodal chat-completions provider."""

from __future__ import annotations

import threading
import time

import requests

from src.backend.providers.base_provider import (
    BaseAIProvider,
    DailyQuotaExceeded,
    ProviderStatus,
    TranslationResult,
)
from src.backend.request_logger import post_json_with_audit


API_BASE = "https://openrouter.ai/api/v1"
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
class OpenRouterProvider(BaseAIProvider):
    """OpenRouter's OpenAI-compatible API, limited to image-capable models."""

    display_name = "OpenRouter"
    requires_endpoint = False
    has_lan_mode = False
    is_primary_secret = True
    primary_placeholder = "Enter OpenRouter API Key..."
    default_endpoint = API_BASE
    default_models: list[str] = []

    def __init__(self):
        super().__init__("openrouter")
        self._models_by_id: dict[str, dict] = {}
        self._models_lock = threading.RLock()

    @staticmethod
    def _model_supports_image(model: dict) -> bool:
        architecture = model.get("architecture") or {}
        inputs = architecture.get("input_modalities") or []
        outputs = architecture.get("output_modalities") or ["text"]
        return "image" in inputs and "text" in outputs

    @staticmethod
    def _safe_error(response: requests.Response) -> str:
        try:
            body = response.json()
            error = body.get("error", {}) if isinstance(body, dict) else {}
            message = error.get("message") if isinstance(error, dict) else str(error)
            if message:
                return str(message)[:240]
        except (ValueError, AttributeError):
            pass
        return (response.text or "").strip()[:240]

    def test_and_fetch_models(self, key_or_url: str, auth_token: str = "") -> tuple[bool, list[str], str]:
        """Validate the key and discover image-input, text-output chat models."""
        api_key = (key_or_url or "").strip()
        if not api_key:
            return False, [], "Please provide an OpenRouter API key."

        headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
        try:
            response = requests.get(
                f"{API_BASE}/models",
                params={"input_modalities": "image", "output_modalities": "text", "limit": 1000},
                headers=headers,
                timeout=30,
            )
            if response.status_code in (401, 403):
                return False, [], "OpenRouter rejected the API key. Check the key and account access."
            if response.status_code >= 400:
                return False, [], f"OpenRouter model lookup failed ({response.status_code}): {self._safe_error(response)}"
            payload = response.json()
            rows = payload.get("data", []) if isinstance(payload, dict) else []
            models = {}
            for row in rows:
                if not isinstance(row, dict) or not self._model_supports_image(row):
                    continue
                model_id = str(row.get("id") or "").strip()
                if model_id:
                    architecture = row.get("architecture") or {}
                    models[model_id] = {
                        "id": model_id,
                        "architecture": {
                            "input_modalities": list(architecture.get("input_modalities") or []),
                            "output_modalities": list(architecture.get("output_modalities") or []),
                        },
                        "supported_parameters": list(row.get("supported_parameters") or []),
                        "reasoning": self._clean_reasoning_metadata(row.get("reasoning")),
                    }
            with self._models_lock:
                self._models_by_id.update(models)
            names = sorted(models, key=str.casefold)
            return True, names, f"Connected to OpenRouter. Found {len(names)} image-capable models."
        except (requests.RequestException, ValueError, TypeError) as error:
            return False, [], f"OpenRouter connection error: {error}"

    def get_model_metadata(self, model: str) -> dict:
        with self._models_lock:
            metadata = self._models_by_id.get(str(model or "").strip(), {})
            return dict(metadata) if isinstance(metadata, dict) else {}

    @staticmethod
    def _clean_reasoning_metadata(value) -> dict:
        """Keep only public reasoning capability flags from the model catalog."""
        if not isinstance(value, dict):
            return {}
        allowed = ("mandatory", "default_enabled", "default_effort", "supported_efforts")
        return {key: value[key] for key in allowed if key in value}

    def restore_selected_model_metadata(self, model: str, metadata: dict) -> None:
        """Restore the small capability record saved for the selected model only."""
        if not model or not isinstance(metadata, dict) or metadata.get("id") != model:
            return
        if not self._model_supports_image(metadata):
            return
        # Older cached catalogs included pricing fields. Keep only the small
        # capability record needed to build compatible requests.
        clean_metadata = {
            "id": model,
            "architecture": {
                "input_modalities": list(
                    (metadata.get("architecture") or {}).get("input_modalities") or []
                ),
                "output_modalities": list(
                    (metadata.get("architecture") or {}).get("output_modalities") or []
                ),
            },
            "supported_parameters": list(metadata.get("supported_parameters") or []),
            "reasoning": self._clean_reasoning_metadata(metadata.get("reasoning")),
        }
        with self._models_lock:
            self._models_by_id[model] = clean_metadata

    def get_persistable_model_metadata(self, model: str) -> dict:
        metadata = self.get_model_metadata(model)
        if not metadata:
            return {}
        return {
            "id": metadata.get("id"),
            "architecture": {
                "input_modalities": list((metadata.get("architecture") or {}).get("input_modalities") or []),
                "output_modalities": list((metadata.get("architecture") or {}).get("output_modalities") or []),
            },
            "supported_parameters": list(metadata.get("supported_parameters") or []),
            "reasoning": self._clean_reasoning_metadata(metadata.get("reasoning")),
        }

    def model_supports_reasoning(self, model: str) -> bool:
        metadata = self.get_model_metadata(model)
        parameters = metadata.get("supported_parameters") or []
        return bool(
            {"reasoning", "reasoning_effort"}.intersection(parameters)
            or metadata.get("reasoning")
        )

    def model_supports_reasoning_summary(self, model: str) -> bool:
        """Whether this model can return an explicit reasoning text field."""
        parameters = self.get_model_metadata(model).get("supported_parameters") or []
        return bool({"reasoning", "reasoning_effort", "include_reasoning"}.intersection(parameters))

    def model_requires_reasoning(self, model: str) -> bool:
        reasoning = self.get_model_metadata(model).get("reasoning") or {}
        if not isinstance(reasoning, dict):
            return False
        efforts = reasoning.get("supported_efforts")
        return bool(reasoning.get("mandatory") or (efforts and "none" not in efforts))

    def execute_translation(
        self,
        image_path: str,
        prompt: str,
        model: str,
        api_key: str = "",
        endpoint_url: str = "",
        token: str = "",
        thinking_level: str = "minimal",
        openrouter_reasoning=None,
        system_prompt: str = "",
        response_mode: str = "translation",
        request_audit=None,
    ) -> TranslationResult:
        api_key = (api_key or "").strip()
        if not api_key:
            return TranslationResult(status=ProviderStatus.ERROR, message="An OpenRouter API key is required.")
        if not str(model or "").strip():
            return TranslationResult(status=ProviderStatus.ERROR, message="Select an OpenRouter model.")

        request_count = 0
        usage = {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0, "request_count": 0}
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        metadata = self.get_model_metadata(model)
        parameters = set(metadata.get("supported_parameters") or [])
        try:
            b64_image = self.encode_image(image_path)
            messages = []
            if system_prompt.strip():
                messages.append({"role": "system", "content": system_prompt})
            user_content = []
            if prompt.strip():
                user_content.append({"type": "text", "text": prompt})
            user_content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{b64_image}"},
            })
            messages.append({"role": "user", "content": user_content})
            payload = {"model": model, "messages": messages, "temperature": 0.2}
            if "response_format" in parameters:
                payload["response_format"] = {"type": "json_object"}

            # Always send the user's reasoning toggle. OpenRouter and the selected
            # model decide the effort level; the client does not force one.
            selected_reasoning = str(openrouter_reasoning or "enabled").strip().lower()
            payload["reasoning"] = {"enabled": selected_reasoning != "disabled"}
            for attempt in range(3):
                request_count += 1
                usage["request_count"] = request_count
                response = post_json_with_audit(
                    requests.post,
                    f"{API_BASE}/chat/completions",
                    request_audit=request_audit,
                    attempt=attempt + 1,
                    headers=headers,
                    json=payload,
                    timeout=120,
                )
                if response.status_code == 429:
                    error_text = self._safe_error(response)
                    if any(term in error_text.lower() for term in ("daily", "per day", "credits", "insufficient_quota")):
                        raise DailyQuotaExceeded(
                            f"OpenRouter quota or credit limit reached: {error_text}", request_count=request_count
                        )
                    if attempt < 2:
                        time.sleep(4 * (attempt + 1))
                        continue
                    return TranslationResult(
                        status=ProviderStatus.SERVER_BUSY, usage=usage,
                        message="OpenRouter rate limit reached (429). Retry later.", raw_error=error_text,
                    )
                if response.status_code == 402:
                    raise DailyQuotaExceeded(
                        f"OpenRouter account credit is insufficient: {self._safe_error(response)}",
                        request_count=request_count,
                    )
                if response.status_code in (500, 502, 503, 504):
                    if attempt < 2:
                        time.sleep(3 * (attempt + 1))
                        continue
                    return TranslationResult(
                        status=ProviderStatus.SERVER_BUSY, usage=usage,
                        message=f"OpenRouter or upstream model is temporarily unavailable ({response.status_code}).",
                        raw_error=self._safe_error(response),
                    )
                if response.status_code >= 400:
                    return TranslationResult(
                        status=ProviderStatus.ERROR, usage=usage,
                        message=f"OpenRouter request failed ({response.status_code}): {self._safe_error(response)}",
                        raw_error=self._safe_error(response),
                    )
                response.raise_for_status()
                result = response.json()
                choices = result.get("choices") or []
                if not choices:
                    return TranslationResult(
                        status=ProviderStatus.ERROR, usage=usage,
                        message="OpenRouter returned no completion choices.", raw_error="choices=[]",
                    )
                choice = choices[0] if isinstance(choices[0], dict) else {}
                message = choice.get("message") or {}
                content = message.get("content", "")
                if isinstance(content, list):
                    content = "\n".join(
                        str(part.get("text", "")) for part in content
                        if isinstance(part, dict) and part.get("type") == "text"
                    )
                if not str(content or "").strip():
                    refusal = str(message.get("refusal") or "").strip()
                    return TranslationResult(
                        status=ProviderStatus.SAFETY_BLOCKED if refusal else ProviderStatus.ERROR,
                        usage=usage,
                        message=refusal or "OpenRouter returned an empty completion.",
                        raw_error=refusal,
                    )
                parsed = self.clean_json_response(str(content))
                entities = self.normalize_result_entities(parsed, response_mode)
                reasoning = "\n\n".join(
                    str(message.get(key) or "").strip()
                    for key in ("reasoning", "reasoning_summary")
                    if isinstance(message.get(key), str) and message.get(key).strip()
                ).strip()

                response_usage = result.get("usage") or {}
                prompt_tokens = response_usage.get("prompt_tokens", 0) or 0
                completion_tokens = response_usage.get("completion_tokens", 0) or 0
                completion_details = response_usage.get("completion_tokens_details") or {}
                prompt_details = response_usage.get("prompt_tokens_details") or {}
                usage = {
                    "prompt_tokens": prompt_tokens,
                    "output_tokens": completion_tokens,
                    "total_tokens": response_usage.get("total_tokens", prompt_tokens + completion_tokens),
                    "request_count": request_count,
                }
                if "reasoning_tokens" in completion_details:
                    usage["thought_tokens"] = completion_details["reasoning_tokens"]
                if "cached_tokens" in prompt_details:
                    usage["cache_tokens"] = prompt_details["cached_tokens"]
                if not entities:
                    return TranslationResult(
                        status=ProviderStatus.EMPTY, bubbles=[], usage=usage,
                        message="No text detected on this page (silent panel).", thinking_summary=reasoning,
                    )
                return TranslationResult(
                    status=ProviderStatus.SUCCESS, bubbles=entities, usage=usage,
                    message=f"Successfully extracted {len(entities)} dialogue(s).",
                    thinking_summary=reasoning,
                )
        except DailyQuotaExceeded:
            raise
        except requests.exceptions.Timeout as error:
            return TranslationResult(
                status=ProviderStatus.SERVER_BUSY, usage=usage,
                message="OpenRouter request timed out. Retry after checking the upstream model status.",
                raw_error=str(error),
            )
        except (requests.RequestException, ValueError, TypeError, KeyError, AttributeError, OSError) as error:
            return TranslationResult(
                status=ProviderStatus.ERROR, usage=usage,
                message=f"OpenRouter request could not be processed: {error}", raw_error=str(error),
            )

        return TranslationResult(status=ProviderStatus.ERROR, usage=usage, message="OpenRouter request ended unexpectedly.")
