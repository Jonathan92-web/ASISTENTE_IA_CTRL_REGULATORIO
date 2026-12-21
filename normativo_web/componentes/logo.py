"""Logotipo oficial de VIABLE Consultores (DESIGN.md §1)."""

import reflex as rx

from normativo_web.estilos import VIABLE_LOGO_DARK_BASE, VIABLE_NAVY, VIABLE_ORANGE

_TAMANOS: dict[str, dict[str, str]] = {
    "sm": {
        "svg": "h-7 w-7",
        "wordmark": "text-lg leading-none",
        "sub": "text-[8px] leading-none",
        "gap": "gap-2",
    },
    "md": {
        "svg": "h-8 w-8",
        "wordmark": "text-xl leading-none",
        "sub": "text-[9px] leading-none",
        "gap": "gap-2.5",
    },
    "lg": {
        "svg": "h-10 w-10",
        "wordmark": "text-2xl leading-none",
        "sub": "text-[10px] leading-none",
        "gap": "gap-3",
    },
}


def viable_logo(variant: str = "dark", size: str = "md") -> rx.Component:
    """Renderiza el isotipo SVG 40x40 y el wordmark oficial VIABLE Consultores."""
    es_oscuro = variant != "light"
    escala = _TAMANOS.get(size, _TAMANOS["md"])

    fondo_isotipo = VIABLE_LOGO_DARK_BASE if es_oscuro else VIABLE_NAVY
    clase_wordmark = "text-white" if es_oscuro else "text-[#00293F]"
    clase_sub = "text-slate-300" if es_oscuro else "text-slate-600"

    isotipo = rx.el.svg(
        rx.el.svg.rect(width="40", height="40", rx="10", fill=fondo_isotipo),
        rx.el.svg.path(
            d="M11 13.5L18.6 28.5H21.4L29 13.5H24.6L20 23.1L15.4 13.5H11Z",
            fill="#FFFFFF",
        ),
        rx.el.svg.circle(cx="20", cy="11", r="3.4", fill=VIABLE_ORANGE),
        rx.el.svg.path(
            d="M25.5 9.2C27.4 10.1 28.8 11.7 29.4 13.7",
            stroke=VIABLE_ORANGE,
            stroke_width="2",
            stroke_linecap="round",
        ),
        view_box="0 0 40 40",
        width="40",
        height="40",
        fill="none",
        class_name=f"{escala['svg']} shrink-0",
        custom_attrs={"aria-hidden": "true"},
    )

    return rx.el.div(
        isotipo,
        rx.el.div(
            rx.el.span(
                "viable",
                class_name=f"font-bold tracking-tight {escala['wordmark']} {clase_wordmark}",
            ),
            rx.el.span(
                "CONSULTORES",
                class_name=(
                    f"font-semibold uppercase tracking-[0.22em] "
                    f"{escala['sub']} {clase_sub} mt-0.5"
                ),
            ),
            class_name="flex flex-col",
        ),
        class_name=f"inline-flex items-center {escala['gap']} select-none",
    )
