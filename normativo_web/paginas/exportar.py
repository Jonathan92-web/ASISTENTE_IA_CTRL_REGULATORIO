"""Página de exportación de Excel (.xlsx) por corte mensual o rango acumulado (T099)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.shell import platform_shell
from normativo_web.componentes.ui import contenido_boton_carga
from normativo_web.estado.exportar import ExportarState


def _hero_banner() -> rx.Component:
    """Encabezado ejecutivo #00293F con CTA principal de descarga y enlace a boletines."""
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
                    "Operación y entregas",
                    class_name=(
                        "text-xs font-semibold uppercase tracking-[0.16em] "
                        "text-[#FF7D05]"
                    ),
                ),
                rx.el.h1(
                    "Exportar Excel",
                    class_name=(
                        "viable-page-title mt-1.5 font-serif font-semibold text-white"
                    ),
                ),
                rx.el.p(
                    (
                        "Genera el libro oficial (.xlsx) desde cero con las 6 hojas "
                        "aprobadas y la pestaña Hoja5 de listas desplegables."
                    ),
                    class_name="mt-2 max-w-2xl text-sm text-slate-200",
                ),
                class_name="min-w-0 flex-1",
            ),
            rx.el.div(
                rx.el.button(
                    contenido_boton_carga(
                        ExportarState.descargando,
                        "Descargar Excel (.xlsx)",
                        "Generando Excel...",
                        icono_normal="download",
                        size=16,
                    ),
                    type="button",
                    on_click=ExportarState.descargar_excel,
                    disabled=ExportarState.descargando | ExportarState.cargando,
                    class_name=(
                        "inline-flex min-h-11 items-center justify-center gap-2 "
                        "rounded-full bg-[#FF7D05] px-5 py-2 text-sm font-bold "
                        "text-[#00293F] shadow-sm transition-colors hover:bg-[#e86f00] "
                        "disabled:cursor-not-allowed disabled:opacity-60 "
                        "cursor-pointer whitespace-nowrap"
                    ),
                ),
                rx.el.a(
                    rx.icon(  # type: ignore[operator]
                        "newspaper",
                        size=16,
                        class_name="shrink-0",
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    rx.el.span("Boletines y Productos"),
                    href="/boletines",
                    class_name=(
                        "inline-flex min-h-11 items-center justify-center gap-2 "
                        "rounded-full border border-white/25 bg-white/10 px-4 py-2 "
                        "text-sm font-semibold text-white transition-colors "
                        "hover:bg-white/20 whitespace-nowrap"
                    ),
                ),
                class_name="flex flex-wrap items-center gap-3 shrink-0",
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


def _panel_filtros() -> rx.Component:
    """Selector de modo de periodo, campos de mes y opción de trazabilidad."""
    btn_activo = (
        "inline-flex min-h-10 items-center justify-center rounded-full "
        "bg-[#00293F] px-4 py-2 text-xs font-semibold text-white "
        "shadow-xs transition-colors cursor-pointer whitespace-nowrap"
    )
    btn_inactivo = (
        "inline-flex min-h-10 items-center justify-center rounded-full "
        "bg-transparent px-4 py-2 text-xs font-semibold text-slate-700 "
        "hover:bg-[#EDF5FA] hover:text-[#00293F] transition-colors "
        "cursor-pointer whitespace-nowrap"
    )
    label_cls = "block text-xs font-semibold uppercase tracking-wider text-slate-600"

    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.h2(
                    "Periodo de exportación",
                    class_name="font-serif text-lg font-semibold text-[#00293F]",
                ),
                rx.el.p(
                    "Selecciona un corte mensual único o un rango acumulado de cortes.",
                    class_name="mt-0.5 text-xs text-slate-600",
                ),
            ),
            rx.el.div(
                rx.el.button(
                    "Corte mensual único",
                    type="button",
                    on_click=ExportarState.cambiar_modo_periodo("unico"),
                    class_name=rx.cond(
                        ExportarState.modo_periodo == "unico",
                        btn_activo,
                        btn_inactivo,
                    ),
                    custom_attrs={
                        "aria-pressed": rx.cond(
                            ExportarState.modo_periodo == "unico", "true", "false"
                        )
                    },
                ),
                rx.el.button(
                    "Rango acumulado",
                    type="button",
                    on_click=ExportarState.cambiar_modo_periodo("rango"),
                    class_name=rx.cond(
                        ExportarState.modo_periodo == "rango",
                        btn_activo,
                        btn_inactivo,
                    ),
                    custom_attrs={
                        "aria-pressed": rx.cond(
                            ExportarState.modo_periodo == "rango", "true", "false"
                        )
                    },
                ),
                class_name=(
                    "inline-flex items-center gap-1 rounded-full border "
                    "border-[#D8E2EA] bg-[#F4F8FB] p-1"
                ),
                custom_attrs={"role": "group", "aria-label": "Modo de periodo"},
            ),
            class_name="flex flex-wrap items-center justify-between gap-4",
        ),
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    rx.cond(
                        ExportarState.modo_periodo == "rango",
                        "Corte inicial",
                        "Corte mensual",
                    ),
                    html_for="exportar-corte-desde",
                    class_name=label_cls,
                ),
                rx.el.input(
                    id="exportar-corte-desde",
                    type="month",
                    value=ExportarState.corte_desde,
                    on_change=ExportarState.set_corte_desde,
                    class_name="viable-input mt-1 w-full bg-white px-3 font-mono text-sm",
                ),
            ),
            rx.cond(
                ExportarState.modo_periodo == "rango",
                rx.el.div(
                    rx.el.label(
                        "Corte final",
                        html_for="exportar-corte-hasta",
                        class_name=label_cls,
                    ),
                    rx.el.input(
                        id="exportar-corte-hasta",
                        type="month",
                        value=ExportarState.corte_hasta,
                        on_change=ExportarState.set_corte_hasta,
                        class_name=(
                            "viable-input mt-1 w-full bg-white px-3 font-mono text-sm"
                        ),
                    ),
                ),
                rx.fragment(),
            ),
            class_name="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3",
        ),
        rx.el.div(
            rx.el.label(
                rx.el.input(
                    id="exportar-incluir-trazabilidad",
                    type="checkbox",
                    checked=ExportarState.incluir_trazabilidad,
                    on_change=ExportarState.toggle_trazabilidad,
                    class_name=(
                        "h-4 w-4 rounded border-[#64748B] accent-[#00293F] "
                        "cursor-pointer shrink-0"
                    ),
                ),
                rx.el.span(
                    (
                        "Incluir columnas de trazabilidad "
                        "(Disposición afectada y Tipo de relación)"
                    ),
                    class_name="text-sm font-medium text-[#00293F]",
                ),
                html_for="exportar-incluir-trazabilidad",
                class_name=(
                    "inline-flex items-center gap-3 rounded-xl border "
                    "border-[#D8E2EA] bg-[#F9FCFE] px-4 py-3 cursor-pointer "
                    "hover:border-[#00293F]/35 transition-colors"
                ),
            ),
            class_name="mt-5",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 sm:p-6 shadow-xs",
    )


def _alerta_pendientes() -> rx.Component:
    """Aviso cálido cuando existen registros pendientes de revisión en el periodo."""
    return rx.cond(
        ExportarState.pendientes_revision > 0,
        rx.el.div(
            rx.el.div(
                rx.icon(  # type: ignore[operator]
                    "triangle-alert",
                    size=18,
                    class_name="mt-0.5 shrink-0 text-[#B85000]",
                    custom_attrs={"aria-hidden": "true"},
                ),
                rx.el.div(
                    rx.el.p(
                        "Hay ",
                        rx.el.span(
                            ExportarState.pendientes_revision,
                            class_name="font-mono font-bold",
                        ),
                        " registro(s) pendientes de revisión en este periodo.",
                        class_name="text-sm font-semibold text-[#7A3500]",
                    ),
                    rx.el.p(
                        (
                            "El archivo Excel solo incluye documentos y proyectos de ley "
                            "aprobados. Revísalos antes de generar la entrega final."
                        ),
                        class_name="mt-0.5 text-xs text-[#7A3500]/90",
                    ),
                ),
                class_name="flex items-start gap-3 min-w-0",
            ),
            rx.el.a(
                rx.icon(  # type: ignore[operator]
                    "inbox",
                    size=15,
                    class_name="shrink-0",
                    custom_attrs={"aria-hidden": "true"},
                ),
                rx.el.span("Ir a la bandeja"),
                href="/bandeja",
                class_name=(
                    "inline-flex min-h-10 shrink-0 items-center justify-center gap-2 "
                    "rounded-full border border-[#FDBA74] bg-white px-4 py-2 "
                    "text-xs font-semibold text-[#7A3500] hover:bg-[#FFF9F2] "
                    "transition-colors whitespace-nowrap"
                ),
            ),
            class_name=(
                "flex flex-col gap-3 rounded-2xl border border-[#FDBA74] "
                "bg-[#FFF4E8] p-4 sm:flex-row sm:items-center sm:justify-between"
            ),
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )


def _alerta_error() -> rx.Component:
    """Estado de error claro cuando falla la consulta o generación."""
    return rx.cond(
        ExportarState.error != "",
        rx.el.div(
            rx.el.div(
                rx.icon(  # type: ignore[operator]
                    "circle-alert",
                    size=18,
                    class_name="mt-0.5 shrink-0 text-[#B42318]",
                    custom_attrs={"aria-hidden": "true"},
                ),
                rx.el.div(
                    rx.el.p(
                        "No se pudo completar la operación",
                        class_name="text-sm font-semibold text-[#B42318]",
                    ),
                    rx.el.p(
                        ExportarState.error,
                        class_name="mt-0.5 text-xs text-[#B42318]/90",
                    ),
                ),
                class_name="flex items-start gap-3 min-w-0",
            ),
            rx.el.button(
                "Reintentar",
                type="button",
                on_click=ExportarState.cargar_exportar,
                class_name=(
                    "inline-flex min-h-9 shrink-0 items-center justify-center "
                    "rounded-full border border-red-300 bg-white px-4 py-1.5 "
                    "text-xs font-semibold text-[#B42318] hover:bg-red-50 "
                    "transition-colors cursor-pointer whitespace-nowrap"
                ),
            ),
            class_name=(
                "flex flex-col gap-3 rounded-2xl border border-red-300 "
                "bg-[#FEF3F2] p-4 sm:flex-row sm:items-center sm:justify-between"
            ),
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )


def _kpi_hoja(
    titulo: str,
    descripcion: str,
    valor: Any,
    icono: str,
) -> rx.Component:
    return rx.el.article(
        rx.el.div(
            rx.el.div(
                rx.icon(  # type: ignore[operator]
                    icono,
                    size=18,
                    class_name="text-[#00293F]",
                    custom_attrs={"aria-hidden": "true"},
                ),
                class_name=(
                    "flex h-10 w-10 shrink-0 items-center justify-center "
                    "rounded-xl bg-[#EAF3F8]"
                ),
            ),
            rx.cond(
                ExportarState.cargando,
                rx.el.span(
                    "...",
                    class_name="font-mono text-2xl font-bold text-slate-400",
                ),
                rx.el.span(
                    valor,
                    class_name="font-mono text-3xl font-bold tracking-tight text-[#00293F]",
                ),
            ),
            class_name="flex items-center justify-between gap-3",
        ),
        rx.el.div(
            rx.el.h3(
                titulo,
                class_name="mt-3 text-sm font-bold text-[#00293F]",
            ),
            rx.el.p(
                descripcion,
                class_name="mt-0.5 text-xs text-slate-600",
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def _resumen_hojas() -> rx.Component:
    """Resumen total y las 6 tarjetas KPI correspondientes a cada hoja exportada."""
    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.h2(
                    "Contenido aprobado por hoja",
                    class_name="font-serif text-lg font-semibold text-[#00293F]",
                ),
                rx.el.p(
                    "Conteo estimado de registros aprobados que se incluirán en el .xlsx.",
                    class_name="mt-0.5 text-xs text-slate-600",
                ),
            ),
            rx.el.div(
                rx.el.span(
                    "Total aprobado",
                    class_name="text-xs font-semibold uppercase tracking-wider text-slate-600",
                ),
                rx.el.span(
                    ExportarState.total_aprobados,
                    class_name="font-mono text-xl font-bold text-[#00293F]",
                ),
                class_name=(
                    "inline-flex items-center gap-3 rounded-full border "
                    "border-[#D8E2EA] bg-white px-4 py-2"
                ),
            ),
            class_name="flex flex-wrap items-center justify-between gap-3",
        ),
        rx.el.div(
            _kpi_hoja(
                "Todos",
                "Normas transversales y generales",
                ExportarState.conteo_todos,
                "layers",
            ),
            _kpi_hoja(
                "Energía",
                "Sector eléctrico y renovables",
                ExportarState.conteo_energia,
                "zap",
            ),
            _kpi_hoja(
                "Gas",
                "Gas natural, GNL y GLP",
                ExportarState.conteo_gas,
                "flame",
            ),
            _kpi_hoja(
                "Proyectos",
                "Documentos en consulta pública",
                ExportarState.conteo_proyectos,
                "file-clock",
            ),
            _kpi_hoja(
                "Actos Adm. Particulares",
                "Solicitudes particulares de empresas",
                ExportarState.conteo_actos,
                "building-2",
            ),
            _kpi_hoja(
                "Proyectos de Ley",
                "Inventario legislativo vigente",
                ExportarState.conteo_proyectos_ley,
                "scale",
            ),
            class_name="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3",
        ),
        class_name="space-y-4",
    )


def pagina_exportar() -> rx.Component:
    """Página principal de exportación de Excel (/exportar)."""
    contenido = rx.el.div(
        _hero_banner(),
        _alerta_error(),
        _alerta_pendientes(),
        _panel_filtros(),
        _resumen_hojas(),
        class_name="space-y-6",
        on_mount=ExportarState.cargar_exportar,
    )
    return platform_shell(contenido, pagina_activa="exportar")
