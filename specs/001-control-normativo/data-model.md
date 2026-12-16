# Modelo de datos

**Feature:** `001-control-normativo` · **Spec:** [spec.md](./spec.md) · **Plan:** [plan.md](./plan.md)
> Diseño **v6.0** (2026-12-15): ajustado a la **Opción A** (plataforma unificada que reemplaza Excel + sitio estático Netlify), incorporando `relaciones_normativas` (trazabilidad con evidencia textual), `varios` en `actividad`, `highlights` flexibles con sub-viñetas, `titulo`, múltiples URLs/referencia textual, `corte_mes` acumulativo para Balance Normativo Anual 2027 y campos de etapa Kanban en `proyectos_ley`.

## 1. Principios del modelo

- Una sola tabla de registros de flujo (`registros`). Las cinco pestañas de flujo son **vistas** dirigidas por `pestana_destino` (valor único, BR-006). La sexta pestaña (`Proyectos de Ley`) tiene su propia tabla (`proyectos_ley`) porque es un inventario vivo (BR-011).
- La salida de la IA (`analisis_ia`) es inmutable, versionada y separada por **etapa** (`triage`, `analisis`, `redaccion`); lo que edita la persona vive en `registros` o `proyectos_ley`.
- Servicio, Actividad, Efecto y pestaña son **valores únicos**, como las listas desplegables del Excel. El detalle adicional vive en `normas_afectadas` y en los Highlights; lo transversal usa `servicio = todos`.
- Fechas de emisión y publicación van separadas.

## 2. Enums

```sql
-- Valores y etiquetas tomados de las listas desplegables (hoja Hoja5) del Excel de octubre de 2026.
create type servicio as enum (
  'gas_general','gas_natural','gas_natural_licuado','glp',
  'energia_general','energia_convencional','energia_renovable','energia_zni',
  'petroleo','combustibles_liquidos','biocombustibles','hidrogeno','todos'
);
-- Etiquetas: "Gas Combustible (General)", "Gas Combustible (Gas Natural)", ..., "Energía Eléctrica (ZNI)",
-- "Petróleo", "Combustibles Líquidos", "Biocombustibles", "Hidrógeno", "Todos" (transversal).

create type actividad as enum (
  'produccion','generacion','transporte','transmision','distribucion','comercializacion','varios','otro',
  'acondicionamiento','almacenamiento','restitucion'
);
-- Las 7 originales de Hoja5 más 'varios' (usado en el corte diciembre 2026). Las 3 últimas (hidrógeno, de la guía)
-- se exportan como "Otro" hasta que el cliente amplíe la lista (C3).

create type entidad_emisora as enum (
  'cr','conpes','sspd','mme','upme','creg','mhacienda','mads','anh','gestor_mercado','otro'
);
-- 11 valores del Excel. "CR" = Congreso de la República. DAPRE no es emisor: es una fuente donde se publican decretos.

create type tipo_norma as enum (
  'ley','decreto','resolucion','circular','d_conpes','acuerdo','informe','boletin','auto','otro'
);  -- 10 valores del Excel
create type tipo_documento as enum ('proyecto','definitivo');
create type efecto as enum ('modifica','adiciona','deroga','ninguno');
create type tipo_relacion as enum (
  'modifica','adiciona','deroga','subroga','sustituye','referencia','relacionado'
);  -- 7 tipos de trazabilidad normativa (US11)
create type relevancia as enum ('equipo','equipo_publico','ninguna');

-- Pestañas de destino para registros de flujo (la 6.ª pestaña, Proyectos de Ley, lee de la tabla `proyectos_ley`)
create type pestana_flujo as enum (
  'todos','energia','gas','proyectos','actos_particulares'
);

create type origen_captura as enum ('automatico_programado','manual_boton','documento_subido');
create type etapa_ia as enum ('triage','analisis','redaccion');
create type tipo_producto as enum ('boletin','nota_prensa','articulo');

create type tipo_ley as enum ('acto_legislativo','ley_estatutaria','ley_ordinaria','ley_organica');
create type estado_legislativo as enum (
  'pend_ponente_1er_debate','pend_ponente_2do_debate','pend_ponente_3er_debate','pend_ponente_4to_debate',
  'pend_1er_debate_camara','pend_1er_debate_senado',
  'pend_2do_debate_plenaria_camara','pend_2do_debate_plenaria_senado',
  'pend_3er_debate_camara','pend_3er_debate_senado',
  'pend_4to_debate_plenaria_camara','pend_4to_debate_plenaria_senado',
  'pend_1er_debate_ambas','pend_2do_debate_ambas','pend_sancion','ley_sancionada'
);  -- 16 valores del Excel, con las erratas corregidas en las etiquetas ("Pediente", "ponenete")
create type accion_equipo as enum ('analizar','seguimiento','memorando_analisis');  -- lista "Acción" de Hoja5 (C18)
create type estado_boletin as enum ('borrador','revisado','publicado');

create type estado_documento as enum (
  'nuevo','descartado','pendiente_revision','aprobado','rechazado','error'
);
create type triage_decision as enum ('excluir','relevante','dudoso');
create type categoria_exclusion as enum (
  'giro_pago','administrativo_entidad','informativo','fuera_de_alcance','otro'
);
-- `fuera_de_alcance`: p. ej. minería (el Servicio del Excel no la incluye) o asuntos ambientales sin relación con energía.
-- Un acto de una empresa en particular NO es una exclusión: se marca `acto_particular = true` y va a `actos_particulares`.

create type rol_usuario as enum ('analista','director','admin');
create type estado_corrida as enum ('en_curso','ok','parcial','fallida');
```

## 3. Tablas

### `fuentes`
Una fila por ruta de consulta (**17 rutas** inicialmente, según C13).

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | |
| entidad | text | entidad o sitio de la fuente (incluye DAPRE y la Bolsa Mercantil, que no son emisores del registro) |
| nombre | text | p. ej. "CREG — Resoluciones" |
| url | text | dirección principal de la ruta |
| urls_adicionales | text[] | otras direcciones de la misma ruta (p. ej. informes del Gestor del Mercado) |
| grupo | text | agrupa rutas que comparten sitio y scraper (p. ej. `upme_biblioteca`, `creg_gestor`, `gestor_mercado`) |
| tipo_documento_default | tipo_documento | |
| tecnologia | text | `html` (Fetcher simple), `js` (navegador automatizado), `api` (p. ej. Croma API Dataset para CREG), `descarga` (archivo exportable de la fuente, p. ej. listado de la Cámara), `manual` |
| requiere_actions | boolean | default false; `true` para rutas JS/Playwright que corren solo en GitHub Actions y no en Reflex Cloud (1 GB) |
| dificultad | text | `baja`, `media`, `alta` |
| activa | boolean | default true |
| ultimo_ok_at | timestamptz | última corrida correcta |
| notas | text | hallazgos del spike |

### `documentos`

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | |
| fuente_id | uuid fk → fuentes | null si carga manual |
| origen_captura | origen_captura | `automatico_programado`, `manual_boton` o `documento_subido` |
| entidad_emisora | entidad_emisora | |
| tipo_norma | tipo_norma | |
| tipo_documento | tipo_documento | |
| numero | text not null | formato canónico (p. ej. `701 154`); `N/A` si es un proyecto sin numeración |
| numero_norm | text not null | sin espacios, barras ni guiones, en minúsculas (`na` si `N/A`); sirve para deduplicar (BR-010) |
| epigrafe | text | título oficial literal ("por la cual…") |
| objeto | text | redacción en infinitivo del epígrafe, como se registra en el Excel ("Establecer…") (BR-008) |
| fecha_emision | date | puede ser null |
| fecha_publicacion | date | del Diario Oficial si existe; si no, del sitio |
| fecha_publicacion_precision | text | `dia` (por defecto) o `mes` (p. ej. boletines del Gestor del Mercado, que solo informan el mes) |
| comentarios_desde, comentarios_hasta | date | ventana de comentarios de un proyecto, cuando la fuente la publica (foros del MME, UPME); la actualizan las circulares que amplían plazos (FR-038, FR-039) |
| seccion_origen | text | sección de la fuente donde se encontró (p. ej. "Circulares UPME", "Foro MME, sector Hidrocarburos") |
| pistas | jsonb | clasificaciones y metadatos que publica la fuente: serie CREG, `kind` de Croma (`particular_resolution`, etc.), `croma_act_id`, referencia/fecha de Diario Oficial (`gazette`, `gazette_date`), notas de vigencia (`amendments`), área UPME, sector foro MME, comisión del Congreso, tipo de boletín (FR-040) |
| url_ubicacion | text | página oficial que agrupa norma y documentos relacionados (sin `_gl` ni `utm_*`). En `documento_subido`, es opcional (solo si el usuario proporciona URL oficial; nunca guarda la ruta interna de Storage) |
| anexos | jsonb | lista de `{tipo, nombre, url}`; `tipo`: `memoria_justificativa`, `anexo`, `formulario_comentarios` o `matriz_respuesta`. Se agrupan bajo el documento padre (FR-041) |
| clave_dedupe | text **unique** | `fuente_id\|tipo_norma\|anio\|numero_norm` cuando hay número; `fuente_id\|tipo_norma\|NA\|<sha256_12(url_o_epigrafe)>` cuando `numero = 'N/A'` (para `documento_subido` se usa `'manual'` en lugar de `fuente_id`) |
| contenido_hash | text | detecta versiones nuevas |
| archivo_storage_path | text | solo `documento_subido`: ruta del archivo en el bucket privado `documentos-subidos` |
| archivo_nombre | text | nombre original del archivo cargado |
| subido_por | uuid fk → perfiles | quién cargó el documento |
| alerta_desfase_fechas | boolean | true si la publicación cae en un mes o año posterior a la emisión; se recalcula al cambiar las fechas |
| requiere_verificacion_respaldo | boolean | default false; `true` si se encontró vía búsqueda web de respaldo (FR-032) |
| estado | estado_documento | default `nuevo` |
| descarte_categoria | categoria_exclusion | null salvo descartados |
| descarte_motivo | text | |
| primera_vez_visto_at | timestamptz | |
| created_at, updated_at | timestamptz | |

Índices: `(estado)`, `(fecha_publicacion desc)`, `(entidad_emisora, tipo_norma, numero_norm)`, búsqueda de texto sobre `objeto`.

### `analisis_ia` (inmutable, una fila por invocación y etapa)

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | |
| documento_id | uuid fk → documentos | nullable (exclusivo con `proyecto_ley_id`) |
| proyecto_ley_id | uuid fk → proyectos_ley | nullable (exclusivo con `documento_id`) |
| etapa | etapa_ia not null | `triage`, `analisis` o `redaccion` |
| version | int not null | secuencial por `(documento_id\|proyecto_ley_id, etapa)` |
| modelo | text not null | identificador real del modelo ejecutado |
| prompt_version | text not null | p. ej. `triage.v1`, `analisis.v1`, `redaccion.v1` |
| triage_decision | triage_decision | poblado cuando `etapa = 'triage'` |
| triage_categoria | categoria_exclusion | poblado si `triage_decision = 'excluir'` |
| triage_motivo | text | |
| triage_confianza | numeric(3,2) | 0 a 1 |
| relevancia | relevancia | poblado cuando `etapa = 'analisis'` |
| proposito | text | ¿qué busca? |
| motivacion | text | ¿por qué se emite? |
| servicio | servicio | uno solo; `todos` si es transversal |
| actividad | actividad | una sola; `otro` si ninguna aplica |
| efecto | efecto | el predominante (un solo valor, como la lista del Excel) |
| normas_afectadas | jsonb | `[{"tipo":"resolucion","numero":"101 120","anio":2026}]` |
| acciones | jsonb | `[{"tipo":"cierre_comentarios\|plazo_cumplimiento\|socializacion","fecha":"2026-11-30","descripcion":"..."}]` |
| highlights_raw | text | texto plano legible de los highlights |
| highlights | jsonb | `{"contexto":"... (opcional)","ideas":[{"etiqueta":"... (nullable)","texto":"...","sub":["..."]}]}` |
| pestana_destino | pestana_flujo | pestaña propuesta por reglas e IA (una sola) |
| acto_particular | boolean | el acto resuelve la solicitud de una empresa: se enruta a `actos_particulares`, no se descarta |
| titulo | text | título corto descriptivo para consulta (p. ej. "Circular UPME 123 de 2026 – …") |
| titulo_boletin | text | título descriptivo para el boletín, distinto del objeto (FR-036) |
| texto_redaccion | text | texto narrativo generado cuando `etapa = 'redaccion'` |
| que_implica | text | (P3) impacto para el lector |
| candidato_producto_final | boolean | |
| tokens_entrada, tokens_salida | int not null | |
| costo_usd | numeric(10,6) not null | base del cortacircuitos mensual de gasto |
| created_at | timestamptz not null | |

Restricciones e índices:
- `CHECK ((documento_id IS NOT NULL) <> (proyecto_ley_id IS NOT NULL))`
- Índices únicos parciales: `(documento_id, etapa, version) WHERE documento_id IS NOT NULL` y `(proyecto_ley_id, etapa, version) WHERE proyecto_ley_id IS NOT NULL`.
- `CHECK (etapa <> 'analisis' OR (highlights IS NOT NULL AND (coalesce(jsonb_array_length(highlights->'ideas'), 0) >= 1 OR coalesce(length(highlights->>'contexto'), 0) > 0)))` (flexible: permite párrafo narrativo, 1–5 ideas recomendadas o >5 en normas complejas; guía 1–5 aplicada en prompts).
- Índice sobre `(created_at)` para sumar `costo_usd` del mes actual en el cortacircuitos de gasto.

### `registros` (editable)
Se crea al pasar el documento a `pendiente_revision`, pre-diligenciado desde el último `analisis_ia` de etapa `analisis`.

| Columna | Tipo | Notas |
|---|---|---|
| documento_id | uuid pk fk → documentos | 1 a 1 con el documento |
| servicio | servicio | |
| actividad | actividad | |
| entidad_emisora | entidad_emisora | |
| tipo_norma | tipo_norma | |
| tipo_documento | tipo_documento | |
| numero | text not null | |
| fecha_emision, fecha_publicacion | date | |
| corte_mes | text not null | periodo `YYYY-MM` del corte (acumulativo para Balance Normativo Anual 2027) |
| titulo | text | título descriptivo para consulta ejecutiva (FR-044) |
| objeto | text | |
| proposito | text | editable desde la propuesta de IA |
| motivacion | text | editable desde la propuesta de IA |
| normas_afectadas | jsonb | editable desde la propuesta de IA |
| acto_particular | boolean default false | editable por el analista |
| highlights_raw | text | texto plano consolidado |
| highlights | jsonb | misma forma flexible (`etiqueta` nullable, `texto`, `sub[]`, `contexto`) |
| efecto | efecto | el predominante (un solo valor, como la lista del Excel) |
| ubicacion_url | text | URL oficial principal limpia (nullable en `documento_subido` o referencia textual) |
| urls_ubicacion | text[] | URLs adicionales cuando el registro enlaza más de un archivo oficial (ej. Circular + documento técnico) |
| ubicacion_texto | text | referencia textual cuando no existe URL (ej. `gc_1400_2025.pdf`) |
| fecha_limite_comentarios | date | fecha límite para comentarios en proyectos regulatorios |
| estado_consulta | text | estado de la consulta (`abierta`, `cerrada`, `ampliada`, nullable) |
| acciones | jsonb | |
| relevancia | relevancia | si es `ninguna`, la UI muestra aviso visible |
| pestana_destino | pestana_flujo not null | pestaña final, editable (una sola de las 5 de flujo) |
| alerta_desfase_fechas | boolean | se recalcula al editar las fechas |
| producto_final | boolean default false | |
| titulo_boletin | text | |
| que_implica | text | (P3) |
| prioridad | text | (P3) `alta` o `normal` |
| accion_equipo | accion_equipo | (C18) nullable |
| persona_a_cargo | uuid fk → perfiles | iniciales visibles |
| aprobado_por | uuid fk → perfiles | |
| aprobado_at | timestamptz | |
| updated_at | timestamptz | |

### `registro_ediciones` (auditoría)

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | |
| documento_id | uuid fk → documentos | nullable (exclusivo con `proyecto_ley_id`) |
| proyecto_ley_id | uuid fk → proyectos_ley | nullable (exclusivo con `documento_id`) |
| campo | text not null | |
| valor_ia | jsonb | |
| valor_final | jsonb | |
| usuario_id | uuid fk → perfiles | |
| created_at | timestamptz | |

Restricción: `CHECK ((documento_id IS NOT NULL) <> (proyecto_ley_id IS NOT NULL))`.

### `runs`

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | |
| fuente_id | uuid fk → fuentes | null si la corrida abarca todas |
| workflow_run_id | text | id de GitHub Actions |
| disparador | text not null | `cron_programado`, `manual_boton` o `documento_subido` |
| inicio, fin | timestamptz | |
| estado | estado_corrida not null | |
| heartbeat_at | timestamptz | latido de la corrida en curso; permite detectar un bloqueo abandonado |
| fuentes_total, fuentes_procesadas | int | base de la barra de progreso en el panel |
| nuevos, modificados, descartados, errores | int | |
| detalle | jsonb | mensajes de error y telemetría de cuota de APIs externas (p. ej. `croma_rate_limit_remaining`, `croma_rate_limit_reset`) |

Índice único parcial de bloqueo: `CREATE UNIQUE INDEX runs_una_sola_corrida_scraping_idx ON runs ((true)) WHERE estado = 'en_curso' AND disparador IN ('cron_programado', 'manual_boton');` (la carga manual `documento_subido` nunca bloquea ni es bloqueada por el scraping).

### `perfiles`

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | = `auth.users.id` |
| nombre | text not null | |
| iniciales | text **unique** not null | "Persona a cargo" |
| rol | rol_usuario not null | |
| activo | boolean not null default true | |

### `proyectos_ley` (inventario vivo)
Es la hoja "Proyectos de Ley" del Excel: no es un flujo mensual sino los proyectos vigentes con su estado actual y revisión humana.

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | |
| clave_dedupe | text **unique** | `(numero_camara_norm, numero_senado_norm)` |
| origen_captura | origen_captura not null | |
| numero_camara | text not null | p. ej. `575/2026`; `N/A` si no aplica |
| numero_senado | text not null | p. ej. `176/2025`; `N/A` si no aplica |
| tipo_ley | tipo_ley | |
| tema | text | libre, p. ej. "Biogás y Biometano" |
| grupo_tematico | text | encabezado de grupo del Excel (p. ej. "Tarifas", "Subsidios", "Energías renovables y alternativas de menor impacto ambiental") |
| servicio | servicio | |
| actividad | actividad | |
| objeto | text | título oficial |
| highlights_raw | text | texto plano consolidado |
| highlights | jsonb | párrafo o lista flexible de ideas (`t`, `x`, `sub[]`) |
| corte_mes | text | periodo `YYYY-MM` de incorporación o última actualización |
| estado | estado_legislativo | estado en el Congreso |
| etapa_orden | int | 1 (1.er debate) a 5 (Sanción/Ley), derivado de `estado` para el tablero Kanban |
| pendiente_ponente | boolean not null default false | derivado de `estado` para tarjeta Kanban |
| fecha_ultima_actualizacion_cr | date | "Fecha de última actualización en el CR" |
| efecto | efecto | |
| ubicacion_url | text | página del Congreso o gaceta |
| urls_ubicacion | text[] | URLs adicionales si existen |
| ubicacion_texto | text | referencia textual cuando no hay URL (p. ej. `gc_1400_2025.pdf`) |
| pistas | jsonb | comisión, legislatura, autor y estado crudo de la fuente |
| vigente | boolean not null default true | false si fue sancionado, archivado o retirado |
| estado_revision | estado_documento not null default 'pendiente_revision' | control humano (solo `aprobado` se exporta) |
| alerta_cambio_estado | boolean not null default false | true cuando la captura detecta un cambio de estado legislativo |
| producto_final | boolean not null default false | candidato a boletines/notas/artículos |
| titulo_boletin | text | |
| persona_a_cargo, aprobado_por | uuid fk → perfiles | |
| aprobado_at, created_at, updated_at | timestamptz | |

### `proyecto_ley_historial`

| Columna | Tipo |
|---|---|
| id | uuid pk |
| proyecto_ley_id | uuid fk → proyectos_ley |
| estado | estado_legislativo |
| estado_fuente_crudo | text |
| fecha | date |
| fuente_url | text |
| created_at | timestamptz |

### `relaciones_normativas` (trazabilidad, US11)
Solo se registra una relación cuando existe cita textual literal (`evidencia`) en el documento o en los metadatos oficiales de la entidad (BR-012).

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | |
| origen_documento_id | uuid fk → documentos | nullable (exclusivo con `origen_proyecto_ley_id`) |
| origen_proyecto_ley_id | uuid fk → proyectos_ley | nullable (exclusivo con `origen_documento_id`) |
| tipo_relacion | tipo_relacion not null | `modifica`, `adiciona`, `deroga`, `subroga`, `sustituye`, `referencia`, `relacionado` |
| destino_texto | text not null | nombre legible de la norma afectada (p. ej. "Decreto 1076 de 2015") |
| destino_clave | text | clave normalizada (`tipo-numero-anio`, ej. `decreto-1076-2015`) para enlazar en el grafo |
| destino_documento_id | uuid fk → documentos | nullable; poblado si el destino existe en `documentos` |
| destino_proyecto_ley_id | uuid fk → proyectos_ley | nullable; poblado si el destino existe en `proyectos_ley` |
| detalle | text | alcance específico (artículos, secciones, parágrafos) |
| campo_fuente | text not null | `Objeto`, `Highlights`, `Texto_Completo`, `Croma_Amendments` o `Manual` |
| evidencia | text not null | cita textual literal que soporta la relación (obligatoria, BR-012) |
| detectada_auto | boolean not null default true | `true` si proviene de IA, regex o Croma |
| revisada | boolean not null default false | `true` tras confirmación o edición humana |
| revisada_por | uuid fk → perfiles | |
| created_at, updated_at | timestamptz | |

Restricciones e índices:
- `CHECK ((origen_documento_id IS NOT NULL) <> (origen_proyecto_ley_id IS NOT NULL))`
- `CHECK (NOT (destino_documento_id IS NOT NULL AND destino_proyecto_ley_id IS NOT NULL))`
- `CHECK (length(trim(evidencia)) > 0)`
- Índices en `(origen_documento_id)`, `(origen_proyecto_ley_id)`, `(destino_clave)` y `(tipo_relacion)`.

### `comentarios` (P3)

| Columna | Tipo | Notas |
|---|---|---|
| id | uuid pk | |
| documento_id | uuid fk → documentos | nullable (exclusivo con `proyecto_ley_id`) |
| proyecto_ley_id | uuid fk → proyectos_ley | nullable (exclusivo con `documento_id`) |
| autor_id | uuid fk → perfiles | |
| texto | text not null | |
| menciona | uuid[] | personas mencionadas (como las @menciones del Excel) |
| resuelto | boolean not null default false | |
| created_at | timestamptz | |

Restricción: `CHECK ((documento_id IS NOT NULL) <> (proyecto_ley_id IS NOT NULL))`.

### `boletines` (productos editoriales) y `boletin_items`

| Tabla / Columna | Tipo | Notas |
|---|---|---|
| `boletines.id` | uuid pk | |
| `boletines.tipo_producto` | tipo_producto not null default 'boletin' | `boletin`, `nota_prensa` o `articulo` |
| `boletines.numero_edicion` | int | nullable; único parcial `WHERE tipo_producto = 'boletin' AND numero_edicion IS NOT NULL` |
| `boletines.periodo` | text | `YYYY-MM` del mes cubierto |
| `boletines.titulo` | text not null | |
| `boletines.elaborado_por` | uuid fk → perfiles | línea "elaborado por" |
| `boletines.dirigido_por` | uuid fk → perfiles | línea "bajo la dirección de" |
| `boletines.estado` | estado_boletin not null default 'borrador' | |
| `boletines.archivo_storage_path` | text | borrador `.docx` en bucket privado `productos-generados` |
| `boletines.created_at, updated_at` | timestamptz | |
| `boletin_items.id` | uuid pk | |
| `boletin_items.boletin_id` | uuid fk → boletines | on delete cascade |
| `boletin_items.documento_id` | uuid fk → documentos | nullable (exclusivo con `proyecto_ley_id`) |
| `boletin_items.proyecto_ley_id` | uuid fk → proyectos_ley | nullable (exclusivo con `documento_id`) |
| `boletin_items.seccion` | servicio | sección del boletín (por servicio) |
| `boletin_items.entidad` | entidad_emisora | subsección |
| `boletin_items.orden` | int not null | |
| `boletin_items.titulo` | text not null | editable; parte de `titulo_boletin` |
| `boletin_items.texto` | text not null | párrafos narrativos editables, derivados de los Highlights |
| `boletin_items.created_at, updated_at` | timestamptz | |

Restricción en `boletin_items`: `CHECK ((documento_id IS NOT NULL) <> (proyecto_ley_id IS NOT NULL))`.

## 4. Vistas (consulta ejecutiva, trazabilidad y pestañas del Excel)

| Vista | Origen y filtro |
|---|---|
| Todos | `registros` donde `pestana_destino = 'todos'` |
| Energía | `registros` donde `pestana_destino = 'energia'` |
| Gas | `registros` donde `pestana_destino = 'gas'` (incluye gas, GLP, petróleo, combustibles líquidos y biocombustibles) |
| Proyectos | `registros` donde `pestana_destino = 'proyectos'` |
| Actos Administrativos Particular | `registros` donde `pestana_destino = 'actos_particulares'` |
| Proyectos de Ley | tabla `proyectos_ley` donde `vigente = true` |
| **Consulta — Inventario normativo** | `registros` aprobados donde `tipo_documento = 'definitivo'` y `acto_particular = false` |
| **Consulta — Proyectos regulatorios** | `registros` aprobados donde `tipo_documento = 'proyecto'` |
| **Consulta — Actos particulares** | `registros` aprobados donde `acto_particular = true` |
| **Trazabilidad — Pendientes de documentar** | `registros`/`proyectos_ley` con `efecto IN ('modifica','adiciona','deroga')` sin fila fuerte en `relaciones_normativas` |
| **Balance Anual** | agregación por `corte_mes`, `entidad_emisora`, `servicio`, `actividad`, `efecto` y `destino_clave` sobre registros aprobados |

**Regla por defecto propuesta** para rellenar `pestana_destino` (editable; BR-007, a confirmar en C3 y C16): documento en consulta → `proyectos`; acto de una empresa en particular (`acto_particular = true`) → `actos_particulares`; Servicio `todos` o `hidrogeno` (provisional) → `todos`; Energía Eléctrica → `energia`; Gas Combustible, Combustibles Líquidos, Petróleo y Biocombustibles → `gas`.

## 5. Transiciones de estado

| De | A | Quién |
|---|---|---|
| nuevo | descartado | pipeline (triage `excluir`) |
| nuevo | pendiente_revision | pipeline (`relevante` o `dudoso`) |
| nuevo | error | pipeline |
| error | nuevo | reintento (pipeline o admin) |
| descartado | pendiente_revision | analista (restaurar) |
| pendiente_revision | aprobado | analista / director |
| pendiente_revision | rechazado | analista / director |
| rechazado | pendiente_revision | analista / director |
| aprobado | pendiente_revision | analista / director (reabrir) |

En `proyectos_ley`, `estado_revision` sigue las transiciones `pendiente_revision` ↔ `aprobado` / `rechazado`; un cambio de estado legislativo detectado por el pipeline pasa un proyecto `aprobado` de vuelta a `pendiente_revision` con `alerta_cambio_estado = true`.

## 6. Reglas de validación

- `numero` no nulo; `N/A` si es un proyecto sin numeración (BR-002).
- `highlights` debe contener al menos 1 idea o un `contexto` narrativo no vacío (guía de estilo: 1 a 5 ideas, con etiqueta y sub-viñetas opcionales; BR-004).
- Toda fila de `relaciones_normativas` exige `evidencia` textual no vacía (BR-012).
- Advertencias de calidad al aprobar y al editar (FR-033): duplicado por `(entidad_emisora, tipo_norma, numero_norm)`, número que no coincide con la URL o el título, `numero` o `efecto` vacíos, URL con parámetros de seguimiento (se limpian al guardar).
- Solo `aprobado` es exportable (FR-017), tanto en `registros` (vía `documentos.estado = 'aprobado'`) como en `proyectos_ley` (`estado_revision = 'aprobado'`).
- `persona_a_cargo` y `aprobado_por` obligatorios para `aprobado`.
- Solo una corrida de scraping (`cron_programado` o `manual_boton`) en estado `en_curso` a la vez; una corrida sin latido por más de 15 minutos pasa a `fallida`.
- `fecha_emision` y `fecha_publicacion` se aceptan distintas; `alerta_desfase_fechas` es true cuando la publicación cae en un mes o año posterior a la emisión, recalculándose tanto en el pipeline como al editar en el panel.

## 7. Acceso (RLS) y Storage

| Tabla / Bucket | Lectura | Escritura |
|---|---|---|
| `fuentes` | usuarios activos | admin |
| `documentos` | usuarios activos | módulo de pipeline (`service_role`); la interfaz solo cambia `estado` en transiciones permitidas con sesión del usuario |
| `analisis_ia` | usuarios activos | solo el módulo de pipeline (`service_role`) — INSERT únicamente (inmutable) |
| `registros` | usuarios activos | analistas, director y admin |
| `registro_ediciones` | usuarios activos | analistas, director y admin (INSERT únicamente) |
| `runs` | usuarios activos | solo el módulo de pipeline (`service_role`) |
| `perfiles` | usuarios activos (sin datos sensibles) | admin; cada usuario edita el suyo (sin cambiar rol ni activo) |
| `proyectos_ley`, `proyecto_ley_historial` | usuarios activos | analistas, director y admin (editar); el historial lo escribe el pipeline (`service_role`) |
| `relaciones_normativas` | usuarios activos | pipeline (`service_role`) inserta automáticas; analistas, director y admin crean, editan, confirman (`revisada = true`) o eliminan |
| `comentarios` | usuarios activos | usuarios activos (INSERT); el autor o el director marcan resuelto |
| `boletines`, `boletin_items` | usuarios activos | analistas, director y admin |
| Bucket privado `documentos-subidos` | usuarios activos mediante URL firmada | analistas, director y admin (subir) |
| Bucket privado `productos-generados` | usuarios activos mediante URL firmada | analistas, director y admin (generar/descargar borradores Word); purga automática de borradores antiguos si el uso supera el 80% de 1 GB |

## 8. Preguntas abiertas que afectan el esquema

- C3: pestaña o vista para hidrógeno (default: `todos` y actividad exportada `Otro`).
- C4: confirmar vigencia de `Hoja5` y corrección de erratas.
- C16: criterio exacto de actos particulares.
- C15 y C18: `persona_a_cargo` y `accion_equipo` se mantienen como campos internos mientras no se soliciten en el Excel.
- Equivalencias entre los 20 estados de la Cámara y los 16 de `estado_legislativo`: pendiente tabla de mapeo en T095.
- C13 (resuelta): `fuentes` tiene 17 rutas, según la lista del cliente.

## 9. Mapeo a las columnas del Excel (exportación)

El .xlsx se **construye desde cero** con siete hojas: seis de datos y la hoja de listas `Hoja5`, regenerada desde los enums, con validaciones de lista en cada columna. No se abre y re-guarda el archivo de la firma con `openpyxl`, porque eso elimina sus listas desplegables (extensión x14).

**Hojas de flujo** (Todos, Energía, Gas, Proyectos, Actos Administrativos Particular):

| Columna del Excel | Origen en `registros` |
|---|---|
| A Servicio (en Todos: "Servicio \| Tema") | `servicio` (etiqueta) |
| B Actividad | `actividad` (etiqueta; las de hidrógeno salen como "Otro") |
| C Entidad Emisora | `entidad_emisora` (etiqueta) |
| D Tipo de Norma | `tipo_norma` (etiqueta) |
| E Tipo de Documento | `tipo_documento` ("Proyecto" o "Definitiva") |
| F Número | `numero` (formato canónico) |
| G Fecha de Emisión o Publicación | `fecha_publicacion`; si falta, `fecha_emision` |
| H Objeto | `objeto` (infinitivo) |
| I Highlights | cada idea como `Etiqueta: texto`, una por línea (con saltos de línea reales) |
| J Efectos | `efecto` (etiqueta) |
| K Ubicación | hipervínculo a `ubicacion_url` (sin parámetros de seguimiento) con texto etiqueta, p. ej. "CIRCULAR No. 363 de 2026 CREG". Si `origen_captura = 'documento_subido'` y no hay `ubicacion_url`, enlaza a `https://<APP_BASE_URL>/documentos/<documento_id>` con etiqueta `"Archivo cargado — <archivo_nombre>"`. Si solo hay `ubicacion_texto`, escribe ese texto |
| L Disposición afectada *(opcional §7.2)* | concatenación de `relaciones_normativas.destino_texto` fuertes confirmadas |
| M Tipo de relación *(opcional §7.2)* | tipo de relación predominante confirmada |

**Proyectos de Ley:** Servicio, Actividad, Tema, Nro. Cámara, Nro. Senado, Fecha de última actualización en el CR, Tipo, Objeto, Highlights, Estado, Efectos, Ubicación; con filas combinadas de grupo (`grupo_tematico`) entre los bloques. Incluye todos los proyectos vigentes con `estado_revision = 'aprobado'`, no solo los del mes.

**Formato observado:** encabezados en negrita, primera fila fija, Objeto, Highlights y Ubicación como columnas anchas (en Gas: 36, 66 y 38 caracteres), y una fila por registro. `persona_a_cargo` y `accion_equipo` no se exportan mientras el Excel no tenga esas columnas (C15, C18). El nombre de la hoja "Actos Administrativos Particular" se genera sin errata (salvo instrucción distinta en C19).

## 10. Registro de cambios

| Fecha | Cambio |
|---|---|
| 2026-11-04 | Versión inicial |
| 2026-11-10 | v2: servicio con los 4 valores del stack, `pestana_destino`, `origen_captura`, `alerta_desfase_fechas`, archivos cargados en Storage, latido y progreso en `runs`; se quita `texto_extraido` |
| 2026-11-11 | v3: servicio con los 13 valores del Excel, entidades (11), tipos de norma (10), pestaña única de seis valores, servicio, actividad y efecto de valor único, Highlights con etiquetas, `epigrafe` y `numero_norm`, `acto_particular`, nuevas tablas (`proyectos_ley`, historial, `comentarios`, `boletines`), rol `director`, mapeo de exportación |
| 2026-11-23 | v4: `fuera_de_alcance`; `fuentes.urls_adicionales`, `grupo` y tecnología `descarga`; `documentos`: precisión de fecha, ventana de comentarios, sección de origen, pistas y anexos en jsonb; `origen_captura` pasa a `automatico_programado` |
| 2026-12-15 | v6.0 (Opción A): añadida tabla `relaciones_normativas` y enum `tipo_relacion` (7 valores); añadido `'varios'` a `actividad`; `highlights` flexibles con `sub[]` y `highlights_raw`; añadidos `corte_mes`, `titulo`, `urls_ubicacion`, `ubicacion_texto`, `fecha_limite_comentarios`, `estado_consulta` en `registros`, y `etapa_orden`/`pendiente_ponente` en `proyectos_ley`; nuevas vistas de consulta ejecutiva, pendientes de documentar y Balance Anual |
| 2026-12-09 | v5.1: documentado uso de `tecnologia = 'api'` (Croma API) en `fuentes`, metadatos de Croma (`kind`, `gazette`, `amendments`, `croma_act_id`) en `documentos.pistas` y telemetría de cuota (`croma_rate_limit_remaining`) en `runs.detalle` |
| 2026-12-09 | v5: `analisis_ia` por `etapa_ia` (trazabilidad separada y soporte a `proyectos_ley`); `clave_dedupe` con año y hash seguro para `N/A`; `pestana_flujo` de 5 valores (6.ª pestaña desde `proyectos_ley`); bloqueo parcial de `runs` solo para scraping; añadidos `proposito`, `motivacion`, `normas_afectadas`, `acto_particular` en `registros`; añadidos `estado_revision` y `alerta_cambio_estado` en `proyectos_ley`; `boletines` generalizado con `tipo_producto` y PK en `boletin_items`; bucket `productos-generados`; `fuentes.requiere_actions`; corregida URL en Excel para `documento_subido` y erratas |
