"""Bandeja de documentos descartados y restauración (T051, DESIGN.md §5)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.shell import platform_shell
from normativo_web.estado.descartados import DescartadosState
from normativo_web.estilos import ETIQUETAS_ENTIDAD_EMISORA

_CATEGORIAS_DESCARTE: list[tuple[str, str]] = [
    ("giro_pago", "Giro / pago"),
    ("administrativo_entidad", "Administrativo entidad"),
    ("informativo", "Informativo"),
    ("fuera_de_alcance", "Fuera de alcance"),
    ("otro", "Otro"),
]


def _etiqueta_entidad(valor: rx.Var[str]) -> rx.Component:
    return rx.match(
        valor,
        *[
            (clave, rx.el.span(etiqueta))
            for clave, etiqueta in ETIQUETAS_ENTIDAD_EMISORA.items()
        ],
        rx.el.span(valor),
    )


def _badge_categoria_descarte(categoria: rx.Var[str]) -> rx.Component:
    base = (
        "inline-flex items-center rounded-full border px-2.5 py-0.5 "
        "text-xs font-semibold whitespace-nowrap"
    )
    return rx.match(
        categoria,
        (
            "giro_pago",
            rx.el.span(
                "Giro / pago",
                class_name=f"{base} bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30",
            ),
        ),
        (
            "administrativo_entidad",
            rx.el.span(
                "Administrativo entidad",
                class_name=f"{base} bg-slate-100 text-slate-700 border-slate-300",
            ),
        ),
        (
            "informativo",
            rx.el.span(
                "Informativo",
                class_name=f"{base} bg-sky-50 text-sky-900 border-sky-200",
            ),
        ),
        (
            "fuera_de_alcance",
            rx.el.span(
                "Fuera de alcance",
                class_name=f"{base} bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40",
            ),
        ),
        (
            "otro",
            rx.el.span(
                "Otro",
                class_name=f"{base} bg-slate-100 text-slate-700 border-slate-300",
            ),
        ),
        rx.el.span(
            categoria,
            class_name=f"{base} bg-slate-100 text-slate-700 border-slate-300",
        ),
    )


_TH_CLS = (
    "px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-white"
)


def _tarjeta_conteo(etiqueta: str, valor: rx.Var[int] | int) -> rx.Component:
    return rx.el.div(
        rx.el.p(
            etiqueta,
            class_name="text-xs font-semibold uppercase tracking-wider text-slate-600",
        ),
        rx.el.p(
            valor,
            class_name="mt-1 font-mono text-2xl font-bold text-[#00293F]",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-4 shadow-xs",
    )


def _fila_descartado(item: dict[str, Any]) -> rx.Component:
    doc_id = item["id"]
    return rx.el.tr(
        rx.el.td(
            rx.el.div(
                rx.el.p(
                    item["numero"],
                    class_name="font-mono text-xs font-bold text-[#00293F]",
                ),
                rx.el.p(
                    _etiqueta_entidad(item["entidad_emisora"]),
                    class_name="mt-0.5 text-xs text-slate-600",
                ),
            ),
            class_name="whitespace-nowrap px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.div(
                rx.el.p(
                    item["epigrafe"],
                    class_name="line-clamp-2 max-w-sm text-sm text-[#00293F]",
                ),
                rx.el.div(
                    rx.el.span(
                        item["fecha_publicacion"],
                        class_name="font-mono text-[11px] text-slate-500",
                    ),
                    rx.cond(
                        item["url_ubicacion"] != "",
                        rx.el.a(
                            "Ver fuente",
                            href=item["url_ubicacion"],
                            target="_blank",
                            rel="noopener noreferrer",
                            class_name="text-xs font-semibold text-[#B85000] hover:underline",
                        ),
                        rx.fragment(),
                    ),
                    class_name="mt-1 flex items-center gap-3",
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            _badge_categoria_descarte(item["descarte_categoria"]),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.p(
                item["descarte_motivo"],
                class_name="max-w-xs text-xs text-slate-700 leading-relaxed",
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.button(
                rx.cond(
                    DescartadosState.restaurando_id == doc_id,
                    "Restaurando...",
                    "Restaurar a revisión",
                ),
                type="button",
                on_click=lambda: DescartadosState.restaurar(doc_id),
                disabled=DescartadosState.restaurando_id == doc_id,
                class_name=(
                    "min-h-9 rounded-full bg-[#FF7D05] px-3.5 py-1.5 text-xs "
                    "font-bold text-[#00293F] hover:bg-[#E86F00] "
                    "disabled:opacity-60 whitespace-nowrap cursor-pointer"
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE] transition-colors",
    )


def pagina_descartados() -> rx.Component:
    """Vista auditada de documentos descartados (/descartados)."""
    alertas = rx.el.div(
        rx.cond(
            DescartadosState.error_msg != "",
            rx.el.div(
                rx.el.p(DescartadosState.error_msg, class_name="text-sm text-[#B42318]"),
                class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
                custom_attrs={"role": "alert"},
            ),
            rx.fragment(),
        ),
        rx.cond(
            DescartadosState.mensaje_exito != "",
            rx.el.div(
                rx.el.div(
                    rx.el.p(
                        DescartadosState.mensaje_exito,
                        class_name="text-sm font-semibold text-emerald-900",
                    ),
                    rx.cond(
                        DescartadosState.aviso_ia != "",
                        rx.el.p(
                            DescartadosState.aviso_ia,
                            class_name="mt-1 text-xs text-[#7A3500]",
                        ),
                        rx.fragment(),
                    ),
                    class_name="min-w-0",
                ),
                rx.cond(
                    DescartadosState.ultimo_restaurado_id != "",
                    rx.el.a(
                        "Abrir documento restaurado",
                        href=f"/documentos/{DescartadosState.ultimo_restaurado_id}",
                        class_name=(
                            "inline-flex min-h-9 items-center rounded-full bg-[#00293F] "
                            "px-4 py-1.5 text-xs font-semibold text-white "
                            "hover:bg-[#003A59] whitespace-nowrap"
                        ),
                    ),
                    rx.fragment(),
                ),
                class_name=(
                    "flex flex-wrap items-center justify-between gap-3 "
                    "rounded-2xl border border-emerald-200 bg-emerald-50 p-4"
                ),
            ),
            rx.fragment(),
        ),
        class_name="space-y-3",
    )

    filtros = rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    "Categoría de descarte",
                    html_for="desc-filtro-categoria",
                    class_name=(
                        "block text-xs font-semibold uppercase tracking-wider "
                        "text-slate-600"
                    ),
                ),
                rx.el.select(
                    rx.el.option("Todas las categorías", value="todas"),
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in _CATEGORIAS_DESCARTE
                    ],
                    id="desc-filtro-categoria",
                    value=DescartadosState.filtro_categoria,
                    on_change=DescartadosState.set_filtro_categoria,
                    class_name="viable-input mt-1 w-full bg-white px-3 text-sm",
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Búsqueda",
                    html_for="desc-filtro-busqueda",
                    class_name=(
                        "block text-xs font-semibold uppercase tracking-wider "
                        "text-slate-600"
                    ),
                ),
                rx.el.input(
                    id="desc-filtro-busqueda",
                    type="search",
                    value=DescartadosState.filtro_busqueda,
                    on_change=DescartadosState.set_filtro_busqueda,
                    placeholder="Número, epígrafe o motivo...",
                    class_name="viable-input mt-1 w-full px-3",
                ),
            ),
            class_name="grid grid-cols-1 gap-3 md:grid-cols-2",
        ),
        rx.el.div(
            rx.el.p(
                "Total descartados: ",
                rx.el.strong(DescartadosState.total, class_name="font-mono text-[#00293F]"),
                class_name="text-xs text-slate-600",
            ),
            rx.el.div(
                rx.el.button(
                    "Limpiar",
                    type="button",
                    on_click=DescartadosState.limpiar_filtros,
                    class_name=(
                        "min-h-10 rounded-full border border-slate-300 bg-white "
                        "px-4 py-2 text-xs font-semibold text-slate-700 "
                        "hover:bg-slate-50 cursor-pointer"
                    ),
                ),
                rx.el.button(
                    "Aplicar",
                    type="button",
                    on_click=DescartadosState.aplicar_filtros,
                    class_name=(
                        "min-h-10 rounded-full bg-[#FF7D05] px-5 py-2 text-xs "
                        "font-bold text-[#00293F] hover:bg-[#E86F00] cursor-pointer"
                    ),
                ),
                class_name="flex items-center gap-2",
            ),
            class_name=(
                "mt-4 flex flex-wrap items-center justify-between gap-3 "
                "border-t border-slate-100 pt-4"
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    tabla = rx.el.section(
        rx.cond(
            DescartadosState.items.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th("Norma", scope="col", class_name=_TH_CLS),
                            rx.el.th("Epígrafe / Fuente", scope="col", class_name=_TH_CLS),
                            rx.el.th("Categoría", scope="col", class_name=_TH_CLS),
                            rx.el.th("Motivo de descarte (IA)", scope="col", class_name=_TH_CLS),
                            rx.el.th("Acción", scope="col", class_name=_TH_CLS),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(rx.foreach(DescartadosState.items, _fila_descartado)),
                    class_name="w-full text-sm",
                ),
                class_name="overflow-x-auto rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
            ),
            rx.el.div(
                rx.el.p(
                    "No hay documentos descartados para los filtros actuales.",
                    class_name="text-sm font-semibold text-[#00293F]",
                ),
                class_name=(
                    "rounded-2xl border border-dashed border-[#D8E2EA] "
                    "bg-[#F9FCFE] p-10 text-center"
                ),
            ),
        ),
        rx.el.div(
            rx.el.span(
                "Página ",
                rx.el.strong(DescartadosState.pagina, class_name="font-mono"),
                " de ",
                rx.el.strong(DescartadosState.total_paginas, class_name="font-mono"),
                class_name="text-xs text-slate-600",
            ),
            rx.el.div(
                rx.el.button(
                    "Anterior",
                    type="button",
                    on_click=DescartadosState.pagina_anterior,
                    disabled=DescartadosState.pagina <= 1,
                    class_name=(
                        "min-h-10 rounded-full border border-slate-300 bg-white "
                        "px-4 py-1.5 text-xs font-semibold text-[#00293F] "
                        "hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
                    ),
                ),
                rx.el.button(
                    "Siguiente",
                    type="button",
                    on_click=DescartadosState.pagina_siguiente,
                    disabled=DescartadosState.pagina >= DescartadosState.total_paginas,
                    class_name=(
                        "min-h-10 rounded-full bg-[#00293F] px-4 py-1.5 text-xs "
                        "font-semibold text-white hover:bg-[#003A59] "
                        "disabled:opacity-50 cursor-pointer"
                    ),
                ),
                class_name="flex items-center gap-2",
            ),
            class_name="mt-4 flex flex-wrap items-center justify-between gap-3",
        ),
    )

    contenido = rx.el.div(
        rx.el.div(
            rx.el.p(
                "Auditoría de triage",
                class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
            ),
            rx.el.h1(
                "Documentos descartados",
                class_name="viable-page-title mt-1 font-serif font-semibold text-[#00293F]",
            ),
            rx.el.p(
                (
                    "Nunca se borran documentos. Puedes auditar el motivo "
                    "y restaurar cualquier registro a revisión."
                ),
                class_name="mt-1 text-sm text-slate-600",
            ),
        ),
        rx.el.div(
            _tarjeta_conteo("Giro / pago", DescartadosState.conteo_giro_pago),
            _tarjeta_conteo("Administrativo", DescartadosState.conteo_administrativo),
            _tarjeta_conteo("Informativo", DescartadosState.conteo_informativo),
            _tarjeta_conteo("Fuera de alcance", DescartadosState.conteo_fuera_alcance),
            _tarjeta_conteo("Otro", DescartadosState.conteo_otro),
            class_name="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5",
        ),
        alertas,
        filtros,
        tabla,
        class_name="space-y-5",
    )
    return platform_shell(contenido, pagina_activa="descartados")
