"""Reglas deterministas de título y protección de actos particulares (T035)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from pydantic import BaseModel, Field

from normativo.ia.esquemas import CategoriaExclusion
from normativo.pipeline.pistas import PistasInterpretadas, interpretar_pistas

_ACTO_PARTICULAR_RE = re.compile(
    r"\b("
    r"mercado\s+relevante|"
    r"cargo\s+de\s+distribucion|"
    r"cargo\s+de\s+comercializacion|"
    r"cargo\s+de\s+transporte|"
    r"resolucion\s+tarifaria\s+particular|"
    r"tarifaria\s+particular|"
    r"solicitud\s+particular|"
    r"recurso\s+de\s+reposicion"
    r")\b"
)

_REGLAS_EXCLUSION: tuple[tuple[str, CategoriaExclusion, re.Pattern[str]], ...] = (
    (
        "giro_pago",
        CategoriaExclusion.giro_pago,
        re.compile(
            r"\b("
            r"giro\s+de\s+recursos|"
            r"giros?|"
            r"orden\s+de\s+pago|"
            r"pagos?\s+de\s+subsidios?|"
            r"desembolsos?|"
            r"foes"
            r")\b"
        ),
    ),
    (
        "administrativo_entidad",
        CategoriaExclusion.administrativo_entidad,
        re.compile(
            r"\b("
            r"nombramientos?|"
            r"asuntos?\s+laborales?|"
            r"planta\s+de\s+personal|"
            r"vacaciones|"
            r"licencia\s+no\s+remunerada|"
            r"comision\s+de\s+servicios|"
            r"manual\s+de\s+funciones|"
            r"encargo\s+de\s+funciones"
            r")\b"
        ),
    ),
    (
        "fuera_de_alcance_mineria",
        CategoriaExclusion.fuera_de_alcance,
        re.compile(
            r"\b("
            r"regalias\s+mineras|"
            r"titulos?\s+mineros?|"
            r"concesion\s+minera|"
            r"sector\s+minero|"
            r"actividad\s+minera|"
            r"codigo\s+de\s+minas|"
            r"mineria"
            r")\b"
        ),
    ),
    (
        "informativo",
        CategoriaExclusion.informativo,
        re.compile(
            r"\b("
            r"ventana\s+de\s+mantenimiento|"
            r"mantenimiento\s+programado|"
            r"precios?\s+de\s+referencia|"
            r"boletin\s+diario|"
            r"boletin\s+semanal|"
            r"aviso\s+informativo"
            r")\b"
        ),
    ),
)


def _normalizar_texto(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto)
    limpio = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", limpio).strip().lower()


class SenalReglas(BaseModel):
    """Señal de pre-filtro generada por reglas; nunca descarta un documento por sí sola."""

    propone_excluir: bool = False
    categoria_exclusion: CategoriaExclusion | None = None
    es_acto_particular: bool = False
    motivo: str | None = None
    reglas_disparadas: list[str] = Field(default_factory=list)


def evaluar_reglas_titulo(
    documento: dict[str, Any],
    *,
    pistas_interpretadas: PistasInterpretadas | None = None,
) -> SenalReglas:
    """Evalúa título, epígrafe, objeto y pistas para emitir señales conservadoras de triage."""
    pistas = (
        pistas_interpretadas
        if pistas_interpretadas is not None
        else interpretar_pistas(documento)
    )

    fragmentos = [
        str(documento.get("epigrafe") or ""),
        str(documento.get("titulo") or ""),
        str(documento.get("objeto") or ""),
    ]
    texto = _normalizar_texto(" ".join(fragmentos))

    es_particular = pistas.acto_particular_sugerido or bool(
        texto and _ACTO_PARTICULAR_RE.search(texto)
    )
    if es_particular:
        reglas: list[str] = []
        if pistas.acto_particular_sugerido:
            reglas.append("pista_acto_particular")
        if texto and _ACTO_PARTICULAR_RE.search(texto):
            reglas.append("titulo_acto_particular")
        return SenalReglas(
            propone_excluir=False,
            categoria_exclusion=None,
            es_acto_particular=True,
            motivo="Acto administrativo particular detectado; no se propone exclusión.",
            reglas_disparadas=reglas,
        )

    for nombre_regla, categoria, patron in _REGLAS_EXCLUSION:
        if texto and patron.search(texto):
            return SenalReglas(
                propone_excluir=True,
                categoria_exclusion=categoria,
                es_acto_particular=False,
                motivo=f"Coincidencia con regla de exclusión '{nombre_regla}'.",
                reglas_disparadas=[nombre_regla],
            )

    if pistas.exclusion_sugerida is not None:
        return SenalReglas(
            propone_excluir=True,
            categoria_exclusion=pistas.exclusion_sugerida,
            es_acto_particular=False,
            motivo="Exclusión sugerida por las pistas estructuradas de la fuente.",
            reglas_disparadas=[f"pista_{pistas.exclusion_sugerida.value}"],
        )

    return SenalReglas()
