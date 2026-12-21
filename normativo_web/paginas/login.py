"""Página de inicio de sesión split-layout (T046, DESIGN.md §4)."""

from __future__ import annotations

import reflex as rx

from normativo_web.componentes.logo import viable_logo
from normativo_web.estado.sesion import SesionState


def _motivo_geometrico_eolico() -> rx.Component:
    """Emblema geométrico sutil de fondo para el panel institucional desktop."""
    return rx.el.svg(
        rx.el.circle(
            cx="220", cy="220", r="170", stroke="#E3F0F8", stroke_width="1.5", fill="none"
        ),
        rx.el.circle(cx="220", cy="220", r="115", stroke="#E3F0F8", stroke_width="1", fill="none"),
        rx.el.path(
            d="M220 220 C215 150, 232 95, 255 48 C242 115, 240 165, 220 220 Z",
            fill="#E3F0F8",
        ),
        rx.el.path(
            d="M220 220 C162 255, 110 272, 58 275 C118 242, 165 225, 220 220 Z",
            fill="#E3F0F8",
        ),
        rx.el.path(
            d="M220 220 C282 255, 326 290, 368 336 C312 292, 268 258, 220 220 Z",
            fill="#FF7D05",
        ),
        rx.el.circle(cx="220", cy="220", r="14", fill="#FF7D05"),
        view_box="0 0 440 440",
        fill="none",
        class_name=(
            "pointer-events-none absolute -right-12 -bottom-12 "
            "h-[420px] w-[420px] opacity-10"
        ),
        custom_attrs={"aria-hidden": "true"},
    )


def _panel_institucional() -> rx.Component:
    """Panel izquierdo visible en desktop con identidad VIABLE Consultores."""
    return rx.el.section(
        rx.el.div(
            class_name=(
                "pointer-events-none absolute -left-24 -top-24 h-80 w-80 "
                "rounded-full bg-[#0A4668]/50 blur-3xl"
            ),
            custom_attrs={"aria-hidden": "true"},
        ),
        rx.el.div(
            class_name=(
                "pointer-events-none absolute inset-x-0 bottom-0 h-56 "
                "bg-gradient-to-t from-[#001B2B]/70 to-transparent"
            ),
            custom_attrs={"aria-hidden": "true"},
        ),
        _motivo_geometrico_eolico(),
        rx.el.div(
            viable_logo("dark", "lg"),
            rx.el.div(
                rx.el.p(
                    "Control Normativo Energético",
                    class_name=(
                        "text-xs font-semibold uppercase tracking-[0.18em] "
                        "text-[#FF7D05]"
                    ),
                ),
                rx.el.h2(
                    "Inteligencia regulatoria con trazabilidad y criterio humano.",
                    class_name=(
                        "mt-3 font-serif text-3xl xl:text-4xl font-semibold "
                        "leading-[1.18] text-white"
                    ),
                ),
                rx.el.p(
                    (
                        "Plataforma central de captura, análisis asistido por IA, "
                        "revisión editorial y consulta ejecutiva de normativa del "
                        "sector energético colombiano."
                    ),
                    class_name="mt-4 max-w-md text-sm leading-relaxed text-slate-200",
                ),
                class_name="mt-16",
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.span(
                        "Cobertura",
                        class_name="text-[11px] uppercase tracking-wider text-slate-300",
                    ),
                    rx.el.p(
                        "CREG · MME · UPME · SSPD · Congreso · Gestor",
                        class_name="mt-1 font-mono text-xs text-white",
                    ),
                    class_name="rounded-xl border border-white/10 bg-white/5 px-4 py-3",
                ),
                rx.el.p(
                    "VIABLE Consultores · Colombia",
                    class_name="text-xs text-slate-300/80",
                ),
                class_name="mt-auto space-y-4 pt-12",
            ),
            class_name="relative z-10 flex h-full flex-col justify-between p-10 xl:p-14",
        ),
        class_name=(
            "relative hidden overflow-hidden bg-[#00293F] text-white "
            "lg:order-1 lg:col-span-6 lg:flex lg:flex-col"
        ),
    )


def _formulario_login() -> rx.Component:
    """Tarjeta de autenticación con prioridad móvil (arriba en pantallas pequeñas)."""
    alerta_error = rx.cond(
        SesionState.error_login != "",
        rx.el.div(
            rx.icon(  # type: ignore[operator]
                "circle-alert",
                size=18,
                class_name="shrink-0 text-[#B42318] mt-0.5",
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.p(
                SesionState.error_login,
                class_name="text-sm font-medium text-[#B42318]",
            ),
            class_name=(
                "flex items-start gap-2.5 rounded-xl border border-red-300 "
                "bg-[#FEF3F2] p-3.5"
            ),
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )

    return rx.el.section(
        rx.el.div(
            rx.el.div(
                viable_logo("light", "md"),
                class_name="mb-6 flex justify-center lg:hidden",
            ),
            rx.el.div(
                rx.el.p(
                    "Acceso seguro",
                    class_name=(
                        "text-xs font-semibold uppercase tracking-[0.16em] "
                        "text-[#B85000]"
                    ),
                ),
                rx.el.h1(
                    "Iniciar sesión",
                    class_name=(
                        "mt-1 font-serif text-3xl font-semibold tracking-tight "
                        "text-[#00293F]"
                    ),
                ),
                rx.el.p(
                    "Ingresa con tus credenciales corporativas para acceder al Control Normativo.",
                    class_name="mt-2 text-sm text-slate-600",
                ),
                rx.el.form(
                    alerta_error,
                    rx.el.div(
                        rx.el.label(
                            "Correo electrónico",
                            html_for="login-correo",
                            class_name="block text-sm font-semibold text-[#00293F]",
                        ),
                        rx.el.input(
                            id="login-correo",
                            name="correo",
                            type="email",
                            value=SesionState.login_correo,
                            on_change=SesionState.set_login_correo,
                            placeholder="nombre@viableconsultores.com",
                            auto_complete="email",
                            required=True,
                            class_name="viable-input mt-1.5 w-full px-3.5",
                        ),
                        class_name="viable-field",
                    ),
                    rx.el.div(
                        rx.el.label(
                            "Contraseña",
                            html_for="login-contrasena",
                            class_name="block text-sm font-semibold text-[#00293F]",
                        ),
                        rx.el.input(
                            id="login-contrasena",
                            name="contrasena",
                            type="password",
                            value=SesionState.login_contrasena,
                            on_change=SesionState.set_login_contrasena,
                            placeholder="Ingresa tu contraseña",
                            auto_complete="current-password",
                            required=True,
                            class_name="viable-input mt-1.5 w-full px-3.5",
                        ),
                        class_name="viable-field",
                    ),
                    rx.el.button(
                        rx.cond(
                            SesionState.cargando_login,
                            rx.el.span(
                                "Ingresando...",
                                class_name="inline-flex items-center gap-2",
                            ),
                            rx.el.span(
                                "Iniciar sesión",
                                class_name="inline-flex items-center gap-2",
                            ),
                        ),
                        type="submit",
                        disabled=SesionState.cargando_login,
                        class_name=(
                            "inline-flex min-h-12 w-full items-center justify-center "
                            "rounded-full bg-[#FF7D05] px-6 py-3 text-sm font-bold "
                            "text-[#00293F] shadow-sm transition-colors "
                            "hover:bg-[#e86f00] disabled:opacity-60 cursor-pointer"
                        ),
                    ),
                    on_submit=SesionState.iniciar_sesion,
                    class_name="mt-6 space-y-5",
                ),
                class_name=(
                    "rounded-2xl bg-white p-6 sm:p-8 lg:border lg:border-[#D8E2EA] "
                    "lg:shadow-[0_20px_50px_-24px_rgba(0,41,63,0.18)]"
                ),
            ),
            rx.el.p(
                "El acceso está restringido a usuarios autorizados con perfil activo.",
                class_name="mt-5 text-center text-xs text-slate-600",
            ),
            class_name="mx-auto w-full max-w-md",
        ),
        class_name=(
            "order-1 flex flex-col justify-center px-4 py-10 sm:px-6 "
            "lg:order-2 lg:col-span-6 lg:px-12"
        ),
    )


def pagina_login() -> rx.Component:
    """Vista de autenticación split layout."""
    return rx.el.main(
        rx.el.div(
            _formulario_login(),
            _panel_institucional(),
            class_name="grid min-h-dvh grid-cols-1 bg-[#F4F8FB] lg:grid-cols-12",
        ),
        class_name="min-h-dvh bg-[#F4F8FB] text-[#00293F] font-sans",
    )
