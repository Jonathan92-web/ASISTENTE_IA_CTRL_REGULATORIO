-- ============================================================================
-- T015: Pruebas transaccionales de RLS, transiciones y restricciones CHECK
-- Referencia: specs/001-control-normativo/data-model.md (§5, §7) y 003_rls.sql
-- Ejecución: psql ... -v ON_ERROR_STOP=1 -f supabase/tests/test_rls.sql
-- ============================================================================

BEGIN;

-- ============================================================================
-- 1. Datos semilla sintéticos (4 usuarios + registros base)
-- ============================================================================
DO $$
DECLARE
  v_inactivo uuid := '11111111-1111-4111-8111-111111111111';
  v_analista uuid := '22222222-2222-4222-8222-222222222222';
  v_director uuid := '33333333-3333-4333-8333-333333333333';
  v_admin    uuid := '44444444-4444-4444-8444-444444444444';

  v_fuente   uuid := 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
  v_doc_pend uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';
  v_doc_err  uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2';
  v_pl       uuid := 'cccccccc-cccc-4ccc-8ccc-ccccccccccc1';
  v_boletin  uuid := 'dddddddd-dddd-4ddd-8ddd-ddddddddddd1';
  v_com_ana  uuid := 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee1';
  v_com_dir  uuid := 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee2';
BEGIN
  INSERT INTO auth.users (id, aud, role, email)
  VALUES
    (v_inactivo, 'authenticated', 'authenticated', 'inactivo@test.local'),
    (v_analista, 'authenticated', 'authenticated', 'analista@test.local'),
    (v_director, 'authenticated', 'authenticated', 'director@test.local'),
    (v_admin,    'authenticated', 'authenticated', 'admin@test.local')
  ON CONFLICT (id) DO NOTHING;

  INSERT INTO public.perfiles (id, nombre, iniciales, rol, activo)
  VALUES
    (v_inactivo, 'Usuario Inactivo', 'IN', 'analista', false),
    (v_analista, 'Ana Analista',     'AA', 'analista', true),
    (v_director, 'Diego Director',   'DD', 'director', true),
    (v_admin,    'Ada Admin',        'AD', 'admin',    true)
  ON CONFLICT (id) DO NOTHING;

  INSERT INTO public.fuentes (
    id, entidad, nombre, url, tecnologia, requiere_actions, activa
  ) VALUES (
    v_fuente, 'CREG', 'CREG Test', 'https://example.com/creg', 'api', false, true
  );

  INSERT INTO public.documentos (
    id, fuente_id, origen_captura, entidad_emisora, tipo_norma, tipo_documento,
    numero, numero_norm, epigrafe, objeto, clave_dedupe, estado
  ) VALUES
    (
      v_doc_pend, v_fuente, 'automatico_programado', 'creg', 'resolucion', 'definitivo',
      '101 001', '101001', 'Por la cual se prueba RLS', 'Probar RLS',
      'creg|resolucion|2026|101001', 'pendiente_revision'
    ),
    (
      v_doc_err, v_fuente, 'automatico_programado', 'creg', 'resolucion', 'definitivo',
      '101 002', '101002', 'Por la cual se prueba error', 'Probar error',
      'creg|resolucion|2026|101002', 'error'
    );

  INSERT INTO public.registros (
    documento_id, servicio, actividad, entidad_emisora, tipo_norma, tipo_documento,
    numero, corte_mes, titulo, objeto, efecto, relevancia, pestana_destino, persona_a_cargo
  ) VALUES (
    v_doc_pend, 'energia_general', 'generacion', 'creg', 'resolucion', 'definitivo',
    '101 001', '2026-12', 'Resolucion CREG 101 001 de prueba', 'Probar RLS',
    'modifica', 'equipo', 'energia', v_analista
  );

  INSERT INTO public.proyectos_ley (
    id, clave_dedupe, origen_captura, numero_camara, numero_senado,
    tipo_ley, servicio, actividad, objeto, corte_mes, estado, efecto, estado_revision
  ) VALUES (
    v_pl, '1002026|NA', 'automatico_programado', '100/2026', 'N/A',
    'ley_ordinaria', 'todos', 'varios', 'Proyecto de ley de prueba',
    '2026-12', 'pend_1er_debate_camara', 'modifica', 'pendiente_revision'
  );

  INSERT INTO public.proyecto_ley_historial (
    proyecto_ley_id, estado, estado_fuente_crudo, fecha, fuente_url
  ) VALUES (
    v_pl, 'pend_1er_debate_camara', 'En primer debate', '2026-12-01', 'https://example.com/pl'
  );

  INSERT INTO public.analisis_ia (
    documento_id, etapa, version, modelo, prompt_version,
    triage_decision, tokens_entrada, tokens_salida, costo_usd
  ) VALUES (
    v_doc_pend, 'triage', 1, 'modelo-eval', 'triage.v1',
    'relevante', 100, 20, 0.000100
  );

  INSERT INTO public.relaciones_normativas (
    origen_documento_id, tipo_relacion, destino_texto, destino_clave,
    campo_fuente, evidencia
  ) VALUES (
    v_doc_pend, 'modifica', 'Decreto 1076 de 2015', 'decreto-1076-2015',
    'Objeto', 'Modifica el articulo 1 del Decreto 1076 de 2015.'
  );

  INSERT INTO public.runs (
    fuente_id, disparador, estado
  ) VALUES (
    v_fuente, 'cron_programado', 'ok'
  );

  INSERT INTO public.comentarios (id, documento_id, autor_id, texto, resuelto)
  VALUES
    (v_com_ana, v_doc_pend, v_analista, 'Comentario del analista', false),
    (v_com_dir, v_doc_pend, v_director, 'Comentario del director', false);

  INSERT INTO public.boletines (id, tipo_producto, numero_edicion, periodo, titulo, elaborado_por, dirigido_por)
  VALUES (v_boletin, 'boletin', 999, '2026-12', 'Boletin de prueba', v_analista, v_director);

  INSERT INTO public.boletin_items (boletin_id, documento_id, seccion, entidad, orden, titulo, texto)
  VALUES (v_boletin, v_doc_pend, 'energia_general', 'creg', 1, 'Item prueba', 'Texto narrativo de prueba');
END $$;

-- ============================================================================
-- 2. Rol ANON (sin sesión): 0 acceso de lectura y rechazo en escrituras
-- ============================================================================
SET LOCAL ROLE anon;
SELECT set_config('request.jwt.claims', '{}', true);

DO $$
DECLARE
  v_cnt int;
  v_doc_pend uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';
BEGIN
  -- Lectura bloqueada o 0 filas
  BEGIN
    SELECT count(*) INTO v_cnt FROM public.fuentes;
    IF v_cnt <> 0 THEN
      RAISE EXCEPTION 'anon pudo leer fuentes (% filas)', v_cnt;
    END IF;
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    SELECT count(*) INTO v_cnt FROM public.documentos;
    IF v_cnt <> 0 THEN
      RAISE EXCEPTION 'anon pudo leer documentos (% filas)', v_cnt;
    END IF;
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    SELECT count(*) INTO v_cnt FROM public.v_pestana_energia;
    IF v_cnt <> 0 THEN
      RAISE EXCEPTION 'anon pudo leer v_pestana_energia (% filas)', v_cnt;
    END IF;
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  -- Escrituras rechazadas
  BEGIN
    INSERT INTO public.fuentes (entidad, nombre, url, tecnologia)
    VALUES ('X', 'X', 'https://x.test', 'html');
    RAISE EXCEPTION 'anon pudo insertar en fuentes';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    INSERT INTO public.registros (documento_id, numero, corte_mes, pestana_destino)
    VALUES (v_doc_pend, '999', '2026-12', 'todos');
    RAISE EXCEPTION 'anon pudo insertar en registros';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
END $$;

RESET ROLE;

-- ============================================================================
-- 3. Usuario INACTIVO: 0 filas visibles y bloqueo en escrituras
-- ============================================================================
SET LOCAL ROLE authenticated;
SELECT set_config(
  'request.jwt.claims',
  json_build_object('sub', '11111111-1111-4111-8111-111111111111', 'role', 'authenticated')::text,
  true
);

DO $$
DECLARE
  v_cnt int;
  v_doc_pend uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';
  v_inactivo uuid := '11111111-1111-4111-8111-111111111111';
BEGIN
  SELECT count(*) INTO v_cnt FROM public.fuentes;
  IF v_cnt <> 0 THEN RAISE EXCEPTION 'inactivo vio fuentes (%)', v_cnt; END IF;

  SELECT count(*) INTO v_cnt FROM public.documentos;
  IF v_cnt <> 0 THEN RAISE EXCEPTION 'inactivo vio documentos (%)', v_cnt; END IF;

  SELECT count(*) INTO v_cnt FROM public.registros;
  IF v_cnt <> 0 THEN RAISE EXCEPTION 'inactivo vio registros (%)', v_cnt; END IF;

  SELECT count(*) INTO v_cnt FROM public.proyectos_ley;
  IF v_cnt <> 0 THEN RAISE EXCEPTION 'inactivo vio proyectos_ley (%)', v_cnt; END IF;

  SELECT count(*) INTO v_cnt FROM public.v_pestana_energia;
  IF v_cnt <> 0 THEN RAISE EXCEPTION 'inactivo vio v_pestana_energia (%)', v_cnt; END IF;

  BEGIN
    INSERT INTO public.comentarios (documento_id, autor_id, texto)
    VALUES (v_doc_pend, v_inactivo, 'Intento inactivo');
    RAISE EXCEPTION 'inactivo pudo insertar comentario';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    INSERT INTO public.boletines (titulo) VALUES ('Boletin inactivo');
    RAISE EXCEPTION 'inactivo pudo insertar boletin';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  UPDATE public.documentos SET estado = 'aprobado' WHERE id = v_doc_pend;
  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt <> 0 THEN RAISE EXCEPTION 'inactivo pudo actualizar documentos'; END IF;
END $$;

RESET ROLE;

-- ============================================================================
-- 4. Usuario ANALISTA: lectura, CRUD operativo, transiciones y rechazos
-- ============================================================================
SET LOCAL ROLE authenticated;
SELECT set_config(
  'request.jwt.claims',
  json_build_object('sub', '22222222-2222-4222-8222-222222222222', 'role', 'authenticated')::text,
  true
);

DO $$
DECLARE
  v_cnt      int;
  v_analista uuid := '22222222-2222-4222-8222-222222222222';
  v_fuente   uuid := 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
  v_doc_pend uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';
  v_doc_err  uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2';
  v_pl       uuid := 'cccccccc-cccc-4ccc-8ccc-ccccccccccc1';
  v_com_dir  uuid := 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee2';
  v_new_pl   uuid := gen_random_uuid();
  v_new_rel  uuid := gen_random_uuid();
  v_new_bol  uuid := gen_random_uuid();
  v_new_item uuid := gen_random_uuid();
  v_bloqueado boolean := false;
BEGIN
  -- Lectura en tablas y vistas
  SELECT count(*) INTO v_cnt FROM public.fuentes WHERE id = v_fuente;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'analista no pudo leer fuentes'; END IF;

  SELECT count(*) INTO v_cnt FROM public.analisis_ia WHERE documento_id = v_doc_pend;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'analista no pudo leer analisis_ia'; END IF;

  SELECT count(*) INTO v_cnt FROM public.runs WHERE fuente_id = v_fuente;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'analista no pudo leer runs'; END IF;

  SELECT count(*) INTO v_cnt FROM public.v_pestana_energia WHERE documento_id = v_doc_pend;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'analista no pudo leer v_pestana_energia'; END IF;

  SELECT count(*) INTO v_cnt FROM public.v_trazabilidad_pendientes;
  IF v_cnt < 0 THEN RAISE EXCEPTION 'analista fallo en v_trazabilidad_pendientes'; END IF;

  -- CRUD en registros (UPDATE sobre registro existente)
  UPDATE public.registros SET titulo = 'Titulo editado por analista' WHERE documento_id = v_doc_pend;
  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'analista no pudo actualizar registros'; END IF;

  -- CRUD en proyectos_ley
  INSERT INTO public.proyectos_ley (
    id, clave_dedupe, origen_captura, numero_camara, numero_senado, objeto, corte_mes
  ) VALUES (
    v_new_pl, '2002026|NA', 'manual_boton', '200/2026', 'N/A', 'PL analista', '2026-12'
  );
  UPDATE public.proyectos_ley SET tema = 'Gas' WHERE id = v_new_pl;
  DELETE FROM public.proyectos_ley WHERE id = v_new_pl;

  -- CRUD en relaciones_normativas
  INSERT INTO public.relaciones_normativas (
    id, origen_documento_id, tipo_relacion, destino_texto, campo_fuente, evidencia
  ) VALUES (
    v_new_rel, v_doc_pend, 'referencia', 'Ley 142 de 1994', 'Highlights', 'Cita textual Ley 142 de 1994.'
  );
  UPDATE public.relaciones_normativas SET revisada = true, revisada_por = v_analista WHERE id = v_new_rel;
  DELETE FROM public.relaciones_normativas WHERE id = v_new_rel;

  -- CRUD en boletines y boletin_items
  INSERT INTO public.boletines (id, tipo_producto, periodo, titulo, elaborado_por)
  VALUES (v_new_bol, 'nota_prensa', '2026-12', 'Nota analista', v_analista);
  INSERT INTO public.boletin_items (id, boletin_id, documento_id, seccion, entidad, orden, titulo, texto)
  VALUES (v_new_item, v_new_bol, v_doc_pend, 'energia_general', 'creg', 1, 'Item', 'Texto');
  UPDATE public.boletin_items SET titulo = 'Item editado' WHERE id = v_new_item;
  DELETE FROM public.boletin_items WHERE id = v_new_item;
  DELETE FROM public.boletines WHERE id = v_new_bol;

  -- INSERT en registro_ediciones y comentarios
  INSERT INTO public.registro_ediciones (documento_id, campo, valor_ia, valor_final, usuario_id)
  VALUES (v_doc_pend, 'titulo', '"Original"'::jsonb, '"Editado"'::jsonb, v_analista);

  INSERT INTO public.comentarios (documento_id, autor_id, texto)
  VALUES (v_doc_pend, v_analista, 'Nuevo comentario analista');

  -- Transicion permitida en documentos: pendiente_revision -> aprobado (y verificar vista)
  UPDATE public.documentos SET estado = 'aprobado' WHERE id = v_doc_pend;
  SELECT count(*) INTO v_cnt FROM public.v_consulta_inventario WHERE documento_id = v_doc_pend;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'documento aprobado no aparecio en v_consulta_inventario'; END IF;
  UPDATE public.documentos SET estado = 'pendiente_revision' WHERE id = v_doc_pend;

  -- Rechazo al modificar columna distinta de estado en documentos
  v_bloqueado := false;
  BEGIN
    UPDATE public.documentos SET numero = '999 999' WHERE id = v_doc_pend;
  EXCEPTION WHEN raise_exception THEN
    v_bloqueado := true;
  END;
  IF NOT v_bloqueado THEN
    RAISE EXCEPTION 'analista pudo modificar numero en documentos';
  END IF;

  -- Rechazo en error -> nuevo (reservado a admin)
  UPDATE public.documentos SET estado = 'nuevo' WHERE id = v_doc_err;
  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt <> 0 THEN RAISE EXCEPTION 'analista pudo pasar error a nuevo'; END IF;

  -- Rechazos en fuentes, analisis_ia, runs, proyecto_ley_historial
  BEGIN
    INSERT INTO public.fuentes (entidad, nombre, url, tecnologia)
    VALUES ('MME', 'MME Test', 'https://mme.test', 'html');
    RAISE EXCEPTION 'analista pudo insertar en fuentes';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    INSERT INTO public.analisis_ia (
      documento_id, etapa, version, modelo, prompt_version,
      triage_decision, tokens_entrada, tokens_salida, costo_usd
    ) VALUES (
      v_doc_pend, 'triage', 2, 'modelo-eval', 'triage.v1',
      'relevante', 10, 5, 0.000010
    );
    RAISE EXCEPTION 'analista pudo insertar en analisis_ia';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    INSERT INTO public.runs (fuente_id, disparador, estado)
    VALUES (v_fuente, 'manual_boton', 'en_curso');
    RAISE EXCEPTION 'analista pudo insertar en runs';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    INSERT INTO public.proyecto_ley_historial (proyecto_ley_id, estado)
    VALUES (v_pl, 'pend_sancion');
    RAISE EXCEPTION 'analista pudo insertar en proyecto_ley_historial';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  -- Rechazo de auto-escalado en perfiles
  BEGIN
    UPDATE public.perfiles SET rol = 'admin' WHERE id = v_analista;
    RAISE EXCEPTION 'analista pudo auto-escalar rol a admin';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    UPDATE public.perfiles SET activo = false WHERE id = v_analista;
    RAISE EXCEPTION 'analista pudo cambiar su campo activo';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  -- Rechazo al resolver comentario ajeno
  UPDATE public.comentarios SET resuelto = true WHERE id = v_com_dir;
  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt <> 0 THEN RAISE EXCEPTION 'analista pudo resolver comentario ajeno'; END IF;
END $$;

RESET ROLE;

-- ============================================================================
-- 5. Usuario DIRECTOR: puede resolver comentarios ajenos; no escribe en fuentes/analisis_ia/runs
-- ============================================================================
SET LOCAL ROLE authenticated;
SELECT set_config(
  'request.jwt.claims',
  json_build_object('sub', '33333333-3333-4333-8333-333333333333', 'role', 'authenticated')::text,
  true
);

DO $$
DECLARE
  v_cnt      int;
  v_fuente   uuid := 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
  v_doc_pend uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';
  v_com_ana  uuid := 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee1';
BEGIN
  UPDATE public.comentarios SET resuelto = true WHERE id = v_com_ana;
  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'director no pudo resolver comentario ajeno'; END IF;

  BEGIN
    INSERT INTO public.fuentes (entidad, nombre, url, tecnologia)
    VALUES ('MME', 'MME Dir', 'https://mme.test', 'html');
    RAISE EXCEPTION 'director pudo insertar en fuentes';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    INSERT INTO public.analisis_ia (
      documento_id, etapa, version, modelo, prompt_version,
      triage_decision, tokens_entrada, tokens_salida, costo_usd
    ) VALUES (
      v_doc_pend, 'triage', 3, 'modelo-eval', 'triage.v1',
      'relevante', 10, 5, 0.000010
    );
    RAISE EXCEPTION 'director pudo insertar en analisis_ia';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    INSERT INTO public.runs (fuente_id, disparador, estado)
    VALUES (v_fuente, 'manual_boton', 'en_curso');
    RAISE EXCEPTION 'director pudo insertar en runs';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
END $$;

RESET ROLE;

-- ============================================================================
-- 6. Usuario ADMIN: CRUD fuentes, edicion otros perfiles, error->nuevo, rechazo analisis_ia/runs
-- ============================================================================
SET LOCAL ROLE authenticated;
SELECT set_config(
  'request.jwt.claims',
  json_build_object('sub', '44444444-4444-4444-8444-444444444444', 'role', 'authenticated')::text,
  true
);

DO $$
DECLARE
  v_cnt        int;
  v_analista   uuid := '22222222-2222-4222-8222-222222222222';
  v_fuente     uuid := 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
  v_doc_pend   uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';
  v_doc_err    uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2';
  v_new_fuente uuid := gen_random_uuid();
BEGIN
  -- CRUD fuentes
  INSERT INTO public.fuentes (id, entidad, nombre, url, tecnologia, activa)
  VALUES (v_new_fuente, 'UPME', 'UPME Admin Test', 'https://upme.test', 'html', false);
  UPDATE public.fuentes SET activa = true WHERE id = v_new_fuente;
  DELETE FROM public.fuentes WHERE id = v_new_fuente;

  -- Edicion de otros perfiles
  UPDATE public.perfiles SET nombre = 'Ana Analista Actualizada' WHERE id = v_analista;
  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'admin no pudo editar otro perfil'; END IF;

  -- Transicion error -> nuevo en documentos
  UPDATE public.documentos SET estado = 'nuevo' WHERE id = v_doc_err;
  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt <> 1 THEN RAISE EXCEPTION 'admin no pudo transicionar error -> nuevo'; END IF;

  -- Rechazo escritura directa en analisis_ia y runs
  BEGIN
    INSERT INTO public.analisis_ia (
      documento_id, etapa, version, modelo, prompt_version,
      triage_decision, tokens_entrada, tokens_salida, costo_usd
    ) VALUES (
      v_doc_pend, 'triage', 4, 'modelo-eval', 'triage.v1',
      'relevante', 10, 5, 0.000010
    );
    RAISE EXCEPTION 'admin pudo insertar en analisis_ia';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;

  BEGIN
    INSERT INTO public.runs (fuente_id, disparador, estado)
    VALUES (v_fuente, 'manual_boton', 'en_curso');
    RAISE EXCEPTION 'admin pudo insertar en runs';
  EXCEPTION WHEN insufficient_privilege THEN NULL;
  END;
END $$;

RESET ROLE;

-- ============================================================================
-- 7. Verificación de restricciones CHECK e índice único parcial de bloqueo
-- ============================================================================
DO $$
DECLARE
  v_fuente   uuid := 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1';
  v_doc_pend uuid := 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1';
  v_pl       uuid := 'cccccccc-cccc-4ccc-8ccc-ccccccccccc1';
BEGIN
  -- analisis_ia: exclusividad mutua (ambos NOT NULL)
  BEGIN
    INSERT INTO public.analisis_ia (
      documento_id, proyecto_ley_id, etapa, version, modelo, prompt_version,
      triage_decision, tokens_entrada, tokens_salida, costo_usd
    ) VALUES (
      v_doc_pend, v_pl, 'triage', 99, 'modelo-eval', 'triage.v1',
      'relevante', 10, 5, 0.000010
    );
    RAISE EXCEPTION 'analisis_ia permitio documento_id y proyecto_ley_id simultaneos';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- analisis_ia: exclusividad mutua (ambos NULL)
  BEGIN
    INSERT INTO public.analisis_ia (
      documento_id, proyecto_ley_id, etapa, version, modelo, prompt_version,
      triage_decision, tokens_entrada, tokens_salida, costo_usd
    ) VALUES (
      NULL, NULL, 'triage', 99, 'modelo-eval', 'triage.v1',
      'relevante', 10, 5, 0.000010
    );
    RAISE EXCEPTION 'analisis_ia permitio documento_id y proyecto_ley_id nulos';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- relaciones_normativas: evidencia vacia / espacios rechazada
  BEGIN
    INSERT INTO public.relaciones_normativas (
      origen_documento_id, tipo_relacion, destino_texto, campo_fuente, evidencia
    ) VALUES (
      v_doc_pend, 'modifica', 'Decreto 1076 de 2015', 'Objeto', '   '
    );
    RAISE EXCEPTION 'relaciones_normativas permitio evidencia vacia';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- runs: bloqueo unico parcial para scraping, permitiendo documento_subido concurrente
  INSERT INTO public.runs (fuente_id, disparador, estado)
  VALUES (v_fuente, 'cron_programado', 'en_curso');

  BEGIN
    INSERT INTO public.runs (fuente_id, disparador, estado)
    VALUES (v_fuente, 'manual_boton', 'en_curso');
    RAISE EXCEPTION 'runs permitio dos corridas de scraping en_curso simultaneas';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  -- documento_subido concurrente si debe permitirse
  INSERT INTO public.runs (fuente_id, disparador, estado)
  VALUES (NULL, 'documento_subido', 'en_curso');
END $$;

ROLLBACK;
