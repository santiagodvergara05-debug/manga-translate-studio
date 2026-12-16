"""Provider credentials and model configuration dialog."""

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QIntValidator

from src.backend.ai_client import AIClientManager, FetchModelsWorker
from src.backend.credential_manager import CredentialManager
from src.backend.providers.gemini_provider import GeminiProvider
from src.backend.usage_manager import UsageManager
from src.frontend.non_maximizable_dialog import NonMaximizableDialog
from src.frontend.widgets import WarningIndicator, provider_warning_notice
from src.utils.i18n import get_user_setting, save_user_setting, tr


class OllamaThinkingWorker(QThread):
    """Fetch model-declared Ollama thinking controls without blocking the UI."""

    result_ready = Signal(int, object, str)

    def __init__(self, request_id, endpoint, model, token):
        super().__init__()
        self.request_id = request_id
        self.endpoint = endpoint
        self.model = model
        self.token = token

    def run(self):
        try:
            result = AIClientManager.get_provider("ollama").get_thinking_capabilities(
                self.endpoint, self.model, self.token
            )
            self.result_ready.emit(self.request_id, result, "")
        except Exception as error:
            self.result_ready.emit(self.request_id, {"values": [], "default": None}, type(error).__name__)


class APISettingsDialog(NonMaximizableDialog):
    """Edits the saved provider, API credentials, endpoint, and model."""

    def reject(self):
        if ((self.fetch_worker is not None and self.fetch_worker.isRunning())
                or (self._ollama_thinking_worker is not None and self._ollama_thinking_worker.isRunning())):
            return
        super().reject()

    def closeEvent(self, event):
        if ((self.fetch_worker is not None and self.fetch_worker.isRunning())
                or (self._ollama_thinking_worker is not None and self._ollama_thinking_worker.isRunning())):
            event.ignore()
            return
        super().closeEvent(event)

    def __init__(self, credential_manager: CredentialManager, parent=None):
        super().__init__(parent)
        self.credential_manager = credential_manager
        self.usage_manager = UsageManager()
        self._loading = False
        self._drafts = {}
        self._profiles = self.credential_manager.get_connection_profiles()
        self._active_profile_id = self.credential_manager.get_active_connection_profile_id()
        self._loaded_profile_id = ""
        self._loaded_provider = None
        self._loaded_lan_mode = False
        self.fetch_worker = None
        self._ollama_thinking_worker = None
        self._ollama_thinking_request_id = 0
        self._all_models = []
        self._model_catalogs = self.credential_manager.get_model_catalogs()
        self._selected_model_text = ""

        self.setWindowTitle(tr("api_settings.api_and_model_settings"))
        self.setMinimumSize(760, 500)
        self.resize(900, 590)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)
        form = QFormLayout()
        form.setVerticalSpacing(5)
        self.form = form

        self.provider_combo = QComboBox()
        self.providers = dict(AIClientManager.get_available_providers())
        for provider_id, provider in self.providers.items():
            display_name = getattr(provider, "display_name", provider_id.title())
            if not getattr(provider, "is_available", True):
                display_name = f"{display_name} (Unavailable)"
            self.provider_combo.addItem(display_name, provider_id)
        provider_row = QHBoxLayout()
        provider_row.addWidget(self.provider_combo, 1)
        self.provider_warning = WarningIndicator()
        provider_row.addWidget(self.provider_warning)
        form.addRow(tr("common.provider"), provider_row)

        self.lan_mode = QCheckBox(tr("api_settings.use_local_ollama_localhost"))
        form.addRow(tr("api_settings.connection"), self.lan_mode)

        self.primary_input = QLineEdit()
        self.primary_label = QLabel(tr("api_settings.api_key"))
        form.addRow(self.primary_label, self.primary_input)

        self.secondary_input = QLineEdit()
        self.secondary_input.setEchoMode(QLineEdit.Password)
        self.secondary_label = QLabel(tr("api_settings.cloud_api_key"))
        form.addRow(self.secondary_label, self.secondary_input)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(False)
        self.model_combo.setMaxVisibleItems(8)
        self.model_combo.setMinimumContentsLength(58)
        self.model_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.model_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # Windows' native popup ignores maxVisibleItems for a non-editable combo.
        # Force Qt's popup so long model lists stay bounded and scrollable.
        self.model_combo.setStyleSheet("QComboBox { combobox-popup: 0; }")
        form.addRow(tr("api_settings.model"), self.model_combo)
        self.model_search = QLineEdit()
        self.model_search.setPlaceholderText(f"⌕ {tr('api_settings.model')}...")
        self.model_search.setClearButtonEnabled(True)
        self.model_search.textChanged.connect(self._filter_model_list)
        form.addRow("", self.model_search)
        self.model_search_row_label = form.labelForField(self.model_search)
        self.model_combo.currentTextChanged.connect(self._remember_model_selection)

        self.thinking_combo = QComboBox()
        self.thinking_combo.setToolTip(
            tr("api_settings.gemini_3_only_higher_levels_can")
        )
        form.addRow(tr("api_settings.thinking_level"), self.thinking_combo)
        self.ollama_thinking_combo = QComboBox()
        self.ollama_thinking_combo.setEnabled(False)
        form.addRow(tr("api_settings.thinking_level"), self.ollama_thinking_combo)
        self.ollama_thinking_row_label = form.labelForField(self.ollama_thinking_combo)
        self.openrouter_reasoning_combo = QComboBox()
        self.openrouter_reasoning_combo.addItem(
            tr("api_settings.openrouter_reasoning_enabled_default"), "enabled"
        )
        self.openrouter_reasoning_combo.addItem(
            tr("api_settings.openrouter_reasoning_disabled"), "disabled"
        )
        form.addRow(tr("api_settings.thinking_level"), self.openrouter_reasoning_combo)
        self.openrouter_reasoning_row_label = form.labelForField(self.openrouter_reasoning_combo)
        self.model_combo.currentTextChanged.connect(self._update_thinking_levels)
        self.model_combo.currentTextChanged.connect(self._refresh_ollama_thinking_capabilities)
        self.model_combo.currentTextChanged.connect(self._refresh_openrouter_reasoning_capabilities)

        self.rpd_container = QWidget()
        rpd_layout = QHBoxLayout(self.rpd_container)
        rpd_layout.setContentsMargins(0, 0, 0, 0)
        rpd_layout.setSpacing(7)
        self.rpd_limit_input = QLineEdit("0")
        self.rpd_used_input = QLineEdit("0")
        for field in (self.rpd_limit_input, self.rpd_used_input):
            field.setValidator(QIntValidator(0, 2_147_483_647, field))
            field.setFixedWidth(76)
            field.setAlignment(Qt.AlignCenter)
            field.textChanged.connect(self._refresh_rpd_status)
            field.editingFinished.connect(self._save_gemini_rpd_fields)
        rpd_layout.addWidget(QLabel(tr("api_settings.limit_day")))
        rpd_layout.addWidget(self.rpd_limit_input)
        rpd_layout.addWidget(QLabel(tr("api_settings.used_today")))
        rpd_layout.addWidget(self.rpd_used_input)
        self.rpd_status_label = QLabel()
        self.rpd_status_label.setWordWrap(False)
        self.rpd_row_label = QLabel(tr("api_settings.gemini_rpd"))
        form.addRow(self.rpd_row_label, self.rpd_container)
        form.addRow("", self.rpd_status_label)
        self._rpd_view_key = None
        self.model_combo.currentTextChanged.connect(self._refresh_gemini_rpd_fields)

        profile_row = QHBoxLayout()
        self.profile_combo = QComboBox()
        self.add_profile_button = QPushButton(tr("api_settings.add"))
        self.rename_profile_button = QPushButton(tr("api_settings.rename_profile"))
        self.rename_profile_button.setToolTip(tr("api_settings.rename_profile"))
        self.remove_profile_button = QPushButton(tr("api_settings.remove"))
        profile_row.addWidget(self.profile_combo, 1)
        profile_row.addWidget(self.add_profile_button)
        profile_row.addWidget(self.rename_profile_button)
        profile_row.addWidget(self.remove_profile_button)
        form.addRow(tr("api_settings.connection_profile"), profile_row)
        connection_note = QLabel(tr("api_settings.choose_a_saved_connection_to_load"))
        connection_note.setWordWrap(True)
        connection_note.setStyleSheet("color: #888899; font-size: 10px;")
        form.addRow("", connection_note)
        layout.addLayout(form)

        audit_group = QGroupBox(tr("api_settings.request_history"))
        audit_layout = QVBoxLayout(audit_group)
        self.request_logging_checkbox = QCheckBox(tr("api_settings.request_history_enable"))
        self.request_logging_checkbox.setChecked(bool(get_user_setting("api_request_logging", False)))
        saved_full_history = get_user_setting("api_request_full_history", None)
        if saved_full_history is None:
            # Migrate only users who had explicitly enabled all previous log options.
            saved_full_history = all(bool(get_user_setting(key, default)) for key, default in (
                ("api_request_logging", False),
                ("api_request_log_request_events", True),
                ("api_request_log_content", False),
            ))
        self.request_logging_checkbox.setChecked(bool(saved_full_history))
        audit_note = QLabel(tr("api_settings.request_history_privacy"))
        audit_note.setWordWrap(True)
        audit_note.setStyleSheet("color: #888899; font-size: 10px;")
        audit_layout.addWidget(self.request_logging_checkbox)
        audit_layout.addWidget(audit_note)
        audit_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        layout.addWidget(audit_group)

        connect_row = QHBoxLayout()
        self.status_label = QLabel(tr("api_settings.credentials_are_stored_in_the_local"))
        self.status_label.setWordWrap(True)
        self.connect_button = QPushButton(tr("api_settings.test_connection_and_load_models"))
        self.connect_button.clicked.connect(self.test_connection)
        connect_row.addWidget(self.status_label, 1)
        connect_row.addWidget(self.connect_button)
        layout.addLayout(connect_row)

        self.button_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.button_box.accepted.connect(self._save_and_accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

        current_provider = str(self.credential_manager.data.get("provider", "gemini")).lower()
        index = self.provider_combo.findData(current_provider)
        self.provider_combo.setCurrentIndex(index if index >= 0 else 0)
        self._loaded_provider = self._provider_id()
        self.provider_combo.currentIndexChanged.connect(self._provider_changed)
        self.profile_combo.currentIndexChanged.connect(self._profile_changed)
        self.add_profile_button.clicked.connect(self._add_profile)
        self.rename_profile_button.clicked.connect(self._rename_profile)
        self.remove_profile_button.clicked.connect(self._remove_profile)
        self._populate_profiles(self._active_profile_id)
        self.lan_mode.toggled.connect(self._lan_mode_toggled)
        self._update_fields()

    def _provider_id(self) -> str:
        return str(self.provider_combo.currentData() or "gemini")

    def _remember_model_selection(self, model: str):
        """Keep the chosen model stable while the visible catalog is filtered."""
        self._selected_model_text = str(model or "").strip()

    def _filter_model_list(self, query: str):
        """Filter the visible model choices while retaining the full saved catalog."""
        needle = str(query or "").strip().casefold()
        selected = self._selected_model_text
        visible = [model for model in self._all_models if needle in model.casefold()]
        combo = self.model_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(visible)
        index = combo.findText(selected, Qt.MatchExactly) if selected else -1
        if index >= 0:
            combo.setCurrentIndex(index)
        else:
            combo.setCurrentIndex(-1)
        combo.blockSignals(False)
        self.model_search.setVisible(len(self._all_models) > 20)
        self.model_search.setEnabled(bool(getattr(self._current_provider(), "is_available", True)))
        if self.model_search_row_label is not None:
            self.model_search_row_label.setVisible(len(self._all_models) > 20)
    def _update_thinking_levels(self, *_):
        if self._provider_id() != "gemini":
            return
        previous = str(self.thinking_combo.currentData() or "").lower()
        levels = GeminiProvider.supported_thinking_levels(self._selected_model_text)
        self.thinking_combo.blockSignals(True)
        self.thinking_combo.clear()
        for level in levels:
            self.thinking_combo.addItem(
                tr(f"api_settings.thinking_{level}"), level
            )
        previous_index = self.thinking_combo.findData(previous)
        if previous_index >= 0:
            self.thinking_combo.setCurrentIndex(previous_index)
        elif levels:
            self.thinking_combo.setCurrentIndex(0)
        self.thinking_combo.blockSignals(False)

    def _refresh_ollama_thinking_capabilities(self, *_):
        """Load only thinking controls reported by the selected Ollama model."""
        if self._loading or self._provider_id() != "ollama":
            return
        model = self._selected_model_text.strip()
        self.ollama_thinking_combo.clear()
        if not model:
            self.ollama_thinking_combo.setEnabled(False)
            return
        provider_id, endpoint, token = self._connection_values()
        self._ollama_thinking_request_id += 1
        request_id = self._ollama_thinking_request_id
        worker = self._ollama_thinking_worker
        if worker is not None and worker.isRunning():
            # Its result will be discarded as stale; retry after its thread exits.
            return
        self.ollama_thinking_combo.setEnabled(False)
        self._ollama_thinking_worker = OllamaThinkingWorker(request_id, endpoint, model, token)
        self._ollama_thinking_worker.result_ready.connect(self._on_ollama_thinking_capabilities)
        self._ollama_thinking_worker.start()

    def _on_ollama_thinking_capabilities(self, request_id, capabilities, _error_type):
        if request_id != self._ollama_thinking_request_id:
            QTimer.singleShot(50, self._refresh_ollama_thinking_capabilities)
            return
        if self._provider_id() != "ollama":
            return
        values = capabilities.get("values", []) if isinstance(capabilities, dict) else []
        default = capabilities.get("default") if isinstance(capabilities, dict) else None
        profile = self._profiles.get(self._selected_profile_id(), {})
        creds = profile.get("credentials", {})
        draft = self._drafts.get(self._selected_profile_id(), {})
        configured_model = draft.get("ollama_thinking_model", creds.get("ollama_thinking_model", ""))
        selected = (
            draft.get("ollama_thinking", creds.get("ollama_thinking"))
            if configured_model == self._selected_model_text.strip() else None
        )
        self.ollama_thinking_combo.clear()
        supports_thinking = bool(values) and values != [False]
        if supports_thinking:
            self.ollama_thinking_combo.addItem(tr("api_settings.ollama_thinking_enabled"), True)
            self.ollama_thinking_combo.addItem(tr("api_settings.ollama_thinking_disabled"), False)
        # Migrate previously saved named effort values to enabled, without carrying
        # a forced low/medium/high level into future requests.
        if isinstance(selected, str):
            normalized = selected.strip().lower()
            selected = normalized not in {"none", "off", "disabled", "false"}
        if selected is None:
            selected = True
        selected_index = self.ollama_thinking_combo.findData(selected)
        self.ollama_thinking_combo.setCurrentIndex(selected_index if selected_index >= 0 else 0)
        self.ollama_thinking_combo.setEnabled(supports_thinking)

    def _current_provider(self):
        return self.providers[self._provider_id()]

    def _refresh_openrouter_reasoning_capabilities(self, *_):
        """Keep the reasoning toggle visible for every OpenRouter model."""
        provider_id = self._provider_id()
        model = self._selected_model_text.strip()
        provider = self.providers.get("openrouter")
        combo = self.openrouter_reasoning_combo
        profile = self._profiles.get(self._selected_profile_id(), {})
        creds = profile.get("credentials", {})
        draft = self._drafts.get(self._selected_profile_id(), {})
        configured_model = draft.get(
            "openrouter_reasoning_model", creds.get("openrouter_reasoning_model", "")
        )
        selected = (
            draft.get("openrouter_reasoning", creds.get("openrouter_reasoning"))
            if configured_model == model else None
        )
        selected = "disabled" if str(selected or "").lower() in {"disabled", "none"} else "enabled"
        mandatory = bool(provider and provider.model_requires_reasoning(model))
        if mandatory:
            selected = "enabled"
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(tr("api_settings.openrouter_reasoning_enabled_default"), "enabled")
        combo.addItem(tr("api_settings.openrouter_reasoning_disabled"), "disabled")
        index = combo.findData(selected)
        combo.setCurrentIndex(index if index >= 0 else 0)
        disabled_item = combo.model().item(1)
        if disabled_item is not None:
            disabled_item.setEnabled(not mandatory)
        combo.setToolTip(
            tr("api_settings.openrouter_reasoning_mandatory") if mandatory else ""
        )
        combo.blockSignals(False)
        combo.setVisible(provider_id == "openrouter")
        if self.openrouter_reasoning_row_label is not None:
            self.openrouter_reasoning_row_label.setVisible(provider_id == "openrouter")
        combo.setEnabled(provider_id == "openrouter" and bool(getattr(provider, "is_available", True)))

    def _selected_profile_id(self):
        return str(self.profile_combo.currentData() or "")

    def _populate_profiles(self, preferred_id=""):
        provider_id = self._provider_id()
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        for profile_id, profile in self._profiles.items():
            if str(profile.get("provider", "")).lower() == provider_id:
                self.profile_combo.addItem(str(profile.get("name") or "Unnamed connection"), profile_id)
        if self.profile_combo.count() == 0:
            profile_id = self._create_profile(provider_id, select=False)
            self.profile_combo.addItem(self._profiles[profile_id]["name"], profile_id)
        index = self.profile_combo.findData(preferred_id)
        self.profile_combo.setCurrentIndex(index if index >= 0 else 0)
        self.profile_combo.blockSignals(False)
        self._update_profile_controls()

    def _update_profile_controls(self):
        provider_id = self._provider_id()
        count = sum(1 for item in self._profiles.values()
                    if str(item.get("provider", "")).lower() == provider_id)
        self.remove_profile_button.setEnabled(count > 1)
        self.rename_profile_button.setEnabled(bool(self._selected_profile_id()))

    def _create_profile(self, provider_id, select=True):
        profile_id = self.credential_manager.new_connection_profile_id()
        credentials = self.credential_manager.get_provider_credentials(provider_id)
        credentials = dict(credentials)
        if provider_id == "gemini":
            credentials["key"] = ""
        elif provider_id == "ollama":
            credentials["token"] = ""
        provider_name = getattr(self.providers[provider_id], "display_name", provider_id.title())
        count = sum(1 for item in self._profiles.values()
                    if str(item.get("provider", "")).lower() == provider_id)
        self._profiles[profile_id] = {
            "name": f"{provider_name} {count + 1}",
            "provider": provider_id,
            "credentials": dict(credentials),
        }
        if select:
            self._populate_profiles(profile_id)
        return profile_id

    def _profile_changed(self, *_):
        if self._loading:
            return
        if self._loaded_profile_id:
            self._capture_draft(self._loaded_profile_id)
        self._update_profile_controls()
        self._update_fields()

    def _add_profile(self):
        provider_id = self._provider_id()
        provider_name = getattr(self.providers[provider_id], "display_name", provider_id.title())
        count = sum(1 for item in self._profiles.values()
                    if str(item.get("provider", "")).lower() == provider_id)
        name, accepted = QInputDialog.getText(
            self,
            tr("api_settings.add"),
            tr("api_settings.profile_name"),
            text=f"{provider_name} {count + 1}",
        )
        name = name.strip()
        if not accepted or not name:
            return
        self._capture_draft(self._selected_profile_id())
        profile_id = self._create_profile(provider_id)
        self._profiles[profile_id]["name"] = name
        self._populate_profiles(profile_id)
        self._update_profile_controls()
        self._update_fields()

    def _rename_profile(self):
        profile_id = self._selected_profile_id()
        profile = self._profiles.get(profile_id)
        if not profile:
            return
        name, accepted = QInputDialog.getText(
            self,
            tr("api_settings.rename_profile"),
            tr("api_settings.profile_name"),
            text=str(profile.get("name") or ""),
        )
        name = name.strip()
        if not accepted or not name:
            return
        profile["name"] = name
        self._populate_profiles(profile_id)
        self._update_profile_controls()

    def _remove_profile(self):
        profile_id = self._selected_profile_id()
        provider_id = self._provider_id()
        count = sum(1 for item in self._profiles.values()
                    if str(item.get("provider", "")).lower() == provider_id)
        if not profile_id or count <= 1:
            return
        name = self._profiles[profile_id].get("name", "Unnamed connection")
        answer = QMessageBox.question(
            self, tr("api_settings.remove_connection_profile"), tr("api_settings.remove_the_saved_connection_name", name=name),
            QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
        )
        if answer != QMessageBox.Yes:
            return
        del self._profiles[profile_id]
        self._drafts.pop(profile_id, None)
        self._populate_profiles()
        self._update_fields()

    def _update_fields(self, *_):
        if self._loading:
            return
        self._loading = True
        try:
            provider_id = self._provider_id()
            provider = self._current_provider()
            provider_available = bool(getattr(provider, "is_available", True))
            profile = self._profiles.get(self._selected_profile_id(), {})
            creds = profile.get("credentials", {})
            draft = self._drafts.get(self._selected_profile_id(), {})
            supports_lan = bool(getattr(provider, "has_lan_mode", False))
            requires_endpoint = bool(getattr(provider, "requires_endpoint", False))
            is_lan = supports_lan and bool(draft.get("lan_mode", creds.get("lan_mode", True)))

            self.lan_mode.setVisible(supports_lan)
            # Re-apply the enabled state whenever provider/profile fields refresh.
            # Otherwise a control left disabled by an earlier async connection test
            # can remain unusable until the dialog is tested again.
            self.lan_mode.setEnabled(provider_available and supports_lan)
            self.lan_mode.setChecked(is_lan)
            connection_label = self.form.labelForField(self.lan_mode)
            if connection_label is not None:
                connection_label.setVisible(supports_lan)
            self.primary_input.setPlaceholderText(
                getattr(provider, "primary_placeholder", "Enter API key...")
            )
            self.primary_label.setText(tr("api_settings.api_endpoint") if requires_endpoint else tr("api_settings.api_key"))
            self.primary_input.setEchoMode(
                QLineEdit.Password if getattr(provider, "is_primary_secret", True) else QLineEdit.Normal
            )
            if is_lan:
                self.primary_input.setText(getattr(provider, "default_endpoint", "http://localhost:11434"))
                self.primary_input.setEnabled(False)
            else:
                self.primary_input.setEnabled(True)
                key = "url" if requires_endpoint else "key"
                value = str(draft.get(key, creds.get(key, ""))).strip()
                if requires_endpoint and value in ("", getattr(provider, "default_endpoint", "")):
                    value = getattr(provider, "default_cloud_endpoint", "")
                self.primary_input.setText(value)

            self.secondary_input.setVisible(requires_endpoint and not is_lan)
            token_label = self.form.labelForField(self.secondary_input)
            if token_label is not None:
                token_label.setVisible(requires_endpoint and not is_lan)
            self.secondary_input.setPlaceholderText(
                getattr(provider, "secondary_placeholder", "Enter cloud API token...")
            )
            self.secondary_label.setText(tr("api_settings.cloud_api_key"))
            self.secondary_input.setText(
                str(draft.get("token", creds.get("token", ""))) if requires_endpoint else ""
            )

            self.model_combo.setEditable(False)
            if provider_id == "ollama":
                lane = "local" if is_lan else "cloud"
                models = self._model_catalogs.get("ollama", {}).get(lane, [])
                lane_model_key = "ollama_local_model" if is_lan else "ollama_cloud_model"
                saved_lane_model = draft.get(lane_model_key, creds.get(lane_model_key, ""))
                legacy_model = creds.get("model", "") if bool(creds.get("lan_mode", True)) == is_lan else ""
                selected_model = str(saved_lane_model or legacy_model).strip()
            else:
                models = self._model_catalogs.get(provider_id, []) or getattr(provider, "default_models", [])
                selected_model = str(draft.get("model", creds.get("model", ""))).strip()
            self._all_models = list(dict.fromkeys(str(model) for model in models if str(model).strip()))
            self._selected_model_text = selected_model
            if self._selected_model_text and self._selected_model_text not in self._all_models:
                self._all_models.insert(0, self._selected_model_text)
            self.model_search.blockSignals(True)
            self.model_search.clear()
            self.model_search.blockSignals(False)
            self._filter_model_list("")
            self._update_thinking_levels()
            thinking_index = self.thinking_combo.findData(
                str(draft.get("thinking_level", creds.get("thinking_level", "minimal"))).lower()
            )
            if thinking_index >= 0:
                self.thinking_combo.setCurrentIndex(thinking_index)
            self.thinking_combo.setVisible(provider_id == "gemini")
            self.ollama_thinking_combo.setVisible(provider_id == "ollama")
            self.openrouter_reasoning_combo.setVisible(False)
            if self.openrouter_reasoning_row_label is not None:
                self.openrouter_reasoning_row_label.setVisible(False)
            if self.ollama_thinking_row_label is not None:
                self.ollama_thinking_row_label.setVisible(provider_id == "ollama")
            self.thinking_combo.setEnabled(provider_id == "gemini" and bool(self.thinking_combo.count()))
            thinking_label = self.form.labelForField(self.thinking_combo)
            if thinking_label is not None:
                thinking_label.setVisible(provider_id == "gemini")
                thinking_label.setText(
                    tr("api_settings.thinking_level") if self.thinking_combo.count()
                    else tr("api_settings.thinking_level_model_default")
                )
            self.rpd_container.setVisible(provider_id == "gemini")
            self.rpd_row_label.setVisible(provider_id == "gemini")
            self.rpd_status_label.setVisible(provider_id == "gemini")
            self.provider_warning.set_notice(*provider_warning_notice(provider_id))
            self._loaded_lan_mode = is_lan
            self._loaded_profile_id = self._selected_profile_id()
            self.primary_input.setEnabled(provider_available and not is_lan)
            self.secondary_input.setEnabled(provider_available and self.secondary_input.isVisible())
            self.model_combo.setEnabled(provider_available)
            self.model_search.setEnabled(provider_available)
            self.thinking_combo.setEnabled(provider_available and provider_id == "gemini" and bool(self.thinking_combo.count()))
            self.ollama_thinking_combo.setEnabled(
                provider_available and provider_id == "ollama" and self.ollama_thinking_combo.count() > 1
            )
            self._refresh_openrouter_reasoning_capabilities()
            self.add_profile_button.setEnabled(provider_available)
            self.rename_profile_button.setEnabled(provider_available and bool(self._selected_profile_id()))
            self.remove_profile_button.setEnabled(provider_available)
            self.connect_button.setEnabled(provider_available)
            self.button_box.button(QDialogButtonBox.Save).setEnabled(provider_available)
            if not provider_available:
                self._show_error(tr(
                    "api_settings.provider_unavailable",
                    provider=provider.display_name,
                ))
            else:
                self.status_label.setText(tr("api_settings.credentials_are_stored_in_the_local"))
                self.status_label.setStyleSheet("color: #888899;")
        finally:
            self._loading = False
        self._refresh_gemini_rpd_fields()
        self._refresh_ollama_thinking_capabilities()
        self._refresh_openrouter_reasoning_capabilities()

    def _refresh_gemini_rpd_fields(self, *_):
        """Load the saved RPD meter for the currently selected Gemini profile/model."""
        if self._provider_id() != "gemini":
            self._rpd_view_key = None
            return
        profile_id = self._selected_profile_id()
        model = self._selected_model_text.strip()
        if not profile_id or not model:
            self.rpd_limit_input.setText("0")
            self.rpd_used_input.setText("0")
            self._rpd_view_key = None
            self._refresh_rpd_status()
            return
        state = self.usage_manager.get_gemini_rpd(profile_id, model)
        view_key = (profile_id, model, state["date"])
        changed_selection = view_key != self._rpd_view_key
        self._rpd_view_key = view_key
        if changed_selection or not self.rpd_limit_input.hasFocus():
            self.rpd_limit_input.setText(str(state["limit"]))
        if changed_selection or not self.rpd_used_input.hasFocus():
            self.rpd_used_input.setText(str(state["used"]))
        self._refresh_rpd_status()

    def _refresh_rpd_status(self, *_):
        """Show validation/limit state inline in API Settings."""
        try:
            limit = int(self.rpd_limit_input.text().strip() or 0)
            used = int(self.rpd_used_input.text().strip() or 0)
        except ValueError:
            self.rpd_status_label.setText(tr("api_settings.enter_whole_numbers_only"))
            self.rpd_status_label.setStyleSheet("color: #ff5252; font-weight: bold;")
            return
        if limit > 0 and used > limit:
            text, color = tr("api_settings.rpd_limit_exceeded", used=used, limit=limit), "#ff5252"
        elif limit == 0:
            text, color = tr("api_settings.rpd_tracking_off"), "#a0a0ad"
        else:
            text, color = tr("api_settings.rpd_within_limit", used=used, limit=limit), "#00e676"
        self.rpd_status_label.setText(text)
        self.rpd_status_label.setStyleSheet(f"color: {color}; font-weight: bold;")

    def _save_gemini_rpd_fields(self):
        """Persist the editable daily request limit and count for this profile/model."""
        if self._loading or self._provider_id() != "gemini":
            return
        profile_id = self._selected_profile_id()
        model = self._selected_model_text.strip()
        if not profile_id or not model:
            return
        limit_edited = self.rpd_limit_input.isModified()
        used_edited = self.rpd_used_input.isModified()
        if not (limit_edited or used_edited):
            return
        try:
            state = self.usage_manager.set_gemini_rpd(
                profile_id,
                model,
                int(self.rpd_limit_input.text().strip() or 0) if limit_edited else None,
                int(self.rpd_used_input.text().strip() or 0) if used_edited else None,
            )
        except (ValueError, OSError) as error:
            self.rpd_status_label.setText(tr("api_settings.could_not_save_rpd_values_error", error=error))
            self.rpd_status_label.setStyleSheet("color: #ff5252; font-weight: bold;")
            return
        self.rpd_limit_input.setText(str(state["limit"]))
        self.rpd_used_input.setText(str(state["used"]))
        self._refresh_rpd_status()

    def _provider_changed(self, *_):
        if self._loaded_provider:
            self._capture_draft(self._selected_profile_id())
        self._loaded_provider = self._provider_id()
        self._populate_profiles()
        self._update_fields()

    def _lan_mode_toggled(self, checked: bool):
        if self._loading:
            return
        profile_id = self._selected_profile_id()
        self._capture_draft(profile_id, lan_mode=self._loaded_lan_mode)
        if profile_id in self._drafts:
            self._drafts[profile_id]["lan_mode"] = checked
        self._update_fields()

    def _capture_draft(self, profile_id: str, lan_mode=None):
        profile = self._profiles.get(profile_id)
        if not profile:
            return
        provider_id = str(profile.get("provider", self._provider_id())).lower()
        provider = self.providers[provider_id]
        requires_endpoint = bool(getattr(provider, "requires_endpoint", False))
        is_lan = bool(
            getattr(provider, "has_lan_mode", False)
            and (self.lan_mode.isChecked() if lan_mode is None else lan_mode)
        )
        previous = self._drafts.get(profile_id, profile.get("credentials", {}))
        values = {
            "model": self._selected_model_text,
        }
        if provider_id == "ollama":
            values["ollama_local_model" if is_lan else "ollama_cloud_model"] = self._selected_model_text
        if provider_id == "gemini" and self.thinking_combo.count():
            values["thinking_level"] = str(self.thinking_combo.currentData() or "minimal").lower()
        elif provider_id == "ollama":
            values["ollama_thinking"] = self.ollama_thinking_combo.currentData()
            values["ollama_thinking_model"] = self._selected_model_text
        elif provider_id == "openrouter":
            values["openrouter_reasoning"] = str(
                self.openrouter_reasoning_combo.currentData() or "enabled"
            )
            values["openrouter_reasoning_model"] = self._selected_model_text
            model = self._selected_model_text
            metadata = self.providers[provider_id].get_persistable_model_metadata(model)
            if metadata:
                values["openrouter_model_metadata"] = metadata
        if requires_endpoint:
            values.update({
                "lan_mode": is_lan,
                "url": previous.get("url", "") if is_lan else self.primary_input.text().strip(),
                "token": previous.get("token", "") if is_lan else self.secondary_input.text().strip(),
            })
        else:
            values["key"] = self.primary_input.text().strip()
        self._drafts[profile_id] = values

    def _connection_values(self):
        provider_id = self._provider_id()
        provider = self._current_provider()
        requires_endpoint = bool(getattr(provider, "requires_endpoint", False))
        is_lan = bool(getattr(provider, "has_lan_mode", False) and self.lan_mode.isChecked())

        if requires_endpoint:
            endpoint = (
                getattr(provider, "default_endpoint", "http://localhost:11434")
                if is_lan else self.primary_input.text().strip()
            )
            return provider_id, endpoint, "" if is_lan else self.secondary_input.text().strip()
        return provider_id, self.primary_input.text().strip(), ""

    def test_connection(self):
        provider_id, key_or_url, token = self._connection_values()
        provider = self._current_provider()
        if not getattr(provider, "is_available", True):
            self._show_error(tr("api_settings.provider_unavailable", provider=provider.display_name))
            return
        requires_endpoint = bool(getattr(provider, "requires_endpoint", False))
        is_lan = bool(getattr(provider, "has_lan_mode", False) and self.lan_mode.isChecked())

        if not key_or_url:
            self._show_error(tr("api_settings.enter_api_key_or_endpoint"))
            return
        if requires_endpoint and not is_lan and not token:
            self._show_error(tr("api_settings.enter_cloud_api_key"))
            return

        self.connect_button.setEnabled(False)
        self.button_box.setEnabled(False)
        for control in (
            self.provider_combo,
            self.profile_combo,
            self.add_profile_button,
            self.rename_profile_button,
            self.remove_profile_button,
            self.lan_mode,
            self.primary_input,
            self.secondary_input,
            self.model_combo,
            self.model_search,
        ):
            control.setEnabled(False)
        self.status_label.setText(tr("api_settings.checking_connection"))
        self.status_label.setStyleSheet("color: #d0d0d0;")
        self._pending_connection = (provider_id, key_or_url, is_lan)
        self.fetch_worker = FetchModelsWorker(provider_id, key_or_url, token)
        self.fetch_worker.finished.connect(self._on_models_loaded)
        self.fetch_worker.start()

    def _on_models_loaded(self, success: bool, models: list, message: str):
        # Keep the request's provider/endpoint/mode available on both callback
        # branches. These values are captured before starting the worker; success
        # handling must not depend on locals that were previously assigned only
        # inside the failure branch.
        provider_id, endpoint, is_lan = getattr(
            self, "_pending_connection", (self._provider_id(), "", False)
        )
        self.connect_button.setEnabled(True)
        self.button_box.setEnabled(True)
        self.provider_combo.setEnabled(True)
        self.profile_combo.setEnabled(True)
        self.add_profile_button.setEnabled(True)
        self.rename_profile_button.setEnabled(True)
        self._update_profile_controls()
        self.model_combo.setEnabled(True)
        self.model_search.setEnabled(True)
        provider = self._current_provider()
        provider_available = bool(getattr(provider, "is_available", True))
        self.lan_mode.setEnabled(provider_available and bool(getattr(provider, "has_lan_mode", False)))
        self.primary_input.setEnabled(provider_available and not is_lan)
        self.secondary_input.setEnabled(self.secondary_input.isVisible())
        if not success:
            if not getattr(provider, "is_available", True):
                self._show_error(message)
                return
            if provider_id == "ollama" and is_lan:
                text = tr("api_settings.ollama_daemon_unreachable", endpoint=endpoint)
            elif provider_id == "ollama":
                if "invalid or missing" in message.lower():
                    text = tr("api_settings.ollama_invalid_cloud_key")
                else:
                    text = tr("api_settings.ollama_api_unreachable", endpoint=endpoint)
            elif provider_id == "gemini":
                text = (
                    tr("api_settings.gemini_invalid_api_key")
                    if "invalid api key" in message.lower()
                    else tr("api_settings.gemini_api_unreachable")
                )
            else:
                text = tr("api_settings.provider_api_unreachable", provider=provider.display_name)
            # Keep provider diagnostics when they add detail, but avoid showing the
            # same generic failure twice for common model-list lookup failures.
            detail = message if not any(token in message.lower() for token in (
                "could not retrieve models", "connection error:"
            )) else ""
            self._show_error(f"{text}\n{detail}".strip())
            return

        if provider_id == "ollama":
            status_key = "api_settings.connected_ollama_local" if is_lan else "api_settings.connected_ollama_cloud"
        elif provider_id == "gemini":
            status_key = "api_settings.connected_gemini"
        else:
            status_key = "api_settings.connected_provider"
        self.status_label.setText(tr(status_key, provider=provider.display_name))
        self.status_label.setStyleSheet("color: #00e676; font-weight: bold;")

        selected = self._selected_model_text
        self._all_models = list(dict.fromkeys(str(model) for model in models if str(model).strip()))
        if provider_id == "ollama":
            lane = "local" if is_lan else "cloud"
            ollama_catalog = self._model_catalogs.setdefault("ollama", {"local": [], "cloud": []})
            ollama_catalog[lane] = list(self._all_models)
        else:
            self._model_catalogs[provider_id] = list(self._all_models)
        if selected and selected not in self._all_models:
            self._all_models.insert(0, selected)
        elif not selected and self._all_models:
            selected = self._all_models[0]
            self._selected_model_text = selected
        self.model_search.blockSignals(True)
        self.model_search.clear()
        self.model_search.blockSignals(False)
        self._filter_model_list("")
        if selected == self._selected_model_text:
            self._refresh_ollama_thinking_capabilities()

    def _show_error(self, text: str):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: #ff5252; font-weight: bold;")

    def _save_and_accept(self):
        provider = self._current_provider()
        if not getattr(provider, "is_available", True):
            self._show_error(tr("api_settings.provider_unavailable", provider=provider.display_name))
            return
        self._save_gemini_rpd_fields()
        profile_id = self._selected_profile_id()
        self._capture_draft(profile_id)
        for saved_id, values in self._drafts.items():
            if saved_id in self._profiles:
                self._profiles[saved_id]["credentials"] = values
        if not profile_id or not str(self._profiles.get(profile_id, {}).get("name", "")).strip():
            self._show_error(tr("api_settings.enter_connection_profile_name"))
            return
        try:
            self.credential_manager.save_model_catalogs(self._model_catalogs)
            self.credential_manager.save_connection_profiles(self._profiles, profile_id)
        except (ValueError, OSError) as error:
            self._show_error(str(error))
            return
        full_history = self.request_logging_checkbox.isChecked()
        settings_saved = save_user_setting("api_request_logging", full_history)
        settings_saved = save_user_setting("api_request_full_history", full_history) and settings_saved
        # Keep legacy preferences aligned for older builds sharing this settings file.
        settings_saved = save_user_setting("api_request_log_request_events", full_history) and settings_saved
        settings_saved = save_user_setting("api_request_log_content", full_history) and settings_saved
        if not settings_saved:
            self._show_error(tr("api_settings.request_history_save_failed"))
            return
        self.accept()
