"""Pruebas TDD para `normativo.sources.gaceta_croma`."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from normativo.sources.croma_client import RespuestaCroma, TelemetriaCroma
from normativo.sources.gaceta_croma import ScraperGacetaCroma

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_gaceta_croma_filtra_energeticos_deduplica_y_enruta_a_proyectos_ley() -> None:
    raw = json.loads((FIXTURES / "croma_gaceta_search.json").read_text(encoding="utf-8"))

    class _ClienteGacetaFalso:
        def __init__(self) -> None:
            self.llamadas: list[dict[str, Any]] = []

        def buscar_gaceta_congreso(self, **kwargs: Any) -> RespuestaCroma:
            self.llamadas.append(kwargs)
            return RespuestaCroma(
                data=raw["data"],
                telemetria=TelemetriaCroma(
                    rate_limit_remaining=1000,
                    rate_limit_reset="2027-01-01T00:00:00Z",
                    cache="MISS",
                    alerta_cuota_baja=False,
                ),
            )

    cliente = _ClienteGacetaFalso()
    scraper = ScraperGacetaCroma(cliente)
    items = scraper.listar(desde=date(2026, 12, 1))

    assert len(cliente.llamadas) <= 3
    assert all(ll.get("per_page") == 50 for ll in cliente.llamadas)
    assert all(ll.get("published_from") == "2026-12-01" for ll in cliente.llamadas)

    # El 88445 (tránsito) se descarta por filtro energético y el 88440 duplicado se deduplica
    assert len(items) == 1
    item = items[0]
    assert item.destino_tabla == "proyectos_ley"
    assert item.pistas["bill_number"] == "33"
    assert item.pistas["bill_year"] == 2026
    assert item.pistas["kind"] == "ponencia"
