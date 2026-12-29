"""Consola de administración de usuarios y fuentes (T055, DESIGN.md §5)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.badges import badge_rol
from normativo_web.componentes.shell import platform_shell
from normativo_web.componentes.ui import contenido_boton_carga
from normativo_web.estado.admin import AdminState

_TH_CLS = (
    "px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-white"
)


def _boton_tab_admin(clave: str, etiqueta: str) -> rx.Component:
    activa = AdminState.tab_activa == clave
    return rx.el.button(
        etiqueta,
        type="button",
        on_click=lambda: AdminState.set_tab_activa(clave),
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


def _fila_usuario(usuario: dict[str, Any]) -> rx.Component:
    uid = usuario["id"]
    activo = usuario["activo"]
    return rx.el.tr(
        rx.el.td(
            rx.el.div(
                rx.el.p(
                    usuario["nombre"],
                    class_name="text-sm font-semibold text-[#00293F]",
                ),
                rx.el.p(
                    usuario["email"],
                    class_name="text-xs text-slate-600",
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.span(
                usuario["iniciales"],
                class_name="font-mono text-xs font-bold text-[#00293F]",
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.div(
                badge_rol(usuario["rol"]),
                rx.el.select(
                    rx.el.option("Analista", value="analista"),
                    rx.el.option("Revisor", value="revisor"),
                    rx.el.option("Lector", value="lector"),
                    rx.el.option("Admin", value="admin"),
                    value=usuario["rol"],
                    on_change=lambda v: AdminState.cambiar_rol_usuario(uid, v),
                    disabled=AdminState.accion_en_curso != "",
                    class_name="viable-input mt-1.5 min-h-9 bg-white px-2.5 text-xs",
                ),
                class_name="flex flex-col items-start",
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.cond(
                activo,
                rx.el.span(
                    "Activo",
                    class_name=(
                        "inline-flex items-center rounded-full border border-emerald-200 "
                        "bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800"
                    ),
                ),
                rx.el.span(
                    "Inactivo",
                    class_name=(
                        "inline-flex items-center rounded-full border border-slate-300 "
                        "bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700"
                    ),
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.button(
                contenido_boton_carga(
                    AdminState.accion_en_curso == f"toggle_usr:{uid}",
                    rx.cond(activo, "Desactivar", "Activar"),
                    "Actualizando...",
                    size=13,
                ),
                type="button",
                on_click=lambda: AdminState.toggle_usuario_activo(uid, activo),
                disabled=AdminState.accion_en_curso != "",
                class_name=(
                    "inline-flex min-h-8 items-center rounded-full border "
                    "border-slate-300 bg-white px-3 py-1 text-xs font-semibold "
                    "text-[#00293F] hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE] transition-colors",
    )


def _seccion_usuarios() -> rx.Component:
    label_cls = "block text-xs font-semibold uppercase tracking-wider text-slate-600"
    return rx.el.div(
        rx.el.section(
            rx.el.h2(
                "Invitar usuario",
                class_name="font-serif text-lg font-semibold text-[#00293F]",
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.label("Correo electrónico", html_for="inv-email", class_name=label_cls),
                    rx.el.input(
                        id="inv-email",
                        type="email",
                        value=AdminState.inv_email,
                        on_change=AdminState.set_inv_email,
                        placeholder="nombre@viable.com.co",
                        class_name="viable-input mt-1 w-full px-3",
                    ),
                ),
                rx.el.div(
                    rx.el.label("Nombre completo", html_for="inv-nombre", class_name=label_cls),
                    rx.el.input(
                        id="inv-nombre",
                        type="text",
                        value=AdminState.inv_nombre,
                        on_change=AdminState.set_inv_nombre,
                        placeholder="Nombre Apellido",
                        class_name="viable-input mt-1 w-full px-3",
                    ),
                ),
                rx.el.div(
                    rx.el.label("Iniciales", html_for="inv-iniciales", class_name=label_cls),
                    rx.el.input(
                        id="inv-iniciales",
                        type="text",
                        value=AdminState.inv_iniciales,
                        on_change=AdminState.set_inv_iniciales,
                        placeholder="NA",
                        class_name="viable-input mt-1 w-full px-3 font-mono uppercase",
                    ),
                ),
                rx.el.div(
                    rx.el.label("Rol inicial", html_for="inv-rol", class_name=label_cls),
                    rx.el.select(
                        rx.el.option("Analista", value="analista"),
                        rx.el.option("Revisor", value="revisor"),
                        rx.el.option("Lector", value="lector"),
                        rx.el.option("Admin", value="admin"),
                        id="inv-rol",
                        value=AdminState.inv_rol,
                        on_change=AdminState.set_inv_rol,
                        class_name="viable-input mt-1 w-full bg-white px-3 text-sm",
                    ),
                ),
                class_name="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4",
            ),
            rx.el.div(
                rx.el.button(
                    contenido_boton_carga(
                        AdminState.accion_en_curso == "invitar",
                        "Enviar invitación",
                        "Enviando...",
                        size=14,
                    ),
                    type="button",
                    on_click=AdminState.invitar_usuario,
                    disabled=AdminState.accion_en_curso != "",
                    class_name=(
                        "inline-flex min-h-10 items-center rounded-full bg-[#FF7D05] "
                        "px-5 py-2 text-xs font-bold text-[#00293F] hover:bg-[#E86F00] "
                        "disabled:opacity-60 cursor-pointer"
                    ),
                ),
                class_name="mt-4 flex justify-end",
            ),
            class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
        ),
        rx.el.section(
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th("Usuario", scope="col", class_name=_TH_CLS),
                            rx.el.th("Iniciales", scope="col", class_name=_TH_CLS),
                            rx.el.th("Rol", scope="col", class_name=_TH_CLS),
                            rx.el.th("Estado", scope="col", class_name=_TH_CLS),
                            rx.el.th("Acción", scope="col", class_name=_TH_CLS),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(rx.foreach(AdminState.usuarios, _fila_usuario)),
                    class_name="w-full text-sm",
                ),
                class_name="overflow-x-auto rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
            ),
        ),
        class_name="space-y-5",
    )


def _fila_fuente_admin(fuente: dict[str, Any]) -> rx.Component:
    fid = fuente["id"]
    activa = fuente["activa"]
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
            rx.el.div(
                rx.el.p(
                    fuente["grupo"],
                    class_name="font-mono text-xs text-[#00293F]",
                ),
                rx.el.p(
                    fuente["tecnologia"],
                    class_name="font-mono text-[11px] text-slate-500",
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
                        "border-[#0F4C6E]/30 bg-[#EAF3F8] px-2.5 py-0.5 "
                        "text-xs font-semibold text-[#00293F] whitespace-nowrap"
                    ),
                ),
                rx.el.span(
                    "Ligera",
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
            rx.cond(
                activa,
                rx.el.span(
                    "Activa",
                    class_name=(
                        "inline-flex items-center rounded-full border border-emerald-200 "
                        "bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800"
                    ),
                ),
                rx.el.span(
                    "Inactiva",
                    class_name=(
                        "inline-flex items-center rounded-full border border-slate-300 "
                        "bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700"
                    ),
                ),
            ),
            class_name="px-4 py-3 align-top",
        ),
        rx.el.td(
            rx.el.div(
                rx.el.button(
                    "Editar",
                    type="button",
                    on_click=lambda: AdminState.iniciar_edicion_fuente(fid),
                    class_name=(
                        "min-h-8 rounded-full border border-[#00293F]/20 bg-[#EDF5FA] "
                        "px-3 py-1 text-xs font-semibold text-[#00293F] "
                        "hover:bg-[#DFEEF7] cursor-pointer"
                    ),
                ),
                rx.el.button(
                    contenido_boton_carga(
                        AdminState.accion_en_curso == f"toggle_fuente:{fid}",
                        rx.cond(activa, "Desactivar", "Activar"),
                        "Actualizando...",
                        size=13,
                    ),
                    type="button",
                    on_click=lambda: AdminState.toggle_fuente(fid, activa),
                    disabled=AdminState.accion_en_curso != "",
                    class_name=(
                        "inline-flex min-h-8 items-center rounded-full border "
                        "border-slate-300 bg-white px-3 py-1 text-xs font-semibold "
                        "text-[#00293F] hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
                    ),
                ),
                class_name="flex items-center gap-1.5",
            ),
            class_name="px-4 py-3 align-top",
        ),
        class_name="border-b border-slate-100 hover:bg-[#F9FCFE] transition-colors",
    )


def _seccion_fuentes() -> rx.Component:
    label_cls = "block text-xs font-semibold uppercase tracking-wider text-slate-600"
    return rx.el.div(
        rx.el.section(
            rx.el.div(
                rx.el.h2(
                    rx.cond(
                        AdminState.f_edit_id != "",
                        "Editar fuente oficial",
                        "Agregar fuente oficial",
                    ),
                    class_name="font-serif text-lg font-semibold text-[#00293F]",
                ),
                rx.cond(
                    AdminState.f_edit_id != "",
                    rx.el.button(
                        "Cancelar edición",
                        type="button",
                        on_click=AdminState.limpiar_form_fuente,
                        class_name=(
                            "rounded-full border border-slate-300 bg-white px-3 py-1 "
                            "text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
                        ),
                    ),
                    rx.fragment(),
                ),
                class_name="flex flex-wrap items-center justify-between gap-2",
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.label("Entidad", html_for="f-entidad", class_name=label_cls),
                    rx.el.input(
                        id="f-entidad",
                        type="text",
                        value=AdminState.f_entidad,
                        on_change=AdminState.set_f_entidad,
                        placeholder="creg",
                        class_name="viable-input mt-1 w-full px-3",
                    ),
                ),
                rx.el.div(
                    rx.el.label("Nombre", html_for="f-nombre", class_name=label_cls),
                    rx.el.input(
                        id="f-nombre",
                        type="text",
                        value=AdminState.f_nombre,
                        on_change=AdminState.set_f_nombre,
                        placeholder="CREG Resoluciones",
                        class_name="viable-input mt-1 w-full px-3",
                    ),
                ),
                rx.el.div(
                    rx.el.label("URL oficial", html_for="f-url", class_name=label_cls),
                    rx.el.input(
                        id="f-url",
                        type="url",
                        value=AdminState.f_url,
                        on_change=AdminState.set_f_url,
                        placeholder="https://...",
                        class_name="viable-input mt-1 w-full px-3",
                    ),
                ),
                rx.el.div(
                    rx.el.label("Grupo", html_for="f-grupo", class_name=label_cls),
                    rx.el.input(
                        id="f-grupo",
                        type="text",
                        value=AdminState.f_grupo,
                        on_change=AdminState.set_f_grupo,
                        placeholder="creg_resoluciones",
                        class_name="viable-input mt-1 w-full px-3 font-mono",
                    ),
                ),
                rx.el.div(
                    rx.el.label(
                        "Tipo doc. por defecto",
                        html_for="f-tipo-doc",
                        class_name=label_cls,
                    ),
                    rx.el.input(
                        id="f-tipo-doc",
                        type="text",
                        value=AdminState.f_tipo_documento_default,
                        on_change=AdminState.set_f_tipo_documento_default,
                        placeholder="definitivo",
                        class_name="viable-input mt-1 w-full px-3",
                    ),
                ),
                rx.el.div(
                    rx.el.label("Tecnología", html_for="f-tech", class_name=label_cls),
                    rx.el.input(
                        id="f-tech",
                        type="text",
                        value=AdminState.f_tecnologia,
                        on_change=AdminState.set_f_tecnologia,
                        placeholder="scrapling | croma",
                        class_name="viable-input mt-1 w-full px-3 font-mono",
                    ),
                ),
                class_name="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3",
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.label("Notas", html_for="f-notas", class_name=label_cls),
                    rx.el.input(
                        id="f-notas",
                        type="text",
                        value=AdminState.f_notas,
                        on_change=AdminState.set_f_notas,
                        placeholder="Observaciones técnicas opcionales...",
                        class_name="viable-input mt-1 w-full px-3",
                    ),
                ),
                rx.el.div(
                    rx.el.label(
                        rx.checkbox(
                            checked=AdminState.f_requiere_actions,
                            on_change=AdminState.set_f_requiere_actions,
                        ),
                        rx.el.span(
                            "Requiere GitHub Actions",
                            class_name="text-xs font-semibold text-[#00293F]",
                        ),
                        class_name="inline-flex items-center gap-2 cursor-pointer",
                    ),
                    rx.el.label(
                        rx.checkbox(
                            checked=AdminState.f_activa,
                            on_change=AdminState.set_f_activa,
                        ),
                        rx.el.span(
                            "Fuente activa",
                            class_name="text-xs font-semibold text-[#00293F]",
                        ),
                        class_name="inline-flex items-center gap-2 cursor-pointer",
                    ),
                    class_name="flex flex-wrap items-center gap-5 pt-4",
                ),
                class_name="mt-3 grid grid-cols-1 gap-3 lg:grid-cols-2",
            ),
            rx.el.div(
                rx.el.button(
                    contenido_boton_carga(
                        AdminState.accion_en_curso == "guardar_fuente",
                        rx.cond(
                            AdminState.f_edit_id != "",
                            "Guardar cambios",
                            "Crear fuente",
                        ),
                        "Guardando...",
                        size=14,
                    ),
                    type="button",
                    on_click=AdminState.guardar_fuente,
                    disabled=AdminState.accion_en_curso != "",
                    class_name=(
                        "inline-flex min-h-10 items-center rounded-full bg-[#FF7D05] "
                        "px-5 py-2 text-xs font-bold text-[#00293F] hover:bg-[#E86F00] "
                        "disabled:opacity-60 cursor-pointer"
                    ),
                ),
                class_name="mt-4 flex justify-end",
            ),
            class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
        ),
        rx.el.section(
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th("Fuente", scope="col", class_name=_TH_CLS),
                            rx.el.th("Grupo / Tech", scope="col", class_name=_TH_CLS),
                            rx.el.th("Ejecución", scope="col", class_name=_TH_CLS),
                            rx.el.th("Estado", scope="col", class_name=_TH_CLS),
                            rx.el.th("Acciones", scope="col", class_name=_TH_CLS),
                        ),
                        class_name="bg-[#00293F]",
                    ),
                    rx.el.tbody(rx.foreach(AdminState.fuentes, _fila_fuente_admin)),
                    class_name="w-full text-sm",
                ),
                class_name="overflow-x-auto rounded-2xl border border-[#D8E2EA] bg-white shadow-xs",
            ),
        ),
        class_name="space-y-5",
    )


def pagina_admin() -> rx.Component:
    """Consola de administración restringida a rol admin (/admin)."""
    alertas = rx.el.div(
        rx.cond(
            AdminState.error_msg != "",
            rx.el.div(
                rx.el.p(AdminState.error_msg, class_name="text-sm text-[#B42318]"),
                class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
                custom_attrs={"role": "alert"},
            ),
            rx.fragment(),
        ),
        class_name="space-y-3",
    )

    contenido = rx.el.div(
        rx.el.div(
            rx.el.p(
                "Gobernanza y configuración",
                class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
            ),
            rx.el.h1(
                "Administración",
                class_name="viable-page-title mt-1 font-serif font-semibold text-[#00293F]",
            ),
            rx.el.p(
                "Gestión de usuarios, roles RBAC y catálogo de fuentes oficiales.",
                class_name="mt-1 text-sm text-slate-600",
            ),
        ),
        rx.cond(
            AdminState.acceso_denegado,
            rx.el.div(
                rx.el.h2(
                    "Acceso restringido",
                    class_name="font-serif text-xl font-semibold text-[#B42318]",
                ),
                rx.el.p(
                    "Esta sección requiere permisos de administrador (rol admin). "
                    "Si necesitas acceso, solicítalo al responsable de la plataforma.",
                    class_name="mt-2 text-sm text-slate-700",
                ),
                rx.el.a(
                    "Volver al inicio",
                    href="/",
                    class_name=(
                        "mt-4 inline-flex min-h-10 items-center rounded-full "
                        "bg-[#00293F] px-5 py-2 text-xs font-semibold text-white "
                        "hover:bg-[#003A59]"
                    ),
                ),
                class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-8",
            ),
            rx.el.div(
                alertas,
                rx.el.div(
                    rx.el.div(
                        _boton_tab_admin("usuarios", "Usuarios y roles"),
                        _boton_tab_admin("fuentes", "Fuentes oficiales"),
                        class_name="flex flex-wrap items-center gap-1",
                    ),
                    class_name=(
                        "inline-flex flex-wrap rounded-2xl border border-[#D8E2EA] "
                        "bg-[#F9FCFE] p-1"
                    ),
                ),
                rx.cond(
                    AdminState.tab_activa == "usuarios",
                    _seccion_usuarios(),
                    _seccion_fuentes(),
                ),
                class_name="space-y-5",
            ),
        ),
        class_name="space-y-5",
    )
    return platform_shell(contenido, pagina_activa="admin")
