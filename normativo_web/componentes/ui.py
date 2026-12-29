"""Componentes UI compartidos para feedback visual y estados de carga."""

from __future__ import annotations

from typing import Any

import reflex as rx


def spinner_carga(size: int = 16, class_name: str = "") -> rx.Component:
    """Icono de carga animado respetando `prefers-reduced-motion`."""
    clases = f"shrink-0 animate-spin motion-reduce:animate-none {class_name}".strip()
    return rx.icon(  # type: ignore[operator]
        "loader-circle",
        size=size,
        class_name=clases,
        custom_attrs={"aria-hidden": "true"},
    )


def contenido_boton_carga(
    cargando: Any,
    texto_normal: Any,
    texto_cargando: Any,
    *,
    icono_normal: str | None = None,
    size: int = 15,
) -> rx.Component:
    """Contenido interno de botón que alterna icono/texto normal y spinner."""
    contenido_normal = (
        rx.el.span(
            rx.icon(  # type: ignore[operator]
                icono_normal,
                size=size,
                class_name="shrink-0",
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.span(texto_normal),
            class_name="inline-flex items-center justify-center gap-2",
        )
        if icono_normal
        else rx.el.span(
            texto_normal,
            class_name="inline-flex items-center justify-center gap-2",
        )
    )
    return rx.cond(
        cargando,
        rx.el.span(
            spinner_carga(size=size),
            rx.el.span(texto_cargando),
            class_name="inline-flex items-center justify-center gap-2",
        ),
        contenido_normal,
    )
