"""Pruebas TDD para `normativo.pipeline.bloqueo` (T030, T077)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from normativo.pipeline.bloqueo import (
    CorridaBloqueadaError,
    actualizar_latido,
    adquirir_bloqueo_corrida,
    expirar_corridas_abandonadas,
    finalizar_corrida,
)


class _RespuestaFake:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _TablaRunsFake:
    def __init__(self, filas: list[dict[str, Any]]) -> None:
        self._filas = filas
        self._filtros: list[tuple[str, str, Any]] = []
        self._operacion: str = "select"
        self._payload: dict[str, Any] | None = None

    def select(self, *_args: str) -> _TablaRunsFake:
        self._operacion = "select"
        return self

    def eq(self, campo: str, valor: Any) -> _TablaRunsFake:
        self._filtros.append(("eq", campo, valor))
        return self

    def in_(self, campo: str, valores: list[Any]) -> _TablaRunsFake:
        self._filtros.append(("in", campo, valores))
        return self

    def lt(self, campo: str, valor: Any) -> _TablaRunsFake:
        self._filtros.append(("lt", campo, valor))
        return self

    def insert(self, payload: dict[str, Any]) -> _TablaRunsFake:
        self._operacion = "insert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> _TablaRunsFake:
        self._operacion = "update"
        self._payload = dict(payload)
        return self

    def _coincide(self, fila: dict[str, Any]) -> bool:
        for op, campo, valor in self._filtros:
            actual = fila.get(campo)
            if op == "eq" and actual != valor:
                return False
            if op == "in" and actual not in valor:
                return False
            if op == "lt" and (actual is None or str(actual) >= str(valor)):
                return False
        return True

    def execute(self) -> _RespuestaFake:
        if self._operacion == "select":
            return _RespuestaFake([f for f in self._filas if self._coincide(f)])

        if self._operacion == "insert" and self._payload is not None:
            nueva = {"id": f"run-{len(self._filas) + 1}", **self._payload}
            self._filas.append(nueva)
            return _RespuestaFake([nueva])

        if self._operacion == "update" and self._payload is not None:
            actualizadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if self._coincide(fila):
                    fila.update(self._payload)
                    actualizadas.append(fila)
            return _RespuestaFake(actualizadas)

        return _RespuestaFake([])


class _SupabaseRunsFake:
    def __init__(self) -> None:
        self.filas_runs: list[dict[str, Any]] = []

    def table(self, nombre: str) -> _TablaRunsFake:
        assert nombre == "runs"
        return _TablaRunsFake(self.filas_runs)


def test_bloqueo_corrida_simultanea_y_liberacion() -> None:
    sb = _SupabaseRunsFake()

    run_id = adquirir_bloqueo_corrida(sb, disparador="cron_programado")
    assert run_id

    with pytest.raises(CorridaBloqueadaError):
        adquirir_bloqueo_corrida(sb, disparador="manual_boton")

    actualizar_latido(sb, run_id)
    finalizar_corrida(sb, run_id, estado="exitosa", detalle={"capturados": 4})

    run_id_2 = adquirir_bloqueo_corrida(sb, disparador="manual_boton")
    assert run_id_2 != run_id


def test_expirar_corrida_abandonada_mayor_a_15_min() -> None:
    sb = _SupabaseRunsFake()
    hace_20_min = (datetime.now(UTC) - timedelta(minutes=20)).isoformat()
    sb.filas_runs.append(
        {
            "id": "run-zombie",
            "disparador": "cron_programado",
            "estado": "en_curso",
            "ultimo_latido": hace_20_min,
        }
    )

    expiradas = expirar_corridas_abandonadas(sb)
    assert expiradas == 1
    assert sb.filas_runs[0]["estado"] == "fallida"

    # Tras expirar la corrida zombie, se puede adquirir un nuevo bloqueo
    nuevo_id = adquirir_bloqueo_corrida(sb, disparador="manual_boton")
    assert nuevo_id == "run-2"


def test_documento_subido_no_bloquea_ni_es_bloqueado() -> None:
    sb = _SupabaseRunsFake()

    run_scraping = adquirir_bloqueo_corrida(sb, disparador="cron_programado")
    run_manual = adquirir_bloqueo_corrida(sb, disparador="documento_subido")

    assert run_manual != run_scraping
