# Tareas: Control Normativo Energético

**Feature:** `001-control-normativo` · **Spec:** [spec.md](./spec.md) · **Plan:** [plan.md](./plan.md) · **Modelo:** [data-model.md](./data-model.md)

## Cómo leer este archivo

- `- [ ] T### [P] [US#] Descripción — ruta` · `[P]` = se puede hacer en paralelo con otras `[P]` de la misma fase.
- `[US#]` y `FR-###` enlazan con la spec. Una tarea sin referencia a la spec no debería existir.
- **Pruebas primero (TDD):** las tareas de test de cada historia van antes que su implementación y deben fallar al inicio.
- Cada fase termina en un **gate**: si no se cumple, no se avanza.
- No se implementa nada marcado `[NEEDS CLARIFICATION]` bloqueante en `spec.md` §12.1 hasta resolverse; los ítems de §12.2 usan su valor por defecto provisional salvo instrucción contraria del cliente.
- **IDs estables:** las tareas conservan su número aunque cambien o se retiren; las nuevas de la v6.0 son T107 en adelante y aparecen dentro de su fase.

---

## Fase 0: Descubrimiento y spikes (3–4 días)

- [ ] T001 Enviar al cliente la lista priorizada de aclaraciones pendientes (bloqueantes de `spec.md` §12.1 y confirmación rápida de defaults en §12.2; C13 ya está resuelta) y registrar respuestas — `spec.md` §12
- [ ] T002 Ya se recibió el Excel de octubre de 2026 (7 hojas y `Hoja5`). Solicitar 1–2 meses adicionales para la evaluación y confirmar que las listas de `Hoja5` son las vigentes — `eval/data/` (C4)
- [ ] T003 Crear cuentas a nombre del cliente: Supabase, Reflex Cloud, GitHub, Google Cloud con facturación para Gemini (con límite y alerta de presupuesto) y una cuenta dedicada de Croma API (plan Free, exclusiva para el pipeline) — constitución VIII, D20
- [ ] T004 [P] Revisar `robots.txt` y términos de uso de los 9 sitios fuente (Congreso, DNP/CONPES, SSPD, MME, UPME, DAPRE, CREG, MADS, Gestor del Mercado); documentar el resultado — `research.md` §1
- [ ] T005 [P] Spike por ruta (17 rutas, 19 direcciones; el 23-nov ya se leyeron 13, ver `research.md` §1): estático o JavaScript, endpoint o descarga, paginación, formato de fechas; verificar la API vigente de Scrapling — `research.md` §1
- [ ] T006 Probar acceso a cada ruta desde un runner de GitHub Actions y desde Reflex Cloud (bloqueo de IP y memoria) — `research.md` §1
- [ ] T007 Confirmar con el cliente las rutas que no se pudieron leer (CONPES, SSPD proyectos, MME definitivos, DAPRE) y las preguntas C20 a C24 — `research.md` §1
- [ ] T008 Decidir plan de Reflex Cloud (gratuito o Pro, D6), confirmar corte v1 (MVP) vs v2 (`plan.md` §13) y fijar el alcance final de rutas
- [ ] T072 Spike de IA: con `google-genai` (y opcionalmente `google-antigravity` si se requiere evaluar) validar salida estructurada Pydantic v2, PDF nativo y Google Search grounding con 5 documentos reales; medir latencia y costo; elegir los modelos vigentes por rol y confirmar instalación en Actions y Reflex Cloud — `research.md` §2 (D4, D5)
- [ ] T073 Spike de Reflex: login con Supabase en el estado, `rx.upload` de PDF y Word, tarea en segundo plano con barra de progreso, tabla con paginación en servidor, estructura `normativo_web/` y límites de la máquina (1 GB) — `research.md` §2 (D6, D11)
- [x] T105 [P] Spike de Croma API y Scrapling CREG (plan Free): probar `POST /co/creg/acts-search/v1` y `/co/creg/act/v1` (circulares 363–384, `particular_resolution`, `amendments[]`, `documents[]` con `Documento_CREG` técnico), Imprenta Nacional (`diarios-search/v1` solo lista ediciones sin búsqueda de texto → Diario Oficial manual; `gaceta-documents-search/v1` Dataset 1 crédito con `query` validado para T106) y `Fetcher` en las 3 rutas del gestor CREG + 4.ª URL de circulares (`creg.gov.co/loader.php?lServicio=Documentos&lFuncion=infoCategoriaConsumo&tipo=CI`, HTTP 200 con enlaces AZDigital) — `scripts/spike_t105_creg_croma.py`, `research.md` §1–§2 (D20)
- [ ] T074 Solicitar al cliente las plantillas Word corporativas (boletín, nota de prensa, artículo). Usar el boletín CCB No. 04 como base (estilos `VC`, encabezado y pie) y confirmar si los boletines de Madero y de Óptima son solo referencia — C9

**Gate 0:** bloqueantes de `spec.md` §12.1 resueltas (C3, C4, C5, C6, C8, C9, C11, C12, C16, C22, C24); matriz de 17 rutas con dificultad, `requiere_actions` y estado; modelos elegidos, SDK de IA y Croma API (T105) validados; Excel adicional y plantillas recibidos.

## Fase 1: Fundaciones (3–4 días)

- [x] T009 Crear monorepo privado Python con la estructura de `plan.md` §5, incluyendo `AGENTS.md`, `DESIGN.md`, `CLAUDE.md` y (si aplica) `GEMINI.md` — raíz
- [x] T010 [P] Inicializar el paquete `normativo` (núcleo) con `uv`, `pytest`, `mypy` y `ruff`; sin dependencia de Reflex — `normativo/`, `pyproject.toml` (principio XI)
- [ ] T011 [P] Inicializar la app Reflex `normativo_web` con `rxconfig.py`, importando el núcleo — `normativo_web/`
- [x] T012 Migración 001: enums (`pestana_flujo`, `etapa_ia`, `tipo_producto`, `tipo_relacion`, `actividad` con `'varios'`) y tablas según `data-model.md` v6 (incluye `relaciones_normativas`, `corte_mes`, `titulo`, `urls_ubicacion`, `ubicacion_texto`, `fecha_limite_comentarios`, `proyectos_ley` con `estado_revision`/`etapa_orden`, `analisis_ia` por etapa, `comentarios` y `boletines`) — `supabase/migrations/001_modelo.sql`
- [x] T013 Migración 002: restricciones (`CHECK` de exclusividad mutua, `evidencia` no vacía en `relaciones_normativas`, `highlights` flexible por etapa), índices, índice único parcial de corrida `en_curso` solo para scraping y vistas (6 pestañas + consulta ejecutiva + _Pendientes de documentar_ + Balance Anual) — `supabase/migrations/002_vistas.sql`
- [x] T014 Migración 003: políticas RLS por tabla (incluyendo `relaciones_normativas`, `proyectos_ley`, `boletines` y `comentarios`) — `supabase/migrations/003_rls.sql` (NFR-002)
- [x] T015 Prueba de RLS: usuario sin sesión, inactivo, analista, director y admin — `supabase/tests/` (FR-028)
- [ ] T016 Auth con Supabase integrado al estado de Reflex: login, sesión por usuario (JWT), roles (analista, director, admin) e iniciales — `normativo_web/estado/sesion.py` (FR-028, FR-029, D11)
- [ ] T017 [P] CI: `ruff`, `mypy` y `pytest` — `.github/workflows/ci.yml`
- [ ] T018 [P] Bocetos de lista con 6 vistas, revisión, cargar y exportar — `specs/001-control-normativo/wireframes/`
- [x] T019 Cargar en `fuentes` las 17 rutas del cliente más Imprenta Nacional (Croma API), dejando activas para el MVP únicamente las rutas de **CREG** e **Imprenta Nacional** (`activa = true`) y el resto en `activa = false` hasta su activación una por una en Fase 5 — `supabase/seed.sql`
- [x] T075 Crear los buckets privados `documentos-subidos` y `productos-generados` con sus políticas de acceso — `supabase/migrations/004_storage.sql` (FR-021, NFR-004)

**Gate 1:** migraciones aplican en limpio; login e invitación funcionan desde Reflex; pruebas de RLS en verde; CI pasa `ruff`, `mypy` y `pytest`.

## Fase 2: Ingesta MVP — CREG y Gaceta del Congreso (3–4 días) — US1, US10

- [x] T020 [US1] Definir la interfaz `Scraper` y el tipo `ItemCrudo` (con `pistas` y `anexos`) — `normativo/sources/base.py` (FR-003, FR-040)
- [x] T021 [US1] Capa de acceso con Scrapling: `Fetcher` simple por defecto, navegador solo si la ruta lo exige y robots lo permite; User-Agent identificado, límite de velocidad, reintentos con espera creciente y tiempos máximos — `normativo/sources/http.py` (NFR-007, D10)
- [x] T022 [P] [US1] Guardar fixtures JSON de Croma API (CREG: búsqueda, acto con `Documento_CREG`, particular, `amendments[]`, error `402`; y Gaceta del Congreso) y fixtures HTML del respaldo CREG (gestor + `loader.php?...&tipo=CI`) — `tests/fixtures/`
- [x] T023 [P] [US1] Tests TDD previos de `croma_client.py` (manejo de `X-RateLimit-Remaining`, caché y `402`), mapeo `creg_croma.py` (`particular_resolution`, `gazette_date`, `amendments[]`), mapeo `gaceta_croma.py` (Gaceta del Congreso para `proyectos_ley` y ponencias), parseo HTML del respaldo CREG y `clave_dedupe` (incluyendo `N/A` y cambio de año); deben fallar al inicio — `tests/test_sources/`, `tests/test_db.py`
- [x] T024 [US1] Cliente Croma REST (`croma_client.py`) y adaptador primario CREG (`creg_croma.py`) sobre `acts-search/v1` y `act/v1`: resoluciones, actos particulares (`particular_resolution`), proyectos y circulares con fechas separadas (`issued_at`, `published_at`, `gazette_date`), `amendments[]`, `documents[]` (incluido `Documento_CREG` técnico) y registro de `X-RateLimit-Remaining`; más respaldo HTML en `creg.py` (gestor + `loader.php?...&tipo=CI`) ante HTTP `402` — `normativo/sources/croma_client.py`, `normativo/sources/creg_croma.py`, `normativo/sources/creg.py` (FR-001, FR-003, FR-040, D20)
- [x] T106 [US10] Adaptador Imprenta Nacional — **Gaceta del Congreso** vía Croma API (`POST /co/imprenta/gaceta-documents-search/v1`, Dataset de 1 crédito) para alimentar `proyectos_ley` y sus ponencias (Diario Oficial queda en carga manual tras T105) — `normativo/sources/gaceta_croma.py` (FR-001, FR-034, D20)
- [x] T026 [US1] Calcular `clave_dedupe` (con año y `numero_norm`, o hash corto si `N/A`) y `contenido_hash`; upsert idempotente; registrar `origen_captura` — `normativo/db.py` (FR-002, FR-030, D9)
- [x] T027 [US1] Entrada de archivos: soporte a texto limpio provisto por API (p. ej. `content.text` de Croma) combinado con descarga en memoria de anexos/memorias justificativas; descarga en memoria del PDF para scrapers HTML, hash de contenido, lectura de Word con `python-docx`, tope de páginas para PDF muy largos — `normativo/pipeline/entrada.py` (D12, D20)
- [x] T028 [US1] Recuperación: `since` = última corrida exitosa; registrar corrida con latido y contadores de progreso — `normativo/pipeline/runner.py` (FR-024, FR-026)
- [ ] T029 [US1] Workflow de ingesta con cron `0 11 * * 1` (lunes 6:00 a.m. Colombia) y, según C12, `0 11 * * 2-5` (martes a viernes), más `workflow_dispatch` (general o por fuente) — `.github/workflows/ingesta.yml` (FR-001, FR-027)
- [x] T030 [US1] Test de idempotencia y concurrencia: dos corridas seguidas no duplican (incluyendo `N/A`); dos corridas de scraping simultáneas se bloquean, pero una carga `documento_subido` corre en paralelo — `tests/test_pipeline/` (SC-004, FR-027)
- [ ] T031 [US1] Test canario en vivo por fuente — `tests/canary/` (FR-025)
- [ ] T032 [US1] Carga de histórico CREG y Gaceta del Congreso desde la fecha acordada (C8) — `normativo/jobs/cli.py ingesta --desde`
- [x] T077 [US1] Bloqueo de corridas de scraping: una sola `en_curso` (`cron_programado` / `manual_boton`) con latido; corrida sin latido por 15 min pasa a `fallida`; `documento_subido` no bloquea — `normativo/pipeline/bloqueo.py` (FR-027, principio VI)
- [ ] ~~T078~~ **[RETIRADA en v5]** APScheduler embebido eliminado por decisión D7 (se mantiene GitHub Actions con recuperación por `since` + botón manual).
- [ ] T079 [P] [US1] Probar `auto_save` de Scrapling con fixtures modificadas y documentar sus límites — `tests/test_sources/`

**Gate 2:** dos semanas de histórico CREG y Gaceta del Congreso cargadas; respaldo HTML CREG validado; re-ejecutar no duplica (ni siquiera proyectos `N/A`); una corrida perdida se recupera; dos disparos simultáneos de scraping se bloquean sin bloquear cargas manuales.

## Fase 3: IA, triage y análisis (6–8 días) — US2, US3

- [ ] T033 [US2] Esquemas Pydantic v2 de triage, análisis, relaciones normativas y redacción: Servicio, Actividad (incluye `varios`), Efecto, `pestana_flujo`, Highlights flexibles (`etiqueta`, `texto`, `sub[]`, `contexto`), `titulo`, Objeto en infinitivo, `titulo_boletin`, `acto_particular` y `relaciones[]` con `evidencia` textual obligatoria — `normativo/ia/esquemas.py` (FR-006, FR-013, FR-020, FR-036, FR-043)
- [ ] T034 [P] [US2] Tests unitarios previos (TDD) de reglas de título, pistas, trazabilidad normativa (extracción de `amendments[]`, detector regex, rechazo de relaciones sin `evidencia` y detección de _Pendientes de documentar_), calidad de datos, `alerta_desfase_fechas`, `relevancia = ninguna` a revisión y cortacircuitos mensual de gasto — `tests/test_reglas.py`, `tests/test_trazabilidad.py`, `tests/test_calidad.py`, `tests/test_ia_cliente.py`
- [ ] T035 [US2] Reglas de título que proponen exclusión sin descartar solas y marcan actos de empresa particular como `acto_particular = true` (no se descartan); incluye documentos recurrentes sin efecto regulatorio (Gestor, CREG) y `fuera_de_alcance` (minería) — `normativo/pipeline/reglas.py` (FR-007, FR-008, BR-001)
- [ ] T036 [US2] Prompt de triage v1 con las categorías (`giro_pago`, `administrativo_entidad`, `informativo`, `fuera_de_alcance`), enrutamiento de `acto_particular` y regla "ante duda, dudoso" — `normativo/ia/prompts/triage.v1.md`
- [ ] T076 Interfaz propia de IA (`ia/cliente.py`), lectura de modelos por rol (`triage`, `analisis`, `redaccion`) desde variables de entorno y cortacircuitos mensual de gasto consultando `analisis_ia` — `normativo/ia/cliente.py`, `normativo/config.py` (D4, D5, NFR-001, principio XII)
- [ ] T037 [US3] Constructor de entrada: PDF del acto más memoria justificativa o documento base si existen como anexos; tope de páginas — `normativo/pipeline/entrada.py` (BR-005)
- [ ] T038 [US3] Prompt de análisis v1: propósito, motivación, efecto, relaciones normativas con cita textual literal obligatoria (`evidencia`, prohibido inventar relaciones), acciones, relevancia, servicio, actividad (incluye `varios`), pestaña, `titulo`, Objeto en infinitivo, `titulo_boletin` y Highlights flexibles; con ejemplos reales de octubre/diciembre y regla "combustibles líquidos no es gas natural" — `normativo/ia/prompts/analisis.v1.md` (FR-010 a FR-014, FR-043, BR-008, BR-009, BR-012)
- [ ] T039 [US3] Implementar la interfaz de IA sobre `google-genai` (con adaptador opcional para `google-antigravity`): salida estructurada Pydantic v2, PDF nativo, reintento por JSON inválido, persistencia inmutable por `etapa` (`triage`, `analisis`, `redaccion`) con tokens y costo — `normativo/ia/cliente.py` (FR-015)
- [ ] T040 [US3] Orquestación de triage y análisis por roles: clase Flash para triage, clase Pro para análisis; escalado si la confianza del triage es baja; re-análisis bajo demanda (`reanalizar_documento`) — `normativo/pipeline/triage.py`, `normativo/pipeline/analisis.py` (FR-042)
- [ ] T041 [US2] Persistir descartes con categoría y motivo — `normativo/pipeline/runner.py` (FR-009)
- [ ] T107 [US11] Motor de trazabilidad normativa: combinar `amendments[]` de Croma, salida estructurada de Gemini y detector regex determinista sobre Objeto/Highlights; normalizar `destino_clave`, enlazar destinos internos existentes y persistir en `relaciones_normativas` (`detectada_auto = true`, `revisada = false`) — `normativo/pipeline/trazabilidad.py` (FR-043, D22)
- [ ] T042 [US3] Crear `registro` pre-diligenciado (incluidos `corte_mes`, `titulo`, propósito, motivación, normas afectadas, `urls_ubicacion` y `acto_particular`) al pasar a `pendiente_revision`, también cuando `relevancia = 'ninguna'` — `normativo/pipeline/runner.py` (FR-012, FR-016, FR-044)
- [ ] T081 [US3] Reglas por defecto de `pestana_destino` (`pestana_flujo`, BR-007) y cálculo de `alerta_desfase_fechas`, con tests — `normativo/pipeline/registro.py` (FR-020, FR-031)
- [ ] T083 [US3] Importador del Excel histórico: siete hojas, hipervínculos, filas de grupo de Proyectos de Ley, normalización de valores y de erratas de las listas — `normativo/importadores/excel_historico.py` (FR-037)
- [ ] T084 [US3] Normalización de número y de URL (quitar `_gl` y `utm_*`), detección de duplicados y de discrepancias entre número, URL y título (reutilizable en pipeline y en UI al editar) — `normativo/pipeline/calidad.py` (FR-033, BR-010)
- [ ] T097 [US3] Pistas por fuente: serie CREG a Servicio y acto particular (5xx), área UPME, sector del foro del MME, comisión del Congreso y tipo de boletín del Gestor; usarlas antes del LLM — `normativo/pipeline/pistas.py` (FR-040, D17)
- [ ] T098 [US9] Captura de la ventana de comentarios (foros del MME, UPME) y actualización por las circulares que amplían plazos; alerta de las que cierran en pocos días — `normativo/pipeline/plazos.py` (FR-038, FR-039)
- [ ] T043 Harness de evaluación sobre el Excel importado (T083): recall y precisión de triage, exactitud de Servicio, Efecto y pestaña, Actividad aparte, con adjudicación manual de desacuerdos y casos del Excel — `eval/` (SC-001, SC-002)
- [ ] T101 [P] [US3] Exponer subcomando `evaluar` en `normativo/jobs/cli.py` para ejecutar el harness desde CLI — `normativo/jobs/cli.py` (constitución IX)
- [ ] T044 Iterar prompts hasta alcanzar los umbrales (C6); guardar informe — `eval/informes/`
- [ ] T045 Medir costo real por documento con el modelo elegido y proyectar el mensual — `eval/` (NFR-001, SC-006)
- [ ] T080 [US1] (P3) Búsqueda web de respaldo con Google Search grounding para rutas movidas; marca `requiere_verificacion_respaldo = true` — `normativo/pipeline/respaldo.py` (FR-032)

**Gate 3:** importador del Excel funcionando; `jobs.cli evaluar` genera informe con números sobre meses reales; cortacircuitos de gasto probado; umbrales cumplidos o renegociados; cambiar de modelo solo requiere cambiar configuración y repetir la evaluación.

## Fase 4: Panel unificado en Reflex siguiendo DESIGN.md (9–12 días) — US4, US6, US7, US10, US11, US12

- [ ] T102 [US4] Tests TDD previos para clases de estado de Reflex (sesión, edición con auditoría `registro_ediciones`, recálculo de calidad/desfase al editar, re-análisis, carga manual sin bloqueo, aprobación de proyectos de ley); deben fallar al inicio — `tests/test_web_estado/`
- [ ] T046 [US4] Layout, navegación lateral (Panorama, Consulta, Análisis y Operación), barra superior con búsqueda global (`/`) y manejo de sesión, aplicando estrictamente tokens y estilos de `DESIGN.md` — `normativo_web/paginas/login.py`, `normativo_web/normativo_web.py` (FR-046)
- [ ] T108 [US12] Vista Inicio (Dashboard ejecutivo): 4 KPIs por módulo/sector, 13 energéticos agrupados en 4 bloques con enlaces pre-filtrados, pulso/calendario diario del corte y composición por entidad/tipo/actividad/efecto — `normativo_web/paginas/inicio.py` (US12, FR-020)
- [ ] T047 [US4] Módulos de consulta (_Inventario normativo_, _Proyectos regulatorios_ con fecha límite, _Actos particulares_) y bandeja de revisión (con pestañas Excel); filtros persistentes, ordenación, paginación en servidor y ficha lateral sin perder filtros — `normativo_web/paginas/documentos.py` (FR-020)
- [ ] T048 [US4] Pantalla/ficha de revisión con todos los campos editables (`titulo`, selects con las listas incluyendo `varios`, propósito, motivación, `acto_particular`, editor flexible de Highlights con sub-viñetas, `urls_ubicacion`/`ubicacion_texto`, `pestana_destino`, `titulo_boletin`, aviso si `relevancia = ninguna`), **confirmación/edición de `relaciones_normativas` con cita textual** y botón "Re-analizar con IA" — `normativo_web/paginas/detalle.py` (FR-012, FR-016, FR-042, FR-043)
- [ ] T049 [US4] Aprobar, rechazar, devolver y marcar producto final; persona a cargo automática — `normativo_web/paginas/detalle.py` (FR-017, FR-018)
- [ ] T050 [US4] Guardar `registro_ediciones` al editar registros y proyectos de ley — `normativo_web/estado/documentos.py` (FR-019)
- [ ] T051 [US2] Vista de descartados con motivo y restaurar — `normativo_web/paginas/descartados.py` (FR-009)
- [ ] T052 [US7] Vista de salud de fuentes, saldo de créditos de Croma (`X-RateLimit-Remaining`, alerta si < 200), aviso por intervalo sin corrida y botón "ejecutar ahora" como tarea en segundo plano con barra de progreso en tiempo real (general o por fuente; aviso y disparo externo `workflow_dispatch` si `requiere_actions = true`) — `normativo_web/paginas/fuentes.py` (FR-025, FR-027)
- [ ] T053 [US6] Carga de PDF o Word con `rx.upload` a Storage (`documentos-subidos`), origen `documento_subido`, sin bloquearse por scraping en curso, aviso de duplicado; carga por URL opcional — `normativo_web/paginas/cargar.py` (FR-021)
- [ ] T054 [US9] Panel de vencimientos desde `acciones` y ventanas de comentarios — `normativo_web/paginas/documentos.py` (P3, opcional)
- [ ] T055 Administración de usuarios (invitar/desactivar/roles) y CRUD de fuentes (alta, edición de URL, `requiere_actions`, activar/desactivar) — `normativo_web/paginas/admin.py` (FR-005, FR-029)
- [ ] T090 [US4] Advertencias de calidad y recálculo en vivo al editar en revisión: duplicado, número distinto del de la URL, campos vacíos, limpieza de parámetros de seguimiento y recálculo de `alerta_desfase_fechas` — `normativo_web/paginas/detalle.py` (FR-031, FR-033)
- [ ] T089 [US4] (P3) Comentarios con menciones sobre registros y proyectos de ley, con resolución por el autor o el director/a — `normativo_web/estado/comentarios.py` (FR-035)
- [ ] T109 [US11] Vista de Trazabilidad normativa: mapa interactivo de relaciones, filtros por tipo (7 valores) y alcance (definitivas vs proyectos), _Cambios en trámite_, _Pendientes de documentar_ y tabla con cita textual — `normativo_web/paginas/trazabilidad.py` (US11, FR-043)
- [ ] T110 [US12] (v2 incremental) Vista Balance Normativo Anual: selector de año sobre cortes acumulados (`corte_mes`), métricas mensuales por entidad/sector/energético, normas más intervenidas, conversión de proyectos y avance legislativo — `normativo_web/paginas/balance.py` (US12, FR-045)
- [ ] T093 [US10] (v2 incremental) Página de proyectos de ley: tablero Kanban de 5 etapas + tabla conmutables, etiqueta `Reciente` (≤ 30 días), historial, edición, re-análisis y aprobación (`estado_revision`) — `normativo_web/paginas/proyectos_ley.py` (FR-034)
- [ ] T056 Prueba extremo a extremo básica del flujo completo (captura → triage → análisis → revisión → aprobación) — `tests/e2e/`

**Gate 4:** una persona real completa captura → revisión → re-análisis/edición → aprobación sin ayuda; el botón manual muestra avance y rechaza una segunda corrida de scraping simultánea mientras permite subir un PDF en paralelo.

## Fase 5: Fuentes restantes (8–13 días) — US1, US10

Orden sugerido (una por una tras cerrar el MVP con CREG + Imprenta Nacional): **SSPD** (definitivos y proyectos), MME (foros primero), UPME (Biblioteca Jurídica unificada: 2 URLs, 1 scraper), Gestor del Mercado (boletines), MADS, CONPES, DAPRE y Congreso (3 rutas); ANH queda en carga manual salvo instrucción contraria en C1/C14.
Para cada ruta se repite el ciclo TDD: spike → fixture → test → scraper → canario → registrar resultado en `research.md`.

- [ ] T025 [P] [US1] SSPD: resoluciones y circulares, y documentos en consulta (primera fuente adicional post-MVP) — `normativo/sources/sspd.py` (FR-001, FR-003)
- [ ] T057 [P] [US1] MME: foros (proyectos, con sector y ventana de comentarios) y normativa definitiva (según resolución de C24) — `normativo/sources/mme.py`
- [ ] T058 [P] [US1] UPME: un solo scraper de la Biblioteca Jurídica (cubre las 2 direcciones del cliente), con filtro por año y sección, deduplicación entre secciones y anexos agrupados bajo el documento padre — `normativo/sources/upme.py` (FR-041, D18)
- [ ] T059 [P] [US1] DAPRE (`requiere_actions = true` si usa navegador automatizado; corre solo en Actions) — `normativo/sources/dapre.py`
- [ ] T060 [P] [US1] CONPES (DNP) — `normativo/sources/conpes.py`
- [ ] T061 [P] [US1] Congreso definitivas (Secretaría del Senado): listado cronológico `arbol/1183.html`, guardando solo metadatos y enlace — `normativo/sources/congreso.py` (NFR-010, D19)
- [ ] T087 [P] [US1] Gestor del Mercado: boletines (informes diarios/semanales excluidos por default C20), con `fecha_publicacion_precision = 'mes'` y reglas de exclusión de lo recurrente — `normativo/sources/gestor_mercado.py`
- [ ] T103 [P] [US10] Tests TDD previos del seguimiento de proyectos de ley (dedupe Cámara/Senado, cambio de estado, historial y vuelta a `pendiente_revision`) — `tests/test_pipeline/test_proyectos_ley.py`
- [ ] T095 [US10] Senado y Cámara: localizar endpoint que llena la tabla o usar "Descargar Listado" de la Cámara; si no hay, navegador automatizado (`requiere_actions = true`); tabla de equivalencias de estados (Cámara 20 → Excel 16) — `normativo/sources/congreso.py`
- [ ] T088 [US10] Seguimiento de proyectos de ley: upsert por `(numero_camara_norm, numero_senado_norm)`, detección de cambio de estado, historial y `alerta_cambio_estado = true` — `normativo/pipeline/proyectos_ley.py` (FR-034, BR-011)
- [ ] T096 [P] [US1] MADS: scraper con prefiltro por temas energéticos (C21) — `normativo/sources/mads.py`
- [ ] T062 [US1] Cualquier ruta que supere 2 días o esté bloqueada pasa a "manual asistida" (T053) y se documenta — `research.md`

**Gate 5:** cada ruta acordada queda automatizada o con alternativa manual documentada (SC-005).

## Fase 6: Exportaciones y borradores (5–6 días) — US5, US8

- [ ] T064 [US5] Tests TDD previos de exportación Excel: solo salen `aprobado` (en `registros` y `proyectos_ley`), 7 hojas con validaciones activas, hipervínculo seguro para `documento_subido` sin URL oficial y fecha única — `tests/test_exportes/test_xlsx.py` (FR-017, FR-022)
- [ ] T063 [US5] Exportar `.xlsx` por mes (o rango acumulado) con `openpyxl`, construido desde cero: seis hojas de datos más `Hoja5` regenerada desde los enums (incluyendo `Varios` en Actividad), validaciones de lista, hipervínculos con texto etiqueta, enlace a la app web para `documento_subido` sin URL externa, columnas opcionales `Disposición afectada` y `Tipo de relación`, filas de grupo en Proyectos de Ley y una sola columna de fecha — `normativo/exportes/xlsx.py` (FR-022, D16)
- [ ] T099 [US5] Página Exportar en Reflex: selector de mes, resumen de aprobados por pestaña, aviso si hay pendientes sin aprobar y descarga del `.xlsx` — `normativo_web/paginas/exportar.py` (US5, FR-022)
- [ ] T104 [US8] Tests TDD previos de generación de productos editoriales (`boletin`, `nota_prensa`, `articulo`), solo desde aprobados marcados como producto final, y persistencia de invocación `etapa = 'redaccion'` en `analisis_ia` — `tests/test_exportes/test_docx.py` (FR-023)
- [ ] T065 [US8] Boletín mensual en Word con `docxtpl`: encabezado de la firma, número de edición, introducción y aviso, secciones por servicio y por entidad, ítems "Tipo | Título" con párrafos narrativos generados con el modelo de rol `redaccion` desde los Highlights, y la línea "Consulte la norma"; guardado en bucket `productos-generados` y marcado como borrador — `normativo/exportes/docx.py` (FR-023, FR-036, C9)
- [ ] T094 [US8] Página de Boletines y Productos: ediciones mensuales (`boletin`) y piezas (`nota_prensa`, `articulo`) con "elaborado por" y "bajo la dirección de", selección de ítems, edición de títulos y texto, y descarga del Word — `normativo_web/paginas/boletines.py` (FR-023, FR-036)
- [ ] T092 [US8] (P3) Borradores de nota de prensa y artículo con plantilla Word (`tipo_producto` sin número de edición obligatorio) — `normativo/exportes/docx.py` (FR-023)

**Gate 6:** el equipo abre el `.xlsx` de siete hojas y las listas desplegables e hipervínculos funcionan (incluso en documentos subidos); coincide con su formato actual; los borradores Word usan la plantilla de la firma.

## Fase 7: QA, piloto y despliegue (4–5 días)

- [ ] T066 Piloto en paralelo durante la ventana acordada (C6); comparar con el Excel manual — SC-003
- [ ] T082 Activar facturación en Google Cloud para Gemini, confirmar alerta de presupuesto y verificar cortacircuitos mensual **antes** de procesar documentos reales de la firma — NFR-001, NFR-008
- [ ] T067 Respaldo semanal con `pg_dump` a un almacenamiento del cliente y verificación de purga de borradores antiguos en Storage — NFR-004
- [ ] T068 Revisión de seguridad: RLS, que `normativo_web/` no use `service_role` ni `CROMA_API_KEY`, secretos, límite de gasto, cuenta dedicada de Croma y rotación de claves — NFR-002
- [ ] T069 README operativo: agregar una fuente, qué hacer si un scraper falla o Croma devuelve `402` (activar respaldo `creg.py`), cambiar de modelo, rotar claves, política de Storage — `README.md` (NFR-006)
- [ ] T070 Desplegar en Reflex Cloud (`reflex deploy`) con el plan definido y las variables de entorno; capacitación de 1–2 horas y transferencia de repositorio y cuentas
- [ ] T071 Verificar criterios SC-001 a SC-006 y obtener la aceptación firmada

**Gate 7:** criterios de aceptación firmados por el cliente, en producción.

---

## Dependencias entre fases

```
F0 ─► F1 ─► F2 ─► F3 ─► F4 ─► F6 ─► F7
                  └────► F5 ─────────┘   (F5 puede avanzar en paralelo con F4 y F6)
```

## Registro de cambios

| Fecha      | Cambio                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2026-11-04 | Versión inicial                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| 2026-11-10 | v2: ajuste al stack definido (Reflex, entrada nativa, modelos por configuración, cron semanal, exportes Python). Nuevas: T072 a T082                                                                                                                                                                                                                                                                                                                    |
| 2026-11-11 | v3: ajuste al Excel de octubre y boletines. Nuevas: T083 a T094                                                                                                                                                                                                                                                                                                                                                                                         |
| 2026-11-23 | v4: rutas del cliente verificadas. Nuevas: T095 a T098                                                                                                                                                                                                                                                                                                                                                                                                  |
| 2026-12-16 | Cierre de T105 con resultados reales: CREG en Croma API indexa hasta circular 384 (cierra C22) y entrega `Documento_CREG` técnico en `documents[]`; 4.ª URL `loader.php?...&tipo=CI` validada; `diarios-search/v1` solo lista ediciones sin búsqueda de texto (Diario Oficial pasa a carga manual) y T106 se enfoca en Gaceta del Congreso (`gaceta-documents-search/v1`, `normativo/sources/gaceta_croma.py`) para `proyectos_ley` y ponencias         |
| 2026-12-15 | v6.0 (Opción A): marcadas T009, T010 y T105 (parcial 4.ª URL CREG); Fase 2 enfocada en MVP vertical CREG + Imprenta Nacional (T106 promovida a F2, T025 SSPD movida como primera fuente de F5); añadidas T107 (motor de trazabilidad), T108 (Dashboard Inicio), T109 (vista Trazabilidad) y T110 (Balance Anual); Fase 4 ajustada a 9–12 días siguiendo `DESIGN.md`                                                                                     |
| 2026-12-09 | v5.1: integrada Croma API (D20) en T003, T022–T024, T027, T052, T068, T069 y Gate 0; Fase 2 ajustada a 3–4 días; nuevas T105 (spike Croma CREG/Imprenta Nacional) y T106 (adaptador opcional Diario Oficial vía Croma)                                                                                                                                                                                                                                  |
| 2026-12-09 | v5: alineados días estimados con `plan.md` (40–55 días); retirada T078 (APScheduler); corregidos conteos (9 sitios, UPME unificada 2 URLs); CRUD de fuentes en T055 (`admin.py`); TDD restaurado antes de implementación en F4, F5 y F6 (T064 antes de T063; nuevas T102, T103, T104); añadidas T099 (`paginas/exportar.py`) y T101 (`jobs.cli evaluar`); actualizadas T009, T012–T015, T034, T039–T042, T048, T052, T072, T075, T076, T077, T082, T090 |
