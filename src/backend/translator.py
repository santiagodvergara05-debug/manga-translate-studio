"""
Translation workspace panel, dialogue card manager, and AI workflow coordination.

Coordinates UI inputs, multimodal inference triggers, and synchronization between
active editor fields and per-page in-memory translation state. Manga Cleaner script
parsing and persistence live in ``translation_script.py``.
"""

import os
import re

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox, QComboBox, QLineEdit, QScrollArea,
    QFrame, QDialog, QTextEdit, QPlainTextEdit, QTabWidget, QCheckBox
)

from src.utils.config import Config
from src.utils.paths import Paths
from src.utils.logger import logger
from src.backend.prompt_manager import PromptManager, get_active_user_rules, get_subtext_priority
from src.backend.credential_manager import CredentialManager
from src.backend.providers.base_provider import ProviderStatus, TranslationResult
from src.frontend.thinking_viewer import ThinkingViewerDialog
from src.backend.ai_client import MultimodalTranslationWorker, AIClientManager
from src.frontend.api_settings import APISettingsDialog
from src.backend.languages import (
    get_source_display_names, 
    get_target_display_names,
    is_asian_source,
)
from src.utils.i18n import tr, get_user_setting, save_user_setting


class TranslationCardsScrollArea(QScrollArea):
    """Allow dragging the translation cards in reading mode."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.reading_drag_enabled = False
        self._drag_y = None
        self._drag_scroll = 0

    def set_reading_drag_enabled(self, enabled: bool):
        self.reading_drag_enabled = bool(enabled)
        if not enabled:
            self._finish_drag()

    def _finish_drag(self):
        if getattr(self, "_drag_y", None) is not None:
            self._drag_y = None
            self.viewport().unsetCursor()

    def mousePressEvent(self, event):
        if self.reading_drag_enabled and event.button() == Qt.MouseButton.LeftButton:
            self._drag_y = event.globalPosition().y()
            self._drag_scroll = self.verticalScrollBar().value()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_y is not None:
            if event.buttons() & Qt.MouseButton.LeftButton:
                self.verticalScrollBar().setValue(
                    self._drag_scroll + round(self._drag_y - event.globalPosition().y())
                )
                event.accept()
                return
            self._finish_drag()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag_y is not None and event.button() == Qt.MouseButton.LeftButton:
            self._finish_drag()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def viewportEvent(self, event):
        if event.type() in (QEvent.Type.UngrabMouse, QEvent.Type.Hide):
            self._finish_drag()
        return super().viewportEvent(event)


# /////////////////////////////////#
#       RULES & USER DIALOG        #
# /////////////////////////////////#

class RulesDialog(QDialog):
    """Configuration dialog for customizing engine constraints and user-defined glossary rules."""

    def __init__(
        self,
        user_rules: str,
        core_rules: str,
        options: dict = None,
        parent=None,
        *,
        prompt_manager: PromptManager = None,
        src_lang: str = "English",
        tgt_lang: str = "Spanish (Neutral)",
        medium: str = "Manhwa",
        response_mode: str = "translation",
    ):
        super().__init__(parent)
        self.preview_manager = prompt_manager or PromptManager()
        self.preview_manager.core_rules = core_rules
        self.preview_src_lang = src_lang
        self.preview_tgt_lang = tgt_lang
        self.preview_medium = medium
        self.response_mode = response_mode
        self.setWindowTitle(tr("translator.rules_system_prompt_configuration"))
        self.resize(760, 580)
        self.setStyleSheet(f"background-color: {Config.COLOR_PANEL}; color: {Config.COLOR_TEXT};")

        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(
            f"QTabBar::tab {{ background: #1b1b22; color: #a0a0b0; padding: 6px 12px; }} "
            f"QTabBar::tab:selected {{ background: #2a2a35; color: {Config.COLOR_ACCENT}; font-weight: bold; }}"
        )

        from src.backend.prompt_manager import DEFAULT_EXTRACTION_OPTIONS
        option_values = dict(DEFAULT_EXTRACTION_OPTIONS)
        if isinstance(options, dict):
            option_values.update(options)

        tab_user = QWidget()
        lay_u = QVBoxLayout(tab_user)
        self.user_rules_enabled = QCheckBox(tr("translator.enable_user_rules"))
        self.user_rules_enabled.setChecked(option_values["user_rules_enabled"])
        lay_u.addWidget(self.user_rules_enabled)
        rules_editor_style = (
            f"background-color: {Config.COLOR_BG}; border: 1px solid #2a2a35; "
            "font-family: Consolas, monospace; font-size: 11px; padding: 6px;"
        )
        lbl_u = QLabel(tr("translator.custom_style_guidelines_lore_glossary_an"))
        lbl_u.setWordWrap(True)
        lbl_u.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 11px;")
        self.txt_user_rules = QTextEdit()
        self.txt_user_rules.setPlaceholderText(
            tr("translator.optional_write_character_names_glossary")
        )
        self.txt_user_rules.setStyleSheet(rules_editor_style)
        self.txt_user_rules.setPlainText(user_rules)
        self.txt_user_rules.setEnabled(self.user_rules_enabled.isChecked())
        self.user_rules_enabled.toggled.connect(self.txt_user_rules.setEnabled)
        lay_u.addWidget(lbl_u)
        lay_u.addWidget(self.txt_user_rules)

        tab_prompt = QWidget()
        lay_p = QVBoxLayout(tab_prompt)
        lbl_p = QLabel(tr("translator.base_prompt_sent_to_the_model"))
        lbl_p.setWordWrap(True)
        lbl_p.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 11px;")
        lay_p.addWidget(lbl_p)

        lbl_medium = QLabel(tr("translator.current_medium_medium", medium=medium))
        lbl_medium.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 10px;")
        lay_p.addWidget(lbl_medium)

        self.txt_prompt_preview = QTextEdit()
        self.txt_prompt_preview.setReadOnly(True)
        self.txt_prompt_preview.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.txt_prompt_preview.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.txt_prompt_preview.setStyleSheet(f"background-color: {Config.COLOR_BG}; border: 1px solid #2a2a35; font-family: Consolas, monospace; font-size: 11px; padding: 6px;")
        lay_p.addWidget(self.txt_prompt_preview, 1)

        tab_options = QWidget()
        lay_o = QVBoxLayout(tab_options)
        options_scroll = QScrollArea()
        options_scroll.setWidgetResizable(True)
        options_scroll.setFrameShape(QFrame.NoFrame)
        options_content = QWidget()
        options_content.setMinimumWidth(0)
        options_layout = QVBoxLayout(options_content)
        options_layout.setContentsMargins(10, 8, 10, 8)
        options_layout.setSpacing(6)
        options_scroll.setWidget(options_content)
        lay_o.addWidget(options_scroll)
        lbl_o = QLabel(
            tr("translator.choose_which_content_and_optional_output")
        )
        lbl_o.setWordWrap(True)
        lbl_o.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 11px;")
        options_layout.addWidget(lbl_o)

        option_specs = [
            ("sfx", tr("translator.option_sfx_title"), tr("translator.option_sfx_description")),
            ("sfx_meaning", tr("translator.option_sfx_meaning_title"), tr("translator.option_sfx_meaning_description")),
            ("deduplicate_sfx", tr("translator.option_deduplicate_sfx_title"), tr("translator.option_deduplicate_sfx_description")),
            ("sfx_english_equivalent", tr("translator.option_sfx_english_equivalent_title"), tr("translator.option_sfx_english_equivalent_description")),
            ("narration", tr("translator.option_narration_title"), tr("translator.option_narration_description")),
            ("outside", tr("translator.option_outside_title"), tr("translator.option_outside_description")),
            ("variants", tr("translator.option_variants_title"), tr("translator.option_variants_description")),
            ("subtext", tr("translator.option_subtext_title"), tr("translator.option_subtext_description")),
            ("r19_mode", tr("translator.option_r19_title"), tr("translator.option_r19_description")),
        ]
        self.option_checks = {}
        self.option_details = {}
        self.option_rows = {}

        def add_option(target_layout, key, title, description):
            checkbox = QCheckBox(title)
            default_checked = key != "subtext_user"
            checkbox.setChecked(bool(option_values.get(key, default_checked)))
            checkbox.setStyleSheet("font-size: 11px; font-weight: bold;")
            detail = QLabel(description)
            detail.setWordWrap(True)
            detail.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 10px; margin-left: 22px;")
            target_layout.addWidget(checkbox)
            target_layout.addWidget(detail)
            self.option_checks[key] = checkbox
            self.option_details[key] = detail
            checkbox.toggled.connect(self._update_prompt_preview)

        add_option(
            options_layout,
            "vertical_text",
            tr("translator.option_vertical_text_title"),
            tr("translator.option_vertical_text_description"),
        )
        add_option(options_layout, *option_specs[0])

        # Draw the SFX-only settings as child branches so their dependency is visible.
        dependent_options = QWidget()
        dependent_layout = QVBoxLayout(dependent_options)
        dependent_layout.setContentsMargins(24, 0, 0, 0)
        dependent_layout.setSpacing(4)
        for index, (key, title, description) in enumerate(option_specs[1:4]):
            branch_widget = QWidget()
            branch_row = QHBoxLayout(branch_widget)
            branch_row.setContentsMargins(0, 0, 0, 0)
            branch_row.setSpacing(8)
            connector = QLabel("└─" if index == 2 else "├─")
            connector.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-family: Consolas, monospace;")
            branch_row.addWidget(connector, 0, Qt.AlignmentFlag.AlignTop)
            branch_content = QVBoxLayout()
            branch_content.setContentsMargins(0, 0, 0, 0)
            branch_content.setSpacing(2)
            branch_row.addLayout(branch_content, 1)
            dependent_layout.addWidget(branch_widget)
            add_option(branch_content, key, title, description)
            self.option_rows[key] = branch_widget
        options_layout.addWidget(dependent_options)
        self.sfx_dependent_options = dependent_options

        for key, title, description in option_specs[4:7]:
            add_option(options_layout, key, title, description)

        add_option(options_layout, *option_specs[7])
        subtext_user_widget = QWidget()
        subtext_user_row = QHBoxLayout(subtext_user_widget)
        subtext_user_row.setContentsMargins(24, 0, 0, 0)
        subtext_user_row.setSpacing(8)
        subtext_user_row.addWidget(QLabel("└─"), 0, Qt.AlignmentFlag.AlignTop)
        subtext_user_layout = QVBoxLayout()
        subtext_user_layout.setContentsMargins(0, 0, 0, 0)
        subtext_user_layout.setSpacing(2)
        subtext_user_row.addLayout(subtext_user_layout, 1)
        options_layout.addWidget(subtext_user_widget)
        add_option(
            subtext_user_layout,
            "subtext_user",
            tr("translator.option_subtext_user_title"),
            tr("translator.option_subtext_user_description"),
        )
        tab_subtext = QWidget()
        subtext_layout = QVBoxLayout(tab_subtext)
        subtext_hint = QLabel(tr("translator.option_subtext_user_description"))
        subtext_hint.setWordWrap(True)
        subtext_hint.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 11px;")
        subtext_layout.addWidget(subtext_hint)
        self.txt_subtext_priority = QPlainTextEdit()
        self.txt_subtext_priority.setStyleSheet(rules_editor_style)
        self.txt_subtext_priority.setPlainText(option_values["subtext_priority"])
        self.txt_subtext_priority.setPlaceholderText(tr("translator.subtext_priority_placeholder"))
        self.txt_subtext_priority.setAccessibleName(tr("translator.subtext_priority_tab"))
        subtext_layout.addWidget(self.txt_subtext_priority, 1)
        subtext_layout.addStretch(1)
        self.option_rows["subtext_user"] = subtext_user_widget
        add_option(options_layout, *option_specs[8])

        if self.response_mode == "extraction":
            for key in ("outside", "variants", "subtext", "subtext_user", "r19_mode"):
                self.option_checks[key].hide()
                self.option_details[key].hide()
            subtext_user_widget.hide()
            for key in ("sfx_meaning", "sfx_english_equivalent"):
                self.option_rows[key].hide()

        options_layout.addStretch(1)
        self.option_checks["sfx"].toggled.connect(self._sync_sfx_dependent_options)
        self._sync_sfx_dependent_options(self.option_checks["sfx"].isChecked())
        self.option_checks["subtext"].toggled.connect(self._sync_subtext_user_option)
        self.tabs.addTab(tab_options, tr("translator.extraction_options"))
        self.user_tab_index = self.tabs.addTab(tab_user, tr("translator.user_rules_tone_lore"))
        self.subtext_tab_index = self.tabs.addTab(tab_subtext, tr("translator.subtext_priority_tab"))
        self.prompt_tab_index = self.tabs.addTab(tab_prompt, tr("translator.system_prompt_read_only"))
        self.option_checks["subtext_user"].toggled.connect(self._sync_subtext_priority_tab)
        self._sync_subtext_user_option(self.option_checks["subtext"].isChecked())
        if self.response_mode == "extraction":
            self.tabs.setTabEnabled(self.user_tab_index, False)
            self.tabs.setTabToolTip(
                self.user_tab_index, tr("translator.translation_rules_not_used_for_extraction")
            )
        lay.addWidget(self.tabs)

        self.txt_user_rules.textChanged.connect(self._update_prompt_preview)

        btn_row = QHBoxLayout()
        self.btn_restore = QPushButton(tr("translator.restore_defaults"))
        self.btn_restore.clicked.connect(self._restore_defaults)
        self.btn_copy_prompt = QPushButton(tr("translator.copy_to_clipboard"))
        self.btn_copy_prompt.clicked.connect(self._copy_prompt_to_clipboard)
        self.lbl_prompt_copied = QLabel(tr("translator.prompt_copied_to_clipboard"))
        self.lbl_prompt_copied.setStyleSheet("color: #00e676; font-size: 10px; font-weight: bold;")
        self.lbl_prompt_copied.hide()
        btn_save = QPushButton(tr("translator.save_rules_to_disk"))
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setStyleSheet("background-color: #00d2ff; color: black; font-weight: bold; padding: 6px 16px;")
        btn_save.clicked.connect(self.accept)
        btn_cancel = QPushButton(tr("translator.cancel"))
        btn_cancel.clicked.connect(self.reject)

        btn_row.addWidget(self.btn_restore)
        btn_row.addWidget(self.btn_copy_prompt)
        btn_row.addWidget(self.lbl_prompt_copied)
        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        lay.addLayout(btn_row)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self._on_tab_changed(self.tabs.currentIndex())

    def _current_options(self) -> dict:
        options = {key: checkbox.isChecked() for key, checkbox in self.option_checks.items()}
        if self.response_mode == "translation":
            options["subtext_priority"] = self.txt_subtext_priority.toPlainText().strip()
            options["user_rules_enabled"] = self.user_rules_enabled.isChecked()
        return options

    def _sync_sfx_dependent_options(self, sfx_enabled: bool):
        """Locks SFX-specific options when SFX extraction is disabled."""
        meaning_checkbox = self.option_checks["sfx_meaning"]
        deduplicate_checkbox = self.option_checks["deduplicate_sfx"]
        english_equivalent_checkbox = self.option_checks["sfx_english_equivalent"]
        self.sfx_dependent_options.setEnabled(sfx_enabled)
        if not sfx_enabled:
            meaning_checkbox.setChecked(False)
            deduplicate_checkbox.setChecked(False)
            english_equivalent_checkbox.setChecked(False)
        meaning_checkbox.setEnabled(sfx_enabled)
        deduplicate_checkbox.setEnabled(sfx_enabled)
        has_compatible_source = is_asian_source(self.preview_src_lang)
        translation_only_enabled = self.response_mode == "translation"
        meaning_checkbox.setEnabled(sfx_enabled and translation_only_enabled)
        deduplicate_checkbox.setEnabled(sfx_enabled)
        english_equivalent_checkbox.setEnabled(
            sfx_enabled and has_compatible_source and translation_only_enabled
        )
        if not has_compatible_source:
            english_equivalent_checkbox.setToolTip(
                tr("translator.option_sfx_english_equivalent_description")
            )
        else:
            english_equivalent_checkbox.setToolTip("")
        meaning_checkbox.setToolTip(
            tr("translator.enable_sound_effects_and_onomatopoeias_f")
            if not sfx_enabled else
            tr("translator.show_a_concise_sound_effect_meaning")
        )

    def _sync_subtext_user_option(self, subtext_enabled: bool):
        """Keep user-prioritized subtext dependent on the existing subtext field."""
        checkbox = self.option_checks["subtext_user"]
        enabled = subtext_enabled and self.response_mode == "translation"
        self.option_rows["subtext_user"].setEnabled(enabled)
        checkbox.setEnabled(enabled)
        if not subtext_enabled and checkbox.isChecked():
            checkbox.setChecked(False)
        self._sync_subtext_priority_tab()

    def _sync_subtext_priority_tab(self, *_):
        self.tabs.setTabEnabled(
            self.subtext_tab_index,
            self.response_mode == "translation"
            and self.option_checks["subtext"].isChecked()
            and self.option_checks["subtext_user"].isChecked()
        )

    def _update_prompt_preview(self, *_):
        """Rebuilds the read-only prompt preview from the current unsaved controls."""
        if self.tabs.currentIndex() != self.prompt_tab_index:
            return
        if self.response_mode == "extraction":
            prompt = self.preview_manager.build_extraction_prompt(
                src_lang=self.preview_src_lang,
                medium=self.preview_medium,
                options=self._current_options(),
            )
        else:
            prompt = self.preview_manager.build_full_prompt(
                src_lang=self.preview_src_lang,
                tgt_lang=self.preview_tgt_lang,
                medium=self.preview_medium,
                user_rules=self.txt_user_rules.toPlainText().strip(),
                options=self._current_options(),
            )
        self.txt_prompt_preview.setPlainText(prompt)

    def _on_tab_changed(self, tab_index: int):
        prompt_visible = tab_index == self.prompt_tab_index
        self.btn_restore.setEnabled(not prompt_visible)
        self.btn_copy_prompt.setVisible(prompt_visible)
        if prompt_visible:
            self._update_prompt_preview()
        else:
            self.lbl_prompt_copied.hide()

    def _copy_prompt_to_clipboard(self):
        """Copies the exact read-only prompt preview to the system clipboard."""
        if self.tabs.currentIndex() != self.prompt_tab_index:
            return
        QApplication.clipboard().setText(self.txt_prompt_preview.toPlainText())
        self.lbl_prompt_copied.show()

    def _restore_defaults(self):
        """Restores defaults for the currently selected editable settings tab."""
        from src.backend.prompt_manager import (
            DEFAULT_USER_RULES,
            DEFAULT_EXTRACTION_OPTIONS,
            DEFAULT_TEXT_EXTRACTION_OPTIONS,
        )
        if self.tabs.currentIndex() == self.user_tab_index:
            self.txt_user_rules.setPlainText(DEFAULT_USER_RULES)
            self.user_rules_enabled.setChecked(DEFAULT_EXTRACTION_OPTIONS["user_rules_enabled"])
        elif self.tabs.currentIndex() == self.subtext_tab_index:
            self.txt_subtext_priority.clear()
        elif self.tabs.currentIndex() == 0:
            defaults = (
                DEFAULT_TEXT_EXTRACTION_OPTIONS
                if self.response_mode == "extraction"
                else DEFAULT_EXTRACTION_OPTIONS
            )
            for key, checkbox in self.option_checks.items():
                checkbox.setChecked(defaults.get(key, False))
            if self.response_mode == "translation":
                self.txt_subtext_priority.clear()

    def get_results(self) -> tuple[str, dict]:
        """Return global user rules and feature options."""
        return self.txt_user_rules.toPlainText().strip(), self._current_options()


# /////////////////////////////////#
#     TRANSLATOR UI WORKSPACE      #
# /////////////////////////////////#

class TranslatorPanel(QWidget):
    """Primary right-hand panel for AI inference orchestration, editing, and script persistence."""

    def __init__(self, main_window):
        super().__init__()
        self.mw = main_window
        self.path_dialogues_map = {}
        self.current_bubbles_widgets = []
        self.active_worker = None
        self.page_bubbles_data = {}
        self.page_token_usage = {}
        self.page_thinking_data = {}
        self.page_language_pairs = {}
        self.pending_language_pairs = {}
        self.response_mode = "translation"
        self.reading_mode = False
        self.configuration_hidden = False
        self.page_extraction_data = {}
        self.translations_root = get_user_setting("translations_root", Paths.TRANSLATIONS)
        if not isinstance(self.translations_root, str) or not self.translations_root.strip():
            self.translations_root = Paths.TRANSLATIONS
        self.translations_root = os.path.abspath(os.path.expanduser(self.translations_root))
        os.makedirs(self.translations_root, exist_ok=True)

        # Core isolated managers
        self.prompt_manager = PromptManager()
        self.cred_manager = CredentialManager()

        self._loading_config = False

        self.init_ui()
        self._load_session_credentials()
        self.update_token_estimate()

    def _load_session_credentials(self):
        """Loads configuration from persistent storage and synchronizes widget states."""
        self._loading_config = True
        try:
            cfg = self.cred_manager.data

            mode = cfg.get("mode", "Manhwa")
            src_lang = cfg.get("src_lang", "English")
            tgt_lang = cfg.get("tgt_lang", "Spanish (Neutral)")
            workflow_mode = cfg.get("workflow_mode", "translation")

            # Persist the stable medium ID, not its localized display label.
            m_idx = self.mode_combo.findData(mode)
            if m_idx < 0:  # Compatibility with older session values.
                m_idx = self.mode_combo.findText(mode)
            if m_idx >= 0:
                self.mode_combo.setCurrentIndex(m_idx)

            workflow_index = self.workflow_mode_combo.findData(workflow_mode)
            if workflow_index >= 0:
                self.workflow_mode_combo.setCurrentIndex(workflow_index)

            for i in range(self.src_lang_combo.count()):
                if src_lang.lower() in self.src_lang_combo.itemText(i).lower():
                    self.src_lang_combo.setCurrentIndex(i)
                    break

            for i in range(self.tgt_lang_combo.count()):
                if tgt_lang.lower() in self.tgt_lang_combo.itemText(i).lower():
                    self.tgt_lang_combo.setCurrentIndex(i)
                    break

            self._refresh_api_summary()

        except Exception as e:
            logger.error(f"[TRANSLATOR] Error loading session credentials: {e}")
        finally:
            self._loading_config = False

    def _save_session_credentials(self):
        """Serializes current UI credentials dynamically into the persistent credential manager."""
        if self._loading_config:
            return

        try:
            payload = {
                "mode": self.mode_combo.currentData(),
                "src_lang": self.src_lang_combo.currentText(),
                "tgt_lang": self.tgt_lang_combo.currentText(),
                "workflow_mode": self.workflow_mode_combo.currentData(),
            }

            self.cred_manager.save(payload)
            self.update_token_estimate()
        except Exception as e:
            logger.error(f"[TRANSLATOR] Error saving session config: {e}")

    @property
    def is_extraction_mode(self) -> bool:
        return self.response_mode == "extraction"

    def _on_workflow_mode_changed(self, *_):
        """Switch between translation and source-text extraction workflows."""
        if not hasattr(self, "workflow_mode_combo"):
            return
        if hasattr(self, "current_bubbles_widgets"):
            self.save_current_page_editor()
        next_response_mode = self.workflow_mode_combo.currentData() or "translation"
        if next_response_mode == "extraction" and self.reading_mode:
            self.btn_read_mode.setChecked(False)
        self.response_mode = self.workflow_mode_combo.currentData() or "translation"
        self._sync_workflow_ui()
        if not self._loading_config:
            self._save_session_credentials()
        current_path = getattr(self.mw, "current_img_path", None)
        if current_path:
            self.load_page_state(current_path)
        self.update_token_estimate()

    def _sync_workflow_ui(self):
        """Show only controls belonging to the active workflow."""
        extraction = self.response_mode == "extraction"
        self.btn_read_mode.setEnabled(not extraction)
        self.lbl_to.setVisible(not extraction)
        self.tgt_lang_combo.setVisible(not extraction)
        self.btn_add_bubble.setVisible(not extraction)
        self.btn_translate_page.setText(
            tr("translator.extract_active_page") if extraction
            else tr("translator.translate_active_page")
        )
        if hasattr(self.mw, "btn_batch"):
            self.mw.btn_batch.setText(
                tr("main.run_batch_extraction") if extraction
                else tr("common.run_batch_translate")
            )
        if hasattr(self.mw, "btn_export_text"):
            self.mw.btn_export_text.setVisible(True)
        self.lbl_bubbles.setText(
            tr("translator.extracted_source_entities") if extraction
            else tr("translator.2_detected_text_entities_variants")
        )
        self._apply_reading_mode_to_cards()
        self._refresh_rule_indicators()

    def _refresh_rule_indicators(self):
        options = self.prompt_manager.get_options(self.response_mode)
        self.mw.rule_indicators.set_options(
            options, user_rules_active=bool(get_active_user_rules(options, self.prompt_manager.user_rules))
        )

    def _set_configuration_hidden(self, hidden: bool):
        """Collapse or reveal provider and translation settings without changing them."""
        self.configuration_hidden = bool(hidden)
        self.config_panel.setVisible(not self.configuration_hidden)
        self.btn_hide_config.setText(
            tr("translator.show_configuration")
            if self.configuration_hidden
            else tr("translator.hide_configuration")
        )

    def _set_reading_mode(self, enabled: bool):
        """Switch translation cards between editable and reading-only views."""
        enabled = bool(enabled) and not self.is_extraction_mode
        if self.btn_read_mode.isChecked() != enabled:
            self.btn_read_mode.blockSignals(True)
            self.btn_read_mode.setChecked(enabled)
            self.btn_read_mode.blockSignals(False)
        if enabled and not self.reading_mode:
            self.save_current_page_editor()
        self.reading_mode = enabled
        self.btn_read_mode.setText(
            tr("translator.exit_reading_mode")
            if enabled
            else tr("translator.reading_mode")
        )
        self._apply_reading_mode_to_cards()

    def _apply_reading_mode_to_cards(self):
        """Show direct translations and notes while hiding source and variant editors."""
        reading = self.reading_mode and not self.is_extraction_mode
        if hasattr(self, "scroll"):
            self.scroll.set_reading_drag_enabled(reading)
        if hasattr(self, "btn_add_bubble"):
            self.btn_add_bubble.setVisible(not self.is_extraction_mode and not reading)
        for card in self.current_bubbles_widgets:
            for attribute in ("lbl_original", "orig_edit", "variant_combo", "line_edit", "delete_button"):
                widget = getattr(card, attribute, None)
                if widget is not None:
                    widget.setVisible(not reading)
            translation_label = getattr(card, "reading_translation", None)
            if translation_label is not None:
                translation_label.setVisible(reading and bool(translation_label.text().strip()))

    def store_extraction_result(self, image_path: str, result: TranslationResult) -> None:
        """Store one extraction result in the active page session."""
        self.page_extraction_data[image_path] = result.bubbles or []

    def clear_project_data(self):
        """Discard page data when the workspace is reset or a new project is opened."""
        self.path_dialogues_map.clear()
        self.page_bubbles_data.clear()
        self.page_extraction_data.clear()
        self.page_thinking_data.clear()
        self.page_language_pairs.clear()
        self.pending_language_pairs.clear()
        self.page_token_usage.clear()
        self.btn_see_thinking.hide()
        self.populate_bubble_editor([])
        self.lbl_api_status.clear()
        self.lbl_api_status.hide()
        self.update_token_estimate()

    def get_active_api_config(self) -> dict:
        """Returns the selected provider and its saved connection details."""
        provider_id = str(self.cred_manager.data.get("provider", "gemini")).lower()
        provider = AIClientManager.get_provider(provider_id)
        creds = self.cred_manager.get_provider_credentials(provider_id)
        if provider_id == "openrouter":
            provider.restore_selected_model_metadata(
                str(creds.get("model", "")).strip(), creds.get("openrouter_model_metadata", {})
            )
        requires_endpoint = bool(getattr(provider, "requires_endpoint", False))
        is_lan = bool(getattr(provider, "has_lan_mode", False) and creds.get("lan_mode", True))
        default_models = getattr(provider, "default_models", []) or [""]
        config = {
            "provider_id": provider_id,
            "provider_name": getattr(provider, "display_name", provider_id.title()),
            "model": str(creds.get("model", "")).strip()
            or default_models[0],
            "api_key": "",
            "endpoint_url": "",
            "token": "",
            "is_lan": is_lan,
            "thinking_level": str(creds.get("thinking_level", "minimal")).lower(),
            "ollama_thinking": (
                creds.get("ollama_thinking")
                if str(creds.get("ollama_thinking_model", "")) == str(creds.get("model", ""))
                else None
            ),
            "openrouter_reasoning": (
                creds.get("openrouter_reasoning")
                if str(creds.get("openrouter_reasoning_model", "")) == str(creds.get("model", ""))
                else None
            ),
            "request_pacing": str(self.cred_manager.data.get("request_pacing", "low")).lower(),
            "connection_profile_id": self.cred_manager.get_active_connection_profile_id() or f"legacy-{provider_id}",
        }
        if requires_endpoint:
            config["endpoint_url"] = (
                getattr(provider, "default_endpoint", "http://localhost:11434")
                if is_lan else str(creds.get("url", "")).strip()
            )
            config["token"] = "" if is_lan else str(creds.get("token", "")).strip()
            config["has_credentials"] = is_lan or bool(config["token"])
        else:
            config["api_key"] = str(creds.get("key", "")).strip()
            config["has_credentials"] = bool(config["api_key"])
        if not getattr(provider, "is_available", True):
            config["has_credentials"] = False
        saved_profiles = self.cred_manager.get_connection_profiles()
        active_profile = saved_profiles.get(config["connection_profile_id"], {})
        config["connection_profile_name"] = str(active_profile.get("name") or "Legacy / unassigned")
        return config

    def _refresh_api_summary(self):
        """Updates the compact provider summary shown in the translation panel."""
        if not hasattr(self, "api_summary"):
            return
        config = self.get_active_api_config()
        model = config["model"] or tr("main.no_model_selected")
        state = tr("main.status_ready") if config["has_credentials"] else tr("main.status_credentials_needed")
        self.api_summary.setText(f"{config['provider_name']} · {model} · {state}")

    def on_open_api_settings(self):
        """Opens provider settings without exposing credentials in the main panel."""
        dialog = APISettingsDialog(self.cred_manager, self)
        if dialog.exec() == QDialog.Accepted:
            self._refresh_api_summary()
            self.update_token_estimate()
            if hasattr(self.mw, "refresh_usage_summary"):
                self.mw.refresh_usage_summary()

    def get_full_prompt(self) -> str:
        """Constructs system prompt utilizing the isolated prompt manager."""
        if self.response_mode == "extraction":
            return self.prompt_manager.build_extraction_prompt(
                src_lang=self.src_lang_combo.currentText(),
                medium=self.mode_combo.currentData(),
                options=self.prompt_manager.get_options("extraction"),
            )
        return self.prompt_manager.build_full_prompt(
            src_lang=self.src_lang_combo.currentText(),
            tgt_lang=self.tgt_lang_combo.currentText(),
            medium=self.mode_combo.currentData(),
        )

    def current_language_pair(self) -> tuple[str, str]:
        return self.src_lang_combo.currentText(), self.tgt_lang_combo.currentText()

    def build_request_prompts(self, path: str) -> tuple[str, str]:
        """Separates stable system rules from per-page continuity and image instructions."""
        system_prompt = self.get_full_prompt()
        if self.response_mode == "extraction":
            return system_prompt, "Transcribe the attached comic page using the system instructions."
        page_context = self.prompt_manager.build_continuity_context(
            current_path=path,
            all_project_paths=self._get_all_project_paths(),
            page_bubbles_data=self.page_bubbles_data,
            page_language_pairs=self.page_language_pairs,
            language_pair=self.current_language_pair(),
        ).strip()
        user_prompt = page_context or "Translate the attached page according to the system instructions."
        return system_prompt, user_prompt

    def update_token_estimate(self, path: str = None, prompt: str = None):
        """Shows a preflight estimate for the current page and its continuity context."""
        path = path or self.mw.current_img_path
        if prompt is None:
            prompt = "\n\n".join(self.build_request_prompts(path)) if path else self.get_full_prompt()
        total, txt_tok, img_tok = AIClientManager.estimate_tokens(prompt, path)
        self.lbl_token_counter.setText(tr("translator.est_tokens_total_text_txt_tok", total=format(total, ','), txt_tok=format(txt_tok, ','), img_tok=format(img_tok, ',')))
        self.lbl_token_counter.setStyleSheet("color: #00d4ff; font-size: 9px; font-weight: bold;")
        self.lbl_token_counter.setToolTip(
            tr("translator.approximate_input_tokens_before_sending")
        )

    def show_token_usage(self, usage: dict):
        """Displays provider-reported usage, keeping thinking separate from visible output."""
        usage = usage or {}
        input_tokens = int(usage.get("prompt_tokens", 0) or 0)
        output_tokens = int(usage.get("output_tokens", 0) or 0)
        thinking_tokens = int(usage.get("thought_tokens", 0) or 0)
        total_tokens = int(usage.get("total_tokens", 0) or 0)
        if not any((input_tokens, output_tokens, thinking_tokens, total_tokens)):
            return False

        parts = [f"In {input_tokens:,}", f"Out {output_tokens:,}"]
        if "cache_tokens" in usage:
            cached_tokens = min(input_tokens, int(usage.get("cache_tokens", 0) or 0))
            cache_percent = 100 * cached_tokens / input_tokens if input_tokens else 0
            parts.insert(1, f"Cache {cached_tokens:,} ({cache_percent:.0f}%)")
        if thinking_tokens:
            parts.append(f"Think {thinking_tokens:,}")
        parts.append(f"Total {total_tokens or input_tokens + output_tokens + thinking_tokens:,}")
        self.lbl_token_counter.setText(tr("translator.real_join", join=' · '.join(parts)))
        self.lbl_token_counter.setStyleSheet("color: #00e676; font-size: 9px; font-weight: bold;")
        self.lbl_token_counter.setToolTip(
            tr("translator.usage_reported_by_the_provider_cache")
        )
        return True

    def init_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        title = QLabel(tr("translator.ai_multimodal_translator"))
        title.setStyleSheet(f"color: {Config.COLOR_ACCENT}; font-size: 11px; font-weight: bold;")
        header_row = QHBoxLayout()
        header_row.addWidget(title, 1)
        self.btn_hide_config = QPushButton(tr("translator.hide_configuration"))
        self.btn_hide_config.setCheckable(True)
        self.btn_hide_config.toggled.connect(self._set_configuration_hidden)
        self.btn_read_mode = QPushButton(tr("translator.reading_mode"))
        self.btn_read_mode.setCheckable(True)
        self.btn_read_mode.toggled.connect(self._set_reading_mode)
        header_row.addWidget(self.btn_hide_config)
        header_row.addWidget(self.btn_read_mode)
        lay.addLayout(header_row)

        self.config_panel = QWidget()
        config_lay = QVBoxLayout(self.config_panel)
        config_lay.setContentsMargins(0, 0, 0, 0)
        config_lay.setSpacing(6)
        lay.addWidget(self.config_panel)

        lbl_api = QLabel(tr("translator.1_ai_engine_format_rules"))
        lbl_api.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 9px; font-weight: bold;")
        config_lay.addWidget(lbl_api)

        row_top = QHBoxLayout()

        self.mode_combo = QComboBox()
        # Keep provider/prompt-facing medium IDs stable while translating labels.
        for label_key, medium_id in (
            ("translator.manhwa", "Manhwa"),
            ("translator.manga", "Manga"),
            ("translator.comic", "Comic"),
            ("translator.manhua", "Manhua"),
        ):
            self.mode_combo.addItem(tr(label_key), medium_id)
        self.mode_combo.currentIndexChanged.connect(self._save_session_credentials)

        self.btn_api_settings = QPushButton(tr("translator.api_settings"))
        self.btn_api_settings.setStyleSheet("background-color: #1e1e26; border: 1px solid #333342; font-size: 11px; font-weight: bold; padding: 4px 10px;")
        self.btn_api_settings.clicked.connect(self.on_open_api_settings)

        self.btn_rules = QPushButton(tr("translator.rules"))
        self.btn_rules.setStyleSheet("background-color: #1e1e26; border: 1px solid #333342; font-size: 11px; font-weight: bold; padding: 4px 10px;")
        self.btn_rules.clicked.connect(self.on_open_rules_dialog)

        row_top.addWidget(self.mode_combo, 1)
        row_top.addWidget(self.btn_api_settings, 1)
        row_top.addWidget(self.btn_rules, 1)
        config_lay.addLayout(row_top)

        self.api_summary = QLabel("")
        self.api_summary.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 9px;")
        self.api_summary.setWordWrap(True)
        config_lay.addWidget(self.api_summary)

        row_workflow = QHBoxLayout()
        lbl_workflow = QLabel(tr("translator.workflow_mode"))
        lbl_workflow.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 10px;")
        self.workflow_mode_combo = QComboBox()
        self.workflow_mode_combo.addItem(tr("translator.workflow_translate"), "translation")
        self.workflow_mode_combo.addItem(tr("translator.workflow_extract_text"), "extraction")
        self.workflow_mode_combo.currentIndexChanged.connect(self._on_workflow_mode_changed)
        row_workflow.addWidget(lbl_workflow)
        row_workflow.addWidget(self.workflow_mode_combo, 1)
        config_lay.addLayout(row_workflow)

        # Extended Language Selectors
        row_lang = QHBoxLayout()
        lbl_from = QLabel(tr("translator.from"))
        lbl_from.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 10px;")
        self.src_lang_combo = QComboBox()
        self.src_lang_combo.addItems(get_source_display_names())
        self.src_lang_combo.currentIndexChanged.connect(self._save_session_credentials)

        self.lbl_to = QLabel(tr("translator.to"))
        self.lbl_to.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 10px;")
        self.tgt_lang_combo = QComboBox()
        self.tgt_lang_combo.addItems(get_target_display_names())
        self.tgt_lang_combo.currentIndexChanged.connect(self._save_session_credentials)

        row_lang.addWidget(lbl_from)
        row_lang.addWidget(self.src_lang_combo, 1)
        row_lang.addWidget(self.lbl_to)
        row_lang.addWidget(self.tgt_lang_combo, 1)
        config_lay.addLayout(row_lang)

        self.lbl_token_counter = QLabel()
        self.lbl_token_counter.setStyleSheet("color: #00d4ff; font-size: 9px; font-weight: bold;")
        config_lay.addWidget(self.lbl_token_counter)

        self.btn_translate_page = QPushButton(tr("translator.translate_active_page"))
        self.btn_translate_page.setObjectName("PrimaryBtn")
        self.btn_translate_page.setFixedHeight(34)
        self.btn_translate_page.clicked.connect(self.translate_current_page)
        config_lay.addWidget(self.btn_translate_page)

        self.lbl_api_status = QLabel("")
        self.lbl_api_status.setStyleSheet("font-size: 10px; font-weight: bold; padding: 2px;")
        self.lbl_api_status.setAlignment(Qt.AlignCenter)
        self.lbl_api_status.setWordWrap(True)
        self.lbl_api_status.setVisible(False)
        config_lay.addWidget(self.lbl_api_status)

        # --- SECTION 2: BUBBLES & VARIANTS ---
        row_ent_head = QHBoxLayout()
        self.lbl_bubbles = QLabel(tr("translator.2_detected_text_entities_variants"))
        self.lbl_bubbles.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 9px; font-weight: bold;")
        
        self.btn_add_bubble = QPushButton(tr("translator.add_dialogue"))
        self.btn_add_bubble.setToolTip(tr("translator.manually_insert_a_text_entity_that"))
        self.btn_add_bubble.setStyleSheet("background-color: #1e1e28; border: 1px solid #444455; color: #00d2ff; font-size: 10px; font-weight: bold; padding: 2px 6px;")
        self.btn_add_bubble.clicked.connect(self.on_manually_add_bubble)

        self.btn_see_thinking = QPushButton(tr("translator.see_thinking"))
        self.btn_see_thinking.setToolTip(tr("translator.thinking_viewer_notice"))
        self.btn_see_thinking.setStyleSheet("background-color: #1e1e28; border: 1px solid #444455; color: #00d2ff; font-size: 10px; font-weight: bold; padding: 2px 6px;")
        self.btn_see_thinking.setVisible(False)
        self.btn_see_thinking.clicked.connect(self.on_view_thinking)

        row_ent_head.addWidget(self.lbl_bubbles, 1)
        row_ent_head.addWidget(self.btn_see_thinking)
        row_ent_head.addWidget(self.btn_add_bubble)
        lay.addLayout(row_ent_head)

        self.scroll = TranslationCardsScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet(f"background: {Config.COLOR_BG}; border: 1px solid #2a2a32; border-radius: 4px;")
        self.bubble_container = QWidget()
        self.bubble_lay = QVBoxLayout(self.bubble_container)
        self.bubble_lay.setContentsMargins(6, 6, 6, 6)
        self.bubble_lay.setSpacing(8)
        self.scroll.setWidget(self.bubble_container)
        lay.addWidget(self.scroll, 1)

        self._sync_workflow_ui()

        self._refresh_api_summary()

    def set_locked(self, locked: bool, status_text: str = "", allow_audit: bool = False):
        """
        Locks or unlocks all configuration controls, settings, and editor panels 
        to ensure data consistency during active inference or batch jobs.
        """
        # Section 1: Engine, Models, Rules & Languages
        self.mode_combo.setEnabled(not locked)
        self.workflow_mode_combo.setEnabled(not locked)
        self.btn_api_settings.setEnabled(not locked)
        self.btn_rules.setEnabled(not locked)
        self.src_lang_combo.setEnabled(not locked)
        self.tgt_lang_combo.setEnabled(not locked)
        self.btn_translate_page.setEnabled(not locked)

        # During a batch, keep the editor scrollable and disable edits on queued / active pages.
        page_blocked = bool(
            allow_audit
            and self.mw.is_page_blocked_by_batch(self.mw.current_img_path)
        )
        self.scroll.setEnabled(not locked or allow_audit)
        self.btn_add_bubble.setEnabled(not locked or (allow_audit and not page_blocked))
        if allow_audit:
            self.set_page_audit_blocked(page_blocked)
        elif not locked:
            self.set_page_audit_blocked(False)

        if locked:
            self.lbl_api_status.setText(status_text or "⏳ Preparing translation request...")
            self.lbl_api_status.setStyleSheet("color: #00d2ff; font-size: 10px; font-weight: bold; padding: 2px;")
            self.lbl_api_status.setVisible(True)
            if self.mw.current_img_path and not allow_audit:
                self.mw.mark_page_inference_started(self.mw.current_img_path)

    def set_page_audit_blocked(self, blocked: bool):
        """Block edits while keeping the dialogue list scrollable during a batch."""
        self.scroll.setEnabled(True)
        self.btn_add_bubble.setEnabled(not blocked)
        for card in self.current_bubbles_widgets:
            for attribute in ("orig_edit", "line_edit", "variant_combo", "delete_button"):
                widget = getattr(card, attribute, None)
                if widget is not None:
                    widget.setEnabled(not blocked)

    def show_inference_status(
        self,
        image_path: str,
        batch_position: int = None,
        batch_total: int = None,
    ):
        """Shows request context without claiming access to live model thoughts."""
        page_name = os.path.basename(image_path)
        if batch_position is not None and batch_total is not None:
            progress = tr(
                "translator.page_progress_batch",
                position=batch_position,
                total=batch_total,
                page_name=page_name,
            )
        else:
            progress = tr("translator.page_progress_single", page_name=page_name)

        self.lbl_api_status.setText(tr("translator.model_working_progress", progress=progress))
        self.lbl_api_status.setStyleSheet(
            "color: #00d2ff; font-size: 10px; font-weight: bold; padding: 2px;"
        )
        self.lbl_api_status.setVisible(True)

    def _set_result_status(self, message: str, color: str):
        self.lbl_api_status.setText(message)
        self.lbl_api_status.setStyleSheet(
            f"color: {color}; font-size: 10px; font-weight: bold; padding: 2px;"
        )
        self.lbl_api_status.setVisible(True)

    def show_status_message(self, message: str, color: str = "#00d2ff"):
        self.lbl_api_status.setText(message)
        self.lbl_api_status.setStyleSheet(
            f"color: {color}; font-size: 10px; font-weight: bold; padding: 2px;"
        )
        self.lbl_api_status.setVisible(True)

    def on_open_rules_dialog(self):
        """Displays modal dialog for configuring core engine rules and custom lore."""
        dialog = RulesDialog(
            self.prompt_manager.user_rules,
            self.prompt_manager.core_rules,
            self.prompt_manager.get_options(self.response_mode),
            self,
            prompt_manager=self.prompt_manager,
            src_lang=self.src_lang_combo.currentText(),
            tgt_lang=self.tgt_lang_combo.currentText(),
            medium=self.mode_combo.currentData(),
            response_mode=self.response_mode,
        )
        if dialog.exec() == QDialog.Accepted:
            new_user, new_options = dialog.get_results()
            if self.response_mode != "extraction":
                self.prompt_manager.save_user_rules(new_user)
            self.prompt_manager.save_options(new_options, self.response_mode)
            self._refresh_rule_indicators()
            self.update_token_estimate()
            self._refresh_subtext_labels()
            QMessageBox.information(self, tr("translator.rules_saved"), tr("translator.user_rules_and_extraction_options_were"))

    def _set_subtext_label(self, card, options: dict):
        label = getattr(card, "lbl_subtext", None)
        if label is None:
            return
        key = (
            "translator.subtext_subtext_user"
            if get_subtext_priority(options)
            else "translator.subtext_subtext"
        )
        label.setText(tr(key, subtext=card.subtext_value))

    def _refresh_subtext_labels(self):
        """Update existing cards when the subtext display priority changes."""
        options = self.prompt_manager.get_options("translation")
        for card in self.current_bubbles_widgets:
            self._set_subtext_label(card, options)

    def _get_all_project_paths(self) -> list:
        """Retrieves absolute file paths for all images loaded in the project asset list."""
        return [self.mw.file_list.item(i).data(Qt.UserRole) for i in range(self.mw.file_list.count())]

    def get_project_export_defaults(self, project_paths: list) -> tuple[str, str]:
        """Use the imported project folder name and its first number as export defaults."""
        project_directory = getattr(self.mw, "current_project_dir", None)
        if not project_directory and project_paths:
            project_directory = os.path.dirname(project_paths[0])
        source_folder = os.path.basename(os.path.normpath(project_directory or ""))
        chapter_match = re.search(r"(\d+)", source_folder)
        return source_folder, chapter_match.group(1) if chapter_match else "1"

    def remember_export_directory(self, directory: str):
        """Use the last folder selected in Windows as the next export starting folder."""
        if not directory:
            return
        self.translations_root = os.path.abspath(directory)
        save_user_setting("translations_root", self.translations_root)

    def load_page_state(self, path: str):
        """Populates the dialogue cards for the page currently loaded in the main viewer."""
        self._update_thinking_button(path)
        self._reset_bubble_list_scroll()
        if not self.show_token_usage(self.page_token_usage.get(path, {})):
            self.update_token_estimate(path)
        if self.is_extraction_mode:
            self.populate_bubble_editor(self.page_extraction_data.get(path, []))
        elif path in self.page_bubbles_data:
            self.populate_bubble_editor(self.page_bubbles_data[path])
        elif path in self.path_dialogues_map:
            saved_lines = self.path_dialogues_map[path]
            fake_bubbles = [{"id": i, "type": "bubble", "original": "", "direct": l, "translations": [l]} for i, l in enumerate(saved_lines, start=1)]
            self.populate_bubble_editor(fake_bubbles)
        else:
            self.populate_bubble_editor([])
        if self.mw.is_batching:
            self.set_page_audit_blocked(self.mw.is_page_blocked_by_batch(path))
        QTimer.singleShot(0, self._reset_bubble_list_scroll)

    def set_page_thinking(self, path: str, summary: str):
        """Keep provider-returned summary text only for this in-memory page session."""
        summary = str(summary or "").strip()
        if summary:
            self.page_thinking_data[path] = summary
        else:
            self.page_thinking_data.pop(path, None)
        if path == self.mw.current_img_path:
            self._update_thinking_button(path)

    def _update_thinking_button(self, path: str):
        available = bool(self.page_thinking_data.get(path, "")) and not self.is_extraction_mode
        self.btn_see_thinking.setVisible(available)

    def on_view_thinking(self):
        """Open the summary belonging to the currently selected page."""
        path = self.mw.current_img_path
        summary = self.page_thinking_data.get(path, "")
        if summary:
            dialog = ThinkingViewerDialog(os.path.basename(path), summary, self)
            dialog.exec()

    def _reset_bubble_list_scroll(self):
        """Return the text-entity list to its first card after changing pages."""
        scrollbar = self.scroll.verticalScrollBar()
        scrollbar.setValue(scrollbar.minimum())

    def save_current_page_editor(self):
        """Saves values from the active bubble editor cards into in-memory maps."""
        path = self.mw.current_img_path
        if not path:
            return

        if self.is_extraction_mode:
            if path not in self.page_extraction_data and not self.current_bubbles_widgets:
                return
            entities = []
            for card in self.current_bubbles_widgets:
                original = (
                    card.orig_edit.toPlainText()
                    if hasattr(card, "orig_edit") and hasattr(card.orig_edit, "toPlainText")
                    else card.orig_edit.text() if hasattr(card, "orig_edit") else ""
                )
                if not original.strip():
                    continue
                entities.append({
                    "order": len(entities) + 1,
                    "type": card.b_type,
                    "original": original,
                })
            self.page_extraction_data[path] = entities
            return

        lines = []
        updated = []
        for card in self.current_bubbles_widgets:
            if not hasattr(card, "line_edit"):
                continue
            line_val = card.line_edit.text().strip()
            if not line_val:
                continue

            entry = dict(getattr(card, "b_data", {}))
            entry.update({
                "id": getattr(card, "b_id", len(lines) + 1),
                "type": getattr(card, "b_type", "bubble"),
                "original": card.orig_edit.text().strip() if hasattr(card, "orig_edit") else "",
                "final": line_val,
            })
            if not entry.get("direct"):
                entry["direct"] = line_val

            lines.append(line_val)
            updated.append(entry)

        if lines:
            self.path_dialogues_map[path] = lines
            self.page_bubbles_data[path] = updated
        else:
            self.path_dialogues_map.pop(path, None)
            if path in self.page_bubbles_data:
                self.page_bubbles_data[path] = []

    def on_editor_content_changed(self, *_):
        """Persist a user edit and update the page's local-modification status."""
        self.save_current_page_editor()
        if hasattr(self.mw, "mark_current_modified"):
            self.mw.mark_current_modified()

    def on_extraction_editor_changed(self):
        """Keep corrected source transcription in the active page's memory state."""
        self.save_current_page_editor()

    def translate_current_page(self):
        """Dispatches an asynchronous single-page multimodal translation request."""
        if self.active_worker is not None:
            return
        if not self.mw.current_img_path or not os.path.exists(self.mw.current_img_path):
            QMessageBox.warning(self, tr("common.notice"), tr("translator.select_a_page_in_the_left"))
            return

        api_config = self.get_active_api_config()
        if not api_config["has_credentials"]:
            QMessageBox.warning(
                self,
                tr("common.api_credentials_required"),
                tr("translator.open_api_settings_and_configure_provider", provider_name=api_config['provider_name']),
            )
            return

        request_path = self.mw.current_img_path
        self.save_current_page_editor()
        if not self.is_extraction_mode:
            self.pending_language_pairs[request_path] = self.current_language_pair()
        system_prompt, request_prompt = self.build_request_prompts(request_path)
        estimate_prompt = f"{system_prompt}\n\n{request_prompt}"
        self.update_token_estimate(request_path, estimate_prompt)
        self.set_locked(True)
        if hasattr(self.mw, "_start_timed_job"):
            self.mw._start_timed_job("Waiting to send")
        self.show_inference_status(request_path)

        self.active_worker = MultimodalTranslationWorker(
            image_path=request_path,
            full_prompt=request_prompt,
            provider=api_config["provider_id"],
            model_name=api_config["model"],
            api_key=api_config["api_key"],
            ollama_url=api_config["endpoint_url"],
            ollama_token=api_config["token"],
            thinking_level=api_config["thinking_level"],
            ollama_thinking=api_config.get("ollama_thinking"),
            openrouter_reasoning=api_config.get("openrouter_reasoning"),
            system_prompt=system_prompt,
            connection_profile_id=api_config["connection_profile_id"],
            request_pacing=api_config["request_pacing"],
            response_mode=self.response_mode,
        )
        self.active_worker.result_ready.connect(self._on_translation_success)
        self.active_worker.error.connect(self._on_translation_failed)
        if hasattr(self.mw, "_on_request_started"):
            self.active_worker.request_started.connect(self.mw._on_request_started)
        self.active_worker.start()

    def _release_translation_worker(self):
        worker = self.active_worker
        if worker is not None:
            worker.wait()
            worker.deleteLater()
            self.active_worker = None

    def _on_translation_success(self, path: str, result: TranslationResult):
        """Processes successful inference output, updates item status, and renders editor cards."""
        self._release_translation_worker()
        self.set_locked(False)
        if hasattr(self.mw, "_finish_timed_job"):
            self.mw._finish_timed_job("Complete")

        status = result.status
        self.set_page_thinking(path, result.thinking_summary)
        fname = os.path.basename(path)
        request_language_pair = self.pending_language_pairs.pop(path, None)
        usage = result.usage or {}
        self.page_token_usage[path] = usage.copy()
        if path == self.mw.current_img_path:
            self.show_token_usage(usage)
        if hasattr(self.mw, "refresh_usage_summary"):
            self.mw.refresh_usage_summary()

        if self.is_extraction_mode and status in (ProviderStatus.SUCCESS, ProviderStatus.EMPTY):
            self.store_extraction_result(path, result)
            self.mw.set_page_status(path, "extracted")
            self.mw.file_list.update_item_state(
                path,
                "ready",
                tr("translator.extraction_page_processed", count=len(result.bubbles)),
            )
            self._set_result_status(
                tr("translator.extraction_completed", count=len(result.bubbles)),
                "#00e676",
            )
            if path == self.mw.current_img_path:
                self.populate_bubble_editor(result.bubbles)
            return

        if status == ProviderStatus.SAFETY_BLOCKED:
            self._set_result_status(tr("translator.status_blocked_by_content_moderation"), "#ff3344")
            self.mw.set_page_status(path, "safety")
            self.mw.file_list.update_item_state(path, "safety", result.message)
            if not getattr(self.mw, "_close_pending", False):
                QMessageBox.warning(
                    self,
                    tr("translator.content_blocked_by_llm_provider"),
                    tr("translator.page_fname_message_recommendation_to_pro", fname=fname, message=result.message)
                )
            return

        if status == ProviderStatus.SERVER_BUSY:
            self._set_result_status(tr("translator.status_provider_busy_overloaded"), "#ffd600")
            self.mw.set_page_status(path, "busy")
            self.mw.file_list.update_item_state(path, "busy", result.message)
            if not getattr(self.mw, "_close_pending", False):
                QMessageBox.warning(self, tr("translator.server_busy"), tr("translator.message_please_retry_in_a_couple", message=result.message))
            return

        if status == ProviderStatus.EMPTY:
            self._set_result_status(tr("translator.status_silent_page"), "#8faecf")
            self.mw.set_page_status(path, "empty")
            self.page_bubbles_data[path] = []
            self.page_language_pairs.pop(path, None)
            self.path_dialogues_map.pop(path, None)
            self.mw.file_list.update_item_state(
                path, "empty", result.message or tr("widgets.status_silent_panel")
            )
            self.populate_bubble_editor([])
            return

        if status == ProviderStatus.ERROR:
            self._set_result_status(tr("translator.status_translation_error"), "#ff5252")
            self.mw.set_page_status(path, "error")
            self.mw.file_list.update_item_state(
                path, "error", result.message or tr("widgets.status_translation_failed")
            )
            if not getattr(self.mw, "_close_pending", False):
                QMessageBox.critical(self, tr("translator.translation_error"), tr("translator.failed_to_translate_fname_message", fname=fname, message=result.message))
            return

        # Inference successful
        self.page_language_pairs[path] = request_language_pair or self.current_language_pair()
        self._set_result_status(tr("translator.status_translation_generated"), "#00e676")

        self.mw.set_page_status(path, "ready")
        self.page_bubbles_data[path] = result.bubbles
        self.path_dialogues_map[path] = [b.get("direct") for b in result.bubbles if b.get("direct")]
        self.mw.file_list.update_item_state(
            path, "ready",
            tr("widgets.status_translated_dialogues", count=len(result.bubbles)),
        )

        if path == self.mw.current_img_path:
            self.populate_bubble_editor(result.bubbles)

    def _on_translation_failed(self, path: str, error_msg: str):
        """Handles unhandled worker thread exceptions."""
        self._release_translation_worker()
        self.set_locked(False)
        if hasattr(self.mw, "_finish_timed_job"):
            self.mw._finish_timed_job("Failed")
        self.pending_language_pairs.pop(path, None)
        self._set_result_status(tr("translator.status_translation_failed"), "#ff5252")
        self.mw.set_page_status(path, "error")
        self.mw.file_list.update_item_state(path, "error", error_msg[:60])
        if not getattr(self.mw, "_close_pending", False):
            QMessageBox.critical(self, tr("translator.translation_error"), tr("translator.failed_to_translate_basename_error_msg", basename=os.path.basename(path), error_msg=error_msg))

    def on_manually_add_bubble(self):
        """Manually appends an empty dialogue entity card to the editor."""
        if not self.mw.current_img_path:
            QMessageBox.warning(self, tr("common.notice"), tr("translator.select_a_page_first"))
            return

        next_id = len(self.current_bubbles_widgets) + 1
        new_bubble_data = {
            "id": next_id,
            "type": "bubble",
            "original": "",
            "direct": "",
            "translations": [""]
        }
        self._create_bubble_card(new_bubble_data)
        self.on_editor_content_changed()

    def _remove_bubble_card(self, card_widget):
        """Removes a dialogue card widget and refreshes cached dialogue lines."""
        if card_widget in self.current_bubbles_widgets:
            self.current_bubbles_widgets.remove(card_widget)
            card_widget.deleteLater()
            if self.is_extraction_mode:
                self.on_extraction_editor_changed()
            else:
                self.on_editor_content_changed()

    def _create_bubble_card(self, b: dict):
        """Builds an interactive dialogue card with variant selectors and editable text fields."""
        card = QFrame()
        card.setSizePolicy(card.sizePolicy().horizontalPolicy(), card.sizePolicy().Policy.Maximum)
        card.setStyleSheet("background: #1b1b22; border: 1px solid #2a2a35; border-radius: 4px; padding: 5px;")
        
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(6, 6, 6, 6)
        card_lay.setSpacing(4)

        tag_type = b.get("type", "bubble").upper()
        card.b_type = b.get("type", "bubble")
        card.b_id = b.get("id", len(self.current_bubbles_widgets) + 1)
        card.b_data = dict(b)

        row_head = QHBoxLayout()
        lbl_num = QLabel(f"[{tag_type} #{card.b_id}]")
        lbl_num.setStyleSheet("color: #00d4ff; font-weight: bold; font-size: 11px;")

        btn_del = QPushButton("✕")
        btn_del.setToolTip(tr("translator.delete_dialogue"))
        btn_del.setFixedSize(20, 20)
        btn_del.setStyleSheet("background-color: #331518; color: #ff5566; font-weight: bold; border: 1px solid #551e22; border-radius: 2px;")
        btn_del.clicked.connect(lambda: self._remove_bubble_card(card))
        card.delete_button = btn_del

        row_head.addWidget(lbl_num)
        row_head.addStretch()
        row_head.addWidget(btn_del)
        card_lay.addLayout(row_head)

        lbl_orig_tag = QLabel(tr("translator.original"))
        lbl_orig_tag.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-size: 9px; font-weight: bold;")
        card.lbl_original = lbl_orig_tag
        
        orig_edit = QPlainTextEdit() if self.is_extraction_mode else QLineEdit()
        if self.is_extraction_mode:
            orig_edit.setFixedHeight(52)
        else:
            orig_edit.setFixedHeight(26)
            orig_edit.setPlaceholderText(tr("translator.transcribed_original_text"))
        original_text = b.get("original", "")
        if self.is_extraction_mode:
            orig_edit.setPlainText(original_text)
        else:
            orig_edit.setText(original_text.strip())
        orig_edit.setStyleSheet("background: #15151b; border: 1px solid #2e2e3a; color: #cccccc; font-size: 10px; padding: 2px 4px;")
        if self.is_extraction_mode:
            orig_edit.textChanged.connect(self.on_extraction_editor_changed)
        else:
            orig_edit.textChanged.connect(self.on_editor_content_changed)
        
        card_lay.addWidget(lbl_orig_tag)
        card_lay.addWidget(orig_edit)
        card.orig_edit = orig_edit

        if self.is_extraction_mode:
            if hasattr(self, "_bottom_spacer") and self._bottom_spacer:
                idx = self.bubble_lay.indexOf(self._bottom_spacer)
                self.bubble_lay.insertWidget(idx, card)
            else:
                self.bubble_lay.addWidget(card)
            self.current_bubbles_widgets.append(card)
            return

        sfx_en = (b.get("sfx_en") or "").strip()
        if sfx_en:
            lbl_en = QLabel(tr("translator.en_sfx_en", sfx_en=sfx_en))
            lbl_en.setStyleSheet("color: #ffb74d; font-size: 10px; font-weight: bold;")
            card_lay.addWidget(lbl_en)

        sfx_meaning = (b.get("sfx_meaning") or "").strip()
        if card.b_type == "sfx" and sfx_meaning:
            lbl_meaning = QLabel(tr("translator.meaning_sfx_meaning", sfx_meaning=sfx_meaning))
            lbl_meaning.setStyleSheet("color: #b6a7ff; font-size: 10px; font-style: italic;")
            lbl_meaning.setWordWrap(True)
            card_lay.addWidget(lbl_meaning)

        subtext = b.get("subtext", "").strip()
        if subtext:
            lbl_sub = QLabel()
            lbl_sub.setStyleSheet("color: #a0a0b0; font-size: 10px; font-style: italic;")
            lbl_sub.setWordWrap(True)
            card.lbl_subtext = lbl_sub
            card.subtext_value = subtext
            card_lay.addWidget(lbl_sub)
            self._set_subtext_label(card, self.prompt_manager.get_options("translation"))

        direct_txt = (b.get("direct") or "").strip()
        reading_translation = QLabel(direct_txt)
        reading_translation.setWordWrap(True)
        reading_translation.setStyleSheet(
            f"background: {Config.COLOR_BG}; border: 1px solid #444455; "
            "font-size: 12px; padding: 6px; font-weight: 600;"
        )
        reading_translation.hide()
        card_lay.addWidget(reading_translation)
        card.reading_translation = reading_translation

        options_dict, seen = {}, set()
        if direct_txt:
            options_dict["[Direct] " + direct_txt] = direct_txt
            seen.add(direct_txt.lower())

        for tag, key in (("Formal", "formal"), ("Aggressive/Cold", "aggressive"), ("Natural", "natural")):
            v = (b.get(key) or "").strip()
            if v and v.lower() not in seen:
                seen.add(v.lower())
                options_dict[f"[{tag}] {v}"] = v

        for opt in b.get("translations", []):
            if opt and opt.strip().lower() not in seen:
                seen.add(opt.strip().lower())
                options_dict[f"[Option] {opt}"] = opt

        combo = QComboBox()
        combo.setFixedHeight(24)
        combo.setStyleSheet(f"background: {Config.COLOR_BG}; border: 1px solid #333340; font-size: 10px; padding: 2px;")
        for display_label, actual_text in options_dict.items():
            combo.addItem(display_label, actual_text)

        line_edit = QLineEdit()
        line_edit.setFixedHeight(28)
        line_edit.setPlaceholderText(tr("translator.translation_to_be_exported_into_script"))
        line_edit.setStyleSheet(f"background: {Config.COLOR_BG}; border: 1px solid #444455; font-size: 11px; padding: 3px 5px; font-weight: 500;")
        
        final = (b.get("final") or "").strip()
        default_val = final or next(iter(options_dict.values()), direct_txt)
        line_edit.setText(default_val)

        if final and combo.findData(final) >= 0:
            combo.blockSignals(True)
            combo.setCurrentIndex(combo.findData(final))
            combo.blockSignals(False)

        combo.currentIndexChanged.connect(lambda idx, c=combo, le=line_edit: le.setText(c.currentData()))
        line_edit.textChanged.connect(self.on_editor_content_changed)

        if options_dict:
            card_lay.addWidget(combo)
            card.variant_combo = combo
        card_lay.addWidget(line_edit)

        if hasattr(self, "_bottom_spacer") and self._bottom_spacer:
            idx = self.bubble_lay.indexOf(self._bottom_spacer)
            self.bubble_lay.insertWidget(idx, card)
        else:
            self.bubble_lay.addWidget(card)

        self.current_bubbles_widgets.append(card)
        card.line_edit = line_edit
        self._apply_reading_mode_to_cards()

    def populate_bubble_editor(self, bubbles: list):
        """Reconstructs the card layout for the specified bubble list."""
        while self.bubble_lay.count():
            item = self.bubble_lay.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        self.current_bubbles_widgets.clear()
        self._bottom_spacer = None

        if not bubbles:
            lbl_empty = QLabel(tr("translator.no_text_entities_detected_on_this"))
            lbl_empty.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-style: italic; margin-top: 10px;")
            lbl_empty.setAlignment(Qt.AlignCenter)
            self.bubble_lay.addWidget(lbl_empty)
            self.bubble_lay.addStretch(1)
            return

        for b in bubbles:
            self._create_bubble_card(b)
        self._apply_reading_mode_to_cards()

        spacer = QWidget()
        spacer.setStyleSheet("background: transparent;")
        self.bubble_lay.addWidget(spacer, 1)
        self._bottom_spacer = spacer
