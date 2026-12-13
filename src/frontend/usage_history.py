"""Read-only provider usage history dialog."""

from datetime import datetime

from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from src.utils.i18n import tr


class UsageHistoryDialog(QDialog):
    """Displays provider-reported usage metrics without estimating monetary cost."""

    def __init__(
        self, usage_manager, provider: str, model: str,
        parent=None, *, connection_profile_name: str = "", connection_profiles: dict | None = None,
    ):
        super().__init__(parent)
        self.usage_manager = usage_manager
        self.provider = provider.lower()
        self.model = model
        self.connection_profile_name = connection_profile_name or "Legacy / unassigned"
        self.connection_profiles = connection_profiles or {}
        self.setWindowTitle(tr("usage_history.title"))
        self.setMinimumSize(940, 580)
        self.resize(1080, 680)
        self.setStyleSheet("QDialog { background: #121217; color: #e0e0e0; }")

        layout = QVBoxLayout(self)
        self.lbl_usage_summary = QLabel()
        self.lbl_usage_summary.setWordWrap(True)
        layout.addWidget(self.lbl_usage_summary)

        note = QLabel(tr("usage_history.privacy_note"))
        note.setWordWrap(True)
        note.setStyleSheet("color: #888899; font-size: 10px;")
        layout.addWidget(note)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel(tr("common.provider")))
        self.provider_filter = QComboBox()
        self.provider_filter.addItem(
            tr("usage_history.current_provider", title=self.provider.title()), self.provider
        )
        self.provider_filter.addItem(tr("usage_history.all_providers"), "*")
        known_providers = sorted({
            str(row.get("provider", "")).lower()
            for row in self.usage_manager.load_history()
            if row.get("provider")
        })
        for provider_name in known_providers:
            if provider_name != self.provider:
                self.provider_filter.addItem(provider_name.title(), provider_name)
        filter_row.addWidget(self.provider_filter)
        filter_row.addStretch()

        self.clear_history_button = QPushButton(tr("usage_history.clear_all"))
        self.clear_history_button.setToolTip(
            tr("usage_history.clear_tooltip")
        )
        self.clear_history_button.clicked.connect(self._clear_usage_history)
        filter_row.addWidget(self.clear_history_button)
        layout.addLayout(filter_row)

        self.history_table = QTableWidget(0, 9)
        self.history_table.setHorizontalHeaderLabels(tr("usage_history.headers").split("|"))
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.history_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.history_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.history_table, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        close_button = QPushButton(tr("usage_history.close"))
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        layout.addLayout(footer)

        self.provider_filter.currentIndexChanged.connect(self._refresh_usage_history)
        self._refresh_usage_history()

    @staticmethod
    def _format_timestamp(value: str) -> str:
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone().strftime(
                "%Y-%m-%d %H:%M"
            )
        except (TypeError, ValueError):
            return str(value or "")

    @staticmethod
    def _token_value(value) -> str:
        try:
            return f"{max(0, int(value or 0)):,}"
        except (TypeError, ValueError):
            return "—"

    def _refresh_usage_history(self, *_):
        provider_value = str(self.provider_filter.currentData() or "*")
        history = self.usage_manager.load_history()
        filtered = [
            entry for entry in history
            if provider_value == "*" or str(entry.get("provider", "")).lower() == provider_value
        ]
        displayed = list(reversed(filtered))
        self.history_table.setRowCount(len(displayed))
        for row_idx, entry in enumerate(displayed):
            profile_id = str(entry.get("connection_profile_id", "legacy"))
            if profile_id in self.connection_profiles:
                profile_name = self.connection_profiles[profile_id]
            elif "connection_profile_id" not in entry or profile_id == "legacy":
                profile_name = "Legacy / unassigned"
            else:
                profile_name = "Removed connection"

            thinking_reported = bool(entry.get("thinking_reported", False))
            try:
                thinking_tokens = max(0, int(entry.get("thinking_tokens", 0) or 0))
            except (TypeError, ValueError):
                thinking_tokens = 0
            thinking_value = (
                self._token_value(entry.get("thinking_tokens", 0))
                if thinking_reported or thinking_tokens > 0 else "—"
            )
            cache_value = (
                self._token_value(entry.get("cached_input_tokens", 0))
                if entry.get("cache_reported", "cached_input_tokens" in entry) else "—"
            )
            values = [
                self._format_timestamp(entry.get("timestamp", "")),
                entry.get("provider", ""),
                profile_name,
                entry.get("model", ""),
                entry.get("requests", 1),
                self._token_value(entry.get("input_tokens", 0)),
                self._token_value(entry.get("output_tokens", 0)),
                thinking_value,
                cache_value,
            ]
            for column, value in enumerate(values):
                self.history_table.setItem(row_idx, column, QTableWidgetItem(str(value)))

        provider_label = "All providers" if provider_value == "*" else provider_value.title()
        summary = tr(
            "usage_history.summary",
            provider_label=provider_label,
            connection_profile_name=self.connection_profile_name,
            value=self.model or "No model selected",
            request_rows=len(filtered),
        )
        self.lbl_usage_summary.setText(summary)

    def _clear_usage_history(self):
        if not self.usage_manager.load_history():
            return
        answer = QMessageBox.question(
            self,
            tr("usage_history.clear_confirm_title"),
            tr("usage_history.clear_confirm_message"),
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.usage_manager.clear_history()
            self._refresh_usage_history()
        except OSError as error:
            QMessageBox.warning(self, tr("usage_history.clear_failed"), str(error))
