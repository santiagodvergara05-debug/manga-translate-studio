"""Read-only viewer for provider-returned reasoning summaries."""

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout

from src.utils.config import Config
from src.utils.i18n import tr


class ThinkingViewerDialog(QDialog):
    """Show only the summary text explicitly returned by an AI provider."""

    def __init__(self, page_name: str, summary: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("translator.thinking_viewer_title"))
        self.setMinimumSize(520, 360)
        self.resize(760, 520)
        self.setStyleSheet(f"background-color: {Config.COLOR_PANEL}; color: {Config.COLOR_TEXT};")
        layout = QVBoxLayout(self)
        page_label = QLabel(page_name)
        page_label.setStyleSheet("font-weight: bold; color: #00d2ff;")
        layout.addWidget(page_label)
        notice = QLabel(tr("translator.thinking_viewer_notice"))
        notice.setWordWrap(True)
        notice.setStyleSheet("color: #a0a0b0; font-size: 10px;")
        layout.addWidget(notice)
        content = QTextBrowser()
        content.setPlainText(summary)
        content.setOpenExternalLinks(False)
        content.setStyleSheet("background: #0b0b0e; border: 1px solid #34343d; padding: 8px;")
        layout.addWidget(content, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close_button = QPushButton(tr("help.close"))
        close_button.clicked.connect(self.accept)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)
