"""Pruebas TDD para `normativo.sources.croma_client`."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from normativo.sources.croma_client import (
    CromaClient,
    CromaCuotaAgotadaError,
    RespuestaCroma,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _cargar_fixture(nombre: str) -> dict:
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


def test_croma_client_unwrap_data_y_cabeceras_cuota() -> None:
    payload_fixture = _cargar_fixture("croma_creg_acts_search_resolution.json")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Authorization") == "Bearer test-croma-key"
        return httpx.Response(
            status_code=200,
            json=payload_fixture,
            headers={
                "X-RateLimit-Limit": "1500",
                "X-RateLimit-Remaining": "1240",
                "X-RateLimit-Reset": "2027-01-01T00:00:00Z",
                "X-Cache": "HIT",
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    with CromaClient(api_key="test-croma-key", http_client=http_client) as cliente:
        respuesta = cliente.buscar_actos_creg(kind="resolution", year=2026)

    assert isinstance(respuesta, RespuestaCroma)
    assert respuesta.data["total"] == 2
    assert len(respuesta.data["results"]) == 2
    assert respuesta.telemetria.rate_limit_remaining == 1240
    assert respuesta.telemetria.rate_limit_reset == "2027-01-01T00:00:00Z"
    assert respuesta.telemetria.cache == "HIT"
    assert respuesta.telemetria.alerta_cuota_baja is False
    assert cliente.ultima_telemetria is not None
    assert cliente.ultima_telemetria.rate_limit_remaining == 1240


def test_croma_client_alerta_cuota_baja_menor_a_200() -> None:
    payload_fixture = _cargar_fixture("croma_creg_acts_search_circular.json")

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            json=payload_fixture,
            headers={
                "X-RateLimit-Remaining": "150",
                "X-RateLimit-Reset": "2027-01-01T00:00:00Z",
                "X-Cache": "MISS",
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    with CromaClient(api_key="test-croma-key", http_client=http_client) as cliente:
        respuesta = cliente.buscar_actos_creg(kind="circular", year=2026)

    assert respuesta.telemetria.rate_limit_remaining == 150
    assert respuesta.telemetria.alerta_cuota_baja is True


def test_croma_client_lanza_error_cuota_agotada_en_402() -> None:
    error_fixture = _cargar_fixture("croma_error_402.json")

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=402,
            json=error_fixture,
            headers={"X-RateLimit-Remaining": "0"},
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    with CromaClient(api_key="test-croma-key", http_client=http_client) as cliente:
        with pytest.raises(CromaCuotaAgotadaError):
            cliente.buscar_actos_creg(kind="resolution", year=2026)


def test_croma_client_obtener_acto_envia_act_id_exacto() -> None:
    detalle_fixture = _cargar_fixture("croma_creg_act_detalle.json")
    cuerpos_enviados: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/co/creg/act/v1"
        cuerpos_enviados.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            status_code=200,
            json=detalle_fixture,
            headers={"X-RateLimit-Remaining": "1200", "X-Cache": "MISS"},
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    with CromaClient(api_key="test-croma-key", http_client=http_client) as cliente:
        resp = cliente.obtener_acto_creg("resolucion_101-147_2026")

    assert cuerpos_enviados == [{"act_id": "resolucion_101-147_2026"}]
    assert resp.data["found"] is True


def test_croma_client_obtener_acto_rechaza_act_id_vacio() -> None:
    http_client = httpx.Client(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"data": {}}))
    )
    with CromaClient(api_key="test-croma-key", http_client=http_client) as cliente:
        with pytest.raises(ValueError, match="act_id"):
            cliente.obtener_acto_creg("   ")
