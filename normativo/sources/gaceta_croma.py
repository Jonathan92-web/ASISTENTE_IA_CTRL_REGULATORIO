"""Scraper de Gaceta del Congreso vía Croma API (`/co/imprenta/gaceta-documents-search/v1`)."""

from __future__ import annotations

import unicodedata
from datetime import date
from typing import Any

from normativo.sources.base import ItemCrudo
from normativo.sources.croma_client import RespuestaCroma

PER_PAGE_GACETA = 50

TERMINOS_ENERGETICOS_GACETA: tuple[str, ...] = (
    "energía",
    "gas",
    "hidrógeno",
)

_PALABRAS_CLAVE_FILTRO: tuple[str, ...] = (
    "energia electrica",
    "gas natural",
    "glp",
    "hidrogeno",
    "creg",
    "upme",
    "tarifas energia",
    "transicion energetica",
    "almacenamiento de energia",
    "sector energetico",
    "electricidad",
    "gas combustible",
)


def _normalizar_texto(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto)
    sin_acentos = "".join(c for c in descompuesto if not unicodedata.combining(c))
    return sin_acentos.lower()


def _es_relevante_energetico(doc: dict[str, Any], terminos: tuple[str, ...]) -> bool:
    cuerpo = _normalizar_texto(f"{doc.get('title') or ''} {doc.get('summary') or ''}")
    claves = {_normalizar_texto(t) for t in terminos} | set(_PALABRAS_CLAVE_FILTRO)
    return any(clave in cuerpo for clave in claves if clave)


def _parsear_fecha(valor: str | None) -> date | None:
    if not valor:
        return None
    try:
        return date.fromisoformat(valor[:10])
    except ValueError:
        return None


class ScraperGacetaCroma:
    """Consulta la Gaceta del Congreso en Croma API y filtra proyectos energéticos."""

    nombre: str = "gaceta_croma"
    grupo: str = "congreso"

    def __init__(
        self,
        croma: Any = None,
        *,
        cliente: Any = None,
        fuente_id: str = "00000000-0000-4000-8000-000000000018",
        terminos: tuple[str, ...] = TERMINOS_ENERGETICOS_GACETA,
    ) -> None:
        instancia = croma if croma is not None else cliente
        if instancia is None:
            raise ValueError("Se requiere una instancia de cliente Croma")
        self._croma = instancia
        self.fuente_id = fuente_id
        self.terminos = terminos

    def _buscar_gaceta(self, *, query: str, published_from: str | None) -> RespuestaCroma:
        if hasattr(self._croma, "buscar_gaceta_congreso"):
            return self._croma.buscar_gaceta_congreso(
                query=query,
                published_from=published_from,
                page=1,
                per_page=PER_PAGE_GACETA,
            )
        payload: dict[str, Any] = {"query": query, "page": 1, "per_page": PER_PAGE_GACETA}
        if published_from is not None:
            payload["published_from"] = published_from
        return self._croma.post("/co/imprenta/gaceta-documents-search/v1", payload)

    def listar(self, *, desde: date | None = None) -> list[ItemCrudo]:
        """Busca documentos de Gaceta, aplica filtro energético y deduplica por `id`."""
        published_from = desde.isoformat() if desde is not None else None
        vistos: set[str] = set()
        items: list[ItemCrudo] = []

        for termino in self.terminos:
            resp = self._buscar_gaceta(query=termino, published_from=published_from)
            for doc in resp.data.get("results") or []:
                if not isinstance(doc, dict):
                    continue
                doc_id = str(doc.get("id") or "")
                if doc_id and doc_id in vistos:
                    continue
                if not _es_relevante_energetico(doc, self.terminos):
                    continue
                if doc_id:
                    vistos.add(doc_id)

                items.append(
                    ItemCrudo(
                        fuente_id=self.fuente_id,
                        entidad_emisora="CR",
                        tipo_norma="Proyecto de Ley",
                        tipo_documento="proyecto",
                        numero=str(doc.get("bill_number") or "N/A"),
                        epigrafe=doc.get("title"),
                        fecha_publicacion=_parsear_fecha(doc.get("published_at")),
                        seccion_origen=doc.get("chamber"),
                        url_ubicacion=doc.get("official_url"),
                        destino_tabla="proyectos_ley",
                        pistas={
                            "croma_id": doc_id or None,
                            "bill_number": doc.get("bill_number"),
                            "bill_year": doc.get("bill_year"),
                            "bill_chamber": doc.get("bill_chamber"),
                            "chamber": doc.get("chamber"),
                            "gaceta_id": doc.get("gaceta_id"),
                            "gaceta_number": doc.get("gaceta_number"),
                            "kind": doc.get("kind"),
                            "summary": doc.get("summary"),
                        },
                    )
                )
        return items
