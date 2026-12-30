"""Balance Normativo Anual (T110, DESIGN.md §5–§6)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.badges import caja_icono
from normativo_web.componentes.shell import platform_shell
from normativo_web.componentes.ui import spinner_carga
from normativo_web.estado.balance import (
    ActoResumenItem,
    BalanceState,
    ConversionItem,
    NormaIntervenidaItem,
)
from normativo_web.estilos import (
    ETIQUETAS_SERVICIO,
    PALETA_GRAFICOS,
)


def _etiqueta_servicio_var(servicio: Any) -> rx.Component:
    return rx.match(
        servicio,
        *[(clave, rx.el.span(etiqueta)) for clave, etiqueta in ETIQUETAS_SERVICIO.items()],
        rx.el.span(servicio),
    )


def _hero_banner() -> rx.Component:
    """Encabezado ejecutivo #00293F con selector de año y macrosector."""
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
                    "Consolidado anual",
                    class_name=("text-xs font-semibold uppercase tracking-[0.16em] text-[#FF7D05]"),
                ),
                rx.el.h1(
                    "Balance Normativo Anual",
                    class_name="viable-page-title mt-1.5 font-serif font-semibold text-white",
                ),
                rx.el.p(
                    (
                        "Histórico acumulativo de normativa aprobada, conversión de proyectos "
                        "regulatorios, avance legislativo y normas más intervenidas."
                    ),
                    class_name="mt-2 max-w-2xl text-sm text-slate-200",
                ),
                rx.el.p(
                    "Cortes acumulados: ",
                    rx.el.span(
                        BalanceState.cortes_acumulados_texto,
                        class_name="font-mono font-semibold text-white",
                    ),
                    class_name="mt-2 text-xs text-slate-300",
                ),
                class_name="min-w-0 flex-1",
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.label(
                        "Año",
                        html_for="balance-anio",
                        class_name=(
                            "block text-[11px] font-semibold uppercase "
                            "tracking-wider text-slate-300"
                        ),
                    ),
                    rx.el.select(
                        rx.foreach(
                            BalanceState.anios_disponibles,
                            lambda a: rx.el.option(a.to(str), value=a.to(str)),
                        ),
                        id="balance-anio",
                        value=BalanceState.anio_seleccionado.to(str),  # type: ignore[attr-defined]
                        on_change=BalanceState.cambiar_anio,
                        class_name=(
                            "viable-select-dark mt-1 min-h-11 rounded-xl border border-white/25 "
                            "bg-white/10 px-3.5 text-sm font-mono text-white cursor-pointer "
                            "focus:border-[#FF7D05] focus:outline-none"
                        ),
                    ),
                ),
                rx.el.div(
                    rx.el.label(
                        "Macrosector",
                        html_for="balance-macrosector",
                        class_name=(
                            "block text-[11px] font-semibold uppercase "
                            "tracking-wider text-slate-300"
                        ),
                    ),
                    rx.el.select(
                        rx.el.option("Todos", value="todos"),
                        rx.el.option("Eléctrico", value="electrico"),
                        rx.el.option("Hidrocarburos", value="hidrocarburos"),
                        rx.el.option("Transversal", value="transversal"),
                        id="balance-macrosector",
                        value=rx.cond(
                            BalanceState.macrosector_filtro == "",
                            "todos",
                            BalanceState.macrosector_filtro,
                        ),
                        on_change=BalanceState.cambiar_macrosector,
                        class_name=(
                            "viable-select-dark mt-1 min-h-11 rounded-xl border border-white/25 "
                            "bg-white/10 px-3.5 text-sm text-white cursor-pointer "
                            "focus:border-[#FF7D05] focus:outline-none"
                        ),
                    ),
                ),
                class_name="flex flex-wrap items-end gap-3 shrink-0",
            ),
            class_name=(
                "relative z-10 flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between"
            ),
        ),
        class_name=(
            "relative overflow-hidden rounded-2xl bg-[#00293F] p-6 sm:p-8 text-white shadow-sm"
        ),
    )


def _tarjeta_kpi(titulo: str, valor: Any, icono: str, tono: str) -> rx.Component:
    return rx.el.div(
        rx.el.div(
            rx.el.span(
                titulo,
                class_name="text-xs font-semibold uppercase tracking-wider text-slate-600",
            ),
            caja_icono(icono, tono=tono),
            class_name="flex items-start justify-between gap-2",
        ),
        rx.el.p(
            valor,
            class_name="mt-3 font-mono text-3xl font-bold tracking-tight text-[#00293F]",
        ),
        class_name=(
            "flex flex-col justify-between rounded-2xl border border-[#D8E2EA] "
            "bg-white p-5 shadow-xs"
        ),
    )


def _estado_vacio(mensaje: str) -> rx.Component:
    return rx.el.div(
        rx.el.p(mensaje, class_name="text-sm text-slate-600"),
        class_name=(
            "flex h-56 items-center justify-center rounded-xl border "
            "border-dashed border-[#D8E2EA] bg-[#F9FCFE] px-4 text-center"
        ),
    )


def _bloque_energetico_card(bloque: dict[str, Any]) -> rx.Component:
    return rx.el.div(
        rx.el.div(
            rx.el.h3(bloque["bloque"], class_name="text-sm font-bold text-[#00293F]"),
            rx.el.span(
                bloque["total"],
                class_name=(
                    "rounded-full bg-[#00293F] px-2.5 py-0.5 font-mono text-xs font-bold text-white"
                ),
            ),
            class_name="flex items-center justify-between gap-2 pb-2.5 border-b border-slate-100",
        ),
        rx.el.div(
            rx.foreach(
                bloque["servicios"],
                lambda srv: rx.el.div(
                    rx.el.span(
                        _etiqueta_servicio_var(srv["servicio"]),
                        class_name="truncate text-xs text-[#00293F]",
                    ),
                    rx.el.span(
                        srv["cantidad"],
                        class_name=(
                            "rounded-full bg-[#EAF3F8] px-2 py-0.5 font-mono "
                            "text-xs font-bold text-[#00293F]"
                        ),
                    ),
                    class_name=(
                        "flex items-center justify-between gap-2 rounded-lg "
                        "border border-[#D8E2EA] bg-[#F9FCFE] px-2.5 py-1.5"
                    ),
                ),
            ),
            class_name="mt-2.5 space-y-1.5",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-4 shadow-xs",
    )


def _seccion_produccion_mensual() -> rx.Component:
    por_tipo_card = rx.el.div(
        rx.el.h2(
            "Producción normativa por tipo (Ene–Dic)",
            class_name="text-base font-bold text-[#00293F]",
        ),
        rx.el.p(
            "Normas definitivas, proyectos regulatorios y actos particulares aprobados.",
            class_name="text-xs text-slate-600",
        ),
        rx.cond(
            BalanceState.serie_mensual_tipo.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.recharts.bar_chart(
                    rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#E2E8F0"),
                    rx.recharts.x_axis(
                        data_key="etiqueta", tick={"fontSize": 11, "fill": "#334155"}
                    ),
                    rx.recharts.y_axis(
                        allow_decimals=False, tick={"fontSize": 11, "fill": "#334155"}
                    ),
                    rx.recharts.tooltip(
                        content_style={
                            "borderRadius": "12px",
                            "borderColor": "#D8E2EA",
                            "fontSize": "12px",
                        }
                    ),
                    rx.recharts.legend(),
                    rx.recharts.bar(
                        data_key="definitivas",
                        name="Definitivas",
                        fill="#00293F",
                        radius=[6, 6, 0, 0],
                    ),
                    rx.recharts.bar(
                        data_key="proyectos", name="Proyectos", fill="#FF7D05", radius=[6, 6, 0, 0]
                    ),
                    rx.recharts.bar(
                        data_key="actos", name="Actos", fill="#0F4C6E", radius=[6, 6, 0, 0]
                    ),
                    data=BalanceState.serie_mensual_tipo,  # type: ignore[arg-type]
                    width="100%",
                    height=270,
                ),
                class_name="mt-4 w-full",
            ),
            rx.el.div(
                _estado_vacio("Sin datos mensuales por tipo en este año."), class_name="mt-4"
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    por_sector_card = rx.el.div(
        rx.el.h2(
            "Producción normativa por macrosector",
            class_name="text-base font-bold text-[#00293F]",
        ),
        rx.el.p(
            "Evolución mensual de Eléctrico, Hidrocarburos y Transversal.",
            class_name="text-xs text-slate-600",
        ),
        rx.cond(
            BalanceState.serie_mensual_sector.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.recharts.bar_chart(
                    rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#E2E8F0"),
                    rx.recharts.x_axis(
                        data_key="etiqueta", tick={"fontSize": 11, "fill": "#334155"}
                    ),
                    rx.recharts.y_axis(
                        allow_decimals=False, tick={"fontSize": 11, "fill": "#334155"}
                    ),
                    rx.recharts.tooltip(
                        content_style={
                            "borderRadius": "12px",
                            "borderColor": "#D8E2EA",
                            "fontSize": "12px",
                        }
                    ),
                    rx.recharts.legend(),
                    rx.recharts.bar(
                        data_key="electrico",
                        name="Eléctrico",
                        stack_id="sector",
                        fill="#00293F",
                        radius=[0, 0, 0, 0],
                    ),
                    rx.recharts.bar(
                        data_key="hidrocarburos",
                        name="Hidrocarburos",
                        stack_id="sector",
                        fill="#B85000",
                        radius=[0, 0, 0, 0],
                    ),
                    rx.recharts.bar(
                        data_key="transversal",
                        name="Transversal",
                        stack_id="sector",
                        fill="#059669",
                        radius=[6, 6, 0, 0],
                    ),
                    data=BalanceState.serie_mensual_sector,  # type: ignore[arg-type]
                    width="100%",
                    height=270,
                ),
                class_name="mt-4 w-full",
            ),
            rx.el.div(
                _estado_vacio("Sin datos mensuales por macrosector en este año."), class_name="mt-4"
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    return rx.el.section(
        por_tipo_card,
        por_sector_card,
        class_name="grid grid-cols-1 gap-6 xl:grid-cols-2",
    )


def _seccion_distribucion() -> rx.Component:
    entidad_card = rx.el.div(
        rx.el.h2(
            "Distribución por entidad emisora",
            class_name="text-base font-bold text-[#00293F]",
        ),
        rx.el.p(
            "Participación acumulada por entidad en el periodo seleccionado.",
            class_name="text-xs text-slate-600",
        ),
        rx.cond(
            BalanceState.por_entidad.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.recharts.bar_chart(
                    rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#E2E8F0"),
                    rx.recharts.x_axis(data_key="nombre", tick={"fontSize": 11, "fill": "#334155"}),
                    rx.recharts.y_axis(
                        allow_decimals=False, tick={"fontSize": 11, "fill": "#334155"}
                    ),
                    rx.recharts.tooltip(
                        content_style={
                            "borderRadius": "12px",
                            "borderColor": "#D8E2EA",
                            "fontSize": "12px",
                        }
                    ),
                    rx.recharts.bar(
                        data_key="cantidad", fill="#0F4C6E", radius=[6, 6, 0, 0], max_bar_size=40
                    ),
                    data=BalanceState.por_entidad,  # type: ignore[arg-type]
                    width="100%",
                    height=260,
                ),
                class_name="mt-4 w-full",
            ),
            rx.el.div(_estado_vacio("Sin datos por entidad para este filtro."), class_name="mt-4"),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    efecto_card = rx.el.div(
        rx.el.h2(
            "Distribución por efecto normativo",
            class_name="text-base font-bold text-[#00293F]",
        ),
        rx.el.p(
            "Modifica, Adiciona, Deroga y Ninguno sobre registros aprobados.",
            class_name="text-xs text-slate-600",
        ),
        rx.cond(
            BalanceState.por_efecto.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.recharts.pie_chart(
                    rx.recharts.pie(
                        *[
                            rx.recharts.cell(fill=PALETA_GRAFICOS[i % len(PALETA_GRAFICOS)])
                            for i in range(4)
                        ],
                        data=BalanceState.por_efecto,  # type: ignore[arg-type]
                        data_key="cantidad",
                        name_key="nombre",
                        inner_radius=52,
                        outer_radius=86,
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
                        BalanceState.por_efecto,
                        lambda it: rx.el.div(
                            rx.el.span(it["nombre"], class_name="text-xs text-slate-700"),
                            rx.el.span(
                                it["cantidad"],
                                class_name="font-mono text-xs font-bold text-[#00293F]",
                            ),
                            class_name=(
                                "flex items-center justify-between rounded-lg bg-[#F9FCFE] "
                                "px-3 py-1.5"
                            ),
                        ),
                    ),
                    class_name="mt-3 grid grid-cols-2 gap-2",
                ),
                class_name="mt-4 w-full",
            ),
            rx.el.div(_estado_vacio("Sin efectos registrados en este año."), class_name="mt-4"),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    bloques = rx.el.div(
        rx.el.p(
            "Cobertura temática",
            class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
        ),
        rx.el.h2(
            "13 energéticos en 4 bloques",
            class_name="text-lg font-bold text-[#00293F]",
        ),
        rx.cond(
            BalanceState.bloques_energeticos.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.foreach(BalanceState.bloques_energeticos, _bloque_energetico_card),
                class_name="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4",
            ),
            rx.el.div(
                _estado_vacio("Sin distribución energética en este periodo."), class_name="mt-3"
            ),
        ),
    )

    return rx.el.section(
        rx.el.div(entidad_card, efecto_card, class_name="grid grid-cols-1 gap-6 xl:grid-cols-2"),
        bloques,
        class_name="space-y-6",
    )


def _seccion_avance_legislativo() -> rx.Component:
    pills = rx.el.div(
        rx.el.span(
            "Vigentes: ",
            rx.el.strong(BalanceState.leg_vigentes, class_name="font-mono"),
            class_name=(
                "rounded-full border border-[#0F4C6E]/25 bg-[#EAF3F8] px-3 py-1 text-xs "
                "font-semibold text-[#00293F]"
            ),
        ),
        rx.el.span(
            "Recientes: ",
            rx.el.strong(BalanceState.leg_recientes, class_name="font-mono"),
            class_name=(
                "rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs "
                "font-semibold text-emerald-800"
            ),
        ),
        rx.el.span(
            "Sancionadas: ",
            rx.el.strong(BalanceState.leg_sancionadas, class_name="font-mono"),
            class_name=(
                "rounded-full border border-[#059669]/30 bg-emerald-50 px-3 py-1 text-xs "
                "font-semibold text-emerald-900"
            ),
        ),
        rx.el.span(
            "Pendiente ponente: ",
            rx.el.strong(BalanceState.leg_pendientes_ponente, class_name="font-mono"),
            class_name=(
                "rounded-full border border-[#FF7D05]/40 bg-[#FFF4E8] px-3 py-1 text-xs "
                "font-semibold text-[#7A3500]"
            ),
        ),
        class_name="flex flex-wrap items-center gap-2",
    )

    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.h2(
                    "Avance legislativo (Proyectos de Ley)",
                    class_name="text-base font-bold text-[#00293F]",
                ),
                rx.el.p(
                    "Distribución actual de proyectos de ley vigentes por etapa legislativa (1–5).",
                    class_name="text-xs text-slate-600",
                ),
            ),
            pills,
            class_name="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between",
        ),
        rx.cond(
            BalanceState.leg_por_etapa.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.recharts.bar_chart(
                    rx.recharts.cartesian_grid(stroke_dasharray="3 3", stroke="#E2E8F0"),
                    rx.recharts.x_axis(
                        data_key="etiqueta", tick={"fontSize": 11, "fill": "#334155"}
                    ),
                    rx.recharts.y_axis(
                        allow_decimals=False, tick={"fontSize": 11, "fill": "#334155"}
                    ),
                    rx.recharts.tooltip(
                        content_style={
                            "borderRadius": "12px",
                            "borderColor": "#D8E2EA",
                            "fontSize": "12px",
                        }
                    ),
                    rx.recharts.bar(
                        data_key="cantidad", fill="#FF7D05", radius=[6, 6, 0, 0], max_bar_size=48
                    ),
                    data=BalanceState.leg_por_etapa,  # type: ignore[arg-type]
                    width="100%",
                    height=240,
                ),
                class_name="mt-4 w-full",
            ),
            rx.el.div(_estado_vacio("Sin proyectos de ley registrados."), class_name="mt-4"),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def _fila_norma_intervenida(item: NormaIntervenidaItem) -> rx.Component:
    return rx.el.tr(
        rx.el.td(
            rx.el.span(item["destino_texto"], class_name="text-sm font-semibold text-[#00293F]"),
            class_name="px-4 py-3",
        ),
        rx.el.td(
            rx.el.span(item["destino_clave"], class_name="font-mono text-xs text-slate-600"),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        rx.el.td(
            rx.el.span(
                item["total_normas_origen"], class_name="font-mono text-xs font-bold text-[#00293F]"
            ),
            class_name="px-4 py-3 text-right",
        ),
        rx.el.td(
            rx.el.span(
                item["total_menciones"], class_name="font-mono text-xs font-bold text-[#B85000]"
            ),
            class_name="px-4 py-3 text-right",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE]",
    )


def _fila_conversion(item: ConversionItem) -> rx.Component:
    return rx.el.tr(
        rx.el.td(
            rx.el.div(
                rx.el.span(
                    f"{item['entidad_emisora']} · {item['numero']}",
                    class_name="font-mono text-xs font-bold text-[#00293F]",
                ),
                rx.el.span(item["titulo"], class_name="text-xs text-slate-600 line-clamp-1"),
                class_name="flex flex-col gap-0.5",
            ),
            class_name="px-4 py-3 max-w-sm",
        ),
        rx.el.td(
            rx.el.span(item["corte_mes"], class_name="font-mono text-xs text-slate-600"),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        rx.el.td(
            rx.cond(
                item["convertido"],
                rx.el.span(
                    "Convertido",
                    class_name=(
                        "rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 "
                        "text-xs font-semibold text-emerald-800"
                    ),
                ),
                rx.el.span(
                    "Pendiente",
                    class_name=(
                        "rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 "
                        "text-xs font-semibold text-amber-900"
                    ),
                ),
            ),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        rx.el.td(
            rx.el.span(
                rx.cond(
                    item["definitiva_numero"] != "",
                    f"{item['definitiva_numero']} ({item['definitiva_corte_mes']})",
                    "—",
                ),
                class_name="font-mono text-xs text-[#00293F]",
            ),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE]",
    )


def _fila_acto(item: ActoResumenItem) -> rx.Component:
    return rx.el.tr(
        rx.el.td(
            rx.el.span(
                f"{item['entidad_emisora']} · {item['numero']}",
                class_name="font-mono text-xs font-bold text-[#00293F] whitespace-nowrap",
            ),
            class_name="px-4 py-3",
        ),
        rx.el.td(
            rx.el.span(item["titulo"], class_name="text-xs text-[#00293F] line-clamp-2"),
            class_name="px-4 py-3 max-w-md",
        ),
        rx.el.td(
            rx.el.span(
                _etiqueta_servicio_var(item["servicio"]), class_name="text-xs text-slate-600"
            ),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        rx.el.td(
            rx.el.span(item["fecha_publicacion"], class_name="font-mono text-xs text-slate-600"),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        rx.el.td(
            rx.el.a(
                "Abrir",
                href=f"/documentos/{item['documento_id']}",
                class_name=(
                    "text-xs font-semibold text-[#0F4C6E] hover:text-[#00293F] underline "
                    "whitespace-nowrap"
                ),
            ),
            class_name="px-4 py-3 text-right",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE]",
    )


def _seccion_tablas_ejecutivas() -> rx.Component:
    tabla_intervenidas = rx.el.section(
        rx.el.h2("Normas más intervenidas", class_name="text-base font-bold text-[#00293F]"),
        rx.el.p(
            "Normas destino con mayor cantidad de modificaciones, adiciones o menciones.",
            class_name="text-xs text-slate-600",
        ),
        rx.cond(
            BalanceState.normas_intervenidas.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th(
                                "Norma",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Clave",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Normas origen",
                                class_name=(
                                    "px-4 py-3 text-right text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Menciones",
                                class_name=(
                                    "px-4 py-3 text-right text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(
                        rx.foreach(BalanceState.normas_intervenidas, _fila_norma_intervenida)
                    ),
                    class_name="w-full min-w-[600px] border-collapse bg-white text-left",
                ),
                class_name="mt-3 overflow-x-auto rounded-2xl border border-[#D8E2EA]",
            ),
            rx.el.div(_estado_vacio("Sin normas intervenidas en este año."), class_name="mt-3"),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    tabla_conversion = rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.h2(
                    "Conversión de proyectos regulatorios a definitivos",
                    class_name="text-base font-bold text-[#00293F]",
                ),
                rx.el.p(
                    "Seguimiento de proyectos en consulta que culminaron en norma definitiva.",
                    class_name="text-xs text-slate-600",
                ),
            ),
            rx.el.div(
                rx.el.span(
                    "Total: ",
                    rx.el.strong(BalanceState.conv_total, class_name="font-mono"),
                    class_name=(
                        "rounded-full bg-[#EAF3F8] px-3 py-1 text-xs font-semibold text-[#00293F]"
                    ),
                ),
                rx.el.span(
                    "Convertidos: ",
                    rx.el.strong(BalanceState.conv_convertidos, class_name="font-mono"),
                    class_name=(
                        "rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold "
                        "text-emerald-800"
                    ),
                ),
                rx.el.span(
                    "Tasa: ",
                    rx.el.strong(f"{BalanceState.conv_tasa_pct}%", class_name="font-mono"),
                    class_name=(
                        "rounded-full bg-[#FFF4E8] px-3 py-1 text-xs "
                        "font-bold text-[#7A3500]"
                    ),
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            class_name="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between",
        ),
        rx.cond(
            BalanceState.conv_items.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th(
                                "Proyecto",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Corte",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Estado",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Norma definitiva",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(rx.foreach(BalanceState.conv_items, _fila_conversion)),
                    class_name="w-full min-w-[680px] border-collapse bg-white text-left",
                ),
                class_name="mt-3 overflow-x-auto rounded-2xl border border-[#D8E2EA]",
            ),
            rx.el.div(
                _estado_vacio("Sin proyectos regulatorios para evaluar conversión."),
                class_name="mt-3",
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    tabla_actos = rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.h2(
                    "Resumen de actos administrativos particulares",
                    class_name="text-base font-bold text-[#00293F]",
                ),
                rx.el.p(
                    "Actos particulares aprobados durante el periodo seleccionado.",
                    class_name="text-xs text-slate-600",
                ),
            ),
            rx.el.div(
                rx.el.span(
                    "Total: ",
                    rx.el.strong(BalanceState.actos_total, class_name="font-mono"),
                    class_name="rounded-full bg-[#00293F] px-3 py-1 text-xs font-bold text-white",
                ),
                rx.foreach(
                    BalanceState.actos_por_entidad,
                    lambda it: rx.el.span(
                        it["nombre"],
                        ": ",
                        rx.el.strong(it["cantidad"], class_name="font-mono"),
                        class_name=(
                            "rounded-full border border-[#D8E2EA] bg-[#F9FCFE] px-2.5 py-1 "
                            "text-xs text-[#00293F]"
                        ),
                    ),
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            class_name="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between",
        ),
        rx.cond(
            BalanceState.actos_items.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th(
                                "Entidad / N.°",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Título",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Servicio",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Publicación",
                                class_name=(
                                    "px-4 py-3 text-left text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                            rx.el.th(
                                "Expediente",
                                class_name=(
                                    "px-4 py-3 text-right text-xs font-semibold uppercase "
                                    "tracking-wider text-white"
                                ),
                            ),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(rx.foreach(BalanceState.actos_items, _fila_acto)),
                    class_name="w-full min-w-[700px] border-collapse bg-white text-left",
                ),
                class_name="mt-3 overflow-x-auto rounded-2xl border border-[#D8E2EA]",
            ),
            rx.el.div(
                _estado_vacio("Sin actos particulares aprobados en este año."), class_name="mt-3"
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    return rx.el.div(
        tabla_intervenidas,
        tabla_conversion,
        tabla_actos,
        class_name="space-y-6",
    )


def pagina_balance() -> rx.Component:
    """Página principal del Balance Normativo Anual (/balance)."""
    alerta_error = rx.cond(
        BalanceState.error_msg != "",
        rx.el.div(
            rx.el.p(BalanceState.error_msg, class_name="text-sm text-[#B42318]"),
            class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )

    cuerpo = rx.cond(
        BalanceState.cargando,
        rx.el.div(
            spinner_carga(size=24, class_name="text-[#00293F]"),
            rx.el.p(
                "Consolidando Balance Normativo Anual…",
                class_name="mt-2 text-sm text-slate-600",
            ),
            class_name=(
                "flex flex-col items-center justify-center rounded-2xl border "
                "border-[#D8E2EA] bg-white p-12"
            ),
        ),
        rx.el.div(
            rx.el.section(
                _tarjeta_kpi(
                    "Normas definitivas", BalanceState.kpi_definitivas, "book-open", "navy"
                ),
                _tarjeta_kpi(
                    "Proyectos regulatorios", BalanceState.kpi_proyectos, "file-clock", "warm"
                ),
                _tarjeta_kpi("Actos particulares", BalanceState.kpi_actos, "building-2", "navy"),
                _tarjeta_kpi(
                    "Proyectos de ley vigentes", BalanceState.kpi_proyectos_ley, "scale", "warm"
                ),
                _tarjeta_kpi(
                    "Relaciones fuertes", BalanceState.kpi_relaciones_fuertes, "git-branch", "navy"
                ),
                _tarjeta_kpi(
                    "Meses con datos", BalanceState.kpi_meses_con_datos, "calendar", "warm"
                ),
                class_name="scorecard-grid",
            ),
            _seccion_produccion_mensual(),
            _seccion_distribucion(),
            _seccion_avance_legislativo(),
            _seccion_tablas_ejecutivas(),
            class_name="space-y-6",
        ),
    )

    contenido = rx.el.div(
        _hero_banner(),
        alerta_error,
        cuerpo,
        class_name="space-y-6",
    )
    return platform_shell(contenido, pagina_activa="balance")
