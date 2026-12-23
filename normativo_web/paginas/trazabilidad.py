"""Vista de trazabilidad normativa (T109, DESIGN.md §5)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.badges import badge_efecto, badge_estado_documento
from normativo_web.componentes.shell import platform_shell
from normativo_web.estado.trazabilidad import TrazabilidadState
from normativo_web.estilos import ETIQUETAS_ENTIDAD_EMISORA, ETIQUETAS_TIPO_RELACION

_PESTANAS_TRAZABILIDAD: list[tuple[str, str]] = [
    ("mapa", "Mapa por norma destino"),
    ("tabla", "Tabla de relaciones"),
    ("tramite", "Cambios en trámite"),
    ("pendientes", "Pendientes de documentar"),
]


def _etiqueta_var(valor: rx.Var[str], mapa: dict[str, str]) -> rx.Component:
    return rx.match(
        valor,
        *[(clave, rx.el.span(etiqueta)) for clave, etiqueta in mapa.items()],
        rx.el.span(valor),
    )


def _badge_tipo_relacion(tipo: rx.Var[str]) -> rx.Component:
    base = (
        "inline-flex items-center rounded-full border px-2.5 py-0.5 "
        "text-xs font-semibold whitespace-nowrap"
    )
    return rx.match(
        tipo,
        (
            "modifica",
            rx.el.span(
                "Modifica",
                class_name=f"{base} bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40",
            ),
        ),
        (
            "adiciona",
            rx.el.span(
                "Adiciona",
                class_name=f"{base} bg-sky-50 text-sky-900 border-sky-200",
            ),
        ),
        (
            "deroga",
            rx.el.span(
                "Deroga",
                class_name=f"{base} bg-[#FEF3F2] text-[#B42318] border-red-300",
            ),
        ),
        (
            "subroga",
            rx.el.span(
                "Subroga",
                class_name=f"{base} bg-amber-50 text-amber-900 border-amber-300",
            ),
        ),
        (
            "sustituye",
            rx.el.span(
                "Sustituye",
                class_name=f"{base} bg-amber-50 text-amber-900 border-amber-300",
            ),
        ),
        (
            "referencia",
            rx.el.span(
                "Referencia",
                class_name=f"{base} bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30",
            ),
        ),
        (
            "relacionado",
            rx.el.span(
                "Relacionado",
                class_name=f"{base} bg-slate-100 text-slate-700 border-slate-300",
            ),
        ),
        rx.el.span(
            tipo,
            class_name=f"{base} bg-slate-100 text-slate-700 border-slate-300",
        ),
    )


_TH_CLS = (
    "px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-white"
)


def _kpi_hero(
    etiqueta: str, valor: rx.Var[int] | int, acento: bool = False
) -> rx.Component:
    clases_valor = (
        "font-mono text-2xl font-bold text-[#FF7D05]"
        if acento
        else "font-mono text-2xl font-bold text-white"
    )
    return rx.el.div(
        rx.el.p(
            etiqueta,
            class_name="text-[11px] font-semibold uppercase tracking-wider text-slate-300",
        ),
        rx.el.p(valor, class_name=f"mt-1 {clases_valor}"),
        class_name="rounded-2xl border border-white/15 bg-white/10 px-4 py-3 backdrop-blur-xs",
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
            rx.el.p(
                "Grafo y evidencia documental",
                class_name=(
                    "text-xs font-semibold uppercase tracking-[0.16em] text-[#FF7D05]"
                ),
            ),
            rx.el.h1(
                "Trazabilidad normativa",
                class_name="viable-page-title mt-1.5 font-serif font-semibold text-white",
            ),
            rx.el.p(
                (
                    "Relaciones entre normas, modificaciones en trámite y documentos "
                    "con efecto pendientes de documentar, siempre con cita textual de evidencia."
                ),
                class_name="mt-2 max-w-2xl text-sm text-slate-200",
            ),
            rx.el.div(
                _kpi_hero("Relaciones totales", TrazabilidadState.total_relaciones),
                _kpi_hero(
                    "Pendientes de revisar",
                    TrazabilidadState.pendientes_revisar,
                    acento=True,
                ),
                _kpi_hero(
                    "Cambios en trámite",
                    TrazabilidadState.total_cambios_tramite,
                ),
                _kpi_hero(
                    "Pendientes de documentar",
                    TrazabilidadState.total_pendientes_documentar,
                ),
                class_name="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4",
            ),
            class_name="relative z-10",
        ),
        class_name=(
            "relative overflow-hidden rounded-3xl bg-[#00293F] px-6 py-7 "
            "text-white shadow-sm sm:px-8"
        ),
    )


def _barra_filtros() -> rx.Component:
    label_cls = "block text-xs font-semibold uppercase tracking-wider text-slate-600"
    select_cls = "viable-input mt-1 w-full bg-white px-3 text-sm"
    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    "Tipo de relación",
                    html_for="traza-filtro-tipo",
                    class_name=label_cls,
                ),
                rx.el.select(
                    rx.el.option("Todos los tipos", value="todos"),
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in ETIQUETAS_TIPO_RELACION.items()
                    ],
                    id="traza-filtro-tipo",
                    value=TrazabilidadState.filtro_tipo,
                    on_change=TrazabilidadState.set_filtro_tipo,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Alcance",
                    html_for="traza-filtro-alcance",
                    class_name=label_cls,
                ),
                rx.el.select(
                    rx.el.option("Todas (definitivas y proyectos)", value="todos"),
                    rx.el.option("Solo definitivas", value="definitivas"),
                    rx.el.option("Solo proyectos", value="proyectos"),
                    id="traza-filtro-alcance",
                    value=TrazabilidadState.filtro_alcance,
                    on_change=TrazabilidadState.set_filtro_alcance,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Búsqueda",
                    html_for="traza-filtro-busqueda",
                    class_name=label_cls,
                ),
                rx.el.input(
                    id="traza-filtro-busqueda",
                    type="search",
                    value=TrazabilidadState.filtro_busqueda,
                    on_change=TrazabilidadState.set_filtro_busqueda,
                    placeholder="Norma destino, origen o cita textual...",
                    class_name="viable-input mt-1 w-full px-3",
                ),
            ),
            class_name="grid grid-cols-1 gap-3 md:grid-cols-3",
        ),
        rx.el.div(
            rx.el.button(
                "Limpiar",
                type="button",
                on_click=TrazabilidadState.limpiar_filtros,
                class_name=(
                    "min-h-10 rounded-full border border-slate-300 bg-white "
                    "px-4 py-2 text-xs font-semibold text-slate-700 "
                    "hover:bg-slate-50 cursor-pointer"
                ),
            ),
            rx.el.button(
                "Aplicar filtros",
                type="button",
                on_click=TrazabilidadState.aplicar_filtros,
                class_name=(
                    "min-h-10 rounded-full bg-[#FF7D05] px-5 py-2 text-xs "
                    "font-bold text-[#00293F] hover:bg-[#E86F00] cursor-pointer"
                ),
            ),
            class_name=(
                "mt-4 flex flex-wrap items-center justify-end gap-2 "
                "border-t border-slate-100 pt-4"
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def _boton_tab(clave: str, etiqueta: str) -> rx.Component:
    activa = TrazabilidadState.tab_activa == clave
    return rx.el.button(
        etiqueta,
        type="button",
        on_click=lambda: TrazabilidadState.set_tab_activa(clave),
        class_name=rx.cond(
            activa,
            (
                "rounded-full bg-[#00293F] px-4 py-2 text-xs font-semibold "
                "text-white whitespace-nowrap cursor-pointer"
            ),
            (
                "rounded-full px-4 py-2 text-xs font-semibold text-[#00293F] "
                "hover:bg-[#EDF5FA] whitespace-nowrap cursor-pointer"
            ),
        ),
    )


def _barra_tabs() -> rx.Component:
    return rx.el.div(
        rx.el.div(
            *[_boton_tab(clave, etiqueta) for clave, etiqueta in _PESTANAS_TRAZABILIDAD],
            class_name="flex flex-wrap items-center gap-1",
        ),
        class_name=(
            "inline-flex flex-wrap rounded-2xl border border-[#D8E2EA] "
            "bg-[#F9FCFE] p-1"
        ),
    )


def _item_enlace_grupo(enlace: dict[str, Any]) -> rx.Component:
    return rx.el.div(
        rx.el.div(
            rx.el.div(
                _badge_tipo_relacion(enlace["tipo_relacion"]),
                rx.el.span(
                    enlace["origen_numero"],
                    class_name="font-mono text-xs font-bold text-[#00293F]",
                ),
                rx.el.span(
                    _etiqueta_var(enlace["origen_entidad"], ETIQUETAS_ENTIDAD_EMISORA),
                    class_name="text-xs text-slate-600",
                ),
                rx.cond(
                    enlace["revisada"],
                    rx.el.span(
                        "Revisada",
                        class_name=(
                            "inline-flex items-center rounded-full border "
                            "border-emerald-200 bg-emerald-50 px-2 py-0.5 "
                            "text-[11px] font-semibold text-emerald-800"
                        ),
                    ),
                    rx.el.span(
                        "Sin revisar",
                        class_name=(
                            "inline-flex items-center rounded-full border "
                            "border-[#FF7D05]/40 bg-[#FFF4E8] px-2 py-0.5 "
                            "text-[11px] font-semibold text-[#7A3500]"
                        ),
                    ),
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            rx.cond(
                enlace["origen_documento_id"] != "",
                rx.el.a(
                    "Ver origen",
                    href=f"/documentos/{enlace['origen_documento_id']}",
                    class_name=(
                        "rounded-full border border-[#00293F]/20 bg-[#EDF5FA] "
                        "px-3 py-1 text-xs font-semibold text-[#00293F] "
                        "hover:bg-[#DFEEF7] whitespace-nowrap"
                    ),
                ),
                rx.fragment(),
            ),
            class_name="flex flex-wrap items-center justify-between gap-2",
        ),
        rx.el.p(
            enlace["origen_titulo"],
            class_name="mt-1.5 text-sm font-medium text-[#00293F]",
        ),
        rx.cond(
            enlace["detalle"] != "",
            rx.el.p(
                enlace["detalle"],
                class_name="mt-1 text-xs text-slate-600",
            ),
            rx.fragment(),
        ),
        rx.cond(
            enlace["evidencia"] != "",
            rx.el.blockquote(
                enlace["evidencia"],
                class_name=(
                    "mt-2 rounded-xl border-l-4 border-[#FF7D05] bg-[#FFF9F2] "
                    "px-3 py-2 text-xs italic text-slate-700"
                ),
            ),
            rx.fragment(),
        ),
        class_name="rounded-xl border border-[#D8E2EA] bg-[#F9FCFE] p-3.5",
    )


def _tarjeta_grupo_destino(grupo: dict[str, Any]) -> rx.Component:
    return rx.el.article(
        rx.el.div(
            rx.el.div(
                rx.el.p(
                    grupo["destino_clave"],
                    class_name=(
                        "font-mono text-[11px] font-semibold uppercase "
                        "tracking-wider text-[#B85000]"
                    ),
                ),
                rx.el.h2(
                    grupo["destino_texto"],
                    class_name="mt-0.5 text-base font-bold text-[#00293F]",
                ),
                class_name="min-w-0",
            ),
            rx.el.div(
                rx.el.span(
                    grupo["total_enlaces"],
                    class_name="font-mono text-xs font-bold text-[#00293F]",
                ),
                rx.el.span(" enlace(s)", class_name="text-xs text-slate-600"),
                class_name=(
                    "inline-flex items-center gap-1 rounded-full border "
                    "border-[#D8E2EA] bg-[#EDF5FA] px-3 py-1 whitespace-nowrap"
                ),
            ),
            class_name="flex flex-wrap items-start justify-between gap-3",
        ),
        rx.el.div(
            rx.foreach(grupo["enlaces"], _item_enlace_grupo),
            class_name="mt-4 space-y-2.5",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def _vista_mapa() -> rx.Component:
    return rx.cond(
        TrazabilidadState.grupos_destino.length() > 0,  # type: ignore[attr-defined]
        rx.el.div(
            rx.foreach(TrazabilidadState.grupos_destino, _tarjeta_grupo_destino),
            class_name="grid grid-cols-1 gap-4 lg:grid-cols-2",
        ),
        rx.el.div(
            rx.el.p(
                "No hay relaciones agrupadas para los filtros actuales.",
                class_name="text-sm font-semibold text-[#00293F]",
            ),
            class_name=(
                "rounded-2xl border border-dashed border-[#D8E2EA] "
                "bg-[#F9FCFE] p-10 text-center"
            ),
        ),
    )


def _fila_relacion(rel: dict[str, Any]) -> rx.Component:
    return rx.el.tr(
        rx.el.td(
            _badge_tipo_relacion(rel["tipo_relacion"]),
            class_name="whitespace-nowrap px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.div(
                rx.cond(
                    rel["origen_documento_id"] != "",
                    rx.el.a(
                        rel["origen_numero"],
                        href=f"/documentos/{rel['origen_documento_id']}",
                        class_name=(
                            "font-mono text-xs font-bold text-[#00293F] "
                            "underline decoration-[#00293F]/30 hover:text-[#B85000]"
                        ),
                    ),
                    rx.el.span(
                        rel["origen_numero"],
                        class_name="font-mono text-xs font-bold text-[#00293F]",
                    ),
                ),
                rx.el.p(
                    rel["origen_titulo"],
                    class_name="mt-0.5 line-clamp-2 max-w-xs text-xs text-slate-700",
                ),
                rx.el.p(
                    _etiqueta_var(rel["origen_entidad"], ETIQUETAS_ENTIDAD_EMISORA),
                    class_name="mt-0.5 text-[11px] text-slate-500",
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.div(
                rx.el.p(
                    rel["destino_texto"],
                    class_name="text-xs font-semibold text-[#00293F]",
                ),
                rx.el.p(
                    rel["destino_clave"],
                    class_name="mt-0.5 font-mono text-[11px] text-slate-500",
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.cond(
                rel["evidencia"] != "",
                rx.el.blockquote(
                    rel["evidencia"],
                    class_name=(
                        "max-w-md rounded-lg border-l-4 border-[#FF7D05] "
                        "bg-[#FFF9F2] px-3 py-1.5 text-xs italic text-slate-700"
                    ),
                ),
                rx.el.span("Sin cita textual", class_name="text-xs text-slate-400"),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.cond(
                rel["revisada"],
                rx.el.span(
                    "Revisada",
                    class_name=(
                        "inline-flex items-center rounded-full border "
                        "border-emerald-200 bg-emerald-50 px-2.5 py-0.5 "
                        "text-xs font-semibold text-emerald-800 whitespace-nowrap"
                    ),
                ),
                rx.el.span(
                    "Pendiente",
                    class_name=(
                        "inline-flex items-center rounded-full border "
                        "border-[#FF7D05]/40 bg-[#FFF4E8] px-2.5 py-0.5 "
                        "text-xs font-semibold text-[#7A3500] whitespace-nowrap"
                    ),
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE] transition-colors",
    )


def _tabla_relaciones(items: Any, mensaje_vacio: str) -> rx.Component:
    return rx.cond(
        items.length() > 0,
        rx.el.div(
            rx.el.table(
                rx.el.thead(
                    rx.el.tr(
                        rx.el.th("Tipo", scope="col", class_name=_TH_CLS),
                        rx.el.th("Origen", scope="col", class_name=_TH_CLS),
                        rx.el.th("Destino", scope="col", class_name=_TH_CLS),
                        rx.el.th("Evidencia textual", scope="col", class_name=_TH_CLS),
                        rx.el.th("Revisión", scope="col", class_name=_TH_CLS),
                    ),
                    class_name="bg-[#00293F]",
                ),
                rx.el.tbody(rx.foreach(items, _fila_relacion)),
                class_name="w-full text-sm",
            ),
            class_name="overflow-x-auto rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
        ),
        rx.el.div(
            rx.el.p(mensaje_vacio, class_name="text-sm font-semibold text-[#00293F]"),
            class_name=(
                "rounded-2xl border border-dashed border-[#D8E2EA] "
                "bg-[#F9FCFE] p-10 text-center"
            ),
        ),
    )


def _fila_pendiente(item: dict[str, Any]) -> rx.Component:
    return rx.el.tr(
        rx.el.td(
            rx.el.a(
                item["numero"],
                href=f"/documentos/{item['documento_id']}",
                class_name=(
                    "font-mono text-xs font-bold text-[#00293F] "
                    "underline decoration-[#00293F]/30 hover:text-[#B85000]"
                ),
            ),
            class_name="whitespace-nowrap px-4 py-3",
        ),
        rx.el.td(
            rx.el.div(
                rx.el.p(
                    item["titulo"],
                    class_name="line-clamp-2 max-w-sm text-sm font-medium text-[#00293F]",
                ),
                rx.el.p(
                    _etiqueta_var(item["entidad_emisora"], ETIQUETAS_ENTIDAD_EMISORA),
                    class_name="mt-0.5 text-xs text-slate-600",
                ),
            ),
            class_name="px-4 py-3",
        ),
        rx.el.td(badge_efecto(item["efecto"]), class_name="px-4 py-3"),
        rx.el.td(
            rx.el.span(
                item["normas_afectadas"],
                class_name="text-xs text-slate-700",
            ),
            class_name="px-4 py-3",
        ),
        rx.el.td(badge_estado_documento(item["estado"]), class_name="px-4 py-3"),
        rx.el.td(
            rx.el.a(
                "Documentar",
                href=f"/documentos/{item['documento_id']}",
                class_name=(
                    "inline-flex items-center rounded-full bg-[#FF7D05] px-3 py-1 "
                    "text-xs font-bold text-[#00293F] hover:bg-[#E86F00] whitespace-nowrap"
                ),
            ),
            class_name="px-4 py-3",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE] transition-colors",
    )


def _vista_pendientes() -> rx.Component:
    return rx.cond(
        TrazabilidadState.pendientes_documentar.length() > 0,  # type: ignore[attr-defined]
        rx.el.div(
            rx.el.table(
                rx.el.thead(
                    rx.el.tr(
                        rx.el.th("Número", scope="col", class_name=_TH_CLS),
                        rx.el.th("Documento", scope="col", class_name=_TH_CLS),
                        rx.el.th("Efecto", scope="col", class_name=_TH_CLS),
                        rx.el.th("Normas mencionadas", scope="col", class_name=_TH_CLS),
                        rx.el.th("Estado", scope="col", class_name=_TH_CLS),
                        rx.el.th("Acción", scope="col", class_name=_TH_CLS),
                    ),
                    class_name="bg-[#00293F]",
                ),
                rx.el.tbody(
                    rx.foreach(TrazabilidadState.pendientes_documentar, _fila_pendiente)
                ),
                class_name="w-full text-sm",
            ),
            class_name="overflow-x-auto rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
        ),
        rx.el.div(
            rx.el.p(
                "Todos los documentos con efecto normativo tienen relaciones registradas.",
                class_name="text-sm font-semibold text-[#00293F]",
            ),
            class_name=(
                "rounded-2xl border border-dashed border-[#D8E2EA] "
                "bg-[#F9FCFE] p-10 text-center"
            ),
        ),
    )


def pagina_trazabilidad() -> rx.Component:
    """Página principal de trazabilidad normativa (/trazabilidad)."""
    alerta_error = rx.cond(
        TrazabilidadState.error_msg != "",
        rx.el.div(
            rx.el.p(TrazabilidadState.error_msg, class_name="text-sm text-[#B42318]"),
            class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )

    contenido = rx.el.div(
        _hero_banner(),
        alerta_error,
        _barra_filtros(),
        _barra_tabs(),
        rx.cond(
            TrazabilidadState.cargando,
            rx.el.div(
                rx.el.p(
                    "Cargando relaciones de trazabilidad...",
                    class_name="text-sm font-medium text-slate-600",
                ),
                class_name="rounded-2xl border border-[#D8E2EA] bg-white p-8 text-center",
            ),
            rx.match(
                TrazabilidadState.tab_activa,
                ("mapa", _vista_mapa()),
                (
                    "tabla",
                    _tabla_relaciones(
                        TrazabilidadState.relaciones,
                        "No se encontraron relaciones con los filtros actuales.",
                    ),
                ),
                (
                    "tramite",
                    rx.el.div(
                        rx.el.div(
                            rx.el.h2(
                                "Cambios en trámite",
                                class_name="font-serif text-xl font-semibold text-[#00293F]",
                            ),
                            rx.el.p(
                                (
                                    "Proyectos regulatorios y proyectos de ley que "
                                    "proponen modificar, adicionar o derogar normas vigentes."
                                ),
                                class_name="mt-1 text-xs text-slate-600",
                            ),
                            class_name="mb-3",
                        ),
                        _tabla_relaciones(
                            TrazabilidadState.cambios_en_tramite,
                            "No hay cambios en trámite registrados.",
                        ),
                    ),
                ),
                ("pendientes", _vista_pendientes()),
                _vista_mapa(),
            ),
        ),
        class_name="space-y-5",
    )
    return platform_shell(contenido, pagina_activa="trazabilidad")
