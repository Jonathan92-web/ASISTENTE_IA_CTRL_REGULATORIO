# Investigación: fuentes, costos y decisiones técnicas

**Feature:** `001-control-normativo` · **Actualizado:** 2026-12-16
> Este archivo es la evidencia detrás de `plan.md`. Los datos de precios y límites cambian: reverificar antes de contratar.

## 1. Fuentes oficiales (lista del cliente: 17 rutas, 19 direcciones, 9 sitios)

Origen: lista de direcciones entregada por el cliente y verificada el 23-nov-2026. Reemplaza la tabla "Búsqueda" de la guía (16 rutas). La unidad de trabajo es la **ruta**.

**Cambios frente a la guía:**
- **Senado, Cámara y definitivas del Congreso** tienen direcciones nuevas (`leyes.senado.gov.co`, `camara.gov.co/proyectos-de-ley/` y el árbol de la Secretaría del Senado).
- **UPME** pasa de cuatro rutas en el sitio antiguo (SharePoint) a dos direcciones del sitio nuevo, que son secciones de una sola Biblioteca Jurídica. Las rutas "Conexión" y "Resoluciones asociadas a trámites" ya no figuran por separado (C23).
- **CREG proyectos** pasa del sitio `creg.gov.co` al gestor normativo, igual que las resoluciones y las circulares.
- **Nuevas:** MADS y el Gestor del Mercado (informes, con tres direcciones, y boletines).
- Siguen sin ruta: ANH, MHacienda, Ministerio del Interior y el Diario Oficial (C14).

**Estado de verificación:** ✔ leída · ✖ no se pudo leer · – no verificada. La prueba se hizo con una herramienta de lectura, no desde el runner real (T006).

| # | Ruta | Dirección(es) | Estado | Tecnología | Runner (`requiere_actions`) | Hallazgos |
|---|---|---|---|---|---|---|
| 1 | Congreso, proyectos Senado | https://leyes.senado.gov.co/ | ✔ | JavaScript | Sí (salvo API) | Aplicación de una página: la tabla (N.º Senado, N.º Cámara, cuatrienio, título, autor, comisión, estado) se llena con una consulta dinámica. Filtros por legislatura, comisión, autor y palabra clave. Buscar el endpoint (T095). |
| 2 | Congreso, proyectos Cámara | https://www.camara.gov.co/proyectos-de-ley/ | ✔ | JavaScript y descarga | Sí (salvo descarga directa) | La tabla viene vacía en el HTML. Filtros: tipo de ley (4 valores, los mismos del Excel), estado (20 valores, distintos de los 16 del Excel), origen, legislatura (2008-2009 a 2026-2027) y comisión (incluye la Quinta). Tiene botón "Descargar Listado". |
| 3 | Congreso, definitivas | http://www.secretariasenado.gov.co/senado/basedoc/arbol/1000.html | ✔ | HTML estático | No | Es la raíz del árbol "Leyes desde 1992" (compilación de Avance Jurídico). El listado útil es "Leyes: por orden cronológico" (`arbol/1183.html`). Actualizada al 15-nov-2026 con el Diario Oficial del 9-nov. La página reserva los derechos de sus notas editoriales. |
| 4 | CONPES | https://www.dnp.gov.co/normativa/proyectos-de-normatividad | – | Por evaluar | Por definir | No se leyó en esta sesión. |
| 5 | SSPD, proyectos | https://www.superservicios.gov.co/Participa/Consulta-a-la-ciudadania/Documentos-en-consulta | – | Probablemente Drupal | No | No se leyó; comparte plataforma con la ruta 6. |
| 6 | SSPD, definitivos | https://www.superservicios.gov.co/Normativa/Resoluciones-y-circulares-Superservicios | ✔ | HTML estático (Drupal) | No | Filtros por parámetros de URL; cada norma expone descripción, servicio, tema, fecha de publicación en portal y estado, con enlace al PDF. Incluye muchos actos institucionales (personal). |
| 7 | MME, proyectos (foros) | https://www.minenergia.gov.co/es/servicio-al-ciudadano/foros/ | ✔ | HTML estático | No | Una sola página larga con los foros desde 2025: título, sector (Energía, Gas, Hidrocarburos, Regulatorio, Minas, Regalías, Ambiental y Social, Nuclear, Otro…), fecha de inicio y fin de la consulta. Muchos son de minería. Las ventanas van de uno a pocos días. Algunos foros mezclan el título con la descripción de otro documento. |
| 8 | MME, definitivos | https://normativame.minenergia.gov.co/loader.php?lServicio=Normatividad&lTipo=User&lFuncion=buscar | ✖ | Por evaluar | Por definir | Rechazada por restricciones de robots en la prueba. Revisar robots y términos (C24). El Excel enlaza fichas `normativame.minenergia.gov.co/normatividad/NNNN/norma/`. |
| 9 | UPME, resoluciones | https://www.upme.gov.co/nosotros/biblioteca-juridica/biblioteca-juridica/ | ✔ | HTML estático | No | Biblioteca Jurídica unificada: 2.220 ítems en 45 páginas de 50, con filtros por año, sección y subsección. Cada ítem trae título, descripción, "Fecha Publicación", sección y área (Energía Eléctrica, Hidrocarburos, Minería, Transversal, Asociadas a trámites) y PDF en `docs.upme.gov.co`. |
| 10 | UPME, proyectos | https://www.upme.gov.co/nosotros/biblioteca-juridica/proyectos-normativos/ | ✔ (sección del mismo listado) | HTML estático | No | Sección "Proyectos Normativos" de la ruta 9. El mismo documento aparece en varias secciones y cada anexo (memoria justificativa, formulario o matriz de comentarios) es un ítem aparte. |
| 11 | DAPRE | https://dapre.presidencia.gov.co/normativa | ✖ | JavaScript probable | Sí | La lectura no devolvió texto. El Excel enlaza PDF de decretos de este sitio. |
| 12 | CREG, resoluciones | https://gestornormativo.creg.gov.co/gestor/entorno/resoluciones_por_orden_cronologico.html *(primaria: Croma API `/co/creg/acts-search/v1`)* | ✔ | API Dataset (respaldo HTML) | No | Validado en T105: Croma API (respuestas envueltas en `"data"`, 1 crédito/solicitud) entrega resoluciones generales (`resolution`) y particulares (`particular_resolution`) con `issued_at`, `published_at`, `gazette_date`, `amendments[]`, `content.text` completo (p. ej. `resolucion_101-147_2026` con 68.283 caracteres) y `documents[]` incluyendo el documento técnico **`Documento_CREG`** en `.docx` y `.pdf` (p. ej. `Documento_CREG_901_474_2026.docx/.pdf`). El gestor HTML queda como respaldo. |
| 13 | CREG, proyectos | https://gestornormativo.creg.gov.co/gestor/entorno/proyectos_resolucion_por_orden_cronologico.html *(primaria: Croma API `kind=draft_resolution`)* | ✔ | API Dataset (respaldo HTML) | No | Cubierta vía Croma API Dataset (`draft_resolution`, ~1.000 proyectos indexados con documentos técnicos y anexos). Las series 701 a 705 coinciden con el servicio. Los actos nuevos aparecen al día siguiente de publicados. |
| 14 | CREG, circulares | https://gestornormativo.creg.gov.co/gestor/entorno/circulares.html · https://creg.gov.co/loader.php?lServicio=Documentos&lFuncion=infoCategoriaConsumo&tipo=CI *(primaria: Croma API `kind=circular`)* | ✔ | API Dataset (respaldo HTML) | No | Validado en T105: Croma API (`kind=circular`) ya indexa circulares hasta la **384**, cerrando el rezago C22. Adicionalmente, la 4.ª URL (`creg.gov.co/loader.php?...&tipo=CI`) respondió HTTP 200 con enlaces directos de descarga en AZDigital (`BajarArchivo.php?ArId=...`) como respaldo HTML. |
| 15 | MADS, normativa | https://www.minambiente.gov.co/normativa/ | ✔ | HTML estático (WordPress) | No | Cinco ítems por página, siete páginas visibles, con categorías (resoluciones, leyes, decretos, autos, agenda regulatoria, circulares, CONPES, boletín legal, conceptos) y fecha "Publicado". Lo visto es casi todo ambiental, sin relación con energía (C21). |
| 16 | Gestor del Mercado, informes | https://www.bmcbec.com.co/informes · .../informes/informe-diario · .../informes/informes-semanales | ✔ (el diario) | HTML estático | No | Son informes de seguimiento de variables del mercado mayorista de gas, no normativa (C20, excluidos por default). Filtro por año. |
| 17 | Gestor del Mercado, boletines | https://www.bmcbec.com.co/boletines | ✔ | HTML estático (Drupal) | No | Unos 122 boletines en 2026 (G-001 a G-122), agrupados por mes sin fecha por ítem. La gran mayoría son operativos. |

### Hallazgos transversales

- **Las fuentes ya clasifican parte de sus documentos (pistas, D17).** En los proyectos de la CREG, las series 701, 702, 703, 704 y 705 corresponden a electricidad, gas natural, GLP, combustibles líquidos y transversal; la serie equivalente de las resoluciones definitivas (101 a 105) parece seguir el mismo patrón, y las 501 y 502 incluyen decisiones por empresa (a verificar). UPME marca el área, el MME el sector del foro, el Congreso la comisión y el Gestor el tipo de boletín.
- **Mucho ruido.** De los 14 boletines del Gestor de octubre, el Excel registró 3. UPME mezcla actos institucionales y de minería, el MME publica foros de minería y MADS casi no toca energía. En la CREG hay circulares recurrentes sin efecto regulatorio (confirmaciones periódicas del estado del sistema, precios de referencia de combustibles).
- **Ventanas de comentarios cortas.** Los foros del MME muestran consultas de uno a pocos días, algunas abiertas y cerradas el mismo día (p. ej. los proyectos de racionamiento de gas). Una corrida semanal las registraría cuando ya cerraron (C12, D13).
- **Duplicados y anexos.** UPME lista el mismo documento en más de una sección y cada anexo como ítem propio. Los anexos deben agruparse bajo el documento padre.
- **Fechas.** UPME da "Fecha Publicación" por ítem; MADS da "Publicado" (un auto de abril figura publicado en noviembre); el Gestor solo agrupa por mes; el listado de la CREG no muestra fecha de publicación. Hace falta un campo de precisión de la fecha.
- **Estados legislativos.** La Cámara usa 20 estados y el Excel 16, con otra granularidad: se necesita una tabla de equivalencias.
- **Derechos de autor.** La compilación de la Secretaría del Senado reserva los derechos sobre sus notas de vigencia y concordancias: solo metadatos y enlace (D19).
- **Control de calidad de las propias fuentes.** El foro del MME confirma la Resolución 40585 que el Excel registra como 40583; y algunos foros mezclan título y descripción. El análisis debe apoyarse en el texto del acto, no en el título del foro.

### Fuentes de apoyo (fuera de la lista del cliente)

| Fuente | Nota |
|---|---|
| Diario Oficial (Imprenta Nacional) | La guía prefiere su fecha de publicación. Validado en T105: `POST /co/imprenta/diarios-search/v1` (Dataset, 1 crédito) solo lista metadatos de ediciones (`id`, `number`, `edition`, `published_at`, `official_url`) sin búsqueda por texto ni índice de normas, por lo que **Diario Oficial queda en carga manual** (C2/C14). |
| Gaceta del Congreso (Imprenta Nacional — Croma API) | Validado en T105: `POST /co/imprenta/gaceta-documents-search/v1` (Dataset, 1 crédito) soporta búsqueda de texto completo (`query`), devolviendo ponencias y documentos legislativos con `bill_chamber`, `bill_number`, `bill_year`, `kind`, `gaceta_number`, `published_at`, `summary` y `official_url` (167 resultados en 2026 para `"energía eléctrica"`). Objetivo de **T106** (`normativo/sources/gaceta_croma.py`) para alimentar `proyectos_ley` y sus ponencias (US10). |
| Notinet, LexBase | Servicios con licencia: solo carga manual. |
| `normograma.com`, `redjurista.com` | Aparecen como enlaces en el Excel de octubre (3 registros). Son sitios de terceros. |
| ANH, MHacienda, Ministerio del Interior | Figuran como emisores o fuentes en el Excel, sin ruta (C14). |

## 2. Servicios del stack: estado, costos y límites (verificado 2026-11-10, revisado 2026-12-09)

| Servicio | Dato relevante | Implicación |
|---|---|---|
| **Reflex Cloud** | Plan gratuito: 1 app publicada, uso limitado que se renueva, apps públicas y repos públicos de GitHub, máquina de 1 CPU y 1 GB. Plan Pro: ≈ US$25/mes según la página oficial (otras fuentes citan US$20); incluye apps y repos privados, despliegues siempre encendidos, tamaños de máquina y dominios propios. | Desarrollo en gratuito. Para producción con datos de un cliente (apps privadas, sin reposo) se requiere Pro. Una máquina de 1 GB no debe correr Playwright: las rutas JS corren en GitHub Actions (`requiere_actions = true`). |
| **Gemini (modelos vigentes)** | Los modelos `gemini-2.5-*` entraron en ciclo de retiro/redirección hacia la familia 3.x a finales de 2026. | **No fijar identificadores de modelo en el código.** Elegir y evaluar los modelos vigentes por rol en el spike T072 (principio XII). |
| **Gemini: precios** | Referencia histórica 2.5: Flash ≈ US$0,30 entrada / US$2,50 salida por millón de tokens; Pro ≈ US$1,25 / US$10,00. Las tarifas de la familia vigente deben verificarse al contratar. | Re-medir el costo por documento con el modelo elegido (T045) y proteger con cortacircuitos mensual en `ia/cliente.py`. |
| **Gemini: privacidad** | Con facturación activa (Paid Tier), los documentos quedan protegidos por contrato y no entrenan modelos; el nivel gratuito es solo para pruebas con documentos públicos. | Constitución VIII y NFR-008. Confirmar términos vigentes al activar facturación (T082). |
| **SDK de IA (`google-genai` vs `google-antigravity`)** | `google-genai` es el SDK oficial liviano en Python con soporte directo a PDF nativo, salida estructurada Pydantic v2 y Google Search Grounding. `google-antigravity` (v0.1.0, previa a 1.0) empaqueta un binario de ~40 MB por plataforma y está orientado a bucles agénticos. | Usar `google-genai` como implementación primaria detrás de `normativo/ia/cliente.py` (D4) y mantener la interfaz desacoplada por si se requiere cambiar de SDK o proveedor. |
| **Antigravity IDE** | Lee `AGENTS.md` desde la v1.20.3 (5-mar-2026) y `GEMINI.md` con mayor prioridad; reglas adicionales en `.agent/rules/`. | `AGENTS.md` es el archivo principal para agentes; `CLAUDE.md` solo lo importa. |
| **Supabase** | Plan gratuito: 500 MB de base de datos y 1 GB de Storage; proyectos que se pausan tras una semana sin actividad; sin copias diarias. Pro: US$25/mes con copias diarias. | Gratis alcanza al inicio. La corrida programada mantiene el proyecto activo; respaldo semanal propio y política de purga en Storage (NFR-004). |
| **Croma API (`api.croma.run`)** | Plan Free ($0 USD/mes, sin tarjeta): **1.500 créditos/mes** con acceso a todas las fuentes (68 en Colombia, incluidas CREG, Imprenta Nacional y Función Pública). Un endpoint de **Dataset** (como CREG e Imprenta Nacional, respuestas envueltas en `"data"`) cuesta **1 crédito**; una consulta en vivo cuesta 10. Sin pago por uso automático: al agotar el saldo responde HTTP `402`; errores y caché no consumen créditos. Saldo visible en encabezados `X-RateLimit-Remaining` y `X-RateLimit-Reset`. Plan Hobby: US$20/mes (20.000 créditos). | **Viable a $0 COP/mes (D20).** El consumo mensual estimado para CREG (~22–44 búsquedas + ~30–80 actos) es de **~80–125 créditos/mes** (< 9% de la cuota gratuita; incluso sumando Gaceta del Congreso en T106 queda < 25%). Usar cuenta Free dedicada solo al pipeline (no compartir con MCP interactivo de abogados). No se requieren trabajos asíncronos ni MCP en el pipeline; el servidor MCP (`api.croma.run/mcp`) puede ser un complemento externo opcional para los abogados en el Paso 5. |
| **GitHub Actions** | Plan Free: 2.000 minutos Linux al mes en repos privados. Las ejecuciones programadas pueden retrasarse o perderse bajo carga. | Una corrida diaria en días hábiles de 5–10 min (100–200 min/mes) cabe de sobra. Diseño con recuperación por `since` (principio VI). Cron `0 11 * * 1` = lunes 6:00 a.m. en Colombia. |

**Estimación de costos con este stack** (COP/mes; ≈ 4.000 COP por dólar, verificar TRM):

| Concepto | Desarrollo y marcha blanca | Producción |
|---|---|---|
| Reflex Cloud | 0 | ≈ 100.000 (Pro, US$25) |
| Supabase | 0 | 0 (gratuito) |
| Croma API (CREG + Gaceta del Congreso) | 0 (Free: 1.500 créd./mes) | 0 (Free; < 25% de cuota mensual) |
| Gemini (estimación a re-medir en T045; menor consumo en CREG gracias a `content.text`) | 0 (AI Studio, solo documentos públicos) | 15.000–40.000 |
| **Total** | **0** | **≈ 115.000–140.000** |

Queda dentro del límite de NFR-001 (≤ 200.000 COP/mes).

## 3. Decisiones de investigación

| Tema | Decisión | Alternativas descartadas |
|---|---|---|
| Arquitectura | Monolito modular en Python: núcleo `normativo` importado por la interfaz y por los jobs | Servicios separados (más hosting y más piezas) |
| SDK de IA | `google-genai` detrás de interfaz propia `ia/cliente.py` + cortacircuitos de costo | Acoplar a `google-antigravity` v0.1.0 (~40 MB, orientado a bucles agénticos) |
| Disparador programado | GitHub Actions cron con recuperación (`since`) + botón manual en Reflex; bloqueo compartido solo para scraping | APScheduler embebido (redundante y frágil si el proceso duerme) |
| Disparador manual | Tarea en segundo plano de Reflex con avance en vivo; rutas JS (`requiere_actions = true`) corren en Actions | Ejecutar Playwright en Reflex Cloud (1 GB) |
| Ingesta CREG y Gaceta del Congreso | Croma API REST (`Dataset`, 1 crédito/llamada, plan Free dedicado) tras interfaz `Scraper`, con respaldo en Scrapling (`creg.py`); T106 enfocado en Gaceta del Congreso (`gaceta_croma.py`) para `proyectos_ley` y ponencias (Diario Oficial en carga manual) | Solo scraping HTML de CREG; usar MCP o trabajos asíncronos en el pipeline |
| Scraping (resto de fuentes) | Scrapling: `Fetcher` simple por defecto; navegador solo donde haga falta | `StealthyFetcher` por defecto (choca con principio V) |
| Ingesta de PDF | PDF enviado de forma nativa al modelo | Extracción previa de texto u OCR |
| Archivos | Solo se guardan en Storage los documentos cargados (`documentos-subidos`) y los borradores Word (`productos-generados`) | Guardar también los PDF capturados (consume el 1 GB gratuito) |
| Cola | La tabla `documentos` con estados | Redis o colas gestionadas |
| Deduplicación | `fuente_id\|tipo_norma\|anio\|numero_norm` (o `NA\|<hash_corto>` si `N/A`) más hash de contenido | URL del PDF o clave sin manejo de `N/A` |
| Evaluación | Excel histórico como verdad de referencia | Revisión solo subjetiva |

## 4. Pendientes de investigación

- [ ] `robots.txt` y términos de uso de los 9 sitios fuente (Congreso, DNP/CONPES, SSPD, MME, UPME, DAPRE, CREG, MADS, Gestor del Mercado).
- [ ] Spike de acceso desde un runner de GitHub (bloqueo de IP, JavaScript, paginación, RSS o JSON) y desde Reflex Cloud.
- [ ] Spike de IA (T072): validar `google-genai` con salida estructurada Pydantic v2, PDF nativo y Google Search grounding; elegir modelos vigentes por rol y medir costos reales.
- [ ] Spike de Reflex (T073): autenticación con Supabase, `rx.upload`, tarea en segundo plano con progreso, límites del plan gratuito.
- [ ] Verificar la API vigente de Scrapling (`Fetcher`, `DynamicFetcher`, `auto_save`).
- [x] Obtener el Excel histórico de octubre de 2026 y las listas de valores (`Hoja5`): recibido (2026-11-11).
- [ ] Obtener 1–2 meses adicionales del Excel histórico para ampliar el conjunto de evaluación (T002).
- [x] Confirmar la URL de la ruta 1 (Senado) y el número real de rutas (C13): resuelto con la lista del cliente (23-nov-2026).
- [ ] Reverificar precios, modelos vigentes y límites antes de la fecha de contratación.
- [ ] Leer las rutas pendientes: CONPES (DNP), SSPD proyectos; y confirmar el acceso a MME definitivos y DAPRE (C24).
- [ ] Senado y Cámara: localizar el endpoint que llena la tabla y probar el botón "Descargar Listado" (T095).
- [x] Spike de Croma API (T105): validado el 2026-12-16 — CREG indexa hasta la circular **384** (cierra C22) y entrega `Documento_CREG` técnico en `documents[]` más `content.text` completo; la 4.ª URL (`loader.php?...&tipo=CI`) devuelve HTTP 200 con enlaces AZDigital; `/co/imprenta/diarios-search/v1` (Dataset, 1 crédito) solo lista ediciones sin búsqueda por texto (Diario Oficial queda en carga manual); `/co/imprenta/gaceta-documents-search/v1` (Dataset, 1 crédito) soporta `query` completo y alimentará `proyectos_ley` y ponencias en T106 (`gaceta_croma.py`).
- [ ] Tabla de equivalencias entre los estados de la Cámara (20) y los del Excel (16).

## 5. Hallazgos del Excel de octubre de 2026 y de los boletines de ejemplo (2026-11-11)

### 5.1 Estructura del Excel
Siete hojas, no cuatro: seis de datos y una de listas (`Hoja5`). Cada registro está en **una sola** hoja.

| Hoja | Registros en octubre | Columnas |
|---|---|---|
| Todos | 1 | Servicio \| Tema, Actividad, Entidad Emisora, Tipo de Norma, Tipo de Documento, Número, Fecha de Emisión o Publicación, Objeto, Highlights, Efectos, Ubicación |
| Energía | 2 | las mismas 11 |
| Gas | 15 (incluye combustibles líquidos y 3 boletines del Gestor del Mercado) | las mismas 11 |
| Proyectos | 12 | las mismas 11 |
| Actos Adminitrativos Particular | 4 | las mismas 11 (con "Fecha de Emsión") |
| Proyectos de Ley | 10 | Servicio, Actividad, Tema, Nro. Cámara, Nro. Senado, Fecha de última actualización en el CR, Tipo, Objeto, Highlights, Estado, Efectos, Ubicación; con tres filas combinadas de grupo ("Energías renovables y alternativas de menor impacto ambiental", "Tarifas", "Subsidios") |
| Hoja5 | (listas) | Emisor, Acción, Tipos, Efectos, Servicio, Tipo de Ley, Cadena, Estado |

Total de octubre: **44 registros** (34 de flujo y 10 proyectos de ley), con fechas del 1 al 31 de octubre.

### 5.2 Listas desplegables (hoja `Hoja5`)
- **Servicio (13):** Gas Combustible (General, Gas Natural, Gas Natural Licuado, Gas Licuado de Petróleo); Energía Eléctrica (General, Fuentes Convencionales, Fuentes Renovables, ZNI); Petróleo; Combustibles Líquidos; Biocombustibles; Hidrógeno; Todos.
- **Actividad / Cadena (7):** Producción, Generación, Transporte, Transmisión, Distribución, Comercialización, Otro. Las actividades de hidrógeno de la guía no están.
- **Entidad Emisora (11):** CR, CONPES, SSPD, MME, UPME, CREG, MHacienda, MADS, ANH, Otro, Gestor del Mercado.
- **Tipo de Norma (10):** Ley, Decreto, Resolución, Circular, D. CONPES, Acuerdo, Informe, Boletín, Auto, Otro.
- **Tipo de Documento (2):** Proyecto, Definitiva. **Efectos (4):** Modifica, Adiciona, Deroga, Ninguno.
- **Tipo de Ley (4)** y **Estado legislativo (16)**, de "Pendiente designar ponente para primer debate" a "Ley sancionada".
- Sin conectar a ninguna columna visible: la lista **Acción** (Analizar, Seguimiento, Memorando Análisis) y una lista Sí/No (C18).
- **Inconsistencias:** el rango de Tipo de Norma tiene 6, 8 o 10 valores según la hoja; la lista de Entidad tiene 10 u 11; y las listas traen erratas ("Pediente", "ponenete") y espacios sobrantes.

### 5.3 Cómo se diligencia hoy
- **Entidades (flujo):** CREG 19, MME 8, Gestor del Mercado 3, UPME 2, CR 1, Otro 1. **Tipos:** Resolución 19, Circular 9, Boletín 3, Decreto 2, Ley 1.
- **Efectos:** Ninguno 16, Deroga 6, Adiciona 5, Modifica 4, vacío 3. Es un solo valor: un proyecto que dice "modificar y adicionar" quedó como Modifica.
- **Servicio:** Gas Natural 12, Energía Eléctrica (General) 9, Combustibles Líquidos 9, Todos 2, GLP 1, Gas (General) 1. **Actividad:** "Otro" en 11 de 34 (32%).
- **Número:** 21 solo dígitos, 8 con espacio ("701 154"), 1 con barra ("294/26"), 2 "N/A" y 2 vacíos; hay números sin espacio para la misma serie ("701150", "502214").
- **Duplicados:** la Circular CREG 363 aparece dos veces en Gas (con Highlights distintos) y un proyecto del MME sobre plantas térmicas aparece dos veces en Proyectos con el mismo enlace.
- **Errores visibles:** Energía fila 2 tiene "Circular" en Tipo de Documento; una resolución del MME figura como 40583 con enlace a la 40585 (y el cese posterior cita la 40585); el proyecto CREG 701 161 tiene como texto de ubicación "701 162"; un proyecto no tiene fecha; 3 registros no tienen Efecto.
- **Rastros de herramientas de IA:** un Highlights empieza con "lights:" (un encabezado cortado) y tres enlaces conservan parámetros de seguimiento (`_gl`, `utm_source=chatgpt.com`).
- **Fecha:** una sola columna ("Fecha de Emisión o Publicación"); no hay dónde anotar el desfase entre emisión y publicación que advierte la guía.
- **Persona a cargo:** no existe como columna.

### 5.4 Redacción de las columnas
- **Highlights (44 celdas):** mediana de 111 palabras (unos 755 caracteres) y máximo de 216. 21 celdas no usan etiquetas (circulares simples con una frase, o un párrafo en los proyectos de ley); 14 usan 3 etiquetas, 4 usan 2, 4 usan 4 y una usa 5. El patrón es `Etiqueta: explicación`, una idea por línea. Los proyectos de ley llevan un párrafo con antecedentes y, a veces, una valoración.
- **Objeto:** casi siempre en infinitivo ("Establecer…", "Aprobar…", "Declarar…", "Modificar…"), es decir, el epígrafe "Por la cual se…" reescrito. Los proyectos de ley conservan el título oficial.
- **Ubicación:** 34 de 34 son hipervínculos. El texto visible a veces es una etiqueta ("CIRCULAR No. 363 de 2026 CREG"). Los destinos son la página contenedora de la CREG (`index.htm`), PDF directos (DAPRE, UPME, Bolsa Mercantil) o la ficha del MME; 3 llevan parámetros de seguimiento.
- **Comentario de revisión:** en Gas A3 hay un comentario que menciona a dos analistas: "ojo con la clasificación; combustibles líquidos es diferente a gas natural". Evidencia un flujo de revisión con comentarios y menciones.

### 5.5 Proyectos de ley: inventario vivo
Los 10 proyectos tienen fecha de última actualización en el Congreso entre el 19-nov-2025 y el 14-oct-2026: la hoja es un seguimiento de proyectos vigentes con su estado, no un flujo mensual. Todos son Ley Ordinaria; los estados van de "pendiente designar ponente" a "pendiente segundo debate en Plenaria". Uno de los proyectos del Congreso (294/26) quedó registrado en Proyectos en lugar de en Proyectos de Ley (C17).

### 5.6 Fuentes que aparecen en el Excel y no en la guía
Bolsa Mercantil (Gestor del Mercado de gas, `bmcbec.com.co`; 3 boletines en octubre), Ministerio del Interior (proyecto de decreto de consulta previa), `normograma.com` y las páginas del Congreso para proyectos de ley, y las entidades MHacienda y MADS en la lista de emisores. **DAPRE** funciona como fuente de decretos (el Decreto 1491 se registra como emitido por el MME con enlace a DAPRE), no como emisor.

### 5.7 Boletines de ejemplo

| Aspecto | CCB Boletín Normativo No. 04 (sep-2026) | Kilovatio 360º, Radar (oct-2026) | Boletín Ley de Biogás y Biometano |
|---|---|---|---|
| Firma | **Viable Consultores** | Madero Asociados con la Cámara de Comercio de Barranquilla | Óptima Consultores |
| Tipo | Boletín mensual de actualidad normativa | Radar mensual con priorización | Boletín temático sobre un solo proyecto (PL 176 de 2025) |
| Extensión | ~2.100 palabras; sin tablas; 12 enlaces | ~3.900 palabras; 20 tablas de maquetación; 29 enlaces | ~2.050 palabras; 25 imágenes; notas al pie |
| Estructura | Introducción y aviso; secciones por servicio (Energía Eléctrica, Gas Natural, GLP, Combustibles líquidos), luego por entidad (MME, CREG, UPME, Congreso); ítems "Tipo \| Título" con párrafos narrativos y "Consulte la norma" | Tema del mes y dato destacado; resumen de novedades; ítems numerados con marca de prioridad alta, "Qué implica", texto y fuentes oficiales; recuadros de "Relevancia práctica"; formulario de consultas | Generalidades; oportunidades; relevancia; antecedentes y trámite; particularidades por tema; reglamentación; conclusiones por tipo de agente y recomendaciones |
| Elementos de firma | Encabezado "Privado y Confidencial"; pie con el sitio web; estilos propios (`VC …`); línea "elaborado por … bajo la dirección de …"; número de edición | Pie con paginación; datos de contacto | Aviso legal; página comercial final |

Observaciones:
- **Solo el primero es de Viable.** Los otros dos son de otras firmas; sirven como referencia de contenido y de formato, no como plantilla de la firma (C9).
- El boletín de Viable agrupa por las mismas categorías de la lista de Servicio del Excel y escribe cada ítem con un **título descriptivo** distinto del Objeto, más texto narrativo derivado de los Highlights. No incluye todos los registros del mes: es una selección.
- Aparecen discrepancias entre documentos que una persona debe detectar: el boletín de Viable cita el proyecto de ley 240 "de 2024" y un proyecto del MME publicado "el 3 de septiembre de 2024", mientras el radar de Madero indica 2026 en ambos casos.


### 5.8 Hallazgos de la plataforma estática del cliente en Netlify y su Instructivo (corte diciembre 2026, `2026-12-03`)
El cliente compartió el instructivo (`VC_Instructivo Control Normativo_B_26.12.03.docx`) y el código fuente publicado en `vc-control-normativo.netlify.app`. Es un archivo HTML autocontenido generado con Claude a partir del Excel de cada corte (mediante una versión local de edición que reemplaza `index.html` cada mes en Netlify, sin backend, sin IA de captura y sin acumulación histórica).

Hallazgos funcionales y de datos relevantes para la plataforma nueva (Opción A):
- **Arquitectura de módulos aprobada funcionalmente por el equipo:** *Inicio* (dashboard ejecutivo con 4 KPIs por módulo y sector, 13 energéticos agrupados en 4 bloques y pulso diario del mes), *Inventario normativo* (definitivas), *Proyectos regulatorios* (con columna `Comentarios hasta` y distinción de no vigencia), *Proyectos de ley* (tablero Kanban de 5 etapas —1.er debate a Sanción— + tabla + etiqueta `Reciente` ≤ 30 días), *Actos particulares* y **Trazabilidad** (mapa bipartito + *Cambios en trámite* + *Pendientes de documentar* + tabla con cita textual).
- **Trazabilidad normativa:** Usa 7 tipos de relación (`Modifica`, `Adiciona`, `Deroga`, `Subroga`, `Sustituye`, `Referencia`, `Relacionado`), con cita textual obligatoria (`evidencia`), detección automática por regex sobre `Objeto`/`Highlights` marcada como *"Detectada en el texto, pendiente de revisión"*, y alertas de registros con efecto fuerte sin norma afectada.
- **Proyección 2027 — Balance Normativo Anual:** El instructivo (§7) plantea acumular los cortes mes a mes desde enero de 2027 para medir producción regulatoria por entidad/sector/energético, normas más intervenidas, conversión de proyectos a definitivos y avance legislativo, sugiriendo añadir columnas de `Disposición afectada` y `Tipo de relación`.
- **Evolución real de datos frente a octubre:**
  - Aparece el valor **`Varios`** en Actividad (en 3 de 6 normas definitivas de diciembre).
  - **Hidrógeno** está ubicado explícitamente en el grupo **Transversales** (`sectores: ["electrico", "hidrocarburos"]`), aclarando C3.
  - **Actos particulares** se definen como actuaciones dirigidas a agentes o mercados específicos (ajustes de planes de inversión, mercados relevantes y cargos de distribución), aclarando C16.
  - **Circular CREG 380** enlaza a `creg.gov.co/loader.php?lServicio=Documentos&lFuncion=infoCategoriaConsumo&tipo=CI`, revelando la URL de circulares recientes (C22).
  - **Highlights flexibles:** admiten párrafo narrativo sin etiqueta (`t: null`), sub-viñetas anidadas (`sub[]`, ej. Circular UPME 123) y más de 5 ítems en casos complejos (6 en el PL Reforma Tributaria).
  - **Múltiples URLs o referencia textual:** un registro puede traer >1 URL (Circular UPME 123 trae 2 PDFs) o solo texto de referencia sin URL (`gc_1400_2025.pdf`), y un campo `titulo` corto separado de `objeto`.
- **Identidad visual:** Aunque el HTML de Netlify usa paleta/tipografía propia de la firma, la nueva plataforma en Reflex sigue **exclusivamente `DESIGN.md`** del repositorio (decisión del equipo de desarrollo).

## 6. Implicaciones para el SDD

| Hallazgo | Cambio en el conjunto |
|---|---|
| Cinco pestañas de flujo + Proyectos de Ley en tabla propia | `pestana_flujo` (5 valores) + `proyectos_ley`, BR-006, BR-007, D14, D15 |
| Actos de empresa registrados en su propia pestaña | US2 escenario 2b, `acto_particular`, FR-007, BR-001, C16 |
| Listas desplegables reales | Enums de Servicio (13), Entidad (11), Tipo de Norma (10), Actividad, Estado legislativo (16); C4 casi resuelta |
| Un solo valor de Servicio, Actividad y Efecto | Se abandonan los arreglos de la v2 |
| Proyectos de ley como inventario vivo con revisión | US10, FR-034, BR-011, `proyectos_ley` (`estado_revision`, `alerta_cambio_estado`), historial, D15 |
| Highlights con etiquetas, de 1 a 5 ideas | FR-013, `highlights.ideas[{etiqueta,texto}]` |
| Objeto en infinitivo; título del boletín aparte | FR-003, FR-036, BR-008, `epigrafe` y `titulo_boletin` |
| Duplicados, números inconsistentes y `N/A` | FR-002, FR-033, BR-010, `numero_norm`, `clave_dedupe` con año/hash, advertencias en revisión |
| Una sola columna de fecha | FR-022 y mapeo de exportación |
| Excel con listas x14 | D16: exportación construida desde cero |
| Comentarios con menciones y roles de dirección | FR-035, rol Director/a, `comentarios` |
| Estructura del boletín, notas y artículos | US8, FR-023, `boletines` (`tipo_producto`) y `boletin_items` |
| Rutas JS en servidor de 1 GB | `fuentes.requiere_actions`, ejecución exclusiva en GitHub Actions (D10) |
| Trazabilidad y control de costo en IA | `analisis_ia.etapa`, `google-genai` tras interfaz (D4), cortacircuitos mensual (D5) |
| CREG (~56% del volumen) disponible como Dataset síncrono gratuito en Croma API | D20: adaptador `creg_croma.py` + `croma_client.py` (respaldo `creg.py` ante `402`), monitoreo `X-RateLimit-Remaining`, Imprenta Nacional (T105/T106) |
| Plataforma estática Netlify del cliente + proyección Balance 2027 | Opción A (D21): sistema unificado en Reflex + Supabase (reemplaza Excel y Netlify) con diseño regido por `DESIGN.md`; D22: `relaciones_normativas` con evidencia obligatoria; `actividad` añade `varios`; `highlights` flexibles con `sub[]`; `corte_mes` acumulativo; Kanban de 5 etapas en `proyectos_ley` |
