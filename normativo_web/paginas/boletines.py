"""Página /boletines — Boletines y Productos Editoriales (T094, DESIGN.md §5)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.shell import platform_shell
from normativo_web.componentes.ui import contenido_boton_carga
from normativo_web.estado.boletines import BoletinesState
from normativo_web.estilos import ETIQUETAS_ENTIDAD_EMISORA, ETIQUETAS_SERVICIO

_FILTROS_TIPO: list[tuple[str, str]] = [
    ("todos", "Todos"),
    ("boletin", "Boletines"),
    ("nota_prensa", "Notas de prensa"),
    ("articulo", "Artículos"),
]

_TIPOS_PRODUCTO_OPCIONES: list[tuple[str, str]] = [
    ("boletin", "Boletín normativo"),
    ("nota_prensa", "Nota de prensa"),
    ("articulo", "Artículo"),
]

_ESTADOS_BOLETIN: list[tuple[str, str]] = [
    ("borrador", "Borrador"),
    ("revisado", "Revisado"),
    ("publicado", "Publicado"),
]

_BADGE_BASE = (
    "inline-flex items-center rounded-full border px-2.5 py-0.5 "
    "text-xs font-semibold whitespace-nowrap"
)

_LABEL_CLS = "block text-xs font-semibold uppercase tracking-wider text-slate-600"


def _badge_estado_boletin(estado: rx.Var[str]) -> rx.Component:
    return rx.match(
        estado,
        (
            "publicado",
            rx.el.span(
                "Publicado",
                class_name=f"{_BADGE_BASE} bg-emerald-50 text-emerald-800 border-emerald-200",
            ),
        ),
        (
            "revisado",
            rx.el.span(
                "Revisado",
                class_name=f"{_BADGE_BASE} bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30",
            ),
        ),
        (
            "borrador",
            rx.el.span(
                "Borrador",
                class_name=f"{_BADGE_BASE} bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40",
            ),
        ),
        rx.el.span(
            estado,
            class_name=f"{_BADGE_BASE} bg-slate-100 text-slate-700 border-slate-300",
        ),
    )


def _etiqueta_tipo_producto(tipo: rx.Var[str]) -> rx.Component:
    return rx.match(
        tipo,
        ("boletin", rx.el.span("Boletín")),
        ("nota_prensa", rx.el.span("Nota de prensa")),
        ("articulo", rx.el.span("Artículo")),
        rx.el.span(tipo),
    )


def _etiqueta_entidad(valor: rx.Var[str]) -> rx.Component:
    return rx.match(
        valor,
        *[
            (clave, rx.el.span(etiqueta))
            for clave, etiqueta in ETIQUETAS_ENTIDAD_EMISORA.items()
        ],
        rx.el.span(valor),
    )


def _etiqueta_servicio(valor: rx.Var[str]) -> rx.Component:
    return rx.match(
        valor,
        *[
            (clave, rx.el.span(etiqueta))
            for clave, etiqueta in ETIQUETAS_SERVICIO.items()
        ],
        rx.el.span(valor),
    )


def _hero_banner() -> rx.Component:
    return rx.el.section(
        rx.el.div(
            class_name=(
                "pointer-events-none absolute -right-12 -top-12 h-56 w-56 "
                "rounded-full bg-[#FF7D05]/20 blur-2xl"
            ),
            custom_attrs={"aria-hidden": "true"},
        ),
        rx.el.div(
            rx.el.div(
                rx.el.p(
                    "Editorial y comunicación",
                    class_name=(
                        "text-xs font-semibold uppercase tracking-[0.16em] text-[#FF7D05]"
                    ),
                ),
                rx.el.h1(
                    "Boletines y Productos",
                    class_name="viable-page-title mt-1.5 font-serif font-semibold text-white",
                ),
                rx.el.p(
                    (
                        "Compila normas aprobadas en boletines mensuales, notas de prensa "
                        "o artículos y genera borradores oficiales en Word (.docx)."
                    ),
                    class_name="mt-2 max-w-2xl text-sm text-slate-200",
                ),
                class_name="min-w-0 flex-1",
            ),
            rx.el.button(
                rx.icon(  # type: ignore[operator]
                    "plus",
                    size=16,
                    class_name="shrink-0",
                    custom_attrs={"aria-hidden": "true"},
                ),
                rx.el.span("Nuevo producto editorial"),
                type="button",
                on_click=BoletinesState.abrir_modal_nuevo,
                class_name=(
                    "inline-flex min-h-11 items-center gap-2 rounded-full bg-[#FF7D05] "
                    "px-5 py-2 text-sm font-bold text-[#00293F] shadow-sm "
                    "hover:bg-[#E86F00] whitespace-nowrap cursor-pointer shrink-0"
                ),
            ),
            class_name=(
                "relative z-10 flex flex-col gap-5 "
                "lg:flex-row lg:items-end lg:justify-between"
            ),
        ),
        class_name=(
            "relative overflow-hidden rounded-2xl bg-[#00293F] p-6 sm:p-8 "
            "text-white shadow-sm"
        ),
    )


def _filtro_segmentado() -> rx.Component:
    botones = [
        rx.el.button(
            etiqueta,
            type="button",
            on_click=BoletinesState.cambiar_filtro_tipo(clave),
            class_name=rx.cond(
                BoletinesState.filtro_tipo == clave,
                (
                    "rounded-full bg-[#00293F] px-4 py-1.5 text-xs font-semibold "
                    "text-white cursor-pointer transition-colors"
                ),
                (
                    "rounded-full px-4 py-1.5 text-xs font-semibold text-[#00293F] "
                    "hover:bg-[#EDF5FA] cursor-pointer transition-colors"
                ),
            ),
        )
        for clave, etiqueta in _FILTROS_TIPO
    ]
    return rx.el.div(
        *botones,
        class_name=(
            "inline-flex flex-wrap items-center gap-1 rounded-full "
            "border border-[#D8E2EA] bg-[#F9FCFE] p-1"
        ),
        custom_attrs={"role": "group", "aria-label": "Filtrar por tipo de producto"},
    )


def _tarjeta_edicion(bol: dict[str, Any]) -> rx.Component:
    bol_id = bol["id"]
    storage_path = bol["archivo_storage_path"]
    titulo = bol["titulo"]
    es_activa = BoletinesState.boletin_activo_id == bol_id
    return rx.el.div(
        rx.el.div(
            rx.el.div(
                rx.el.span(
                    _etiqueta_tipo_producto(bol["tipo_producto"]),
                    class_name=(
                        "text-[11px] font-semibold uppercase tracking-wider text-[#B85000]"
                    ),
                ),
                _badge_estado_boletin(bol["estado"]),
                class_name="flex flex-wrap items-center justify-between gap-2",
            ),
            rx.el.h3(
                titulo,
                class_name="mt-2 text-sm font-bold text-[#00293F] line-clamp-2",
            ),
            rx.el.div(
                rx.cond(
                    bol["numero_edicion"] != "",
                    rx.el.span(
                        "Ed. #",
                        bol["numero_edicion"],
                        class_name="font-mono text-xs font-semibold text-[#00293F]",
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    bol["periodo"] != "",
                    rx.el.span(
                        bol["periodo"],
                        class_name="font-mono text-xs text-slate-600",
                    ),
                    rx.fragment(),
                ),
                class_name="mt-1.5 flex items-center gap-3",
            ),
            class_name="min-w-0 flex-1",
        ),
        rx.el.div(
            rx.el.button(
                "Abrir editor",
                type="button",
                on_click=lambda: BoletinesState.seleccionar_boletin(bol_id),
                class_name=(
                    "inline-flex min-h-9 items-center rounded-full bg-[#00293F] "
                    "px-3.5 py-1.5 text-xs font-semibold text-white "
                    "hover:bg-[#003A59] cursor-pointer"
                ),
            ),
            rx.cond(
                storage_path != "",
                rx.el.button(
                    rx.icon(  # type: ignore[operator]
                        "download",
                        size=14,
                        class_name="shrink-0",
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    rx.el.span(".docx"),
                    type="button",
                    on_click=lambda: BoletinesState.descargar_docx_existente(
                        storage_path, titulo
                    ),
                    class_name=(
                        "inline-flex min-h-9 items-center gap-1 rounded-full border "
                        "border-[#00293F]/20 bg-[#EDF5FA] px-3 py-1.5 text-xs "
                        "font-semibold text-[#00293F] hover:bg-[#DFEEF7] cursor-pointer"
                    ),
                ),
                rx.fragment(),
            ),
            class_name="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3",
        ),
        class_name=rx.cond(
            es_activa,
            (
                "flex flex-col justify-between rounded-2xl border-2 border-[#FF7D05] "
                "bg-white p-4 shadow-sm transition-colors"
            ),
            (
                "flex flex-col justify-between rounded-2xl border border-[#D8E2EA] "
                "bg-white p-4 shadow-xs hover:border-[#00293F]/40 transition-colors"
            ),
        ),
    )


def _modal_nuevo_producto() -> rx.Component:
    return rx.cond(
        BoletinesState.nuevo_modal_abierto,
        rx.el.div(
            rx.el.div(
                class_name="fixed inset-0 bg-[#001B2B]/60 backdrop-blur-[1px]",
                on_click=BoletinesState.cerrar_modal_nuevo,
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.h2(
                        "Nuevo producto editorial",
                        class_name="font-serif text-xl font-semibold text-white",
                    ),
                    rx.el.button(
                        rx.icon(  # type: ignore[operator]
                            "x",
                            size=18,
                            custom_attrs={"aria-hidden": "true"},
                        ),
                        type="button",
                        on_click=BoletinesState.cerrar_modal_nuevo,
                        class_name=(
                            "inline-flex h-9 w-9 items-center justify-center rounded-xl "
                            "bg-white/10 text-white hover:bg-white/20 cursor-pointer"
                        ),
                        custom_attrs={"aria-label": "Cerrar modal"},
                    ),
                    class_name=(
                        "flex items-center justify-between rounded-t-2xl "
                        "bg-[#00293F] px-6 py-4"
                    ),
                ),
                rx.el.div(
                    rx.el.div(
                        rx.el.label(
                            "Tipo de producto",
                            html_for="bol-nuevo-tipo",
                            class_name=_LABEL_CLS,
                        ),
                        rx.el.select(
                            *[
                                rx.el.option(etiqueta, value=clave)
                                for clave, etiqueta in _TIPOS_PRODUCTO_OPCIONES
                            ],
                            id="bol-nuevo-tipo",
                            value=BoletinesState.nuevo_tipo_producto,
                            on_change=BoletinesState.set_nuevo_tipo_producto,
                            class_name="viable-input mt-1 w-full bg-white px-3 text-sm",
                        ),
                    ),
                    rx.el.div(
                        rx.el.label(
                            "Título",
                            html_for="bol-nuevo-titulo",
                            class_name=_LABEL_CLS,
                        ),
                        rx.el.input(
                            id="bol-nuevo-titulo",
                            type="text",
                            value=BoletinesState.nuevo_titulo,
                            on_change=BoletinesState.set_nuevo_titulo,
                            placeholder="Ej. Boletín Normativo — Diciembre 2026",
                            class_name="viable-input mt-1 w-full px-3",
                        ),
                    ),
                    rx.el.div(
                        rx.el.div(
                            rx.el.label(
                                "Periodo (YYYY-MM)",
                                html_for="bol-nuevo-periodo",
                                class_name=_LABEL_CLS,
                            ),
                            rx.el.input(
                                id="bol-nuevo-periodo",
                                type="text",
                                value=BoletinesState.nuevo_periodo,
                                on_change=BoletinesState.set_nuevo_periodo,
                                placeholder="2026-12",
                                class_name="viable-input mt-1 w-full px-3 font-mono",
                            ),
                        ),
                        rx.cond(
                            BoletinesState.nuevo_tipo_producto == "boletin",
                            rx.el.div(
                                rx.el.label(
                                    "Número de edición",
                                    html_for="bol-nuevo-edicion",
                                    class_name=_LABEL_CLS,
                                ),
                                rx.el.input(
                                    id="bol-nuevo-edicion",
                                    type="text",
                                    value=BoletinesState.nuevo_numero_edicion,
                                    on_change=BoletinesState.set_nuevo_numero_edicion,
                                    placeholder="Auto",
                                    class_name="viable-input mt-1 w-full px-3 font-mono",
                                    custom_attrs={"inputMode": "numeric"},
                                ),
                            ),
                            rx.fragment(),
                        ),
                        class_name="grid grid-cols-1 gap-3 sm:grid-cols-2",
                    ),
                    rx.el.div(
                        rx.el.div(
                            rx.el.label(
                                "Elaborado por",
                                html_for="bol-nuevo-elaborado",
                                class_name=_LABEL_CLS,
                            ),
                            rx.el.select(
                                rx.el.option("Sin asignar", value=""),
                                rx.foreach(
                                    BoletinesState.perfiles_activos,
                                    lambda p: rx.el.option(p["nombre"], value=p["id"]),
                                ),
                                id="bol-nuevo-elaborado",
                                value=BoletinesState.nuevo_elaborado_por,
                                on_change=BoletinesState.set_nuevo_elaborado_por,
                                class_name="viable-input mt-1 w-full bg-white px-3 text-sm",
                            ),
                        ),
                        rx.el.div(
                            rx.el.label(
                                "Bajo la dirección de",
                                html_for="bol-nuevo-dirigido",
                                class_name=_LABEL_CLS,
                            ),
                            rx.el.select(
                                rx.el.option("Sin asignar", value=""),
                                rx.foreach(
                                    BoletinesState.perfiles_activos,
                                    lambda p: rx.el.option(p["nombre"], value=p["id"]),
                                ),
                                id="bol-nuevo-dirigido",
                                value=BoletinesState.nuevo_dirigido_por,
                                on_change=BoletinesState.set_nuevo_dirigido_por,
                                class_name="viable-input mt-1 w-full bg-white px-3 text-sm",
                            ),
                        ),
                        class_name="grid grid-cols-1 gap-3 sm:grid-cols-2",
                    ),
                    rx.el.div(
                        rx.el.button(
                            "Cancelar",
                            type="button",
                            on_click=BoletinesState.cerrar_modal_nuevo,
                            class_name=(
                                "min-h-11 rounded-full border border-slate-300 bg-white "
                                "px-5 py-2 text-sm font-semibold text-slate-700 "
                                "hover:bg-slate-50 cursor-pointer"
                            ),
                        ),
                        rx.el.button(
                            contenido_boton_carga(
                                BoletinesState.accion_en_curso,
                                "Crear producto",
                                "Creando...",
                                size=15,
                            ),
                            type="button",
                            on_click=BoletinesState.crear_nuevo_boletin,
                            disabled=BoletinesState.accion_en_curso,
                            class_name=(
                                "min-h-11 rounded-full bg-[#FF7D05] px-5 py-2 text-sm "
                                "font-bold text-[#00293F] hover:bg-[#E86F00] "
                                "disabled:opacity-60 cursor-pointer"
                            ),
                        ),
                        class_name="flex items-center justify-end gap-2 pt-2",
                    ),
                    class_name="space-y-4 p-6",
                ),
                class_name=(
                    "relative z-10 mx-4 w-full max-w-xl rounded-2xl bg-white shadow-2xl"
                ),
            ),
            class_name="fixed inset-0 z-50 flex items-center justify-center",
            custom_attrs={"role": "dialog", "aria-modal": "true"},
        ),
        rx.fragment(),
    )


def _panel_metadatos() -> rx.Component:
    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.p(
                    "Edición activa",
                    class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
                ),
                rx.el.h2(
                    BoletinesState.edit_titulo,
                    class_name="mt-0.5 font-serif text-xl font-semibold text-[#00293F]",
                ),
            ),
            rx.el.div(
                rx.el.button(
                    contenido_boton_carga(
                        BoletinesState.generando_docx,
                        "Generar y descargar Word (.docx)",
                        "Generando Word...",
                        icono_normal="file-text",
                        size=15,
                    ),
                    type="button",
                    on_click=BoletinesState.generar_y_descargar_docx,
                    disabled=BoletinesState.generando_docx,
                    class_name=(
                        "inline-flex min-h-11 items-center rounded-full bg-[#FF7D05] "
                        "px-5 py-2 text-sm font-bold text-[#00293F] hover:bg-[#E86F00] "
                        "disabled:opacity-60 whitespace-nowrap cursor-pointer shadow-xs"
                    ),
                ),
                rx.el.button(
                    "Cerrar",
                    type="button",
                    on_click=BoletinesState.cerrar_editor_boletin,
                    class_name=(
                        "min-h-11 rounded-full border border-slate-300 bg-white "
                        "px-4 py-2 text-xs font-semibold text-slate-700 "
                        "hover:bg-slate-50 cursor-pointer"
                    ),
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            class_name=(
                "flex flex-wrap items-start justify-between gap-3 "
                "border-b border-slate-100 pb-4"
            ),
        ),
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    "Título",
                    html_for="bol-edit-titulo",
                    class_name=_LABEL_CLS,
                ),
                rx.el.input(
                    id="bol-edit-titulo",
                    type="text",
                    value=BoletinesState.edit_titulo,
                    on_change=BoletinesState.set_edit_titulo,
                    class_name="viable-input mt-1 w-full px-3",
                ),
                class_name="sm:col-span-2",
            ),
            rx.el.div(
                rx.el.label(
                    "Tipo de producto",
                    html_for="bol-edit-tipo",
                    class_name=_LABEL_CLS,
                ),
                rx.el.select(
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in _TIPOS_PRODUCTO_OPCIONES
                    ],
                    id="bol-edit-tipo",
                    value=BoletinesState.edit_tipo_producto,
                    disabled=True,
                    class_name="viable-input mt-1 w-full bg-slate-50 px-3 text-sm opacity-80",
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Estado",
                    html_for="bol-edit-estado",
                    class_name=_LABEL_CLS,
                ),
                rx.el.select(
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in _ESTADOS_BOLETIN
                    ],
                    id="bol-edit-estado",
                    value=BoletinesState.edit_estado,
                    on_change=BoletinesState.set_edit_estado,
                    class_name="viable-input mt-1 w-full bg-white px-3 text-sm",
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Periodo (YYYY-MM)",
                    html_for="bol-edit-periodo",
                    class_name=_LABEL_CLS,
                ),
                rx.el.input(
                    id="bol-edit-periodo",
                    type="text",
                    value=BoletinesState.edit_periodo,
                    on_change=BoletinesState.set_edit_periodo,
                    placeholder="2026-12",
                    class_name="viable-input mt-1 w-full px-3 font-mono",
                ),
            ),
            rx.cond(
                BoletinesState.edit_tipo_producto == "boletin",
                rx.el.div(
                    rx.el.label(
                        "Número de edición",
                        html_for="bol-edit-edicion",
                        class_name=_LABEL_CLS,
                    ),
                    rx.el.input(
                        id="bol-edit-edicion",
                        type="text",
                        value=BoletinesState.edit_numero_edicion,
                        on_change=BoletinesState.set_edit_numero_edicion,
                        class_name="viable-input mt-1 w-full px-3 font-mono",
                        custom_attrs={"inputMode": "numeric"},
                    ),
                ),
                rx.fragment(),
            ),
            rx.el.div(
                rx.el.label(
                    "Elaborado por",
                    html_for="bol-edit-elaborado",
                    class_name=_LABEL_CLS,
                ),
                rx.el.select(
                    rx.el.option("Sin asignar", value=""),
                    rx.foreach(
                        BoletinesState.perfiles_activos,
                        lambda p: rx.el.option(p["nombre"], value=p["id"]),
                    ),
                    id="bol-edit-elaborado",
                    value=BoletinesState.edit_elaborado_por,
                    on_change=BoletinesState.set_edit_elaborado_por,
                    class_name="viable-input mt-1 w-full bg-white px-3 text-sm",
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Bajo la dirección de",
                    html_for="bol-edit-dirigido",
                    class_name=_LABEL_CLS,
                ),
                rx.el.select(
                    rx.el.option("Sin asignar", value=""),
                    rx.foreach(
                        BoletinesState.perfiles_activos,
                        lambda p: rx.el.option(p["nombre"], value=p["id"]),
                    ),
                    id="bol-edit-dirigido",
                    value=BoletinesState.edit_dirigido_por,
                    on_change=BoletinesState.set_edit_dirigido_por,
                    class_name="viable-input mt-1 w-full bg-white px-3 text-sm",
                ),
            ),
            class_name="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4",
        ),
        rx.el.div(
            rx.el.button(
                contenido_boton_carga(
                    BoletinesState.guardando_metadatos,
                    "Guardar metadatos",
                    "Guardando...",
                    icono_normal="save",
                    size=14,
                ),
                type="button",
                on_click=BoletinesState.guardar_metadatos_boletin,
                disabled=BoletinesState.guardando_metadatos,
                class_name=(
                    "inline-flex min-h-10 items-center rounded-full bg-[#00293F] "
                    "px-5 py-2 text-xs font-semibold text-white hover:bg-[#003A59] "
                    "disabled:opacity-60 cursor-pointer"
                ),
            ),
            class_name="mt-4 flex justify-end border-t border-slate-100 pt-4",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def _fila_candidato(cand: dict[str, Any]) -> rx.Component:
    doc_id = cand["documento_id"]
    pl_id = cand["proyecto_ley_id"]
    return rx.el.div(
        rx.el.div(
            rx.el.div(
                rx.el.span(
                    cand["numero"],
                    class_name="font-mono text-xs font-bold text-[#00293F]",
                ),
                rx.el.span(
                    _etiqueta_entidad(cand["entidad"]),
                    class_name="text-xs text-slate-600",
                ),
                rx.cond(
                    cand["producto_final"],
                    rx.el.span(
                        "Producto final",
                        class_name=(
                            f"{_BADGE_BASE} bg-[#FFF4E8] text-[#7A3500] "
                            "border-[#FF7D05]/40 text-[10px]"
                        ),
                    ),
                    rx.fragment(),
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            rx.el.p(
                cand["titulo"],
                class_name="mt-1 line-clamp-2 text-xs text-slate-700",
            ),
            rx.el.span(
                _etiqueta_servicio(cand["servicio"]),
                class_name="mt-0.5 inline-block text-[11px] text-slate-500",
            ),
            class_name="min-w-0 flex-1",
        ),
        rx.el.button(
            "Añadir",
            type="button",
            on_click=lambda: BoletinesState.agregar_candidato(doc_id, pl_id),
            disabled=BoletinesState.accion_en_curso,
            class_name=(
                "inline-flex min-h-9 items-center rounded-full border "
                "border-[#00293F]/20 bg-[#EDF5FA] px-3.5 py-1.5 text-xs "
                "font-semibold text-[#00293F] hover:bg-[#DFEEF7] "
                "disabled:opacity-60 whitespace-nowrap cursor-pointer shrink-0"
            ),
        ),
        class_name=(
            "flex items-start justify-between gap-3 border-b border-slate-100 "
            "py-3 last:border-b-0"
        ),
    )


def _panel_candidatos() -> rx.Component:
    return rx.el.section(
        rx.el.div(
            rx.el.h3(
                "Normas aprobadas disponibles",
                class_name="text-base font-bold text-[#00293F]",
            ),
            rx.el.div(
                rx.el.button(
                    "Solo marcados como producto final",
                    type="button",
                    on_click=lambda: BoletinesState.toggle_solo_marcados(True),
                    class_name=rx.cond(
                        BoletinesState.solo_marcados_producto_final,
                        (
                            "rounded-full bg-[#00293F] px-3 py-1 text-[11px] "
                            "font-semibold text-white cursor-pointer"
                        ),
                        (
                            "rounded-full px-3 py-1 text-[11px] font-semibold "
                            "text-[#00293F] hover:bg-[#EDF5FA] cursor-pointer"
                        ),
                    ),
                ),
                rx.el.button(
                    "Todos los aprobados",
                    type="button",
                    on_click=lambda: BoletinesState.toggle_solo_marcados(False),
                    class_name=rx.cond(
                        ~BoletinesState.solo_marcados_producto_final,
                        (
                            "rounded-full bg-[#00293F] px-3 py-1 text-[11px] "
                            "font-semibold text-white cursor-pointer"
                        ),
                        (
                            "rounded-full px-3 py-1 text-[11px] font-semibold "
                            "text-[#00293F] hover:bg-[#EDF5FA] cursor-pointer"
                        ),
                    ),
                ),
                class_name=(
                    "mt-2 inline-flex flex-wrap gap-1 rounded-full border "
                    "border-[#D8E2EA] bg-[#F9FCFE] p-0.5"
                ),
            ),
            class_name="border-b border-slate-100 pb-3",
        ),
        rx.cond(
            BoletinesState.candidatos.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.foreach(BoletinesState.candidatos, _fila_candidato),
                class_name="max-h-[420px] overflow-y-auto pr-1",
            ),
            rx.el.p(
                "No hay normas aprobadas para este filtro.",
                class_name="py-6 text-center text-xs text-slate-600",
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def _tarjeta_item_boletin(item: dict[str, Any]) -> rx.Component:
    item_id = item["id"]
    en_edicion = BoletinesState.item_edit_id == item_id
    redactando_este = BoletinesState.redactando_item_id == item_id
    return rx.el.article(
        rx.el.div(
            rx.el.div(
                rx.el.span(
                    "#",
                    item["orden"],
                    class_name="font-mono text-xs font-bold text-[#B85000]",
                ),
                rx.el.span(
                    _etiqueta_entidad(item["entidad"]),
                    class_name="text-xs font-semibold text-slate-600",
                ),
                rx.el.span(
                    _etiqueta_servicio(item["seccion"]),
                    class_name="text-[11px] text-slate-500",
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            rx.el.div(
                rx.el.button(
                    rx.icon("arrow-up", size=14),  # type: ignore[operator]
                    type="button",
                    on_click=lambda: BoletinesState.mover_item_arriba(item_id),
                    disabled=BoletinesState.accion_en_curso,
                    class_name=(
                        "inline-flex h-8 w-8 items-center justify-center rounded-full "
                        "border border-slate-200 bg-white text-[#00293F] "
                        "hover:bg-[#EDF5FA] cursor-pointer disabled:opacity-50"
                    ),
                    custom_attrs={"aria-label": "Subir ítem"},
                ),
                rx.el.button(
                    rx.icon("arrow-down", size=14),  # type: ignore[operator]
                    type="button",
                    on_click=lambda: BoletinesState.mover_item_abajo(item_id),
                    disabled=BoletinesState.accion_en_curso,
                    class_name=(
                        "inline-flex h-8 w-8 items-center justify-center rounded-full "
                        "border border-slate-200 bg-white text-[#00293F] "
                        "hover:bg-[#EDF5FA] cursor-pointer disabled:opacity-50"
                    ),
                    custom_attrs={"aria-label": "Bajar ítem"},
                ),
                rx.el.button(
                    rx.icon("trash-2", size=14),  # type: ignore[operator]
                    type="button",
                    on_click=lambda: BoletinesState.eliminar_item(item_id),
                    disabled=BoletinesState.accion_en_curso,
                    class_name=(
                        "inline-flex h-8 w-8 items-center justify-center rounded-full "
                        "border border-red-200 bg-[#FEF3F2] text-[#B42318] "
                        "hover:bg-red-100 cursor-pointer disabled:opacity-50"
                    ),
                    custom_attrs={"aria-label": "Eliminar ítem"},
                ),
                class_name="flex items-center gap-1.5",
            ),
            class_name="flex flex-wrap items-center justify-between gap-2",
        ),
        rx.el.h4(
            item["titulo"],
            class_name="mt-2 text-sm font-bold text-[#00293F]",
        ),
        rx.el.p(
            item["texto"],
            class_name="mt-1 line-clamp-3 whitespace-pre-line text-xs text-slate-700",
        ),
        rx.cond(
            item["que_implica"] != "",
            rx.el.p(
                rx.el.strong("¿Qué implica? ", class_name="text-[#00293F]"),
                item["que_implica"],
                class_name="mt-2 rounded-xl bg-[#F9FCFE] p-2.5 text-xs text-slate-700",
            ),
            rx.fragment(),
        ),
        rx.el.div(
            rx.el.button(
                rx.icon("pencil", size=13, class_name="shrink-0"),  # type: ignore[operator]
                rx.el.span("Editar"),
                type="button",
                on_click=lambda: BoletinesState.seleccionar_item_para_editar(item_id),
                class_name=(
                    "inline-flex min-h-8 items-center gap-1.5 rounded-full "
                    "bg-[#00293F] px-3 py-1 text-xs font-semibold text-white "
                    "hover:bg-[#003A59] cursor-pointer"
                ),
            ),
            rx.el.button(
                "Copiar desde Highlights",
                type="button",
                on_click=lambda: BoletinesState.copiar_highlights_item(item_id),
                disabled=BoletinesState.accion_en_curso,
                class_name=(
                    "inline-flex min-h-8 items-center rounded-full border "
                    "border-slate-300 bg-white px-3 py-1 text-xs font-semibold "
                    "text-[#00293F] hover:bg-slate-50 cursor-pointer disabled:opacity-50"
                ),
            ),
            rx.el.button(
                contenido_boton_carga(
                    redactando_este,
                    "Redactar con IA",
                    "Redactando...",
                    icono_normal="sparkles",
                    size=13,
                ),
                type="button",
                on_click=lambda: BoletinesState.redactar_item_ia(item_id),
                disabled=BoletinesState.accion_en_curso | BoletinesState.redactando_todos,
                class_name=(
                    "inline-flex min-h-8 items-center rounded-full border "
                    "border-[#FF7D05]/40 bg-[#FFF4E8] px-3 py-1 text-xs font-bold "
                    "text-[#7A3500] hover:bg-[#FFE8CF] cursor-pointer disabled:opacity-50"
                ),
            ),
            class_name="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3",
        ),
        class_name=rx.cond(
            en_edicion,
            "rounded-2xl border-2 border-[#FF7D05] bg-white p-4 shadow-sm",
            "rounded-2xl border border-[#D8E2EA] bg-white p-4 shadow-xs",
        ),
    )


def _editor_item_activo() -> rx.Component:
    return rx.cond(
        BoletinesState.item_edit_id != "",
        rx.el.section(
            rx.el.div(
                rx.el.h3(
                    "Editar contenido del ítem",
                    class_name="text-sm font-bold text-[#00293F]",
                ),
                rx.el.button(
                    "Cerrar",
                    type="button",
                    on_click=BoletinesState.cerrar_editor_item,
                    class_name=(
                        "text-xs font-semibold text-slate-600 "
                        "hover:underline cursor-pointer"
                    ),
                ),
                class_name="flex items-center justify-between border-b border-slate-100 pb-3",
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.label(
                        "Título del ítem",
                        html_for="bol-item-titulo",
                        class_name=_LABEL_CLS,
                    ),
                    rx.el.input(
                        id="bol-item-titulo",
                        type="text",
                        value=BoletinesState.item_edit_titulo,
                        on_change=BoletinesState.set_item_edit_titulo,
                        class_name="viable-input mt-1 w-full px-3",
                    ),
                ),
                rx.el.div(
                    rx.el.label(
                        "Texto editorial",
                        html_for="bol-item-texto",
                        class_name=_LABEL_CLS,
                    ),
                    rx.el.textarea(
                        id="bol-item-texto",
                        value=BoletinesState.item_edit_texto,
                        on_change=BoletinesState.set_item_edit_texto,
                        rows=6,
                        class_name="viable-input mt-1 w-full p-3 text-sm",
                    ),
                ),
                rx.el.div(
                    rx.el.label(
                        "¿Qué implica?",
                        html_for="bol-item-implica",
                        class_name=_LABEL_CLS,
                    ),
                    rx.el.textarea(
                        id="bol-item-implica",
                        value=BoletinesState.item_edit_que_implica,
                        on_change=BoletinesState.set_item_edit_que_implica,
                        rows=3,
                        class_name="viable-input mt-1 w-full p-3 text-sm",
                    ),
                ),
                rx.el.div(
                    rx.el.button(
                        contenido_boton_carga(
                            BoletinesState.accion_en_curso,
                            "Guardar ítem",
                            "Guardando...",
                            icono_normal="save",
                            size=14,
                        ),
                        type="button",
                        on_click=BoletinesState.guardar_item,
                        disabled=BoletinesState.accion_en_curso,
                        class_name=(
                            "inline-flex min-h-10 items-center rounded-full bg-[#FF7D05] "
                            "px-5 py-2 text-xs font-bold text-[#00293F] hover:bg-[#E86F00] "
                            "cursor-pointer disabled:opacity-60"
                        ),
                    ),
                    class_name="flex justify-end",
                ),
                class_name="mt-3 space-y-3",
            ),
            class_name="rounded-2xl border border-[#FF7D05]/50 bg-[#FFF9F2] p-5 shadow-xs",
        ),
        rx.fragment(),
    )


def _panel_items() -> rx.Component:
    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.h3(
                    "Ítems incluidos en la edición",
                    class_name="text-base font-bold text-[#00293F]",
                ),
                rx.el.p(
                    BoletinesState.items_activos.length(),  # type: ignore[attr-defined]
                    " norma(s) incluida(s)",
                    class_name="font-mono text-xs text-slate-600",
                ),
            ),
            rx.el.button(
                contenido_boton_carga(
                    BoletinesState.redactando_todos,
                    "Redactar todos con IA",
                    "Redactando...",
                    icono_normal="sparkles",
                    size=14,
                ),
                type="button",
                on_click=BoletinesState.redactar_todos_ia,
                disabled=BoletinesState.redactando_todos
                | (BoletinesState.items_activos.length() == 0),  # type: ignore[attr-defined]
                class_name=(
                    "inline-flex min-h-10 items-center rounded-full border "
                    "border-[#FF7D05]/50 bg-[#FFF4E8] px-4 py-2 text-xs font-bold "
                    "text-[#7A3500] hover:bg-[#FFE8CF] disabled:opacity-50 "
                    "whitespace-nowrap cursor-pointer"
                ),
            ),
            class_name=(
                "flex flex-wrap items-center justify-between gap-3 "
                "border-b border-slate-100 pb-3"
            ),
        ),
        rx.cond(
            BoletinesState.redactando_todos | (BoletinesState.texto_progreso_redaccion != ""),
            rx.el.div(
                rx.el.div(
                    rx.el.span(
                        BoletinesState.texto_progreso_redaccion,
                        class_name="text-xs font-semibold text-[#00293F]",
                    ),
                    rx.el.span(
                        BoletinesState.progreso_redaccion,
                        "%",
                        class_name="font-mono text-xs font-bold text-[#B85000]",
                    ),
                    class_name="flex items-center justify-between gap-2",
                ),
                rx.el.div(
                    rx.el.div(
                        class_name="h-2 rounded-full bg-[#FF7D05] transition-all",
                        style={"width": f"{BoletinesState.progreso_redaccion}%"},
                    ),
                    class_name="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200",
                ),
                class_name="mt-3 rounded-xl border border-[#FF7D05]/30 bg-[#FFF9F2] p-3",
            ),
            rx.fragment(),
        ),
        rx.el.div(
            _editor_item_activo(),
            rx.cond(
                BoletinesState.items_activos.length() > 0,  # type: ignore[attr-defined]
                rx.el.div(
                    rx.foreach(BoletinesState.items_activos, _tarjeta_item_boletin),
                    class_name="space-y-3",
                ),
                rx.el.div(
                    rx.el.p(
                        "Aún no has añadido normas a esta edición.",
                        class_name="text-sm font-semibold text-[#00293F]",
                    ),
                    rx.el.p(
                        "Selecciona normas aprobadas del panel lateral para empezar.",
                        class_name="mt-1 text-xs text-slate-600",
                    ),
                    class_name=(
                        "rounded-2xl border border-dashed border-[#D8E2EA] "
                        "bg-[#F9FCFE] p-8 text-center"
                    ),
                ),
            ),
            class_name="mt-4 space-y-4",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def pagina_boletines() -> rx.Component:
    """Vista de Boletines y Productos Editoriales (/boletines)."""
    contenido = rx.el.div(
        _hero_banner(),
        rx.cond(
            BoletinesState.error_msg != "",
            rx.el.div(
                rx.el.p(BoletinesState.error_msg, class_name="text-sm text-[#B42318]"),
                class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
                custom_attrs={"role": "alert"},
            ),
            rx.fragment(),
        ),
        rx.el.section(
            rx.el.div(
                rx.el.h2(
                    "Ediciones guardadas",
                    class_name="text-base font-bold text-[#00293F]",
                ),
                _filtro_segmentado(),
                class_name="flex flex-wrap items-center justify-between gap-3",
            ),
            rx.cond(
                BoletinesState.boletines.length() > 0,  # type: ignore[attr-defined]
                rx.el.div(
                    rx.foreach(BoletinesState.boletines, _tarjeta_edicion),
                    class_name="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3",
                ),
                rx.el.div(
                    rx.el.p(
                        "No hay productos editoriales para el filtro seleccionado.",
                        class_name="text-sm font-semibold text-[#00293F]",
                    ),
                    rx.el.p(
                        "Crea tu primer boletín, nota de prensa o artículo con el botón superior.",
                        class_name="mt-1 text-xs text-slate-600",
                    ),
                    class_name=(
                        "mt-4 rounded-2xl border border-dashed border-[#D8E2EA] "
                        "bg-[#F9FCFE] p-10 text-center"
                    ),
                ),
            ),
        ),
        rx.cond(
            BoletinesState.boletin_activo_id != "",
            rx.el.div(
                _panel_metadatos(),
                rx.el.div(
                    rx.el.div(_panel_items(), class_name="xl:col-span-8"),
                    rx.el.div(_panel_candidatos(), class_name="xl:col-span-4"),
                    class_name="grid grid-cols-1 gap-6 xl:grid-cols-12",
                ),
                class_name="space-y-6",
            ),
            rx.fragment(),
        ),
        _modal_nuevo_producto(),
        class_name="space-y-6",
    )
    return platform_shell(contenido, pagina_activa="boletines")
