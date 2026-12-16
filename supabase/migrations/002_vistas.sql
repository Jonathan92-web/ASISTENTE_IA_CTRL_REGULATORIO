-- ============================================================================
-- T013: Migración 002 — Restricciones CHECK, índices y vistas
-- Referencia: specs/001-control-normativo/data-model.md (v6.0)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Restricciones CHECK
-- ----------------------------------------------------------------------------

-- analisis_ia: exclusividad mutua y highlights flexibles en etapa 'analisis'
ALTER TABLE public.analisis_ia
  ADD CONSTRAINT analisis_ia_origen_exclusivo_chk
  CHECK ((documento_id IS NOT NULL) <> (proyecto_ley_id IS NOT NULL));

ALTER TABLE public.analisis_ia
  ADD CONSTRAINT analisis_ia_highlights_analisis_chk
  CHECK (
    etapa <> 'analisis'
    OR (
      highlights IS NOT NULL
      AND (
        (CASE WHEN jsonb_typeof(highlights->'ideas') = 'array' THEN jsonb_array_length(highlights->'ideas') ELSE 0 END) >= 1
        OR coalesce(length(trim(highlights->>'contexto')), 0) > 0
      )
    )
  );

-- registro_ediciones: exclusividad mutua
ALTER TABLE public.registro_ediciones
  ADD CONSTRAINT registro_ediciones_origen_exclusivo_chk
  CHECK ((documento_id IS NOT NULL) <> (proyecto_ley_id IS NOT NULL));

-- relaciones_normativas: exclusividad mutua en origen/destino y evidencia no vacía
ALTER TABLE public.relaciones_normativas
  ADD CONSTRAINT relaciones_normativas_origen_exclusivo_chk
  CHECK ((origen_documento_id IS NOT NULL) <> (origen_proyecto_ley_id IS NOT NULL));

ALTER TABLE public.relaciones_normativas
  ADD CONSTRAINT relaciones_normativas_destino_exclusivo_chk
  CHECK (NOT (destino_documento_id IS NOT NULL AND destino_proyecto_ley_id IS NOT NULL));

ALTER TABLE public.relaciones_normativas
  ADD CONSTRAINT relaciones_normativas_evidencia_no_vacia_chk
  CHECK (length(trim(evidencia)) > 0);

-- comentarios: exclusividad mutua
ALTER TABLE public.comentarios
  ADD CONSTRAINT comentarios_origen_exclusivo_chk
  CHECK ((documento_id IS NOT NULL) <> (proyecto_ley_id IS NOT NULL));

-- boletin_items: exclusividad mutua
ALTER TABLE public.boletin_items
  ADD CONSTRAINT boletin_items_origen_exclusivo_chk
  CHECK ((documento_id IS NOT NULL) <> (proyecto_ley_id IS NOT NULL));

-- ----------------------------------------------------------------------------
-- 2. Índices de rendimiento y unicidad
-- ----------------------------------------------------------------------------

-- documentos
CREATE INDEX documentos_estado_idx
  ON public.documentos (estado);

CREATE INDEX documentos_fecha_publicacion_desc_idx
  ON public.documentos (fecha_publicacion DESC);

CREATE INDEX documentos_entidad_tipo_numero_norm_idx
  ON public.documentos (entidad_emisora, tipo_norma, numero_norm);

CREATE INDEX documentos_objeto_fts_idx
  ON public.documentos USING GIN (to_tsvector('spanish', coalesce(objeto, '')));

CREATE INDEX documentos_fuente_id_idx
  ON public.documentos (fuente_id);

CREATE INDEX documentos_subido_por_idx
  ON public.documentos (subido_por);

-- analisis_ia
CREATE UNIQUE INDEX analisis_ia_documento_etapa_version_uidx
  ON public.analisis_ia (documento_id, etapa, version)
  WHERE documento_id IS NOT NULL;

CREATE UNIQUE INDEX analisis_ia_proyecto_etapa_version_uidx
  ON public.analisis_ia (proyecto_ley_id, etapa, version)
  WHERE proyecto_ley_id IS NOT NULL;

CREATE INDEX analisis_ia_created_at_idx
  ON public.analisis_ia (created_at);

-- registros
CREATE INDEX registros_corte_mes_pestana_idx
  ON public.registros (corte_mes, pestana_destino);

CREATE INDEX registros_pestana_destino_idx
  ON public.registros (pestana_destino);

CREATE INDEX registros_entidad_tipo_corte_idx
  ON public.registros (entidad_emisora, tipo_norma, corte_mes);

CREATE INDEX registros_persona_a_cargo_idx
  ON public.registros (persona_a_cargo);

CREATE INDEX registros_aprobado_por_idx
  ON public.registros (aprobado_por);

-- proyectos_ley
CREATE INDEX proyectos_ley_vigente_idx
  ON public.proyectos_ley (vigente);

CREATE INDEX proyectos_ley_estado_revision_idx
  ON public.proyectos_ley (estado_revision);

CREATE INDEX proyectos_ley_corte_mes_idx
  ON public.proyectos_ley (corte_mes);

-- proyecto_ley_historial
CREATE INDEX proyecto_ley_historial_proyecto_ley_id_idx
  ON public.proyecto_ley_historial (proyecto_ley_id);

-- relaciones_normativas
CREATE INDEX relaciones_normativas_origen_documento_id_idx
  ON public.relaciones_normativas (origen_documento_id);

CREATE INDEX relaciones_normativas_origen_proyecto_ley_id_idx
  ON public.relaciones_normativas (origen_proyecto_ley_id);

CREATE INDEX relaciones_normativas_destino_clave_idx
  ON public.relaciones_normativas (destino_clave);

CREATE INDEX relaciones_normativas_tipo_relacion_idx
  ON public.relaciones_normativas (tipo_relacion);

CREATE INDEX relaciones_normativas_destino_documento_id_idx
  ON public.relaciones_normativas (destino_documento_id);

CREATE INDEX relaciones_normativas_destino_proyecto_ley_id_idx
  ON public.relaciones_normativas (destino_proyecto_ley_id);

-- registro_ediciones
CREATE INDEX registro_ediciones_documento_id_idx
  ON public.registro_ediciones (documento_id);

CREATE INDEX registro_ediciones_proyecto_ley_id_idx
  ON public.registro_ediciones (proyecto_ley_id);

CREATE INDEX registro_ediciones_usuario_id_idx
  ON public.registro_ediciones (usuario_id);

-- comentarios
CREATE INDEX comentarios_documento_id_idx
  ON public.comentarios (documento_id);

CREATE INDEX comentarios_proyecto_ley_id_idx
  ON public.comentarios (proyecto_ley_id);

-- boletin_items
CREATE INDEX boletin_items_boletin_id_idx
  ON public.boletin_items (boletin_id);

-- runs: una sola corrida de scraping a la vez (no bloquea documento_subido)
CREATE UNIQUE INDEX runs_una_sola_corrida_scraping_idx
  ON public.runs ((true))
  WHERE estado = 'en_curso'
    AND disparador IN ('cron_programado', 'manual_boton');

-- boletines: número de edición único solo para boletines cuando no es nulo
CREATE UNIQUE INDEX boletines_numero_edicion_boletin_uidx
  ON public.boletines (numero_edicion)
  WHERE tipo_producto = 'boletin'
    AND numero_edicion IS NOT NULL;

-- ----------------------------------------------------------------------------
-- 3. Vistas (todas con security_invoker = true)
-- ----------------------------------------------------------------------------

-- 3.1 Cinco pestañas de flujo (registros + estado de documentos)
CREATE OR REPLACE VIEW public.v_pestana_todos
WITH (security_invoker = true) AS
SELECT
  r.*,
  d.estado AS estado_documento,
  d.origen_captura,
  d.clave_dedupe
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE r.pestana_destino = 'todos';

CREATE OR REPLACE VIEW public.v_pestana_energia
WITH (security_invoker = true) AS
SELECT
  r.*,
  d.estado AS estado_documento,
  d.origen_captura,
  d.clave_dedupe
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE r.pestana_destino = 'energia';

CREATE OR REPLACE VIEW public.v_pestana_gas
WITH (security_invoker = true) AS
SELECT
  r.*,
  d.estado AS estado_documento,
  d.origen_captura,
  d.clave_dedupe
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE r.pestana_destino = 'gas';

CREATE OR REPLACE VIEW public.v_pestana_proyectos
WITH (security_invoker = true) AS
SELECT
  r.*,
  d.estado AS estado_documento,
  d.origen_captura,
  d.clave_dedupe
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE r.pestana_destino = 'proyectos';

CREATE OR REPLACE VIEW public.v_pestana_actos_particulares
WITH (security_invoker = true) AS
SELECT
  r.*,
  d.estado AS estado_documento,
  d.origen_captura,
  d.clave_dedupe
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE r.pestana_destino = 'actos_particulares';

-- 3.2 Sexta pestaña: Proyectos de Ley vigentes
CREATE OR REPLACE VIEW public.v_pestana_proyectos_ley
WITH (security_invoker = true) AS
SELECT *
FROM public.proyectos_ley
WHERE vigente = true;

-- 3.3 Vistas de consulta ejecutiva (solo registros aprobados)
CREATE OR REPLACE VIEW public.v_consulta_inventario
WITH (security_invoker = true) AS
SELECT
  r.*,
  d.estado AS estado_documento,
  d.origen_captura,
  d.clave_dedupe
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE d.estado = 'aprobado'
  AND r.tipo_documento = 'definitivo'
  AND r.acto_particular = false;

CREATE OR REPLACE VIEW public.v_consulta_proyectos
WITH (security_invoker = true) AS
SELECT
  r.*,
  d.estado AS estado_documento,
  d.origen_captura,
  d.clave_dedupe
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE d.estado = 'aprobado'
  AND r.tipo_documento = 'proyecto';

CREATE OR REPLACE VIEW public.v_consulta_actos
WITH (security_invoker = true) AS
SELECT
  r.*,
  d.estado AS estado_documento,
  d.origen_captura,
  d.clave_dedupe
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE d.estado = 'aprobado'
  AND r.acto_particular = true;

-- 3.4 Trazabilidad — Pendientes de documentar
CREATE OR REPLACE VIEW public.v_trazabilidad_pendientes
WITH (security_invoker = true) AS
SELECT
  'registro'::text AS tipo_origen,
  r.documento_id AS origen_id,
  r.documento_id,
  NULL::uuid AS proyecto_ley_id,
  r.entidad_emisora,
  r.tipo_norma,
  r.numero,
  r.titulo,
  r.objeto,
  r.efecto,
  r.corte_mes,
  d.estado AS estado_revision
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
WHERE r.efecto IN ('modifica', 'adiciona', 'deroga')
  AND d.estado <> 'descartado'
  AND NOT EXISTS (
    SELECT 1
    FROM public.relaciones_normativas rn
    WHERE rn.origen_documento_id = r.documento_id
      AND rn.tipo_relacion IN ('modifica', 'adiciona', 'deroga', 'subroga', 'sustituye')
  )
UNION ALL
SELECT
  'proyecto_ley'::text AS tipo_origen,
  p.id AS origen_id,
  NULL::uuid AS documento_id,
  p.id AS proyecto_ley_id,
  'cr'::public.entidad_emisora AS entidad_emisora,
  'ley'::public.tipo_norma AS tipo_norma,
  p.numero_camara AS numero,
  p.titulo_boletin AS titulo,
  p.objeto,
  p.efecto,
  p.corte_mes,
  p.estado_revision
FROM public.proyectos_ley p
WHERE p.vigente = true
  AND p.efecto IN ('modifica', 'adiciona', 'deroga')
  AND NOT EXISTS (
    SELECT 1
    FROM public.relaciones_normativas rn
    WHERE rn.origen_proyecto_ley_id = p.id
      AND rn.tipo_relacion IN ('modifica', 'adiciona', 'deroga', 'subroga', 'sustituye')
  );

-- 3.5 Balance Normativo Anual (agregación sobre registros aprobados)
CREATE OR REPLACE VIEW public.v_balance_anual
WITH (security_invoker = true) AS
SELECT
  r.corte_mes,
  r.entidad_emisora,
  r.servicio,
  r.actividad,
  r.efecto,
  rn.destino_clave,
  count(DISTINCT r.documento_id) AS total_registros,
  count(rn.id) AS total_relaciones_fuertes
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
LEFT JOIN public.relaciones_normativas rn
  ON rn.origen_documento_id = r.documento_id
  AND rn.tipo_relacion IN ('modifica', 'adiciona', 'deroga', 'subroga', 'sustituye')
WHERE d.estado = 'aprobado'
GROUP BY
  r.corte_mes,
  r.entidad_emisora,
  r.servicio,
  r.actividad,
  r.efecto,
  rn.destino_clave;
