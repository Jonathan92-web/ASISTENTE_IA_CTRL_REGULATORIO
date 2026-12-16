"""Pruebas TDD para `normativo.sources.creg_croma`."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from normativo.sources.base import ItemCrudo, RelacionCruda
from normativo.sources.creg_croma import ScraperCregCroma
from normativo.sources.croma_client import (
    CromaCuotaAgotadaError,
    RespuestaCroma,
    TelemetriaCroma,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _cargar_fixture(nombre: str) -> dict[str, Any]:
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


class _ClienteCromaFalso:
    """Simula respuestas de Croma API registrando los parámetros enviados."""

    def __init__(self, *, lanzar_402: bool = False) -> None:
        self.lanzar_402 = lanzar_402
        self.busquedas: list[dict[str, Any]] = []
        self.detalles: list[str] = []

    def buscar_actos_creg(self, **kwargs: Any) -> RespuestaCroma:
        self.busquedas.append(kwargs)
        if self.lanzar_402:
            raise CromaCuotaAgotadaError("Cuota agotada")

        kind = str(kwargs.get("kind") or "resolution")
        mapa = {
            "resolution": "croma_creg_acts_search_resolution.json",
            "particular_resolution": "croma_creg_acts_search_particular.json",
            "draft_resolution": "croma_creg_acts_search_draft.json",
            "circular": "croma_creg_acts_search_circular.json",
        }
        raw = _cargar_fixture(mapa[kind])
        return RespuestaCroma(
            data=raw["data"],
            telemetria=TelemetriaCroma(
                rate_limit_remaining=1200,
                rate_limit_reset="2027-01-01T00:00:00Z",
                cache="MISS",
                alerta_cuota_baja=False,
            ),
        )

    def obtener_acto_creg(
        self, act_id: str, *, offset: int = 0, limit: int = 200000
    ) -> RespuestaCroma:
        self.detalles.append(act_id)
        if self.lanzar_402:
            raise CromaCuotaAgotadaError("Cuota agotada")
        raw = _cargar_fixture("croma_creg_act_detalle.json")
        return RespuestaCroma(
            data=raw["data"],
            telemetria=TelemetriaCroma(
                rate_limit_remaining=1199,
                rate_limit_reset="2027-01-01T00:00:00Z",
                cache="HIT",
                alerta_cuota_baja=False,
            ),
        )


class _RespaldoHtmlFalso:
    def __init__(self, items: list[ItemCrudo]) -> None:
        self.items = items
        self.invocado = False
        self.desde_recibido: date | None = None

    def listar(self, *, desde: date | None = None) -> list[ItemCrudo]:
        self.invocado = True
        self.desde_recibido = desde
        return self.items


def test_relacion_cruda_rechaza_evidencia_vacia() -> None:
    with pytest.raises(ValidationError):
        RelacionCruda(
            tipo_relacion="modifica",
            destino_texto="Resolución CREG 015 de 2018",
            evidencia="   ",
        )


def test_creg_croma_mapea_actos_fechas_anexos_relaciones_y_ventana() -> None:
    cliente = _ClienteCromaFalso()
    respaldo = _RespaldoHtmlFalso([])
    scraper = ScraperCregCroma(cliente, respaldo_html=respaldo)

    items = scraper.listar(desde=date(2026, 12, 10))

    # Ventana de 14 días aplicada en búsqueda: 2026-12-10 - 14d = 2026-11-26
    assert cliente.busquedas
    assert all(
        str(b.get("issued_from")) == "2026-11-26"
        for b in cliente.busquedas
    )

    # Resolución particular marcada en pistas
    particulares = [it for it in items if it.numero == "501 212"]
    assert len(particulares) == 1
    assert particulares[0].pistas.get("acto_particular") is True

    # Resolución 101 147 con detalle, fechas separadas, desfase, amendments y Documento_CREG
    res_101 = next(it for it in items if it.numero == "101 147")
    assert res_101.fecha_emision == date(2026, 12, 1)
    assert res_101.fecha_publicacion == date(2026, 12, 10)
    assert str(res_101.pistas.get("gazette_date")) == "2026-12-10"
    assert res_101.pistas.get("alerta_desfase_fechas") is True

    assert len(res_101.relaciones_previas) >= 1
    assert res_101.relaciones_previas[0].tipo_relacion == "modifica"
    assert res_101.relaciones_previas[0].evidencia.strip() != ""

    memorias = [a for a in res_101.anexos if a.tipo == "memoria_justificativa"]
    assert len(memorias) == 1
    assert "Documento_CREG_901_474_2026" in memorias[0].nombre
    assert respaldo.invocado is False


def test_creg_croma_activa_respaldo_html_ante_402() -> None:
    item_respaldo = ItemCrudo(
        fuente_id="creg_html",
        entidad_emisora="CREG",
        tipo_norma="Resolución",
        tipo_documento="definitivo",
        numero="101 147",
        url_ubicacion="https://gestornormativo.creg.gov.co/gestor/entorno/docs/resolucion_creg_0101_147_2026.htm",
    )
    cliente = _ClienteCromaFalso(lanzar_402=True)
    respaldo = _RespaldoHtmlFalso([item_respaldo])
    scraper = ScraperCregCroma(cliente, respaldo_html=respaldo)

    items = scraper.listar(desde=date(2026, 12, 1))

    assert respaldo.invocado is True
    assert respaldo.desde_recibido == date(2026, 12, 1)
    assert items == [item_respaldo]
