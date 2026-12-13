# Manga Translate Studio — Roadmap for 1.7.2

This roadmap contains work carried forward from 1.7.1 that has not yet been implemented or fully validated. OpenRouter integration, Ollama thinking controls, shared model catalogs, pricing removal, and the completed UI/help changes are recorded in `NOTAS_DEL_PARCHE_1.7.1.md` and are intentionally omitted here.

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

## 2. Finish dialog sizing and responsive layout

The API settings window was made more compact in 1.7.1. The remaining work is to define and verify resize/maximize behavior for the API and export dialogs.

- Choose useful minimum and maximum dimensions for common laptop and high-DPI layouts.
- Disable the operating-system maximize button if bounded resizing is the chosen behavior; keep required controls reachable through scrolling where needed.
- Review **Configuración de API y modelo** and **Exportar texto** at 1366×768 and a smaller/high-DPI layout. Confirm long translations and localized labels remain accessible.
- Preserve export destination, project/chapter prediction, format-dependent extension, overwrite confirmation, and all current formats.

## 3. Validate connection-profile switching

Profile management and shared provider catalogs are implemented. Complete focused validation before release:

- Switch rapidly among multiple accounts for the same provider and confirm each profile restores its own credentials, endpoint, reasoning preferences, and model choice.
- Verify Ollama local/cloud model choices remain separate for each profile and that changing connection mode never selects a model from the other mode.
- Validate new, renamed, deleted, empty, and migrated legacy profiles. Confirm no profile's credentials or saved usage identity are mixed with another's.
- Confirm loading a legacy `api_config.json` migrates its model lists once into shared catalogs without dropping credentials or saved selections.

## 4. Keep usage visible when configuration is hidden

- Evaluate moving token information to a persistent status area above or outside the collapsible translator configuration, because **Ocultar configuración** currently hides the token estimate and usage summary with the controls.
- Keep estimated input/image tokens distinct from provider-reported input/output/thinking usage.
- Avoid stale values when changing page, provider, model, or workflow mode.
- Preserve compact Gemini RPD information and ensure it does not collide with local-provider usage such as Ollama.

## 5. Add active-option indicators

- Add small, always-visible indicators for effective prompt options, such as `💡` for prioritized subtext, `🔊 EN` for English SFX equivalents, and `🔞` for R19 mode.
- Show an indicator only when its option and required parent options are active. Add localized tooltips or accessible names; do not rely on emoji alone.
- Treat indicators as reminders of configuration, not proof that a model returned related content. Do not change the prompt or response schema for these indicators.
- Consider an indicator for vertical source text if it fits the same status area.
- Review compact and reading layouts to ensure indicators remain visible without taking space from translations.

## 6. Complete provider and release validation

1.7.1 received manual image-translation tests with OpenRouter/NVIDIA Nemotron and Ollama local Gemma 4B. The following cases remain unverified:

- Exercise OpenRouter unavailable-model, malformed/empty/truncated response, quota, rate-limit, HTTP, timeout, cancellation, and transport-error paths. Confirm failed requests preserve page data and never expose credentials.
- Test reasoning behavior and image input with additional representative OpenRouter models. Treat incomplete model/provider metadata as unknown; do not infer whether reasoning ran from missing metadata.
- Verify Ollama local/cloud switching against live model catalogs after the `model_catalogs` migration. Record behavior for models without thinking metadata and for long-running reasoning requests.
- Confirm request logging remains opt-in, retains limits, and excludes image bytes and credentials for every provider.
- Run locale release validation, Python compilation, provider/API checks, export checks, UI review, and a clean Windows executable smoke test. Record only checks that passed.

## Release gates

- Keep provider credentials, prompt text, and image bytes out of normal logs. Request body capture remains controlled by the explicit opt-in setting.
- Preserve stable translation IDs, page translation/extraction maps, and existing export contracts unless a separate migration is designed and documented.
- Update public release notes to describe only functionality actually shipped and distinguish tested runtime behavior from static inspection.
