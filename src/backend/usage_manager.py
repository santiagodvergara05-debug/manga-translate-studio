"""Provider usage history and Gemini's local RPD meter."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import date, datetime, timedelta, timezone

from src.backend.credential_manager import CredentialManager
from src.utils.logger import logger
from src.utils.paths import Paths


MAX_USAGE_HISTORY_RECORDS = 5_000
HISTORY_FIELDS = {
    "timestamp", "provider", "connection_profile_id", "model", "requests",
    "input_tokens", "cached_input_tokens", "cache_reported", "output_tokens",
    "thinking_tokens", "thinking_reported",
}


class UsageManager:
    """Stores provider-reported usage history and the local Gemini RPD meter."""

    _lock = threading.RLock()

    def __init__(self):
        self.history_path = os.path.join(Paths.CACHE, "usage_history.json")
        self._json_cache: dict[str, tuple[tuple[int, int], object]] = {}

    def _read_cached_json(self, path: str, default):
        """Read JSON once per on-disk version, using mtime and size for invalidation."""
        try:
            stat = os.stat(path)
            signature = (stat.st_mtime_ns, stat.st_size)
            cached = self._json_cache.get(path)
            if cached and cached[0] == signature:
                return cached[1]
            with open(path, "r", encoding="utf-8") as stream:
                data = json.load(stream)
            self._json_cache[path] = (signature, data)
            return data
        except (OSError, ValueError):
            self._json_cache.pop(path, None)
            return default

    @staticmethod
    def _atomic_json_write(path: str, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, temporary_path = tempfile.mkstemp(prefix="mts_usage_", suffix=".json", dir=os.path.dirname(path))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
            os.replace(temporary_path, path)
        finally:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)

    def get_gemini_rpd(self, connection_profile_id: str, model: str) -> dict:
        """Return the configured daily cap and current manual/app usage for this connection/model."""
        try:
            state = CredentialManager.access_gemini_rpd(connection_profile_id, model)
        except (OSError, ValueError):
            state = {}
        return self._current_rpd(state)

    def _current_rpd(self, state: dict) -> dict:
        today = self.pacific_today().isoformat()
        return {
            "limit": self._nonnegative_int(state.get("limit")),
            "used": self._nonnegative_int(state.get("used")) if state.get("date") == today else 0,
            "date": today,
        }

    @staticmethod
    def _nonnegative_int(value) -> int:
        try:
            return max(0, int(value or 0))
        except (TypeError, ValueError, OverflowError):
            return 0

    def set_gemini_rpd(
        self, connection_profile_id: str, model: str, limit: int | None, used: int | None
    ):
        if any(value is not None and value < 0 for value in (limit, used)):
            raise ValueError("RPD values cannot be negative.")

        def update(state):
            current = self._current_rpd(state)
            if limit is not None:
                current["limit"] = limit
            if used is not None:
                current["used"] = used
            return current

        return CredentialManager.access_gemini_rpd(connection_profile_id, model, update)

    def _increment_gemini_rpd(self, connection_profile_id: str, model: str, requests: int):
        if requests <= 0 or not model:
            return

        def increment(state):
            current = self._current_rpd(state)
            current["used"] += requests
            return current

        CredentialManager.access_gemini_rpd(connection_profile_id, model, increment)

    def record_usage(self, provider: str, model: str, usage: dict, connection_profile_id: str = "") -> None:
        usage = usage or {}
        provider_id = provider.lower()
        profile_id = connection_profile_id or "legacy"
        requests = max(1, self._nonnegative_int(usage.get("request_count")))
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "provider": provider_id,
            "connection_profile_id": profile_id,
            "model": model,
            "requests": requests,
            "input_tokens": self._nonnegative_int(usage.get("prompt_tokens")),
            "cached_input_tokens": self._nonnegative_int(usage.get("cache_tokens")),
            "cache_reported": "cache_tokens" in usage,
            "output_tokens": self._nonnegative_int(usage.get("output_tokens")),
            "thinking_tokens": self._nonnegative_int(usage.get("thought_tokens")),
            "thinking_reported": "thought_tokens" in usage,
        }
        with self._lock:
            try:
                history = self.load_history()
                history.append(event)
                self._write_history(history[-MAX_USAGE_HISTORY_RECORDS:])
            except OSError as error:
                logger.warning("[USAGE] Could not save usage history: %s", error)
            if provider_id == "gemini":
                try:
                    responses = self._nonnegative_int(usage.get("rpd_request_count"))
                    self._increment_gemini_rpd(profile_id, model, responses)
                except (OSError, ValueError) as error:
                    logger.warning("[USAGE] Could not update Gemini RPD: %s", error)

    def _write_history(self, history: list[dict]):
        self._atomic_json_write(self.history_path, history)
        stat = os.stat(self.history_path)
        self._json_cache[self.history_path] = ((stat.st_mtime_ns, stat.st_size), history)

    def load_history(self) -> list[dict]:
        """Return the most recent usage records in chronological order."""
        with self._lock:
            data = self._read_cached_json(self.history_path, [])
            if not isinstance(data, list):
                return []
            cleaned = [
                {key: row[key] for key in HISTORY_FIELDS if key in row}
                for row in data if isinstance(row, dict)
            ][-MAX_USAGE_HISTORY_RECORDS:]
            if cleaned != data:
                self._write_history(cleaned)
            return cleaned

    def clear_history(self):
        """Delete usage records without changing Gemini RPD counters."""
        with self._lock:
            self._atomic_json_write(self.history_path, [])
            self._json_cache.pop(self.history_path, None)

    @staticmethod
    def pacific_today(now: datetime | None = None) -> date:
        now = now or datetime.now(timezone.utc)
        try:
            from zoneinfo import ZoneInfo
            return now.astimezone(ZoneInfo("America/Los_Angeles")).date()
        except Exception:
            year = now.year
            march_first = date(year, 3, 1)
            march_second_sunday = 1 + ((6 - march_first.weekday()) % 7) + 7
            november_first = date(year, 11, 1)
            november_first_sunday = 1 + ((6 - november_first.weekday()) % 7)
            dst_start = datetime(year, 3, march_second_sunday, 10, tzinfo=timezone.utc)
            dst_end = datetime(year, 11, november_first_sunday, 9, tzinfo=timezone.utc)
            offset = -7 if dst_start <= now < dst_end else -8
            return (now + timedelta(hours=offset)).date()
