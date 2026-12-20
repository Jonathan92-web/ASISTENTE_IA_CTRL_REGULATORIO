"""Scraper primario de CREG vía Croma API con respaldo HTML."""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Any, Literal

from normativo.db import calcular_alerta_desfase_fechas
from normativo.sources.base import AnexoCrudo, ItemCrudo, RelacionCruda
from normativo.sources.croma_client import CromaCuotaAgotadaError, RespuestaCroma

logger = logging.getLogger(__name__)

_PREPOSICIONES_CORTE = frozenset(
    {"de", "del", "la", "el", "las", "los", "y", "e", "o", "u", "para", "en", "por", "a", "con"}
)
_EPIGRAFE_COMPLETO_RE = re.compile(
    r"(Por\s+(?:medio\s+de\s+la\s+cual|la\s+cual|el\s+cual)\b[^\n]{20,1200}?"
    r"(?:\.(?=\s|$|\n)|\n{2,}))",
    re.IGNORECASE,
)


def _titulo_parece_truncado(titulo: str) -> bool:
    limpio = titulo.strip()
    if not limpio:
        return True
    if limpio.endswith(("...", "…", ",", ";", ":")):
        return True
    ultima_palabra = re.sub(r"[^\wáéíóúüñ]", "", limpio.split()[-1].lower())
    return ultima_palabra in _PREPOSICIONES_CORTE


def _resolver_epigrafe_completo(
    titulo_resumen: Any,
    titulo_detalle: Any,
    texto_limpio: str | None,
) -> str | None:
    """Devuelve el epígrafe más completo evitando truncamientos del resumen de búsqueda."""
    cand_resumen = str(titulo_resumen).strip() if isinstance(titulo_resumen, str) else ""
    cand_detalle = str(titulo_detalle).strip() if isinstance(titulo_detalle, str) else ""

    elegido = cand_detalle if len(cand_detalle) >= len(cand_resumen) else cand_resumen
    if not elegido and not texto_limpio:
        return None

    if (not elegido or _titulo_parece_truncado(elegido)) and isinstance(texto_limpio, str):
        muestra = texto_limpio[:3000]
        match = _EPIGRAFE_COMPLETO_RE.search(muestra)
        if match:
            extraido = re.sub(r"\s+", " ", match.group(1)).strip().rstrip(".,;:")
            if len(extraido) > len(elegido):
                return extraido

    return elegido or None

SOLAPAMIENTO_DIAS_DEFAULT = 14
PER_PAGE_CREG = 50

_KINDS_DEFAULT: tuple[str, ...] = (
    "resolution",
    "particular_resolution",
    "draft_resolution",
    "circular",
)

_FUENTE_IDS_DEFAULT: dict[str, str] = {
    "resolution": "00000000-0000-4000-8000-000000000012",
    "particular_resolution": "00000000-0000-4000-8000-000000000012",
    "draft_resolution": "00000000-0000-4000-8000-000000000013",
    "circular": "00000000-0000-4000-8000-000000000014",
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
        actos_existentes: dict[str, str | None] | None = None,
        max_detalles: int | None = None,
    ) -> None:
        instancia = croma if croma is not None else cliente
        if instancia is None:
            raise ValueError("Se requiere una instancia de cliente Croma")
        self._croma = instancia
        self.fuente_ids = {**_FUENTE_IDS_DEFAULT, **(fuente_ids or {})}
        self.respaldo_html = respaldo_html
        self.solapamiento_dias = solapamiento_dias
        self._actos_existentes = actos_existentes or {}
        self.max_detalles = max_detalles

    def _buscar_actos(
        self,
        *,
        kind: str,
        issued_from: str | None,
        page: int = 1,
    ) -> RespuestaCroma:
        if hasattr(self._croma, "buscar_actos_creg"):
            return self._croma.buscar_actos_creg(
                kind=kind,
                issued_from=issued_from,
                page=page,
                per_page=PER_PAGE_CREG,
            )
        payload: dict[str, Any] = {"kind": kind, "page": page, "per_page": PER_PAGE_CREG}
        if issued_from is not None:
            payload["issued_from"] = issued_from
        return self._croma.post("/co/creg/acts-search/v1", payload)

    def _obtener_detalle(self, act_id: str) -> dict[str, Any] | None:
        if hasattr(self._croma, "obtener_acto_creg"):
            resp = self._croma.obtener_acto_creg(act_id)
        else:
            resp = self._croma.post("/co/creg/act/v1", {"act_id": act_id})
        act = resp.data.get("act")
        if isinstance(act, dict) and (act.get("id") == act_id or act.get("act_id") == act_id):
            return act
        return None

    def _acto_sin_cambios_en_bd(self, act_id: str, resumen: dict[str, Any]) -> bool:
        return (
            act_id in self._actos_existentes
            and self._actos_existentes[act_id] == resumen.get("source_modified_at")
        )

    def _requiere_detalle(self, act_id: str, resumen: dict[str, Any], detalles_usados: int) -> bool:
        if self.max_detalles is not None and detalles_usados >= self.max_detalles:
            return False
        return not self._acto_sin_cambios_en_bd(act_id, resumen)

    def _mapear_item(
        self,
        resumen: dict[str, Any],
        kind: str,
        act_id: str,
        detalle: dict[str, Any] | None,
        *,
        omitir_actualizacion_si_existe: bool = False,
    ) -> ItemCrudo:
        datos = {**resumen, **(detalle or {})}

        issued_at_str = datos.get("issued_at")
        published_at_str = datos.get("published_at")
        gazette_date_str = datos.get("gazette_date")
        pub_efectiva_str = gazette_date_str or published_at_str

        fecha_emision = _parsear_fecha(issued_at_str)
        fecha_publicacion = _parsear_fecha(pub_efectiva_str)
        alerta_desfase = calcular_alerta_desfase_fechas(fecha_emision, fecha_publicacion)

        pistas: dict[str, Any] = {
            "croma_act_id": act_id or None,
            "croma_id": act_id or None,
            "kind": kind,
            "series": datos.get("series"),
            "year": datos.get("year"),
            "issued_at": issued_at_str,
            "published_at": published_at_str,
            "gazette_date": gazette_date_str,
            "source_modified_at": datos.get("source_modified_at"),
            "fecha_emision": issued_at_str,
            "fecha_publicacion": pub_efectiva_str,
            "alerta_desfase_fechas": alerta_desfase,
        }
        if kind == "particular_resolution":
            pistas["acto_particular"] = True
        if detalle is not None:
            pistas["amendments"] = datos.get("amendments") or []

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
        epigrafe = _resolver_epigrafe_completo(
            resumen.get("title"),
            detalle.get("title") if isinstance(detalle, dict) else None,
            texto_limpio if isinstance(texto_limpio, str) else None,
        )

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
            epigrafe=epigrafe,
            fecha_emision=fecha_emision,
            fecha_publicacion=fecha_publicacion,
            comentarios_hasta=_parsear_fecha(datos.get("comments_until")),
            seccion_origen=kind,
            url_ubicacion=datos.get("official_url"),
            texto_limpio=texto_limpio,
            pistas=pistas,
            anexos=anexos,
            relaciones_previas=relaciones,
            omitir_actualizacion_si_existe=omitir_actualizacion_si_existe,
        )

    def listar(
        self,
        *,
        desde: date | None = None,
        kinds: tuple[str, ...] = _KINDS_DEFAULT,
    ) -> list[ItemCrudo]:
        """Lista actos de CREG desde Croma API, activando respaldo HTML ante HTTP 402."""
        ventana_desde = (
            desde - timedelta(days=self.solapamiento_dias) if desde is not None else None
        )
        issued_from = ventana_desde.isoformat() if ventana_desde is not None else None
        items: list[ItemCrudo] = []
        detalles_usados = 0

        try:
            for kind in kinds:
                page = 1
                while True:
                    resp = self._buscar_actos(kind=kind, issued_from=issued_from, page=page)
                    resultados = resp.data.get("results") or []
                    if not isinstance(resultados, list) or not resultados:
                        break

                    cortar_por_fecha = False
                    for resumen in resultados:
                        if not isinstance(resumen, dict):
                            continue
                        fecha_emision = _parsear_fecha(resumen.get("issued_at"))
                        if (
                            ventana_desde is not None
                            and fecha_emision is not None
                            and fecha_emision < ventana_desde
                        ):
                            cortar_por_fecha = True
                            break

                        act_id = str(resumen.get("id") or resumen.get("act_id") or "").strip()
                        if not act_id:
                            logger.warning(
                                "Ítem CREG (%s) omitido por falta de 'id'/'act_id': %s",
                                kind,
                                resumen.get("number") or resumen.get("title"),
                            )
                            continue

                        sin_cambios_bd = self._acto_sin_cambios_en_bd(act_id, resumen)
                        limite_detalles = (
                            self.max_detalles is not None
                            and detalles_usados >= self.max_detalles
                        )
                        omitir_si_existe = sin_cambios_bd or limite_detalles
                        detalle: dict[str, Any] | None = None
                        if not omitir_si_existe:
                            detalle = self._obtener_detalle(act_id)
                            detalles_usados += 1

                        items.append(
                            self._mapear_item(
                                resumen,
                                kind,
                                act_id,
                                detalle,
                                omitir_actualizacion_si_existe=omitir_si_existe,
                            )
                        )

                    total_pages = resp.data.get("total_pages")
                    if (
                        cortar_por_fecha
                        or len(resultados) < PER_PAGE_CREG
                        or (isinstance(total_pages, int) and page >= total_pages)
                    ):
                        break
                    page += 1
        except CromaCuotaAgotadaError:
            if self.respaldo_html is not None:
                return self.respaldo_html.listar(desde=desde)
            raise
        return items
