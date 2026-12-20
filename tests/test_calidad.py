"""Pruebas TDD (rojo primero) para calidad de datos y advertencias de registro."""

from __future__ import annotations

from typing import Any

import pytest

from normativo.pipeline.calidad import (
    AdvertenciaCalidad,
    evaluar_calidad_registro,
    formatear_numero_canonico,
)


@pytest.mark.parametrize(
    ("valor", "tipo_norma", "esperado"),
    [
        ("701154", "resolucion", "701154"),
        ("Res. 101-147", "resolucion", "Res. 101-147"),
        ("", "resolucion", "N/A"),
        ("N/A", "resolucion", "N/A"),
    ],
)
def test_formatear_numero_canonico(valor: str, tipo_norma: str, esperado: str) -> None:
    assert formatear_numero_canonico(valor, tipo_norma=tipo_norma) == esperado


def _codigos(advertencias: list[AdvertenciaCalidad]) -> set[str]:
    return {adv.codigo for adv in advertencias}


def test_evaluar_calidad_detecta_campos_vacios_y_tracking() -> None:
    registro: dict[str, Any] = {
        "numero": "",
        "efecto": "",
        "titulo": "Resolución sobre tarifas de distribución",
        "url_ubicacion": "https://gestornormativo.creg.gov.co/norma?utm_source=boletin&_gl=123",
        "fecha_emision": "2026-12-01",
        "fecha_publicacion": "2026-12-02",
    }
    codigos = _codigos(evaluar_calidad_registro(registro))
    assert "numero_vacio" in codigos
    assert "efecto_vacio" in codigos
    assert "url_con_tracking" in codigos


def test_evaluar_calidad_detecta_discrepancia_url_y_titulo() -> None:
    reg_url: dict[str, Any] = {
        "numero": "40583",
        "efecto": "modifica",
        "titulo": "Resolución 40583 de 2026",
        "url_ubicacion": "https://www.minenergia.gov.co/resolucion-40585-de-2026",
        "fecha_emision": "2026-12-01",
        "fecha_publicacion": "2026-12-02",
    }
    assert "numero_discrepante_url" in _codigos(evaluar_calidad_registro(reg_url))

    reg_titulo: dict[str, Any] = {
        "numero": "701 161",
        "efecto": "adiciona",
        "titulo": "Proyecto de Resolución CREG 701 162 de 2026",
        "url_ubicacion": "https://gestornormativo.creg.gov.co/701-161",
        "fecha_emision": "2026-12-01",
        "fecha_publicacion": "2026-12-02",
    }
    assert "numero_discrepante_titulo" in _codigos(evaluar_calidad_registro(reg_titulo))


def test_evaluar_calidad_detecta_duplicado_y_desfase_fechas() -> None:
    registro: dict[str, Any] = {
        "id": "reg-1",
        "numero": "101 050",
        "efecto": "modifica",
        "titulo": "Resolución CREG 101 050 de 2026",
        "url_ubicacion": "https://gestornormativo.creg.gov.co/101050",
        "fecha_emision": "2026-09-01",
        "fecha_publicacion": "2026-12-15",
        "alerta_desfase_fechas": True,
    }
    candidatos = [
        {
            "id": "reg-2",
            "numero": "101050",
            "entidad": "creg",
            "titulo": "Resolución CREG 101 050 de 2026",
        }
    ]
    codigos = _codigos(evaluar_calidad_registro(registro, candidatos_duplicado=candidatos))
    assert "posible_duplicado" in codigos
    assert "desfase_fechas" in codigos
