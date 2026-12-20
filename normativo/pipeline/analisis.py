"""Etapa de análisis normativo estructurado y re-análisis versionado (FR-042)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from normativo.config import Settings, cargar_configuracion
from normativo.ia.esquemas import EstadoDocumento, EtapaIA, ResultadoAnalisis
from normativo.pipeline.entrada import (
    construir_texto_para_ia,
    extraer_pdfs_para_ia,
    preparar_entrada,
)
from normativo.pipeline.registro import crear_o_actualizar_registro_pendiente
from normativo.pipeline.trazabilidad import (
    detectar_relaciones_regex,
    extraer_relaciones_croma,
    fusionar_relaciones,
    persistir_relaciones_normativas,
)

PROMPT_VERSION_ANALISIS = "analisis.v1"

_RUTA_PROMPT_ANALISIS = (
    Path(__file__).resolve().parent.parent / "ia" / "prompts" / "analisis.v1.md"
)


def cargar_prompt_analisis() -> str:
    """Lee la instrucción de sistema versionada para la etapa de análisis."""
    return _RUTA_PROMPT_ANALISIS.read_text(encoding="utf-8")


def _normalizar_adjuntos(
    adjuntos: Sequence[bytes | tuple[bytes, str]] | None,
) -> list[tuple[bytes, str]] | None:
    if not adjuntos:
        return None
    normalizados: list[tuple[bytes, str]] = []
    for item in adjuntos:
        if isinstance(item, tuple):
            normalizados.append(item)
        else:
            normalizados.append((item, "application/pdf"))
    return normalizados


def _construir_contenido_analisis(
    documento: dict[str, Any],
    *,
    texto: str | None = None,
) -> str:
    partes: list[str] = [
        f"Entidad emisora: {documento.get('entidad_emisora') or documento.get('entidad') or 'N/D'}",
        f"Tipo de norma: {documento.get('tipo_norma') or 'N/D'}",
        f"Tipo de documento: {documento.get('tipo_documento') or 'N/D'}",
        f"Número: {documento.get('numero') or 'N/A'}",
        f"Epígrafe: {documento.get('epigrafe') or 'N/D'}",
        f"Fecha de emisión: {documento.get('fecha_emision') or 'N/D'}",
        f"Fecha de publicación: {documento.get('fecha_publicacion') or 'N/D'}",
        f"Fecha límite de comentarios: {documento.get('comentarios_hasta') or 'N/D'}",
        f"URL de ubicación: {documento.get('url_ubicacion') or 'N/D'}",
    ]
    pistas = documento.get("pistas")
    if isinstance(pistas, dict) and pistas:
        partes.append(f"Pistas de la fuente: {json.dumps(pistas, ensure_ascii=False)}")

    cuerpo = texto if texto is not None else documento.get("texto_limpio")
    if isinstance(cuerpo, str) and cuerpo.strip():
        partes.append(f"\nContenido del documento:\n{cuerpo.strip()}")

    return "\n".join(partes)


def _invocar_ia(cliente_ia: Any | None, **kwargs: Any) -> Any:
    if cliente_ia is not None:
        if hasattr(cliente_ia, "invocar_estructurado"):
            res = cliente_ia.invocar_estructurado(**kwargs)
        else:
            res = cliente_ia(**kwargs)
        return res.resultado if hasattr(res, "resultado") else res

    from normativo.ia.cliente import invocar_estructurado

    return invocar_estructurado(**kwargs)


def _obtener_documento(sb_client: Any, documento: dict[str, Any] | str) -> dict[str, Any]:
    if isinstance(documento, dict):
        return documento

    doc_id = str(documento).strip()
    if not doc_id:
        raise ValueError("El identificador de documento no puede estar vacío.")
    resp = sb_client.table("documentos").select("*").eq("id", doc_id).limit(1).execute()
    if not resp.data:
        raise ValueError(f"No se encontró el documento con id '{doc_id}'.")
    return dict(resp.data[0])


def ejecutar_analisis_documento(
    documento: dict[str, Any],
    *,
    sb_client: Any,
    genai_client: Any = None,
    cliente_ia: Any = None,
    settings: Settings | None = None,
    croma: Any | None = None,
    descargador: Any | None = None,
    permitir_http: bool = False,
    texto: str | None = None,
    adjuntos: Sequence[bytes | tuple[bytes, str]] | None = None,
) -> ResultadoAnalisis:
    """Ejecuta el análisis normativo estructurado de un documento sin sobrescribir aprobados."""
    estado_actual = str(documento.get("estado") or "").strip().lower()
    if estado_actual == EstadoDocumento.aprobado.value:
        raise ValueError(
            f"No se puede analizar el documento '{documento.get('id')}' "
            "porque ya está aprobado."
        )

    texto_efectivo = texto
    adjuntos_norm = _normalizar_adjuntos(adjuntos)
    tiene_texto_limpio = (
        isinstance(documento.get("texto_limpio"), str)
        and bool(documento["texto_limpio"].strip())
    )
    if (
        texto_efectivo is None
        and adjuntos_norm is None
        and not tiene_texto_limpio
        and (
            croma is not None
            or descargador is not None
            or permitir_http
            or bool(documento.get("archivo_storage_path"))
        )
    ):
        insumo = preparar_entrada(
            documento,
            croma=croma,
            sb_client=sb_client,
            descargador=descargador,
            permitir_http=permitir_http,
        )
        texto_efectivo = construir_texto_para_ia(insumo)
        pdfs = extraer_pdfs_para_ia(insumo)
        if pdfs:
            adjuntos_norm = [(pdf, "application/pdf") for pdf in pdfs]

    cfg = settings or cargar_configuracion()
    system_instruction = cargar_prompt_analisis()
    contenido = _construir_contenido_analisis(documento, texto=texto_efectivo)

    resultado: ResultadoAnalisis = _invocar_ia(
        cliente_ia,
        etapa=EtapaIA.analisis,
        esquema=ResultadoAnalisis,
        system_instruction=system_instruction,
        contenido=contenido,
        documento_id=str(documento["id"]),
        sb_client=sb_client,
        genai_client=genai_client,
        settings=cfg,
        adjuntos=adjuntos_norm,
        prompt_version=PROMPT_VERSION_ANALISIS,
    )
    return resultado


def reanalizar_documento(
    documento: dict[str, Any] | str,
    *,
    sb_client: Any,
    genai_client: Any = None,
    cliente_ia: Any = None,
    settings: Settings | None = None,
    croma: Any | None = None,
    descargador: Any | None = None,
    permitir_http: bool = False,
) -> ResultadoAnalisis:
    """Re-analiza un documento generando nueva versión inmutable en `analisis_ia` (FR-042).

    Rechaza documentos en estado `aprobado`, actualiza `registros` y persiste relaciones
    normativas fusionadas con evidencia literal.
    """
    doc = _obtener_documento(sb_client, documento)
    estado_actual = str(doc.get("estado") or "").strip().lower()
    if estado_actual == EstadoDocumento.aprobado.value:
        raise ValueError(
            f"No se puede re-analizar el documento '{doc.get('id')}' porque ya está aprobado."
        )

    doc_enriquecido = dict(doc)
    texto_ia: str | None = None
    adjuntos_ia: list[tuple[bytes, str]] | None = None
    tiene_texto_limpio = (
        isinstance(doc.get("texto_limpio"), str) and bool(doc["texto_limpio"].strip())
    )
    if not tiene_texto_limpio and (
        croma is not None
        or descargador is not None
        or permitir_http
        or bool(doc.get("archivo_storage_path"))
    ):
        insumo = preparar_entrada(
            doc,
            croma=croma,
            sb_client=sb_client,
            descargador=descargador,
            permitir_http=permitir_http,
        )
        texto_ia = construir_texto_para_ia(insumo)
        pdfs = extraer_pdfs_para_ia(insumo)
        if pdfs:
            adjuntos_ia = [(pdf, "application/pdf") for pdf in pdfs]
        if insumo.titulo_completo and len(insumo.titulo_completo) > len(
            str(doc_enriquecido.get("epigrafe") or "")
        ):
            doc_enriquecido["epigrafe"] = insumo.titulo_completo
        if insumo.amendments_croma:
            pistas_actuales = (
                dict(doc_enriquecido["pistas"])
                if isinstance(doc_enriquecido.get("pistas"), dict)
                else {}
            )
            if not pistas_actuales.get("amendments"):
                pistas_actuales["amendments"] = insumo.amendments_croma
                doc_enriquecido["pistas"] = pistas_actuales

    analisis = ejecutar_analisis_documento(
        doc_enriquecido,
        sb_client=sb_client,
        genai_client=genai_client,
        cliente_ia=cliente_ia,
        settings=settings,
        croma=croma,
        descargador=descargador,
        permitir_http=permitir_http,
        texto=texto_ia,
        adjuntos=adjuntos_ia,
    )

    crear_o_actualizar_registro_pendiente(sb_client, doc_enriquecido, analisis)

    pistas_raw = doc_enriquecido.get("pistas")
    pistas: dict[str, Any] = pistas_raw if isinstance(pistas_raw, dict) else {}
    relaciones_croma = extraer_relaciones_croma(pistas)
    texto_fuente = "\n".join(
        parte
        for parte in (analisis.highlights_raw, analisis.objeto, doc_enriquecido.get("epigrafe"))
        if isinstance(parte, str) and parte.strip()
    )
    relaciones_regex = detectar_relaciones_regex(texto_fuente, campo_fuente="Highlights")
    relaciones_fusionadas = fusionar_relaciones(
        relaciones_croma,
        list(analisis.relaciones),
        relaciones_regex,
    )
    if relaciones_fusionadas:
        persistir_relaciones_normativas(
            sb_client,
            origen_documento_id=str(doc_enriquecido["id"]),
            relaciones=relaciones_fusionadas,
        )

    return analisis
