"""Local IPC protocol shared conceptually with Manga Cleaner Studio."""

import hashlib
import hmac
import json
import time
import uuid

PROTOCOL_VERSION = 1
ENDPOINT_NAME = "manga-cleaner-studio-bridge-v1"
SOURCE_APP = "Manga Translate Studio"
ACTION = "import_translation_script"
FORMAT = "manga_cleaner_txt"
MAX_MESSAGE_BYTES = 5 * 1024 * 1024

# Static shared key is an application-level filter, not protection from a
# hostile local process that can inspect either executable.
_SIGNING_KEY = bytes.fromhex(
    "8aa6ec427867374e10fe43f20eee1d6804cc8a267c95afca4357bac203cd0f44"
)


def _canonical_bytes(message: dict) -> bytes:
    unsigned = {key: value for key, value in message.items() if key != "signature"}
    return json.dumps(
        unsigned, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def sign_message(message: dict) -> dict:
    signed = dict(message)
    signed["signature"] = hmac.new(
        _SIGNING_KEY, _canonical_bytes(signed), hashlib.sha256
    ).hexdigest()
    return signed


def create_import_message(script: str, series: str, chapter: str, suggested_name: str) -> dict:
    return sign_message({
        "source_app": SOURCE_APP,
        "action": ACTION,
        "format": FORMAT,
        "protocol": PROTOCOL_VERSION,
        "request_id": str(uuid.uuid4()),
        "created_at": int(time.time()),
        "series": series,
        "chapter": chapter,
        "suggested_name": suggested_name,
        "script": script,
    })
