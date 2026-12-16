"""Preparación de insumos documentales (texto, DOCX y PDF) antes de la etapa de IA."""

from __future__ import annotations

import hashlib
import io
import re
from collections.abc import Callable
from typing import Any

from docx import Document
from pydantic import BaseModel, Field

from normativo.sources.base import ItemCrudo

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
