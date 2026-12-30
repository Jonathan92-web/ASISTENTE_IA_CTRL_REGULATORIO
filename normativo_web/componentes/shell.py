"""Shell principal de la plataforma (Sidebar + Drawer móvil + Topbar) — DESIGN.md §4."""

import reflex as rx

from normativo_web.componentes.logo import viable_logo
from normativo_web.estado.sesion import SesionState

_GRUPOS_NAVEGACION: list[tuple[str, list[tuple[str, str, str, str]]]] = [
    (
        "Panorama",
        [
            ("inicio", "Inicio", "/", "layout-dashboard"),
        ],
    ),
    (
        "Consulta",
        [
            ("inventario", "Inventario normativo", "/inventario", "book-open"),
            ("proyectos", "Proyectos regulatorios", "/proyectos", "file-clock"),
            ("actos_particulares", "Actos particulares", "/actos-particulares", "building-2"),
            ("proyectos_ley", "Proyectos de ley", "/proyectos-ley", "scale"),
        ],
    ),
    (
        "Análisis",
        [
            ("trazabilidad", "Trazabilidad", "/trazabilidad", "git-branch"),
            ("balance", "Balance Anual", "/balance", "bar-chart-3"),
        ],
    ),
    (
        "Operación",
        [
            ("bandeja", "Bandeja de revisión", "/bandeja", "inbox"),
            ("descartados", "Descartados", "/descartados", "archive-x"),
            ("cargar", "Cargar documento", "/cargar", "upload"),
            ("fuentes", "Fuentes", "/fuentes", "radar"),
            ("exportar", "Exportar Excel", "/exportar", "file-spreadsheet"),
            ("boletines", "Boletines y Productos", "/boletines", "newspaper"),
            ("admin", "Admin", "/admin", "shield-check"),
        ],
    ),
]

_ATAJO_BUSQUEDA_JS = """
(function() {
  if (window.__viableShortcutReady) return;
  window.__viableShortcutReady = true;
  window.addEventListener('keydown', function(event) {
    if (event.key !== '/') return;
    var target = event.target;
    var tag = target && target.tagName ? target.tagName.toLowerCase() : '';
    var esEditable = tag === 'input' || tag === 'textarea' || tag === 'select';
    if (esEditable || (target && target.isContentEditable)) {
      return;
    }
    var input = document.getElementById('global-search-input');
    if (input) {
      event.preventDefault();
      input.focus();
      if (typeof input.select === 'function') input.select();
    }
  });
})();
"""


def _item_navegacion(
    clave: str,
    etiqueta: str,
    ruta: str,
    icono: str,
    pagina_activa: str,
    cerrar_drawer: bool = False,
) -> rx.Component:
    es_activo = clave == pagina_activa
    if es_activo:
        clases_item = (
            "flex items-center gap-3 rounded-r-xl border-l-4 border-[#FF7D05] "
            "bg-white/[0.11] px-3.5 py-2.5 text-sm font-semibold text-white "
            "transition-colors"
        )
        clase_icono = "text-[#FF7D05] shrink-0"
    else:
        clases_item = (
            "flex items-center gap-3 rounded-r-xl border-l-4 border-transparent "
            "px-3.5 py-2.5 text-sm font-medium text-slate-200 "
            "hover:bg-white/[0.06] hover:text-white transition-colors"
        )
        clase_icono = "text-slate-300 shrink-0"

    enlace = rx.el.a(
        rx.icon(  # type: ignore[operator]
            icono,
            size=18,
            class_name=clase_icono,
            custom_attrs={"aria-hidden": "true"},
        ),
        rx.el.span(etiqueta, class_name="truncate"),
        href=ruta,
        class_name=clases_item,
        on_click=SesionState.cerrar_drawer if cerrar_drawer else None,
        custom_attrs={"aria-current": "page"} if es_activo else {},
    )
    return enlace


def _contenido_sidebar(pagina_activa: str, es_drawer: bool = False) -> rx.Component:
    secciones = [
        rx.el.div(
            rx.el.p(
                titulo_grupo,
                class_name=(
                    "px-4 pb-1.5 text-[11px] font-semibold uppercase "
                    "tracking-[0.16em] text-slate-300/80"
                ),
            ),
            rx.el.div(
                *[
                    _item_navegacion(
                        clave,
                        etiqueta,
                        ruta,
                        icono,
                        pagina_activa,
                        cerrar_drawer=es_drawer,
                    )
                    for clave, etiqueta, ruta, icono in items
                ],
                class_name="space-y-0.5",
            ),
            class_name="space-y-1",
        )
        for titulo_grupo, items in _GRUPOS_NAVEGACION
    ]

    cabecera = rx.el.div(
        rx.el.a(
            viable_logo("dark", "sm" if es_drawer else "md"),
            href="/",
            class_name="inline-flex items-center focus-visible:outline-none",
            on_click=SesionState.cerrar_drawer if es_drawer else None,
        ),
        rx.el.button(
            rx.icon(  # type: ignore[operator]
                "x",
                size=20,
                custom_attrs={"aria-hidden": "true"},
            ),
            type="button",
            on_click=SesionState.cerrar_drawer,
            class_name=(
                "inline-flex h-10 w-10 items-center justify-center rounded-xl "
                "bg-white/10 text-white hover:bg-white/20 transition-colors"
            ),
            custom_attrs={"aria-label": "Cerrar menú de navegación"},
        )
        if es_drawer
        else rx.fragment(),
        class_name=(
            "flex items-center justify-between border-b border-white/10 px-5 py-5"
        ),
    )

    footer_usuario = rx.el.div(
        rx.el.div(
            rx.el.div(
                SesionState.iniciales,
                class_name=(
                    "h-10 w-10 rounded-full bg-[#FF7D05] text-[#00293F] "
                    "font-bold text-sm flex items-center justify-center shrink-0"
                ),
            ),
            rx.el.div(
                rx.el.p(
                    SesionState.nombre,
                    class_name="truncate text-sm font-semibold text-white",
                ),
                rx.el.span(
                    SesionState.rol,
                    class_name=(
                        "mt-0.5 inline-flex items-center rounded-full "
                        "bg-white/10 px-2 py-0.5 text-[11px] font-medium "
                        "text-slate-200 capitalize"
                    ),
                ),
                class_name="min-w-0 flex-1",
            ),
            class_name="flex items-center gap-3",
        ),
        rx.el.button(
            rx.icon(  # type: ignore[operator]
                "log-out",
                size=16,
                class_name="shrink-0",
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.span("Cerrar sesión"),
            type="button",
            on_click=SesionState.cerrar_sesion,
            class_name=(
                "mt-3 flex min-h-10 w-full items-center justify-center gap-2 "
                "rounded-full border border-white/15 bg-white/5 px-4 py-2 "
                "text-xs font-semibold text-slate-100 hover:bg-white/15 "
                "transition-colors cursor-pointer"
            ),
        ),
        class_name="border-t border-white/10 bg-[#001B2B]/60 p-4",
    )

    return rx.el.div(
        cabecera,
        rx.el.nav(
            *secciones,
            class_name="viable-sidebar-nav flex-1 overflow-y-auto px-2 py-4 space-y-5",
            custom_attrs={"aria-label": "Navegación principal"},
        ),
        footer_usuario,
        class_name="flex h-full flex-col bg-[#00293F]",
    )


def _drawer_movil(pagina_activa: str) -> rx.Component:
    return rx.cond(
        SesionState.drawer_abierto,
        rx.el.div(
            rx.el.div(
                class_name="fixed inset-0 bg-[#00111C]/60 backdrop-blur-[1px]",
                on_click=SesionState.cerrar_drawer,
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.aside(
                _contenido_sidebar(pagina_activa, es_drawer=True),
                class_name=(
                    "relative z-10 h-full w-[min(20rem,84dvw)] max-w-full "
                    "shadow-2xl"
                ),
            ),
            class_name="fixed inset-0 z-50 flex lg:hidden",
            custom_attrs={"role": "dialog", "aria-modal": "true"},
        ),
        rx.fragment(),
    )


def _topbar() -> rx.Component:
    return rx.el.header(
        rx.el.div(
            rx.el.div(
                rx.el.button(
                    rx.icon(  # type: ignore[operator]
                        "menu",
                        size=20,
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    type="button",
                    on_click=SesionState.toggle_drawer,
                    class_name=(
                        "inline-flex h-10 w-10 items-center justify-center rounded-xl "
                        "border border-[#D8E2EA] bg-white text-[#00293F] "
                        "hover:bg-[#EDF5FA] lg:hidden shrink-0 cursor-pointer"
                    ),
                    custom_attrs={"aria-label": "Abrir menú de navegación"},
                ),
                rx.el.form(
                    rx.el.div(
                        rx.icon(  # type: ignore[operator]
                            "search",
                            size=16,
                            class_name=(
                                "pointer-events-none absolute left-3.5 top-1/2 "
                                "-translate-y-1/2 text-slate-500"
                            ),
                            custom_attrs={"aria-hidden": "true"},
                        ),
                        rx.el.input(
                            id="global-search-input",
                            name="q",
                            type="search",
                            value=SesionState.busqueda_global,
                            on_change=SesionState.set_busqueda_global,
                            placeholder="Buscar norma, número o entidad... ( / )",
                            class_name=(
                                "w-full rounded-full border border-[#D8E2EA] "
                                "bg-[#F9FCFE] py-2 pl-10 pr-4 text-sm text-[#00293F] "
                                "placeholder:text-slate-500 focus:border-[#00293F] "
                                "focus:bg-white focus:outline-none transition-colors"
                            ),
                        ),
                        class_name="relative w-full",
                    ),
                    on_submit=SesionState.ejecutar_busqueda_global,
                    class_name="w-full max-w-md",
                ),
                class_name="flex flex-1 items-center gap-3 min-w-0",
            ),
            rx.el.div(
                rx.el.a(
                    rx.icon(  # type: ignore[operator]
                        "inbox",
                        size=15,
                        class_name="shrink-0",
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    rx.el.span("Bandeja"),
                    href="/bandeja",
                    class_name=(
                        "inline-flex items-center gap-1.5 rounded-full "
                        "border border-[#00293F]/20 bg-[#EDF5FA] px-3.5 py-2 "
                        "text-xs font-semibold text-[#00293F] hover:bg-[#DFEEF7] "
                        "transition-colors whitespace-nowrap"
                    ),
                ),
                rx.el.a(
                    rx.icon(  # type: ignore[operator]
                        "book-open",
                        size=15,
                        class_name="shrink-0",
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    rx.el.span("Inventario"),
                    href="/inventario",
                    class_name=(
                        "inline-flex items-center gap-1.5 rounded-full "
                        "bg-[#00293F] px-3.5 py-2 text-xs font-semibold "
                        "text-white hover:bg-[#003A59] transition-colors "
                        "whitespace-nowrap"
                    ),
                ),
                class_name="hidden sm:flex items-center gap-2 shrink-0",
            ),
            class_name=(
                "mx-auto flex max-w-7xl items-center justify-between "
                "gap-4 px-4 py-3 sm:px-6 lg:px-8"
            ),
        ),
        class_name="sticky top-0 z-20 border-b border-[#D8E2EA] bg-white/95 backdrop-blur-sm",
    )


def platform_shell(contenido: rx.Component, pagina_activa: str) -> rx.Component:
    """Envuelve una página autenticada con la barra lateral, drawer móvil y topbar."""
    return rx.el.div(
        rx.script(_ATAJO_BUSQUEDA_JS),
        rx.el.a(
            "Saltar al contenido principal",
            href="#main-content",
            class_name="skip-link",
        ),
        rx.el.aside(
            _contenido_sidebar(pagina_activa, es_drawer=False),
            class_name=(
                "hidden lg:flex lg:w-72 lg:fixed lg:inset-y-0 lg:left-0 "
                "bg-[#00293F] shadow-xl z-30 flex-col"
            ),
        ),
        _drawer_movil(pagina_activa),
        rx.el.div(
            _topbar(),
            rx.el.main(
                rx.el.div(
                    contenido,
                    class_name="mx-auto max-w-7xl space-y-6",
                ),
                id="main-content",
                tab_index=-1,
                class_name="workspace-container focus:outline-none",
            ),
            class_name="lg:pl-72 flex min-h-dvh flex-col bg-[#F4F8FB]",
        ),
        class_name="min-h-dvh bg-[#F4F8FB] text-[#00293F] font-sans",
    )
