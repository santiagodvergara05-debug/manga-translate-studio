"""Word DOCX export renderer, imported only when the user selects Word."""


def write_docx(path, document, content_mode="both", include_subtext=False, include_sfx_meaning=False):
    """Write a text-only DOCX document using python-docx."""
    from docx import Document

    doc = Document()
    doc.add_heading("Manga Translate Studio", 0)
    for page in document.get("pages", []):
        doc.add_heading(f"Image {page['index']} [{page['filename']}]", level=2)
        if content_mode in ("original", "both") and page["originals"]:
            doc.add_heading("Original", level=3)
            for line in page["originals"]:
                doc.add_paragraph(line, style="List Bullet")
        if content_mode in ("translation", "both") and page["translations"]:
            doc.add_heading("Translation", level=3)
            for line in page["translations"]:
                doc.add_paragraph(line, style="List Bullet")
        if include_subtext or include_sfx_meaning:
            for note in page["notes"]:
                if include_subtext and note["subtext"]:
                    doc.add_paragraph(f"Subtext: {note['subtext']}", style="Caption")
                if include_sfx_meaning and note["sfx_meaning"]:
                    doc.add_paragraph(f"SFX meaning: {note['sfx_meaning']}", style="Caption")
    doc.save(path)
