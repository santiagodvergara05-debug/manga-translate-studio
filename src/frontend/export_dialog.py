"""Format and content options for the text export workflow."""

import os

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QRadioButton, QVBoxLayout, QWidget,
    QMessageBox, QFileDialog,
)

from src.backend.translation_script import TranslationScriptEngine
from src.utils.config import Config


class ExportDialog(QDialog):
    """Choose export settings using the active project name and chapter metadata."""

    def __init__(
        self, has_translations=True, project_defaults=("", "1"),
        export_directory="", extraction_mode=False, parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Exportar texto")
        self.setMinimumWidth(640)
        self.setStyleSheet(f"background-color: {Config.COLOR_PANEL}; color: {Config.COLOR_TEXT};")
        self.export_format = "plain_text"
        self.has_translations = has_translations
        self.extraction_mode = extraction_mode
        self.export_directory = export_directory

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Formato de exportación"))
        row = QHBoxLayout()
        self.format_buttons = {}
        formats = (
            ("manga_cleaner", "TXT (Manga Cleaner)"),
            ("plain_text", "TXT normal"),
            ("docx", "Word (.docx)"),
            ("pdf", "PDF (próximamente)"),
        )
        for key, label in formats:
            button = QPushButton(label)
            button.setCheckable(True)
            button.setStyleSheet(
                "QPushButton { padding: 8px; background: #1e1e28; border: 1px solid #383846; }"
                "QPushButton:checked { border: 1px solid #00d2ff; color: #00d2ff; font-weight: bold; }"
                "QPushButton:disabled { color: #666; }"
            )
            row.addWidget(button, 1)
            self.format_buttons[key] = button
            button.clicked.connect(lambda _checked=False, fmt=key: self._select_format(fmt))
        self.format_buttons["manga_cleaner"].setEnabled(has_translations)
        self.format_buttons["manga_cleaner"].setToolTip(
            "Requiere traducciones para exportar al formato de Manga Cleaner."
            if not has_translations else ""
        )
        self.format_buttons["pdf"].setEnabled(False)
        if self.extraction_mode:
            self.format_buttons["manga_cleaner"].setEnabled(False)
            self.format_buttons["manga_cleaner"].setToolTip("Manga Cleaner requiere texto traducido.")
        layout.addLayout(row)

        content_group = QGroupBox("Contenido")
        content_layout = QHBoxLayout(content_group)
        self.original_radio = QRadioButton("Original")
        self.translation_radio = QRadioButton("Traducción")
        self.both_radio = QRadioButton("Ambos")
        self.both_radio.setChecked(True)
        self.extracted_text_label = QLabel("Texto extraído")
        self.extracted_text_label.hide()
        self.translation_radio.setEnabled(has_translations)
        self.both_radio.setEnabled(has_translations)
        for radio in (self.original_radio, self.translation_radio, self.both_radio):
            content_layout.addWidget(radio)
        content_layout.addWidget(self.extracted_text_label)
        layout.addWidget(content_group)

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel("Carpeta de destino:"))
        self.folder_edit = QLineEdit(self.export_directory)
        self.folder_edit.setReadOnly(True)
        folder_row.addWidget(self.folder_edit, 1)
        self.browse_folder_button = QPushButton("…")
        self.browse_folder_button.setFixedWidth(34)
        self.browse_folder_button.setToolTip("Elegir carpeta de destino")
        self.browse_folder_button.clicked.connect(self._choose_export_directory)
        folder_row.addWidget(self.browse_folder_button)
        layout.addLayout(folder_row)

        self.subtext_check = QCheckBox("Incluir subtexto")
        self.sfx_meaning_check = QCheckBox("Incluir significado de efectos de sonido")
        self.subtext_check.setEnabled(True)
        self.sfx_meaning_check.setEnabled(True)
        layout.addWidget(self.subtext_check)
        layout.addWidget(self.sfx_meaning_check)
        if self.extraction_mode:
            for widget in (
                self.original_radio, self.translation_radio, self.both_radio,
                self.subtext_check, self.sfx_meaning_check,
            ):
                widget.hide()
            self.extracted_text_label.show()

        self.project_metadata = QWidget()
        metadata_layout = QVBoxLayout(self.project_metadata)
        metadata_layout.setContentsMargins(0, 6, 0, 0)
        metadata_layout.addWidget(QLabel("Datos del proyecto"))
        row_title = QHBoxLayout()
        row_title.addWidget(QLabel("Serie / carpeta del proyecto:"))
        self.series_title_edit = QLineEdit(project_defaults[0])
        row_title.addWidget(self.series_title_edit, 1)
        metadata_layout.addLayout(row_title)
        row_chapter = QHBoxLayout()
        row_chapter.addWidget(QLabel("Capítulo:"))
        self.chapter_edit = QLineEdit(project_defaults[1])
        row_chapter.addWidget(self.chapter_edit, 1)
        metadata_layout.addLayout(row_chapter)
        self.series_title_edit.textChanged.connect(self._update_filename_preview)
        self.chapter_edit.textChanged.connect(self._update_filename_preview)
        layout.addWidget(self.project_metadata)
        self.filename_preview = QLabel()
        self.filename_preview.setStyleSheet(f"color: {Config.COLOR_TEXT_DIM}; font-style: italic;")
        layout.addWidget(self.filename_preview)

        layout.addWidget(QLabel("El PDF quedará disponible en una fase posterior."))
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept_export)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._select_format("plain_text")
        self._update_filename_preview()

    def _update_filename_preview(self, *_):
        extension = ".docx" if self.export_format == "docx" else ".txt"
        filename = TranslationScriptEngine.build_filename(
            self.series_title_edit.text(), self.chapter_edit.text(), extension
        )
        self.filename_preview.setText(f"Nombre de archivo: {filename}")

    def _choose_export_directory(self):
        directory = QFileDialog.getExistingDirectory(
            self, "Elegir carpeta de destino", self.export_directory
        )
        if directory:
            self.export_directory = directory
            self.folder_edit.setText(directory)

    def _accept_export(self):
        if not self.series_title_edit.text().strip():
            QMessageBox.warning(self, "Datos incompletos", "Escribe el título de la serie.")
            self.series_title_edit.setFocus()
            return
        self.accept()

    def _select_format(self, export_format):
        self.export_format = export_format
        for key, button in self.format_buttons.items():
            button.setChecked(key == export_format)
        manga_cleaner_only = export_format == "manga_cleaner"
        if self.extraction_mode:
            self._update_filename_preview()
            return
        if manga_cleaner_only:
            self.translation_radio.setChecked(True)
            self.subtext_check.setChecked(False)
            self.sfx_meaning_check.setChecked(False)
        self.original_radio.setEnabled(not manga_cleaner_only)
        self.translation_radio.setEnabled(manga_cleaner_only or self.has_translations)
        self.both_radio.setEnabled(not manga_cleaner_only and self.has_translations)
        notes_enabled = not manga_cleaner_only
        self.subtext_check.setEnabled(notes_enabled)
        self.sfx_meaning_check.setEnabled(notes_enabled)
        self._update_filename_preview()

    def get_options(self):
        if self.extraction_mode:
            content_mode = "original"
        elif self.original_radio.isChecked():
            content_mode = "original"
        elif self.translation_radio.isChecked():
            content_mode = "translation"
        else:
            content_mode = "both"
        return {
            "format": self.export_format,
            "content_mode": content_mode,
            "include_subtext": self.subtext_check.isChecked(),
            "include_sfx_meaning": self.sfx_meaning_check.isChecked(),
            "series_title": self.series_title_edit.text().strip(),
            "chapter": self.chapter_edit.text().strip() or "1",
            "output_path": os.path.join(
                self.export_directory,
                TranslationScriptEngine.build_filename(
                    self.series_title_edit.text(),
                    self.chapter_edit.text(),
                    ".docx" if self.export_format == "docx" else ".txt",
                ),
            ),
            "export_directory": self.export_directory,
        }
