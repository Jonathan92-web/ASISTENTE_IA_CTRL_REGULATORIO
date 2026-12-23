"""Pruebas TDD para `normativo.db` (normalización, deduplicación, desfase y upsert)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from pydantic import SecretStr

from normativo.config import Settings
from normativo.db import (
    ResultadoUpsert,
    calcular_alerta_desfase_fechas,
    calcular_clave_dedupe,
    crear_cliente_supabase_pipeline,
    limpiar_url,
    normalizar_numero,
    upsert_documento,
)
from normativo.sources.base import AnexoCrudo, ItemCrudo


class _RespuestaFake:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _TablaDocumentosFake:
    def __init__(self, filas: list[dict[str, Any]]) -> None:
        self._filas = filas
        self._filtros: list[tuple[str, Any]] = []
        self._operacion: str = "select"
        self._payload: dict[str, Any] | None = None

    def select(self, *_args: str) -> _TablaDocumentosFake:
        self._operacion = "select"
        return self

    def eq(self, campo: str, valor: Any) -> _TablaDocumentosFake:
        self._filtros.append((campo, valor))
        return self

    def insert(self, payload: dict[str, Any]) -> _TablaDocumentosFake:
        self._operacion = "insert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> _TablaDocumentosFake:
        self._operacion = "update"
        self._payload = dict(payload)
        return self

    def execute(self) -> _RespuestaFake:
        if self._operacion == "select":
            coincidencias = [
                fila
                for fila in self._filas
                if all(fila.get(campo) == valor for campo, valor in self._filtros)
            ]
            return _RespuestaFake(coincidencias)

        if self._operacion == "insert" and self._payload is not None:
            nueva = {"id": f"doc-{len(self._filas) + 1}", **self._payload}
            self._filas.append(nueva)
            return _RespuestaFake([nueva])

        if self._operacion == "update" and self._payload is not None:
            actualizadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if all(fila.get(campo) == valor for campo, valor in self._filtros):
                    fila.update(self._payload)
                    actualizadas.append(fila)
            return _RespuestaFake(actualizadas)

        return _RespuestaFake([])


class _SupabaseFake:
    def __init__(self) -> None:
        self.filas_documentos: list[dict[str, Any]] = []

    def table(self, nombre: str) -> _TablaDocumentosFake:
        assert nombre == "documentos"
        return _TablaDocumentosFake(self.filas_documentos)


def test_normalizar_numero_y_limpiar_url() -> None:
    assert normalizar_numero("Res. 101-147 de 2026") == "101147"
    assert normalizar_numero("N/A") == "N/A"

    url_sucia = (
        "https://gestornormativo.creg.gov.co/docs/res.htm"
        "?id=42&utm_source=boletin&_gl=1*abc*&_ga=GA1&utm_medium=email"
    )
    assert limpiar_url(url_sucia) == "https://gestornormativo.creg.gov.co/docs/res.htm?id=42"


def test_calcular_clave_dedupe_sin_colisiones() -> None:
    c1 = calcular_clave_dedupe(
        fuente_id="creg",
        tipo_norma="Resolución",
        anio=2025,
        numero="101 147",
    )
    c2 = calcular_clave_dedupe(
        fuente_id="creg",
        tipo_norma="Resolución",
        anio=2026,
        numero="101 147",
    )
    assert c1 == "creg|Resolución|2025|101147"
    assert c2 == "creg|Resolución|2026|101147"
    assert c1 != c2

    na1 = calcular_clave_dedupe(
        fuente_id="mme",
        tipo_norma="Proyecto",
        anio=2026,
        numero="N/A",
        url_o_epigrafe="https://minenergia.gov.co/foro-1",
    )
    na2 = calcular_clave_dedupe(
        fuente_id="mme",
        tipo_norma="Proyecto",
        anio=2026,
        numero="N/A",
        url_o_epigrafe="https://minenergia.gov.co/foro-2",
    )
    assert na1.startswith("mme|Proyecto|NA|")
    assert len(na1.split("|")[-1]) == 12
    assert na1 != na2


def test_calcular_alerta_desfase_fechas() -> None:
    assert calcular_alerta_desfase_fechas(date(2026, 11, 20), date(2026, 11, 24)) is False
    assert calcular_alerta_desfase_fechas(date(2026, 12, 1), date(2026, 12, 10)) is False
    assert calcular_alerta_desfase_fechas(date(2026, 11, 30), date(2026, 12, 1)) is True
    assert calcular_alerta_desfase_fechas(date(2026, 7, 31), date(2026, 9, 16)) is True
    assert calcular_alerta_desfase_fechas(date(2025, 12, 31), date(2026, 1, 1)) is True
    assert calcular_alerta_desfase_fechas(None, date(2026, 12, 10)) is False


def test_upsert_documento_nuevo_idempotente_y_modificado() -> None:
    sb = _SupabaseFake()
    item = ItemCrudo(
        fuente_id="creg",
        entidad_emisora="CREG",
        tipo_norma="Resolución",
        tipo_documento="definitivo",
        numero="101 147",
        epigrafe="Por la cual se modifica la remuneración",
        fecha_emision=date(2026, 12, 1),
        fecha_publicacion=date(2026, 12, 10),
        url_ubicacion="https://gestornormativo.creg.gov.co/docs/res_101_147.htm?utm_source=x",
        texto_limpio="Texto v1 de la resolución.",
    )

    res1 = upsert_documento(sb, item, origen_captura="automatico_programado")
    assert isinstance(res1, ResultadoUpsert)
    assert res1.accion == "nuevo"
    assert len(sb.filas_documentos) == 1

    res2 = upsert_documento(sb, item, origen_captura="automatico_programado")
    assert res2.accion == "sin_cambios"
    assert len(sb.filas_documentos) == 1

    item_modificado = item.model_copy(update={"texto_limpio": "Texto v2 corregido."})
    res3 = upsert_documento(sb, item_modificado, origen_captura="automatico_programado")
    assert res3.accion == "modificado"
    assert len(sb.filas_documentos) == 1


def test_upsert_documento_omite_actualizacion_cuando_bandera_activa() -> None:
    sb = _SupabaseFake()
    anexo_original = AnexoCrudo(
        tipo="memoria_justificativa",
        nombre="Documento_CREG_901_474_2026.pdf",
        url="https://gestornormativo.creg.gov.co/docs/doc_901_474.pdf",
        formato="pdf",
        bytes_size=12345,
    )
    item_inicial = ItemCrudo(
        fuente_id="creg",
        entidad_emisora="CREG",
        tipo_norma="Resolución",
        tipo_documento="definitivo",
        numero="101 147",
        epigrafe="Por la cual se modifica la remuneración",
        fecha_emision=date(2026, 12, 1),
        fecha_publicacion=date(2026, 12, 10),
        url_ubicacion="https://gestornormativo.creg.gov.co/docs/res_101_147.htm",
        texto_limpio="Texto largo v1",
        anexos=[anexo_original],
        pistas={
            "croma_id": "creg:resolution:101_147_2026",
            "source_modified_at": "2026-12-10T10:00:00Z",
        },
    )

    res1 = upsert_documento(sb, item_inicial, origen_captura="automatico_programado")
    assert res1.accion == "nuevo"
    hash_original = sb.filas_documentos[0]["contenido_hash"]
    anexos_originales = list(sb.filas_documentos[0]["anexos"])
    pistas_originales = dict(sb.filas_documentos[0]["pistas"])

    item_resumen = item_inicial.model_copy(
        update={
            "texto_limpio": None,
            "anexos": [],
            "omitir_actualizacion_si_existe": True,
        }
    )
    res2 = upsert_documento(
        sb,
        item_resumen,
        origen_captura="automatico_programado",
        contenido_hash=None,
    )
    assert res2.accion == "sin_cambios"
    assert res2.registro_id == res1.registro_id
    fila = sb.filas_documentos[0]
    assert fila["contenido_hash"] == hash_original
    assert fila["anexos"] == anexos_originales
    assert fila["pistas"] == pistas_originales
    assert fila["estado"] == "nuevo"


def test_crear_cliente_supabase_limpia_comillas_y_valida_clave(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    capturado: dict[str, str] = {}

    def _fake_create_client(url: str, key: str, options: Any = None) -> str:
        capturado["url"] = url
        capturado["key"] = key
        return "cliente-ok"

    monkeypatch.setattr("normativo.db.create_client", _fake_create_client)

    jwt_demo = "eyJhbGciOiJIUzI1NiJ9.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.sig"
    settings_ok = Settings(
        _env_file=None,
        supabase_url=' "https://demo.supabase.co" ',
        supabase_service_role_key=SecretStr(f" '{jwt_demo}' "),
    )
    assert crear_cliente_supabase_pipeline(settings_ok) == "cliente-ok"
    assert capturado["url"] == "https://demo.supabase.co"
    assert capturado["key"] == "eyJhbGciOiJIUzI1NiJ9.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.sig"

    with pytest.raises(ValueError, match="sb_publishable_"):
        crear_cliente_supabase_pipeline(
            Settings(
                _env_file=None,
                supabase_url="https://demo.supabase.co",
                supabase_service_role_key=SecretStr("sb_publishable_123456"),
            )
        )

    with pytest.raises(ValueError, match="placeholder"):
        crear_cliente_supabase_pipeline(
            Settings(
                _env_file=None,
                supabase_url="https://demo.supabase.co",
                supabase_service_role_key=SecretStr("<TU_SERVICE_ROLE_KEY>"),
            )
        )
