"""Scraper de respaldo HTML para CREG (Alejandría y Portal CREG)."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime
from html.parser import HTMLParser
from typing import Any, Literal
from urllib.parse import urljoin

from normativo.sources.base import ItemCrudo
from normativo.sources.http import ClienteHttpScrapling

URL_ALEJANDRIA_RESOLUCIONES = (
    "https://gestornormativo.creg.gov.co/gestor/entorno/resoluciones_por_orden_cronologico.html"
)
URL_PORTAL_CIRCULARES = (
    "https://creg.gov.co/loader.php?lServicio=Documentos&lFuncion=infoCategoriaConsumo&tipo=CI"
)

_ENLACES_MENU_ALEJANDRIA = {
    "index.htm",
    "resoluciones_por_orden_cronologico.html",
    "proyectos_resolucion_por_orden_cronologico.html",
    "circulares_por_orden_cronologico.html",
}

_RE_NUMERO_CREG = re.compile(
    r"(?:Resoluci[oó]n|Circular)(?:\s+CREG)?\s+(\d+(?:\s+\d+)?)",
    re.IGNORECASE,
)


class _TablaLinksParser(HTMLParser):
    """Extrae filas `(texto_celdas, href, texto_link)` de tablas HTML."""

    def __init__(self) -> None:
        super().__init__()
        self._en_tr = False
        self._en_td = False
        self._en_a = False
        self._celdas: list[str] = []
        self._celda_actual: list[str] = []
        self._href_actual: str | None = None
        self._texto_a: list[str] = []
        self.filas: list[tuple[list[str], str, str]] = []
        self._links_fila: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "tr":
            self._en_tr = True
            self._celdas = []
            self._links_fila = []
        elif tag == "td" and self._en_tr:
            self._en_td = True
            self._celda_actual = []
        elif tag == "a" and self._en_tr:
            self._en_a = True
            self._href_actual = attr_map.get("href")
            self._texto_a = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._en_a:
            self._en_a = False
            if self._href_actual:
                self._links_fila.append((self._href_actual, "".join(self._texto_a).strip()))
            self._href_actual = None
        elif tag == "td" and self._en_td:
            self._en_td = False
            self._celdas.append("".join(self._celda_actual).strip())
        elif tag == "tr" and self._en_tr:
            self._en_tr = False
            for href, texto in self._links_fila:
                self.filas.append((list(self._celdas), href, texto))

    def handle_data(self, data: str) -> None:
        if self._en_td:
            self._celda_actual.append(data)
        if self._en_a:
            self._texto_a.append(data)


class _ListaCircularesParser(HTMLParser):
    """Extrae ítems `<li>` con fecha `<span>` y enlace `<a href=...>`."""

    def __init__(self) -> None:
        super().__init__()
        self._en_li = False
        self._en_span = False
        self._en_a = False
        self._fecha_txt: list[str] = []
        self._href_actual: str | None = None
        self._texto_a: list[str] = []
        self.elementos: list[tuple[str, str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "li":
            self._en_li = True
            self._fecha_txt = []
            self._href_actual = None
            self._texto_a = []
        elif tag == "span" and self._en_li:
            self._en_span = True
        elif tag == "a" and self._en_li:
            self._en_a = True
            self._href_actual = attr_map.get("href")

    def handle_endtag(self, tag: str) -> None:
        if tag == "span":
            self._en_span = False
        elif tag == "a":
            self._en_a = False
        elif tag == "li" and self._en_li:
            self._en_li = False
            if self._href_actual:
                self.elementos.append(
                    (
                        "".join(self._fecha_txt).strip(),
                        self._href_actual,
                        "".join(self._texto_a).strip(),
                    )
                )

    def handle_data(self, data: str) -> None:
        if self._en_span:
            self._fecha_txt.append(data)
        if self._en_a:
            self._texto_a.append(data)


def _extraer_numero(texto: str) -> str:
    match = _RE_NUMERO_CREG.search(texto)
    if match:
        return " ".join(match.group(1).split())
    return "N/A"


def _parsear_fecha_flexible(texto: str) -> date | None:
    limpio = texto.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(limpio, fmt).date()
        except ValueError:
            continue
    return None


def parsear_listado_alejandria(
    html: str,
    *,
    url_base: str = URL_ALEJANDRIA_RESOLUCIONES,
    tipo_documento: Literal["proyecto", "definitivo"] = "definitivo",
    fuente_id: str = "creg_html",
) -> list[ItemCrudo]:
    """Parsea el listado cronológico HTML de Alejandría filtrando enlaces de navegación."""
    parser = _TablaLinksParser()
    parser.feed(html)
    items: list[ItemCrudo] = []
    for celdas, href, texto in parser.filas:
        href_limpio = href.strip()
        if (
            not href_limpio
            or href_limpio.startswith("#")
            or href_limpio.lower().startswith("javascript:")
            or href_limpio in _ENLACES_MENU_ALEJANDRIA
        ):
            continue
        url_abs = urljoin(url_base, href_limpio)
        fecha_pub = _parsear_fecha_flexible(celdas[0]) if celdas else None
        items.append(
            ItemCrudo(
                fuente_id=fuente_id,
                entidad_emisora="CREG",
                tipo_norma="Resolución",
                tipo_documento=tipo_documento,
                numero=_extraer_numero(texto),
                epigrafe=texto or None,
                fecha_publicacion=fecha_pub,
                seccion_origen="alejandria",
                url_ubicacion=url_abs,
                pistas={"fuente_respaldo": "creg_alejandria"},
            )
        )
    return items


def parsear_circulares_portal(
    html: str,
    *,
    url_base: str = URL_PORTAL_CIRCULARES,
    fuente_id: str = "creg_html_circulares",
) -> list[ItemCrudo]:
    """Parsea el listado de circulares del portal CREG (`BajarArchivo.php`)."""
    parser = _ListaCircularesParser()
    parser.feed(html)
    items: list[ItemCrudo] = []
    for fecha_str, href, texto in parser.elementos:
        if "BajarArchivo.php" not in href:
            continue
        url_abs = urljoin(url_base, href.strip())
        items.append(
            ItemCrudo(
                fuente_id=fuente_id,
                entidad_emisora="CREG",
                tipo_norma="Circular",
                tipo_documento="definitivo",
                numero=_extraer_numero(texto),
                epigrafe=texto or None,
                fecha_publicacion=_parsear_fecha_flexible(fecha_str),
                seccion_origen="portal_circulares",
                url_ubicacion=url_abs,
                pistas={"fuente_respaldo": "creg_portal_circulares"},
            )
        )
    return items


class ScraperCregHtml:
    """Scraper HTML de respaldo para CREG usando `ClienteHttpScrapling`."""

    nombre: str = "creg_html"
    grupo: str = "creg"

    def __init__(
        self,
        http: ClienteHttpScrapling | None = None,
        *,
        fetcher: Callable[[str], Any] | None = None,
        fuente_ids: dict[str, str] | None = None,
    ) -> None:
        self._fetcher = fetcher
        self._http = http if (http is not None or fetcher is not None) else ClienteHttpScrapling()
        self.fuente_ids = fuente_ids or {}

    def _obtener_html(self, url: str) -> str:
        if self._fetcher is not None:
            res = self._fetcher(url)
        else:
            assert self._http is not None
            res = self._http.obtener_pagina(url)

        if isinstance(res, str):
            return res
        html = getattr(res, "html_content", None)
        if isinstance(html, str):
            return html
        texto = getattr(res, "text", None)
        if isinstance(texto, str):
            return texto
        return str(res)

    def listar(self, *, desde: date | None = None) -> list[ItemCrudo]:
        """Obtiene resoluciones de Alejandría y circulares del portal CREG."""
        html_res = self._obtener_html(URL_ALEJANDRIA_RESOLUCIONES)
        items_res = parsear_listado_alejandria(
            html_res,
            url_base=URL_ALEJANDRIA_RESOLUCIONES,
            tipo_documento="definitivo",
            fuente_id=self.fuente_ids.get("resolution", "creg_html"),
        )

        html_circ = self._obtener_html(URL_PORTAL_CIRCULARES)
        items_circ = parsear_circulares_portal(
            html_circ,
            url_base=URL_PORTAL_CIRCULARES,
            fuente_id=self.fuente_ids.get("circular", "creg_html_circulares"),
        )

        todos = items_res + items_circ
        if desde is None:
            return todos
        return [
            item
            for item in todos
            if item.fecha_publicacion is None or item.fecha_publicacion >= desde
        ]
