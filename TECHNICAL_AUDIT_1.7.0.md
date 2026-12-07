# Technical Audit — Manga Translate Studio 1.7.0

Date: 2026-12-04
Scope: Static review of the 1.7.0 changes present in the working tree, including English SFX equivalents and the translation-free text extraction mode. This audit does not replace the historical 1.6.0 review; findings for 1.6.0 remain specific to that release.

## Product decision defining scope

The extraction JSON is the AI request/response contract. It is not a project file and must not be offered for saving or loading. The provider returns entities that the application validates and displays in the existing cards; edits remain in memory for the duration of the session. Manga Cleaner `.TXT` script integration belongs to the translation workflow. Initial export to plain TXT and DOCX is implemented; PDF remains deferred.

This decision supersedes the file-persistence portion of section 2 of the roadmap. That section was updated so the work document no longer requests a JSON save/load workflow.

## Files reviewed

- `src/backend/prompt_manager.py`: SFX options, translation and extraction prompt construction, prompt preview, and deduplication rule.
- `src/backend/languages.py`: source-language detection and optional English-equivalent rule.
- `src/backend/providers/base_provider.py`, `gemini_provider.py`, `ollama_provider.py`: provider contract, normalization of both response types, and empty-result handling.
- `src/backend/ai_client.py`: passing the selected mode from the worker to the provider.
- `src/backend/translator.py`: mode selector, options, displayed prompt, per-page editor, session state, and script export workflow.
- `src/frontend/main_window.py`, `src/frontend/project_reset.py`: states, batch processing, folder switching, and in-memory result cleanup.
- `src/utils/config.py`, catalogs under `locales/`, `README.md`, and `ROADMAP_NEXT_VERSION_1.7.1.md`.

## Cleanup performed during the audit

- Removed `src/backend/extraction_project.py`, which had been added during the incorrect JSON project-file implementation. Its file validator, atomic read/write logic, and project-schema version are no longer needed.
- Removed the Save JSON/Load JSON controls and handlers, path selector, JSON project initialization, and autosave.
- Removed per-page extraction metadata used only by that file, pending worker metadata, and the `project_root` state, which no longer had a consumer.
- Removed the shutdown call that saved the editor under the assumption that extraction was persisted to disk. Closing the application does not promise to save extraction results.
- Removed batch references that requested or cleared JSON project metadata. The worker still receives `response_mode` to normalize the corresponding response.
- Retained `page_extraction_data`: it is the per-image state used by extraction cards, editing, and batch processing.
- Retained `PageState.EXTRACTED`: it distinguishes an extracted page and allows it to be reprocessed from translation mode.
- Retained shared workers and providers; extraction does not use a duplicated HTTP request cycle.
- Updated the README and corrected the contradictory roadmap section. The historical content of the 1.6.0 audit was not modified.

## Findings

### Resolved in this audit

1. **Incorrect extraction persistence — fixed.** The working version displayed Save/Load JSON, wrote a project file, and required a path before calling the AI. That entire path was removed; JSON remains part of the provider exchange.
2. **Orphaned state and timer — fixed.** Removed `page_extraction_metadata`, `pending_extraction_metadata`, the save timer, and `project_root` references that only supported the removed file.
3. **Completion attempted a nonexistent save — fixed.** Shutdown no longer tries to persist the editor when extraction is held only in memory.
4. **Contradictory roadmap — fixed.** The extraction section now describes transient response JSON and explicitly marks the project-file design as superseded.

### Preserved contracts

- Translation remains the default mode; `workflow_mode` is stored in the existing configuration store. Installations without this value default to translation.
- In translation mode, the provider continues to normalize the previous schema. In extraction mode, the normalizer accepts only `entities`, whose entities contain `type` (`bubble`, `narration`, `sfx`) and the exact original text. Translation fields and unsupported types are rejected.
- The extraction prompt does not include a target language, variants, or translations. It requests readable transcription and text classification, with optional SFX extraction and optional repeated-SFX suppression.
- Successful and empty responses reach the session map and UI; errors use the existing provider error path. No second request path was added.
- Manga Cleaner scripts remain separate and are shown in Translate mode. Their synchronization format was not changed.

### Original/translation memory and export

- A translation response is retained in `page_bubbles_data[path]` as complete entities, including `original`, translation fields, and the `final` edit.
- `path_dialogues_map[path]` contains only final lines used by the Manga Cleaner template. `TranslationScriptEngine.sync_full_script_file()` consumes this map; the Manga Cleaner `.TXT` does not include the original text. This separation is intentional to preserve its format.
- Extraction mode keeps the original text in `page_extraction_data[path]`. Switching modes first saves the visible page, then the editor reloads the corresponding map, so both modes can coexist in memory during a session.
- **Script import and originals:** the historical risk of deleting `page_bubbles_data[p]` was fixed by separating imported lines into `page_script_overrides`. Runtime testing is still needed to verify that the UI, imported-line editing, and exports preserve the original transcriptions.
- Plain TXT and DOCX read from an export snapshot derived from `page_bubbles_data`, `page_extraction_data`, and `path_dialogues_map`; Manga Cleaner continues to read only final script lines.
- The attached screenshot shows the status “Translation generated successfully” in Text Extraction mode. The current handler has a branch that should show “Extraction complete”; verify in the current run whether the screenshot predates the latest change or another path retains the previous status text.

### Open items and known limits

- **Windows validation pending:** the application, Python compilation, provider tests, and executable smoke test were not run. Before testing the beta, review extraction on pages with and without text, editing, page switching, mode switching, batch processing, and regression of Manga Cleaner `.TXT`.
- **Session persistence is intentionally absent:** closing the application or resetting the project discards in-memory results. Users can export text using the available formats; the AI JSON must not be reused as a project file.
- **In-app Help pending:** the README and roadmap describe the separation; a localized explanation of both modes still needs to be added to the Help tab.
- **“Rule 7” reference needs clarification:** the user described it as the rule for “clear + onomatopoeia,” but rule 7 in the repository's current `DEFAULT_CORE_RULES` defines the no-text-page response (`{"bubbles": []}`). The extraction prompt does not concatenate the translation rules; it uses its own exact-transcription and SFX-category instructions. Confirm which rule should be retained before finalizing the prompt, to avoid carrying translation rules into extraction or confusing the numbering.
- **Locale catalogs structurally approved — December 7, 2026:** the active extraction labels were translated and 65 unused catalog IDs were removed. The user ran the official approval and release commands for all nine secondary catalogs; each reported 0 errors and 0 warnings across 337 source keys. Translation fluency and visual review remain separate from structural approval.
- **1.6.0 Windows validation pending:** static review of its fixes was completed in the phase 3 section below. Runtime, locale, and executable checks remain outstanding.
- **Provider coverage pending:** the code adapts Gemini and both Ollama routes; valid, empty, malformed/truncated responses and real errors still need to be verified for each available integration.
- **Batch status text:** `translator.extraction_page_processed` says empty pages are also saved. This refers to session state, not disk persistence; review the wording so it does not imply a file save.
- **Catalog cleanup:** a static scan of project Python files identified 65 source keys with no code references. Those obsolete keys were removed from `en.json` and all nine translated catalogs. Dynamically generated Thinking-level and page-state keys were retained. Re-approve the catalogs with `tools/check_locales.py --approve`; do not edit fingerprints manually.

## Checks performed

| Check | Result |
|---|---|
| Global search for extraction JSON project files, pending metadata, and `project_root` | No runtime references remained after cleanup. |
| Structural parsing, key parity, and named-placeholder comparison for all ten catalogs with PowerShell | Passed. This does not refresh fingerprints or verify translation quality. |
| `git diff --check` | No whitespace errors; Git reported normal LF/CRLF conversion notices in the Windows checkout. |
| `python tools/check_locales.py --approve` / `--release` | User ran both commands in the project `venv`; all nine catalogs were approved and `--release` reported 0 errors and 0 warnings (337 source keys each). |
| Compilation, GUI, APIs, and executable | Not run; these require the developer's Windows/Python environment. |

## Outcome

The JSON project-file path and its auxiliary state were removed. The new mode is implemented as an internal JSON response normalized into in-memory cards, while translation retains its separate contract and Manga Cleaner export. Static comparison with 1.6.0 is documented below; the beta still requires application-level validation and official locale review.

## Phase 3 — review of the 1.6.0 technical audit

The complete historical report was reread and its findings were compared with the current code. The 1.6.0 report was not rewritten: its fixes remain historical to that version. The review confirms the following:

| 1.6.0 finding | Current check | Status / disposition |
|---|---|---|
| Request pacing contention between providers | `RequestPacer` stores locks and last-start times by `provider_id`; the bookkeeping lock does not cover the wait. | **Fixed in code**, with no visible regression in this static review. Concurrent Windows testing is still required before packaging. |
| Private-text diagnostics enabled by default | `DEBUG_AI_LOGS` requires `MTS_DEBUG=1` and `not sys.frozen`; the response logger returns immediately when disabled. Gemini requests thinking summaries only under the same opt-in. | **Fixed in code.** Users should understand that enabling `MTS_DEBUG=1` enables sensitive diagnostic output. Packaged-build behavior still needs a smoke test. |
| Shutdown during synchronous requests | `closeEvent` defers closing while the worker is running; batch shutdown cancels the queue and waits for the active request; handlers skip modal dialogs while `_close_pending`. | **Fixed in code; critical Qt/Windows validation pending.** Signal delivery and `QThread` destruction were not checked at runtime. |
| Unimplemented provider scaffolds | They remain registered as fail-closed scaffolds; Gemini and Ollama remain on the executable path. | **Intentionally retained**, not dead code. Do not enable these providers until a complete integration is implemented. |
| Helpers without internal call sites (`CredentialManager.update_provider_credentials`, `Paths.ensure_directories`) | The 1.6.0 audit documents their compatibility contract; no new evidence indicates that this contract has changed. | **Retained for compatibility**; do not remove without reviewing external consumers. |
| `IconProvider.lock` alias and absent historical modules | No new reference to `lock`, `src.utils.history`, or `src.utils.system_info` was found. | **Uncertain/low risk; unchanged.** Check external consumers before removing the alias; the two absent modules do not need replacements. |
| Image cache grows as pages are visited | `MainWindow.image_sessions` retains decoded arrays and is cleared when opening/closing a project, but has no count or memory limit. | **Unquantified memory risk.** No arbitrary LRU limit was added without usage profiling; measure with large chapters before choosing a cache policy. |
| Locales/RTL and release gate | The ten JSON files had previously parsed with PowerShell, but new keys, English text, and fingerprints still require official verification. | **Critical and open before release.** `python tools/check_locales.py --release` was attempted; Windows blocked the `WindowsApps` `python.exe` launcher with “The system cannot access the file.” The checker did not run. |
| Clean compilation, GUI, API, and executable | These cannot be established through static inspection. | **Critical and open before release.** Requires the developer's Python environment, provider tests, visual review of all ten locales/RTL, and a packaged-build smoke test. |

### Critical or uncertain observations added in 1.7.0

- The `.TXT` importer previously removed resolved pages from `page_bubbles_data`. **Fixed in the export implementation:** imported lines now use `page_script_overrides`; validate in the application that originals survive navigation, editing, and export.
- The Text Extraction screenshot shows a translation-success message even though the extraction handler assigns its own message. Verify whether the screenshot predates the latest change or a path retains stale status text.
- The user's reference to “rule 7 (clear + onomatopoeia)” does not match the current technical rule 7, which defines the no-text-page response. This discrepancy was recorded in the prompt follow-ups.
- The part of the 1.6 roadmap that proposed a JSON project file was superseded by the decision to use JSON only in the AI exchange; the active roadmap was updated without changing the historical 1.6.0 audit.

### Validation performed during phase 3

- Static review of the request pacing, diagnostics, and shutdown points listed above.
- Attempted `python tools/check_locales.py --release`: blocked while starting `python.exe`; this must not be reported as either passed or as a failure in the catalog contents.
- No tests, compilation, GUI, provider, or packaging checks were run.

### Phase 3 disposition

The three confirmed 1.6.0 defects already had code fixes and did not require a second modification. Compatibility findings remain. Preservation of originals when importing scripts has been fixed in code, but its behavior and status messages still require runtime validation. Critical gates before building the executable are getting the official checker to run, compiling and testing shutdown/pacing on Windows, verifying providers, and reviewing the packaged executable. Static audit alone does not authorize declaring the beta ready.

## 1.7.0 export implementation — static review

### Changes applied

- `TranslationScriptEngine` and NFC normalization were moved from `translator.py` to `src/backend/translation_script.py`; UI call sites retain the Manga Cleaner parser, template, and synchronization behavior.
- Added `src/backend/exporting/document.py` as a read-only per-page snapshot, with separate renderers for plain TXT and DOCX. The UI dialog is in `src/frontend/export_dialog.py`.
- The importer no longer removes `page_bubbles_data`, `page_token_usage`, or `page_language_pairs` when loading a script. Imported lines are kept in `page_script_overrides`; editing them updates the override, not the original transcriptions.
- The export button offers Manga Cleaner TXT, plain TXT, and Word. PDF is disabled and has no implementation.
- Plain TXT and DOCX can export Original, Translation, or Both; subtext and SFX meaning are optional and are exported only when present in memory. Manga Cleaner retains its legacy contract and omits these fields.
- The UI restricts Manga Cleaner TXT to Translation; Original/Both and notes can be selected for the other formats.
- Added `python-docx==1.2.0` to `requirements.txt`; `build_exe.py` and `MangaTranslate.spec` declare PyInstaller imports.

### Risks and pending validation

- **Critical: verify preservation at runtime.** Import a script with existing AI translations, navigate between pages, edit an imported line, and export Original/Both. `page_bubbles_data` must remain intact and export must not mutate the maps.
- **Critical: validate the Manga Cleaner format.** Compare output with 1.6.0 samples, including existing header/footer, manual `//` line breaks, Unicode filenames, empty pages, and pages with no script entries.
- **Critical: validate the GUI and exports on Windows.** Check UTF-8 TXT, DOCX opened in Word/LibreOffice, dialog cancellation, and dependencies in the distribution. The build was not run.
- **Localization pending before release:** new dialog labels are hardcoded in Spanish and are not yet part of approved catalog keys. Adding translations requires the official checker and fingerprint regeneration; do not edit hashes manually.
- Original and Translation are exported as separate lists per page. They are not paired line by line when counts or order differ, avoiding implied matches that the application does not guarantee.
- Subtext/meaning options are available only when data exists; extraction does not request these fields or make additional calls/use additional tokens.
- The legacy importer assigns entries by bracketed name; entries without a name are not assigned by index. Verify this behavior with real Manga Cleaner scripts.

### Checks performed

| Check | Result |
|---|---|
| Search for references to the old button and moved engine | No uses of the old attribute; `TranslationScriptEngine` call sites point to the new module. |
| `git diff --check` | No whitespace errors detected. |
| Tests, compilation, GUI, providers, and packaging | Not run; remain pending in the developer's Windows environment. |

## Handoff and follow-ups — December 5, 2026

This section records the continuation point for resuming work in the same order. It summarizes the state observed at the end of December 4; it does not mark the beta as approved. Read the historical notes above together with the export fixes: if an older observation conflicts with this section, this updated status takes precedence.

### Status when resuming

- The Manga Cleaner script engine is now in `src/backend/translation_script.py`.
- Initial export offers Manga Cleaner TXT, plain TXT, and DOCX. PDF is visible but disabled and explicitly deferred until last.
- Manga Cleaner is restricted to **Translation**; plain TXT and Word allow Original, Translation, or Both. Optional notes are not added to Manga Cleaner TXT.
- The reported runtime error when opening export (`NameError: build_export_document is not defined`) was fixed by adding the missing imports in `main_window.py`. Restart the application and confirm that the dialog opens and exports.
- No automated tests, GUI, compilation, or packaging were run. Verification so far is static.

### Recommended continuation order

1. **Startup and reported error.** Close the previous process and restart the app from the `venv`. Open Export Text; confirm the `NameError` is gone, the dialog loads, and all four buttons appear, with PDF disabled.
2. **Dialog visual contract.** Select Manga Cleaner TXT: Translation must be selected and Original/Both and notes must be disabled. Switch back to plain TXT and Word: all three content options must be selectable. Confirm that Cancel creates no file.
3. **Test memory and editing before formats.** Extract a page, edit the original, navigate to another page, and return. Then import a Manga Cleaner script on a page with an AI original; verify that the original remains in `page_bubbles_data` and exports, while imported lines can be edited without overwriting that data. Repeat with a page whose line count differs to confirm there is no fabricated index-based pairing.
4. **Validate Manga Cleaner against 1.6.0.** Export reviewed translations only. Compare `<translation>`, `Image N [actual filename]`, `-`, `//`, empty pages, header/footer, and Unicode characters against a known `.TXT` file that Manga Cleaner accepts. Ensure originals, subtext, and SFX meaning are excluded.
5. **Validate plain TXT.** Export Original, Translation, and Both from extraction and translation pages. Confirm `Image N [filename]` headers, page/entity order, clear labels, multiline text, and Unicode. Enable notes when values exist to check `subtext`/`sfx_meaning`; verify they are absent when exporting Translation only.
6. **Validate DOCX.** In the `venv`, install/update dependencies from `requirements.txt` if `python-docx` is missing. Export all three modes, open the result in Word or LibreOffice, and verify it is a text document without page images, preserves order and Unicode, and shows notes only when enabled.
7. **Fix defects and update documentation.** Resolve findings before adding options. Record test results in the technical audit and user-facing changes in the public release notes; preserve separation of responsibilities and do not move the AI-exchange JSON into export modules.
8. **Complete the release quality gate.** Find all new dialog/status strings and explain both modes in Help. Run the official locale checker using the correct Python from the `venv`; review translations, catalogs, and fingerprints through the official workflow, without manually editing hashes. Then test Gemini and Ollama (success, empty response, malformed/truncated JSON, and error), batch/cancel/shutdown, per-provider pacing, and a clean build.
9. **PDF last.** Only after the other three formats are stable and reviewed, design the text-only PDF without images. Verify CJK fonts, pagination, page breaks, content selection, notes, and support in the packaged executable.

### Additional technical-audit follow-ups

- Check the English SFX-equivalent toggle: when SFX or the equivalent is disabled, confirm in the prompt preview and request schema that `sfx_en` is not unnecessarily requested/sent. The Asian-source-language condition must remain clear.
- Confirm the success status text in Text Extraction mode; the earlier screenshot showed “Translation generated successfully,” but the extraction branch should display an extraction status.
- Clarify the reference to “rule 7 (clear + onomatopoeia)” against the current translation prompt's rule 7, which defines a no-text page. Do not copy a rule into the extraction prompt until its intent is identified.
- Review `translator.extraction_page_processed` so it does not promise saving to disk when results remain only in the session.
- Remove unreferenced catalog IDs only after confirming they have no runtime or dynamically constructed references; the 1.7.0 cleanup removed 65 such keys. Complete official locale approval and release checks before packaging.
- Keep the `MainWindow.image_sessions` memory risk visible for large chapters and choose a cache policy only based on measurements.
- Do not remove unavailable provider scaffolds or compatibility-retained helpers (`CredentialManager.update_provider_credentials`, `Paths.ensure_directories`, `IconProvider.lock`) in this phase without checking external consumers.
- Original and Translation export as independent lists; no 1:1 mapping is promised. Keep this behavior unless an explicit association is agreed and designed.

**Do not proceed to PDF or declare the beta ready until checks for steps 1–8 are complete and recorded.**

### Follow-up — December 6, 2026

- Confirmed that `venv\Scripts\python.exe` exists and that no `MangaTranslate`/Python process was active when this review began.
- Attempted the step 1 smoke check with the `venv` interpreter, including importing `MainWindow`, checking the dialog, and rendering a TXT sample. The tool environment rejected process creation with **“The system cannot access the file”** before Python ran; it could not be determined whether this was an environment or system policy. No runtime result is therefore considered validated or approved.
- Static review confirms that `main_window.py` contains imports for `build_export_document`, `render_plain_text`, and `ExportDialog`; the import code no longer deletes `page_bubbles_data`.
- `git diff --check` found no formatting errors in the reviewed files.
- **Workflow status:** step 1 is partially reviewed, with execution pending in the user's Windows/`venv` environment. Steps 2–9 remain pending; preserve the stated order and leave PDF until last.

### Export observations — December 6, 2026

- **Stale batch notice:** replaced at runtime by the localized `main.all_pages_completed` label and count. It no longer displays “Save all to .TXT,” a button that has been removed. The unused `main.all_pages_successful_count_total_batch` key was removed from all catalogs; official fingerprint refresh remains pending.
- **Toggles when selecting Manga Cleaner:** switching formats now unchecks and disables subtext and SFX meaning. Visually confirm that they remain off when returning to plain TXT until the user enables them.
- **Notes when exporting translation only:** plain TXT and DOCX no longer require Original to be included before exporting subtext/SFX meaning. Verify Original, Translation, and Both separately; Manga Cleaner must not include notes.
- **Word dependencies:** `python-docx==1.2.0` imports as `docx` and requires `lxml` and `typing_extensions`; the project pins `lxml==6.2.1` and `typing_extensions==4.16.0`. The `No module named 'docx'` screenshot means the dependency was not installed in the `venv` that ran the app. The error dialog now displays the installation command. PyPI documents python-docx as a DOCX reader/writer and its version requires Python 3.9 or newer; lxml publishes a wheel for Windows x64/Python 3.13. Verify installation and packaging in the actual environment.
- **EN localization:** the visible notice uses an existing localized EN/ES key. The obsolete catalog IDs were removed; source and locale fingerprints must be refreshed through the official catalog workflow.

### Work in progress: script folder and separated options — December 6, 2026

- The persistent `script_section` panel is removed from the main layout and mounted inside `ExportDialog`; when the dialog closes, it is returned as a child of `TranslatorPanel`. **GUI risk to review:** lifecycle/reparenting on accept and cancel, visibility when switching modes, and repeated dialog opening.
- Added `translations_root` to `ui_settings.json` using helpers that preserve existing keys. Default: `Paths.TRANSLATIONS` (`translations/` next to the executable/development root). **Review:** nonexistent/non-writable paths, folder selection, subfolder creation, `open folder`, restart, and migration when the key is absent.
- `prompt_options.json` now contains `translation` and `extraction` objects. Installations with the old flat object are migrated automatically on load; old values are copied to relevant options in both modes to avoid data loss, after which options are independent. **Review:** truncated JSON/non-dict values, first migrated write, save/restore defaults in each mode, and that each prompt reads only its own branch.
- In extraction mode, the user-rules tab is disabled and rules are not saved from that workflow.
- Folder strings and some labels for the new control are still hardcoded in Spanish; they require official localization before beta closure.
- The app has not been run and UI/runtime behavior for these changes has not been validated. Do not mark them resolved until the described flow has been tested.

### Requested simplification of the script workflow — December 6, 2026

- Removed the internal series/script panel, TXT selector, load button, pre-creation under `translations/`, and code/parser for importing those TXT files. The app no longer selects an existing file or overwrites it through implicit state.
- Manga Cleaner generation now receives the title and chapter from **Export Text**, using the same predictions: image-folder name and the first number found. Users can edit both before opening the native save dialog.
- TXT, DOCX, and Manga Cleaner outputs call `QFileDialog.getSaveFileName` on Windows; all start at `translations_root` and store the last selected folder in `ui_settings.json`. Overwrite confirmation is handled by the native Windows dialog.
- The Manga Cleaner template generator and `<translation>` format remain; saving creates the template and synchronizes reviewed translations to the selected destination.
- **Critical GUI pending:** verify that the dialog opens in the expected folder, Cancel writes no files or preferences, overwrite confirmation is native, predicted name/chapter match real cases, and the final TXT exactly retains the structure accepted by Manga Cleaner 1.6.0.
- Check `ProjectResetController` and the reviewed-page indicator after removing `loaded_script_path`; the in-memory translation map remains the source for Manga Cleaner.
- The app and automated tests were not run. `git diff --check` and a static search for references to the removed loader remain pending for this iteration.

### Shared destination and overwrite confirmation — December 6, 2026

- Adjustment to the previous decision: saving TXT, DOCX, and Manga Cleaner no longer opens `getSaveFileName`. **Export Text** controls the folder and filename; only the dialog's folder selector opens Windows when requested.
- The selected folder is persisted and reused for the next export. Displayed/saved extension: `.txt` for both TXT formats and `.docx` for Word. Manga Cleaner derives its filename from title and chapter.
- Before writing, the app checks `os.path.exists(output_path)` and requests explicit confirmation; No is the default. Visually verify that the dialog does not write until confirmed and that choosing No preserves the existing file.
- **GUI tests pending:** switch among the three formats and check extension/name updates; choose a folder once and export multiple times without reopening the selector; export to a protected folder; test Yes/No overwrite confirmation; validate cleanup of invalid filename characters; revalidate Manga Cleaner 1.6.0 structure.

### Folder and chapter prediction for all formats — December 6, 2026

- Project Series/Folder and Chapter metadata appear for all three implemented export formats. The app explicitly reads `MainWindow.current_project_dir` and uses the first numeric group in that folder's name (chapter fallback: `1`).
- TXT and DOCX output names use the same series/chapter pattern as Manga Cleaner; the extension varies by format. Both fields remain editable.
- **Confirm with real data:** verify that the folder Manga Cleaner considers the project matches the folder selected by `MainWindow.on_open_folder`, especially when pages are in subfolders or the folder name has multiple numbers. Review examples such as `44화_64ec32` and folders without numbers.

### Export behavior by workflow — December 6, 2026

- The active `is_extraction_mode` is passed to the dialog and snapshot builder. Extraction forces `content_mode="original"` and builds the document only from `page_extraction_data`; residual translations from the session are excluded.
- The dialog hides the Original/Translation/Both radio buttons and subtext/SFX meaning options, displays **Extracted Text**, and disables Manga Cleaner. Plain TXT and DOCX remain enabled.
- **GUI pending:** review the single-content display and selection, export TXT/DOCX from extraction, verify that no residual translation leaks in, and check behavior when extraction produced no text.

### Optional note toggles — December 6, 2026

- Removed the `has_notes` dependency for enabling the toggles in plain TXT and DOCX. They can be enabled even if the current content has no notes; renderers write only non-empty notes. Manga Cleaner unchecks and disables them; extraction mode hides them.
- Confirm in the GUI that they can be checked/unchecked and that TXT/DOCX do not add blank lines when no notes exist.

### Vertical source-text orientation toggle — Beta 2

- Added `vertical_text`, defaulting to `false`, to translation and extraction preferences. The existing options loader remains compatible with older files: a missing key uses the default-off value.
- `build_full_prompt()` and `build_extraction_prompt()` add vertical-column instructions only when enabled for the active workflow. They are inserted after `[ACTIVE MEDIUM]`; medium rules and `DEFAULT_CORE_RULES` remain unchanged.
- The instruction changes only character reading order within visibly vertical text: top-to-bottom within each column and right-to-left between columns. It prohibits changing panel/bubble order.
- **Critical execution pending:** verify that all ten JSON catalogs load and that structural approval/fingerprints are updated through `tools/check_locales.py --approve`; test independent persistence per workflow, restoring defaults, and compare the prompt with the toggle off/on. Neither the checker nor application was run in this iteration.
- Catalog translations are provisional until human review in context; do not change human-audit statuses in `TRANSLATION.md`.

### USER RULES hierarchy and prompt copying — Beta 2

- `build_full_prompt()` now orders blocks as: core rules, SFX, medium/orientation, languages, USER RULES, JSON schema, and active options. The schema and options remain after custom rules to protect the output contract and toggle selection.
- The copy button is active only on the prompt tab and uses `QApplication.clipboard()` on the preview text, avoiding reconstruction of a prompt different from the one displayed. A green success notice appears after copying and hides when switching to another tab.
- Added the button and copy-confirmation strings to all ten catalogs. **Critical pending:** approve fingerprints with `tools/check_locales.py --approve`; hashes were not edited manually.
- Confirm in the GUI the button position, enabled/disabled state when switching tabs, notice visibility, and that the clipboard receives the updated prompt after changing options or USER RULES.

### Reset entity-list scroll on page change — Beta 2

- `TranslatorPanel.load_page_state()` resets the entity-card area's `verticalScrollBar` to its minimum before and after rebuilding entities; the second reset is deferred until the next event-loop cycle so Qt can update the layout and scrollbar range.
- Canvas scroll state is untouched. GUI verification is pending while switching between pages with long lists and different entity counts.

### Reading and configuration controls — Beta 3

- The `TranslatorPanel` header contains checkable buttons outside the collapsible container. Configuration can be hidden and shown without destroying or resetting its widgets/values.
- In reading mode, translation cards hide the original editor, variants, final editor, and delete action; they show `direct` in a read-only label. Optional labels already present on the card are retained. The full area remains scrollable for reading entities.
- Enabling reading mode saves the current editor before hiding it. When loading new pages, `populate_bubble_editor()` applies the active visual state. Switching to extraction disables reading mode and disables the control.
- RPD remains a separate element in the header strip, outside `header_info_card`, following the 1.6.0 layout. The pace selector and RPM are grouped in their own card. Conditional visibility for Gemini/Ollama is preserved.
- **Manual testing pending:** toggle both buttons independently, verify edits and configuration selections are preserved, scroll long lists in reading mode, and check small sizes/long translations. Confirm transition to extraction and header layout with Gemini/Ollama.
- Four UI keys for configuration/reading mode were added to catalogs; official structural approval and fingerprint checking remain outstanding. Fingerprints were not edited manually.

### Top summary and request pacing — Beta 3

- The provider status card was changed to a grid: details align left and RPD aligns right, preventing content shifts when the counter appears.
- The pace selector now displays a label beneath it, calculated from `RequestPacer.interval_for_mode()`: `60 / interval`, with approximately 14 RPM, 40 RPM, and 120 RPM. Colors: red (LOW), green (HIGH), orange (MAX).
- The backend LOW interval increased to 4.3 seconds. Catalog help text was updated to show 4.3 s and approximately 14 RPM.
- Review pending: pacing reduces request frequency; it does not change or avoid the daily RPD limit. Visually verify alignment with Gemini/Ollama and that the value changes with the selector. Approve catalog fingerprints through the official validator.

### Export dialog localization — December 6, 2026

- **Critical finding fixed:** `src/frontend/export_dialog.py` contained visible strings hardcoded in Spanish without using the selected interface language. This affected the title, formats, content, destination, options, metadata, validation messages, and buttons.
- The dialog now gets labels from 26 `export_dialog.*` keys through `tr()`. The keys were added with translations to the ten secondary catalogs and the English source catalog. The resource-panel button and tooltip, also hardcoded in Spanish, now use `main.export_text` and `main.export_text_tooltip`.
- The JSON files were checked for validity and expected export keys. `git diff --check` reported no whitespace errors.
- **Critical release pending:** changing `en.json` and each catalog invalidates their previous fingerprints. Run `python tools/check_locales.py --approve` and confirm each language; fingerprints were not edited manually.
- Human and visual review of long dialog strings remains pending, especially for languages with different text expansion or writing direction.

### USER RULES subtext priority — Beta 4 — December 7, 2026

#### Changes applied

- Removed the **Project Context** tab from the dialog, its folder-based storage, and its block in `build_full_prompt()`. No second instruction-editing surface was retained.
- Focus customization is centralized in `cache/user_rules.txt`. `subtext_user` is a Boolean in translation preferences, defaulting to `false`; it is not part of extraction mode.
- UI dependency: `subtext_user` is enabled only when `subtext` is active. Disabling `subtext` unchecks and disables the child option, preventing a saved state with no effect.
- `PromptManager._build_options_block()` adds a priority directive only when both toggles are active. It looks for a `SUBTEXT PRIORITY` heading or a clearly equivalent section in USER RULES and applies only that section to `subtext`; unrelated instructions are not treated as subtext priority.
- If no matching heading or equivalent section is found, the prompt explicitly falls back to rule 6 in `DEFAULT_CORE_RULES`.
- The response contract was not changed. The model still returns `subtext` as a short string; no additional field was created. The card reuses that value and changes its localized label based on the saved preference.
- Removed Project Context UI strings and added four localized keys in all ten languages: title, description, card label, and notice that USER RULES does not apply to extraction.

#### Risks and pending checks

- The prompt cannot guarantee that the model interprets ambiguous USER RULES as intended. UI help tells users to specify the desired focus; test both clear and vague instructions.
- Confirm that loading older options adds `subtext_user=false` without changing other preferences.
- Review restoring defaults, tab switching, USER RULES editing, prompt copying, and visible card labels after saving.
- Validate with a real response that the type remains `string` and the JSON schema is unchanged. The new block guides only the semantic content of `subtext`.
- Catalog changes require fingerprint approval through the official validator; do not edit `locales/index.json` manually.
- The application was not run, and no automated tests were added or run in this iteration.

### Configurable API request history — Beta 4 — December 7, 2026

#### Implementation observed

- `src/backend/request_logger.py` generates indented `api_request`/`api_response` JSON objects for each inference HTTP attempt and a completion event per request. The daily JSON array is stored in `logs/api_requests_YYYYMMDD.json`, separately from the operational `translate_session_YYYYMMDD.log`.
- `APIRequestAudit` is constructed only when `api_request_logging` is enabled. Prompt capture requires the separate `api_request_log_content` preference; both options are stored in `cache/ui_settings.json` and default to off.
- `api_request_log_request_events` controls request and completion events and is stored in `cache/ui_settings.json`; it defaults to on to preserve the previous output. When disabled, `api_request` and `request_complete` are omitted while `api_response` continues to be recorded.
- Closing a request always flushes pending `api_response` events. The preference filters only `api_request` and `request_complete` records; it must never prevent already-received responses from being persisted.
- Gemini events include the configured `thinking_level`. When the provider reports `thoughtsTokenCount`, the normalized `thought_tokens` value is also added to the last `api_response`, even when `api_request_log_request_events=false`. With detailed capture and a count above zero, any text-bearing part marked `thought: true` is also stored as `thinking_summary_lines`. This stores only a summary returned by the provider, never the full internal reasoning trace.
- The history reader accepts older files containing one JSON object per line and migrates them to the indented array. If the file cannot be parsed as JSON or line-by-line records, it preserves a `.unreadable-*.bak` copy and starts a new history so future writes are not blocked.
- Gemini inference POSTs and both OpenAI-compatible/native Ollama paths were instrumented. Existing loops emit an event per attempt, including transport exceptions and retries.
- The completion field allowlist is explicit (token/request/cache counts). Credentials, headers, endpoint URLs, and image bytes/base64 are not serialized. In detailed mode, separate `api_request` and `api_response` events store prompt text and each raw response body, respectively, including retries.
- For readability in JSON editors, prompts are stored as line arrays (`system_prompt_lines`, `user_message_lines`); multiline strings inside response bodies are recursively converted to line arrays. The file remains valid JSON with indentation.
- Write errors are reduced to the exception type, reported once through the operational logger, and do not interrupt translation.
- Connection tests and model-list GET requests are not recorded; the scope is each content-bearing inference request.

#### Risks and pending verification

- Detailed mode can persist page text, USER RULES, and raw provider-returned content to disk. It is off by default, and the UI must clearly warn users before enabling it.
- **Optimization phase pending:** while a request is being completed and persisted, the buffer can retain prompts and response bodies in RAM. Review immediate release of references and buffers after writing and avoid unnecessary retained copies. In Python this reduces logical retention but does not guarantee physical overwriting of every memory byte.
- Retention is limited to five `api_requests_*.json` files, at most 2 MiB each. Records for one day are split into numbered parts; if an individual detailed event does not fit, only large content fields are dropped while metadata and an omission reason are preserved. When there are more than five files, the oldest are deleted first.
- Operational logs remain daily files, with at most the five newest `translate_session_*.log` files retained at startup; the date remains in the filename and each line shows the time.
- `cache/usage_history.json` still retains up to 10,000 records. This limit was not reduced because those records support approximate cost calculations and the visible usage history.
- Confirm actual writes in restricted installation directories and preference persistence in the executable.
- Manually check one Gemini request, one Ollama request through each route, and at least one retry; review safe records in both modes. The app and automated tests were not run.
- Approve new keys in all ten languages with the official validator and review translations/UI in context. Do not update fingerprints manually.
- Visually verify the new checkbox and test that when it is off, neither `api_request` nor `request_complete` is written, while HTTP responses and transport errors still are. This history filter must not change the request itself.
- Verify on a real request that `thinking_level` matches the effective value sent to Gemini and that `thought_tokens` appears in `api_response` when reported by the provider; do not store internal reasoning text.
- Confirm that `thinking_summary_lines` appears only with detailed capture enabled, `thoughtsTokenCount > 0`, and a text-bearing `thought: true` response part.

## Beta 5 — optimization and technical debt — December 7, 2026

### Changes implemented

- `MainWindow.image_sessions` is now an LRU cache capped at 128 MiB of decoded NumPy arrays. An image larger than the entire budget is not cached; evicted pages are read again from their source file if revisited. Per-page results remain in their separate maps.
- `MangaCanvas` no longer retains a reference to the NumPy array after creating a `QPixmap` with its own copy. Reset checks the visual state using `has_image`. The 128 MiB budget covers only the NumPy cache; the visible page pixmap and the rest of Qt are not included.
- `MultimodalTranslationWorker.run()` clears references to user/system prompts and credentials in `finally`, on both success and errors. `APIRequestAudit.release()` clears its prompts and events after the audit closes. This is Python-managed reference release, not secure physical memory erasure.
- `UsageManager.record_usage()` now uses `_read_cached_json()` instead of reopening and reparsing the history every time, and updates the cache signature after writing. It retains the 10,000-record limit to preserve estimates and history; usage data is not discarded.
- The usage history displays at most 250 table rows; totals are calculated from the complete records. This behavior was retained and no extra UI copies were added.
- `i18n` loads the active catalog and keeps the small index cached; it does not load every language catalog at startup. A source-reference scan removed 65 unused IDs from the English source and all nine translated catalogs; dynamically constructed Thinking-level and page-state IDs remain.

### Dead-code and organization review

- No function was removed as “dead code” based solely on a lack of textual references. Qt signals/callbacks, provider extension points, and compatibility contracts may have no direct in-repository caller.
- `ProviderScaffold` and unimplemented providers remain registered intentionally and fail closed. `Paths.ensure_directories` and `CredentialManager.update_provider_credentials` remain as compatibility contracts documented in the earlier audit.
- A static source-reference scan removed 65 unused localization keys from the source catalog and every translated catalog. The official approval and release checks subsequently passed; IDs still used dynamically by Thinking and page-state rendering were preserved.
- `main_window.py` and `translator.py` already group methods around batch flow, export, navigation, options, and editing. No bulk method reordering or architectural split was performed: without compilation/runtime validation, moving Qt callbacks for appearance would add risk without reducing memory or functional debt. Component extraction should be a separate refactor with GUI validation.
- Usage/configuration JSON files are small/limited and caching avoids repeated parsing; API history is capped at five 2 MiB files and only the relevant day's set is reread for incoming events. The readable JSON contract and translation schema were not changed.

### Locale cleanup and approval — December 7, 2026

- Removed 65 unreferenced source-catalog keys from `locales/en.json` and every secondary locale. Keys generated dynamically for Thinking levels and page states were retained.
- The user ran `python tools/check_locales.py --approve` and confirmed all nine catalogs. The subsequent `python tools/check_locales.py --release` reported 0 errors and 0 warnings for all catalogs, with 337 source keys.
- `locales/index.json` now contains the refreshed source and catalog fingerprints. Structural approval is complete; human-language review remains as recorded in `TRANSLATION.md`.

### Risks and pending verification

- On Windows, validate a chapter with many images and confirm that the cache stays within 128 MiB, evicted pages are decoded again, and translations/extractions remain intact while navigating, switching modes, exporting, and resetting the project.
- Send an API request with detailed capture and confirm that the worker clears prompt/credential references and the audit clears its buffer after writing and on failure. Do not claim secure physical memory erasure.
- Validate that `usage_history.json` retains correct counts and totals after many writes, and that an external modification invalidates the cache based on its signature (mtime/size).
- Python, compilation, and GUI could not be run in this environment; the launcher and `venv` interpreter were blocked before starting. `git diff --check` ran and reported only pre-existing LF/CRLF conversion notices.
- Dead-code review was static and targeted, not a full linter analysis. No safe basis was found for deleting additional functions or keys without checking consumers and dynamic callbacks.
