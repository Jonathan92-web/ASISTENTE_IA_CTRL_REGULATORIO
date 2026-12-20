"""Pruebas TDD (rojo primero) para trazabilidad normativa sin alucinaciones."""

from __future__ import annotations

from typing import Any

import pytest

from normativo.ia.esquemas import RelacionExtraida, TipoRelacion
from normativo.pipeline.trazabilidad import (
    detectar_relaciones_regex,
    es_pendiente_de_documentar,
    extraer_relaciones_croma,
    fusionar_relaciones,
    normalizar_destino_clave,
    persistir_relaciones_normativas,
)


class _RespuestaFake:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _TablaFake:
    def __init__(self, nombre: str, filas: list[dict[str, Any]]) -> None:
        self._nombre = nombre
        self._filas = filas
        self._filtros: list[tuple[str, Any]] = []
        self._filtros_neq: list[tuple[str, Any]] = []
        self._operacion = "select"
        self._payload: Any = None

    def select(self, *_args: str) -> _TablaFake:
        self._operacion = "select"
        return self

    def eq(self, campo: str, valor: Any) -> _TablaFake:
        self._filtros.append((campo, valor))
        return self

    def neq(self, campo: str, valor: Any) -> _TablaFake:
        self._filtros_neq.append((campo, valor))
        return self

    def in_(self, campo: str, valores: list[Any]) -> _TablaFake:
        self._filtros.append((f"__in__{campo}", tuple(valores)))
        return self

    def insert(self, payload: Any) -> _TablaFake:
        self._operacion = "insert"
        self._payload = payload
        return self

    def update(self, payload: dict[str, Any]) -> _TablaFake:
        self._operacion = "update"
        self._payload = dict(payload)
        return self

    def delete(self) -> _TablaFake:
        self._operacion = "delete"
        return self

    def _coincide(self, fila: dict[str, Any]) -> bool:
        for campo, valor in self._filtros:
            if campo.startswith("__in__"):
                real = campo.removeprefix("__in__")
                if fila.get(real) not in valor:
                    return False
            elif fila.get(campo) != valor:
                return False
        for campo, valor in self._filtros_neq:
            if fila.get(campo) == valor:
                return False
        return True

    def execute(self) -> _RespuestaFake:
        if self._operacion == "select":
            return _RespuestaFake([fila for fila in self._filas if self._coincide(fila)])

        if self._operacion == "insert" and self._payload is not None:
            items = self._payload if isinstance(self._payload, list) else [self._payload]
            insertadas: list[dict[str, Any]] = []
            for item in items:
                nueva = {"id": f"{self._nombre}-{len(self._filas) + 1}", **item}
                self._filas.append(nueva)
                insertadas.append(nueva)
            return _RespuestaFake(insertadas)

        if self._operacion == "update" and self._payload is not None:
            actualizadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if self._coincide(fila):
                    fila.update(self._payload)
                    actualizadas.append(fila)
            return _RespuestaFake(actualizadas)

        if self._operacion == "delete":
            restantes: list[dict[str, Any]] = []
            eliminadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if self._coincide(fila):
                    eliminadas.append(fila)
                else:
                    restantes.append(fila)
            self._filas[:] = restantes
            return _RespuestaFake(eliminadas)

        return _RespuestaFake([])


class _SupabaseFake:
    def __init__(self, tablas: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.tablas: dict[str, list[dict[str, Any]]] = {
            "documentos": [],
            "relaciones_normativas": [],
            **(tablas or {}),
        }

    def table(self, nombre: str) -> _TablaFake:
        if nombre not in self.tablas:
            self.tablas[nombre] = []
        return _TablaFake(nombre, self.tablas[nombre])


# ---------------------------------------------------------------------------
# normalizar_destino_clave
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Decreto 1076 de 2015", "decreto-1076-2015"),
        ("Resolución CREG 101 027 de 2022", "resolucion-101027-2022"),
        ("Ley 142 de 1994", "ley-142-1994"),
        ("texto sin referencia normativa", None),
    ],
)
def test_normalizar_destino_clave(texto: str, esperado: str | None) -> None:
    assert normalizar_destino_clave(texto) == esperado


# ---------------------------------------------------------------------------
# extraer_relaciones_croma
# ---------------------------------------------------------------------------


def test_extraer_relaciones_croma_exige_evidencia() -> None:
    pistas: dict[str, Any] = {
        "amendments": [
            {
                "type": "modifies",
                "target": "Resolución CREG 101 027 de 2022",
                "evidence": "Artículo 1. Modifícase el artículo 3 de la Resolución CREG 101 027.",
                "detail": "Ajuste al plazo de reporte",
            },
            {
                "type": "repeals",
                "target": "Resolución CREG 001 de 2000",
                "evidence": "   ",
            },
            {
                "type": "adds",
                "target": "Decreto 1076 de 2015",
            },
        ]
    }
    relaciones = extraer_relaciones_croma(pistas)
    assert len(relaciones) == 1
    rel = relaciones[0]
    assert rel.tipo_relacion == TipoRelacion.modifica
    assert rel.campo_fuente == "Croma_Amendments"
    assert rel.destino_clave == "resolucion-101027-2022"
    assert "Modifícase el artículo 3" in rel.evidencia


# ---------------------------------------------------------------------------
# detectar_relaciones_regex
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "tipo_esperado"),
    [
        ("Se modifica el Decreto 1076 de 2015 en su artículo 2.", TipoRelacion.modifica),
        ("La norma adiciona la Resolución CREG 101 027 de 2022.", TipoRelacion.adiciona),
        ("Se deroga expresamente la Ley 142 de 1994.", TipoRelacion.deroga),
        ("Esta disposición subroga el Decreto 1073 de 2015.", TipoRelacion.subroga),
        ("Sustituye la Resolución CREG 075 de 2021.", TipoRelacion.sustituye),
        ("En referencia al Decreto 1076 de 2015 sobre licenciamiento.", TipoRelacion.referencia),
    ],
)
def test_detectar_relaciones_regex_tipos(texto: str, tipo_esperado: TipoRelacion) -> None:
    relaciones = detectar_relaciones_regex(texto, campo_fuente="Highlights")
    assert len(relaciones) >= 1
    encontrada = next(r for r in relaciones if r.tipo_relacion == tipo_esperado)
    assert encontrada.campo_fuente == "Highlights"
    assert encontrada.evidencia.strip() != ""
    assert encontrada.evidencia in texto


# ---------------------------------------------------------------------------
# fusionar_relaciones
# ---------------------------------------------------------------------------


def test_fusionar_relaciones_prioriza_croma_sobre_ia_sobre_regex() -> None:
    croma = [
        RelacionExtraida(
            tipo_relacion=TipoRelacion.modifica,
            destino_texto="Resolución CREG 101 027 de 2022",
            destino_clave="resolucion-101027-2022",
            campo_fuente="Croma_Amendments",
            evidencia="Evidencia oficial Croma",
        )
    ]
    ia = [
        RelacionExtraida(
            tipo_relacion=TipoRelacion.modifica,
            destino_texto="Resolución CREG 101 027 de 2022",
            destino_clave="resolucion-101027-2022",
            campo_fuente="Texto_Completo",
            evidencia="Evidencia IA duplicada",
        ),
        RelacionExtraida(
            tipo_relacion=TipoRelacion.adiciona,
            destino_texto="Decreto 1076 de 2015",
            destino_clave="decreto-1076-2015",
            campo_fuente="Texto_Completo",
            evidencia="Evidencia IA unica",
        ),
    ]
    regex = [
        RelacionExtraida(
            tipo_relacion=TipoRelacion.adiciona,
            destino_texto="Decreto 1076 de 2015",
            destino_clave="decreto-1076-2015",
            campo_fuente="Highlights",
            evidencia="Evidencia Regex duplicada",
        ),
        RelacionExtraida(
            tipo_relacion=TipoRelacion.deroga,
            destino_texto="Ley 142 de 1994",
            destino_clave="ley-142-1994",
            campo_fuente="Highlights",
            evidencia="Evidencia Regex unica",
        ),
    ]
    # Simular un objeto sin evidencia (por ejemplo, construido sin validación previa)
    sin_evidencia = RelacionExtraida.model_construct(
        tipo_relacion=TipoRelacion.deroga,
        destino_texto="Decreto 999 de 2020",
        destino_clave="decreto-999-2020",
        campo_fuente="Highlights",
        evidencia="   ",
    )

    resultado = fusionar_relaciones(croma, ia, [*regex, sin_evidencia])
    por_clave = {(r.tipo_relacion, r.destino_clave): r for r in resultado}

    assert len(resultado) == 3
    assert por_clave[(TipoRelacion.modifica, "resolucion-101027-2022")].campo_fuente == (
        "Croma_Amendments"
    )
    assert por_clave[(TipoRelacion.adiciona, "decreto-1076-2015")].evidencia == "Evidencia IA unica"
    assert por_clave[(TipoRelacion.deroga, "ley-142-1994")].evidencia == "Evidencia Regex unica"


# ---------------------------------------------------------------------------
# es_pendiente_de_documentar
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("efecto", "tipo_relacion", "esperado"),
    [
        ("modifica", None, True),
        ("modifica", TipoRelacion.referencia, True),
        ("modifica", TipoRelacion.modifica, False),
        ("adiciona", TipoRelacion.adiciona, False),
        ("deroga", TipoRelacion.deroga, False),
        ("modifica", TipoRelacion.subroga, False),
        ("modifica", TipoRelacion.sustituye, False),
        ("ninguno", None, False),
    ],
)
def test_es_pendiente_de_documentar(
    efecto: str,
    tipo_relacion: TipoRelacion | None,
    esperado: bool,
) -> None:
    relaciones: list[RelacionExtraida] = []
    if tipo_relacion is not None:
        relaciones.append(
            RelacionExtraida(
                tipo_relacion=tipo_relacion,
                destino_texto="Decreto 1076 de 2015",
                destino_clave="decreto-1076-2015",
                evidencia="Cita textual literal.",
            )
        )
    assert es_pendiente_de_documentar(efecto, relaciones) is esperado


# ---------------------------------------------------------------------------
# persistir_relaciones_normativas
# ---------------------------------------------------------------------------


def test_persistir_relaciones_enlaza_destino_y_preserva_revisadas() -> None:
    sb = _SupabaseFake(
        {
            "documentos": [
                {
                    "id": "doc-origen",
                    "clave_dedupe": "creg|resolucion|2026|101100",
                    "tipo_norma": "resolucion",
                    "numero_norm": "101100",
                    "anio": 2026,
                },
                {
                    "id": "doc-destino",
                    "clave_dedupe": "creg|resolucion|2022|101027",
                    "tipo_norma": "resolucion",
                    "numero_norm": "101027",
                    "anio": 2022,
                },
            ],
            "relaciones_normativas": [
                {
                    "id": "rel-revisada",
                    "origen_documento_id": "doc-origen",
                    "tipo_relacion": "deroga",
                    "destino_texto": "Ley 142 de 1994",
                    "destino_clave": "ley-142-1994",
                    "detectada_auto": False,
                    "revisada": True,
                    "evidencia": "Validada por analista.",
                }
            ],
        }
    )

    relaciones = [
        RelacionExtraida(
            tipo_relacion=TipoRelacion.modifica,
            destino_texto="Resolución CREG 101 027 de 2022",
            destino_clave="resolucion-101027-2022",
            campo_fuente="Croma_Amendments",
            evidencia="Modifícase la Resolución CREG 101 027 de 2022.",
        )
    ]

    persistir_relaciones_normativas(
        sb,
        origen_documento_id="doc-origen",
        relaciones=relaciones,
    )

    filas = sb.tablas["relaciones_normativas"]
    assert any(f["id"] == "rel-revisada" and f["revisada"] is True for f in filas)

    nueva = next(f for f in filas if f["destino_clave"] == "resolucion-101027-2022")
    assert nueva["detectada_auto"] is True
    assert nueva["revisada"] is False
    assert nueva["destino_documento_id"] == "doc-destino"


def test_resolver_destinos_internos_sin_columna_anio() -> None:
    from normativo.pipeline.trazabilidad import resolver_destinos_internos

    sb = _SupabaseFake(
        {
            "documentos": [
                {
                    "id": "doc-fecha",
                    "tipo_norma": "resolucion",
                    "numero_norm": "101027",
                    "fecha_emision": "2022-05-10",
                    "fecha_publicacion": "2022-05-15",
                    "clave_dedupe": "creg|resolucion|2022|101027",
                },
                {
                    "id": "doc-clave",
                    "tipo_norma": "decreto",
                    "numero_norm": "1076",
                    "fecha_emision": None,
                    "fecha_publicacion": None,
                    "clave_dedupe": "mads|decreto|2015|1076",
                },
            ]
        }
    )
    relaciones = [
        RelacionExtraida(
            tipo_relacion=TipoRelacion.modifica,
            destino_texto="Resolución CREG 101 027 de 2022",
            destino_clave="resolucion-101027-2022",
            evidencia="Modifica la Resolución CREG 101 027 de 2022.",
        ),
        RelacionExtraida(
            tipo_relacion=TipoRelacion.referencia,
            destino_texto="Decreto 1076 de 2015",
            destino_clave="decreto-1076-2015",
            evidencia="En referencia al Decreto 1076 de 2015.",
        ),
    ]

    resueltos = resolver_destinos_internos(sb, relaciones)
    assert resueltos["resolucion-101027-2022"] == ("doc-fecha", None)
    assert resueltos["decreto-1076-2015"] == ("doc-clave", None)


def test_normalizar_campo_fuente_valores_oficiales() -> None:
    from normativo.pipeline.trazabilidad import CAMPOS_FUENTE_VALIDOS, normalizar_campo_fuente

    assert normalizar_campo_fuente("epigrafe") == "Objeto"
    assert normalizar_campo_fuente("Epígrafe") == "Objeto"
    assert normalizar_campo_fuente("objeto") == "Objeto"
    assert normalizar_campo_fuente("highlights") == "Highlights"
    assert normalizar_campo_fuente("croma") == "Croma_Amendments"
    assert normalizar_campo_fuente("Croma_Amendments") == "Croma_Amendments"
    assert normalizar_campo_fuente("manual") == "Manual"
    assert normalizar_campo_fuente("otro_origen") == "Texto_Completo"

    rel = RelacionExtraida(
        tipo_relacion=TipoRelacion.referencia,
        destino_texto="Decreto 1076 de 2015",
        campo_fuente="epigrafe",
        evidencia="En referencia al Decreto 1076 de 2015.",
    )
    assert rel.campo_fuente == "Objeto"
    assert rel.campo_fuente in CAMPOS_FUENTE_VALIDOS


def test_fusionar_relaciones_deduplica_por_destino_clave_sin_duplicar_aristas() -> None:
    croma = [
        RelacionExtraida(
            tipo_relacion=TipoRelacion.modifica,
            destino_texto="Resolución CREG 015 de 2018",
            destino_clave="resolucion-015-2018",
            campo_fuente="Croma_Amendments",
            evidencia="Modifica la Resolución CREG 015 de 2018.",
        )
    ]
    ia = [
        RelacionExtraida(
            tipo_relacion=TipoRelacion.relacionado,
            destino_texto="Resolución CREG 101 125 de 2026",
            destino_clave="resolucion-101125-2026",
            campo_fuente="Texto_Completo",
            evidencia="Se relaciona con la Resolución CREG 101 125 de 2026.",
        ),
        RelacionExtraida(
            tipo_relacion=TipoRelacion.referencia,
            destino_texto="Resolución CREG 015 de 2018",
            destino_clave="resolucion-015-2018",
            campo_fuente="Texto_Completo",
            evidencia="Referencia repetida que Croma debe ganar.",
        ),
    ]
    regex = [
        RelacionExtraida(
            tipo_relacion=TipoRelacion.modifica,
            destino_texto="Resolución CREG 101 125 de 2026",
            destino_clave="resolucion-101125-2026",
            campo_fuente="Highlights",
            evidencia="Modifica contratos de la Resolución CREG 101 125 de 2026.",
        )
    ]

    fusionadas = fusionar_relaciones(croma, ia, regex)
    assert len(fusionadas) == 2
    por_destino = {r.destino_clave: r for r in fusionadas}
    assert por_destino["resolucion-015-2018"].campo_fuente == "Croma_Amendments"
    assert por_destino["resolucion-015-2018"].tipo_relacion == TipoRelacion.modifica
    assert por_destino["resolucion-101125-2026"].campo_fuente == "Texto_Completo"
    assert por_destino["resolucion-101125-2026"].tipo_relacion == TipoRelacion.relacionado
