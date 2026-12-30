"""Pruebas TDD para `normativo.servicios_web`, `normativo.db` y `normativo_web.estado.*`."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from pydantic import SecretStr

from normativo.config import Settings
from normativo.db import crear_cliente_supabase_usuario
from normativo.servicios_web import (
    autenticar_usuario_supabase,
    cambiar_estado_registro,
    gestionar_relacion_normativa,
    guardar_edicion_registro,
    listar_registros,
    obtener_dashboard_inicio,
    reanalizar_desde_ui,
)


class _RespuestaFake:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _TablaFake:
    def __init__(self, nombre: str, filas: list[dict[str, Any]]) -> None:
        self._nombre = nombre
        self._filas = filas
        self._operacion = "select"
        self._payload: dict[str, Any] | list[dict[str, Any]] | None = None
        self._filtros_eq: list[tuple[str, Any]] = []
        self._filtros_in: list[tuple[str, set[Any]]] = []
        self._orden: tuple[str, bool] | None = None
        self._limite: int | None = None

    def select(self, *_args: str) -> _TablaFake:
        self._operacion = "select"
        return self

    def eq(self, campo: str, valor: Any) -> _TablaFake:
        self._filtros_eq.append((campo, valor))
        return self

    def in_(self, campo: str, valores: list[Any]) -> _TablaFake:
        self._filtros_in.append((campo, set(valores)))
        return self

    def order(self, campo: str, *, desc: bool = False) -> _TablaFake:
        self._orden = (campo, desc)
        return self

    def limit(self, cantidad: int) -> _TablaFake:
        self._limite = cantidad
        return self

    def insert(self, payload: dict[str, Any] | list[dict[str, Any]]) -> _TablaFake:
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
        if not all(fila.get(c) == v for c, v in self._filtros_eq):
            return False
        return all(fila.get(c) in vals for c, vals in self._filtros_in)

    def execute(self) -> _RespuestaFake:
        if self._operacion == "select":
            filas = [dict(f) for f in self._filas if self._coincide(f)]
            if self._orden is not None:
                campo, desc = self._orden
                filas.sort(key=lambda f: f.get(campo) or "", reverse=desc)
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

        if self._operacion == "update" and isinstance(self._payload, dict):
            actualizadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if self._coincide(fila):
                    fila.update(self._payload)
                    actualizadas.append(dict(fila))
            return _RespuestaFake(actualizadas)

        if self._operacion == "delete":
            restantes = [f for f in self._filas if not self._coincide(f)]
            self._filas[:] = restantes
            return _RespuestaFake([])

        return _RespuestaFake([])


class _AuthFake:
    def __init__(
        self,
        *,
        usuario_id: str = "usr-1",
        correo: str = "analista@viable.co",
        access_token: str = "tok-access-privado",
        refresh_token: str = "tok-refresh-privado",
    ) -> None:
        self._usuario_id = usuario_id
        self._correo = correo
        self._access_token = access_token
        self._refresh_token = refresh_token
        self.ultimo_set_session: tuple[str, str] | None = None

    def sign_in_with_password(self, _credenciales: dict[str, str]) -> Any:
        return SimpleNamespace(
            user=SimpleNamespace(id=self._usuario_id, email=self._correo),
            session=SimpleNamespace(
                access_token=self._access_token,
                refresh_token=self._refresh_token,
            ),
        )

    def set_session(self, access_token: str, refresh_token: str) -> None:
        self.ultimo_set_session = (access_token, refresh_token)


class _PostgrestFake:
    def __init__(self) -> None:
        self.ultimo_token: str | None = None

    def auth(self, token: str) -> None:
        self.ultimo_token = token


class _SupabaseFake:
    def __init__(
        self,
        tablas: dict[str, list[dict[str, Any]]] | None = None,
        *,
        auth: _AuthFake | None = None,
    ) -> None:
        self.tablas: dict[str, list[dict[str, Any]]] = {
            "perfiles": [],
            "documentos": [],
            "registros": [],
            "registro_ediciones": [],
            "analisis_ia": [],
            "relaciones_normativas": [],
            "proyectos_ley": [],
        }
        if tablas:
            for nombre, filas in tablas.items():
                self.tablas[nombre] = [dict(f) for f in filas]
        self.auth = auth or _AuthFake()
        self.postgrest = _PostgrestFake()

    def table(self, nombre: str) -> _TablaFake:
        return _TablaFake(nombre, self.tablas.setdefault(nombre, []))


def _datos_base_registro(
    *,
    doc_id: str = "doc-1",
    estado: str = "pendiente_revision",
    fecha_emision: str = "2026-11-20",
    fecha_publicacion: str = "2026-11-24",
    persona_a_cargo: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    return {
        "documentos": [
            {
                "id": doc_id,
                "estado": estado,
                "entidad_emisora": "creg",
                "tipo_norma": "resolucion",
                "numero": "101 001",
                "epigrafe": "Por la cual se ajusta la tarifa",
                "url_ubicacion": "https://gestornormativo.creg.gov.co/res/101-001",
                "fecha_emision": fecha_emision,
                "fecha_publicacion": fecha_publicacion,
                "origen_captura": "automatico_programado",
            }
        ],
        "registros": [
            {
                "documento_id": doc_id,
                "entidad_emisora": "creg",
                "tipo_norma": "resolucion",
                "tipo_documento": "definitivo",
                "numero": "101 001",
                "servicio": "energia_general",
                "actividad": "comercializacion",
                "efecto": "modifica",
                "fecha_emision": fecha_emision,
                "fecha_publicacion": fecha_publicacion,
                "corte_mes": "2026-11",
                "titulo": "Ajuste tarifario",
                "objeto": "Ajustar la tarifa de referencia",
                "ubicacion_url": "https://gestornormativo.creg.gov.co/res/101-001",
                "acto_particular": False,
                "pestana_destino": "energia",
                "alerta_desfase_fechas": False,
                "persona_a_cargo": persona_a_cargo,
                "aprobado_por": None,
                "aprobado_at": None,
            }
        ],
        "analisis_ia": [
            {
                "id": "ana-1",
                "documento_id": doc_id,
                "etapa": "analisis",
                "version": 1,
                "objeto": "Objeto propuesto por IA",
                "servicio": "energia_general",
                "relevancia": "alta",
            }
        ],
    }


def test_autenticar_usuario_activo_carga_perfil() -> None:
    sb = _SupabaseFake(
        {
            "perfiles": [
                {
                    "id": "usr-1",
                    "nombre": "Ana Perez",
                    "iniciales": "AP",
                    "rol": "revisor",
                    "activo": True,
                }
            ]
        },
        auth=_AuthFake(usuario_id="usr-1", correo="ana@viable.co"),
    )

    sesion = autenticar_usuario_supabase("ana@viable.co", "clave-valida", client=sb)

    assert sesion.usuario_id == "usr-1"
    assert sesion.nombre == "Ana Perez"
    assert sesion.iniciales == "AP"
    assert sesion.rol == "revisor"
    assert sesion.activo is True
    assert sb.postgrest.ultimo_token == "tok-access-privado"


def test_autenticar_usuario_inactivo_rechaza_con_permission_error() -> None:
    sb = _SupabaseFake(
        {
            "perfiles": [
                {
                    "id": "usr-inactivo",
                    "nombre": "Usuario Inactivo",
                    "iniciales": "UI",
                    "rol": "lector",
                    "activo": False,
                }
            ]
        },
        auth=_AuthFake(usuario_id="usr-inactivo", correo="inactivo@viable.co"),
    )

    with pytest.raises(PermissionError, match="inactivo"):
        autenticar_usuario_supabase("inactivo@viable.co", "clave", client=sb)


def test_crear_cliente_supabase_usuario_rechaza_sb_secret() -> None:
    cfg = Settings(
        supabase_url="https://ejemplo.supabase.co",
        supabase_anon_key=SecretStr("sb_secret_no_debe_permitirse"),
    )

    with pytest.raises(ValueError, match="sb_secret_"):
        crear_cliente_supabase_usuario(cfg)


def test_sesion_state_no_expone_secretos_en_vars_publicas() -> None:
    from normativo_web.estado.sesion import SesionState

    prohibidas = ("access_token", "refresh_token", "service_role", "croma_api_key")
    nombres_publicos = {
        nombre
        for nombre in getattr(SesionState, "vars", {})
        if not nombre.startswith("_")
    }
    nombres_publicos.update(
        nombre
        for nombre in vars(SesionState)
        if not nombre.startswith("_") and not callable(getattr(SesionState, nombre))
    )

    for nombre in nombres_publicos:
        lower = nombre.lower()
        for prohibida in prohibidas:
            assert prohibida not in lower, (
                f"Variable pública prohibida expuesta en SesionState: {nombre}"
            )


def test_guardar_edicion_audita_limpia_url_y_recalcula_desfase() -> None:
    sb = _SupabaseFake(_datos_base_registro())
    url_sucia = (
        "https://gestornormativo.creg.gov.co/res/101-001"
        "?id=99&utm_source=boletin&_gl=1*xyz*&_ga=GA1"
    )

    res = guardar_edicion_registro(
        sb,
        "usr-revisor",
        "doc-1",
        {
            "objeto": "Ajustar tarifa con criterios de eficiencia",
            "ubicacion_url": url_sucia,
            "fecha_emision": "2026-11-30",
            "fecha_publicacion": "2026-12-01",
        },
    )

    reg = res["registro"]
    assert reg["ubicacion_url"] == "https://gestornormativo.creg.gov.co/res/101-001?id=99"
    assert reg["alerta_desfase_fechas"] is True
    assert isinstance(res["advertencias"], list)
    assert any(
        adv.get("codigo") == "desfase_fechas" for adv in res["advertencias"]
    )

    ediciones = sb.tablas["registro_ediciones"]
    por_campo = {e["campo"]: e for e in ediciones}
    assert "objeto" in por_campo
    assert por_campo["objeto"]["valor_ia"] == "Objeto propuesto por IA"
    assert por_campo["objeto"]["valor_final"] == "Ajustar tarifa con criterios de eficiencia"
    assert por_campo["objeto"]["usuario_id"] == "usr-revisor"
    assert por_campo["ubicacion_url"]["valor_final"] == (
        "https://gestornormativo.creg.gov.co/res/101-001?id=99"
    )

    res_sin_desfase = guardar_edicion_registro(
        sb,
        "usr-revisor",
        "doc-1",
        {
            "fecha_emision": "2026-11-20",
            "fecha_publicacion": "2026-11-24",
        },
    )
    assert res_sin_desfase["registro"]["alerta_desfase_fechas"] is False


def test_cambiar_estado_aprobar_asigna_metadatos_y_valida_transicion() -> None:
    sb = _SupabaseFake(_datos_base_registro(persona_a_cargo=None))

    res = cambiar_estado_registro(sb, "usr-aprobador", "doc-1", "aprobado")
    assert res["estado_anterior"] == "pendiente_revision"
    assert res["estado_nuevo"] == "aprobado"
    reg = res["registro"]
    assert reg["aprobado_por"] == "usr-aprobador"
    assert reg["aprobado_at"] is not None
    assert reg["persona_a_cargo"] == "usr-aprobador"

    with pytest.raises(ValueError, match="no permitida"):
        cambiar_estado_registro(sb, "usr-aprobador", "doc-1", "descartado")


def test_reanalizar_desde_ui_rechaza_documento_aprobado() -> None:
    sb = _SupabaseFake(_datos_base_registro(estado="aprobado"))
    cfg = Settings()

    with patch("normativo.ia.cliente.invocar_estructurado") as mock_ia:
        with pytest.raises(ValueError, match="aprobado"):
            reanalizar_desde_ui("doc-1", sb_pipeline=sb, settings=cfg)
        mock_ia.assert_not_called()


def test_gestionar_relacion_normativa_exige_evidencia_y_confirma() -> None:
    sb = _SupabaseFake(
        {
            "relaciones_normativas": [
                {
                    "id": "rel-1",
                    "origen_documento_id": "doc-1",
                    "tipo_relacion": "modifica",
                    "destino_texto": "Resolución CREG 101 001 de 2024",
                    "destino_clave": "creg|resolucion|2024|101001",
                    "evidencia": "Modifica el artículo 2 de la Resolución CREG 101 001.",
                    "revisada": False,
                    "revisada_por": None,
                }
            ]
        }
    )

    for evidencia_invalida in ("", "   "):
        with pytest.raises(ValueError, match="evidencia"):
            gestionar_relacion_normativa(
                sb,
                "usr-1",
                "crear",
                {
                    "origen_documento_id": "doc-1",
                    "tipo_relacion": "modifica",
                    "destino_texto": "Resolución CREG 050 de 2023",
                    "evidencia": evidencia_invalida,
                },
            )
        with pytest.raises(ValueError, match="evidencia"):
            gestionar_relacion_normativa(
                sb,
                "usr-1",
                "editar",
                {
                    "id": "rel-1",
                    "tipo_relacion": "modifica",
                    "destino_texto": "Resolución CREG 101 001 de 2024",
                    "evidencia": evidencia_invalida,
                },
            )

    res = gestionar_relacion_normativa(sb, "usr-revisor", "confirmar", {"id": "rel-1"})
    assert res["relacion"]["revisada"] is True
    assert res["relacion"]["revisada_por"] == "usr-revisor"


def test_consulta_ejecutiva_y_dashboard_solo_muestran_aprobados() -> None:
    sb = _SupabaseFake(
        {
            "documentos": [
                {"id": "d-def-ok", "estado": "aprobado", "fecha_publicacion": "2026-11-10"},
                {
                    "id": "d-def-pend",
                    "estado": "pendiente_revision",
                    "fecha_publicacion": "2026-11-11",
                },
                {"id": "d-pry-ok", "estado": "aprobado", "fecha_publicacion": "2026-11-12"},
                {
                    "id": "d-pry-pend",
                    "estado": "pendiente_revision",
                    "fecha_publicacion": "2026-11-13",
                },
                {"id": "d-act-ok", "estado": "aprobado", "fecha_publicacion": "2026-11-14"},
                {"id": "d-act-desc", "estado": "descartado", "fecha_publicacion": "2026-11-15"},
            ],
            "registros": [
                {
                    "documento_id": "d-def-ok",
                    "tipo_documento": "definitivo",
                    "acto_particular": False,
                    "servicio": "energia_general",
                    "actividad": "generacion",
                    "entidad_emisora": "creg",
                    "tipo_norma": "resolucion",
                    "efecto": "modifica",
                    "corte_mes": "2026-11",
                    "fecha_publicacion": "2026-11-10",
                },
                {
                    "documento_id": "d-def-pend",
                    "tipo_documento": "definitivo",
                    "acto_particular": False,
                    "servicio": "energia_general",
                    "actividad": "generacion",
                    "entidad_emisora": "creg",
                    "tipo_norma": "resolucion",
                    "efecto": "modifica",
                    "corte_mes": "2026-11",
                    "fecha_publicacion": "2026-11-11",
                },
                {
                    "documento_id": "d-pry-ok",
                    "tipo_documento": "proyecto",
                    "acto_particular": False,
                    "servicio": "gas_natural",
                    "actividad": "transporte",
                    "entidad_emisora": "mme",
                    "tipo_norma": "decreto",
                    "efecto": "adiciona",
                    "corte_mes": "2026-11",
                    "fecha_publicacion": "2026-11-12",
                },
                {
                    "documento_id": "d-pry-pend",
                    "tipo_documento": "proyecto",
                    "acto_particular": False,
                    "servicio": "gas_natural",
                    "actividad": "transporte",
                    "entidad_emisora": "mme",
                    "tipo_norma": "decreto",
                    "efecto": "adiciona",
                    "corte_mes": "2026-11",
                    "fecha_publicacion": "2026-11-13",
                },
                {
                    "documento_id": "d-act-ok",
                    "tipo_documento": "definitivo",
                    "acto_particular": True,
                    "servicio": "hidrogeno",
                    "actividad": "varios",
                    "entidad_emisora": "creg",
                    "tipo_norma": "auto",
                    "efecto": "ninguno",
                    "corte_mes": "2026-11",
                    "fecha_publicacion": "2026-11-14",
                },
                {
                    "documento_id": "d-act-desc",
                    "tipo_documento": "definitivo",
                    "acto_particular": True,
                    "servicio": "hidrogeno",
                    "actividad": "varios",
                    "entidad_emisora": "creg",
                    "tipo_norma": "auto",
                    "efecto": "ninguno",
                    "corte_mes": "2026-11",
                    "fecha_publicacion": "2026-11-15",
                },
            ],
            "proyectos_ley": [
                {
                    "id": "pl-ok",
                    "servicio": "hidrogeno",
                    "corte_mes": "2026-11",
                    "vigente": True,
                    "estado_revision": "aprobado",
                },
                {
                    "id": "pl-pend",
                    "servicio": "hidrogeno",
                    "corte_mes": "2026-11",
                    "vigente": True,
                    "estado_revision": "pendiente_revision",
                },
            ],
        }
    )

    inv = listar_registros(sb, vista="inventario")
    pry = listar_registros(sb, vista="proyectos")
    act = listar_registros(sb, vista="actos")
    assert [i["documento_id"] for i in inv["items"]] == ["d-def-ok"]
    assert [i["documento_id"] for i in pry["items"]] == ["d-pry-ok"]
    assert [i["documento_id"] for i in act["items"]] == ["d-act-ok"]

    dash = obtener_dashboard_inicio(sb, corte_mes="2026-11")
    assert dash["pendientes_revision"] == 2
    assert dash["kpis"]["definitivas"]["total"] == 1
    assert dash["kpis"]["proyectos_regulatorios"]["total"] == 1
    assert dash["kpis"]["actos_particulares"]["total"] == 1
    assert dash["kpis"]["proyectos_ley"]["total"] == 1


def test_inicio_state_importable_para_dashboard() -> None:
    from normativo_web.estado.inicio import InicioState

    assert InicioState is not None


async def test_documentos_state_conserva_filtros_al_abrir_y_cerrar_ficha() -> None:
    from normativo_web.estado.documentos import DocumentosState

    estado = DocumentosState(_reflex_internal_init=True)
    estado.filtro_entidad = "creg"
    estado.filtro_servicio = "energia_general"
    estado.filtro_busqueda = "tarifa"
    estado.ficha_abierta = False
    estado.documento_seleccionado_id = ""

    await estado.abrir_ficha("doc-1")
    assert estado.ficha_abierta is True
    assert estado.documento_seleccionado_id == "doc-1"
    assert estado.filtro_entidad == "creg"
    assert estado.filtro_servicio == "energia_general"
    assert estado.filtro_busqueda == "tarifa"

    estado.cerrar_ficha()
    assert estado.ficha_abierta is False
    assert estado.filtro_entidad == "creg"
    assert estado.filtro_servicio == "energia_general"
    assert estado.filtro_busqueda == "tarifa"


def test_crear_cliente_supabase_usuario_no_invoca_set_session_por_defecto() -> None:
    cfg = Settings(
        supabase_url="https://ejemplo.supabase.co",
        supabase_anon_key=SecretStr("sb_publishable_ejemplo"),
    )
    sb_fake = _SupabaseFake()
    opciones_capturadas: dict[str, Any] = {}

    def _fake_create_client(_url: str, _key: str, *, options: Any = None) -> _SupabaseFake:
        opciones_capturadas["options"] = options
        return sb_fake

    with patch("normativo.db.create_client", side_effect=_fake_create_client):
        crear_cliente_supabase_usuario(cfg, access_token="tok", refresh_token="ref")

    assert sb_fake.auth.ultimo_set_session is None
    assert sb_fake.postgrest.ultimo_token == "tok"
    options = opciones_capturadas["options"]
    assert options is not None
    assert options.headers.get("Authorization") == "Bearer tok"


def test_obtener_ssl_context_cachea_instancia() -> None:
    import ssl

    from normativo.db import _obtener_ssl_context

    ctx1 = _obtener_ssl_context()
    ctx2 = _obtener_ssl_context()

    assert isinstance(ctx1, ssl.SSLContext)
    assert ctx1 is ctx2


def test_poblar_campos_edicion_highlights_canonico_legacy_y_filtra_vacias() -> None:
    from normativo_web.estado.documentos import DocumentosState

    estado = DocumentosState(_reflex_internal_init=True)
    estado._poblar_campos_edicion(
        {
            "highlights": {
                "contexto": "  Resumen ejecutivo breve.  ",
                "ideas": [
                    {
                        "etiqueta": "Vigencia",
                        "texto": "Aplica desde 2027.",
                        "sub": [],
                    },
                    {"etiqueta": "", "texto": "", "sub": []},
                    {
                        "t": "Alcance",
                        "x": "Incluye contratos PCEV.",
                        "sub": ["1,8 veces Mc", ""],
                    },
                ],
            }
        }
    )

    assert estado.edit_highlights_contexto == "Resumen ejecutivo breve."
    assert len(estado.edit_highlights_ideas) == 2
    assert estado.edit_highlights_ideas[0] == {
        "etiqueta": "Vigencia",
        "texto": "Aplica desde 2027.",
        "sub": [],
        "mostrar_sub": False,
    }
    assert estado.edit_highlights_ideas[1] == {
        "etiqueta": "Alcance",
        "texto": "Incluye contratos PCEV.",
        "sub": ["1,8 veces Mc"],
        "mostrar_sub": True,
    }


def test_habilitar_sub_idea_activa_solo_el_indice_indicado() -> None:
    from normativo_web.estado.documentos import DocumentosState

    estado = DocumentosState(_reflex_internal_init=True)
    estado.edit_highlights_ideas = [
        {"etiqueta": "A", "texto": "Primera idea", "sub": [], "mostrar_sub": False},
        {"etiqueta": "B", "texto": "Segunda idea", "sub": [], "mostrar_sub": False},
    ]

    estado.habilitar_sub_idea(0)
    assert estado.edit_highlights_ideas[0]["mostrar_sub"] is True
    assert estado.edit_highlights_ideas[1]["mostrar_sub"] is False


def test_guardar_edicion_registro_acepta_highlights_canonico_y_legacy() -> None:
    doc = {
        "id": "doc-hl-1",
        "entidad_emisora": "creg",
        "tipo_norma": "resolucion",
        "numero": "101 001",
        "url_ubicacion": "https://creg.gov.co/res-1",
    }
    reg = {
        "documento_id": "doc-hl-1",
        "servicio": "energia_general",
        "actividad": "comercializacion",
        "entidad_emisora": "creg",
        "tipo_norma": "resolucion",
        "tipo_documento": "definitivo",
        "numero": "101 001",
        "acto_particular": False,
        "highlights": {"contexto": "Inicial", "ideas": []},
    }

    sb_canon = _SupabaseFake(tablas={"documentos": [dict(doc)], "registros": [dict(reg)]})
    res_canon = guardar_edicion_registro(
        sb_canon,
        "u-1",
        "doc-hl-1",
        {
            "highlights": {
                "contexto": "Resumen canonico",
                "ideas": [
                    {
                        "etiqueta": "Vigencia",
                        "texto": "Rige desde enero.",
                        "sub": ["Detalle 1"],
                    },
                    {"etiqueta": "", "texto": "", "sub": []},
                ],
            }
        },
    )
    assert res_canon["registro"]["highlights"]["contexto"] == "Resumen canonico"
    assert res_canon["registro"]["highlights"]["ideas"] == [
        {
            "etiqueta": "Vigencia",
            "texto": "Rige desde enero.",
            "sub": ["Detalle 1"],
        }
    ]

    sb_legacy = _SupabaseFake(tablas={"documentos": [dict(doc)], "registros": [dict(reg)]})
    res_legacy = guardar_edicion_registro(
        sb_legacy,
        "u-1",
        "doc-hl-1",
        {
            "highlights": {
                "contexto": "Resumen legacy",
                "ideas": [
                    {"t": "Alcance", "x": "Aplica a usuarios.", "sub": []},
                ],
            }
        },
    )
    assert res_legacy["registro"]["highlights"]["contexto"] == "Resumen legacy"
    assert res_legacy["registro"]["highlights"]["ideas"] == [
        {"etiqueta": "Alcance", "texto": "Aplica a usuarios.", "sub": []}
    ]


def test_componentes_ui_carga_se_construyen() -> None:
    import reflex as rx

    from normativo_web.componentes.ui import contenido_boton_carga, spinner_carga

    sp = spinner_carga(size=14)
    btn_content = contenido_boton_carga(
        rx.Var.create(False),
        "Guardar cambios",
        "Guardando...",
        icono_normal="save",
    )
    assert sp is not None
    assert btn_content is not None


async def test_documentos_state_guardar_y_aprobar_emiten_loading_y_toast() -> None:
    from reflex_base.event import EventSpec

    from normativo_web.estado.documentos import DocumentosState

    estado = DocumentosState(_reflex_internal_init=True)
    estado.documento_seleccionado_id = "doc-1"
    estado.usuario_id = "u-1"
    estado._access_token = "tok"
    estado._refresh_token = "ref"
    estado.edit_titulo = "Nuevo título"

    with (
        patch(
            "normativo_web.estado.documentos.crear_cliente_supabase_usuario",
            return_value=_SupabaseFake(),
        ),
        patch(
            "normativo_web.estado.documentos.guardar_edicion_registro",
            return_value={"registro": {"titulo": "Nuevo título"}, "advertencias": []},
        ),
    ):
        eventos_guardar = [ev async for ev in estado.guardar_cambios()]

    assert len(eventos_guardar) == 2
    assert eventos_guardar[0] is None
    assert isinstance(eventos_guardar[1], EventSpec)
    assert estado.accion_en_curso == ""
    assert estado.mensaje_exito == "Cambios guardados correctamente."

    estados_observados: list[str] = []
    with (
        patch(
            "normativo_web.estado.documentos.crear_cliente_supabase_usuario",
            return_value=_SupabaseFake(),
        ),
        patch(
            "normativo_web.estado.documentos.cambiar_estado_y_obtener_detalle",
            return_value={
                "transicion": {"estado_nuevo": "aprobado"},
                "detalle": {
                    "registro": {"titulo": "Nuevo título"},
                    "documento": {"id": "doc-1", "estado": "aprobado"},
                    "relaciones": [],
                    "advertencias": [],
                    "aviso_relevancia_ninguna": False,
                },
            },
        ),
    ):
        eventos_aprobar: list[Any] = []
        async for ev in estado.aprobar_registro():
            estados_observados.append(estado.accion_en_curso)
            eventos_aprobar.append(ev)

    assert estados_observados[0] == "aprobar"
    assert len(eventos_aprobar) == 2
    assert isinstance(eventos_aprobar[1], EventSpec)
    assert estado.accion_en_curso == ""
    assert estado.mensaje_exito == "Registro aprobado."


def test_listas_desplegables_tienen_contraste_seguro() -> None:
    import ast
    from pathlib import Path

    css_path = Path("assets/viable.css")
    css = css_path.read_text(encoding="utf-8")

    # Reglas globales de contraste para desplegables claros y oscuros
    assert "select option" in css
    assert "background-color: #FFFFFF;" in css
    assert "color: #00293F;" in css
    assert ".viable-select-dark" in css
    assert "color-scheme: dark;" in css
    assert ".viable-select-dark option" in css
    assert "background-color: #00293F;" in css
    assert "color: #FFFFFF;" in css

    def _extraer_texto_expr(nodo: ast.AST, env: dict[str, str]) -> str:
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
            return nodo.value
        if isinstance(nodo, ast.Name):
            return env.get(nodo.id, "")
        if isinstance(nodo, ast.BinOp) and isinstance(nodo.op, ast.Add):
            return _extraer_texto_expr(nodo.left, env) + " " + _extraer_texto_expr(nodo.right, env)
        if isinstance(nodo, ast.JoinedStr):
            partes: list[str] = []
            for v in nodo.values:
                if isinstance(v, ast.Constant) and isinstance(v.value, str):
                    partes.append(v.value)
            return " ".join(partes)
        return ""

    selects_encontrados = 0
    for py_path in sorted(Path("normativo_web").rglob("*.py")):
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        env: dict[str, str] = {}
        for nodo in ast.walk(tree):
            if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1:
                target = nodo.targets[0]
                if isinstance(target, ast.Name) and isinstance(nodo.value, ast.Constant):
                    if isinstance(nodo.value.value, str):
                        env[target.id] = nodo.value.value

        for nodo in ast.walk(tree):
            if not isinstance(nodo, ast.Call):
                continue
            func = nodo.func
            es_select = (
                isinstance(func, ast.Attribute)
                and func.attr == "select"
                and isinstance(func.value, ast.Attribute)
                and func.value.attr == "el"
            )
            if not es_select:
                continue

            selects_encontrados += 1
            cls_kw = next((kw for kw in nodo.keywords if kw.arg == "class_name"), None)
            assert cls_kw is not None, (
                f"rx.el.select sin class_name explícito en {py_path}:{nodo.lineno}"
            )
            class_name = _extraer_texto_expr(cls_kw.value, env)
            if "text-white" in class_name:
                assert "viable-select-dark" in class_name, (
                    f"rx.el.select con text-white sin viable-select-dark en "
                    f"{py_path}:{nodo.lineno}"
                )
            else:
                assert "viable-input" in class_name, (
                    f"rx.el.select claro sin viable-input en {py_path}:{nodo.lineno}"
                )

    assert selects_encontrados >= 29
