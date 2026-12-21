"""Vistas reutilizables de consulta, bandeja operativa y ficha lateral rápida (T047)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.badges import (
    badge_consulta_plazo,
    badge_efecto,
    badge_estado_documento,
    badge_relevancia,
)
from normativo_web.componentes.shell import platform_shell
from normativo_web.estado.documentos import DocumentosState
from normativo_web.estilos import (
    ETIQUETAS_ACTIVIDAD,
    ETIQUETAS_EFECTO,
    ETIQUETAS_ENTIDAD_EMISORA,
    ETIQUETAS_ESTADO_DOCUMENTO,
    ETIQUETAS_SERVICIO,
)

_PESTANAS_BANDEJA: list[tuple[str, str]] = [
    ("todos", "Todos"),
    ("energia", "Energía"),
    ("gas", "Gas"),
    ("proyectos_bandeja", "Proyectos"),
    ("actos_particulares", "Actos Administrativos Particular"),
]


def _etiqueta_var(valor: rx.Var[str], mapa: dict[str, str]) -> rx.Component:
    return rx.match(
        valor,
        *[(clave, rx.el.span(etiqueta)) for clave, etiqueta in mapa.items()],
        rx.el.span(valor),
    )


def _boton_pestana_bandeja(clave: str, etiqueta: str) -> rx.Component:
    activa = DocumentosState.pestana_bandeja == clave
    return rx.el.button(
        etiqueta,
        type="button",
        on_click=lambda: DocumentosState.cambiar_pestana_bandeja(clave),
        class_name=rx.cond(
            activa,
            (
                "rounded-full bg-[#00293F] px-3.5 py-2 text-xs font-semibold "
                "text-white whitespace-nowrap cursor-pointer"
            ),
            (
                "rounded-full px-3.5 py-2 text-xs font-semibold text-[#00293F] "
                "hover:bg-[#EDF5FA] whitespace-nowrap cursor-pointer"
            ),
        ),
    )


def _barra_pestanas_bandeja() -> rx.Component:
    return rx.el.div(
        rx.el.div(
            *[_boton_pestana_bandeja(clave, etiqueta) for clave, etiqueta in _PESTANAS_BANDEJA],
            class_name="flex flex-wrap items-center gap-1",
        ),
        class_name=(
            "inline-flex flex-wrap rounded-2xl border border-[#D8E2EA] "
            "bg-[#F9FCFE] p-1"
        ),
    )


def _barra_filtros() -> rx.Component:
    select_cls = "viable-input mt-1 w-full bg-white px-3 text-sm"
    label_cls = "block text-xs font-semibold uppercase tracking-wider text-slate-600"
    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.label("Búsqueda", html_for="filtro-busqueda", class_name=label_cls),
                rx.el.input(
                    id="filtro-busqueda",
                    type="search",
                    value=DocumentosState.filtro_busqueda,
                    on_change=DocumentosState.set_filtro_busqueda,
                    placeholder="Título, objeto o número...",
                    class_name="viable-input mt-1 w-full px-3",
                ),
            ),
            rx.el.div(
                rx.el.label("Entidad", html_for="filtro-entidad", class_name=label_cls),
                rx.el.select(
                    rx.el.option("Todas", value=""),
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in ETIQUETAS_ENTIDAD_EMISORA.items()
                    ],
                    id="filtro-entidad",
                    value=DocumentosState.filtro_entidad,
                    on_change=DocumentosState.set_filtro_entidad,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label("Servicio", html_for="filtro-servicio", class_name=label_cls),
                rx.el.select(
                    rx.el.option("Todos", value=""),
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in ETIQUETAS_SERVICIO.items()
                    ],
                    id="filtro-servicio",
                    value=DocumentosState.filtro_servicio,
                    on_change=DocumentosState.set_filtro_servicio,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label("Actividad", html_for="filtro-actividad", class_name=label_cls),
                rx.el.select(
                    rx.el.option("Todas", value=""),
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in ETIQUETAS_ACTIVIDAD.items()
                    ],
                    id="filtro-actividad",
                    value=DocumentosState.filtro_actividad,
                    on_change=DocumentosState.set_filtro_actividad,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label("Efecto", html_for="filtro-efecto", class_name=label_cls),
                rx.el.select(
                    rx.el.option("Todos", value=""),
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in ETIQUETAS_EFECTO.items()
                    ],
                    id="filtro-efecto",
                    value=DocumentosState.filtro_efecto,
                    on_change=DocumentosState.set_filtro_efecto,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label("Estado", html_for="filtro-estado", class_name=label_cls),
                rx.el.select(
                    rx.el.option("Todos", value=""),
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in ETIQUETAS_ESTADO_DOCUMENTO.items()
                    ],
                    id="filtro-estado",
                    value=DocumentosState.filtro_estado,
                    on_change=DocumentosState.set_filtro_estado,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label("Corte (YYYY-MM)", html_for="filtro-corte", class_name=label_cls),
                rx.el.input(
                    id="filtro-corte",
                    type="text",
                    value=DocumentosState.filtro_corte_mes,
                    on_change=DocumentosState.set_filtro_corte_mes,
                    placeholder="2026-12",
                    class_name="viable-input mt-1 w-full px-3 font-mono",
                ),
            ),
            rx.el.div(
                rx.el.label("Orden", html_for="filtro-orden", class_name=label_cls),
                rx.el.select(
                    rx.el.option("Publicación (reciente)", value="fecha_publicacion_desc"),
                    rx.el.option("Publicación (antigua)", value="fecha_publicacion_asc"),
                    rx.el.option("Emisión (reciente)", value="fecha_emision_desc"),
                    rx.el.option("Número (A-Z)", value="numero_asc"),
                    rx.el.option("Entidad (A-Z)", value="entidad_asc"),
                    id="filtro-orden",
                    value=DocumentosState.orden,
                    on_change=DocumentosState.cambiar_orden,
                    class_name=select_cls,
                ),
            ),
            class_name="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4",
        ),
        rx.el.div(
            rx.el.p(
                "Total: ",
                rx.el.strong(DocumentosState.total, class_name="font-mono text-[#00293F]"),
                " registros",
                class_name="text-xs text-slate-600",
            ),
            rx.el.div(
                rx.el.button(
                    "Limpiar",
                    type="button",
                    on_click=DocumentosState.limpiar_filtros,
                    class_name=(
                        "min-h-11 rounded-full border border-slate-300 bg-white "
                        "px-4 py-2 text-xs font-semibold text-slate-700 "
                        "hover:bg-slate-50 cursor-pointer"
                    ),
                ),
                rx.el.button(
                    "Aplicar",
                    type="button",
                    on_click=DocumentosState.aplicar_filtros,
                    class_name=(
                        "min-h-11 rounded-full bg-[#FF7D05] px-5 py-2 text-xs "
                        "font-bold text-[#00293F] hover:bg-[#e86f00] cursor-pointer"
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


def _fila_documento(item: dict[str, Any]) -> rx.Component:
    doc_id = item["documento_id"]
    return rx.el.tr(
        rx.el.th(
            rx.el.button(
                item["numero"],
                type="button",
                on_click=lambda: DocumentosState.abrir_ficha(doc_id),
                class_name=(
                    "font-mono text-xs font-bold text-[#00293F] "
                    "hover:text-[#B85000] text-left cursor-pointer"
                ),
            ),
            scope="row",
            class_name="whitespace-nowrap px-4 py-3 text-left",
        ),
        rx.el.td(
            rx.el.div(
                rx.el.p(
                    item["titulo"],
                    class_name="line-clamp-2 max-w-xs text-sm font-medium text-[#00293F]",
                ),
                rx.el.p(
                    _etiqueta_var(item["entidad_emisora"], ETIQUETAS_ENTIDAD_EMISORA),
                    class_name="mt-0.5 text-xs text-slate-600",
                ),
            ),
            custom_attrs={"data-label": "Norma"},
            class_name="px-4 py-3",
        ),
        rx.el.td(
            _etiqueta_var(item["servicio"], ETIQUETAS_SERVICIO),
            custom_attrs={"data-label": "Servicio"},
            class_name="px-4 py-3 text-xs text-slate-700",
        ),
        rx.el.td(
            badge_efecto(item["efecto"]),
            custom_attrs={"data-label": "Efecto"},
            class_name="px-4 py-3",
        ),
        rx.el.td(
            rx.el.div(
                badge_estado_documento(item["estado"]),
                rx.cond(
                    item.get("fecha_limite_comentarios", ""),
                    rx.el.div(
                        badge_consulta_plazo(item.get("estado_consulta", "en_plazo")),
                        rx.el.span(
                            item.get("fecha_limite_comentarios", ""),
                            class_name="font-mono text-[11px] text-slate-600",
                        ),
                        class_name="mt-1 flex items-center gap-1.5",
                    ),
                    rx.fragment(),
                ),
                class_name="flex flex-col items-start",
            ),
            custom_attrs={"data-label": "Estado"},
            class_name="px-4 py-3",
        ),
        rx.el.td(
            rx.el.span(
                item["fecha_publicacion"],
                class_name="font-mono text-xs text-slate-700 whitespace-nowrap",
            ),
            custom_attrs={"data-label": "Publicación"},
            class_name="px-4 py-3",
        ),
        rx.el.td(
            rx.el.div(
                rx.el.button(
                    "Ficha",
                    type="button",
                    on_click=lambda: DocumentosState.abrir_ficha(doc_id),
                    class_name=(
                        "rounded-full border border-[#00293F]/20 bg-[#EDF5FA] "
                        "px-3 py-1 text-xs font-semibold text-[#00293F] "
                        "hover:bg-[#DFEEF7] cursor-pointer"
                    ),
                ),
                rx.el.a(
                    "Abrir",
                    href=f"/documentos/{doc_id}",
                    class_name=(
                        "rounded-full bg-[#00293F] px-3 py-1 text-xs font-semibold "
                        "text-white hover:bg-[#003A59] whitespace-nowrap"
                    ),
                ),
                class_name="flex items-center gap-1.5",
            ),
            custom_attrs={"data-label": "Acciones"},
            class_name="px-4 py-3",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE] transition-colors",
    )


def _tabla_documentos() -> rx.Component:
    return rx.el.section(
        rx.cond(
            DocumentosState.items.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th("Número", scope="col", class_name="px-4 py-3 text-left"),
                            rx.el.th("Norma", scope="col", class_name="px-4 py-3 text-left"),
                            rx.el.th("Servicio", scope="col", class_name="px-4 py-3 text-left"),
                            rx.el.th("Efecto", scope="col", class_name="px-4 py-3 text-left"),
                            rx.el.th(
                                "Estado / Plazo", scope="col", class_name="px-4 py-3 text-left"
                            ),
                            rx.el.th("Publicación", scope="col", class_name="px-4 py-3 text-left"),
                            rx.el.th("Acciones", scope="col", class_name="px-4 py-3 text-left"),
                        ),
                    ),
                    rx.el.tbody(rx.foreach(DocumentosState.items, _fila_documento)),
                    class_name="viable-responsive-table w-full text-sm",
                ),
                class_name="table-wrapper rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
            ),
            rx.el.div(
                rx.el.p(
                    "No se encontraron documentos con los filtros actuales.",
                    class_name="text-sm font-semibold text-[#00293F]",
                ),
                rx.el.p(
                    "Ajusta los filtros o limpia la búsqueda para ver más resultados.",
                    class_name="mt-1 text-xs text-slate-600",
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
                rx.el.strong(DocumentosState.pagina, class_name="font-mono"),
                " de ",
                rx.el.strong(DocumentosState.total_paginas, class_name="font-mono"),
                class_name="text-xs text-slate-600",
            ),
            rx.el.div(
                rx.el.button(
                    "Anterior",
                    type="button",
                    on_click=DocumentosState.pagina_anterior,
                    disabled=DocumentosState.pagina <= 1,
                    class_name=(
                        "min-h-10 rounded-full border border-slate-300 bg-white "
                        "px-4 py-1.5 text-xs font-semibold text-[#00293F] "
                        "hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
                    ),
                ),
                rx.el.button(
                    "Siguiente",
                    type="button",
                    on_click=DocumentosState.pagina_siguiente,
                    disabled=DocumentosState.pagina >= DocumentosState.total_paginas,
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


def _ficha_lateral() -> rx.Component:
    """Panel lateral rápido que preserva filtros y página al abrir/cerrar."""
    return rx.cond(
        DocumentosState.ficha_abierta,
        rx.el.div(
            rx.el.div(
                class_name="fixed inset-0 bg-[#001B2B]/50 backdrop-blur-[1px]",
                on_click=DocumentosState.cerrar_ficha,
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.aside(
                rx.el.div(
                    rx.el.div(
                        rx.el.p(
                            "Ficha rápida",
                            class_name=(
                                "text-[11px] font-semibold uppercase "
                                "tracking-[0.16em] text-[#FF7D05]"
                            ),
                        ),
                        rx.el.h2(
                            DocumentosState.ficha_registro.get("numero", "Documento"),
                            class_name="font-serif text-xl font-semibold text-white",
                        ),
                    ),
                    rx.el.button(
                        rx.icon(  # type: ignore[operator]
                            "x",
                            size=20,
                            custom_attrs={"aria-hidden": "true"},
                        ),
                        type="button",
                        on_click=DocumentosState.cerrar_ficha,
                        class_name=(
                            "inline-flex h-10 w-10 items-center justify-center "
                            "rounded-xl bg-white/10 text-white hover:bg-white/20 cursor-pointer"
                        ),
                        custom_attrs={"aria-label": "Cerrar ficha lateral"},
                    ),
                    class_name="flex items-start justify-between gap-3 bg-[#00293F] px-6 py-4",
                ),
                rx.el.div(
                    rx.el.div(
                        badge_estado_documento(
                            DocumentosState.ficha_documento.get("estado", "")
                        ),
                        badge_efecto(
                            DocumentosState.ficha_registro.get("efecto", "")
                        ),
                        badge_relevancia(
                            DocumentosState.ficha_registro.get("relevancia", "")
                        ),
                        class_name="flex flex-wrap items-center gap-2",
                    ),
                    rx.el.h3(
                        DocumentosState.ficha_registro.get("titulo", ""),
                        class_name="text-base font-bold text-[#00293F]",
                    ),
                    rx.el.div(
                        rx.el.p(
                            "Objeto",
                            class_name=(
                                "text-xs font-semibold uppercase "
                                "tracking-wider text-slate-600"
                            ),
                        ),
                        rx.el.p(
                            DocumentosState.ficha_registro.get("objeto", ""),
                            class_name="mt-1 text-sm text-slate-700 leading-relaxed",
                        ),
                        class_name="rounded-xl border border-[#D8E2EA] bg-[#F9FCFE] p-4",
                    ),
                    rx.el.div(
                        rx.el.div(
                            rx.el.span("Emisión", class_name="text-xs text-slate-500"),
                            rx.el.p(
                                DocumentosState.ficha_registro.get("fecha_emision", "—"),
                                class_name="font-mono text-xs font-semibold text-[#00293F]",
                            ),
                        ),
                        rx.el.div(
                            rx.el.span("Publicación", class_name="text-xs text-slate-500"),
                            rx.el.p(
                                DocumentosState.ficha_registro.get("fecha_publicacion", "—"),
                                class_name="font-mono text-xs font-semibold text-[#00293F]",
                            ),
                        ),
                        class_name="grid grid-cols-2 gap-3 rounded-xl border border-[#D8E2EA] p-4",
                    ),
                    class_name="flex-1 space-y-4 overflow-y-auto px-6 py-5",
                ),
                rx.el.div(
                    rx.el.div(
                        rx.el.button(
                            "Anterior",
                            type="button",
                            on_click=DocumentosState.navegar_ficha_anterior,
                            class_name=(
                                "min-h-10 rounded-full border border-slate-300 bg-white "
                                "px-3.5 py-1.5 text-xs font-semibold text-[#00293F] "
                                "hover:bg-slate-50 cursor-pointer"
                            ),
                        ),
                        rx.el.button(
                            "Siguiente",
                            type="button",
                            on_click=DocumentosState.navegar_ficha_siguiente,
                            class_name=(
                                "min-h-10 rounded-full border border-slate-300 bg-white "
                                "px-3.5 py-1.5 text-xs font-semibold text-[#00293F] "
                                "hover:bg-slate-50 cursor-pointer"
                            ),
                        ),
                        class_name="flex items-center gap-2",
                    ),
                    rx.el.a(
                        "Ver expediente completo",
                        href=f"/documentos/{DocumentosState.documento_seleccionado_id}",
                        class_name=(
                            "inline-flex min-h-10 items-center rounded-full bg-[#FF7D05] "
                            "px-4 py-1.5 text-xs font-bold text-[#00293F] "
                            "hover:bg-[#e86f00] whitespace-nowrap"
                        ),
                    ),
                    class_name=(
                        "flex flex-wrap items-center justify-between gap-2 "
                        "border-t border-slate-200 bg-white px-6 py-4"
                    ),
                ),
                class_name=(
                    "relative z-10 ml-auto flex h-full w-full max-w-lg "
                    "flex-col bg-white shadow-2xl"
                ),
            ),
            class_name="fixed inset-0 z-50 flex",
            custom_attrs={"role": "dialog", "aria-modal": "true"},
        ),
        rx.fragment(),
    )


def vista_documentos(
    titulo: str,
    subtitulo: str,
    pagina_activa: str,
    mostrar_pestanas_bandeja: bool = False,
) -> rx.Component:
    """Construye una vista de listado con filtros, tabla responsiva y ficha lateral."""
    alerta_error = rx.cond(
        DocumentosState.error_lista != "",
        rx.el.div(
            rx.el.p(DocumentosState.error_lista, class_name="text-sm text-[#B42318]"),
            class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )

    contenido = rx.el.div(
        rx.el.div(
            rx.el.p(
                "Control Normativo",
                class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
            ),
            rx.el.h1(
                titulo,
                class_name="viable-page-title mt-1 font-serif font-semibold text-[#00293F]",
            ),
            rx.el.p(subtitulo, class_name="mt-1 text-sm text-slate-600"),
        ),
        _barra_pestanas_bandeja() if mostrar_pestanas_bandeja else rx.fragment(),
        alerta_error,
        _barra_filtros(),
        _tabla_documentos(),
        _ficha_lateral(),
        class_name="space-y-5",
    )
    return platform_shell(contenido, pagina_activa=pagina_activa)


def pagina_documentos() -> rx.Component:
    """Listado unificado de documentos (/documentos)."""
    return vista_documentos(
        titulo="Documentos normativos",
        subtitulo="Consulta unificada con filtros por entidad, servicio, actividad y efecto.",
        pagina_activa="inventario",
    )


def pagina_inventario() -> rx.Component:
    """Inventario normativo definitivo aprobado (/inventario)."""
    return vista_documentos(
        titulo="Inventario normativo",
        subtitulo="Normas definitivas aprobadas para consulta ejecutiva.",
        pagina_activa="inventario",
    )


def pagina_proyectos() -> rx.Component:
    """Proyectos regulatorios en consulta (/proyectos)."""
    return vista_documentos(
        titulo="Proyectos regulatorios",
        subtitulo="Proyectos en consulta pública aprobados con seguimiento de plazos.",
        pagina_activa="proyectos",
    )


def pagina_actos() -> rx.Component:
    """Actos administrativos particulares (/actos-particulares)."""
    return vista_documentos(
        titulo="Actos administrativos particulares",
        subtitulo="Resoluciones que atienden solicitudes particulares de empresas.",
        pagina_activa="actos_particulares",
    )


def pagina_bandeja() -> rx.Component:
    """Bandeja operativa de revisión humana (/bandeja)."""
    return vista_documentos(
        titulo="Bandeja de revisión",
        subtitulo="Revisa, edita, valida relaciones y aprueba o rechaza propuestas de la IA.",
        pagina_activa="bandeja",
        mostrar_pestanas_bandeja=True,
    )
