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
        changed = self._ensure_connection_profiles()
        changed = self._ensure_model_catalogs() or changed
        if changed:
            self.save()

    def _ensure_model_catalogs(self) -> bool:
        """Migrate duplicated per-profile model lists into shared provider catalogs."""
        catalogs = self.data.get("model_catalogs")
        if not isinstance(catalogs, dict):
            catalogs = {}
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
        changed = self.data.get("model_catalogs") != catalogs

        def merge(target, values):
            if not isinstance(values, list):
                return target
            for value in values:
                name = str(value).strip()
                if name and name not in target:
                    target.append(name)
            return target

        for provider_id in ("gemini", "openrouter"):
            provider_settings = self.data.get(provider_id, {})
            if isinstance(provider_settings, dict):
                merge(catalogs[provider_id], provider_settings.get("models_list", []))
        for provider_id, profile in self.data.get("connection_profiles", {}).items():
            if not isinstance(profile, dict):
                continue
            provider = str(profile.get("provider", "")).lower()
            credentials = profile.get("credentials", {})
            if not isinstance(credentials, dict):
                continue
            if provider in ("gemini", "openrouter"):
                merge(catalogs[provider], credentials.get("models_list", []))
            elif provider == "ollama":
                lane = "local" if credentials.get("lan_mode", True) else "cloud"
                merge(ollama_catalog[lane], credentials.get("models_list", []))

        catalogs["ollama"] = ollama_catalog
        self.data["model_catalogs"] = catalogs
        for provider_id in ("gemini", "ollama", "openrouter"):
            provider_settings = self.data.get(provider_id)
            if isinstance(provider_settings, dict) and "models_list" in provider_settings:
                provider_settings.pop("models_list", None)
                changed = True
        for profile in self.data.get("connection_profiles", {}).values():
            credentials = profile.get("credentials") if isinstance(profile, dict) else None
            if isinstance(credentials, dict) and "models_list" in credentials:
                credentials.pop("models_list", None)
                changed = True
        return changed

    def get_model_catalogs(self) -> dict:
        return copy.deepcopy(self.data.get("model_catalogs", {}))

    def save_model_catalogs(self, catalogs: dict):
        self.data["model_catalogs"] = copy.deepcopy(catalogs)

    def _ensure_connection_profiles(self) -> bool:
        """Migrate the current per-provider settings into selectable connection profiles."""
        profiles = self.data.get("connection_profiles")
        changed = False
        if not isinstance(profiles, dict) or not profiles:
            profiles = {}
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
            self.data["connection_profiles"] = profiles
            changed = True

        active_id = self.data.get("active_connection_profile_id")
        current_provider = str(self.data.get("provider", "gemini")).lower()
        active = profiles.get(active_id) if isinstance(profiles, dict) else None
        if not isinstance(active, dict) or not isinstance(active.get("credentials"), dict):
            active_id = next(
                (key for key, profile in profiles.items()
                 if isinstance(profile, dict)
                 and profile.get("provider") == current_provider
                 and isinstance(profile.get("credentials"), dict)),
                next(iter(profiles), None),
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

    def save_connection_profiles(self, profiles: dict, active_profile_id: str):
        """Persist profiles and mirror the active connection into the legacy runtime fields."""
        active = profiles.get(active_profile_id) if isinstance(profiles, dict) else None
        if not isinstance(active, dict):
            raise ValueError("Select a connection profile before saving.")
        provider_id = str(active.get("provider", "")).strip().lower()
        credentials = active.get("credentials")
        if not provider_id or not isinstance(credentials, dict):
            raise ValueError("The selected connection profile is incomplete.")
        self.data["connection_profiles"] = copy.deepcopy(profiles)
        self.data["active_connection_profile_id"] = active_profile_id
        self.data["provider"] = provider_id
        self.data[provider_id] = copy.deepcopy(credentials)
        self.data[provider_id].pop("models_list", None)
        for profile in self.data["connection_profiles"].values():
            profile_credentials = profile.get("credentials") if isinstance(profile, dict) else None
            if isinstance(profile_credentials, dict):
                profile_credentials.pop("models_list", None)
        self.save()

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

    def save(self, payload: dict = None):
        """
        Applies updates to memory and writes the complete state to disk.
        
        Args:
            payload (dict, optional): Dictionary containing updated settings.
        """
        try:
            with self._config_lock:
                if payload:
                    _deep_merge(payload, self.data)
                current = self._read_config(self.config_path)
                # Usage writes can arrive after this settings snapshot was loaded.
                self.data.pop(self._gemini_rpd_key, None)
                if self._gemini_rpd_key in current:
                    self.data[self._gemini_rpd_key] = current[self._gemini_rpd_key]
                self._write_config(self.config_path, self.data)
        except Exception as e:
            logger.error(f"[CREDENTIAL_MANAGER] Failed to write config to {self.config_path}: {e}")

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

    def update_provider_credentials(self, provider_name: str, creds: dict):
        """
        Updates credentials for a given provider and flushes to disk immediately.
        
        Args:
            provider_name (str): Provider identifier (e.g. 'gemini', 'ollama').
            creds (dict): Key-value pairs to merge into provider settings.
        """
        key = provider_name.lower().strip()
        if key not in self.data:
            self.data[key] = {}
        
        _deep_merge(creds, self.data[key])
        self.save()
