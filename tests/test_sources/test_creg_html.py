"""Pruebas TDD para el respaldo HTML de CREG (`normativo.sources.creg`)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from normativo.sources.creg import (
    ScraperCregHtml,
    parsear_circulares_portal,
    parsear_listado_alejandria,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_parsear_listado_alejandria_filtra_menu_y_extrae_resoluciones() -> None:
    html = (FIXTURES / "creg_alejandria_resoluciones.html").read_text(encoding="utf-8")
    url_base = "https://gestornormativo.creg.gov.co/gestor/entorno/resoluciones_por_orden_cronologico.html"

    items = parsear_listado_alejandria(html, url_base=url_base, tipo_documento="definitivo")

    assert len(items) == 3
    numeros = [it.numero for it in items]
    assert "101 147" in numeros
    assert "102 028" in numeros
    assert "501 212" in numeros
    assert all(
        it.url_ubicacion and it.url_ubicacion.startswith("https://gestornormativo.creg.gov.co/")
        for it in items
    )
    assert not any("index.htm" in (it.url_ubicacion or "") for it in items)


def test_parsear_circulares_portal_extrae_enlaces_bajar_archivo() -> None:
    html = (FIXTURES / "creg_portal_circulares_loader.html").read_text(encoding="utf-8")
    url_base = "https://creg.gov.co/loader.php?lServicio=Documentos&lFuncion=infoCategoriaConsumo&tipo=CI"

    items = parsear_circulares_portal(html, url_base=url_base)

    assert len(items) == 2
    assert items[0].tipo_norma == "Circular"
    assert items[0].numero == "373"
    assert "BajarArchivo.php?ArId=99373" in (items[0].url_ubicacion or "")


def test_scraper_creg_html_usa_http_inyectado() -> None:
    html_res = (FIXTURES / "creg_alejandria_resoluciones.html").read_text(encoding="utf-8")
    html_circ = (FIXTURES / "creg_portal_circulares_loader.html").read_text(encoding="utf-8")

    class _HttpFalso:
        def obtener_pagina(self, url: str) -> SimpleNamespace:
            if "loader.php" in url:
                return SimpleNamespace(text=html_circ, body=html_circ.encode("utf-8"))
            return SimpleNamespace(text=html_res, body=html_res.encode("utf-8"))

    scraper = ScraperCregHtml(http=_HttpFalso())
    items = scraper.listar()

    assert len(items) >= 5
    assert any(it.tipo_norma == "Circular" for it in items)
