"""Validación de calidad de datos, advertencias y detección de duplicados (T084)."""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel

from normativo.db import (
    calcular_alerta_desfase_fechas,
    limpiar_url,
    normalizar_numero,
)

_NUMEROS_TITULO_RE = re.compile(
    r"(?:resoluci[oó]n|decreto|ley|circular|acuerdo|auto)"
    r"(?:\s+(?:creg|mme|upme|sspd|mhacienda|mads|anh|no\.?|nro\.?|n[°º]\.?))*"
    r"\s+(\d[\d\s\-./]{1,12}\d|\d{2,})",
    re.IGNORECASE,
)
_NUMEROS_URL_RE = re.compile(
    r"(?:resolucion|decreto|ley|circular|acuerdo|auto)[-_/]([\d\-]+)",
    re.IGNORECASE,
)


class AdvertenciaCalidad(BaseModel):
    """Advertencia de calidad calculada para un registro normativo."""

    codigo: str
    mensaje: str
    severidad: Literal["info", "advertencia", "error"] = "advertencia"


def formatear_numero_canonico(
    valor: str | None,
    *,
    tipo_norma: str | None = None,
) -> str:
    """Devuelve la representación legible canónica de un número de norma o `'N/A'`."""
    _ = tipo_norma
    if valor is None:
        return "N/A"
    limpio = re.sub(r"\s+", " ", valor.strip())
    if not limpio or limpio.upper() in {"N/A", "NA", "S/N"}:
        return "N/A"
    return limpio


def _parsear_fecha(valor: Any) -> date | None:
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str) and valor.strip():
        try:
            return date.fromisoformat(valor.strip()[:10])
        except ValueError:
            return None
    return None


def _compactar_digitos(valor: str) -> str:
    return re.sub(r"[\s\-./]+", "", valor).lower()


def _detectar_discrepancia_url(numero_norm: str, url: str) -> bool:
    if numero_norm == "N/A" or not url:
        return False
    if numero_norm in _compactar_digitos(url):
        return False
    encontrados = [
        _compactar_digitos(m.group(1)) for m in _NUMEROS_URL_RE.finditer(url)
    ]
    return any(num and num != numero_norm for num in encontrados)


def _detectar_discrepancia_titulo(numero_norm: str, titulo: str) -> bool:
    if numero_norm == "N/A" or not titulo:
        return False
    encontrados = [
        _compactar_digitos(m.group(1)) for m in _NUMEROS_TITULO_RE.finditer(titulo)
    ]
    if not encontrados:
        return False
    return numero_norm not in encontrados and any(num != numero_norm for num in encontrados)


def evaluar_calidad_registro(
    registro: dict[str, Any],
    *,
    candidatos_duplicado: list[dict[str, Any]] | None = None,
) -> list[AdvertenciaCalidad]:
    """Evalúa un registro normativo y retorna todas sus advertencias de calidad."""
    advertencias: list[AdvertenciaCalidad] = []

    numero_raw = str(registro.get("numero") or "").strip()
    numero_norm = normalizar_numero(numero_raw)
    if not numero_raw:
        advertencias.append(
            AdvertenciaCalidad(
                codigo="numero_vacio",
                mensaje="El número de la norma está vacío.",
                severidad="error",
            )
        )

    efecto_raw = str(registro.get("efecto") or "").strip()
    if not efecto_raw:
        advertencias.append(
            AdvertenciaCalidad(
                codigo="efecto_vacio",
                mensaje="El campo efecto no está definido.",
                severidad="advertencia",
            )
        )

    url_raw = str(registro.get("url_ubicacion") or registro.get("ubicacion_url") or "").strip()
    if url_raw:
        url_limpia = limpiar_url(url_raw)
        if url_limpia != url_raw:
            advertencias.append(
                AdvertenciaCalidad(
                    codigo="url_con_tracking",
                    mensaje="La URL contiene parámetros de seguimiento (_gl, _ga o utm_*).",
                    severidad="info",
                )
            )
        if _detectar_discrepancia_url(numero_norm, url_raw):
            advertencias.append(
                AdvertenciaCalidad(
                    codigo="numero_discrepante_url",
                    mensaje=(
                        "El número registrado no coincide con el identificador visible en la URL."
                    ),
                    severidad="advertencia",
                )
            )

    titulo_raw = str(registro.get("titulo") or "").strip()
    if titulo_raw and _detectar_discrepancia_titulo(numero_norm, titulo_raw):
        advertencias.append(
            AdvertenciaCalidad(
                codigo="numero_discrepante_titulo",
                mensaje="El número registrado no coincide con el número mencionado en el título.",
                severidad="advertencia",
            )
        )

    registro_id = str(registro.get("id") or "")
    if candidatos_duplicado and numero_norm != "N/A":
        hay_duplicado = any(
            str(cand.get("id") or "") != registro_id
            and normalizar_numero(str(cand.get("numero") or "")) == numero_norm
            for cand in candidatos_duplicado
        )
        if hay_duplicado:
            advertencias.append(
                AdvertenciaCalidad(
                    codigo="posible_duplicado",
                    mensaje="Existe otro registro con el mismo número normalizado.",
                    severidad="advertencia",
                )
            )

    fecha_emision = _parsear_fecha(registro.get("fecha_emision"))
    fecha_publicacion = _parsear_fecha(registro.get("fecha_publicacion"))
    desfase = bool(registro.get("alerta_desfase_fechas")) or calcular_alerta_desfase_fechas(
        fecha_emision,
        fecha_publicacion,
    )
    if desfase:
        advertencias.append(
            AdvertenciaCalidad(
                codigo="desfase_fechas",
                mensaje="Existe un desfase relevante entre la fecha de emisión y publicación.",
                severidad="advertencia",
            )
        )

    return advertencias


def detectar_duplicado_en_bd(
    sb_client: Any,
    *,
    entidad_emisora: str,
    tipo_norma: str,
    numero: str,
    excluir_documento_id: str | None = None,
) -> list[dict[str, Any]]:
    """Busca en `documentos` posibles duplicados por entidad, tipo y número normalizado."""
    numero_norm = normalizar_numero(numero)
    if numero_norm == "N/A":
        return []

    respuesta = (
        sb_client.table("documentos")
        .select("id, entidad_emisora, tipo_norma, numero, numero_norm, epigrafe, estado")
        .eq("entidad_emisora", entidad_emisora)
        .eq("tipo_norma", tipo_norma)
        .eq("numero_norm", numero_norm)
        .execute()
    )
    filas = list(respuesta.data or [])
    if excluir_documento_id:
        filas = [fila for fila in filas if str(fila.get("id") or "") != excluir_documento_id]
    return filas
