# Plan de implementación: Control Normativo Energético

**Feature:** `001-control-normativo` · **Spec:** [spec.md](./spec.md) · **Estado:** Borrador v6.0 · **Fecha:** 2026-12-15
> Define **cómo** se construye lo que describe la spec. Evidencia en [research.md](./research.md); esquema en [data-model.md](./data-model.md); trabajo en [tasks.md](./tasks.md).

## 1. Contexto técnico

| Aspecto | Decisión |
|---|---|
| Lenguaje y gestor | Python 3.11+ con `uv`, un solo monorepo |
| Interfaz y diseño visual | Reflex (componentes Python compilados a SPA React, estado en servidor por WebSockets). **Sistema visual definido exclusivamente en `DESIGN.md`** (en la raíz del repositorio); NO adopta la paleta ni tipografía del prototipo estático anterior en Netlify |
| Datos, auth y archivos | Supabase: Postgres, Auth y Storage (`supabase-py`), dos buckets privados (`documentos-subidos` y `productos-generados`) |
| Fuentes y scraping | **Croma API** (REST síncrono sobre endpoints de *Dataset*, 1 crédito/solicitud, plan Free de 1.500 créditos/mes dedicado al pipeline) como fuente primaria para **CREG** (y opcionalmente Imprenta Nacional / Diario Oficial según T105), con respaldo en Scrapling (`creg.py`). **Scrapling** (`Fetcher` simple por defecto; `DynamicFetcher` solo en `requiere_actions = true`, exclusivamente en GitHub Actions; `auto_save`) para el resto de las fuentes. Detalle en `research.md` §1–§2 |
| IA | SDK oficial `google-genai` sobre Gemini detrás de una interfaz propia (`normativo/ia/cliente.py`), con adaptador opcional para `google-antigravity`; salida estructurada con Pydantic v2; PDF enviado de forma nativa; `python-docx` para Word; cortacircuitos mensual de gasto |
| Modelos | Por rol y por configuración: triage y extracción rápida (clase Flash); análisis y redacción (clase Pro). **Sin identificadores de modelo en el código** (ver D5) |
| Búsqueda de respaldo | Google Search grounding de Gemini |
| Programación | GitHub Actions: cron `0 11 * * 1` (lunes 6:00 a.m. Colombia) y, recomendado, `0 11 * * 2-5` (martes a viernes), con recuperación desde última corrida exitosa (`since`); más ejecución manual desde el panel Reflex. Sin APScheduler embebido (ver D7) |
| Exportación | `docxtpl` (Word con plantilla corporativa) y `openpyxl`/`pandas` (Excel desde cero) |
| Hosting | Reflex Cloud (`reflex deploy`) |
| Pruebas | `pytest`, fixtures HTML, `ruff`, `mypy`, harness de evaluación propio |
| Escala | Cientos de documentos al mes; menos de 20 usuarios |
| Restricción principal | Costo operativo ≤ 200.000 COP/mes |

## 2. Verificación de la constitución

| Principio | Cómo lo cumple este plan |
|---|---|
| I. IA propone, persona decide | Solo `aprobado` es visible en consulta ejecutiva y exportable; la IA escribe en `analisis_ia`, relaciones `detectada_auto` y borradores, nunca en registros aprobados ni inventa relaciones sin evidencia textual |
| II. Recall primero | Triage de tres salidas; `dudoso` y `relevancia = ninguna` van a `pendiente_revision`; descartados con motivo y botón restaurar |
| III. Fidelidad a la metodología | Enums tomados de las listas desplegables del Excel de octubre (`Hoja5`) y prompts derivados de la guía; si difieren, manda la práctica del Excel |
| IV. Trazabilidad | `analisis_ia` inmutable y versionado **por etapa** (`triage`, `analisis`, `redaccion`) con modelo, prompt, tokens y costo; `registro_ediciones` para registros y proyectos de ley |
| V. Fuentes con respeto | `Fetcher` simple por defecto, límite de velocidad, User-Agent identificado, revisión de robots; sin automatizar servicios con licencia; solo metadatos y enlace de Secretaría del Senado |
| VI. Idempotencia y bloqueo | `clave_dedupe` segura incluso con `N/A`; corridas con recuperación (`since`); bloqueo único de scraping compartido por cron y botón manual (sin bloquear `documento_subido`) |
| VII. Simplicidad y costo | Un solo lenguaje, sin servidores propios, sin APScheduler redundante, SDK liviano `google-genai`, Croma API en plan Free ($0 USD/mes, D20) para ~56% del volumen (CREG), base de datos como cola, cortacircuitos de costo |
| VIII. Seguridad y privacidad | RLS; `service_role` y `CROMA_API_KEY` solo en el módulo de pipeline; cuentas a nombre del cliente (incluida cuenta dedicada de Croma); IA de pago con documentos reales; cortacircuitos + alerta de gasto; repo privado |
| IX. Pruebas | Fixtures, TDD por historia, canario, evaluación sobre histórico antes de liberar prompts o modelos |
| X. Especificación primero | Cada tarea referencia FR y US; `[NEEDS CLARIFICATION]` bloqueantes detienen implementación hasta resolverse |
| XI. Monolito modular | Paquete `normativo` sin dependencia de Reflex; UI, cron y CLI llaman al mismo núcleo |
| XII. IA reemplazable | Interfaz propia sobre el SDK (`ia/cliente.py`); modelos por variables de entorno; evaluación al cambiar |

**Complejidad aceptada:** ninguna por ahora.

## 3. Arquitectura

```
 Disparadores                           Núcleo `normativo` (monolito modular)            Supabase
┌─────────────────────────────┐     ┌──────────────────────────────────────────┐   ┌─────────────────────────┐
│ 1 GitHub Actions            │     │ sources (Scrapling) → entrada de archivos │   │ Postgres: fuentes,      │
│   cron L-V 6:00 a.m. COL    │──┐  │ → pistas + reglas de título + triage (IA) │──►│ documentos, analisis_ia,│
│   (y dispatch para rutas JS)│  │  │ → análisis y highlights (IA + tope costo) │   │ registros, proyectos_ley│
│ 2 Botón en el panel Reflex  │──┼─►│ → calidad + registro pre-diligenciado     │   │ runs, boletines,        │
│   (tarea en segundo plano)  │  │  │ exportes: docxtpl · openpyxl              │   │ perfiles, comentarios   │
│ 3 Carga PDF/DOCX (rx.upload)│──┘  └──────────────────────────────────────────┘   │ Auth · Storage (2 bkts) │
└─────────────────────────────┘                        ▲                           └─────────────────────────┘
                                   Reflex (UI + estado en servidor, WebSockets) ◄── usuarios
```

Los tres disparadores llaman a **la misma función de pipeline** del núcleo. Un **bloqueo de corrida de scraping** (una sola corrida `en_curso` con disparador `cron_programado` o `manual_boton`, con latido) impide que cron y botón manual se pisen entre sí, sin bloquear la carga simultánea de archivos (`documento_subido`).

- **Corrida programada:** corre en GitHub Actions, sin depender de que la app web esté despierta (NFR-009). Ejecuta todas las rutas activas (incluidas las JS/Playwright).
- **Botón manual:** corre dentro del backend de Reflex y publica el avance al estado de la interfaz. Las rutas con `requiere_actions = true` no ejecutan Playwright en Reflex Cloud (1 GB): el botón avisa y ofrece disparar `workflow_dispatch` en GitHub Actions.
- **Carga de documentos:** guarda el archivo en `documentos-subidos` y entra directo al triage.

### Máquina de estados del documento

```
nuevo ──► descartado ──(restaurar)──► pendiente_revision
  │                                      │        ▲
  ├──► pendiente_revision ──► aprobado ──┘        │
  │            │                                  │
  │            └──────────► rechazado ────────────┘
  └──► error ──(reintento)──► nuevo
```

## 4. Decisiones

| ID | Decisión | Motivo | Alternativa descartada |
|---|---|---|---|
| D1 | Monolito modular 100% Python: núcleo `normativo` sin dependencia de Reflex; UI, jobs y CLI lo importan | Un solo lenguaje y una sola lógica sin importar quién dispare la corrida | Panel y worker en lenguajes distintos |
| D2 | Supabase: Postgres, Auth y Storage | Tres servicios en uno; el plan gratuito alcanza al inicio | Base propia en VPS |
| D3 | La tabla `documentos` es la cola y la fuente de estados | Volumen bajo; sin infraestructura adicional | Redis o colas gestionadas |
| D4 | SDK oficial `google-genai` detrás de una interfaz propia (`ia/cliente.py`), con `google-antigravity` como adaptador opcional | El pipeline hace llamadas deterministas de una sola pasada (triage, análisis, redacción). `google-genai` soporta PDF nativo, Pydantic v2 y Google Search Grounding sin el binario de ~40 MB ni la inestabilidad pre-1.0 de `google-antigravity` (principio VII y XII) | Acoplar el código a `google-antigravity` v0.1.0 |
| D5 | Modelos configurables por rol (`triage`, `analisis`, `redaccion`) vía variables de entorno + cortacircuitos mensual de gasto en `ia/cliente.py` | Los modelos cambian/se retiran con frecuencia; las alertas de Google Cloud no cortan el gasto automáticamente | Identificadores fijos en código; depender solo de correos de alerta |
| D6 | Hosting: Reflex Cloud gratuito para desarrollo y Pro para producción | El plan gratuito es para apps/repos públicos de 1 CPU y 1 GB; con datos del cliente conviene app privada y sin reposo | Producción en el plan gratuito |
| D7 | Disparador programado exclusivamente en GitHub Actions + botón manual en Reflex, con bloqueo compartido solo para scraping | Elimina APScheduler embebido (redundante, frágil con reposo y estado en memoria); la recuperación por `since` cubre cualquier corrida omitida | Mantener APScheduler dentro del proceso web |
| D8 | Exportaciones en Python con `docxtpl` y `openpyxl` | Mismo lenguaje; el boletín de la firma (estilos `VC`) sirve de base para la plantilla Word | Generarlas en otro servicio |
| D9 | Clave de deduplicación `fuente_id\|tipo_norma\|anio\|numero_norm` (o `NA\|<hash_corto>` si `N/A`) más hash de contenido | Evita colisiones entre proyectos sin número (`N/A`) y entre años distintos | URL del PDF o `fuente\|tipo\|numero` sin año ni manejo de `N/A` |
| D10 | Scrapling: `Fetcher` simple por defecto; `DynamicFetcher` solo en rutas con `requiere_actions = true` (ejecutadas en GitHub Actions); prohibido `StealthyFetcher` para evadir bloqueos | Respeta el principio V y evita desbordar el límite de 1 GB de RAM en Reflex Cloud | Correr Playwright dentro de Reflex Cloud o usar `StealthyFetcher` |
| D11 | Auth de Supabase integrado al estado de Reflex; la interfaz usa la sesión de cada usuario (JWT) para respetar RLS; `service_role` solo en el módulo de pipeline | Confinar `service_role` protege RLS | `service_role` en toda la app |
| D12 | PDF enviado de forma nativa al modelo; en Storage solo van `documentos-subidos` y `productos-generados` (con purga de borradores antiguos al 80% de cuota) | Evita OCR y cuida el 1 GB de Storage gratuito | Guardar todos los PDF capturados |
| D13 | Corrida de los lunes 6:00 a.m. más corrida diaria en días hábiles (recomendada, configurable) más ejecución manual | Los foros del MME tienen ventanas de 1 a pocos días que una corrida semanal perdería (C12) | Solo semanal |
| D14 | Cinco pestañas de flujo en `registros` (`pestana_flujo`) + sexta pestaña desde `proyectos_ley` | Evita registros huérfanos de proyectos de ley dentro de `registros` y replica las 6 hojas de datos del Excel | Mezclar `proyectos_de_ley` en `registros` o pestañas múltiples |
| D15 | Proyectos de ley como entidad propia (`proyectos_ley`), con estado de revisión humana, trazabilidad de IA e historial legislativo | Es un inventario vivo que requiere aprobación antes de exportar | Tratarlos como documentos mensuales o sin revisión humana |
| D16 | Exportación a `.xlsx` construida desde cero con `openpyxl` (siete hojas, listas, hipervínculos) | Abrir y guardar el archivo de la firma con `openpyxl` elimina sus listas desplegables (extensión x14) | Parchear el Excel existente |
| D17 | Pistas por fuente (`pistas.py`) usadas antes del LLM | Las fuentes ya clasifican parte de sus documentos (serie CREG, área UPME, sector MME, comisión Congreso): menos costo y menos errores | Clasificarlo todo con el LLM |
| D18 | UPME: un solo scraper para la Biblioteca Jurídica, con deduplicación entre secciones y anexos agrupados | Las dos direcciones del cliente son secciones del mismo listado de 2.220 ítems | Un scraper por dirección |
| D19 | De compilaciones editoriales de terceros (Secretaría del Senado) solo se guardan metadatos y enlace | La página reserva derechos sobre sus notas de vigencia y concordancias | Copiar el texto compilado |
| D21 | **Opción A — Plataforma unificada en Reflex + Supabase (reemplaza Excel y Netlify)** | Evoluciona el flujo actual del cliente (Excel + HTML estático reemplazado cada mes en Netlify) hacia una sola aplicación viva con captura IA, revisión humana, consulta ejecutiva, trazabilidad, tablero legislativo y cortes acumulativos para el Balance Normativo Anual 2027, siguiendo el sistema visual propio de `DESIGN.md` | Mantener Netlify como sitio estático paralelo alimentado por exportación manual de `index.html` (Opción B) |
| D22 | **Motor de trazabilidad normativa con evidencia obligatoria (`pipeline/trazabilidad.py`)** | Combina tres fuentes verificables en `relaciones_normativas`: (1) `amendments[]` de Croma API para CREG, (2) extracción estructurada de Gemini con cita literal (`evidencia`) y (3) detector determinista regex sobre `Objeto`/`Highlights`. Todo entra como `detectada_auto = true`, `revisada = false` y se valida en la revisión | Inferir relaciones sin cita textual o depender de carga manual en Excel |
| D20 | **Croma API (REST, Dataset) como fuente primaria para CREG** (`sources/creg_croma.py`), con `sources/creg.py` (Scrapling) como respaldo ante `402` o cambio de plan; evaluar Imprenta Nacional (Diario Oficial) en T105. Cuenta Free dedicada al pipeline (1.500 créditos/mes, 1 crédito por solicitud Dataset, $0 USD/mes). No usar servidor MCP ni trabajos asíncronos en el pipeline | CREG concentró ~56% del volumen real en octubre (19/34 registros). Croma entrega en milisegundos `issued_at`, `published_at`, `gazette_date`, `particular_resolution`, `amendments[]`, `documents[]` y `content.text` (ahorrando tokens de Gemini y mantenimiento HTML) con consumo estimado < 125 créditos/mes (~8% del plan Free) y sin facturación sorpresa (responde `402` al agotar saldo). El MCP queda solo como herramienta opcional fuera de la app para investigación legal en el Paso 5 (en cuenta separada) | Mantener solo scraping HTML de CREG o depender del servidor MCP dentro del pipeline |

## 5. Estructura del repositorio

```
/
├─ AGENTS.md                       # reglas para agentes (Antigravity, Claude Code, otros)
├─ DESIGN.md                       # sistema de diseño visual de la app (única fuente visual)
├─ CLAUDE.md                       # importa AGENTS.md
├─ GEMINI.md                       # reglas opcionales específicas de Antigravity IDE
├─ specs/                          # constitución y especificaciones (001-control-normativo/)
├─ supabase/
│  ├─ migrations/                  # 001_modelo.sql, 002_vistas.sql, 003_rls.sql, 004_storage.sql
│  ├─ seed.sql                     # 17 rutas iniciales en `fuentes`
│  └─ tests/                       # pruebas de RLS
├─ normativo/                      # NÚCLEO (sin dependencia de Reflex)
│  ├─ config.py                    # variables de entorno, modelos por rol, tope mensual de gasto
│  ├─ db.py                        # acceso a Supabase, dedupe, upsert
│  ├─ sources/                     # base.py, http.py, croma_client.py, creg_croma.py, creg.py (respaldo), diario_oficial_croma.py, sspd.py, mme.py, upme.py, dapre.py, conpes.py, congreso.py, gestor_mercado.py, mads.py
│  ├─ ia/                          # cliente.py (interfaz + google-genai + cortacircuitos), esquemas.py, prompts/
│  ├─ pipeline/                    # entrada.py, pistas.py, reglas.py, triage.py, analisis.py, trazabilidad.py, calidad.py, registro.py, plazos.py, proyectos_ley.py, respaldo.py, bloqueo.py, runner.py
│  ├─ exportes/                    # xlsx.py, docx.py, plantillas/
│  ├─ importadores/                # excel_historico.py (evaluación y carga inicial)
│  └─ jobs/                        # cli.py (ingesta, evaluar)
├─ normativo_web/                  # APP REFLEX (app_name = "normativo_web")
│  ├─ normativo_web.py             # punto de entrada de Reflex
│  ├─ estado/                      # sesion.py, documentos.py, corridas.py, cargas.py, comentarios.py, boletines.py, proyectos_ley.py
│  └─ paginas/                     # login.py, inicio.py, documentos.py, detalle.py, trazabilidad.py, balance.py, descartados.py, fuentes.py, cargar.py, exportar.py, boletines.py, proyectos_ley.py, admin.py
├─ rxconfig.py
├─ tests/                          # fixtures/, canary/, test_sources/, test_reglas.py, test_esquemas.py, test_pipeline/, e2e/
├─ eval/                           # dataset histórico, harness, métricas, informes/
├─ pyproject.toml
└─ .github/workflows/              # ci.yml, ingesta.yml
```
> Reflex espera el módulo de la app como `normativo_web/normativo_web.py` junto a `rxconfig.py`; confirmarlo en el spike T073.

## 6. Pipeline del núcleo

1. **Bloqueo (solo scraping):** crear una corrida `en_curso`; si ya hay otra de scraping con latido reciente (< 15 min), no iniciar y avisar.
2. **Desde cuándo:** `since` = fin de la última corrida exitosa (recuperación, FR-026).
3. **Listar:** por cada fuente activa (o la elegida en el botón, respetando `requiere_actions`), el adaptador (`creg_croma.py` vía Croma REST para CREG; Scrapling para las demás) devuelve ítems crudos con `pistas` y anexos agrupados. Si Croma responde `402` o falla, cae al respaldo `creg.py` y registra alerta.
4. **Upsert:** por `clave_dedupe` segura (`anio` y `numero_norm`, o hash para `N/A`); si cambia el hash de contenido, el documento vuelve a `nuevo` (US1.3). Se registra `origen_captura`.
5. **Entrada para la IA (`entrada.py`):** si la fuente entrega texto limpio completo (p. ej. `content.text` de Croma API para CREG), se envía texto directo más la memoria justificativa o documento base si vienen en `anexos`/`documents[]` (ahorrando tokens de Gemini); en el resto de las fuentes se envía el PDF del acto y anexos en memoria. Para Word cargados, lectura con `python-docx`. Tope de páginas para PDF muy largos. Los PDF capturados no se guardan.
6. **Pistas y reglas de título (`pistas.py`, `reglas.py`):** patrones deterministas (giros, nombramientos, documentos recurrentes del Gestor/CREG, asuntos fuera de alcance como minería) proponen `excluir` con motivo, apoyados en las pistas de la fuente (D17). Los actos que resuelven la solicitud de una empresa se marcan `acto_particular = true` y van a `actos_particulares`. Nada descarta solo: el LLM confirma o pasa a `dudoso`.
7. **Triage (rol `triage`, etapa `triage`):** valida cortacircuitos de gasto; salida estructurada `{decision, categoria, motivo, confianza}`; se persiste fila inmutable en `analisis_ia`. Si la confianza es baja, escala al modelo de análisis.
8. **Análisis y trazabilidad (`analisis.py`, `trazabilidad.py`)** para `relevante` y `dudoso`: valida cortacircuitos; extrae propósito, motivación, Servicio, Actividad, Efecto, normas afectadas con cita textual literal (`evidencia`), acciones, relevancia, pestaña de destino, `titulo`, Objeto en infinitivo, título del boletín y Highlights flexibles. Persiste `analisis_ia` (etapa `analisis`) y pre-puebla `relaciones_normativas` (`detectada_auto = true`, combinando `amendments[]` de Croma, salida IA y regex determinista).
9. **Calidad y registro (`calidad.py`, `registro.py`):** normaliza el número, limpia la URL (`_gl`, `utm_*`), calcula `alerta_desfase_fechas`, detecta duplicados y discrepancias número/URL/título (FR-033) y crea el `registro` pre-diligenciado en `pendiente_revision` (incluso si `relevancia = 'ninguna'`, con aviso visible).
9b. **Proyectos de ley (`proyectos_ley.py`):** se actualizan por `(numero_camara_norm, numero_senado_norm)`; si cambia el estado legislativo se guarda en `proyecto_ley_historial`, se activa `alerta_cambio_estado = true` y `estado_revision` vuelve a `pendiente_revision`.
10. **Respaldo de búsqueda (P3, `respaldo.py`):** si una ruta no devuelve un documento esperado, intenta ubicarlo con Google Search grounding y marca `requiere_verificacion_respaldo = true` (FR-032).
11. **Avance y cierre:** actualiza `fuentes_procesadas` y `heartbeat_at` durante la corrida; al final registra conteos y errores en `runs`.

## 7. Interfaz (Reflex)

| Página | Archivo | Función | Spec |
|---|---|---|---|
| Login | `paginas/login.py` | Acceso con Supabase Auth; sesión en el estado de Reflex | FR-028 |
| Inicio (Dashboard) | `paginas/inicio.py` | Tablero ejecutivo: 4 KPIs por módulo y sector, 13 energéticos en 4 grupos con acceso pre-filtrado, pulso diario del corte, distribución por entidad/tipo/actividad/efecto y últimos registros | US12, FR-020 |
| Consulta y Revisión | `paginas/documentos.py` | Módulos *Inventario normativo*, *Proyectos regulatorios* (con fecha límite), *Actos particulares* y bandeja operativa (con pestañas Excel); filtros persistentes, búsqueda global (`/`), ordenación, ficha lateral sin perder filtros y vencimientos | FR-020, US4, US9 |
| Detalle / Revisión | `paginas/detalle.py` | Edición completa de campos de IA, gestión y confirmación de `relaciones_normativas` (con cita textual), botón "Re-analizar con IA", aprobar/rechazar/devolver, producto final, recálculo en vivo de calidad/fechas y comentarios | US4, US11, FR-033, FR-035, FR-042, FR-043 |
| Trazabilidad | `paginas/trazabilidad.py` | Mapa interactivo de relaciones normativas, filtros por tipo y alcance, *Cambios en trámite*, *Pendientes de documentar* y tabla con evidencia textual | US11, FR-043 |
| Balance Anual | `paginas/balance.py` | Acumulado de cortes por año: actividad mensual por entidad/sector/energético, normas más intervenidas, proyectos convertidos a definitivos y avance legislativo | US12, FR-045 |
| Proyectos de ley | `paginas/proyectos_ley.py` | Vista doble (tablero Kanban de 5 etapas + tabla), etiqueta `Reciente` (≤ 30 días), historial de estados, edición, re-análisis y aprobación | US10, FR-034 |
| Descartados | `paginas/descartados.py` | Auditoría de excluidos y botón restaurar | FR-009 |
| Fuentes | `paginas/fuentes.py` | Salud, última corrida, saldo de créditos de Croma (`X-RateLimit-Remaining`), avisos y botón "ejecutar ahora" con barra de progreso | US7, FR-025, FR-027 |
| Cargar | `paginas/cargar.py` | `rx.upload` de PDF o Word a Storage; carga por URL opcional | US6, FR-021 |
| Exportar | `paginas/exportar.py` | Selección de mes/rango, vista previa de conteo de aprobados por pestaña y descarga `.xlsx` (7 hojas + columnas opcionales de trazabilidad) | US5, FR-022 |
| Boletines | `paginas/boletines.py` | Ediciones mensuales de boletín, notas de prensa y artículos: selección de ítems, edición y descarga `.docx` | US8, FR-023, FR-036 |
| Admin | `paginas/admin.py` | Invitar y desactivar usuarios; alta, edición y activación/desactivación de fuentes | FR-005, FR-029 |

Notas de implementación: toda la estética, paleta, tipografía y componentes de `normativo_web/` siguen estrictamente `DESIGN.md` (FR-046). Las tareas largas usan `@rx.event(background=True)` y modifican el estado con `async with self:`. La lógica de negocio no vive en las clases de estado: estas solo llaman al núcleo.

## 8. Seguridad y privacidad

- RLS en todas las tablas; lectura para usuarios autenticados y activos.
- Registro público desactivado: solo invitaciones.
- `service_role` y `CROMA_API_KEY` solo en el módulo de pipeline (Actions y backend de Reflex para corridas manuales y cargas); la interfaz de revisión usa la sesión JWT del usuario.
- La cuenta gratuita de Croma del pipeline es dedicada exclusivamente a la app (nunca compartida con usos interactivos de MCP por abogados).
- Dos buckets de Storage privados (`documentos-subidos`, `productos-generados`) con URL firmadas y purga de borradores antiguos para no exceder 1 GB.
- Secretos en GitHub Secrets y en variables del hosting. Límite de gasto en Google Cloud + cortacircuitos mensual en `ia/cliente.py`.
- **Privacidad:** el nivel gratuito de AI Studio solo para pruebas con documentos públicos. Antes del piloto con documentos reales y borradores de la firma, se activa la facturación (T082).
- Repositorio privado: los prompts contienen la metodología interna de la firma.

## 9. Observabilidad y operación

- Tabla `runs` con latido y progreso; vista de salud por fuente.
- Alerta si una fuente devuelve 0 documentos durante N días, hay errores de parseo repetidos o `X-RateLimit-Remaining` de Croma baja de 200 créditos.
- Aviso en el panel si pasa más del intervalo esperado sin corrida exitosa (semanal: 8 días; diaria hábil: 3 días hábiles).
- Notificación por correo de GitHub ante fallo del workflow.
- Respaldo semanal con `pg_dump` a un almacenamiento del cliente.

## 10. Estrategia de pruebas

| Nivel | Qué |
|---|---|
| Unitarias (TDD) | Reglas de título, pistas, parsers con HTML guardado, `clave_dedupe` (incluyendo `N/A`), validación de esquemas, cortacircuitos de gasto, cálculo de `alerta_desfase_fechas` y limpieza de URL |
| Contrato | Esquemas Pydantic y enums sincronizados con las migraciones SQL |
| Canario | Una lectura en vivo por fuente en cada corrida que alerta si cambia la estructura |
| Evaluación de IA | `eval/` contra el Excel histórico importado (`jobs.cli evaluar`): recall y precisión del triage; exactitud de Servicio, Efecto y pestaña (Actividad aparte); muestreo humano de Highlights. Los desacuerdos se adjudican a mano |
| Estado de Reflex | Las clases de estado se prueban como Python, con el núcleo simulado (escritas antes de las páginas en Fase 4) |
| Extremo a extremo | Flujo captura → triage → análisis → revisión → exportación sobre datos de prueba |

Ningún prompt ni modelo nuevo se despliega sin informe de evaluación (constitución IX).

## 11. Costos operativos estimados

| Concepto | Desarrollo y marcha blanca | Producción |
|---|---|---|
| Reflex Cloud | Gratuito | ≈ US$25 (Pro) |
| Supabase | Gratuito | Gratuito (Pro, US$25, como mejora) |
| Gemini | AI Studio gratuito, solo documentos públicos | 15.000–40.000 COP (a re-medir en T045) |
| Croma API (CREG + opcional Diario Oficial) | Gratuito (Free: 1.500 créd./mes) | Gratuito (consumo ~80–350 créd./mes; Hobby US$20 solo si escala) |
| GitHub Actions | Gratuito | Gratuito |
| **Total aprox.** | **0** | **≈ 115.000–140.000 COP/mes** |

Dentro del límite de 200.000 COP/mes (≈ 4.000 COP por dólar; verificar TRM). Detalle en `research.md` §2.

## 12. Riesgos

| Riesgo | Mitigación |
|---|---|
| Modelos Gemini retirados o redirigidos | Modelos por configuración (D5), evaluación al cambiar, spike T072 |
| Consumo imprevisto de tokens de IA | Cortacircuitos mensual en `ia/cliente.py` + alerta de presupuesto en Google Cloud (D5) |
| Plan gratuito de Reflex: 1 CPU y 1 GB, apps/repos públicos, sin siempre encendido | Producción en Pro (D6); rutas JS/Playwright marcadas `requiere_actions = true` para correr solo en Actions (D10); spike T073 |
| Dos corridas simultáneas de scraping | Bloqueo único parcial en `runs` con latido, sin bloquear cargas manuales (D7) |
| Cron programado de GitHub retrasado o perdido | Recuperación desde la última corrida (`since`), aviso por intervalo, ejecución manual |
| Sitios cambian su estructura | Croma API elimina mantenimiento HTML para CREG (~56% del volumen); fixtures, canario, `auto_save` de Scrapling y cláusula de mantenimiento (C11) para el resto |
| Croma API agota cuota (`402`) o cambia plan gratuito | Cuenta Free dedicada solo al pipeline (< 25% de uso mensual), alerta en `X-RateLimit-Remaining < 200`, respaldo automático con `sources/creg.py` (Scrapling) o plan Hobby (US$20) |
| Bloqueo por IP o robots | Spike en la Fase 0; `Fetcher` simple y respeto de robots (D10); carga manual asistida |
| Triage que descarta algo relevante | Recall como prioridad, `dudoso`, `relevancia = ninguna` a revisión, vista de descartados, evaluación |
| Alcance excesivo frente al presupuesto comercial | Separación explícita v1 (MVP) vs v2 en §13 y prioridad de C1–C24 en `spec.md` §12 |
| Excel de referencia incompleto o con errores | Importador con normalización, adjudicación manual de desacuerdos y advertencias de calidad en revisión |
| Resultados de Senado, Cámara y DAPRE cargados con JavaScript | Buscar endpoint o usar "Descargar Listado" de la Cámara; Playwright en GitHub Actions si no hay otra salida (T095) |
| Listado de circulares CREG con retraso u omisiones | Fuente complementaria o carga manual (C22); alerta si el último número visible no avanza |
| Consultas de 1 a pocos días que una corrida semanal no alcanza | Corrida diaria en días hábiles (D13) y alerta de ventanas que cierran pronto (FR-038) |
| Ruido en Gestor del Mercado, UPME y MADS | Pistas y reglas de exclusión (D17) y evaluación por fuente |

## 13. Fases y plan de entregas

Resumen; el detalle ejecutable está en [tasks.md](./tasks.md). Los rangos de días coinciden exactamente con los encabezados de `tasks.md`.

| Fase | Días estimados | Alcance en MVP (v1) vs v2 | Resultado |
|---|---|---|---|
| 0. Descubrimiento y spikes | 3–4 | **v1** | Spikes de Croma API (CREG + Imprenta), Scrapling CREG, IA (`google-genai`) y Reflex |
| 1. Fundaciones | 3–4 | **v1** | Repo, esquema v6 (`relaciones_normativas`, `corte_mes`), RLS, Storage, auth, CI |
| 2. Ingesta MVP (CREG + Imprenta Nacional) | 3–4 | **v1** | CREG vía Croma API + respaldo HTML (incluyendo `loader.php?...&tipo=CI`) e Imprenta Nacional vía Croma; bloqueo de corridas |
| 3. IA, triage, análisis y trazabilidad | 6–8 | **v1** | Pipeline con cortacircuitos, extracción de relaciones con evidencia, pistas y evaluación |
| 4. Panel unificado en Reflex (`DESIGN.md`) | 9–12 | **v1** (Inicio, Consulta, Revisión, Trazabilidad, Carga, Fuentes) / **v2** (Kanban US10, Balance US12, comentarios) | Reemplazo integral de Excel + Netlify con diseño según `DESIGN.md` |
| 5. Fuentes restantes (una por una) | 8–13 | **v2 incremental** (SSPD → MME → UPME → Gestor → MADS → CONPES → DAPRE → Congreso) | Resto de rutas agregadas una por una sobre la misma interfaz `Scraper` |
| 6. Exportaciones y borradores | 5–6 | **v1** (`.xlsx` + `exportar.py`) / **v2** (boletines/notas/artículos Word) | `.xlsx` de 7 hojas (con columnas opcionales de trazabilidad) y borradores Word |
| 7. QA, piloto y despliegue | 4–5 | **v1** | Aceptación firmada en producción |

- **Alcance completo (v1 + v2):** 41–56 días de trabajo.
- **Corte vertical MVP (v1 con CREG + Imprenta Nacional + carga manual + consulta/trazabilidad + Excel):** 24–33 días, habilitando despliegue temprano y adición progresiva del resto de URLs una por una en Fase 5.

## 14. Registro de cambios

| Fecha | Cambio |
|---|---|
| 2026-11-04 | Versión inicial (Next.js, worker y panel separados, Claude) |
| 2026-11-10 | v2: stack definido (Reflex, Scrapling, Antigravity SDK y Gemini, Reflex Cloud, APScheduler); monolito modular; modelos por configuración; costos y riesgos reescritos |
| 2026-11-11 | v3: pestaña única de seis valores (D14), proyectos de ley como seguimiento (D15), exportación desde cero (D16), triage que enruta actos particulares, calidad de datos, importador del Excel, páginas de Boletines y Proyectos de ley; fases reestimadas (39–54 días) |
| 2026-11-23 | v4: rutas del cliente verificadas; cadencia recomendada diaria en días hábiles (D13); D17 pistas por fuente, D18 UPME unificada, D19 derechos de autor; riesgos de JavaScript, circulares de la CREG, ventanas cortas y ruido; fases a 40–55 días |
| 2026-12-15 | v6.0 (Opción A): añadidas D21 (plataforma unificada que reemplaza Excel + Netlify, diseño regido por `DESIGN.md`) y D22 (trazabilidad normativa con evidencia obligatoria en `pipeline/trazabilidad.py`); añadidas páginas `inicio.py`, `trazabilidad.py`, `balance.py`; Fase 2 enfocada en MVP vertical (CREG + Imprenta Nacional) antes de sumar SSPD y demás URLs una por una en Fase 5 |
| 2026-12-09 | v5.1: añadida decisión D20 (Croma API REST Dataset en plan Free dedicado para CREG y evaluación de Imprenta Nacional; sin MCP ni async jobs en el pipeline; respaldo `creg.py` ante `402`); actualizados §1–§3, §5–§9 y §11–§13 |
| 2026-12-09 | v5: D4 cambia a `google-genai` como SDK primario detrás de `ia/cliente.py`; D5 añade cortacircuitos mensual de gasto; D7 elimina APScheduler y acota bloqueo a scraping; D9 corrige `clave_dedupe` para `N/A`; D10 confina Playwright a Actions (`requiere_actions`); D14 separa `pestana_flujo` (5) + `proyectos_ley`; sincronizados §5 y §7 con `tasks.md` (CRUD de fuentes en `admin.py`, añadida `exportar.py`); agregado corte v1/v2 en §13 |
