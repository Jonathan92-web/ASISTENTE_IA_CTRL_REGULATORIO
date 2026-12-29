"""Inventario vivo de Proyectos de Ley (T093, DESIGN.md)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.badges import badge_estado_documento
from normativo_web.componentes.shell import platform_shell
from normativo_web.componentes.ui import contenido_boton_carga, spinner_carga
from normativo_web.estado.proyectos_ley import (
    HistorialPLItem,
    IdeaHighlightPL,
    ProyectoLeyItem,
    ProyectosLeyState,
    RelacionPLItem,
)
from normativo_web.estilos import (
    ETAPAS_KANBAN_PL,
    ETIQUETAS_ACTIVIDAD,
    ETIQUETAS_EFECTO,
    ETIQUETAS_ESTADO_DOCUMENTO,
    ETIQUETAS_ESTADO_LEGISLATIVO,
    ETIQUETAS_SERVICIO,
    ETIQUETAS_TIPO_LEY,
    ETIQUETAS_TIPO_RELACION,
)

_COLORES_BORDE_ETAPA: dict[int, str] = {
    1: "border-t-4 border-t-[#00293F]",
    2: "border-t-4 border-t-[#0F4C6E]",
    3: "border-t-4 border-t-[#B85000]",
    4: "border-t-4 border-t-[#FF7D05]",
    5: "border-t-4 border-t-[#059669]",
}


def _etiqueta_var(valor: Any, mapa: dict[str, str]) -> rx.Component:
    return rx.match(
        valor,
        *[(clave, rx.el.span(etiqueta)) for clave, etiqueta in mapa.items()],
        rx.el.span(valor),
    )


def _hero_banner() -> rx.Component:
    """Encabezado ejecutivo #00293F con KPIs y CTA de alta manual."""
    kpis = rx.el.div(
        rx.el.div(
            rx.el.span(
                "Vigentes",
                class_name="text-[11px] font-semibold uppercase tracking-wider text-slate-300",
            ),
            rx.el.p(
                ProyectosLeyState.kpi_vigentes,
                class_name="mt-1 font-mono text-2xl font-bold text-white",
            ),
            class_name="rounded-xl border border-white/15 bg-white/10 px-3.5 py-2.5",
        ),
        rx.el.div(
            rx.el.span(
                "Recientes ≤ 30d",
                class_name="text-[11px] font-semibold uppercase tracking-wider text-slate-300",
            ),
            rx.el.p(
                ProyectosLeyState.kpi_recientes,
                class_name="mt-1 font-mono text-2xl font-bold text-white",
            ),
            class_name="rounded-xl border border-white/15 bg-white/10 px-3.5 py-2.5",
        ),
        rx.el.div(
            rx.el.span(
                "Con alerta",
                class_name="text-[11px] font-semibold uppercase tracking-wider text-slate-300",
            ),
            rx.el.p(
                ProyectosLeyState.kpi_con_alerta,
                class_name="mt-1 font-mono text-2xl font-bold text-[#FF7D05]",
            ),
            class_name="rounded-xl border border-white/15 bg-white/10 px-3.5 py-2.5",
        ),
        rx.el.div(
            rx.el.span(
                "Aprobados",
                class_name="text-[11px] font-semibold uppercase tracking-wider text-slate-300",
            ),
            rx.el.p(
                ProyectosLeyState.kpi_aprobados,
                class_name="mt-1 font-mono text-2xl font-bold text-emerald-300",
            ),
            class_name="rounded-xl border border-white/15 bg-white/10 px-3.5 py-2.5",
        ),
        class_name="grid grid-cols-2 gap-3 sm:grid-cols-4",
    )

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
                rx.el.div(
                    rx.el.p(
                        "Seguimiento legislativo",
                        class_name=(
                            "text-xs font-semibold uppercase tracking-[0.16em] text-[#FF7D05]"
                        ),
                    ),
                    rx.el.h1(
                        "Proyectos de Ley",
                        class_name="viable-page-title mt-1.5 font-serif font-semibold text-white",
                    ),
                    rx.el.p(
                        (
                            "Inventario vivo de iniciativas legislativas del sector energético, "
                            "con trazabilidad normativa e historial por cámara y debate."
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
                    rx.el.span("Nuevo proyecto de ley"),
                    type="button",
                    on_click=ProyectosLeyState.abrir_modal_nuevo,
                    class_name=(
                        "inline-flex min-h-11 items-center gap-2 rounded-full "
                        "bg-[#FF7D05] px-5 py-2 text-sm font-bold text-[#00293F] "
                        "shadow-sm transition-colors hover:bg-[#e86f00] "
                        "whitespace-nowrap shrink-0 cursor-pointer"
                    ),
                ),
                class_name=("flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between"),
            ),
            rx.el.div(kpis, class_name="mt-5"),
            class_name="relative z-10",
        ),
        class_name=(
            "relative overflow-hidden rounded-2xl bg-[#00293F] p-6 sm:p-8 text-white shadow-sm"
        ),
    )


def _barra_filtros() -> rx.Component:
    """Filtros del inventario vivo y control segmentado Kanban / Tabla."""
    opciones_servicio = [
        rx.el.option("Todos los servicios", value=""),
        *[rx.el.option(etiqueta, value=clave) for clave, etiqueta in ETIQUETAS_SERVICIO.items()],
    ]
    opciones_revision = [
        rx.el.option("Todos los estados", value=""),
        *[
            rx.el.option(etiqueta, value=clave)
            for clave, etiqueta in ETIQUETAS_ESTADO_DOCUMENTO.items()
            if clave in {"nuevo", "pendiente_revision", "aprobado", "rechazado"}
        ],
    ]

    conmutador_vista = rx.el.div(
        rx.el.button(
            rx.icon(  # type: ignore[operator]
                "kanban",
                size=15,
                class_name="shrink-0",
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.span("Kanban"),
            type="button",
            on_click=ProyectosLeyState.cambiar_vista("kanban"),
            class_name=rx.cond(
                ProyectosLeyState.vista_activa == "kanban",
                (
                    "inline-flex items-center gap-1.5 rounded-full bg-[#00293F] "
                    "px-3.5 py-1.5 text-xs font-bold text-white cursor-pointer"
                ),
                (
                    "inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 "
                    "text-xs font-semibold text-[#00293F] hover:bg-[#EAF3F8] cursor-pointer"
                ),
            ),
        ),
        rx.el.button(
            rx.icon(  # type: ignore[operator]
                "table",
                size=15,
                class_name="shrink-0",
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.span("Tabla"),
            type="button",
            on_click=ProyectosLeyState.cambiar_vista("tabla"),
            class_name=rx.cond(
                ProyectosLeyState.vista_activa == "tabla",
                (
                    "inline-flex items-center gap-1.5 rounded-full bg-[#00293F] "
                    "px-3.5 py-1.5 text-xs font-bold text-white cursor-pointer"
                ),
                (
                    "inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 "
                    "text-xs font-semibold text-[#00293F] hover:bg-[#EAF3F8] cursor-pointer"
                ),
            ),
        ),
        class_name=(
            "inline-flex items-center gap-1 rounded-full border border-[#D8E2EA] "
            "bg-[#F4F8FB] p-1 shrink-0"
        ),
    )

    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    "Buscar",
                    html_for="pl-filtro-busqueda",
                    class_name=(
                        "block text-[11px] font-semibold uppercase tracking-wider text-slate-600"
                    ),
                ),
                rx.el.input(
                    id="pl-filtro-busqueda",
                    type="text",
                    placeholder="Radicado, tema u objeto…",
                    value=ProyectosLeyState.filtro_busqueda,
                    on_change=ProyectosLeyState.set_filtro_busqueda,
                    class_name="viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm",
                ),
                class_name="min-w-0 flex-1 sm:min-w-[220px]",
            ),
            rx.el.div(
                rx.el.label(
                    "Servicio / energético",
                    html_for="pl-filtro-servicio",
                    class_name=(
                        "block text-[11px] font-semibold uppercase tracking-wider text-slate-600"
                    ),
                ),
                rx.el.select(
                    *opciones_servicio,
                    id="pl-filtro-servicio",
                    value=ProyectosLeyState.filtro_servicio,
                    on_change=ProyectosLeyState.set_filtro_servicio,
                    class_name="viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm bg-white",
                ),
                class_name="min-w-[180px]",
            ),
            rx.el.div(
                rx.el.label(
                    "Estado revisión",
                    html_for="pl-filtro-revision",
                    class_name=(
                        "block text-[11px] font-semibold uppercase tracking-wider text-slate-600"
                    ),
                ),
                rx.el.select(
                    *opciones_revision,
                    id="pl-filtro-revision",
                    value=ProyectosLeyState.filtro_estado_revision,
                    on_change=ProyectosLeyState.set_filtro_estado_revision,
                    class_name="viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm bg-white",
                ),
                class_name="min-w-[180px]",
            ),
            rx.el.div(
                rx.el.button(
                    "Aplicar",
                    type="button",
                    on_click=ProyectosLeyState.aplicar_filtros,
                    class_name=(
                        "min-h-10 rounded-full bg-[#00293F] px-4 text-xs font-bold "
                        "text-white hover:bg-[#003A59] cursor-pointer"
                    ),
                ),
                rx.el.button(
                    "Limpiar",
                    type="button",
                    on_click=ProyectosLeyState.limpiar_filtros,
                    class_name=(
                        "min-h-10 rounded-full border border-[#D8E2EA] bg-white "
                        "px-4 text-xs font-semibold text-[#00293F] hover:bg-[#EAF3F8] "
                        "cursor-pointer"
                    ),
                ),
                class_name="flex items-end gap-2",
            ),
            class_name="flex flex-wrap items-end gap-3",
        ),
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    rx.el.input(
                        type="checkbox",
                        checked=ProyectosLeyState.filtro_solo_vigentes,
                        on_change=ProyectosLeyState.set_filtro_solo_vigentes,
                        class_name="h-4 w-4 accent-[#00293F]",
                    ),
                    rx.el.span("Solo vigentes", class_name="text-xs font-semibold text-[#00293F]"),
                    class_name=(
                        "inline-flex items-center gap-2 rounded-full border border-[#D8E2EA] "
                        "bg-[#F9FCFE] px-3 py-1.5 cursor-pointer"
                    ),
                ),
                rx.el.label(
                    rx.el.input(
                        type="checkbox",
                        checked=ProyectosLeyState.filtro_solo_recientes,
                        on_change=ProyectosLeyState.set_filtro_solo_recientes,
                        class_name="h-4 w-4 accent-[#00293F]",
                    ),
                    rx.el.span(
                        "Solo recientes (≤ 30d)",
                        class_name="text-xs font-semibold text-[#00293F]",
                    ),
                    class_name=(
                        "inline-flex items-center gap-2 rounded-full border border-[#D8E2EA] "
                        "bg-[#F9FCFE] px-3 py-1.5 cursor-pointer"
                    ),
                ),
                rx.el.label(
                    rx.el.input(
                        type="checkbox",
                        checked=ProyectosLeyState.filtro_solo_con_alerta,
                        on_change=ProyectosLeyState.set_filtro_solo_con_alerta,
                        class_name="h-4 w-4 accent-[#FF7D05]",
                    ),
                    rx.el.span(
                        "Solo con alerta",
                        class_name="text-xs font-semibold text-[#B85000]",
                    ),
                    class_name=(
                        "inline-flex items-center gap-2 rounded-full border "
                        "border-[#FF7D05]/40 bg-[#FFF4E8] px-3 py-1.5 cursor-pointer"
                    ),
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            conmutador_vista,
            class_name=(
                "mt-4 flex flex-wrap items-center justify-between gap-3 "
                "border-t border-slate-100 pt-3"
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-4 shadow-xs",
    )


def _tarjeta_kanban(item: ProyectoLeyItem) -> rx.Component:
    return rx.el.div(
        rx.el.div(
            rx.el.div(
                rx.el.span(
                    "Cámara: ",
                    rx.el.strong(item["numero_camara"], class_name="font-mono"),
                    class_name="text-[11px] text-slate-600",
                ),
                rx.el.span(
                    "Senado: ",
                    rx.el.strong(item["numero_senado"], class_name="font-mono"),
                    class_name="text-[11px] text-slate-600",
                ),
                class_name="flex flex-wrap items-center gap-x-2.5 gap-y-0.5",
            ),
            rx.cond(
                item["alerta_cambio_estado"],
                rx.el.span(
                    "Cambio",
                    class_name=(
                        "rounded-full border border-[#FF7D05]/50 bg-[#FFF4E8] "
                        "px-2 py-0.5 text-[10px] font-bold text-[#7A3500]"
                    ),
                ),
                rx.fragment(),
            ),
            class_name="flex items-start justify-between gap-2",
        ),
        rx.el.p(
            rx.cond(item["tema"] != "", item["tema"], item["objeto"]),
            class_name="mt-2 line-clamp-2 text-sm font-semibold text-[#00293F]",
        ),
        rx.el.div(
            rx.el.span(
                _etiqueta_var(item["servicio"], ETIQUETAS_SERVICIO),
                class_name=(
                    "inline-flex items-center rounded-full border border-[#0F4C6E]/25 "
                    "bg-[#EAF3F8] px-2 py-0.5 text-[11px] font-semibold text-[#00293F]"
                ),
            ),
            badge_estado_documento(item["estado_revision"]),
            class_name="mt-2.5 flex flex-wrap items-center gap-1.5",
        ),
        rx.el.div(
            rx.cond(
                item["pendiente_ponente"],
                rx.el.span(
                    "Pendiente ponente",
                    class_name=(
                        "rounded-full border border-amber-300 bg-amber-50 "
                        "px-2 py-0.5 text-[10px] font-semibold text-amber-900"
                    ),
                ),
                rx.fragment(),
            ),
            rx.cond(
                item["es_reciente"],
                rx.el.span(
                    "Reciente",
                    class_name=(
                        "rounded-full border border-emerald-200 bg-emerald-50 "
                        "px-2 py-0.5 text-[10px] font-semibold text-emerald-800"
                    ),
                ),
                rx.fragment(),
            ),
            rx.el.span(
                item["fecha_ultima_actualizacion_cr"],
                class_name="ml-auto font-mono text-[11px] text-slate-500",
            ),
            class_name="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2",
        ),
        on_click=ProyectosLeyState.abrir_detalle(item["id"]),
        class_name=(
            "rounded-xl border border-[#D8E2EA] bg-white p-3.5 shadow-xs "
            "transition-colors hover:border-[#00293F]/40 cursor-pointer"
        ),
        custom_attrs={"role": "button", "tabindex": "0"},
    )


def _columna_kanban(etapa: int, items_var: Any) -> rx.Component:
    titulo = ETAPAS_KANBAN_PL.get(etapa, f"Etapa {etapa}")
    borde = _COLORES_BORDE_ETAPA.get(etapa, "border-t-4 border-t-[#00293F]")
    return rx.el.div(
        rx.el.div(
            rx.el.h2(titulo, class_name="text-sm font-bold text-[#00293F]"),
            rx.el.span(
                items_var.length(),
                class_name=(
                    "rounded-full bg-[#EAF3F8] px-2.5 py-0.5 font-mono "
                    "text-xs font-bold text-[#00293F]"
                ),
            ),
            class_name="flex items-center justify-between gap-2 pb-3 border-b border-slate-100",
        ),
        rx.cond(
            items_var.length() > 0,
            rx.el.div(
                rx.foreach(items_var, _tarjeta_kanban),
                class_name="mt-3 space-y-2.5",
            ),
            rx.el.div(
                rx.el.p(
                    "Sin proyectos en esta etapa.",
                    class_name="text-xs text-slate-500",
                ),
                class_name=(
                    "mt-3 rounded-xl border border-dashed border-[#D8E2EA] "
                    "bg-[#F9FCFE] px-3 py-6 text-center"
                ),
            ),
        ),
        class_name=(
            f"min-w-[270px] flex-1 rounded-2xl border border-[#D8E2EA] bg-[#F9FCFE] p-3.5 {borde}"
        ),
    )


def _vista_kanban() -> rx.Component:
    return rx.el.div(
        rx.el.div(
            _columna_kanban(1, ProyectosLeyState.etapa_1_items),
            _columna_kanban(2, ProyectosLeyState.etapa_2_items),
            _columna_kanban(3, ProyectosLeyState.etapa_3_items),
            _columna_kanban(4, ProyectosLeyState.etapa_4_items),
            _columna_kanban(5, ProyectosLeyState.etapa_5_items),
            class_name="flex gap-4 overflow-x-auto pb-3 items-start",
        ),
        class_name="w-full",
    )


def _fila_tabla_pl(item: ProyectoLeyItem) -> rx.Component:
    return rx.el.tr(
        rx.el.td(
            rx.el.div(
                rx.el.span(
                    f"C: {item['numero_camara']}",
                    class_name="font-mono text-xs font-semibold text-[#00293F]",
                ),
                rx.el.span(
                    f"S: {item['numero_senado']}",
                    class_name="font-mono text-xs text-slate-600",
                ),
                class_name="flex flex-col gap-0.5 whitespace-nowrap",
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.p(
                rx.cond(item["tema"] != "", item["tema"], item["objeto"]),
                class_name="text-sm font-semibold text-[#00293F]",
            ),
            rx.el.div(
                rx.el.span(
                    _etiqueta_var(item["servicio"], ETIQUETAS_SERVICIO),
                    class_name="text-[11px] font-medium text-slate-600",
                ),
                rx.cond(
                    item["es_reciente"],
                    rx.el.span(
                        "Reciente",
                        class_name=(
                            "rounded-full bg-emerald-50 px-2 py-0.5 "
                            "text-[10px] font-semibold text-emerald-800"
                        ),
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    item["pendiente_ponente"],
                    rx.el.span(
                        "Pendiente ponente",
                        class_name=(
                            "rounded-full bg-amber-50 px-2 py-0.5 "
                            "text-[10px] font-semibold text-amber-900"
                        ),
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    item["alerta_cambio_estado"],
                    rx.el.span(
                        "Alerta cambio",
                        class_name=(
                            "rounded-full bg-[#FFF4E8] px-2 py-0.5 "
                            "text-[10px] font-bold text-[#7A3500]"
                        ),
                    ),
                    rx.fragment(),
                ),
                class_name="mt-1 flex flex-wrap items-center gap-1.5",
            ),
            class_name="px-4 py-3 align-top max-w-md",
        ),
        rx.el.td(
            rx.el.span(
                _etiqueta_var(item["estado"], ETIQUETAS_ESTADO_LEGISLATIVO),
                class_name="text-xs font-medium text-[#00293F]",
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            badge_estado_documento(item["estado_revision"]),
            class_name="px-4 py-3 align-top whitespace-nowrap",
        ),
        rx.el.td(
            rx.el.span(
                item["fecha_ultima_actualizacion_cr"],
                class_name="font-mono text-xs text-slate-600 whitespace-nowrap",
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.button(
                "Abrir",
                type="button",
                on_click=ProyectosLeyState.abrir_detalle(item["id"]),
                class_name=(
                    "rounded-full border border-[#00293F]/25 bg-[#EDF5FA] "
                    "px-3.5 py-1.5 text-xs font-semibold text-[#00293F] "
                    "hover:bg-[#DFEEF7] cursor-pointer whitespace-nowrap"
                ),
            ),
            class_name="px-4 py-3 align-top text-right",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE]",
    )


def _vista_tabla() -> rx.Component:
    return rx.el.div(
        rx.cond(
            ProyectosLeyState.items.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th(
                                "Radicado",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Tema / Objeto",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Etapa / Estado",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Revisión",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Actualización",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Acción",
                                class_name=(
                                    "px-4 py-3 text-right text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(rx.foreach(ProyectosLeyState.items, _fila_tabla_pl)),
                    class_name="w-full min-w-[780px] border-collapse bg-white text-left",
                ),
                class_name="overflow-x-auto rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
            ),
            rx.el.div(
                rx.el.p(
                    "No se encontraron proyectos de ley con los filtros seleccionados.",
                    class_name="text-sm text-slate-600",
                ),
                class_name=(
                    "rounded-2xl border border-dashed border-[#D8E2EA] "
                    "bg-[#F9FCFE] p-10 text-center"
                ),
            ),
        ),
        class_name="w-full",
    )


def _item_idea_highlight(idea: IdeaHighlightPL, idx: int) -> rx.Component:
    return rx.el.div(
        rx.el.div(
            rx.el.input(
                type="text",
                placeholder="Etiqueta opcional (ej. Tarifa, Plazo)",
                value=idea["etiqueta"],
                on_change=lambda v: ProyectosLeyState.actualizar_idea_etiqueta(idx, v),
                class_name="viable-input flex-1 min-h-9 rounded-xl px-3 text-xs",
            ),
            rx.el.button(
                "Eliminar",
                type="button",
                on_click=ProyectosLeyState.eliminar_idea_highlight(idx),
                class_name=(
                    "rounded-full border border-red-200 bg-[#FEF3F2] px-3 py-1 "
                    "text-xs font-semibold text-[#B42318] hover:bg-red-100 cursor-pointer"
                ),
            ),
            class_name="flex items-center gap-2",
        ),
        rx.el.textarea(
            placeholder="Explicación breve de la idea clave…",
            value=idea["texto"],
            on_change=lambda v: ProyectosLeyState.actualizar_idea_texto(idx, v),
            rows="2",
            class_name="viable-input mt-2 w-full rounded-xl px-3 py-2 text-xs",
        ),
        rx.cond(
            idea["mostrar_sub"],
            rx.el.textarea(
                placeholder="Sub-viñetas (una por línea)…",
                value=idea["sub"].join("\n"),  # type: ignore[attr-defined]
                on_change=lambda v: ProyectosLeyState.actualizar_idea_sub(idx, v),
                rows="2",
                class_name="viable-input mt-2 w-full rounded-xl px-3 py-2 text-xs",
            ),
            rx.el.button(
                "+ Agregar sub-viñetas",
                type="button",
                on_click=ProyectosLeyState.habilitar_sub_idea(idx),
                class_name=(
                    "mt-2 text-xs font-semibold text-[#0F4C6E] hover:text-[#00293F] cursor-pointer"
                ),
            ),
        ),
        class_name="rounded-xl border border-[#D8E2EA] bg-[#F9FCFE] p-3",
    )


def _item_historial(hist: HistorialPLItem) -> rx.Component:
    return rx.el.div(
        rx.el.div(
            rx.el.span(
                _etiqueta_var(hist["estado"], ETIQUETAS_ESTADO_LEGISLATIVO),
                class_name="text-xs font-bold text-[#00293F]",
            ),
            rx.el.span(
                hist["fecha"],
                class_name="font-mono text-xs text-slate-600",
            ),
            class_name="flex flex-wrap items-center justify-between gap-2",
        ),
        rx.cond(
            hist["estado_fuente_crudo"] != "",
            rx.el.p(
                hist["estado_fuente_crudo"],
                class_name="mt-1 text-xs text-slate-600",
            ),
            rx.fragment(),
        ),
        rx.cond(
            hist["fuente_url"] != "",
            rx.el.a(
                "Ver fuente oficial",
                href=hist["fuente_url"],
                target="_blank",
                rel="noopener noreferrer",
                class_name="mt-1 inline-block text-xs font-semibold text-[#0F4C6E] underline",
            ),
            rx.fragment(),
        ),
        class_name="rounded-xl border border-[#D8E2EA] bg-[#F9FCFE] p-3",
    )


def _item_relacion(rel: RelacionPLItem) -> rx.Component:
    accion_conf = ProyectosLeyState.accion_en_curso == f"rel_confirmar:{rel['id']}"
    accion_elim = ProyectosLeyState.accion_en_curso == f"rel_eliminar:{rel['id']}"
    return rx.el.div(
        rx.el.div(
            rx.el.div(
                rx.el.span(
                    _etiqueta_var(rel["tipo_relacion"], ETIQUETAS_TIPO_RELACION),
                    class_name=(
                        "rounded-full border border-[#FF7D05]/40 bg-[#FFF4E8] "
                        "px-2 py-0.5 text-[11px] font-bold text-[#7A3500]"
                    ),
                ),
                rx.el.span(
                    rel["destino_texto"],
                    class_name="text-xs font-bold text-[#00293F]",
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            rx.cond(
                rel["revisada"],
                rx.el.span(
                    "Revisada",
                    class_name=(
                        "rounded-full border border-emerald-200 bg-emerald-50 "
                        "px-2 py-0.5 text-[10px] font-semibold text-emerald-800"
                    ),
                ),
                rx.el.span(
                    "Pendiente",
                    class_name=(
                        "rounded-full border border-amber-300 bg-amber-50 "
                        "px-2 py-0.5 text-[10px] font-semibold text-amber-900"
                    ),
                ),
            ),
            class_name="flex flex-wrap items-center justify-between gap-2",
        ),
        rx.cond(
            rel["evidencia"] != "",
            rx.el.blockquote(
                rel["evidencia"],
                class_name=("mt-2 border-l-2 border-[#0F4C6E] pl-3 text-xs italic text-slate-700"),
            ),
            rx.fragment(),
        ),
        rx.el.div(
            rx.cond(
                ~rel["revisada"],
                rx.el.button(
                    contenido_boton_carga(accion_conf, "Confirmar", "Confirmando…", size=13),
                    type="button",
                    disabled=accion_conf,
                    on_click=ProyectosLeyState.confirmar_relacion(rel["id"]),
                    class_name=(
                        "rounded-full border border-emerald-300 bg-emerald-50 px-3 py-1 "
                        "text-xs font-semibold text-emerald-800 hover:bg-emerald-100 "
                        "cursor-pointer disabled:opacity-60"
                    ),
                ),
                rx.fragment(),
            ),
            rx.el.button(
                contenido_boton_carga(accion_elim, "Eliminar", "Eliminando…", size=13),
                type="button",
                disabled=accion_elim,
                on_click=ProyectosLeyState.eliminar_relacion(rel["id"]),
                class_name=(
                    "rounded-full border border-red-200 bg-[#FEF3F2] px-3 py-1 "
                    "text-xs font-semibold text-[#B42318] hover:bg-red-100 "
                    "cursor-pointer disabled:opacity-60"
                ),
            ),
            class_name="mt-2.5 flex items-center gap-2",
        ),
        class_name="rounded-xl border border-[#D8E2EA] bg-[#F9FCFE] p-3",
    )


def _drawer_detalle() -> rx.Component:
    """Drawer lateral derecho para edición, highlights, historial y relaciones."""
    ocupado = ProyectosLeyState.accion_en_curso != ""

    return rx.cond(
        ProyectosLeyState.drawer_abierto,
        rx.el.div(
            rx.el.div(
                on_click=ProyectosLeyState.cerrar_drawer,
                class_name="fixed inset-0 z-40 bg-[#001B2B]/45 backdrop-blur-[1px]",
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.aside(
                # Encabezado
                rx.el.div(
                    rx.el.div(
                        rx.el.div(
                            rx.el.span(
                                f"Cámara {ProyectosLeyState.edit_numero_camara} · "
                                f"Senado {ProyectosLeyState.edit_numero_senado}",
                                class_name="font-mono text-xs font-bold text-[#00293F]",
                            ),
                            rx.cond(
                                ProyectosLeyState.detalle_es_reciente,
                                rx.el.span(
                                    "Reciente",
                                    class_name=(
                                        "rounded-full border border-emerald-200 bg-emerald-50 "
                                        "px-2 py-0.5 text-[10px] font-semibold "
                                        "text-emerald-800"
                                    ),
                                ),
                                rx.fragment(),
                            ),
                            rx.cond(
                                ProyectosLeyState.detalle_pendiente_ponente,
                                rx.el.span(
                                    "Pendiente ponente",
                                    class_name=(
                                        "rounded-full border border-amber-300 bg-amber-50 "
                                        "px-2 py-0.5 text-[10px] font-semibold text-amber-900"
                                    ),
                                ),
                                rx.fragment(),
                            ),
                            rx.cond(
                                ProyectosLeyState.detalle_alerta_cambio,
                                rx.el.span(
                                    "Alerta cambio de estado",
                                    class_name=(
                                        "rounded-full border border-[#FF7D05]/50 bg-[#FFF4E8] "
                                        "px-2 py-0.5 text-[10px] font-bold text-[#7A3500]"
                                    ),
                                ),
                                rx.fragment(),
                            ),
                            class_name="flex flex-wrap items-center gap-2",
                        ),
                        rx.el.h2(
                            rx.cond(
                                ProyectosLeyState.edit_tema != "",
                                ProyectosLeyState.edit_tema,
                                "Detalle de proyecto de ley",
                            ),
                            class_name="mt-1 text-lg font-bold text-[#00293F]",
                        ),
                        class_name="min-w-0 flex-1",
                    ),
                    rx.el.button(
                        rx.icon(  # type: ignore[operator]
                            "x",
                            size=18,
                            custom_attrs={"aria-hidden": "true"},
                        ),
                        type="button",
                        on_click=ProyectosLeyState.cerrar_drawer,
                        class_name=(
                            "inline-flex h-9 w-9 items-center justify-center rounded-full "
                            "border border-[#D8E2EA] bg-white text-[#00293F] "
                            "hover:bg-[#EAF3F8] cursor-pointer shrink-0"
                        ),
                        custom_attrs={"aria-label": "Cerrar detalle"},
                    ),
                    class_name=(
                        "flex items-start justify-between gap-3 border-b "
                        "border-[#D8E2EA] p-5"
                    ),
                ),
                # Cuerpo
                rx.cond(
                    ProyectosLeyState.cargando_detalle,
                    rx.el.div(
                        spinner_carga(size=24, class_name="text-[#00293F]"),
                        rx.el.p(
                            "Cargando expediente legislativo…",
                            class_name="mt-2 text-sm text-slate-600",
                        ),
                        class_name="flex flex-1 flex-col items-center justify-center p-10",
                    ),
                    rx.el.div(
                        # Campos principales
                        rx.el.div(
                            rx.el.div(
                                rx.el.label(
                                    "N.° Cámara", class_name="text-xs font-semibold text-slate-700"
                                ),
                                rx.el.input(
                                    value=ProyectosLeyState.edit_numero_camara,
                                    on_change=ProyectosLeyState.set_edit_numero_camara,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                        "font-mono text-sm"
                                    ),
                                ),
                            ),
                            rx.el.div(
                                rx.el.label(
                                    "N.° Senado", class_name="text-xs font-semibold text-slate-700"
                                ),
                                rx.el.input(
                                    value=ProyectosLeyState.edit_numero_senado,
                                    on_change=ProyectosLeyState.set_edit_numero_senado,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                        "font-mono text-sm"
                                    ),
                                ),
                            ),
                            rx.el.div(
                                rx.el.label(
                                    "Tipo de ley", class_name="text-xs font-semibold text-slate-700"
                                ),
                                rx.el.select(
                                    *[
                                        rx.el.option(et, value=cl)
                                        for cl, et in ETIQUETAS_TIPO_LEY.items()
                                    ],
                                    value=ProyectosLeyState.edit_tipo_ley,
                                    on_change=ProyectosLeyState.set_edit_tipo_ley,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                        "text-sm bg-white"
                                    ),
                                ),
                            ),
                            rx.el.div(
                                rx.el.label(
                                    "Fecha actualización CR",
                                    class_name="text-xs font-semibold text-slate-700",
                                ),
                                rx.el.input(
                                    type="date",
                                    value=ProyectosLeyState.edit_fecha_actualizacion,
                                    on_change=ProyectosLeyState.set_edit_fecha_actualizacion,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                        "font-mono text-sm"
                                    ),
                                ),
                            ),
                            class_name="grid grid-cols-1 gap-3 sm:grid-cols-2",
                        ),
                        rx.el.div(
                            rx.el.label("Tema", class_name="text-xs font-semibold text-slate-700"),
                            rx.el.input(
                                value=ProyectosLeyState.edit_tema,
                                on_change=ProyectosLeyState.set_edit_tema,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm"
                                ),
                            ),
                        ),
                        rx.el.div(
                            rx.el.div(
                                rx.el.label(
                                    "Grupo temático",
                                    class_name="text-xs font-semibold text-slate-700",
                                ),
                                rx.el.input(
                                    value=ProyectosLeyState.edit_grupo_tematico,
                                    on_change=ProyectosLeyState.set_edit_grupo_tematico,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm"
                                    ),
                                ),
                            ),
                            rx.el.div(
                                rx.el.label(
                                    "Servicio", class_name="text-xs font-semibold text-slate-700"
                                ),
                                rx.el.select(
                                    *[
                                        rx.el.option(et, value=cl)
                                        for cl, et in ETIQUETAS_SERVICIO.items()
                                    ],
                                    value=ProyectosLeyState.edit_servicio,
                                    on_change=ProyectosLeyState.set_edit_servicio,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                        "text-sm bg-white"
                                    ),
                                ),
                            ),
                            rx.el.div(
                                rx.el.label(
                                    "Actividad", class_name="text-xs font-semibold text-slate-700"
                                ),
                                rx.el.select(
                                    rx.el.option("Sin definir", value=""),
                                    *[
                                        rx.el.option(et, value=cl)
                                        for cl, et in ETIQUETAS_ACTIVIDAD.items()
                                    ],
                                    value=ProyectosLeyState.edit_actividad,
                                    on_change=ProyectosLeyState.set_edit_actividad,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                        "text-sm bg-white"
                                    ),
                                ),
                            ),
                            rx.el.div(
                                rx.el.label(
                                    "Efecto", class_name="text-xs font-semibold text-slate-700"
                                ),
                                rx.el.select(
                                    rx.el.option("Sin definir", value=""),
                                    *[
                                        rx.el.option(et, value=cl)
                                        for cl, et in ETIQUETAS_EFECTO.items()
                                    ],
                                    value=ProyectosLeyState.edit_efecto,
                                    on_change=ProyectosLeyState.set_edit_efecto,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                        "text-sm bg-white"
                                    ),
                                ),
                            ),
                            class_name="grid grid-cols-1 gap-3 sm:grid-cols-2",
                        ),
                        rx.el.div(
                            rx.el.label(
                                "Estado legislativo",
                                class_name="text-xs font-semibold text-slate-700",
                            ),
                            rx.el.select(
                                *[
                                    rx.el.option(et, value=cl)
                                    for cl, et in ETIQUETAS_ESTADO_LEGISLATIVO.items()
                                ],
                                value=ProyectosLeyState.edit_estado,
                                on_change=ProyectosLeyState.set_edit_estado,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                    "text-sm bg-white"
                                ),
                            ),
                        ),
                        rx.el.div(
                            rx.el.label(
                                "Objeto oficial", class_name="text-xs font-semibold text-slate-700"
                            ),
                            rx.el.textarea(
                                value=ProyectosLeyState.edit_objeto,
                                on_change=ProyectosLeyState.set_edit_objeto,
                                rows="3",
                                class_name="viable-input mt-1 w-full rounded-xl px-3 py-2 text-sm",
                            ),
                        ),
                        rx.el.div(
                            rx.el.label(
                                "Título boletín", class_name="text-xs font-semibold text-slate-700"
                            ),
                            rx.el.input(
                                value=ProyectosLeyState.edit_titulo_boletin,
                                on_change=ProyectosLeyState.set_edit_titulo_boletin,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm"
                                ),
                            ),
                        ),
                        rx.el.div(
                            rx.el.div(
                                rx.el.label(
                                    "URL de ubicación",
                                    class_name="text-xs font-semibold text-slate-700",
                                ),
                                rx.el.input(
                                    type="url",
                                    value=ProyectosLeyState.edit_ubicacion_url,
                                    on_change=ProyectosLeyState.set_edit_ubicacion_url,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm"
                                    ),
                                ),
                            ),
                            rx.el.div(
                                rx.el.label(
                                    "Texto de ubicación",
                                    class_name="text-xs font-semibold text-slate-700",
                                ),
                                rx.el.input(
                                    value=ProyectosLeyState.edit_ubicacion_texto,
                                    on_change=ProyectosLeyState.set_edit_ubicacion_texto,
                                    class_name=(
                                        "viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm"
                                    ),
                                ),
                            ),
                            class_name="grid grid-cols-1 gap-3 sm:grid-cols-2",
                        ),
                        rx.el.div(
                            rx.el.label(
                                rx.el.input(
                                    type="checkbox",
                                    checked=ProyectosLeyState.edit_vigente,
                                    on_change=ProyectosLeyState.set_edit_vigente,
                                    class_name="h-4 w-4 accent-[#00293F]",
                                ),
                                rx.el.span(
                                    "Proyecto vigente",
                                    class_name="text-xs font-semibold text-[#00293F]",
                                ),
                                class_name="inline-flex items-center gap-2 cursor-pointer",
                            ),
                            rx.el.label(
                                rx.el.input(
                                    type="checkbox",
                                    checked=ProyectosLeyState.edit_producto_final,
                                    on_change=ProyectosLeyState.set_edit_producto_final,
                                    class_name="h-4 w-4 accent-[#00293F]",
                                ),
                                rx.el.span(
                                    "Incluir en producto final",
                                    class_name="text-xs font-semibold text-[#00293F]",
                                ),
                                class_name="inline-flex items-center gap-2 cursor-pointer",
                            ),
                            class_name="flex flex-wrap items-center gap-5",
                        ),
                        # Editor de highlights
                        rx.el.section(
                            rx.el.div(
                                rx.el.h3(
                                    "Highlights ejecutivos",
                                    class_name="text-sm font-bold text-[#00293F]",
                                ),
                                rx.el.button(
                                    "+ Agregar idea",
                                    type="button",
                                    on_click=ProyectosLeyState.agregar_idea_highlight,
                                    class_name=(
                                        "rounded-full border border-[#00293F]/25 bg-[#EDF5FA] "
                                        "px-3 py-1 text-xs font-semibold text-[#00293F] "
                                        "hover:bg-[#DFEEF7] cursor-pointer"
                                    ),
                                ),
                                class_name="flex items-center justify-between gap-2",
                            ),
                            rx.el.textarea(
                                placeholder="Resumen ejecutivo o párrafo narrativo…",
                                value=ProyectosLeyState.edit_highlights_contexto,
                                on_change=ProyectosLeyState.set_edit_highlights_contexto,
                                rows="3",
                                class_name="viable-input mt-2 w-full rounded-xl px-3 py-2 text-sm",
                            ),
                            rx.el.div(
                                rx.foreach(
                                    ProyectosLeyState.edit_highlights_ideas,
                                    _item_idea_highlight,
                                ),
                                class_name="mt-3 space-y-2.5",
                            ),
                            class_name="border-t border-slate-100 pt-4",
                        ),
                        # Historial legislativo
                        rx.el.section(
                            rx.el.h3(
                                "Historial legislativo",
                                class_name="text-sm font-bold text-[#00293F]",
                            ),
                            rx.cond(
                                ProyectosLeyState.detalle_historial.length() > 0,  # type: ignore[attr-defined]
                                rx.el.div(
                                    rx.foreach(
                                        ProyectosLeyState.detalle_historial, _item_historial
                                    ),
                                    class_name="mt-2.5 space-y-2",
                                ),
                                rx.el.p(
                                    "Aún no hay movimientos registrados en el historial.",
                                    class_name="mt-2 text-xs text-slate-500",
                                ),
                            ),
                            class_name="border-t border-slate-100 pt-4",
                        ),
                        # Relaciones normativas
                        rx.el.section(
                            rx.el.h3(
                                "Relaciones normativas",
                                class_name="text-sm font-bold text-[#00293F]",
                            ),
                            rx.cond(
                                ProyectosLeyState.detalle_relaciones.length() > 0,  # type: ignore[attr-defined]
                                rx.el.div(
                                    rx.foreach(
                                        ProyectosLeyState.detalle_relaciones, _item_relacion
                                    ),
                                    class_name="mt-2.5 space-y-2",
                                ),
                                rx.el.p(
                                    "Sin relaciones normativas vinculadas todavía.",
                                    class_name="mt-2 text-xs text-slate-500",
                                ),
                            ),
                            rx.el.div(
                                rx.el.p(
                                    "Agregar relación manual",
                                    class_name="text-xs font-bold text-[#00293F]",
                                ),
                                rx.el.div(
                                    rx.el.select(
                                        *[
                                            rx.el.option(et, value=cl)
                                            for cl, et in ETIQUETAS_TIPO_RELACION.items()
                                        ],
                                        value=ProyectosLeyState.nueva_rel_tipo,
                                        on_change=ProyectosLeyState.set_nueva_rel_tipo,
                                        class_name=(
                                            "viable-input min-h-9 rounded-xl px-2.5 text-xs "
                                            "bg-white"
                                        ),
                                    ),
                                    rx.el.input(
                                        type="text",
                                        placeholder="Norma destino (ej. Ley 142 de 1994)",
                                        value=ProyectosLeyState.nueva_rel_destino,
                                        on_change=ProyectosLeyState.set_nueva_rel_destino,
                                        class_name=(
                                            "viable-input flex-1 min-h-9 rounded-xl px-3 text-xs"
                                        ),
                                    ),
                                    class_name="mt-2 flex flex-wrap gap-2",
                                ),
                                rx.el.input(
                                    type="text",
                                    placeholder="Detalle opcional (artículo o tema)",
                                    value=ProyectosLeyState.nueva_rel_detalle,
                                    on_change=ProyectosLeyState.set_nueva_rel_detalle,
                                    class_name=(
                                        "viable-input mt-2 w-full min-h-9 rounded-xl px-3 text-xs"
                                    ),
                                ),
                                rx.el.textarea(
                                    placeholder="Cita textual obligatoria (evidencia)…",
                                    value=ProyectosLeyState.nueva_rel_evidencia,
                                    on_change=ProyectosLeyState.set_nueva_rel_evidencia,
                                    rows="2",
                                    class_name=(
                                        "viable-input mt-2 w-full rounded-xl px-3 py-2 text-xs"
                                    ),
                                ),
                                rx.el.button(
                                    contenido_boton_carga(
                                        ProyectosLeyState.accion_en_curso == "rel_crear",
                                        "Agregar relación",
                                        "Agregando…",
                                        size=13,
                                    ),
                                    type="button",
                                    disabled=ocupado,
                                    on_click=ProyectosLeyState.crear_relacion,
                                    class_name=(
                                        "mt-2 rounded-full bg-[#00293F] px-4 py-1.5 text-xs "
                                        "font-bold text-white hover:bg-[#003A59] "
                                        "cursor-pointer disabled:opacity-60"
                                    ),
                                ),
                                class_name="mt-3 rounded-xl border border-[#D8E2EA] bg-white p-3",
                            ),
                            class_name="border-t border-slate-100 pt-4",
                        ),
                        class_name="flex-1 space-y-4 overflow-y-auto p-5",
                    ),
                ),
                # Barra inferior de acciones
                rx.el.div(
                    rx.el.button(
                        contenido_boton_carga(
                            ProyectosLeyState.accion_en_curso == "guardar",
                            "Guardar cambios",
                            "Guardando…",
                            icono_normal="save",
                            size=14,
                        ),
                        type="button",
                        disabled=ocupado,
                        on_click=ProyectosLeyState.guardar_cambios,
                        class_name=(
                            "min-h-10 rounded-full bg-[#00293F] px-4 text-xs font-bold "
                            "text-white hover:bg-[#003A59] cursor-pointer disabled:opacity-60"
                        ),
                    ),
                    rx.el.button(
                        contenido_boton_carga(
                            ProyectosLeyState.accion_en_curso == "aprobar",
                            "Aprobar",
                            "Aprobando…",
                            icono_normal="check",
                            size=14,
                        ),
                        type="button",
                        disabled=ocupado,
                        on_click=ProyectosLeyState.aprobar_proyecto,
                        class_name=(
                            "min-h-10 rounded-full bg-[#FF7D05] px-4 text-xs font-bold "
                            "text-[#00293F] hover:bg-[#e86f00] cursor-pointer disabled:opacity-60"
                        ),
                    ),
                    rx.el.button(
                        contenido_boton_carga(
                            ProyectosLeyState.accion_en_curso == "devolver",
                            "Devolver",
                            "Devolviendo…",
                            size=14,
                        ),
                        type="button",
                        disabled=ocupado,
                        on_click=ProyectosLeyState.devolver_proyecto,
                        class_name=(
                            "min-h-10 rounded-full border border-[#D8E2EA] bg-white "
                            "px-3.5 text-xs font-semibold text-[#00293F] hover:bg-[#EAF3F8] "
                            "cursor-pointer disabled:opacity-60"
                        ),
                    ),
                    rx.el.button(
                        contenido_boton_carga(
                            ProyectosLeyState.accion_en_curso == "rechazar",
                            "Rechazar",
                            "Rechazando…",
                            size=14,
                        ),
                        type="button",
                        disabled=ocupado,
                        on_click=ProyectosLeyState.rechazar_proyecto,
                        class_name=(
                            "min-h-10 rounded-full border border-red-200 bg-[#FEF3F2] "
                            "px-3.5 text-xs font-semibold text-[#B42318] hover:bg-red-100 "
                            "cursor-pointer disabled:opacity-60"
                        ),
                    ),
                    rx.el.button(
                        contenido_boton_carga(
                            ProyectosLeyState.accion_en_curso == "reanalizar",
                            "Re-analizar con IA",
                            "Analizando…",
                            icono_normal="sparkles",
                            size=14,
                        ),
                        type="button",
                        disabled=ocupado,
                        on_click=ProyectosLeyState.reanalizar_con_ia,
                        class_name=(
                            "ml-auto min-h-10 rounded-full border border-[#0F4C6E]/30 "
                            "bg-[#EAF3F8] px-3.5 text-xs font-semibold text-[#00293F] "
                            "hover:bg-[#DFEEF7] cursor-pointer disabled:opacity-60"
                        ),
                    ),
                    class_name=(
                        "flex flex-wrap items-center gap-2 border-t border-[#D8E2EA] "
                        "bg-[#F9FCFE] p-4"
                    ),
                ),
                class_name=(
                    "fixed inset-y-0 right-0 z-50 flex w-full max-w-2xl flex-col "
                    "bg-white shadow-2xl border-l border-[#D8E2EA]"
                ),
            ),
            class_name="relative z-50",
        ),
        rx.fragment(),
    )


def _modal_nuevo_proyecto() -> rx.Component:
    """Modal para crear un proyecto de ley de forma manual."""
    creando = ProyectosLeyState.accion_en_curso == "crear"
    return rx.cond(
        ProyectosLeyState.modal_nuevo_abierto,
        rx.el.div(
            rx.el.div(
                on_click=ProyectosLeyState.cerrar_modal_nuevo,
                class_name="fixed inset-0 z-50 bg-[#001B2B]/50 backdrop-blur-[1px]",
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.div(
                        rx.el.h2(
                            "Nuevo proyecto de ley",
                            class_name="text-lg font-bold text-[#00293F]",
                        ),
                        rx.el.p(
                            "Registra una iniciativa legislativa en el inventario vivo.",
                            class_name="text-xs text-slate-600",
                        ),
                    ),
                    rx.el.button(
                        rx.icon(  # type: ignore[operator]
                            "x",
                            size=18,
                            custom_attrs={"aria-hidden": "true"},
                        ),
                        type="button",
                        on_click=ProyectosLeyState.cerrar_modal_nuevo,
                        class_name=(
                            "inline-flex h-8 w-8 items-center justify-center rounded-full "
                            "border border-[#D8E2EA] text-[#00293F] hover:bg-[#EAF3F8] "
                            "cursor-pointer"
                        ),
                    ),
                    class_name=(
                        "flex items-start justify-between gap-3 border-b "
                        "border-[#D8E2EA] p-5"
                    ),
                ),
                rx.el.div(
                    rx.el.div(
                        rx.el.div(
                            rx.el.label(
                                "N.° Cámara", class_name="text-xs font-semibold text-slate-700"
                            ),
                            rx.el.input(
                                placeholder="Ej. 123/2026C",
                                value=ProyectosLeyState.nuevo_numero_camara,
                                on_change=ProyectosLeyState.set_nuevo_numero_camara,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                    "font-mono text-sm"
                                ),
                            ),
                        ),
                        rx.el.div(
                            rx.el.label(
                                "N.° Senado", class_name="text-xs font-semibold text-slate-700"
                            ),
                            rx.el.input(
                                placeholder="Ej. 045/2026S",
                                value=ProyectosLeyState.nuevo_numero_senado,
                                on_change=ProyectosLeyState.set_nuevo_numero_senado,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                    "font-mono text-sm"
                                ),
                            ),
                        ),
                        class_name="grid grid-cols-1 gap-3 sm:grid-cols-2",
                    ),
                    rx.el.div(
                        rx.el.div(
                            rx.el.label(
                                "Tipo de ley", class_name="text-xs font-semibold text-slate-700"
                            ),
                            rx.el.select(
                                *[
                                    rx.el.option(et, value=cl)
                                    for cl, et in ETIQUETAS_TIPO_LEY.items()
                                ],
                                value=ProyectosLeyState.nuevo_tipo_ley,
                                on_change=ProyectosLeyState.set_nuevo_tipo_ley,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                    "text-sm bg-white"
                                ),
                            ),
                        ),
                        rx.el.div(
                            rx.el.label(
                                "Servicio", class_name="text-xs font-semibold text-slate-700"
                            ),
                            rx.el.select(
                                *[
                                    rx.el.option(et, value=cl)
                                    for cl, et in ETIQUETAS_SERVICIO.items()
                                ],
                                value=ProyectosLeyState.nuevo_servicio,
                                on_change=ProyectosLeyState.set_nuevo_servicio,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                    "text-sm bg-white"
                                ),
                            ),
                        ),
                        class_name="grid grid-cols-1 gap-3 sm:grid-cols-2",
                    ),
                    rx.el.div(
                        rx.el.label("Tema", class_name="text-xs font-semibold text-slate-700"),
                        rx.el.input(
                            placeholder="Título corto o tema principal…",
                            value=ProyectosLeyState.nuevo_tema,
                            on_change=ProyectosLeyState.set_nuevo_tema,
                            class_name="viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm",
                        ),
                    ),
                    rx.el.div(
                        rx.el.div(
                            rx.el.label(
                                "Estado inicial", class_name="text-xs font-semibold text-slate-700"
                            ),
                            rx.el.select(
                                *[
                                    rx.el.option(et, value=cl)
                                    for cl, et in ETIQUETAS_ESTADO_LEGISLATIVO.items()
                                ],
                                value=ProyectosLeyState.nuevo_estado,
                                on_change=ProyectosLeyState.set_nuevo_estado,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                    "text-sm bg-white"
                                ),
                            ),
                        ),
                        rx.el.div(
                            rx.el.label(
                                "Fecha actualización CR",
                                class_name="text-xs font-semibold text-slate-700",
                            ),
                            rx.el.input(
                                type="date",
                                value=ProyectosLeyState.nuevo_fecha_actualizacion,
                                on_change=ProyectosLeyState.set_nuevo_fecha_actualizacion,
                                class_name=(
                                    "viable-input mt-1 w-full min-h-10 rounded-xl px-3 "
                                    "font-mono text-sm"
                                ),
                            ),
                        ),
                        class_name="grid grid-cols-1 gap-3 sm:grid-cols-2",
                    ),
                    rx.el.div(
                        rx.el.label(
                            "URL de ubicación", class_name="text-xs font-semibold text-slate-700"
                        ),
                        rx.el.input(
                            type="url",
                            placeholder="https://…",
                            value=ProyectosLeyState.nuevo_ubicacion_url,
                            on_change=ProyectosLeyState.set_nuevo_ubicacion_url,
                            class_name="viable-input mt-1 w-full min-h-10 rounded-xl px-3 text-sm",
                        ),
                    ),
                    rx.el.div(
                        rx.el.label(
                            "Objeto oficial", class_name="text-xs font-semibold text-slate-700"
                        ),
                        rx.el.textarea(
                            placeholder="Por medio del cual se…",
                            value=ProyectosLeyState.nuevo_objeto,
                            on_change=ProyectosLeyState.set_nuevo_objeto,
                            rows="3",
                            class_name="viable-input mt-1 w-full rounded-xl px-3 py-2 text-sm",
                        ),
                    ),
                    class_name="space-y-3 p-5 max-h-[65vh] overflow-y-auto",
                ),
                rx.el.div(
                    rx.el.button(
                        "Cancelar",
                        type="button",
                        on_click=ProyectosLeyState.cerrar_modal_nuevo,
                        class_name=(
                            "min-h-10 rounded-full border border-[#D8E2EA] bg-white "
                            "px-4 text-xs font-semibold text-[#00293F] hover:bg-[#EAF3F8] "
                            "cursor-pointer"
                        ),
                    ),
                    rx.el.button(
                        contenido_boton_carga(
                            creando,
                            "Crear proyecto",
                            "Creando…",
                            icono_normal="plus",
                            size=14,
                        ),
                        type="button",
                        disabled=creando,
                        on_click=ProyectosLeyState.crear_proyecto_nuevo,
                        class_name=(
                            "min-h-10 rounded-full bg-[#FF7D05] px-5 text-xs font-bold "
                            "text-[#00293F] hover:bg-[#e86f00] cursor-pointer disabled:opacity-60"
                        ),
                    ),
                    class_name=(
                        "flex items-center justify-end gap-2 border-t border-[#D8E2EA] "
                        "bg-[#F9FCFE] p-4"
                    ),
                ),
                class_name=(
                    "fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-xl -translate-x-1/2 "
                    "-translate-y-1/2 overflow-hidden rounded-2xl border border-[#D8E2EA] "
                    "bg-white shadow-2xl"
                ),
            ),
            class_name="relative z-50",
        ),
        rx.fragment(),
    )


def pagina_proyectos_ley() -> rx.Component:
    """Página principal de Proyectos de Ley (/proyectos-ley)."""
    alerta_error = rx.cond(
        ProyectosLeyState.error_msg != "",
        rx.el.div(
            rx.el.p(ProyectosLeyState.error_msg, class_name="text-sm text-[#B42318]"),
            class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )

    cuerpo = rx.cond(
        ProyectosLeyState.cargando,
        rx.el.div(
            spinner_carga(size=24, class_name="text-[#00293F]"),
            rx.el.p(
                "Cargando inventario legislativo…",
                class_name="mt-2 text-sm text-slate-600",
            ),
            class_name=(
                "flex flex-col items-center justify-center rounded-2xl border "
                "border-[#D8E2EA] bg-white p-12"
            ),
        ),
        rx.cond(
            ProyectosLeyState.vista_activa == "tabla",
            _vista_tabla(),
            _vista_kanban(),
        ),
    )

    contenido = rx.el.div(
        _hero_banner(),
        alerta_error,
        _barra_filtros(),
        cuerpo,
        _drawer_detalle(),
        _modal_nuevo_proyecto(),
        class_name="space-y-5",
    )
    return platform_shell(contenido, pagina_activa="proyectos_ley")
