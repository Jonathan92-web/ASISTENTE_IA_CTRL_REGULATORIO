"""Servicios CRUD y almacenamiento de productos editoriales respetando RLS."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from normativo.exportes.docx import (
    TIPOS_PRODUCTO_VALIDOS,
    construir_borrador_desde_highlights,
    construir_docx_producto_bytes,
)

BUCKET_PRODUCTOS_GENERADOS = "productos-generados"
CONTENT_TYPE_DOCX = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
MARCADOR_QUE_IMPLICA = "\n\n¿Qué implica?\n"
_UNSET: Any = object()


def _limpiar_slug(valor: str) -> str:
    limpio = re.sub(r"[^a-zA-Z0-9_-]+", "-", valor.strip().lower()).strip("-")
    return limpio or "producto"


def _extraer_que_implica_desde_texto(texto: str) -> str | None:
    if MARCADOR_QUE_IMPLICA in texto:
        _, resto = texto.rsplit(MARCADOR_QUE_IMPLICA, 1)
        limpio = resto.strip()
        return limpio or None
    return None


def listar_perfiles_activos_editorial(sb_user: Any) -> list[dict[str, Any]]:
    """Lista los perfiles activos para selección de elaborado_por / dirigido_por."""
    resp = (
        sb_user.table("perfiles")
        .select("id, nombre, iniciales, rol, activo")
        .eq("activo", True)
        .order("nombre")
        .execute()
    )
    return [dict(fila) for fila in (getattr(resp, "data", None) or [])]


def listar_boletines(
    sb_user: Any,
    *,
    tipo_producto: str | None = None,
) -> list[dict[str, Any]]:
    """Lista los productos editoriales visibles según RLS."""
    consulta = (
        sb_user.table("boletines")
        .select(
            "id, tipo_producto, numero_edicion, periodo, titulo, "
            "elaborado_por, dirigido_por, estado, archivo_storage_path, "
            "created_at, updated_at"
        )
        .order("created_at", desc=True)
    )
    if tipo_producto is not None:
        consulta = consulta.eq("tipo_producto", tipo_producto)
    resp = consulta.execute()
    return [dict(fila) for fila in (getattr(resp, "data", None) or [])]


def _sugerir_siguiente_edicion(sb_user: Any) -> int:
    resp = (
        sb_user.table("boletines")
        .select("numero_edicion")
        .eq("tipo_producto", "boletin")
        .execute()
    )
    filas = getattr(resp, "data", None) or []
    existentes = [
        int(f["numero_edicion"])
        for f in filas
        if f.get("numero_edicion") is not None
    ]
    return max(existentes, default=0) + 1


def crear_boletin(
    sb_user: Any,
    *,
    tipo_producto: str = "boletin",
    titulo: str,
    periodo: str | None = None,
    numero_edicion: int | None = None,
    elaborado_por: str | None = None,
    dirigido_por: str | None = None,
) -> dict[str, Any]:
    """Crea un producto editorial (`boletin`, `nota_prensa` o `articulo`) en borrador."""
    tipo_norm = tipo_producto.strip().lower()
    if tipo_norm not in TIPOS_PRODUCTO_VALIDOS:
        validos = ", ".join(sorted(TIPOS_PRODUCTO_VALIDOS))
        raise ValueError(f"Tipo de producto inválido: {tipo_producto!r}. Válidos: {validos}.")
    titulo_limpio = titulo.strip()
    if not titulo_limpio:
        raise ValueError("El título del producto editorial es obligatorio.")

    edicion_final = numero_edicion
    if tipo_norm == "boletin" and edicion_final is None:
        edicion_final = _sugerir_siguiente_edicion(sb_user)

    payload: dict[str, Any] = {
        "tipo_producto": tipo_norm,
        "numero_edicion": edicion_final,
        "periodo": periodo.strip() if periodo else None,
        "titulo": titulo_limpio,
        "elaborado_por": elaborado_por,
        "dirigido_por": dirigido_por,
        "estado": "borrador",
    }
    resp = sb_user.table("boletines").insert(payload).execute()
    filas = getattr(resp, "data", None) or []
    return dict(filas[0]) if filas else dict(payload)


def actualizar_boletin(
    sb_user: Any,
    boletin_id: str,
    **campos: Any,
) -> dict[str, Any]:
    """Actualiza metadatos permitidos de un producto editorial."""
    permitidos = {
        "titulo",
        "periodo",
        "numero_edicion",
        "elaborado_por",
        "dirigido_por",
        "estado",
        "archivo_storage_path",
    }
    payload = {k: v for k, v in campos.items() if k in permitidos}
    if not payload:
        raise ValueError("No se proporcionaron campos válidos para actualizar.")
    resp = sb_user.table("boletines").update(payload).eq("id", boletin_id).execute()
    filas = getattr(resp, "data", None) or []
    if not filas:
        raise ValueError(f"No se encontró el boletín con id={boletin_id!r}.")
    return dict(filas[0])


def listar_candidatos_producto(
    sb_user: Any,
    *,
    solo_marcados: bool = False,
) -> list[dict[str, Any]]:
    """Lista normas aprobadas y proyectos de ley aprobados elegibles para productos."""
    resp_docs = (
        sb_user.table("documentos")
        .select("id, origen_captura, entidad_emisora, tipo_norma, numero, url_ubicacion, estado")
        .eq("estado", "aprobado")
        .execute()
    )
    docs_aprobados = {
        str(d["id"]): dict(d) for d in (getattr(resp_docs, "data", None) or [])
    }

    candidatos: list[dict[str, Any]] = []
    if docs_aprobados:
        resp_regs = (
            sb_user.table("registros")
            .select(
                "documento_id, servicio, entidad_emisora, tipo_norma, numero, "
                "titulo, titulo_boletin, objeto, highlights, highlights_raw, "
                "que_implica, ubicacion_url, producto_final, corte_mes"
            )
            .in_("documento_id", list(docs_aprobados))
            .execute()
        )
        for reg in getattr(resp_regs, "data", None) or []:
            if solo_marcados and not reg.get("producto_final"):
                continue
            doc = docs_aprobados.get(str(reg.get("documento_id")), {})
            candidatos.append(
                {
                    "documento_id": reg.get("documento_id"),
                    "proyecto_ley_id": None,
                    "tipo_origen": "documento",
                    "servicio": reg.get("servicio") or "todos",
                    "entidad": reg.get("entidad_emisora") or doc.get("entidad_emisora") or "otro",
                    "tipo_norma": reg.get("tipo_norma") or doc.get("tipo_norma") or "otro",
                    "numero": reg.get("numero") or doc.get("numero") or "N/A",
                    "titulo": reg.get("titulo_boletin") or reg.get("titulo") or "",
                    "producto_final": bool(reg.get("producto_final")),
                    "corte_mes": reg.get("corte_mes"),
                    "url_ubicacion": reg.get("ubicacion_url") or doc.get("url_ubicacion"),
                    "origen_captura": doc.get("origen_captura"),
                }
            )

    resp_pl = (
        sb_user.table("proyectos_ley")
        .select(
            "id, numero_camara, numero_senado, tema, servicio, objeto, "
            "highlights, highlights_raw, ubicacion_url, producto_final, "
            "corte_mes, estado_revision, titulo_boletin"
        )
        .eq("estado_revision", "aprobado")
        .execute()
    )
    for pl in getattr(resp_pl, "data", None) or []:
        if solo_marcados and not pl.get("producto_final"):
            continue
        candidatos.append(
            {
                "documento_id": None,
                "proyecto_ley_id": pl.get("id"),
                "tipo_origen": "proyecto_ley",
                "servicio": pl.get("servicio") or "todos",
                "entidad": "cr",
                "tipo_norma": "proyecto_ley",
                "numero": pl.get("numero_camara") or pl.get("numero_senado") or "N/A",
                "titulo": pl.get("titulo_boletin") or pl.get("tema") or "",
                "producto_final": bool(pl.get("producto_final")),
                "corte_mes": pl.get("corte_mes"),
                "url_ubicacion": pl.get("ubicacion_url"),
                "origen_captura": "automatico_programado",
            }
        )

    return candidatos


def _ultimo_analisis_redaccion(
    sb_user: Any,
    *,
    documento_id: str | None = None,
    proyecto_ley_id: str | None = None,
) -> dict[str, Any] | None:
    consulta = (
        sb_user.table("analisis_ia")
        .select(
            "documento_id, proyecto_ley_id, version, titulo_boletin, "
            "texto_redaccion, que_implica"
        )
        .eq("etapa", "redaccion")
    )
    if documento_id is not None:
        consulta = consulta.eq("documento_id", documento_id)
    elif proyecto_ley_id is not None:
        consulta = consulta.eq("proyecto_ley_id", proyecto_ley_id)
    else:
        return None
    resp = consulta.order("version", desc=True).limit(1).execute()
    filas = getattr(resp, "data", None) or []
    return dict(filas[0]) if filas else None


def agregar_item_boletin(
    sb_user: Any,
    boletin_id: str,
    *,
    documento_id: str | None = None,
    proyecto_ley_id: str | None = None,
    titulo: str | None = None,
    texto: str | None = None,
    seccion: str | None = None,
    entidad: str | None = None,
) -> dict[str, Any]:
    """Agrega un documento o proyecto de ley aprobado a `boletin_items`."""
    if bool(documento_id) == bool(proyecto_ley_id):
        raise ValueError("Debes indicar exactamente uno entre 'documento_id' y 'proyecto_ley_id'.")

    if documento_id is not None:
        resp_doc = (
            sb_user.table("documentos")
            .select("id, estado, entidad_emisora, tipo_norma")
            .eq("id", documento_id)
            .limit(1)
            .execute()
        )
        docs = getattr(resp_doc, "data", None) or []
        if not docs:
            raise ValueError(f"No se encontró el documento {documento_id!r}.")
        doc = docs[0]
        if doc.get("estado") != "aprobado":
            raise ValueError(
                f"Solo se pueden incluir documentos en estado 'aprobado' "
                f"(actual: {doc.get('estado')!r})."
            )
        resp_reg = (
            sb_user.table("registros")
            .select(
                "documento_id, servicio, entidad_emisora, titulo, titulo_boletin, "
                "objeto, highlights, highlights_raw, que_implica"
            )
            .eq("documento_id", documento_id)
            .limit(1)
            .execute()
        )
        reg = (getattr(resp_reg, "data", None) or [{}])[0]
        borrador = construir_borrador_desde_highlights(reg)
        seccion_final = seccion or reg.get("servicio") or "todos"
        entidad_final = entidad or reg.get("entidad_emisora") or doc.get("entidad_emisora")
    else:
        assert proyecto_ley_id is not None
        resp_pl = (
            sb_user.table("proyectos_ley")
            .select(
                "id, estado_revision, servicio, tema, titulo_boletin, "
                "objeto, highlights, highlights_raw"
            )
            .eq("id", proyecto_ley_id)
            .limit(1)
            .execute()
        )
        pls = getattr(resp_pl, "data", None) or []
        if not pls:
            raise ValueError(f"No se encontró el proyecto de ley {proyecto_ley_id!r}.")
        pl = pls[0]
        if pl.get("estado_revision") != "aprobado":
            raise ValueError(
                f"Solo se pueden incluir proyectos de ley en estado 'aprobado' "
                f"(actual: {pl.get('estado_revision')!r})."
            )
        borrador = construir_borrador_desde_highlights(pl)
        seccion_final = seccion or pl.get("servicio") or "todos"
        entidad_final = entidad or "cr"

    resp_orden = (
        sb_user.table("boletin_items")
        .select("orden")
        .eq("boletin_id", boletin_id)
        .execute()
    )
    existentes = getattr(resp_orden, "data", None) or []
    siguiente_orden = max((int(f.get("orden") or 0) for f in existentes), default=0) + 1

    # Nota: boletin_items NO tiene columna `que_implica` en 001_modelo.sql.
    payload: dict[str, Any] = {
        "boletin_id": boletin_id,
        "documento_id": documento_id,
        "proyecto_ley_id": proyecto_ley_id,
        "seccion": seccion_final,
        "entidad": entidad_final,
        "orden": siguiente_orden,
        "titulo": (titulo if titulo is not None else borrador["titulo"]).strip(),
        "texto": (texto if texto is not None else borrador["texto"]).strip(),
    }
    resp_ins = sb_user.table("boletin_items").insert(payload).execute()
    insertadas = getattr(resp_ins, "data", None) or []
    return dict(insertadas[0]) if insertadas else dict(payload)


def guardar_item_boletin(
    sb_user: Any,
    item_id: str,
    *,
    titulo: str | None = None,
    texto: str | None = None,
    que_implica: Any = _UNSET,
    seccion: str | None = None,
    entidad: str | None = None,
    orden: int | None = None,
) -> dict[str, Any]:
    """Actualiza un ítem editorial; si tiene `documento_id`, sincroniza `registros.que_implica`."""
    payload: dict[str, Any] = {}
    if titulo is not None:
        payload["titulo"] = titulo.strip()
    if texto is not None:
        payload["texto"] = texto.strip()
    if seccion is not None:
        payload["seccion"] = seccion
    if entidad is not None:
        payload["entidad"] = entidad
    if orden is not None:
        payload["orden"] = int(orden)

    if payload:
        resp = sb_user.table("boletin_items").update(payload).eq("id", item_id).execute()
        filas = getattr(resp, "data", None) or []
        if not filas:
            raise ValueError(f"No se encontró el ítem con id={item_id!r}.")
        item_actual = dict(filas[0])
    else:
        resp_get = (
            sb_user.table("boletin_items")
            .select(
                "id, boletin_id, documento_id, proyecto_ley_id, seccion, entidad, "
                "orden, titulo, texto"
            )
            .eq("id", item_id)
            .limit(1)
            .execute()
        )
        filas_get = getattr(resp_get, "data", None) or []
        if not filas_get:
            raise ValueError(f"No se encontró el ítem con id={item_id!r}.")
        item_actual = dict(filas_get[0])

    if que_implica is not _UNSET and item_actual.get("documento_id"):
        valor_qi = str(que_implica).strip() if que_implica is not None else None
        sb_user.table("registros").update(
            {"que_implica": valor_qi or None}
        ).eq("documento_id", item_actual["documento_id"]).execute()

    return item_actual


def eliminar_item_boletin(sb_user: Any, item_id: str) -> None:
    """Elimina un ítem de `boletin_items`."""
    sb_user.table("boletin_items").delete().eq("id", item_id).execute()


def reordenar_items_boletin(
    sb_user: Any,
    boletin_id: str,
    item_ids_ordenados: list[str],
) -> None:
    """Actualiza el campo `orden` (1..N) de los ítems de un boletín."""
    for indice, item_id in enumerate(item_ids_ordenados, start=1):
        (
            sb_user.table("boletin_items")
            .update({"orden": indice})
            .eq("id", item_id)
            .eq("boletin_id", boletin_id)
            .execute()
        )


def obtener_boletin_detalle(sb_user: Any, boletin_id: str) -> dict[str, Any]:
    """Obtiene el boletín y sus ítems enriquecidos en lote (sin N+1 innecesario)."""
    resp_bol = (
        sb_user.table("boletines")
        .select(
            "id, tipo_producto, numero_edicion, periodo, titulo, "
            "elaborado_por, dirigido_por, estado, archivo_storage_path, "
            "created_at, updated_at"
        )
        .eq("id", boletin_id)
        .limit(1)
        .execute()
    )
    bols = getattr(resp_bol, "data", None) or []
    if not bols:
        raise ValueError(f"No se encontró el boletín con id={boletin_id!r}.")
    boletin = dict(bols[0])

    resp_items = (
        sb_user.table("boletin_items")
        .select(
            "id, boletin_id, documento_id, proyecto_ley_id, seccion, entidad, "
            "orden, titulo, texto, created_at, updated_at"
        )
        .eq("boletin_id", boletin_id)
        .order("orden")
        .execute()
    )
    items_crudos = [dict(f) for f in (getattr(resp_items, "data", None) or [])]

    doc_ids = [str(i["documento_id"]) for i in items_crudos if i.get("documento_id")]
    pl_ids = [str(i["proyecto_ley_id"]) for i in items_crudos if i.get("proyecto_ley_id")]

    docs_map: dict[str, dict[str, Any]] = {}
    regs_map: dict[str, dict[str, Any]] = {}
    if doc_ids:
        r_docs = (
            sb_user.table("documentos")
            .select("id, origen_captura, tipo_norma, entidad_emisora, url_ubicacion")
            .in_("id", doc_ids)
            .execute()
        )
        docs_map = {str(d["id"]): dict(d) for d in (getattr(r_docs, "data", None) or [])}
        r_regs = (
            sb_user.table("registros")
            .select("documento_id, ubicacion_url, tipo_norma, entidad_emisora, que_implica")
            .in_("documento_id", doc_ids)
            .execute()
        )
        regs_map = {
            str(r["documento_id"]): dict(r) for r in (getattr(r_regs, "data", None) or [])
        }

    pls_map: dict[str, dict[str, Any]] = {}
    if pl_ids:
        r_pls = (
            sb_user.table("proyectos_ley")
            .select("id, ubicacion_url, numero_camara, numero_senado, tema")
            .in_("id", pl_ids)
            .execute()
        )
        pls_map = {str(p["id"]): dict(p) for p in (getattr(r_pls, "data", None) or [])}

    items_enriquecidos: list[dict[str, Any]] = []
    for item in items_crudos:
        enr = dict(item)
        doc_id = str(item["documento_id"]) if item.get("documento_id") else None
        pl_id = str(item["proyecto_ley_id"]) if item.get("proyecto_ley_id") else None
        if doc_id:
            doc = docs_map.get(doc_id, {})
            reg = regs_map.get(doc_id, {})
            enr["tipo_norma"] = reg.get("tipo_norma") or doc.get("tipo_norma") or "otro"
            enr["url_ubicacion"] = reg.get("ubicacion_url") or doc.get("url_ubicacion")
            enr["origen_captura"] = doc.get("origen_captura")
            que_implica = reg.get("que_implica")
            if not que_implica:
                ia_red = _ultimo_analisis_redaccion(sb_user, documento_id=doc_id)
                que_implica = ia_red.get("que_implica") if ia_red else None
            enr["que_implica"] = que_implica
        elif pl_id:
            pl = pls_map.get(pl_id, {})
            enr["tipo_norma"] = "proyecto_ley"
            enr["url_ubicacion"] = pl.get("ubicacion_url")
            enr["origen_captura"] = "automatico_programado"
            ia_red = _ultimo_analisis_redaccion(sb_user, proyecto_ley_id=pl_id)
            que_implica = ia_red.get("que_implica") if ia_red else None
            if not que_implica:
                que_implica = _extraer_que_implica_desde_texto(str(item.get("texto") or ""))
            enr["que_implica"] = que_implica
        items_enriquecidos.append(enr)

    items_enriquecidos.sort(key=lambda i: int(i.get("orden") or 0))
    return {"boletin": boletin, "items": items_enriquecidos}


def generar_y_guardar_docx_boletin(
    sb_user: Any,
    boletin_id: str,
    *,
    app_base_url: str = "http://localhost:3000",
    ruta_plantilla: Path | str | None = None,
) -> str:
    """Genera el `.docx`, lo sube a `productos-generados` y actualiza `archivo_storage_path`."""
    detalle = obtener_boletin_detalle(sb_user, boletin_id)
    boletin = detalle["boletin"]
    items = detalle["items"]

    perfiles = listar_perfiles_activos_editorial(sb_user)
    perfiles_map = {str(p["id"]): str(p.get("nombre") or "") for p in perfiles}

    docx_bytes = construir_docx_producto_bytes(
        boletin,
        items,
        perfiles_map,
        app_base_url=app_base_url,
        ruta_plantilla=ruta_plantilla,
    )

    tipo_slug = _limpiar_slug(str(boletin.get("tipo_producto") or "boletin"))
    periodo_slug = _limpiar_slug(str(boletin.get("periodo") or "sin-periodo"))
    storage_path = f"{tipo_slug}/{periodo_slug}/{boletin_id}.docx"

    sb_user.storage.from_(BUCKET_PRODUCTOS_GENERADOS).upload(
        storage_path,
        docx_bytes,
        file_options={"content-type": CONTENT_TYPE_DOCX, "upsert": "true"},
    )
    actualizar_boletin(sb_user, boletin_id, archivo_storage_path=storage_path)
    return storage_path


def descargar_docx_guardado(sb_user: Any, storage_path: str) -> bytes:
    """Descarga los bytes del `.docx` almacenado en el bucket `productos-generados`."""
    return bytes(sb_user.storage.from_(BUCKET_PRODUCTOS_GENERADOS).download(storage_path))
