-- 003_rls.sql — Row Level Security, funciones helper y protecciones de transición
-- Feature: 001-control-normativo (T014)

-- =============================================================================
-- 1. Habilitar RLS en todas las 13 tablas del esquema public
-- =============================================================================

ALTER TABLE public.fuentes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.perfiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.documentos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.proyectos_ley ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.proyecto_ley_historial ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.analisis_ia ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.registros ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.relaciones_normativas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.registro_ediciones ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.comentarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.boletines ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.boletin_items ENABLE ROW LEVEL SECURITY;

-- =============================================================================
-- 2. Funciones helper de autorización (SECURITY DEFINER, search_path vacío)
-- =============================================================================

CREATE OR REPLACE FUNCTION public.es_usuario_activo()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.perfiles
    WHERE id = (SELECT auth.uid())
      AND activo = true
  );
$$;

CREATE OR REPLACE FUNCTION public.rol_actual()
RETURNS public.rol_usuario
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
  SELECT rol
  FROM public.perfiles
  WHERE id = (SELECT auth.uid())
    AND activo = true;
$$;

REVOKE EXECUTE ON FUNCTION public.es_usuario_activo() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.es_usuario_activo() TO authenticated, service_role;

REVOKE EXECUTE ON FUNCTION public.rol_actual() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.rol_actual() TO authenticated, service_role;

-- =============================================================================
-- 3. Triggers de integridad para actualizaciones desde sesión authenticated
-- =============================================================================

-- Garantiza que authenticated solo pueda cambiar estado (y updated_at) en documentos
-- y valida las transiciones permitidas según data-model.md §5.
CREATE OR REPLACE FUNCTION public.validar_transicion_documento_authenticated()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
  v_rol public.rol_usuario;
BEGIN
  IF current_user <> 'authenticated' THEN
    RETURN NEW;
  END IF;

  IF (to_jsonb(NEW) - ARRAY['estado', 'updated_at']) IS DISTINCT FROM (to_jsonb(OLD) - ARRAY['estado', 'updated_at']) THEN
    RAISE EXCEPTION 'Los usuarios autenticados solo pueden modificar el estado del documento';
  END IF;

  IF NEW.estado IS NOT DISTINCT FROM OLD.estado THEN
    RETURN NEW;
  END IF;

  v_rol := public.rol_actual();

  IF OLD.estado = 'descartado' AND NEW.estado = 'pendiente_revision' THEN
    RETURN NEW;
  ELSIF OLD.estado = 'pendiente_revision' AND NEW.estado IN ('aprobado', 'rechazado') THEN
    RETURN NEW;
  ELSIF OLD.estado = 'rechazado' AND NEW.estado = 'pendiente_revision' THEN
    RETURN NEW;
  ELSIF OLD.estado = 'aprobado' AND NEW.estado = 'pendiente_revision' THEN
    RETURN NEW;
  ELSIF OLD.estado = 'error' AND NEW.estado = 'nuevo' AND v_rol = 'admin' THEN
    RETURN NEW;
  END IF;

  RAISE EXCEPTION 'Transición de estado no permitida de % a %', OLD.estado, NEW.estado;
END;
$$;

CREATE TRIGGER trg_documentos_validar_transicion_authenticated
  BEFORE UPDATE ON public.documentos
  FOR EACH ROW
  EXECUTE FUNCTION public.validar_transicion_documento_authenticated();

-- Garantiza que autor_id no cambie al actualizar un comentario desde authenticated.
CREATE OR REPLACE FUNCTION public.proteger_autor_comentario()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
  IF current_user = 'authenticated' AND NEW.autor_id IS DISTINCT FROM OLD.autor_id THEN
    RAISE EXCEPTION 'No se permite modificar autor_id de un comentario';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_comentarios_proteger_autor
  BEFORE UPDATE ON public.comentarios
  FOR EACH ROW
  EXECUTE FUNCTION public.proteger_autor_comentario();

-- =============================================================================
-- 4. Políticas RLS por tabla (TO authenticated)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- fuentes: lectura usuarios activos; escritura solo admin
-- -----------------------------------------------------------------------------
CREATE POLICY fuentes_select_activos
  ON public.fuentes
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY fuentes_insert_admin
  ON public.fuentes
  FOR INSERT
  TO authenticated
  WITH CHECK ((SELECT public.rol_actual()) = 'admin');

CREATE POLICY fuentes_update_admin
  ON public.fuentes
  FOR UPDATE
  TO authenticated
  USING ((SELECT public.rol_actual()) = 'admin')
  WITH CHECK ((SELECT public.rol_actual()) = 'admin');

CREATE POLICY fuentes_delete_admin
  ON public.fuentes
  FOR DELETE
  TO authenticated
  USING ((SELECT public.rol_actual()) = 'admin');

-- -----------------------------------------------------------------------------
-- perfiles: lectura usuarios activos; INSERT/DELETE admin; UPDATE admin o propio
-- -----------------------------------------------------------------------------
CREATE POLICY perfiles_select_activos
  ON public.perfiles
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY perfiles_insert_admin
  ON public.perfiles
  FOR INSERT
  TO authenticated
  WITH CHECK ((SELECT public.rol_actual()) = 'admin');

CREATE POLICY perfiles_update_admin
  ON public.perfiles
  FOR UPDATE
  TO authenticated
  USING ((SELECT public.rol_actual()) = 'admin')
  WITH CHECK ((SELECT public.rol_actual()) = 'admin');

CREATE POLICY perfiles_update_propio
  ON public.perfiles
  FOR UPDATE
  TO authenticated
  USING (
    (SELECT public.es_usuario_activo())
    AND id = (SELECT auth.uid())
  )
  WITH CHECK (
    id = (SELECT auth.uid())
    AND rol = (SELECT public.rol_actual())
    AND activo = true
  );

CREATE POLICY perfiles_delete_admin
  ON public.perfiles
  FOR DELETE
  TO authenticated
  USING ((SELECT public.rol_actual()) = 'admin');

-- -----------------------------------------------------------------------------
-- documentos: lectura usuarios activos; sin INSERT/DELETE; UPDATE en transiciones
-- -----------------------------------------------------------------------------
CREATE POLICY documentos_select_activos
  ON public.documentos
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY documentos_update_transiciones
  ON public.documentos
  FOR UPDATE
  TO authenticated
  USING (
    (SELECT public.es_usuario_activo())
    AND (
      estado IN ('descartado', 'pendiente_revision', 'rechazado', 'aprobado')
      OR (estado = 'error' AND (SELECT public.rol_actual()) = 'admin')
    )
  )
  WITH CHECK (
    (SELECT public.es_usuario_activo())
    AND (
      estado IN ('pendiente_revision', 'aprobado', 'rechazado')
      OR (estado = 'nuevo' AND (SELECT public.rol_actual()) = 'admin')
    )
  );

-- -----------------------------------------------------------------------------
-- analisis_ia: lectura usuarios activos; sin escritura (inmutable, service_role)
-- -----------------------------------------------------------------------------
CREATE POLICY analisis_ia_select_activos
  ON public.analisis_ia
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

-- -----------------------------------------------------------------------------
-- runs: lectura usuarios activos; sin escritura (solo service_role)
-- -----------------------------------------------------------------------------
CREATE POLICY runs_select_activos
  ON public.runs
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

-- -----------------------------------------------------------------------------
-- proyecto_ley_historial: lectura usuarios activos; sin escritura (service_role)
-- -----------------------------------------------------------------------------
CREATE POLICY proyecto_ley_historial_select_activos
  ON public.proyecto_ley_historial
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

-- -----------------------------------------------------------------------------
-- registros: lectura activos; INSERT/UPDATE/DELETE analista, director, admin
-- -----------------------------------------------------------------------------
CREATE POLICY registros_select_activos
  ON public.registros
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY registros_insert_equipo
  ON public.registros
  FOR INSERT
  TO authenticated
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY registros_update_equipo
  ON public.registros
  FOR UPDATE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'))
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY registros_delete_equipo
  ON public.registros
  FOR DELETE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

-- -----------------------------------------------------------------------------
-- proyectos_ley: lectura activos; INSERT/UPDATE/DELETE analista, director, admin
-- -----------------------------------------------------------------------------
CREATE POLICY proyectos_ley_select_activos
  ON public.proyectos_ley
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY proyectos_ley_insert_equipo
  ON public.proyectos_ley
  FOR INSERT
  TO authenticated
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY proyectos_ley_update_equipo
  ON public.proyectos_ley
  FOR UPDATE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'))
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY proyectos_ley_delete_equipo
  ON public.proyectos_ley
  FOR DELETE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

-- -----------------------------------------------------------------------------
-- relaciones_normativas: lectura activos; INSERT/UPDATE/DELETE equipo
-- -----------------------------------------------------------------------------
CREATE POLICY relaciones_normativas_select_activos
  ON public.relaciones_normativas
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY relaciones_normativas_insert_equipo
  ON public.relaciones_normativas
  FOR INSERT
  TO authenticated
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY relaciones_normativas_update_equipo
  ON public.relaciones_normativas
  FOR UPDATE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'))
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY relaciones_normativas_delete_equipo
  ON public.relaciones_normativas
  FOR DELETE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

-- -----------------------------------------------------------------------------
-- boletines: lectura activos; INSERT/UPDATE/DELETE equipo
-- -----------------------------------------------------------------------------
CREATE POLICY boletines_select_activos
  ON public.boletines
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY boletines_insert_equipo
  ON public.boletines
  FOR INSERT
  TO authenticated
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY boletines_update_equipo
  ON public.boletines
  FOR UPDATE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'))
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY boletines_delete_equipo
  ON public.boletines
  FOR DELETE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

-- -----------------------------------------------------------------------------
-- boletin_items: lectura activos; INSERT/UPDATE/DELETE equipo
-- -----------------------------------------------------------------------------
CREATE POLICY boletin_items_select_activos
  ON public.boletin_items
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY boletin_items_insert_equipo
  ON public.boletin_items
  FOR INSERT
  TO authenticated
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY boletin_items_update_equipo
  ON public.boletin_items
  FOR UPDATE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'))
  WITH CHECK ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

CREATE POLICY boletin_items_delete_equipo
  ON public.boletin_items
  FOR DELETE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('analista', 'director', 'admin'));

-- -----------------------------------------------------------------------------
-- registro_ediciones: lectura activos; solo INSERT equipo con usuario_id propio
-- -----------------------------------------------------------------------------
CREATE POLICY registro_ediciones_select_activos
  ON public.registro_ediciones
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY registro_ediciones_insert_equipo
  ON public.registro_ediciones
  FOR INSERT
  TO authenticated
  WITH CHECK (
    (SELECT public.rol_actual()) IN ('analista', 'director', 'admin')
    AND usuario_id = (SELECT auth.uid())
  );

-- -----------------------------------------------------------------------------
-- comentarios: lectura activos; INSERT activos (autor_id propio);
--              UPDATE/DELETE autor, director o admin
-- -----------------------------------------------------------------------------
CREATE POLICY comentarios_select_activos
  ON public.comentarios
  FOR SELECT
  TO authenticated
  USING ((SELECT public.es_usuario_activo()));

CREATE POLICY comentarios_insert_activos
  ON public.comentarios
  FOR INSERT
  TO authenticated
  WITH CHECK (
    (SELECT public.es_usuario_activo())
    AND autor_id = (SELECT auth.uid())
  );

CREATE POLICY comentarios_update_autor
  ON public.comentarios
  FOR UPDATE
  TO authenticated
  USING (
    (SELECT public.es_usuario_activo())
    AND autor_id = (SELECT auth.uid())
  )
  WITH CHECK (
    (SELECT public.es_usuario_activo())
    AND autor_id = (SELECT auth.uid())
  );

CREATE POLICY comentarios_update_director_admin
  ON public.comentarios
  FOR UPDATE
  TO authenticated
  USING ((SELECT public.rol_actual()) IN ('director', 'admin'))
  WITH CHECK ((SELECT public.rol_actual()) IN ('director', 'admin'));

CREATE POLICY comentarios_delete_autor_o_direccion
  ON public.comentarios
  FOR DELETE
  TO authenticated
  USING (
    (SELECT public.es_usuario_activo())
    AND (
      autor_id = (SELECT auth.uid())
      OR (SELECT public.rol_actual()) IN ('director', 'admin')
    )
  );
