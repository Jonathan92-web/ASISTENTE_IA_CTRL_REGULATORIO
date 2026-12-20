"""Pruebas TDD (rojo primero) para pistas, reglas de título y registro normativo."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from normativo.ia.esquemas import (
    Actividad,
    CategoriaExclusion,
    Efecto,
    HighlightsEstructurados,
    IdeaHighlight,
    PestanaFlujo,
    Relevancia,
    ResultadoAnalisis,
    Servicio,
    TipoDocumento,
)
from normativo.pipeline.pistas import PistasInterpretadas, interpretar_pistas
from normativo.pipeline.registro import (
    calcular_corte_mes,
    calcular_pestana_destino,
    crear_o_actualizar_registro_pendiente,
)
from normativo.pipeline.reglas import SenalReglas, evaluar_reglas_titulo


class _RespuestaFake:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _TablaFake:
    def __init__(self, nombre: str, filas: list[dict[str, Any]]) -> None:
        self._nombre = nombre
        self._filas = filas
        self._filtros: list[tuple[str, Any]] = []
        self._operacion = "select"
        self._payload: dict[str, Any] | None = None

    def select(self, *_args: str) -> _TablaFake:
        self._operacion = "select"
        return self

    def eq(self, campo: str, valor: Any) -> _TablaFake:
        self._filtros.append((campo, valor))
        return self

    def limit(self, _cantidad: int) -> _TablaFake:
        return self

    def insert(self, payload: dict[str, Any]) -> _TablaFake:
        self._operacion = "insert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> _TablaFake:
        self._operacion = "update"
        self._payload = dict(payload)
        return self

    def upsert(self, payload: dict[str, Any], **_kwargs: Any) -> _TablaFake:
        self._operacion = "upsert"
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
            nueva = {"id": f"{self._nombre}-{len(self._filas) + 1}", **self._payload}
            self._filas.append(nueva)
            return _RespuestaFake([nueva])

        if self._operacion == "update" and self._payload is not None:
            actualizadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if all(fila.get(campo) == valor for campo, valor in self._filtros):
                    fila.update(self._payload)
                    actualizadas.append(fila)
            return _RespuestaFake(actualizadas)

        if self._operacion == "upsert" and self._payload is not None:
            doc_id = self._payload.get("documento_id")
            if doc_id is not None:
                for fila in self._filas:
                    if fila.get("documento_id") == doc_id:
                        fila.update(self._payload)
                        return _RespuestaFake([fila])
            nueva = {"id": f"{self._nombre}-{len(self._filas) + 1}", **self._payload}
            self._filas.append(nueva)
            return _RespuestaFake([nueva])

        return _RespuestaFake([])


class _SupabaseFake:
    def __init__(self, tablas: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.tablas: dict[str, list[dict[str, Any]]] = {
            "documentos": [],
            "registros": [],
            **(tablas or {}),
        }

    def table(self, nombre: str) -> _TablaFake:
        if nombre not in self.tablas:
            self.tablas[nombre] = []
        return _TablaFake(nombre, self.tablas[nombre])


def _analisis_ejemplo(
    *,
    relevancia: Relevancia = Relevancia.equipo,
    servicio: Servicio = Servicio.energia_general,
    pestana_destino: PestanaFlujo = PestanaFlujo.energia,
    acto_particular: bool = False,
) -> ResultadoAnalisis:
    return ResultadoAnalisis(
        proposito="Ajustar parámetros regulatorios del sector.",
        motivacion="Cumplimiento del marco tarifario vigente.",
        servicio=servicio,
        actividad=Actividad.distribucion,
        efecto=Efecto.ninguno,
        relevancia=relevancia,
        pestana_destino=pestana_destino,
        acto_particular=acto_particular,
        titulo="Resolución de prueba",
        objeto="Establecer criterios técnicos para el servicio.",
        titulo_boletin="Criterios técnicos para el servicio",
        highlights=HighlightsEstructurados(
            ideas=[IdeaHighlight(etiqueta="Alcance", texto="Aplica a agentes regulados.")]
        ),
    )


# ---------------------------------------------------------------------------
# interpretar_pistas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("serie", "servicio_esperado"),
    [
        ("101", Servicio.energia_general),
        ("701", Servicio.energia_general),
        ("102", Servicio.gas_natural),
        ("702", Servicio.gas_natural),
        ("103", Servicio.glp),
        ("703", Servicio.glp),
        ("104", Servicio.combustibles_liquidos),
        ("704", Servicio.combustibles_liquidos),
        ("105", Servicio.todos),
        ("705", Servicio.todos),
    ],
)
def test_interpretar_pistas_series_creg_mapean_servicio(
    serie: str,
    servicio_esperado: Servicio,
) -> None:
    doc: dict[str, Any] = {
        "entidad": "creg",
        "numero": f"{serie} 015",
        "pistas": {"serie": serie, "kind": "resolution"},
    }
    resultado = interpretar_pistas(doc)
    assert isinstance(resultado, PistasInterpretadas)
    assert resultado.servicio_sugerido == servicio_esperado


@pytest.mark.parametrize(
    "pistas",
    [
        {"serie": "501", "kind": "resolution"},
        {"serie": "502", "kind": "resolution"},
        {"kind": "particular_resolution"},
    ],
)
def test_interpretar_pistas_acto_particular(pistas: dict[str, Any]) -> None:
    doc: dict[str, Any] = {"entidad": "creg", "numero": "501 004", "pistas": pistas}
    resultado = interpretar_pistas(doc)
    assert resultado.acto_particular_sugerido is True
    assert resultado.pestana_sugerida == PestanaFlujo.actos_particulares


def test_interpretar_pistas_draft_resolution_va_a_proyectos() -> None:
    doc: dict[str, Any] = {
        "entidad": "creg",
        "numero": "701 099",
        "pistas": {"serie": "701", "kind": "draft_resolution"},
    }
    resultado = interpretar_pistas(doc)
    assert resultado.pestana_sugerida == PestanaFlujo.proyectos
    assert resultado.servicio_sugerido == Servicio.energia_general


@pytest.mark.parametrize(
    ("entidad", "pistas"),
    [
        ("upme", {"area": "Minería"}),
        ("mme", {"sector": "Minas"}),
    ],
)
def test_interpretar_pistas_mineria_sugiere_fuera_de_alcance(
    entidad: str,
    pistas: dict[str, Any],
) -> None:
    doc: dict[str, Any] = {"entidad": entidad, "pistas": pistas}
    resultado = interpretar_pistas(doc)
    assert resultado.exclusion_sugerida == CategoriaExclusion.fuera_de_alcance


@pytest.mark.parametrize(
    "pistas",
    [
        {"tipo_boletin": "Boletín diario"},
        {"tipo_boletin": "boletin semanal"},
    ],
)
def test_interpretar_pistas_gestor_boletin_sugiere_informativo(pistas: dict[str, Any]) -> None:
    doc: dict[str, Any] = {"entidad": "gestor_mercado", "pistas": pistas}
    resultado = interpretar_pistas(doc)
    assert resultado.exclusion_sugerida == CategoriaExclusion.informativo


# ---------------------------------------------------------------------------
# evaluar_reglas_titulo
# ---------------------------------------------------------------------------


def test_evaluar_reglas_titulo_giros_y_pagos() -> None:
    doc: dict[str, Any] = {
        "epigrafe": "Por la cual se ordena el giro de recursos y pago de subsidios del FOES",
        "entidad": "mme",
        "pistas": {},
    }
    senal = evaluar_reglas_titulo(doc)
    assert isinstance(senal, SenalReglas)
    assert senal.propone_excluir is True
    assert senal.categoria_exclusion == CategoriaExclusion.giro_pago


def test_evaluar_reglas_titulo_administrativo_interno() -> None:
    doc: dict[str, Any] = {
        "epigrafe": "Por la cual se hace un nombramiento ordinario en la planta de personal",
        "entidad": "creg",
        "pistas": {},
    }
    senal = evaluar_reglas_titulo(doc)
    assert senal.propone_excluir is True
    assert senal.categoria_exclusion == CategoriaExclusion.administrativo_entidad


def test_evaluar_reglas_titulo_informativo() -> None:
    doc: dict[str, Any] = {
        "epigrafe": "Aviso de ventana de mantenimiento y precios de referencia de combustibles",
        "entidad": "mme",
        "pistas": {},
    }
    senal = evaluar_reglas_titulo(doc)
    assert senal.propone_excluir is True
    assert senal.categoria_exclusion == CategoriaExclusion.informativo


def test_evaluar_reglas_titulo_mineria_fuera_de_alcance() -> None:
    doc: dict[str, Any] = {
        "epigrafe": "Por la cual se distribuyen regalías mineras del departamento",
        "entidad": "mme",
        "pistas": {},
    }
    senal = evaluar_reglas_titulo(doc)
    assert senal.propone_excluir is True
    assert senal.categoria_exclusion == CategoriaExclusion.fuera_de_alcance


@pytest.mark.parametrize(
    "doc",
    [
        {
            "epigrafe": "Por la cual se aprueba el mercado relevante y cargo de distribución",
            "entidad": "creg",
            "pistas": {},
        },
        {
            "epigrafe": "Resolución tarifaria particular",
            "entidad": "creg",
            "pistas": {"serie": "501"},
        },
        {
            "epigrafe": "Resolución tarifaria particular",
            "entidad": "creg",
            "pistas": {"kind": "particular_resolution"},
        },
    ],
)
def test_evaluar_reglas_titulo_protege_acto_particular(doc: dict[str, Any]) -> None:
    pistas = interpretar_pistas(doc)
    senal = evaluar_reglas_titulo(doc, pistas_interpretadas=pistas)
    assert senal.es_acto_particular is True
    assert senal.propone_excluir is False


# ---------------------------------------------------------------------------
# calcular_pestana_destino y calcular_corte_mes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tipo_documento", "servicio", "acto_particular", "esperada"),
    [
        (TipoDocumento.proyecto, Servicio.energia_general, False, PestanaFlujo.proyectos),
        (TipoDocumento.definitivo, Servicio.gas_natural, True, PestanaFlujo.actos_particulares),
        (TipoDocumento.definitivo, Servicio.hidrogeno, False, PestanaFlujo.todos),
        (TipoDocumento.definitivo, Servicio.combustibles_liquidos, False, PestanaFlujo.gas),
        (TipoDocumento.definitivo, Servicio.energia_renovable, False, PestanaFlujo.energia),
        (TipoDocumento.definitivo, Servicio.gas_natural, False, PestanaFlujo.gas),
    ],
)
def test_calcular_pestana_destino(
    tipo_documento: TipoDocumento,
    servicio: Servicio,
    acto_particular: bool,
    esperada: PestanaFlujo,
) -> None:
    assert (
        calcular_pestana_destino(
            tipo_documento=tipo_documento,
            servicio=servicio,
            acto_particular=acto_particular,
        )
        == esperada
    )


def test_combustibles_liquidos_no_es_gas_natural() -> None:
    assert Servicio.combustibles_liquidos != Servicio.gas_natural
    assert (
        calcular_pestana_destino(
            tipo_documento=TipoDocumento.definitivo,
            servicio=Servicio.combustibles_liquidos,
            acto_particular=False,
        )
        == PestanaFlujo.gas
    )


def test_calcular_corte_mes_prioriza_publicacion_y_emision() -> None:
    assert calcular_corte_mes(date(2026, 12, 15), date(2026, 11, 20), hoy=date(2027, 1, 5)) == (
        "2026-12"
    )
    assert calcular_corte_mes(None, date(2026, 11, 20), hoy=date(2027, 1, 5)) == "2026-11"
    assert calcular_corte_mes(None, None, hoy=date(2027, 1, 5)) == "2027-01"


# ---------------------------------------------------------------------------
# crear_o_actualizar_registro_pendiente
# ---------------------------------------------------------------------------


def test_registro_pendiente_relevancia_ninguna_no_descarta_silenciosamente() -> None:
    documento: dict[str, Any] = {
        "id": "doc-1",
        "estado": "nuevo",
        "tipo_documento": "definitivo",
        "entidad": "creg",
        "tipo_norma": "resolucion",
        "numero": "101 055",
        "fecha_publicacion": "2026-12-10",
        "fecha_emision": "2026-12-09",
        "url_ubicacion": "https://gestornormativo.creg.gov.co/norma/101055",
    }
    sb = _SupabaseFake({"documentos": [documento], "registros": []})
    analisis = _analisis_ejemplo(relevancia=Relevancia.ninguna)

    crear_o_actualizar_registro_pendiente(sb, documento, analisis)

    assert sb.tablas["documentos"][0]["estado"] == "pendiente_revision"
    assert len(sb.tablas["registros"]) == 1
    assert sb.tablas["registros"][0]["documento_id"] == "doc-1"
    assert sb.tablas["registros"][0]["relevancia"] == "ninguna"


def test_registro_pendiente_rechaza_sobrescribir_aprobado() -> None:
    documento: dict[str, Any] = {
        "id": "doc-aprobado",
        "estado": "aprobado",
        "tipo_documento": "definitivo",
        "entidad": "creg",
        "tipo_norma": "resolucion",
        "numero": "101 001",
    }
    sb = _SupabaseFake({"documentos": [documento], "registros": []})
    analisis = _analisis_ejemplo(relevancia=Relevancia.equipo)

    with pytest.raises(ValueError, match="aprobado"):
        crear_o_actualizar_registro_pendiente(sb, documento, analisis)

    assert sb.tablas["documentos"][0]["estado"] == "aprobado"
    assert sb.tablas["registros"] == []


def test_construir_payload_registro_alerta_desfase_mes_siguiente() -> None:
    from normativo.pipeline.registro import construir_payload_registro

    analisis = _analisis_ejemplo()
    doc_mismo_mes: dict[str, Any] = {
        "id": "doc-mismo-mes",
        "tipo_documento": "definitivo",
        "entidad_emisora": "creg",
        "tipo_norma": "resolucion",
        "numero": "101 141",
        "fecha_emision": "2026-11-20",
        "fecha_publicacion": "2026-11-24",
    }
    doc_mes_siguiente: dict[str, Any] = {
        **doc_mismo_mes,
        "id": "doc-mes-sig",
        "fecha_emision": "2026-11-30",
        "fecha_publicacion": "2026-12-01",
    }

    assert construir_payload_registro(doc_mismo_mes, analisis)["alerta_desfase_fechas"] is False
    assert construir_payload_registro(doc_mes_siguiente, analisis)["alerta_desfase_fechas"] is True


def test_construir_payload_registro_propaga_cierre_comentarios() -> None:
    from normativo.ia.esquemas import AccionNormativa
    from normativo.pipeline.registro import construir_payload_registro

    doc_sin_ventana: dict[str, Any] = {
        "id": "doc-proy-1",
        "tipo_documento": "proyecto",
        "entidad_emisora": "creg",
        "tipo_norma": "resolucion",
        "numero": "701 166",
        "comentarios_hasta": None,
        "fecha_emision": "2026-11-18",
        "fecha_publicacion": "2026-11-18",
    }
    analisis_cerrada = _analisis_ejemplo(pestana_destino=PestanaFlujo.proyectos).model_copy(
        update={
            "acciones": [
                AccionNormativa(
                    tipo="cierre_comentarios",
                    fecha="2026-11-19",
                    descripcion="Cierre de consulta pública.",
                )
            ]
        }
    )
    payload_cerrada = construir_payload_registro(
        doc_sin_ventana, analisis_cerrada, hoy=date(2026, 12, 20)
    )
    assert payload_cerrada["fecha_limite_comentarios"] == "2026-11-19"
    assert payload_cerrada["estado_consulta"] == "cerrada"

    analisis_abierta = analisis_cerrada.model_copy(
        update={
            "acciones": [
                AccionNormativa(
                    tipo="cierre_comentarios",
                    fecha="2026-12-25",
                    descripcion="Consulta abierta.",
                )
            ]
        }
    )
    payload_abierta = construir_payload_registro(
        doc_sin_ventana, analisis_abierta, hoy=date(2026, 12, 20)
    )
    assert payload_abierta["fecha_limite_comentarios"] == "2026-12-25"
    assert payload_abierta["estado_consulta"] == "abierta"


def test_idea_highlight_limpia_dos_puntos_finales_en_etiqueta() -> None:
    h = HighlightsEstructurados(
        ideas=[
            IdeaHighlight(etiqueta="Objeto: ", texto="Establecer criterios."),
            IdeaHighlight(etiqueta="Alcance::  ", texto="Aplica a agentes."),
            IdeaHighlight(etiqueta=" : ", texto="Sin etiqueta real."),
        ]
    )
    assert h.ideas[0].etiqueta == "Objeto"
    assert h.ideas[1].etiqueta == "Alcance"
    assert h.ideas[2].etiqueta is None
    plano = h.a_texto_plano()
    assert "::" not in plano
    assert "- Objeto: Establecer criterios." in plano
    assert "- Alcance: Aplica a agentes." in plano
