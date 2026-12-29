"""Pruebas TDD (rojo primero) para Proyectos de Ley (T093) y Balance Anual (T110)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from normativo.pipeline.proyectos_ley import (
    cambiar_estado_revision_proyecto_ley,
    derivar_etapa_legislativa,
    es_proyecto_ley_reciente,
    guardar_edicion_proyecto_ley,
    reanalizar_proyecto_ley,
)
from normativo.servicios_balance import (
    listar_anios_disponibles_balance,
    obtener_balance_anual,
)

from normativo.ia.esquemas import (
    Actividad,
    Efecto,
    HighlightsEstructurados,
    IdeaHighlight,
    PestanaFlujo,
    Relevancia,
    ResultadoAnalisis,
    Servicio,
)
from tests import esquema_sql

_MAPA_ETAPAS_ESPERADO: dict[str, tuple[int, bool]] = {
    "pend_ponente_1er_debate": (1, True),
    "pend_1er_debate_camara": (1, False),
    "pend_1er_debate_senado": (1, False),
    "pend_1er_debate_ambas": (1, False),
    "pend_ponente_2do_debate": (2, True),
    "pend_2do_debate_plenaria_camara": (2, False),
    "pend_2do_debate_plenaria_senado": (2, False),
    "pend_2do_debate_ambas": (2, False),
    "pend_ponente_3er_debate": (3, True),
    "pend_3er_debate_camara": (3, False),
    "pend_3er_debate_senado": (3, False),
    "pend_ponente_4to_debate": (4, True),
    "pend_4to_debate_plenaria_camara": (4, False),
    "pend_4to_debate_plenaria_senado": (4, False),
    "pend_sancion": (5, False),
    "ley_sancionada": (5, False),
}


class _RespuestaFake:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _TablaFake:
    def __init__(
        self,
        nombre: str,
        filas: list[dict[str, Any]],
        validar_esquema: bool = False,
    ) -> None:
        self._nombre = nombre
        self._filas = filas
        self._validar = validar_esquema
        self._operacion = "select"
        self._payload: dict[str, Any] | list[dict[str, Any]] | None = None
        self._on_conflict: str | None = None
        self._filtros_eq: list[tuple[str, Any]] = []
        self._filtros_neq: list[tuple[str, Any]] = []
        self._filtros_in: list[tuple[str, set[Any]]] = []
        self._filtros_gte: list[tuple[str, Any]] = []
        self._filtros_lte: list[tuple[str, Any]] = []
        self._filtros_like: list[tuple[str, str]] = []
        self._orden: tuple[str, bool] | None = None
        self._limite: int | None = None
        self._rango: tuple[int, int] | None = None

    def select(self, *_args: str, **_kwargs: Any) -> _TablaFake:
        self._operacion = "select"
        if self._validar and _args:
            esquema_sql.validar_columnas_seleccion(self._nombre, str(_args[0]))
        return self

    def eq(self, campo: str, valor: Any) -> _TablaFake:
        if self._validar:
            esquema_sql.validar_columnas(self._nombre, [campo])
        self._filtros_eq.append((campo, valor))
        return self

    def neq(self, campo: str, valor: Any) -> _TablaFake:
        if self._validar:
            esquema_sql.validar_columnas(self._nombre, [campo])
        self._filtros_neq.append((campo, valor))
        return self

    def in_(self, campo: str, valores: list[Any]) -> _TablaFake:
        if self._validar:
            esquema_sql.validar_columnas(self._nombre, [campo])
        self._filtros_in.append((campo, set(valores)))
        return self

    def gte(self, campo: str, valor: Any) -> _TablaFake:
        if self._validar:
            esquema_sql.validar_columnas(self._nombre, [campo])
        self._filtros_gte.append((campo, valor))
        return self

    def lte(self, campo: str, valor: Any) -> _TablaFake:
        if self._validar:
            esquema_sql.validar_columnas(self._nombre, [campo])
        self._filtros_lte.append((campo, valor))
        return self

    def like(self, campo: str, patron: str) -> _TablaFake:
        if self._validar:
            esquema_sql.validar_columnas(self._nombre, [campo])
        self._filtros_like.append((campo, patron))
        return self

    def ilike(self, campo: str, patron: str) -> _TablaFake:
        return self.like(campo, patron)

    def order(self, campo: str, *, desc: bool = False) -> _TablaFake:
        if self._validar:
            esquema_sql.validar_columnas(self._nombre, [campo])
        self._orden = (campo, desc)
        return self

    def limit(self, cantidad: int) -> _TablaFake:
        self._limite = cantidad
        return self

    def range(self, inicio: int, fin: int) -> _TablaFake:
        self._rango = (inicio, fin)
        return self

    def single(self) -> _TablaFake:
        return self

    def maybe_single(self) -> _TablaFake:
        return self

    def insert(self, payload: dict[str, Any] | list[dict[str, Any]]) -> _TablaFake:
        self._operacion = "insert"
        self._payload = payload
        if self._validar:
            lote_val = payload if isinstance(payload, list) else [payload]
            for item_val in lote_val:
                esquema_sql.validar_insercion(self._nombre, item_val)
        return self

    def upsert(
        self,
        payload: dict[str, Any] | list[dict[str, Any]],
        *,
        on_conflict: str | None = None,
    ) -> _TablaFake:
        self._operacion = "upsert"
        self._payload = payload
        self._on_conflict = on_conflict
        return self

    def update(self, payload: dict[str, Any]) -> _TablaFake:
        self._operacion = "update"
        self._payload = dict(payload)
        if self._validar:
            esquema_sql.validar_columnas(self._nombre, list(payload))
        return self

    def delete(self) -> _TablaFake:
        self._operacion = "delete"
        return self

    def _coincide_like(self, valor: Any, patron: str) -> bool:
        if valor is None:
            return False
        texto = str(valor).lower()
        p = patron.lower()
        if p.startswith("%") and p.endswith("%"):
            return p[1:-1] in texto
        if p.endswith("%"):
            return texto.startswith(p[:-1])
        if p.startswith("%"):
            return texto.endswith(p[1:])
        return texto == p

    def _coincide(self, fila: dict[str, Any]) -> bool:
        if not all(fila.get(c) == v for c, v in self._filtros_eq):
            return False
        if not all(fila.get(c) != v for c, v in self._filtros_neq):
            return False
        if not all(fila.get(c) in vals for c, vals in self._filtros_in):
            return False
        if not all(
            fila.get(c) is not None and str(fila.get(c)) >= str(v)
            for c, v in self._filtros_gte
        ):
            return False
        if not all(
            fila.get(c) is not None and str(fila.get(c)) <= str(v)
            for c, v in self._filtros_lte
        ):
            return False
        return all(
            self._coincide_like(fila.get(c), patron)
            for c, patron in self._filtros_like
        )

    def execute(self) -> _RespuestaFake:
        if self._operacion == "select":
            filas = [dict(f) for f in self._filas if self._coincide(f)]
            if self._orden is not None:
                campo, desc = self._orden
                filas.sort(key=lambda f: f.get(campo) or "", reverse=desc)
            if self._rango is not None:
                inicio, fin = self._rango
                filas = filas[inicio : fin + 1]
            if self._limite is not None:
                filas = filas[: self._limite]
            return _RespuestaFake(filas)

        if self._operacion == "insert" and self._payload is not None:
            lote = (
                self._payload
                if isinstance(self._payload, list)
                else [self._payload]
            )
            creadas: list[dict[str, Any]] = []
            for item in lote:
                nueva = dict(item)
                nueva.setdefault("id", f"{self._nombre}-{len(self._filas) + 1}")
                self._filas.append(nueva)
                creadas.append(dict(nueva))
            return _RespuestaFake(creadas)

        if self._operacion == "upsert" and self._payload is not None:
            lote = (
                self._payload
                if isinstance(self._payload, list)
                else [self._payload]
            )
            claves = (
                [c.strip() for c in self._on_conflict.split(",") if c.strip()]
                if self._on_conflict
                else ["id"]
            )
            guardadas: list[dict[str, Any]] = []
            for item in lote:
                encontrada = None
                for fila in self._filas:
                    if all(fila.get(k) == item.get(k) for k in claves if k in item):
                        encontrada = fila
                        break
                if encontrada is not None:
                    encontrada.update(item)
                    guardadas.append(dict(encontrada))
                else:
                    nueva = dict(item)
                    nueva.setdefault("id", f"{self._nombre}-{len(self._filas) + 1}")
                    self._filas.append(nueva)
                    guardadas.append(dict(nueva))
            return _RespuestaFake(guardadas)

        if self._operacion == "update" and isinstance(self._payload, dict):
            actualizadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if self._coincide(fila):
                    fila.update(self._payload)
                    actualizadas.append(dict(fila))
            return _RespuestaFake(actualizadas)

        if self._operacion == "delete":
            self._filas[:] = [f for f in self._filas if not self._coincide(f)]
            return _RespuestaFake([])

        return _RespuestaFake([])


class _SupabaseFake:
    def __init__(
        self,
        tablas: dict[str, list[dict[str, Any]]] | None = None,
        *,
        validar_esquema: bool = True,
    ) -> None:
        self._validar_esquema = validar_esquema
        self.tablas: dict[str, list[dict[str, Any]]] = {
            "proyectos_ley": [],
            "proyecto_ley_historial": [],
            "registro_ediciones": [],
            "analisis_ia": [],
            "relaciones_normativas": [],
            "registros": [],
            "documentos": [],
            "v_balance_anual": [],
            "v_balance_normas_intervenidas": [],
        }
        if tablas:
            for nombre, filas in tablas.items():
                self.tablas[nombre] = [dict(f) for f in filas]

    def table(self, nombre: str) -> _TablaFake:
        return _TablaFake(
            nombre,
            self.tablas.setdefault(nombre, []),
            self._validar_esquema,
        )


def _proyecto_ley_base(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "pl-1",
        "clave_dedupe": "cr|proyecto_ley|2026|120c_045s",
        "origen_captura": "automatico_programado",
        "numero_camara": "120/2026C",
        "numero_senado": "045/2026S",
        "tipo_ley": "ley_ordinaria",
        "tema": "Transición energética",
        "grupo_tematico": "Energía",
        "servicio": "energia_renovable",
        "actividad": "generacion",
        "objeto": "Promover comunidades energéticas y almacenamiento.",
        "highlights_raw": "Impulsa comunidades energéticas.",
        "highlights": {
            "ideas": [{"t": "Alcance", "x": "Aplica a comunidades rurales.", "sub": []}]
        },
        "corte_mes": "2026-03",
        "estado": "pend_ponente_1er_debate",
        "etapa_orden": 1,
        "pendiente_ponente": True,
        "fecha_ultima_actualizacion_cr": "2026-03-20",
        "efecto": "adiciona",
        "ubicacion_url": "https://congreso.gov.co/proyecto-120",
        "urls_ubicacion": ["https://congreso.gov.co/proyecto-120"],
        "ubicacion_texto": "Gaceta 120",
        "pistas": {},
        "vigente": True,
        "estado_revision": "pendiente_revision",
        "alerta_cambio_estado": False,
        "producto_final": False,
        "titulo_boletin": "Comunidades energéticas",
        "persona_a_cargo": None,
        "aprobado_por": None,
        "aprobado_at": None,
    }
    base.update(overrides)
    return base


class _ClienteIAFake:
    def __init__(self) -> None:
        self.llamadas = 0

    def analizar_documento(self, *_args: Any, **_kwargs: Any) -> Any:
        self.llamadas += 1
        resultado = ResultadoAnalisis(
            proposito="Fomentar proyectos de energía renovable.",
            motivacion="Transición energética y seguridad de abastecimiento.",
            servicio=Servicio.energia_renovable,
            actividad=Actividad.generacion,
            efecto=Efecto.adiciona,
            relevancia=Relevancia.equipo,
            pestana_destino=PestanaFlujo.energia,
            acto_particular=False,
            titulo="Proyecto de Ley 120/2026C",
            objeto="Promover comunidades energéticas y almacenamiento.",
            titulo_boletin="Comunidades energéticas",
            highlights=HighlightsEstructurados(
                ideas=[
                    IdeaHighlight(
                        etiqueta="Incentivos",
                        texto="Crea incentivos tributarios para comunidades rurales.",
                        sub=[],
                    )
                ]
            ),
            relaciones=[],
        )
        return resultado, {
            "modelo": "gemini-test",
            "prompt_version": "v1",
            "tokens_entrada": 120,
            "tokens_salida": 80,
            "costo_usd": 0.0012,
        }


# ---------------------------------------------------------------------------
# 1. derivar_etapa_legislativa
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("estado", "esperado"), list(_MAPA_ETAPAS_ESPERADO.items()))
def test_derivar_etapa_legislativa_16_valores(
    estado: str,
    esperado: tuple[int, bool],
) -> None:
    assert derivar_etapa_legislativa(estado) == esperado


@pytest.mark.parametrize("estado_invalido", [None, "", "estado_inexistente"])
def test_derivar_etapa_legislativa_none_o_desconocido(
    estado_invalido: str | None,
) -> None:
    assert derivar_etapa_legislativa(estado_invalido) == (None, False)


# ---------------------------------------------------------------------------
# 2. es_proyecto_ley_reciente
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dias_atras", [0, 15, 30])
def test_es_proyecto_ley_reciente_dentro_de_30_dias(dias_atras: int) -> None:
    hoy = date(2026, 4, 15)
    assert es_proyecto_ley_reciente(hoy - timedelta(days=dias_atras), hoy=hoy) is True


def test_es_proyecto_ley_reciente_31_dias_o_none() -> None:
    hoy = date(2026, 4, 15)
    assert es_proyecto_ley_reciente(hoy - timedelta(days=31), hoy=hoy) is False
    assert es_proyecto_ley_reciente(None, hoy=hoy) is False


def test_es_proyecto_ley_reciente_sin_tzdata_windows() -> None:
    with patch("zoneinfo.ZoneInfo", side_effect=ModuleNotFoundError("No tzdata")):
        resultado = es_proyecto_ley_reciente(None)
    assert resultado is False


# ---------------------------------------------------------------------------
# 3. guardar_edicion_proyecto_ley
# ---------------------------------------------------------------------------


def test_guardar_edicion_proyecto_ley_diff_urls_y_cambio_estado() -> None:
    sb = _SupabaseFake(
        {"proyectos_ley": [_proyecto_ley_base()]},
        validar_esquema=True,
    )
    cambios = {
        "tema": "Comunidades energéticas rurales",
        "ubicacion_url": (
            "https://congreso.gov.co/proyecto-120?utm_source=mail&_gl=1*abc*def"
        ),
        "urls_ubicacion": [
            "https://congreso.gov.co/gaceta-1?utm_medium=web",
            "https://congreso.gov.co/gaceta-2?_gl=xyz",
        ],
        "estado": "pend_2do_debate_plenaria_camara",
    }

    guardar_edicion_proyecto_ley(sb, "usr-1", "pl-1", cambios)

    pl = sb.tablas["proyectos_ley"][0]
    assert pl["tema"] == "Comunidades energéticas rurales"
    assert pl["ubicacion_url"] == "https://congreso.gov.co/proyecto-120"
    assert pl["urls_ubicacion"] == [
        "https://congreso.gov.co/gaceta-1",
        "https://congreso.gov.co/gaceta-2",
    ]
    assert pl["estado"] == "pend_2do_debate_plenaria_camara"
    assert pl["etapa_orden"] == 2
    assert pl["pendiente_ponente"] is False
    assert pl["alerta_cambio_estado"] is True

    ediciones = sb.tablas["registro_ediciones"]
    campos_editados = {e["campo"] for e in ediciones}
    assert {"tema", "ubicacion_url", "urls_ubicacion", "estado"}.issubset(
        campos_editados
    )
    for edicion in ediciones:
        assert edicion["proyecto_ley_id"] == "pl-1"
        assert edicion["documento_id"] is None
        assert edicion["usuario_id"] == "usr-1"

    historial = sb.tablas["proyecto_ley_historial"]
    assert len(historial) == 1
    assert historial[0]["proyecto_ley_id"] == "pl-1"
    assert historial[0]["estado"] == "pend_2do_debate_plenaria_camara"


# ---------------------------------------------------------------------------
# 4. cambiar_estado_revision_proyecto_ley
# ---------------------------------------------------------------------------


def test_cambiar_estado_revision_aprobar_y_devolver() -> None:
    sb = _SupabaseFake(
        {
            "proyectos_ley": [
                _proyecto_ley_base(
                    alerta_cambio_estado=True,
                    persona_a_cargo=None,
                    aprobado_por=None,
                    aprobado_at=None,
                )
            ]
        },
        validar_esquema=True,
    )

    cambiar_estado_revision_proyecto_ley(sb, "usr-dir", "pl-1", "aprobado")
    pl = sb.tablas["proyectos_ley"][0]
    assert pl["estado_revision"] == "aprobado"
    assert pl["aprobado_por"] == "usr-dir"
    assert pl["aprobado_at"] is not None
    assert pl["persona_a_cargo"] == "usr-dir"
    assert pl["alerta_cambio_estado"] is False

    cambiar_estado_revision_proyecto_ley(sb, "usr-dir", "pl-1", "pendiente_revision")
    pl = sb.tablas["proyectos_ley"][0]
    assert pl["estado_revision"] == "pendiente_revision"
    assert pl["aprobado_por"] is None
    assert pl["aprobado_at"] is None


# ---------------------------------------------------------------------------
# 5. reanalizar_proyecto_ley
# ---------------------------------------------------------------------------


def test_reanalizar_proyecto_ley_persiste_analisis_inmutable() -> None:
    sb = _SupabaseFake(
        {"proyectos_ley": [_proyecto_ley_base(estado_revision="pendiente_revision")]},
        validar_esquema=True,
    )
    cliente = _ClienteIAFake()

    reanalizar_proyecto_ley("pl-1", sb_pipeline=sb, cliente_ia=cliente)

    assert cliente.llamadas == 1
    assert len(sb.tablas["analisis_ia"]) == 1
    fila = sb.tablas["analisis_ia"][0]
    assert fila["proyecto_ley_id"] == "pl-1"
    assert fila["documento_id"] is None
    assert fila["etapa"] == "analisis"


def test_reanalizar_proyecto_ley_rechaza_aprobado() -> None:
    sb = _SupabaseFake(
        {"proyectos_ley": [_proyecto_ley_base(estado_revision="aprobado")]},
        validar_esquema=True,
    )
    cliente = _ClienteIAFake()

    with pytest.raises(ValueError, match="aprobado"):
        reanalizar_proyecto_ley("pl-1", sb_pipeline=sb, cliente_ia=cliente)

    assert cliente.llamadas == 0
    assert sb.tablas["analisis_ia"] == []


# ---------------------------------------------------------------------------
# 6. obtener_balance_anual y listar_anios_disponibles_balance
# ---------------------------------------------------------------------------


def _fixture_balance() -> dict[str, list[dict[str, Any]]]:
    v_balance_anual = [
        {
            "corte_mes": "2026-01",
            "entidad_emisora": "creg",
            "servicio": "energia_renovable",
            "actividad": "generacion",
            "efecto": "modifica",
            "total_registros": 2,
            "total_relaciones_fuertes": 3,
        },
        {
            "corte_mes": "2026-02",
            "entidad_emisora": "mme",
            "servicio": "gas_natural",
            "actividad": "transporte",
            "efecto": "adiciona",
            "total_registros": 1,
            "total_relaciones_fuertes": 1,
        },
        {
            "corte_mes": "2026-03",
            "entidad_emisora": "cr",
            "servicio": "hidrogeno",
            "actividad": "varios",
            "efecto": "deroga",
            "total_registros": 1,
            "total_relaciones_fuertes": 2,
        },
        {
            "corte_mes": "2025-12",
            "entidad_emisora": "creg",
            "servicio": "glp",
            "actividad": "distribucion",
            "efecto": "ninguno",
            "total_registros": 5,
            "total_relaciones_fuertes": 0,
        },
    ]
    v_normas_intervenidas = [
        {
            "corte_mes": "2026-01",
            "destino_clave": "cr|ley|1994|142",
            "destino_texto_ejemplo": "Ley 142 de 1994",
            "total_normas_origen": 2,
            "total_menciones": 3,
        },
        {
            "corte_mes": "2026-02",
            "destino_clave": "cr|ley|1994|142",
            "destino_texto_ejemplo": "Ley 142 de 1994",
            "total_normas_origen": 1,
            "total_menciones": 1,
        },
    ]
    documentos = [
        {
            "id": "doc-pry-1",
            "entidad_emisora": "creg",
            "tipo_norma": "resolucion",
            "tipo_documento": "proyecto",
            "numero": "701 010",
            "numero_norm": "701010",
            "estado": "aprobado",
        },
        {
            "id": "doc-def-1",
            "entidad_emisora": "creg",
            "tipo_norma": "resolucion",
            "tipo_documento": "definitivo",
            "numero": "101 010",
            "numero_norm": "101010",
            "estado": "aprobado",
        },
        {
            "id": "doc-pry-2",
            "entidad_emisora": "mme",
            "tipo_norma": "resolucion",
            "tipo_documento": "proyecto",
            "numero": "40012",
            "numero_norm": "40012",
            "estado": "aprobado",
        },
        {
            "id": "doc-def-2",
            "entidad_emisora": "mme",
            "tipo_norma": "resolucion",
            "tipo_documento": "definitivo",
            "numero": "40012",
            "numero_norm": "40012",
            "estado": "aprobado",
        },
        {
            "id": "doc-pry-na",
            "entidad_emisora": "upme",
            "tipo_norma": "circular",
            "tipo_documento": "proyecto",
            "numero": "N/A",
            "numero_norm": "na",
            "estado": "aprobado",
        },
        {
            "id": "doc-def-na",
            "entidad_emisora": "upme",
            "tipo_norma": "circular",
            "tipo_documento": "definitivo",
            "numero": "N/A",
            "numero_norm": "na",
            "estado": "aprobado",
        },
        {
            "id": "doc-acto-1",
            "entidad_emisora": "sspd",
            "tipo_norma": "resolucion",
            "tipo_documento": "definitivo",
            "numero": "202610001",
            "numero_norm": "202610001",
            "estado": "aprobado",
        },
    ]
    registros = [
        {
            "documento_id": "doc-pry-1",
            "servicio": "energia_renovable",
            "actividad": "generacion",
            "entidad_emisora": "creg",
            "tipo_norma": "resolucion",
            "tipo_documento": "proyecto",
            "numero": "701 010",
            "corte_mes": "2026-01",
            "efecto": "modifica",
            "acto_particular": False,
            "pestana_destino": "proyectos",
        },
        {
            "documento_id": "doc-def-1",
            "servicio": "energia_renovable",
            "actividad": "generacion",
            "entidad_emisora": "creg",
            "tipo_norma": "resolucion",
            "tipo_documento": "definitivo",
            "numero": "101 010",
            "corte_mes": "2026-02",
            "efecto": "modifica",
            "acto_particular": False,
            "pestana_destino": "energia",
        },
        {
            "documento_id": "doc-pry-2",
            "servicio": "gas_natural",
            "actividad": "transporte",
            "entidad_emisora": "mme",
            "tipo_norma": "resolucion",
            "tipo_documento": "proyecto",
            "numero": "40012",
            "corte_mes": "2026-01",
            "efecto": "adiciona",
            "acto_particular": False,
            "pestana_destino": "proyectos",
        },
        {
            "documento_id": "doc-def-2",
            "servicio": "gas_natural",
            "actividad": "transporte",
            "entidad_emisora": "mme",
            "tipo_norma": "resolucion",
            "tipo_documento": "definitivo",
            "numero": "40012",
            "corte_mes": "2026-02",
            "efecto": "adiciona",
            "acto_particular": False,
            "pestana_destino": "gas",
        },
        {
            "documento_id": "doc-pry-na",
            "servicio": "energia_general",
            "actividad": "varios",
            "entidad_emisora": "upme",
            "tipo_norma": "circular",
            "tipo_documento": "proyecto",
            "numero": "N/A",
            "corte_mes": "2026-02",
            "efecto": "ninguno",
            "acto_particular": False,
            "pestana_destino": "proyectos",
        },
        {
            "documento_id": "doc-def-na",
            "servicio": "energia_general",
            "actividad": "varios",
            "entidad_emisora": "upme",
            "tipo_norma": "circular",
            "tipo_documento": "definitivo",
            "numero": "N/A",
            "corte_mes": "2026-03",
            "efecto": "ninguno",
            "acto_particular": False,
            "pestana_destino": "energia",
        },
        {
            "documento_id": "doc-acto-1",
            "servicio": "energia_convencional",
            "actividad": "distribucion",
            "entidad_emisora": "sspd",
            "tipo_norma": "resolucion",
            "tipo_documento": "definitivo",
            "numero": "202610001",
            "corte_mes": "2026-03",
            "efecto": "ninguno",
            "acto_particular": True,
            "pestana_destino": "actos_particulares",
            "titulo": "Recurso empresa XYZ",
        },
    ]
    relaciones = [
        {
            "id": "rel-conv-1",
            "origen_documento_id": "doc-def-1",
            "origen_proyecto_ley_id": None,
            "destino_documento_id": "doc-pry-1",
            "destino_proyecto_ley_id": None,
            "tipo_relacion": "relacionado",
            "destino_texto": "Proyecto CREG 701 010",
            "destino_clave": "creg|resolucion|2026|701010",
            "campo_fuente": "relacionado",
            "evidencia": "La presente resolución adopta el proyecto 701 010.",
        }
    ]
    proyectos_ley = [
        _proyecto_ley_base(
            id="pl-e1",
            estado="pend_ponente_1er_debate",
            etapa_orden=1,
            pendiente_ponente=True,
            estado_revision="aprobado",
            corte_mes="2026-01",
            fecha_ultima_actualizacion_cr=date.today().isoformat(),
        ),
        _proyecto_ley_base(
            id="pl-e5",
            estado="ley_sancionada",
            etapa_orden=5,
            pendiente_ponente=False,
            estado_revision="aprobado",
            corte_mes="2026-03",
            fecha_ultima_actualizacion_cr="2026-01-10",
        ),
    ]
    return {
        "v_balance_anual": v_balance_anual,
        "v_balance_normas_intervenidas": v_normas_intervenidas,
        "documentos": documentos,
        "registros": registros,
        "relaciones_normativas": relaciones,
        "proyectos_ley": proyectos_ley,
    }


def test_listar_anios_disponibles_balance() -> None:
    sb = _SupabaseFake(_fixture_balance(), validar_esquema=True)
    anios = listar_anios_disponibles_balance(sb)
    assert 2026 in anios
    assert 2025 in anios
    assert anios == sorted(anios, reverse=True)


def test_obtener_balance_anual_agregaciones_y_secciones() -> None:
    sb = _SupabaseFake(_fixture_balance(), validar_esquema=True)

    balance = obtener_balance_anual(sb, 2026)

    assert balance["anio"] == 2026
    assert balance["total_registros"] == 4
    assert balance["total_relaciones_fuertes"] == 6

    assert "por_mes" in balance
    assert "por_entidad" in balance
    assert "por_macrosector" in balance
    assert "por_energetico" in balance
    assert "por_tipo_norma" in balance
    assert "por_efecto" in balance

    # Macrosectores: electrico, hidrocarburos, transversal
    assert set(balance["por_macrosector"].keys()) >= {
        "electrico",
        "hidrocarburos",
        "transversal",
    }

    # Normas intervenidas desde v_balance_normas_intervenidas
    assert balance["normas_intervenidas"]
    assert any(
        item.get("destino_clave") == "cr|ley|1994|142"
        for item in balance["normas_intervenidas"]
    )

    # Conversión de proyectos: vinculación por relación + (entidad, numero_norm != na)
    conv = balance["conversion_proyectos"]
    assert conv["total_proyectos"] == 3
    assert conv["convertidos"] == 2

    # Avance legislativo: 5 etapas + recientes + sancionadas + pendientes_ponente
    avance = balance["avance_legislativo"]
    assert avance["sancionadas"] == 1
    assert avance["pendientes_ponente"] == 1
    assert avance["recientes"] == 1
    assert avance["por_etapa"]

    # Actos particulares
    actos = balance["actos_particulares"]
    assert actos["total"] == 1
    assert "por_entidad" in actos
    assert "por_servicio" in actos
    assert "por_mes" in actos
    assert len(actos["items"]) == 1
