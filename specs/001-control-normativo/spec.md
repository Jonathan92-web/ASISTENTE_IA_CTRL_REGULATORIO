# Especificación: Control Normativo y Regulatorio Energético asistido por IA

**Feature:** `001-control-normativo` · **Estado:** Borrador v6.0 · **Fecha:** 2026-12-15
**Cliente:** Viable Consultores (firma de consultoría legal del sector energético; contacto: Fabian Martinez)
**Fuentes de verdad:** (1) Guía "Capacitación Control y Análisis Normativo" (16-mar-2026), (2) Propuesta Comercial, (3) documento de stack tecnológico (de él se toman los tres disparadores, el origen de captura y las pestañas de destino), (4) el Registro de Control Normativo de octubre de 2026 (Excel) y tres boletines de ejemplo (de ellos se toman las listas de valores, las seis pestañas, el seguimiento de proyectos de ley y la estructura del boletín), (5) la lista de rutas de consulta entregada por el cliente (17 rutas, 19 direcciones, 9 sitios), verificada el 23-nov-2026 (ver `research.md` §1), (6) el Instructivo y la plataforma estática de consulta en Netlify del cliente (corte diciembre de 2026, `VC_Instructivo Control Normativo_B_26.12.03.docx`), de donde se incorporan el flujo funcional de consulta, trazabilidad, tablero legislativo y proyección de Balance Normativo Anual 2027 (la identidad visual se rige por `DESIGN.md` del repositorio).

> Este documento describe **qué** debe hacer el sistema y **por qué**. No define tecnología; eso vive en `plan.md`.

---

## 1. Problema y objetivo

El equipo de la firma hace Control Normativo a mano: busca normas en las páginas de varias entidades, las analiza, las registra en un Excel mensual en SharePoint y luego actualiza manualmente un archivo HTML estático en Netlify en cada corte (reemplazando el corte anterior y perdiendo el histórico acumulado). Es lento, repetitivo y consume el tiempo que debería ir al análisis profundo y a los productos finales (notas de prensa, artículos, boletines y balance anual).

**Objetivo:** automatizar la búsqueda, el filtro, el análisis inicial y el pre-registro de la normativa, dejando a las personas la revisión, la aprobación y el análisis profundo.

**Pasos del procedimiento actual y cobertura:**

| Paso del procedimiento | Cobertura |
|---|---|
| 1. Tiempo (horas semanales del equipo) | Fuera del sistema |
| 2. Búsqueda | Automatizada |
| 3. Análisis inicial (propósito, motivación, efectos, acciones, relevancia) | Automatizado, con revisión humana |
| 4. Registro (columnas del Excel) | Pre-diligenciado, aprobado por humano |
| 5. Análisis profundo y producto final | Humano; el sistema marca candidatos, exporta insumos y genera borradores |

## 2. Usuarios

| Rol | Descripción |
|---|---|
| **Analista** | Miembro del equipo. Revisa, edita, re-analiza, aprueba o rechaza registros; exporta. Se identifica por sus iniciales. |
| **Director/a (revisor)** | Revisa el trabajo de los analistas, deja comentarios con menciones y firma los boletines (en los ejemplos, el boletín indica quién lo elabora y quién lo dirige). |
| **Administrador** | Todo lo del analista, más gestión de usuarios y de fuentes. |

## 3. Alcance

**Dentro (Opción A — Plataforma unificada que reemplaza Excel y Netlify):** captura desde las fuentes oficiales listadas en `research.md` con tres disparadores (programado, manual y carga directa); triage; análisis inicial, re-análisis y extracción de relaciones normativas con cita textual; panel operativo de revisión y aprobación; **módulo de consulta ejecutiva en vivo** (Inicio/Dashboard, Inventario normativo, Proyectos regulatorios, Proyectos de ley en Kanban/tabla, Actos particulares, búsqueda global y ficha lateral sin perder filtros); **Seguimiento y Trazabilidad Normativa**; **acumulación histórica de cortes y Balance Normativo Anual**; exportación al formato `.xlsx` vigente; borradores de boletín, nota de prensa y artículo; carga manual de PDF/Word; monitoreo de fuentes. El diseño visual de toda la interfaz sigue exclusivamente `DESIGN.md`.

**Fuera (en esta versión):** análisis profundo automatizado; la versión final de notas de prensa, artículos y boletines (el sistema solo genera borradores); acceso automatizado a servicios con licencia (Notinet, LexBase); notificaciones a clientes finales de la firma; aplicación móvil.

> **Gestión de entregas (MVP incremental):** Se arranca con un **MVP vertical** sobre **CREG (Croma API + respaldo Scrapling) e Imprenta Nacional (Croma API)** más carga manual, cubriendo captura → triage → IA + relaciones → revisión/aprobación → consulta ejecutiva base + trazabilidad → exportación Excel. A continuación se suman las demás URLs una por una, luego tablero Kanban de proyectos de ley (US10), Balance Anual (US12) y borradores Word (US8) (ver `plan.md` §13).

## 4. Historias de usuario

### US1 (P1): Captura automática de normas
Como analista quiero que el sistema encuentre por mí las normas y proyectos nuevos en las páginas de las entidades, para no revisar 17 rutas a mano.

**Escenarios**
1. *Dado* que una fuente publicó una resolución nueva, *cuando* corre la captura, *entonces* aparece un documento nuevo con entidad, tipo de norma, número, objeto, fechas y URL de ubicación.
2. *Dado* que ya capturé un documento, *cuando* la captura corre de nuevo, *entonces* no se crea un duplicado.
3. *Dado* que un proyecto en consulta se actualiza (nueva versión o anexos), *cuando* corre la captura, *entonces* el documento se marca como modificado y vuelve a analizarse.
4. *Dado* que una corrida programada no se ejecutó, *cuando* corre la siguiente, *entonces* recupera todo lo publicado desde la última corrida exitosa.
5. *Dado* que es lunes a las 6:00 a.m. (hora de Colombia) —o día hábil según C12—, *cuando* corre la captura programada, *entonces* el equipo encuentra a primera hora los registros ya pre-analizados.
6. (P3) *Dado* que una entidad movió un documento y la ruta ya no lo muestra, *cuando* corre la captura, *entonces* el sistema intenta ubicarlo mediante búsqueda web de respaldo y lo deja marcado para verificación.

### US2 (P1): Triage con motivo y auditoría
Como analista quiero que la IA descarte lo que el procedimiento manda no registrar, y que me muestre por qué, para confiar en el filtro.

**Escenarios**
1. *Dado* un acto que ordena giros, pagos o abonos de dinero, *cuando* se hace el triage, *entonces* queda `descartado` con categoría `giro_pago` y un motivo en texto.
2. *Dado* un acto sobre asuntos administrativos de la entidad (nombramientos, asuntos laborales), *entonces* queda `descartado` con la categoría `administrativo_entidad`.
2b. *Dado* un acto que resuelve la solicitud de una empresa en particular (p. ej. aprobar el mercado relevante de distribución de gas de un municipio), *entonces* NO se descarta: se marca `acto_particular = true` y pasa a revisión en la pestaña Actos Adm. Particulares, porque la firma los registra allí aunque la guía diga no registrarlos en las pestañas generales (C16).
3. *Dado* un documento meramente informativo sin relevancia (p. ej. una ventana de mantenimiento o un indicador periódico del Gestor del Mercado), *entonces* queda `descartado` como `informativo`.
3b. *Dado* un documento fuera del alcance sectorial (p. ej. regalías de minerales, distritos mineros o asuntos ambientales sin relación con energía), *entonces* queda `descartado` como `fuera_de_alcance`.
4. *Dado* un documento donde la IA no está segura, *entonces* NO se descarta: pasa a revisión humana como `dudoso`.
5. *Dado* un documento descartado, *cuando* el analista lo restaura, *entonces* entra al flujo de análisis y revisión.

### US3 (P1): Análisis inicial y highlights pre-diligenciados
Como analista quiero recibir el registro ya analizado, para dedicarme a verificar y no a redactar desde cero.

**Escenarios**
1. *Dado* un documento relevante o dudoso, *cuando* se analiza, *entonces* el sistema propone: propósito (qué busca), motivación (por qué se emite), Servicio, Actividad, Efecto, normas afectadas, acciones, relevancia y Highlights.
2. *Dado* que existen considerandos, documento base o memoria justificativa, *entonces* el análisis los usa primero para entender alcance y razones.
3. *Dado* un proyecto para consulta, *entonces* las acciones incluyen las fechas para presentar comentarios; *dado* una norma definitiva, *entonces* incluyen los plazos de cumplimiento; y en ambos casos los eventos de socialización que se mencionen.
4. *Dado* que la norma modifica, adiciona o deroga otra, *entonces* el Efecto registra uno de Modifica, Adiciona, Deroga o Ninguno (el predominante, como hace hoy el equipo cuando una norma modifica y adiciona a la vez) y se listan las normas afectadas.
5. Los Highlights siguen la guía de **1 a 5 ideas** (admitiendo formatos reales del equipo: párrafo narrativo sin etiqueta, ideas con etiqueta corta `t` y texto `x`, sub-viñetas anidadas `sub[]`, y casos excepcionales con más de 5 ideas en proyectos complejos como reformas tributarias), conservando `highlights_raw`.
6. El Objeto se redacta en infinitivo a partir del epígrafe oficial ("Por la cual se establece…" pasa a "Establecer…"); en los proyectos de ley se conserva el título oficial.
7. Servicio, Actividad y Efecto son un solo valor de sus listas. Combustibles líquidos no se clasifica como gas natural (observación de revisión del Excel de octubre).
8. *Dado* que durante el análisis la IA clasifica `relevancia = 'ninguna'`, *entonces* el documento NO se descarta silenciosamente: pasa a `pendiente_revision` con un aviso visible ("IA sugirió relevancia: Ninguna") para que la persona confirme si lo rechaza/descarta o lo aprueba.

### US4 (P1): Revisión y aprobación en el panel
Como analista quiero revisar, corregir y aprobar cada registro en una pantalla, para reemplazar el Excel.

**Escenarios**
1. *Dado* un registro pendiente, *cuando* lo abro, *entonces* veo todos los campos propuestos por la IA (incluidos propósito, motivación, normas afectadas y si es acto particular), el enlace a la ubicación del documento (o al archivo cargado), y puedo editar cualquier campo.
2. *Cuando* apruebo, *entonces* el registro queda `aprobado` y mis iniciales quedan como "Persona a cargo".
3. *Cuando* edito un campo, *entonces* el sistema conserva el valor original de la IA y el valor final, y recalcula en vivo `alerta_desfase_fechas`, limpieza de URL y advertencias de calidad.
4. *Cuando* marco un registro como producto final, *entonces* aparece como candidato para boletines, notas o artículos.
5. Puedo navegar los registros en **módulos ejecutivos de consulta** (Inicio con KPIs, 13 energéticos agrupados en 4 bloques y pulso diario; Inventario normativo; Proyectos regulatorios; Proyectos de ley en Kanban/tabla; Actos particulares; Trazabilidad) y también filtrarlos por las pestañas del Excel (**Todos, Energía, Gas, Proyectos, Actos Adm. Particulares, Proyectos de Ley**). Al abrir la ficha lateral de un registro y cerrarla (o pasar al anterior/siguiente), los filtros activos se conservan.
6. Antes de aprobar, el sistema me advierte de duplicados, de un número que no coincide con el de la URL o el título, y de campos vacíos.
7. *Dado* un documento no aprobado, *cuando* solicito "Re-analizar con IA", *entonces* el sistema genera una nueva versión inmutable en `analisis_ia` y actualiza la propuesta en revisión sin sobrescribir registros ya aprobados.
8. (P3) Puedo dejar comentarios en un registro mencionando a una persona, y el director o directora puede responder y resolverlos.

### US5 (P2): Exportar al formato del Excel actual
Como analista quiero exportar los registros aprobados de un mes con las mismas pestañas y columnas, para entregar o archivar como hasta hoy.

**Escenarios**
1. *Dado* un mes con registros aprobados, *cuando* exporto, *entonces* obtengo un .xlsx con las seis pestañas de datos, la hoja de listas, las columnas, las listas desplegables y los hipervínculos del Excel vigente.
2. Los registros no aprobados no aparecen en la exportación.
3. La pestaña Proyectos de Ley incluye todos los proyectos vigentes y aprobados con su estado actual, no solo los del mes.
4. *Dado* un registro originado por carga directa (`documento_subido`) sin URL oficial externa, *entonces* la columna Ubicación enlaza a la URL de detalle de la aplicación web (nunca a una ruta interna de Storage).

### US6 (P2): Carga directa de documentos
Como analista quiero subir un documento PDF o Word (descargado de Diario Oficial, Notinet, LexBase o recibido por correo), para cubrir fuentes que el sistema no automatiza (incluidas las de licencia). Agregar por URL es opcional.

**Escenarios**
1. *Dado* un PDF o Word, *cuando* lo subo, *entonces* se guarda en Storage, entra directamente al triage y sigue el mismo flujo de análisis y revisión que un documento capturado, con origen `documento_subido`, sin quedar bloqueado por una corrida de scraping en curso ni bloquearla.
2. *Dado* un documento ya existente, *entonces* el sistema avisa en lugar de duplicarlo.

### US7 (P2): Salud de las fuentes y ejecución manual
Como administrador quiero saber si alguna fuente dejó de funcionar, porque las páginas cambian sin aviso, y poder lanzar una captura cuando la necesite.

**Escenarios**
1. *Dado* una fuente que falla o devuelve 0 documentos durante varios días, *entonces* se marca con alerta visible.
2. *Dado* que pasa más tiempo del esperado sin una corrida exitosa (el intervalo de la cadencia más un margen; con cadencia semanal, unos 8 días; con cadencia diaria hábil, 3 días hábiles), *entonces* el panel muestra un aviso.
3. Puedo lanzar una corrida manual desde el panel, general o limitada a una entidad o fuente, y veo su avance en tiempo real. Si la fuente requiere navegador automatizado (`requiere_actions = true`), el panel lo indica y dispara la corrida en el runner externo en lugar de ejecutar el navegador en el servidor web.
4. *Dado* que ya hay una corrida de scraping en curso, *cuando* intento lanzar otra, *entonces* el sistema me avisa y no inicia una segunda.

### US8 (P3): Borradores de boletín, nota de prensa y artículo
Como analista quiero generar con un clic un borrador de boletín, nota de prensa o artículo a partir de los registros aprobados marcados como producto final de un periodo, con el formato corporativo de la firma, para acelerar el paso 5. Es siempre un borrador que una persona revisa y firma.

**Escenarios**
1. *Dado* un periodo con registros marcados como producto final, *cuando* genero el boletín mensual, *entonces* obtengo un documento con el encabezado de la firma, número de edición y mes, introducción y aviso estándar, y las líneas "elaborado por" y "bajo la dirección de".
2. Los registros se agrupan por servicio (Energía Eléctrica, Gas Natural, Gas Licuado de Petróleo, Combustibles Líquidos y los demás que existan) y, dentro de cada uno, por entidad emisora.
3. Cada ítem lleva un título descriptivo precedido del tipo (p. ej. "Resolución Definitiva | …", "Circular | …", "Proyecto | …"), uno o varios párrafos narrativos derivados de los Highlights y la línea "Consulte la norma" con el enlace.
4. (Opcional) Cada ítem puede llevar prioridad y un "qué implica" dirigido al lector, como en el radar regulatorio de ejemplo.
5. El boletín temático de análisis profundo sobre un solo proyecto (como el ejemplo de biogás) queda fuera del alcance automático: el sistema solo entrega los datos del registro y su historial como insumo.
6. *Dado* uno o varios registros aprobados, *cuando* genero un borrador de nota de prensa o artículo, *entonces* se almacena como producto de tipo `nota_prensa` o `articulo` (sin requerir número de edición de boletín) y se exporta con su plantilla Word.

### US9 (P3): Vencimientos
Como analista quiero ver las fechas próximas (cierre de comentarios, plazos de cumplimiento, eventos), para no perder oportunidades de participar o de avisar a clientes.

### US10 (P2): Seguimiento de proyectos de ley
Como analista quiero seguir cada proyecto de ley vigente con su estado legislativo, para saber en qué etapa está y enterarme de los cambios. A diferencia del resto de registros, no es un flujo mensual sino un inventario vivo que se actualiza.

**Escenarios**
1. *Dado* un proyecto de ley del sector, *cuando* se registra, *entonces* guarda número de Cámara y de Senado (o `N/A`), tipo de ley, tema, grupo temático, Servicio, Actividad, objeto, Highlights, estado legislativo, fecha de última actualización en el Congreso, Efecto, ubicación y estado de revisión humana (`pendiente_revision` / `aprobado`).
2. *Dado* que el estado cambia en la página del Congreso, *cuando* corre la captura, *entonces* el proyecto se actualiza, se conserva el historial de estados y vuelve a `pendiente_revision` con aviso de cambio; no se crea un registro nuevo.
3. *Dado* un proyecto sancionado, archivado o retirado, *entonces* deja de figurar como vigente.



### US11 (P1): Seguimiento y trazabilidad normativa
Como analista o director/a quiero consultar qué disposición modifica, adiciona, deroga, sustituye, subroga o cita a otra —siempre con la cita textual que lo soporta— para analizar impactos sobre el marco vigente y detectar registros con efecto declarado pero sin norma afectada identificada.

**Escenarios**
1. *Dado* un documento analizado por la IA o capturado con `amendments[]` desde Croma API, *cuando* el texto o metadatos nombran expresamente otra norma con tipo, número y año, *entonces* el sistema registra la relación en `relaciones_normativas` con `tipo_relacion`, `destino_texto`, `evidencia` (cita textual literal), `campo_fuente` y `detectada_auto = true`, `revisada = false`.
2. *Dado* que la IA no encuentra cita textual explícita de la norma afectada, *entonces* NO inventa ninguna relación; si el registro declara `efecto` en (`Modifica`, `Adiciona`, `Deroga`) sin relaciones fuertes asociadas, aparece en la lista de **Pendientes de documentar**.
3. *Dado* el módulo de Trazabilidad, *cuando* consulto el mapa o la tabla de relaciones, *entonces* puedo filtrar por tipo de relación (`Modifica`, `Adiciona`, `Deroga`, `Sustituye`, `Subroga`, `Referencia`, `Relacionado`) y por alcance (normas definitivas vs proyectos en trámite que cambiarían el marco vigente), y hacer clic en cualquier norma interna para abrir su ficha.
4. *Dado* una relación marcada como *"Detectada automáticamente, pendiente de revisión"*, *cuando* el analista la confirma, edita o elimina en la ficha de revisión, *entonces* queda marcada `revisada = true` (o eliminada) antes de aprobar.

### US12 (P2): Consulta ejecutiva unificada y Balance Normativo Anual (acumulado)
Como director/a o analista quiero una vista de Inicio ejecutiva sobre los registros aprobados y la capacidad de acumular cortes mes a mes (en lugar de reemplazarlos), para generar balances anuales de actividad regulatoria por entidad, sector, energético, tipo de norma y normas más intervenidas.

**Escenarios**
1. *Dado* que entro a Inicio, *entonces* veo el corte activo (o el rango de cortes acumulados), 4 indicadores principales (Normas definitivas, Proyectos regulatorios, Proyectos de ley, Actos particulares) con distribución por sector (Eléctrico, Hidrocarburos, Transversal), los 13 energéticos agrupados en 4 bloques con enlaces pre-filtrados, pulso/calendario diario, distribución por entidad/tipo/actividad/efecto y búsqueda global (atajo `/`).
2. *Dado* que se aprueban registros de enero, febrero y meses sucesivos de 2027, *entonces* cada registro conserva su `corte_mes` (`YYYY-MM`) sin sobrescribir meses previos.
3. *Dado* un año seleccionado en el Balance Normativo Anual, *entonces* el sistema muestra: normas expedidas mes a mes por entidad/tipo/sector/energético; normas más intervenidas (modificadas/derogadas); tasa de conversión de proyectos regulatorios a normas definitivas; avance legislativo de proyectos de ley; y actos particulares por agente/trámite.

## 5. Requisitos funcionales

**Captura**
- **FR-001** El sistema debe consultar las rutas de fuentes configuradas, de forma programada (como mínimo los lunes a las 6:00 a.m. hora de Colombia; la frecuencia es configurable y se recomienda diaria en días hábiles, C12) y bajo demanda, y detectar documentos nuevos o modificados desde la última corrida exitosa.
- **FR-002** Cada documento se identifica de forma única por `(fuente_id, tipo_norma, anio, numero_norm)` —o por `(fuente_id, tipo_norma, NA, hash_corto)` cuando `numero = 'N/A'`—; reprocesar no duplica.
- **FR-003** Por documento se captura: entidad emisora, tipo de norma, tipo de documento (proyecto o definitivo), número (`N/A` si un proyecto aún no tiene), objeto (el epígrafe oficial "por la cual…" y su redacción en infinitivo, que es la que usa el registro), fecha de emisión y fecha de publicación **por separado**, URL de ubicación y URLs de anexos.
- **FR-004** La URL de ubicación debe apuntar a la página que agrupa la norma y sus documentos relacionados (memoria justificativa, antecedentes, documento base), no solo al PDF; se guarda sin parámetros de seguimiento (`_gl`, `utm_*`).
- **FR-005** Las fuentes (URL, activa o no, si requiere runner externo) se administran desde el panel de Administración sin necesidad de cambiar código cuando el cambio sea solo de dirección.

**Triage**
- **FR-006** Cada documento recibe una decisión: `excluir`, `relevante` o `dudoso`.
- **FR-007** Solo se excluye por las categorías del procedimiento: giros, pagos o abonos de dinero (`giro_pago`); asuntos administrativos internos de las entidades (`administrativo_entidad`); documentos meramente informativos sin relevancia o recurrentes sin efecto regulatorio (`informativo`); asuntos fuera del alcance sectorial como minería o trámites ambientales ajenos a energía (`fuera_de_alcance`). Los actos que resuelven la solicitud de una empresa en particular NO se descartan: se marcan `acto_particular = true` y se enrutan a `actos_particulares` (C16).
- **FR-008** Ante duda, la decisión es `dudoso` y el documento va a revisión humana.
- **FR-009** Todo documento excluido conserva categoría y motivo, es consultable y restaurable.

**Análisis**
- **FR-010** Para documentos `relevante` o `dudoso` el sistema propone: propósito, motivación, efecto (uno de Modifica, Adiciona, Deroga o Ninguno; el predominante), normas afectadas y acciones con fecha.
- **FR-011** El sistema propone un Servicio y una Actividad (un valor de cada lista de la sección 7), usando `todos` y `otro` cuando ninguno aplique en particular.
- **FR-012** El sistema propone la relevancia según los tres casos del procedimiento: interés del equipo, del equipo y del público, o ninguno. Si la IA propone `ninguna`, el documento pasa igual a `pendiente_revision` con aviso visible para decisión humana.
- **FR-013** Los Highlights siguen la guía de 1 a 5 ideas en formato de resumen ejecutivo, admitiendo etiqueta opcional (`t`), texto (`x`), sub-viñetas anidadas (`sub[]`), párrafo narrativo y casos complejos con más de 5 ideas, preservando el texto plano (`highlights_raw`).
- **FR-014** Un documento con relevancia "equipo y público" se marca como candidato a producto final.
- **FR-015** Cada invocación de IA (`triage`, `analisis`, `redaccion`) guarda etapa, modelo, versión del prompt, tokens y costo en un registro inmutable.

**Revisión y registro**
- **FR-016** El registro se pre-diligencia con la propuesta de la IA (incluidos propósito, motivación, normas afectadas y `acto_particular`) y cualquier campo es editable.
- **FR-017** Estados del documento: `nuevo`, `descartado`, `pendiente_revision`, `aprobado`, `rechazado`, `error`. Solo `aprobado` es exportable.
- **FR-018** "Persona a cargo" corresponde a las iniciales de la persona que aprueba o edita. Es un campo interno: el Excel de octubre de 2026 no tiene esa columna (C15).
- **FR-019** Se conserva la diferencia entre el valor propuesto por la IA y el valor final de cada campo editado (tanto en `registros` como en `proyectos_ley`).
- **FR-020** Navegación unificada con dos planos coherentes: (a) **Consulta ejecutiva** sobre registros aprobados: *Inicio* (dashboard + 13 energéticos en 4 grupos + pulso diario), *Inventario normativo* (definitivas), *Proyectos regulatorios* (con fecha límite de comentarios y distinción visual de no vigencia), *Proyectos de ley* (tablero Kanban de 5 etapas + tabla + etiqueta `Reciente` ≤ 30 días), *Actos particulares*, *Trazabilidad* y *Balance Anual*; con búsqueda global (`/`) y ficha lateral que conserva filtros; y (b) **Bandeja operativa de revisión** filtrable también por las seis pestañas del Excel (`todos`, `energia`, `gas`, `proyectos`, `actos_particulares`, `proyectos_de_ley`).
- **FR-021** Carga directa de documentos PDF o Word (y, opcionalmente, por URL) con el mismo flujo; el archivo cargado se conserva en Storage privado y no se bloquea por corridas de scraping en curso (US6).

**Exportación**
- **FR-022** Exportar a .xlsx por mes, con las seis pestañas de datos, la hoja de listas, las columnas, las listas desplegables y los hipervínculos del Excel vigente. En la columna única "Fecha de Emisión o Publicación" se usa la fecha de publicación y, si falta, la de emisión. Para documentos subidos sin URL oficial, la columna Ubicación enlaza a la vista del registro en la app web.
- **FR-023** Generar borradores de boletín, nota de prensa y artículo desde registros aprobados marcados como producto final en un periodo, con plantillas Word corporativas.

**Operación**
- **FR-024** Cada corrida queda registrada (fuente, nuevos, modificados, descartados, errores).
- **FR-025** Alertas por fuente fallida, fuente sin documentos por N días, cuota baja en APIs de datos externas y falta de corrida exitosa por más del intervalo esperado más un margen (con cadencia semanal, unos 8 días; con cadencia diaria hábil, 3 días hábiles).
- **FR-026** Después de una corrida perdida, el sistema recupera lo pendiente sin intervención.
- **FR-027** Ejecución manual de una corrida bajo demanda desde la vista de Fuentes, general o por entidad o fuente, con avance en tiempo real, y sin permitir dos corridas de scraping simultáneas.

**Acceso**
- **FR-028** Acceso solo por invitación, con roles Analista, Director/a y Administrador.
- **FR-029** El Administrador gestiona usuarios y fuentes desde Administración.

**Origen, fechas y respaldo**
- **FR-030** Cada documento registra su origen de captura: `automatico_programado`, `manual_boton` o `documento_subido`.
- **FR-031** El sistema marca automáticamente una alerta de desfase de fechas cuando la fecha de publicación cae en un mes o año posterior al de la fecha de emisión, tanto en captura como al editar fechas en el panel.
- **FR-032** (P3) Cuando una entidad cambia la ubicación de un documento esperado, el sistema intenta localizarlo mediante búsqueda web de respaldo y lo deja marcado para verificación.

**Calidad de datos, seguimiento, re-análisis y boletín**
- **FR-033** El sistema normaliza el número (formato canónico, sin variantes de espacios, barras o guiones), limpia parámetros de seguimiento de la URL y advierte en la revisión (y al editar) de: duplicados, número que no coincide con el de la URL o el título, y Número o Efecto vacíos.
- **FR-034** Los proyectos de ley se siguen como inventario vivo con estado legislativo, historial de estados, fecha de última actualización en el Congreso y estado de revisión humana (US10).
- **FR-035** (P3) Los registros y proyectos de ley admiten comentarios de revisión con mención a una persona.
- **FR-036** Cada registro tiene un título descriptivo para el boletín, propuesto por el sistema y editable, distinto del Objeto.
- **FR-037** El sistema puede importar el Excel de control normativo existente (siete hojas, con hipervínculos y filas de grupo), normalizando valores y erratas, para evaluar el sistema y cargar histórico.
- **FR-038** Cuando la fuente publica la ventana de comentarios de un proyecto (fecha de inicio y de fin), el sistema la captura de forma estructurada y alerta de las que cierran en pocos días (P2).
- **FR-039** (P3) Cuando una circular o aviso amplía, aplaza o modifica el plazo de comentarios de un proyecto, el sistema actualiza las fechas del proyecto relacionado y lo señala en su registro.
- **FR-040** Cada scraper entrega, además del documento, las clasificaciones que la propia fuente publica (serie de la CREG, área de la UPME, sector del foro del MME, comisión del Congreso, tipo de boletín del Gestor del Mercado), y el sistema las usa como pistas para proponer Servicio, pestaña y exclusión.
- **FR-041** Los anexos de un documento (memoria justificativa, formularios y matrices de comentarios) se agrupan bajo el documento principal aunque la fuente los liste como ítems separados, y un mismo documento listado en varias secciones de una fuente se registra una sola vez.
- **FR-042** Un analista puede solicitar el re-análisis por IA de un documento o proyecto de ley no aprobado; la nueva salida se guarda como nueva versión inmutable en `analisis_ia` y actualiza los campos propuestos en revisión.

- **FR-043** El sistema mantiene un grafo/registro de relaciones normativas (`relaciones_normativas`) con 7 tipos (`modifica`, `adiciona`, `deroga`, `subroga`, `sustituye`, `referencia`, `relacionado`), cada una respaldada obligatoriamente por una cita textual (`evidencia`) y su `campo_fuente`. Las detectadas automáticamente (IA, regex o `amendments[]` de Croma) llevan `detectada_auto = true` hasta ser confirmadas en revisión. El sistema señala automáticamente los registros con efecto fuerte sin relación fuerte documentada (*Pendientes de documentar*).
- **FR-044** Cada registro admite un `titulo` corto descriptivo (distinto del Objeto y del título de boletín), múltiples URLs de ubicación (`urls_ubicacion`) o una referencia textual cuando no existe enlace (`ubicacion_texto`), y un periodo de corte (`corte_mes`, `YYYY-MM`).
- **FR-045** Acumulación histórica de cortes mensuales y vista de **Balance Normativo Anual** con métricas agregadas por año/mes, entidad, sector, energético, normas más intervenidas, proyectos convertidos a definitivos y avance legislativo (US12).
- **FR-046** La interfaz web en `normativo_web/` respeta estrictamente el sistema de diseño definido en `DESIGN.md` del repositorio (sin copiar la identidad visual del prototipo estático anterior en Netlify).

## 6. Requisitos no funcionales

- **NFR-001 Costo:** operación total ≤ 200.000 COP/mes (IA más infraestructura), con límite de gasto configurado en la nube y cortacircuitos automático mensual en el cliente de IA.
- **NFR-002 Seguridad:** datos accesibles solo a usuarios autenticados y activos; secretos fuera del repositorio; cuentas a nombre del cliente.
- **NFR-003 Rendimiento:** listas de hasta 5.000 registros con respuesta p95 < 2 s; una corrida completa < 15 min.
- **NFR-004 Respaldo y retención:** copia de seguridad de la base de datos al menos semanal, en un almacenamiento del cliente; política de purga/archivo de borradores antiguos en Storage para mantenerse dentro de la cuota de 1 GB.
- **NFR-005 Idioma:** interfaz y contenido en español.
- **NFR-006 Mantenibilidad:** agregar una fuente sigue una interfaz común y un procedimiento documentado.
- **NFR-007 Cortesía con las fuentes:** respeto de robots y términos, límite de velocidad, identificación del agente.
- **NFR-008 Privacidad del contenido:** los documentos y borradores de la firma solo se procesan con un servicio de IA bajo condiciones contractuales que impidan usarlos para entrenar modelos; el nivel gratuito solo con documentos públicos de prueba.
- **NFR-009 Independencia de la captura programada:** la captura programada no depende de que el panel esté activo.
- **NFR-010 Derechos de autor de las fuentes:** de compilaciones editoriales elaboradas por terceros (p. ej. las notas de vigencia y concordancias de la Secretaría del Senado) solo se capturan metadatos y el enlace; no se copia su contenido.

## 7. Taxonomía y reglas de negocio

> Origen: guía de Control Normativo y listas desplegables del Excel de octubre de 2026 (hoja `Hoja5`). Cuando la guía y el Excel difieren, se sigue la práctica del Excel y la diferencia se documenta.

**Sectores:** eléctrico (energía convencional y no convencional), gasista (gas natural, gas natural licuado, GLP), hidrógeno y combustibles relacionados (petróleo, combustibles líquidos, biocombustibles).
**Servicio (13 valores del Excel, uno por registro, agrupados en 4 bloques y 2 sectores + transversal):**
- *Energía eléctrica* (sector eléctrico): Energía Eléctrica (General), (Fuentes Convencionales), (Fuentes Renovables), (ZNI).
- *Gas combustible* (sector hidrocarburos): Gas Combustible (General), (Gas Natural), (Gas Natural Licuado), (Gas Licuado de Petróleo).
- *Petróleo y combustibles* (sector hidrocarburos): Petróleo, Combustibles Líquidos, Biocombustibles.
- *Transversales* (sectores eléctrico e hidrocarburos): **Hidrógeno**, Todos.
Combustibles Líquidos es distinto de gas natural.
**Pestañas de destino:** cinco para registros de flujo (`todos`, `energia`, `gas`, `proyectos`, `actos_particulares`) y una sexta pestaña (`Proyectos de Ley`) respaldada por la tabla `proyectos_ley`.

**Actividades por cadena (incluyendo, sin limitarse a):**
- *Electricidad:* generación (incluye generación distribuida, cogeneración y autogeneración), transmisión, distribución, comercialización.
- *Gas combustible:* producción (exploración, explotación, extracción), transporte, distribución, comercialización.
- *Hidrógeno:* producción, acondicionamiento, almacenamiento, transporte, restitución.

En el Excel actual y el corte de diciembre 2026 la lista de Actividad incluye: Producción, Generación, Transporte, Transmisión, Distribución, Comercialización, **Varios** y Otro. Las actividades de hidrógeno de la guía no están en esa lista (C3).

**Tipo de Norma:** ley, decreto (de cualquier tipo, del MME u otros ministerios con injerencia en el sector), resolución, circular, documento CONPES, acuerdo, informe, boletín (p. ej. los del Gestor del Mercado de gas), auto u otro. Los documentos CONPES son de política pública y **no son vinculantes**.
**Tipo de Documento:** proyecto o documento en consulta, o definitivo.
**Entidad emisora (lista del Excel):** CR (Congreso), CONPES, SSPD, MME, UPME, CREG, MHacienda, MADS, ANH, Gestor del Mercado y Otro. DAPRE es una fuente donde se publican decretos, no una entidad emisora del registro.
**Tipo de ley (proyectos de ley):** Acto Legislativo, Ley Estatutaria, Ley Ordinaria, Ley Orgánica.
**Estado legislativo:** 16 valores, desde "Pendiente designar ponente para primer debate" hasta "Ley sancionada" (ver `data-model.md`).
**Efectos:** Modifica, Adiciona, Deroga, Ninguno.
**Relevancia:** interés del equipo pero no del público (`equipo`); del equipo y del público (`equipo_publico`); de ninguno (`ninguna`). Los dos primeros se registran; el tercero pasa igual a revisión humana con aviso (US3.8).

**Reglas**
- **BR-001** No se registran: actos que ordenan giros, pagos o abonos (subsidios, regalías, contribuciones u otros); actos que deciden asuntos administrativos internos de las entidades; documentos meramente informativos o recurrentes sin efecto regulatorio (ventanas de mantenimiento e indicadores periódicos del Gestor del Mercado, confirmación periódica del estado del sistema o precios de referencia de la CREG); y documentos fuera del alcance sectorial (p. ej. minería o asuntos ambientales sin relación con energía). Los actos que resuelven la solicitud de una empresa en particular que interesan al sector (p. ej. mercados relevantes de distribución de gas) NO se descartan: se marcan `acto_particular` y van a la pestaña Actos Adm. Particulares (criterio exacto en C16).
- **BR-002** Un proyecto sin numeración lleva `N/A` en Número.
- **BR-003** La fecha de publicación es la del Diario Oficial si existe; si no, la de la página web de la entidad. La fecha de emisión impresa puede diferir (frecuente en la CREG); ambas se guardan. Si la publicación cae en un mes o año posterior al de la emisión, se activa la alerta de desfase (FR-031).
- **BR-004** Los Highlights son la columna más importante del registro: concretos, en formato de resumen ejecutivo; guía de 1 a 5 ideas (con etiqueta opcional y sub-viñetas si aportan claridad), admitiendo párrafo narrativo o más de 5 ideas en textos complejos.
- **BR-005** El análisis consulta primero los considerandos, el documento base o la memoria justificativa.
- **BR-006** Las cinco pestañas de flujo son vistas de los mismos registros, no conjuntos separados; cada registro pertenece a una sola, según su campo `pestana_destino`.
- **BR-007** Reglas por defecto de la pestaña (propuesta a confirmar en C3, C16 y C17): proyecto o documento en consulta → `proyectos`; acto de una empresa en particular → `actos_particulares`; Servicio `todos` → `todos`; Energía Eléctrica → `energia`; Gas Combustible, Combustibles Líquidos, Petróleo y Biocombustibles → `gas`; Hidrógeno → `todos` (provisional hasta resolver C3). Los proyectos de ley del Congreso viven en `proyectos_ley` (pestaña Proyectos de Ley).
- **BR-008** El Objeto se redacta en infinitivo a partir del epígrafe oficial; los proyectos de ley conservan el título oficial.
- **BR-009** Efecto es un único valor; si la norma modifica y adiciona, se registra el predominante (en octubre, "modificar y adicionar" se registró como Modifica).
- **BR-010** El número se guarda en formato canónico (p. ej. `701 154`) y se compara sin espacios, barras ni guiones para detectar duplicados.
- **BR-011** Los proyectos de ley se actualizan, no se duplican por mes; su fecha de referencia es la última actualización en el Congreso (se marcan como `Reciente` si se actualizaron en los últimos 30 días).
- **BR-012** Fidelidad estricta en trazabilidad: nunca se registra una relación normativa sin cita textual literal (`evidencia`) en el documento o en los metadatos oficiales de la entidad.

## 8. Entidades clave (conceptual)

**Fuente** (ruta de consulta de una entidad) · **Documento** (norma o proyecto capturado o cargado, con su archivo si fue subido) · **Análisis de IA** (propuesta inmutable y versionada por etapa) · **Registro** (versión editable y aprobada) · **Corrida** (ejecución de la captura) · **Proyecto de ley** (seguimiento con estado legislativo y revisión humana) · **Producto editorial / Boletín** (edición mensual, nota de prensa o artículo con sus ítems) · **Usuario** (analista, director/a o administrador). Detalle en `data-model.md`.

## 9. Casos borde

- Fecha de emisión distinta a la de publicación (incluso de otro año).
- Proyecto que se actualiza con nueva versión o anexos, o varios proyectos sin numeración (`N/A`) de la misma fuente.
- PDF escaneado sin texto extraíble.
- Sitio caído, ruta movida o estructura de página modificada.
- Norma que modifica y deroga a la vez, o que afecta varios servicios y actividades.
- Documento muy largo o con numerosos anexos.
- El mismo documento disponible en varias fuentes (entidad y Diario Oficial).
- Resoluciones de empresa particular: se enrutan a Actos Adm. Particulares (y si alguna se descartara por error, es restaurable).
- Proyecto de ley que menciona el sector de pasada.
- El mismo documento registrado dos veces (en octubre, la Circular CREG 363 y un proyecto del MME aparecen duplicados).
- Número que no coincide con la URL o el título (p. ej. una resolución registrada como 40583 con enlace a la 40585).
- Proyecto de ley que el equipo registra en la pestaña Proyectos en lugar de Proyectos de Ley.
- Highlights con restos de copia (en octubre, un registro empieza con un encabezado cortado: "lights:").
- Lista de valores con erratas ("Pediente", "ponenete") o con espacios sobrantes.
- El mismo documento listado en dos secciones de la misma fuente (UPME) y anexos listados como ítems separados.
- Consulta que abre y cierra el mismo día, o con una ventana de pocos días (foros del MME).
- Título de un foro del MME que no corresponde a la descripción que lo acompaña.
- Fuente que solo informa el mes de publicación (boletines del Gestor del Mercado) o cuya fecha de publicación difiere mucho de la del acto (un auto de abril publicado en noviembre).
- Listado de circulares de la CREG que se retrasa u omite números.
- Estado de un proyecto de ley en la Cámara (20 valores) que no se corresponde uno a uno con los 16 del Excel.

## 10. Criterios de éxito

> Umbrales **propuestos**, a acordar con el cliente antes de implementar la evaluación (C6).

- **SC-001** Recall de lo relevante en el triage ≥ 95% sobre al menos 2 meses históricos del Excel. El Excel solo contiene lo que el equipo registró: lo no registrado no se asume irrelevante, y los desacuerdos entre el sistema y el Excel los adjudica una persona.
- **SC-002** Exactitud de Servicio y de Efectos ≥ 90% frente al histórico. Actividad se mide aparte: la clasificación varía incluso entre personas y "Otro" es muy frecuente.
- **SC-003** Reducción ≥ 70% del tiempo de registro por documento, medida en el piloto en paralelo.
- **SC-004** 0 duplicados al re-ejecutar una captura sobre el mismo periodo.
- **SC-005** Cobertura: cada una de las rutas acordadas queda automatizada o con alternativa de carga manual documentada.
- **SC-006** Costo operativo real dentro del rango de NFR-001 durante el piloto.

## 11. Supuestos

- Las fuentes son públicas y su consulta automatizada es permitida por sus términos (a verificar en el spike).
- El volumen es del orden de cientos de documentos al mes.
- El equipo seguirá usando el Excel en paralelo durante la ventana de piloto.
- La firma facilitará al menos 2 meses del Excel histórico.

## 12. Aclaraciones pendientes

Clasificadas en **bloqueantes de Gate 0** (requieren respuesta explícita antes de codificar su módulo) y **con valor por defecto provisional** (se implementan con el default indicado salvo que el cliente indique lo contrario).

### 12.1 Bloqueantes de Gate 0

- **[NEEDS CLARIFICATION] C3 (casi resuelta por plataforma diciembre 2026):** En su plataforma de diciembre 2026 el cliente clasificó **Hidrógeno** dentro del grupo **Transversales** (`sectores: [electrico, hidrocarburos]`). Falta confirmar únicamente si desean ampliar la lista de Actividad del Excel con las actividades de hidrógeno o mantener `Otro` al exportar.
- **[NEEDS CLARIFICATION] C4:** (Parcialmente resuelta con `Hoja5` del Excel de octubre.) Confirmar que esas listas son las vigentes (Tipo de Norma varía entre 6, 8 y 10 valores según la hoja).
- **[NEEDS CLARIFICATION] C5:** Número de usuarios, roles reales y sus iniciales.
- **[NEEDS CLARIFICATION] C6:** Umbrales de SC-001 a SC-003 y duración del piloto en paralelo.
- **[NEEDS CLARIFICATION] C8:** ¿Desde qué fecha se carga el histórico inicial?
- **[NEEDS CLARIFICATION] C9:** Plantillas Word corporativas (boletín, nota de prensa, artículo) y confirmar si Madero Asociados y Óptima Consultores son solo referencia de formato (prioridad, "qué implica").
- **[NEEDS CLARIFICATION] C11:** ¿Quién mantiene los scrapers cuando una entidad cambie su sitio (incluido o servicio aparte)?
- **[NEEDS CLARIFICATION] C12:** Cadencia: ¿basta la corrida semanal de los lunes o se activa la diaria en días hábiles (recomendada por las ventanas de 1 día en foros del MME)?
- **[NEEDS CLARIFICATION] C16 (aclarada parcialmente por plataforma diciembre 2026):** El módulo los define como *"actuaciones dirigidas a agentes o mercados específicos, como el inicio de trámites de ajuste de planes de inversión y de aprobación de mercados relevantes y cargos de distribución"* (incluidos autos de inicio y resoluciones CREG serie 501/502). Confirmar si se mantiene ese criterio como definitivo.
- **C22 (resuelta parcialmente, 2026-12-15):** El corte de diciembre 2026 muestra que el equipo toma las circulares recientes (p. ej. Circular 380) desde `https://creg.gov.co/loader.php?lServicio=Documentos&lFuncion=infoCategoriaConsumo&tipo=CI`. Validar en T105 si el dataset de Croma API las indexa y usar esa URL como respaldo directo.
- **[NEEDS CLARIFICATION] C24:** No se pudieron leer CONPES (DNP), SSPD proyectos, MME definitivos (robots) ni DAPRE. ¿Se consultan con usuario, otra dirección o pasan a carga manual asistida?

### 12.2 Con valor por defecto provisional (confirmación rápida)

- **[NEEDS CLARIFICATION] C1:** ¿ANH entra como scraper? *(Default: solo carga manual; valor `anh` ya existe en el enum).*
- **[NEEDS CLARIFICATION] C2:** ¿Diario Oficial entra como fuente automatizada? *(Default: carga manual, con opción de automatizar vía Imprenta Nacional en Croma API si T105 confirma que es endpoint de Dataset de 1 crédito; Notinet y LexBase siempre carga manual).*
- **[NEEDS CLARIFICATION] C7:** Decretos de otros ministerios (Hacienda, Interior): *(Default: carga manual + DAPRE si es viable en T059).*
- **[NEEDS CLARIFICATION] C10:** Proyectos de ley del Congreso: *(Default: filtrar por Comisión Quinta y palabras clave energéticas antes de triage).*
- **[NEEDS CLARIFICATION] C14:** Rutas faltantes (MHacienda, MinInterior, ANH, Diario Oficial): *(Default: carga manual asistida).*
- **[NEEDS CLARIFICATION] C15:** "Persona a cargo": *(Default: campo interno en la app; no se exporta al Excel salvo solicitud).*
- **[NEEDS CLARIFICATION] C17:** Proyectos de ley: *(Default: van siempre a la tabla/pestaña `proyectos_ley`; actualización automática con revisión del analista).*
- **[NEEDS CLARIFICATION] C18:** Lista "Acción" (`Analizar`, `Seguimiento`, `Memorando Análisis`) en `Hoja5`: *(Default: campo interno opcional `accion_equipo`, no exportado al Excel).*
- **C19 (resuelta, 2026-12-30):** Erratas en el Excel ("Actos Adminitrativos Particular", "Pediente", "ponenete"): corregir ortografía al generar el `.xlsx` desde cero y nombrar la pestaña **`Actos Adm. Particulares`** (23 caracteres, respeta el límite de 31 caracteres de Excel y evita avisos de recuperación al abrir el archivo).
- **[NEEDS CLARIFICATION] C20:** Informes diarios/semanales del Gestor del Mercado: *(Default: NO capturar; solo boletines del Gestor).*
- **[NEEDS CLARIFICATION] C21:** MADS: *(Default: prefiltro estricto por energía, hidrocarburos, licencias ambientales energéticas y cambio climático).*
- **[NEEDS CLARIFICATION] C23:** UPME "Conexión" y "Resoluciones asociadas a trámites": *(Default: cubiertas por la Biblioteca Jurídica unificada).*

### Resueltas
- **C13 (resuelta, 2026-11-23):** El cliente entregó la lista de rutas: son 17 rutas y 19 direcciones en 9 sitios (3 CREG, 2 UPME, 2 SSPD, 2 MME, 3 Congreso, 1 CONPES, 1 DAPRE, 1 MADS y 2 Gestor del Mercado).

## 13. Registro de cambios

| Fecha | Cambio |
|---|---|
| 2026-11-04 | Versión inicial |
| 2026-11-10 | v2: ajuste al stack definido (tres disparadores, carga de Word, borradores de nota y artículo, pestañas de destino, origen de captura, alerta de desfase de fechas, búsqueda de respaldo, privacidad y cadencia semanal); aclaraciones C12 y C13 |
| 2026-11-11 | v3: ajuste al Excel de octubre y a los boletines de ejemplo (seis pestañas de valor único, Servicio con 13 valores, Efecto único, Highlights etiquetados, Objeto en infinitivo, actos particulares enrutados, proyectos de ley como seguimiento, calidad de datos, rol Director/a, estructura del boletín); aclaraciones C14 a C19 |
| 2026-11-23 | v4: rutas del cliente verificadas (17 rutas, 19 direcciones; C13 resuelta, C14 parcial); categoría `fuera_de_alcance`; FR-038 a FR-041; NFR-010 derechos de autor; casos borde de las fuentes; C12 reforzada; C20 a C24 |
| 2026-12-09 | v5: resueltas incoherencias en FR-007, FR-020 y §9 (actos particulares, `fuera_de_alcance`, 6 pestañas); regla explícita para `relevancia = ninguna` (US3.8, FR-012); añadido re-análisis manual (FR-042); precisados bloqueo sin afectar carga manual (US6.1), URL de ubicación en Excel para subidos (US5.4, FR-022), cortacircuitos de gasto (NFR-001), retención en Storage (NFR-004), nota de prensa/artículo (US8.6) y priorización de C1–C24 en §12 |
| 2026-12-09 | v5.1: añadida alerta de cuota baja en APIs externas (FR-025) y notas de validación con Croma API en C2 y C22 |
| 2026-12-15 | v6.0 (Opción A): plataforma unificada que reemplaza Excel y Netlify; nuevas US11 (Trazabilidad normativa con evidencia textual), US12 (Consulta ejecutiva y Balance Normativo Anual 2027), FR-043 a FR-046, BR-012; Actividad añade `Varios`; Highlights flexibles con sub-viñetas; 13 energéticos en 4 grupos; evidencia de C3, C16 y C22; autoridad visual delegada a `DESIGN.md` |
