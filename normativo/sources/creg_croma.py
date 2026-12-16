"""Scraper primario de CREG vía Croma API con respaldo HTML."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Literal

from normativo.sources.base import AnexoCrudo, ItemCrudo, RelacionCruda
from normativo.sources.croma_client import CromaCuotaAgotadaError, RespuestaCroma

SOLAPAMIENTO_DIAS_DEFAULT = 14

_KINDS_DEFAULT: tuple[str, ...] = (
    "resolution",
    "particular_resolution",
    "draft_resolution",
    "circular",
)

_FUENTE_IDS_DEFAULT: dict[str, str] = {
    "resolution": "creg_resoluciones",
    "particular_resolution": "creg_actos_particulares",
    "draft_resolution": "creg_proyectos",
    "circular": "creg_circulares",
}

_MAPA_RELACION: dict[
    str,
    Literal[
        "modifica",
        "adiciona",
        "deroga",
        "subroga",
        "sustituye",
        "referencia",
        "relacionado",
    ],
] = {
    "modifies": "modifica",
    "modifica": "modifica",
    "adds": "adiciona",
    "adiciona": "adiciona",
    "repeals": "deroga",
    "deroga": "deroga",
    "subrogates": "subroga",
    "subroga": "subroga",
    "substitutes": "sustituye",
    "sustituye": "sustituye",
    "references": "referencia",
    "referencia": "referencia",
}


def _parsear_fecha(valor: str | None) -> date | None:
    if not valor:
        return None
    try:
        return date.fromisoformat(valor[:10])
    except ValueError:
        return None


class ScraperCregCroma:
    """Captura actos regulatorios de CREG usando Croma API con fallback HTML."""

    nombre: str = "creg_croma"
    grupo: str = "creg"

    def __init__(
        self,
        croma: Any = None,
        *,
        cliente: Any = None,
        fuente_ids: dict[str, str] | None = None,
        respaldo_html: Any = None,
        solapamiento_dias: int = SOLAPAMIENTO_DIAS_DEFAULT,
    ) -> None:
        instancia = croma if croma is not None else cliente
        if instancia is None:
            raise ValueError("Se requiere una instancia de cliente Croma")
        self._croma = instancia
        self.fuente_ids = {**_FUENTE_IDS_DEFAULT, **(fuente_ids or {})}
        self.respaldo_html = respaldo_html
        self.solapamiento_dias = solapamiento_dias

    def _buscar_actos(self, *, kind: str, issued_from: str | None) -> RespuestaCroma:
        if hasattr(self._croma, "buscar_actos_creg"):
            return self._croma.buscar_actos_creg(kind=kind, issued_from=issued_from)
        payload: dict[str, Any] = {"kind": kind}
        if issued_from is not None:
            payload["issued_from"] = issued_from
        return self._croma.post("/co/creg/acts-search/v1", payload)

    def _obtener_detalle(self, act_id: str) -> dict[str, Any] | None:
        if hasattr(self._croma, "obtener_acto_creg"):
            resp = self._croma.obtener_acto_creg(act_id)
        else:
            resp = self._croma.post(
                "/co/creg/act/v1",
                {"id": act_id, "offset": 0, "limit": 200000},
            )
        act = resp.data.get("act")
        if isinstance(act, dict) and act.get("id") == act_id:
            return act
        return None

    def _mapear_item(self, resumen: dict[str, Any], kind: str) -> ItemCrudo:
        act_id = str(resumen.get("id") or "")
        detalle = self._obtener_detalle(act_id) if act_id else None
        datos = {**resumen, **(detalle or {})}

        issued_at_str = datos.get("issued_at")
        published_at_str = datos.get("published_at")
        gazette_date_str = datos.get("gazette_date")
        pub_efectiva_str = gazette_date_str or published_at_str

        fecha_emision = _parsear_fecha(issued_at_str)
        fecha_publicacion = _parsear_fecha(pub_efectiva_str)
        alerta_desfase = bool(
            fecha_emision is not None
            and fecha_publicacion is not None
            and fecha_emision != fecha_publicacion
        )

        pistas: dict[str, Any] = {
            "croma_id": act_id or None,
            "kind": kind,
            "series": datos.get("series"),
            "year": datos.get("year"),
            "issued_at": issued_at_str,
            "published_at": published_at_str,
            "gazette_date": gazette_date_str,
            "fecha_emision": issued_at_str,
            "fecha_publicacion": pub_efectiva_str,
            "alerta_desfase_fechas": alerta_desfase,
        }
        if kind == "particular_resolution":
            pistas["acto_particular"] = True

        anexos: list[AnexoCrudo] = []
        for doc in datos.get("documents") or []:
            if not isinstance(doc, dict):
                continue
            nombre = str(doc.get("name") or "")
            url = str(doc.get("source_document_url") or doc.get("document_url") or "")
            if not nombre or not url:
                continue
            tipo_anexo: Literal["memoria_justificativa", "anexo"] = (
                "memoria_justificativa" if "documento_creg" in nombre.lower() else "anexo"
            )
            anexos.append(
                AnexoCrudo(
                    tipo=tipo_anexo,
                    nombre=nombre,
                    url=url,
                    formato=doc.get("format"),
                    bytes_size=doc.get("bytes"),
                )
            )

        relaciones: list[RelacionCruda] = []
        for enmienda in datos.get("amendments") or []:
            if not isinstance(enmienda, dict):
                continue
            evidencia = str(enmienda.get("evidence") or "").strip()
            if not evidencia:
                continue
            tipo_raw = str(enmienda.get("type") or "").lower()
            tipo_rel = _MAPA_RELACION.get(tipo_raw, "relacionado")
            relaciones.append(
                RelacionCruda(
                    tipo_relacion=tipo_rel,
                    destino_texto=str(enmienda.get("target") or ""),
                    detalle=enmienda.get("detail"),
                    campo_fuente="Croma_Amendments",
                    evidencia=evidencia,
                )
            )

        content = datos.get("content")
        texto_limpio = content.get("text") if isinstance(content, dict) else None

        tipo_norma = "Circular" if kind == "circular" else "Resolución"
        tipo_documento: Literal["proyecto", "definitivo"] = (
            "proyecto" if kind == "draft_resolution" else "definitivo"
        )

        return ItemCrudo(
            fuente_id=self.fuente_ids.get(kind, f"creg_{kind}"),
            entidad_emisora="CREG",
            tipo_norma=tipo_norma,
            tipo_documento=tipo_documento,
            numero=str(datos.get("number") or "N/A"),
            epigrafe=datos.get("title"),
            fecha_emision=fecha_emision,
            fecha_publicacion=fecha_publicacion,
            comentarios_hasta=_parsear_fecha(datos.get("comments_until")),
            seccion_origen=kind,
            url_ubicacion=datos.get("official_url"),
            texto_limpio=texto_limpio,
            pistas=pistas,
            anexos=anexos,
            relaciones_previas=relaciones,
        )

    def listar(
        self,
        *,
        desde: date | None = None,
        kinds: tuple[str, ...] = _KINDS_DEFAULT,
    ) -> list[ItemCrudo]:
        """Lista actos de CREG desde Croma API, activando respaldo HTML ante HTTP 402."""
        issued_from = (
            (desde - timedelta(days=self.solapamiento_dias)).isoformat()
            if desde is not None
            else None
        )
        items: list[ItemCrudo] = []
        try:
            for kind in kinds:
                resp = self._buscar_actos(kind=kind, issued_from=issued_from)
                for resumen in resp.data.get("results") or []:
                    if isinstance(resumen, dict):
                        items.append(self._mapear_item(resumen, kind))
        except CromaCuotaAgotadaError:
            if self.respaldo_html is not None:
                return self.respaldo_html.listar(desde=desde)
            raise
        return items
