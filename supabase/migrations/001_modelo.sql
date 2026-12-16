-- ============================================================================
-- T012: Migración 001 — Enums, función set_updated_at(), tablas y triggers
-- Referencia: specs/001-control-normativo/data-model.md (v6.0)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Enums (21 tipos)
-- ----------------------------------------------------------------------------

CREATE TYPE public.servicio AS ENUM (
  'gas_general',
  'gas_natural',
  'gas_natural_licuado',
  'glp',
  'energia_general',
  'energia_convencional',
  'energia_renovable',
  'energia_zni',
  'petroleo',
  'combustibles_liquidos',
  'biocombustibles',
  'hidrogeno',
  'todos'
);

CREATE TYPE public.actividad AS ENUM (
  'produccion',
  'generacion',
  'transporte',
  'transmision',
  'distribucion',
  'comercializacion',
  'varios',
  'otro',
  'acondicionamiento',
  'almacenamiento',
  'restitucion'
);

CREATE TYPE public.entidad_emisora AS ENUM (
  'cr',
  'conpes',
  'sspd',
  'mme',
  'upme',
  'creg',
  'mhacienda',
  'mads',
  'anh',
  'gestor_mercado',
  'otro'
);

CREATE TYPE public.tipo_norma AS ENUM (
  'ley',
  'decreto',
  'resolucion',
  'circular',
  'd_conpes',
  'acuerdo',
  'informe',
  'boletin',
  'auto',
  'otro'
);

CREATE TYPE public.tipo_documento AS ENUM (
  'proyecto',
  'definitivo'
);

CREATE TYPE public.efecto AS ENUM (
  'modifica',
  'adiciona',
  'deroga',
  'ninguno'
);

CREATE TYPE public.tipo_relacion AS ENUM (
  'modifica',
  'adiciona',
  'deroga',
  'subroga',
  'sustituye',
  'referencia',
  'relacionado'
);

CREATE TYPE public.relevancia AS ENUM (
  'equipo',
  'equipo_publico',
  'ninguna'
);

CREATE TYPE public.pestana_flujo AS ENUM (
  'todos',
  'energia',
  'gas',
  'proyectos',
  'actos_particulares'
);

CREATE TYPE public.origen_captura AS ENUM (
  'automatico_programado',
  'manual_boton',
  'documento_subido'
);

CREATE TYPE public.etapa_ia AS ENUM (
  'triage',
  'analisis',
  'redaccion'
);

CREATE TYPE public.tipo_producto AS ENUM (
  'boletin',
  'nota_prensa',
  'articulo'
);

CREATE TYPE public.tipo_ley AS ENUM (
  'acto_legislativo',
  'ley_estatutaria',
  'ley_ordinaria',
  'ley_organica'
);

CREATE TYPE public.estado_legislativo AS ENUM (
  'pend_ponente_1er_debate',
  'pend_ponente_2do_debate',
  'pend_ponente_3er_debate',
  'pend_ponente_4to_debate',
  'pend_1er_debate_camara',
  'pend_1er_debate_senado',
  'pend_2do_debate_plenaria_camara',
  'pend_2do_debate_plenaria_senado',
  'pend_3er_debate_camara',
  'pend_3er_debate_senado',
  'pend_4to_debate_plenaria_camara',
  'pend_4to_debate_plenaria_senado',
  'pend_1er_debate_ambas',
  'pend_2do_debate_ambas',
  'pend_sancion',
  'ley_sancionada'
);

CREATE TYPE public.accion_equipo AS ENUM (
  'analizar',
  'seguimiento',
  'memorando_analisis'
);

CREATE TYPE public.estado_boletin AS ENUM (
  'borrador',
  'revisado',
  'publicado'
);

CREATE TYPE public.estado_documento AS ENUM (
  'nuevo',
  'descartado',
  'pendiente_revision',
  'aprobado',
  'rechazado',
  'error'
);

CREATE TYPE public.triage_decision AS ENUM (
  'excluir',
  'relevante',
  'dudoso'
);

CREATE TYPE public.categoria_exclusion AS ENUM (
  'giro_pago',
  'administrativo_entidad',
  'informativo',
  'fuera_de_alcance',
  'otro'
);

CREATE TYPE public.rol_usuario AS ENUM (
  'analista',
  'director',
  'admin'
);

CREATE TYPE public.estado_corrida AS ENUM (
  'en_curso',
  'ok',
  'parcial',
  'fallida'
);

-- ----------------------------------------------------------------------------
-- 2. Función trigger reutilizable para updated_at
-- ----------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

-- ----------------------------------------------------------------------------
-- 3. Tablas (13 tablas en orden estricto de claves foráneas)
-- ----------------------------------------------------------------------------

-- 3.1 fuentes
CREATE TABLE public.fuentes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  entidad text NOT NULL,
  nombre text NOT NULL,
  url text NOT NULL,
  urls_adicionales text[],
  grupo text,
  tipo_documento_default public.tipo_documento,
  tecnologia text NOT NULL,
  requiere_actions boolean NOT NULL DEFAULT false,
  dificultad text,
  activa boolean NOT NULL DEFAULT true,
  ultimo_ok_at timestamptz,
  notas text
);

-- 3.2 perfiles
CREATE TABLE public.perfiles (
  id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  nombre text NOT NULL,
  iniciales text NOT NULL UNIQUE,
  rol public.rol_usuario NOT NULL,
  activo boolean NOT NULL DEFAULT true
);

-- 3.3 documentos
CREATE TABLE public.documentos (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  fuente_id uuid REFERENCES public.fuentes(id),
  origen_captura public.origen_captura NOT NULL,
  entidad_emisora public.entidad_emisora NOT NULL,
  tipo_norma public.tipo_norma NOT NULL,
  tipo_documento public.tipo_documento NOT NULL,
  numero text NOT NULL,
  numero_norm text NOT NULL,
  epigrafe text,
  objeto text,
  fecha_emision date,
  fecha_publicacion date,
  fecha_publicacion_precision text DEFAULT 'dia',
  comentarios_desde date,
  comentarios_hasta date,
  seccion_origen text,
  pistas jsonb,
  url_ubicacion text,
  anexos jsonb,
  clave_dedupe text NOT NULL UNIQUE,
  contenido_hash text,
  archivo_storage_path text,
  archivo_nombre text,
  subido_por uuid REFERENCES public.perfiles(id),
  alerta_desfase_fechas boolean NOT NULL DEFAULT false,
  requiere_verificacion_respaldo boolean NOT NULL DEFAULT false,
  estado public.estado_documento NOT NULL DEFAULT 'nuevo',
  descarte_categoria public.categoria_exclusion,
  descarte_motivo text,
  primera_vez_visto_at timestamptz DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- 3.4 proyectos_ley
CREATE TABLE public.proyectos_ley (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  clave_dedupe text NOT NULL UNIQUE,
  origen_captura public.origen_captura NOT NULL,
  numero_camara text NOT NULL,
  numero_senado text NOT NULL,
  tipo_ley public.tipo_ley,
  tema text,
  grupo_tematico text,
  servicio public.servicio,
  actividad public.actividad,
  objeto text,
  highlights_raw text,
  highlights jsonb,
  corte_mes text,
  estado public.estado_legislativo,
  etapa_orden int,
  pendiente_ponente boolean NOT NULL DEFAULT false,
  fecha_ultima_actualizacion_cr date,
  efecto public.efecto,
  ubicacion_url text,
  urls_ubicacion text[],
  ubicacion_texto text,
  pistas jsonb,
  vigente boolean NOT NULL DEFAULT true,
  estado_revision public.estado_documento NOT NULL DEFAULT 'pendiente_revision',
  alerta_cambio_estado boolean NOT NULL DEFAULT false,
  producto_final boolean NOT NULL DEFAULT false,
  titulo_boletin text,
  persona_a_cargo uuid REFERENCES public.perfiles(id),
  aprobado_por uuid REFERENCES public.perfiles(id),
  aprobado_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- 3.5 proyecto_ley_historial
CREATE TABLE public.proyecto_ley_historial (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  proyecto_ley_id uuid NOT NULL REFERENCES public.proyectos_ley(id) ON DELETE CASCADE,
  estado public.estado_legislativo,
  estado_fuente_crudo text,
  fecha date,
  fuente_url text,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 3.6 analisis_ia (inmutable, por etapa)
CREATE TABLE public.analisis_ia (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  documento_id uuid REFERENCES public.documentos(id) ON DELETE CASCADE,
  proyecto_ley_id uuid REFERENCES public.proyectos_ley(id) ON DELETE CASCADE,
  etapa public.etapa_ia NOT NULL,
  version int NOT NULL,
  modelo text NOT NULL,
  prompt_version text NOT NULL,
  triage_decision public.triage_decision,
  triage_categoria public.categoria_exclusion,
  triage_motivo text,
  triage_confianza numeric(3,2),
  relevancia public.relevancia,
  proposito text,
  motivacion text,
  servicio public.servicio,
  actividad public.actividad,
  efecto public.efecto,
  normas_afectadas jsonb,
  acciones jsonb,
  highlights_raw text,
  highlights jsonb,
  pestana_destino public.pestana_flujo,
  acto_particular boolean,
  titulo text,
  titulo_boletin text,
  texto_redaccion text,
  que_implica text,
  candidato_producto_final boolean,
  tokens_entrada int NOT NULL,
  tokens_salida int NOT NULL,
  costo_usd numeric(10,6) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 3.7 registros
CREATE TABLE public.registros (
  documento_id uuid PRIMARY KEY REFERENCES public.documentos(id) ON DELETE CASCADE,
  servicio public.servicio,
  actividad public.actividad,
  entidad_emisora public.entidad_emisora,
  tipo_norma public.tipo_norma,
  tipo_documento public.tipo_documento,
  numero text NOT NULL,
  fecha_emision date,
  fecha_publicacion date,
  corte_mes text NOT NULL,
  titulo text,
  objeto text,
  proposito text,
  motivacion text,
  normas_afectadas jsonb,
  acto_particular boolean NOT NULL DEFAULT false,
  highlights_raw text,
  highlights jsonb,
  efecto public.efecto,
  ubicacion_url text,
  urls_ubicacion text[],
  ubicacion_texto text,
  fecha_limite_comentarios date,
  estado_consulta text,
  acciones jsonb,
  relevancia public.relevancia,
  pestana_destino public.pestana_flujo NOT NULL,
  alerta_desfase_fechas boolean NOT NULL DEFAULT false,
  producto_final boolean NOT NULL DEFAULT false,
  titulo_boletin text,
  que_implica text,
  prioridad text,
  accion_equipo public.accion_equipo,
  persona_a_cargo uuid REFERENCES public.perfiles(id),
  aprobado_por uuid REFERENCES public.perfiles(id),
  aprobado_at timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- 3.8 relaciones_normativas
CREATE TABLE public.relaciones_normativas (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  origen_documento_id uuid REFERENCES public.documentos(id) ON DELETE CASCADE,
  origen_proyecto_ley_id uuid REFERENCES public.proyectos_ley(id) ON DELETE CASCADE,
  tipo_relacion public.tipo_relacion NOT NULL,
  destino_texto text NOT NULL,
  destino_clave text,
  destino_documento_id uuid REFERENCES public.documentos(id) ON DELETE SET NULL,
  destino_proyecto_ley_id uuid REFERENCES public.proyectos_ley(id) ON DELETE SET NULL,
  detalle text,
  campo_fuente text NOT NULL,
  evidencia text NOT NULL,
  detectada_auto boolean NOT NULL DEFAULT true,
  revisada boolean NOT NULL DEFAULT false,
  revisada_por uuid REFERENCES public.perfiles(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- 3.9 registro_ediciones
CREATE TABLE public.registro_ediciones (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  documento_id uuid REFERENCES public.documentos(id) ON DELETE CASCADE,
  proyecto_ley_id uuid REFERENCES public.proyectos_ley(id) ON DELETE CASCADE,
  campo text NOT NULL,
  valor_ia jsonb,
  valor_final jsonb,
  usuario_id uuid REFERENCES public.perfiles(id),
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 3.10 runs
CREATE TABLE public.runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  fuente_id uuid REFERENCES public.fuentes(id),
  workflow_run_id text,
  disparador text NOT NULL,
  inicio timestamptz NOT NULL DEFAULT now(),
  fin timestamptz,
  estado public.estado_corrida NOT NULL,
  heartbeat_at timestamptz,
  fuentes_total int,
  fuentes_procesadas int,
  nuevos int,
  modificados int,
  descartados int,
  errores int,
  detalle jsonb
);

-- 3.11 comentarios
CREATE TABLE public.comentarios (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  documento_id uuid REFERENCES public.documentos(id) ON DELETE CASCADE,
  proyecto_ley_id uuid REFERENCES public.proyectos_ley(id) ON DELETE CASCADE,
  autor_id uuid NOT NULL REFERENCES public.perfiles(id),
  texto text NOT NULL,
  menciona uuid[],
  resuelto boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- 3.12 boletines
CREATE TABLE public.boletines (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tipo_producto public.tipo_producto NOT NULL DEFAULT 'boletin',
  numero_edicion int,
  periodo text,
  titulo text NOT NULL,
  elaborado_por uuid REFERENCES public.perfiles(id),
  dirigido_por uuid REFERENCES public.perfiles(id),
  estado public.estado_boletin NOT NULL DEFAULT 'borrador',
  archivo_storage_path text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- 3.13 boletin_items
CREATE TABLE public.boletin_items (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  boletin_id uuid NOT NULL REFERENCES public.boletines(id) ON DELETE CASCADE,
  documento_id uuid REFERENCES public.documentos(id) ON DELETE CASCADE,
  proyecto_ley_id uuid REFERENCES public.proyectos_ley(id) ON DELETE CASCADE,
  seccion public.servicio,
  entidad public.entidad_emisora,
  orden int NOT NULL,
  titulo text NOT NULL,
  texto text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- ----------------------------------------------------------------------------
-- 4. Triggers BEFORE UPDATE para updated_at (6 tablas)
-- ----------------------------------------------------------------------------

CREATE TRIGGER trg_documentos_updated_at
  BEFORE UPDATE ON public.documentos
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_proyectos_ley_updated_at
  BEFORE UPDATE ON public.proyectos_ley
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_registros_updated_at
  BEFORE UPDATE ON public.registros
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_relaciones_normativas_updated_at
  BEFORE UPDATE ON public.relaciones_normativas
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_boletines_updated_at
  BEFORE UPDATE ON public.boletines
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

CREATE TRIGGER trg_boletin_items_updated_at
  BEFORE UPDATE ON public.boletin_items
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();
