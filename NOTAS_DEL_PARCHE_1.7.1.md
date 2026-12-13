# Manga Translate Studio 1.7.1 — Notas del parche

## Conexión con proveedores y perfiles

- Se implementó OpenRouter para descubrir modelos con entrada de imagen y enviar solicitudes multimodales. La autenticación, el ritmo común, los reintentos, el registro opcional y el uso informado por el proveedor se integran con el flujo existente.
- El selector de proveedores coloca OpenRouter junto a Google Gemini y Ollama, separado de las integraciones que todavía no están disponibles.
- El selector de modelos conserva los identificadores completos, filtra catálogos grandes mientras se escribe y no permite editar manualmente el identificador. Se respetan los sufijos de las variantes seleccionadas; la aplicación no cambia silenciosamente a otro modelo.
- OpenRouter mantiene visible el control **Activado/Desactivado** y envía `reasoning.enabled: true` o `false`. Al activarlo, el nivel queda a cargo del modelo o del servicio. La tarjeta superior refleja la opción enviada, no confirma qué procesamiento hizo el proveedor ni si habrá un resumen visible.
- Los perfiles permiten añadir, renombrar y eliminar conexiones. Añadir y renombrar piden el nombre en un diálogo, y la interfaz indica claramente la acción de renombrar.
- Los catálogos de modelos se guardan una sola vez por proveedor en `model_catalogs`, fuera de los perfiles. Ollama separa los catálogos local y cloud; al cambiar de modo muestra el catálogo correspondiente y no mezcla el modelo seleccionado del otro modo. Cada perfil conserva sus credenciales y selecciones de modelo por modo.
- La configuración existente migra las listas duplicadas al catálogo compartido al iniciar y elimina las copias antiguas de los perfiles. Las listas se pueden volver a cargar con **Probar conexión y cargar modelos**.
- Se compactó la ventana de configuración de API. El selector conserva nombres largos de modelos y el filtro no despliega la lista sobre los demás controles.

## Razonamiento y ayuda

- Se añadió **🧠 Ver razonamiento** junto a las entidades. El botón aparece para la página activa cuando un proveedor devuelve texto de razonamiento o un resumen explícito. La vista es de solo lectura y el contenido se conserva en memoria durante el proyecto, sin agregarse al JSON de traducción ni al historial de uso.
- Gemini, Ollama y OpenRouter muestran únicamente el texto que su API devuelve de forma explícita; la aplicación no reconstruye razonamiento interno. La disponibilidad del resumen y las métricas de tokens depende del proveedor y del modelo.
- Ollama ofrece **Activado** y **Desactivado** para los modelos compatibles. Activado deja el esfuerzo en el valor predeterminado del modelo; Desactivado pide omitir el razonamiento cuando el modelo lo permite. Las opciones de compatibilidad se consultan en la metadata de Ollama. Se retiró la antigua nota de interfaz sobre «Usar el predeterminado del modelo» y los niveles forzados se migran a Activado.
- La guía integrada incluye la sección **Conexión API**, con enlaces para obtener claves de Gemini, Ollama Cloud y OpenRouter, explicación del uso de las claves y requisitos para ejecutar Ollama local.
- La ayuda explica que OpenRouter enruta solicitudes a distintos proveedores y que la ausencia de metadata no demuestra si se usó razonamiento. También diferencia Ollama Cloud, que ejecuta modelos abiertos en servidores de Ollama y expone metadata del modelo.
- La ayuda de estado de página usa los iconos SVG del proyecto. Se amplió el espacio del encabezado para el identificador de modelo y se conservó el estado operativo; **Listo** indica que hay credenciales configuradas, mientras la conexión se comprueba al probarla o enviar una solicitud.

## Historial de uso y solicitudes

- Se retiraron las tablas de precios, las tarifas editables, las importaciones y exportaciones de precios y todos los cálculos de costo. Mantener cifras fiables requería revisiones frecuentes entre proveedores, modelos, endpoints y servicios ascendentes, y podía mostrar estimaciones inexactas.
- El historial conserva fecha, proveedor, perfil, modelo, intentos y métricas de entrada, salida, razonamiento y caché cuando el proveedor las informa. No inventa métricas ausentes y mantiene los 5.000 registros más recientes.
- Se migran los datos de uso existentes y se eliminan campos de costo heredados. El contador RPD de Gemini se guarda en `cache/gemini_rpd.json`, separado del historial.
- Los tres controles de registro de solicitudes se consolidaron en una sola opción de historial completo, desactivada por defecto en instalaciones nuevas. Los registros pueden incluir texto privado de páginas; no guardan bytes de imágenes ni claves API.
- La preferencia anterior solo se activa automáticamente si las tres opciones de registro previas estaban habilitadas explícitamente. Se retiraron las etiquetas de los controles reemplazados.
- La ventana de historial de uso identifica el perfil de conexión y separa intentos de las traducciones completadas.

## Extracción, traducción y localización

- Las opciones de **Reglas → Opciones de extracción** controlan qué categorías pide la aplicación. Si no hay texto de las categorías habilitadas, `{"bubbles": []}` es una respuesta válida y la página aparece como silenciosa.
- La comparación con 1.7.0 no encontró cambios en el envío de imágenes ni en la construcción del prompt relacionados con el visor de razonamiento. El caso revisado se debió a la opción local `translation.narration: false`; al habilitar narración, volvió a detectarse el texto.
- Se actualizaron los diez idiomas para la ayuda, los controles de razonamiento, el historial de solicitudes, los perfiles y los cambios de interfaz. Se retiraron las llaves obsoletas de la opción predeterminada antigua de Ollama y se conservaron las llaves de niveles que Gemini aún utiliza.
- Se conservaron las llaves de los mensajes de idioma no verificado que utiliza la ventana inicial. Se actualizaron las huellas de origen y de catálogo en `locales/index.json`.
- `CONTRIBUTING.md` documenta el contrato para integrar resúmenes de razonamiento: asignar solo el texto explícito del proveedor a `TranslationResult.thinking_summary`, separado del JSON de traducción, y no fallar si no hay resumen disponible.

## Pruebas manuales registradas

- OpenRouter completó solicitudes reales de visión y el control Activado/Desactivado funcionó con un modelo NVIDIA Nemotron gratuito.
- Ollama local procesó una página con Gemma 4B; la prueba con razonamiento desactivado fue rápida. Gemma 12B tardó considerablemente más, especialmente con razonamiento activado.
- DeepSeek se probó a través de Ollama Cloud, no en el equipo local. Los resultados de razonamiento dependen de lo que devuelva cada modelo y servicio.
- Estas pruebas cubren los flujos probados manualmente; no sustituyen la matriz de errores ni la validación del ejecutable empaquetado pendiente para la siguiente versión.

## Cambios de la interfaz de configuración de API

- Se retiró la nota antigua de Ollama sobre dejar el nivel predeterminado. Se eliminaron de los diez catálogos las llaves obsoletas asociadas a esa opción; se mantuvieron los niveles dinámicos de Gemini y los mensajes de idioma no verificado de la ventana inicial.
- Se rediseñó la fila de perfiles para evitar campos duplicados permanentes. La ventana es más compacta y los catálogos compartidos reducen la repetición de cientos de modelos en `api_config.json`.
