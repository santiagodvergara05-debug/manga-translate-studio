"""Optional, content-safe audit trail for outbound provider requests."""

import json
import os
import shutil
import threading
import time
import uuid
import re
from datetime import datetime

from src.utils.i18n import get_user_setting
from src.utils.logger import logger
from src.utils.paths import Paths


_MAX_HISTORY_FILE_BYTES = 2 * 1024 * 1024
_MAX_HISTORY_FILES = 5
_HISTORY_FILE_PATTERN = re.compile(r"^api_requests_(\d{8})(?:_(\d{3,}))?\.json$")


class APIRequestAudit:
    """Collects request events and appends readable JSON records per page request."""

    _write_lock = threading.Lock()
    _event_labels = {
        "api_request": "NEW EVENT: API REQUEST",
        "api_response": "NEW EVENT: API RESPONSE",
        "request_complete": "NEW EVENT: REQUEST COMPLETE",
    }

    @staticmethod
    def _history_filename(date_key: str, part: int) -> str:
        suffix = "" if part == 1 else f"_{part:03d}"
        return f"api_requests_{date_key}{suffix}.json"

    @staticmethod
    def _serialized_history(events: list[dict]) -> bytes:
        return (json.dumps(events, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    @classmethod
    def _fit_single_event(cls, event: dict) -> dict:
        """Keep event metadata when an opt-in content payload exceeds one file."""
        if not isinstance(event, dict):
            return {"event": "unknown", "content_omitted_reason": "invalid legacy event"}
        if len(cls._serialized_history([event])) <= _MAX_HISTORY_FILE_BYTES:
            return event
        reduced = dict(event)
        for key in ("response_body", "thinking_summary_lines", "system_prompt_lines",
                    "user_message_lines"):
            reduced.pop(key, None)
        reduced["content_omitted_reason"] = "event content exceeded the 2 MiB history-file limit"
        return reduced

    @classmethod
    def _write_history_file(cls, path: str, events: list[dict]) -> None:
        payload = cls._serialized_history(events)
        if len(payload) > _MAX_HISTORY_FILE_BYTES:
            raise ValueError("API history chunk exceeds configured size limit")
        temp_path = f"{path}.{uuid.uuid4().hex}.tmp"
        try:
            with open(temp_path, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp_path, path)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    @classmethod
    def _write_bounded_history(cls, date_key: str, log_dir: str,
                               incoming_events: list[dict]) -> None:
        """Merge a day's history, split it into <=2 MiB JSON files, and retain five files."""
        daily_files = []
        for name in os.listdir(log_dir):
            match = _HISTORY_FILE_PATTERN.fullmatch(name)
            if match and match.group(1) == date_key:
                part = int(match.group(2) or 1)
                daily_files.append((part, os.path.join(log_dir, name)))
        daily_files.sort()

        events = []
        for _, path in daily_files:
            events.extend(cls._read_existing_events(path))
        events.extend(incoming_events)

        chunks = []
        current = []
        for event in events:
            event = cls._fit_single_event(event)
            candidate = current + [event]
            if current and len(cls._serialized_history(candidate)) > _MAX_HISTORY_FILE_BYTES:
                chunks.append(current)
                current = [event]
            else:
                current = candidate
        if current or not chunks:
            chunks.append(current)

        new_paths = []
        for part, chunk in enumerate(chunks, start=1):
            path = os.path.join(log_dir, cls._history_filename(date_key, part))
            cls._write_history_file(path, chunk)
            new_paths.append(path)

        # Remove obsolete parts only after every replacement chunk is safely written.
        retained_daily = {os.path.abspath(path) for path in new_paths}
        for _, old_path in daily_files:
            if os.path.abspath(old_path) not in retained_daily and os.path.exists(old_path):
                os.remove(old_path)

        all_history = []
        for name in os.listdir(log_dir):
            match = _HISTORY_FILE_PATTERN.fullmatch(name)
            if match:
                all_history.append((match.group(1), int(match.group(2) or 1),
                                    os.path.join(log_dir, name)))
        all_history.sort(reverse=True)
        for _, _, old_path in all_history[_MAX_HISTORY_FILES:]:
            os.remove(old_path)

    def __init__(self, provider: str, model: str, image_path: str, response_mode: str,
                 system_prompt: str, user_prompt: str, thinking_level: str = ""):
        self.request_id = uuid.uuid4().hex
        self.provider = str(provider)
        self.model = str(model)
        self.image_name = os.path.basename(image_path or "")
        self.response_mode = str(response_mode)
        self.thinking_level = str(thinking_level or "").strip().lower()
        self.created_at = datetime.now().astimezone()
        full_history = get_user_setting("api_request_full_history", None)
        if full_history is None:
            full_history = all(bool(get_user_setting(key, default)) for key, default in (
                ("api_request_logging", False),
                ("api_request_log_request_events", True),
                ("api_request_log_content", False),
            ))
        self.include_content = bool(full_history)
        self.include_request_events = bool(full_history)
        self.system_prompt = system_prompt if self.include_content else ""
        self.user_prompt = user_prompt if self.include_content else ""
        self._pending_events = []
        self._write_failed = False

    @classmethod
    def create_if_enabled(cls, **request_data):
        enabled = get_user_setting("api_request_full_history", None)
        if enabled is None:
            enabled = all(bool(get_user_setting(key, default)) for key, default in (
                ("api_request_logging", False),
                ("api_request_log_request_events", True),
                ("api_request_log_content", False),
            ))
        if not bool(enabled):
            return None
        return cls(**request_data)

    def _base_record(self, event: str) -> dict:
        record = {
            "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
            "event": event,
            "event_label": self._event_labels.get(event, "NEW EVENT"),
            "request_id": self.request_id,
            "provider": self.provider,
            "model": self.model,
            "page": self.image_name,
            "mode": self.response_mode,
        }
        if self.provider.lower() == "gemini" and self.thinking_level:
            record["thinking_level"] = self.thinking_level
        elif self.provider.lower() == "openrouter" and self.thinking_level:
            record["reasoning_effort"] = self.thinking_level
        return record

    @staticmethod
    def _preserve_unreadable_history(log_path: str) -> str:
        """Keep an unreadable previous history before starting a fresh JSON array."""
        stamp = datetime.now().strftime("%H%M%S")
        backup_path = f"{log_path}.unreadable-{stamp}-{uuid.uuid4().hex[:8]}.bak"
        shutil.copy2(log_path, backup_path)
        return backup_path

    @classmethod
    def _read_existing_events(cls, log_path: str) -> list[dict]:
        with open(log_path, "r", encoding="utf-8") as stream:
            contents = stream.read()
        try:
            events = json.loads(contents)
            if isinstance(events, list):
                return events
        except json.JSONDecodeError:
            pass

        # Earlier builds wrote one JSON object per line to this same daily path.
        nonempty_lines = [line for line in contents.splitlines() if line.strip()]
        if nonempty_lines:
            try:
                legacy_events = [json.loads(line) for line in nonempty_lines]
                if all(isinstance(event, dict) for event in legacy_events):
                    backup_path = cls._preserve_unreadable_history(log_path)
                    logger.info(
                        "[API REQUEST LOG] Migrated line-based history; original preserved as %s.",
                        os.path.basename(backup_path),
                    )
                    return legacy_events
            except json.JSONDecodeError:
                pass

        backup_path = cls._preserve_unreadable_history(log_path)
        logger.warning(
            "[API REQUEST LOG] Existing history was invalid JSON; preserved as %s and starting a new history.",
            os.path.basename(backup_path),
        )
        return []

    @staticmethod
    def _multiline_values_as_lines(value):
        """Represent embedded newlines as readable arrays while keeping JSON valid."""
        if isinstance(value, str):
            normalized = value.replace("\r\n", "\n").replace("\r", "\n")
            if "\n" in normalized:
                return normalized.split("\n")
            return value
        if isinstance(value, dict):
            return {
                key: APIRequestAudit._multiline_values_as_lines(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [APIRequestAudit._multiline_values_as_lines(item) for item in value]
        return value

    @staticmethod
    def _text_as_lines(value: str) -> list[str]:
        normalized = str(value).replace("\r\n", "\n").replace("\r", "\n")
        return normalized.split("\n")

    @staticmethod
    def _reported_thought_tokens(response_body):
        if not isinstance(response_body, dict):
            return None
        usage = response_body.get("usageMetadata")
        if not isinstance(usage, dict) or "thoughtsTokenCount" not in usage:
            return None
        try:
            return max(0, int(usage["thoughtsTokenCount"]))
        except (TypeError, ValueError, OverflowError):
            return None

    @classmethod
    def _thinking_summary_lines(cls, response_body):
        thought_tokens = cls._reported_thought_tokens(response_body)
        if thought_tokens is None or thought_tokens <= 0:
            return None
        candidates = response_body.get("candidates", [])
        if not isinstance(candidates, list):
            return None
        summaries = []
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            content = candidate.get("content", {})
            parts = content.get("parts", []) if isinstance(content, dict) else []
            if not isinstance(parts, list):
                continue
            for part in parts:
                if not isinstance(part, dict) or part.get("thought") is not True:
                    continue
                text = part.get("text")
                if isinstance(text, str) and text.strip():
                    summaries.append(text.strip())
        if not summaries:
            return None
        return cls._text_as_lines("\n\n".join(summaries))

    def _queue_event(self, record: dict):
        self._pending_events.append(record)

    def _flush_events(self):
        if not self._pending_events:
            return
        try:
            Paths.initialize()
            date_key = self.created_at.strftime('%Y%m%d')
            with self._write_lock:
                self._write_bounded_history(date_key, Paths.LOGS, self._pending_events)
                self._pending_events.clear()
        except Exception as exc:
            if not self._write_failed:
                self._write_failed = True
                logger.warning("[API REQUEST LOG] Could not write request history (%s).", type(exc).__name__)

    def record_request(self, attempt: int):
        """Queue the text portion of one outbound attempt before sending it."""
        if not self.include_request_events:
            return
        record = self._base_record("api_request")
        record.update({
            "attempt": int(attempt),
            "method": "POST",
            "image_attached": bool(self.image_name),
        })
        if self.include_content:
            record["system_prompt_lines"] = self._text_as_lines(self.system_prompt)
            record["user_message_lines"] = self._text_as_lines(self.user_prompt)
        self._queue_event(record)

    def record_response(self, attempt: int, elapsed_ms: int, status_code=None,
                        response_body=None, error_type: str = ""):
        """Queue one HTTP response or transport failure for an attempt."""
        record = self._base_record("api_response")
        record.update({
            "attempt": int(attempt),
            "duration_ms": max(0, int(elapsed_ms)),
            "http_status": status_code,
            "outcome": "transport_error" if error_type else (
                "http_response" if status_code is not None else "unknown"
            ),
        })
        if error_type:
            record["error_type"] = str(error_type)
        thought_tokens = self._reported_thought_tokens(response_body)
        if thought_tokens is not None:
            record["thought_tokens"] = thought_tokens
        if self.include_content and response_body is not None:
            thinking_summary_lines = self._thinking_summary_lines(response_body)
            if thinking_summary_lines:
                record["thinking_summary_lines"] = thinking_summary_lines
            record["response_body"] = self._multiline_values_as_lines(response_body)
            record["response_body_format"] = (
                "json" if isinstance(response_body, (dict, list, int, float, bool)) else "text"
            )
            record["multiline_values_are_line_arrays"] = True
        self._queue_event(record)

    def record_completion(self, status: str, usage: dict = None, error_type: str = ""):
        safe_usage = usage or {}
        reported_thought_tokens = safe_usage.get("thought_tokens")
        if reported_thought_tokens is not None:
            for pending in reversed(self._pending_events):
                if pending.get("event") == "api_response":
                    try:
                        pending["thought_tokens"] = max(0, int(reported_thought_tokens))
                    except (TypeError, ValueError, OverflowError):
                        pass
                    break
        if self.include_request_events:
            record = self._base_record("request_complete")
            record["status"] = str(status)
            for key in ("prompt_tokens", "output_tokens", "thought_tokens", "total_tokens",
                        "request_count", "cache_tokens"):
                if key in safe_usage:
                    record[key] = safe_usage[key]
            if error_type:
                record["error_type"] = str(error_type)
            self._queue_event(record)
        self._flush_events()

    def release(self) -> None:
        """Drop prompt/response content as soon as this request audit is complete."""
        self._pending_events.clear()
        self.system_prompt = ""
        self.user_prompt = ""


def post_json_with_audit(post_method, url: str, *, request_audit=None,
                         attempt: int = 1, **kwargs):
    """Send one JSON request and record its request/response exchange if enabled."""
    started = time.perf_counter()
    if request_audit is not None:
        request_audit.record_request(attempt)
    try:
        response = post_method(url, **kwargs)
    except Exception as exc:
        if request_audit is not None:
            request_audit.record_response(
                attempt, (time.perf_counter() - started) * 1000,
                error_type=type(exc).__name__,
            )
        raise
    if request_audit is not None:
        response_body = None
        if request_audit.include_content:
            try:
                response_body = response.text
                try:
                    response_body = json.loads(response_body)
                except (TypeError, ValueError):
                    pass
            except Exception:
                response_body = "<response body could not be decoded>"
        request_audit.record_response(
            attempt, (time.perf_counter() - started) * 1000,
            status_code=getattr(response, "status_code", None),
            response_body=response_body,
        )
    return response
