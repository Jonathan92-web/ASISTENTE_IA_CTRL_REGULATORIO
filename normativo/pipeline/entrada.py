"""Preparación de insumos documentales (texto, DOCX y PDF) antes de la etapa de IA."""

from __future__ import annotations

import hashlib
import io
import logging
import re
import unicodedata
from collections.abc import Callable
from typing import Any

import httpx
from docx import Document
from pydantic import BaseModel, Field

from normativo.sources.base import ItemCrudo
from normativo.sources.http import USER_AGENT

logger = logging.getLogger(__name__)

_PDF_PAGES_COUNT_RE = re.compile(
    rb"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)|/Count\s+(\d+)[^>]*?/Type\s*/Pages\b",
    re.DOTALL,
)
_PDF_PAGE_OBJ_RE = re.compile(rb"/Type\s*/Page\b(?!s)")


class InsumoDocumento(BaseModel):
    """Insumo normalizado listo para hash, persistencia o análisis."""

    texto_principal: str | None = None
    anexos_binarios: list[dict[str, Any]] = Field(default_factory=list)
    contenido_hash: str
    paginas_pdf_estimadas: int | None = None
    truncado_por_paginas: bool = False
    titulo_completo: str | None = None
    amendments_croma: list[dict[str, Any]] = Field(default_factory=list)
    solo_epigrafe: bool = False


def calcular_hash_contenido(contenido: str | bytes) -> str:
    """Calcula el digest SHA-256 hexadecimal de un texto o secuencia de bytes."""
    raw = contenido.encode("utf-8") if isinstance(contenido, str) else contenido
    return hashlib.sha256(raw).hexdigest()


def leer_docx_bytes(data: bytes) -> str:
    """Extrae texto legible de un archivo `.docx` en memoria usando `python-docx`."""
    doc = Document(io.BytesIO(data))
    bloques: list[str] = []

    for parrafo in doc.paragraphs:
        texto = parrafo.text.strip()
        if texto:
            bloques.append(texto)

    for tabla in doc.tables:
        for fila in tabla.rows:
            celdas = [c.text.strip() for c in fila.cells if c.text.strip()]
            if celdas:
                bloques.append(" | ".join(celdas))

    return "\n".join(bloques)


def contar_paginas_pdf(data: bytes) -> int:
    """Estima el número de páginas de un PDF mediante inspección ligera de bytes."""
    if not data:
        return 0

    conteos: list[int] = []
    for match in _PDF_PAGES_COUNT_RE.finditer(data):
        grupo = match.group(1) or match.group(2)
        if grupo is not None:
            conteos.append(int(grupo))
    if conteos:
        return max(conteos)

    paginas = len(_PDF_PAGE_OBJ_RE.findall(data))
    if paginas > 0:
        return paginas

    return 1 if data.lstrip().startswith(b"%PDF") else 0


def _es_pdf(url: str, formato: str | None) -> bool:
    fmt = (formato or "").lower()
    return fmt == "pdf" or url.lower().split("?")[0].endswith(".pdf")


def _es_docx(url: str, formato: str | None) -> bool:
    fmt = (formato or "").lower()
    return fmt in {"docx", "doc"} or url.lower().split("?")[0].endswith(".docx")


def preparar_insumo(
    item: ItemCrudo,
    *,
    descargador: Callable[[str], bytes] | None = None,
    max_paginas_pdf: int = 80,
) -> InsumoDocumento:
    """Prepara texto, binarios de anexos, estimación de páginas PDF y hash."""
    texto_principal = item.texto_limpio
    anexos_binarios: list[dict[str, Any]] = []
    paginas_pdf_estimadas: int | None = None
    truncado_por_paginas = False
    partes_hash: list[bytes] = []

    if texto_principal:
        partes_hash.append(texto_principal.encode("utf-8"))

    if descargador is not None:
        for anexo in item.anexos:
            data = descargador(anexo.url)
            partes_hash.append(data)

            if _es_pdf(anexo.url, anexo.formato):
                paginas = contar_paginas_pdf(data)
                paginas_pdf_estimadas = (
                    paginas
                    if paginas_pdf_estimadas is None
                    else max(paginas_pdf_estimadas, paginas)
                )
                if paginas > max_paginas_pdf:
                    truncado_por_paginas = True
                anexos_binarios.append(
                    {
                        "tipo": anexo.tipo,
                        "nombre": anexo.nombre,
                        "url": anexo.url,
                        "mime_type": "application/pdf",
                        "data": data,
                        "paginas": paginas,
                    }
                )
            elif _es_docx(anexo.url, anexo.formato):
                texto_docx = leer_docx_bytes(data)
                if texto_principal is None and texto_docx:
                    texto_principal = texto_docx
                anexos_binarios.append(
                    {
                        "tipo": anexo.tipo,
                        "nombre": anexo.nombre,
                        "url": anexo.url,
                        "mime_type": (
                            "application/vnd.openxmlformats-officedocument."
                            "wordprocessingml.document"
                        ),
                        "texto": texto_docx,
                    }
                )
            else:
                anexos_binarios.append(
                    {
                        "tipo": anexo.tipo,
                        "nombre": anexo.nombre,
                        "url": anexo.url,
                        "mime_type": "application/octet-stream",
                        "data": data,
                    }
                )

    if not partes_hash:
        respaldo = item.epigrafe or item.url_ubicacion or item.numero
        partes_hash.append(respaldo.encode("utf-8"))

    contenido_hash = calcular_hash_contenido(b"".join(partes_hash))
    return InsumoDocumento(
        texto_principal=texto_principal,
        anexos_binarios=anexos_binarios,
        contenido_hash=contenido_hash,
        paginas_pdf_estimadas=paginas_pdf_estimadas,
        truncado_por_paginas=truncado_por_paginas,
    )


def _es_memoria_o_documento_creg(anexo: dict[str, Any]) -> bool:
    """Prioriza memoria justificativa y Documento CREG según BR-005."""
    tipo = str(anexo.get("tipo") or "").lower()
    nombre = str(anexo.get("nombre") or "").lower()
    url = str(anexo.get("url") or "").lower()
    combinado = f"{tipo} {nombre} {url}"
    return (
        "memoria_justificativa" in combinado
        or "memoria justificativa" in combinado
        or "documento_creg" in combinado
        or "documento creg" in combinado
    )


def _ordenar_anexos_prioritarios(anexos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ubica primero memoria justificativa / Documento CREG (BR-005)."""
    return sorted(anexos, key=lambda a: 0 if _es_memoria_o_documento_creg(a) else 1)


def _descargar_storage(sb_client: Any, path: str) -> bytes | None:
    try:
        storage = sb_client.storage.from_("documentos-subidos")
        data = storage.download(path)
        return bytes(data) if data else None
    except Exception:  # noqa: BLE001
        return None


def _descargador_http_default(url: str) -> bytes:
    """Descarga un anexo PDF/DOCX en memoria con User-Agent identificado."""
    resp = httpx.get(
        url,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
        timeout=20.0,
    )
    resp.raise_for_status()
    return resp.content


def _extraer_texto_croma(data: dict[str, Any]) -> str | None:
    """Extrae `content.text` desde la respuesta real `/co/creg/act/v1` (o claves planas)."""
    act_raw = data.get("act")
    act: dict[str, Any] = act_raw if isinstance(act_raw, dict) else data
    contenido = act.get("content")
    if isinstance(contenido, dict):
        texto_anidado = contenido.get("text")
        if isinstance(texto_anidado, str) and texto_anidado.strip():
            return texto_anidado.strip()

    for contenedor in (act, data):
        for clave in ("text", "texto", "texto_limpio", "content", "full_text", "body"):
            valor = contenedor.get(clave)
            if isinstance(valor, str) and valor.strip():
                return valor.strip()
    return None


def _normalizar_anexos_croma(act: dict[str, Any]) -> list[dict[str, Any]]:
    """Convierte `documents[]` (o `annexes`/`anexos`) de Croma a metadatos uniformes."""
    normalizados: list[dict[str, Any]] = []
    docs = act.get("documents")
    if isinstance(docs, list):
        for doc in docs:
            if not isinstance(doc, dict):
                continue
            nombre = str(doc.get("name") or "").strip()
            url = str(doc.get("source_document_url") or doc.get("document_url") or "").strip()
            if not url:
                continue
            tipo = "memoria_justificativa" if "documento_creg" in nombre.lower() else "anexo"
            normalizados.append(
                {
                    "tipo": tipo,
                    "nombre": nombre or url.rsplit("/", 1)[-1],
                    "url": url,
                    "formato": doc.get("format"),
                }
            )

    for clave_extra in ("annexes", "anexos"):
        extras = act.get(clave_extra)
        if isinstance(extras, list):
            normalizados.extend(a for a in extras if isinstance(a, dict))
    return normalizados


def _deduplicar_anexos(anexos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    vistos: set[str] = set()
    resultado: list[dict[str, Any]] = []
    for anexo in anexos:
        url = str(anexo.get("url") or "").strip()
        if not url or url in vistos:
            continue
        vistos.add(url)
        resultado.append(anexo)
    return resultado


def _sin_tildes_min(texto: str) -> str:
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c)).lower()


def _es_archivo_acto_principal(anexo: dict[str, Any]) -> bool:
    """Detecta copias PDF/DOCX del mismo acto principal (no memoria justificativa)."""
    if _es_memoria_o_documento_creg(anexo):
        return False
    nombre = _sin_tildes_min(str(anexo.get("nombre") or ""))
    url = _sin_tildes_min(str(anexo.get("url") or ""))
    referencia = f"{nombre} {url}"
    return bool(
        re.search(r"(?:proyecto_)?(?:resolucion|circular)_creg_", referencia)
    )


def _stem_normalizado(anexo: dict[str, Any]) -> str:
    nombre = str(anexo.get("nombre") or "").strip()
    if not nombre:
        url = str(anexo.get("url") or "").split("?")[0]
        nombre = url.rsplit("/", 1)[-1]
    base = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", nombre.strip())
    return _sin_tildes_min(base).strip(" _-.")


def _prioridad_formato(anexo: dict[str, Any]) -> int:
    url = str(anexo.get("url") or "")
    nombre = str(anexo.get("nombre") or "")
    formato = anexo.get("formato")
    if _es_docx(url or nombre, formato):
        return 0
    if _es_pdf(url or nombre, formato):
        return 1
    return 2


def _deduplicar_anexos_por_nombre_base(anexos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Conserva una sola versión por nombre base priorizando `.docx` sobre `.pdf`."""
    por_stem: dict[str, dict[str, Any]] = {}
    orden: list[str] = []
    for anexo in _deduplicar_anexos(anexos):
        stem = _stem_normalizado(anexo)
        if not stem:
            stem = str(anexo.get("url") or "")
        existente = por_stem.get(stem)
        if existente is None:
            por_stem[stem] = anexo
            orden.append(stem)
        elif _prioridad_formato(anexo) < _prioridad_formato(existente):
            por_stem[stem] = anexo
    return [por_stem[stem] for stem in orden]


def _anexar_binario(
    data: bytes,
    *,
    tipo: str,
    nombre: str,
    url: str,
    formato: str | None,
    max_paginas_pdf: int,
    anexos_binarios: list[dict[str, Any]],
    paginas_pdf_estimadas: int | None,
    truncado_por_paginas: bool,
    texto_principal: str | None,
) -> tuple[int | None, bool, str | None]:
    if _es_pdf(url or nombre, formato):
        paginas = contar_paginas_pdf(data)
        paginas_pdf_estimadas = (
            paginas
            if paginas_pdf_estimadas is None
            else max(paginas_pdf_estimadas, paginas)
        )
        if paginas > max_paginas_pdf:
            truncado_por_paginas = True
        anexos_binarios.append(
            {
                "tipo": tipo,
                "nombre": nombre,
                "url": url,
                "mime_type": "application/pdf",
                "data": data,
                "paginas": paginas,
            }
        )
        return paginas_pdf_estimadas, truncado_por_paginas, texto_principal

    if _es_docx(url or nombre, formato):
        texto_docx = leer_docx_bytes(data)
        if texto_principal is None and texto_docx:
            texto_principal = texto_docx
        anexos_binarios.append(
            {
                "tipo": tipo,
                "nombre": nombre,
                "url": url,
                "mime_type": (
                    "application/vnd.openxmlformats-officedocument."
                    "wordprocessingml.document"
                ),
                "texto": texto_docx,
            }
        )
        return paginas_pdf_estimadas, truncado_por_paginas, texto_principal

    anexos_binarios.append(
        {
            "tipo": tipo,
            "nombre": nombre,
            "url": url,
            "mime_type": "application/octet-stream",
            "data": data,
        }
    )
    return paginas_pdf_estimadas, truncado_por_paginas, texto_principal


def construir_insumo_documento_bd(
    documento: dict[str, Any],
    *,
    croma: Any | None = None,
    sb_client: Any | None = None,
    descargador: Callable[[str], bytes] | None = None,
    permitir_http: bool = False,
    max_paginas_pdf: int = 80,
) -> InsumoDocumento:
    """Construye un `InsumoDocumento` desde una fila de `documentos` en Supabase.

    Soporta:
    - Enriquecimiento vía `pistas.croma_act_id` (o `croma_id`) con `croma.obtener_acto_creg(...)`,
      extrayendo `data.act.content.text`, título completo, `amendments[]` y `documents[]`.
    - Descarga de archivo subido (`archivo_storage_path`) desde bucket `documentos-subidos`.
    - Descarga en memoria de `Documento_CREG` / memoria justificativa o anexos PDF/DOCX.
    - Respaldo seguro a `epigrafe` / `objeto` con advertencia explícita en logs.
    """
    texto_principal_raw = documento.get("texto_limpio")
    texto_principal = (
        texto_principal_raw.strip()
        if isinstance(texto_principal_raw, str) and texto_principal_raw.strip()
        else None
    )
    anexos_binarios: list[dict[str, Any]] = []
    paginas_pdf_estimadas: int | None = None
    truncado_por_paginas = False
    partes_hash: list[bytes] = []
    titulo_completo: str | None = None
    amendments_croma: list[dict[str, Any]] = []
    solo_epigrafe = False

    pistas_raw = documento.get("pistas")
    pistas: dict[str, Any] = pistas_raw if isinstance(pistas_raw, dict) else {}
    anexos_meta: list[dict[str, Any]] = []
    if isinstance(documento.get("anexos"), list):
        anexos_meta.extend(a for a in documento["anexos"] if isinstance(a, dict))

    croma_id = pistas.get("croma_act_id") or pistas.get("croma_id")
    if croma is not None and isinstance(croma_id, str) and croma_id.strip():
        try:
            resp_croma = croma.obtener_acto_creg(croma_id.strip())
            croma_data = getattr(resp_croma, "data", None)
            if isinstance(croma_data, dict):
                act_raw = croma_data.get("act")
                act: dict[str, Any] = act_raw if isinstance(act_raw, dict) else croma_data
                texto_croma = _extraer_texto_croma(croma_data)
                if texto_croma and texto_principal is None:
                    texto_principal = texto_croma
                titulo_act = act.get("title")
                if isinstance(titulo_act, str) and titulo_act.strip():
                    titulo_completo = titulo_act.strip()
                enmiendas = act.get("amendments")
                if isinstance(enmiendas, list):
                    amendments_croma = [e for e in enmiendas if isinstance(e, dict)]
                anexos_meta = _deduplicar_anexos(
                    [*anexos_meta, *_normalizar_anexos_croma(act)]
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "No se pudo obtener detalle Croma para %s (doc=%s): %s",
                croma_id,
                documento.get("id"),
                exc,
            )

    storage_path = documento.get("archivo_storage_path")
    if sb_client is not None and isinstance(storage_path, str) and storage_path.strip():
        data_storage = _descargar_storage(sb_client, storage_path.strip())
        if data_storage:
            partes_hash.append(data_storage)
            nombre_storage = storage_path.strip().rsplit("/", 1)[-1]
            paginas_pdf_estimadas, truncado_por_paginas, texto_principal = _anexar_binario(
                data_storage,
                tipo="documento_subido",
                nombre=nombre_storage,
                url=storage_path.strip(),
                formato=None,
                max_paginas_pdf=max_paginas_pdf,
                anexos_binarios=anexos_binarios,
                paginas_pdf_estimadas=paginas_pdf_estimadas,
                truncado_por_paginas=truncado_por_paginas,
                texto_principal=texto_principal,
            )

    descargador_efectivo = descargador or (_descargador_http_default if permitir_http else None)
    if descargador_efectivo is not None:
        anexos_dedup = _deduplicar_anexos_por_nombre_base(anexos_meta)
        anexos_ordenados = _ordenar_anexos_prioritarios(anexos_dedup)
        if texto_principal is not None:
            anexos_a_descargar = [
                a
                for a in anexos_ordenados
                if _es_memoria_o_documento_creg(a) and not _es_archivo_acto_principal(a)
            ]
        else:
            anexos_a_descargar = anexos_ordenados

        for anexo in anexos_a_descargar:
            url = str(anexo.get("url") or "").strip()
            if not url:
                continue
            try:
                data = descargador_efectivo(url)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "No se pudo descargar anexo %s (doc=%s): %s",
                    url,
                    documento.get("id"),
                    exc,
                )
                continue
            partes_hash.append(data)
            paginas_pdf_estimadas, truncado_por_paginas, texto_principal = _anexar_binario(
                data,
                tipo=str(anexo.get("tipo") or "anexo"),
                nombre=str(anexo.get("nombre") or url.rsplit("/", 1)[-1]),
                url=url,
                formato=anexo.get("formato"),
                max_paginas_pdf=max_paginas_pdf,
                anexos_binarios=anexos_binarios,
                paginas_pdf_estimadas=paginas_pdf_estimadas,
                truncado_por_paginas=truncado_por_paginas,
                texto_principal=texto_principal,
            )

        url_ubicacion = str(documento.get("url_ubicacion") or "").strip()
        if (
            texto_principal is None
            and not anexos_binarios
            and url_ubicacion
            and (_es_pdf(url_ubicacion, None) or _es_docx(url_ubicacion, None))
        ):
            try:
                data_url = descargador_efectivo(url_ubicacion)
                partes_hash.append(data_url)
                paginas_pdf_estimadas, truncado_por_paginas, texto_principal = _anexar_binario(
                    data_url,
                    tipo="anexo",
                    nombre=url_ubicacion.rsplit("/", 1)[-1],
                    url=url_ubicacion,
                    formato=None,
                    max_paginas_pdf=max_paginas_pdf,
                    anexos_binarios=anexos_binarios,
                    paginas_pdf_estimadas=paginas_pdf_estimadas,
                    truncado_por_paginas=truncado_por_paginas,
                    texto_principal=texto_principal,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "No se pudo descargar documento desde url_ubicacion %s (doc=%s): %s",
                    url_ubicacion,
                    documento.get("id"),
                    exc,
                )

    tiene_pdf = any(a.get("mime_type") == "application/pdf" for a in anexos_binarios)
    if texto_principal is None and not tiene_pdf:
        solo_epigrafe = True
        logger.warning(
            "Documento %s (numero=%s) sin cuerpo completo disponible; se usará solo el epígrafe.",
            documento.get("id"),
            documento.get("numero"),
        )
        epigrafe = documento.get("epigrafe")
        objeto = documento.get("objeto")
        for candidato in (titulo_completo, epigrafe, objeto):
            if isinstance(candidato, str) and candidato.strip():
                texto_principal = candidato.strip()
                break

    if texto_principal:
        partes_hash.append(texto_principal.encode("utf-8"))

    if not partes_hash:
        respaldo = str(
            documento.get("url_ubicacion") or documento.get("numero") or documento.get("id") or ""
        )
        partes_hash.append(respaldo.encode("utf-8"))

    return InsumoDocumento(
        texto_principal=texto_principal,
        anexos_binarios=_ordenar_anexos_prioritarios(anexos_binarios),
        contenido_hash=calcular_hash_contenido(b"".join(partes_hash)),
        paginas_pdf_estimadas=paginas_pdf_estimadas,
        truncado_por_paginas=truncado_por_paginas,
        titulo_completo=titulo_completo,
        amendments_croma=amendments_croma,
        solo_epigrafe=solo_epigrafe,
    )


preparar_entrada = construir_insumo_documento_bd


def construir_texto_triage(
    insumo: InsumoDocumento,
    *,
    max_caracteres: int = 4_000,
) -> str:
    """Devuelve solo el extracto inicial del acto principal (sin memorias justificativas)."""
    texto = (insumo.texto_principal or "").strip()
    if len(texto) > max_caracteres:
        return texto[:max_caracteres]
    return texto


def construir_texto_para_ia(
    insumo: InsumoDocumento,
    *,
    max_caracteres: int = 120_000,
) -> str:
    """Construye el texto para IA priorizando `memoria_justificativa` / `Documento_CREG`."""
    bloques_prioritarios: list[str] = []
    bloques_secundarios: list[str] = []

    for anexo in _ordenar_anexos_prioritarios(insumo.anexos_binarios):
        texto_anexo = anexo.get("texto")
        if not isinstance(texto_anexo, str) or not texto_anexo.strip():
            continue
        etiqueta = str(anexo.get("nombre") or anexo.get("tipo") or "Anexo").strip()
        bloque = f"[{etiqueta}]\n{texto_anexo.strip()}"
        if _es_memoria_o_documento_creg(anexo):
            bloques_prioritarios.append(bloque)
        else:
            bloques_secundarios.append(bloque)

    partes: list[str] = list(bloques_prioritarios)
    if insumo.texto_principal and insumo.texto_principal.strip():
        partes.append(insumo.texto_principal.strip())
    partes.extend(bloques_secundarios)

    texto = "\n\n".join(partes)
    if len(texto) > max_caracteres:
        return texto[:max_caracteres]
    return texto


def extraer_pdfs_para_ia(insumo: InsumoDocumento) -> list[bytes]:
    """Devuelve los bytes PDF adjuntos priorizando `memoria_justificativa` / `Documento_CREG`."""
    pdfs: list[bytes] = []
    for anexo in _ordenar_anexos_prioritarios(insumo.anexos_binarios):
        if anexo.get("mime_type") != "application/pdf":
            continue
        data = anexo.get("data")
        if isinstance(data, (bytes, bytearray)) and len(data) > 0:
            pdfs.append(bytes(data))
    return pdfs
