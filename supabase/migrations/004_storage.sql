-- 004_storage.sql — Buckets privados y políticas RLS en storage.objects
-- Feature: 001-control-normativo (T075)

-- =============================================================================
-- 1. Buckets privados (50 MiB = 52428800 bytes)
-- =============================================================================

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
  (
    'documentos-subidos',
    'documentos-subidos',
    false,
    52428800,
    ARRAY[
      'application/pdf',
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      'application/msword'
    ]
  ),
  (
    'productos-generados',
    'productos-generados',
    false,
    52428800,
    ARRAY[
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      'application/pdf'
    ]
  )
ON CONFLICT (id) DO UPDATE SET
  name = EXCLUDED.name,
  public = EXCLUDED.public,
  file_size_limit = EXCLUDED.file_size_limit,
  allowed_mime_types = EXCLUDED.allowed_mime_types;

-- =============================================================================
-- 2. Políticas RLS sobre storage.objects (TO authenticated)
-- =============================================================================

CREATE POLICY storage_select_activos
  ON storage.objects
  FOR SELECT
  TO authenticated
  USING (
    bucket_id IN ('documentos-subidos', 'productos-generados')
    AND (SELECT public.es_usuario_activo())
  );

CREATE POLICY storage_insert_equipo
  ON storage.objects
  FOR INSERT
  TO authenticated
  WITH CHECK (
    bucket_id IN ('documentos-subidos', 'productos-generados')
    AND (SELECT public.rol_actual()) IN ('analista', 'director', 'admin')
  );

CREATE POLICY storage_update_equipo
  ON storage.objects
  FOR UPDATE
  TO authenticated
  USING (
    bucket_id IN ('documentos-subidos', 'productos-generados')
    AND (SELECT public.rol_actual()) IN ('analista', 'director', 'admin')
  )
  WITH CHECK (
    bucket_id IN ('documentos-subidos', 'productos-generados')
    AND (SELECT public.rol_actual()) IN ('analista', 'director', 'admin')
  );

CREATE POLICY storage_delete_documentos_subidos
  ON storage.objects
  FOR DELETE
  TO authenticated
  USING (
    bucket_id = 'documentos-subidos'
    AND (SELECT public.rol_actual()) IN ('director', 'admin')
  );

CREATE POLICY storage_delete_productos_generados
  ON storage.objects
  FOR DELETE
  TO authenticated
  USING (
    bucket_id = 'productos-generados'
    AND (SELECT public.rol_actual()) IN ('analista', 'director', 'admin')
  );
