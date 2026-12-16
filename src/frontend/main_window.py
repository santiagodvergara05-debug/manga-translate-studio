"""
Main application controller and primary window orchestration.

Manages layout components, asynchronous batch translation queues, rate limiting,
provider usage summaries, and bidirectional synchronization with the canvas and translation engine.
"""

import html
import json
import os
import re
import time
from collections import OrderedDict
from enum import Enum, auto

import cv2
import numpy as np

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QLabel, QPushButton, QFrame, QSplitter, QFileDialog,
    QMessageBox, QGraphicsView, QProgressBar, QCheckBox, QDialog,
    QComboBox, QMenu, QSizePolicy, QGridLayout,
)
from PySide6.QtCore import Qt, QTimer, QThread
from PySide6.QtGui import QCloseEvent
from PySide6.QtNetwork import QLocalSocket

from src.frontend.widgets import FileListWidget, RuleIndicators, WarningIndicator, provider_warning_notice
from src.frontend.canvas import MangaCanvas
from src.frontend.help_system import HelpSystem
from src.utils.config import Config
from src.utils import i18n
from src.utils.logger import logger
from src.backend.translator import TranslatorPanel
from src.backend.translation_script import TranslationScriptEngine
from src.backend import cleaner_bridge
from src.backend.exporting import build_export_document
from src.backend.exporting.plain_text import render_plain_text
from src.frontend.export_dialog import ExportDialog
from src.backend.ai_client import AIClientManager, MultimodalTranslationWorker, RequestPacer
from src.backend.providers.base_provider import ProviderStatus, TranslationResult
from src.frontend.project_reset import ProjectResetController
from src.backend.usage_manager import UsageManager
from src.frontend.usage_history import UsageHistoryDialog
from src.utils.i18n import tr

# /////////////////////////////////#
#          PAGE STATE ENUM         #
# /////////////////////////////////#
class PageState(Enum):
    """Execution state tracking for imported chapter pages."""
    UNMODIFIED = auto()
    MODIFIED = auto()
    SCRIPT_SYNCED = auto()
    WAITING = auto()
    PROCESSING = auto()
    UPDATING = auto()
    READY = auto()
    EXTRACTED = auto()
    EMPTY = auto()
    SAFETY = auto()
    BUSY = auto()
    ERROR = auto()


# /////////////////////////////////#
#     STUDIO MAIN CONTROLLER       #
# /////////////////////////////////#

class MainWindow(QMainWindow):
    """Main window controller for Manga Translate Studio."""

    IMAGE_CACHE_MAX_BYTES = 128 * 1024 * 1024

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("main.app_name_v_version_script_generator", app_name=Config.APP_NAME, version=Config.VERSION))
        self.resize(1420, 860)

        self.usage_manager = UsageManager()
        
        # Batch Processing Management (AI Inference Queue)
        self.worker_thread = None
        self.worker = None
        self.is_batching = False
        self.is_paused = False
        self._active_batch_path = None
        self.batch_queue = []
        self._batch_previous_states = {}
        self._cancelled_pending_paths = []
        self.total_batch_tasks = 0
        self.completed_batch_tasks = 0
        self.failed_batch_tasks = []      # List of tuples: (filename, error_msg, full_path)
        
        # Execution flow & cadence control
        self.stop_requested = False
        self.stop_reason = None           # None | "user" | "quota"
        self._request_status = "Ready"
        self._header_info = ""
        self._job_started_at = None
        self._last_job_duration = None
        self._close_pending = False

        # Viewport navigation state
        self.is_space_moving = False

        # Image sessions & persistent state maps
        self.current_img_path = None
        self.current_project_dir = None
        self.image_sessions = OrderedDict()
        self._image_cache_bytes = 0
        self.page_states = {}

        self.init_ui()

        # Provider usage summary refresh timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh_usage_summary)
        self.timer.start(2000)
        self.elapsed_timer = QTimer(self)
        self.elapsed_timer.setInterval(1000)
        self.elapsed_timer.timeout.connect(self._update_elapsed_display)
        logger.info("--- MANGA TRANSLATE STUDIO INTERFACE READY ---")

    def init_ui(self):
        """Builds central layout, header navigation bar, sidebars, and main graphics view."""
        self.central = QWidget()
        self.setCentralWidget(self.central)
        main_lay = QVBoxLayout(self.central)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        # /////////////////////////////////#
        #           NAVIGATION BAR         #
        # /////////////////////////////////#
        self.nav = QFrame()
        self.nav.setObjectName("NavBar")
        self.nav.setMinimumHeight(118)
        nav_lay = QVBoxLayout(self.nav)
        nav_lay.setContentsMargins(10, 6, 10, 6)
        nav_lay.setSpacing(4)
        nav_actions = QHBoxLayout()
        nav_status = QHBoxLayout()
        nav_actions.setSpacing(8)
        nav_status.setSpacing(8)

        title = QLabel(f"{Config.APP_NAME.upper()} {Config.VERSION}")
        title.setStyleSheet(f"color: {Config.COLOR_ACCENT}; font-weight: bold; font-size: 17px;")
        title.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Preferred)

        self.btn_reset = QPushButton(tr("main.reset"))
        self.btn_reset.setObjectName("ActionBtn")
        self.btn_reset.setToolTip(tr("main.close_current_project_and_purge_applicat"))
        self.btn_reset.setFixedHeight(30)
        self.btn_reset.clicked.connect(self.on_project_reset_requested)

        self.lbl_usage_summary = QLabel(tr("main.provider_loading"))
        self.lbl_usage_summary.setTextFormat(Qt.RichText)
        self.lbl_usage_summary.setStyleSheet("font-size: 10px; font-weight: bold;")
        self.lbl_usage_summary.setMinimumWidth(250)
        self.lbl_usage_summary.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.lbl_usage_summary.setWordWrap(False)
        self.lbl_usage_summary.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.header_info_card = QFrame()
        self.header_info_card.setObjectName("HeaderInfoCard")
        header_card_layout = QGridLayout(self.header_info_card)
        header_card_layout.setContentsMargins(9, 5, 9, 5)
        header_card_layout.addWidget(self.lbl_usage_summary, 0, 0, Qt.AlignLeft | Qt.AlignVCenter)
        header_card_layout.setColumnStretch(0, 1)
        self.header_info_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        # Keep the compact quota status in the header; editable RPD values
        # now live in API Settings alongside the selected Gemini connection.
        self.lbl_rpd_status = QLabel()
        self.lbl_rpd_status.setStyleSheet("color: #00e676; font-size: 9px; font-weight: bold;")
        self.lbl_rpd_status.setMinimumWidth(92)
        self.lbl_rpd_status.setMaximumWidth(145)
        self.lbl_rpd_status.setAlignment(Qt.AlignCenter)
        self.lbl_rpd_status.setToolTip(tr("main.gemini_daily_request_usage_and_configure"))
        self.lbl_rpd_status.setVisible(False)

        pacing_tooltip = tr("main.request_pacing_tooltip")
        self.request_pacing_combo = QComboBox()
        self.request_pacing_combo.addItem(tr("main.low"), "low")
        self.request_pacing_combo.addItem(tr("main.high"), "high")
        self.request_pacing_combo.addItem(tr("main.max"), "max")
        # Let translated pace names determine the combo width instead of
        # clipping them to the former English-only fixed width.
        self.request_pacing_combo.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.request_pacing_combo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.request_pacing_combo.setToolTip(pacing_tooltip)
        self.request_pacing_label = QLabel(tr("main.api_pace"))
        # Give translated labels breathing room, especially for scripts whose
        # glyphs need more visual separation at the start/end of a short label.
        self.request_pacing_label.setContentsMargins(6, 0, 6, 0)
        self.request_pacing_label.setToolTip(pacing_tooltip)
        self.request_pacing_label.setAlignment(Qt.AlignCenter)
        self.request_pacing_widget = QWidget()
        pacing_widget_layout = QVBoxLayout(self.request_pacing_widget)
        pacing_widget_layout.setContentsMargins(0, 0, 0, 0)
        pacing_widget_layout.setSpacing(1)
        pacing_widget_layout.addWidget(self.request_pacing_combo)
        self.lbl_pacing_rpm = QLabel()
        self.lbl_pacing_rpm.setAlignment(Qt.AlignCenter)
        self.lbl_pacing_rpm.setToolTip(pacing_tooltip)
        pacing_widget_layout.addWidget(self.lbl_pacing_rpm)

        self.pacing_card = QFrame()
        self.pacing_card.setObjectName("HeaderMetricCard")
        pacing_card_layout = QHBoxLayout(self.pacing_card)
        pacing_card_layout.setContentsMargins(6, 5, 6, 5)
        pacing_card_layout.setSpacing(4)
        pacing_card_layout.addWidget(self.request_pacing_label)
        pacing_card_layout.addWidget(self.request_pacing_widget)

        # This menu changes only UI localization, never manga translation
        # languages. Its catalog list is discovered from locales/index.json.
        self.btn_ui_language = QPushButton()
        self.btn_ui_language.setObjectName("ActionBtn")
        self.btn_ui_language.setFixedHeight(30)
        self.btn_ui_language.setMinimumWidth(112)
        self.btn_ui_language.setMaximumWidth(300)
        self.btn_ui_language.setToolTip(tr("settings.language.label"))
        self.ui_language_menu = QMenu(self)
        automatic_action = self.ui_language_menu.addAction(tr("settings.language.auto"))
        automatic_action.triggered.connect(
            lambda _checked=False: self._save_ui_language("auto")
        )
        self.ui_language_menu.addSeparator()
        for language_code, display_name in i18n.available_languages():
            action = self.ui_language_menu.addAction(display_name)
            action.triggered.connect(
                lambda _checked=False, code=language_code:
                    self._save_ui_language(code)
            )
        self.btn_ui_language.setMenu(self.ui_language_menu)
        self._update_ui_language_button()

        self.btn_usage = QPushButton(tr("main.usage_history"))
        self.btn_usage.setFixedHeight(30)
        self.btn_usage.setToolTip(tr("main.view_usage_history"))
        self.btn_usage.clicked.connect(self.open_usage_history)

        btn_help = QPushButton(tr("main.help"))
        btn_help.setMinimumWidth(60)
        btn_help.setFixedHeight(30)
        btn_help.clicked.connect(lambda: HelpSystem.show_guide(self))

        self.btn_open = QPushButton(tr("main.import_folder"))
        self.btn_open.setFixedHeight(30)
        self.btn_open.clicked.connect(self.on_open_folder)

        # Separate branding/actions from provider status. The status card may
        # grow with localized text instead of being clipped by a fixed-height bar.
        nav_actions.addWidget(title)
        nav_actions.addStretch(1)
        nav_actions.addWidget(self.btn_usage)
        nav_actions.addWidget(self.btn_ui_language)
        nav_actions.addWidget(btn_help)
        nav_actions.addWidget(self.btn_open)
        nav_actions.addWidget(self.btn_reset)

        nav_status.addWidget(self.pacing_card)
        nav_status.addWidget(self.header_info_card, 1)
        self.rule_indicators = RuleIndicators()
        nav_status.addWidget(self.rule_indicators)
        self.provider_warning = WarningIndicator()
        nav_status.addWidget(self.provider_warning)
        nav_status.addWidget(self.lbl_rpd_status)

        nav_lay.addLayout(nav_actions)
        nav_lay.addLayout(nav_status, 1)
        main_lay.addWidget(self.nav)

        split = QSplitter(Qt.Horizontal)

        # /////////////////////////////////#
        #           LEFT PANEL             #
        # /////////////////////////////////#
        self.lp = QFrame()
        self.lp.setObjectName("SidePanel")
        lp_lay = QVBoxLayout(self.lp)

        header_lay = QHBoxLayout()
        self.chk_all = QCheckBox()
        self.chk_all.toggled.connect(self.toggle_all_files)
        lbl_assets = QLabel(tr("main.project_assets"))
        lbl_assets.setStyleSheet("color: #888888; font-weight: bold; font-size: 11px;")
        header_lay.addWidget(self.chk_all)
        header_lay.addWidget(lbl_assets)
        header_lay.addStretch()

        self.file_list = FileListWidget()
        self.file_list.itemClicked.connect(self.on_file_clicked)

        # Batch Action 1: Sequential AI Inference & Pause/Resume
        self.btn_batch = QPushButton(tr("common.run_batch_translate"))
        self.btn_batch.setObjectName("ActionBtn")
        self.btn_batch.setFixedHeight(34)
        self.btn_batch.setToolTip(tr("main.start_or_pause_sequential_batch_translat"))
        self.btn_batch.clicked.connect(self.on_batch_button_clicked)

        # Batch Action 2: Stop / Abort Batch Completely
        self.btn_cancel_batch = QPushButton(tr("main.cancel_batch"))
        self.btn_cancel_batch.setFixedHeight(28)
        self.btn_cancel_batch.setStyleSheet("""
            QPushButton {
                background-color: #241418;
                border: 1px solid #772233;
                color: #ff5566;
                font-size: 10px;
                font-weight: bold;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #381920;
                border: 1px solid #ff3344;
                color: #ffffff;
            }
            QPushButton:disabled {
                background-color: #16161c;
                border: 1px solid #252530;
                color: #4a4a58;
            }
        """)
        self.btn_cancel_batch.setToolTip(tr("main.immediately_abort_batch_execution_and_re"))
        self.btn_cancel_batch.setEnabled(False)
        self.btn_cancel_batch.clicked.connect(self.on_cancel_batch_clicked)

        # Batch Action 3: Export all audited pages to .TXT
        self.btn_export_text = QPushButton(tr("main.export_text"))
        self.btn_export_text.setFixedHeight(32)
        self.btn_export_text.setStyleSheet("background-color: #1e1e28; border: 1px solid #00d2ff; color: #00d2ff; font-weight: bold; font-size: 11px;")
        self.btn_export_text.setToolTip(tr("main.export_text_tooltip"))
        self.btn_export_text.clicked.connect(self.on_export_text)

        lp_lay.addLayout(header_lay)
        lp_lay.addWidget(self.file_list)
        lp_lay.addWidget(self.btn_batch)
        lp_lay.addWidget(self.btn_cancel_batch)
        lp_lay.addWidget(self.btn_export_text)

        # /////////////////////////////////#
        #         CANVAS (VIEWER)          #
        # /////////////////////////////////#
        self.canvas = MangaCanvas()

        # /////////////////////////////////#
        #       RIGHT PANEL (TRANSLATOR)   #
        # /////////////////////////////////#
        self.rp = QFrame()
        self.rp.setObjectName("SidePanel")
        rp_lay = QVBoxLayout(self.rp)
        rp_lay.setContentsMargins(4, 4, 4, 4)
        rp_lay.setSpacing(6)

        self.translator_page = TranslatorPanel(self)
        pacing = str(self.translator_page.cred_manager.data.get("request_pacing", "low")).lower()
        pacing_index = self.request_pacing_combo.findData(pacing)
        self.request_pacing_combo.setCurrentIndex(pacing_index if pacing_index >= 0 else 0)
        self.request_pacing_combo.currentIndexChanged.connect(self._request_pacing_changed)
        self._refresh_request_pacing_display()
        rp_lay.addWidget(self.translator_page, 1)

        # Styled dark cyan progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(14)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #2a2a35;
                border-radius: 3px;
                text-align: center;
                background-color: #121218;
                color: #00d2ff;
                font-size: 9px;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background-color: #00d2ff;
                border-radius: 2px;
            }
        """)
        rp_lay.addWidget(self.progress_bar)

        split.addWidget(self.lp)
        split.addWidget(self.canvas)
        split.addWidget(self.rp)
        split.setSizes([220, 880, 350])
        main_lay.addWidget(split, 1)

    # --- UI LOCKING & WORKSPACE ISOLATION ---
    def set_batch_ui_locked(self, locked: bool):
        """
        Disables or enables navigation, import, and reset controls
        to prevent race conditions and unintended project mutation during execution.
        """
        self.btn_open.setEnabled(not locked)
        self.btn_reset.setEnabled(not locked)
        self.btn_export_text.setEnabled(not locked)
        self.chk_all.setEnabled(not locked)
        self.translator_page.set_locked(locked, allow_audit=locked)
        self._update_current_page_audit_lock()

    def is_page_blocked_by_batch(self, path: str) -> bool:
        """True for queued or currently translating pages during a batch."""
        return bool(
            self.is_batching
            and path
            and (path == self._active_batch_path or path in self.batch_queue)
        )

    def page_has_existing_text(self, path: str) -> bool:
        """Return whether a page already has dialogue text before a new inference run."""
        panel = getattr(self, "translator_page", None)
        if not path or panel is None:
            return False
        if path == self.current_img_path:
            panel.save_current_page_editor()
        if panel.is_extraction_mode:
            return path in getattr(panel, "page_extraction_data", {})
        bubbles = getattr(panel, "page_bubbles_data", {}).get(path, [])
        if any(
            str(item.get("direct") or item.get("final") or "").strip()
            for item in bubbles if isinstance(item, dict)
        ):
            return True
        return any(str(line).strip() for line in getattr(panel, "path_dialogues_map", {}).get(path, []))

    def mark_page_inference_started(self, path: str):
        """Show a lock for a fresh page or a distinct refresh icon for existing text."""
        has_text = self.page_has_existing_text(path)
        state_key = "updating" if has_text else "processing"
        self.page_states[path] = PageState.UPDATING if has_text else PageState.PROCESSING
        message = tr(
            "widgets.status_retranslating_page" if has_text
            else "widgets.status_processing_page"
        )
        self.file_list.update_item_state(path, state_key, message)

    def set_page_status(self, path: str, state_name: str):
        """Synchronize an individual translation's terminal enum state with its list icon."""
        try:
            state = PageState[state_name.upper()]
        except KeyError:
            logger.warning(f"[PAGE STATUS] Unknown page state: {state_name}")
            return
        self.page_states[path] = state

    def _update_current_page_audit_lock(self):
        if hasattr(self, "translator_page") and self.is_batching:
            self.translator_page.set_page_audit_blocked(
                self.is_page_blocked_by_batch(self.current_img_path)
            )

    def on_project_reset_requested(self):
        """Prevents project wipe when inference processes are actively running."""
        if self.is_batching or (self.worker_thread and self.worker_thread.isRunning()):
            QMessageBox.warning(
                self, 
                tr("common.studio_busy"),
                tr("main.cannot_reset_workspace_while_translation")
            )
            return
        ProjectResetController.reset(self)

    # --- BATCH TRANSLATION ORCHESTRATION ---
    def on_batch_button_clicked(self):
        """Starts a new batch run or toggles pause/resume states on an existing queue."""
        if not self.is_batching:
            self.on_start_batch_translate()
        else:
            if not self.is_paused:
                self.is_paused = True
                self.btn_batch.setText(tr("main.resume_batch"))
                logger.info("[BATCH] Processing paused by user.")
            else:
                self.is_paused = False
                self.btn_batch.setText(tr("main.pause_batch"))
                logger.info("[BATCH] Processing resumed by user.")
                self.step_batch_translate()

    def on_cancel_batch_clicked(self):
        """Immediately stops the batch queue and prevents remaining pages from dispatching."""
        if not self.is_batching:
            return

        self.stop_requested = True
        self.stop_reason = "user"
        self.is_paused = False
        
        # Clear remaining queued tasks immediately
        self._cancelled_pending_paths = list(self.batch_queue)
        self.batch_queue.clear()
        
        self.btn_cancel_batch.setEnabled(False)
        self.btn_batch.setEnabled(False)
        self.btn_batch.setText(tr("main.stopping"))

        # If no background inference is in flight, finalize immediately
        if not self.worker_thread or not self.worker_thread.isRunning():
            self.finalize_batch_translate()

    def on_start_batch_translate(self):
        """Validates credentials, prepares the processing queue, and triggers execution."""
        if self.file_list.count() == 0:
            return

        # Include unsaved edits on the currently visible page when classifying retranslation.
        self.translator_page.save_current_page_editor()

        api_config = self.translator_page.get_active_api_config()
        if not api_config["has_credentials"]:
            QMessageBox.warning(
                self,
                tr("common.api_credentials_required"),
                tr("main.open_api_settings_and_configure_provider", provider_name=api_config['provider_name']),
            )
            return

        all_paths = [self.file_list.item(i).data(Qt.UserRole) for i in range(self.file_list.count())]
        paths = [
            self.file_list.item(i).data(Qt.UserRole)
            for i in range(self.file_list.count())
            if self.file_list.item(i).checkState() == Qt.Checked
        ]

        # If nothing is explicitly checked, target pending, error, busy, or unhandled pages
        if not paths:
            if self.translator_page.is_extraction_mode:
                paths = [
                    path for path in all_paths
                    if path not in self.translator_page.page_extraction_data
                ]
            else:
                paths = [
                    p for p in all_paths
                    if self.page_states.get(p) in (
                        PageState.UNMODIFIED,
                        PageState.EXTRACTED,
                        PageState.ERROR,
                        PageState.BUSY,
                        PageState.SAFETY,
                        PageState.WAITING,
                    )
                ]
            if not paths:
                QMessageBox.information(
                    self, tr("main.all_pages_completed"),
                    tr("main.all_pages_have_already_been_processed")
                )
                return

            marked = set(paths)
            self.chk_all.blockSignals(True)
            self.chk_all.setChecked(False)
            self.chk_all.blockSignals(False)
            for i in range(self.file_list.count()):
                it = self.file_list.item(i)
                it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in marked else Qt.Unchecked)

        self.batch_queue = list(paths)
        self._batch_previous_states = {
            path: self.page_states.get(path, PageState.UNMODIFIED)
            for path in self.batch_queue
        }
        self._cancelled_pending_paths = []
        self.total_batch_tasks = len(paths)
        self.completed_batch_tasks = 0
        self.failed_batch_tasks.clear()
        self.is_batching = True
        self._active_batch_path = None
        self.is_paused = False
        self.stop_requested = False
        self.stop_reason = None
        self._start_timed_job("Waiting to send")

        for path in self.batch_queue:
            self.page_states[path] = PageState.WAITING
            self.file_list.update_item_state(path, "waiting", tr("widgets.status_queued_for_batch"))

        # Lock entire UI for configuration safety
        self.set_batch_ui_locked(True)

        self.progress_bar.setRange(0, self.total_batch_tasks)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)

        self.btn_batch.setText(tr("main.pause_batch"))
        self.btn_batch.setEnabled(True)
        self.btn_cancel_batch.setEnabled(True)

        self.step_batch_translate()

    def _schedule_next(self):
        """Schedules the next page; the worker applies the configured provider pacing."""
        if self.stop_requested or not self.batch_queue:
            self.finalize_batch_translate()
        elif not self.is_paused:
            self._set_request_status("Waiting for next page")
            QTimer.singleShot(0, self.step_batch_translate)

    def step_batch_translate(self):
        """Dispatches the next image inference task in a background QThread."""
        if self.stop_requested or not self.batch_queue:
            self.finalize_batch_translate()
            return

        if self.is_paused:
            return

        self._set_request_status("Waiting to send")

        target_path = self.batch_queue.pop(0)
        self._active_batch_path = target_path
        self.mark_page_inference_started(target_path)
        self._update_current_page_audit_lock()

        api_config = self.translator_page.get_active_api_config()
        provider_id = api_config["provider_id"]

        # Keep stable translation rules as the system prefix, and send only page-specific context with the image.
        if hasattr(self.translator_page, "build_request_prompts"):
            system_prompt, page_prompt = self.translator_page.build_request_prompts(target_path)
        else:
            system_prompt, page_prompt = "", self.translator_page.get_full_prompt()

        estimate_prompt = f"{system_prompt}\n\n{page_prompt}" if system_prompt else page_prompt
        self.translator_page.update_token_estimate(target_path, estimate_prompt)
        if not self.translator_page.is_extraction_mode:
            self.translator_page.pending_language_pairs[target_path] = self.translator_page.current_language_pair()

        self.worker_thread = QThread()
        self.worker = MultimodalTranslationWorker(
            image_path=target_path,
            full_prompt=page_prompt,
            provider=provider_id,
            model_name=api_config["model"],
            api_key=api_config["api_key"],
            ollama_url=api_config["endpoint_url"],
            ollama_token=api_config["token"],
            thinking_level=api_config["thinking_level"],
            ollama_thinking=api_config.get("ollama_thinking"),
            system_prompt=system_prompt,
            connection_profile_id=api_config["connection_profile_id"],
            request_pacing=api_config["request_pacing"],
            response_mode=self.translator_page.response_mode,
        )
        self.worker.moveToThread(self.worker_thread)
        self.worker_thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.on_batch_page_finished)
        self.worker.error.connect(self.on_batch_page_error)
        self.worker.request_started.connect(self._on_request_started)
        self.worker_thread.finished.connect(self.worker.deleteLater)
        self.worker_thread.finished.connect(self.worker_thread.deleteLater)
        self.translator_page.show_inference_status(
            target_path,
            self.completed_batch_tasks + 1,
            self.total_batch_tasks,
        )
        self.worker_thread.start()

    def on_batch_page_finished(self, path: str, result: TranslationResult):
        """Processes background inference results and transitions page state."""
        provider_id = getattr(self.worker, "provider", None)
        # Gracefully release background thread handle
        if self.worker_thread:
            self.worker_thread.quit()
            self.worker_thread.wait()
            self.worker_thread = None

        self.completed_batch_tasks += 1
        self.progress_bar.setValue(self.completed_batch_tasks)

        status = result.status
        self.translator_page.set_page_thinking(path, result.thinking_summary)
        fname = os.path.basename(path)
        request_language_pair = self.translator_page.pending_language_pairs.pop(path, None)
        usage = result.usage or {}
        self.translator_page.page_token_usage[path] = usage.copy()
        if path == self.current_img_path:
            self.translator_page.show_token_usage(usage)

        if self.translator_page.is_extraction_mode and status in (
            ProviderStatus.SUCCESS, ProviderStatus.EMPTY
        ):
            self.translator_page.store_extraction_result(path, result)
            self.page_states[path] = PageState.EXTRACTED
            self.file_list.update_item_state(
                path,
                "ready",
                tr("translator.extraction_page_processed", count=len(result.bubbles)),
            )

        elif status == ProviderStatus.SUCCESS:
            self.translator_page.page_language_pairs[path] = (
                request_language_pair or self.translator_page.current_language_pair()
            )
            self.page_states[path] = PageState.READY
            self.file_list.update_item_state(
                path, "ready",
                tr("widgets.status_translated_dialogues", count=len(result.bubbles)),
            )
            self.translator_page.page_bubbles_data[path] = result.bubbles
            self.translator_page.path_dialogues_map[path] = [b.get("direct") for b in result.bubbles if b.get("direct")]

        elif status == ProviderStatus.EMPTY:
            self.translator_page.page_language_pairs.pop(path, None)
            self.page_states[path] = PageState.EMPTY
            self.file_list.update_item_state(
                path, "empty", result.message or tr("widgets.status_silent_panel")
            )
            self.translator_page.page_bubbles_data[path] = []
            self.translator_page.path_dialogues_map.pop(path, None)

        elif status == ProviderStatus.SAFETY_BLOCKED:
            self.page_states[path] = PageState.SAFETY
            self.file_list.update_item_state(path, "safety", result.message)
            self.failed_batch_tasks.append((fname, result.message, path))

        elif status == ProviderStatus.SERVER_BUSY:
            self.page_states[path] = PageState.BUSY
            self.file_list.update_item_state(path, "busy", result.message)
            self.failed_batch_tasks.append((fname, result.message, path))

        else:  # ERROR
            self.page_states[path] = PageState.ERROR
            self.file_list.update_item_state(
                path, "error", result.message or tr("widgets.status_translation_failed")
            )
            self.failed_batch_tasks.append((fname, result.message, path))

        if path == self._active_batch_path:
            self._active_batch_path = None
        if path == self.current_img_path and status in (ProviderStatus.SUCCESS, ProviderStatus.EMPTY):
            self.translator_page.populate_bubble_editor(result.bubbles)
        if path == self.current_img_path:
            self._update_current_page_audit_lock()

        self.refresh_usage_summary()
        if self.stop_requested:
            self.finalize_batch_translate()
        elif provider_id == "anthropic" and status == ProviderStatus.SAFETY_BLOCKED and self.batch_queue:
            self._confirm_batch_after_claude_refusal()
        else:
            self._schedule_next()

    def _confirm_batch_after_claude_refusal(self):
        """Hold unsent pages until the user decides whether to continue."""
        self.is_paused = True
        self.btn_batch.setText(tr("main.resume_batch"))
        choice = QMessageBox.question(
            self,
            tr("translator.content_blocked_by_llm_provider"),
            tr("main.batch_claude_refusal_continue", count=len(self.batch_queue)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if not self.is_batching or self.stop_requested:
            return
        if choice == QMessageBox.StandardButton.Yes:
            self.is_paused = False
            self.btn_batch.setText(tr("main.pause_batch"))
            self._schedule_next()
        else:
            self.on_cancel_batch_clicked()

    def _update_ui_language_button(self):
        """Show the saved locale choice without loading additional catalogs."""
        selected = i18n.get_saved_language() or "auto"
        if selected.casefold() == "auto":
            display_name = tr("settings.language.auto")
        else:
            normalized = selected.replace("_", "-").casefold()
            display_name = next(
                (
                    name for code, name in i18n.available_languages()
                    if code.replace("_", "-").casefold() == normalized
                ),
                selected,
            )
        # Keep the selector compact with the native name, while retaining the
        # bilingual catalog label in its tooltip and in the menu itself.
        native_name = display_name
        if " (" in display_name and display_name.endswith(")"):
            native_name = display_name.rsplit(" (", 1)[1][:-1]
        button_text = f"🌐 {native_name}"
        metrics = self.btn_ui_language.fontMetrics()
        requested_width = metrics.horizontalAdvance(button_text) + 42
        button_width = max(112, min(300, requested_width))
        available_text_width = max(50, button_width - 42)
        visible_name = metrics.elidedText(native_name, Qt.ElideRight, available_text_width)
        self.btn_ui_language.setText(f"🌐 {visible_name}")
        self.btn_ui_language.setFixedWidth(button_width)
        self.btn_ui_language.setToolTip(display_name)

    def _save_ui_language(self, code):
        """Persist the interface locale; the active UI reloads on next launch."""
        selected = i18n.get_saved_language() or "auto"
        if selected.casefold() == code.casefold():
            return
        if not i18n.save_language(code):
            QMessageBox.warning(
                self,
                i18n.tr("settings.language.save_error.title"),
                i18n.tr("settings.language.save_error.body"),
            )
            return
        self._update_ui_language_button()
        if code != i18n.current_language():
            QMessageBox.information(
                self,
                i18n.tr("settings.language.restart_required.title"),
                i18n.tr("settings.language.restart_required.body"),
            )

    def on_batch_page_error(self, path: str, error_msg: str):
        """Handles unhandled worker thread errors during batch translation."""
        self.translator_page.pending_language_pairs.pop(path, None)
        if self.worker_thread:
            self.worker_thread.quit()
            self.worker_thread.wait()
            self.worker_thread = None

        # Immediate shutdown on Daily Quota exhaustion (RPD) to preserve remaining tasks
        if "DAILY_QUOTA" in error_msg:
            self.batch_queue.insert(0, path)
            self.page_states[path] = PageState.UNMODIFIED
            self.file_list.update_item_state(path, "unmodified", tr("widgets.status_daily_quota_exhausted"))
            self.stop_requested = True
            self.stop_reason = "quota"
            self._active_batch_path = None
            logger.warning(f"[BATCH QUOTA] Daily quota exhausted on {os.path.basename(path)}. Halting batch.")
            self.finalize_batch_translate()
            return

        self.completed_batch_tasks += 1
        self.progress_bar.setValue(self.completed_batch_tasks)

        fname = os.path.basename(path)
        self.page_states[path] = PageState.ERROR
        self.file_list.update_item_state(path, "error", error_msg[:60])
        self.failed_batch_tasks.append((fname, error_msg[:60], path))
        if path == self._active_batch_path:
            self._active_batch_path = None
        self._update_current_page_audit_lock()

        logger.error(f"[BATCH ERROR] on {path}: {error_msg}")

        if self.stop_requested:
            self.finalize_batch_translate()
        else:
            self._schedule_next()

    def finalize_batch_translate(self):
        """Concludes the batch run, unlocks controls, and reports completed and failed tasks."""
        self.is_batching = False
        self.is_paused = False
        self._active_batch_path = None
        self._finish_timed_job(
            "Batch complete" if not self.stop_requested and not self.failed_batch_tasks else "Batch finished"
        )
        self.progress_bar.setVisible(False)
        self.btn_batch.setEnabled(True)
        self.btn_batch.setText(
            tr("main.run_batch_extraction") if self.translator_page.is_extraction_mode
            else tr("common.run_batch_translate")
        )
        self.btn_cancel_batch.setEnabled(False)

        # Unlock UI controls completely
        self.set_batch_ui_locked(False)

        pending = list(self.batch_queue)
        self.batch_queue.clear()
        pending = list(dict.fromkeys(pending + self._cancelled_pending_paths))
        self._cancelled_pending_paths = []
        for path in pending:
            previous_state = self._batch_previous_states.get(path, PageState.UNMODIFIED)
            self.page_states[path] = previous_state
            state_key = previous_state.name.lower()
            self.file_list.update_item_state(
                path, state_key,
                tr("widgets.status_batch_stopped_before_send", state=tr(f"widgets.state_{state_key}")),
            )
        self._batch_previous_states.clear()
        successful_count = self.completed_batch_tasks - len(self.failed_batch_tasks)
        if self._close_pending:
            # Finish the current synchronous provider call, discard unsent work,
            # then close without opening a modal completion/error dialog.
            QTimer.singleShot(0, self.close)
            return
        if not self.stop_requested and not self.failed_batch_tasks and not pending:
            self.translator_page.show_status_message(
                tr(
                    "main.batch_status_complete",
                    successful_count=successful_count,
                    total_count=self.total_batch_tasks,
                ),
                "#00e676",
            )
        else:
            self.translator_page.show_status_message(
                tr(
                    "main.batch_status_finished",
                    successful_count=successful_count,
                    failed_count=len(self.failed_batch_tasks),
                    pending_count=len(pending),
                ),
                "#ffd600",
            )

        if not self.failed_batch_tasks and not pending and not self.stop_requested:
            QMessageBox.information(
                self,
                tr("main.batch_complete"),
                f"{tr('main.all_pages_completed')} ({successful_count}/{self.total_batch_tasks})",
            )
            return

        # Keep failed, busy, safety-blocked and pending tasks selected for fast retry
        retry_paths = {p for _, _, p in self.failed_batch_tasks} | set(pending)
        self.chk_all.blockSignals(True)
        self.chk_all.setChecked(False)
        self.chk_all.blockSignals(False)

        for i in range(self.file_list.count()):
            it = self.file_list.item(i)
            it.setCheckState(Qt.Checked if it.data(Qt.UserRole) in retry_paths else Qt.Unchecked)

        reason_keys = {
            "quota": "main.batch_reason_quota_exhausted",
            "user": "main.batch_reason_stopped_by_user",
        }
        head = tr(reason_keys.get(self.stop_reason, "main.batch_reason_some_issues"))

        failed_lines = [f"• {f} ➔ {r}" for f, r, _ in self.failed_batch_tasks]
        detail = "\n".join(failed_lines[:15])
        if len(failed_lines) > 15:
            detail += "\n" + tr("main.batch_more_failed_pages", count=len(failed_lines) - 15)

        box = QMessageBox(self)
        box.setWindowTitle(tr("main.batch_finished"))
        box.setIcon(QMessageBox.Warning if (self.failed_batch_tasks or self.stop_requested) else QMessageBox.Information)
        box.setText(
            tr("main.head_processed_successful_count_issues_c", head=head, successful_count=successful_count, count=len(self.failed_batch_tasks), count2=len(pending))
        )
        if detail:
            box.setDetailedText(detail)
        box.exec()

    # --- SCRIPT EXPORT AND PERSISTENCE ---
    def on_export_text(self):
        """Open the format chooser and export the current in-memory page text."""
        self.translator_page.save_current_page_editor()
        paths = self.translator_page._get_all_project_paths()
        if not paths:
            QMessageBox.warning(self, tr("common.notice"), tr("main.no_images_loaded_in_the_project"))
            return

        document = build_export_document(
            paths,
            self.translator_page.page_bubbles_data,
            self.translator_page.path_dialogues_map,
            self.translator_page.page_extraction_data,
            extraction_only=self.translator_page.is_extraction_mode,
        )
        has_translations = any(page["translations"] for page in document["pages"])
        has_originals = any(page["originals"] for page in document["pages"])
        if not has_translations and not has_originals:
            QMessageBox.warning(self, tr("common.notice"), "No hay textos extraídos o traducciones para exportar.")
            return

        dialog = ExportDialog(
            has_translations=has_translations,
            project_defaults=self.translator_page.get_project_export_defaults(paths),
            export_directory=self.translator_page.translations_root,
            extraction_mode=self.translator_page.is_extraction_mode,
            parent=self,
        )
        if dialog.exec() != QDialog.Accepted:
            return
        options = dialog.get_options()

        if options["format"] == "pdf":
            return
        output_path = options["output_path"]
        action = options.get("manga_cleaner_action", "export_txt")
        saves_cleaner_txt = options["format"] != "manga_cleaner" or action in ("both", "export_txt")
        if options["format"] != "manga_cleaner" or saves_cleaner_txt:
            self.translator_page.remember_export_directory(options["export_directory"])
        if saves_cleaner_txt and os.path.exists(output_path):
            answer = QMessageBox.question(
                self,
                "Confirmar reemplazo",
                f"El archivo ya existe:\n{output_path}\n\n¿Quieres reemplazarlo?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        if options["format"] == "manga_cleaner":
            self._export_manga_cleaner_script(
                paths, options["series_title"], options["chapter"], output_path, action
            )
            return

        try:
            if options["format"] == "docx":
                from src.backend.exporting.word import write_docx
                write_docx(
                    output_path,
                    document,
                    options["content_mode"],
                    options["include_subtext"],
                    options["include_sfx_meaning"],
                )
            else:
                text = render_plain_text(
                    document,
                    options["content_mode"],
                    options["include_subtext"],
                    options["include_sfx_meaning"],
                )
                with open(output_path, "w", encoding="utf-8-sig", newline="\n") as file:
                    file.write(text)
            QMessageBox.information(self, "Exportación completada", f"Se guardó el archivo:\n{output_path}")
        except ImportError as error:
            QMessageBox.critical(
                self,
                "Falta la dependencia de Word",
                "No se pudo crear el DOCX. Activa el venv y ejecuta:\n"
                "python -m pip install python-docx==1.2.0 lxml==6.2.1\n\n"
                f"{error}",
            )
        except Exception as error:
            QMessageBox.critical(self, "Error al exportar", str(error))

    def _export_manga_cleaner_script(self, paths, series_title, chapter, output_path, action="export_txt"):
        """Save and/or send the final Manga Cleaner-compatible script."""
        if not self.translator_page.path_dialogues_map:
            QMessageBox.warning(self, tr("common.notice"), tr("main.there_are_no_translated_or_reviewed"))
            return

        try:
            template = TranslationScriptEngine.generate_template(
                paths, series_title=series_title, chapter_num=chapter
            )
            script_text = TranslationScriptEngine.render_full_script(
                template,
                paths,
                self.translator_page.path_dialogues_map
            )
            if action in ("both", "export_txt"):
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                with open(output_path, "w", encoding="utf-8") as file:
                    file.write(script_text)
                self._mark_cleaner_script_exported()

            if action in ("both", "send"):
                delivered, error = self._send_script_to_cleaner(
                    script_text, series_title, chapter, os.path.basename(output_path)
                )
                if action == "send" and not delivered:
                    answer = QMessageBox.question(
                        self,
                        tr("main.cleaner_bridge_title"),
                        tr("main.cleaner_bridge_fallback_save", error=error),
                        QMessageBox.Save | QMessageBox.Cancel,
                        QMessageBox.Save,
                    )
                    if answer == QMessageBox.Save:
                        if os.path.exists(output_path):
                            replace_answer = QMessageBox.question(
                                self,
                                tr("main.cleaner_bridge_title"),
                                f"{output_path}\n\n{tr('main.replace_existing_export')}",
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No,
                            )
                            if replace_answer != QMessageBox.Yes:
                                return
                        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                        with open(output_path, "w", encoding="utf-8") as file:
                            file.write(script_text)
                        self.translator_page.remember_export_directory(os.path.dirname(output_path))
                        self._mark_cleaner_script_exported()
                        QMessageBox.information(
                            self, tr("main.export_complete"),
                            tr("main.cleaner_bridge_fallback_saved", path=output_path),
                        )
                    return

                if action == "send":
                    QMessageBox.information(
                        self, tr("main.cleaner_bridge_title"),
                        tr("main.cleaner_bridge_delivered"),
                    )
                elif delivered:
                    QMessageBox.information(
                        self, tr("main.export_complete"),
                        tr("main.cleaner_bridge_both_success", path=output_path),
                    )
                else:
                    QMessageBox.warning(
                        self, tr("main.cleaner_bridge_title"),
                        tr("main.cleaner_bridge_both_partial", path=output_path, error=error),
                    )
            else:
                QMessageBox.information(
                    self, tr("main.export_complete"),
                    tr("main.cleaner_bridge_txt_saved", path=output_path),
                )
        except Exception as e:
            QMessageBox.critical(self, tr("main.save_error"), tr("main.could_not_write_script_file_e", e=e))

    def _mark_cleaner_script_exported(self):
        for path in self.translator_page.path_dialogues_map:
            self.page_states[path] = PageState.SCRIPT_SYNCED
            self.file_list.update_item_state(
                path, "script_synced", tr("widgets.status_written_to_script")
            )

    @staticmethod
    def _send_script_to_cleaner(script_text, series_title, chapter, suggested_name):
        """Send one authenticated UTF-8 script over the local Qt IPC socket."""
        try:
            if len(script_text.encode("utf-8")) > cleaner_bridge.MAX_MESSAGE_BYTES:
                return False, "The script exceeds the local bridge size limit."
            message = cleaner_bridge.create_import_message(
                script_text, series_title, chapter, suggested_name
            )
            payload = (
                json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n"
            ).encode("utf-8")
            if len(payload) > cleaner_bridge.MAX_MESSAGE_BYTES:
                return False, "The script exceeds the local bridge size limit."

            socket = QLocalSocket()
            socket.connectToServer(cleaner_bridge.ENDPOINT_NAME)
            if not socket.waitForConnected(1200):
                return False, socket.errorString()
            socket.write(payload)
            socket.flush()
            if not socket.waitForBytesWritten(1800):
                error = socket.errorString()
                socket.abort()
                return False, error
            if not socket.waitForReadyRead(3500):
                error = socket.errorString() or "Manga Cleaner did not respond."
                socket.abort()
                return False, error
            response_bytes = bytes(socket.readAll()).split(b"\n", 1)[0]
            socket.disconnectFromServer()
            response = json.loads(response_bytes.decode("utf-8"))
            if response.get("ok") and response.get("status") == "request_received":
                return True, ""
            return False, response.get("status", "Manga Cleaner rejected the request.")
        except (OSError, UnicodeError, ValueError, AttributeError) as error:
            return False, str(error)

    # --- PAGE NAVIGATION & ASSET SYNCHRONIZATION ---
    def on_open_folder(self):
        """Opens directory picker and initializes project assets."""
        p = QFileDialog.getExistingDirectory(self, tr("main.select_folder"))
        if p:
            self.current_project_dir = p
            self.image_sessions.clear()
            self._image_cache_bytes = 0
            self.page_states.clear()
            self.file_list.clear()
            self.translator_page.page_bubbles_data.clear()
            self.translator_page.path_dialogues_map.clear()
            self.translator_page.page_token_usage.clear()
            self.translator_page.page_thinking_data.clear()
            self.translator_page.page_language_pairs.clear()
            self.translator_page.pending_language_pairs.clear()
            self.translator_page.reset_extraction_data()
            self.current_img_path = None

            natural_key = lambda name: [int(s) if s.isdigit() else s.lower() for s in re.split(r"(\d+)", name)]
            for f in sorted(os.listdir(p), key=natural_key):
                if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                    full_path = os.path.join(p, f)
                    self.page_states[full_path] = PageState.UNMODIFIED
                    self.file_list.add_file(full_path)

            self.translator_page.populate_bubble_editor([])
            self.translator_page.update_token_estimate()

    def mark_current_modified(self):
        """Marks active page as modified when user manually changes dialogues."""
        if self.current_img_path and not self.is_page_blocked_by_batch(self.current_img_path):
            if self.page_states.get(self.current_img_path) != PageState.MODIFIED:
                self.page_states[self.current_img_path] = PageState.MODIFIED
                self.file_list.update_item_state(
                    self.current_img_path, "modified", tr("widgets.status_locally_modified")
                )

    def on_file_clicked(self, it):
        """Loads selected image into canvas viewer and renders its dialogue editor."""
        path_real = it.data(Qt.UserRole)
        if path_real == self.current_img_path:
            return

        if self.current_img_path:
            self.translator_page.save_current_page_editor()

        self.current_img_path = path_real

        if path_real in self.image_sessions:
            img = self.image_sessions[path_real]
            self.image_sessions.move_to_end(path_real)
            self.canvas.set_image(img)
        else:
            try:
                img_data = np.fromfile(path_real, dtype=np.uint8)
                img = cv2.imdecode(img_data, cv2.IMREAD_UNCHANGED)
                if img is not None:
                    if len(img.shape) == 2:
                        img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
                    elif len(img.shape) == 3 and img.shape[2] == 4:
                        img = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
                    else:
                        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

                    self.canvas.set_image(img)
                    self._cache_page_image(path_real, img)
                else:
                    QMessageBox.warning(self, tr("main.image_decode_error"), tr("main.failed_to_decode_image_file_basename", basename=os.path.basename(path_real)))
            except Exception as e:
                QMessageBox.warning(self, tr("main.image_load_error"), tr("main.could_not_load_image_file_e", e=e))

        self.translator_page.load_page_state(path_real)

    def _cache_page_image(self, path: str, image) -> None:
        """Cache decoded pages up to a fixed RAM budget; translation maps are independent."""
        image_bytes = int(getattr(image, "nbytes", 0) or 0)
        if image_bytes <= 0 or image_bytes > self.IMAGE_CACHE_MAX_BYTES:
            return

        previous = self.image_sessions.pop(path, None)
        if previous is not None:
            self._image_cache_bytes -= int(getattr(previous, "nbytes", 0) or 0)
        self.image_sessions[path] = image
        self._image_cache_bytes += image_bytes

        while self._image_cache_bytes > self.IMAGE_CACHE_MAX_BYTES and self.image_sessions:
            _, evicted = self.image_sessions.popitem(last=False)
            self._image_cache_bytes -= int(getattr(evicted, "nbytes", 0) or 0)

    def toggle_all_files(self, checked):
        """Toggles check state for all items in the assets list."""
        state = Qt.Checked if checked else Qt.Unchecked
        for i in range(self.file_list.count()):
            self.file_list.item(i).setCheckState(state)

    def keyPressEvent(self, event):
        """Activates hand drag mode while Spacebar is held down."""
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self.is_space_moving = True
            self.canvas.setDragMode(QGraphicsView.ScrollHandDrag)
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        """Restores normal canvas cursor upon Spacebar release."""
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self.is_space_moving = False
            self.canvas.setDragMode(QGraphicsView.NoDrag)
        super().keyReleaseEvent(event)

    def _translation_worker_running(self) -> bool:
        """Check both batch and single-page threads before allowing Qt teardown."""
        batch_running = bool(self.worker_thread and self.worker_thread.isRunning())
        single_worker = getattr(self.translator_page, "active_worker", None)
        single_running = bool(single_worker and single_worker.isRunning())
        return batch_running or single_running

    def _close_after_translation(self):
        """Poll until synchronous provider work has returned, then close safely."""
        if self.is_batching or self._translation_worker_running():
            QTimer.singleShot(100, self._close_after_translation)
            return
        self.close()

    def closeEvent(self, event: QCloseEvent):
        """Defer application teardown while a provider QThread is still running."""
        if self.is_batching or self._translation_worker_running():
            event.ignore()
            if not self._close_pending:
                self._close_pending = True
                if self.is_batching:
                    # Stop dispatching queued pages; the active synchronous request
                    # must finish naturally because QThread.quit() cannot interrupt it.
                    self.on_cancel_batch_clicked()
                QTimer.singleShot(100, self._close_after_translation)
            return
        super().closeEvent(event)

    def refresh_usage_summary(self):
        """Refresh the colored provider summary and Gemini's compact quota status."""
        if not hasattr(self, "translator_page"):
            return
        config = self.translator_page.get_active_api_config()
        provider = config["provider_id"]
        provider_name = config.get("provider_name") or provider.title()
        model = config["model"]
        thinking = str(config.get("thinking_level", "")).strip().lower()
        if provider == "ollama":
            provider_name = "Ollama (Local)" if config["is_lan"] else "Ollama (Cloud)"
            thinking_available = True
            ollama_thinking = config.get("ollama_thinking")
            if ollama_thinking is None:
                thinking_label = tr("main.thinking_ollama_default")
            elif isinstance(ollama_thinking, bool):
                thinking_label = tr(
                    "main.thinking_ollama_enabled" if ollama_thinking else "main.thinking_ollama_disabled"
                )
            else:
                normalized_ollama_level = str(ollama_thinking).strip().lower()
                thinking_label = (
                    tr(f"main.thinking_{normalized_ollama_level}")
                    if normalized_ollama_level in {"minimal", "low", "medium", "high"}
                    else str(ollama_thinking)
                )
        elif provider == "openrouter":
            # This card reports the option sent in the request, not a verified
            # capability. OpenRouter model/provider metadata can be incomplete.
            selected_reasoning = str(config.get("openrouter_reasoning") or "enabled").lower()
            thinking_available = True
            if selected_reasoning == "disabled":
                thinking_label = tr("api_settings.openrouter_reasoning_disabled")
            else:
                thinking_label = tr("api_settings.openrouter_reasoning_enabled_default")
        else:
            thinking_available = (
                provider == "gemini"
                and bool(thinking)
                and bool(AIClientManager.get_provider("gemini").supported_thinking_levels(model))
            )
            thinking_label = (
                tr(f"main.thinking_{thinking}") if thinking_available
                else tr("main.thinking_not_available")
            )
        provider_label = html.escape(str(provider_name))
        model_label = html.escape(str(model or tr("main.no_model_selected")))
        thinking_label = html.escape(thinking_label)
        thinking_color = "#00d4ff" if thinking_available else "#ff5252"
        self._header_info = (
            f"<span style='color:#c1c1ce'>{tr('common.provider')}</span> <span style='color:#00d4ff'>{provider_label}</span><br>"
            f"<span style='color:#c1c1ce'>{tr('api_settings.model')}</span> <span style='color:#00d4ff'>{model_label}</span><br>"
            f"<span style='color:#c1c1ce'>{tr('main.thinking_label')}</span> "
            f"<span style='color:{thinking_color}'>{thinking_label}</span>"
        )
        if not config["has_credentials"] and self._job_started_at is None:
            self._request_status = "Credentials needed"
        elif config["has_credentials"] and self._request_status == "Credentials needed":
            self._request_status = "Ready"
        self._update_elapsed_display()
        self.lbl_usage_summary.setToolTip(
            tr("main.request_pacing_upper_provider_model_and", upper=config['request_pacing'].upper())
        )
        self.lbl_rpd_status.setVisible(provider == "gemini" and bool(model))
        self.provider_warning.set_notice(*provider_warning_notice(provider))
        if provider == "gemini" and model:
            state = self.usage_manager.get_gemini_rpd(config["connection_profile_id"], model)
            self._refresh_gemini_rpd_status(state["limit"], state["used"])

    @staticmethod
    def _format_elapsed(seconds: float) -> str:
        total = max(0, int(seconds))
        hours, remainder = divmod(total, 3600)
        minutes, secs = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"

    def _update_elapsed_display(self):
        if not hasattr(self, "lbl_usage_summary"):
            return
        if self._job_started_at is not None:
            elapsed = time.monotonic() - self._job_started_at
            duration = self._format_elapsed(elapsed)
            time_color = "#00d4ff"
            time_label = tr("main.elapsed_time", duration=duration)
        elif self._last_job_duration is not None:
            duration = self._format_elapsed(self._last_job_duration)
            time_color = "#00e676" if self._request_status in ("Complete", "Batch complete") else "#ffd600"
            time_label = tr("main.total_work_time", duration=duration)
        else:
            time_label = ""
        time_line = (
            f"<br><span style='color:{time_color}'>{html.escape(time_label)}</span>"
            if time_label else ""
        )
        status_text = self._localized_request_status()
        status_color = self._request_status_color()
        self.lbl_usage_summary.setText(tr(
            "main.header_info_status_escape",
            header_info=self._header_info,
            activity_color=status_color,
            escape=html.escape(status_text),
            time_line=time_line,
        ))

    def _localized_request_status(self) -> str:
        """Return the current connection/work state using the active UI locale."""
        status_keys = {
            "Ready": "main.status_ready",
            "Credentials needed": "main.status_credentials_needed",
            "Waiting for next page": "main.status_waiting_for_next_page",
            "Waiting to send": "main.status_waiting_to_send",
            "Working — waiting for API response": "main.status_working_waiting_api",
            "Complete": "main.status_complete",
            "Batch complete": "main.status_batch_complete",
            "Batch finished": "main.status_batch_finished",
            "Failed": "main.status_failed",
            "Stopping": "main.status_stopping",
        }
        return tr(status_keys.get(self._request_status, "main.status_ready"))

    def _request_status_color(self) -> str:
        """Keep connection readiness and active work states visually distinct."""
        if self._request_status in {"Ready", "Complete", "Batch complete"}:
            return "#00e676"
        if self._request_status in {"Credentials needed", "Failed"}:
            return "#ff5252"
        return "#ffd600"

    def _start_timed_job(self, status: str = "Waiting to send"):
        self.elapsed_timer.stop()
        self._job_started_at = None
        self._last_job_duration = None
        self._request_status = status
        self._update_elapsed_display()

    def _on_request_started(self):
        if self._job_started_at is None:
            self._job_started_at = time.monotonic()
            self._last_job_duration = None
            self.elapsed_timer.start()
        # Each batch page changes the state back to "Waiting to send". Always
        # switch to the in-flight state when its paced request actually starts,
        # even while the batch-wide elapsed timer is already running.
        self._request_status = "Working — waiting for API response"
        self._update_elapsed_display()

    def _finish_timed_job(self, status: str):
        if self._job_started_at is not None:
            self._last_job_duration = time.monotonic() - self._job_started_at
        self._job_started_at = None
        self.elapsed_timer.stop()
        self._request_status = status
        self._update_elapsed_display()

    def _set_request_status(self, status: str):
        self._request_status = status
        self._update_elapsed_display()

    def _request_pacing_changed(self, *_):
        mode = str(self.request_pacing_combo.currentData() or "low").lower()
        self.translator_page.cred_manager.save({"request_pacing": mode})
        self._refresh_request_pacing_display()
        self.refresh_usage_summary()

    def _refresh_request_pacing_display(self):
        """Show the theoretical request-start rate for the selected pacing level."""
        if not hasattr(self, "lbl_pacing_rpm"):
            return
        mode = str(self.request_pacing_combo.currentData() or "low").lower()
        interval = RequestPacer.interval_for_mode(mode)
        rpm = 60 / interval
        rpm_text = f"{rpm:.0f} RPM" if rpm.is_integer() else f"~{rpm:.0f} RPM"
        colors = {"low": "#ff5252", "high": "#00e676", "max": "#ff9800"}
        self.lbl_pacing_rpm.setText(rpm_text)
        self.lbl_pacing_rpm.setStyleSheet(
            f"color: {colors.get(mode, colors['low'])}; font-size: 9px; font-weight: bold;"
        )

    def _refresh_gemini_rpd_status(self, limit: int, used: int):
        """Show the Gemini meter state without exposing editable fields in the header."""
        if limit > 0 and used > limit:
            text = f"RPD: {used} / {limit}"
            color = "#ff5252"
        elif limit == 0:
            text = f"RPD: {used} / 0"
            color = "#a0a0ad"
        else:
            text = f"RPD: {used} / {limit}"
            color = "#00e676"
        self.lbl_rpd_status.setText(text)
        self.lbl_rpd_status.setStyleSheet(f"color: {color}; font-size: 9px; font-weight: bold;")

    def open_usage_history(self):
        """Opens the local provider usage history."""
        config = self.translator_page.get_active_api_config()
        dialog = UsageHistoryDialog(
            self.usage_manager,
            config["provider_id"],
            config["model"],
            self,
            connection_profile_name=config["connection_profile_name"],
            connection_profiles={
                profile_id: str(profile.get("name") or "Unnamed connection")
                for profile_id, profile in self.translator_page.cred_manager.get_connection_profiles().items()
            },
        )
        if dialog.exec() == QDialog.Accepted:
            self.refresh_usage_summary()
