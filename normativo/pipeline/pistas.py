"""Interpretación determinista de pistas estructurales entregadas por las fuentes (T097)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from pydantic import BaseModel, Field

from normativo.ia.esquemas import CategoriaExclusion, PestanaFlujo, Servicio

_MAPA_SERIES_CREG: dict[str, Servicio] = {
    "101": Servicio.energia_general,
    "701": Servicio.energia_general,
    "102": Servicio.gas_natural,
    "702": Servicio.gas_natural,
    "103": Servicio.glp,
    "703": Servicio.glp,
    "104": Servicio.combustibles_liquidos,
    "704": Servicio.combustibles_liquidos,
    "105": Servicio.todos,
    "705": Servicio.todos,
}

_SERIES_ACTOS_PARTICULARES = {"501", "502"}
_SERIE_PREFIJO_RE = re.compile(r"\b(10[1-5]|50[12]|70[1-5])\b")


def _normalizar_texto(valor: Any) -> str:
    if valor is None:
        return ""
    texto = str(valor).strip()
    if not texto:
        return ""
    sin_tildes = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sin_tildes if not unicodedata.combining(c)).lower()


class PistasInterpretadas(BaseModel):
    """Clasificación sugerida a partir de metadatos estructurados de la fuente."""

    servicio_sugerido: Servicio | None = None
    acto_particular_sugerido: bool = False
    pestana_sugerida: PestanaFlujo | None = None
    exclusion_sugerida: CategoriaExclusion | None = None
    amendments: list[dict[str, Any]] = Field(default_factory=list)
    notas: list[str] = Field(default_factory=list)


def _extraer_serie_creg(pistas: dict[str, Any], numero: str) -> str:
    serie_raw = pistas.get("serie")
    if serie_raw is not None:
        serie_str = str(serie_raw).strip()
        if serie_str:
            return serie_str

    coincidencia = _SERIE_PREFIJO_RE.search(numero)
    return coincidencia.group(1) if coincidencia else ""


def interpretar_pistas(documento: dict[str, Any]) -> PistasInterpretadas:
    """Interpreta las pistas de fuente antes de invocar al modelo de lenguaje."""
    entidad = _normalizar_texto(documento.get("entidad") or documento.get("entidad_emisora"))
    numero = str(documento.get("numero") or "").strip()
    pistas_raw = documento.get("pistas")
    pistas: dict[str, Any] = pistas_raw if isinstance(pistas_raw, dict) else {}

    resultado = PistasInterpretadas()

    amendments_raw = pistas.get("amendments")
    if isinstance(amendments_raw, list):
        resultado.amendments = [item for item in amendments_raw if isinstance(item, dict)]

    kind = _normalizar_texto(pistas.get("kind"))
    serie = _extraer_serie_creg(pistas, numero) if entidad == "creg" else ""

    if serie in _MAPA_SERIES_CREG:
        resultado.servicio_sugerido = _MAPA_SERIES_CREG[serie]
        resultado.notas.append(
            f"Serie CREG {serie} mapeada a servicio {resultado.servicio_sugerido}."
        )

    if serie in _SERIES_ACTOS_PARTICULARES or kind == "particular_resolution":
        resultado.acto_particular_sugerido = True
        resultado.pestana_sugerida = PestanaFlujo.actos_particulares
        resultado.notas.append("Pista de acto particular detectada (no excluible).")
    elif kind == "draft_resolution":
        resultado.pestana_sugerida = PestanaFlujo.proyectos
        resultado.notas.append("Pista draft_resolution dirigida a pestaña proyectos.")

    area = _normalizar_texto(pistas.get("area"))
    sector = _normalizar_texto(pistas.get("sector"))
    if not resultado.acto_particular_sugerido:
        if entidad == "upme" and "miner" in area:
            resultado.exclusion_sugerida = CategoriaExclusion.fuera_de_alcance
            resultado.notas.append("Área UPME de minería fuera de alcance energético.")
        elif entidad == "mme" and "mina" in sector:
            resultado.exclusion_sugerida = CategoriaExclusion.fuera_de_alcance
            resultado.notas.append("Sector MME de minas fuera de alcance energético.")

    tipo_boletin = _normalizar_texto(pistas.get("tipo_boletin"))
    if (
        not resultado.acto_particular_sugerido
        and entidad == "gestor_mercado"
        and ("diario" in tipo_boletin or "semanal" in tipo_boletin)
    ):
        resultado.exclusion_sugerida = CategoriaExclusion.informativo
        resultado.notas.append("Boletín periódico del Gestor del Mercado marcado como informativo.")

    return resultado
