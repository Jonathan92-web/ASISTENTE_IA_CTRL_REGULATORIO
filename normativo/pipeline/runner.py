"""Orquestador determinista de ingesta desde fuentes hacia Postgres (sin IA)."""

from __future__ import annotations

from datetime import date, datetime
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


def _construir_scrapers(
    *,
    grupo_fuente: str | None,
    croma: CromaClient | None,
) -> list[Scraper]:
    disponibles: list[Scraper] = []
    respaldo_creg = ScraperCregHtml()
    if croma is not None:
        disponibles.append(ScraperCregCroma(croma, respaldo_html=respaldo_creg))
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
        scrapers = _construir_scrapers(grupo_fuente=grupo_fuente, croma=croma_activo)
        fecha_desde = obtener_fecha_desde_recuperacion(sb, desde_explicito=desde)

        if not dry_run and sb is not None:
            run_id = adquirir_bloqueo_corrida(
                sb,
                disparador=disparador,
                fuentes_total=len(scrapers),
            )

        for scraper in scrapers:
            try:
                items = scraper.listar(desde=fecha_desde)
                capturados += len(items)
                for item in items:
                    insumo = preparar_insumo(item)
                    if dry_run or sb is None:
                        continue
                    if item.destino_tabla == "proyectos_ley":
                        res = upsert_proyecto_ley(sb, item, origen_captura=disparador)
                    else:
                        res = upsert_documento(
                            sb,
                            item,
                            origen_captura=disparador,
                            contenido_hash=insumo.contenido_hash,
                        )
                    if res.accion == "nuevo":
                        nuevos += 1
                    elif res.accion == "modificado":
                        modificados += 1
                    else:
                        sin_cambios += 1
            except Exception as exc:  # noqa: BLE001
                errores += 1
                errores_detalle.append({"fuente": scraper.nombre, "error": str(exc)})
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
