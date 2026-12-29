"""Lógica de negocio del inventario vivo de Proyectos de Ley (T093)."""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from datetime import UTC, date, datetime, timedelta, tzinfo
from typing import Any
from zoneinfo import ZoneInfo

from normativo.config import Settings, cargar_configuracion
from normativo.db import (
    calcular_clave_dedupe_proyecto_ley,
    crear_cliente_supabase_pipeline,
    limpiar_url,
)
from normativo.ia.esquemas import (
    EstadoDocumento,
    EtapaIA,
    HighlightsEstructurados,
    ResultadoAnalisis,
    TipoRelacion,
)
from normativo.pipeline.analisis import (
    PROMPT_VERSION_ANALISIS,
    cargar_prompt_analisis,
)
from normativo.pipeline.trazabilidad import (
    detectar_relaciones_regex,
    extraer_relaciones_croma,
    fusionar_relaciones,
    normalizar_campo_fuente,
    normalizar_destino_clave,
    persistir_relaciones_normativas,
)

DIAS_PROYECTO_LEY_RECIENTE = 30

_ETAPAS_LEGISLATIVAS: dict[str, tuple[int, bool]] = {
    "pend_ponente_1er_debate": (1, True),
    "pend_1er_debate_camara": (1, False),
    "pend_1er_debate_senado": (1, False),
    "pend_1er_debate_ambas": (1, False),
    "pend_ponente_2do_debate": (2, True),
    "pend_2do_debate_plenaria_camara": (2, False),
    "pend_2do_debate_plenaria_senado": (2, False),
    "pend_2do_debate_ambas": (2, False),
    "pend_ponente_3er_debate": (3, True),
    "pend_3er_debate_camara": (3, False),
    "pend_3er_debate_senado": (3, False),
    "pend_ponente_4to_debate": (4, True),
    "pend_4to_debate_plenaria_camara": (4, False),
    "pend_4to_debate_plenaria_senado": (4, False),
    "pend_sancion": (5, False),
    "ley_sancionada": (5, False),
}

_CAMPOS_EDITABLES_PL: frozenset[str] = frozenset(
    {
        "numero_camara",
        "numero_senado",
        "tipo_ley",
        "tema",
        "grupo_tematico",
        "servicio",
        "actividad",
        "objeto",
        "highlights",
        "highlights_raw",
        "corte_mes",
        "estado",
        "fecha_ultima_actualizacion_cr",
        "efecto",
        "ubicacion_url",
        "urls_ubicacion",
        "ubicacion_texto",
        "vigente",
        "producto_final",
        "titulo_boletin",
        "persona_a_cargo",
    }
)

_TRANSICIONES_PL: dict[str, frozenset[str]] = {
    EstadoDocumento.pendiente_revision.value: frozenset(
        {EstadoDocumento.aprobado.value, EstadoDocumento.rechazado.value}
    ),
    EstadoDocumento.rechazado.value: frozenset({EstadoDocumento.pendiente_revision.value}),
    EstadoDocumento.aprobado.value: frozenset({EstadoDocumento.pendiente_revision.value}),
    EstadoDocumento.descartado.value: frozenset({EstadoDocumento.pendiente_revision.value}),
}

_TIPOS_RELACION_VALIDOS: frozenset[str] = frozenset(t.value for t in TipoRelacion)


def _tz_colombia() -> tzinfo:
    """Devuelve la zona horaria America/Bogota con respaldo UTC-5 (Windows sin tzdata)."""
    try:
        return ZoneInfo("America/Bogota")
    except (ModuleNotFoundError, KeyError, Exception):
        return timezone_colombia_fallback()


def timezone_colombia_fallback() -> tzinfo:
    from datetime import timezone

    return timezone(timedelta(hours=-5))


def _sin_tildes(texto: str) -> str:
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c))


def _parsear_fecha(valor: date | datetime | str | None) -> date | None:
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto = str(valor).strip()
    if not texto:
        return None
    try:
        return date.fromisoformat(texto[:10])
    except ValueError:
        return None


def _corte_mes_desde_fecha(valor: date | datetime | str | None) -> str | None:
    fecha = _parsear_fecha(valor)
    if fecha is None:
        return None
    return f"{fecha.year:04d}-{fecha.month:02d}"


def _normalizar_lista_urls(valor: Any) -> list[str] | None:
    if valor is None:
        return None
    if isinstance(valor, str):
        limpia = limpiar_url(valor)
        return [limpia] if limpia else []
    if isinstance(valor, list):
        resultado: list[str] = []
        for item in valor:
            if isinstance(item, str):
                limpia = limpiar_url(item)
                if limpia:
                    resultado.append(limpia)
        return resultado
    return None


def _normalizar_highlights_entrada(valor: Any) -> HighlightsEstructurados:
    if isinstance(valor, HighlightsEstructurados):
        return valor
    if isinstance(valor, dict):
        datos = dict(valor)
        ideas_raw = datos.get("ideas")
        if isinstance(ideas_raw, list):
            ideas_norm: list[dict[str, Any]] = []
            for item in ideas_raw:
                if not isinstance(item, dict):
                    continue
                texto = str(item.get("texto") or item.get("x") or "").strip()
                if not texto:
                    continue
                etiqueta_raw = item.get("etiqueta")
                if etiqueta_raw is None:
                    etiqueta_raw = item.get("t")
                etiqueta = str(etiqueta_raw).strip() if etiqueta_raw is not None else None
                sub_raw = item.get("sub") or []
                sub = (
                    [str(s).strip() for s in sub_raw if str(s).strip()]
                    if isinstance(sub_raw, list)
                    else []
                )
                ideas_norm.append(
                    {
                        "etiqueta": etiqueta or None,
                        "texto": texto,
                        "sub": sub,
                    }
                )
            datos["ideas"] = ideas_norm
        return HighlightsEstructurados.model_validate(datos)
    if isinstance(valor, str) and valor.strip():
        return HighlightsEstructurados(contexto=valor.strip(), ideas=[])
    raise ValueError("El campo 'highlights' debe tener contexto o al menos una idea.")


def _insertar_historial_pl(
    sb_user: Any,
    payload: dict[str, Any],
    *,
    sb_pipeline: Any | None = None,
) -> None:
    """Inserta en `proyecto_ley_historial` respetando RLS (service_role con fallback)."""
    if sb_pipeline is not None:
        sb_pipeline.table("proyecto_ley_historial").insert(payload).execute()
        return
    try:
        sb_user.table("proyecto_ley_historial").insert(payload).execute()
    except Exception:
        cliente = crear_cliente_supabase_pipeline()
        cliente.table("proyecto_ley_historial").insert(payload).execute()


def derivar_etapa_legislativa(estado: str | None) -> tuple[int | None, bool]:
    """Mapea el enum `estado_legislativo` a `(etapa_orden, pendiente_ponente)`."""
    if not estado:
        return (None, False)
    clave = str(estado).strip().lower()
    return _ETAPAS_LEGISLATIVAS.get(clave, (None, False))


def es_proyecto_ley_reciente(
    fecha_ultima_actualizacion_cr: date | datetime | str | None,
    *,
    hoy: date | None = None,
) -> bool:
    """Retorna True si la fecha de actualización en CR ocurrió hace <= 30 días en Colombia."""
    fecha = _parsear_fecha(fecha_ultima_actualizacion_cr)
    if fecha is None:
        return False
    referencia = hoy if hoy is not None else datetime.now(_tz_colombia()).date()
    delta = (referencia - fecha).days
    return 0 <= delta <= DIAS_PROYECTO_LEY_RECIENTE


def inferir_estado_desde_gaceta(
    titulo: str | None,
    kind: str | None,
    chamber: str | None,
) -> str | None:
    """Infiere un `estado_legislativo` preliminar a partir de metadatos de Gaceta Croma."""
    titulo_norm = _sin_tildes(str(titulo or "")).strip().lower()
    kind_norm = _sin_tildes(str(kind or "")).strip().lower()
    chamber_norm = _sin_tildes(str(chamber or "")).strip().lower()

    es_senado = "senado" in chamber_norm
    es_camara = "camara" in chamber_norm

    if "ley sancionada" in titulo_norm or kind_norm in {"ley_sancionada", "ley"}:
        return "ley_sancionada"
    if "sancion presidencial" in titulo_norm or "para sancion" in titulo_norm:
        return "pend_sancion"

    if kind_norm == "ponencia" or "ponencia" in titulo_norm:
        if re.search(r"\b(?:cuarto|4to|4o|4)\s+debate\b", titulo_norm):
            return (
                "pend_4to_debate_plenaria_senado"
                if es_senado
                else "pend_4to_debate_plenaria_camara"
            )
        if re.search(r"\b(?:tercer|3er|3o|3)\s+debate\b", titulo_norm):
            return "pend_3er_debate_senado" if es_senado else "pend_3er_debate_camara"
        if re.search(r"\b(?:segundo|2do|2o|2)\s+debate\b", titulo_norm):
            if es_senado and es_camara:
                return "pend_2do_debate_ambas"
            return (
                "pend_2do_debate_plenaria_senado"
                if es_senado
                else "pend_2do_debate_plenaria_camara"
            )
        if re.search(r"\b(?:primer|1er|1o|1)\s+debate\b", titulo_norm):
            if es_senado and es_camara:
                return "pend_1er_debate_ambas"
            return "pend_1er_debate_senado" if es_senado else "pend_1er_debate_camara"
        return "pend_1er_debate_senado" if es_senado else "pend_1er_debate_camara"

    if kind_norm in {"proyecto_ley", "proyecto"} or "proyecto de ley" in titulo_norm:
        return "pend_ponente_1er_debate"

    return None


def _enriquecer_proyecto_ley(
    fila: dict[str, Any],
    *,
    hoy: date | None = None,
) -> dict[str, Any]:
    item = dict(fila)
    etapa_derivada, pendiente_derivado = derivar_etapa_legislativa(item.get("estado"))
    if item.get("etapa_orden") is None and etapa_derivada is not None:
        item["etapa_orden"] = etapa_derivada
    if item.get("pendiente_ponente") is None:
        item["pendiente_ponente"] = pendiente_derivado
    else:
        item["pendiente_ponente"] = bool(item.get("pendiente_ponente"))
    item["es_reciente"] = es_proyecto_ley_reciente(
        item.get("fecha_ultima_actualizacion_cr"),
        hoy=hoy,
    )
    return item


def listar_proyectos_ley(
    sb_user: Any,
    filtros: dict[str, Any] | None = None,
    *,
    hoy: date | None = None,
) -> dict[str, Any]:
    """Lista y resume proyectos de ley aplicando filtros y orden por fecha CR descendente."""
    filtros_act = filtros or {}
    resp = sb_user.table("proyectos_ley").select("*").execute()
    filas = [_enriquecer_proyecto_ley(dict(f), hoy=hoy) for f in (resp.data or [])]

    filtrados: list[dict[str, Any]] = []
    for item in filas:
        if "vigente" in filtros_act and filtros_act["vigente"] is not None:
            if bool(item.get("vigente")) != bool(filtros_act["vigente"]):
                continue
        if filtros_act.get("estado_revision"):
            estado_rev = str(item.get("estado_revision") or "").strip().lower()
            if estado_rev != str(filtros_act["estado_revision"]).strip().lower():
                continue
        if filtros_act.get("etapa_orden") is not None and filtros_act.get("etapa_orden") != "":
            if int(item.get("etapa_orden") or 0) != int(filtros_act["etapa_orden"]):
                continue
        if filtros_act.get("servicio"):
            if str(item.get("servicio") or "").strip().lower() != str(
                filtros_act["servicio"]
            ).strip().lower():
                continue
        if filtros_act.get("solo_recientes") and not item.get("es_reciente"):
            continue
        if filtros_act.get("solo_con_alerta") and not bool(item.get("alerta_cambio_estado")):
            continue
        busqueda = str(filtros_act.get("busqueda") or "").strip().lower()
        if busqueda:
            texto = " ".join(
                [
                    str(item.get("numero_camara") or ""),
                    str(item.get("numero_senado") or ""),
                    str(item.get("tema") or ""),
                    str(item.get("objeto") or ""),
                    str(item.get("titulo_boletin") or ""),
                ]
            ).lower()
            if busqueda not in texto:
                continue
        filtrados.append(item)

    filtrados.sort(
        key=lambda f: str(f.get("fecha_ultima_actualizacion_cr") or ""),
        reverse=True,
    )

    conteo_etapa = Counter(
        int(it["etapa_orden"]) for it in filtrados if it.get("etapa_orden") is not None
    )
    conteo_revision = Counter(
        str(it.get("estado_revision") or "") for it in filtrados if it.get("estado_revision")
    )

    kpis = {
        "total": len(filtrados),
        "recientes": sum(1 for it in filtrados if it.get("es_reciente")),
        "con_alerta": sum(1 for it in filtrados if bool(it.get("alerta_cambio_estado"))),
        "pendientes_ponente": sum(1 for it in filtrados if bool(it.get("pendiente_ponente"))),
        "sancionadas": sum(
            1
            for it in filtrados
            if str(it.get("estado") or "").strip().lower() == "ley_sancionada"
        ),
    }

    return {
        "items": filtrados,
        "total": len(filtrados),
        "conteo_por_etapa": {etapa: conteo_etapa.get(etapa, 0) for etapa in range(1, 6)},
        "conteo_por_revision": dict(conteo_revision),
        "kpis": kpis,
    }


def obtener_detalle_proyecto_ley(
    sb_user: Any,
    proyecto_ley_id: str,
    *,
    hoy: date | None = None,
) -> dict[str, Any]:
    """Obtiene el detalle completo de un proyecto de ley con historial, relaciones e IA."""
    pl_id = str(proyecto_ley_id or "").strip()
    if not pl_id:
        raise ValueError("El identificador de proyecto de ley no puede estar vacío.")

    resp_pl = (
        sb_user.table("proyectos_ley").select("*").eq("id", pl_id).limit(1).execute()
    )
    if not resp_pl.data:
        raise ValueError(f"No se encontró el proyecto de ley '{pl_id}'.")
    proyecto = _enriquecer_proyecto_ley(dict(resp_pl.data[0]), hoy=hoy)

    resp_hist = (
        sb_user.table("proyecto_ley_historial")
        .select("*")
        .eq("proyecto_ley_id", pl_id)
        .order("created_at", desc=True)
        .execute()
    )
    historial = [dict(h) for h in (resp_hist.data or [])]

    resp_rel = (
        sb_user.table("relaciones_normativas")
        .select("*")
        .eq("origen_proyecto_ley_id", pl_id)
        .order("created_at", desc=False)
        .execute()
    )
    relaciones = [dict(r) for r in (resp_rel.data or [])]

    resp_ia = (
        sb_user.table("analisis_ia")
        .select("*")
        .eq("proyecto_ley_id", pl_id)
        .eq("etapa", EtapaIA.analisis.value)
        .order("version", desc=True)
        .limit(1)
        .execute()
    )
    analisis_ia = dict(resp_ia.data[0]) if resp_ia.data else None

    return {
        "proyecto": proyecto,
        "historial": historial,
        "relaciones": relaciones,
        "analisis_ia": analisis_ia,
        "es_reciente": bool(proyecto.get("es_reciente")),
    }


def _obtener_ultima_analisis_pl(sb_user: Any, pl_id: str) -> dict[str, Any] | None:
    resp = (
        sb_user.table("analisis_ia")
        .select("*")
        .eq("proyecto_ley_id", pl_id)
        .eq("etapa", EtapaIA.analisis.value)
        .order("version", desc=True)
        .limit(1)
        .execute()
    )
    if not resp.data:
        return None
    return dict(resp.data[0])


def crear_proyecto_ley_manual(
    sb_user: Any,
    usuario_id: str,
    datos: dict[str, Any],
    *,
    sb_pipeline: Any | None = None,
) -> dict[str, Any]:
    """Crea manualmente un proyecto de ley vivo y registra su estado inicial en historial."""
    numero_camara = str(datos.get("numero_camara") or "N/A").strip() or "N/A"
    numero_senado = str(datos.get("numero_senado") or "N/A").strip() or "N/A"
    clave = calcular_clave_dedupe_proyecto_ley(numero_camara, numero_senado)

    estado = datos.get("estado")
    etapa_orden, pendiente_ponente = derivar_etapa_legislativa(estado)
    fecha_act = _parsear_fecha(datos.get("fecha_ultima_actualizacion_cr"))
    corte_mes = str(datos.get("corte_mes") or "").strip() or _corte_mes_desde_fecha(fecha_act)

    ubicacion_url = limpiar_url(datos.get("ubicacion_url"))
    urls_ubicacion = _normalizar_lista_urls(datos.get("urls_ubicacion"))

    highlights_json = None
    highlights_raw = datos.get("highlights_raw")
    if "highlights" in datos and datos["highlights"] is not None:
        hs = _normalizar_highlights_entrada(datos["highlights"])
        highlights_json = hs.model_dump(mode="json")
        highlights_raw = hs.a_texto_plano()

    payload: dict[str, Any] = {
        "clave_dedupe": clave,
        "origen_captura": "manual_boton",
        "numero_camara": numero_camara,
        "numero_senado": numero_senado,
        "tipo_ley": datos.get("tipo_ley"),
        "tema": datos.get("tema"),
        "grupo_tematico": datos.get("grupo_tematico"),
        "servicio": datos.get("servicio"),
        "actividad": datos.get("actividad"),
        "objeto": datos.get("objeto"),
        "highlights_raw": highlights_raw,
        "highlights": highlights_json,
        "corte_mes": corte_mes,
        "estado": estado,
        "etapa_orden": etapa_orden,
        "pendiente_ponente": pendiente_ponente,
        "fecha_ultima_actualizacion_cr": fecha_act.isoformat() if fecha_act else None,
        "efecto": datos.get("efecto"),
        "ubicacion_url": ubicacion_url,
        "urls_ubicacion": urls_ubicacion,
        "ubicacion_texto": datos.get("ubicacion_texto"),
        "vigente": bool(datos.get("vigente", True)),
        "estado_revision": EstadoDocumento.pendiente_revision.value,
        "alerta_cambio_estado": False,
        "producto_final": bool(datos.get("producto_final", False)),
        "titulo_boletin": datos.get("titulo_boletin"),
        "persona_a_cargo": datos.get("persona_a_cargo") or str(usuario_id),
    }

    resp = sb_user.table("proyectos_ley").insert(payload).execute()
    creado = dict(resp.data[0]) if resp.data else payload
    pl_id = str(creado.get("id") or "")

    if estado is not None and pl_id:
        _insertar_historial_pl(
            sb_user,
            {
                "proyecto_ley_id": pl_id,
                "estado": estado,
                "estado_fuente_crudo": datos.get("estado_fuente_crudo"),
                "fecha": fecha_act.isoformat() if fecha_act else None,
                "fuente_url": ubicacion_url,
            },
            sb_pipeline=sb_pipeline,
        )

    return _enriquecer_proyecto_ley(creado)


def guardar_edicion_proyecto_ley(
    sb_user: Any,
    usuario_id: str,
    proyecto_ley_id: str,
    cambios: dict[str, Any],
    *,
    sb_pipeline: Any | None = None,
) -> dict[str, Any]:
    """Audita diferencias, normaliza URLs/highlights, recalcula etapa y registra historial."""
    pl_id = str(proyecto_ley_id or "").strip()
    if not pl_id:
        raise ValueError("El identificador de proyecto de ley no puede estar vacío.")

    resp_pl = (
        sb_user.table("proyectos_ley").select("*").eq("id", pl_id).limit(1).execute()
    )
    if not resp_pl.data:
        raise ValueError(f"No se encontró el proyecto de ley '{pl_id}'.")
    actual = dict(resp_pl.data[0])

    payload_update: dict[str, Any] = {
        k: v for k, v in cambios.items() if k in _CAMPOS_EDITABLES_PL
    }

    if "ubicacion_url" in payload_update:
        payload_update["ubicacion_url"] = limpiar_url(payload_update["ubicacion_url"])
    if "urls_ubicacion" in payload_update:
        payload_update["urls_ubicacion"] = _normalizar_lista_urls(
            payload_update["urls_ubicacion"]
        )

    if "highlights" in payload_update and payload_update["highlights"] is not None:
        hs = _normalizar_highlights_entrada(payload_update["highlights"])
        payload_update["highlights"] = hs.model_dump(mode="json")
        payload_update["highlights_raw"] = hs.a_texto_plano()

    if "estado" in payload_update:
        etapa_orden, pendiente_ponente = derivar_etapa_legislativa(payload_update["estado"])
        payload_update["etapa_orden"] = etapa_orden
        payload_update["pendiente_ponente"] = pendiente_ponente

    if "fecha_ultima_actualizacion_cr" in payload_update:
        fecha_act = _parsear_fecha(payload_update["fecha_ultima_actualizacion_cr"])
        payload_update["fecha_ultima_actualizacion_cr"] = (
            fecha_act.isoformat() if fecha_act else None
        )
        if "corte_mes" not in payload_update and fecha_act is not None:
            payload_update["corte_mes"] = _corte_mes_desde_fecha(fecha_act)

    estado_cambio = (
        "estado" in payload_update
        and payload_update["estado"] is not None
        and payload_update["estado"] != actual.get("estado")
    )
    if estado_cambio:
        payload_update["alerta_cambio_estado"] = True

    analisis_ia = _obtener_ultima_analisis_pl(sb_user, pl_id)
    diffs: list[dict[str, Any]] = []
    for campo, valor_nuevo in payload_update.items():
        if campo in {"etapa_orden", "pendiente_ponente", "alerta_cambio_estado"}:
            continue
        valor_anterior = actual.get(campo)
        valor_crudo = cambios.get(campo)
        if valor_nuevo == valor_anterior and (
            campo not in cambios or valor_crudo == valor_anterior
        ):
            continue
        valor_ia = (
            analisis_ia.get(campo)
            if analisis_ia is not None and campo in analisis_ia
            else valor_anterior
        )
        diffs.append(
            {
                "documento_id": None,
                "proyecto_ley_id": pl_id,
                "campo": campo,
                "valor_ia": valor_ia,
                "valor_final": valor_nuevo,
                "usuario_id": str(usuario_id),
            }
        )

    if diffs:
        sb_user.table("registro_ediciones").insert(diffs).execute()

    resp_upd = (
        sb_user.table("proyectos_ley")
        .update(payload_update)
        .eq("id", pl_id)
        .execute()
    )
    actualizado = (
        dict(resp_upd.data[0]) if resp_upd.data else {**actual, **payload_update}
    )

    if estado_cambio:
        fecha_hist = (
            payload_update.get("fecha_ultima_actualizacion_cr")
            or actual.get("fecha_ultima_actualizacion_cr")
        )
        url_hist = payload_update.get("ubicacion_url") or actual.get("ubicacion_url")
        _insertar_historial_pl(
            sb_user,
            {
                "proyecto_ley_id": pl_id,
                "estado": payload_update["estado"],
                "estado_fuente_crudo": cambios.get("estado_fuente_crudo"),
                "fecha": fecha_hist,
                "fuente_url": url_hist,
            },
            sb_pipeline=sb_pipeline,
        )

    return {
        "proyecto": _enriquecer_proyecto_ley(actualizado),
        "campos_editados": [d["campo"] for d in diffs],
    }


def cambiar_estado_revision_proyecto_ley(
    sb_user: Any,
    usuario_id: str,
    proyecto_ley_id: str,
    nuevo_estado: str,
) -> dict[str, Any]:
    """Ejecuta transiciones de revisión (`pendiente_revision`, `aprobado`, `rechazado`)."""
    pl_id = str(proyecto_ley_id or "").strip()
    destino = str(nuevo_estado or "").strip().lower()
    if not pl_id:
        raise ValueError("El identificador de proyecto de ley no puede estar vacío.")

    resp_pl = (
        sb_user.table("proyectos_ley").select("*").eq("id", pl_id).limit(1).execute()
    )
    if not resp_pl.data:
        raise ValueError(f"No se encontró el proyecto de ley '{pl_id}'.")
    actual = dict(resp_pl.data[0])

    estado_actual = str(actual.get("estado_revision") or "").strip().lower()
    permitidos = _TRANSICIONES_PL.get(estado_actual, frozenset())
    if destino not in permitidos:
        raise ValueError(
            f"Transición de estado de revisión no permitida: '{estado_actual}' -> '{destino}'."
        )

    payload: dict[str, Any] = {"estado_revision": destino}
    if destino == EstadoDocumento.aprobado.value:
        payload["aprobado_por"] = str(usuario_id)
        payload["aprobado_at"] = datetime.now(UTC).isoformat()
        payload["alerta_cambio_estado"] = False
        if not actual.get("persona_a_cargo"):
            payload["persona_a_cargo"] = str(usuario_id)
    elif estado_actual == EstadoDocumento.aprobado.value:
        payload["aprobado_por"] = None
        payload["aprobado_at"] = None

    resp_upd = (
        sb_user.table("proyectos_ley").update(payload).eq("id", pl_id).execute()
    )
    actualizado = dict(resp_upd.data[0]) if resp_upd.data else {**actual, **payload}
    return {
        "proyecto_ley_id": pl_id,
        "estado_anterior": estado_actual,
        "estado_nuevo": destino,
        "proyecto": _enriquecer_proyecto_ley(actualizado),
    }


def cambiar_estado_y_obtener_detalle_pl(
    sb_user: Any,
    usuario_id: str,
    proyecto_ley_id: str,
    nuevo_estado: str,
) -> dict[str, Any]:
    """Cambia `estado_revision` de un proyecto de ley y devuelve su detalle actualizado."""
    cambiar_estado_revision_proyecto_ley(
        sb_user,
        usuario_id,
        proyecto_ley_id,
        nuevo_estado,
    )
    return obtener_detalle_proyecto_ley(sb_user, proyecto_ley_id)


def gestionar_relacion_y_obtener_detalle_pl(
    sb_user: Any,
    usuario_id: str,
    proyecto_ley_id: str,
    accion: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Gestiona relaciones normativas cuyo origen es un proyecto de ley y recarga detalle."""
    pl_id = str(proyecto_ley_id or "").strip()
    accion_norm = str(accion or "").strip().lower()
    uid = str(usuario_id)

    if accion_norm == "confirmar":
        rel_id = str(payload.get("id") or "").strip()
        if not rel_id:
            raise ValueError("Se requiere 'id' para confirmar una relación normativa.")
        sb_user.table("relaciones_normativas").update(
            {"revisada": True, "revisada_por": uid}
        ).eq("id", rel_id).execute()
    elif accion_norm == "eliminar":
        rel_id = str(payload.get("id") or "").strip()
        if not rel_id:
            raise ValueError("Se requiere 'id' para eliminar una relación normativa.")
        sb_user.table("relaciones_normativas").delete().eq("id", rel_id).execute()
    elif accion_norm in {"crear", "editar"}:
        evidencia = str(payload.get("evidencia") or "").strip()
        if not evidencia:
            raise ValueError(
                "La evidencia textual es obligatoria para crear o editar una relación (BR-012)."
            )
        destino_texto = str(payload.get("destino_texto") or "").strip()
        if not destino_texto:
            raise ValueError("El campo 'destino_texto' es obligatorio.")
        tipo_relacion = str(payload.get("tipo_relacion") or "").strip().lower()
        if tipo_relacion not in _TIPOS_RELACION_VALIDOS:
            raise ValueError(f"Tipo de relación no válido: {tipo_relacion!r}.")

        destino_clave_raw = str(payload.get("destino_clave") or "").strip()
        destino_clave = normalizar_destino_clave(destino_clave_raw or destino_texto) or (
            destino_clave_raw or None
        )
        campo_fuente = normalizar_campo_fuente(str(payload.get("campo_fuente") or "Manual"))
        detalle_raw = payload.get("detalle")
        detalle = (
            str(detalle_raw).strip()
            if detalle_raw is not None and str(detalle_raw).strip()
            else None
        )
        datos: dict[str, Any] = {
            "tipo_relacion": tipo_relacion,
            "destino_texto": destino_texto,
            "destino_clave": destino_clave,
            "detalle": detalle,
            "campo_fuente": campo_fuente,
            "evidencia": evidencia,
            "revisada": True,
            "revisada_por": uid,
        }
        if accion_norm == "crear":
            datos["origen_documento_id"] = None
            datos["origen_proyecto_ley_id"] = pl_id
            datos["detectada_auto"] = False
            sb_user.table("relaciones_normativas").insert(datos).execute()
        else:
            rel_id = str(payload.get("id") or "").strip()
            if not rel_id:
                raise ValueError("Se requiere 'id' para editar una relación normativa.")
            sb_user.table("relaciones_normativas").update(datos).eq("id", rel_id).execute()
    else:
        raise ValueError(f"Acción de relación normativa no soportada: {accion!r}.")

    return obtener_detalle_proyecto_ley(sb_user, pl_id)


def _construir_contenido_pl(pl: dict[str, Any]) -> str:
    partes = [
        "Tipo: Proyecto de Ley (Congreso de la República)",
        f"Número Cámara: {pl.get('numero_camara') or 'N/A'}",
        f"Número Senado: {pl.get('numero_senado') or 'N/A'}",
        f"Tipo de ley: {pl.get('tipo_ley') or 'N/D'}",
        f"Estado legislativo: {pl.get('estado') or 'N/D'}",
        f"Tema: {pl.get('tema') or 'N/D'}",
        f"Objeto / Título oficial: {pl.get('objeto') or 'N/D'}",
        f"Última actualización CR: {pl.get('fecha_ultima_actualizacion_cr') or 'N/D'}",
        f"Ubicación URL: {pl.get('ubicacion_url') or 'N/D'}",
    ]
    pistas = pl.get("pistas")
    if isinstance(pistas, dict) and pistas:
        partes.append(f"Pistas de la fuente: {json.dumps(pistas, ensure_ascii=False)}")
    return "\n".join(partes)


def _persistir_analisis_pl_inmutable(
    sb: Any,
    pl_id: str,
    resultado: ResultadoAnalisis,
    meta: dict[str, Any],
) -> dict[str, Any]:
    prev = (
        sb.table("analisis_ia")
        .select("version")
        .eq("proyecto_ley_id", pl_id)
        .eq("etapa", EtapaIA.analisis.value)
        .execute()
    )
    siguiente_version = (
        max((int(f.get("version") or 0) for f in (prev.data or [])), default=0) + 1
    )
    payload: dict[str, Any] = {
        "documento_id": None,
        "proyecto_ley_id": pl_id,
        "etapa": EtapaIA.analisis.value,
        "version": siguiente_version,
        "modelo": str(meta.get("modelo") or "desconocido"),
        "prompt_version": str(meta.get("prompt_version") or PROMPT_VERSION_ANALISIS),
        "relevancia": resultado.relevancia.value,
        "proposito": resultado.proposito,
        "motivacion": resultado.motivacion,
        "servicio": resultado.servicio.value,
        "actividad": resultado.actividad.value,
        "efecto": resultado.efecto.value,
        "normas_afectadas": [n.model_dump(mode="json") for n in resultado.normas_afectadas],
        "acciones": [a.model_dump(mode="json") for a in resultado.acciones],
        "highlights_raw": resultado.highlights_raw or resultado.highlights.a_texto_plano(),
        "highlights": resultado.highlights.model_dump(mode="json"),
        "pestana_destino": resultado.pestana_destino.value,
        "acto_particular": resultado.acto_particular,
        "titulo": resultado.titulo,
        "titulo_boletin": resultado.titulo_boletin,
        "que_implica": resultado.que_implica,
        "candidato_producto_final": resultado.candidato_producto_final,
        "tokens_entrada": int(meta.get("tokens_entrada") or 0),
        "tokens_salida": int(meta.get("tokens_salida") or 0),
        "costo_usd": float(meta.get("costo_usd") or 0.0),
    }
    resp = sb.table("analisis_ia").insert(payload).execute()
    return dict(resp.data[0]) if resp.data else payload


def reanalizar_proyecto_ley(
    proyecto_ley_id: str,
    *,
    sb_pipeline: Any | None = None,
    cliente_ia: Any | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Re-analiza un proyecto de ley con IA y persiste análisis inmutable + relaciones."""
    pl_id = str(proyecto_ley_id or "").strip()
    if not pl_id:
        raise ValueError("El identificador de proyecto de ley no puede estar vacío.")

    sb = sb_pipeline if sb_pipeline is not None else crear_cliente_supabase_pipeline(settings)
    resp_pl = (
        sb.table("proyectos_ley").select("*").eq("id", pl_id).limit(1).execute()
    )
    if not resp_pl.data:
        raise ValueError(f"No se encontró el proyecto de ley '{pl_id}'.")
    pl = dict(resp_pl.data[0])

    if str(pl.get("estado_revision") or "").strip().lower() == EstadoDocumento.aprobado.value:
        raise ValueError(
            f"No se puede re-analizar el proyecto de ley '{pl_id}' porque ya está aprobado."
        )

    cfg = settings or cargar_configuracion()
    system_instruction = cargar_prompt_analisis()
    contenido = _construir_contenido_pl(pl)

    if cliente_ia is not None and hasattr(cliente_ia, "analizar_documento"):
        salida = cliente_ia.analizar_documento(
            contenido,
            system_instruction=system_instruction,
            prompt_version=PROMPT_VERSION_ANALISIS,
        )
        if isinstance(salida, tuple):
            resultado, meta = salida
        else:
            resultado, meta = salida, {}
        _persistir_analisis_pl_inmutable(sb, pl_id, resultado, dict(meta or {}))
    elif cliente_ia is not None and hasattr(cliente_ia, "invocar_estructurado"):
        inv = cliente_ia.invocar_estructurado(
            etapa=EtapaIA.analisis,
            esquema=ResultadoAnalisis,
            system_instruction=system_instruction,
            contenido=contenido,
            proyecto_ley_id=pl_id,
            sb_client=sb,
            prompt_version=PROMPT_VERSION_ANALISIS,
        )
        resultado = inv.resultado if hasattr(inv, "resultado") else inv
    else:
        from normativo.ia.cliente import invocar_estructurado

        resultado = invocar_estructurado(
            etapa=EtapaIA.analisis,
            esquema=ResultadoAnalisis,
            system_instruction=system_instruction,
            contenido=contenido,
            proyecto_ley_id=pl_id,
            sb_client=sb,
            settings=cfg,
            prompt_version=PROMPT_VERSION_ANALISIS,
        )

    pistas_raw = pl.get("pistas")
    pistas: dict[str, Any] = pistas_raw if isinstance(pistas_raw, dict) else {}
    relaciones_croma = extraer_relaciones_croma(pistas)
    texto_fuente = "\n".join(
        parte
        for parte in (
            resultado.highlights_raw,
            str(pl.get("objeto") or ""),
            resultado.objeto,
        )
        if isinstance(parte, str) and parte.strip()
    )
    relaciones_regex = detectar_relaciones_regex(texto_fuente, campo_fuente="Highlights")
    relaciones_fusionadas = fusionar_relaciones(
        relaciones_croma,
        list(resultado.relaciones),
        relaciones_regex,
    )
    if relaciones_fusionadas:
        persistir_relaciones_normativas(
            sb,
            origen_proyecto_ley_id=pl_id,
            relaciones=relaciones_fusionadas,
        )

    payload_update: dict[str, Any] = {
        "servicio": resultado.servicio.value,
        "actividad": resultado.actividad.value,
        "efecto": resultado.efecto.value,
        "highlights": resultado.highlights.model_dump(mode="json"),
        "highlights_raw": resultado.highlights_raw or resultado.highlights.a_texto_plano(),
        "titulo_boletin": resultado.titulo_boletin,
    }
    if not str(pl.get("objeto") or "").strip():
        payload_update["objeto"] = resultado.objeto

    resp_upd = (
        sb.table("proyectos_ley").update(payload_update).eq("id", pl_id).execute()
    )
    actualizado = dict(resp_upd.data[0]) if resp_upd.data else {**pl, **payload_update}
    return {
        "proyecto": _enriquecer_proyecto_ley(actualizado),
        "analisis": resultado.model_dump(mode="json"),
        "relaciones_detectadas": len(relaciones_fusionadas),
    }
