-- ============================================================================
-- Migración 005 — Ajustes MVP: fuente Gaceta del Congreso y vistas de balance
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Actualizar fuente 00000000-0000-4000-8000-000000000018 a Gaceta del Congreso (Croma API)
-- ----------------------------------------------------------------------------
UPDATE public.fuentes
SET
  entidad = 'Congreso',
  nombre = 'Congreso — Gaceta del Congreso (Croma API)',
  url = 'https://api.croma.run/co/imprenta/gaceta-documents-search/v1',
  grupo = 'congreso_gaceta',
  tipo_documento_default = 'proyecto',
  tecnologia = 'api',
  requiere_actions = false,
  activa = true,
  notas = 'Gaceta del Congreso via Croma API Dataset (/co/imprenta/gaceta-documents-search/v1, 1 credito/solicitud) con filtro energetico para proyectos_ley y ponencias (US10). Diario Oficial queda en carga manual tras T105.'
WHERE id = '00000000-0000-4000-8000-000000000018';

-- ----------------------------------------------------------------------------
-- 2. Corregir public.v_balance_anual (eliminar destino_clave para evitar doble conteo)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS public.v_balance_anual;

CREATE VIEW public.v_balance_anual
WITH (security_invoker = true) AS
WITH relaciones_por_doc AS (
  SELECT
    rn.origen_documento_id,
    count(*) AS total_relaciones
  FROM public.relaciones_normativas rn
  WHERE rn.origen_documento_id IS NOT NULL
    AND rn.tipo_relacion IN ('modifica', 'adiciona', 'deroga', 'subroga', 'sustituye')
  GROUP BY rn.origen_documento_id
)
SELECT
  r.corte_mes,
  r.entidad_emisora,
  r.servicio,
  r.actividad,
  r.efecto,
  count(r.documento_id) AS total_registros,
  coalesce(sum(rel.total_relaciones), 0)::bigint AS total_relaciones_fuertes
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
LEFT JOIN relaciones_por_doc rel ON rel.origen_documento_id = r.documento_id
WHERE d.estado = 'aprobado'
GROUP BY
  r.corte_mes,
  r.entidad_emisora,
  r.servicio,
  r.actividad,
  r.efecto;

-- ----------------------------------------------------------------------------
-- 3. Crear public.v_balance_normas_intervenidas
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW public.v_balance_normas_intervenidas
WITH (security_invoker = true) AS
SELECT
  r.corte_mes,
  rn.destino_clave,
  min(rn.destino_texto) AS destino_texto_ejemplo,
  count(DISTINCT r.documento_id) AS total_normas_origen,
  count(rn.id) AS total_menciones
FROM public.registros r
JOIN public.documentos d ON d.id = r.documento_id
JOIN public.relaciones_normativas rn
  ON rn.origen_documento_id = r.documento_id
 AND rn.tipo_relacion IN ('modifica', 'adiciona', 'deroga', 'subroga', 'sustituye')
 AND rn.destino_clave IS NOT NULL
WHERE d.estado = 'aprobado'
GROUP BY
  r.corte_mes,
  rn.destino_clave;
