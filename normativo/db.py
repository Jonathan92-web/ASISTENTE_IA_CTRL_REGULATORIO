"""Acceso a base de datos, cálculo de clave de deduplicación y upsert idempotente."""

from __future__ import annotations

import hashlib
import re
import ssl
import unicodedata
from datetime import date
from functools import lru_cache
from typing import Any, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import certifi
import httpx
from pydantic import BaseModel

from normativo.config import Settings, cargar_configuracion
from normativo.sources.base import ItemCrudo
from supabase import ClientOptions, create_client

_PARAMETROS_SEGUIMIENTO = {"_gl", "_ga", "fbclid", "gclid"}
_PREFIJOS_NUMERO_RE = re.compile(
    r"^(?:resoluci[oó]n|res\.?|decreto|dec\.?|circular|cir\.?|ley|auto|acuerdo|"
    r"concepto|oficio|memorando|proyecto(?:\s+de\s+(?:resoluci[oó]n|decreto|ley))?)\s+",
    re.IGNORECASE,
)
_PREFIJOS_ETIQUETA_RE = re.compile(
    r"^(?:no\.?|nro\.?|n[°º]\.?|n[uú]mero|num\.?|#)\s*",
    re.IGNORECASE,
)
_SUFIJO_ANIO_RE = re.compile(r"\s+de\s+\d{4}\s*$", re.IGNORECASE)

_MAPA_ENTIDAD: dict[str, str] = {
    "cr": "cr",
    "congreso": "cr",
    "congreso de la republica": "cr",
    "conpes": "conpes",
    "sspd": "sspd",
    "mme": "mme",
    "upme": "upme",
    "creg": "creg",
    "mhacienda": "mhacienda",
    "mads": "mads",
    "anh": "anh",
    "gestor_mercado": "gestor_mercado",
    "gestor del mercado": "gestor_mercado",
    "otro": "otro",
}

_MAPA_TIPO_NORMA: dict[str, str] = {
    "ley": "ley",
    "decreto": "decreto",
    "resolucion": "resolucion",
    "circular": "circular",
    "d_conpes": "d_conpes",
    "documento conpes": "d_conpes",
    "acuerdo": "acuerdo",
    "informe": "informe",
    "boletin": "boletin",
    "auto": "auto",
    "otro": "otro",
    "proyecto": "otro",
}


class ResultadoUpsert(BaseModel):
    """Resultado de una operación de upsert idempotente."""

    accion: Literal["nuevo", "modificado", "sin_cambios"]
    registro_id: str
    clave_dedupe: str


def _sin_tildes(texto: str) -> str:
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c))


def _normalizar_entidad(entidad: str) -> str:
    clave = _sin_tildes(entidad).strip().lower()
    return _MAPA_ENTIDAD.get(clave, "otro")


def _normalizar_tipo_norma(tipo_norma: str) -> str:
    clave = _sin_tildes(tipo_norma).strip().lower()
    return _MAPA_TIPO_NORMA.get(clave, "otro")


def normalizar_numero(numero: str | None) -> str:
    """Normaliza un número de norma para deduplicación; retorna 'N/A' si no aplica."""
    if numero is None:
        return "N/A"
    texto = numero.strip()
    if not texto or texto.upper() in {"N/A", "NA", "S/N"}:
        return "N/A"

    texto = _PREFIJOS_NUMERO_RE.sub("", texto).strip()
    texto = _PREFIJOS_ETIQUETA_RE.sub("", texto).strip()
    texto = _SUFIJO_ANIO_RE.sub("", texto).strip()
    limpio = re.sub(r"[\s\-/.]+", "", texto).lower()
    if not limpio or limpio in {"na", "sn"}:
        return "N/A"
    return limpio


def limpiar_url(url: str | None) -> str | None:
    """Elimina parámetros de seguimiento (`_gl`, `_ga`, `utm_*`) de una URL."""
    if url is None:
        return None
    bruta = url.strip()
    if not bruta:
        return None

    partes = urlsplit(bruta)
    if not partes.query:
        return bruta

    parametros_filtrados = [
        (k, v)
        for k, v in parse_qsl(partes.query, keep_blank_values=True)
        if k not in _PARAMETROS_SEGUIMIENTO
        and not k.startswith("utm_")
        and not k.startswith("_ga_")
    ]
    nueva_query = urlencode(parametros_filtrados, doseq=True)
    return urlunsplit(
        (partes.scheme, partes.netloc, partes.path, nueva_query, partes.fragment)
    )


def calcular_clave_dedupe(
    *,
    fuente_id: str | None,
    tipo_norma: str,
    numero: str,
    anio: int | None,
    url_o_epigrafe: str = "",
) -> str:
    """Calcula la clave única de deduplicación para `documentos`."""
    fuente = fuente_id.strip() if fuente_id and fuente_id.strip() else "manual"
    numero_norm = normalizar_numero(numero)

    if numero_norm == "N/A":
        referencia = limpiar_url(url_o_epigrafe) or url_o_epigrafe.strip()
        hash_corto = hashlib.sha256(referencia.encode("utf-8")).hexdigest()[:12]
        return f"{fuente}|{tipo_norma}|NA|{hash_corto}"

    anio_str = str(anio) if anio is not None else "NA"
    return f"{fuente}|{tipo_norma}|{anio_str}|{numero_norm}"


def calcular_clave_dedupe_proyecto_ley(numero_camara: str, numero_senado: str) -> str:
    """Calcula la clave única de deduplicación para `proyectos_ley`."""
    return f"{normalizar_numero(numero_camara)}|{normalizar_numero(numero_senado)}"


def calcular_alerta_desfase_fechas(
    fecha_emision: date | None,
    fecha_publicacion: date | None,
) -> bool:
    """Indica si la publicación cae en un mes o año posterior a la emisión (FR-031, BR-003)."""
    if fecha_emision is None or fecha_publicacion is None:
        return False
    return (fecha_publicacion.year, fecha_publicacion.month) > (
        fecha_emision.year,
        fecha_emision.month,
    )


_MARCAS_PLACEHOLDER = ("placeholder", "changeme", "your_", "tu_", "xxx")


def _limpiar_secreto_entorno(valor: str) -> str:
    return valor.strip().strip('"').strip("'")


def _es_placeholder(valor: str) -> bool:
    limpio = valor.strip().lower()
    if not limpio:
        return True
    if limpio.startswith("<") and limpio.endswith(">"):
        return True
    return any(marca in limpio for marca in _MARCAS_PLACEHOLDER)


@lru_cache(maxsize=1)
def _obtener_ssl_context() -> ssl.SSLContext:
    """Crea el SSLContext una sola vez por proceso desde el bundle de certifi."""
    return ssl.create_default_context(cafile=certifi.where())


def _crear_httpx_client_reutilizando_ssl() -> httpx.Client:
    """Crea un cliente httpx fresco reutilizando el SSLContext cacheado."""
    return httpx.Client(verify=_obtener_ssl_context())


def crear_cliente_supabase_pipeline(settings: Settings | None = None) -> Any:
    """Crea un cliente Supabase usando `service_role` exclusivamente para el pipeline."""
    cfg = settings or cargar_configuracion()
    url_raw = cfg.supabase_url or ""
    key_raw = (
        cfg.supabase_service_role_key.get_secret_value()
        if cfg.supabase_service_role_key is not None
        else ""
    )

    url = _limpiar_secreto_entorno(url_raw)
    service_key = _limpiar_secreto_entorno(key_raw)

    if _es_placeholder(url) or not url.startswith(("http://", "https://")):
        raise ValueError(
            "SUPABASE_URL falta, es un placeholder o no inicia por http(s)://"
        )
    if _es_placeholder(service_key):
        raise ValueError(
            "SUPABASE_SERVICE_ROLE_KEY falta o contiene un valor placeholder en `.env`"
        )
    if service_key.startswith("sb_publishable_"):
        raise ValueError(
            "SUPABASE_SERVICE_ROLE_KEY tiene una clave pública (`sb_publishable_...`); "
            "usa la clave privada `service_role` o `sb_secret_...`"
        )
    es_jwt = service_key.startswith("eyJ") and service_key.count(".") == 2
    if not (es_jwt or service_key.startswith("sb_secret_")):
        raise ValueError(
            "SUPABASE_SERVICE_ROLE_KEY no tiene formato válido de `service_role` "
            "(JWT `eyJ...` o `sb_secret_...`). Verifica espacios o comillas en `.env`"
        )

    options = ClientOptions(
        httpx_client=_crear_httpx_client_reutilizando_ssl(),
        auto_refresh_token=False,
        persist_session=False,
    )
    return create_client(url, service_key, options=options)


def crear_cliente_supabase_usuario(
    settings: Settings | None = None,
    *,
    access_token: str | None = None,
    refresh_token: str | None = None,
    refrescar_sesion: bool = False,
) -> Any:
    """Crea un cliente Supabase con `SUPABASE_ANON_KEY` respetando RLS por sesión de usuario."""
    cfg = settings or cargar_configuracion()
    url_raw = cfg.supabase_url or ""
    key_raw = (
        cfg.supabase_anon_key.get_secret_value()
        if cfg.supabase_anon_key is not None
        else ""
    )

    url = _limpiar_secreto_entorno(url_raw)
    anon_key = _limpiar_secreto_entorno(key_raw)

    if _es_placeholder(url) or not url.startswith(("http://", "https://")):
        raise ValueError(
            "SUPABASE_URL falta, es un placeholder o no inicia por http(s)://"
        )
    if _es_placeholder(anon_key):
        raise ValueError(
            "SUPABASE_ANON_KEY falta o contiene un valor placeholder en `.env`"
        )
    if anon_key.startswith("sb_secret_"):
        raise ValueError(
            "SUPABASE_ANON_KEY contiene una clave privada (`sb_secret_...`); "
            "usa la clave pública `anon` o `sb_publishable_...`"
        )

    token = _limpiar_secreto_entorno(access_token) if access_token else ""
    refresh = _limpiar_secreto_entorno(refresh_token) if refresh_token else ""

    headers_extra: dict[str, str] = {}
    if token:
        headers_extra["Authorization"] = f"Bearer {token}"

    options = ClientOptions(
        headers=headers_extra,
        httpx_client=_crear_httpx_client_reutilizando_ssl(),
        auto_refresh_token=False,
        persist_session=False,
    )
    client = create_client(url, anon_key, options=options)

    if token:
        postgrest = getattr(client, "postgrest", None)
        if postgrest is not None and hasattr(postgrest, "auth"):
            postgrest.auth(token)
        storage = getattr(client, "storage", None)
        storage_client = getattr(storage, "_client", None) if storage is not None else None
        storage_headers = (
            getattr(storage_client, "headers", None)
            if storage_client is not None
            else None
        )
        if storage_headers is not None:
            storage_headers["Authorization"] = f"Bearer {token}"
        if refrescar_sesion and refresh:
            auth = getattr(client, "auth", None)
            if auth is not None and hasattr(auth, "set_session"):
                auth.set_session(token, refresh)

    return client


def _hash_item(item: ItemCrudo, url_limpia: str | None, clave_dedupe: str) -> str:
    base = item.texto_limpio or item.epigrafe or url_limpia or clave_dedupe
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def upsert_documento(
    client: Any,
    item: ItemCrudo,
    *,
    origen_captura: str,
    contenido_hash: str | None = None,
) -> ResultadoUpsert:
    """Inserta o actualiza de forma idempotente un documento en `documentos`."""
    fecha_ref = item.fecha_emision or item.fecha_publicacion
    anio = fecha_ref.year if fecha_ref is not None else None
    url_limpia = limpiar_url(item.url_ubicacion)
    url_o_epigrafe = url_limpia or item.epigrafe or ""

    clave = calcular_clave_dedupe(
        fuente_id=item.fuente_id,
        tipo_norma=item.tipo_norma,
        numero=item.numero,
        anio=anio,
        url_o_epigrafe=url_o_epigrafe,
    )
    hash_actual = contenido_hash or _hash_item(item, url_limpia, clave)
    numero_norm = normalizar_numero(item.numero)
    alerta_desfase = calcular_alerta_desfase_fechas(
        item.fecha_emision,
        item.fecha_publicacion,
    )

    payload: dict[str, Any] = {
        "fuente_id": None if item.fuente_id == "manual" else item.fuente_id,
        "origen_captura": origen_captura,
        "entidad_emisora": _normalizar_entidad(item.entidad_emisora),
        "tipo_norma": _normalizar_tipo_norma(item.tipo_norma),
        "tipo_documento": item.tipo_documento,
        "numero": item.numero,
        "numero_norm": numero_norm.lower() if numero_norm != "N/A" else "na",
        "epigrafe": item.epigrafe,
        "objeto": item.objeto,
        "fecha_emision": item.fecha_emision.isoformat() if item.fecha_emision else None,
        "fecha_publicacion": (
            item.fecha_publicacion.isoformat() if item.fecha_publicacion else None
        ),
        "fecha_publicacion_precision": item.fecha_publicacion_precision,
        "comentarios_desde": (
            item.comentarios_desde.isoformat() if item.comentarios_desde else None
        ),
        "comentarios_hasta": (
            item.comentarios_hasta.isoformat() if item.comentarios_hasta else None
        ),
        "seccion_origen": item.seccion_origen,
        "pistas": item.pistas,
        "url_ubicacion": url_limpia,
        "anexos": [anexo.model_dump() for anexo in item.anexos],
        "clave_dedupe": clave,
        "contenido_hash": hash_actual,
        "alerta_desfase_fechas": alerta_desfase,
    }

    consulta = (
        client.table("documentos").select("*").eq("clave_dedupe", clave).execute()
    )
    if not consulta.data:
        payload_nuevo = {**payload, "estado": "nuevo"}
        creado = client.table("documentos").insert(payload_nuevo).execute()
        registro_id = str(creado.data[0]["id"])
        return ResultadoUpsert(
            accion="nuevo",
            registro_id=registro_id,
            clave_dedupe=clave,
        )

    existente = consulta.data[0]
    registro_id = str(existente["id"])
    if item.omitir_actualizacion_si_existe:
        return ResultadoUpsert(
            accion="sin_cambios",
            registro_id=registro_id,
            clave_dedupe=clave,
        )
    if existente.get("contenido_hash") == hash_actual:
        return ResultadoUpsert(
            accion="sin_cambios",
            registro_id=registro_id,
            clave_dedupe=clave,
        )

    payload_actualizacion = {
        k: v
        for k, v in payload.items()
        if k not in {"fuente_id", "origen_captura", "clave_dedupe"}
    }
    if existente.get("estado") == "aprobado":
        payload_actualizacion.pop("estado", None)
    client.table("documentos").update(payload_actualizacion).eq(
        "id", existente["id"]
    ).execute()
    return ResultadoUpsert(
        accion="modificado",
        registro_id=registro_id,
        clave_dedupe=clave,
    )


def upsert_proyecto_ley(
    client: Any,
    item: ItemCrudo,
    *,
    origen_captura: str,
) -> ResultadoUpsert:
    """Inserta o actualiza un proyecto de ley vivo y registra historial de cambios."""
    from normativo.pipeline.proyectos_ley import derivar_etapa_legislativa

    numero_camara = str(item.pistas.get("numero_camara") or item.numero or "N/A")
    numero_senado = str(item.pistas.get("numero_senado") or "N/A")
    clave = calcular_clave_dedupe_proyecto_ley(numero_camara, numero_senado)

    url_limpia = limpiar_url(item.url_ubicacion)
    urls_limpias = [
        u for u in (limpiar_url(url) for url in item.urls_ubicacion) if u is not None
    ]
    estado_legislativo = item.pistas.get("estado_legislativo")
    etapa_orden, pendiente_ponente = derivar_etapa_legislativa(estado_legislativo)
    estado_crudo = item.pistas.get("estado_fuente_crudo")
    fecha_act = item.fecha_publicacion or item.fecha_emision
    corte_mes = f"{fecha_act.year:04d}-{fecha_act.month:02d}" if fecha_act else None

    payload: dict[str, Any] = {
        "clave_dedupe": clave,
        "origen_captura": origen_captura,
        "numero_camara": numero_camara,
        "numero_senado": numero_senado,
        "objeto": item.objeto or item.epigrafe,
        "estado": estado_legislativo,
        "etapa_orden": etapa_orden,
        "pendiente_ponente": pendiente_ponente,
        "corte_mes": corte_mes,
        "fecha_ultima_actualizacion_cr": fecha_act.isoformat() if fecha_act else None,
        "ubicacion_url": url_limpia,
        "urls_ubicacion": urls_limpias or None,
        "pistas": item.pistas,
    }

    consulta = (
        client.table("proyectos_ley").select("*").eq("clave_dedupe", clave).execute()
    )
    if not consulta.data:
        payload_nuevo = {
            **payload,
            "estado_revision": "pendiente_revision",
            "alerta_cambio_estado": False,
        }
        creado = client.table("proyectos_ley").insert(payload_nuevo).execute()
        proyecto_id = str(creado.data[0]["id"])
        if estado_legislativo is not None or estado_crudo is not None:
            client.table("proyecto_ley_historial").insert(
                {
                    "proyecto_ley_id": proyecto_id,
                    "estado": estado_legislativo,
                    "estado_fuente_crudo": estado_crudo,
                    "fecha": fecha_act.isoformat() if fecha_act else None,
                    "fuente_url": url_limpia,
                }
            ).execute()
        return ResultadoUpsert(
            accion="nuevo",
            registro_id=proyecto_id,
            clave_dedupe=clave,
        )

    existente = consulta.data[0]
    proyecto_id = str(existente["id"])
    estado_cambio = (
        estado_legislativo is not None
        and estado_legislativo != existente.get("estado")
    )
    otros_cambios = any(
        [
            payload["objeto"] != existente.get("objeto"),
            payload["ubicacion_url"] != existente.get("ubicacion_url"),
            payload["fecha_ultima_actualizacion_cr"]
            != existente.get("fecha_ultima_actualizacion_cr"),
        ]
    )

    if not estado_cambio and not otros_cambios:
        return ResultadoUpsert(
            accion="sin_cambios",
            registro_id=proyecto_id,
            clave_dedupe=clave,
        )

    payload_update = {
        k: v
        for k, v in payload.items()
        if k not in {"clave_dedupe", "origen_captura"}
    }
    if estado_cambio:
        payload_update["alerta_cambio_estado"] = True
        if existente.get("estado_revision") == "aprobado":
            payload_update["estado_revision"] = "pendiente_revision"
        client.table("proyecto_ley_historial").insert(
            {
                "proyecto_ley_id": proyecto_id,
                "estado": estado_legislativo,
                "estado_fuente_crudo": estado_crudo,
                "fecha": fecha_act.isoformat() if fecha_act else None,
                "fuente_url": url_limpia,
            }
        ).execute()

    client.table("proyectos_ley").update(payload_update).eq(
        "id", existente["id"]
    ).execute()
    return ResultadoUpsert(
        accion="modificado",
        registro_id=proyecto_id,
        clave_dedupe=clave,
    )
