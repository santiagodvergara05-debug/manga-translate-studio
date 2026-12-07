# Manga Translate Studio — Roadmap for 1.7.1

This roadmap tracks planned research and features for the next minor release. It is not authorization to implement an item before its API behavior, compatibility, and acceptance criteria have been reviewed.

## Scope

The 1.7.0 work includes the extraction workflow, translation/export improvements, configurable request history, and the Beta 5 memory optimizations. The main 1.7.1 focus is UI polish and provider support; PDF is a separate export addition. This roadmap carries forward the planned Ollama thinking research from `TECHNICAL_AUDIT_1.7.1.md` and adds OpenRouter support.

## 1. Research optional thinking controls for Ollama

Keep the research recorded in `TECHNICAL_AUDIT_1.7.1.md`:

- Study the Ollama API and model metadata to determine how supported open-source models expose optional thinking/reasoning controls.
- Identify request parameters that enable or disable thinking and how to detect capability per model. Do not assume all models support the same option.
- Review returned thinking content and usage metadata. Distinguish provider-returned summaries from private internal reasoning; do not log or display hidden reasoning by default.
- Recommend a UI control, persistence behavior, default, and safe fallback for models that do not support the selected option.
- Keep this as research until representative models and Ollama versions confirm the behavior. Do not send unsupported fields speculatively.

## 2. Implement and validate the OpenRouter vision API provider

`src/backend/providers/openrouter_provider.py` is currently a registered scaffold. Implement it only after reviewing the shared provider contract and the requirements below.

### API and model discovery

- Use OpenRouter's OpenAI-compatible API base URL and chat-completions endpoint, with bearer-key authentication. Keep credentials in the existing API settings store and use the common provider request, error, usage, pacing, and audit paths.
- Use the authenticated model-list endpoint for connection validation and model discovery. Model listing should not make an inference request or consume the free inference quota.
- Manga Translate Studio sends page images, so present or accept only models whose metadata supports **image input**. Do not treat every OpenRouter model as a vision model. Preserve a manual model-entry fallback if metadata is incomplete or a future endpoint cannot be filtered reliably.
- Support model slugs that identify free variants (commonly ending in `:free`) and paid models through the same provider integration. Never silently switch a selected model to another model or a paid endpoint.
- Treat pricing and capabilities as dynamic catalog data. Refresh them from OpenRouter instead of hard-coding a model list or assuming a model remains free or available.

### Free-model testing allowance

OpenRouter's published documentation currently says free model variants are limited to **20 requests per minute and 50 requests per day** for accounts without the stated credit purchase. It also says failed requests count toward the daily limit. This is a dated planning reference, not a guarantee: confirm the current limit, account conditions, and model-specific restrictions during implementation. Free-model availability and upstream capacity can change, and a listed free model may be temporarily rate-limited.

The free variants should provide a useful way to verify authentication, vision-model discovery, and a small number of real image-translation calls. Keep this quota separate from the app's own Gemini RPD display and do not imply that OpenRouter offers 50 successful translations per day.

### Existing code to inspect

- `src/backend/providers/openrouter_provider.py`: replace the fail-closed scaffold only after confirming request and response behavior.
- `src/backend/providers/base_provider.py`: reuse the common provider contract, image encoding, JSON normalization, and safe error handling.
- `src/backend/providers/gemini_provider.py` and `src/backend/providers/ollama_provider.py`: compare retry, usage, audit, and image-request behavior without copying provider-specific assumptions.
- `src/backend/ai_client.py`: register supported models and route the provider through the existing pacing and request-audit flow.
- `src/frontend/api_settings.py`: add provider setup, model discovery, vision-capability handling, and useful connection/model errors.
- `src/backend/usage_manager.py` and `src/frontend/usage_pricing.py`: map provider-reported token usage and pricing safely; unknown or missing pricing must remain clearly estimated/unpriced.
- `locales/*.json`, `CONTRIBUTING.md`, and help text: localize provider UI and update provider availability documentation only after the integration is verified.

### Acceptance criteria

- [ ] An API key can validate and load models without sending an image inference request.
- [ ] Only models reported as accepting image input are offered for normal selection; missing/inconsistent metadata is handled safely.
- [ ] A selected free model keeps its exact slug and is never silently replaced by a paid model.
- [ ] Image requests use the documented OpenRouter multimodal message format and preserve the existing source image/prompt behavior.
- [ ] Valid, empty, malformed, truncated, unavailable-model, quota, HTTP, timeout, and transport-error responses are handled without losing page data or exposing credentials.
- [ ] Token usage and cost are recorded when supplied; missing usage/pricing is not fabricated.
- [ ] API request logging respects existing opt-in controls and retention limits.
- [ ] Provider pacing, retries, cancellation/close handling, locales, and packaged executable are validated in Windows.

## 3. Add text PDF export

PDF is currently shown as unavailable in the export dialog. Implement it through the existing format-neutral export document and the shared export dialog, keeping Manga Cleaner `.TXT`, plain TXT, and DOCX behavior unchanged.

### Intended behavior

- Export the same text data available to the other document formats: Original, Translation, or Both; include subtext and SFX meanings only when selected and present.
- Support both translation and extraction workflows. In extraction mode, export the source transcription as text and keep translation-only controls hidden.
- Reuse the selected destination folder and project/chapter filename prediction, with the `.pdf` extension. Preserve the existing overwrite confirmation behavior.
- Generate a paginated, readable text document with page/image labels and clear section headings. Keep Unicode text selectable/searchable where the chosen PDF implementation permits it.
- Handle Spanish and other Latin scripts, CJK characters, Arabic/RTL, long lines, and page breaks. Select fonts/fallbacks and font embedding based on tested behavior, not assumptions.
- Keep PDF rendering isolated in a renderer module and import any optional library only when PDF export is selected. Review PySide/Qt PDF support versus an additional dependency and its packaging cost before choosing.

### Scope boundary

This is a **text document export**, consistent with the existing TXT/DOCX formats. It does not redraw manga pages, typeset translated text into balloons, or produce a scanned/image-only PDF. Those would be a separate image-localization feature.

### Existing code to inspect

- `src/backend/exporting/document.py`: format-neutral page snapshot; do not mutate translation/extraction maps.
- `src/backend/exporting/plain_text.py` and `src/backend/exporting/word.py`: follow the existing renderer boundaries and content-selection behavior.
- `src/frontend/export_dialog.py` and `src/frontend/main_window.py`: enable PDF, update extension/preview, route the selected renderer, and report write failures using localized text.
- `build_exe.py`, `MangaTranslate.spec`, and `requirements.txt`: include only the selected PDF implementation's required runtime resources/dependencies.
- `locales/*.json`: add and verify any new PDF-specific visible strings in all supported UI languages.

### Acceptance criteria

- [ ] PDF uses the same in-memory export snapshot as TXT/DOCX and does not modify page translations, extraction data, or Manga Cleaner script state.
- [ ] All content selections and optional-note toggles match the existing export dialog semantics.
- [ ] Filename preview and output use `.pdf`; folder choice and overwrite behavior match the other formats.
- [ ] PDFs open in common Windows viewers; text is selectable where supported and page breaks are correct.
- [ ] Unicode, CJK, and RTL scripts are rendered without missing glyphs or broken layout in representative samples.
- [ ] Dependency/resource packaging works in a clean executable build, including when PDF is not selected.
- [ ] Cancel, invalid destination, permission failure, and renderer errors leave existing files and translation state intact.

## 4. Polish settings, pricing, and always-visible status UI

This is the primary UI work for 1.7.1. Keep it visual and workflow-focused: do not change prompts, translation schemas, pricing calculations, or provider behavior as a side effect.

### Usage and pricing window

- Review the **Uso / Precios** layout for readable model names, connection labels, token counts, and estimated costs at typical laptop resolutions.
- Improve sizing, column widths, scrolling, and resize behavior so the history and pricing tables remain usable without opening an oversized window.
- Preserve current data, filters, cost estimates, and history retention. UI changes must not change what is recorded or how estimated cost is calculated.

### Export and API settings windows

- Refine initial dimensions and layout for **Exportar texto** and **Configuración de API y modelo**. Keep all controls reachable at common laptop resolutions, including through scrolling where needed.
- Disable the operating-system maximize button for these dialogs, while keeping a sensible resize range if resizing is supported. Choose minimum and maximum dimensions so the dialog cannot become unusably small or cover the whole work area.
- For export, preserve the destination, project/chapter prediction, format-dependent extension, and overwrite behavior. Recheck that the adjusted size still fits the widest supported translations.
- For API settings, keep the provider, model, Thinking, RPD, profile, and request-history controls visible and understandable without excess empty space.

### Connection profiles and multi-account use

- Review profile loading, selection, addition, deletion, and provider switching for a user who keeps more than one account/profile for an API.
- Make it clear which saved profile is active and which provider/model/credential set it supplies. Switching profiles must load that profile's existing values without overwriting another profile's credentials, model, endpoint, or usage identity.
- Keep saved profile IDs and existing configuration data compatible. Do not collapse profiles into a single global key or silently migrate/delete accounts as a UI cleanup.
- Validate empty, renamed, deleted, and legacy profiles, plus fast switching among multiple accounts for the same provider.

### Token and request status visibility

- Evaluate moving token information to a persistent status area above or outside the collapsible translator configuration, because **Ocultar configuración** currently hides the token estimate/status with the controls.
- Keep estimated input/image tokens distinct from provider-reported input/output/thinking usage and cost. Avoid stale values when changing page, provider, model, or mode.
- Preserve the compact RPD information and ensure it does not collide with the token summary for local providers such as Ollama.

### Active-option indicators

- Add small, always-visible indicators for selected prompt options when they are effective, such as `💡` for prioritized subtext, `🔊 EN` for English SFX equivalents, and `🔞` for R19 mode.
- Show an indicator only when its option and required parent options are active. Add localized tooltips or accessible names that explain each symbol; do not rely on emoji alone.
- Treat the symbols as a reminder of configuration, not proof that the model returned the related content. Do not alter the prompt or response schema to add these indicators.
- Consider a matching compact indicator for vertical source text if it fits the same status design.

### Rewrite in-app Help in clear, user-friendly language

- Review every Help topic and its translations in all supported interface languages. Replace developer-facing jargon and unnecessarily technical wording with concise explanations that an everyday user can follow; keep Help instructional rather than promotional.
- Preserve accurate behavior, safety notes, provider limitations, UI names, keyboard shortcuts, and steps users need to complete a task. Simplify the wording without changing what a feature does or promising unsupported behavior.
- Update the English source first, then translate the revised Help text into the other nine catalogs. Preserve stable locale keys, placeholders, HTML structure, links, and formatting.
- Check each language in the Help window for natural phrasing and layout, including Arabic right-to-left display and longer translations. Keep the human-audit status as “requires review” until a fluent speaker has reviewed the language in context.

### UI validation checklist

- [ ] Review pricing, export, and API settings at 1366×768 and a smaller/high-DPI layout; no required control is clipped or inaccessible.
- [ ] Export and API dialogs cannot be maximized, start at useful dimensions, and remain resizable only within the chosen bounds.
- [ ] Profile switching among multiple accounts for the same provider restores the correct profile-specific data and does not mix credentials or model settings.
- [ ] Token estimates and actual usage remain visible when configuration is hidden and update correctly as page/provider/mode changes.
- [ ] Active-option indicators appear only for effective settings, have localized explanations, and remain visible in the intended compact/reading layouts.
- [ ] The pricing table displays the same data and estimated costs as before; no translation, extraction, or prompt behavior changes.
- [ ] All new labels/tooltips are localized in the supported UI languages and fit the dialogs.
- [ ] Help content in all ten interface languages uses clear, user-centered wording and accurately describes the current UI and behavior.

## Cross-feature release gate

- Keep provider credentials, prompt contents, and image bytes out of normal logs. OpenRouter request capture remains governed by the existing explicit opt-in settings.
- Preserve all stable translation IDs, page translation/extraction maps, and existing export contracts unless a separate migration is designed and documented.
- Update `TECHNICAL_AUDIT_1.7.1.md` and the public release notes for the implementation actually shipped; distinguish static inspection from runtime results.
- Run locale checks, Python compilation, provider/API checks, export checks, GUI review, and a clean Windows executable smoke check before release. Record only checks that actually passed.

## OpenRouter reference checked 2026-12-07

- [OpenRouter free models and rate limits](https://openrouter.ai/collections/free-models/)
- [OpenRouter model-list API](https://openrouter.ai/docs/api/api-reference/models/get-models)
- [OpenRouter chat-completion API](https://openrouter.ai/docs/api/api-reference/chat/send-chat-completion-request)
- [OpenRouter vision model guidance](https://openrouter.ai/blog/tutorials/send-image-to-llm/)

Recheck these references and account-specific terms during implementation because free-model quotas, model catalogs, and capabilities can change.
