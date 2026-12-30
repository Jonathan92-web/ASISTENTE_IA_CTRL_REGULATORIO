"""Pruebas TDD (rojo primero) para los servicios 5B en `normativo.servicios_web`."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

from normativo.config import Settings
from normativo.ia.esquemas import (
    Actividad,
    Efecto,
    HighlightsEstructurados,
    IdeaHighlight,
    PestanaFlujo,
    Relevancia,
    ResultadoAnalisis,
    ResultadoTriage,
    Servicio,
    TriageDecision,
)
from normativo.servicios_web import (
    actualizar_fuente,
    actualizar_perfil_admin,
    crear_fuente,
    disparar_ingesta_y_proceso_manual,
    invitar_usuario_admin,
    listar_descartados,
    listar_usuarios_admin,
    obtener_datos_trazabilidad,
    obtener_salud_fuentes,
    procesar_documento_subido,
    restaurar_descartado,
    toggle_fuente_activa,
)
from tests import esquema_sql

_TODOS_TIPOS_RELACION = (
    "modifica",
    "adiciona",
    "deroga",
    "subroga",
    "sustituye",
    "referencia",
    "relacionado",
)
_CATEGORIAS_DESCARTE = (
    "giro_pago",
    "administrativo_entidad",
    "informativo",
    "fuera_de_alcance",
)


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
        if self._validar:
            lote_val = payload if isinstance(payload, list) else [payload]
            for item_val in lote_val:
                esquema_sql.validar_columnas(self._nombre, list(item_val))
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

    def _coincide(self, fila: dict[str, Any]) -> bool:
        if not all(fila.get(c) == v for c, v in self._filtros_eq):
            return False
        if not all(fila.get(c) != v for c, v in self._filtros_neq):
            return False
        return all(fila.get(c) in vals for c, vals in self._filtros_in)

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


class _StorageBucketFake:
    def __init__(self, nombre: str, archivos: dict[str, dict[str, Any]]) -> None:
        self._nombre = nombre
        self._archivos = archivos

    def upload(
        self,
        path: str,
        file: bytes,
        file_options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._archivos[path] = {
            "bucket": self._nombre,
            "path": path,
            "bytes": file,
            "options": file_options or {},
        }
        return {"path": path, "Key": f"{self._nombre}/{path}"}


class _StorageFake:
    def __init__(self) -> None:
        self.buckets: dict[str, dict[str, dict[str, Any]]] = {}

    def from_(self, bucket: str) -> _StorageBucketFake:
        return _StorageBucketFake(bucket, self.buckets.setdefault(bucket, {}))


class _AuthAdminFake:
    def __init__(self) -> None:
        self.invitaciones: list[dict[str, Any]] = []

    def invite_user_by_email(
        self,
        email: str,
        options: dict[str, Any] | None = None,
    ) -> Any:
        user_id = f"usr-inv-{len(self.invitaciones) + 1}"
        self.invitaciones.append(
            {"email": email, "options": options or {}, "id": user_id}
        )
        return SimpleNamespace(user=SimpleNamespace(id=user_id, email=email))


class _AuthFake:
    def __init__(self) -> None:
        self.admin = _AuthAdminFake()


class _SupabaseFake:
    def __init__(
        self,
        tablas: dict[str, list[dict[str, Any]]] | None = None,
        *,
        validar_esquema: bool = True,
    ) -> None:
        self._validar_esquema = validar_esquema
        self.tablas: dict[str, list[dict[str, Any]]] = {
            "perfiles": [],
            "documentos": [],
            "registros": [],
            "registro_ediciones": [],
            "analisis_ia": [],
            "relaciones_normativas": [],
            "proyectos_ley": [],
            "fuentes": [],
            "runs": [],
            "v_trazabilidad_pendientes": [],
        }
        if tablas:
            for nombre, filas in tablas.items():
                self.tablas[nombre] = [dict(f) for f in filas]
        self.storage = _StorageFake()
        self.auth = _AuthFake()

    def table(self, nombre: str) -> _TablaFake:
        return _TablaFake(
            nombre,
            self.tablas.setdefault(nombre, []),
            self._validar_esquema,
        )


def _resultado_triage_relevante() -> ResultadoTriage:
    return ResultadoTriage(
        decision=TriageDecision.relevante,
        categoria=None,
        motivo="Regulación tarifaria del sector eléctrico.",
        confianza=0.95,
        acto_particular=False,
    )


def _resultado_analisis_valido() -> ResultadoAnalisis:
    return ResultadoAnalisis(
        proposito="Ajustar los criterios tarifarios de comercialización.",
        motivacion="Actualización regulatoria anual del mercado eléctrico.",
        servicio=Servicio.energia_general,
        actividad=Actividad.comercializacion,
        efecto=Efecto.modifica,
        relevancia=Relevancia.equipo,
        pestana_destino=PestanaFlujo.energia,
        acto_particular=False,
        titulo="Resolución CREG 101 099 de 2026",
        objeto="Establecer lineamientos tarifarios para comercialización.",
        titulo_boletin="Ajuste tarifario para comercialización",
        highlights=HighlightsEstructurados(
            ideas=[
                IdeaHighlight(
                    etiqueta="Alcance",
                    texto="Aplica a comercializadores minoristas.",
                    sub=[],
                )
            ],
        ),
        relaciones=[],
    )


def _datos_trazabilidad() -> dict[str, list[dict[str, Any]]]:
    relaciones: list[dict[str, Any]] = []
    for idx, tipo in enumerate(_TODOS_TIPOS_RELACION, start=1):
        tipos_cambio = {"modifica", "adiciona", "deroga", "subroga", "sustituye"}
        es_proyecto = tipo in tipos_cambio and idx % 2 == 0
        origen_doc = f"doc-pry-{idx}" if es_proyecto else f"doc-def-{idx}"
        destino_clave = (
            "creg|resolucion|2024|101001"
            if idx <= 2
            else f"creg|resolucion|2024|10100{idx}"
        )
        relaciones.append(
            {
                "id": f"rel-{idx}",
                "origen_documento_id": origen_doc,
                "origen_proyecto_ley_id": None,
                "tipo_relacion": tipo,
                "destino_texto": f"Resolución CREG 101 00{idx} de 2024",
                "destino_clave": destino_clave,
                "evidencia": f"Cita literal obligatoria #{idx} para tipo {tipo}.",
                "detectada_auto": True,
                "revisada": idx % 2 == 1,
            }
        )

    relaciones.append(
        {
            "id": "rel-pl-1",
            "origen_documento_id": None,
            "origen_proyecto_ley_id": "pl-1",
            "tipo_relacion": "referencia",
            "destino_texto": "Ley 142 de 1994",
            "destino_clave": "cr|ley|1994|142",
            "evidencia": "El proyecto referencia la Ley 142 de 1994.",
            "detectada_auto": True,
            "revisada": False,
        }
    )

    documentos = [
        {"id": f"doc-def-{i}", "estado": "aprobado", "tipo_norma": "resolucion"}
        for i in range(1, 8)
    ] + [
        {"id": f"doc-pry-{i}", "estado": "aprobado", "tipo_norma": "resolucion"}
        for i in (2, 4)
    ]
    registros = [
        {
            "documento_id": f"doc-def-{i}",
            "tipo_documento": "definitivo",
            "titulo": f"Norma definitiva {i}",
            "numero": f"101 0{i}",
            "entidad_emisora": "creg",
        }
        for i in range(1, 8)
    ] + [
        {
            "documento_id": f"doc-pry-{i}",
            "tipo_documento": "proyecto",
            "titulo": f"Proyecto regulatorio {i}",
            "numero": f"701 0{i}",
            "entidad_emisora": "creg",
        }
        for i in (2, 4)
    ]

    return {
        "documentos": documentos,
        "registros": registros,
        "proyectos_ley": [
            {
                "id": "pl-1",
                "titulo": "Proyecto de Ley de transición energética",
                "numero": "123",
                "estado_revision": "aprobado",
            }
        ],
        "relaciones_normativas": relaciones,
        "v_trazabilidad_pendientes": [
            {
                "documento_id": "doc-def-3",
                "titulo": "Norma con relación pendiente",
                "normas_afectadas": "Resolución CREG 090 de 2020",
            }
        ],
    }


def _datos_descartados() -> dict[str, list[dict[str, Any]]]:
    docs: list[dict[str, Any]] = []
    for idx, cat in enumerate(_CATEGORIAS_DESCARTE, start=1):
        docs.append(
            {
                "id": f"doc-desc-{idx}",
                "estado": "descartado",
                "entidad_emisora": "creg" if idx % 2 == 1 else "mme",
                "tipo_norma": "circular",
                "numero": f"00{idx}",
                "epigrafe": (
                    f"Documento descartado {cat} sobre tarifa especial"
                    if idx == 1
                    else f"Documento descartado {cat}"
                ),
                "fecha_publicacion": f"2026-11-0{idx}",
                "categoria_exclusion": cat,
                "motivo_exclusion": f"Motivo de exclusión {cat}",
                "origen_captura": "automatico_programado",
            }
        )
    docs.append(
        {
            "id": "doc-activo-1",
            "estado": "pendiente_revision",
            "entidad_emisora": "creg",
            "tipo_norma": "resolucion",
            "numero": "101 050",
            "epigrafe": "Resolución activa no descartada",
            "fecha_publicacion": "2026-11-10",
            "origen_captura": "automatico_programado",
        }
    )
    return {"documentos": docs}


# ---------------------------------------------------------------------------
# 1. Trazabilidad (T109)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("tipo", _TODOS_TIPOS_RELACION)
def test_trazabilidad_filtra_los_siete_tipos_de_relacion(tipo: str) -> None:
    sb = _SupabaseFake(_datos_trazabilidad())

    res = obtener_datos_trazabilidad(sb, tipo_relacion=tipo)

    relaciones = res["relaciones"]
    assert relaciones
    assert all(r["tipo_relacion"] == tipo for r in relaciones)


def test_trazabilidad_filtra_alcance_metricas_grupos_y_pendientes() -> None:
    sb = _SupabaseFake(_datos_trazabilidad())

    todos = obtener_datos_trazabilidad(sb, alcance="todos")
    definitivas = obtener_datos_trazabilidad(sb, alcance="definitivas")
    proyectos = obtener_datos_trazabilidad(sb, alcance="proyectos")

    assert todos["metricas"]["total_relaciones"] == 8
    assert todos["metricas"]["pendientes_revisar"] == 4
    assert todos["metricas"]["cambios_en_tramite"] == 2
    assert todos["metricas"]["pendientes_documentar"] == 1

    assert len(definitivas["relaciones"]) == 5
    assert all(r["origen_documento_id"].startswith("doc-def-") for r in definitivas["relaciones"])

    assert len(proyectos["relaciones"]) == 3
    ids_proyectos = {r["id"] for r in proyectos["relaciones"]}
    assert ids_proyectos == {"rel-2", "rel-4", "rel-pl-1"}

    # cambios_en_tramite incluye solo proyectos con modifica/adiciona/deroga/subroga/sustituye
    # (excluye rel-pl-1 porque es 'referencia').
    ids_tramite = {r["id"] for r in todos["cambios_en_tramite"]}
    assert ids_tramite == {"rel-2", "rel-4"}

    assert len(todos["pendientes_documentar"]) == 1
    assert todos["pendientes_documentar"][0]["documento_id"] == "doc-def-3"

    grupos = {g["destino_clave"]: g for g in todos["grupos_destino"]}
    grupo_compartido = grupos["creg|resolucion|2024|101001"]
    evidencias = {e["evidencia"] for e in grupo_compartido["enlaces"]}
    assert len(evidencias) == 2
    assert "Cita literal obligatoria #1 para tipo modifica." in evidencias
    assert "Cita literal obligatoria #2 para tipo adiciona." in evidencias


def test_trazabilidad_filtra_por_busqueda() -> None:
    sb = _SupabaseFake(_datos_trazabilidad())

    res = obtener_datos_trazabilidad(sb, busqueda="Ley 142")

    assert [r["id"] for r in res["relaciones"]] == ["rel-pl-1"]


# ---------------------------------------------------------------------------
# 2. Descartados (T051)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("categoria", _CATEGORIAS_DESCARTE)
def test_listar_descartados_filtra_por_categoria_y_retorna_metadatos(
    categoria: str,
) -> None:
    sb = _SupabaseFake(_datos_descartados())

    res = listar_descartados(sb, categoria=categoria, pagina=1, por_pagina=2)

    assert res["pagina"] == 1
    assert res["por_pagina"] == 2
    assert res["total"] == 1
    assert res["total_paginas"] == 1
    assert len(res["items"]) == 1
    assert res["items"][0]["categoria_exclusion"] == categoria
    assert isinstance(res["conteo_por_categoria"], dict)
    for cat in _CATEGORIAS_DESCARTE:
        assert res["conteo_por_categoria"][cat] == 1


def test_listar_descartados_filtra_por_busqueda() -> None:
    sb = _SupabaseFake(_datos_descartados())

    res = listar_descartados(sb, busqueda="tarifa especial")

    assert res["total"] == 1
    assert res["items"][0]["id"] == "doc-desc-1"


def test_restaurar_descartado_sin_registro_dispara_ia() -> None:
    sb_user = _SupabaseFake(_datos_descartados())
    sb_pipe = _SupabaseFake(_datos_descartados())
    cfg = Settings()

    with patch(
        "normativo.pipeline.analisis.reanalizar_documento",
        return_value=_resultado_analisis_valido(),
    ) as mock_reanalizar:
        res = restaurar_descartado(
            sb_user,
            "doc-desc-1",
            sb_pipeline=sb_pipe,
            settings=cfg,
        )

    assert res["documento_id"] == "doc-desc-1"
    doc_user = next(d for d in sb_user.tablas["documentos"] if d["id"] == "doc-desc-1")
    assert doc_user["estado"] == "pendiente_revision"
    mock_reanalizar.assert_called_once()


def test_restaurar_descartado_con_registro_no_reejecuta_ia() -> None:
    datos = _datos_descartados()
    datos["registros"] = [
        {
            "documento_id": "doc-desc-2",
            "titulo": "Registro existente",
            "numero": "002",
        }
    ]
    sb_user = _SupabaseFake(datos)
    sb_pipe = _SupabaseFake(datos)
    cfg = Settings()

    with patch("normativo.pipeline.analisis.reanalizar_documento") as mock_reanalizar:
        res = restaurar_descartado(
            sb_user,
            "doc-desc-2",
            sb_pipeline=sb_pipe,
            settings=cfg,
        )

    assert res["documento_id"] == "doc-desc-2"
    doc_user = next(d for d in sb_user.tablas["documentos"] if d["id"] == "doc-desc-2")
    assert doc_user["estado"] == "pendiente_revision"
    mock_reanalizar.assert_not_called()


def test_restaurar_descartado_valida_existencia_y_estado() -> None:
    sb_user = _SupabaseFake(_datos_descartados())

    with pytest.raises(ValueError, match="no existe|encontr"):
        restaurar_descartado(sb_user, "doc-inexistente")

    with pytest.raises(ValueError, match="descartado"):
        restaurar_descartado(sb_user, "doc-activo-1")


# ---------------------------------------------------------------------------
# 3. Fuentes y corridas (T052)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("restante", "espera_alerta"),
    [(199, True), (200, False), (750, False)],
)
def test_obtener_salud_fuentes_reporta_cuota_croma_e_inactividad(
    restante: int,
    espera_alerta: bool,
) -> None:
    ahora = datetime.now(UTC)
    hace_10_dias = (ahora - timedelta(days=10)).isoformat()
    hace_1_dia = (ahora - timedelta(days=1)).isoformat()

    sb = _SupabaseFake(
        {
            "fuentes": [
                {
                    "id": "f-activa-reciente",
                    "nombre": "CREG Croma",
                    "entidad_emisora": "creg",
                    "activa": True,
                    "requiere_actions": False,
                },
                {
                    "id": "f-activa-inactiva",
                    "nombre": "UPME",
                    "entidad_emisora": "upme",
                    "activa": True,
                    "requiere_actions": True,
                },
                {
                    "id": "f-inactiva",
                    "nombre": "Fuente apagada",
                    "entidad_emisora": "otro",
                    "activa": False,
                    "requiere_actions": False,
                },
            ],
            "runs": [
                {
                    "id": "run-1",
                    "fuente_id": "f-activa-reciente",
                    "estado": "ok",
                    "disparador": "cron_programado",
                    "inicio": hace_1_dia,
                    "fin": hace_1_dia,
                    "detalle": {"croma_rate_limit_remaining": restante},
                },
                {
                    "id": "run-2",
                    "fuente_id": "f-activa-inactiva",
                    "estado": "ok",
                    "disparador": "cron_programado",
                    "inicio": hace_10_dias,
                    "fin": hace_10_dias,
                },
            ],
        }
    )

    salud = obtener_salud_fuentes(sb, dias_sin_corrida_alerta=8)

    croma = salud["croma"]
    assert croma["alerta_cuota_baja"] is espera_alerta
    assert croma["restante"] == restante
    assert croma["porcentaje"] == pytest.approx(restante / 1500 * 100, rel=1e-2)

    ids_alerta = {a["fuente_id"] for a in salud["alertas_inactividad"]}
    assert "f-activa-inactiva" in ids_alerta
    assert "f-activa-reciente" not in ids_alerta
    assert "f-inactiva" not in ids_alerta


def test_disparar_ingesta_rechaza_fuente_que_requiere_actions() -> None:
    sb = _SupabaseFake(
        {
            "fuentes": [
                {
                    "id": "f-actions",
                    "nombre": "MME Proyectos",
                    "entidad_emisora": "mme",
                    "activa": True,
                    "requiere_actions": True,
                }
            ]
        }
    )

    with pytest.raises(ValueError, match="GitHub Actions"):
        disparar_ingesta_y_proceso_manual(
            grupo_fuente="f-actions",
            sb_pipeline=sb,
            settings=Settings(),
        )


def test_disparar_ingesta_propaga_corrida_en_curso() -> None:
    from normativo.pipeline.bloqueo import CorridaBloqueadaError

    ahora = datetime.now(UTC).isoformat()
    sb = _SupabaseFake(
        {
            "runs": [
                {
                    "id": "run-en-curso",
                    "estado": "en_curso",
                    "disparador": "cron_programado",
                    "heartbeat_at": ahora,
                    "inicio": ahora,
                }
            ]
        }
    )

    with pytest.raises(CorridaBloqueadaError):
        disparar_ingesta_y_proceso_manual(
            sb_pipeline=sb,
            settings=Settings(),
        )


# ---------------------------------------------------------------------------
# 4. Carga manual (T053)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("nombre", ["malware.exe", "notas.txt"])
def test_procesar_documento_subido_rechaza_extension_no_soportada(nombre: str) -> None:
    sb = _SupabaseFake()

    with pytest.raises(ValueError, match="extensi|formato|soportad"):
        procesar_documento_subido(
            "usr-1",
            b"contenido",
            nombre,
            sb_pipeline=sb,
            settings=Settings(),
        )


def test_procesar_documento_subido_rechaza_archivo_mayor_50mb() -> None:
    sb = _SupabaseFake()
    archivo_grande = b"x" * (50 * 1024 * 1024 + 1)

    with pytest.raises(ValueError, match="50|tama|MB"):
        procesar_documento_subido(
            "usr-1",
            archivo_grande,
            "resolucion.pdf",
            sb_pipeline=sb,
            settings=Settings(),
        )


@pytest.mark.parametrize("nombre", ["resolucion.pdf", "circular.docx"])
def test_procesar_documento_subido_no_se_bloquea_con_scraping_en_curso_y_avisa_duplicado(
    nombre: str,
) -> None:
    contenido = b"%PDF-1.4 contenido de prueba para carga manual"
    digest = hashlib.sha256(contenido).hexdigest()
    ahora = datetime.now(UTC).isoformat()

    sb = _SupabaseFake(
        {
            "runs": [
                {
                    "id": "run-scraping-activo",
                    "estado": "en_curso",
                    "disparador": "cron_programado",
                    "heartbeat_at": ahora,
                    "inicio": ahora,
                }
            ],
            "documentos": [
                {
                    "id": "doc-existente",
                    "estado": "aprobado",
                    "contenido_hash": digest,
                    "entidad_emisora": "creg",
                    "tipo_norma": "resolucion",
                    "numero": "101 099",
                }
            ],
        },
        validar_esquema=True,
    )

    with (
        patch(
            "normativo.pipeline.triage.ejecutar_triage_documento",
            return_value=_resultado_triage_relevante(),
        ),
        patch(
            "normativo.pipeline.analisis.reanalizar_documento",
            return_value=_resultado_analisis_valido(),
        ),
    ):
        res = procesar_documento_subido(
            "usr-analista",
            contenido,
            nombre,
            metadata={"entidad_emisora": "creg", "numero": "101 099"},
            sb_pipeline=sb,
            settings=Settings(),
        )

    assert "documentos-subidos" in sb.storage.buckets
    assert sb.storage.buckets["documentos-subidos"]
    assert res["aviso_duplicado"]

    nuevos = [
        d for d in sb.tablas["documentos"] if d.get("origen_captura") == "documento_subido"
    ]
    assert len(nuevos) == 1


# ---------------------------------------------------------------------------
# 5. Admin (T055)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rol_no_admin", ["analista", "director"])
def test_funciones_admin_rechazan_roles_no_admin(rol_no_admin: str) -> None:
    sb = _SupabaseFake(
        {
            "perfiles": [
                {
                    "id": "usr-sol",
                    "nombre": "Usuario No Admin",
                    "iniciales": "UN",
                    "rol": rol_no_admin,
                    "activo": True,
                }
            ],
            "fuentes": [
                {
                    "id": "f-1",
                    "nombre": "CREG",
                    "entidad": "CREG",
                    "url": "https://creg.gov.co",
                    "tecnologia": "api",
                    "activa": True,
                }
            ],
        }
    )

    with pytest.raises(PermissionError):
        listar_usuarios_admin(sb, solicitante_id="usr-sol")
    with pytest.raises(PermissionError):
        actualizar_perfil_admin(
            sb, "usr-sol", {"rol": "admin"}, solicitante_id="usr-sol"
        )
    with pytest.raises(PermissionError):
        invitar_usuario_admin(
            sb,
            "nuevo@viable.co",
            "Nuevo Usuario",
            "analista",
            sb_pipeline=sb,
            solicitante_id="usr-sol",
        )
    with pytest.raises(PermissionError):
        crear_fuente(
            sb,
            {"nombre": "ANH", "entidad_emisora": "anh", "url": "https://anh.gov.co"},
            solicitante_id="usr-sol",
        )
    with pytest.raises(PermissionError):
        actualizar_fuente(
            sb, "f-1", {"nombre": "CREG Editada"}, solicitante_id="usr-sol"
        )
    with pytest.raises(PermissionError):
        toggle_fuente_activa(sb, "f-1", False, solicitante_id="usr-sol")


def test_funciones_admin_permiten_gestion_completa_a_admin() -> None:
    sb = _SupabaseFake(
        {
            "perfiles": [
                {
                    "id": "usr-admin",
                    "nombre": "Admin Principal",
                    "iniciales": "AP",
                    "rol": "admin",
                    "activo": True,
                },
                {
                    "id": "usr-2",
                    "nombre": "Analista Base",
                    "iniciales": "AB",
                    "rol": "analista",
                    "activo": True,
                },
            ],
            "fuentes": [
                {
                    "id": "f-1",
                    "nombre": "CREG",
                    "entidad": "CREG",
                    "url": "https://creg.gov.co",
                    "tecnologia": "api",
                    "activa": True,
                }
            ],
        }
    )

    usuarios = listar_usuarios_admin(sb, solicitante_id="usr-admin")
    assert len(usuarios) == 2

    actualizado = actualizar_perfil_admin(
        sb,
        "usr-2",
        {"rol": "director", "activo": True},
        solicitante_id="usr-admin",
    )
    assert actualizado["rol"] == "director"

    invitado = invitar_usuario_admin(
        sb,
        "nuevo@viable.co",
        "Nuevo Analista",
        "analista",
        sb_pipeline=sb,
        solicitante_id="usr-admin",
    )
    assert len(sb.auth.admin.invitaciones) == 1
    assert sb.auth.admin.invitaciones[0]["email"] == "nuevo@viable.co"
    assert invitado["rol"] == "analista"
    assert any(p.get("nombre") == "Nuevo Analista" for p in sb.tablas["perfiles"])

    nueva_fuente = crear_fuente(
        sb,
        {
            "nombre": "UPME Convocatorias",
            "entidad": "UPME",
            "url": "https://upme.gov.co",
            "tecnologia": "js",
            "requiere_actions": True,
        },
        solicitante_id="usr-admin",
    )
    assert nueva_fuente["nombre"] == "UPME Convocatorias"

    fuente_editada = actualizar_fuente(
        sb,
        nueva_fuente["id"],
        {"nombre": "UPME Actualizada"},
        solicitante_id="usr-admin",
    )
    assert fuente_editada["nombre"] == "UPME Actualizada"

    fuente_off = toggle_fuente_activa(
        sb,
        nueva_fuente["id"],
        False,
        solicitante_id="usr-admin",
    )
    assert fuente_off["activa"] is False


def test_ejecutar_ingesta_actualiza_ultimo_ok_at_y_emite_progreso() -> None:
    from normativo.pipeline.runner import ejecutar_ingesta
    from normativo.sources.base import ItemCrudo

    class _ScraperFake:
        nombre = "creg_croma"
        grupo = "creg"

        def listar(self, desde: Any = None) -> list[ItemCrudo]:
            return [
                ItemCrudo(
                    fuente_id="00000000-0000-4000-8000-000000000001",
                    entidad_emisora="creg",
                    tipo_norma="resolucion",
                    tipo_documento="definitivo",
                    numero="101 200",
                    epigrafe="Resolución de prueba progreso",
                    url_ubicacion="https://creg.gov.co/res-200",
                )
            ]

    sb = _SupabaseFake(
        tablas={
            "fuentes": [
                {
                    "id": "f-creg-1",
                    "entidad": "CREG",
                    "nombre": "CREG — Resoluciones",
                    "grupo": "creg_croma",
                    "activa": True,
                    "ultimo_ok_at": None,
                },
                {
                    "id": "f-otra",
                    "entidad": "UPME",
                    "nombre": "UPME — Resoluciones",
                    "grupo": "upme",
                    "activa": False,
                    "ultimo_ok_at": None,
                },
            ],
            "documentos": [],
            "runs": [],
        }
    )
    eventos: list[dict[str, Any]] = []
    with patch(
        "normativo.pipeline.runner._construir_scrapers",
        return_value=[_ScraperFake()],
    ):
        res = ejecutar_ingesta(
            client=sb,
            disparador="manual_boton",
            on_progress=eventos.append,
        )

    assert res["nuevos"] == 1
    assert sb.tablas["fuentes"][0]["ultimo_ok_at"] is not None
    assert sb.tablas["fuentes"][1]["ultimo_ok_at"] is None
    assert any(ev.get("fase") == "captura" for ev in eventos)
    assert any(ev.get("porcentaje") == 35 for ev in eventos)


def test_disparar_ingesta_actualiza_runs_descartados_y_propaga_progreso() -> None:
    sb = _SupabaseFake(
        tablas={
            "fuentes": [
                {
                    "id": "f-1",
                    "entidad": "CREG",
                    "nombre": "CREG — Resoluciones",
                    "grupo": "creg_croma",
                    "activa": True,
                    "requiere_actions": False,
                }
            ],
            "runs": [],
        }
    )
    eventos: list[dict[str, Any]] = []

    def _fake_ingesta(**kwargs: Any) -> dict[str, Any]:
        cb = kwargs.get("on_progress")
        assert cb is not None
        cb({"fase": "captura", "porcentaje": 35, "mensaje": "Captura ok"})
        sb.tablas["runs"].append(
            {
                "id": "run-123",
                "estado": "ok",
                "descartados": 0,
                "errores": 0,
                "detalle": {},
            }
        )
        return {"run_id": "run-123", "nuevos": 2, "errores": 0, "detalle": {}}

    def _fake_proceso(**kwargs: Any) -> dict[str, Any]:
        cb = kwargs.get("on_progress")
        assert cb is not None
        cb({"fase": "ia", "porcentaje": 80, "mensaje": "Analizando doc 1/1"})
        return {
            "procesados": 2,
            "pendientes_revision": 1,
            "descartados": 1,
            "errores": 0,
            "costo_usd": 0.012,
        }

    with (
        patch("normativo.servicios_web.ejecutar_ingesta", side_effect=_fake_ingesta),
        patch(
            "normativo.servicios_web.procesar_documentos_nuevos",
            side_effect=_fake_proceso,
        ),
    ):
        disparar_ingesta_y_proceso_manual(
            sb_pipeline=sb,
            on_progress=eventos.append,
        )

    assert sb.tablas["runs"][0]["descartados"] == 1
    assert sb.tablas["runs"][0]["detalle"]["proceso_ia"]["pendientes_revision"] == 1
    assert [ev.get("fase") for ev in eventos] == ["captura", "ia", "cierre"]


def test_procesar_documento_subido_emite_progreso_ordenado() -> None:
    sb = _SupabaseFake(
        tablas={
            "documentos": [],
            "registros": [],
            "relaciones_normativas": [],
        },
        validar_esquema=True,
    )
    eventos: list[dict[str, Any]] = []
    with (
        patch(
            "normativo.servicios_web.triage_mod.ejecutar_triage_documento",
            return_value=_resultado_triage_relevante(),
        ),
        patch(
            "normativo.servicios_web.analisis_mod.reanalizar_documento",
            return_value=_resultado_analisis_valido(),
        ),
    ):
        res = procesar_documento_subido(
            "usr-1",
            b"%PDF-1.4 contenido prueba progreso",
            "resolucion_progreso.pdf",
            {"entidad_emisora": "creg", "tipo_norma": "resolucion", "numero": "901"},
            sb_pipeline=sb,
            on_progress=eventos.append,
        )

    assert res["estado"] == "pendiente_revision"
    porcentajes = [int(ev["porcentaje"]) for ev in eventos if "porcentaje" in ev]
    assert porcentajes == sorted(porcentajes)
    assert porcentajes[0] == 25
    assert porcentajes[-1] == 100

    doc = sb.tablas["documentos"][0]
    assert doc["numero_norm"] == "901"
    assert doc["contenido_hash"]
    assert "alerta_desfase_fechas" in doc


# ---------------------------------------------------------------------------
# Validación contra el esquema real de Postgres (supabase/migrations/*.sql)
# ---------------------------------------------------------------------------


def test_esquema_sql_conoce_columnas_reales_de_documentos() -> None:
    columnas = esquema_sql.cargar_esquema()["documentos"]
    assert "contenido_hash" in columnas
    assert "hash_contenido" not in columnas
    assert columnas["numero_norm"].obligatoria_sin_default is True
    assert columnas["estado"].obligatoria_sin_default is False


def test_fake_con_esquema_rechaza_columna_inexistente_en_select() -> None:
    sb = _SupabaseFake(validar_esquema=True)
    with pytest.raises(RuntimeError, match="hash_contenido does not exist"):
        sb.table("documentos").select("id, hash_contenido").execute()


def test_fake_con_esquema_rechaza_insert_sin_numero_norm() -> None:
    sb = _SupabaseFake(validar_esquema=True)
    payload = {
        "origen_captura": "documento_subido",
        "entidad_emisora": "creg",
        "tipo_norma": "resolucion",
        "tipo_documento": "definitivo",
        "numero": "1",
        "clave_dedupe": "x",
    }
    with pytest.raises(RuntimeError, match="numero_norm"):
        sb.table("documentos").insert(payload).execute()
