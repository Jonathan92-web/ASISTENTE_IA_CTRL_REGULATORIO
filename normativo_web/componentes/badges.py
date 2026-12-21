"""Badges semánticos, pills RBAC y cajas de iconos (DESIGN.md §2, §5)."""

import reflex as rx

from normativo_web.estilos import (
    ETIQUETAS_EFECTO,
    ETIQUETAS_ESTADO_DOCUMENTO,
    ETIQUETAS_RELEVANCIA,
)

_BASE_BADGE = (
    "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 "
    "text-xs font-semibold whitespace-nowrap"
)


def _pill(texto: str, clases_color: str) -> rx.Component:
    return rx.el.span(
        texto,
        class_name=f"{_BASE_BADGE} {clases_color}",
    )


def _pill_var(valor: rx.Var[str], clases_color: str) -> rx.Component:
    return rx.el.span(
        valor,
        class_name=f"{_BASE_BADGE} {clases_color}",
    )


def badge_estado_documento(estado: rx.Var[str] | str) -> rx.Component:
    """Badge semántico para el estado del documento en el flujo editorial."""
    if isinstance(estado, str):
        mapa = {
            "aprobado": "bg-emerald-50 text-emerald-800 border-emerald-200",
            "pendiente_revision": "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40",
            "rechazado": "bg-[#FEF3F2] text-[#B42318] border-red-300",
            "error": "bg-[#FEF3F2] text-[#B42318] border-red-300",
            "descartado": "bg-slate-100 text-slate-700 border-slate-300",
            "nuevo": "bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30",
        }
        etiqueta = ETIQUETAS_ESTADO_DOCUMENTO.get(estado, estado)
        clases = mapa.get(estado, "bg-slate-100 text-slate-700 border-slate-300")
        return _pill(etiqueta, clases)

    return rx.match(
        estado,
        ("aprobado", _pill("Aprobado", "bg-emerald-50 text-emerald-800 border-emerald-200")),
        (
            "pendiente_revision",
            _pill("Pendiente de Revisión", "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40"),
        ),
        ("rechazado", _pill("Rechazado", "bg-[#FEF3F2] text-[#B42318] border-red-300")),
        ("error", _pill("Error", "bg-[#FEF3F2] text-[#B42318] border-red-300")),
        ("descartado", _pill("Descartado", "bg-slate-100 text-slate-700 border-slate-300")),
        ("nuevo", _pill("Nuevo", "bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30")),
        _pill_var(estado, "bg-slate-100 text-slate-700 border-slate-300"),
    )


def badge_efecto(efecto: rx.Var[str] | str) -> rx.Component:
    """Badge semántico para el efecto normativo (modifica, adiciona, deroga, ninguno)."""
    if isinstance(efecto, str):
        mapa = {
            "modifica": "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40",
            "adiciona": "bg-sky-50 text-sky-900 border-sky-200",
            "deroga": "bg-[#FEF3F2] text-[#B42318] border-red-300",
            "ninguno": "bg-slate-100 text-slate-700 border-slate-300",
        }
        etiqueta = ETIQUETAS_EFECTO.get(efecto, efecto)
        clases = mapa.get(efecto, "bg-slate-100 text-slate-700 border-slate-300")
        return _pill(etiqueta, clases)

    return rx.match(
        efecto,
        ("modifica", _pill("Modifica", "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40")),
        ("adiciona", _pill("Adiciona", "bg-sky-50 text-sky-900 border-sky-200")),
        ("deroga", _pill("Deroga", "bg-[#FEF3F2] text-[#B42318] border-red-300")),
        ("ninguno", _pill("Ninguno", "bg-slate-100 text-slate-700 border-slate-300")),
        _pill_var(efecto, "bg-slate-100 text-slate-700 border-slate-300"),
    )


def badge_relevancia(relevancia: rx.Var[str] | str) -> rx.Component:
    """Badge semántico para la relevancia editorial."""
    if isinstance(relevancia, str):
        mapa = {
            "equipo_publico": "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/45",
            "equipo": "bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30",
            "ninguna": "bg-slate-100 text-slate-700 border-slate-300",
        }
        etiqueta = ETIQUETAS_RELEVANCIA.get(relevancia, relevancia)
        clases = mapa.get(relevancia, "bg-slate-100 text-slate-700 border-slate-300")
        return _pill(etiqueta, clases)

    return rx.match(
        relevancia,
        (
            "equipo_publico",
            _pill("Equipo y Público", "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/45"),
        ),
        ("equipo", _pill("Equipo", "bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30")),
        ("ninguna", _pill("Ninguna", "bg-slate-100 text-slate-700 border-slate-300")),
        _pill_var(relevancia, "bg-slate-100 text-slate-700 border-slate-300"),
    )


def badge_rol(rol: rx.Var[str] | str) -> rx.Component:
    """Pill RBAC según DESIGN.md §5 (superficie clara)."""
    if isinstance(rol, str):
        clave = rol.lower()
        if clave in {"admin", "maestro"}:
            return _pill(rol, "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40")
        if clave in {"revisor", "editor", "administrativo"}:
            return _pill(rol, "bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30")
        return _pill(rol, "bg-slate-100 text-slate-800 border-slate-300")

    return rx.match(
        rol,
        ("admin", _pill("Admin", "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40")),
        ("maestro", _pill("Maestro", "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40")),
        ("Maestro", _pill("Maestro", "bg-[#FFF4E8] text-[#7A3500] border-[#FF7D05]/40")),
        ("revisor", _pill("Revisor", "bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30")),
        ("editor", _pill("Editor", "bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30")),
        (
            "administrativo",
            _pill("Administrativo", "bg-[#EAF3F8] text-[#00293F] border-[#0F4C6E]/30"),
        ),
        ("lector", _pill("Lector", "bg-slate-100 text-slate-800 border-slate-300")),
        ("consultor", _pill("Consultor", "bg-slate-100 text-slate-800 border-slate-300")),
        _pill_var(rol, "bg-slate-100 text-slate-800 border-slate-300"),
    )


def badge_consulta_plazo(estado_consulta: rx.Var[str] | str) -> rx.Component:
    """Semáforo para el plazo de comentarios en proyectos regulatorios."""
    if isinstance(estado_consulta, str):
        clave = estado_consulta.lower()
        if clave in {"vencido", "vencida", "cerrado", "cerrada"}:
            return _pill("Vencido", "bg-[#FEF3F2] text-[#B42318] border-red-300")
        if clave in {"por_vencer", "urgente", "atencion", "pronto"}:
            return _pill("Por vencer", "bg-amber-50 text-amber-900 border-amber-300")
        if clave in {"en_plazo", "abierto", "abierta", "vigente"}:
            return _pill("En plazo", "bg-emerald-50 text-emerald-800 border-emerald-200")
        return _pill(estado_consulta, "bg-slate-100 text-slate-700 border-slate-300")

    return rx.match(
        estado_consulta,
        ("vencido", _pill("Vencido", "bg-[#FEF3F2] text-[#B42318] border-red-300")),
        ("vencida", _pill("Vencida", "bg-[#FEF3F2] text-[#B42318] border-red-300")),
        ("cerrado", _pill("Cerrado", "bg-[#FEF3F2] text-[#B42318] border-red-300")),
        ("por_vencer", _pill("Por vencer", "bg-amber-50 text-amber-900 border-amber-300")),
        ("urgente", _pill("Urgente", "bg-amber-50 text-amber-900 border-amber-300")),
        ("en_plazo", _pill("En plazo", "bg-emerald-50 text-emerald-800 border-emerald-200")),
        ("abierto", _pill("Abierto", "bg-emerald-50 text-emerald-800 border-emerald-200")),
        _pill_var(estado_consulta, "bg-slate-100 text-slate-700 border-slate-300"),
    )


def caja_icono(nombre_icono: str, tono: str = "navy") -> rx.Component:
    """Caja cuadrada redondeada para iconos de KPI y tarjetas (DESIGN.md §5)."""
    clases = (
        "bg-[#FFF4E8] text-[#B85000]"
        if tono == "warm"
        else "bg-[#EAF3F8] text-[#00293F]"
    )
    return rx.el.div(
        rx.icon(  # type: ignore[operator]
            nombre_icono,
            size=18,
            class_name="shrink-0",
            custom_attrs={"aria-hidden": "true"},
        ),
        class_name=f"h-9 w-9 rounded-xl flex items-center justify-center shrink-0 {clases}",
    )
