"""Pruebas TDD para `normativo.sources.creg_croma`."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from normativo.pipeline.runner import ejecutar_ingesta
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

    # Resolución 101 147 con detalle, fechas separadas, mismo mes (sin desfase),
    # amendments y Documento_CREG
    res_101 = next(it for it in items if it.numero == "101 147")
    assert res_101.fecha_emision == date(2026, 12, 1)
    assert res_101.fecha_publicacion == date(2026, 12, 10)
    assert str(res_101.pistas.get("gazette_date")) == "2026-12-10"
    assert res_101.pistas.get("croma_act_id") == "creg:resolution:101_147_2026"
    assert res_101.pistas.get("alerta_desfase_fechas") is False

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


def test_creg_croma_optimiza_creditos_salta_sin_id_y_corta_por_fecha() -> None:
    class _ClienteOptimizado:
        def __init__(self) -> None:
            self.busquedas: list[dict[str, Any]] = []
            self.detalles: list[str] = []

        def buscar_actos_creg(self, **kwargs: Any) -> RespuestaCroma:
            self.busquedas.append(kwargs)
            return RespuestaCroma(
                data={
                    "total_pages": 3,
                    "results": [
                        {
                            "id": "creg:resolution:101_150_2026",
                            "kind": "resolution",
                            "number": "101 150",
                            "issued_at": "2026-12-05",
                            "source_modified_at": "2026-12-05T10:00:00Z",
                            "title": "Ya existente sin cambios",
                        },
                        {
                            "kind": "resolution",
                            "number": "101 149",
                            "issued_at": "2026-12-04",
                            "title": "Sin id ni act_id",
                        },
                        {
                            "act_id": "creg:resolution:101_148_2026",
                            "kind": "resolution",
                            "number": "101 148",
                            "issued_at": "2026-12-03",
                            "source_modified_at": "2026-12-04T10:00:00Z",
                            "title": "Nuevo con respaldo act_id",
                        },
                        {
                            "id": "creg:resolution:101_100_2026",
                            "kind": "resolution",
                            "number": "101 100",
                            "issued_at": "2026-11-01",
                            "title": "Fuera de ventana (2026-11-01 < 2026-11-17)",
                        },
                    ],
                },
                telemetria=TelemetriaCroma(rate_limit_remaining=1400),
            )

        def obtener_acto_creg(self, act_id: str, **_kwargs: Any) -> RespuestaCroma:
            self.detalles.append(act_id)
            return RespuestaCroma(
                data={"found": True, "act": {"id": act_id, "content": {"text": "Texto"}}},
                telemetria=TelemetriaCroma(rate_limit_remaining=1399),
            )

    cliente = _ClienteOptimizado()
    scraper = ScraperCregCroma(
        cliente,
        actos_existentes={"creg:resolution:101_150_2026": "2026-12-05T10:00:00Z"},
    )
    items = scraper.listar(desde=date(2026, 12, 1), kinds=("resolution",))

    # Paginó una sola vez con per_page=50 porque cortó al ver issued_at=2026-11-01
    assert len(cliente.busquedas) == 1
    assert cliente.busquedas[0]["per_page"] == 50
    assert cliente.busquedas[0]["page"] == 1
    # Saltó el ítem sin id y solo consultó detalle del acto nuevo (101_148)
    assert len(items) == 2
    assert cliente.detalles == ["creg:resolution:101_148_2026"]
    por_numero = {it.numero: it for it in items}
    assert por_numero["101 150"].omitir_actualizacion_si_existe is True
    assert por_numero["101 148"].omitir_actualizacion_si_existe is False
    assert "amendments" in por_numero["101 148"].pistas


def test_segunda_corrida_creg_croma_18_actos_sin_modificados() -> None:
    class _TablaFake:
        def __init__(self, nombre: str, filas: list[dict[str, Any]]) -> None:
            self._nombre = nombre
            self._filas = filas
            self._filtros_eq: list[tuple[str, Any]] = []
            self._filtros_in: list[tuple[str, list[Any]]] = []
            self._operacion = "select"
            self._payload: dict[str, Any] | None = None

        def select(self, *_args: str) -> _TablaFake:
            self._operacion = "select"
            return self

        def eq(self, campo: str, valor: Any) -> _TablaFake:
            self._filtros_eq.append((campo, valor))
            return self

        def in_(self, campo: str, valores: list[Any]) -> _TablaFake:
            self._filtros_in.append((campo, list(valores)))
            return self

        def insert(self, payload: dict[str, Any]) -> _TablaFake:
            self._operacion = "insert"
            self._payload = dict(payload)
            return self

        def update(self, payload: dict[str, Any]) -> _TablaFake:
            self._operacion = "update"
            self._payload = dict(payload)
            return self

        def _coincide(self, fila: dict[str, Any]) -> bool:
            eq_ok = all(fila.get(c) == v for c, v in self._filtros_eq)
            in_ok = all(fila.get(c) in vs for c, vs in self._filtros_in)
            return eq_ok and in_ok

        def execute(self) -> Any:
            class _Resp:
                def __init__(self, data: list[dict[str, Any]]) -> None:
                    self.data = data

            if self._operacion == "select":
                return _Resp([f for f in self._filas if self._coincide(f)])
            if self._operacion == "insert" and self._payload is not None:
                nueva = {"id": f"{self._nombre}-{len(self._filas) + 1}", **self._payload}
                self._filas.append(nueva)
                return _Resp([nueva])
            if self._operacion == "update" and self._payload is not None:
                actualizadas: list[dict[str, Any]] = []
                for fila in self._filas:
                    if self._coincide(fila):
                        fila.update(self._payload)
                        actualizadas.append(fila)
                return _Resp(actualizadas)
            return _Resp([])

    class _SupabaseFake:
        def __init__(self) -> None:
            self.tablas: dict[str, list[dict[str, Any]]] = {
                "documentos": [],
                "runs": [],
            }

        def table(self, nombre: str) -> _TablaFake:
            return _TablaFake(nombre, self.tablas.setdefault(nombre, []))

    class _ClienteCroma18:
        def __init__(self) -> None:
            self.detalles_llamados: list[str] = []
            self.ultima_telemetria: TelemetriaCroma | None = None

        def buscar_actos_creg(self, **kwargs: Any) -> RespuestaCroma:
            kind = str(kwargs.get("kind") or "resolution")
            if kind != "resolution":
                return RespuestaCroma(
                    data={"total_pages": 1, "results": []},
                    telemetria=TelemetriaCroma(rate_limit_remaining=1400),
                )
            resultados = [
                {
                    "id": f"creg:resolution:101_{idx:03d}_2026",
                    "kind": "resolution",
                    "number": f"101 {idx:03d}",
                    "issued_at": "2026-12-05",
                    "published_at": "2026-12-06",
                    "source_modified_at": f"2026-12-06T08:{idx:02d}:00Z",
                    "title": f"Por la cual se expide la regla {idx}",
                    "official_url": f"https://gestornormativo.creg.gov.co/docs/res_{idx}.htm",
                }
                for idx in range(1, 19)
            ]
            self.ultima_telemetria = TelemetriaCroma(rate_limit_remaining=1400)
            return RespuestaCroma(
                data={"total_pages": 1, "results": resultados},
                telemetria=self.ultima_telemetria,
            )

        def obtener_acto_creg(self, act_id: str, **_kwargs: Any) -> RespuestaCroma:
            self.detalles_llamados.append(act_id)
            self.ultima_telemetria = TelemetriaCroma(rate_limit_remaining=1380)
            return RespuestaCroma(
                data={
                    "found": True,
                    "act": {
                        "id": act_id,
                        "content": {"text": f"Texto completo extenso de {act_id}"},
                        "amendments": [
                            {
                                "type": "modifies",
                                "target": "Resolución CREG 015 de 2018",
                                "evidence": (
                                    "Modifícase el artículo 4 de la Resolución CREG 015 de 2018"
                                ),
                            }
                        ],
                        "documents": [
                            {
                                "name": "Documento_CREG_901_2026.pdf",
                                "source_document_url": "https://gestornormativo.creg.gov.co/docs/doc.pdf",
                                "format": "pdf",
                                "bytes": 4096,
                            }
                        ],
                    },
                },
                telemetria=self.ultima_telemetria,
            )

    sb = _SupabaseFake()
    croma = _ClienteCroma18()

    res1 = ejecutar_ingesta(
        desde=date(2026, 12, 1),
        grupo_fuente="creg",
        disparador="manual_boton",
        client=sb,
        croma=croma,  # type: ignore[arg-type]
    )
    assert res1["nuevos"] == 18
    assert res1["modificados"] == 0
    assert res1["sin_cambios"] == 0
    assert len(croma.detalles_llamados) == 18
    assert len(sb.tablas["documentos"]) == 18
    assert all("amendments" in doc["pistas"] for doc in sb.tablas["documentos"])

    detalles_primera_corrida = len(croma.detalles_llamados)
    res2 = ejecutar_ingesta(
        desde=date(2026, 12, 1),
        grupo_fuente="creg",
        disparador="manual_boton",
        client=sb,
        croma=croma,  # type: ignore[arg-type]
    )
    assert res2["nuevos"] == 0
    assert res2["modificados"] == 0
    assert res2["sin_cambios"] == 18
    assert len(croma.detalles_llamados) == detalles_primera_corrida
