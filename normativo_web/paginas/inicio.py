"""Dashboard ejecutivo de inicio (T108, DESIGN.md §5–§6)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.badges import badge_efecto, caja_icono
from normativo_web.componentes.shell import platform_shell
from normativo_web.estado.inicio import InicioState
from normativo_web.estilos import (
    ETIQUETAS_EFECTO,
    ETIQUETAS_ENTIDAD_EMISORA,
    ETIQUETAS_SERVICIO,
    PALETA_GRAFICOS,
)

_ETIQUETAS_BLOQUE = {
    "gas": "Gas combustible",
    "energia": "Energía eléctrica",
    "hidrocarburos": "Petróleo y combustibles",
    "transversales": "Transversales",
}


def _hero_banner() -> rx.Component:
    """Encabezado ejecutivo #00293F con selector de corte y acceso a bandeja."""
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
                    "Panorama regulatorio",
                    class_name=(
                        "text-xs font-semibold uppercase tracking-[0.16em] "
                        "text-[#FF7D05]"
                    ),
                ),
                rx.el.h1(
                    "Control Normativo Energético",
                    class_name="viable-page-title mt-1.5 font-serif font-semibold text-white",
                ),
                rx.el.p(
                    (
                        "Indicadores consolidados sobre normativa aprobada, cobertura "
                        "de los 13 energéticos y actividad reciente del equipo."
                    ),
                    class_name="mt-2 max-w-2xl text-sm text-slate-200",
                ),
                class_name="min-w-0 flex-1",
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.label(
                        "Corte mensual",
                        html_for="inicio-corte-mes",
                        class_name=(
                            "block text-[11px] font-semibold uppercase "
                            "tracking-wider text-slate-300"
                        ),
                    ),
                    rx.el.select(
                        rx.el.option("Todos los cortes", value="todos"),
                        rx.foreach(
                            InicioState.cortes_disponibles,
                            lambda c: rx.el.option(c, value=c),
                        ),
                        id="inicio-corte-mes",
                        value=InicioState.corte_mes,
                        on_change=InicioState.cambiar_corte_mes,
                        class_name=(
                            "viable-select-dark mt-1 min-h-11 rounded-xl border border-white/25 "
                            "bg-white/10 px-3.5 text-sm font-mono text-white cursor-pointer "
                            "focus:border-[#FF7D05] focus:outline-none"
                        ),
                    ),
                ),
                rx.el.a(
                    rx.icon(  # type: ignore[operator]
                        "inbox",
                        size=16,
                        class_name="shrink-0",
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    rx.el.span("Bandeja de revisión"),
                    rx.el.span(
                        InicioState.pendientes_revision,
                        class_name=(
                            "rounded-full bg-[#00293F] px-2 py-0.5 font-mono "
                            "text-xs font-bold text-white"
                        ),
                    ),
                    href="/bandeja",
                    class_name=(
                        "inline-flex min-h-11 items-center gap-2 rounded-full "
                        "bg-[#FF7D05] px-5 py-2 text-sm font-bold text-[#00293F] "
                        "shadow-sm transition-colors hover:bg-[#e86f00] whitespace-nowrap"
                    ),
                ),
                class_name="flex flex-wrap items-end gap-3 shrink-0",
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


def _tarjeta_kpi(
    titulo: str,
    kpi_var: Any,
    icono: str,
    tono: str,
    enlace: str,
) -> rx.Component:
    """Scorecard KPI con desglose por macrosector."""
    return rx.el.a(
        rx.el.div(
            rx.el.span(
                titulo,
                class_name="text-xs font-semibold uppercase tracking-wider text-slate-600",
            ),
            caja_icono(icono, tono=tono),
            class_name="flex items-start justify-between gap-2",
        ),
        rx.el.p(
            kpi_var.get("total", 0),
            class_name="mt-3 font-mono text-3xl font-bold tracking-tight text-[#00293F]",
        ),
        rx.el.div(
            rx.el.span(
                "Eléc: ",
                rx.el.strong(kpi_var.get("electrico", 0), class_name="font-mono"),
                class_name="text-xs text-slate-600",
            ),
            rx.el.span(
                "Hidro: ",
                rx.el.strong(kpi_var.get("hidrocarburos", 0), class_name="font-mono"),
                class_name="text-xs text-slate-600",
            ),
            rx.el.span(
                "Transv: ",
                rx.el.strong(kpi_var.get("transversal", 0), class_name="font-mono"),
                class_name="text-xs text-slate-600",
            ),
            class_name=(
                "mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 "
                "border-t border-slate-100 pt-3"
            ),
        ),
        href=enlace,
        class_name=(
            "flex flex-col justify-between rounded-2xl border border-[#D8E2EA] "
            "bg-white p-5 shadow-xs transition-colors hover:border-[#00293F]/40"
        ),
    )


def _etiqueta_servicio_var(servicio: rx.Var[str]) -> rx.Component:
    pares = [(clave, etiqueta) for clave, etiqueta in ETIQUETAS_SERVICIO.items()]
    return rx.match(
        servicio,
        *[(clave, rx.el.span(etiqueta)) for clave, etiqueta in pares],
        rx.el.span(servicio),
    )


def _etiqueta_bloque_var(bloque: rx.Var[str]) -> rx.Component:
    return rx.match(
        bloque,
        ("gas", rx.el.span(_ETIQUETAS_BLOQUE["gas"])),
        ("energia", rx.el.span(_ETIQUETAS_BLOQUE["energia"])),
        ("hidrocarburos", rx.el.span(_ETIQUETAS_BLOQUE["hidrocarburos"])),
        ("transversales", rx.el.span(_ETIQUETAS_BLOQUE["transversales"])),
        rx.el.span(bloque),
    )


def _etiqueta_entidad_var(entidad: rx.Var[str]) -> rx.Component:
    return rx.match(
        entidad,
        *[
            (clave, rx.el.span(etiqueta))
            for clave, etiqueta in ETIQUETAS_ENTIDAD_EMISORA.items()
        ],
        rx.el.span(entidad),
    )


def _etiqueta_efecto_var(efecto: rx.Var[str]) -> rx.Component:
    return rx.match(
        efecto,
        *[
            (clave, rx.el.span(etiqueta))
            for clave, etiqueta in ETIQUETAS_EFECTO.items()
        ],
        rx.el.span(efecto),
    )


def _item_servicio_bloque(item: dict[str, Any]) -> rx.Component:
    return rx.el.a(
        rx.el.span(
            _etiqueta_servicio_var(item["servicio"]),
            class_name="truncate text-xs font-medium text-[#00293F]",
        ),
        rx.el.span(
            item["cantidad"],
            class_name=(
                "shrink-0 rounded-full bg-[#EAF3F8] px-2 py-0.5 font-mono "
                "text-xs font-bold text-[#00293F]"
            ),
        ),
        href=f"/documentos?servicio={item['servicio']}",
        class_name=(
            "flex items-center justify-between gap-2 rounded-xl border "
            "border-[#D8E2EA] bg-[#F9FCFE] px-3 py-2 transition-colors "
            "hover:border-[#FF7D05] hover:bg-[#FFF9F2]"
        ),
    )


def _tarjeta_bloque_energetico(bloque: dict[str, Any]) -> rx.Component:
    return rx.el.div(
        rx.el.div(
            rx.el.h3(
                _etiqueta_bloque_var(bloque["bloque"]),
                class_name="text-sm font-bold text-[#00293F]",
            ),
            rx.el.span(
                bloque["total"],
                class_name=(
                    "rounded-full bg-[#00293F] px-2.5 py-0.5 font-mono "
                    "text-xs font-bold text-white"
                ),
            ),
            class_name="flex items-center justify-between gap-2 pb-3 border-b border-slate-100",
        ),
        rx.el.div(
            rx.foreach(bloque["servicios"], _item_servicio_bloque),
            class_name="mt-3 space-y-2",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-4 shadow-xs",
    )


def _seccion_energeticos() -> rx.Component:
    return rx.el.section(
        rx.el.div(
            rx.el.p(
                "Cobertura temática",
                class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
            ),
            rx.el.h2(
                "13 energéticos en 4 bloques",
                class_name="text-lg font-bold text-[#00293F]",
            ),
        ),
        rx.el.div(
            rx.foreach(InicioState.bloques_energeticos, _tarjeta_bloque_energetico),
            class_name="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4",
        ),
    )


def _estado_vacio_grafico(mensaje: str) -> rx.Component:
    return rx.el.div(
        rx.el.p(mensaje, class_name="text-sm text-slate-600"),
        class_name=(
            "flex h-60 items-center justify-center rounded-xl border "
            "border-dashed border-[#D8E2EA] bg-[#F9FCFE] px-4 text-center"
        ),
    )


def _seccion_graficos() -> rx.Component:
    pulso_card = rx.el.div(
        rx.el.div(
            rx.el.h2(
                "Pulso diario del corte",
                class_name="text-base font-bold text-[#00293F]",
            ),
            rx.el.p(
                "Normas aprobadas por fecha de publicación o emisión.",
                class_name="text-xs text-slate-600",
            ),
        ),
        rx.cond(
            InicioState.pulso_diario.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.recharts.bar_chart(
                    rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#E2E8F0"),
                    rx.recharts.x_axis(data_key="fecha", tick={"fontSize": 11, "fill": "#334155"}),
                    rx.recharts.y_axis(
                        allow_decimals=False,
                        tick={"fontSize": 11, "fill": "#334155"},
                    ),
                    rx.recharts.tooltip(
                        content_style={
                            "borderRadius": "12px",
                            "borderColor": "#D8E2EA",
                            "fontSize": "12px",
                        }
                    ),
                    rx.recharts.bar(
                        data_key="cantidad",
                        fill="#00293F",
                        radius=[6, 6, 0, 0],
                        max_bar_size=36,
                    ),
                    data=InicioState.pulso_diario,
                    width="100%",
                    height=260,
                ),
                class_name="mt-4 w-full",
            ),
            rx.el.div(
                _estado_vacio_grafico("Sin publicaciones aprobadas en este corte."),
                class_name="mt-4",
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    entidad_card = rx.el.div(
        rx.el.div(
            rx.el.h2(
                "Composición por entidad",
                class_name="text-base font-bold text-[#00293F]",
            ),
            rx.el.p(
                "Distribución de normas aprobadas según entidad emisora.",
                class_name="text-xs text-slate-600",
            ),
        ),
        rx.cond(
            InicioState.por_entidad.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.recharts.bar_chart(
                    rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#E2E8F0"),
                    rx.recharts.x_axis(data_key="clave", tick={"fontSize": 11, "fill": "#334155"}),
                    rx.recharts.y_axis(
                        allow_decimals=False,
                        tick={"fontSize": 11, "fill": "#334155"},
                    ),
                    rx.recharts.tooltip(
                        content_style={
                            "borderRadius": "12px",
                            "borderColor": "#D8E2EA",
                            "fontSize": "12px",
                        }
                    ),
                    rx.recharts.bar(
                        data_key="cantidad",
                        fill="#0F4C6E",
                        radius=[6, 6, 0, 0],
                        max_bar_size=40,
                    ),
                    data=InicioState.por_entidad,
                    width="100%",
                    height=260,
                ),
                class_name="mt-4 w-full",
            ),
            rx.el.div(
                _estado_vacio_grafico("Sin datos por entidad en este corte."),
                class_name="mt-4",
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    efecto_card = rx.el.div(
        rx.el.div(
            rx.el.h2(
                "Distribución por efecto",
                class_name="text-base font-bold text-[#00293F]",
            ),
            rx.el.p(
                "Impacto normativo declarado (Modifica, Adiciona, Deroga, Ninguno).",
                class_name="text-xs text-slate-600",
            ),
        ),
        rx.cond(
            InicioState.por_efecto.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.recharts.pie_chart(
                    rx.recharts.pie(
                        *[
                            rx.recharts.cell(fill=PALETA_GRAFICOS[i % len(PALETA_GRAFICOS)])
                            for i in range(4)
                        ],
                        data=InicioState.por_efecto,
                        data_key="cantidad",
                        name_key="clave",
                        inner_radius=52,
                        outer_radius=88,
                        padding_angle=3,
                    ),
                    rx.recharts.tooltip(
                        content_style={
                            "borderRadius": "12px",
                            "borderColor": "#D8E2EA",
                            "fontSize": "12px",
                        }
                    ),
                    width="100%",
                    height=220,
                ),
                rx.el.div(
                    rx.foreach(
                        InicioState.por_efecto,
                        lambda item: rx.el.div(
                            _etiqueta_efecto_var(item["clave"]),
                            rx.el.span(
                                item["cantidad"],
                                class_name="font-mono text-xs font-bold text-[#00293F]",
                            ),
                            class_name=(
                                "flex items-center justify-between rounded-lg "
                                "bg-[#F9FCFE] px-3 py-1.5 text-xs text-slate-700"
                            ),
                        ),
                    ),
                    class_name="mt-3 grid grid-cols-2 gap-2",
                ),
                class_name="mt-4 w-full",
            ),
            rx.el.div(
                _estado_vacio_grafico("Sin efectos registrados en este corte."),
                class_name="mt-4",
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    return rx.el.section(
        pulso_card,
        rx.el.div(
            entidad_card,
            efecto_card,
            class_name="grid grid-cols-1 gap-6 xl:grid-cols-2",
        ),
        class_name="space-y-6",
    )


def _fila_ultimo_aprobado(item: dict[str, Any]) -> rx.Component:
    return rx.el.a(
        rx.el.div(
            rx.el.div(
                rx.el.span(
                    _etiqueta_entidad_var(item["entidad_emisora"]),
                    class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
                ),
                rx.el.span(
                    item["numero"],
                    class_name="font-mono text-xs font-bold text-[#00293F]",
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            rx.el.p(
                item["titulo"],
                class_name="mt-0.5 truncate text-sm font-medium text-[#00293F]",
            ),
            class_name="min-w-0 flex-1",
        ),
        rx.el.div(
            badge_efecto(item["efecto"]),
            rx.el.span(
                item["fecha_publicacion"],
                class_name="font-mono text-xs text-slate-600 whitespace-nowrap",
            ),
            class_name="flex items-center gap-2 shrink-0",
        ),
        href=f"/documentos/{item['documento_id']}",
        class_name=(
            "flex flex-col gap-2 rounded-xl border border-[#D8E2EA] bg-[#F9FCFE] "
            "px-4 py-3 transition-colors hover:border-[#00293F]/40 hover:bg-white "
            "sm:flex-row sm:items-center sm:justify-between"
        ),
    )


def _seccion_ultimos_aprobados() -> rx.Component:
    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.h2(
                    "Últimos registros aprobados",
                    class_name="text-base font-bold text-[#00293F]",
                ),
                rx.el.p(
                    "Normas más recientes habilitadas en consulta ejecutiva.",
                    class_name="text-xs text-slate-600",
                ),
            ),
            rx.el.a(
                "Ver inventario",
                href="/inventario",
                class_name=(
                    "inline-flex items-center rounded-full border border-[#00293F]/20 "
                    "bg-[#EDF5FA] px-3.5 py-1.5 text-xs font-semibold text-[#00293F] "
                    "hover:bg-[#DFEEF7]"
                ),
            ),
            class_name="flex flex-wrap items-center justify-between gap-3",
        ),
        rx.cond(
            InicioState.ultimos_aprobados.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.foreach(InicioState.ultimos_aprobados, _fila_ultimo_aprobado),
                class_name="mt-4 space-y-2",
            ),
            rx.el.div(
                rx.el.p(
                    "Aún no hay registros aprobados para mostrar en este corte.",
                    class_name="text-sm text-slate-600",
                ),
                class_name=(
                    "mt-4 rounded-xl border border-dashed border-[#D8E2EA] "
                    "bg-[#F9FCFE] p-6 text-center"
                ),
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def pagina_inicio() -> rx.Component:
    """Dashboard ejecutivo principal (/)."""
    alerta_error = rx.cond(
        InicioState.error_inicio != "",
        rx.el.div(
            rx.el.p(InicioState.error_inicio, class_name="text-sm text-[#B42318]"),
            class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )

    contenido = rx.el.div(
        _hero_banner(),
        alerta_error,
        rx.el.section(
            _tarjeta_kpi(
                "Normas definitivas",
                InicioState.kpi_definitivas,
                "book-open",
                "navy",
                "/inventario",
            ),
            _tarjeta_kpi(
                "Proyectos regulatorios",
                InicioState.kpi_proyectos,
                "file-clock",
                "warm",
                "/proyectos",
            ),
            _tarjeta_kpi(
                "Actos particulares",
                InicioState.kpi_actos,
                "building-2",
                "navy",
                "/actos-particulares",
            ),
            _tarjeta_kpi(
                "Proyectos de ley",
                InicioState.kpi_leyes,
                "scale",
                "warm",
                "/proyectos-ley",
            ),
            class_name="scorecard-grid",
        ),
        _seccion_energeticos(),
        _seccion_graficos(),
        _seccion_ultimos_aprobados(),
        class_name="space-y-6",
    )
    return platform_shell(contenido, pagina_activa="inicio")
