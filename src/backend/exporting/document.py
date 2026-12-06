"""Build a read-only, format-neutral snapshot of the in-memory page text."""

import os


def _text(value):
    return str(value or "").strip()


def build_export_document(
    project_paths, page_bubbles_data, page_dialogues_map, page_extraction_data,
    extraction_only=False,
):
    """Collect original and translated strings without mutating application state."""
    pages = []
    for index, path in enumerate(project_paths, start=1):
        entities = [] if extraction_only else (page_bubbles_data.get(path, []) or [])
        extracted = page_extraction_data.get(path, []) or []
        originals = []
        notes = []
        source_entities = extracted if extraction_only or path in page_extraction_data else entities
        for entity in source_entities:
            original = _text(entity.get("original"))
            if original:
                originals.append(original)
            subtext = _text(entity.get("subtext"))
            sfx_meaning = _text(entity.get("sfx_meaning"))
            if original and (subtext or sfx_meaning):
                notes.append({"original": original, "subtext": subtext, "sfx_meaning": sfx_meaning})

        saved_lines = None if extraction_only else page_dialogues_map.get(path)
        if saved_lines is not None:
            translations = [_text(line) for line in saved_lines if _text(line)]
        else:
            translations = [
                _text(entity.get("final") or entity.get("direct"))
                for entity in entities
                if _text(entity.get("final") or entity.get("direct"))
            ]
        if originals or translations:
            pages.append({
                "index": index,
                "filename": os.path.basename(path),
                "originals": originals,
                "translations": translations,
                "notes": notes,
            })
    return {"pages": pages}
