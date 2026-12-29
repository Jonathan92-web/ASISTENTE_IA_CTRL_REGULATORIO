"""Página de detalle editable, highlights, relaciones y aprobación (T048–T050, T090)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.badges import (
    badge_efecto,
    badge_estado_documento,
    badge_relevancia,
)
from normativo_web.componentes.shell import platform_shell
from normativo_web.componentes.ui import contenido_boton_carga
from normativo_web.estado.documentos import DocumentosState
from normativo_web.estilos import (
    ETIQUETAS_ACTIVIDAD,
    ETIQUETAS_EFECTO,
    ETIQUETAS_PESTANA_FLUJO,
    ETIQUETAS_RELEVANCIA,
    ETIQUETAS_SERVICIO,
    ETIQUETAS_TIPO_RELACION,
)


def _banner_relevancia_ninguna() -> rx.Component:
    return rx.cond(
        DocumentosState.aviso_relevancia_ninguna,
        rx.el.div(
            rx.icon(  # type: ignore[operator]
                "triangle-alert",
                size=18,
                class_name="mt-0.5 shrink-0 text-[#7A3500]",
                custom_attrs={"aria-hidden": "true"},
            ),
            rx.el.div(
                rx.el.p(
                    "Relevancia sugerida por IA: Ninguna",
                    class_name="text-sm font-bold text-[#7A3500]",
                ),
                rx.el.p(
                    (
                        "Este documento llegó igual a revisión por política conservadora. "
                        "Confirma si corresponde aprobarlo o rechazarlo."
                    ),
                    class_name="mt-0.5 text-xs text-[#7A3500]",
                ),
            ),
            class_name=(
                "flex items-start gap-3 rounded-2xl border border-[#FF7D05]/45 "
                "bg-[#FFF4E8] p-4"
            ),
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )


def _item_advertencia(adv: dict[str, Any]) -> rx.Component:
    return rx.el.div(
        rx.el.span(
            adv["codigo"],
            class_name="font-mono text-[11px] font-bold uppercase text-[#7A3500]",
        ),
        rx.el.p(adv["mensaje"], class_name="text-xs text-[#00293F]"),
        class_name=(
            "rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 space-y-0.5"
        ),
    )


def _panel_advertencias() -> rx.Component:
    return rx.cond(
        DocumentosState.ficha_advertencias.length() > 0,  # type: ignore[attr-defined]
        rx.el.section(
            rx.el.h2(
                "Advertencias de calidad en vivo",
                class_name="text-sm font-bold text-[#00293F]",
            ),
            rx.el.div(
                rx.foreach(DocumentosState.ficha_advertencias, _item_advertencia),
                class_name="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2",
            ),
            class_name="rounded-2xl border border-amber-200 bg-white p-4 shadow-xs",
        ),
        rx.fragment(),
    )


def _campo_texto(
    etiqueta: str,
    input_id: str,
    valor: Any,
    on_change: Any,
    placeholder: str = "",
    tipo: Any = "text",
) -> rx.Component:
    return rx.el.div(
        rx.el.label(
            etiqueta,
            html_for=input_id,
            class_name="block text-xs font-semibold uppercase tracking-wider text-slate-600",
        ),
        rx.el.input(
            id=input_id,
            type=tipo,
            value=valor,
            on_change=on_change,
            placeholder=placeholder,
            class_name="viable-input mt-1 w-full px-3.5",
        ),
    )


def _campo_area(
    etiqueta: str,
    input_id: str,
    valor: Any,
    on_change: Any,
    rows: int = 3,
    placeholder: str = "",
) -> rx.Component:
    return rx.el.div(
        rx.el.label(
            etiqueta,
            html_for=input_id,
            class_name="block text-xs font-semibold uppercase tracking-wider text-slate-600",
        ),
        rx.el.textarea(
            id=input_id,
            value=valor,
            on_change=on_change,
            rows=rows,
            placeholder=placeholder,
            class_name="viable-input mt-1 w-full p-3.5 text-sm leading-relaxed",
        ),
    )


def _campo_select(
    etiqueta: str,
    input_id: str,
    valor: Any,
    on_change: Any,
    opciones: dict[str, str],
) -> rx.Component:
    return rx.el.div(
        rx.el.label(
            etiqueta,
            html_for=input_id,
            class_name="block text-xs font-semibold uppercase tracking-wider text-slate-600",
        ),
        rx.el.select(
            rx.el.option("Seleccionar...", value=""),
            *[
                rx.el.option(texto, value=clave)
                for clave, texto in opciones.items()
            ],
            id=input_id,
            value=valor,
            on_change=on_change,
            class_name="viable-input mt-1 w-full bg-white px-3.5 text-sm",
        ),
    )


def _formulario_principal() -> rx.Component:
    return rx.el.section(
        rx.el.h2(
            "Datos del registro normativo",
            class_name="text-base font-bold text-[#00293F]",
        ),
        rx.el.div(
            _campo_texto(
                "Título corto",
                "edit-titulo",
                DocumentosState.edit_titulo,
                DocumentosState.set_edit_titulo,
                placeholder="Resumen breve para consulta ejecutiva",
            ),
            _campo_texto(
                "Título boletín",
                "edit-titulo-boletin",
                DocumentosState.edit_titulo_boletin,
                DocumentosState.set_edit_titulo_boletin,
                placeholder="Opcional para productos editoriales",
            ),
            class_name="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2",
        ),
        rx.el.div(
            _campo_area(
                "Objeto (en infinitivo)",
                "edit-objeto",
                DocumentosState.edit_objeto,
                DocumentosState.set_edit_objeto,
                rows=3,
            ),
            _campo_area(
                "Propósito",
                "edit-proposito",
                DocumentosState.edit_proposito,
                DocumentosState.set_edit_proposito,
                rows=2,
            ),
            _campo_area(
                "Motivación",
                "edit-motivacion",
                DocumentosState.edit_motivacion,
                DocumentosState.set_edit_motivacion,
                rows=2,
            ),
            _campo_area(
                "¿Qué implica?",
                "edit-que-implica",
                DocumentosState.edit_que_implica,
                DocumentosState.set_edit_que_implica,
                rows=2,
            ),
            class_name="mt-4 space-y-4",
        ),
        rx.el.div(
            _campo_select(
                "Servicio / Energético",
                "edit-servicio",
                DocumentosState.edit_servicio,
                DocumentosState.set_edit_servicio,
                ETIQUETAS_SERVICIO,
            ),
            _campo_select(
                "Actividad",
                "edit-actividad",
                DocumentosState.edit_actividad,
                DocumentosState.set_edit_actividad,
                ETIQUETAS_ACTIVIDAD,
            ),
            _campo_select(
                "Efecto",
                "edit-efecto",
                DocumentosState.edit_efecto,
                DocumentosState.set_edit_efecto,
                ETIQUETAS_EFECTO,
            ),
            _campo_select(
                "Pestaña destino",
                "edit-pestana",
                DocumentosState.edit_pestana_destino,
                DocumentosState.set_edit_pestana_destino,
                ETIQUETAS_PESTANA_FLUJO,
            ),
            _campo_select(
                "Relevancia",
                "edit-relevancia",
                DocumentosState.edit_relevancia,
                DocumentosState.set_edit_relevancia,
                ETIQUETAS_RELEVANCIA,
            ),
            rx.el.div(
                rx.el.label(
                    "Clasificación especial",
                    class_name=(
                        "block text-xs font-semibold uppercase "
                        "tracking-wider text-slate-600"
                    ),
                ),
                rx.el.label(
                    rx.el.input(
                        type="checkbox",
                        checked=DocumentosState.edit_acto_particular,
                        on_change=DocumentosState.set_edit_acto_particular,
                        class_name="h-4 w-4 accent-[#00293F]",
                    ),
                    rx.el.span(
                        "Acto administrativo particular",
                        class_name="text-sm font-medium text-[#00293F]",
                    ),
                    class_name=(
                        "mt-1 flex min-h-12 items-center gap-2.5 rounded-xl "
                        "border border-[#64748B] bg-white px-3.5 cursor-pointer"
                    ),
                ),
            ),
            class_name="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3",
        ),
        rx.el.div(
            _campo_texto(
                "Fecha de emisión",
                "edit-fecha-emision",
                DocumentosState.edit_fecha_emision,
                DocumentosState.set_edit_fecha_emision,
                tipo="date",
            ),
            _campo_texto(
                "Fecha de publicación",
                "edit-fecha-publicacion",
                DocumentosState.edit_fecha_publicacion,
                DocumentosState.set_edit_fecha_publicacion,
                tipo="date",
            ),
            _campo_texto(
                "Fecha límite de comentarios",
                "edit-fecha-limite",
                DocumentosState.edit_fecha_limite_comentarios,
                DocumentosState.set_edit_fecha_limite_comentarios,
                tipo="date",
            ),
            class_name="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3",
        ),
        rx.el.div(
            _campo_texto(
                "URL de ubicación oficial",
                "edit-ubicacion-url",
                DocumentosState.edit_ubicacion_url,
                DocumentosState.set_edit_ubicacion_url,
                placeholder="https://...",
                tipo="url",
            ),
            _campo_texto(
                "Texto de ubicación",
                "edit-ubicacion-texto",
                DocumentosState.edit_ubicacion_texto,
                DocumentosState.set_edit_ubicacion_texto,
                placeholder="Nombre de la sección o página oficial",
            ),
            class_name="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 sm:p-6 shadow-xs",
    )


def _fila_idea_highlight(idea: dict[str, Any], idx: rx.Var[int]) -> rx.Component:
    return rx.el.div(
        rx.el.div(
            rx.el.span(
                "Idea #",
                idx + 1,  # type: ignore[operator]
                class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
            ),
            rx.el.button(
                "Eliminar",
                type="button",
                on_click=lambda: DocumentosState.eliminar_idea_highlight(idx),
                class_name=(
                    "rounded-full border border-red-200 bg-[#FEF3F2] px-3 py-1 "
                    "text-xs font-semibold text-[#B42318] hover:bg-red-100 cursor-pointer"
                ),
            ),
            class_name="flex items-center justify-between gap-2",
        ),
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    "Etiqueta (opcional)",
                    class_name=(
                        "block text-[11px] font-semibold uppercase "
                        "tracking-wider text-slate-600"
                    ),
                ),
                rx.el.input(
                    type="text",
                    value=idea["etiqueta"],
                    on_change=lambda v: DocumentosState.actualizar_idea_etiqueta(idx, v),
                    placeholder="Ej. Vigencia",
                    class_name="viable-input mt-1 w-full px-3 text-sm",
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Explicación",
                    class_name=(
                        "block text-[11px] font-semibold uppercase "
                        "tracking-wider text-slate-600"
                    ),
                ),
                rx.el.textarea(
                    value=idea["texto"],
                    on_change=lambda v: DocumentosState.actualizar_idea_texto(idx, v),
                    rows=2,
                    class_name="viable-input mt-1 w-full p-3 text-sm",
                ),
            ),
            class_name="mt-2 grid grid-cols-1 gap-3 lg:grid-cols-2",
        ),
        rx.cond(
            idea["mostrar_sub"],
            rx.el.div(
                rx.el.label(
                    "Sub-viñetas (una por línea)",
                    class_name=(
                        "block text-[11px] font-semibold uppercase "
                        "tracking-wider text-slate-600"
                    ),
                ),
                rx.el.textarea(
                    value=idea["sub"].join("\n"),
                    on_change=lambda v: DocumentosState.actualizar_idea_sub(idx, v),
                    rows=2,
                    placeholder="Detalle adicional...",
                    class_name="viable-input mt-1 w-full p-3 text-xs",
                ),
                class_name="mt-2",
            ),
            rx.el.div(
                rx.el.button(
                    "+ Agregar sub-viñetas",
                    type="button",
                    on_click=lambda: DocumentosState.habilitar_sub_idea(idx),
                    class_name=(
                        "rounded-full border border-[#00293F]/15 bg-white px-3 py-1 "
                        "text-xs font-medium text-[#00293F] hover:bg-[#EDF5FA] cursor-pointer"
                    ),
                ),
                class_name="mt-2",
            ),
        ),
        class_name="rounded-xl border border-[#D8E2EA] bg-[#F9FCFE] p-4",
    )


def _editor_highlights() -> rx.Component:
    return rx.el.section(
        rx.el.div(
            rx.el.div(
                rx.el.h2(
                    "Editor de highlights",
                    class_name="text-base font-bold text-[#00293F]",
                ),
                rx.el.p(
                    "Guía recomendada: resumen ejecutivo + de 1 a 5 ideas clave.",
                    class_name="text-xs text-slate-600",
                ),
            ),
            rx.el.button(
                "+ Agregar idea",
                type="button",
                on_click=DocumentosState.agregar_idea_highlight,
                class_name=(
                    "min-h-10 rounded-full border border-[#00293F]/20 bg-[#EDF5FA] "
                    "px-4 py-1.5 text-xs font-semibold text-[#00293F] "
                    "hover:bg-[#DFEEF7] cursor-pointer"
                ),
            ),
            class_name="flex flex-wrap items-center justify-between gap-3",
        ),
        rx.el.div(
            _campo_area(
                "Resumen ejecutivo (contexto narrativo)",
                "edit-highlights-contexto",
                DocumentosState.edit_highlights_contexto,
                DocumentosState.set_edit_highlights_contexto,
                rows=3,
                placeholder=(
                    "Síntesis ejecutiva del alcance y efecto práctico del documento..."
                ),
            ),
            class_name="mt-4",
        ),
        rx.cond(
            DocumentosState.edit_highlights_ideas.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.div(
                    rx.foreach(
                        DocumentosState.edit_highlights_ideas,
                        lambda idea, idx: _fila_idea_highlight(idea, idx),
                    ),
                    class_name="space-y-3",
                ),
                rx.el.div(
                    rx.el.button(
                        "+ Agregar otra idea",
                        type="button",
                        on_click=DocumentosState.agregar_idea_highlight,
                        class_name=(
                            "rounded-full border border-dashed border-[#00293F]/30 "
                            "bg-white px-4 py-1.5 text-xs font-semibold text-[#00293F] "
                            "hover:bg-[#EDF5FA] cursor-pointer"
                        ),
                    ),
                    class_name="mt-3 flex justify-end",
                ),
                class_name="mt-4",
            ),
            rx.el.div(
                rx.el.p(
                    "Aún no hay ideas clave registradas.",
                    class_name="text-sm text-slate-600",
                ),
                rx.el.button(
                    "+ Agregar idea",
                    type="button",
                    on_click=DocumentosState.agregar_idea_highlight,
                    class_name=(
                        "rounded-full border border-[#00293F]/20 bg-[#EDF5FA] "
                        "px-4 py-1.5 text-xs font-semibold text-[#00293F] "
                        "hover:bg-[#DFEEF7] cursor-pointer"
                    ),
                ),
                class_name=(
                    "mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl "
                    "border border-dashed border-[#D8E2EA] bg-[#F9FCFE] px-4 py-3"
                ),
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 sm:p-6 shadow-xs",
    )


def _fila_relacion(rel: dict[str, Any]) -> rx.Component:
    rel_id = rel["id"]
    return rx.el.tr(
        rx.el.td(
            rx.el.span(rel["tipo_relacion"], class_name="font-semibold capitalize text-[#00293F]"),
            custom_attrs={"data-label": "Tipo"},
            class_name="px-4 py-3 text-xs",
        ),
        rx.el.td(
            rx.el.span(rel["destino_texto"], class_name="font-mono text-xs text-[#00293F]"),
            custom_attrs={"data-label": "Destino"},
            class_name="px-4 py-3",
        ),
        rx.el.td(
            rx.el.p(
                rel["evidencia"],
                class_name="max-w-md text-xs italic text-slate-700 leading-relaxed",
            ),
            custom_attrs={"data-label": "Evidencia textual"},
            class_name="px-4 py-3",
        ),
        rx.el.td(
            rx.cond(
                rel["revisada"],
                rx.el.span(
                    "Confirmada",
                    class_name=(
                        "inline-flex rounded-full border border-emerald-200 "
                        "bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800"
                    ),
                ),
                rx.el.span(
                    "Por validar",
                    class_name=(
                        "inline-flex rounded-full border border-[#FF7D05]/40 "
                        "bg-[#FFF4E8] px-2.5 py-0.5 text-xs font-semibold text-[#7A3500]"
                    ),
                ),
            ),
            custom_attrs={"data-label": "Estado"},
            class_name="px-4 py-3",
        ),
        rx.el.td(
            rx.el.div(
                rx.cond(
                    rel["revisada"],
                    rx.fragment(),
                    rx.el.button(
                        contenido_boton_carga(
                            DocumentosState.accion_en_curso == f"rel_confirmar:{rel_id}",
                            "Confirmar",
                            "Confirmando...",
                            size=13,
                        ),
                        type="button",
                        on_click=lambda: DocumentosState.confirmar_relacion(rel_id),
                        disabled=DocumentosState.accion_en_curso != "",
                        class_name=(
                            "inline-flex items-center rounded-full bg-emerald-600 px-3 py-1 "
                            "text-xs font-semibold text-white hover:bg-emerald-700 "
                            "disabled:opacity-60 cursor-pointer"
                        ),
                    ),
                ),
                rx.el.button(
                    contenido_boton_carga(
                        DocumentosState.accion_en_curso == f"rel_eliminar:{rel_id}",
                        "Eliminar",
                        "Eliminando...",
                        size=13,
                    ),
                    type="button",
                    on_click=lambda: DocumentosState.eliminar_relacion(rel_id),
                    disabled=DocumentosState.accion_en_curso != "",
                    class_name=(
                        "inline-flex items-center rounded-full border border-red-200 "
                        "bg-[#FEF3F2] px-3 py-1 text-xs font-semibold text-[#B42318] "
                        "hover:bg-red-100 disabled:opacity-60 cursor-pointer"
                    ),
                ),
                class_name="flex items-center gap-1.5",
            ),
            custom_attrs={"data-label": "Acciones"},
            class_name="px-4 py-3",
        ),
        class_name="border-b border-slate-100",
    )


def _panel_relaciones() -> rx.Component:
    return rx.el.section(
        rx.el.h2(
            "Trazabilidad y relaciones normativas",
            class_name="text-base font-bold text-[#00293F]",
        ),
        rx.el.p(
            "Toda relación debe contar con cita textual literal (evidencia) en el documento.",
            class_name="mt-0.5 text-xs text-slate-600",
        ),
        rx.cond(
            DocumentosState.ficha_relaciones.length() > 0,  # type: ignore[attr-defined]
            rx.el.div(
                rx.el.table(
                    rx.el.thead(
                        rx.el.tr(
                            rx.el.th("Tipo", scope="col", class_name="px-4 py-3 text-left"),
                            rx.el.th("Destino", scope="col", class_name="px-4 py-3 text-left"),
                            rx.el.th(
                                "Evidencia textual", scope="col", class_name="px-4 py-3 text-left"
                            ),
                            rx.el.th("Estado", scope="col", class_name="px-4 py-3 text-left"),
                            rx.el.th("Acciones", scope="col", class_name="px-4 py-3 text-left"),
                        )
                    ),
                    rx.el.tbody(rx.foreach(DocumentosState.ficha_relaciones, _fila_relacion)),
                    class_name="viable-responsive-table w-full text-sm",
                ),
                class_name="table-wrapper mt-4 rounded-xl border border-[#D8E2EA]",
            ),
            rx.el.div(
                rx.el.p(
                    "Aún no hay relaciones normativas registradas para este documento.",
                    class_name="text-xs text-slate-600",
                ),
                class_name=(
                    "mt-4 rounded-xl border border-dashed border-[#D8E2EA] "
                    "bg-[#F9FCFE] p-5 text-center"
                ),
            ),
        ),
        rx.el.div(
            rx.el.h3(
                "Agregar relación normativa",
                class_name="text-sm font-bold text-[#00293F]",
            ),
            rx.el.div(
                _campo_select(
                    "Tipo de relación",
                    "nueva-rel-tipo",
                    DocumentosState.nueva_rel_tipo,
                    DocumentosState.set_nueva_rel_tipo,
                    ETIQUETAS_TIPO_RELACION,
                ),
                _campo_texto(
                    "Norma destino",
                    "nueva-rel-destino",
                    DocumentosState.nueva_rel_destino,
                    DocumentosState.set_nueva_rel_destino,
                    placeholder="Ej. Resolución CREG 101 027 de 2022",
                ),
                _campo_texto(
                    "Detalle (opcional)",
                    "nueva-rel-detalle",
                    DocumentosState.nueva_rel_detalle,
                    DocumentosState.set_nueva_rel_detalle,
                    placeholder="Artículos o alcance",
                ),
                class_name="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3",
            ),
            rx.el.div(
                _campo_area(
                    "Evidencia textual obligatoria",
                    "nueva-rel-evidencia",
                    DocumentosState.nueva_rel_evidencia,
                    DocumentosState.set_nueva_rel_evidencia,
                    rows=2,
                    placeholder="Cita literal del documento que respalda la relación...",
                ),
                class_name="mt-3",
            ),
            rx.el.div(
                rx.el.button(
                    contenido_boton_carga(
                        DocumentosState.accion_en_curso == "rel_crear",
                        "Agregar relación",
                        "Agregando...",
                        size=14,
                    ),
                    type="button",
                    on_click=DocumentosState.crear_relacion,
                    disabled=DocumentosState.accion_en_curso != "",
                    class_name=(
                        "inline-flex min-h-10 items-center rounded-full bg-[#00293F] "
                        "px-5 py-2 text-xs font-semibold text-white hover:bg-[#003A59] "
                        "disabled:opacity-60 cursor-pointer"
                    ),
                ),
                class_name="mt-3 flex justify-end",
            ),
            class_name="mt-5 rounded-xl border border-[#D8E2EA] bg-[#F9FCFE] p-4",
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 sm:p-6 shadow-xs",
    )


def _barra_acciones() -> rx.Component:
    ocupado = DocumentosState.accion_en_curso != ""
    return rx.el.section(
        rx.el.div(
            rx.el.button(
                contenido_boton_carga(
                    DocumentosState.accion_en_curso == "guardar",
                    "Guardar cambios",
                    "Guardando...",
                    size=15,
                ),
                type="button",
                on_click=DocumentosState.guardar_cambios,
                disabled=ocupado,
                class_name=(
                    "inline-flex min-h-11 items-center rounded-full bg-[#FF7D05] "
                    "px-5 py-2 text-sm font-bold text-[#00293F] shadow-sm "
                    "hover:bg-[#e86f00] disabled:opacity-60 cursor-pointer"
                ),
            ),
            rx.el.button(
                contenido_boton_carga(
                    DocumentosState.accion_en_curso == "aprobar",
                    "Aprobar",
                    "Aprobando...",
                    size=15,
                ),
                type="button",
                on_click=DocumentosState.aprobar_registro,
                disabled=ocupado,
                class_name=(
                    "inline-flex min-h-11 items-center rounded-full bg-emerald-600 "
                    "px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-700 "
                    "disabled:opacity-60 cursor-pointer"
                ),
            ),
            rx.el.button(
                contenido_boton_carga(
                    DocumentosState.accion_en_curso == "rechazar",
                    "Rechazar",
                    "Rechazando...",
                    size=15,
                ),
                type="button",
                on_click=DocumentosState.rechazar_registro,
                disabled=ocupado,
                class_name=(
                    "inline-flex min-h-11 items-center rounded-full border border-red-300 "
                    "bg-[#FEF3F2] px-4 py-2 text-sm font-semibold text-[#B42318] "
                    "hover:bg-red-100 disabled:opacity-60 cursor-pointer"
                ),
            ),
            rx.el.button(
                contenido_boton_carga(
                    DocumentosState.accion_en_curso == "devolver",
                    "Devolver a revisión",
                    "Devolviendo...",
                    size=15,
                ),
                type="button",
                on_click=DocumentosState.devolver_a_revision,
                disabled=ocupado,
                class_name=(
                    "inline-flex min-h-11 items-center rounded-full border border-slate-300 "
                    "bg-white px-4 py-2 text-sm font-semibold text-[#00293F] "
                    "hover:bg-slate-50 disabled:opacity-60 cursor-pointer"
                ),
            ),
            class_name="flex flex-wrap items-center gap-2.5",
        ),
        rx.el.div(
            rx.el.button(
                contenido_boton_carga(
                    DocumentosState.accion_en_curso == "producto_final",
                    rx.cond(
                        DocumentosState.edit_producto_final,
                        "Producto final: Sí",
                        "Producto final: No",
                    ),
                    "Actualizando...",
                    size=14,
                ),
                type="button",
                on_click=DocumentosState.toggle_producto_final,
                disabled=ocupado,
                class_name=rx.cond(
                    DocumentosState.edit_producto_final,
                    (
                        "inline-flex min-h-11 items-center rounded-full border "
                        "border-[#FF7D05]/50 bg-[#FFF4E8] px-4 py-2 text-xs font-bold "
                        "text-[#7A3500] disabled:opacity-60 cursor-pointer"
                    ),
                    (
                        "inline-flex min-h-11 items-center rounded-full border "
                        "border-slate-300 bg-white px-4 py-2 text-xs font-semibold "
                        "text-slate-700 disabled:opacity-60 cursor-pointer"
                    ),
                ),
            ),
            rx.el.button(
                contenido_boton_carga(
                    DocumentosState.accion_en_curso == "reanalizar",
                    "Re-analizar con IA",
                    "Re-analizando...",
                    size=14,
                ),
                type="button",
                on_click=DocumentosState.reanalizar_con_ia,
                disabled=ocupado,
                class_name=(
                    "inline-flex min-h-11 items-center rounded-full bg-[#00293F] "
                    "px-4 py-2 text-xs font-semibold text-white hover:bg-[#003A59] "
                    "disabled:opacity-60 cursor-pointer"
                ),
            ),
            class_name="flex flex-wrap items-center gap-2.5",
        ),
        class_name=(
            "sticky bottom-4 z-10 flex flex-col gap-3 rounded-2xl border "
            "border-[#D8E2EA] bg-white/95 p-4 shadow-lg backdrop-blur-sm "
            "lg:flex-row lg:items-center lg:justify-between"
        ),
    )


def pagina_detalle() -> rx.Component:
    """Expediente editable de un documento (/documentos/[doc_id])."""
    alerta_error = rx.cond(
        DocumentosState.error_detalle != "",
        rx.el.div(
            rx.el.p(DocumentosState.error_detalle, class_name="text-sm text-[#B42318]"),
            class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )

    encabezado = rx.el.div(
        rx.el.a(
            "← Volver a bandeja",
            href="/bandeja",
            class_name="text-xs font-semibold text-[#B85000] hover:underline",
        ),
        rx.el.div(
            rx.el.div(
                rx.el.h1(
                    DocumentosState.ficha_registro.get("numero", "Expediente"),
                    class_name="viable-page-title font-serif font-semibold text-[#00293F]",
                ),
                rx.el.p(
                    DocumentosState.edit_titulo,
                    class_name="mt-1 text-sm text-slate-600",
                ),
            ),
            rx.el.div(
                badge_estado_documento(
                    DocumentosState.ficha_documento.get("estado", "")
                ),
                badge_efecto(
                    DocumentosState.ficha_registro.get("efecto", "")
                ),
                badge_relevancia(
                    DocumentosState.ficha_registro.get("relevancia", "")
                ),
                class_name="flex flex-wrap items-center gap-2",
            ),
            class_name="mt-2 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between",
        ),
    )

    contenido = rx.el.div(
        encabezado,
        alerta_error,
        _banner_relevancia_ninguna(),
        _panel_advertencias(),
        _formulario_principal(),
        _editor_highlights(),
        _panel_relaciones(),
        _barra_acciones(),
        class_name="space-y-6 pb-8",
    )
    return platform_shell(contenido, pagina_activa="bandeja")
