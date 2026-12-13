"""Provider usage history and Gemini's local RPD meter."""

from __future__ import annotations

import json
import os
import tempfile
import threading
from datetime import date, datetime, timedelta, timezone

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
        self.rpd_path = os.path.join(Paths.CACHE, "gemini_rpd.json")
        self._legacy_tables_path = os.path.join(Paths.CACHE, "pricing_tables.json")
        # UI refreshes query the same files repeatedly. Keep parsed JSON in memory
        # and reload only when another operation changes the file on disk.
        self._json_cache: dict[str, tuple[tuple[int, int], object]] = {}
        self._migrate_legacy_tables()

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
        except (FileNotFoundError, OSError, json.JSONDecodeError):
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

    def _migrate_legacy_tables(self):
        """Keep Gemini RPD settings, then remove the obsolete price-table JSON."""
        if not os.path.isfile(self._legacy_tables_path):
            return
        try:
            with open(self._legacy_tables_path, "r", encoding="utf-8") as stream:
                legacy = json.load(stream)
            if not isinstance(legacy, dict):
                return
            if not os.path.exists(self.rpd_path):
                tracking = legacy.get("rpd_tracking", {})
                if isinstance(tracking, dict):
                    self._atomic_json_write(self.rpd_path, {"version": 1, "profiles": tracking})
            os.remove(self._legacy_tables_path)
        except (OSError, json.JSONDecodeError):
            # Preserve an unreadable legacy file rather than risk losing RPD data.
            return

    def load_rpd_tracking(self) -> dict:
        data = self._read_cached_json(self.rpd_path, {})
        profiles = data.get("profiles", {}) if isinstance(data, dict) else {}
        return profiles if isinstance(profiles, dict) else {}

    def save_rpd_tracking(self, profiles: dict):
        with self._lock:
            self._atomic_json_write(self.rpd_path, {"version": 1, "profiles": profiles})
            self._json_cache.pop(self.rpd_path, None)

    def get_gemini_rpd(self, connection_profile_id: str, model: str) -> dict:
        """Return the configured daily cap and current manual/app usage for this connection/model."""
        today = self.pacific_today().isoformat()
        profiles = self.load_rpd_tracking()
        profile = profiles.get(connection_profile_id or "legacy", {}) if isinstance(profiles, dict) else {}
        state = profile.get(model, {}) if isinstance(profile, dict) else {}
        if not isinstance(state, dict):
            state = {}
        return {
            "limit": self._nonnegative_int(state.get("limit")),
            "used": self._nonnegative_int(state.get("used")) if state.get("date") == today else 0,
            "date": today,
        }

    @staticmethod
    def _nonnegative_int(value) -> int:
        try:
            return max(0, int(value or 0))
        except (TypeError, ValueError):
            return 0

    def set_gemini_rpd(self, connection_profile_id: str, model: str, limit: int, used: int):
        limit = int(limit)
        used = int(used)
        if limit < 0 or used < 0:
            raise ValueError("RPD values cannot be negative.")
        with self._lock:
            profiles = self.load_rpd_tracking()
            profile = profiles.setdefault(connection_profile_id or "legacy", {})
            profile[model] = {"limit": limit, "used": used, "date": self.pacific_today().isoformat()}
            self.save_rpd_tracking(profiles)

    def _increment_gemini_rpd_locked(self, connection_profile_id: str, model: str, requests: int):
        if requests <= 0 or not model:
            return
        today = self.pacific_today().isoformat()
        profiles = self.load_rpd_tracking()
        profile = profiles.setdefault(connection_profile_id or "legacy", {})
        state = profile.get(model, {})
        if not isinstance(state, dict):
            state = {}
        used = self._nonnegative_int(state.get("used")) if state.get("date") == today else 0
        profile[model] = {
            "limit": self._nonnegative_int(state.get("limit")),
            "used": used + requests,
            "date": today,
        }
        self.save_rpd_tracking(profiles)

    def record_usage(self, provider: str, model: str, usage: dict, connection_profile_id: str = "") -> None:
        usage = usage or {}
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "provider": provider.lower(),
            "connection_profile_id": connection_profile_id or "legacy",
            "model": model,
            "requests": max(1, int(usage.get("request_count", 1) or 1)),
            "input_tokens": max(0, int(usage.get("prompt_tokens", 0) or 0)),
            "cached_input_tokens": max(0, int(usage.get("cache_tokens", 0) or 0)),
            "cache_reported": "cache_tokens" in usage,
            "output_tokens": max(0, int(usage.get("output_tokens", 0) or 0)),
            "thinking_tokens": max(0, int(usage.get("thought_tokens", 0) or 0)),
            "thinking_reported": "thought_tokens" in usage,
        }
        with self._lock:
            history = self.load_history()
            history.append(event)
            history = history[-MAX_USAGE_HISTORY_RECORDS:]
            self._atomic_json_write(self.history_path, history)
            stat = os.stat(self.history_path)
            self._json_cache[self.history_path] = (
                (stat.st_mtime_ns, stat.st_size), history
            )
            if provider.lower() == "gemini":
                self._increment_gemini_rpd_locked(
                    connection_profile_id or "legacy", model, event["requests"]
                )

    def load_history(self) -> list[dict]:
        """Return clean, newest-first-capped usage records without legacy cost fields."""
        with self._lock:
            data = self._read_cached_json(self.history_path, [])
            if not isinstance(data, list):
                return []
            cleaned = [
                {key: row[key] for key in HISTORY_FIELDS if key in row}
                for row in data if isinstance(row, dict)
            ][-MAX_USAGE_HISTORY_RECORDS:]
            if cleaned != data:
                self._atomic_json_write(self.history_path, cleaned)
                stat = os.stat(self.history_path)
                self._json_cache[self.history_path] = ((stat.st_mtime_ns, stat.st_size), cleaned)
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
