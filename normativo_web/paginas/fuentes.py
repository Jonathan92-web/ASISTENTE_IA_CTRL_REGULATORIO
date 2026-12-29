"""Monitoreo de fuentes, cuota Croma API e ingesta manual (T052, DESIGN.md §5)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.shell import platform_shell
from normativo_web.componentes.ui import contenido_boton_carga, spinner_carga
from normativo_web.estado.fuentes import FuentesState

_TH_CLS = (
    "px-3 py-3 text-left text-xs font-semibold uppercase tracking-wider text-white "
    "whitespace-nowrap"
)


def _tarjeta_croma() -> rx.Component:
    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.p(
                    "Cuota mensual Croma API (CREG)",
                    class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
                ),
                rx.el.div(
                    rx.cond(
                        FuentesState.croma_tiene_dato,
                        rx.el.span(
                            FuentesState.croma_remaining,
                            class_name="font-mono text-3xl font-bold text-[#00293F]",
                        ),
                        rx.el.span(
                            "—",
                            class_name="font-mono text-3xl font-bold text-slate-400",
                        ),
                    ),
                    rx.el.span(
                        " / ",
                        FuentesState.croma_limit,
                        " créditos restantes",
                        class_name="font-mono text-sm text-slate-600",
                    ),
                    class_name="mt-1 flex flex-wrap items-baseline gap-1",
                ),
                rx.cond(
                    FuentesState.croma_reset != "",
                    rx.el.p(
                        "Reinicio de cuota: ",
                        rx.el.span(FuentesState.croma_reset, class_name="font-mono"),
                        class_name="mt-1 text-xs text-slate-500",
                    ),
                    rx.fragment(),
                ),
            ),
            rx.cond(
                FuentesState.croma_alerta_cuota_baja,
                rx.el.span(
                    rx.cond(
                        FuentesState.croma_remaining <= 50,
                        "Cuota crítica · respaldo HTML listo",
                        "Cuota baja · monitorear consumo",
                    ),
                    class_name=rx.cond(
                        FuentesState.croma_remaining <= 50,
                        (
                            "inline-flex items-center rounded-full border border-red-300 "
                            "bg-[#FEF3F2] px-3 py-1 text-xs font-bold text-[#B42318]"
                        ),
                        (
                            "inline-flex items-center rounded-full border border-amber-300 "
                            "bg-amber-50 px-3 py-1 text-xs font-bold text-amber-900"
                        ),
                    ),
                ),
                rx.el.span(
                    "Cuota saludable",
                    class_name=(
                        "inline-flex items-center rounded-full border border-emerald-200 "
                        "bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800"
                    ),
                ),
            ),
            class_name="flex flex-wrap items-start justify-between gap-3",
        ),
        rx.el.div(
            rx.el.div(
                style={"width": f"{FuentesState.croma_porcentaje}%"},
                class_name=rx.cond(
                    FuentesState.croma_alerta_cuota_baja,
                    rx.cond(
                        FuentesState.croma_remaining <= 50,
                        "h-2.5 rounded-full bg-[#B42318] transition-all duration-300",
                        "h-2.5 rounded-full bg-[#FF7D05] transition-all duration-300",
                    ),
                    "h-2.5 rounded-full bg-[#00293F] transition-all duration-300",
                ),
            ),
            class_name="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-slate-100",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )


def _badge_estado_run(estado: rx.Var[str]) -> rx.Component:
    base = (
        "inline-flex items-center rounded-full border px-2.5 py-0.5 "
        "text-xs font-semibold whitespace-nowrap"
    )
    return rx.match(
        estado,
        (
            "ok",
            rx.el.span(
                "OK",
                class_name=f"{base} bg-emerald-50 text-emerald-800 border-emerald-200",
            ),
        ),
        (
            "parcial",
            rx.el.span(
                "Parcial",
                class_name=f"{base} bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40",
            ),
        ),
        (
            "error",
            rx.el.span(
                "Error",
                class_name=f"{base} bg-[#FEF3F2] text-[#B42318] border-red-300",
            ),
        ),
        (
            "en_curso",
            rx.el.span(
                "En curso",
                class_name=f"{base} bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30",
            ),
        ),
        rx.el.span(
            estado,
            class_name=f"{base} bg-slate-100 text-slate-700 border-slate-300",
        ),
    )


def _fila_fuente(fuente: dict[str, Any]) -> rx.Component:
    grupo = fuente["grupo"]
    return rx.el.tr(
        rx.el.td(
            rx.el.div(
                rx.el.p(
                    fuente["nombre"],
                    class_name="text-sm font-semibold text-[#00293F]",
                ),
                rx.el.p(
                    fuente["entidad"],
                    class_name="text-xs text-slate-600",
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.span(
                fuente["tecnologia"],
                class_name="font-mono text-xs text-slate-700",
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.cond(
                fuente["activa"],
                rx.cond(
                    fuente["alerta_inactiva"],
                    rx.el.span(
                        "Sin corrida reciente",
                        class_name=(
                            "inline-flex items-center rounded-full border "
                            "border-[#FF7D05]/40 bg-[#FFF4E8] px-2.5 py-0.5 "
                            "text-xs font-semibold text-[#7A3500] whitespace-nowrap"
                        ),
                    ),
                    rx.el.span(
                        "Activa",
                        class_name=(
                            "inline-flex items-center rounded-full border "
                            "border-emerald-200 bg-emerald-50 px-2.5 py-0.5 "
                            "text-xs font-semibold text-emerald-800 whitespace-nowrap"
                        ),
                    ),
                ),
                rx.el.span(
                    "Inactiva",
                    class_name=(
                        "inline-flex items-center rounded-full border "
                        "border-slate-300 bg-slate-100 px-2.5 py-0.5 "
                        "text-xs font-semibold text-slate-700 whitespace-nowrap"
                    ),
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.div(
                rx.el.span(
                    rx.cond(
                        fuente["ultimo_ok_at"] != "",
                        fuente["ultimo_ok_at"],
                        "—",
                    ),
                    class_name="font-mono text-xs text-slate-700",
                ),
                rx.cond(
                    fuente["ultimo_error"] != "",
                    rx.el.p(
                        fuente["ultimo_error"],
                        class_name="mt-1 max-w-xs line-clamp-2 text-[11px] text-[#B42318]",
                    ),
                    rx.fragment(),
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.cond(
                fuente["requiere_actions"],
                rx.el.span(
                    "GitHub Actions",
                    class_name=(
                        "inline-flex items-center rounded-full border "
                        "border-[#0F4C6E]/30 bg-[#EAF3F8] px-3 py-1 "
                        "text-xs font-semibold text-[#00293F] whitespace-nowrap"
                    ),
                ),
                rx.cond(
                    fuente["activa"],
                    rx.el.button(
                        contenido_boton_carga(
                            FuentesState.ejecutando_ingesta
                            & (FuentesState.grupo_ejecutando == grupo),
                            "Ejecutar",
                            "Ejecutando...",
                            size=13,
                        ),
                        type="button",
                        on_click=lambda: FuentesState.ejecutar_ingesta_manual(grupo),
                        disabled=FuentesState.ejecutando_ingesta,
                        class_name=(
                            "inline-flex min-h-8 items-center rounded-full border "
                            "border-[#00293F]/20 bg-[#EDF5FA] px-3 py-1 text-xs "
                            "font-semibold text-[#00293F] hover:bg-[#DFEEF7] "
                            "disabled:opacity-50 cursor-pointer"
                        ),
                    ),
                    rx.el.span("—", class_name="text-xs text-slate-400"),
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE] transition-colors",
    )


def _fila_run(run: dict[str, Any]) -> rx.Component:
    return rx.el.tr(
        rx.el.td(
            rx.el.span(run["disparador"], class_name="font-mono text-xs text-[#00293F]"),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        rx.el.td(_badge_estado_run(run["estado"]), class_name="px-4 py-3"),
        rx.el.td(
            rx.el.span(run["inicio"], class_name="font-mono text-xs text-slate-700"),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        rx.el.td(
            rx.el.span(
                run["fuentes_procesadas"],
                " / ",
                run["fuentes_total"],
                class_name="font-mono text-xs text-slate-700",
            ),
            class_name="px-4 py-3 whitespace-nowrap",
        ),
        rx.el.td(
            rx.el.span(run["nuevos"], class_name="font-mono text-xs font-bold text-[#00293F]"),
            class_name="px-3 py-3",
        ),
        rx.el.td(
            rx.el.span(run["modificados"], class_name="font-mono text-xs text-slate-700"),
            class_name="px-3 py-3",
        ),
        rx.el.td(
            rx.el.span(run["descartados"], class_name="font-mono text-xs text-slate-700"),
            class_name="px-3 py-3",
        ),
        rx.el.td(
            rx.el.span(
                run["errores"],
                class_name=rx.cond(
                    run["errores"] > 0,
                    "font-mono text-xs font-bold text-[#B42318]",
                    "font-mono text-xs text-slate-500",
                ),
            ),
            class_name="px-3 py-3",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE] transition-colors",
    )


def _item_bitacora(item: dict[str, Any]) -> rx.Component:
    marcador = rx.match(
        item["estado"],
        (
            "ok",
            rx.el.span("✓", class_name="font-mono text-xs font-bold text-emerald-700"),
        ),
        (
            "aviso",
            rx.el.span("!", class_name="font-mono text-xs font-bold text-[#B85000]"),
        ),
        (
            "error",
            rx.el.span("✕", class_name="font-mono text-xs font-bold text-[#B42318]"),
        ),
        rx.el.span("⟳", class_name="font-mono text-xs font-bold text-[#0F4C6E]"),
    )
    return rx.el.li(
        rx.el.span(
            item["hora"],
            class_name="font-mono text-[11px] text-slate-500 shrink-0",
        ),
        marcador,
        rx.el.span(
            item["texto"],
            class_name="text-xs text-slate-700 leading-snug",
        ),
        class_name="flex items-start gap-2",
    )


def _pill_contador(etiqueta: str, valor: Any, tono: str = "neutro") -> rx.Component:
    clases = {
        "neutro": "border-[#D8E2EA] bg-[#F9FCFE] text-[#00293F]",
        "ok": "border-emerald-200 bg-emerald-50 text-emerald-900",
        "aviso": "border-[#FF7D05]/40 bg-[#FFF4E8] text-[#7A3500]",
        "error": "border-red-200 bg-[#FEF3F2] text-[#B42318]",
    }.get(tono, "border-[#D8E2EA] bg-[#F9FCFE] text-[#00293F]")
    return rx.el.span(
        etiqueta,
        ": ",
        rx.el.strong(valor, class_name="font-mono font-bold"),
        class_name=(
            f"inline-flex items-center rounded-full border px-2.5 py-0.5 "
            f"text-[11px] font-medium {clases}"
        ),
    )


def pagina_fuentes() -> rx.Component:
    """Vista de salud de fuentes, cuota Croma e ingesta manual (/fuentes)."""
    encabezado = rx.el.div(
        rx.el.div(
            rx.el.p(
                "Operación del pipeline",
                class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
            ),
            rx.el.h1(
                "Fuentes y corridas",
                class_name="viable-page-title mt-1 font-serif font-semibold text-[#00293F]",
            ),
            rx.el.p(
                (
                    "Monitorea la salud de los scrapers, la cuota de Croma API "
                    "y dispara ingestas manuales."
                ),
                class_name="mt-1 text-sm text-slate-600",
            ),
        ),
        rx.el.button(
            contenido_boton_carga(
                FuentesState.ejecutando_ingesta
                & (FuentesState.grupo_ejecutando == ""),
                "Ejecutar ingesta ahora",
                "Ejecutando ingesta...",
                icono_normal="play",
                size=16,
            ),
            type="button",
            on_click=lambda: FuentesState.ejecutar_ingesta_manual(""),
            disabled=FuentesState.ejecutando_ingesta,
            class_name=(
                "inline-flex min-h-11 items-center gap-2 rounded-full bg-[#FF7D05] "
                "px-5 py-2.5 text-sm font-bold text-[#00293F] hover:bg-[#E86F00] "
                "disabled:opacity-60 whitespace-nowrap cursor-pointer"
            ),
        ),
        class_name="flex flex-wrap items-end justify-between gap-4",
    )

    progreso = rx.cond(
        FuentesState.mostrar_panel_progreso,
        rx.el.section(
            rx.el.div(
                rx.el.div(
                    rx.cond(
                        FuentesState.ejecutando_ingesta,
                        spinner_carga(size=16, class_name="text-[#B85000]"),
                        rx.icon(  # type: ignore[operator]
                            "circle-check",
                            size=16,
                            class_name="shrink-0 text-emerald-700",
                            custom_attrs={"aria-hidden": "true"},
                        ),
                    ),
                    rx.el.span(
                        FuentesState.fase_actual,
                        class_name=(
                            "inline-flex items-center rounded-full border "
                            "border-[#00293F]/15 bg-[#EDF5FA] px-2.5 py-0.5 "
                            "text-[11px] font-semibold text-[#00293F]"
                        ),
                    ),
                    rx.el.span(
                        FuentesState.tiempo_transcurrido,
                        class_name="font-mono text-xs text-slate-500",
                    ),
                    class_name="flex flex-wrap items-center gap-2",
                ),
                rx.el.div(
                    rx.el.span(
                        FuentesState.progreso_pct,
                        "%",
                        class_name="font-mono text-sm font-bold text-[#B85000]",
                    ),
                    rx.cond(
                        FuentesState.ejecutando_ingesta,
                        rx.fragment(),
                        rx.el.button(
                            "Ocultar",
                            type="button",
                            on_click=FuentesState.ocultar_panel_progreso,
                            class_name=(
                                "rounded-full border border-slate-300 bg-white "
                                "px-2.5 py-0.5 text-[11px] font-semibold "
                                "text-slate-600 hover:bg-slate-50 cursor-pointer"
                            ),
                        ),
                    ),
                    class_name="flex items-center gap-2.5",
                ),
                class_name="flex flex-wrap items-center justify-between gap-2",
            ),
            rx.el.p(
                FuentesState.mensaje_progreso,
                class_name="mt-2 text-xs font-semibold text-[#00293F]",
            ),
            rx.el.div(
                rx.el.div(
                    style={"width": f"{FuentesState.progreso_pct}%"},
                    class_name=rx.cond(
                        FuentesState.ejecutando_ingesta,
                        (
                            "h-2.5 rounded-full bg-[#FF7D05] transition-all duration-300 "
                            "animate-pulse motion-reduce:animate-none"
                        ),
                        "h-2.5 rounded-full bg-emerald-600 transition-all duration-300",
                    ),
                ),
                class_name="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-[#EDF5FA]",
            ),
            rx.el.div(
                _pill_contador("Capturados", FuentesState.prog_capturados),
                _pill_contador("Nuevos", FuentesState.prog_nuevos, "ok"),
                _pill_contador("Analizados IA", FuentesState.prog_analizados),
                _pill_contador("Descartados", FuentesState.prog_descartados, "aviso"),
                _pill_contador("Errores", FuentesState.prog_errores, "error"),
                class_name="mt-3 flex flex-wrap items-center gap-2",
            ),
            rx.cond(
                FuentesState.bitacora_eventos.length() > 0,  # type: ignore[attr-defined]
                rx.el.div(
                    rx.el.p(
                        "Bitácora de actividad",
                        class_name=(
                            "text-[10px] font-semibold uppercase tracking-wider "
                            "text-slate-500"
                        ),
                    ),
                    rx.el.ul(
                        rx.foreach(FuentesState.bitacora_eventos, _item_bitacora),
                        class_name="mt-1.5 space-y-1",
                    ),
                    class_name="mt-3 border-t border-slate-100 pt-3",
                ),
                rx.fragment(),
            ),
            class_name="rounded-2xl border border-[#D8E2EA] bg-white p-4 shadow-xs",
        ),
        rx.fragment(),
    )

    alertas = rx.el.div(
        rx.cond(
            FuentesState.corrida_en_curso_texto != "",
            rx.el.div(
                rx.el.p(
                    FuentesState.corrida_en_curso_texto,
                    class_name="text-sm font-semibold text-[#00293F]",
                ),
                class_name="rounded-2xl border border-[#0F4C6E]/30 bg-[#EAF3F8] p-4",
            ),
            rx.fragment(),
        ),
        rx.cond(
            FuentesState.error_msg != "",
            rx.el.div(
                rx.el.p(FuentesState.error_msg, class_name="text-sm text-[#B42318]"),
                class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
                custom_attrs={"role": "alert"},
            ),
            rx.fragment(),
        ),
        rx.cond(
            FuentesState.alertas_inactividad.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.p(
                    "Fuentes activas sin corrida exitosa reciente",
                    class_name="text-xs font-bold uppercase tracking-wider text-[#7A3500]",
                ),
                rx.el.ul(
                    rx.foreach(
                        FuentesState.alertas_inactividad,
                        lambda texto: rx.el.li(
                            texto,
                            class_name="text-xs text-[#7A3500]",
                        ),
                    ),
                    class_name="mt-1.5 list-disc space-y-1 pl-5",
                ),
                class_name="rounded-2xl border border-[#FF7D05]/40 bg-[#FFF4E8] p-4",
            ),
            rx.fragment(),
        ),
        class_name="space-y-3",
    )

    tabla_fuentes = rx.el.section(
        rx.el.h2(
            "Catálogo y estado de fuentes",
            class_name="mb-3 font-serif text-xl font-semibold text-[#00293F]",
        ),
        rx.cond(
            FuentesState.fuentes.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th("Fuente", scope="col", class_name=_TH_CLS),
                            rx.el.th("Tecnología", scope="col", class_name=_TH_CLS),
                            rx.el.th("Estado", scope="col", class_name=_TH_CLS),
                            rx.el.th("Último éxito / Error", scope="col", class_name=_TH_CLS),
                            rx.el.th("Acción", scope="col", class_name=_TH_CLS),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(rx.foreach(FuentesState.fuentes, _fila_fuente)),
                    class_name="w-full text-sm",
                ),
                class_name="overflow-x-auto rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
            ),
            rx.el.div(
                rx.el.p(
                    "No hay fuentes registradas para mostrar.",
                    class_name="text-sm font-semibold text-[#00293F]",
                ),
                class_name=(
                    "rounded-2xl border border-dashed border-[#D8E2EA] "
                    "bg-[#F9FCFE] p-8 text-center"
                ),
            ),
        ),
    )

    tabla_runs = rx.el.section(
        rx.el.h2(
            "Últimas corridas",
            class_name="mb-3 font-serif text-xl font-semibold text-[#00293F]",
        ),
        rx.cond(
            FuentesState.runs.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th("Disparador", scope="col", class_name=_TH_CLS),
                            rx.el.th("Estado", scope="col", class_name=_TH_CLS),
                            rx.el.th("Inicio", scope="col", class_name=_TH_CLS),
                            rx.el.th("Fuentes", scope="col", class_name=_TH_CLS),
                            rx.el.th("Nuevos", scope="col", class_name=_TH_CLS),
                            rx.el.th("Modif.", scope="col", class_name=_TH_CLS),
                            rx.el.th("Descart.", scope="col", class_name=_TH_CLS),
                            rx.el.th("Errores", scope="col", class_name=_TH_CLS),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(rx.foreach(FuentesState.runs, _fila_run)),
                    class_name="w-full text-sm",
                ),
                class_name="overflow-x-auto rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
            ),
            rx.el.div(
                rx.el.p(
                    "Todavía no se han registrado corridas.",
                    class_name="text-sm font-semibold text-[#00293F]",
                ),
                class_name=(
                    "rounded-2xl border border-dashed border-[#D8E2EA] "
                    "bg-[#F9FCFE] p-8 text-center"
                ),
            ),
        ),
    )

    contenido = rx.el.div(
        encabezado,
        progreso,
        _tarjeta_croma(),
        alertas,
        tabla_fuentes,
        tabla_runs,
        class_name="space-y-5",
    )
    return platform_shell(contenido, pagina_activa="fuentes")
