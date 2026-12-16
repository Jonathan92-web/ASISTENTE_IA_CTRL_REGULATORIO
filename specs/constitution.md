# Constitución del proyecto: Control Normativo Energético

> Principios no negociables. Toda spec, plan y tarea debe cumplirlos. Si un cambio los contradice, primero se enmienda este documento (ver "Gobernanza").

**Versión:** 1.5.0 · **Ratificada:** 2026-11-04 · **Última enmienda:** 2026-12-15

## Contexto

Aplicación web con IA que automatiza la búsqueda, el triage, el análisis inicial y el registro de normativa del sector energético colombiano (electricidad, gas combustible, hidrógeno y combustibles relacionados: petróleo, combustibles líquidos y biocombustibles), siguiendo el procedimiento interno de Control Normativo de la firma cliente. Reemplaza tanto el Excel mensual en SharePoint como el sitio estático de consulta en Netlify con una plataforma web dinámica, acumulativa y con trazabilidad normativa.

## Principios

### I. La IA propone, una persona decide
Ningún registro sale a la vista de consulta ejecutiva, al Excel, al boletín ni a un cliente sin estado `aprobado` por una persona. La IA solo pre-diligencia y nunca inventa relaciones normativas que no estén respaldadas por evidencia textual en la fuente.

### II. Recall antes que precisión en el triage
Perder una norma relevante cuesta más que revisar una de sobra. Ante la duda, la decisión de triage es `dudoso` y el documento pasa a `pendiente_revision` (igual que si el análisis estima relevancia `ninguna`). Nada se borra: lo descartado conserva categoría y motivo, y es restaurable.

### III. Fidelidad a la metodología de la firma
La taxonomía (Servicio, Actividad, Tipo de Norma, Tipo de Documento, Efectos), las columnas del registro y las reglas de "qué no registrar" provienen de la guía de Control Normativo de la firma y de las listas desplegables de su Excel vigente. Cuando la guía y el Excel difieren, manda la práctica del Excel mientras el cliente no indique lo contrario, y la diferencia se documenta. No se inventan categorías; los cambios se acuerdan con el cliente.

### IV. Trazabilidad total
Toda invocación de IA (triage, análisis o redacción) guarda etapa, modelo, versión de prompt, tokens y costo en un registro inmutable. La salida de la IA se mantiene separada de lo que edita la persona; la diferencia entre ambas es una métrica de calidad.

### V. Fuentes con respeto
Se respetan `robots.txt` y términos de uso, con User-Agent identificado, límite de velocidad y reintentos con espera creciente. No se automatiza el acceso a servicios con licencia (p. ej. Notinet, LexBase); para esos casos existe la carga manual. De las compilaciones editoriales elaboradas por terceros (p. ej. las notas de vigencia y concordancias de la Secretaría del Senado) solo se guardan metadatos y el enlace, nunca su contenido.

### VI. Idempotencia y recuperación
Reprocesar nunca duplica. Cada corrida de captura procesa todo lo posterior a la última corrida exitosa, no una ventana fija, porque las ejecuciones programadas pueden retrasarse o perderse. Nunca corren dos corridas de scraping a la vez: el disparador programado y el manual respetan el mismo bloqueo (sin bloquear cargas manuales de archivos).

### VII. Simplicidad y costo mínimo
Stack ligero en un solo lenguaje (Python), sin servidores permanentes propios y sin servicios nuevos sin un registro de decisión en `plan.md`. El costo operativo total debe mantenerse dentro del rango acordado con el cliente (≤ 200.000 COP/mes), protegido además por un cortacircuitos de gasto en la capa de IA.

### VIII. Seguridad y propiedad del cliente
Las cuentas (base de datos, hosting, API de IA) están a nombre del cliente. Los secretos nunca van al repositorio. Acceso solo por invitación, RLS en todas las tablas, repositorio privado y límite de gasto mensual en la API de IA (alerta en la nube más cortacircuitos en el código). La clave `service_role` de la base de datos se confina al módulo de pipeline; el código de la interfaz usa la sesión de cada usuario para respetar RLS. Los documentos y borradores de la firma solo se envían a un servicio de IA bajo un plan de pago con condiciones que impidan entrenar modelos con ellos; el nivel gratuito se usa solo con documentos públicos de prueba.

### IX. Pruebas antes de confiar
Los scrapers se prueban contra HTML guardado (fixtures) más un test canario en vivo. Ningún prompt ni cambio de modelo pasa a producción sin una evaluación sobre meses históricos reales con métricas registradas.

### X. Especificación primero
Un cambio de comportamiento se escribe primero en `spec.md`. Lo marcado `[NEEDS CLARIFICATION]` sin valor por defecto provisional aprobado no se implementa hasta resolverse. El código sin tarea en `tasks.md` no se escribe.

### XI. Monolito modular
La lógica de negocio vive en un único paquete Python sin dependencia de la interfaz. La interfaz web, los jobs programados y la línea de comandos son capas delgadas que llaman al mismo núcleo, de modo que una corrida produce el mismo resultado sin importar quién la dispare.

### XII. IA reemplazable
El proveedor y el modelo de IA se usan detrás de una interfaz propia y se configuran por variables de entorno; ningún identificador de modelo va en el código. Los proveedores retiran modelos con frecuencia, y cambiar de modelo debe ser una decisión de configuración validada por la evaluación (principio IX).

## Restricciones tecnológicas vigentes

Ver `plan.md`. Cambiar una pieza del stack exige actualizar allí la decisión correspondiente y justificarla con los principios VII, VIII y XII.

## Gobernanza

- Las enmiendas se hacen por commit en este archivo, con número de versión (semver) y motivo.
- Cada `plan.md` incluye una tabla "Verificación de la constitución" que lo contrasta con estos principios.
- Las violaciones justificadas se registran en la sección "Complejidad aceptada" del plan, con la alternativa más simple descartada y por qué.

## Historial de enmiendas

| Versión | Fecha | Motivo |
|---|---|---|
| 1.3.0 | 2026-11-23 | Rutas verificadas, derechos de autor de fuentes (V) |
| 1.5.0 | 2026-12-15 | Reemplazo integral de Excel + sitio estático Netlify (Opción A); prohibición explícita de inventar relaciones normativas sin cita textual (Principio I) |
| 1.4.0 | 2026-12-09 | Inclusión de combustibles relacionados en Contexto; trazabilidad por etapa (IV); precisión de bloqueo de scraping vs carga manual (VI); cortacircuitos de gasto en IA (VII, VIII); claridad de `[NEEDS CLARIFICATION]` con defaults provisionales (X) |
