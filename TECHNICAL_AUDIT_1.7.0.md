# Auditoría técnica — Manga Translate Studio 1.7.0

Fecha: 2026-12-04  
Alcance: revisión estática de los cambios de 1.7.0 presentes en el árbol de trabajo, incluidos el equivalente inglés de SFX y el modo de extracción sin traducción. Esta auditoría no reemplaza la revisión histórica de [TECHNICAL_AUDIT_1.6.0.md](TECHNICAL_AUDIT_1.6.0.md); los hallazgos de 1.6.0 siguen perteneciendo a esa versión.

## Decisión de producto que fija el alcance

El JSON de extracción es el contrato de la petición/respuesta de la IA. No es un archivo de proyecto y no debe ofrecerse para Guardar/Cargar. El proveedor devuelve entidades que la aplicación valida y muestra en las tarjetas existentes; las correcciones viven en memoria durante la sesión. La integración de guiones `.TXT` de Manga Cleaner pertenece al flujo de traducción. La exportación inicial a TXT normal y DOCX ya está implementada; PDF permanece pospuesto.

Esta decisión reemplaza la parte de persistencia de archivos de la sección 2 del roadmap. Se anotó ahí para que el documento de trabajo no siga solicitando un flujo de Guardar/Cargar JSON.

## Archivos revisados

- `src/backend/prompt_manager.py`: opciones de SFX, construcción de prompts de traducción y extracción, vista previa y regla de deduplicación.
- `src/backend/languages.py`: detección de idioma de origen y regla opcional del equivalente inglés.
- `src/backend/providers/base_provider.py`, `gemini_provider.py`, `ollama_provider.py`: contrato del proveedor, normalización de ambas respuestas y manejo del resultado vacío.
- `src/backend/ai_client.py`: paso del modo seleccionado por el worker al proveedor.
- `src/backend/translator.py`: selector de modo, opciones, prompt mostrado, editor por página, guardado de sesión y flujo de exportación de guiones.
- `src/frontend/main_window.py`, `src/frontend/project_reset.py`: estados, lote, cambio de carpeta y limpieza de resultados en memoria.
- `src/utils/config.py`, catálogos de `locales/`, `README.md` y `ROADMAP_NEXT_VERSION_1.7.1.md`.

## Limpieza hecha durante la auditoría

- Eliminado `src/backend/extraction_project.py`, añadido durante la implementación equivocada del archivo JSON de proyecto. Ya no se necesita validador de archivo, lectura/escritura atómica ni versión de esquema de proyecto.
- Eliminados los controles y handlers de Guardar JSON/Cargar JSON, el selector de ruta, la inicialización del proyecto JSON y su autoguardado.
- Eliminados metadatos de extracción por página que solo alimentaban ese archivo, metadatos pendientes del worker y el estado `project_root`, que ya no tiene consumidor.
- Eliminada la llamada de cierre que guardaba el editor pensando que existía persistencia a disco. El cierre no promete guardar la extracción.
- Quitadas las referencias de lote que solicitaban o limpiaban metadatos del JSON de proyecto. El worker sigue recibiendo `response_mode` para normalizar la respuesta correcta.
- Conservado `page_extraction_data`: es el estado por imagen que alimenta las tarjetas de extracción, la edición y el procesamiento por lote.
- Conservado `PageState.EXTRACTED`: permite distinguir una página extraída y volver a procesarla desde el modo de traducción.
- Conservados los workers y proveedores compartidos: no se duplicó el ciclo HTTP para extracción.
- Actualizado el README y corregida la parte contradictoria del roadmap. No se modificó el contenido histórico de la auditoría 1.6.0.

## Hallazgos

### Resueltos en esta auditoría

1. **Persistencia de extracción equivocada — corregida.** La versión de trabajo mostraba Guardar/Cargar JSON, escribía un archivo de proyecto y exigía seleccionar ruta antes de llamar a la IA. Se retiró toda esa ruta; el JSON queda en el intercambio con el proveedor.
2. **Estado y temporizador huérfanos — corregidos.** Quitados `page_extraction_metadata`, `pending_extraction_metadata`, el temporizador de guardado y las referencias a `project_root` que solo soportaban el archivo retirado.
3. **Finalización con guardado inexistente — corregida.** El cierre ya no intenta persistir el editor cuando la extracción solo se mantiene en memoria.
4. **Roadmap contradictorio — corregido.** La sección de extracción ahora describe JSON de respuesta transitorio y marca expresamente como supersedido el diseño de archivo de proyecto.

### Contratos que se conservaron

- El modo de traducción sigue siendo el predeterminado; `workflow_mode` se guarda en el almacén de configuración existente. Las instalaciones sin ese valor usan traducción.
- En traducción, el proveedor sigue normalizando el esquema anterior. En extracción, el normalizador acepta solo `entities`, con entidades que contienen `type` (`bubble`, `narration`, `sfx`) y el texto original exacto. Rechaza campos de traducción y tipos no admitidos.
- El prompt de extracción no incluye idioma de destino, variantes ni traducciones. Mantiene transcripción legible y clasificación de texto, con SFX opcional y omisión de SFX repetidos cuando se elige.
- Las respuestas exitosas y vacías llegan al mapa de sesión y a la UI; los errores continúan por el canal existente de error del proveedor. No se añadió una segunda ruta de petición.
- La sección de guiones Manga Cleaner se mantiene separada y se muestra en Modo Traducir. No se cambió su formato de sincronización.

### Memoria de originales/traducciones y exportación

- Una respuesta de traducción se conserva en `page_bubbles_data[path]` como entidades completas, con `original`, campos de traducción y la edición `final`.
- `path_dialogues_map[path]` contiene solo las líneas finales que alimentan la plantilla Manga Cleaner. `TranslationScriptEngine.sync_full_script_file()` consume ese mapa; el `.TXT` de Manga Cleaner no incluye el texto original y esa separación es intencional para mantener su formato.
- El modo de extracción mantiene el texto original en `page_extraction_data[path]`. Cambiar de modo guarda primero la página visible y el editor vuelve a cargar el mapa correspondiente, por lo que los dos modos pueden coexistir en memoria durante la sesión.
- **Importación y originales:** el riesgo histórico de borrar `page_bubbles_data[p]` se corrigió separando las líneas importadas en `page_script_overrides`. Falta probar en runtime que la UI, la edición importada y las exportaciones mantienen intactas las transcripciones originales.
- TXT normal y DOCX leen una instantánea de exportación derivada de `page_bubbles_data`, `page_extraction_data` y `path_dialogues_map`; Manga Cleaner sigue leyendo únicamente las líneas finales del guion.
- La captura adjunta muestra el estado «Traducción generada correctamente» en Modo Extraer texto. El handler actual tiene una rama que debería mostrar «Extracción completa»; verificar en la ejecución actual si la captura se tomó antes del último cambio o si existe otra ruta que conserva el mensaje anterior.

### Pendientes / límites conocidos

- **Validación en Windows pendiente:** no se ejecutaron la app, compilación Python, pruebas de proveedor ni smoke test de ejecutable. Revisar extracción con páginas con texto/silenciosas, edición, cambio de página, cambio entre modos, lote y regresión del `.TXT` de Manga Cleaner antes de probar la beta.
- **Persistencia de sesión intencionalmente ausente:** al cerrar la aplicación o reiniciar el proyecto se descartan los resultados en memoria. El usuario puede exportar texto mediante los formatos disponibles; no se debe reutilizar el JSON de IA como archivo de proyecto.
- **Ayuda de la aplicación pendiente:** README y roadmap describen la separación; falta añadir una explicación de ambos modos a la pestaña Ayuda con texto localizado.
- **Referencia a “regla 7” por confirmar:** el usuario la describió como la regla de “claro + onomatopeyas”, pero la Regla 7 de `DEFAULT_CORE_RULES` en el repositorio define la respuesta de página sin texto (`{"bubbles": []}`). El prompt de extracción no concatena el bloque de reglas de traducción; usa instrucciones propias de transcripción exacta y categoría SFX. Confirmar qué regla se quiere conservar antes de cerrar la revisión del prompt, para no arrastrar al modo extracción reglas de traducción o confundir la numeración.
- **Catálogos pendientes de aprobación oficial:** las cadenas del modo están presentes en los catálogos, pero algunos valores nuevos siguen en inglés. No se ejecutó `python tools/check_locales.py --release`; el cambio de claves y huellas debe revisarse con el flujo oficial antes de empaquetar. No editar fingerprints a mano.
- **Validación de 1.6.0 en Windows pendiente:** la revisión estática de sus correcciones se completó en la fase 3 que aparece abajo. Siguen pendientes las comprobaciones de runtime, locales y ejecutable.
- **Cobertura de proveedores pendiente:** el código adapta Gemini y las dos rutas de Ollama; falta verificar respuestas válidas, vacías, malformadas/truncadas y error real para cada integración disponible.
- **Texto de estado por lote:** `translator.extraction_page_processed` dice que las páginas vacías también se guardan. Se refiere al estado de sesión, no a escritura a disco; revisar esa redacción para evitar que parezca persistencia.
- **Claves de catálogo huérfanas:** quedaron traducciones de los botones y mensajes del JSON de proyecto retirado. No tienen referencias desde `src/`, pero quitarlas exige regenerar las huellas aprobadas mediante `tools/check_locales.py --approve`; no se editaron manualmente los metadatos ni los hashes durante esta auditoría.

## Comprobaciones realizadas

| Comprobación | Resultado |
|---|---|
| Búsqueda global de referencias a archivo JSON de extracción, metadatos pendientes y `project_root` | Sin referencias de ejecución tras la limpieza. |
| Parseo estructural de los diez catálogos JSON con PowerShell | Correcto. No verifica huellas ni calidad de traducción. |
| `git diff --check` | Sin errores de whitespace; Git muestra avisos normales de conversión LF/CRLF en el checkout de Windows. |
| `python tools/check_locales.py --release` | Intentado; el launcher de Windows impidió iniciar `python.exe` antes de ejecutar el checker. |
| Compilación, GUI, APIs y ejecutable | No ejecutados; requieren el entorno Python/Windows del desarrollador. |

## Resultado

La ruta de archivo JSON de proyecto y su estado auxiliar fueron retirados. El modo nuevo queda implementado como respuesta JSON interna, normalizada a las tarjetas en memoria, y el flujo de traducción mantiene su contrato y exportación Manga Cleaner separados. La comparación estática con 1.6.0 se documenta abajo; la beta todavía requiere validación en la aplicación y revisión oficial de locales.

## Fase 3 — revisión de TECHNICAL_AUDIT_1.6.0.md

Se releyó el informe histórico completo y se cotejaron sus hallazgos con el código actual. No se reescribió el informe de 1.6.0: sus correcciones siguen siendo históricas de esa versión. La revisión confirma lo siguiente:

| Hallazgo de 1.6.0 | Comprobación actual | Estado / disposición |
|---|---|---|
| Contención de pacing entre proveedores | `RequestPacer` guarda locks y últimos inicios por `provider_id`; el lock de registro no cubre la espera. | **Resuelto en código**, sin regresión visible en esta revisión estática. Requiere prueba concurrente en Windows antes de empaquetar. |
| Diagnóstico de texto privado habilitado por defecto | `DEBUG_AI_LOGS` requiere `MTS_DEBUG=1` y `not sys.frozen`; el logger de respuestas retorna inmediatamente si está desactivado. Gemini solicita resúmenes de pensamiento solo bajo el mismo opt-in. | **Resuelto en código.** El usuario debe entender que activar `MTS_DEBUG=1` habilita salida de diagnóstico sensible. El comportamiento de la compilación sigue pendiente de smoke test. |
| Cierre durante requests sincrónicos | `closeEvent` difiere el cierre mientras corre el worker; al cerrar lote cancela la cola y espera la request activa; los handlers omiten diálogos modales con `_close_pending`. | **Resuelto en código; crítico por validar en Qt/Windows.** No se verificó la señalización ni destrucción de `QThread` en runtime. |
| Scaffolds de proveedores no implementados | Siguen registrados como scaffolds que fallan de forma cerrada; Gemini y Ollama siguen en el camino ejecutable. | **Retenidos intencionalmente**, no es código muerto. No habilitar esos proveedores hasta completar una integración real. |
| Helpers sin llamadas internas (`CredentialManager.update_provider_credentials`, `Paths.ensure_directories`) | La auditoría 1.6.0 documenta el contrato de compatibilidad de ambos; no hay evidencia nueva de que ese contrato haya cambiado. | **Retenidos por compatibilidad**, no eliminar sin revisar consumidores externos. |
| Alias `IconProvider.lock` y módulos históricos ausentes | No apareció una referencia nueva a `lock`, `src.utils.history` o `src.utils.system_info`. | **Dudoso/bajo riesgo, sin cambio.** Confirmar consumidores externos antes de retirar el alias; los dos módulos ausentes no justifican crear reemplazos. |
| Caché de imágenes crece con páginas visitadas | `MainWindow.image_sessions` conserva arrays decodificados y se limpia al abrir/cerrar proyecto, pero no tiene límite por cantidad o memoria. | **Riesgo de memoria no cuantificado.** No se añadió un límite LRU arbitrario sin perfil de uso; medir con capítulos grandes antes de decidir política de caché. |
| Locales/RTL y release gate | Los diez JSON se pudieron parsear con PowerShell previamente, pero hay claves nuevas, textos en inglés y huellas que requieren verificación oficial. | **Crítico y abierto antes de release.** Se intentó `python tools/check_locales.py --release`; el launcher `C:\Users\santy\AppData\Local\Microsoft\WindowsApps\python.exe` fue bloqueado por Windows con “El sistema no tiene acceso al archivo”. El checker no llegó a ejecutarse. |
| Compilación, GUI, API y ejecutable limpio | No pueden demostrarse por inspección estática. | **Crítico y abierto antes de release.** Requiere el Python del entorno del desarrollador, pruebas de providers, revisión visual de los diez locales/RTL y smoke test del build. |

### Observaciones críticas o dudosas añadidas en 1.7.0

- El importador `.TXT` antes eliminaba de `page_bubbles_data` las páginas resueltas. **Hallazgo corregido en la implementación de exportación:** ahora las líneas importadas usan `page_script_overrides`; queda validar en la aplicación que los originales sobreviven navegación, edición y exportación.
- La captura del modo extracción muestra un mensaje de éxito de traducción aunque el handler de extracción asigna un mensaje propio. Falta verificar si es una captura anterior o si hay una ruta que deja el texto de estado obsoleto.
- La referencia del usuario a «regla 7 (claro + onomatopeyas)» no coincide con la Regla 7 técnica actual, que define la respuesta para una página sin texto. Se documentó la discrepancia en los pendientes del prompt.
- La parte del roadmap 1.6 que proponía un archivo JSON de proyecto quedó supersedida por la decisión de usar JSON solo en el intercambio con la IA; se actualizó el roadmap vigente sin alterar el historial de auditoría 1.6.0.

### Validación ejecutada durante la fase 3

- Revisión estática de los puntos de pacing, diagnóstico y cierre indicados arriba.
- Intento de `python tools/check_locales.py --release`: bloqueado al iniciar `python.exe`; no se debe informar como aprobado ni como fallo del contenido de catálogos.
- No se ejecutaron pruebas, compilación, GUI, providers ni empaquetado.

### Disposición de la fase 3

Los tres defectos confirmados de 1.6.0 ya tenían corrección en el código y no requirieron una segunda modificación. Los hallazgos de compatibilidad permanecen; la preservación de originales al importar guiones ya se corrigió en código, pero su comportamiento y los mensajes de estado siguen pendientes de validación en runtime. Las puertas críticas antes del ejecutable son conseguir que corra el checker oficial, compilar y probar el cierre/pacing en Windows, verificar providers y revisar el ejecutable empaquetado. La auditoría estática por sí sola no autoriza declarar lista la beta.

## Implementación de exportación 1.7.0 — revisión estática

### Cambios aplicados

- `TranslationScriptEngine` y la normalización NFC se movieron de `translator.py` a `src/backend/translation_script.py`; las llamadas desde UI conservan el parser, plantilla y sincronización Manga Cleaner.
- Se agregó `src/backend/exporting/document.py` como instantánea por página de solo lectura, junto con renderers separados para TXT normal y DOCX. El diálogo de UI queda en `src/frontend/export_dialog.py`.
- El importador ya no elimina `page_bubbles_data`, `page_token_usage` ni `page_language_pairs` al cargar un guion. Las líneas importadas se conservan en `page_script_overrides`; editarlas actualiza el override, no las transcripciones originales.
- El botón de exportación ofrece Manga Cleaner TXT, TXT normal y Word. PDF aparece desactivado y no tiene implementación.
- TXT normal y DOCX permiten exportar Original, Traducción o Ambos; subtexto y significado SFX son opcionales y solo se exportan cuando existen en memoria. Manga Cleaner conserva el contrato heredado y omite esos campos.
- La UI restringe Manga Cleaner TXT a Traducción; Original/Ambos y notas pueden seleccionarse en los otros formatos.
- `python-docx==1.2.0` se agregó a `requirements.txt`; `build_exe.py` y `MangaTranslate.spec` declaran imports para PyInstaller.

### Riesgos y validación pendiente

- **Crítico: comprobar preservación en runtime.** Importar un guion con originales ya traducidos, navegar entre páginas, editar una línea importada y exportar Original/Ambos. Debe seguir intacto `page_bubbles_data` y la exportación no debe mutar los mapas.
- **Crítico: validar formato Manga Cleaner.** Comparar salida con muestras 1.6.0, incluyendo cabecera/footer existentes, saltos manuales `//`, nombre Unicode, página sin texto y páginas sin entrada en el guion.
- **Crítico: validar GUI y exportes en Windows.** Comprobar TXT UTF-8, DOCX abierto en Word/LibreOffice, cancelación del diálogo y dependencias incluidas en distribución. La compilación no se ejecutó.
- **Localización pendiente antes de release:** las etiquetas nuevas del diálogo están escritas en español en el código y aún no forman parte de las claves aprobadas de catálogos. Añadir traducciones requiere el checker oficial y regenerar huellas; no editar hashes manualmente.
- Original y Traducción se exportan como listas separadas por página. No se asocian línea por línea cuando número u orden difieren, evitando sugerir emparejamientos que la aplicación no garantiza.
- Las opciones de subtexto/significado solo se activan con datos existentes; la extracción no solicita esos campos ni genera llamadas o tokens extra.
- El importador legado asigna por nombre entre corchetes; las entradas sin nombre no se asignan por índice. Verificar ese comportamiento con guiones reales de Manga Cleaner.

### Comprobaciones realizadas

| Comprobación | Resultado |
|---|---|
| Búsqueda de referencias al botón previo y al motor movido | Sin usos del atributo anterior; las llamadas a `TranslationScriptEngine` apuntan al módulo nuevo. |
| `git diff --check` | Sin errores de whitespace detectados. |
| Pruebas, compilación, GUI, providers y empaquetado | No ejecutados; quedan pendientes en el entorno Windows del desarrollador. |

## Relevo y pendientes — Para el 5 de diciembre de 2026

Este apartado deja el punto de continuación para retomar el trabajo en el mismo orden. Resume el estado observado al cierre del 4 de diciembre; no declara aprobada la beta. Las notas históricas de arriba deben leerse junto con las correcciones de exportación: cuando una observación vieja contradiga esta sección, manda el estado actualizado aquí.

### Estado al retomar

- El motor de guiones Manga Cleaner ya se encuentra en `src/backend/translation_script.py`.
- La exportación inicial ofrece Manga Cleaner TXT, TXT normal y DOCX. PDF aparece visible pero desactivado y se deja expresamente para el final.
- Manga Cleaner está restringido a **Traducción**; TXT normal y Word permiten Original, Traducción o Ambos. Las notas opcionales no se agregan al TXT de Manga Cleaner.
- El error de runtime informado al abrir la exportación (`NameError: build_export_document is not defined`) se corrigió agregando los imports faltantes en `main_window.py`. Falta reiniciar la aplicación y confirmar que abre el diálogo y exporta.
- No se ejecutaron pruebas automatizadas, la GUI, la compilación ni el empaquetado. La verificación realizada hasta ahora es estática.

### Orden para continuar

1. **Arranque y error informado.** Cerrar el proceso previo y volver a iniciar la app desde el `venv`. Abrir Exportar texto; confirmar que desaparece el `NameError`, que el diálogo carga y que los cuatro botones aparecen, con PDF desactivado.
2. **Contrato visual de la ventana.** Seleccionar Manga Cleaner TXT: Traducción debe quedar seleccionada y Original/Ambos y notas bloqueados. Volver a TXT normal y Word: las tres opciones de contenido deben quedar seleccionables. Confirmar que cancelar no crea archivo.
3. **Probar memoria y edición antes de formatos.** Extraer una página, corregir el original, navegar a otra página y volver. Importar después un guion Manga Cleaner en una página que tenga original de IA; comprobar que el original persiste en `page_bubbles_data` y en la exportación, mientras las líneas importadas se pueden editar sin sobrescribir esos datos. Repetir una página que tenga distinto número de líneas para confirmar que no hay emparejamiento ficticio por índice.
4. **Validar el formato Manga Cleaner contra 1.6.0.** Exportar únicamente traducciones revisadas. Comparar `<translation>`, `Image N [nombre real]`, `-`, `//`, páginas vacías, cabecera/footer y caracteres Unicode contra un `.TXT` conocido que abra Manga Cleaner. Asegurar que no entren originales, subtexto ni significado SFX.
5. **Validar TXT normal.** Exportar Original, Traducción y Ambos desde páginas de extracción y de traducción. Confirmar encabezado `Image N [nombre]`, orden de páginas y entidades, etiquetas claras, texto multilínea y Unicode. Activar notas cuando haya valores para comprobar `subtext`/`sfx_meaning`; revisar que no aparezcan al elegir solo Traducción.
6. **Validar DOCX.** En el `venv`, instalar/actualizar dependencias desde `requirements.txt` si `python-docx` no está presente. Exportar los tres modos, abrir el resultado en Word o LibreOffice y verificar que es documento de texto sin imágenes de página, mantiene orden y Unicode y muestra notas solo cuando se habilitan.
7. **Corregir defectos y actualizar documentos.** Resolver hallazgos antes de añadir opciones. Registrar los resultados de prueba en la auditoría técnica y las novedades destinadas a usuarios en las notas públicas de release; mantener la separación de responsabilidades y no mover el JSON de intercambio de IA a los módulos de exportación.
8. **Cerrar la puerta de calidad antes del release.** Localizar todas las cadenas nuevas del diálogo/estados y explicar los modos en la ayuda. Ejecutar el checker oficial de locales desde el Python correcto del `venv`; revisar traducciones, catálogos y huellas mediante el flujo oficial, sin editar hashes manualmente. Luego probar Gemini y Ollama (éxito, vacío, JSON malformado/truncado y error), lote/cancelación/cierre, pacing por proveedor y el build limpio.
9. **PDF, al final.** Solo después de estabilizar y revisar los otros tres formatos, diseñar el PDF de texto sin imágenes. Verificar fuentes CJK, paginación, saltos, selección de contenido, notas y soporte en el ejecutable empaquetado.

### Pendientes adicionales para la auditoría técnica

- Comprobar el comportamiento del interruptor del equivalente inglés de SFX: al desactivar SFX o el equivalente, confirmar en la vista previa del prompt y en el esquema de la petición que no se solicita/envía `sfx_en` innecesariamente. La condición de idioma asiático debe seguir visible y entendible.
- Confirmar el texto de estado de éxito en Modo Extraer texto; la captura anterior mostraba «Traducción generada correctamente», pero la rama de extracción debería presentar un estado de extracción.
- Aclarar la referencia a «regla 7 (claro + onomatopeyas)» frente a la regla 7 actual del prompt de traducción que define página sin texto. No copiar ninguna regla al prompt de extracción hasta identificar la intención exacta.
- Revisar el mensaje de lote `translator.extraction_page_processed` para que no prometa guardado a disco cuando el resultado solo permanece en la sesión.
- Repasar catálogos en busca de claves huérfanas del JSON de proyecto retirado; quitarlas solo junto con la verificación oficial de locales.
- Mantener visible el riesgo de memoria de `MainWindow.image_sessions` con capítulos grandes y decidir política de caché solo con mediciones.
- Los scaffolds de proveedores no disponibles y los helpers retenidos por compatibilidad (`CredentialManager.update_provider_credentials`, `Paths.ensure_directories`, `IconProvider.lock`) no se deben borrar en esta fase sin revisar consumidores externos.
- La exportación de Original y Traducción los presenta como listas independientes; no promete una correspondencia 1:1. Mantenerlo así salvo que se acuerde y diseñe una asociación explícita.

**No avanzar a PDF ni declarar lista la beta hasta terminar y registrar las verificaciones de los pasos 1–8.**

### Seguimiento del 6 de diciembre de 2026

- Se confirmó que `venv\Scripts\python.exe` existe y que no había una instancia `MangaTranslate`/Python activa al iniciar esta revisión.
- Se intentó el smoke check del paso 1 con el intérprete del `venv`, incluyendo importación de `MainWindow`, comprobación del diálogo y una muestra de TXT. El entorno de herramientas rechazó la creación del proceso con **«El sistema no tiene acceso al archivo»** antes de ejecutar Python; no se pudo determinar si es una política del entorno o del sistema. Por tanto, no se considera validado ni aprobado ningún resultado runtime.
- La revisión estática confirma que `main_window.py` contiene los imports de `build_export_document`, `render_plain_text` y `ExportDialog`; el código de importación ya no elimina `page_bubbles_data`.
- `git diff --check` no encontró errores de formato en los archivos revisados.
- **Estado del flujo:** el paso 1 queda parcialmente revisado, con ejecución pendiente en el Windows/`venv` del usuario. Los pasos 2–9 siguen pendientes; conservar el orden indicado y dejar PDF al final.

### Observaciones de exportación — 6 de diciembre de 2026

- **Aviso de lote obsoleto:** reemplazado en runtime por la etiqueta localizada `main.all_pages_completed` y el conteo. Ya no muestra «Guardar todo en .TXT», botón que se retiró. La clave vieja `main.all_pages_successful_count_total_batch` continúa en los catálogos sin uso; retirar esa clave requiere el proceso oficial de verificación/huellas, no borrado manual.
- **Toggles al elegir Manga Cleaner:** al cambiar de formato, subtexto y significado SFX ahora se desmarcan y quedan deshabilitados. Comprobar visualmente que al regresar a TXT normal sigan apagados hasta que el usuario los active.
- **Notas en exportación solo traducción:** TXT normal y DOCX ya no condicionan subtexto/significado SFX a que también se exporte Original. Verificar por separado Original, Traducción y Ambos; Manga Cleaner no debe incluir notas.
- **Dependencias Word:** `python-docx==1.2.0` importa como `docx` y requiere `lxml` y `typing_extensions`; el proyecto fija `lxml==6.2.1` y ya fija `typing_extensions==4.16.0`. La captura `No module named 'docx'` significa que la dependencia no está instalada en el `venv` que ejecutó la app. El diálogo de error ahora muestra el comando de instalación. PyPI documenta python-docx como generador/lector DOCX y su versión requiere Python 3.9 o superior; lxml publica wheel para Windows x64/Python 3.13. Verificar la instalación y empaquetado en el entorno real.
- **Localización EN:** no se alteró el catálogo fuente ni las huellas; el aviso visible usa una clave EN/ES ya existente y localizada. La cadena antigua queda anotada como clave huérfana hasta ejecutar el flujo oficial de catálogos.

### Cambio en curso: carpeta de guiones y opciones separadas — 6 de diciembre de 2026

- El panel persistente `script_section` se saca del layout principal y se monta dentro de `ExportDialog`; al cerrar, se devuelve como hijo de `TranslatorPanel`. **Riesgo a revisar en GUI:** ciclo de vida/reparentado en aceptar y cancelar, visibilidad al alternar flujos y apertura repetida del diálogo.
- Se agregó `translations_root` a `ui_settings.json` usando helpers que conservan claves existentes. Predeterminado: `Paths.TRANSLATIONS` (`translations/` junto al ejecutable/raíz de desarrollo). **Revisar:** ruta inexistente/no escribible, selección de carpeta, creación de subcarpetas, `open folder`, reinicio y migración cuando la clave no existe.
- `prompt_options.json` ahora tiene objetos `translation` y `extraction`. Las instalaciones con el objeto plano se migran automáticamente al cargar; los valores antiguos se copian a opciones relevantes de ambos modos para evitar pérdida, luego las opciones son independientes. **Revisar:** JSON truncado/valores no-dict, primera escritura migrada, guardar/restaurar defaults en cada modo y que cada prompt lea solo su rama.
- En modo extracción, la pestaña de reglas de usuario está deshabilitada y no se guardan reglas desde ese flujo.
- Las cadenas de carpeta y algunas etiquetas del nuevo control aún son literales en español; requieren localización oficial antes del cierre de la beta.
- Aún no se ejecutó la app ni se validó la UI o el comportamiento runtime de estos cambios. No declarar resueltos hasta probar el flujo indicado.

### Simplificación solicitada del flujo de guiones — 6 de diciembre de 2026

- Eliminado el panel interno de series/guiones, el selector de TXT, el botón de carga, la creación previa dentro de `translations/` y el código/parser de importación de esos TXT. La app ya no elige un archivo existente ni lo sobrescribe por estado implícito.
- La generación Manga Cleaner ahora recibe título y capítulo desde **Exportar texto**, usando los mismos valores predictivos: nombre de la carpeta de imágenes y primer número encontrado. El usuario puede corregir ambos antes de abrir el guardado nativo.
- Las salidas TXT, DOCX y Manga Cleaner abren `QFileDialog.getSaveFileName` en Windows; todas parten de `translations_root` y guardan la última carpeta seleccionada en `ui_settings.json`. Sobrescritura queda al aviso nativo de Windows.
- Se mantiene el generador de plantilla y el formato `<translation>` de Manga Cleaner; el guardado crea la plantilla y sincroniza las traducciones revisadas en el destino seleccionado.
- **Pendiente crítico de GUI:** validar que el diálogo abre en la carpeta esperada, que cancelar no escribe archivos ni cambia preferencias, que la confirmación de sobrescritura es nativa, que el nombre/capítulo predictivo coincide con los casos reales y que el TXT final conserva exactamente la estructura aceptada por Manga Cleaner 1.6.0.
- Verificar `ProjectResetController` y el indicador de páginas revisadas después de quitar el estado `loaded_script_path`; el mapa de traducciones en memoria sigue siendo el origen de Manga Cleaner.
- No se ejecutó la app ni se lanzaron pruebas automatizadas. `git diff --check` y la búsqueda estática de referencias al cargador retirado quedan como validaciones pendientes de esta iteración.

### Destino compartido y confirmación de reemplazo — 6 de diciembre de 2026

- Ajuste de la decisión anterior: el guardado de TXT, DOCX y Manga Cleaner ya no abre `getSaveFileName`. **Exportar texto** controla carpeta y nombre; solo el selector de carpeta del diálogo abre Windows cuando el usuario lo solicita.
- La carpeta elegida se persiste y se usa en la siguiente exportación. Extensión mostrada/guardada: `.txt` para ambos TXT y `.docx` para Word. Manga Cleaner deriva su nombre del título y capítulo.
- Antes de escribir, se comprueba `os.path.exists(output_path)` y se solicita confirmación explícita; No es la respuesta predeterminada. Verificar visualmente que el diálogo no escriba hasta confirmar y que un “No” conserve el archivo anterior.
- **Pruebas de GUI pendientes:** cambiar entre los tres formatos y comprobar actualización de extensión/nombre; elegir carpeta una vez y exportar varias veces sin volver a abrir el selector; exportar en una carpeta protegida; confirmar sobrescritura Sí/No; validar que los nombres con caracteres inválidos se limpien; revalidar estructura Manga Cleaner 1.6.0.

### Predicción de carpeta y capítulo en todos los formatos — 6 de diciembre de 2026

- Los metadatos Serie/Carpeta del proyecto y Capítulo se muestran en los tres exportes implementados. Se lee explícitamente `MainWindow.current_project_dir` y se toma el primer grupo numérico del nombre de esa carpeta (fallback de capítulo `1`).
- El nombre de salida de TXT y DOCX usa el mismo patrón de serie/capítulo que Manga Cleaner; su extensión cambia según formato. Los dos campos siguen editables.
- **Pendiente de confirmar con datos reales:** que la carpeta que Manga Cleaner considera proyecto coincide con la carpeta elegida por `MainWindow.on_open_folder`, en especial si las páginas se organizan en subcarpetas o si el nombre de carpeta contiene más de un número. Revisar muestras como `44화_64ec32` y carpetas sin números.

### Exportación condicionada por el flujo — 6 de diciembre de 2026

- Se pasa el `is_extraction_mode` activo al diálogo y al generador de la instantánea. En extracción se fuerza `content_mode="original"` y se construye el documento solo con `page_extraction_data`; se excluyen traducciones residuales de la sesión.
- El diálogo oculta los radios Original/Traducción/Ambos y las opciones de subtexto/significado SFX, presenta **Texto extraído**, y deshabilita Manga Cleaner. TXT normal y DOCX permanecen habilitados.
- **Pendiente de GUI:** revisar vista y selección del contenido único, exportar TXT/DOCX desde extracción, comprobar que no se cuele una traducción residual y confirmar comportamiento si la extracción no produjo texto.

### Toggles opcionales de notas — 6 de diciembre de 2026

- Se quitó la dependencia de `has_notes` para habilitar los toggles en TXT normal y DOCX. Los toggles pueden activarse aunque el contenido actual no incluya notas; los renderizadores solo escriben notas no vacías. Manga Cleaner los desmarca y deshabilita; modo extracción los oculta.
- Pendiente de confirmar en GUI que marcan/desmarcan al hacer clic y que TXT/DOCX no agregan líneas vacías cuando no hay notas.

### Toggle de orientación vertical del texto — Beta 2

- Se añadió `vertical_text` con valor predeterminado `false` a las preferencias de traducción y extracción. El cargador de opciones existente conserva la compatibilidad con archivos antiguos: la clave ausente mantiene el valor predeterminado apagado.
- `build_full_prompt()` y `build_extraction_prompt()` solo añaden las instrucciones de columnas verticales cuando la opción del flujo activo está habilitada. Se insertan después de `[ACTIVE MEDIUM]`; las reglas de medio y `DEFAULT_CORE_RULES` no se modifican.
- La instrucción cambia únicamente el orden de lectura de caracteres dentro de texto visualmente vertical; especifica de arriba abajo por columna y de derecha a izquierda entre columnas, y prohíbe alterar el orden de paneles/globos.
- **Pendiente crítico de ejecución:** validar que los diez catálogos JSON cargan y que la aprobación estructural/fingerprints se actualiza mediante `tools/check_locales.py --approve`; probar guardado independiente por flujo, restauración de defaults y comparación de prompt apagado/encendido. No se ejecutó el verificador ni la aplicación en esta iteración.
- Las traducciones añadidas a los catálogos se consideran provisionales hasta su revisión humana en contexto; no cambiar los estados de auditoría humana de `TRANSLATION.md`.

### Jerarquía de USER RULES y copia del prompt — Beta 2

- `build_full_prompt()` ahora ordena los bloques como: reglas base, SFX, medio/orientación, idiomas, USER RULES, esquema JSON y opciones activas. El esquema y las opciones se mantienen después de las reglas personalizadas para proteger el contrato de salida y la selección de toggles.
- El botón de copia está activo únicamente en la pestaña de prompt y usa `QApplication.clipboard()` sobre el texto de la vista previa, evitando reconstruir un prompt distinto al mostrado. El aviso verde de éxito aparece después de copiar y se oculta al cambiar a otra pestaña.
- Se agregaron las cadenas del botón y la confirmación de copiado a los diez catálogos. **Pendiente crítico:** aprobar las huellas con `tools/check_locales.py --approve`; no se editaron hashes a mano.
- Confirmar en GUI la posición del botón, su estado habilitado/deshabilitado al cambiar de pestaña, el ciclo de visibilidad del aviso y que el portapapeles recibe el prompt actualizado después de modificar opciones o USER RULES.

### Restablecer scroll de entidades al cambiar página — Beta 2

- `TranslatorPanel.load_page_state()` reinicia el `verticalScrollBar` del área de tarjetas al mínimo antes y después de reconstruir las entidades; el segundo reinicio se difiere al siguiente ciclo del event loop para que Qt haya actualizado el layout y el rango del scrollbar.
- El estado de desplazamiento del canvas no se toca. Pendiente de comprobar en GUI al alternar páginas con listas largas y con distinta cantidad de tarjetas.

### Controles de lectura y configuración — Beta 3

- El encabezado de `TranslatorPanel` contiene botones checkables fuera del contenedor plegable. El bloque de configuración puede ocultarse y mostrarse sin destruir ni reestablecer sus widgets/valores.
- En modo lectura, las tarjetas de traducción ocultan editor original, variantes, edición final y borrado; muestran `direct` en una etiqueta de solo lectura. Las etiquetas opcionales ya presentes en la tarjeta se conservan. El área completa sigue siendo desplazable para recorrer las entidades.
- Al activar lectura se guarda el editor actual antes de ocultarlo. Al cargar páginas nuevas, `populate_bubble_editor()` aplica el estado visual activo. Al cambiar a extracción, lectura se desactiva y el control queda inhabilitado.
- El RPD se mantiene como elemento independiente en la franja del encabezado, fuera de `header_info_card`, siguiendo la distribución de 1.6.0. El selector de ritmo y RPM se agrupan en un recuadro propio. Su visibilidad condicional Gemini/Ollama se mantiene.
- **Pendiente de prueba manual:** alternar ambos botones independientemente, verificar que no se pierde edición ni selección de configuración, recorrer listas largas en lectura y revisar tamaños reducidos/localizaciones largas. Confirmar transición a extracción y disposición del encabezado con Gemini/Ollama.
- Las cuatro claves de interfaz de modo configuración/lectura se añadieron a catálogos; falta la aprobación estructural oficial y la comprobación de huellas. No se editaron fingerprints manualmente.

### Resumen superior y cadencia de solicitudes — Beta 3

- Se cambió la tarjeta de estado del proveedor a una cuadrícula: datos alineados a la izquierda y RPD alineado a la derecha, evitando que el contenido se desplace cuando aparece el contador.
- El selector de ritmo ahora coloca debajo una etiqueta calculada desde `RequestPacer.interval_for_mode()`: `60 / intervalo`, con ~14 RPM, 40 RPM y 120 RPM. Colores: rojo (BAJO), verde (ALTO), naranja (MÁX).
- El intervalo backend BAJO aumentó a 4,3 segundos. La ayuda de los catálogos se actualizó para reflejar 4,3 s y ~14 RPM.
- Pendiente de revisión: la cadencia reduce la frecuencia de solicitudes; no cambia ni evita el límite diario RPD. Verificar visualmente la alineación en Gemini/Ollama y que el valor cambia con el selector. Aprobar fingerprints de los catálogos mediante el validador oficial.

### Localización del diálogo de exportación — 6 de diciembre de 2026

- **Hallazgo crítico corregido:** `src/frontend/export_dialog.py` contenía textos visibles escritos directamente en español, sin consultar el idioma de interfaz. Esto afectaba el título, formatos, contenido, destino, opciones, metadatos, mensajes de validación y botones.
- El diálogo ahora obtiene sus etiquetas de 26 claves `export_dialog.*` mediante `tr()`. Las claves se añadieron con traducciones a los diez catálogos secundarios y al catálogo fuente inglés. El botón del panel de recursos y su tooltip, que también estaban hardcodeados en español, ahora usan las claves `main.export_text` y `main.export_text_tooltip`.
- Los JSON se comprobaron como válidos y con las claves de exportación esperadas. `git diff --check` no reportó errores de whitespace.
- **Pendiente crítico de publicación:** la modificación de `en.json` y de cada catálogo invalida sus huellas anteriores. Ejecutar `python tools/check_locales.py --approve` y confirmar cada idioma; no se modificaron fingerprints manualmente.
- Pendiente de revisión humana y visual de textos largos en el diálogo, especialmente en idiomas con distinta expansión o dirección de escritura.

### Prioridad de subtexto desde USER RULES — Beta 4 — 7 de diciembre de 2026

#### Cambios aplicados

- Se retiró del diálogo la pestaña **Contexto del proyecto**, junto con el guardado por carpeta y su bloque en `build_full_prompt()`. No se conservó una segunda superficie para editar instrucciones.
- La personalización de foco se centraliza en `cache/user_rules.txt`. `subtext_user` es una opción booleana dentro de las preferencias de traducción, predeterminada en `false`; no forma parte del flujo de extracción.
- Dependencia UI: `subtext_user` queda habilitado solo si `subtext` está activo. Si se desactiva `subtext`, el subordinado se desmarca y queda bloqueado, evitando un estado guardado que no tiene efecto.
- `PromptManager._build_options_block()` agrega una directriz de prioridad solo cuando están activos ambos toggles. Busca un título `SUBTEXT PRIORITY` o una sección claramente equivalente en USER RULES y solo aplica su contenido a `subtext`; instrucciones no relacionadas no se interpretan como prioridad.
- Si el título o una sección equivalente no aparece, el prompt remite explícitamente a la regla 6 de `DEFAULT_CORE_RULES`.
- No se modificó el contrato de respuesta. El modelo sigue devolviendo `subtext` como cadena corta; no se crea un campo adicional. La tarjeta reutiliza ese valor y cambia su etiqueta localizada según la preferencia guardada.
- Se retiraron las cadenas de interfaz del contexto por proyecto y se añadieron cuatro claves localizadas en los diez idiomas: título, descripción, etiqueta de tarjeta y aviso de que USER RULES no se aplica a extracción.

#### Riesgos y comprobaciones pendientes

- El prompt no puede garantizar que el modelo interprete un USER RULES ambiguo como se espera. La descripción de UI indica al usuario que escriba allí el foco concreto; probar con instrucciones claras y vagas.
- Confirmar que la normalización/guardado de opciones antiguas agrega `subtext_user=false` sin afectar otras preferencias.
- Revisar restaurar valores predeterminados, cambio entre pestañas, edición de USER RULES, copiar prompt y etiquetas visibles de tarjetas después de guardar.
- Validar en respuesta real que se conserva el tipo `string` y el esquema JSON exacto. El nuevo bloque solo guía el contenido semántico de `subtext`.
- Las modificaciones de catálogos requieren aprobar sus fingerprints con el verificador oficial; `locales/index.json` no se debe editar manualmente.
- No se ejecutó la aplicación ni se añadieron o ejecutaron pruebas automatizadas en esta iteración.


### Historial de solicitudes API configurable — Beta 4 — 7 de diciembre de 2026

#### Implementación observada

- src/backend/request_logger.py genera objetos JSON indentados api_request/api_response por cada intento HTTP de inferencia y un evento de finalización por solicitud. El array JSON diario se guarda en logs/api_requests_YYYYMMDD.json, fuera del log operativo translate_session_YYYYMMDD.log.
- APIRequestAudit se construye solo si api_request_logging está activo. La captura de prompts requiere la preferencia independiente api_request_log_content; ambas opciones se persisten en cache/ui_settings.json y empiezan apagadas.
- La preferencia `api_request_log_request_events` controla los eventos de envío y finalización y se guarda en `cache/ui_settings.json`; por defecto está activa para conservar la salida previa. Si se desactiva, se omiten `api_request` y `request_complete`, mientras `api_response` continúa registrándose.
- El cierre de una solicitud siempre vacía los eventos `api_response` pendientes. La preferencia filtra únicamente los registros `api_request` y `request_complete`; nunca debe impedir que se persistan respuestas ya recibidas.
- Los eventos de Gemini incluyen el valor `thinking_level` configurado. Cuando el proveedor informa `thoughtsTokenCount`, el `thought_tokens` normalizado también se agrega al último `api_response`, incluso con `api_request_log_request_events=false`. Con captura detallada y conteo mayor que cero, cualquier parte `thought: true` que contenga texto se guarda además como `thinking_summary_lines`. Esto almacena solo el resumen que el proveedor decidió devolver, nunca la cadena interna completa.
- El lector del historial admite archivos anteriores con un objeto JSON por línea y los migra al array indentado. Si el archivo no se puede parsear como JSON ni como registros línea por línea, conserva una copia `.unreadable-*.bak` y empieza un historial nuevo para no bloquear escrituras posteriores.
- Se instrumentaron los POST de inferencia de Gemini y de las rutas OpenAI-compatible/nativa de Ollama. Los bucles existentes generan un evento por intento, también para excepciones de transporte y reintentos.
- La lista de campos permitidos de cierre es explícita (contadores de tokens/solicitudes/caché). No se serializan credenciales, cabeceras, URL de endpoint ni bytes/base64 de imagen. En modo detallado, eventos separados api_request y api_response guardan el texto del prompt y el cuerpo crudo de cada respuesta, respectivamente, también durante reintentos.
- Para facilitar la lectura en editores JSON, los prompts se almacenan como arreglos de líneas (`system_prompt_lines`, `user_message_lines`); las cadenas multilínea dentro del cuerpo de respuesta se convierten recursivamente en arreglos de líneas. El archivo conserva JSON válido y estructura indentada.
- Los errores de escritura se reducen al tipo de excepción, se notifican por el logger operativo una sola vez y no interrumpen el flujo de traducción.
- La opción de prueba de conexión y las consultas GET de modelos no se registran: el alcance es cada envío de contenido para inferencia.

#### Riesgos y verificación pendiente

- El modo detallado puede conservar texto de la página, USER RULES y contenido crudo devuelto por el proveedor en disco. Está apagado por defecto y la UI debe avisar claramente antes de activarlo.
- **Fase de optimización pendiente:** mientras se completa y persiste una solicitud, el buffer puede mantener prompts y cuerpos de respuesta en RAM. Revisar la liberación inmediata de referencias y buffers después de escribirlos, y evitar copias retenidas innecesariamente. En Python esto reduce la retención lógica, pero no garantiza sobrescritura física de cada byte de memoria.
- La retención queda limitada a cinco archivos `api_requests_*.json`, con un máximo de 2 MiB por archivo. Los registros de un mismo día se dividen en partes numeradas; una entrada individual con contenido detallado que no quepa pierde solo los campos grandes de contenido, preservando metadatos y un motivo de omisión. Al superar cinco archivos se eliminan primero los más antiguos.
- Los logs operativos mantienen archivos por día y al iniciar se retienen como máximo los cinco más recientes `translate_session_*.log`; la fecha permanece en el nombre y cada línea muestra la hora.
- `cache/usage_history.json` sigue conservando hasta 10.000 registros. No se redujo ese límite porque esos registros sustentan los cálculos aproximados de gasto y el historial visible de uso.
- Confirmar el comportamiento real de escritura en directorios instalados con permisos restringidos y el guardado de preferencias en el ejecutable.
- Hacer comprobación manual de un envío Gemini, un envío Ollama por cada ruta y al menos un reintento; comprobar registros seguros en ambos modos. No se ejecutó la app ni se añadieron/ejecutaron pruebas automatizadas.
- Aprobar las nuevas claves de los diez idiomas con el verificador oficial y revisar traducciones/UI en contexto. No actualizar fingerprints a mano.
- Confirmar visualmente el nuevo checkbox y probar que, apagado, no se escriban `api_request` ni `request_complete`, pero sí respuestas HTTP y errores de transporte. El filtro es solo de historial y no debe alterar el envío.
- Comprobar en un envío real que `thinking_level` coincida con el nivel efectivo enviado a Gemini y que `thought_tokens` aparezca en `api_response` cuando el proveedor reporte ese uso; no almacenar texto de razonamiento interno.
- Confirmar que `thinking_summary_lines` solo aparezca con captura detallada activa, `thoughtsTokenCount > 0` y una parte de respuesta `thought: true` con texto.

## Fase Beta 5 — optimización y deuda técnica — 7 de diciembre de 2026

### Cambios implementados

- `MainWindow.image_sessions` ahora es una caché LRU limitada a 128 MiB de arreglos NumPy decodificados. Una imagen que supere por sí sola el presupuesto no se almacena; las páginas evictadas se leen nuevamente del archivo si el usuario vuelve a ellas. Los resultados por página permanecen en sus mapas separados.
- `MangaCanvas` ya no conserva una referencia al arreglo NumPy después de construir el `QPixmap` con copia propia. El reset detecta el estado visual mediante `has_image`. El presupuesto de 128 MiB cubre solo la caché NumPy; el pixmap de la página visible y el resto de Qt no están incluidos.
- `MultimodalTranslationWorker.run()` limpia las referencias a prompt de usuario/sistema y credenciales en `finally`, tanto al terminar bien como ante errores. `APIRequestAudit.release()` limpia sus prompts y eventos después del cierre de la auditoría. Es liberación de referencias administrada por Python, no borrado seguro de memoria física.
- `UsageManager.record_usage()` ahora usa `_read_cached_json()` en vez de abrir y parsear siempre el historial, y actualiza la firma de la caché luego de escribir. Mantiene los 10.000 registros para preservar estimaciones e historial; no se descartan datos de uso.
- El historial de uso muestra como máximo 250 filas en la tabla; para totales filtra los registros completos. Se conservó este comportamiento y no se añadieron copias en UI.
- `i18n` carga el catálogo activo y mantiene el índice pequeño en caché; no carga todos los catálogos de idioma durante el arranque. Se conservan todas las claves e identificadores de traducción.

### Revisión de código muerto y organización

- No se eliminó ninguna función como «código muerto» por falta de referencias textuales solamente. Las señales y callbacks de Qt, los puntos de extensión de proveedores y los contratos compatibles pueden no tener invocadores directos dentro del repositorio.
- `ProviderScaffold` y los proveedores aún no implementados están registrados intencionalmente y fallan de forma cerrada. `Paths.ensure_directories` y `CredentialManager.update_provider_credentials` permanecen como contratos de compatibilidad documentados en la auditoría anterior.
- Las claves de catálogo que quedaron sin uso tras quitar la persistencia de extracción se conservan por la instrucción explícita del usuario; no se tocaron los IDs ni huellas.
- `main_window.py` y `translator.py` ya agrupan métodos en torno a flujo de lote, exportación, navegación, opciones y edición. No se hizo una ordenación masiva de métodos ni una división arquitectónica durante la optimización: sin compilación/runtime disponible, mover callbacks Qt por estética añadiría riesgo y no reduce memoria ni deuda funcional. Una extracción por componentes debe ser un refactor separado con validación de GUI.
- Los JSON de uso y configuración son pequeños/limitados y el caché evita parseos repetidos; el historial API está limitado a cinco archivos de 2 MiB y solo se relee el conjunto correspondiente al día que recibe eventos. No se alteró el contrato JSON legible ni el esquema de traducción.

### Riesgos y verificación pendiente

- Validar en Windows un capítulo de muchas imágenes y comprobar que la caché no supera 128 MiB, que se vuelven a decodificar las páginas desalojadas y que traducciones/extracciones siguen intactas al navegar, cambiar modo, exportar y reiniciar proyecto.
- Hacer un envío API con captura detallada y confirmar que el worker deja vacíos los prompts/credenciales y que la auditoría vacía su buffer después de escritura y ante fallo. No afirmar borrado físico seguro de memoria.
- Validar que `usage_history.json` conserva conteos y totales después de muchas escrituras, y que una modificación externa invalida la caché por firma (mtime/tamaño).
- No se pudo ejecutar Python, compilación ni GUI en este entorno; el launcher y el intérprete de `venv` fueron bloqueados antes de iniciar. `git diff --check` sí se ejecutó y solo mostró avisos de conversión LF/CRLF preexistentes.
- La inspección de código muerto fue estática y dirigida, no un análisis completo con linter. No se encontró base segura para borrar más funciones o claves sin comprobación de consumidores externos y de callbacks dinámicos.
