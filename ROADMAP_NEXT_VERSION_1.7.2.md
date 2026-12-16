# Manga Translate Studio — Roadmap for 1.7.2

Pending implementation and validation for 1.7.2. See [the patch notes](Parche%201.7.2.MD) for completed changes.

## 1. Add text PDF export

PDF is still unavailable in the export dialog. Implement it through the existing format-neutral export document and shared export dialog, keeping Manga Cleaner `.TXT`, plain TXT, and DOCX behavior unchanged.

### Intended behavior

- Export the same text data available to the other document formats: Original, Translation, or Both; include subtext and SFX meanings only when selected and present.
- Support translation and extraction workflows. In extraction mode, export the source transcription as text and hide translation-only controls.
- Reuse the selected destination folder and project/chapter filename prediction, with the `.pdf` extension. Preserve the existing overwrite confirmation behavior.
- Generate a paginated, readable text document with page/image labels and clear section headings. Keep Unicode text selectable/searchable where the chosen PDF implementation permits it.
- Handle Spanish and other Latin scripts, CJK characters, Arabic/RTL, long lines, and page breaks. Select fonts/fallbacks and embedding based on tested behavior.
- Keep PDF rendering isolated in a renderer module and import an optional library only when PDF export is selected. Review Qt PDF support versus an additional dependency and packaging cost before choosing.

### Scope boundary

This is a text document export, consistent with TXT/DOCX. It does not redraw manga pages, typeset translated text into balloons, or produce an image-only PDF.

### Existing code to inspect

- `src/backend/exporting/document.py`: format-neutral page snapshot; do not mutate translation or extraction maps.
- `src/backend/exporting/plain_text.py` and `src/backend/exporting/word.py`: follow the renderer boundaries and content-selection behavior.
- `src/frontend/export_dialog.py` and `src/frontend/main_window.py`: enable PDF, update extension/preview, route the renderer, and report localized write failures.
- `build_exe.py`, `MangaTranslate.spec`, and `requirements.txt`: include only the chosen implementation's runtime resources and dependencies.
- `locales/*.json`: add and verify new PDF-specific UI strings in every supported language.

### Acceptance criteria

- [ ] PDF uses the same in-memory export snapshot as TXT/DOCX and does not modify translation, extraction, or Manga Cleaner script state.
- [ ] Content selections and optional-note toggles match the existing export dialog semantics.
- [ ] Filename preview and output use `.pdf`; folder choice and overwrite behavior match the other formats.
- [ ] PDFs open in common Windows viewers; text is selectable where supported and page breaks are correct.
- [ ] Unicode, CJK, and RTL scripts render without missing glyphs or broken layout in representative samples.
- [ ] Dependency/resource packaging works in a clean executable build, including when PDF is not selected.
- [ ] Cancel, invalid destination, permission failure, and renderer errors leave existing files and translation state intact.

## 2. Validate compact and high-DPI layouts

- Test API Settings and Export Text at 1366×768 and at a smaller effective resolution with Windows display scaling. Confirm that controls and long localized labels remain reachable, and adjust sizing or scrolling where needed.
- Review the active-rule indicators in compact and reading layouts. Check that the header remains readable with all applicable icons and the Gemini RPD counter visible.

## 3. Validate connection-profile switching

Profile management and shared provider catalogs are implemented. Complete focused validation before release:

- Switch rapidly among multiple accounts for the same provider and confirm each profile restores its own credentials, endpoint, reasoning preferences, and model choice.
- Verify Ollama local and cloud switching against live model catalogs. Check that each profile restores the correct model and that switching modes clears a selection from the previous mode.
- Validate new, renamed, deleted, empty, and migrated legacy profiles. Confirm no profile's credentials or saved usage identity are mixed with another's.
- Confirm loading a legacy `api_config.json` migrates its model lists once into shared catalogs without dropping credentials or saved selections.

## 4. Keep usage visible when configuration is hidden

- Move the token counter outside the collapsible translator configuration so the estimate and provider-reported usage remain visible when settings are hidden.
- Keep estimated input/image tokens distinct from provider-reported input/output/thinking usage.
- Avoid stale values when changing page, provider, model, or workflow mode.
- Preserve compact Gemini RPD information and ensure it does not collide with local-provider usage such as Ollama.

## 5. Complete provider and release validation

- Exercise OpenRouter unavailable-model, malformed/empty/truncated response, quota, rate-limit, HTTP, timeout, cancellation, and transport-error paths. Confirm failed requests preserve page data and never expose credentials.
- Test reasoning behavior and image input with additional representative OpenRouter models. Treat incomplete model/provider metadata as unknown; do not infer whether reasoning ran from missing metadata.
- Test Ollama models without thinking metadata and long-running reasoning requests.
- Confirm request logging remains opt-in, retains limits, and excludes image bytes and credentials for every provider.
- Rerun locale release validation and Python compilation on the release candidate. Complete provider/API checks, export checks, UI review, and a smoke test of a clean Windows executable build. Record the results.

## Release gates

- Keep provider credentials, prompt text, and image bytes out of normal logs. Request body capture remains controlled by the explicit opt-in setting.
- Preserve stable translation IDs, page translation/extraction maps, and existing export contracts unless a separate migration is designed and documented.
- Update public release notes to describe only functionality actually shipped and distinguish tested runtime behavior from static inspection.
