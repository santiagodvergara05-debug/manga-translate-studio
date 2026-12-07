# Notas del parche 1.7.0

Documento acumulativo de cambios de desarrollo para Manga Translate Studio 1.7.0. Se irá actualizando durante el ciclo beta, incluyendo funciones previstas, correcciones y nuevas ideas que aparezcan fuera del roadmap.

## Beta 1

### Implementado

- Se añadió la opción para pedir un equivalente en inglés de los efectos de sonido. Está activada por defecto para conservar el comportamiento anterior y solo se aplica a fuentes coreanas, japonesas o chinas.
- La opción de equivalente inglés depende de la extracción de SFX. Al desactivar SFX, el equivalente no se incluye en el esquema ni en las instrucciones enviadas al modelo.
- El control de equivalente inglés solo se habilita cuando el idioma de origen seleccionado es coreano, japonés o chino; el texto de ayuda explica este requisito. Para otros idiomas, el prompt ya omite ese campo.
- Se añadieron los textos de esta opción a los diez catálogos de interfaz.
- Se corrigió la duplicación visual del control de equivalente inglés. La casilla se estaba creando dentro del grupo de SFX y también como opción independiente; la segunda instancia hacía que se guardara un estado distinto del que se cambiaba en la primera.
- Se corrigieron los índices de pestaña usados para refrescar la vista previa del prompt y restaurar las opciones predeterminadas.
- En Beta 1, el identificador de versión de desarrollo se actualizó a `1.7.0 BETA 1`.

### Pendiente de comprobar

- Confirmar en la aplicación que activar y desactivar la opción cambia el prompt y que la preferencia persiste al cerrar y volver a abrir la configuración.
- Confirmar que el control queda deshabilitado cuando SFX está apagado y que el modelo no recibe `sfx_en` en ese caso.
- Confirmar que el control solo se habilita al seleccionar coreano, japonés o chino como idioma de origen, y comprobar la vista previa para esos idiomas y para otro idioma.
- Ejecutar la validación oficial de catálogos con `python tools/check_locales.py --release` cuando el entorno de Python esté disponible.
- Revisar el control corregido en la aplicación después de reiniciarla.

## Beta 2

### Implementado

- Se añadió el toggle **Texto fuente en columnas verticales**, independiente del medio Manga/Manhwa/Manhua y apagado por defecto. Solo se añade al prompt cuando está activo.
- El prompt distingue ahora el orden de lectura de paneles definido por el medio de la orientación de los caracteres: para texto visible en columnas verticales, indica leer cada columna de arriba abajo y continuar hacia la izquierda. No fuerza esta orientación por seleccionar un medio.
- La preferencia se guarda por separado para los flujos de traducción y extracción en `prompt_options.json`.
- Se añadieron título y descripción del toggle a los catálogos de interfaz existentes. Los catálogos no ingleses conservan su estado de auditoría humana previo; no se han marcado como revisados por esta función.
- Se reordenó el prompt de traducción: USER RULES aparece después del medio, la orientación y los idiomas, pero antes del esquema JSON y de las opciones activas, que conservan prioridad.
- Se añadió **Copiar al portapapeles** junto a **Restaurar valores predeterminados**. Se habilita al abrir la pestaña de prompt y copia el contenido exacto de la vista previa. El aviso visible de confirmación aparece al copiar y se oculta al cambiar a otra pestaña. Las etiquetas asociadas se añadieron a los catálogos de interfaz.
- Al cambiar de página, la lista desplazable de entidades de texto ahora vuelve al inicio; el desplazamiento del canvas conserva su comportamiento independiente.

### Pendiente de comprobar

- Confirmar en la interfaz que el toggle aparece en traducción y extracción, inicia apagado y persiste por separado en ambos flujos.
- Comparar la vista previa del prompt con el toggle apagado/encendido en Manga, Manhwa y Manhua; comprobar que se mantienen intactas las instrucciones de orden del medio.
- Confirmar la jerarquía visual del prompt, que el botón copia el prompt completo (incluidas las USER RULES actuales) y que el aviso aparece tras copiar y desaparece al cambiar de pestaña.
- Confirmar al navegar entre páginas que la lista derecha vuelve a su primera tarjeta, también con páginas que tienen distinta cantidad de entidades.
- Probar una página con texto claramente dispuesto en columnas verticales y otra con texto horizontal, incluidas páginas localizadas, para confirmar que el modelo no reordena paneles ni interpreta el toggle como una regla universal para el medio.
- Ejecutar `python tools/check_locales.py --release` y revisar las traducciones en contexto cuando se pruebe la app.

## Beta 3

### Implementado

- Se añadieron al encabezado del panel dos controles independientes: plegar/mostrar la configuración y entrar/salir del modo lectura. Ocultar la configuración no modifica sus valores.
- El modo lectura muestra la traducción directa y las notas disponibles (equivalente SFX, significado y subtexto), y oculta texto original, selector de variantes, editores y botón de borrado. El scroll sigue disponible para leer otras tarjetas.
- El modo lectura se desactiva automáticamente al cambiar al flujo de extracción, donde no existe traducción directa.
- El indicador RPD se movió dentro de la tarjeta de estado del proveedor; sigue visible solo para Gemini y no deja un espacio separado cuando se usa Ollama.
- Se añadieron los textos de los controles a los catálogos de interfaz.
- El resumen superior se alineó a la izquierda y el RPD quedó alineado a la derecha dentro de su tarjeta para corregir el desplazamiento del estado del proveedor.
- Debajo del selector de ritmo se muestra el máximo teórico de RPM: rojo para BAJO, verde para ALTO y naranja para MÁX. El intervalo BAJO cambió de 4,1 a 4,3 segundos (~14 RPM); se actualizaron las ayudas localizadas.

### Pendiente de comprobar

- Probar ocultar/mostrar configuración repetidamente y confirmar que todos los valores seleccionados se conservan.
- Comprobar que el modo lectura oculta original, variantes y acciones de edición, mantiene traducción directa y notas opcionales, y permite desplazarse entre tarjetas.
- Activar lectura, cambiar a extracción y volver a traducción; confirmar que el estado se limpia sin alterar los datos.
- Verificar el indicador RPD con Gemini y Ollama y revisar el encabezado en una pantalla de baja resolución.
- Confirmar alineación del estado superior y los valores/colores de ~14, 40 y 120 RPM al cambiar BAJO/ALTO/MÁX.
- Ejecutar `python tools/check_locales.py --release` y validar la interfaz en los idiomas disponibles.

## Ideas y cambios fuera del roadmap

Anotar aquí las propuestas nuevas que surjan durante el desarrollo. Se mantendrán como ideas hasta que definamos su alcance y decidamos en qué beta entran.

### Ideas nuevas

- Sin ideas registradas todavía.

### Registro de ideas

Para cada propuesta, completar cuando haya información:

- **Idea:**
- **Motivo o problema que resuelve:**
- **Estado:** propuesta / por diseñar / aprobada / implementada / descartada.
- **Beta prevista:**
- **Notas y decisiones:**

## Registro de validación

| Fecha | Revisión | Resultado |
|---|---|---|
| 2026-12-04 | Se detectó y corrigió la duplicación del control de equivalente inglés para SFX. | Corrección aplicada en el código; falta volver a comprobarla en la aplicación. |

## Fase 2 — extracción de texto

### Flujo

- El modo actual de traducción seguirá siendo el predeterminado.
- El modo nuevo será explícitamente **Extracción de texto**, sin idioma de destino ni instrucciones de traducción.
- Incluirá globos y narración; SFX será opcional. La categoría `outside` queda fuera de la primera versión para respetar el alcance indicado en el roadmap.
- Se reutilizarán los proveedores y el flujo de workers existente con una normalización específica que no exija campos de traducción y conserve el texto original exacto.
- La interfaz muestra las transcripciones y categorías sin controles de variante, traducción ni sincronización con guiones `.TXT`. El texto original se puede corregir en pantalla y permanece en memoria durante la sesión.
- En la configuración del modo de extracción, las únicas opciones de SFX son incluir onomatopeyas y omitir repeticiones idénticas. No se añaden significado ni equivalente inglés en este modo.
- La vista previa del prompt de extracción presenta el bloque de salida JSON con formato e indentación legibles, siguiendo el estilo del prompt de traducción sin agregar campos.

### Implementación realizada

- Se añadió el selector entre traducción y extracción; instalaciones existentes conservan traducción como modo predeterminado.
- La extracción reutiliza los workers y proveedores existentes con un prompt y normalización propios, sin idioma de destino ni campos de traducción. En esta primera versión solo incluye globos, narración opcional y SFX opcional; excluye texto flotante (`outside`).
- La respuesta de la IA usa internamente un JSON compacto con tipo y texto original. La aplicación la normaliza a las tarjetas habituales; este JSON no se exporta ni se carga como archivo de proyecto.
- El editor permite corregir el texto fuente y conserva saltos de línea. Los cuadros de traducción continúan disponibles en el modo Traducir.
- Se quitó el flujo incorrecto de Guardar/Cargar JSON de proyecto. La exportación existente sigue siendo independiente; los formatos de texto normal, DOCX y posiblemente PDF quedan como ampliación futura.
- Se documentó el modo nuevo en el README.
- Se comprobó la memoria que usa la exportación: `page_bubbles_data` conserva el original y campos de traducción/final; `path_dialogues_map` contiene solo los textos finales que consume Manga Cleaner; `page_extraction_data` contiene la transcripción original del modo extracción.
- El importador de guiones Manga Cleaner elimina de memoria los datos completos de traducción para las páginas que resuelve. Se registró como riesgo para decidir si futuras importaciones deben conservar originales y cómo reconciliar cuadros si cambia su número u orden.

### Pendiente de validación manual

- Probar extracción en página con texto y página silenciosa; revisar edición en pantalla.
- Confirmar que la exportación existente sigue escribiendo desde los datos en memoria.
- Confirmar que traducción y sus guiones `.TXT` siguen funcionando después de cambiar entre modos.
- Ejecutar `python tools/check_locales.py --release` cuando Python esté disponible; verificar manualmente el flujo en la aplicación.

## Fase 3 — auditoría técnica

### Implementado / revisado

- Se creó `TECHNICAL_AUDIT_1.7.0.md` sin alterar el informe histórico `TECHNICAL_AUDIT_1.6.0.md`.
- Se revisaron las correcciones de 1.6.0 para pacing entre proveedores, logging opt-in y cierre diferido de workers. La inspección estática no encontró regresiones; las pruebas de Qt/Windows siguen pendientes.
- Se retiraron del código los controles y el backend equivocados de Guardar/Cargar JSON de proyecto, junto con los metadatos, temporizador y estado que existían solo para esa persistencia.
- Se corrigió el roadmap para que el JSON sea solo el contrato de la IA, no un archivo de proyecto.

### Hallazgos importantes para resolver antes de empaquetar

- El importador de `.TXT` de Manga Cleaner elimina `page_bubbles_data` en las páginas importadas; el guion no contiene el texto original que se descarta.
- La captura de Modo Extraer texto mostraba el mensaje «Traducción generada correctamente»; el handler actual asigna un mensaje de extracción, así que hay que confirmar el estado en la versión que se pruebe.
- La frase del usuario «regla 7 (claro + onomatopeyas)» no coincide con la Regla 7 del código actual, que define la respuesta para páginas sin texto. Confirmar el significado antes de cerrar el prompt.
- La caché de imágenes decodificadas no tiene límite; no se añadió una política de descarte sin medición de memoria en capítulos grandes.
- Las cadenas huérfanas de la UI de JSON de proyecto siguen en los catálogos; limpiarlas requiere regenerar huellas con el aprobador oficial, no editarlas a mano.
- No se pudo ejecutar `python tools/check_locales.py --release`: Windows bloqueó el launcher `python.exe` de `WindowsApps` antes de arrancar el checker. Compilación, GUI, APIs y paquete tampoco se probaron.

## Nueva función fuera del roadmap — sistema de exportación

**Estado:** por diseñar; no se modificó el código de exportación en esta etapa.

### Propuesta de interfaz

- Cambiar el botón actual «Guardar todo en .TXT» por «Exportar» o «Guardar» y abrir una ventana/pestaña de exportación.
- Mostrar una fila de cuatro formatos con nombres inequívocos: **Manga Cleaner TXT | TXT normal | Word (DOCX) | PDF**. Evitar dos botones que solo digan «TXT» y escribir `DOCX` en la UI para que no se confunda con «Dock».
- El exportador **Manga Cleaner TXT** debe conservar exactamente el contrato actual: tags `<translation>`, encabezados `Image N [nombre_de_archivo]`, líneas de diálogo con `-`, saltos manuales `//` y tratamiento de páginas vacías. No añadirle originales, subtexto ni significados SFX sin una solicitud específica, porque podría romper compatibilidad.
- El **TXT normal** puede usar una sección por imagen con el nombre real del archivo entre corchetes y una línea vacía entre imágenes. En páginas extraídas incluiría transcripciones; en páginas traducidas hay que decidir si incluye original, texto final o ambos con etiquetas.
- Word y PDF deberían compartir la misma estructura lógica del documento: capítulos/páginas en orden, nombres de imagen, entidades y campos opcionales seleccionados.

### Arquitectura recomendada

No concentrar todos los formatos dentro de `translator.py` (ya es un módulo grande, de unas 1,500 líneas). Tampoco crear módulos por cada tipo de entidad o cada campo. Separar por responsabilidades:

1. Una capa compartida de exportación que tome una **instantánea de solo lectura** de las páginas en memoria y normalice orden, nombre de imagen, categoría, original, traducción final, subtexto y significado SFX cuando existan. El PDF contiene solo texto maquetado: no incluye ni incrusta imágenes de las páginas.
2. Un diálogo de UI (`ExportDialog`) que permita escoger formato, contenido y destino; no debe construir archivos directamente.
3. Un exportador pequeño por formato: Manga Cleaner TXT, texto plano, DOCX y PDF. Inicialmente el exportador Manga Cleaner puede delegar en `TranslationScriptEngine` para mantener su comportamiento sin refactorizarlo a la vez.
4. `translator.py` solo recopila/invoca la exportación y mantiene la edición; no debe contener maquetado de Word/PDF ni escribir cada formato.

### Aclaración: hay dos motores distintos

- `TranslationScriptEngine` dentro de `translator.py` es el motor de **archivos `.TXT` de Manga Cleaner**: genera plantillas, analiza guiones importados y sincroniza traducciones al formato legado. Es buen candidato para trasladarlo completo, sin cambiar su comportamiento, a `src/backend/translation_script.py` (o nombre equivalente). Así la ventana deja de contener ese bloque de parsing/escritura.
- El **JSON de respuesta de la IA no lo procesa `TranslationScriptEngine`**. El proveedor convierte el texto de respuesta a JSON y `BaseAIProvider.normalize_result_entities()` selecciona la normalización de traducción o la compacta de extracción. Luego `MainWindow`/`TranslatorPanel` guarda las entidades en sus mapas de memoria y crea/actualiza las tarjetas Qt.
- Por eso no conviene mover “todo el motor de extracción” a un solo `.py`: prompt, proveedor/validación, workers, estado por página y editor pertenecen a capas diferentes. Extraer solo la clase de guiones es una refactorización segura y acotada; separar después `ExportDialog`, modelo común y exporters cubre el nuevo sistema sin hacer un módulo monolítico.
- La captura de `import_script_from_path()` muestra el `pop` de `page_bubbles_data` para cada página que resuelve el guion. Confirma el riesgo anotado: al cargar un `.TXT` se reemplaza el resultado completo en memoria aunque el archivo no tenga originales. El refactor del motor no debe conservar accidentalmente esa pérdida como regla; debe mantenerse aparte y resolverlo mediante un diseño explícito de importación.

Un boceto posible cuando aprobemos el diseño:

```text
src/backend/exporting/
  export_document.py        # instantánea común e invariantes
  manga_cleaner_txt.py      # contrato legado; adaptador al motor existente
  plain_text.py
  docx.py
  pdf.py
src/frontend/export_dialog.py
```

### Decisiones que faltan antes de implementar

- En los formatos nuevos, elegir contenido: original, traducción final o ambos. Recomendación: ofrecer casillas claras; al exportar extracción, solo existe original; al exportar traducción, la opción «ambos» debe etiquetar cada versión y no deducir una desde la otra.
- Decidir si la categoría se muestra como etiqueta (`BUBBLE`, `NARRATION`, `SFX`) o si se exporta texto sin categorías. Mantener el orden de lectura y no agrupar entidades por categoría.
- Decidir si subtexto/significado SFX aparecen como notas opcionales. Recomendación: en TXT normal usar líneas de comentario identificadas (por ejemplo `# Subtexto:` y `# Significado SFX:`); en DOCX/PDF usar notas debajo de la entidad. Ocultarlas si el campo está vacío. Nunca insertarlas en Manga Cleaner TXT por defecto.
- Estos campos solo pueden exportarse si ya están en memoria. El modo de extracción actual no pide subtexto ni significado SFX, así que habilitar esas opciones allí implicaría cambiar esquema/prompt y tokens; debe aprobarse por separado.
- Determinar destino/nombre de archivo, sobrescritura, selección de páginas y feedback de exportación fallida.
- PDF es técnicamente viable mediante `PySide6.QtPrintSupport.QPrinter` con `PdfFormat`, según la documentación oficial de Qt; será un documento de texto, no una exportación de páginas/imágenes. Faltan comprobar módulo en el build, fuentes Unicode/CJK, saltos de página y el ejecutable empaquetado.
- Word requiere acordar la dependencia de generación DOCX y verificar su licencia, instalación y empaquetado antes de añadirla a `requirements.txt`.
- Diseñar cómo una importación `.TXT` de Manga Cleaner puede mantener las transcripciones originales en memoria; ahora mismo las elimina para las páginas que importa.
- La captura del código confirma que `import_script_from_path()` ejecuta `self.page_bubbles_data.pop(p, None)` para cada página resuelta. Esto descarta del estado en memoria el original y los campos de traducción asociados. La futura arquitectura/exportación debe evitar esta pérdida o definir explícitamente una sustitución; todavía falta decidir la reconciliación cuando el guion tenga distinta cantidad u orden de diálogos.

### Validación futura

- Golden files para asegurar que Manga Cleaner TXT queda byte/estructura compatible, incluyendo saltos, páginas vacías, caracteres Unicode y nombres de imagen.
- Comparar salida TXT normal, Word y PDF con original, traducción, ambos, y campos opcionales presentes/ausentes.
- Verificar orden de páginas, nombre exacto entre corchetes, Unicode coreano/japonés/chino, errores de permisos/sobrescritura y destino cancelado.
- Abrir DOCX en Word y renderizar/revisar PDF en Windows; smoke test también con el ejecutable empaquetado.
- Confirmar que exportar no muta `page_bubbles_data`, `page_extraction_data` ni `path_dialogues_map`.

### Orden recomendado antes/durante la implementación

1. **Fijar el contrato del contenido exportable.** La exportación Manga Cleaner conserva únicamente las traducciones finales y su formato actual. Para los formatos nuevos se recomienda ofrecer Original / Traducción final / Ambos; en modo extracción solo hay original. Mantener el orden de lectura, el nombre real del archivo y la categoría.
2. **Evitar pérdida al importar guiones.** Reemplazar la eliminación de `page_bubbles_data` por un estado separado para líneas importadas de Manga Cleaner. No emparejar silenciosamente por índice si cambia la cantidad u orden de diálogos; conservar los originales y hacer explícitas las líneas sin correspondencia.
3. **Extraer `TranslationScriptEngine` de `translator.py`.** Moverlo a `src/backend/translation_script.py` sin alterar su salida ni parser. Mantener el camino de llamadas existente y revisar el diff para que sea una refactorización estructural.
4. **Crear una instantánea común de exportación de solo lectura.** Prepararla desde el estado por página y no modificar los mapas de edición. Reunir nombre de imagen, orden, original, traducción final, categoría y notas opcionales existentes.
5. **Crear el diálogo de exportación y exporters por formato.** La ventana puede presentar Manga Cleaner TXT, TXT normal, Word (DOCX) y PDF en una fila. El diálogo elige contenido y destino; los módulos de formato solo convierten la instantánea. El PDF será solo texto, sin imágenes.
6. **Agregar formatos en etapas.** Conservar primero Manga Cleaner TXT como adaptador al motor existente; luego TXT normal; después DOCX; finalmente PDF. Así cada salida puede revisarse sin mezclar fallos de varios formatos.

Decisiones recomendadas para iniciar: el TXT normal muestra original y traducción con etiquetas; las notas (subtexto/significado SFX) son casillas opcionales para TXT normal/DOCX/PDF y no entran en Manga Cleaner TXT. Esas notas solo se incluyen cuando ya existan en memoria; exportar no debe provocar otra llamada a la IA ni añadir tokens.

## Registro acumulado de decisiones de exportación

| Fecha | Decisión / observación | Estado |
|---|---|---|
| 2026-12-04 | JSON de extracción es solo intercambio con IA; no se guarda/carga como proyecto. | Confirmado |
| 2026-12-04 | Exportaciones: Manga Cleaner TXT, TXT normal y Word (DOCX); PDF queda visible pero desactivado para una fase posterior. | Implementación inicial aplicada |
| 2026-12-04 | El formato Manga Cleaner conserva su estructura actual. Los demás formatos pueden ofrecer original/traducción y notas opcionales. | Alcance recomendado, faltan decisiones de contenido/maquetado |
| 2026-12-04 | PDF exporta solo el texto maquetado; no incluye imágenes de páginas. | Confirmado |
| 2026-12-04 | Mantener separada la carga de `translator.py` por responsabilidades; los exporters y su UI van en módulos dedicados, con un modelo común de exportación. | Implementación inicial aplicada |


## Implementación inicial de exportación

- Se trasladó `TranslationScriptEngine` a `src/backend/translation_script.py`; `translator.py` conserva la coordinación de la UI y llama al módulo separado.
- Se agregó una instantánea de exportación de solo lectura que recoge nombre/orden de página, originales, traducciones y notas existentes sin borrar ni emparejar líneas por índice.
- Importar un guion de Manga Cleaner ahora mantiene `page_bubbles_data` y sus originales; las líneas importadas se muestran y editan mediante `page_script_overrides` separado.
- El botón lateral abre una ventana con Manga Cleaner TXT, TXT normal, Word (.docx) y PDF desactivado. TXT normal y DOCX permiten Original, Traducción o Ambos, además de subtexto y significado SFX cuando existan.
- Al seleccionar Manga Cleaner TXT, el diálogo fuerza y bloquea la opción Traducción; Original/Ambos y las notas solo quedan disponibles para TXT normal y Word.
- Manga Cleaner TXT sigue sincronizando el formato heredado con etiquetas `<translation>`, `Image N [archivo]` y líneas `-`; no agrega originales ni notas.
- PDF queda solo como botón visible desactivado, sin exportador implementado.
- Se agregó `python-docx==1.2.0` como dependencia del formato Word y se incluyeron sus módulos en la configuración de PyInstaller.
- Pendiente antes del release: validar interfaz/exportes en Windows, revisar localización de las etiquetas nuevas y comprobar el paquete DOCX en el ejecutable. No se ejecutaron pruebas ni compilación durante esta implementación.

### Ajustes tras prueba de exportación — 6 de diciembre de 2026

- El aviso de lote ya no indica usar el botón retirado «Guardar todo en .TXT»; muestra el estado localizado de páginas completadas y el conteo.
- Al elegir Manga Cleaner, se desmarcan los toggles de subtexto y significado SFX además de bloquearlos.
- TXT normal y DOCX ahora incluyen las notas elegidas también al exportar solo Traducción. Manga Cleaner sigue excluyéndolas.
- Word requiere `python-docx==1.2.0` y `lxml==6.2.1`; `typing_extensions==4.16.0` ya está fijado en requirements. Si aparece `No module named 'docx'`, instalar esos paquetes en el `venv` activo.

### Ajustes de interfaz y configuración — 6 de diciembre de 2026

- Los controles de carpeta de series y guion Manga Cleaner se trasladaron del panel principal al diálogo **Exportar texto** para liberar espacio en el traductor.
- La carpeta base inicial sigue siendo `translations/` junto al ejecutable (o a la raíz del proyecto en desarrollo). Se puede elegir otra y la ruta se guarda en `cache/ui_settings.json` bajo `translations_root`.
- `cache/prompt_options.json` ahora separa las opciones bajo `translation` y `extraction`. El formato plano anterior se migra al abrirse, conservando sus valores para ambos modos en las opciones compartidas.
- Al configurar el modo de extracción, la pestaña de reglas de usuario queda deshabilitada porque esas reglas solo aplican al prompt de traducción.
- Falta verificar visualmente el traslado/reparentado del panel de guion al abrir/cerrar el diálogo, cambio de carpeta, reinicio con ruta personalizada y persistencia independiente de opciones por modo.

### Simplificación del flujo Manga Cleaner — 6 de diciembre de 2026

- Se retiró la selección/carga de guiones existentes desde la interfaz y se eliminó el parser de importación asociado. La exportación ya no reutiliza ni sobrescribe silenciosamente un TXT seleccionado previamente.
- TXT normal, Word y Manga Cleaner usan el diálogo de guardado de Windows. La carpeta preferida empieza en `translations/` (o en la última carpeta elegida en Windows) y la elección se recuerda en `ui_settings.json`.
- Al elegir Manga Cleaner, **Exportar texto** muestra los campos de serie y capítulo con el nombre predictivo basado en la carpeta fuente y el primer número encontrado. El usuario puede editarlos antes de guardar.
- Se conserva la plantilla y sincronización de salida Manga Cleaner; el nombre de archivo mantiene el patrón `Serie - Chapter N.txt`.
- Pendiente de comprobar en la app: campos visibles solo al elegir Manga Cleaner, predicción frente a los casos de 1.6.0, confirmación nativa al sobrescribir, selección de carpeta de Windows y apertura siguiente en la última carpeta elegida.

### Destino unificado para todos los formatos — 6 de diciembre de 2026

- TXT Manga Cleaner, TXT normal y DOCX ahora comparten carpeta destino dentro de **Exportar texto**. El botón de carpeta abre el selector de carpetas y la elección queda guardada para próximas exportaciones.
- El nombre se construye dentro de la aplicación. TXT normal muestra `.txt`; Word cambia la vista previa a `.docx`; Manga Cleaner deriva el nombre de los campos de serie/capítulo.
- Guardar ya no abre el cuadro nativo de “Guardar como” cada vez. Si el destino existe, la aplicación pregunta antes de reemplazarlo y el valor predeterminado es No.
- PDF permanece desactivado.

### Metadatos compartidos de exportación — 6 de diciembre de 2026

- Los campos **Serie / carpeta del proyecto** y **Capítulo** ahora aparecen para Manga Cleaner, TXT normal y Word.
- La serie se predice desde el nombre de la carpeta importada; el capítulo usa el primer número que aparece en ese nombre, o `1` si no hay ninguno. Ambos campos se pueden editar.
- El nombre del archivo se deriva de esos campos para todos los formatos. La vista previa cambia entre `.txt` y `.docx` según el formato elegido.

### Exportar desde Modo Extraer texto — 6 de diciembre de 2026

- En Modo Extraer texto se ofrece **Texto extraído** como contenido único; Original/Traducción/Ambos y las opciones de notas quedan ocultas.
- Manga Cleaner se deshabilita porque requiere traducciones. TXT normal y Word exportan solo las transcripciones de `page_extraction_data`, aunque la sesión también conserve traducciones previas.
- En TXT normal y Word, los toggles de subtexto/significado quedan activables aunque el documento no tenga notas; solo se exportan las notas que realmente existan. Manga Cleaner los mantiene desactivados.

### Localización del diálogo de exportación — 6 de diciembre de 2026

- Se retiraron de `ExportDialog` las etiquetas y avisos fijos en español y se conectaron al sistema de localización de la interfaz.
- Se añadieron 26 claves traducidas para inglés, español, francés, indonesio, japonés, coreano, portugués brasileño, chino simplificado, chino tradicional y árabe. Incluye formato, contenido, destino, metadatos, opciones, vista previa, avisos y botones.
- **Pendiente de activación:** los catálogos modificados requieren aprobación y actualización de huellas con `python tools/check_locales.py --approve`. El comando solicita confirmar cada catálogo.
- Pendiente de verificación visual: abrir Exportar texto en cada idioma y revisar traducciones, ajuste de botones y textos largos.
- Se localizó también el botón **EXPORTAR TEXTO** del panel de recursos y su tooltip, que seguían escritos directamente en español. Ambos usan ahora claves de interfaz traducidas en los diez idiomas.

### Subtexto priorizado por USER RULES — Beta 4 — 7 de diciembre de 2026

- Se retiró la pestaña **Contexto del proyecto** y su almacenamiento por carpeta. Las instrucciones específicas ahora se escriben en la pestaña global **Reglas de usuario (tono y lore)**.
- Se añadió el toggle **Priorizar USER RULES para el subtexto**, subordinado a **Notas de tono (subtexto)**. Solo puede activarse cuando el toggle principal está activo; al apagar el principal, la opción subordinada también se apaga.
- La descripción del toggle recomienda añadir en USER RULES el título `SUBTEXT PRIORITY:` y explicar debajo qué debe priorizar la nota breve. El prompt busca ese título o uno claramente equivalente; si no lo encuentra, aplica la regla 6 normal.
- El esquema JSON no cambia: se conserva el mismo campo `subtext`; no se agrega otra propiedad ni cambia su tipo. Las tarjetas muestran una etiqueta localizada que indica cuándo la nota fue priorizada por USER RULES.
- La opción tiene valor predeterminado apagado y se guarda en las opciones del flujo de traducción. No se aplica al modo de extracción.

#### Revisión pendiente

- Comprobar en GUI que el toggle subordinado se deshabilite y se desmarque al apagar **Notas de tono (subtexto)**, y que ambos valores se guarden/restauren correctamente.
- Revisar la vista previa y el botón de copiar prompt: activado debe incluir la instrucción de prioridad; desactivado no debe incluirla.
- Confirmar en una respuesta real que el proveedor devuelve solo el campo subtext existente y que la tarjeta cambia su etiqueta al activar/desactivar la opción.
- Los catálogos de los diez idiomas recibieron tres claves del control y la etiqueta de tarjeta, además de la clave del aviso de reglas desactivadas en extracción. Falta aprobarlos y actualizar fingerprints mediante `python tools/check_locales.py --approve`; no editar el índice manualmente.
- No se ejecutó la aplicación ni se hicieron pruebas de interfaz en esta iteración.


### Historial de intentos a la API — Beta 4 — 7 de diciembre de 2026

- Se añadió un historial JSON legible separado del log de arranque y errores, en logs/api_requests_YYYYMMDD.json. Se activa desde **Config. API** y queda apagado por defecto.
- Con el historial activo se registra cada POST real de inferencia, incluidos los reintentos de Gemini y ambas rutas de Ollama. Los eventos api_request, api_response y request_complete se guardan como objetos indentados dentro de un array JSON. Cada objeto muestra una etiqueta NEW EVENT para identificarlo fácilmente.
- Una segunda opción, también apagada por defecto, añade eventos api_request/api_response por cada intento: texto del prompt de sistema/página antes del envío y cuerpo crudo devuelto por el proveedor después de la respuesta. La interfaz advierte que ese contenido puede ser privado.
- Los prompts se guardan como arreglos `system_prompt_lines` y `user_message_lines`; en el cuerpo de respuesta, cada texto multilínea también se representa como un arreglo de líneas. Así el JSON sigue siendo válido y los saltos se leen en renglones separados en el editor.
- Se añadió el ajuste **Incluir eventos API REQUEST**. Al desactivarlo, el historial omite tanto `api_request` como `request_complete` y conserva los eventos `api_response`, incluidos los errores de transporte; el envío a la API no cambia. El ajuste queda activado por defecto para mantener el comportamiento anterior.
- Las opciones del historial están localizadas en los diez idiomas. El nuevo control se habilita solo cuando el historial está activo, y su estado se guarda en `cache/ui_settings.json`.
- Corrección: al omitir `API REQUEST` también se omitía por error el vaciado del buffer; ahora el evento de cierre interno siempre fuerza la escritura de las respuestas pendientes, aunque `REQUEST COMPLETE` no se guarde.
- Los eventos ahora incluyen el nivel de Thinking configurado para Gemini. Si el proveedor informa `thought_tokens`, ese conteo también se adjunta al último `API RESPONSE`, incluso cuando se omiten los eventos de solicitud. No se guarda la cadena interna completa del modelo.
- Cuando Gemini informa `thoughtsTokenCount` mayor que cero y la captura detallada está activa, el evento `API RESPONSE` también incluye `thinking_summary_lines` si la respuesta trae partes marcadas `thought: true`. Es un resumen legible, no la cadena interna completa; si el proveedor no devuelve texto de resumen, el campo se omite.
- Se añadió compatibilidad al abrir historiales antiguos por líneas: se migran al array JSON legible y se conserva una copia del archivo anterior. Si el historial no se puede recuperar, se respalda antes de iniciar uno nuevo, evitando que un JSON ilegible bloquee futuras escrituras.
- Pendiente de comprobar con Gemini que el nivel y los tokens de Thinking aparecen en el evento `API RESPONSE` según los datos que reporte el proveedor.
- No se escriben claves, cabeceras de autorización, endpoint ni bytes/base64 de imagen. La respuesta cruda del proveedor solo se guarda si está activada la captura detallada. Las pruebas de conexión y consultas de modelos quedan fuera del historial.
- Si no se puede escribir el historial, la traducción continúa; el error se informa en el log normal sin incluir datos de la solicitud.

### Retención de logs e historial API — Beta 4 — 7 de diciembre de 2026

- El log operativo conserva archivos diarios `translate_session_YYYYMMDD.log` y elimina, al iniciar la aplicación, los diarios más antiguos para mantener como máximo cinco. La fecha queda visible en el nombre del archivo y las entradas conservan la hora.
- El historial de solicitudes API mantiene un máximo de cinco archivos JSON, cada uno de hasta 2 MiB. Cuando el archivo del día llega al límite, la aplicación continúa en partes numeradas `api_requests_YYYYMMDD_002.json`, etc.; los archivos de fechas anteriores se eliminan al superar el máximo global.
- Si un evento individual con captura detallada excede 2 MiB, se omite el contenido extenso (prompt/respuesta/resumen) y se conservan los metadatos del evento junto con el motivo de omisión.
- La retención solo afecta archivos con los nombres de log propios de la aplicación. No se modificó `cache/usage_history.json` ni su límite actual de 10.000 registros, porque alimenta el historial de uso y las estimaciones de gasto.

#### Revisión pendiente

- Confirmar en GUI que los tres ajustes se recuerdan al reiniciar, que las casillas subordinadas se habilitan solo con el historial activo y que al desmarcar API REQUEST quedan únicamente eventos API RESPONSE.
- Probar manualmente Gemini y Ollama local/nube, incluyendo un reintento por error de red, y revisar que el JSON quede legible, válido y con un objeto por evento.
- Comprobar que con la captura detallada desactivada no aparecen prompts; con ella activada, verificar que nunca aparecen claves, imagen codificada ni cuerpos de respuesta.
- Revisar expansión del diálogo de Config. API en resoluciones pequeñas y los textos localizados. Los diez catálogos necesitan la aprobación oficial y actualización de fingerprints mediante python tools/check_locales.py --approve; no editar locales/index.json manualmente.
- No se ejecutó la aplicación ni pruebas automatizadas en esta iteración.
