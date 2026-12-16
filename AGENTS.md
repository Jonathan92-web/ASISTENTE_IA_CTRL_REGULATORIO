# AGENTS.md — Control Normativo Energético

App web con IA que captura, filtra, analiza y pre-registra normativa del sector energético colombiano (electricidad, gas combustible, hidrógeno y combustibles relacionados) para Viable Consultores. Reemplaza tanto el Excel mensual en SharePoint como el sitio estático de consulta en Netlify con una plataforma dinámica única (consulta ejecutiva + trazabilidad + histórico acumulativo + backoffice con IA). Una persona siempre aprueba antes de publicar en consulta o exportar.

> Este archivo lo leen Google Antigravity IDE (desde la v1.20.3), Claude Code (mediante `CLAUDE.md`) y otras herramientas. Si Antigravity necesita reglas propias, van en `GEMINI.md`, que tiene mayor prioridad.

## Flujo de trabajo: Desarrollo Basado en Especificaciones (SDD)

Antes de escribir código, en este orden:

1. Lee `specs/constitution.md` (principios no negociables).
2. Lee `specs/001-control-normativo/spec.md` (qué y por qué), luego `plan.md`, `data-model.md`, `research.md` y `DESIGN.md` (única fuente de verdad para diseño visual e interfaz).
3. Trabaja **solo** una tarea de `tasks.md` a la vez, en orden de fase. Marca `[x]` al terminar.
4. Si el cambio altera comportamiento, **actualiza primero `spec.md`**, luego `plan.md`, `data-model.md` y `tasks.md`, y después el código.
5. Si algo dice `[NEEDS CLARIFICATION]` sin valor por defecto provisional en `spec.md` §12, no lo implementes: pregunta.
6. Las pruebas de una historia se escriben antes que su implementación y deben fallar primero.
7. Al cerrar una tarea, verifica el gate de su fase antes de pasar a la siguiente.

Si el código y la spec discrepan, la spec manda hasta que se enmiende.

## Estructura

```
AGENTS.md            reglas para agentes (principal)
DESIGN.md            sistema de diseño e identidad visual de la interfaz (única fuente visual)
CLAUDE.md            importa AGENTS.md
GEMINI.md            reglas opcionales específicas de Antigravity IDE
specs/               constitución y especificaciones (001-control-normativo/)
supabase/migrations/ SQL (única fuente del esquema) y pruebas RLS
normativo/           NÚCLEO: sources, ia, pipeline, exportes, importadores, jobs (sin dependencia de Reflex)
normativo_web/       app Reflex: estado/ y paginas/ (capas delgadas que llaman al núcleo)
tests/  eval/        pruebas con fixtures y evaluación de IA
.github/workflows/   CI e ingesta programada
```

## Stack (Python 3.11+ en todo)

- Interfaz: Reflex (se despliega en Reflex Cloud con `reflex deploy`).
- Datos, auth y archivos: Supabase (Postgres, Auth, Storage) con `supabase-py`.
- Fuentes y scraping: **Croma API** (REST síncrono, endpoints de Dataset a 1 crédito/solicitud, plan Free dedicado) como fuente primaria para **CREG** (y opcionalmente Imprenta Nacional / Diario Oficial según T105), implementada en `normativo/sources/creg_croma.py` tras la misma interfaz `Scraper`, con respaldo en Scrapling (`sources/creg.py`). **Scrapling** (`Fetcher` por defecto; `DynamicFetcher` solo si la ruta lo exige y **solo en GitHub Actions** si `requiere_actions = true`) para el resto de las entidades. No usar el servidor MCP ni trabajos asíncronos de Croma dentro del pipeline determinista.
- IA: SDK oficial `google-genai` sobre Gemini (o `google-antigravity` si se activa como adaptador alternativo), **solo a través de `normativo/ia/cliente.py`**. Salida estructurada con Pydantic v2. PDF enviado de forma nativa; `python-docx` para Word. Incluye cortacircuitos de gasto mensual.
- Programación: GitHub Actions (cron `0 11 * * 1`, lunes 6:00 a.m. Colombia, y recomendado `0 11 * * 2-5`, martes a viernes, con recuperación automática desde la última corrida exitosa) más disparo manual desde el panel. Sin scheduler embebido en el proceso web.
- Exportación: `docxtpl` y `openpyxl`/`pandas`.

## Comandos

> Completar o ajustar al crear los proyectos (T010, T011).

```bash
uv sync
uv run ruff check .
uv run mypy normativo normativo_web
uv run pytest
uv run python -m normativo.jobs.cli ingesta --desde YYYY-MM-DD
uv run python -m normativo.jobs.cli evaluar
uv run reflex run            # desarrollo de la interfaz
supabase start && supabase db reset
```

## Reglas duras

- **La IA propone, una persona decide:** solo `aprobado` es visible en las vistas de consulta ejecutiva y exportable. La IA nunca escribe en registros aprobados.
- **Triage conservador:** ante la duda, `dudoso`. Si en análisis resulta `relevancia = 'ninguna'`, pasa igual a `pendiente_revision` con aviso visible. Nunca borres documentos; descarta con categoría y motivo, restaurable.
- **`analisis_ia` es inmutable y por etapa:** cada llamada de IA (`triage`, `analisis`, `redaccion`) crea su propia fila versionada e inmutable, nunca un UPDATE.
- **Un solo núcleo:** la lógica de negocio vive en `normativo/`. Las clases de estado de Reflex y los jobs solo llaman al núcleo; no dupliques lógica en la interfaz.
- **Una sola corrida de scraping a la vez:** cron y botón manual pasan por el mismo bloqueo (`pipeline/bloqueo.py`). La carga manual de archivos (`documento_subido`) no bloquea ni es bloqueada por el scraping.
- **Modelos por configuración y tope de gasto:** nunca escribas un identificador de modelo (`gemini-...`) en el código. Se leen por rol desde variables de entorno. Cambiar de modelo exige repetir la evaluación (`eval/`). `ia/cliente.py` detiene llamadas automáticas si se supera el tope mensual configurado.
- **IA y APIs externas detrás de interfaces:** no importes `google.genai` ni `google.antigravity` fuera de `normativo/ia/`, ni llames directamente a `api.croma.run` fuera de `normativo/sources/croma_client.py`.
- **Highlights:** guía de estilo de 1 a 5 ideas (con etiqueta opcional `t`, explicación `x` y sub-viñetas opcionales `sub[]`, o párrafo narrativo en circulares/proyectos de ley), preservando `highlights_raw`. No bloquees en SQL si un documento complejo requiere más de 5 ideas.
- **Objeto y título:** el Objeto va en infinitivo a partir del epígrafe ("Por la cual se establece…" pasa a "Establecer…"); los proyectos de ley conservan el título oficial. Cada registro puede llevar un `titulo` corto descriptivo para consulta y un `titulo_boletin` para productos editoriales.
- **Trazabilidad normativa sin alucinaciones:** nunca inventes relaciones normativas (`relaciones_normativas`) que no tengan cita textual literal (`evidencia`) en el documento o en los metadatos oficiales (`amendments[]` de Croma). Toda relación detectada automáticamente se marca `detectada_auto = true` y `revisada = false` hasta validación humana.
- **Actos particulares:** los actos que resuelven la solicitud de una empresa no se descartan; se marcan `acto_particular = true` y van a la pestaña Actos Administrativos Particular.
- **Proyectos de ley:** son un inventario vivo (se actualizan, no se duplican por mes) y viven en su propia tabla (`proyectos_ley`), con estado de revisión e historial legislativo.
- **Excel de salida:** se construye desde cero con `openpyxl`. Nunca abras y re-guardes el Excel de la firma con `openpyxl`: elimina sus listas desplegables.
- **Calidad de datos:** normaliza el número, limpia los parámetros de seguimiento de las URL (`_gl`, `utm_*`), recalcula advertencias al editar y advierte de duplicados antes de aprobar.
- **Fechas:** emisión y publicación van separadas; `alerta_desfase_fechas` se calcula (en pipeline y al editar), no se escribe a mano. `numero = 'N/A'` en proyectos sin numeración.
- **Clave de deduplicación:** `fuente_id|tipo_norma|anio|numero_norm` cuando hay número, o `fuente_id|tipo_norma|NA|<hash_corto>` cuando `numero = 'N/A'`, no la URL del PDF. La URL de ubicación apunta a la página que agrupa los documentos relacionados.
- **Taxonomía:** no inventes valores. Salen de las listas desplegables del Excel (`Hoja5`) más `Varios` en Actividad (usado en el corte de diciembre 2026) y se definen en `data-model.md`. Servicio, Actividad, Efecto y pestaña son valores únicos; combustibles líquidos no es gas natural; Hidrógeno pertenece al grupo Transversales (sectores eléctrico e hidrocarburos).
- **Archivos:** solo se guardan en Storage los documentos cargados por usuarios (`documentos-subidos`) y los borradores Word generados (`productos-generados`); los PDF capturados no se guardan, se enlaza la fuente oficial.
- **Croma API:** usa una cuenta Free dedicada exclusivamente al pipeline (nunca compartida con clientes MCP del equipo legal para evitar agotar los 1.500 créditos/mes). Registra `X-RateLimit-Remaining` en `runs.detalle`, alerta si baja de 200 créditos y maneja HTTP `402` activando el respaldo HTML (`sources/creg.py`).
- **Fuentes:** respeta robots y términos. `Fetcher` simple por defecto; no uses `StealthyFetcher` para esquivar bloqueos. User-Agent identificado, límite de velocidad y reintentos con espera. Rutas con `requiere_actions = true` (Playwright/JS) corren solo en GitHub Actions, nunca en el servidor Reflex de 1 GB. No automatices Notinet ni LexBase. De compilaciones editoriales protegidas (Secretaría del Senado) guarda solo metadatos y enlace. Cada scraper devuelve las clasificaciones que publica la fuente (serie CREG, área UPME, sector foro MME, comisión Congreso, tipo boletín Gestor) como `pistas`; úsalas antes del LLM.
- **Prompts:** viven en `normativo/ia/prompts/` versionados. Ningún prompt ni modelo nuevo se libera sin informe en `eval/informes/`.

## Reflex: notas de implementación

- **Diseño visual:** sigue estrictamente `DESIGN.md` en la raíz del repositorio para colores, tipografía, espaciado y componentes. No copies la paleta ni tipografías del prototipo estático anterior en Netlify.

- Las tareas largas usan `@rx.event(background=True)` y modifican el estado con `async with self:`.
- Las clases `State` no contienen reglas de negocio; llaman al núcleo.
- La interfaz usa la sesión de cada usuario (JWT de Supabase) para respetar RLS.

## Seguridad

- Nunca pongas claves ni tokens en el repositorio. Usa variables de entorno y GitHub Secrets.
- La `service_role` de Supabase y `CROMA_API_KEY` solo se usan dentro de `normativo/` (pipeline). Jamás en `normativo_web/` ni en el navegador.
- RLS activo en todas las tablas. Cada migración nueva incluye sus políticas.
- Documentos reales de la firma solo con Gemini bajo facturación activa; el nivel gratuito es solo para documentos públicos de prueba.
- Repositorio privado: los prompts contienen la metodología interna del cliente.

## Convenciones

- Idioma: interfaz, mensajes y documentación en español; nombres de archivos y de código sin tildes ni eñes.
- Commits pequeños que referencian la tarea: `T024: scraper CREG resoluciones`.
- Los scrapers siempre tienen fixture HTML y test antes del código.
- Cambios de esquema solo mediante migración en `supabase/migrations/`.
- No agregues dependencias ni servicios sin registrarlos como decisión en `plan.md` (constitución VII).

## Glosario

| Término | Significado |
|---|---|
| Control Normativo | Proceso de búsqueda, análisis y registro de normativa del sector |
| Highlights | Resumen ejecutivo del documento: párrafo o lista de ideas (guía: 1–5) con etiqueta y sub-viñetas opcionales |
| Trazabilidad normativa | Grafo y registro de relaciones (`Modifica`, `Adiciona`, `Deroga`, `Subroga`, `Sustituye`, `Referencia`, `Relacionado`) respaldadas siempre por cita textual (`evidencia`) |
| Corte mensual | Periodo `YYYY-MM` al que pertenece cada registro; se acumulan mes a mes para el Balance Normativo Anual |
| Triage | Filtro inicial que descarta lo que el procedimiento manda no registrar |
| Efectos | Modifica, Adiciona, Deroga, Ninguno (un solo valor) |
| Pestaña de destino | Una por registro de flujo (`todos`, `energia`, `gas`, `proyectos`, `actos_particulares`); la 6.ª pestaña (`Proyectos de Ley`) se alimenta de `proyectos_ley` |
| Origen de captura | `automatico_programado`, `manual_boton` o `documento_subido` |
| Proyecto vs definitivo | Documento en consulta frente a norma ya expedida |
| Ubicación | URL de la página que reúne la norma y sus documentos relacionados |
| Entidades emisoras | CR (Congreso), CONPES, SSPD, MME, UPME, CREG, MHacienda, MADS, ANH, Gestor del Mercado, Otro (DAPRE es fuente de publicación de decretos, no emisor) |
