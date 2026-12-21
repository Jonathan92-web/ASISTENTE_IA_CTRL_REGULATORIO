"""Servicios de negocio para la interfaz web, respetando RLS de Supabase."""

from __future__ import annotations

import math
from collections import Counter
from datetime import UTC, date, datetime
from typing import Any

from pydantic import BaseModel

from normativo.config import Settings, cargar_configuracion
from normativo.db import (
    calcular_alerta_desfase_fechas,
    crear_cliente_supabase_pipeline,
    crear_cliente_supabase_usuario,
    limpiar_url,
)
from normativo.ia.esquemas import (
    EstadoDocumento,
    HighlightsEstructurados,
    Relevancia,
    TipoDocumento,
    TipoRelacion,
)
from normativo.pipeline.analisis import reanalizar_documento
from normativo.pipeline.calidad import detectar_duplicado_en_bd, evaluar_calidad_registro
from normativo.pipeline.registro import calcular_pestana_destino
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
        return HighlightsEstructurados.model_validate(valor)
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
        analisis = reanalizar_documento(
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
