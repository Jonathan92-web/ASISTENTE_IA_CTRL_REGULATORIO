"""Etapa de triage conservador con uso de pistas, reglas deterministas y escalado."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from normativo.config import Settings, cargar_configuracion
from normativo.ia.esquemas import EtapaIA, ResultadoTriage, TriageDecision
from normativo.pipeline.pistas import PistasInterpretadas, interpretar_pistas
from normativo.pipeline.reglas import SenalReglas, evaluar_reglas_titulo

PROMPT_VERSION_TRIAGE = "triage.v1"
UMBRAL_ESCALADO_CONFIANZA = 0.70
MAX_CARACTERES_EXTRACTO_TRIAGE = 4_000

_RUTA_PROMPT_TRIAGE = (
    Path(__file__).resolve().parent.parent / "ia" / "prompts" / "triage.v1.md"
)


def cargar_prompt_triage() -> str:
    """Lee la instrucción de sistema versionada para la etapa de triage."""
    return _RUTA_PROMPT_TRIAGE.read_text(encoding="utf-8")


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


def _construir_contenido_triage(
    documento: dict[str, Any],
    pistas_interp: PistasInterpretadas,
    senal_reglas: SenalReglas,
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
        f"URL de ubicación: {documento.get('url_ubicacion') or 'N/D'}",
    ]
    pistas_crudas = documento.get("pistas")
    if isinstance(pistas_crudas, dict) and pistas_crudas:
        partes.append(f"Pistas de la fuente: {json.dumps(pistas_crudas, ensure_ascii=False)}")

    resumen_pistas = {
        "servicio_sugerido": (
            pistas_interp.servicio_sugerido.value if pistas_interp.servicio_sugerido else None
        ),
        "acto_particular_sugerido": pistas_interp.acto_particular_sugerido,
        "pestana_sugerida": (
            pistas_interp.pestana_sugerida.value if pistas_interp.pestana_sugerida else None
        ),
        "exclusion_sugerida": (
            pistas_interp.exclusion_sugerida.value if pistas_interp.exclusion_sugerida else None
        ),
    }
    partes.append(f"Interpretación de pistas: {json.dumps(resumen_pistas, ensure_ascii=False)}")

    resumen_reglas = {
        "propone_excluir": senal_reglas.propone_excluir,
        "categoria_exclusion": (
            senal_reglas.categoria_exclusion.value if senal_reglas.categoria_exclusion else None
        ),
        "es_acto_particular": senal_reglas.es_acto_particular,
    }
    partes.append(f"Señales de reglas de título: {json.dumps(resumen_reglas, ensure_ascii=False)}")

    extracto = texto if texto is not None else documento.get("texto_limpio")
    if isinstance(extracto, str) and extracto.strip():
        partes.append(
            f"\nExtracto del documento:\n{extracto.strip()[:MAX_CARACTERES_EXTRACTO_TRIAGE]}"
        )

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


def ejecutar_triage_documento(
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
) -> ResultadoTriage:
    """Ejecuta el triage conservador de un documento con escalado por baja confianza."""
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
        from normativo.pipeline.entrada import (
            construir_texto_triage,
            extraer_pdfs_para_ia,
            preparar_entrada,
        )

        insumo = preparar_entrada(
            documento,
            croma=croma,
            sb_client=sb_client,
            descargador=descargador,
            permitir_http=permitir_http,
        )
        texto_efectivo = construir_texto_triage(
            insumo, max_caracteres=MAX_CARACTERES_EXTRACTO_TRIAGE
        )
        if not texto_efectivo:
            pdfs = extraer_pdfs_para_ia(insumo)
            if pdfs:
                adjuntos_norm = [(pdf, "application/pdf") for pdf in pdfs]

    cfg = settings or cargar_configuracion()
    pistas_interp = interpretar_pistas(documento)
    senal_reglas = evaluar_reglas_titulo(documento, pistas_interpretadas=pistas_interp)
    system_instruction = cargar_prompt_triage()
    contenido = _construir_contenido_triage(
        documento, pistas_interp, senal_reglas, texto=texto_efectivo
    )
    doc_id = str(documento["id"])

    resultado: ResultadoTriage = _invocar_ia(
        cliente_ia,
        etapa=EtapaIA.triage,
        esquema=ResultadoTriage,
        system_instruction=system_instruction,
        contenido=contenido,
        documento_id=doc_id,
        sb_client=sb_client,
        genai_client=genai_client,
        settings=cfg,
        adjuntos=adjuntos_norm,
        prompt_version=PROMPT_VERSION_TRIAGE,
    )

    if resultado.confianza < UMBRAL_ESCALADO_CONFIANZA:
        settings_escalado = cfg.model_copy(
            update={
                "gemini_model_triage": cfg.obtener_modelo_por_rol("analisis"),
                "gemini_thinking_triage": cfg.obtener_thinking_por_rol("analisis"),
            }
        )
        resultado = _invocar_ia(
            cliente_ia,
            etapa=EtapaIA.triage,
            esquema=ResultadoTriage,
            system_instruction=system_instruction,
            contenido=contenido,
            documento_id=doc_id,
            sb_client=sb_client,
            genai_client=genai_client,
            settings=settings_escalado,
            adjuntos=adjuntos_norm,
            prompt_version=PROMPT_VERSION_TRIAGE,
        )

    es_particular = bool(
        pistas_interp.acto_particular_sugerido
        or senal_reglas.es_acto_particular
        or resultado.acto_particular
    )
    if es_particular:
        if resultado.decision == TriageDecision.excluir:
            resultado = resultado.model_copy(
                update={
                    "decision": TriageDecision.dudoso,
                    "categoria": None,
                    "acto_particular": True,
                }
            )
        elif not resultado.acto_particular:
            resultado = resultado.model_copy(update={"acto_particular": True})

    return resultado
