# Manga Translate Studio 1.7.1 — Technical Audit

## Planned research

### Ollama thinking controls for compatible models

- Study the Ollama API and model metadata to determine how supported open-source models expose optional thinking/reasoning controls.
- Identify which request parameters can enable or disable thinking, and how to detect model capabilities without assuming that every Ollama model supports the same option.
- Review how returned thinking content and usage metadata are represented, including whether they are summaries or private internal reasoning. Do not log or display hidden reasoning by default.
- Recommend a UI control, persistence behavior, defaults, and a safe fallback for models that do not support the selected option.
- Keep this as research until compatibility behavior is verified across representative Ollama models and versions; do not send unsupported fields speculatively.
