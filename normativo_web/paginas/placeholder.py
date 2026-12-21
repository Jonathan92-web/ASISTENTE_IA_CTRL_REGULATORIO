"""Página de marcador de posición para módulos del Paso 5B (DESIGN.md §5)."""

import reflex as rx

from normativo_web.componentes.shell import platform_shell


def pagina_placeholder(
    titulo: str,
    descripcion: str,
    pagina_activa: str,
    fase: str = "Paso 5B",
) -> rx.Component:
    """Renderiza una vista de módulo en construcción dentro del shell corporativo."""
    cuerpo = rx.el.div(
        rx.el.div(
            rx.el.p(
                fase,
                class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
            ),
            rx.el.h1(
                titulo,
                class_name="viable-page-title font-serif font-semibold text-[#00293F] mt-1",
            ),
            rx.el.p(
                descripcion,
                class_name="text-sm text-slate-600 max-w-2xl mt-2",
            ),
            class_name="space-y-1",
        ),
        rx.el.div(
            rx.el.div(
                rx.icon(  # type: ignore[operator]
                    "construction",
                    size=32,
                    class_name="mx-auto text-slate-400",
                    custom_attrs={"aria-hidden": "true"},
                ),
                class_name="mb-3",
            ),
            rx.el.h2(
                "Módulo en preparación",
                class_name="text-sm font-semibold text-[#00293F]",
            ),
            rx.el.p(
                f"Esta vista se habilitará en {fase}. Mientras tanto, puedes volver "
                "al panel de inicio o gestionar documentos pendientes en la bandeja.",
                class_name="mt-1.5 text-sm text-slate-600 max-w-lg mx-auto",
            ),
            rx.el.div(
                rx.el.a(
                    rx.icon(  # type: ignore[operator]
                        "layout-dashboard",
                        size=16,
                        class_name="shrink-0",
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    rx.el.span("Volver al inicio"),
                    href="/",
                    class_name=(
                        "inline-flex min-h-11 items-center justify-center gap-2 "
                        "rounded-full border border-[#00293F]/20 bg-[#EDF5FA] "
                        "px-5 py-2 text-sm font-semibold text-[#00293F] "
                        "hover:bg-[#DFEEF7] transition-colors"
                    ),
                ),
                rx.el.a(
                    rx.icon(  # type: ignore[operator]
                        "inbox",
                        size=16,
                        class_name="shrink-0",
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    rx.el.span("Ir a la bandeja"),
                    href="/bandeja",
                    class_name=(
                        "inline-flex min-h-11 items-center justify-center gap-2 "
                        "rounded-full bg-[#FF7D05] px-5 py-2 text-sm font-bold "
                        "text-[#00293F] hover:bg-[#E86F00] transition-colors shadow-xs"
                    ),
                ),
                class_name="mt-6 flex flex-wrap items-center justify-center gap-3",
            ),
            class_name=(
                "rounded-xl border border-dashed border-[#D8E2EA] "
                "bg-[#F9FCFE] p-8 sm:p-10 text-center"
            ),
        ),
        class_name="space-y-6",
    )
    return platform_shell(cuerpo, pagina_activa=pagina_activa)
