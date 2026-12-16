# Manga Translate Studio 1.7.2

## Controles de las subventanas

- `APISettingsDialog` y `ExportDialog` usan `NonMaximizableDialog`. En Windows, al mostrar el diálogo se comprueba el estilo de su ventana nativa, se retira `WS_MAXIMIZEBOX` cuando está presente y se actualiza el marco con `SWP_FRAMECHANGED`. Los controles de Qt por sí solos permitían maximizar en Windows. La corrección conserva minimizar, cerrar y el redimensionamiento manual.
- `RulesDialog` conserva la posibilidad de maximizar. El evento `QTabWidget.currentChanged` sincroniza la visibilidad de «Copiar al portapapeles» desde la apertura del diálogo. El botón aparece únicamente en «Prompt del sistema (solo lectura)» y se oculta en «Opciones de extracción» y «Reglas de usuario (tono y lore)».
- La acción de copiar comprueba la pestaña activa antes de enviar al portapapeles el texto exacto de la vista previa. El aviso de confirmación se oculta al salir de la pestaña del prompt.

## Almacenamiento del contador diario de Gemini

- `cache/api_config.json` guarda el límite, las solicitudes consumidas y la fecha de Gemini en `gemini_rpd[perfil][modelo]`. El consumo vuelve a cero al cambiar el día en la hora del Pacífico y conserva el límite configurado en el nuevo formato.
- El gestor de credenciales coordina las escrituras del contador y la configuración mediante un bloqueo compartido y reemplazo atómico. El diálogo de API solo guarda los campos RPD que se editaron para conservar el consumo registrado durante la sesión.
- La aplicación deja de leer y crear `gemini_rpd.json`. Los límites y el consumo del formato anterior empiezan en cero. El historial de solicitudes y tokens mantiene su almacenamiento independiente.

## Indicadores de reglas activas

- El encabezado incorpora un cuadro independiente del RPD de Gemini. Muestra de izquierda a derecha los indicadores de texto vertical, efectos de sonido, modo R19 y subtexto. Los indicadores inactivos no ocupan espacio y el cuadro se oculta cuando la lista queda vacía.
- Los cinco SVG de reglas se cargan mediante `IconProvider` a 16 píxeles de alto. La placa adulta **R18/19** usa `notification_r18_19_adult.svg` y mide 36 píxeles de ancho para que se lean ambas clasificaciones. El icono de subtexto con lápiz aparece cuando la prioridad personalizada está activa y contiene texto.
- Los indicadores se actualizan al abrir el panel, cambiar entre traducción y extracción o guardar las reglas. Sus textos de ayuda y nombres accesibles reutilizan los títulos localizados en los diez idiomas.

## Aviso para Anthropic (Claude)

- Se añadió un indicador independiente con un triángulo amarillo y rojo al seleccionar Anthropic en la configuración de API. El encabezado también lo muestra cuando Anthropic es el proveedor activo. La opacidad alterna durante 60 segundos y luego el icono queda fijo. Al cambiar de proveedor, el cuadro se oculta y se detienen los temporizadores.
- El tooltip advierte sobre las tarifas de modelos de gama alta y el envío de contenido sexual explícito R18/R19 (adulto).
- El aviso también aparece al seleccionar la integración no disponible en el diálogo. En esa vista se oculta el mensaje RPD que corresponde solo a Gemini.
- Se retiró el permiso temporal de guardado de Claude. La selección sigue mostrando el aviso en Configuración de API y **Save** se deshabilita mientras el proveedor esté marcado como no disponible.
- El cuadro, el SVG y la animación se pueden reutilizar con un identificador de motivo y un mensaje localizado. **Ayuda → Estado de página** muestra un ejemplo animado y otro fijo. La demostración animada empieza al abrir la pestaña y se detiene al salir.
- El controlador de lotes pausa la cola tras un resultado `SAFETY_BLOCKED` de Anthropic si quedan páginas por enviar. La confirmación ofrece continuar con las pendientes o detener el lote, con **No** como opción predeterminada. La página rechazada conserva su estado y se omite al continuar.

## Nombre del modo de vocalizaciones

- La opción de Reglas y su tooltip del encabezado ahora indican **R18/R19 (adulto)** en español y **R18/R19 (adult)** en inglés. El encabezado del bloque del prompt usa **R18/R19 MODE (ADULT CONTENT)**. La clave interna `r19_mode` conserva las preferencias guardadas.
- Con el modo activo, el prompt usa el contexto para distinguir risas de respiraciones, suspiros y otras vocalizaciones, y aplica las convenciones del idioma de destino. Solo el par inglés → español recibe el ejemplo de `ha` y `ja`.

## Prioridad del subtexto y reglas de usuario

- La pestaña **Prioridad del subtexto**, junto a **Reglas de usuario**, se habilita cuando están activadas las notas de tono y la personalización. El editor ocupa aproximadamente la mitad de la altura disponible, comparte el fondo negro de **Reglas de usuario** y guarda el texto en `cache/prompt_options.json`.
- El generador conserva la regla 6 predeterminada cuando la prioridad está vacía. Con una prioridad activa, la regla 6 remite a `[SUBTEXT USER]`. Ese bloque aparece después de las opciones de extracción y conserva los saltos de línea. El icono con lápiz usa esa misma condición. Si se desactiva el subtexto, la regla 6 pide omitirlo y se excluye el campo JSON.
- **Reglas de usuario** incluye una guía localizada sobre glosario, contexto, pronombres, estilo y notas de efectos de sonido. La guía se ajusta al ancho de la ventana.
- Si ya se usaba un encabezado `SUBTEXT PRIORITY:` en las reglas de usuario, mueve ese texto al campo dedicado para que se aplique en la regla 6.
- **Habilitar reglas de usuario** controla la inclusión de la regla 10 y del bloque `USER RULES`. Empieza desactivada en una instalación nueva y se guarda como un booleano en `translation.user_rules_enabled` de `cache/prompt_options.json`. El valor guardado tiene prioridad sobre el predeterminado. Al apagar la opción se conserva el contenido guardado. Las instrucciones de línea única y puntuación de continuidad pasan a ser las reglas 8 y 9. La prioridad del subtexto conserva su control independiente.
- El cuadro negro del encabezado incluye el icono `notification_user_rules.svg` cuando las **Reglas de usuario** están habilitadas y tienen texto. Comparte la condición que usa el generador del prompt y reutiliza el título de la pestaña como tooltip y nombre accesible en los diez idiomas.

## Estimación de tokens

- Sin una página seleccionada, el contador estima solo el prompt del sistema y muestra cero tokens de imagen. Con una página, incluye el prompt del sistema y el mensaje de esa página. La estimación visual usa las dimensiones del JPEG preparado para el envío.
- El cálculo previo sigue siendo una aproximación local. La aplicación muestra el consumo real después de la respuesta cuando el proveedor lo informa.

## Conexión de Ollama en el encabezado

- El encabezado muestra `Ollama (Local)` u `Ollama (Cloud)` según el modo del perfil activo. La etiqueta usa el valor `lan_mode` de la configuración al iniciar y se actualiza al guardar en Config. API.

## Auditoría de localización

- Se completaron en los diez idiomas el tooltip de Claude, los ejemplos y la explicación del triángulo de advertencia y la confirmación al pausar un lote por un rechazo. El comprobador de catálogos vuelve a exigir esas claves para todos los idiomas.
- Se añadió `widgets.state_extracted` para recuperar la etiqueta de una página extraída al detener un lote. Se eliminó `translator.est_tokens_1_450_text_330`, el texto inicial fijo del contador que ahora se calcula al abrir la aplicación.
- Se actualizó el nombre R18/R19 (adulto) en Reglas y Ayuda. La sección de proveedores de Ayuda identifica a OpenRouter como disponible junto con Gemini y Ollama.

## Formatos de exportación

- **Exportar texto** ofrece TXT normal, TXT (Manga Cleaner) y Word (.docx). Se retiraron la opción deshabilitada de PDF, su aviso, la rama sin implementación del controlador y sus dos claves de localización en los diez idiomas.
- Se retiró PDF del roadmap de la 1.7.2 y se actualizó la sección de exportación en Ayuda.

## Ayuda sobre razonamiento y uso

- Se explica en los diez idiomas que **RPD** significa *Requests per Day* (solicitudes por día). La nota de **Ver razonamiento** distingue los resúmenes de modelos propietarios del texto de razonamiento en bruto que pueden devolver algunos modelos abiertos cuando el proveedor lo permite.

## AUDITORÍA DE CÓDIGO FUENTE

- Se retiraron `ROADMAP_NEXT_VERSION_1.7.2.md` al cerrar la versión y `TECHNICAL_AUDIT_1.7.0.md` por corresponder a una versión anterior.
- Se eliminaron un estado de desplazamiento que nunca se leía, imports sin uso y funciones sin llamadores para actualizar credenciales, sincronizar guiones en disco, consultar capacidades de OpenRouter, comprobar el catálogo de inglés y localizar etiquetas por identificador. Se retiró también el alias de inicialización de directorios y se actualizó la guía de localización para usar `tr()`. Los métodos del selector de idioma quedaron juntos y fuera del flujo de lotes.
- La traducción individual y por lotes ejecuta una solicitud por hilo. Los controladores esperan a que termine y liberan el trabajador al recibir el resultado o el error. Reanudar un lote respeta la solicitud activa y cancelar conserva las páginas pendientes aunque se pulse el botón dos veces.
- Los perfiles y catálogos se guardan juntos y se publican en memoria tras escribir el archivo. La migración recupera las listas antiguas de Ollama local y nube, omite perfiles malformados y conserva los contadores RPD con el bloqueo compartido. Configuración de API muestra el fallo de guardado y mantiene abierto el diálogo. Las preferencias de historial se escriben juntas.
- Los errores de consulta de modelos vuelven al diálogo para rehabilitar sus controles, y el trabajador libera las credenciales de la consulta. Al limpiar la selección de Ollama se invalidan las capacidades de razonamiento pendientes. Un fallo al escribir el historial de uso permite conservar la traducción y actualizar el RPD de Gemini cuando su almacenamiento está disponible.
- El RPD local de Gemini suma cada respuesta HTTP de `generateContent`, incluidos los errores y los reintentos que reciben respuesta. Los fallos de red sin respuesta y los errores locales quedan fuera del RPD. El historial de uso conserva el número de intentos.
- Las exportaciones TXT, Word y Manga Cleaner escriben primero un archivo temporal y sustituyen el destino después de completar la escritura. El diálogo reutiliza la confirmación de reemplazo y selecciona **Original** cuando solo hay transcripción.
- Importar otra carpeta y reiniciar comparten la limpieza de tarjetas, resultados, razonamiento y uso de tokens. Al importar se limpia el visor, se reinicia el estado mostrado y se omiten las carpetas con extensión de imagen. Las páginas extraídas conservan el icono de lista al restaurar su estado.
- Se compilaron los 41 archivos Python y se validaron los diez catálogos. Las pruebas de Qt fuera de pantalla usaron respuestas de proveedores simuladas y archivos temporales para comprobar lotes, traducción individual, perfiles, RPD, exportaciones y cambios de proyecto.
