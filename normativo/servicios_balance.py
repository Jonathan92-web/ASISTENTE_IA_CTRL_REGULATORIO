"""Servicios de agregación y consulta para el Balance Normativo Anual (T110)."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from normativo.db import normalizar_numero
from normativo.ia.esquemas import EstadoDocumento, TipoDocumento
from normativo.servicios_web import (
    _BLOQUES_ENERGETICOS,
    _clasificar_macrosector,
    _conteo_ordenado,
)

_RE_CORTE_MES = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_MACROSECTOR_VALIDOS: frozenset[str] = frozenset(
    {"electrico", "hidrocarburos", "transversal"}
)
_ETIQUETAS_MES: tuple[str, ...] = (
    "Ene",
    "Feb",
    "Mar",
    "Abr",
    "May",
    "Jun",
    "Jul",
    "Ago",
    "Sep",
    "Oct",
    "Nov",
    "Dic",
)
_ETIQUETAS_ETAPA_LEGISLATIVA: tuple[tuple[int, str], ...] = (
    (1, "1er Debate"),
    (2, "2do Debate"),
    (3, "3er Debate"),
    (4, "4to Debate"),
    (5, "Sanción / Ley"),
)


def _hoy_colombia() -> date:
    """Devuelve la fecha actual en Colombia (UTC-5), con fallback si falta tzdata."""
    try:
        tz = ZoneInfo("America/Bogota")
    except (ZoneInfoNotFoundError, ModuleNotFoundError):
        tz = timezone(timedelta(hours=-5))  # type: ignore[assignment]
    return datetime.now(tz).date()


def _anio_actual_colombia() -> int:
    return _hoy_colombia().year


def _normalizar_corte_mes(valor: Any) -> str | None:
    if not isinstance(valor, str):
        return None
    texto = valor.strip()[:7]
    if _RE_CORTE_MES.match(texto):
        return texto
    return None


def _extraer_anio(corte_mes: Any) -> int | None:
    corte = _normalizar_corte_mes(corte_mes)
    if corte is None:
        return None
    return int(corte[:4])


def _resolver_rango_cortes(
    anio: int,
    corte_desde: str | None,
    corte_hasta: str | None,
) -> tuple[str, str]:
    inicio_anio = f"{anio:04d}-01"
    fin_anio = f"{anio:04d}-12"

    desde = inicio_anio
    if corte_desde and corte_desde.strip():
        corte_d = _normalizar_corte_mes(corte_desde)
        if corte_d is None:
            raise ValueError(
                f"Formato de 'corte_desde' inválido: {corte_desde!r}. Use 'YYYY-MM'."
            )
        desde = max(inicio_anio, corte_d)

    hasta = fin_anio
    if corte_hasta and corte_hasta.strip():
        corte_h = _normalizar_corte_mes(corte_hasta)
        if corte_h is None:
            raise ValueError(
                f"Formato de 'corte_hasta' inválido: {corte_hasta!r}. Use 'YYYY-MM'."
            )
        hasta = min(fin_anio, corte_h)

    if desde > hasta:
        raise ValueError(
            f"Rango de cortes vacío para el año {anio}: {desde} > {hasta}."
        )
    return desde, hasta


def _normalizar_filtro_macrosector(macrosector: str | None) -> str | None:
    if macrosector is None:
        return None
    limpio = macrosector.strip().lower()
    if not limpio or limpio == "todos":
        return None
    if limpio not in _MACROSECTOR_VALIDOS:
        raise ValueError(
            f"Macrosector no válido: {macrosector!r}. "
            "Use 'electrico', 'hidrocarburos' o 'transversal'."
        )
    return limpio


def _coincide_macrosector(servicio: Any, macro_filtro: str | None) -> bool:
    if macro_filtro is None:
        return True
    return _clasificar_macrosector(str(servicio or "")) == macro_filtro


def _clave_numero_proyecto(
    entidad_emisora: Any,
    numero_norm_doc: Any,
    numero_fallback: Any,
) -> tuple[str, str] | None:
    entidad = str(entidad_emisora or "").strip().lower()
    if not entidad:
        return None
    num = str(numero_norm_doc or "").strip().lower()
    if not num:
        num = normalizar_numero(str(numero_fallback or "")).strip().lower()
    if not num or num == "na":
        return None
    return (entidad, num)


def _construir_series_mensuales(
    registros: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    por_tipo: list[dict[str, Any]] = [
        {
            "mes": f"{idx:02d}",
            "etiqueta": etiqueta,
            "definitivas": 0,
            "proyectos": 0,
            "actos": 0,
            "total": 0,
        }
        for idx, etiqueta in enumerate(_ETIQUETAS_MES, start=1)
    ]
    por_sector: list[dict[str, Any]] = [
        {
            "mes": f"{idx:02d}",
            "etiqueta": etiqueta,
            "electrico": 0,
            "hidrocarburos": 0,
            "transversal": 0,
            "total": 0,
        }
        for idx, etiqueta in enumerate(_ETIQUETAS_MES, start=1)
    ]

    for reg in registros:
        corte = _normalizar_corte_mes(reg.get("corte_mes"))
        if corte is None:
            continue
        idx_mes = int(corte[5:7]) - 1
        tipo_doc = str(reg.get("tipo_documento") or "").strip().lower()
        es_acto = bool(reg.get("acto_particular"))

        if tipo_doc == TipoDocumento.proyecto.value:
            por_tipo[idx_mes]["proyectos"] += 1
        elif es_acto:
            por_tipo[idx_mes]["actos"] += 1
        else:
            por_tipo[idx_mes]["definitivas"] += 1
        por_tipo[idx_mes]["total"] += 1

        macro = _clasificar_macrosector(str(reg.get("servicio") or ""))
        por_sector[idx_mes][macro] += 1
        por_sector[idx_mes]["total"] += 1

    return por_tipo, por_sector


def _agregar_normas_intervenidas(
    filas: list[dict[str, Any]],
    desde: str,
    hasta: str,
    *,
    limite: int = 15,
) -> list[dict[str, Any]]:
    acumulado: dict[str, dict[str, Any]] = {}
    for fila in filas:
        corte = _normalizar_corte_mes(fila.get("corte_mes"))
        if corte is None or not (desde <= corte <= hasta):
            continue
        clave = str(fila.get("destino_clave") or "").strip()
        if not clave:
            continue
        texto = str(fila.get("destino_texto_ejemplo") or "").strip() or clave
        normas_origen = int(fila.get("total_normas_origen") or 0)
        menciones = int(fila.get("total_menciones") or 0)

        entrada = acumulado.get(clave)
        if entrada is None:
            acumulado[clave] = {
                "destino_clave": clave,
                "destino_texto": texto,
                "total_normas_origen": normas_origen,
                "total_menciones": menciones,
            }
        else:
            if not entrada["destino_texto"] and texto:
                entrada["destino_texto"] = texto
            entrada["total_normas_origen"] += normas_origen
            entrada["total_menciones"] += menciones

    ordenado = sorted(
        acumulado.values(),
        key=lambda item: (
            -item["total_menciones"],
            -item["total_normas_origen"],
            item["destino_clave"],
        ),
    )
    return ordenado[:limite]


def _calcular_conversion_proyectos(
    proyectos_regs: list[dict[str, Any]],
    definitivas_regs: list[dict[str, Any]],
    docs_aprobados: dict[str, dict[str, Any]],
    relaciones: list[dict[str, Any]],
) -> dict[str, Any]:
    proyectos_ids = {
        str(p.get("documento_id") or "") for p in proyectos_regs if p.get("documento_id")
    }
    definitivas_por_id: dict[str, dict[str, Any]] = {}
    definitivas_por_clave: dict[tuple[str, str], dict[str, Any]] = {}

    for def_reg in definitivas_regs:
        doc_id = str(def_reg.get("documento_id") or "")
        if not doc_id:
            continue
        definitivas_por_id[doc_id] = def_reg
        doc = docs_aprobados.get(doc_id, {})
        clave = _clave_numero_proyecto(
            def_reg.get("entidad_emisora") or doc.get("entidad_emisora"),
            doc.get("numero_norm"),
            def_reg.get("numero") or doc.get("numero"),
        )
        if clave is not None and clave not in definitivas_por_clave:
            definitivas_por_clave[clave] = def_reg

    vinculo_relacion: dict[str, dict[str, Any]] = {}
    for rel in relaciones:
        origen_id = str(rel.get("origen_documento_id") or "")
        destino_id = str(rel.get("destino_documento_id") or "")
        if origen_id in definitivas_por_id and destino_id in proyectos_ids:
            vinculo_relacion.setdefault(destino_id, definitivas_por_id[origen_id])
        elif origen_id in proyectos_ids and destino_id in definitivas_por_id:
            vinculo_relacion.setdefault(origen_id, definitivas_por_id[destino_id])

    items: list[dict[str, Any]] = []
    convertidos = 0
    for pry in proyectos_regs:
        pry_id = str(pry.get("documento_id") or "")
        doc_pry = docs_aprobados.get(pry_id, {})
        def_match = vinculo_relacion.get(pry_id)
        metodo: str | None = "relacion" if def_match is not None else None

        if def_match is None:
            clave_pry = _clave_numero_proyecto(
                pry.get("entidad_emisora") or doc_pry.get("entidad_emisora"),
                doc_pry.get("numero_norm"),
                pry.get("numero") or doc_pry.get("numero"),
            )
            if clave_pry is not None and clave_pry in definitivas_por_clave:
                def_match = definitivas_por_clave[clave_pry]
                metodo = "numero_exacto"

        es_convertido = def_match is not None
        if es_convertido:
            convertidos += 1

        items.append(
            {
                "proyecto_documento_id": pry_id,
                "entidad_emisora": pry.get("entidad_emisora") or "",
                "tipo_norma": pry.get("tipo_norma") or "",
                "numero": pry.get("numero") or "",
                "titulo": pry.get("titulo") or "",
                "corte_mes": pry.get("corte_mes") or "",
                "convertido": es_convertido,
                "metodo": metodo,
                "definitiva_documento_id": (
                    str(def_match.get("documento_id") or "") if def_match else None
                ),
                "definitiva_numero": (
                    str(def_match.get("numero") or "") if def_match else None
                ),
                "definitiva_corte_mes": (
                    str(def_match.get("corte_mes") or "") if def_match else None
                ),
            }
        )

    total_proyectos = len(proyectos_regs)
    tasa = (
        round((convertidos / total_proyectos) * 100.0, 1)
        if total_proyectos > 0
        else 0.0
    )
    return {
        "total_proyectos": total_proyectos,
        "convertidos": convertidos,
        "tasa_conversion_pct": tasa,
        "items": items,
    }


def _calcular_avance_legislativo(
    proyectos_ley: list[dict[str, Any]],
    *,
    hoy_ref: date,
) -> dict[str, Any]:
    from normativo.pipeline.proyectos_ley import (
        derivar_etapa_legislativa,
        es_proyecto_ley_reciente,
    )

    conteo_etapas: dict[int, int] = {etapa: 0 for etapa, _ in _ETIQUETAS_ETAPA_LEGISLATIVA}
    recientes = 0
    sancionadas = 0
    pendientes_ponente = 0

    for pl in proyectos_ley:
        estado = str(pl.get("estado") or "").strip().lower()
        etapa, pend_ponente = derivar_etapa_legislativa(estado)
        if etapa is None:
            etapa_raw = pl.get("etapa_orden")
            if isinstance(etapa_raw, int) and 1 <= etapa_raw <= 5:
                etapa = etapa_raw
        if etapa in conteo_etapas:
            conteo_etapas[etapa] += 1

        if estado == "ley_sancionada":
            sancionadas += 1
        if pend_ponente:
            pendientes_ponente += 1
        if es_proyecto_ley_reciente(pl.get("fecha_ultima_actualizacion_cr"), hoy=hoy_ref):
            recientes += 1

    por_etapa = [
        {"etapa": etapa, "etiqueta": etiqueta, "cantidad": conteo_etapas[etapa]}
        for etapa, etiqueta in _ETIQUETAS_ETAPA_LEGISLATIVA
    ]
    return {
        "por_etapa": por_etapa,
        "total_vigentes": len(proyectos_ley),
        "recientes": recientes,
        "sancionadas": sancionadas,
        "pendientes_ponente": pendientes_ponente,
    }


def _calcular_actos_particulares(
    actos_regs: list[dict[str, Any]],
) -> dict[str, Any]:
    por_mes_conteo: list[dict[str, Any]] = [
        {"mes": f"{idx:02d}", "etiqueta": etiqueta, "cantidad": 0}
        for idx, etiqueta in enumerate(_ETIQUETAS_MES, start=1)
    ]
    for acto in actos_regs:
        corte = _normalizar_corte_mes(acto.get("corte_mes"))
        if corte is None:
            continue
        idx_mes = int(corte[5:7]) - 1
        por_mes_conteo[idx_mes]["cantidad"] += 1

    items_ordenados = sorted(
        actos_regs,
        key=lambda r: (
            str(r.get("fecha_publicacion") or ""),
            str(r.get("fecha_emision") or ""),
            str(r.get("corte_mes") or ""),
        ),
        reverse=True,
    )
    return {
        "total": len(actos_regs),
        "por_entidad": _conteo_ordenado(
            [str(r.get("entidad_emisora") or "") for r in actos_regs]
        ),
        "por_servicio": _conteo_ordenado(
            [str(r.get("servicio") or "") for r in actos_regs]
        ),
        "por_mes": por_mes_conteo,
        "items": items_ordenados,
    }


def listar_anios_disponibles_balance(
    sb_user: Any,
    *,
    anio_actual: int | None = None,
) -> list[int]:
    """Lista los años con datos en `registros`/`proyectos_ley` más el año actual."""
    anios: set[int] = set()
    anio_ref = anio_actual if anio_actual is not None else _anio_actual_colombia()
    anios.add(int(anio_ref))

    resp_regs = sb_user.table("registros").select("corte_mes").execute()
    for fila in resp_regs.data or []:
        anio = _extraer_anio(fila.get("corte_mes"))
        if anio is not None:
            anios.add(anio)

    resp_pls = sb_user.table("proyectos_ley").select("corte_mes").execute()
    for fila in resp_pls.data or []:
        anio = _extraer_anio(fila.get("corte_mes"))
        if anio is not None:
            anios.add(anio)

    resp_balance = sb_user.table("v_balance_anual").select("corte_mes").execute()
    for fila in resp_balance.data or []:
        anio = _extraer_anio(fila.get("corte_mes"))
        if anio is not None:
            anios.add(anio)

    return sorted(anios, reverse=True)


def obtener_balance_anual(
    sb_user: Any,
    anio: int,
    *,
    corte_desde: str | None = None,
    corte_hasta: str | None = None,
    macrosector: str | None = None,
    hoy: date | None = None,
) -> dict[str, Any]:
    """Construye el reporte completo del Balance Normativo Anual sin N+1."""
    desde, hasta = _resolver_rango_cortes(int(anio), corte_desde, corte_hasta)
    macro_filtro = _normalizar_filtro_macrosector(macrosector)
    hoy_ref = hoy if hoy is not None else _hoy_colombia()

    resp_balance = (
        sb_user.table("v_balance_anual")
        .select(
            "corte_mes, entidad_emisora, servicio, actividad, efecto, "
            "total_registros, total_relaciones_fuertes"
        )
        .gte("corte_mes", desde)
        .lte("corte_mes", hasta)
        .execute()
    )
    resp_intervenidas = (
        sb_user.table("v_balance_normas_intervenidas")
        .select(
            "corte_mes, destino_clave, destino_texto_ejemplo, "
            "total_normas_origen, total_menciones"
        )
        .gte("corte_mes", desde)
        .lte("corte_mes", hasta)
        .execute()
    )
    resp_regs = (
        sb_user.table("registros")
        .select(
            "documento_id, servicio, actividad, entidad_emisora, tipo_norma, "
            "tipo_documento, numero, fecha_emision, fecha_publicacion, corte_mes, "
            "titulo, objeto, efecto, acto_particular, pestana_destino, "
            "estado_consulta, fecha_limite_comentarios, ubicacion_url"
        )
        .gte("corte_mes", desde)
        .lte("corte_mes", hasta)
        .execute()
    )
    resp_docs = (
        sb_user.table("documentos")
        .select(
            "id, entidad_emisora, tipo_norma, tipo_documento, numero, "
            "numero_norm, estado"
        )
        .eq("estado", EstadoDocumento.aprobado.value)
        .execute()
    )
    resp_rels = (
        sb_user.table("relaciones_normativas")
        .select(
            "id, origen_documento_id, origen_proyecto_ley_id, "
            "destino_documento_id, destino_proyecto_ley_id, tipo_relacion, "
            "destino_texto, destino_clave, campo_fuente, evidencia"
        )
        .execute()
    )
    resp_pls = (
        sb_user.table("proyectos_ley")
        .select(
            "id, numero_camara, numero_senado, tipo_ley, tema, grupo_tematico, "
            "servicio, actividad, objeto, corte_mes, estado, etapa_orden, "
            "pendiente_ponente, fecha_ultima_actualizacion_cr, efecto, "
            "ubicacion_url, vigente, estado_revision, alerta_cambio_estado, "
            "titulo_boletin"
        )
        .execute()
    )

    docs_aprobados: dict[str, dict[str, Any]] = {
        str(d["id"]): dict(d)
        for d in (resp_docs.data or [])
        if d.get("id") is not None
        and str(d.get("estado") or "").strip().lower() == EstadoDocumento.aprobado.value
    }

    filas_balance = [
        dict(f)
        for f in (resp_balance.data or [])
        if (c := _normalizar_corte_mes(f.get("corte_mes"))) is not None
        and desde <= c <= hasta
        and _coincide_macrosector(f.get("servicio"), macro_filtro)
    ]
    total_registros_vista = sum(int(f.get("total_registros") or 0) for f in filas_balance)
    total_relaciones_fuertes = sum(
        int(f.get("total_relaciones_fuertes") or 0) for f in filas_balance
    )

    regs_aprobados = [
        dict(r)
        for r in (resp_regs.data or [])
        if str(r.get("documento_id") or "") in docs_aprobados
        and (c := _normalizar_corte_mes(r.get("corte_mes"))) is not None
        and desde <= c <= hasta
        and _coincide_macrosector(r.get("servicio"), macro_filtro)
    ]

    pls_vigentes = [
        dict(p)
        for p in (resp_pls.data or [])
        if p.get("vigente") is True
        and str(p.get("estado_revision") or "").strip().lower()
        == EstadoDocumento.aprobado.value
        and (c := _normalizar_corte_mes(p.get("corte_mes"))) is not None
        and desde <= c <= hasta
        and _coincide_macrosector(p.get("servicio"), macro_filtro)
    ]

    proyectos_regs = [
        r
        for r in regs_aprobados
        if str(r.get("tipo_documento") or "").strip().lower()
        == TipoDocumento.proyecto.value
    ]
    actos_regs = [r for r in regs_aprobados if bool(r.get("acto_particular"))]
    definitivas_regs = [
        r
        for r in regs_aprobados
        if str(r.get("tipo_documento") or "").strip().lower()
        != TipoDocumento.proyecto.value
        and not bool(r.get("acto_particular"))
    ]

    cortes_set: set[str] = set()
    for coleccion in (regs_aprobados, pls_vigentes, filas_balance):
        for item in coleccion:
            corte = _normalizar_corte_mes(item.get("corte_mes"))
            if corte is not None:
                cortes_set.add(corte)
    cortes_disponibles = sorted(cortes_set)

    serie_mensual_tipo, serie_mensual_sector = _construir_series_mensuales(regs_aprobados)

    por_macrosector: dict[str, int] = {
        "electrico": 0,
        "hidrocarburos": 0,
        "transversal": 0,
    }
    conteo_servicios: Counter[str] = Counter()
    for reg in regs_aprobados:
        servicio = str(reg.get("servicio") or "").strip().lower()
        macro = _clasificar_macrosector(servicio)
        por_macrosector[macro] += 1
        if servicio:
            conteo_servicios[servicio] += 1

    for pl in pls_vigentes:
        servicio_pl = str(pl.get("servicio") or "").strip().lower()
        if servicio_pl:
            conteo_servicios[servicio_pl] += 1

    bloques_energeticos: list[dict[str, Any]] = []
    por_energetico: list[dict[str, Any]] = []
    for nombre_bloque, servicios in _BLOQUES_ENERGETICOS:
        items_bloque = [
            {"servicio": srv, "cantidad": conteo_servicios.get(srv, 0)}
            for srv in servicios
        ]
        bloques_energeticos.append(
            {
                "bloque": nombre_bloque,
                "total": sum(item["cantidad"] for item in items_bloque),
                "servicios": items_bloque,
            }
        )
        por_energetico.extend(items_bloque)

    normas_intervenidas = _agregar_normas_intervenidas(
        [dict(f) for f in (resp_intervenidas.data or [])],
        desde,
        hasta,
        limite=15,
    )
    conversion_proyectos = _calcular_conversion_proyectos(
        proyectos_regs,
        definitivas_regs,
        docs_aprobados,
        [dict(rel) for rel in (resp_rels.data or [])],
    )
    avance_legislativo = _calcular_avance_legislativo(pls_vigentes, hoy_ref=hoy_ref)
    actos_particulares = _calcular_actos_particulares(actos_regs)

    kpis = {
        "total_definitivas": len(definitivas_regs),
        "total_proyectos_regulatorios": len(proyectos_regs),
        "total_actos_particulares": len(actos_regs),
        "total_proyectos_ley_vigentes": len(pls_vigentes),
        "total_relaciones_fuertes": total_relaciones_fuertes,
        "meses_con_datos": len(cortes_disponibles),
        "cortes_acumulados": len(cortes_disponibles),
    }

    return {
        "anio": int(anio),
        "total_registros": total_registros_vista,
        "total_relaciones_fuertes": total_relaciones_fuertes,
        "kpis": kpis,
        "cortes_disponibles": cortes_disponibles,
        "serie_mensual_tipo": serie_mensual_tipo,
        "serie_mensual_sector": serie_mensual_sector,
        "por_mes": serie_mensual_tipo,
        "por_macrosector": por_macrosector,
        "por_entidad": _conteo_ordenado(
            [str(r.get("entidad_emisora") or "") for r in regs_aprobados]
        ),
        "por_tipo_norma": _conteo_ordenado(
            [str(r.get("tipo_norma") or "") for r in regs_aprobados]
        ),
        "por_actividad": _conteo_ordenado(
            [str(r.get("actividad") or "") for r in regs_aprobados]
        ),
        "por_efecto": _conteo_ordenado(
            [str(r.get("efecto") or "") for r in regs_aprobados]
        ),
        "bloques_energeticos": bloques_energeticos,
        "por_energetico": por_energetico,
        "normas_intervenidas": normas_intervenidas,
        "conversion_proyectos": conversion_proyectos,
        "avance_legislativo": avance_legislativo,
        "actos_particulares": actos_particulares,
    }
