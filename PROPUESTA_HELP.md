ESPAÑOL 

## 🧭 Navegación, modos y atajos

*Nota: Los atajos de una sola tecla se desactivan automáticamente cuando escribes dentro de un cuadro de texto.*

### — Navegación en el visor —
* **Mantener `[Espacio]` + Arrastrar:** Mueve libremente la imagen por el lienzo.
* **Rueda del ratón:** Desplaza verticalmente páginas largas (ideal para webtoons).
* **`[Ctrl]` o `[Alt]` + Rueda del ratón:** Acerca o aleja la vista centrándose en el cursor.
* **Clic central (rueda):** Restaura el zoom al tamaño original (1:1).
* **`[M]`:** Activa o desactiva la herramienta de desplazamiento manual.

### — Modos de trabajo y vista —
* **Traducir vs. Extraer texto:** Cambia entre traducir páginas completas o transcribir únicamente el texto original (globos, narración y onomatopeyas opcionales) sin necesidad de idioma de destino.
* **Modo lectura:** Oculta el texto original, las variantes y los botones de edición para leer cómodamente la traducción final y sus notas en pantalla. *(Se desactiva automáticamente al pasar al modo extracción).*
* **Plegar configuración:** Oculta el panel lateral de ajustes para ganar espacio en el área de trabajo sin perder tus preferencias.

### — Lista de páginas y lotes —
* **Clic izquierdo en una página:** Carga la imagen en el visor y muestra sus tarjetas de texto.
* **Casillas de verificación:** Selecciona qué páginas se incluirán al procesar un lote.
* **Pasar el cursor sobre el icono de estado:** Muestra detalles rápidos de la página (consumo de tokens, motivo de bloqueo o página sin texto).
* **PROCESAR / TRADUCIR LOTE:** Inicia el procesamiento secuencial de las páginas marcadas.
* **PAUSAR / REANUDAR:** Detiene temporalmente la cola al terminar la página actual sin perder el avance.
* **CANCELAR LOTE:** Detiene la cola de inmediato y conserva los resultados de las páginas ya completadas.

## 🤖 IA de visión y moderación de contenido

Manga Translate Studio no depende de motores OCR tradicionales: envía directamente la imagen de cada página a modelos multimodales avanzados (**Google Gemini** y **Ollama** local o en la nube) para leer y comprender la escena completa.

### 1. Cómo lee tus páginas la IA
* **Comprensión visual y de contexto:** Analiza el diseño de las viñetas, la dirección de lectura (Manga, Manhwa, Manhua o columnas verticales activadas manualmente) y el tono de cada escena.
* **Separación limpia de textos:** Identifica y separa automáticamente globos de diálogo, cuadros de narración, texto flotante y onomatopeyas (SFX).
* **Adaptaciones y notas:** En el modo de traducción, genera una versión principal neutra junto con variantes (formal, agresiva y natural), además de notas de subtexto y equivalentes/significados de SFX cuando los activas.

### 2. Moderación y filtros de seguridad
* **Filtros de Google Gemini:** Los modelos en la nube de Google aplican políticas de seguridad estrictas ante escenas con contenido adulto, explícito o violencia gráfica.
* **Bloqueo por seguridad (icono de escudo):** Si Gemini rechaza una página por moderación, la aplicación la marca al instante y evita reintentos innecesarios para proteger tu cuenta y cuota.
* **Alternativa sin restricciones:** Si trabajas con material sensible o R19, cambia tu perfil a **Ollama** (ejecutando un modelo local en tu PC o en un servidor privado compatible) para procesar esas páginas sin bloqueos.

## 🧠 Razonamiento, tokens y control de gastos

### Niveles de razonamiento (*Thinking*)
* **Control inteligente:** Disponible en modelos compatibles (como Gemini 3 y Gemma 4). Los modelos que no lo admiten ignoran este ajuste automáticamente.
* **Mínimo vs. Alto:** **Mínimo** prioriza la velocidad y el ahorro; **Alto** permite que la IA analice mejor escenas complejas o ambiguas, aunque tarda un poco más y consume más tokens de razonamiento. En **Gemma 4**, *Mínimo* desactiva el razonamiento y *Alto* lo activa.
* **Progreso:** Las peticiones se envían completas (sin transmisión palabra por palabra), por lo que el botón mostrará el nivel activo hasta recibir la respuesta final.

### Qué consume tokens en cada página
* **Entrada:** Las instrucciones configuradas, la imagen de la página actual y un breve contexto de texto de la página anterior (nunca se reenvían imágenes previas).
* **Salida:** El texto extraído o traducido, más las variantes y notas que tengas activadas.
* **Opciones que influyen en el consumo:** Activar *Variantes de traducción*, *Notas de subtexto* o *Significado de SFX* añade información útil a las tarjetas, pero aumenta los tokens de salida. Desactivarlos o activar *Omitir SFX repetidos* ayuda a reducir el consumo. *(El modo R19 solo añade una breve guía de contexto sin generar campos extra).*

### Uso, precios y límite diario (RPD)
* **Panel Uso / Precios:** Consulta tu historial local de peticiones por perfil, el desglose de tokens (incluyendo caché reportada por el proveedor) y el costo estimado según tus tarifas.
* **Tablas de precios editables:** Configura tus propios precios por millón de tokens o importa las referencias JSON incluidas en la carpeta `Pricing_Models_Providers`. Si un modelo aparece como *No configurado*, simplemente aún no tiene una tarifa asignada. *(Borrar el historial limpia los registros, pero conserva tus tarifas y contadores).*
* **Perfiles de conexión:** Guarda distintas combinaciones de proveedor, clave API y modelo; tanto el historial como los límites se registran por separado para cada perfil.
* **Contador diario de Gemini (RPD):** Actívalo en *Configuración de API* estableciendo un límite diario (o déjalo en `0` para apagarlo). Es un contador local que se reinicia a medianoche (hora del Pacífico) y se muestra integrado en la tarjeta de estado de Gemini.
* **Historial opcional de peticiones API:** Puedes activar desde *Configuración de API* el guardado de registros legibles de tus intentos y metadatos de razonamiento (con opción de incluir prompts/respuestas y limpieza automática de archivos antiguos, sin guardar nunca claves ni imágenes).

## 🏷️ Iconos e indicadores de estado

Cada página en la lista **Recursos del proyecto** muestra un icono de color para que sepas exactamente en qué punto se encuentra:

* **Sin asignar:** Página recién cargada, aún sin procesar por la IA.
* **En espera:** En cola, aguardando su turno dentro de un lote.
* **Procesando:** La IA está analizando la página por primera vez.
* **Actualizando:** La IA está reprocesando una página que ya tenía texto. El contenido anterior sigue visible hasta recibir el nuevo resultado.
* **Lista:** Textos detectados y procesados correctamente.
* **Silenciosa (Vacía):** Página analizada sin diálogos ni texto (escenas de acción o paisajes).
* **Servidor ocupado:** El proveedor indicó saturación temporal o límite de velocidad (HTTP 429 / 503). Puedes volver a intentarlo en unos segundos.
* **Bloqueada por seguridad:** El filtro de moderación del proveedor detuvo la página. Prueba con otro modelo o con Ollama local.
* **Modificada:** Editaste manualmente el texto, las variantes o los cuadros en el estudio (recuerda exportar tus cambios).
* **Guion sincronizado:** Los textos de esta página ya se exportaron correctamente a un archivo.
* **Error:** Fallo de conexión, clave API inválida o respuesta dañada del proveedor.

## 📄 Exportación de texto y guiones

Desde el botón **Exportar texto** puedes guardar el trabajo de tu proyecto en distintos formatos según lo que necesites:

### 1. Formatos disponibles
* **Manga Cleaner (`.txt`):** Genera el archivo estándar listo para importar directamente en **Manga Cleaner Studio** y automatizar la rotulación.
* **TXT normal (`.txt`):** Documento de texto limpio y fácil de leer, organizado por página.
* **Word (`.docx`):** Documento estructurado ideal para revisores, editores o clientes externos.
* *(La exportación a PDF aparecerá en una próxima actualización).*

### 2. Qué contenido puedes incluir
* **En TXT normal y Word:** Elige si quieres exportar solo el **texto original**, solo la **traducción final** o **ambos** juntos. Además, puedes incluir opcionalmente tus **notas de subtexto** y **significados de SFX**.
* **En Modo Extracción:** Como no hay traducción, se exporta directamente el **texto extraído** en TXT normal o Word.
* **Nombres automáticos:** La aplicación detecta el nombre de la serie y el número de capítulo a partir de la carpeta que importaste (puedes editarlos antes de guardar) y recuerda tu carpeta de destino favorita.

### 3. Estructura del formato Manga Cleaner (`.txt`)
Para mantener la compatibilidad con el rotulado automático, este formato exporta únicamente la traducción final siguiendo estas reglas:
* **Bloque principal:** Todo el contenido válido va encerrado entre las etiquetas `<translation>` y `</translation>`.
* **Encabezados de página:** Cada página se identifica con `Image X [nombre_del_archivo.jpg]`.
* **Líneas de diálogo:** Cada globo comienza con un guion (`-`).
* **Saltos de línea internos:** Se representan con doble barra (`//`) para indicar dónde dividir el texto dentro de un mismo globo.

## ⚡ Procesamiento por lotes y ritmo de envío

### Cómo funciona el trabajo por lotes
* **Revisión mientras trabajas:** La imagen que estás viendo permanece fija mientras el lote avanza en segundo plano. Puedes abrir, leer y editar cualquier página ya terminada sin detener la cola; solo las páginas pendientes o en proceso permanecen bloqueadas.
* **Páginas independientes:** Cada página se envía de forma individual (sin arrastrar conversaciones largas de todo el capítulo), evitando errores por exceso de contexto y manteniendo respuestas estables.
* **Pausa por límite diario (RPD):** Si alcanzas el límite diario configurado para Gemini, el lote se detiene de forma segura sin perder nada para que puedas retomarlo más tarde.
* **Reintento sencillo:** Si alguna página falla por un corte de red o servidor ocupado, conserva su marca en la lista para que puedas reprocesarla con un clic.

### Control de ritmo (LOW, HIGH y MAX)
* **Para qué sirve:** Establece una pausa mínima entre el inicio de cada petición para evitar saturar las cuentas gratuitas o con límites estrictos.
* **Velocidades teóricas:** **LOW** (~14 peticiones/min, pausa de 4,3 s), **HIGH** (~40 peticiones/min, pausa de 1,5 s) y **MAX** (~120 peticiones/min, pausa de 0,5 s). *(La velocidad real dependerá de cuánto tarde el modelo en responder; usar MAX en cuentas gratuitas puede provocar bloqueos temporales).*
* **Proveedores independientes:** El ritmo se controla por separado para cada proveedor, por lo que uno nunca bloquea al otro.

## 🤝 Proveedores, créditos y comunidad

### Proveedores de IA disponibles
* **Activos:** **Google Gemini** y **Ollama** (tanto en tu propia computadora como en servidores en la nube compatibles) están completamente integrados y listos para usar.
* **En preparación:** **OpenAI (ChatGPT), Anthropic (Claude), DeepSeek, xAI (Grok) y OpenRouter** aparecen en la configuración como espacios reservados para futuras versiones, pero aún no realizan conexiones ni traducciones.

### Proyecto hermano y créditos
* **Manga Translate Studio** es el proyecto hermano de [**Manga Cleaner Studio**](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner), compartiendo filosofía de diseño y compatibilidad directa de guiones.
* **Creadores y mantenimiento:** Arquitectura base original de **NeTRuNNeRGLiTCH**; desarrollo, arquitectura y mantenimiento de Manga Translate Studio por **santiagodvergara05-debug**.

### ¿Quieres reportar un fallo o colaborar?
* **Errores y sugerencias:** Usa la pestaña **Issues** en el [repositorio oficial de GitHub](https://github.com/santiagodvergara05-debug/manga-translate-studio) para reportar problemas o proponer mejoras.
* **Desarrollo y traducciones:** Si deseas colaborar con código, nuevos proveedores o mejoras en los idiomas de la interfaz, consulta las guías `CONTRIBUTING.md` y `TRANSLATION.md` en el repositorio.

INGLES:

## 🧭 Navigation, Modes & Shortcuts

*Note: Single-key shortcuts are automatically disabled while typing inside text fields to prevent conflicts.*

### — Viewport Navigation —
* **Hold `[Space]` + Drag:** Pan smoothly across the page canvas.
* **Mouse Wheel:** Scroll vertically through tall pages (ideal for webtoons).
* **`[Ctrl]` or `[Alt]` + Mouse Wheel:** Zoom in or out centered on the cursor.
* **Middle Click:** Reset canvas zoom to 1:1 original scale.
* **`[M]`:** Toggle the manual Pan tool.

### — Work & View Modes —
* **Translate vs. Text Extraction:** Switch between translating full pages or transcribing only the original text (speech bubbles, narration, and optional SFX) without needing a target language.
* **Reading Mode:** Hides original text, variant selectors, and edit buttons so you can comfortably read the final translation and notes on screen. *(Automatically turns off when switching to Extraction mode).*
* **Collapse Settings:** Fold away the side settings panel to gain extra workspace without losing your current preferences.

### — Page List & Batch Controls —
* **Left-Click Item:** Loads the page image and displays its text cards.
* **Checkboxes:** Select which pages will be included in a batch run.
* **Hover on Status Icon:** Displays quick details for that page (token usage, moderation reason, or silent panel status).
* **RUN BATCH TRANSLATE / EXTRACT:** Starts sequential processing across all checked pages.
* **PAUSE / RESUME:** Temporarily pauses the queue after the current page finishes without losing progress.
* **CANCEL BATCH:** Immediately stops the queue and keeps results from pages already completed.

## 🤖 Vision AI & Content Moderation

Manga Translate Studio bypasses traditional OCR engines by sending page images directly to multimodal AI models (**Google Gemini** and local or cloud **Ollama** instances) to read and understand the full scene.

### 1. How the AI Reads Your Pages
* **Visual & Context Understanding:** Analyzes panel layout, reading direction (Manga, Manhwa, Manhua, or manual vertical-column reading), and scene tone.
* **Clean Text Separation:** Automatically identifies and separates speech bubbles, narration boxes, floating text, and sound effects (SFX).
* **Adaptations & Notes:** In Translation mode, generates a neutral primary translation alongside variants (formal, aggressive, and natural), plus optional subtext notes and SFX meanings/English equivalents.

### 2. Content Moderation & Safety Filters
* **Google Gemini Restrictions:** Standard cloud APIs enforce strict safety filters on mature, explicit, or high-violence panels.
* **Safety Rejection Handling (Shield Icon):** If Gemini blocks a page due to moderation, the studio marks it immediately and skips unnecessary retries to protect your account and quota.
* **Unrestricted Alternative:** If you work with mature or R19 material, switch your profile to **Ollama** (running a local model on your PC or a compatible private server) to process those pages without interruptions.

## 🧠 Thinking Levels, Tokens & Cost Tracking

### Thinking Levels
* **Smart Reasoning Control:** Sent with requests when the selected model supports it (such as Gemini 3 and Gemma 4). Unsupported models ignore this setting automatically.
* **Minimal vs. High:** **Minimal** prioritizes speed and lower token use; **High** helps the AI interpret complex or ambiguous scenes, though it adds latency and extra thinking tokens. On **Gemma 4**, *Minimal* turns thinking off and *High* turns thinking on.
* **Progress Display:** Requests are sent as complete calls (non-streaming), so the status bar displays your configured level until the final response arrives.

### What Uses Tokens on Each Page
* **Input Tokens:** Your configured system prompt, the current page image, and up to three text pairs from the immediately preceding page for continuity *(earlier images are never resent)*.
* **Output Tokens:** The extracted or translated text, plus any enabled variants and notes.
* **Options That Affect Token Count:** Enabling *Translation variants*, *Subtext notes* (including `SUBTEXT PRIORITY:` rules), or *Explain sound-effect meaning* adds helpful details to your cards but increases output tokens. Disabling them—or enabling *Skip identical repeated sound effects*—helps reduce usage. *(R19 vocalization mode adds a brief prompt hint without extra output fields).*

### Usage, Prices & Daily Limit (RPD)
* **Usage / Prices Button:** Opens your local request history by profile, reported token and cache counts, and estimated costs based on your rates.
* **Editable Price Tables:** Set your own USD-per-million-token rates or import community JSON references from the `Pricing_Models_Providers` folder. If a model shows as *Not configured*, it simply has no price rate assigned yet. *(Clearing history removes request records while keeping your price tables and RPD counters).*
* **Connection Profiles:** Save and switch between different provider credentials and models; usage history and daily limits are tracked separately per profile.
* **Gemini Daily Monitor (RPD):** Enable it in **API Settings** by setting a daily **RPD limit** (or set to `0` to turn it off). This local counter resets at midnight Pacific Time and appears inside the Gemini status card.
* **Optional API Request History:** Enable from **API Settings** to save readable logs of request attempts and Thinking metadata (with an option to include prompts/responses and automatic old-file cleanup, without ever storing API keys or images).

## 🏷️ Page Status Icons & Indicators

Each page in the **Project Assets** list displays a color-coded icon so you know its exact status at a glance:

* **Unassigned:** Newly loaded page, not yet processed by the AI.
* **Waiting:** Queued and waiting for its turn in a batch run.
* **Processing:** The AI is analyzing the page for the first time.
* **Updating:** The AI is reprocessing a page that already has text. Previous results remain visible until the new response arrives.
* **Ready:** Text successfully detected and processed.
* **Silent (Empty):** Panel analyzed with no dialogue or text (action or scenery pages).
* **Server Busy:** The provider reported temporary overload or rate limiting (HTTP 429 / 503). Retry in a few moments.
* **Safety Blocked:** The provider's content moderation filter blocked the page. Switch to another model or local Ollama to proceed.
* **Modified:** You manually edited the text, variants, or cards in the studio *(remember to export your changes)*.
* **Script Synced:** Page text has been successfully exported to a file.
* **Error:** Connection failure, invalid API key, or corrupted provider response.

## 📄 Text Export & Scripts

Click **Export Text** to save your project in the format that best fits your workflow:

### 1. Available Formats
* **Manga Cleaner (`.txt`):** Generates a structured script ready to import directly into **Manga Cleaner Studio** for automated typesetting.
* **Plain Text (`.txt`):** Clean, easy-to-read text document organized by page.
* **Word (`.docx`):** Formatted document ideal for proofreaders, editors, or external clients.
* *(PDF export is shown in the dialog as an upcoming feature).*

### 2. Customizable Content
* **In Plain Text & Word:** Choose whether to export only **Original text**, only **Final translation**, or **Both** together, with optional **Subtext** and **SFX meaning** notes.
* **In Text Extraction Mode:** Exports the **Extracted text** directly to Plain Text or Word.
* **Predictive File Naming:** Automatically detects the series name and chapter number from your imported folder (editable before saving) and remembers your preferred destination folder.

### 3. Manga Cleaner (`.txt`) Format Rules
To maintain full compatibility with automated typesetting, Manga Cleaner export includes only final translations and follows these rules:
* **Root Block:** All valid dialogue is enclosed between `<translation>` and `</translation>` tags.
* **Image Headers:** Each page starts with `Image X [filename.jpg]`.
* **Dialogue Lines:** Each speech bubble begins with a hyphen (`-`).
* **Manual Line Breaks:** Double slashes (`//`) indicate where to split lines inside a single bubble.

## ⚡ Batch Processing & Request Pacing

### How Batch Processing Works
* **Review While Running:** Your currently viewed page stays in place while the batch runs in the background. You can open, read, and edit any completed page without pausing the queue; only queued and active pages stay locked.
* **Independent Pages:** Each page is sent individually without accumulating long chapter-wide chat history, preventing context overflow errors and keeping responses consistent.
* **Daily Quota Pause (RPD):** If you reach your configured daily Gemini limit, the batch stops safely without losing progress so you can resume later.
* **Easy Retry:** Any page that fails due to a network drop or busy server stays checked in **Project Assets** for immediate one-click reprocessing.

### Request Pacing (`LOW`, `HIGH`, `MAX`)
* **Purpose:** Enforces a minimum delay between request starts per provider to help avoid rate limits on free or restricted accounts.
* **Theoretical Speeds:** **LOW** (~14 RPM, 4.3s delay), **HIGH** (~40 RPM, 1.5s delay), and **MAX** (~120 RPM, 0.5s delay). *(Actual throughput depends on provider response times; using MAX on free tiers may trigger temporary rate limits).*
* **Independent Providers:** Pacing is tracked separately per provider, so one provider never blocks simultaneous work on another.

## 🤝 Providers, Credits & Community

### Available AI Providers
* **Active:** **Google Gemini** and **Ollama** (both local instances and compatible cloud endpoints) are fully integrated and ready to use.
* **Upcoming Placeholders:** **OpenAI (ChatGPT), Anthropic (Claude), DeepSeek, xAI (Grok), and OpenRouter** appear in settings as placeholders for future releases and do not send API requests yet.

### Sibling Project & Credits
* **Manga Translate Studio** is a sibling project to [**Manga Cleaner Studio**](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner), sharing design philosophy and direct script compatibility.
* **Creators & Maintainers:** Original base architecture by **NeTRuNNeRGLiTCH**; Manga Translate Studio architecture, development, and maintenance by **santiagodvergara05-debug**.

### Report Issues or Contribute
* **Bugs & Feature Requests:** Visit the **Issues** tab on the [official GitHub repository](https://github.com/santiagodvergara05-debug/manga-translate-studio) to report bugs or suggest improvements.
* **Code & Translations:** Want to contribute code, implement a new provider, or improve interface translations? Check `CONTRIBUTING.md` and `TRANSLATION.md` in the repository.

