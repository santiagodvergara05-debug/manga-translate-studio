"""
Reusable interface widgets, file navigation list, and dynamic SVG icon provider.

Loads application icons directly from the assets/ directory with fallback handling,
and provides project asset list management.
"""

import os
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QSizePolicy,
)
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtCore import Qt, QSize, QTimer
from src.backend.prompt_manager import get_subtext_priority
from src.utils.paths import Paths
from src.utils.logger import logger
from src.utils.i18n import tr

# Mapping between application state keys and actual filenames inside assets/
ASSET_ICON_MAP = {
    "unmodified": "icon_unassigned_1.svg",
    "waiting": "icon_waiting.svg",
    "processing": "icon_lock.svg",
    "updating": "icon_updating.svg",
    "ready": "icon_ready.svg",
    "extracted": "icon_ready.svg",
    "empty": "icon_empty.svg",
    "busy": "icon_busy.svg",
    "safety": "icon_safety.svg",
    "modified": "icon_modified.svg",
    "script_synced": "icon_script_synced.svg",
    "error": "icon_error.svg",
    "lock": "icon_lock.svg",
    "notification_vertical": "notification_vertical.svg",
    "notification_sfx": "notification_sfx.svg",
    "notification_r18_19_adult": "notification_r18_19_adult.svg",
    "notification_subtext": "notification_subtext.svg",
    "notification_subtext_custom": "notification_subtext_custom.svg",
    "notification_user_rules": "notification_user_rules.svg",
    "notification_warning": "notification_warning.svg",
}


class IconProvider:
    """
    Loads, renders, and caches vector icons from the assets/ directory.
    Uses QSvgRenderer to produce crisp antialiased pixmaps at any requested size.
    """
    _cache: dict[tuple[str, int, int], QIcon] = {}

    @classmethod
    def get(cls, state_key: str, size: int = 18, *, width: int | None = None) -> QIcon:
        """
        Retrieves a cached QIcon for the given state key and pixel size.

        Args:
            state_key (str): State identifier (e.g., 'ready', 'unmodified', 'error').
            size (int): Target height in pixels.
            width (int | None): Target width. Defaults to the height.

        Returns:
            QIcon: Rendered icon instance.
        """
        clean_key = state_key.lower().strip()
        width = size if width is None else width
        cache_lookup = (clean_key, width, size)
        
        if cache_lookup in cls._cache:
            return cls._cache[cache_lookup]

        filename = ASSET_ICON_MAP.get(clean_key, "icon_unassigned_1.svg")
        icon_path = os.path.join(Paths.BUNDLE_DIR, "assets", filename)

        if os.path.exists(icon_path):
            renderer = QSvgRenderer(icon_path)
            pixmap = QPixmap(width, size)
            pixmap.fill(Qt.transparent)

            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            renderer.render(painter)
            painter.end()

            icon = QIcon(pixmap)
        else:
            logger.warning(f"[ICON_PROVIDER] Vector asset not found: {icon_path}")
            icon = QIcon()

        cls._cache[cache_lookup] = icon
        return icon


def provider_warning_notice(provider_id: str) -> tuple[str | None, str]:
    """Resolve the current provider's notice for either application surface."""
    if provider_id == "anthropic":
        return "anthropic_usage", tr("api_settings.anthropic_warning_tooltip")
    return None, ""


class WarningIndicator(QFrame):
    """Show a notice and pulse for one minute when its reason changes."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("WarningIndicator")
        self.setStyleSheet("QFrame#WarningIndicator { background-color: #0b0b0e; border-radius: 4px; }")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 4, 8, 4)
        self._icon = QLabel()
        self._icon.setFixedSize(16, 16)
        self._icon.setPixmap(IconProvider.get("notification_warning", 16).pixmap(16, 16))
        row.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignVCenter)
        self._opacity = QGraphicsOpacityEffect(self._icon)
        self._icon.setGraphicsEffect(self._opacity)
        self._blink = QTimer(self)
        self._blink.setInterval(700)
        self._blink.timeout.connect(self._toggle_opacity)
        self._settle = QTimer(self)
        self._settle.setSingleShot(True)
        self._settle.timeout.connect(self._stop_blinking)
        self._reason = None
        self.hide()

    def set_notice(self, reason: str | None, message: str = "", *, animate: bool = True):
        """Update the tooltip. Pass None as the reason to clear the notice."""
        tooltip = message if reason else ""
        self.setToolTip(tooltip)
        self._icon.setToolTip(tooltip)
        self._icon.setAccessibleName(tooltip)
        if reason == self._reason:
            return
        self._reason = reason
        self._stop_blinking()
        self.setVisible(bool(reason))
        if reason and animate:
            self._blink.start()
            self._settle.start(60_000)

    def _toggle_opacity(self):
        self._opacity.setOpacity(0.25 if self._opacity.opacity() == 1.0 else 1.0)

    def _stop_blinking(self):
        self._blink.stop()
        self._settle.stop()
        self._opacity.setOpacity(1.0)


class RuleIndicators(QFrame):
    """Compact reminders for the effective rules in the current workflow."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("RuleIndicators")
        self.setStyleSheet("QFrame#RuleIndicators { background-color: #0b0b0e; border-radius: 4px; }")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 0, 8, 0)
        row.setSpacing(6)
        row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._icons = {}
        for name, title_key in (
            ("vertical", "translator.option_vertical_text_title"),
            ("sfx", "translator.option_sfx_title"),
            ("r18_19_adult", "translator.option_r19_title"),
            ("subtext", "translator.option_subtext_title"),
            ("subtext_custom", "translator.option_subtext_user_title"),
            ("user_rules", "translator.user_rules_tone_lore"),
        ):
            label = QLabel()
            width = 36 if name == "r18_19_adult" else 16
            label.setFixedSize(width, 16)
            icon = IconProvider.get(f"notification_{name}", 16, width=width)
            label.setPixmap(icon.pixmap(width, 16))
            title = tr(title_key)
            label.setToolTip(title)
            label.setAccessibleName(title)
            row.addWidget(label)
            self._icons[name] = label
        self.set_options({})

    def set_options(self, options: dict, *, user_rules_active: bool = False):
        subtext = bool(options.get("subtext"))
        custom = bool(get_subtext_priority(options))
        active = {
            "vertical": bool(options.get("vertical_text")),
            "sfx": bool(options.get("sfx")),
            "r18_19_adult": bool(options.get("r19_mode")),
            "subtext": subtext and not custom,
            "subtext_custom": custom,
            "user_rules": user_rules_active,
        }
        for name, label in self._icons.items():
            label.setVisible(active[name])
        self.setVisible(any(active.values()))


# ==============================================================================
# PROJECT ASSET LIST WIDGET
# ==============================================================================
class FileListWidget(QListWidget):
    """
    Project assets explorer displaying image queues, processing status icons,
    and user check boxes for selective batch processing.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QListWidget {
                background-color: #121218;
                border: 1px solid #1e1e28;
                border-radius: 4px;
                color: #e0e0e0;
                font-size: 11px;
            }
            QListWidget::item {
                padding: 4px 6px;
                border-bottom: 1px solid #181822;
            }
            QListWidget::item:hover {
                background-color: #1a1a24;
            }
            QListWidget::item:selected {
                background-color: #20202e;
                color: #00d2ff;
                font-weight: bold;
            }
        """)
        self.setIconSize(QSize(16, 16))

    def add_file(self, full_path: str):
        """
        Appends an image file to the asset list with default unmodified state.

        Args:
            full_path (str): Absolute file system path to the image.
        """
        fname = os.path.basename(full_path)
        item = QListWidgetItem(IconProvider.get("unmodified"), fname)
        item.setData(Qt.UserRole, full_path)
        item.setToolTip(tr("widgets.fname_status_unmodified", fname=fname))
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Unchecked)
        self.addItem(item)

    def update_item_state(self, full_path: str, state_str: str, tooltip_msg: str = ""):
        """
        Updates the status icon and tooltip metadata for a target image item.

        Args:
            full_path (str): Target image path identifier.
            state_str (str): Canonical state string (e.g. 'ready', 'error', 'waiting').
            tooltip_msg (str, optional): Custom status text for hover tooltip.
        """
        clean_state = state_str.lower().strip()
        icon = IconProvider.get(clean_state)
        fname = os.path.basename(full_path)

        for i in range(self.count()):
            it = self.item(i)
            if it.data(Qt.UserRole) == full_path:
                it.setIcon(icon)
                status_desc = (
                    tooltip_msg
                    if tooltip_msg
                    else tr(f"widgets.state_{clean_state}")
                )
                it.setToolTip(tr("widgets.fname_status_status_desc", fname=fname, status_desc=status_desc))
                break
