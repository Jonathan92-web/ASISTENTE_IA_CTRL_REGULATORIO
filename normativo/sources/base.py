"""Contratos base e interfaces comunes para los scrapers de fuentes normativas."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field, field_validator


class AnexoCrudo(BaseModel):
    """Documento anexo o complementario asociado a un acto normativo."""

    tipo: Literal[
        "memoria_justificativa",
        "anexo",
        "formulario_comentarios",
        "matriz_respuesta",
    ] = "anexo"
    nombre: str
    url: str
    formato: str | None = None
    bytes_size: int | None = None


class RelacionCruda(BaseModel):
    """Relación normativa detectada directamente en los metadatos o texto fuente."""

    tipo_relacion: Literal[
        "modifica",
        "adiciona",
        "deroga",
        "subroga",
        "sustituye",
        "referencia",
        "relacionado",
    ]
    destino_texto: str
    destino_clave: str | None = None
    detalle: str | None = None
    campo_fuente: str = "Croma_Amendments"
    evidencia: str

    @field_validator("evidencia")
    @classmethod
    def validar_evidencia_no_vacia(cls, valor: str) -> str:
        """Exige evidencia textual no vacía ni compuesta solo por espacios."""
        if not valor.strip():
            raise ValueError("La evidencia textual de la relación no puede estar vacía")
        return valor


class ItemCrudo(BaseModel):
    """Representación normalizada de entrada producida por cualquier scraper."""

    fuente_id: str
    entidad_emisora: str
    tipo_norma: str
    tipo_documento: Literal["proyecto", "definitivo"]
    numero: str
    epigrafe: str | None = None
    objeto: str | None = None
    fecha_emision: date | None = None
    fecha_publicacion: date | None = None
    fecha_publicacion_precision: Literal["dia", "mes"] = "dia"
    comentarios_desde: date | None = None
    comentarios_hasta: date | None = None
    seccion_origen: str | None = None
    url_ubicacion: str | None = None
    urls_ubicacion: list[str] = Field(default_factory=list)
    texto_limpio: str | None = None
    pistas: dict[str, Any] = Field(default_factory=dict)
    anexos: list[AnexoCrudo] = Field(default_factory=list)
    relaciones_previas: list[RelacionCruda] = Field(default_factory=list)
    destino_tabla: Literal["documentos", "proyectos_ley"] = "documentos"
    omitir_actualizacion_si_existe: bool = False


class Scraper(Protocol):
    """Interfaz común que deben cumplir todas las fuentes de ingesta."""

    nombre: str
    grupo: str

    def listar(self, *, desde: date | None = None) -> list[ItemCrudo]:
        """Obtiene los ítems publicados desde la fecha indicada (o recientes si es None)."""
        ...
