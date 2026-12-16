# Contributing to Manga Translate Studio

Thank you for contributing. This file contains contribution instructions, project rules, and verification checklists. Provider-specific implementation examples and code-path notes belong in [Notes Provider codes.md](Notes%20Provider%20codes.md). For application interface translations, follow [TRANSLATION.md](TRANSLATION.md), the source of truth for catalog workflow, credits, human audits, and localization policy.

## Development setup

The application is developed and packaged for 64-bit Windows with Python 3.13. Git is required.

```powershell
git clone https://github.com/santiagodvergara05-debug/manga-translate-studio.git
Set-Location manga-translate-studio
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Run the locale release checker, syntax checks, and relevant manual UI/provider checks for the areas you change. Do not report checks as passed unless they were actually run.

## Build a Windows distribution

Install PyInstaller in the active virtual environment and run the maintained build script:

```powershell
python -m pip install PyInstaller
python build_exe.py
```

Distribute the complete `dist/MangaTranslate/` directory, not only `MangaTranslate.exe`; `MangaTranslate_Data/` contains required dependencies and resources. Keep persistent user data outside the bundled runtime directory. Do not commit build outputs or runtime data.

GitHub Actions can also build the Windows distribution. Run **Build Windows Release** manually to download a test ZIP from the workflow artifacts. Pushing a version tag such as `v1.7.2` builds the same ZIP and attaches it to a GitHub release.

## Code of conduct

Be respectful and constructive. Discuss code and technical choices without attacking people. Harassment, personal attacks, and sharing private information without permission are not acceptable. Maintainers may take action when behavior harms the community.

## Project-wide rules

- **Licensing:** The project is distributed under Apache License 2.0. Submit only material you have the right to contribute under the repository's license. Do not submit proprietary code or incompatible material.
- **Architecture:** Keep UI, provider requests, prompt construction, persistence, and usage handling in their established layers. Use existing manager/provider interfaces instead of adding parallel request paths.
- **Provider results:** Normalize outcomes through `TranslationResult` and `ProviderStatus`. Keep temporary overload/rate limits distinct from daily quota exhaustion and permanent errors.
- **Source language:** Write comments, docstrings, identifiers, logs, and developer-facing errors in technical English. All user-visible UI text must use the localization system.
- **Privacy:** Never commit API keys, tokens, personal account identifiers, user rules, logs, or local usage history. Runtime state belongs in the git-ignored `cache/` and `logs/` directories.
- **AI assistance:** AI tools and coding agents are allowed. Contributors must understand and review every submitted change, check its license and behavior, and remain responsible for it. Never give an agent credentials or private user data.

## Add a manga translation language

This section is for languages recognized from manga pages or used as translation output. It does not add an application UI language; follow [TRANSLATION.md](TRANSLATION.md) for UI catalogs.

Language lists and target-language SFX rules are in `src/backend/languages.py`.

1. Add a stable code, English name, and native name to `SUPPORTED_SOURCE_LANGUAGES`, `SUPPORTED_TARGET_LANGUAGES`, or both. Follow the existing code convention; translation language codes differ from UI catalog filenames (for example, `pt-br` versus `pt-BR.json`).
2. Update `ASIAN_LANG_CODES` only when source-script handling requires CJK/vertical-layout behavior. Do not add a language solely because it is geographically in Asia.
3. Add target-specific comic SFX examples to `get_sfx_rule_for_target()` only when they materially improve the prompt.
4. Review source/target continuity, punctuation, and prompt behavior with representative examples. Report what you checked in the PR.

## API request history and privacy rules

The optional inference request history is implemented in `src/backend/request_logger.py`. It is disabled by default and writes readable daily JSON event arrays under `logs/`. Request and response text may include page text and user rules.

- Route supported inference POST attempts through `post_json_with_audit()` and pass `request_audit` through the provider interface. Record actual attempts, including retries; do not log model discovery or connection checks as inference requests.
- Keep recorded metadata allowlisted. Never record API keys, authorization headers, endpoint URLs, or image bytes/base64.
- Include prompt and response bodies only when the user enables the single full-history option. A logging failure must not interrupt or change a translation request.
- Keep runtime logs out of commits. If changing fields, settings, storage, or retention, update the privacy notice, localization catalogs, patch notes, and technical documentation.

## Usage history rules

Provider usage metrics are stored separately from optional request/response logging. `src/backend/usage_manager.py` writes `cache/usage_history.json`; `src/frontend/usage_history.py` displays it.

- Retain no more than the newest 5,000 records. Store timestamp, provider, saved profile ID, model, request-attempt count, and reported input/output tokens. Include thinking/cache token fields only when reported by the provider.
- Do not calculate, store, or display monetary costs. Do not add price tables, pricing metadata, price import/export, or estimated-cost fields.
- Store Gemini RPD under `gemini_rpd` in `cache/api_config.json`, keyed by profile ID and model. Use the credential manager to update the meter so configuration writes preserve current usage. Reset daily usage at Pacific midnight and retain the configured limit.
- Preserve existing usage rows up to the cap while removing legacy cost fields. Keep clearing the usage history separate from clearing Gemini RPD counters.

## Add an AI provider

Gemini, Ollama, and OpenRouter have implementations. OpenAI, xAI, Anthropic, and DeepSeek remain unavailable scaffolds; keep them fail-closed until implemented and verified. A settings entry alone does not mean a provider works.

1. Read the provider contract in `src/backend/providers/base_provider.py` and the implementation references in [Notes Provider codes.md](Notes%20Provider%20codes.md). Treat the notes as examples of existing code, not as a substitute for current provider API documentation.
2. Implement `src/backend/providers/<provider_name>_provider.py` as a `BaseAIProvider` subclass with real `test_and_fetch_models()` and `execute_translation()` behavior. Match the current signatures and return a normalized `TranslationResult`; never return simulated success or fabricated usage.
3. Declare only the settings metadata the API needs, such as `display_name`, `requires_endpoint`, `has_lan_mode`, `is_primary_secret`, placeholders, default endpoint, and default models.
4. Derive model-specific controls from documented API behavior or discovered model capabilities. Do not guess based on model names or copy another provider's parameter semantics. Keep network discovery bounded and off the GUI thread; preserve the UI behavior when metadata is absent.
5. Save settings through the existing credential/profile manager. Keep provider/model-specific selections scoped to the correct profile and model; do not overwrite another profile's credentials or endpoint.
6. Map success, empty pages, moderation blocks, temporary overload, confirmed quota exhaustion, and permanent errors accurately. Raise `DailyQuotaExceeded` only for a confirmed quota limit.
7. Report token, cache, request, and thinking usage only when the provider returns those values. Do not infer cached tokens or turn missing usage into confirmed measurements.
8. Register the provider in `PROVIDERS` in `src/backend/ai_client.py`. Keep requests in the existing worker/request path, use bounded timeouts and provider-appropriate retries, and preserve shared pacing and system/user prompt separation.
9. Verify model discovery, local/cloud modes if supported, real vision responses, empty output, transient failures, quota handling, usage parsing, and profile save/reload. Document setup and limitations in the PR.

## Add a status box that hides when empty

1. Define the condition that makes the box useful. Use the current provider, workflow, or effective settings as the source of truth. Initialize the box hidden and update it when the relevant state changes.
2. Add the box as its own widget in the parent layout. In the header, give the status card the stretch and let the new box take only the width its visible content needs. Keep `retainSizeWhenHidden` disabled and avoid adding a separate spacer for the box so the layout reclaims its width when hidden.
3. For a group of icons, follow `RuleIndicators.set_options()` in `src/frontend/widgets.py`. Toggle each icon with `setVisible()` and hide the entire box when no icons apply. Give each icon a localized tooltip and accessible name.
4. Check the layout with the box visible and hidden, with other status boxes present, and after switching providers or workflows. Confirm that stale content disappears and the reclaimed space goes back to the surrounding layout.

### Show a warning message

Reuse `WarningIndicator` in `src/frontend/widgets.py` for messages shown with the warning triangle. Call `set_notice(reason, message)` with a stable reason ID and localized tooltip. A new reason starts a one-minute pulse. Updating the message for the same reason preserves the timer. Call `set_notice(None)` to hide the box and stop its timers. Use `animate=False` when the indicator should start steady.

Resolve shared provider notices in `provider_warning_notice()` so the API dialog and header use the same message. Keep provider rules and translated text outside the indicator. Put the message in the locale catalogs and follow [TRANSLATION.md](TRANSLATION.md).

## Provider-returned thinking summaries

The **See reasoning** button displays only textual summaries explicitly returned by a provider. It does not expose or reconstruct hidden chain-of-thought; thinking-token counts alone are not displayable text. The shared contract is `TranslationResult.thinking_summary` in `src/backend/providers/base_provider.py`.

1. Check current API documentation for the selected model and confirm that it supports returning a text summary. Do not infer support from thinking tokens or a reasoning mode.
2. Request a summary only through documented parameters and for compatible models. Do not send speculative fields.
3. Extract only designated response text, normalize it to a plain string, and assign it to `TranslationResult.thinking_summary`. Exclude it from translation JSON parsing. If no text is returned, use an empty string; do not fail the translation.
4. Preserve the field for successful and empty-page results when a summary exists. Do not expose signatures, opaque metadata, or private reasoning fields.
5. Keep summaries in `TranslatorPanel.page_thinking_data` in RAM, keyed by page path. Clear them when the project is changed or reset. Do not add summaries to exports, usage history, or persistent page state.
6. If optional API request history is enabled, follow its existing privacy rules. Do not create another persistence path. Update localized help and patch notes when provider support or privacy behavior changes.

## Pull request verification checklist

Complete checks that apply and report anything that could not be run. Do not claim a check passed unless it was performed.

### Every pull request

- [ ] Keep the diff focused and understood; remove unintended/dead code.
- [ ] Include no secrets, private user data, cache files, logs, temporary images, or build artifacts.
- [ ] Follow the technical-English convention for source comments/docstrings.
- [ ] Localize all user-visible strings with `tr()` or `tr_label()` and add non-empty English source entries. Follow [TRANSLATION.md](TRANSLATION.md); report structural validation and human review separately.
- [ ] Run relevant syntax checks. The full source-level command is:

  ```powershell
  python -m compileall -q main.py src tools build_exe.py generate_icons.py
  ```

- [ ] Launch with `python main.py` and perform relevant manual checks when runtime behavior changes.

### AI-assisted contributions

- [ ] Identify where an AI tool assisted, where relevant, and personally review the full diff.
- [ ] Trace affected imports, call paths, signals, data flow, persistence, and error handling. Confirm the implementation is connected and no unintended implementation remains.
- [ ] Confirm the code is understood, license-compatible, and does not reproduce unauthorized proprietary material.
- [ ] Do not provide AI tools credentials, API keys, private logs, user rules, or other sensitive data.
- [ ] Report accurately which checks ran and which remain unverified. AI output does not replace testing or contributor responsibility.

### Manga translation language changes

- [ ] Register the language in the correct source/target list with a consistent code and native label.
- [ ] Update `ASIAN_LANG_CODES` only when required by source-script handling.
- [ ] Review relevant SFX conventions, continuity, punctuation, and target-language behavior.

### UI localization changes

- [ ] Follow catalog creation, translation, key verification, human audit, credits, and integrity rules in [TRANSLATION.md](TRANSLATION.md). Do not duplicate its detailed workflow here.

### Provider changes

- [ ] Confirm the provider implements `BaseAIProvider`, is registered in `AIClientManager.PROVIDERS`, and handles settings/profile persistence correctly.
- [ ] Confirm provider-reported results and metrics are used as-is and busy, safety, daily quota, and permanent errors are classified correctly.
- [ ] Remove unavailable guards only after the integration is implemented and tested.
- [ ] For summary support, populate `TranslationResult.thinking_summary` only from explicit provider text; keep it out of translation JSON and persistent page data. Handle absent summaries without failing translation and verify the viewer appears only for pages with text.

### UI, worker, prompt, canvas, or script changes

- [ ] Keep network requests and long-running work off the Qt GUI thread. Review worker signals, ownership, and shutdown.
- [ ] Preserve the Manga Cleaner script contract: `<translation>...</translation>` and `Image X [filename]` records. Preserve Unicode NFC normalization where script matching/writing uses `_nfc()`.
- [ ] Resolve runtime files through `Paths`; keep packaged resources in `MangaTranslate_Data` and persistent user data outside it.
- [ ] For image/canvas changes, check long vertical pages, scrolling, zoom, pan, and page switching as applicable.
- [ ] For reset/page lifecycle changes, verify session state and image references are cleared without deleting persistent settings or on-disk projects.
- [ ] If changing `DEFAULT_CORE_RULES`, preserve the silent-page response shape (`{"bubbles": []}`) and documented JSON contract.
