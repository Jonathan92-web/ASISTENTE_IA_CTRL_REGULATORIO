"""Servicios de negocio para la interfaz web, respetando RLS de Supabase."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel

from normativo.config import Settings, cargar_configuracion
from normativo.db import (
    calcular_alerta_desfase_fechas,
    calcular_clave_dedupe,
    crear_cliente_supabase_pipeline,
    crear_cliente_supabase_usuario,
    limpiar_url,
    normalizar_numero,
)
from normativo.ia.esquemas import (
    CategoriaExclusion,
    EstadoDocumento,
    HighlightsEstructurados,
    Relevancia,
    TipoDocumento,
    TipoRelacion,
    TriageDecision,
)
from normativo.pipeline import analisis as analisis_mod
from normativo.pipeline import triage as triage_mod
from normativo.pipeline.calidad import detectar_duplicado_en_bd, evaluar_calidad_registro
from normativo.pipeline.entrada import calcular_hash_contenido, leer_docx_bytes
from normativo.pipeline.registro import calcular_pestana_destino, persistir_descarte
from normativo.pipeline.runner import ejecutar_ingesta, procesar_documentos_nuevos
from normativo.pipeline.trazabilidad import (
    normalizar_campo_fuente,
    normalizar_destino_clave,
)
from normativo.sources.croma_client import CromaClient

_SERVICIOS_ELECTRICO: frozenset[str] = frozenset(
    {
        "energia_general",
        "energia_convencional",
        "energia_renovable",
        "energia_zni",
    }
)
_SERVICIOS_HIDROCARBUROS: frozenset[str] = frozenset(
    {
        "gas_general",
        "gas_natural",
        "gas_natural_licuado",
        "glp",
        "petroleo",
        "combustibles_liquidos",
        "biocombustibles",
    }
)
_SERVICIOS_TRANSVERSAL: frozenset[str] = frozenset({"hidrogeno", "todos"})

_BLOQUES_ENERGETICOS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("gas", ("gas_general", "gas_natural", "gas_natural_licuado", "glp")),
    (
        "energia",
        (
            "energia_general",
            "energia_convencional",
            "energia_renovable",
            "energia_zni",
        ),
    ),
    ("hidrocarburos", ("petroleo", "combustibles_liquidos", "biocombustibles")),
    ("transversales", ("hidrogeno", "todos")),
)

_TRANSICIONES_VALIDAS: dict[str, frozenset[str]] = {
    EstadoDocumento.descartado.value: frozenset({EstadoDocumento.pendiente_revision.value}),
    EstadoDocumento.pendiente_revision.value: frozenset(
        {EstadoDocumento.aprobado.value, EstadoDocumento.rechazado.value}
    ),
    EstadoDocumento.rechazado.value: frozenset({EstadoDocumento.pendiente_revision.value}),
    EstadoDocumento.aprobado.value: frozenset({EstadoDocumento.pendiente_revision.value}),
}

_CAMPOS_EDITABLES_REGISTRO: frozenset[str] = frozenset(
    {
        "servicio",
        "actividad",
        "entidad_emisora",
        "tipo_norma",
        "tipo_documento",
        "numero",
        "fecha_emision",
        "fecha_publicacion",
        "corte_mes",
        "titulo",
        "objeto",
        "proposito",
        "motivacion",
        "normas_afectadas",
        "acto_particular",
        "highlights",
        "highlights_raw",
        "efecto",
        "ubicacion_url",
        "urls_ubicacion",
        "ubicacion_texto",
        "fecha_limite_comentarios",
        "estado_consulta",
        "acciones",
        "relevancia",
        "pestana_destino",
        "producto_final",
        "titulo_boletin",
        "que_implica",
        "prioridad",
        "accion_equipo",
        "persona_a_cargo",
    }
)

_VISTAS_CONSULTA: frozenset[str] = frozenset({"inventario", "proyectos", "actos"})
_VISTAS_BANDEJA: frozenset[str] = frozenset(
    {"bandeja", "todos", "energia", "gas", "proyectos_bandeja", "actos_particulares"}
)
_TIPOS_RELACION_VALIDOS: frozenset[str] = frozenset(t.value for t in TipoRelacion)


class SesionUsuario(BaseModel):
    """Sesión autenticada del usuario para el estado web."""

    usuario_id: str
    correo: str
    nombre: str
    iniciales: str
    rol: str
    activo: bool
    access_token: str
    refresh_token: str


def _parsear_fecha_iso(valor: Any) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str) and valor.strip():
        try:
            return date.fromisoformat(valor.strip()[:10])
        except ValueError:
            return None
    return None


def _clasificar_macrosector(servicio: str | None) -> str:
    srv = (servicio or "").strip().lower()
    if srv in _SERVICIOS_ELECTRICO:
        return "electrico"
    if srv in _SERVICIOS_HIDROCARBUROS:
        return "hidrocarburos"
    if srv in _SERVICIOS_TRANSVERSAL:
        return "transversal"
    return "transversal"


def _inicializar_kpi() -> dict[str, int]:
    return {"total": 0, "electrico": 0, "hidrocarburos": 0, "transversal": 0}


def _incrementar_kpi(kpi: dict[str, int], servicio: str | None) -> None:
    kpi["total"] += 1
    macro = _clasificar_macrosector(servicio)
    kpi[macro] += 1


def _conteo_ordenado(valores: list[str]) -> list[dict[str, Any]]:
    contador = Counter(v for v in valores if v)
    return [
        {"clave": clave, "cantidad": cantidad}
        for clave, cantidad in contador.most_common()
    ]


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


def _extraer_attr_o_dict(obj: Any, clave: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(clave, default)
    return getattr(obj, clave, default)


def obtener_perfil_usuario(sb_user: Any, usuario_id: str) -> dict[str, Any]:
    """Obtiene el perfil del usuario; lanza `PermissionError` si no existe o está inactivo."""
    uid = str(usuario_id or "").strip()
    if not uid:
        raise PermissionError("Identificador de usuario inválido.")

    resp = (
        sb_user.table("perfiles")
        .select("id, nombre, iniciales, rol, activo")
        .eq("id", uid)
        .limit(1)
        .execute()
    )
    if not resp.data:
        raise PermissionError("El usuario no tiene perfil registrado en el sistema.")

    perfil = dict(resp.data[0])
    if perfil.get("activo") is not True:
        raise PermissionError("El perfil del usuario está inactivo.")
    return perfil


def autenticar_usuario_supabase(
    correo: str,
    contrasena: str,
    *,
    settings: Settings | None = None,
    client: Any | None = None,
) -> SesionUsuario:
    """Autentica con Supabase Auth (clave ANON) y valida perfil activo bajo RLS."""
    correo_limpio = correo.strip().lower()
    if not correo_limpio or not contrasena:
        raise ValueError("Debes ingresar correo y contraseña.")

    sb = client if client is not None else crear_cliente_supabase_usuario(settings)
    respuesta = sb.auth.sign_in_with_password(
        {"email": correo_limpio, "password": contrasena}
    )

    usuario = _extraer_attr_o_dict(respuesta, "user")
    sesion = _extraer_attr_o_dict(respuesta, "session")
    usuario_id = str(_extraer_attr_o_dict(usuario, "id", "") or "").strip()
    if not usuario_id:
        raise PermissionError("No se pudo obtener la identidad del usuario autenticado.")

    access_token = str(_extraer_attr_o_dict(sesion, "access_token", "") or "").strip()
    refresh_token = str(_extraer_attr_o_dict(sesion, "refresh_token", "") or "").strip()

    if access_token:
        postgrest = getattr(sb, "postgrest", None)
        if postgrest is not None and hasattr(postgrest, "auth"):
            postgrest.auth(access_token)

    perfil = obtener_perfil_usuario(sb, usuario_id)
    email_final = str(_extraer_attr_o_dict(usuario, "email", correo_limpio) or correo_limpio)

    return SesionUsuario(
        usuario_id=usuario_id,
        correo=email_final,
        nombre=str(perfil.get("nombre") or email_final),
        iniciales=str(perfil.get("iniciales") or ""),
        rol=str(perfil.get("rol") or ""),
        activo=bool(perfil.get("activo") is True),
        access_token=access_token,
        refresh_token=refresh_token,
    )


def obtener_dashboard_inicio(
    sb_user: Any,
    corte_mes: str | None = None,
) -> dict[str, Any]:
    """Calcula KPIs y gráficos del inicio en 3 consultas en lote sobre datos aprobados."""
    resp_docs = (
        sb_user.table("documentos")
        .select("id, estado, fecha_publicacion, fecha_emision")
        .execute()
    )
    resp_regs = (
        sb_user.table("registros")
        .select(
            "documento_id, servicio, actividad, entidad_emisora, tipo_norma, "
            "tipo_documento, numero, fecha_emision, fecha_publicacion, corte_mes, "
            "titulo, objeto, acto_particular, efecto, pestana_destino, aprobado_at"
        )
        .execute()
    )
    resp_pls = (
        sb_user.table("proyectos_ley")
        .select("id, servicio, corte_mes, vigente, estado_revision")
        .execute()
    )

    docs = list(resp_docs.data or [])
    regs = list(resp_regs.data or [])
    pls = list(resp_pls.data or [])

    estados_por_doc: dict[str, str] = {
        str(d["id"]): str(d.get("estado") or "").strip().lower()
        for d in docs
        if d.get("id") is not None
    }
    pendientes_revision = sum(
        1
        for estado in estados_por_doc.values()
        if estado == EstadoDocumento.pendiente_revision.value
    )

    regs_aprobados = [
        r
        for r in regs
        if estados_por_doc.get(str(r.get("documento_id") or ""))
        == EstadoDocumento.aprobado.value
    ]
    pls_aprobados = [
        p
        for p in pls
        if p.get("vigente") is True
        and str(p.get("estado_revision") or "").strip().lower()
        == EstadoDocumento.aprobado.value
    ]

    cortes_set: set[str] = {
        str(r.get("corte_mes") or "").strip()
        for r in regs_aprobados
        if str(r.get("corte_mes") or "").strip()
    }
    cortes_set.update(
        str(p.get("corte_mes") or "").strip()
        for p in pls_aprobados
        if str(p.get("corte_mes") or "").strip()
    )
    cortes_disponibles = sorted(cortes_set, reverse=True)

    corte_filtro = (corte_mes or "").strip() or None
    if corte_filtro and corte_filtro != "todos":
        regs_filtrados = [
            r for r in regs_aprobados if str(r.get("corte_mes") or "") == corte_filtro
        ]
        pls_filtrados = [
            p for p in pls_aprobados if str(p.get("corte_mes") or "") == corte_filtro
        ]
        corte_mes_activo = corte_filtro
    else:
        regs_filtrados = regs_aprobados
        pls_filtrados = pls_aprobados
        corte_mes_activo = cortes_disponibles[0] if cortes_disponibles else "todos"

    kpi_definitivas = _inicializar_kpi()
    kpi_proyectos = _inicializar_kpi()
    kpi_actos = _inicializar_kpi()
    kpi_pls = _inicializar_kpi()

    conteo_servicios: Counter[str] = Counter()
    conteo_pulso: Counter[str] = Counter()
    entidades: list[str] = []
    tipos_norma: list[str] = []
    actividades: list[str] = []
    efectos: list[str] = []

    for r in regs_filtrados:
        servicio = str(r.get("servicio") or "").strip().lower()
        tipo_doc = str(r.get("tipo_documento") or "").strip().lower()
        es_acto = bool(r.get("acto_particular"))

        if tipo_doc == TipoDocumento.proyecto.value:
            _incrementar_kpi(kpi_proyectos, servicio)
        elif es_acto:
            _incrementar_kpi(kpi_actos, servicio)
        else:
            _incrementar_kpi(kpi_definitivas, servicio)

        if servicio:
            conteo_servicios[servicio] += 1

        fecha_ref = str(r.get("fecha_publicacion") or r.get("fecha_emision") or "")[:10]
        if fecha_ref:
            conteo_pulso[fecha_ref] += 1

        entidades.append(str(r.get("entidad_emisora") or ""))
        tipos_norma.append(str(r.get("tipo_norma") or ""))
        actividades.append(str(r.get("actividad") or ""))
        efectos.append(str(r.get("efecto") or ""))

    for p in pls_filtrados:
        servicio_pl = str(p.get("servicio") or "").strip().lower()
        _incrementar_kpi(kpi_pls, servicio_pl)
        if servicio_pl:
            conteo_servicios[servicio_pl] += 1

    energeticos_bloques: list[dict[str, Any]] = []
    for nombre_bloque, servicios in _BLOQUES_ENERGETICOS:
        items_bloque = [
            {"servicio": srv, "cantidad": conteo_servicios.get(srv, 0)}
            for srv in servicios
        ]
        energeticos_bloques.append(
            {
                "bloque": nombre_bloque,
                "total": sum(item["cantidad"] for item in items_bloque),
                "servicios": items_bloque,
            }
        )

    pulso_diario = [
        {"fecha": fecha, "cantidad": conteo_pulso[fecha]}
        for fecha in sorted(conteo_pulso)
    ]

    ultimos_aprobados = sorted(
        regs_filtrados,
        key=lambda r: (
            str(r.get("aprobado_at") or ""),
            str(r.get("fecha_publicacion") or ""),
            str(r.get("fecha_emision") or ""),
        ),
        reverse=True,
    )[:10]

    return {
        "corte_mes_activo": corte_mes_activo,
        "cortes_disponibles": cortes_disponibles,
        "pendientes_revision": pendientes_revision,
        "kpis": {
            "definitivas": kpi_definitivas,
            "proyectos_regulatorios": kpi_proyectos,
            "actos_particulares": kpi_actos,
            "proyectos_ley": kpi_pls,
        },
        "energeticos_bloques": energeticos_bloques,
        "pulso_diario": pulso_diario,
        "por_entidad": _conteo_ordenado(entidades),
        "por_tipo_norma": _conteo_ordenado(tipos_norma),
        "por_actividad": _conteo_ordenado(actividades),
        "por_efecto": _conteo_ordenado(efectos),
        "ultimos_aprobados": ultimos_aprobados,
    }


def _clave_orden(item: dict[str, Any], orden: str) -> Any:
    if orden.startswith("fecha_emision"):
        return str(item.get("fecha_emision") or "")
    if orden.startswith("numero"):
        return str(item.get("numero") or "").lower()
    if orden.startswith("entidad"):
        return str(item.get("entidad_emisora") or "").lower()
    if orden.startswith("updated_at"):
        return str(item.get("updated_at") or "")
    return str(item.get("fecha_publicacion") or item.get("fecha_emision") or "")


def listar_registros(
    sb_user: Any,
    *,
    vista: str = "inventario",
    filtros: dict[str, Any] | None = None,
    orden: str = "fecha_publicacion_desc",
    pagina: int = 1,
    por_pagina: int = 20,
) -> dict[str, Any]:
    """Lista registros para consulta ejecutiva o bandeja operativa con paginación en servidor."""
    vista_norm = vista.strip().lower()
    if vista_norm not in _VISTAS_CONSULTA and vista_norm not in _VISTAS_BANDEJA:
        raise ValueError(f"Vista no soportada: {vista!r}.")

    filtros_act = filtros or {}
    pagina_segura = max(int(pagina), 1)
    por_pagina_segura = max(min(int(por_pagina), 200), 1)

    resp_regs = sb_user.table("registros").select("*").execute()
    resp_docs = (
        sb_user.table("documentos")
        .select(
            "id, estado, epigrafe, url_ubicacion, descarte_categoria, "
            "descarte_motivo, origen_captura, updated_at"
        )
        .execute()
    )

    docs_mapa: dict[str, dict[str, Any]] = {
        str(d["id"]): dict(d) for d in (resp_docs.data or []) if d.get("id") is not None
    }

    combinados: list[dict[str, Any]] = []
    for r in resp_regs.data or []:
        doc_id = str(r.get("documento_id") or "")
        doc = docs_mapa.get(doc_id)
        if doc is None:
            continue
        combinados.append(
            {
                **dict(r),
                "estado": str(doc.get("estado") or "").strip().lower(),
                "epigrafe": doc.get("epigrafe"),
                "origen_captura": doc.get("origen_captura"),
                "descarte_categoria": doc.get("descarte_categoria"),
                "descarte_motivo": doc.get("descarte_motivo"),
            }
        )

    filtrados: list[dict[str, Any]] = []
    for item in combinados:
        estado_item = item["estado"]
        tipo_doc = str(item.get("tipo_documento") or "").strip().lower()
        es_acto = bool(item.get("acto_particular"))
        pestana = str(item.get("pestana_destino") or "").strip().lower()

        if vista_norm in _VISTAS_CONSULTA:
            if estado_item != EstadoDocumento.aprobado.value:
                continue
            if vista_norm == "inventario":
                if tipo_doc == TipoDocumento.proyecto.value or es_acto:
                    continue
            elif vista_norm == "proyectos":
                if tipo_doc != TipoDocumento.proyecto.value:
                    continue
            elif vista_norm == "actos":
                if not es_acto:
                    continue
        else:
            if vista_norm == "proyectos_bandeja" and pestana != "proyectos":
                continue
            if vista_norm in {"todos", "energia", "gas", "actos_particulares"}:
                if pestana != vista_norm:
                    continue

        if filtros_act.get("entidad_emisora") and str(
            item.get("entidad_emisora") or ""
        ).lower() != str(filtros_act["entidad_emisora"]).strip().lower():
            continue
        if filtros_act.get("servicio") and str(item.get("servicio") or "").lower() != str(
            filtros_act["servicio"]
        ).strip().lower():
            continue
        if filtros_act.get("actividad") and str(item.get("actividad") or "").lower() != str(
            filtros_act["actividad"]
        ).strip().lower():
            continue
        if filtros_act.get("efecto") and str(item.get("efecto") or "").lower() != str(
            filtros_act["efecto"]
        ).strip().lower():
            continue
        if filtros_act.get("estado") and estado_item != str(
            filtros_act["estado"]
        ).strip().lower():
            continue
        if filtros_act.get("corte_mes") and str(item.get("corte_mes") or "") != str(
            filtros_act["corte_mes"]
        ).strip():
            continue
        if filtros_act.get("pestana_destino") and pestana != str(
            filtros_act["pestana_destino"]
        ).strip().lower():
            continue

        busqueda = str(filtros_act.get("busqueda") or "").strip().lower()
        if busqueda:
            texto_busqueda = " ".join(
                [
                    str(item.get("titulo") or ""),
                    str(item.get("objeto") or ""),
                    str(item.get("numero") or ""),
                ]
            ).lower()
            if busqueda not in texto_busqueda:
                continue

        filtrados.append(item)

    descendente = not orden.endswith("_asc")
    filtrados.sort(key=lambda it: _clave_orden(it, orden), reverse=descendente)

    total = len(filtrados)
    total_paginas = max(math.ceil(total / por_pagina_segura), 1) if total > 0 else 1
    pagina_efectiva = min(pagina_segura, total_paginas)
    inicio = (pagina_efectiva - 1) * por_pagina_segura
    fin = inicio + por_pagina_segura

    return {
        "pagina": pagina_efectiva,
        "por_pagina": por_pagina_segura,
        "total": total,
        "total_paginas": total_paginas,
        "items": filtrados[inicio:fin],
    }


def _obtener_ultima_analisis_ia(sb_user: Any, documento_id: str) -> dict[str, Any] | None:
    resp = (
        sb_user.table("analisis_ia")
        .select("*")
        .eq("documento_id", documento_id)
        .eq("etapa", "analisis")
        .order("version", desc=True)
        .limit(1)
        .execute()
    )
    if not resp.data:
        return None
    return dict(resp.data[0])


def _evaluar_advertencias_en_vivo(
    sb_user: Any,
    documento: dict[str, Any],
    registro: dict[str, Any],
) -> list[dict[str, Any]]:
    entidad = str(
        registro.get("entidad_emisora") or documento.get("entidad_emisora") or ""
    )
    tipo_norma = str(registro.get("tipo_norma") or documento.get("tipo_norma") or "")
    numero = str(registro.get("numero") or documento.get("numero") or "N/A")
    candidatos = detectar_duplicado_en_bd(
        sb_user,
        entidad_emisora=entidad,
        tipo_norma=tipo_norma,
        numero=numero,
        excluir_documento_id=str(documento.get("id") or ""),
    )
    fusion = {
        **documento,
        **registro,
        "id": documento.get("id"),
        "url_ubicacion": registro.get("ubicacion_url") or documento.get("url_ubicacion"),
    }
    advertencias = evaluar_calidad_registro(fusion, candidatos_duplicado=candidatos)
    return [adv.model_dump(mode="json") for adv in advertencias]


def obtener_detalle_registro(sb_user: Any, documento_id: str) -> dict[str, Any]:
    """Obtiene el expediente completo de un documento/registro con advertencias en vivo."""
    doc_id = str(documento_id or "").strip()
    if not doc_id:
        raise ValueError("El identificador de documento no puede estar vacío.")

    resp_doc = (
        sb_user.table("documentos").select("*").eq("id", doc_id).limit(1).execute()
    )
    if not resp_doc.data:
        raise ValueError(f"No se encontró el documento '{doc_id}'.")
    documento = dict(resp_doc.data[0])

    resp_reg = (
        sb_user.table("registros")
        .select("*")
        .eq("documento_id", doc_id)
        .limit(1)
        .execute()
    )
    registro = dict(resp_reg.data[0]) if resp_reg.data else {}

    resp_rel = (
        sb_user.table("relaciones_normativas")
        .select("*")
        .eq("origen_documento_id", doc_id)
        .order("created_at", desc=False)
        .execute()
    )
    relaciones = [dict(fila) for fila in (resp_rel.data or [])]

    analisis_ia = _obtener_ultima_analisis_ia(sb_user, doc_id)

    ids_perfiles: set[str] = set()
    for campo in ("persona_a_cargo", "aprobado_por"):
        valor = registro.get(campo)
        if valor:
            ids_perfiles.add(str(valor))
    for rel in relaciones:
        if rel.get("revisada_por"):
            ids_perfiles.add(str(rel["revisada_por"]))
    if documento.get("subido_por"):
        ids_perfiles.add(str(documento["subido_por"]))

    perfiles_mapa: dict[str, dict[str, Any]] = {}
    if ids_perfiles:
        resp_perfiles = (
            sb_user.table("perfiles")
            .select("id, nombre, iniciales, rol, activo")
            .in_("id", sorted(ids_perfiles))
            .execute()
        )
        perfiles_mapa = {
            str(p["id"]): dict(p) for p in (resp_perfiles.data or []) if p.get("id")
        }

    advertencias = _evaluar_advertencias_en_vivo(sb_user, documento, registro)
    relevancia_actual = str(
        registro.get("relevancia")
        or (analisis_ia.get("relevancia") if analisis_ia else "")
        or ""
    ).strip().lower()

    return {
        "registro": registro,
        "documento": documento,
        "relaciones": relaciones,
        "analisis_ia": analisis_ia,
        "perfiles_mapa": perfiles_mapa,
        "advertencias": advertencias,
        "aviso_relevancia_ninguna": relevancia_actual == Relevancia.ninguna.value,
    }


def guardar_edicion_registro(
    sb_user: Any,
    usuario_id: str,
    documento_id: str,
    cambios: dict[str, Any],
) -> dict[str, Any]:
    """Valida, normaliza, audita diferencias y actualiza un registro bajo RLS."""
    doc_id = str(documento_id or "").strip()
    if not doc_id:
        raise ValueError("El identificador de documento no puede estar vacío.")

    resp_doc = (
        sb_user.table("documentos").select("*").eq("id", doc_id).limit(1).execute()
    )
    if not resp_doc.data:
        raise ValueError(f"No se encontró el documento '{doc_id}'.")
    documento = dict(resp_doc.data[0])

    resp_reg = (
        sb_user.table("registros")
        .select("*")
        .eq("documento_id", doc_id)
        .limit(1)
        .execute()
    )
    if not resp_reg.data:
        raise ValueError(f"No existe registro para el documento '{doc_id}'.")
    actual = dict(resp_reg.data[0])

    payload_update: dict[str, Any] = {
        k: v for k, v in cambios.items() if k in _CAMPOS_EDITABLES_REGISTRO
    }

    if "ubicacion_url" in payload_update:
        payload_update["ubicacion_url"] = limpiar_url(payload_update["ubicacion_url"])
    if "urls_ubicacion" in payload_update:
        payload_update["urls_ubicacion"] = _normalizar_lista_urls(
            payload_update["urls_ubicacion"]
        )

    if "highlights" in payload_update:
        hs = _normalizar_highlights_entrada(payload_update["highlights"])
        payload_update["highlights"] = hs.model_dump(mode="json")
        payload_update["highlights_raw"] = hs.a_texto_plano()

    fusionado = {**actual, **payload_update}

    fecha_emision = _parsear_fecha_iso(fusionado.get("fecha_emision"))
    fecha_publicacion = _parsear_fecha_iso(fusionado.get("fecha_publicacion"))
    payload_update["alerta_desfase_fechas"] = calcular_alerta_desfase_fechas(
        fecha_emision,
        fecha_publicacion,
    )

    override_pestana = "pestana_destino" in cambios and cambios["pestana_destino"] is not None
    cambio_clasificacion = any(
        k in payload_update for k in ("servicio", "acto_particular", "tipo_documento")
    )
    if cambio_clasificacion and not override_pestana:
        nueva_pestana = calcular_pestana_destino(
            tipo_documento=str(fusionado.get("tipo_documento") or TipoDocumento.definitivo.value),
            servicio=str(fusionado.get("servicio") or "todos"),
            acto_particular=bool(fusionado.get("acto_particular")),
        )
        payload_update["pestana_destino"] = nueva_pestana.value

    analisis_ia = _obtener_ultima_analisis_ia(sb_user, doc_id)
    diffs: list[dict[str, Any]] = []
    for campo, valor_nuevo in payload_update.items():
        valor_anterior = actual.get(campo)
        if valor_nuevo == valor_anterior:
            continue
        valor_ia = (
            analisis_ia.get(campo)
            if analisis_ia is not None and campo in analisis_ia
            else valor_anterior
        )
        diffs.append(
            {
                "documento_id": doc_id,
                "campo": campo,
                "valor_ia": valor_ia,
                "valor_final": valor_nuevo,
                "usuario_id": str(usuario_id),
            }
        )

    if diffs:
        sb_user.table("registro_ediciones").insert(diffs).execute()

    resp_update = (
        sb_user.table("registros")
        .update(payload_update)
        .eq("documento_id", doc_id)
        .execute()
    )
    registro_actualizado = (
        dict(resp_update.data[0])
        if resp_update.data
        else {**actual, **payload_update}
    )

    advertencias = _evaluar_advertencias_en_vivo(
        sb_user,
        documento,
        registro_actualizado,
    )
    return {
        "registro": registro_actualizado,
        "advertencias": advertencias,
        "campos_editados": [d["campo"] for d in diffs],
    }


def cambiar_estado_registro(
    sb_user: Any,
    usuario_id: str,
    documento_id: str,
    nuevo_estado: str,
) -> dict[str, Any]:
    """Valida y ejecuta una transición de estado en `documentos` y metadatos en `registros`."""
    doc_id = str(documento_id or "").strip()
    destino = str(nuevo_estado or "").strip().lower()
    if not doc_id:
        raise ValueError("El identificador de documento no puede estar vacío.")

    resp_doc = (
        sb_user.table("documentos")
        .select("id, estado")
        .eq("id", doc_id)
        .limit(1)
        .execute()
    )
    if not resp_doc.data:
        raise ValueError(f"No se encontró el documento '{doc_id}'.")

    estado_actual = str(resp_doc.data[0].get("estado") or "").strip().lower()
    permitidos = _TRANSICIONES_VALIDAS.get(estado_actual, frozenset())
    if destino not in permitidos:
        raise ValueError(
            f"Transición de estado no permitida: '{estado_actual}' -> '{destino}'."
        )

    sb_user.table("documentos").update({"estado": destino}).eq("id", doc_id).execute()

    registro_actualizado: dict[str, Any] | None = None
    if destino == EstadoDocumento.aprobado.value:
        resp_reg = (
            sb_user.table("registros")
            .select("documento_id, persona_a_cargo")
            .eq("documento_id", doc_id)
            .limit(1)
            .execute()
        )
        if resp_reg.data:
            payload_reg: dict[str, Any] = {
                "aprobado_por": str(usuario_id),
                "aprobado_at": datetime.now(UTC).isoformat(),
            }
            if not resp_reg.data[0].get("persona_a_cargo"):
                payload_reg["persona_a_cargo"] = str(usuario_id)
            resp_upd = (
                sb_user.table("registros")
                .update(payload_reg)
                .eq("documento_id", doc_id)
                .execute()
            )
            registro_actualizado = dict(resp_upd.data[0]) if resp_upd.data else payload_reg
    elif estado_actual == EstadoDocumento.aprobado.value:
        resp_upd = (
            sb_user.table("registros")
            .update({"aprobado_por": None, "aprobado_at": None})
            .eq("documento_id", doc_id)
            .execute()
        )
        registro_actualizado = (
            dict(resp_upd.data[0])
            if resp_upd.data
            else {"aprobado_por": None, "aprobado_at": None}
        )

    return {
        "documento_id": doc_id,
        "estado_anterior": estado_actual,
        "estado_nuevo": destino,
        "registro": registro_actualizado,
    }


def gestionar_relacion_normativa(
    sb_user: Any,
    usuario_id: str,
    accion: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Ejecuta acciones `confirmar`, `editar`, `crear` o `eliminar` en `relaciones_normativas`."""
    accion_norm = str(accion or "").strip().lower()
    uid = str(usuario_id)

    if accion_norm == "confirmar":
        rel_id = str(payload.get("id") or "").strip()
        if not rel_id:
            raise ValueError("Se requiere 'id' para confirmar una relación normativa.")
        resp = (
            sb_user.table("relaciones_normativas")
            .update({"revisada": True, "revisada_por": uid})
            .eq("id", rel_id)
            .execute()
        )
        return {
            "accion": "confirmar",
            "relacion": dict(resp.data[0]) if resp.data else {"id": rel_id, "revisada": True},
        }

    if accion_norm == "eliminar":
        rel_id = str(payload.get("id") or "").strip()
        if not rel_id:
            raise ValueError("Se requiere 'id' para eliminar una relación normativa.")
        sb_user.table("relaciones_normativas").delete().eq("id", rel_id).execute()
        return {"accion": "eliminar", "id": rel_id}

    if accion_norm in {"crear", "editar"}:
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
        destino_clave = (
            normalizar_destino_clave(destino_clave_raw or destino_texto)
            or (destino_clave_raw or None)
        )
        campo_fuente = normalizar_campo_fuente(
            str(payload.get("campo_fuente") or "Manual")
        )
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
            origen_doc_id = str(payload.get("origen_documento_id") or "").strip() or None
            origen_pl_id = str(payload.get("origen_proyecto_ley_id") or "").strip() or None
            if not origen_doc_id and not origen_pl_id:
                raise ValueError(
                    "Se requiere 'origen_documento_id' o 'origen_proyecto_ley_id' para crear."
                )
            datos["origen_documento_id"] = origen_doc_id
            datos["origen_proyecto_ley_id"] = origen_pl_id
            datos["detectada_auto"] = False
            resp = sb_user.table("relaciones_normativas").insert(datos).execute()
            return {
                "accion": "crear",
                "relacion": dict(resp.data[0]) if resp.data else datos,
            }

        rel_id = str(payload.get("id") or "").strip()
        if not rel_id:
            raise ValueError("Se requiere 'id' para editar una relación normativa.")
        resp = (
            sb_user.table("relaciones_normativas")
            .update(datos)
            .eq("id", rel_id)
            .execute()
        )
        return {
            "accion": "editar",
            "relacion": dict(resp.data[0]) if resp.data else {"id": rel_id, **datos},
        }

    raise ValueError(f"Acción de relación normativa no soportada: {accion!r}.")


def reanalizar_desde_ui(
    documento_id: str,
    *,
    sb_pipeline: Any | None = None,
    cliente_ia: Any | None = None,
    croma: Any | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Ejecuta el re-análisis del documento usando credenciales de pipeline dentro del núcleo."""
    doc_id = str(documento_id or "").strip()
    if not doc_id:
        raise ValueError("El identificador de documento no puede estar vacío.")

    cfg = settings or cargar_configuracion()
    sb = sb_pipeline if sb_pipeline is not None else crear_cliente_supabase_pipeline(cfg)

    croma_cliente: Any = croma
    cerrar_croma = False
    if croma_cliente is None and cfg.croma_api_key is not None:
        croma_key = cfg.croma_api_key.get_secret_value().strip()
        if croma_key:
            croma_cliente = CromaClient(api_key=croma_key)
            cerrar_croma = True

    try:
        analisis = analisis_mod.reanalizar_documento(
            doc_id,
            sb_client=sb,
            cliente_ia=cliente_ia,
            settings=cfg,
            croma=croma_cliente,
        )
    finally:
        if cerrar_croma and croma_cliente is not None and hasattr(croma_cliente, "close"):
            croma_cliente.close()

    return {
        "documento_id": doc_id,
        "titulo": analisis.titulo,
        "relevancia": analisis.relevancia.value,
        "pestana_destino": analisis.pestana_destino.value,
        "efecto": analisis.efecto.value,
        "servicio": analisis.servicio.value,
        "actividad": analisis.actividad.value,
        "total_relaciones": len(analisis.relaciones),
    }


# ---------------------------------------------------------------------------
# Paso 5B: Helpers compuestos, trazabilidad, descartados, fuentes, carga manual y admin
# ---------------------------------------------------------------------------

_TIPOS_CAMBIO_TRAMITE: frozenset[str] = frozenset(
    {"modifica", "adiciona", "deroga", "subroga", "sustituye"}
)
_CATEGORIAS_DESCARTE_ORDEN: tuple[str, ...] = tuple(c.value for c in CategoriaExclusion)
_EXTENSIONES_SUBIDA_PERMITIDAS: frozenset[str] = frozenset({".pdf", ".docx"})
_MAX_BYTES_SUBIDA = 50 * 1024 * 1024
_LIMITE_CREDITOS_CROMA = 1500
_UMBRAL_ALERTA_CROMA = 200
_BUCKET_DOCUMENTOS_SUBIDOS = "documentos-subidos"
_DISPARADORES_BLOQUEANTES: frozenset[str] = frozenset({"cron_programado", "manual_boton"})
_ROLES_VALIDOS: frozenset[str] = frozenset({"analista", "director", "admin"})
_CAMPOS_PERFIL_ADMIN: frozenset[str] = frozenset({"rol", "activo", "nombre", "iniciales"})


def _parsear_datetime_utc(valor: Any) -> datetime | None:
    if isinstance(valor, datetime):
        return valor.astimezone(UTC) if valor.tzinfo else valor.replace(tzinfo=UTC)
    if isinstance(valor, str) and valor.strip():
        try:
            dt = datetime.fromisoformat(valor.strip().replace("Z", "+00:00"))
            return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


def _sanitizar_nombre_archivo(nombre: str) -> str:
    base = Path(str(nombre or "").strip()).name
    seguro = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return seguro or "documento"


def _formatear_radicado_pl(pl: dict[str, Any]) -> str:
    cam = str(pl.get("numero_camara") or "").strip()
    sen = str(pl.get("numero_senado") or "").strip()
    cam_ok = cam if cam and cam.upper() != "N/A" else ""
    sen_ok = sen if sen and sen.upper() != "N/A" else ""
    if cam_ok and sen_ok:
        return f"Cám. {cam_ok} / Sen. {sen_ok}"
    return cam_ok or sen_ok or "N/A"


def _generar_iniciales(nombre: str) -> str:
    partes = [p for p in str(nombre or "").strip().split() if p]
    if not partes:
        return "US"
    if len(partes) == 1:
        return partes[0][:2].upper()
    return f"{partes[0][0]}{partes[1][0]}".upper()


def cambiar_estado_y_obtener_detalle(
    sb_user: Any,
    usuario_id: str,
    documento_id: str,
    nuevo_estado: str,
) -> dict[str, Any]:
    """Ejecuta una transición de estado y retorna el expediente actualizado en una sola llamada."""
    transicion = cambiar_estado_registro(sb_user, usuario_id, documento_id, nuevo_estado)
    detalle = obtener_detalle_registro(sb_user, documento_id)
    return {"transicion": transicion, "detalle": detalle}


def gestionar_relacion_y_obtener_detalle(
    sb_user: Any,
    usuario_id: str,
    documento_id: str,
    accion: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Gestiona una relación normativa y retorna el expediente actualizado en una sola llamada."""
    resultado = gestionar_relacion_normativa(sb_user, usuario_id, accion, payload)
    detalle = obtener_detalle_registro(sb_user, documento_id)
    return {"resultado": resultado, "detalle": detalle}


def obtener_datos_trazabilidad(
    sb_user: Any,
    *,
    tipo_relacion: str | None = None,
    alcance: str = "todos",
    busqueda: str | None = None,
) -> dict[str, Any]:
    """Consulta en lote relaciones normativas, orígenes y pendientes de trazabilidad (T109)."""
    resp_rels = sb_user.table("relaciones_normativas").select("*").execute()
    resp_regs = (
        sb_user.table("registros")
        .select("documento_id, tipo_documento, titulo, numero, entidad_emisora")
        .execute()
    )
    resp_docs = (
        sb_user.table("documentos")
        .select("id, estado, tipo_norma, entidad_emisora, numero, epigrafe")
        .execute()
    )
    resp_pls = (
        sb_user.table("proyectos_ley")
        .select(
            "id, titulo_boletin, tema, objeto, numero_camara, numero_senado, estado_revision"
        )
        .execute()
    )
    resp_pend = sb_user.table("v_trazabilidad_pendientes").select("*").execute()

    docs_mapa: dict[str, dict[str, Any]] = {
        str(d["id"]): dict(d) for d in (resp_docs.data or []) if d.get("id") is not None
    }
    regs_mapa: dict[str, dict[str, Any]] = {
        str(r["documento_id"]): dict(r)
        for r in (resp_regs.data or [])
        if r.get("documento_id") is not None
    }
    pls_mapa: dict[str, dict[str, Any]] = {
        str(p["id"]): dict(p) for p in (resp_pls.data or []) if p.get("id") is not None
    }

    enriquecidas: list[dict[str, Any]] = []
    for rel in resp_rels.data or []:
        origen_doc_id = (
            str(rel["origen_documento_id"])
            if rel.get("origen_documento_id") is not None
            else None
        )
        origen_pl_id = (
            str(rel["origen_proyecto_ley_id"])
            if rel.get("origen_proyecto_ley_id") is not None
            else None
        )

        if origen_doc_id is not None:
            doc = docs_mapa.get(origen_doc_id, {})
            reg = regs_mapa.get(origen_doc_id, {})
            origen_titulo = str(reg.get("titulo") or doc.get("epigrafe") or origen_doc_id)
            origen_numero = str(reg.get("numero") or doc.get("numero") or "N/A")
            origen_entidad = str(reg.get("entidad_emisora") or doc.get("entidad_emisora") or "")
            origen_tipo_documento = str(reg.get("tipo_documento") or "definitivo").lower()
            origen_estado = str(doc.get("estado") or "").lower()
        else:
            pl = pls_mapa.get(origen_pl_id or "", {})
            origen_titulo = str(
                pl.get("titulo_boletin")
                or pl.get("tema")
                or pl.get("objeto")
                or origen_pl_id
                or ""
            )
            origen_numero = _formatear_radicado_pl(pl)
            origen_entidad = "cr"
            origen_tipo_documento = "proyecto_ley"
            origen_estado = str(pl.get("estado_revision") or "").lower()

        tipo_rel = str(rel.get("tipo_relacion") or "").strip().lower()
        enriquecidas.append(
            {
                "id": str(rel.get("id") or ""),
                "tipo_relacion": tipo_rel,
                "origen_documento_id": origen_doc_id,
                "origen_proyecto_ley_id": origen_pl_id,
                "origen_titulo": origen_titulo,
                "origen_numero": origen_numero,
                "origen_entidad": origen_entidad,
                "origen_tipo_documento": origen_tipo_documento,
                "origen_estado": origen_estado,
                "destino_texto": str(rel.get("destino_texto") or ""),
                "destino_clave": rel.get("destino_clave"),
                "destino_documento_id": rel.get("destino_documento_id"),
                "detalle": rel.get("detalle"),
                "campo_fuente": rel.get("campo_fuente"),
                "evidencia": str(rel.get("evidencia") or ""),
                "detectada_auto": bool(rel.get("detectada_auto")),
                "revisada": bool(rel.get("revisada")),
            }
        )

    pendientes_documentar = [dict(p) for p in (resp_pend.data or [])]
    cambios_en_tramite = [
        r
        for r in enriquecidas
        if r["origen_tipo_documento"] in {"proyecto", "proyecto_ley"}
        and r["tipo_relacion"] in _TIPOS_CAMBIO_TRAMITE
    ]

    tipo_filtro = str(tipo_relacion or "").strip().lower()
    alcance_norm = str(alcance or "todos").strip().lower()
    busqueda_norm = str(busqueda or "").strip().lower()

    filtradas: list[dict[str, Any]] = []
    for r in enriquecidas:
        if tipo_filtro and tipo_filtro != "todos" and r["tipo_relacion"] != tipo_filtro:
            continue
        if alcance_norm == "definitivas" and r["origen_tipo_documento"] != "definitivo":
            continue
        if alcance_norm == "proyectos" and r["origen_tipo_documento"] not in {
            "proyecto",
            "proyecto_ley",
        }:
            continue
        if busqueda_norm:
            texto = " ".join(
                [
                    r["origen_titulo"],
                    r["origen_numero"],
                    r["destino_texto"],
                    str(r["destino_clave"] or ""),
                    r["evidencia"],
                    str(r["detalle"] or ""),
                ]
            ).lower()
            if busqueda_norm not in texto:
                continue
        filtradas.append(r)

    grupos_mapa: dict[str, dict[str, Any]] = {}
    for r in filtradas:
        clave = str(r.get("destino_clave") or r.get("destino_texto") or "").strip()
        if not clave:
            continue
        if clave not in grupos_mapa:
            grupos_mapa[clave] = {
                "destino_clave": clave,
                "destino_texto": r["destino_texto"],
                "enlaces": [],
            }
        grupos_mapa[clave]["enlaces"].append(r)

    grupos_destino = sorted(
        grupos_mapa.values(),
        key=lambda g: len(g["enlaces"]),
        reverse=True,
    )

    return {
        "metricas": {
            "total_relaciones": len(enriquecidas),
            "pendientes_revisar": sum(1 for r in enriquecidas if not r["revisada"]),
            "cambios_en_tramite": len(cambios_en_tramite),
            "pendientes_documentar": len(pendientes_documentar),
        },
        "relaciones": filtradas,
        "cambios_en_tramite": cambios_en_tramite,
        "pendientes_documentar": pendientes_documentar,
        "grupos_destino": grupos_destino,
    }


def listar_descartados(
    sb_user: Any,
    *,
    categoria: str | None = None,
    busqueda: str | None = None,
    pagina: int = 1,
    por_pagina: int = 20,
) -> dict[str, Any]:
    """Lista documentos descartados con conteo por categoría y paginación en servidor (T051)."""
    resp = (
        sb_user.table("documentos")
        .select("*")
        .eq("estado", EstadoDocumento.descartado.value)
        .execute()
    )
    todos = [dict(d) for d in (resp.data or [])]

    conteo_por_categoria: dict[str, int] = {cat: 0 for cat in _CATEGORIAS_DESCARTE_ORDEN}
    for doc in todos:
        cat = str(
            doc.get("categoria_exclusion") or doc.get("descarte_categoria") or ""
        ).strip().lower()
        if cat:
            conteo_por_categoria[cat] = conteo_por_categoria.get(cat, 0) + 1

    cat_filtro = str(categoria or "").strip().lower()
    busq_norm = str(busqueda or "").strip().lower()

    filtrados: list[dict[str, Any]] = []
    for doc in todos:
        cat_doc = str(
            doc.get("categoria_exclusion") or doc.get("descarte_categoria") or ""
        ).strip().lower()
        motivo_doc = str(
            doc.get("motivo_exclusion") or doc.get("descarte_motivo") or ""
        ).strip()
        if cat_filtro and cat_filtro != "todas" and cat_doc != cat_filtro:
            continue
        if busq_norm:
            texto = " ".join(
                [
                    str(doc.get("epigrafe") or ""),
                    str(doc.get("numero") or ""),
                    str(doc.get("entidad_emisora") or ""),
                    motivo_doc,
                ]
            ).lower()
            if busq_norm not in texto:
                continue
        item = dict(doc)
        item.setdefault("categoria_exclusion", cat_doc or None)
        item.setdefault("motivo_exclusion", motivo_doc or None)
        filtrados.append(item)

    filtrados.sort(
        key=lambda d: str(d.get("fecha_publicacion") or d.get("updated_at") or ""),
        reverse=True,
    )

    pagina_segura = max(int(pagina), 1)
    por_pagina_segura = max(min(int(por_pagina), 200), 1)
    total = len(filtrados)
    total_paginas = max(math.ceil(total / por_pagina_segura), 1) if total > 0 else 1
    pagina_efectiva = min(pagina_segura, total_paginas)
    inicio = (pagina_efectiva - 1) * por_pagina_segura
    fin = inicio + por_pagina_segura

    return {
        "pagina": pagina_efectiva,
        "por_pagina": por_pagina_segura,
        "total": total,
        "total_paginas": total_paginas,
        "items": filtrados[inicio:fin],
        "conteo_por_categoria": conteo_por_categoria,
    }


def restaurar_descartado(
    sb_user: Any,
    documento_id: str,
    *,
    sb_pipeline: Any | None = None,
    cliente_ia: Any | None = None,
    croma: Any | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Restaura un documento descartado a `pendiente_revision` y analiza si no tiene registro."""
    doc_id = str(documento_id or "").strip()
    if not doc_id:
        raise ValueError("El identificador de documento no puede estar vacío.")

    resp_doc = (
        sb_user.table("documentos")
        .select("id, estado")
        .eq("id", doc_id)
        .limit(1)
        .execute()
    )
    if not resp_doc.data:
        raise ValueError(f"El documento '{doc_id}' no existe.")

    estado_actual = str(resp_doc.data[0].get("estado") or "").strip().lower()
    if estado_actual != EstadoDocumento.descartado.value:
        raise ValueError(
            f"Solo se pueden restaurar documentos en estado 'descartado' "
            f"(actual: '{estado_actual}')."
        )

    sb_user.table("documentos").update(
        {"estado": EstadoDocumento.pendiente_revision.value}
    ).eq("id", doc_id).execute()

    resp_reg = (
        sb_user.table("registros")
        .select("documento_id")
        .eq("documento_id", doc_id)
        .limit(1)
        .execute()
    )
    if resp_reg.data:
        return {
            "documento_id": doc_id,
            "estado_nuevo": EstadoDocumento.pendiente_revision.value,
            "analisis_ejecutado": False,
            "aviso_ia": None,
        }

    aviso_ia: str | None = None
    analisis_ejecutado = False
    try:
        reanalizar_desde_ui(
            doc_id,
            sb_pipeline=sb_pipeline,
            cliente_ia=cliente_ia,
            croma=croma,
            settings=settings,
        )
        analisis_ejecutado = True
    except Exception as exc:
        aviso_ia = f"Documento restaurado, pero no se pudo completar el análisis IA: {exc}"

    return {
        "documento_id": doc_id,
        "estado_nuevo": EstadoDocumento.pendiente_revision.value,
        "analisis_ejecutado": analisis_ejecutado,
        "aviso_ia": aviso_ia,
    }


def obtener_salud_fuentes(
    sb_user: Any,
    *,
    dias_sin_corrida_alerta: int = 8,
) -> dict[str, Any]:
    """Obtiene estado de fuentes, últimas corridas, cuota Croma y alertas de inactividad (T052)."""
    resp_fuentes = sb_user.table("fuentes").select("*").execute()
    resp_runs = (
        sb_user.table("runs")
        .select("*")
        .order("inicio", desc=True)
        .limit(30)
        .execute()
    )

    fuentes = [dict(f) for f in (resp_fuentes.data or [])]
    runs = [dict(r) for r in (resp_runs.data or [])]

    remaining: int | None = None
    reset_val: str | None = None
    for run in runs:
        detalle = run.get("detalle")
        if not isinstance(detalle, dict):
            continue
        raw_rem = detalle.get("croma_rate_limit_remaining")
        if raw_rem is not None:
            try:
                remaining = int(raw_rem)
            except (TypeError, ValueError):
                remaining = None
            raw_reset = detalle.get("croma_rate_limit_reset")
            reset_val = str(raw_reset) if raw_reset is not None else None
            break

    porcentaje = (
        round((remaining / _LIMITE_CREDITOS_CROMA) * 100, 2)
        if remaining is not None
        else 0.0
    )
    croma_info: dict[str, Any] = {
        "remaining": remaining,
        "restante": remaining,
        "limit": _LIMITE_CREDITOS_CROMA,
        "reset": reset_val,
        "alerta_cuota_baja": remaining is not None and remaining < _UMBRAL_ALERTA_CROMA,
        "porcentaje": porcentaje,
    }

    corrida_en_curso: dict[str, Any] | None = None
    for run in runs:
        if (
            str(run.get("estado") or "").lower() == "en_curso"
            and str(run.get("disparador") or "").lower() in _DISPARADORES_BLOQUEANTES
        ):
            corrida_en_curso = run
            break

    ultimo_ok_por_fuente: dict[str, datetime] = {}
    for run in runs:
        if str(run.get("estado") or "").lower() not in {"ok", "parcial"}:
            continue
        fid = str(run.get("fuente_id") or "").strip()
        if not fid:
            continue
        dt_run = _parsear_datetime_utc(run.get("fin") or run.get("inicio"))
        if dt_run is not None and (
            fid not in ultimo_ok_por_fuente or dt_run > ultimo_ok_por_fuente[fid]
        ):
            ultimo_ok_por_fuente[fid] = dt_run

    ahora = datetime.now(UTC)
    alertas_inactividad: list[dict[str, Any]] = []
    for fuente in fuentes:
        if fuente.get("activa") is not True:
            continue
        fid = str(fuente.get("id") or "")
        ultimo_ok_dt = _parsear_datetime_utc(fuente.get("ultimo_ok_at"))
        if ultimo_ok_dt is None:
            ultimo_ok_dt = ultimo_ok_por_fuente.get(fid)

        if ultimo_ok_dt is None:
            alertas_inactividad.append(
                {
                    "fuente_id": fid,
                    "nombre": str(fuente.get("nombre") or fid),
                    "ultimo_ok_at": None,
                    "dias_inactiva": None,
                }
            )
            continue

        dias = (ahora - ultimo_ok_dt).days
        if dias >= dias_sin_corrida_alerta:
            alertas_inactividad.append(
                {
                    "fuente_id": fid,
                    "nombre": str(fuente.get("nombre") or fid),
                    "ultimo_ok_at": ultimo_ok_dt.isoformat(),
                    "dias_inactiva": dias,
                }
            )

    return {
        "fuentes": fuentes,
        "runs": runs,
        "croma": croma_info,
        "corrida_en_curso": corrida_en_curso,
        "alertas_inactividad": alertas_inactividad,
    }


def _emitir_progreso_servicio(
    on_progress: Callable[[dict[str, Any]], None] | None,
    evento: dict[str, Any],
) -> None:
    if on_progress is None:
        return
    try:
        on_progress(evento)
    except Exception:  # noqa: BLE001
        return


def disparar_ingesta_y_proceso_manual(
    grupo_fuente: str | None = None,
    *,
    desde: date | None = None,
    limite_proceso: int = 20,
    sb_pipeline: Any | None = None,
    croma: Any | None = None,
    cliente_ia: Any | None = None,
    settings: Settings | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Dispara ingesta y procesamiento manual respetando bloqueo y restricción de Actions."""
    cfg = settings or cargar_configuracion()
    sb = sb_pipeline if sb_pipeline is not None else crear_cliente_supabase_pipeline(cfg)

    if grupo_fuente is not None and grupo_fuente.strip():
        grupo_norm = grupo_fuente.strip()
        resp_fuentes = sb.table("fuentes").select("*").execute()
        coincidentes = [
            f
            for f in (resp_fuentes.data or [])
            if str(f.get("grupo") or "") == grupo_norm
            or str(f.get("id") or "") == grupo_norm
        ]
        if any(bool(f.get("requiere_actions")) for f in coincidentes):
            raise ValueError(
                f"La fuente '{grupo_norm}' requiere Playwright/JS y solo debe ejecutarse "
                "en GitHub Actions (workflow_dispatch)."
            )

    res_ingesta = ejecutar_ingesta(
        desde=desde,
        grupo_fuente=grupo_fuente,
        disparador="manual_boton",
        client=sb,
        croma=croma,
        on_progress=on_progress,
    )
    res_proceso = procesar_documentos_nuevos(
        limite=limite_proceso,
        client=sb,
        cliente_ia=cliente_ia,
        croma=croma,
        settings=cfg,
        on_progress=on_progress,
    )

    run_id = res_ingesta.get("run_id")
    if run_id:
        try:
            detalle_actual = dict(res_ingesta.get("detalle") or {})
            detalle_actual["proceso_ia"] = {
                "procesados": int(res_proceso.get("procesados") or 0),
                "pendientes_revision": int(res_proceso.get("pendientes_revision") or 0),
                "descartados": int(res_proceso.get("descartados") or 0),
                "costo_usd": float(res_proceso.get("costo_usd") or 0.0),
            }
            (
                sb.table("runs")
                .update(
                    {
                        "descartados": int(res_proceso.get("descartados") or 0),
                        "errores": int(res_ingesta.get("errores") or 0)
                        + int(res_proceso.get("errores") or 0),
                        "detalle": detalle_actual,
                    }
                )
                .eq("id", str(run_id))
                .execute()
            )
        except Exception:  # noqa: BLE001
            pass

    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "cierre",
            "porcentaje": 94,
            "mensaje": "Actualizando salud de fuentes y tabla de corridas...",
        },
    )
    return {"ingesta": res_ingesta, "proceso": res_proceso}


def procesar_documento_subido(
    usuario_id: str,
    archivo_bytes: bytes,
    archivo_nombre: str,
    metadata: dict[str, Any] | None = None,
    *,
    sb_pipeline: Any | None = None,
    cliente_ia: Any | None = None,
    settings: Settings | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Procesa un archivo PDF o DOCX subido manualmente sin bloquear el scraping (T053)."""
    ext = Path(str(archivo_nombre or "").strip()).suffix.lower()
    if ext not in _EXTENSIONES_SUBIDA_PERMITIDAS:
        raise ValueError(
            f"Extensión '{ext or '(sin extensión)'}' no soportada. "
            "Solo se permiten archivos .pdf o .docx."
        )
    if not archivo_bytes:
        raise ValueError("El archivo subido está vacío.")
    if len(archivo_bytes) > _MAX_BYTES_SUBIDA:
        raise ValueError("El archivo supera el tamaño máximo permitido de 50 MB.")

    cfg = settings or cargar_configuracion()
    sb = sb_pipeline if sb_pipeline is not None else crear_cliente_supabase_pipeline(cfg)
    meta = metadata or {}

    contenido_hash = calcular_hash_contenido(archivo_bytes)
    entidad = str(meta.get("entidad_emisora") or "otro").strip().lower()
    tipo_norma = str(meta.get("tipo_norma") or "otro").strip().lower()
    tipo_documento = str(
        meta.get("tipo_documento") or TipoDocumento.definitivo.value
    ).strip().lower()
    numero_raw = str(meta.get("numero") or "N/A").strip() or "N/A"
    epigrafe = str(meta.get("epigrafe") or Path(archivo_nombre).stem).strip()
    url_ubicacion = limpiar_url(meta.get("url_ubicacion"))
    fecha_emision = _parsear_fecha_iso(meta.get("fecha_emision"))
    fecha_publicacion = _parsear_fecha_iso(meta.get("fecha_publicacion"))
    anio_ref = (fecha_emision or fecha_publicacion or date.today()).year

    clave_dedupe = calcular_clave_dedupe(
        fuente_id="manual",
        tipo_norma=tipo_norma,
        numero=numero_raw,
        anio=anio_ref,
        url_o_epigrafe=url_ubicacion or epigrafe,
    )

    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "carga",
            "porcentaje": 25,
            "mensaje": "Verificando duplicados en base de datos...",
        },
    )
    resp_docs = (
        sb.table("documentos")
        .select(
            "id, clave_dedupe, contenido_hash, "
            "entidad_emisora, tipo_norma, numero"
        )
        .execute()
    )
    docs_existentes = list(resp_docs.data or [])

    aviso_duplicado: str | None = None
    clave_ya_existe = False
    for doc_ex in docs_existentes:
        hash_ex = doc_ex.get("contenido_hash")
        if str(doc_ex.get("clave_dedupe") or "") == clave_dedupe:
            clave_ya_existe = True
            aviso_duplicado = (
                f"Posible duplicado por clave normativa con documento '{doc_ex.get('id')}'."
            )
            break
        if hash_ex and str(hash_ex) == contenido_hash:
            aviso_duplicado = (
                f"Posible duplicado por contenido idéntico con documento '{doc_ex.get('id')}'."
            )
            break

    if aviso_duplicado is None and normalizar_numero(numero_raw) != "N/A":
        candidatos = detectar_duplicado_en_bd(
            sb,
            entidad_emisora=entidad,
            tipo_norma=tipo_norma,
            numero=numero_raw,
        )
        if candidatos:
            aviso_duplicado = (
                "Posible duplicado por entidad/tipo/número con documento "
                f"'{candidatos[0].get('id')}'."
            )

    clave_insert = (
        f"manual|{tipo_norma}|NA|{contenido_hash[:12]}"
        if clave_ya_existe
        else clave_dedupe
    )

    nombre_seguro = _sanitizar_nombre_archivo(archivo_nombre)
    storage_path = f"{date.today().strftime('%Y-%m')}/{uuid4()}_{nombre_seguro}"
    mime_type = (
        "application/pdf"
        if ext == ".pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "carga",
            "porcentaje": 40,
            "mensaje": "Subiendo archivo a almacenamiento privado...",
        },
    )
    sb.storage.from_(_BUCKET_DOCUMENTOS_SUBIDOS).upload(
        storage_path,
        archivo_bytes,
        {"content-type": mime_type},
    )
    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "carga",
            "porcentaje": 46,
            "mensaje": "Archivo almacenado. Registrando documento...",
            "hito": "Archivo subido a almacenamiento privado",
            "estado_hito": "ok",
        },
    )

    numero_norm_calc = normalizar_numero(numero_raw)
    numero_norm_doc = numero_norm_calc.lower() if numero_norm_calc != "N/A" else "na"

    payload_doc: dict[str, Any] = {
        "fuente_id": None,
        "origen_captura": "documento_subido",
        "clave_dedupe": clave_insert,
        "entidad_emisora": entidad,
        "tipo_norma": tipo_norma,
        "tipo_documento": tipo_documento,
        "numero": numero_raw,
        "numero_norm": numero_norm_doc,
        "epigrafe": epigrafe,
        "url_ubicacion": url_ubicacion,
        "fecha_emision": fecha_emision.isoformat() if fecha_emision else None,
        "fecha_publicacion": fecha_publicacion.isoformat() if fecha_publicacion else None,
        "alerta_desfase_fechas": calcular_alerta_desfase_fechas(
            fecha_emision, fecha_publicacion
        ),
        "archivo_storage_path": storage_path,
        "archivo_nombre": nombre_seguro,
        "subido_por": str(usuario_id),
        "contenido_hash": contenido_hash,
        "estado": EstadoDocumento.nuevo.value,
    }
    resp_insert = sb.table("documentos").insert(payload_doc).execute()
    doc_creado = dict(resp_insert.data[0]) if resp_insert.data else payload_doc
    doc_id = str(doc_creado.get("id") or "")

    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "carga",
            "porcentaje": 52,
            "mensaje": "Extrayendo contenido del documento...",
        },
    )
    texto_doc: str | None = None
    adjuntos_doc: list[tuple[bytes, str]] | None = None
    if ext == ".pdf":
        adjuntos_doc = [(archivo_bytes, "application/pdf")]
    else:
        try:
            texto_doc = leer_docx_bytes(archivo_bytes)
        except Exception:
            texto_doc = None

    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "carga",
            "porcentaje": 65,
            "mensaje": "Ejecutando triage inicial con IA...",
        },
    )
    triage = triage_mod.ejecutar_triage_documento(
        doc_creado,
        sb_client=sb,
        cliente_ia=cliente_ia,
        settings=cfg,
        texto=texto_doc,
        adjuntos=adjuntos_doc,
    )
    if triage.decision == TriageDecision.excluir:
        categoria = triage.categoria or CategoriaExclusion.fuera_de_alcance
        persistir_descarte(
            sb,
            doc_id,
            categoria=categoria,
            motivo=triage.motivo,
        )
        _emitir_progreso_servicio(
            on_progress,
            {
                "fase": "carga",
                "porcentaje": 96,
                "mensaje": f"Documento descartado por triage ({categoria.value}).",
                "hito": f"Descartado por triage ({categoria.value})",
                "estado_hito": "aviso",
            },
        )
        return {
            "documento_id": doc_id,
            "estado": EstadoDocumento.descartado.value,
            "archivo_storage_path": storage_path,
            "aviso_duplicado": aviso_duplicado,
            "descartado": True,
            "descarte_motivo": triage.motivo,
            "titulo": None,
        }

    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "carga",
            "porcentaje": 78,
            "mensaje": "Analizando contenido jurídico con Gemini...",
            "hito": "Triage superado; iniciando análisis jurídico",
            "estado_hito": "ok",
        },
    )
    analisis = analisis_mod.reanalizar_documento(
        doc_id,
        sb_client=sb,
        cliente_ia=cliente_ia,
        settings=cfg,
    )
    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "carga",
            "porcentaje": 92,
            "mensaje": "Guardando registro y relaciones normativas...",
        },
    )
    _emitir_progreso_servicio(
        on_progress,
        {
            "fase": "carga",
            "porcentaje": 100,
            "mensaje": "Análisis completado y listo para revisión.",
            "hito": "Análisis completado y listo para revisión",
            "estado_hito": "ok",
        },
    )
    return {
        "documento_id": doc_id,
        "estado": EstadoDocumento.pendiente_revision.value,
        "archivo_storage_path": storage_path,
        "aviso_duplicado": aviso_duplicado,
        "descartado": False,
        "descarte_motivo": None,
        "titulo": analisis.titulo,
    }


def _verificar_es_admin(sb_user: Any, solicitante_id: str) -> dict[str, Any]:
    perfil = obtener_perfil_usuario(sb_user, solicitante_id)
    if str(perfil.get("rol") or "").strip().lower() != "admin":
        raise PermissionError("Esta operación requiere rol de administrador.")
    return perfil


def listar_usuarios_admin(
    sb_user: Any,
    *,
    solicitante_id: str,
) -> list[dict[str, Any]]:
    """Lista todos los perfiles de usuario (solo admin)."""
    _verificar_es_admin(sb_user, solicitante_id)
    resp = sb_user.table("perfiles").select("*").order("nombre", desc=False).execute()
    return [dict(p) for p in (resp.data or [])]


def actualizar_perfil_admin(
    sb_user: Any,
    perfil_id: str,
    cambios: dict[str, Any] | None = None,
    *,
    solicitante_id: str,
    rol: str | None = None,
    activo: bool | None = None,
    nombre: str | None = None,
    iniciales: str | None = None,
) -> dict[str, Any]:
    """Actualiza rol, estado activo, nombre o iniciales de un perfil (solo admin)."""
    _verificar_es_admin(sb_user, solicitante_id)
    pid = str(perfil_id or "").strip()
    if not pid:
        raise ValueError("El identificador del perfil no puede estar vacío.")

    payload: dict[str, Any] = {}
    if isinstance(cambios, dict):
        for k, v in cambios.items():
            if k in _CAMPOS_PERFIL_ADMIN:
                payload[k] = v
    if rol is not None:
        payload["rol"] = rol
    if activo is not None:
        payload["activo"] = activo
    if nombre is not None:
        payload["nombre"] = nombre
    if iniciales is not None:
        payload["iniciales"] = iniciales

    if "rol" in payload:
        rol_norm = str(payload["rol"]).strip().lower()
        if rol_norm not in _ROLES_VALIDOS:
            raise ValueError(f"Rol no válido: {rol_norm!r}.")
        payload["rol"] = rol_norm
    if not payload:
        raise ValueError("No se indicaron campos válidos para actualizar.")

    resp = sb_user.table("perfiles").update(payload).eq("id", pid).execute()
    if not resp.data:
        raise ValueError(f"No se encontró el perfil '{pid}'.")
    return dict(resp.data[0])


def invitar_usuario_admin(
    sb_user: Any,
    email: str,
    nombre: str,
    rol: str = "analista",
    *,
    solicitante_id: str,
    iniciales: str = "",
    sb_pipeline: Any | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Invita a un nuevo usuario vía Supabase Auth Admin y registra su perfil (solo admin)."""
    _verificar_es_admin(sb_user, solicitante_id)
    correo_limpio = str(email or "").strip().lower()
    nombre_limpio = str(nombre or "").strip()
    rol_norm = str(rol or "analista").strip().lower()
    if not correo_limpio:
        raise ValueError("El correo electrónico es obligatorio.")
    if not nombre_limpio:
        raise ValueError("El nombre del usuario es obligatorio.")
    if rol_norm not in _ROLES_VALIDOS:
        raise ValueError(f"Rol no válido: {rol_norm!r}.")

    sb_admin = sb_pipeline if sb_pipeline is not None else crear_cliente_supabase_pipeline(settings)
    resp_inv = sb_admin.auth.admin.invite_user_by_email(
        correo_limpio,
        {"data": {"nombre": nombre_limpio, "rol": rol_norm}},
    )
    usuario = _extraer_attr_o_dict(resp_inv, "user")
    user_id = str(_extraer_attr_o_dict(usuario, "id", "") or "").strip() or str(uuid4())
    iniciales_final = str(iniciales or "").strip().upper() or _generar_iniciales(nombre_limpio)

    perfil_payload: dict[str, Any] = {
        "id": user_id,
        "nombre": nombre_limpio,
        "iniciales": iniciales_final,
        "rol": rol_norm,
        "activo": True,
    }
    resp_upsert = (
        sb_admin.table("perfiles")
        .upsert(perfil_payload, on_conflict="id")
        .execute()
    )
    return dict(resp_upsert.data[0]) if resp_upsert.data else perfil_payload


def listar_fuentes_admin(
    sb_user: Any,
    *,
    solicitante_id: str,
) -> list[dict[str, Any]]:
    """Lista todas las fuentes configuradas (solo admin)."""
    _verificar_es_admin(sb_user, solicitante_id)
    resp = sb_user.table("fuentes").select("*").order("nombre", desc=False).execute()
    return [dict(f) for f in (resp.data or [])]


_CAMPOS_FUENTE_ADMIN: frozenset[str] = frozenset(
    {
        "entidad",
        "nombre",
        "url",
        "urls_adicionales",
        "grupo",
        "tipo_documento_default",
        "tecnologia",
        "requiere_actions",
        "dificultad",
        "activa",
        "notas",
    }
)


def crear_fuente(
    sb_user: Any,
    datos: dict[str, Any],
    *,
    solicitante_id: str,
) -> dict[str, Any]:
    """Crea una nueva fuente de ingesta (solo admin)."""
    _verificar_es_admin(sb_user, solicitante_id)
    crudo = dict(datos or {})
    if "entidad_emisora" in crudo and "entidad" not in crudo:
        crudo["entidad"] = crudo.pop("entidad_emisora")
    payload: dict[str, Any] = {
        k: v for k, v in crudo.items() if k in _CAMPOS_FUENTE_ADMIN
    }
    if not str(payload.get("nombre") or "").strip():
        raise ValueError("El nombre de la fuente es obligatorio.")
    if not str(payload.get("entidad") or "").strip():
        raise ValueError("La entidad de la fuente es obligatoria.")
    url_limpia = limpiar_url(payload.get("url"))
    if not url_limpia:
        raise ValueError("La URL de la fuente es obligatoria.")
    payload["url"] = url_limpia
    if not str(payload.get("tecnologia") or "").strip():
        raise ValueError("La tecnología de la fuente es obligatoria.")
    payload.setdefault("activa", True)
    resp = sb_user.table("fuentes").insert(payload).execute()
    return dict(resp.data[0]) if resp.data else payload


def actualizar_fuente(
    sb_user: Any,
    fuente_id: str,
    cambios: dict[str, Any],
    *,
    solicitante_id: str,
) -> dict[str, Any]:
    """Actualiza la configuración de una fuente existente (solo admin)."""
    _verificar_es_admin(sb_user, solicitante_id)
    fid = str(fuente_id or "").strip()
    if not fid:
        raise ValueError("El identificador de la fuente no puede estar vacío.")
    payload = dict(cambios or {})
    if not payload:
        raise ValueError("No se indicaron cambios para la fuente.")
    resp = sb_user.table("fuentes").update(payload).eq("id", fid).execute()
    if not resp.data:
        raise ValueError(f"No se encontró la fuente '{fid}'.")
    return dict(resp.data[0])


def toggle_fuente_activa(
    sb_user: Any,
    fuente_id: str,
    activa: bool,
    *,
    solicitante_id: str,
) -> dict[str, Any]:
    """Activa o desactiva una fuente de ingesta (solo admin)."""
    return actualizar_fuente(
        sb_user,
        fuente_id,
        {"activa": bool(activa)},
        solicitante_id=solicitante_id,
    )
