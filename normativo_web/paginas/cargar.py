"""Carga manual de documentos PDF y DOCX con análisis IA (T053, DESIGN.md §5)."""

from __future__ import annotations

from typing import Any

import reflex as rx

from normativo_web.componentes.badges import badge_estado_documento
from normativo_web.componentes.shell import platform_shell
from normativo_web.componentes.ui import contenido_boton_carga, spinner_carga
from normativo_web.estado.cargar import CargarState
from normativo_web.estilos import ETIQUETAS_ENTIDAD_EMISORA, ETIQUETAS_TIPO_NORMA

_UPLOAD_ID = "upload_documento"


def pagina_cargar() -> rx.Component:
    """Página de carga manual de documentos (/cargar)."""
    label_cls = "block text-xs font-semibold uppercase tracking-wider text-slate-600"
    select_cls = "viable-input mt-1 w-full bg-white px-3 text-sm"

    zona_upload = rx.el.div(
        rx.upload(
            rx.el.div(
                rx.el.div(
                    rx.icon(  # type: ignore[operator]
                        "upload",
                        size=24,
                        class_name="text-[#00293F]",
                        custom_attrs={"aria-hidden": "true"},
                    ),
                    class_name=(
                        "mx-auto flex h-12 w-12 items-center justify-center "
                        "rounded-2xl bg-[#EAF3F8]"
                    ),
                ),
                rx.el.p(
                    "Arrastra tu archivo PDF o DOCX aquí, o haz clic para seleccionarlo",
                    class_name="mt-3 text-sm font-semibold text-[#00293F]",
                ),
                rx.el.p(
                    "Máximo 50 MiB · No bloquea ni es bloqueada por el scraping programado.",
                    class_name="mt-1 text-xs text-slate-500",
                ),
                class_name="py-6 text-center",
            ),
            id=_UPLOAD_ID,
            accept={
                ".pdf": ["application/pdf"],
                ".docx": [
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                ],
            },
            max_files=1,
            multiple=False,
            class_name=(
                "w-full cursor-pointer rounded-2xl border-2 border-dashed "
                "border-[#D8E2EA] bg-[#F9FCFE] px-6 py-4 transition-colors "
                "hover:border-[#00293F]/40"
            ),
        ),
        rx.foreach(
            rx.selected_files(_UPLOAD_ID),
            lambda nombre: rx.el.div(
                rx.icon(  # type: ignore[operator]
                    "file-text",
                    size=16,
                    class_name="shrink-0 text-[#B85000]",
                    custom_attrs={"aria-hidden": "true"},
                ),
                rx.el.span(
                    nombre,
                    class_name="font-mono text-xs font-semibold text-[#00293F]",
                ),
                class_name=(
                    "mt-3 inline-flex items-center gap-2 rounded-full border "
                    "border-[#D8E2EA] bg-white px-3.5 py-1.5"
                ),
            ),
        ),
    )

    formulario_metadata = rx.el.section(
        rx.el.h2(
            "Metadatos opcionales (guía para la IA)",
            class_name="font-serif text-lg font-semibold text-[#00293F]",
        ),
        rx.el.p(
            "Si conoces algunos datos del documento, puedes pre-cargarlos antes de procesarlo.",
            class_name="mt-0.5 text-xs text-slate-600",
        ),
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    "Entidad emisora",
                    html_for="cargar-entidad",
                    class_name=label_cls,
                ),
                rx.el.select(
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in ETIQUETAS_ENTIDAD_EMISORA.items()
                    ],
                    id="cargar-entidad",
                    value=CargarState.entidad_emisora,
                    on_change=CargarState.set_entidad_emisora,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Tipo de norma",
                    html_for="cargar-tipo-norma",
                    class_name=label_cls,
                ),
                rx.el.select(
                    *[
                        rx.el.option(etiqueta, value=clave)
                        for clave, etiqueta in ETIQUETAS_TIPO_NORMA.items()
                    ],
                    id="cargar-tipo-norma",
                    value=CargarState.tipo_norma,
                    on_change=CargarState.set_tipo_norma,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Tipo de documento",
                    html_for="cargar-tipo-doc",
                    class_name=label_cls,
                ),
                rx.el.select(
                    rx.el.option("Definitivo", value="definitivo"),
                    rx.el.option("Proyecto en consulta", value="proyecto"),
                    id="cargar-tipo-doc",
                    value=CargarState.tipo_documento,
                    on_change=CargarState.set_tipo_documento,
                    class_name=select_cls,
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Número (opcional)",
                    html_for="cargar-numero",
                    class_name=label_cls,
                ),
                rx.el.input(
                    id="cargar-numero",
                    type="text",
                    value=CargarState.numero,
                    on_change=CargarState.set_numero,
                    placeholder="Ej: 101 028 de 2026 o N/A",
                    class_name="viable-input mt-1 w-full px-3 font-mono",
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Fecha de emisión",
                    html_for="cargar-fecha-emision",
                    class_name=label_cls,
                ),
                rx.el.input(
                    id="cargar-fecha-emision",
                    type="date",
                    value=CargarState.fecha_emision,
                    on_change=CargarState.set_fecha_emision,
                    class_name="viable-input mt-1 w-full px-3 font-mono",
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Fecha de publicación",
                    html_for="cargar-fecha-publicacion",
                    class_name=label_cls,
                ),
                rx.el.input(
                    id="cargar-fecha-publicacion",
                    type="date",
                    value=CargarState.fecha_publicacion,
                    on_change=CargarState.set_fecha_publicacion,
                    class_name="viable-input mt-1 w-full px-3 font-mono",
                ),
            ),
            class_name="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3",
        ),
        rx.el.div(
            rx.el.div(
                rx.el.label(
                    "URL oficial de ubicación (opcional)",
                    html_for="cargar-url",
                    class_name=label_cls,
                ),
                rx.el.input(
                    id="cargar-url",
                    type="url",
                    value=CargarState.url_ubicacion,
                    on_change=CargarState.set_url_ubicacion,
                    placeholder="https://...",
                    class_name="viable-input mt-1 w-full px-3",
                ),
            ),
            rx.el.div(
                rx.el.label(
                    "Epígrafe o descripción (opcional)",
                    html_for="cargar-epigrafe",
                    class_name=label_cls,
                ),
                rx.el.textarea(
                    id="cargar-epigrafe",
                    value=CargarState.epigrafe,
                    on_change=CargarState.set_epigrafe,
                    placeholder="Por la cual se establece...",
                    rows=3,
                    class_name="viable-input mt-1 w-full px-3 py-2 text-sm",
                ),
            ),
            class_name="mt-3 grid grid-cols-1 gap-3",
        ),
        rx.el.div(
            rx.el.button(
                "Limpiar resultado",
                type="button",
                on_click=CargarState.limpiar_resultado,
                disabled=CargarState.subiendo,
                class_name=(
                    "min-h-11 rounded-full border border-slate-300 bg-white "
                    "px-5 py-2 text-xs font-semibold text-slate-700 "
                    "hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
                ),
            ),
            rx.el.button(
                contenido_boton_carga(
                    CargarState.subiendo,
                    "Subir y analizar documento",
                    "Procesando con IA...",
                    icono_normal="upload",
                    size=16,
                ),
                type="button",
                on_click=CargarState.recibir_archivo(
                    rx.upload_files(upload_id=_UPLOAD_ID)
                ),
                disabled=CargarState.subiendo,
                class_name=(
                    "inline-flex min-h-11 items-center rounded-full bg-[#FF7D05] "
                    "px-6 py-2 text-sm font-bold text-[#00293F] hover:bg-[#E86F00] "
                    "disabled:opacity-60 whitespace-nowrap cursor-pointer"
                ),
            ),
            class_name=(
                "mt-5 flex flex-wrap items-center justify-end gap-3 "
                "border-t border-slate-100 pt-4"
            ),
        ),
        class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
    )

    def _item_bitacora_carga(item: dict[str, Any]) -> rx.Component:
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
            rx.el.span(item["texto"], class_name="text-xs text-slate-700"),
            class_name="flex items-start gap-2",
        )

    progreso = rx.cond(
        CargarState.subiendo | (CargarState.bitacora_eventos.length() > 0),  # type: ignore[attr-defined]
        rx.el.section(
            rx.el.div(
                rx.el.div(
                    rx.cond(
                        CargarState.subiendo,
                        spinner_carga(size=15, class_name="text-[#B85000]"),
                        rx.cond(
                            CargarState.error_msg != "",
                            rx.icon(  # type: ignore[operator]
                                "circle-x",
                                size=15,
                                class_name="shrink-0 text-[#B42318]",
                                custom_attrs={"aria-hidden": "true"},
                            ),
                            rx.icon(  # type: ignore[operator]
                                "circle-check",
                                size=15,
                                class_name="shrink-0 text-emerald-700",
                                custom_attrs={"aria-hidden": "true"},
                            ),
                        ),
                    ),
                    rx.el.p(
                        CargarState.etapa_actual,
                        class_name="text-xs font-semibold text-[#00293F]",
                    ),
                    class_name="flex items-center gap-2",
                ),
                rx.el.div(
                    rx.el.span(
                        CargarState.tiempo_transcurrido,
                        class_name="font-mono text-xs text-slate-500",
                    ),
                    rx.el.span(
                        CargarState.progreso_pct,
                        "%",
                        class_name="font-mono text-xs font-bold text-[#B85000]",
                    ),
                    class_name="flex items-center gap-2.5",
                ),
                class_name="flex flex-wrap items-center justify-between gap-2",
            ),
            rx.el.div(
                rx.el.div(
                    style={"width": f"{CargarState.progreso_pct}%"},
                    class_name=rx.cond(
                        CargarState.subiendo,
                        (
                            "h-2.5 rounded-full bg-[#FF7D05] transition-all duration-300 "
                            "animate-pulse motion-reduce:animate-none"
                        ),
                        rx.cond(
                            CargarState.error_msg != "",
                            "h-2.5 rounded-full bg-[#B42318] transition-all duration-300",
                            "h-2.5 rounded-full bg-emerald-600 transition-all duration-300",
                        ),
                    ),
                ),
                class_name="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-[#EDF5FA]",
            ),
            rx.cond(
                CargarState.bitacora_eventos.length() > 0,  # type: ignore[attr-defined]
                rx.el.ul(
                    rx.foreach(CargarState.bitacora_eventos, _item_bitacora_carga),
                    class_name="mt-3 space-y-1 border-t border-slate-100 pt-2.5",
                ),
                rx.fragment(),
            ),
            class_name="rounded-2xl border border-[#D8E2EA] bg-white p-4 shadow-xs",
        ),
        rx.fragment(),
    )

    alerta_error = rx.cond(
        CargarState.error_msg != "",
        rx.el.div(
            rx.el.p(CargarState.error_msg, class_name="text-sm text-[#B42318]"),
            class_name="rounded-2xl border border-red-300 bg-[#FEF3F2] p-4",
            custom_attrs={"role": "alert"},
        ),
        rx.fragment(),
    )

    resultado = rx.cond(
        CargarState.documento_creado_id != "",
        rx.el.section(
            rx.cond(
                CargarState.aviso_duplicado != "",
                rx.el.div(
                    rx.el.p(
                        "Posible duplicado detectado",
                        class_name="text-xs font-bold uppercase tracking-wider text-[#7A3500]",
                    ),
                    rx.el.p(
                        CargarState.aviso_duplicado,
                        class_name="mt-1 text-xs text-[#7A3500]",
                    ),
                    class_name="mb-4 rounded-xl border border-[#FF7D05]/40 bg-[#FFF4E8] p-3.5",
                ),
                rx.fragment(),
            ),
            rx.el.div(
                rx.el.div(
                    rx.el.div(
                        badge_estado_documento(CargarState.resultado_estado),
                        rx.el.span(
                            CargarState.archivo_nombre_actual,
                            class_name="font-mono text-xs text-slate-500",
                        ),
                        class_name="flex flex-wrap items-center gap-2",
                    ),
                    rx.el.h3(
                        CargarState.resultado_titulo,
                        class_name="mt-2 text-base font-bold text-[#00293F]",
                    ),
                    rx.cond(
                        CargarState.resultado_descartado,
                        rx.el.p(
                            "Motivo del descarte: ",
                            CargarState.resultado_descarte_motivo,
                            class_name="mt-1 text-xs text-slate-700",
                        ),
                        rx.el.p(
                            CargarState.etapa_actual,
                            class_name="mt-1 text-xs text-emerald-800",
                        ),
                    ),
                    class_name="min-w-0",
                ),
                rx.el.a(
                    "Abrir expediente",
                    href=f"/documentos/{CargarState.documento_creado_id}",
                    class_name=(
                        "inline-flex min-h-10 items-center rounded-full bg-[#00293F] "
                        "px-5 py-2 text-xs font-semibold text-white "
                        "hover:bg-[#003A59] whitespace-nowrap"
                    ),
                ),
                class_name="flex flex-wrap items-center justify-between gap-4",
            ),
            class_name="rounded-2xl border border-[#D8E2EA] bg-white p-5 shadow-xs",
        ),
        rx.fragment(),
    )

    contenido = rx.el.div(
        rx.el.div(
            rx.el.p(
                "Ingesta manual",
                class_name="text-xs font-semibold uppercase tracking-wider text-[#B85000]",
            ),
            rx.el.h1(
                "Cargar documento",
                class_name="viable-page-title mt-1 font-serif font-semibold text-[#00293F]",
            ),
            rx.el.p(
                (
                    "Sube un archivo PDF o Word para ejecutar triage, extracción "
                    "y propuesta de registro asistida por IA."
                ),
                class_name="mt-1 text-sm text-slate-600",
            ),
        ),
        alerta_error,
        zona_upload,
        progreso,
        resultado,
        formulario_metadata,
        class_name="space-y-5",
    )
    return platform_shell(contenido, pagina_activa="cargar")
