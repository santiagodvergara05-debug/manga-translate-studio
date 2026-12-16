import os
import json
import copy
import tempfile
import threading
from uuid import uuid4
from src.utils.paths import Paths
from src.utils.logger import logger


def _deep_merge(source: dict, destination: dict) -> dict:
    """
    Recursively merges source dict into destination dict.
    
    Prevents nested configuration dictionaries (such as provider keys,
    endpoints, and model lists) from being overwritten by shallow updates.
    """
    for key, value in source.items():
        if isinstance(value, dict) and key in destination and isinstance(destination[key], dict):
            _deep_merge(value, destination[key])
        else:
            destination[key] = copy.deepcopy(value)
    return destination


class CredentialManager:
    """
    Manages persistent session credentials, provider configuration, 
    and serialization for api_config.json.
    """

    _config_lock = threading.RLock()
    _gemini_rpd_key = "gemini_rpd"

    def __init__(self):
        self.config_path = os.path.join(Paths.CACHE, "api_config.json")
        self.default_config = {
            "provider": "Gemini",
            "mode": "Manhwa",
            "src_lang": "English",
            "tgt_lang": "Spanish (Neutral)",
            "request_pacing": "low",
            "gemini": {
                "key": "",
                "model": "gemini-3.1-flash-lite",
                "thinking_level": "minimal",
            },
            "ollama": {
                "lan_mode": True,
                "url": "http://localhost:11434",
                "token": "",
                "model": "",
                "ollama_thinking": None,
                "ollama_thinking_model": "",
            },
            "openrouter": {
                "key": "",
                "model": "",
                "openrouter_reasoning": None,
                "openrouter_reasoning_model": "",
            },
            "connection_profiles": {},
            "active_connection_profile_id": "",
            "model_catalogs": {
                "gemini": ["gemini-3.1-flash-lite", "gemini-1.5-flash", "gemini-1.5-pro"],
                "ollama": {"local": [], "cloud": []},
                "openrouter": [],
            },
        }
        self.data = self.load()
        changed = self._ensure_model_catalogs()
        changed = self._ensure_connection_profiles() or changed
        if changed:
            self.save()

    def _ensure_model_catalogs(self) -> bool:
        """Migrate duplicated per-profile model lists into shared provider catalogs."""
        saved_catalogs = self.data.get("model_catalogs")
        catalogs = copy.deepcopy(saved_catalogs) if isinstance(saved_catalogs, dict) else {}
        if not isinstance(catalogs.get("gemini"), list):
            catalogs["gemini"] = []
        if not isinstance(catalogs.get("openrouter"), list):
            catalogs["openrouter"] = []
        ollama_catalog = catalogs.get("ollama")
        if not isinstance(ollama_catalog, dict):
            ollama_catalog = {"local": [], "cloud": []}
        if not isinstance(ollama_catalog.get("local"), list):
            ollama_catalog["local"] = []
        if not isinstance(ollama_catalog.get("cloud"), list):
            ollama_catalog["cloud"] = []
        catalogs["ollama"] = ollama_catalog
        changed = saved_catalogs != catalogs

        def migrate_list(provider, credentials):
            if not isinstance(credentials, dict):
                return False
            if "models_list" not in credentials:
                return False
            models = credentials.pop("models_list")
            if provider == "ollama":
                lane = "local" if credentials.get("lan_mode", True) else "cloud"
                target = ollama_catalog[lane]
            else:
                target = catalogs.get(provider)
            if isinstance(target, list) and isinstance(models, list):
                seen = {item for item in target if isinstance(item, str)}
                for model in models:
                    name = str(model).strip()
                    if name and name not in seen:
                        seen.add(name)
                        target.append(name)
            return True

        for provider_id in ("gemini", "ollama", "openrouter"):
            changed = migrate_list(provider_id, self.data.get(provider_id)) or changed
        profiles = self.data.get("connection_profiles")
        if isinstance(profiles, dict):
            for profile in profiles.values():
                if isinstance(profile, dict):
                    provider = str(profile.get("provider", "")).lower()
                    changed = migrate_list(provider, profile.get("credentials")) or changed

        self.data["model_catalogs"] = catalogs
        return changed

    def get_model_catalogs(self) -> dict:
        return copy.deepcopy(self.data.get("model_catalogs", {}))

    def _ensure_connection_profiles(self) -> bool:
        """Migrate the current per-provider settings into selectable connection profiles."""
        saved_profiles = self.data.get("connection_profiles")
        profiles = {}
        if isinstance(saved_profiles, dict):
            profiles = {
                key: profile for key, profile in saved_profiles.items()
                if isinstance(profile, dict)
                and isinstance(profile.get("provider"), str)
                and profile["provider"].strip()
                and isinstance(profile.get("credentials"), dict)
            }
        changed = profiles != saved_profiles
        if not profiles:
            current_provider = str(self.data.get("provider", "gemini")).lower()
            for provider_id, credentials in self.data.items():
                if provider_id in {
                    "provider", "mode", "src_lang", "tgt_lang",
                    "connection_profiles", "active_connection_profile_id",
                } or not isinstance(credentials, dict):
                    continue
                if not any(
                    credentials.get(field)
                    for field in ("key", "token", "url", "model", "models_list")
                ):
                    continue
                name = f"{provider_id.title()} (current)"
                profile_id = f"legacy-{provider_id}"
                profiles[profile_id] = {
                    "name": name,
                    "provider": provider_id.lower(),
                    "credentials": copy.deepcopy(credentials),
                }
            if not profiles:
                provider_id = current_provider
                credentials = copy.deepcopy(self.data.get(provider_id, {}))
                profile_id = f"legacy-{provider_id}"
                profiles[profile_id] = {
                    "name": f"{provider_id.title()} (current)",
                    "provider": provider_id,
                    "credentials": credentials,
                }
            changed = True
        self.data["connection_profiles"] = profiles

        active_id = self.data.get("active_connection_profile_id")
        current_provider = str(self.data.get("provider", "gemini")).lower()
        if not isinstance(active_id, str) or active_id not in profiles:
            active_id = next(
                (key for key, profile in profiles.items()
                 if profile["provider"].strip().lower() == current_provider),
                next(iter(profiles)),
            )
            changed = True
        if active_id is not None:
            profile = profiles[active_id]
            provider_id = str(profile.get("provider", current_provider)).lower()
            credentials = profile.get("credentials", {})
            self.data["active_connection_profile_id"] = active_id
            self.data["provider"] = provider_id
            if isinstance(credentials, dict):
                if "usage_profile" in credentials:
                    credentials.pop("usage_profile", None)
                    changed = True
                if self.data.get(provider_id) != credentials:
                    changed = True
                self.data[provider_id] = copy.deepcopy(credentials)
        for provider_id, credentials in self.data.items():
            if isinstance(credentials, dict) and "usage_profile" in credentials:
                credentials.pop("usage_profile", None)
                changed = True
        for profile in profiles.values():
            credentials = profile.get("credentials") if isinstance(profile, dict) else None
            if isinstance(credentials, dict) and "usage_profile" in credentials:
                credentials.pop("usage_profile", None)
                changed = True
        return changed

    def get_connection_profiles(self) -> dict:
        return copy.deepcopy(self.data.get("connection_profiles", {}))

    def get_active_connection_profile_id(self) -> str:
        return str(self.data.get("active_connection_profile_id", ""))

    def save_connection_profiles(self, profiles: dict, active_profile_id: str, catalogs: dict):
        """Persist profiles and mirror the active connection into the legacy runtime fields."""
        active = profiles.get(active_profile_id) if isinstance(profiles, dict) else None
        if not isinstance(active, dict):
            raise ValueError("Select a connection profile before saving.")
        provider_id = str(active.get("provider", "")).strip().lower()
        credentials = active.get("credentials")
        if not provider_id or not isinstance(credentials, dict):
            raise ValueError("The selected connection profile is incomplete.")
        saved_profiles = copy.deepcopy(profiles)
        for profile in saved_profiles.values():
            profile_credentials = profile.get("credentials") if isinstance(profile, dict) else None
            if isinstance(profile_credentials, dict):
                profile_credentials.pop("models_list", None)

        with self._config_lock:
            candidate = copy.deepcopy(self.data)
            candidate.update({
                "connection_profiles": saved_profiles,
                "active_connection_profile_id": active_profile_id,
                "provider": provider_id,
                "model_catalogs": copy.deepcopy(catalogs),
                provider_id: copy.deepcopy(saved_profiles[active_profile_id]["credentials"]),
            })
            self._commit_settings(candidate)

    @staticmethod
    def new_connection_profile_id() -> str:
        return uuid4().hex

    def load(self) -> dict:
        """
        Reads persistent settings from disk and deep-merges with default schema.
        
        Guarantees that missing configuration keys in older cache files do not
        trigger runtime KeyErrors or drop newly introduced schema attributes.
        """
        if not os.path.exists(self.config_path):
            return copy.deepcopy(self.default_config)

        try:
            with self._config_lock:
                loaded = self._read_config(self.config_path)

            # Start with complete default configuration template
            merged = copy.deepcopy(self.default_config)
            # Recursively overlay user settings from disk
            _deep_merge(loaded, merged)
            return merged
        except Exception as e:
            logger.error(f"[CREDENTIAL_MANAGER] Failed to load config from {self.config_path}: {e}")
            return copy.deepcopy(self.default_config)

    def save(self, payload: dict | None = None):
        """Save session preferences and keep the last committed state on failure."""
        try:
            with self._config_lock:
                candidate = copy.deepcopy(self.data)
                if payload:
                    _deep_merge(payload, candidate)
                self._commit_settings(candidate)
        except (OSError, ValueError) as e:
            logger.error(f"[CREDENTIAL_MANAGER] Failed to write config to {self.config_path}: {e}")

    def _commit_settings(self, candidate: dict):
        """Write settings under the shared lock before publishing them in memory."""
        current = self._read_config(self.config_path)
        candidate.pop(self._gemini_rpd_key, None)
        if self._gemini_rpd_key in current:
            candidate[self._gemini_rpd_key] = current[self._gemini_rpd_key]
        self._write_config(self.config_path, candidate)
        self.data = candidate

    @staticmethod
    def _read_config(path: str) -> dict:
        try:
            with open(path, encoding="utf-8") as stream:
                data = json.load(stream)
        except FileNotFoundError:
            return {}
        if not isinstance(data, dict):
            raise ValueError("API configuration must be a JSON object.")
        return data

    @staticmethod
    def _write_config(path: str, data: dict):
        folder = os.path.dirname(path)
        os.makedirs(folder, exist_ok=True)
        fd, temporary_path = tempfile.mkstemp(prefix="mts_api_", suffix=".tmp", dir=folder)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, indent=2)
            os.replace(temporary_path, path)
        finally:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)

    @classmethod
    def access_gemini_rpd(cls, profile_id: str, model: str, update=None) -> dict:
        """Read or update one counter without writing a stale settings snapshot."""
        path = os.path.join(Paths.CACHE, "api_config.json")
        with cls._config_lock:
            config = cls._read_config(path)
            tracking = config.get(cls._gemini_rpd_key)
            if not isinstance(tracking, dict):
                tracking = {}
            profile_id = profile_id or "legacy"
            models = tracking.get(profile_id)
            if not isinstance(models, dict):
                models = {}
            state = models.get(model)
            if not isinstance(state, dict):
                state = {}
            if update is not None:
                state = update(state)
                models[model] = state
                tracking[profile_id] = models
                config[cls._gemini_rpd_key] = tracking
                cls._write_config(path, config)
            return state

    def get_provider_credentials(self, provider_name: str) -> dict:
        """
        Retrieves credentials and model settings for a specific provider.
        
        Args:
            provider_name (str): Identifier of the provider (case-insensitive).
            
        Returns:
            dict: Provider configuration map containing keys, models, and endpoints.
        """
        key = provider_name.lower().strip()
        if key not in self.data:
            # Fallback to default definition if available, otherwise initialize empty
            default_entry = self.default_config.get(key, {})
            self.data[key] = copy.deepcopy(default_entry)
        return self.data[key]
