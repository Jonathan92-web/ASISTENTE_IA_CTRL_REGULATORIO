"""Pruebas unitarias de estado y renderizado para /exportar (T099) y /boletines (T094)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(scope="module", autouse=True)
def _cargar_modulos_reflex() -> None:
    """Importa Reflex fuera de colección y fuera del Task de pytest-asyncio."""
    import reflex.event  # noqa: F401

    import normativo_web.estado.boletines  # noqa: F401
    import normativo_web.estado.exportar  # noqa: F401
    import normativo_web.paginas.boletines  # noqa: F401
    import normativo_web.paginas.exportar  # noqa: F401


def _nuevo_estado_exportar() -> Any:
    from normativo_web.estado.exportar import ExportarState

    estado = ExportarState()
    estado.autenticado = True
    estado.activo = True
    estado.usuario_id = "usr-1"
    estado.rol = "analista"
    return estado


def _nuevo_estado_boletines() -> Any:
    from normativo_web.estado.boletines import BoletinesState

    estado = BoletinesState()
    estado.autenticado = True
    estado.activo = True
    estado.usuario_id = "usr-1"
    estado.rol = "director"
    return estado


async def _recolectar(agen: Any) -> list[Any]:
    eventos: list[Any] = []
    async for ev in agen:
        eventos.append(ev)
    return eventos


def _es_toast(ev: Any) -> bool:
    from reflex.event import EventSpec

    return isinstance(ev, EventSpec) and "toast" in repr(ev).lower()


def _es_download(ev: Any) -> bool:
    from reflex.event import EventSpec

    return isinstance(ev, EventSpec) and "download" in repr(ev.handler).lower()


@pytest.mark.asyncio
async def test_exportar_cargar_exportar_carga_conteos() -> None:
    from normativo_web.estado.exportar import ExportarState

    resumen = {
        "por_hoja": {
            "Todos": 2,
            "Energía": 5,
            "Gas": 3,
            "Proyectos": 4,
            "Actos Adm. Particulares": 1,
            "Proyectos de Ley": 6,
        },
        "total_aprobados": 21,
        "pendientes_revision": 3,
    }
    estado = _nuevo_estado_exportar()
    with (
        patch.object(ExportarState, "_cliente_usuario", return_value=MagicMock()),
        patch(
            "normativo_web.estado.exportar.obtener_resumen_exportacion_excel",
            return_value=resumen,
        ) as mock_resumen,
    ):
        await _recolectar(ExportarState.cargar_exportar.fn(estado))

    mock_resumen.assert_called_once()
    assert len(estado.corte_desde) == 7
    assert estado.corte_hasta == estado.corte_desde
    assert estado.conteo_todos == 2
    assert estado.conteo_energia == 5
    assert estado.conteo_gas == 3
    assert estado.conteo_proyectos == 4
    assert estado.conteo_actos == 1
    assert estado.conteo_proyectos_ley == 6
    assert estado.total_aprobados == 21
    assert estado.pendientes_revision == 3
    assert estado.cargando is False
    assert estado.error == ""


@pytest.mark.asyncio
async def test_exportar_cambiar_modo_periodo_unico_y_rango() -> None:
    from normativo_web.estado.exportar import ExportarState

    resumen = {
        "por_hoja": {
            "Todos": 1,
            "Energía": 0,
            "Gas": 0,
            "Proyectos": 0,
            "Actos Adm. Particulares": 0,
            "Proyectos de Ley": 0,
        },
        "total_aprobados": 1,
        "pendientes_revision": 0,
    }
    estado = _nuevo_estado_exportar()
    estado.corte_desde = "2026-10"
    estado.corte_hasta = "2026-10"

    with (
        patch.object(ExportarState, "_cliente_usuario", return_value=MagicMock()),
        patch(
            "normativo_web.estado.exportar.obtener_resumen_exportacion_excel",
            return_value=resumen,
        ) as mock_resumen,
    ):
        await _recolectar(ExportarState.cambiar_modo_periodo.fn(estado, "rango"))
        assert estado.modo_periodo == "rango"
        assert estado.corte_hasta == "2026-10"

        estado.corte_hasta = "2026-12"
        await _recolectar(ExportarState.cambiar_modo_periodo.fn(estado, "unico"))
        assert estado.modo_periodo == "unico"
        assert estado.corte_hasta == "2026-10"

    assert mock_resumen.call_count == 2


@pytest.mark.asyncio
async def test_exportar_descargar_excel_emite_toast_y_download() -> None:
    from normativo_web.estado.exportar import ExportarState

    resumen = {
        "por_hoja": {
            "Todos": 1,
            "Energía": 2,
            "Gas": 0,
            "Proyectos": 0,
            "Actos Adm. Particulares": 0,
            "Proyectos de Ley": 0,
        },
        "total_aprobados": 3,
        "pendientes_revision": 0,
    }
    estado = _nuevo_estado_exportar()
    estado.corte_desde = "2026-10"
    estado.corte_hasta = "2026-10"
    estado.incluir_trazabilidad = True

    with (
        patch.object(ExportarState, "_cliente_usuario", return_value=MagicMock()),
        patch(
            "normativo_web.estado.exportar.exportar_excel_periodo",
            return_value=(b"PK\x03\x04xlsx", "control_normativo_2026-10.xlsx", resumen),
        ) as mock_exportar,
    ):
        eventos = await _recolectar(ExportarState.descargar_excel.fn(estado))

    mock_exportar.assert_called_once()
    kwargs = mock_exportar.call_args.kwargs
    assert kwargs["corte_desde"] == "2026-10"
    assert kwargs["corte_hasta"] == "2026-10"
    assert kwargs["incluir_trazabilidad"] is True
    assert estado.descargando is False
    assert estado.total_aprobados == 3
    assert any(_es_toast(ev) for ev in eventos)
    descargas = [ev for ev in eventos if _es_download(ev)]
    assert len(descargas) == 1
    assert "control_normativo_2026-10.xlsx" in repr(descargas[0])


@pytest.mark.asyncio
async def test_boletines_crear_nuevo_boletin() -> None:
    from normativo_web.estado.boletines import BoletinesState

    estado = _nuevo_estado_boletines()
    estado.nuevo_modal_abierto = True
    estado.nuevo_tipo_producto = "boletin"
    estado.nuevo_titulo = "Boletín Regulatorio Diciembre"
    estado.nuevo_periodo = "2026-12"
    estado.nuevo_numero_edicion = "12"
    estado.nuevo_elaborado_por = "usr-1"
    estado.nuevo_dirigido_por = "usr-2"

    creado = {"id": "bol-1"}
    detalle = {
        "boletin": {
            "id": "bol-1",
            "tipo_producto": "boletin",
            "numero_edicion": 12,
            "periodo": "2026-12",
            "titulo": "Boletín Regulatorio Diciembre",
            "elaborado_por": "usr-1",
            "dirigido_por": "usr-2",
            "estado": "borrador",
            "archivo_storage_path": "",
        },
        "items": [],
    }
    with (
        patch.object(BoletinesState, "_cliente_usuario", return_value=MagicMock()),
        patch(
            "normativo_web.estado.boletines.crear_boletin",
            return_value=creado,
        ) as mock_crear,
        patch(
            "normativo_web.estado.boletines.listar_boletines",
            return_value=[detalle["boletin"]],
        ),
        patch(
            "normativo_web.estado.boletines.obtener_boletin_detalle",
            return_value=detalle,
        ),
    ):
        eventos = await _recolectar(BoletinesState.crear_nuevo_boletin.fn(estado))

    mock_crear.assert_called_once()
    assert mock_crear.call_args.kwargs["numero_edicion"] == 12
    assert estado.boletin_activo_id == "bol-1"
    assert estado.nuevo_modal_abierto is False
    assert estado.nuevo_titulo == ""
    assert any(_es_toast(ev) for ev in eventos)


@pytest.mark.asyncio
async def test_boletines_agregar_candidato() -> None:
    from normativo_web.estado.boletines import BoletinesState

    estado = _nuevo_estado_boletines()
    estado.boletin_activo_id = "bol-1"
    detalle = {
        "boletin": {
            "id": "bol-1",
            "tipo_producto": "boletin",
            "titulo": "Boletín Diciembre",
            "estado": "borrador",
        },
        "items": [
            {
                "id": "item-1",
                "boletin_id": "bol-1",
                "documento_id": "doc-1",
                "proyecto_ley_id": "",
                "seccion": "energia",
                "entidad": "creg",
                "orden": 1,
                "titulo": "Resolución CREG 101 028",
                "texto": "",
                "que_implica": "",
                "tipo_norma": "resolucion",
                "url_ubicacion": "https://creg.gov.co/norma/1",
            }
        ],
    }
    with (
        patch.object(BoletinesState, "_cliente_usuario", return_value=MagicMock()),
        patch(
            "normativo_web.estado.boletines.agregar_item_boletin",
            return_value={"id": "item-1"},
        ) as mock_agregar,
        patch(
            "normativo_web.estado.boletines.obtener_boletin_detalle",
            return_value=detalle,
        ),
    ):
        eventos = await _recolectar(
            BoletinesState.agregar_candidato.fn(estado, "doc-1", "")
        )

    mock_agregar.assert_called_once()
    assert mock_agregar.call_args.kwargs["documento_id"] == "doc-1"
    assert len(estado.items_activos) == 1
    assert estado.item_edit_id == "item-1"
    assert any(_es_toast(ev) for ev in eventos)


@pytest.mark.asyncio
async def test_boletines_copiar_highlights_item_sin_ia() -> None:
    from normativo_web.estado.boletines import BoletinesState

    estado = _nuevo_estado_boletines()
    estado.boletin_activo_id = "bol-1"
    estado.items_activos = [
        {
            "id": "item-1",
            "boletin_id": "bol-1",
            "documento_id": "doc-1",
            "proyecto_ley_id": "",
            "seccion": "energia",
            "entidad": "creg",
            "orden": 1,
            "titulo": "Título inicial",
            "texto": "",
            "que_implica": "",
            "tipo_norma": "resolucion",
            "url_ubicacion": "",
        }
    ]
    fuente_mock = {
        "documento_id": "doc-1",
        "titulo": "Título fuente",
        "highlights": {"ideas": [{"etiqueta": "Alcance", "texto": "Regula tarifas."}]},
    }
    borrador = {
        "titulo": "Título desde Highlights",
        "texto": "Alcance: Regula tarifas.",
        "que_implica": "Ajuste tarifario.",
    }
    detalle_actualizado = {
        "boletin": {"id": "bol-1", "tipo_producto": "boletin", "titulo": "B1"},
        "items": [
            {
                **estado.items_activos[0],
                "titulo": borrador["titulo"],
                "texto": borrador["texto"],
                "que_implica": borrador["que_implica"],
            }
        ],
    }

    sb_fake = MagicMock()
    consulta_mock = (
        sb_fake.table.return_value.select.return_value.eq.return_value.limit.return_value
    )
    consulta_mock.execute.return_value = SimpleNamespace(data=[fuente_mock])

    with (
        patch.object(BoletinesState, "_cliente_usuario", return_value=sb_fake),
        patch(
            "normativo_web.estado.boletines.construir_borrador_desde_highlights",
            return_value=borrador,
        ) as mock_borrador,
        patch(
            "normativo_web.estado.boletines.redactar_item_con_ia",
        ) as mock_ia,
        patch(
            "normativo_web.estado.boletines.guardar_item_boletin",
        ) as mock_guardar,
        patch(
            "normativo_web.estado.boletines.obtener_boletin_detalle",
            return_value=detalle_actualizado,
        ),
    ):
        eventos = await _recolectar(
            BoletinesState.copiar_highlights_item.fn(estado, "item-1")
        )

    mock_ia.assert_not_called()
    mock_borrador.assert_called_once_with(fuente_mock)
    mock_guardar.assert_called_once()
    assert estado.item_edit_titulo == "Título desde Highlights"
    assert estado.item_edit_texto == "Alcance: Regula tarifas."
    assert any(_es_toast(ev) for ev in eventos)


@pytest.mark.asyncio
async def test_boletines_redactar_item_ia() -> None:
    from normativo_web.estado.boletines import BoletinesState

    estado = _nuevo_estado_boletines()
    estado.boletin_activo_id = "bol-1"
    estado.edit_tipo_producto = "boletin"
    estado.items_activos = [
        {
            "id": "item-1",
            "boletin_id": "bol-1",
            "documento_id": "doc-1",
            "proyecto_ley_id": "",
            "seccion": "energia",
            "entidad": "creg",
            "orden": 1,
            "titulo": "Título inicial",
            "texto": "",
            "que_implica": "",
            "tipo_norma": "resolucion",
            "url_ubicacion": "",
        }
    ]
    res_ia = {
        "titulo": "Título redactado por IA",
        "texto": "Párrafo narrativo generado.",
        "que_implica": "Impacto para comercializadores.",
    }
    detalle_actualizado = {
        "boletin": {"id": "bol-1", "tipo_producto": "boletin", "titulo": "B1"},
        "items": [
            {
                **estado.items_activos[0],
                "titulo": res_ia["titulo"],
                "texto": res_ia["texto"],
                "que_implica": res_ia["que_implica"],
            }
        ],
    }

    with (
        patch.object(BoletinesState, "_cliente_usuario", return_value=MagicMock()),
        patch(
            "normativo_web.estado.boletines.redactar_item_con_ia",
            return_value=res_ia,
        ) as mock_ia,
        patch(
            "normativo_web.estado.boletines.guardar_item_boletin",
        ) as mock_guardar,
        patch(
            "normativo_web.estado.boletines.obtener_boletin_detalle",
            return_value=detalle_actualizado,
        ),
    ):
        eventos = await _recolectar(
            BoletinesState.redactar_item_ia.fn(estado, "item-1")
        )

    mock_ia.assert_called_once_with(
        "boletin",
        documento_id="doc-1",
        proyecto_ley_id=None,
    )
    mock_guardar.assert_called_once()
    assert estado.redactando_item_id == ""
    assert estado.item_edit_titulo == "Título redactado por IA"
    assert any(_es_toast(ev) for ev in eventos)


@pytest.mark.asyncio
async def test_boletines_generar_y_descargar_docx() -> None:
    from normativo_web.estado.boletines import BoletinesState

    estado = _nuevo_estado_boletines()
    estado.boletin_activo_id = "bol-1"
    estado.edit_titulo = "Boletín Diciembre 2026"
    estado.edit_tipo_producto = "boletin"
    estado.edit_periodo = "2026-12"

    detalle = {
        "boletin": {
            "id": "bol-1",
            "tipo_producto": "boletin",
            "titulo": "Boletín Diciembre 2026",
            "periodo": "2026-12",
            "estado": "borrador",
            "archivo_storage_path": "boletines/bol-1.docx",
        },
        "items": [],
    }
    with (
        patch.object(BoletinesState, "_cliente_usuario", return_value=MagicMock()),
        patch(
            "normativo_web.estado.boletines.cargar_configuracion",
            return_value=SimpleNamespace(app_base_url="http://localhost:3000"),
        ),
        patch(
            "normativo_web.estado.boletines.generar_y_guardar_docx_boletin",
            return_value="boletines/bol-1.docx",
        ) as mock_gen,
        patch(
            "normativo_web.estado.boletines.descargar_docx_guardado",
            return_value=b"PK\x03\x04docx",
        ) as mock_dl,
        patch(
            "normativo_web.estado.boletines.listar_boletines",
            return_value=[detalle["boletin"]],
        ),
        patch(
            "normativo_web.estado.boletines.obtener_boletin_detalle",
            return_value=detalle,
        ),
    ):
        eventos = await _recolectar(BoletinesState.generar_y_descargar_docx.fn(estado))

    mock_gen.assert_called_once()
    mock_dl.assert_called_once()
    assert estado.generando_docx is False
    assert any(_es_toast(ev) for ev in eventos)
    descargas = [ev for ev in eventos if _es_download(ev)]
    assert len(descargas) == 1


def test_paginas_exportar_y_boletines_instancian_limpiamente() -> None:
    from normativo_web.paginas.boletines import pagina_boletines
    from normativo_web.paginas.exportar import pagina_exportar

    assert pagina_exportar() is not None
    assert pagina_boletines() is not None


def test_ningun_on_click_usa_lambda_con_parametro() -> None:
    import ast
    from pathlib import Path

    infringimientos: list[str] = []
    for ruta in sorted(Path("normativo_web").rglob("*.py")):
        tree = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for nodo in ast.walk(tree):
            if not isinstance(nodo, ast.Call):
                continue
            for kw in nodo.keywords:
                if kw.arg == "on_click" and isinstance(kw.value, ast.Lambda):
                    args = kw.value.args
                    if args.args or args.posonlyargs or args.kwonlyargs:
                        infringimientos.append(f"{ruta}:{nodo.lineno}")

    assert not infringimientos, (
        "on_click con lambda parametrizada (Reflex inyecta PointerEventInfo): "
        + ", ".join(infringimientos)
    )


@pytest.mark.asyncio
async def test_filtro_tipo_boletines_rechaza_pointer_event_y_acepta_validos() -> None:
    from normativo_web.estado.boletines import BoletinesState
    from normativo_web.paginas.boletines import _filtro_segmentado

    comp = _filtro_segmentado()
    valores_enlazados = [
        boton.event_triggers["on_click"].events[0].args[0][1]._var_value
        for boton in comp.children
    ]
    assert valores_enlazados == ["todos", "boletin", "nota_prensa", "articulo"]

    estado = _nuevo_estado_boletines()
    with (
        patch.object(BoletinesState, "_cliente_usuario", return_value=MagicMock()),
        patch(
            "normativo_web.estado.boletines.listar_boletines",
            return_value=[],
        ) as mock_listar,
    ):
        await BoletinesState.cambiar_filtro_tipo.fn(estado, "boletin")
        assert estado.filtro_tipo == "boletin"
        assert mock_listar.call_args.kwargs["tipo_producto"] == "boletin"

        await BoletinesState.cambiar_filtro_tipo.fn(estado, '{"button":0,"client_x":10}')
        assert estado.filtro_tipo == "todos"
        assert mock_listar.call_args.kwargs["tipo_producto"] is None
