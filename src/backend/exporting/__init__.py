"""Text export formats for Manga Translate Studio."""

import os
import tempfile
from contextlib import contextmanager

from src.backend.exporting.document import build_export_document

__all__ = ["build_export_document", "atomic_export_path"]


@contextmanager
def atomic_export_path(path):
    """Replace the destination only after its renderer completes successfully."""
    folder = os.path.dirname(path) or "."
    fd, temporary_path = tempfile.mkstemp(prefix="mts_export_", suffix=".tmp", dir=folder)
    os.close(fd)
    try:
        yield temporary_path
        os.replace(temporary_path, path)
    finally:
        try:
            os.remove(temporary_path)
        except FileNotFoundError:
            pass
