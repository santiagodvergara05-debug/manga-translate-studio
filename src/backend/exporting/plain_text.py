"""Plain text export renderer."""


def render_plain_text(document, content_mode="both", include_subtext=False, include_sfx_meaning=False):
    """Render page text with explicit source/translation labels and filenames."""
    blocks = []
    for page in document.get("pages", []):
        block = [f"Image {page['index']} [{page['filename']}]"]
        if content_mode in ("original", "both") and page["originals"]:
            block.append("Original:")
            block.extend(f"- {line}" for line in page["originals"])
        if content_mode in ("translation", "both") and page["translations"]:
            block.append("Translation:")
            block.extend(f"- {line}" for line in page["translations"])
        if include_subtext or include_sfx_meaning:
            for note in page["notes"]:
                if include_subtext and note["subtext"]:
                    block.append(f"# Subtext: {note['subtext']}")
                if include_sfx_meaning and note["sfx_meaning"]:
                    block.append(f"# SFX meaning: {note['sfx_meaning']}")
        blocks.append("\n".join(block))
    return "\n\n".join(blocks) + ("\n" if blocks else "")
