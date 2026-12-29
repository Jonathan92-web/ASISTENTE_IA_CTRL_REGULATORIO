"""Orquestador determinista de ingesta desde fuentes hacia Postgres (sin IA)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

from normativo.config import cargar_configuracion
from normativo.db import (
    crear_cliente_supabase_pipeline,
    upsert_documento,
    upsert_proyecto_ley,
)
from normativo.pipeline.bloqueo import (
    actualizar_latido,
    adquirir_bloqueo_corrida,
    finalizar_corrida,
)
from normativo.pipeline.entrada import preparar_insumo
from normativo.sources.base import Scraper
from normativo.sources.creg import ScraperCregHtml
from normativo.sources.creg_croma import ScraperCregCroma
from normativo.sources.croma_client import CromaClient
from normativo.sources.gaceta_croma import ScraperGacetaCroma

ProgressCallback = Callable[[dict[str, Any]], None]


def _emitir_progreso(
    on_progress: ProgressCallback | None,
    evento: dict[str, Any],
) -> None:
    if on_progress is None:
        return
    try:
        on_progress(evento)
    except Exception:  # noqa: BLE001
        return


def _etiqueta_doc(doc: dict[str, Any]) -> str:
    entidad = str(doc.get("entidad_emisora") or "").strip().upper()
    tipo = str(doc.get("tipo_norma") or "").strip().capitalize()
    numero = str(doc.get("numero") or "").strip()
    if numero and numero.upper() != "N/A":
        partes = [p for p in (entidad, tipo, numero) if p]
        return " ".join(partes)
    epigrafe = str(doc.get("epigrafe") or "").strip()
    if epigrafe:
        return f"{entidad} {epigrafe[:48]}".strip()
    return str(doc.get("id") or "documento")[:16]


def _marcar_fuentes_ultimo_ok(
    sb: Any | None,
    scraper: Scraper,
    ahora_iso: str,
) -> None:
    """Actualiza `fuentes.ultimo_ok_at` para las rutas activas del scraper."""
    if sb is None:
        return
    try:
        resp = sb.table("fuentes").select("id, grupo, entidad, activa").execute()
    except Exception:  # noqa: BLE001
        return

    nombre_norm = scraper.nombre.strip().lower()
    grupo_norm = scraper.grupo.strip().lower()
    ids_actualizar: list[str] = []
    for fila in resp.data or []:
        if not isinstance(fila, dict) or fila.get("activa") is not True:
            continue
        fid = str(fila.get("id") or "").strip()
        if not fid:
            continue
        fgrupo = str(fila.get("grupo") or "").strip().lower()
        fentidad = str(fila.get("entidad") or "").strip().lower()

        coincide = False
        if nombre_norm in {"creg_croma", "creg_html"} or grupo_norm == "creg":
            coincide = fgrupo in {"creg", "creg_croma"} or fentidad == "creg"
        elif nombre_norm == "gaceta_croma" or grupo_norm in {
            "congreso",
            "congreso_gaceta",
            "gaceta",
        }:
            coincide = fgrupo in {"congreso_gaceta", "congreso"}
        else:
            coincide = fgrupo in {grupo_norm, nombre_norm}

        if coincide:
            ids_actualizar.append(fid)

    for fid in ids_actualizar:
        try:
            sb.table("fuentes").update({"ultimo_ok_at": ahora_iso}).eq("id", fid).execute()
        except Exception:  # noqa: BLE001
            continue


def _parsear_fecha_iso(valor: Any) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if not isinstance(valor, str) or not valor.strip():
        return None
    try:
        return datetime.fromisoformat(valor.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(valor[:10])
        except ValueError:
            return None


def obtener_fecha_desde_recuperacion(
    client: Any,
    *,
    desde_explicito: date | None = None,
    fuente_id: str | None = None,
) -> date | None:
    """Obtiene la fecha inicial de captura desde `--desde` o la última corrida exitosa."""
    if desde_explicito is not None:
        return desde_explicito
    if client is None:
        return None

    consulta = client.table("runs").select("*").in_("estado", ["ok", "parcial"])
    if fuente_id is not None:
        consulta = consulta.eq("fuente_id", fuente_id)
    respuesta = consulta.execute()

    fechas: list[date] = []
    for fila in respuesta.data:
        if fila.get("disparador") == "documento_subido":
            continue
        fecha = _parsear_fecha_iso(fila.get("fin") or fila.get("inicio"))
        if fecha is not None:
            fechas.append(fecha)

    return max(fechas) if fechas else None


def _cargar_actos_creg_existentes(client: Any | None) -> dict[str, str | None]:
    """Carga en lote `croma_id -> source_modified_at` de documentos CREG ya persistidos."""
    if client is None:
        return {}
    resp = (
        client.table("documentos")
        .select("pistas")
        .eq("entidad_emisora", "creg")
        .execute()
    )
    existentes: dict[str, str | None] = {}
    for fila in resp.data or []:
        if not isinstance(fila, dict):
            continue
        pistas = fila.get("pistas")
        if not isinstance(pistas, dict):
            continue
        croma_id = pistas.get("croma_act_id") or pistas.get("croma_id")
        if isinstance(croma_id, str) and croma_id.strip():
            mod = pistas.get("source_modified_at")
            existentes[croma_id.strip()] = str(mod) if mod is not None else None
    return existentes


def _construir_scrapers(
    *,
    grupo_fuente: str | None,
    croma: CromaClient | None,
    actos_creg_existentes: dict[str, str | None] | None = None,
    max_detalles_creg: int | None = None,
) -> list[Scraper]:
    disponibles: list[Scraper] = []
    respaldo_creg = ScraperCregHtml()
    if croma is not None:
        disponibles.append(
            ScraperCregCroma(
                croma,
                respaldo_html=respaldo_creg,
                actos_existentes=actos_creg_existentes,
                max_detalles=max_detalles_creg,
            )
        )
        disponibles.append(ScraperGacetaCroma(croma))
    else:
        disponibles.append(respaldo_creg)

    if grupo_fuente is None:
        return disponibles

    grupo_norm = grupo_fuente.strip().lower()
    if grupo_norm in {"congreso", "congreso_gaceta", "gaceta"}:
        return [s for s in disponibles if s.grupo == "congreso" or s.nombre == "gaceta_croma"]
    return [
        s
        for s in disponibles
        if s.grupo.lower() == grupo_norm or s.nombre.lower() == grupo_norm
    ]


def _registrar_telemetria_croma(
    croma: CromaClient | None,
    detalle: dict[str, Any],
) -> None:
    if croma is None or croma.ultima_telemetria is None:
        return
    tel = croma.ultima_telemetria
    if tel.rate_limit_remaining is not None:
        detalle["croma_rate_limit_remaining"] = tel.rate_limit_remaining
    if tel.rate_limit_reset is not None:
        detalle["croma_rate_limit_reset"] = tel.rate_limit_reset
    if tel.alerta_cuota_baja:
        detalle["croma_alerta_cuota_baja"] = True


def ejecutar_ingesta(
    *,
    desde: date | None = None,
    grupo_fuente: str | None = None,
    disparador: str = "manual_boton",
    dry_run: bool = False,
    client: Any | None = None,
    croma: CromaClient | None = None,
    on_progress: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Ejecuta la ingesta determinista de fuentes oficiales y persiste los ítems."""
    sb = client
    if sb is None and not dry_run:
        sb = crear_cliente_supabase_pipeline()

    croma_propio = False
    croma_activo = croma
    if croma_activo is None:
        cfg = cargar_configuracion()
        if cfg.croma_api_key is not None and cfg.croma_api_key.get_secret_value():
            croma_activo = CromaClient(cfg.croma_api_key.get_secret_value())
            croma_propio = True

    run_id: str | None = None
    nuevos = 0
    modificados = 0
    sin_cambios = 0
    errores = 0
    fuentes_procesadas = 0
    capturados = 0
    detalle: dict[str, Any] = {}
    errores_detalle: list[dict[str, str]] = []

    try:
        actos_existentes = _cargar_actos_creg_existentes(sb)
        scrapers = _construir_scrapers(
            grupo_fuente=grupo_fuente,
            croma=croma_activo,
            actos_creg_existentes=actos_existentes,
            max_detalles_creg=1 if dry_run else None,
        )
        fecha_desde = obtener_fecha_desde_recuperacion(sb, desde_explicito=desde)
        origen_captura = (
            "automatico_programado" if disparador == "cron_programado" else disparador
        )

        if not dry_run and sb is not None:
            run_id = adquirir_bloqueo_corrida(
                sb,
                disparador=disparador,
                fuentes_total=len(scrapers),
            )

        total_scrapers = max(len(scrapers), 1)
        paso_captura = 28.0 / total_scrapers

        for idx_scraper, scraper in enumerate(scrapers, start=1):
            base_pct = 5.0 + (idx_scraper - 1) * paso_captura
            _emitir_progreso(
                on_progress,
                {
                    "fase": "captura",
                    "porcentaje": int(base_pct),
                    "mensaje": (
                        f"Capturando fuente {idx_scraper}/{len(scrapers)}: "
                        f"{scraper.nombre}..."
                    ),
                    "hito": f"Iniciando captura en {scraper.nombre}",
                    "estado_hito": "en_curso",
                    "contadores": {
                        "capturados": capturados,
                        "nuevos": nuevos,
                        "analizados": 0,
                        "descartados": 0,
                        "errores": errores,
                    },
                },
            )
            nuevos_fuente = 0
            sin_cambios_fuente = 0
            try:
                items = scraper.listar(desde=fecha_desde)
                capturados += len(items)
                for item in items:
                    contenido_hash: str | None = None
                    if not item.omitir_actualizacion_si_existe:
                        insumo = preparar_insumo(item)
                        contenido_hash = insumo.contenido_hash
                    if dry_run or sb is None:
                        continue
                    if item.destino_tabla == "proyectos_ley":
                        res = upsert_proyecto_ley(sb, item, origen_captura=origen_captura)
                    else:
                        res = upsert_documento(
                            sb,
                            item,
                            origen_captura=origen_captura,
                            contenido_hash=contenido_hash,
                        )
                    if res.accion == "nuevo":
                        nuevos += 1
                        nuevos_fuente += 1
                    elif res.accion == "modificado":
                        modificados += 1
                    else:
                        sin_cambios += 1
                        sin_cambios_fuente += 1

                if not dry_run and sb is not None:
                    _marcar_fuentes_ultimo_ok(
                        sb,
                        scraper,
                        datetime.now(UTC).isoformat(),
                    )
                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "captura",
                        "porcentaje": int(base_pct + paso_captura),
                        "mensaje": (
                            f"{scraper.nombre} finalizado: {len(items)} ítem(s) "
                            f"({nuevos_fuente} nuevo(s))."
                        ),
                        "hito": (
                            f"{scraper.nombre}: {len(items)} ítem(s) "
                            f"({nuevos_fuente} nuevo(s), {sin_cambios_fuente} sin cambios)"
                        ),
                        "estado_hito": "ok",
                        "contadores": {
                            "capturados": capturados,
                            "nuevos": nuevos,
                            "analizados": 0,
                            "descartados": 0,
                            "errores": errores,
                        },
                    },
                )
            except Exception as exc:  # noqa: BLE001
                errores += 1
                errores_detalle.append({"fuente": scraper.nombre, "error": str(exc)})
                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "captura",
                        "porcentaje": int(base_pct + paso_captura),
                        "mensaje": f"Error en {scraper.nombre}: {exc}",
                        "hito": f"Error en {scraper.nombre}: {exc}",
                        "estado_hito": "error",
                        "contadores": {
                            "capturados": capturados,
                            "nuevos": nuevos,
                            "analizados": 0,
                            "descartados": 0,
                            "errores": errores,
                        },
                    },
                )
            finally:
                fuentes_procesadas += 1
                _registrar_telemetria_croma(croma_activo, detalle)
                if run_id is not None and sb is not None:
                    actualizar_latido(
                        sb,
                        run_id,
                        fuentes_procesadas=fuentes_procesadas,
                        detalle=detalle or None,
                    )

        _emitir_progreso(
            on_progress,
            {
                "fase": "captura",
                "porcentaje": 35,
                "mensaje": (
                    f"Captura finalizada: {nuevos} nuevo(s), "
                    f"{modificados} modificado(s), {sin_cambios} sin cambios."
                ),
                "hito": (
                    f"Captura lista ({nuevos} nuevo(s), "
                    f"{modificados} modif., {sin_cambios} sin cambios)"
                ),
                "estado_hito": "ok",
                "contadores": {
                    "capturados": capturados,
                    "nuevos": nuevos,
                    "analizados": 0,
                    "descartados": 0,
                    "errores": errores,
                },
            },
        )

        if errores_detalle:
            detalle["errores_detalle"] = errores_detalle

        if run_id is not None and sb is not None:
            if errores == 0:
                estado_final = "ok"
            elif errores < len(scrapers):
                estado_final = "parcial"
            else:
                estado_final = "fallida"
            finalizar_corrida(
                sb,
                run_id,
                estado=estado_final,
                nuevos=nuevos,
                modificados=modificados,
                errores=errores,
                fuentes_procesadas=fuentes_procesadas,
                detalle=detalle or None,
            )

        return {
            "run_id": run_id,
            "dry_run": dry_run,
            "desde": fecha_desde.isoformat() if fecha_desde else None,
            "fuentes_total": len(scrapers),
            "fuentes_procesadas": fuentes_procesadas,
            "capturados": capturados,
            "nuevos": nuevos,
            "modificados": modificados,
            "sin_cambios": sin_cambios,
            "errores": errores,
            "detalle": detalle,
        }
    finally:
        if croma_propio and croma_activo is not None:
            croma_activo.close()


def _sumar_metricas_ia_documentos(sb: Any, doc_ids: list[str]) -> tuple[int, int, float]:
    """Suma tokens de entrada/salida y costo USD de `analisis_ia` para un conjunto de IDs."""
    if not doc_ids:
        return 0, 0, 0.0
    tokens_entrada = 0
    tokens_salida = 0
    costo_usd = 0.0
    tabla = sb.table("analisis_ia")
    ids_set = set(doc_ids)
    try:
        resp = tabla.select("documento_id,tokens_entrada,tokens_salida,costo_usd").in_(
            "documento_id", doc_ids
        ).execute()
        filas = resp.data or []
    except AttributeError:
        filas = []
        for doc_id in ids_set:
            resp = (
                tabla.select("documento_id,tokens_entrada,tokens_salida,costo_usd")
                .eq("documento_id", doc_id)
                .execute()
            )
            filas.extend(resp.data or [])

    for fila in filas:
        if not isinstance(fila, dict):
            continue
        if fila.get("documento_id") not in ids_set:
            continue
        tokens_entrada += int(fila.get("tokens_entrada") or 0)
        tokens_salida += int(fila.get("tokens_salida") or 0)
        costo_usd += float(fila.get("costo_usd") or 0.0)
    return tokens_entrada, tokens_salida, round(costo_usd, 6)


def procesar_documentos_nuevos(
    *,
    limite: int = 20,
    solo_triage: bool = False,
    client: Any | None = None,
    cliente_ia: Any | None = None,
    genai_client: Any | None = None,
    croma: Any | None = None,
    settings: Any | None = None,
    on_progress: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Procesa documentos en `estado='nuevo'`: triage, análisis, trazabilidad y registro."""
    from normativo.ia.cliente import PresupuestoIAAgotadoError
    from normativo.ia.esquemas import CategoriaExclusion, EstadoDocumento, TriageDecision
    from normativo.pipeline.analisis import ejecutar_analisis_documento
    from normativo.pipeline.entrada import (
        construir_texto_para_ia,
        construir_texto_triage,
        extraer_pdfs_para_ia,
        preparar_entrada,
    )
    from normativo.pipeline.registro import (
        crear_o_actualizar_registro_pendiente,
        persistir_descarte,
    )
    from normativo.pipeline.trazabilidad import (
        detectar_relaciones_regex,
        extraer_relaciones_croma,
        fusionar_relaciones,
        persistir_relaciones_normativas,
    )
    from normativo.pipeline.triage import ejecutar_triage_documento

    sb = client if client is not None else crear_cliente_supabase_pipeline()
    cfg = settings or cargar_configuracion()

    croma_propio = False
    croma_activo = croma
    if croma_activo is None:
        croma_key = getattr(cfg, "croma_api_key", None)
        if croma_key is not None and croma_key.get_secret_value():
            croma_activo = CromaClient(croma_key.get_secret_value())
            croma_propio = True

    respuesta = (
        sb.table("documentos")
        .select("*")
        .eq("estado", EstadoDocumento.nuevo.value)
        .limit(max(int(limite), 0))
        .execute()
    )
    documentos = list(respuesta.data or [])

    procesados = 0
    descartados = 0
    pendientes_revision = 0
    relaciones_detectadas = 0
    cortacircuitos_activado = False
    errores = 0
    errores_detalle: list[dict[str, str]] = []
    docs_procesados_ids: list[str] = []

    permitir_http = croma is None and client is None
    total_docs = len(documentos)

    if total_docs == 0:
        _emitir_progreso(
            on_progress,
            {
                "fase": "ia",
                "porcentaje": 90,
                "mensaje": "No hay documentos nuevos pendientes de análisis IA.",
                "hito": "Sin documentos nuevos para analizar",
                "estado_hito": "ok",
                "doc_actual": 0,
                "doc_total": 0,
                "contadores": {
                    "analizados": 0,
                    "descartados": 0,
                    "errores": 0,
                },
            },
        )

    paso_doc = 57.0 / total_docs if total_docs > 0 else 0.0

    try:
        for idx_doc, doc in enumerate(documentos, start=1):
            doc_id = str(doc.get("id") or "")
            etiqueta = _etiqueta_doc(doc)
            base_pct = 35.0 + (idx_doc - 1) * paso_doc
            try:
                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "ia",
                        "porcentaje": int(base_pct),
                        "mensaje": (
                            f"Documento {idx_doc}/{total_docs} · {etiqueta} · "
                            "Preparando contenido..."
                        ),
                        "doc_actual": idx_doc,
                        "doc_total": total_docs,
                        "contadores": {
                            "analizados": procesados,
                            "descartados": descartados,
                            "errores": errores,
                        },
                    },
                )
                insumo = preparar_entrada(
                    doc,
                    croma=croma_activo,
                    sb_client=sb,
                    permitir_http=permitir_http,
                )
                doc_enriquecido = dict(doc)
                if insumo.titulo_completo and len(insumo.titulo_completo) > len(
                    str(doc_enriquecido.get("epigrafe") or "")
                ):
                    doc_enriquecido["epigrafe"] = insumo.titulo_completo
                if insumo.amendments_croma:
                    pistas_actuales = (
                        dict(doc_enriquecido["pistas"])
                        if isinstance(doc_enriquecido.get("pistas"), dict)
                        else {}
                    )
                    if not pistas_actuales.get("amendments"):
                        pistas_actuales["amendments"] = insumo.amendments_croma
                        doc_enriquecido["pistas"] = pistas_actuales

                texto_triage = construir_texto_triage(insumo)
                texto_ia = construir_texto_para_ia(insumo)
                pdfs = extraer_pdfs_para_ia(insumo)
                adjuntos_ia = [(pdf, "application/pdf") for pdf in pdfs] if pdfs else None
                adjuntos_triage = None if texto_triage else adjuntos_ia

                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "ia",
                        "porcentaje": int(base_pct + 0.25 * paso_doc),
                        "mensaje": (
                            f"Documento {idx_doc}/{total_docs} · {etiqueta} · "
                            "Ejecutando triage IA..."
                        ),
                        "doc_actual": idx_doc,
                        "doc_total": total_docs,
                        "contadores": {
                            "analizados": procesados,
                            "descartados": descartados,
                            "errores": errores,
                        },
                    },
                )
                triage = ejecutar_triage_documento(
                    doc_enriquecido,
                    sb_client=sb,
                    genai_client=genai_client,
                    cliente_ia=cliente_ia,
                    settings=cfg,
                    texto=texto_triage,
                    adjuntos=adjuntos_triage,
                )
                procesados += 1
                docs_procesados_ids.append(doc_id)

                if triage.decision == TriageDecision.excluir:
                    cat = triage.categoria or CategoriaExclusion.otro
                    persistir_descarte(
                        sb,
                        doc_id,
                        categoria=cat,
                        motivo=triage.motivo,
                    )
                    descartados += 1
                    _emitir_progreso(
                        on_progress,
                        {
                            "fase": "ia",
                            "porcentaje": int(base_pct + paso_doc),
                            "mensaje": (
                                f"Documento {idx_doc}/{total_docs} · {etiqueta} · "
                                f"Descartado ({cat.value})."
                            ),
                            "hito": f"Descartado ({cat.value}): {etiqueta}",
                            "estado_hito": "aviso",
                            "doc_actual": idx_doc,
                            "doc_total": total_docs,
                            "contadores": {
                                "analizados": procesados,
                                "descartados": descartados,
                                "errores": errores,
                            },
                        },
                    )
                    continue

                if solo_triage:
                    continue

                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "ia",
                        "porcentaje": int(base_pct + 0.50 * paso_doc),
                        "mensaje": (
                            f"Documento {idx_doc}/{total_docs} · {etiqueta} · "
                            "Analizando normativa con Gemini..."
                        ),
                        "doc_actual": idx_doc,
                        "doc_total": total_docs,
                        "contadores": {
                            "analizados": procesados,
                            "descartados": descartados,
                            "errores": errores,
                        },
                    },
                )
                analisis = ejecutar_analisis_documento(
                    doc_enriquecido,
                    sb_client=sb,
                    genai_client=genai_client,
                    cliente_ia=cliente_ia,
                    settings=cfg,
                    croma=croma_activo,
                    texto=texto_ia,
                    adjuntos=adjuntos_ia,
                )

                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "ia",
                        "porcentaje": int(base_pct + 0.85 * paso_doc),
                        "mensaje": (
                            f"Documento {idx_doc}/{total_docs} · {etiqueta} · "
                            "Guardando registro y trazabilidad..."
                        ),
                        "doc_actual": idx_doc,
                        "doc_total": total_docs,
                        "contadores": {
                            "analizados": procesados,
                            "descartados": descartados,
                            "errores": errores,
                        },
                    },
                )
                pistas_raw = doc_enriquecido.get("pistas")
                pistas: dict[str, Any] = pistas_raw if isinstance(pistas_raw, dict) else {}
                rel_croma = extraer_relaciones_croma(pistas)
                texto_fuente = "\n".join(
                    parte
                    for parte in (
                        analisis.highlights_raw,
                        analisis.objeto,
                        doc_enriquecido.get("epigrafe"),
                    )
                    if isinstance(parte, str) and parte.strip()
                )
                rel_regex = detectar_relaciones_regex(texto_fuente, campo_fuente="Highlights")
                rel_fusionadas = fusionar_relaciones(
                    rel_croma,
                    list(analisis.relaciones),
                    rel_regex,
                )
                if rel_fusionadas:
                    persistir_relaciones_normativas(
                        sb,
                        origen_documento_id=doc_id,
                        relaciones=rel_fusionadas,
                    )
                    relaciones_detectadas += len(rel_fusionadas)

                crear_o_actualizar_registro_pendiente(sb, doc_enriquecido, analisis)
                pendientes_revision += 1
                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "ia",
                        "porcentaje": int(base_pct + paso_doc),
                        "mensaje": (
                            f"Documento {idx_doc}/{total_docs} · {etiqueta} · "
                            "Listo para revisión."
                        ),
                        "hito": f"Listo para revisión: {etiqueta}",
                        "estado_hito": "ok",
                        "doc_actual": idx_doc,
                        "doc_total": total_docs,
                        "contadores": {
                            "analizados": procesados,
                            "descartados": descartados,
                            "errores": errores,
                        },
                    },
                )
            except PresupuestoIAAgotadoError:
                cortacircuitos_activado = True
                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "ia",
                        "porcentaje": int(base_pct + paso_doc),
                        "mensaje": "Cortacircuitos de presupuesto IA activado.",
                        "hito": "Cortacircuitos de presupuesto IA activado",
                        "estado_hito": "aviso",
                        "doc_actual": idx_doc,
                        "doc_total": total_docs,
                        "contadores": {
                            "analizados": procesados,
                            "descartados": descartados,
                            "errores": errores,
                        },
                    },
                )
                break
            except Exception as exc:  # noqa: BLE001
                errores += 1
                errores_detalle.append({"documento_id": doc_id, "error": str(exc)})
                _emitir_progreso(
                    on_progress,
                    {
                        "fase": "ia",
                        "porcentaje": int(base_pct + paso_doc),
                        "mensaje": f"Error procesando {etiqueta}: {exc}",
                        "hito": f"Error en {etiqueta}: {exc}",
                        "estado_hito": "error",
                        "doc_actual": idx_doc,
                        "doc_total": total_docs,
                        "contadores": {
                            "analizados": procesados,
                            "descartados": descartados,
                            "errores": errores,
                        },
                    },
                )
                if doc_id:
                    (
                        sb.table("documentos")
                        .update({"estado": EstadoDocumento.error.value})
                        .eq("id", doc_id)
                        .execute()
                    )
    finally:
        if croma_propio and croma_activo is not None:
            croma_activo.close()

    tokens_entrada, tokens_salida, costo_usd = _sumar_metricas_ia_documentos(
        sb, docs_procesados_ids
    )

    return {
        "procesados": procesados,
        "descartados": descartados,
        "pendientes_revision": pendientes_revision,
        "solo_triage": bool(solo_triage),
        "relaciones_detectadas": relaciones_detectadas,
        "tokens_entrada": tokens_entrada,
        "tokens_salida": tokens_salida,
        "costo_usd": costo_usd,
        "cortacircuitos_activado": cortacircuitos_activado,
        "errores": errores,
        "errores_detalle": errores_detalle,
    }
