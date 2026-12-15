"""Manga Cleaner translation-script generation and synchronization."""

import os
import re
import unicodedata

from src.utils.logger import logger


def normalize_script_text(value: str) -> str:
    """Normalize visible filenames and script lines to Unicode NFC."""
    return unicodedata.normalize("NFC", value) if value else ""


class TranslationScriptEngine:
    """Generates and writes Manga Cleaner compatible ``.txt`` translation scripts."""

    @staticmethod
    def build_filename(series_title: str, chapter_num: str, extension: str = ".txt") -> str:
        """Build the shared project/chapter filename with the selected export extension."""
        raw_title = (series_title or "").strip() or "Untitled_Series"
        raw_chapter = (chapter_num or "").strip() or "1"
        title = re.sub(r'[\\/*?:"<>|]', "", raw_title).strip()
        chapter = re.sub(r'[\\/*?:"<>|]', "", raw_chapter).strip()
        suffix = extension if extension.startswith(".") else f".{extension}"
        return f"{title} - Chapter {chapter}{suffix}"

    @staticmethod
    def generate_template(project_paths: list, series_title: str = "", chapter_num: str = "") -> str:
        """Generate a structured skeleton script for the given image paths."""
        header = (
            "# =====================================================================\n"
            "# MANGA CLEANER - TRANSLATION SCRIPT TEMPLATE\n"
            "# =====================================================================\n"
            "# Instructions:\n"
            "# 1. DO NOT MODIFY OR DELETE the <translation> ... </translation> tags.\n"
            "#    Only text strictly inside those tags will be read.\n"
            "# 2. Each '-' represents a dialogue bubble / text box on that image.\n"
            "# 3. Empty '-' lines are automatically ignored (leave as-is if page has no text).\n"
            "# 4. Add as many '-' lines under an image as needed. Use '//' for manual line breaks.\n"
            "# 5. If 'Match pages by [filename]' is unchecked in the UI, the [brackets] are\n"
            "#    ignored and dialogues are loaded strictly by image order (Image 1, Image 2...).\n"
            "# 6. You may add as many optional notes or comments as desired outside the\n"
            "#    <translation> ... </translation> tags; Manga Cleaner will ignore them.\n"
            "# =====================================================================\n\n"
            f"### SERIES TITLE: {series_title}\n"
            f"### CHAPTER: {chapter_num}\n\n"
            "<translation>\n\n"
        )
        body_blocks = [
            f"Image {idx} [{normalize_script_text(os.path.basename(path))}]\n-\n-\n"
            for idx, path in enumerate(project_paths, start=1)
        ]
        return header + "\n".join(body_blocks) + "\n</translation>\n"

    @staticmethod
    def sync_full_script_file(script_path: str, project_paths: list, page_dialogues_map: dict):
        """Update script contents while preserving external header and footer metadata."""
        old_text = ""
        if os.path.exists(script_path):
            try:
                with open(script_path, "r", encoding="utf-8") as file:
                    old_text = file.read()
            except Exception as error:
                logger.error(f"[SCRIPT_ENGINE] Error reading existing script: {error}")

        content = TranslationScriptEngine.render_full_script(
            old_text, project_paths, page_dialogues_map
        )
        os.makedirs(os.path.dirname(script_path) or ".", exist_ok=True)
        with open(script_path, "w", encoding="utf-8") as file:
            file.write(content)

    @staticmethod
    def render_full_script(template_text: str, project_paths: list, page_dialogues_map: dict) -> str:
        """Render the complete Cleaner script in memory using the normal disk-export rules."""
        match = re.search(
            r"([\s\S]*?<translation>\s*\n)([\s\S]*?)(\n\s*</translation>[\s\S]*)",
            template_text or "",
            re.IGNORECASE,
        )
        if match:
            existing_header, existing_footer = match.group(1), match.group(3)
        else:
            existing_header = (
                "# =====================================================================\n"
                "# MANGA CLEANER - TRANSLATION SCRIPT TEMPLATE\n"
                "# =====================================================================\n"
                "### SERIES TITLE: \n### CHAPTER: \n\n<translation>\n\n"
            )
            existing_footer = "\n\n</translation>\n"

        body_blocks = []
        for idx, path in enumerate(project_paths, start=1):
            filename = normalize_script_text(os.path.basename(path))
            lines = page_dialogues_map.get(path, [])
            block = [f"Image {idx} [{filename}]"]
            if not lines:
                block.extend(("-", "-"))
            else:
                block.extend(
                    f"-{line.replace(chr(10), ' // ').strip()}" for line in lines if line and line.strip()
                )
            body_blocks.append("\n".join(block))

        return existing_header + "\n\n".join(body_blocks) + existing_footer
