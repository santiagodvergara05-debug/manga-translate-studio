import re
import json
import base64
from io import BytesIO
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from PIL import Image

VALID_TYPES = {"bubble", "narration", "sfx", "outside"}
DEFAULT_IMAGE_WIDTH = 1100
IGNORE_PATTERNS = re.compile(
    r"kakao\s*webtoon|tapas|webtoon\s*studio|scanlation|discord|https?://|www\.",
    re.IGNORECASE
)


class ProviderStatus(Enum):
    SUCCESS = auto()          # Dialogues extracted and translated
    EMPTY = auto()            # HTTP 200 OK but page is silent (no text)
    SAFETY_BLOCKED = auto()   # Content moderation filter triggered
    SERVER_BUSY = auto()      # Temporary overload (503 / 429 / Read Timeout)
    QUOTA_EXHAUSTED = auto()  # Daily quota exhausted (RPD)
    ERROR = auto()            # Unrecoverable error / Bad Request


@dataclass
class TranslationResult:
    status: ProviderStatus
    bubbles: list[dict] = field(default_factory=list)
    usage: dict = field(default_factory=lambda: {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0})
    message: str = ""
    raw_error: str = ""
    debug_response: dict = field(default_factory=dict, repr=False)
    thinking_summary: str = field(default="", repr=False)


class DailyQuotaExceeded(Exception):
    """Raised when an API provider completely exhausts its daily request limit (RPD)."""
    def __init__(self, message: str, request_count: int = 1, *, rpd_request_count: int | None = None):
        super().__init__(message)
        self.request_count = max(1, int(request_count))
        self.rpd_request_count = rpd_request_count


class BaseAIProvider(ABC):
    """Abstract base class for all AI vision translation providers."""

    # UI schema configuration for dynamic rendering in TranslatorPanel
    display_name: str = "Unknown Provider"
    requires_endpoint: bool = False
    has_lan_mode: bool = False
    is_primary_secret: bool = True
    primary_placeholder: str = "Enter API Key..."
    secondary_placeholder: str = "Enter Cloud Token..."
    default_endpoint: str = ""
    default_models: list[str] = []

    def __init__(self, provider_id: str):
        self.provider_id = provider_id

    @abstractmethod
    def test_and_fetch_models(self, key_or_url: str, auth_token: str = "") -> tuple[bool, list[str], str]:
        """Validates connection and returns available vision-compatible models."""
        pass

    @abstractmethod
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
        """Sends multimodal payload and returns standardized TranslationResult."""
        pass

    @staticmethod
    def image_payload_size(
        width: int, height: int, target_w: int = DEFAULT_IMAGE_WIDTH
    ) -> tuple[int, int]:
        """Return the dimensions used by the JPEG encoder."""
        if width <= target_w:
            return width, height
        return target_w, max(1, int(height * (target_w / width)))

    @staticmethod
    def encode_image(image_path: str, target_w: int = DEFAULT_IMAGE_WIDTH, quality: int = 85) -> str:
        """Scales image in memory and encodes it to a base64 JPEG string."""
        with Image.open(image_path) as img:
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            payload_size = BaseAIProvider.image_payload_size(*img.size, target_w=target_w)
            if payload_size != img.size:
                img = img.resize(payload_size, Image.Resampling.LANCZOS)
            buffered = BytesIO()
            img.save(buffered, format="JPEG", quality=quality)
            return base64.b64encode(buffered.getvalue()).decode("utf-8")

    @staticmethod
    def clean_json_response(raw_text: str) -> dict:
        """Extracts and parses valid JSON from LLM response text."""
        text = raw_text.strip()
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if match:
            text = match.group(1)
        else:
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                text = text[start:end + 1]

        data = json.loads(text)
        if isinstance(data, list):
            data = {"bubbles": data}
        return data

    @staticmethod
    def normalize_bubbles(data: dict) -> list[dict]:
        """Validates and standardizes extracted dialogue entries."""
        raw_bubbles = data.get("bubbles", [])
        if not isinstance(raw_bubbles, list):
            return []

        cleaned = []
        for b in raw_bubbles:
            if not isinstance(b, dict):
                continue
            original = str(b.get("original", "")).strip()

            if not re.search(r"\w", original) or IGNORE_PATTERNS.search(original):
                continue

            b_type = str(b.get("type", "bubble")).lower()
            b["type"] = b_type if b_type in VALID_TYPES else "bubble"
            b["original"] = original

            for k in ("direct", "formal", "aggressive", "natural"):
                if k in b and b[k]:
                    b[k] = " ".join(str(b[k]).split())

            # Suppress variants that repeat the direct translation verbatim.
            direct_norm = " ".join(str(b.get("direct", "")).split()).casefold()
            if direct_norm:
                for k in ("formal", "aggressive", "natural"):
                    if b.get(k) and b[k].casefold() == direct_norm:
                        b[k] = ""

            sfx_meaning = b.get("sfx_meaning")
            if b_type == "sfx" and isinstance(sfx_meaning, str) and sfx_meaning.strip():
                b["sfx_meaning"] = " ".join(sfx_meaning.split())
            else:
                b.pop("sfx_meaning", None)

            cleaned.append(b)

        for idx, b in enumerate(cleaned, start=1):
            b["id"] = idx

        return cleaned

    @staticmethod
    def normalize_extraction_entities(data: dict) -> list[dict]:
        """Validate transcription-only entities while preserving source text verbatim."""
        if not isinstance(data, dict) or set(data) != {"entities"}:
            raise ValueError("Extraction response must contain only an 'entities' array.")
        entities = data["entities"]
        if not isinstance(entities, list):
            raise ValueError("Extraction response 'entities' must be an array.")

        normalized = []
        for index, entity in enumerate(entities, start=1):
            if not isinstance(entity, dict) or set(entity) != {"type", "original"}:
                raise ValueError(f"Extraction entity {index} must contain only type and original.")
            entity_type = entity["type"]
            original = entity["original"]
            if not isinstance(entity_type, str) or entity_type not in {"bubble", "narration", "sfx"}:
                raise ValueError(f"Extraction entity {index} has an unsupported type.")
            if not isinstance(original, str) or not original.strip():
                raise ValueError(f"Extraction entity {index} has no source text.")
            normalized.append({"order": index, "type": entity_type, "original": original})
        return normalized

    @staticmethod
    def normalize_result_entities(data: dict, response_mode: str) -> list[dict]:
        """Select the strict response normalizer for the requested workflow."""
        if response_mode == "translation":
            return BaseAIProvider.normalize_bubbles(data)
        if response_mode == "extraction":
            return BaseAIProvider.normalize_extraction_entities(data)
        raise ValueError(f"Unsupported response mode: {response_mode!r}")


class ProviderScaffold(BaseAIProvider):
    """Concrete placeholder for providers listed before their API integration exists.

    Subclasses declare provider metadata only. They deliberately make no network
    calls; maintainers should replace these methods when implementing an API.
    """

    is_available = False
    default_models: list[str] = []

    def test_and_fetch_models(self, key_or_url: str, auth_token: str = "") -> tuple[bool, list[str], str]:
        return False, [], f"{self.display_name} is not available yet. See Help > Providers & Contribution for details."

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
    ) -> TranslationResult:
        return TranslationResult(
            status=ProviderStatus.ERROR,
            message=f"{self.display_name} is not available yet. See Help > Providers & Contribution for details.",
            raw_error="Provider integration scaffold has no request implementation.",
        )
