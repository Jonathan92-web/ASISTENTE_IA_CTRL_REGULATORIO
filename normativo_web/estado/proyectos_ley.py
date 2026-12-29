"""Estado del inventario vivo de Proyectos de Ley (T093)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any, TypedDict

import reflex as rx

from normativo.db import crear_cliente_supabase_usuario
from normativo.pipeline.proyectos_ley import (
    cambiar_estado_y_obtener_detalle_pl,
    crear_proyecto_ley_manual,
    gestionar_relacion_y_obtener_detalle_pl,
    guardar_edicion_proyecto_ley,
    listar_proyectos_ley,
    obtener_detalle_proyecto_ley,
    reanalizar_proyecto_ley,
)
from normativo_web.estado.sesion import SesionState


class ProyectoLeyItem(TypedDict):
    """Fila o tarjeta tipada del inventario vivo de Proyectos de Ley."""

    id: str
    numero_camara: str
    numero_senado: str
    tipo_ley: str
    tema: str
    grupo_tematico: str
    servicio: str
    actividad: str
    efecto: str
    estado: str
    etapa_orden: int
    pendiente_ponente: bool
    fecha_ultima_actualizacion_cr: str
    es_reciente: bool
    alerta_cambio_estado: bool
    vigente: bool
    estado_revision: str
    objeto: str
    titulo_boletin: str
    ubicacion_url: str
    producto_final: bool


class HistorialPLItem(TypedDict):
    """Entrada del historial legislativo de un proyecto de ley."""

    id: str
    estado: str
    estado_fuente_crudo: str
    fecha: str
    fuente_url: str
    created_at: str


class RelacionPLItem(TypedDict):
    """Relación normativa asociada a un proyecto de ley."""

    id: str
    tipo_relacion: str
    destino_texto: str
    destino_clave: str
    detalle: str
    campo_fuente: str
    evidencia: str
    detectada_auto: bool
    revisada: bool


class IdeaHighlightPL(TypedDict):
    """Idea estructurada dentro del editor de highlights de un proyecto de ley."""

    etiqueta: str
    texto: str
    sub: list[str]
    mostrar_sub: bool


def _limpiar_fecha(valor: Any) -> str:
    if not valor:
        return ""
    return str(valor).strip()[:10]


def _normalizar_idea_highlight_pl(raw: dict[str, Any]) -> IdeaHighlightPL:
    sub_raw = raw.get("sub") or []
    if isinstance(sub_raw, list):
        sub_lista = [str(s).strip() for s in sub_raw if str(s).strip()]
    else:
        sub_lista = [str(sub_raw).strip()] if str(sub_raw).strip() else []
    return {
        "etiqueta": str(raw.get("etiqueta") or raw.get("t") or "").strip(),
        "texto": str(raw.get("texto") or raw.get("x") or "").strip(),
        "sub": sub_lista,
        "mostrar_sub": bool(sub_lista),
    }


def _a_proyecto_ley_item(raw: dict[str, Any]) -> ProyectoLeyItem:
    etapa_raw = raw.get("etapa_orden")
    try:
        etapa = int(etapa_raw) if etapa_raw is not None else 1
    except (TypeError, ValueError):
        etapa = 1
    return {
        "id": str(raw.get("id") or ""),
        "numero_camara": str(raw.get("numero_camara") or "N/A"),
        "numero_senado": str(raw.get("numero_senado") or "N/A"),
        "tipo_ley": str(raw.get("tipo_ley") or ""),
        "tema": str(raw.get("tema") or ""),
        "grupo_tematico": str(raw.get("grupo_tematico") or ""),
        "servicio": str(raw.get("servicio") or ""),
        "actividad": str(raw.get("actividad") or ""),
        "efecto": str(raw.get("efecto") or ""),
        "estado": str(raw.get("estado") or ""),
        "etapa_orden": etapa,
        "pendiente_ponente": bool(raw.get("pendiente_ponente")),
        "fecha_ultima_actualizacion_cr": _limpiar_fecha(
            raw.get("fecha_ultima_actualizacion_cr")
        ),
        "es_reciente": bool(raw.get("es_reciente")),
        "alerta_cambio_estado": bool(raw.get("alerta_cambio_estado")),
        "vigente": bool(raw.get("vigente", True)),
        "estado_revision": str(raw.get("estado_revision") or ""),
        "objeto": str(raw.get("objeto") or ""),
        "titulo_boletin": str(raw.get("titulo_boletin") or ""),
        "ubicacion_url": str(raw.get("ubicacion_url") or ""),
        "producto_final": bool(raw.get("producto_final")),
    }


def _a_historial_item(raw: dict[str, Any]) -> HistorialPLItem:
    return {
        "id": str(raw.get("id") or ""),
        "estado": str(raw.get("estado") or ""),
        "estado_fuente_crudo": str(raw.get("estado_fuente_crudo") or ""),
        "fecha": _limpiar_fecha(raw.get("fecha")),
        "fuente_url": str(raw.get("fuente_url") or ""),
        "created_at": str(raw.get("created_at") or ""),
    }


def _a_relacion_item(raw: dict[str, Any]) -> RelacionPLItem:
    return {
        "id": str(raw.get("id") or ""),
        "tipo_relacion": str(raw.get("tipo_relacion") or ""),
        "destino_texto": str(raw.get("destino_texto") or ""),
        "destino_clave": str(raw.get("destino_clave") or ""),
        "detalle": str(raw.get("detalle") or ""),
        "campo_fuente": str(raw.get("campo_fuente") or "Manual"),
        "evidencia": str(raw.get("evidencia") or ""),
        "detectada_auto": bool(raw.get("detectada_auto")),
        "revisada": bool(raw.get("revisada")),
    }


class ProyectosLeyState(SesionState):
    """Administra Kanban, tabla, drawer editable, relaciones y alta manual de PL."""

    # Vista y filtros
    vista_activa: str = "kanban"
    filtro_busqueda: str = ""
    filtro_servicio: str = ""
    filtro_estado_revision: str = ""
    filtro_solo_vigentes: bool = True
    filtro_solo_recientes: bool = False
    filtro_solo_con_alerta: bool = False
    cargando: bool = False
    error_msg: str = ""

    # KPIs y datos pre-agrupados
    kpi_vigentes: int = 0
    kpi_recientes: int = 0
    kpi_con_alerta: int = 0
    kpi_aprobados: int = 0
    items: list[ProyectoLeyItem] = []
    etapa_1_items: list[ProyectoLeyItem] = []
    etapa_2_items: list[ProyectoLeyItem] = []
    etapa_3_items: list[ProyectoLeyItem] = []
    etapa_4_items: list[ProyectoLeyItem] = []
    etapa_5_items: list[ProyectoLeyItem] = []

    # Drawer de detalle y edición
    drawer_abierto: bool = False
    proyecto_seleccionado_id: str = ""
    cargando_detalle: bool = False
    accion_en_curso: str = ""
    detalle_historial: list[HistorialPLItem] = []
    detalle_relaciones: list[RelacionPLItem] = []
    detalle_es_reciente: bool = False
    detalle_pendiente_ponente: bool = False
    detalle_alerta_cambio: bool = False

    # Campos editables
    edit_numero_camara: str = ""
    edit_numero_senado: str = ""
    edit_tipo_ley: str = ""
    edit_tema: str = ""
    edit_grupo_tematico: str = ""
    edit_servicio: str = ""
    edit_actividad: str = ""
    edit_efecto: str = ""
    edit_estado: str = ""
    edit_objeto: str = ""
    edit_titulo_boletin: str = ""
    edit_ubicacion_url: str = ""
    edit_ubicacion_texto: str = ""
    edit_fecha_actualizacion: str = ""
    edit_vigente: bool = True
    edit_producto_final: bool = False
    edit_estado_revision: str = ""
    edit_highlights_contexto: str = ""
    edit_highlights_ideas: list[IdeaHighlightPL] = []

    # Formulario de nueva relación normativa
    nueva_rel_tipo: str = "modifica"
    nueva_rel_destino: str = ""
    nueva_rel_detalle: str = ""
    nueva_rel_evidencia: str = ""

    # Modal Nuevo proyecto de ley
    modal_nuevo_abierto: bool = False
    nuevo_numero_camara: str = ""
    nuevo_numero_senado: str = ""
    nuevo_tipo_ley: str = "ley_ordinaria"
    nuevo_tema: str = ""
    nuevo_servicio: str = "todos"
    nuevo_estado: str = "pend_ponente_1er_debate"
    nuevo_objeto: str = ""
    nuevo_ubicacion_url: str = ""
    nuevo_fecha_actualizacion: str = ""

    # --- Helpers internos ---

    def _construir_filtros(self) -> dict[str, Any]:
        filtros: dict[str, Any] = {}
        if self.filtro_solo_vigentes:
            filtros["vigente"] = True
        if self.filtro_busqueda.strip():
            filtros["busqueda"] = self.filtro_busqueda.strip()
        if self.filtro_servicio.strip():
            filtros["servicio"] = self.filtro_servicio.strip()
        if self.filtro_estado_revision.strip():
            filtros["estado_revision"] = self.filtro_estado_revision.strip()
        if self.filtro_solo_recientes:
            filtros["solo_recientes"] = True
        if self.filtro_solo_con_alerta:
            filtros["solo_con_alerta"] = True
        return filtros

    def _aplicar_listado(self, datos: dict[str, Any]) -> None:
        raw_items = list(datos.get("items") or [])
        tipados = [_a_proyecto_ley_item(it) for it in raw_items if isinstance(it, dict)]
        self.items = tipados

        e1: list[ProyectoLeyItem] = []
        e2: list[ProyectoLeyItem] = []
        e3: list[ProyectoLeyItem] = []
        e4: list[ProyectoLeyItem] = []
        e5: list[ProyectoLeyItem] = []
        for item in tipados:
            etapa = item["etapa_orden"]
            if etapa == 1:
                e1.append(item)
            elif etapa == 2:
                e2.append(item)
            elif etapa == 3:
                e3.append(item)
            elif etapa == 4:
                e4.append(item)
            else:
                e5.append(item)

        self.etapa_1_items = e1
        self.etapa_2_items = e2
        self.etapa_3_items = e3
        self.etapa_4_items = e4
        self.etapa_5_items = e5

        kpis = dict(datos.get("kpis") or {})
        conteo_rev = dict(datos.get("conteo_por_revision") or {})
        self.kpi_vigentes = int(kpis.get("total") or len(tipados))
        self.kpi_recientes = int(kpis.get("recientes") or 0)
        self.kpi_con_alerta = int(kpis.get("con_alerta") or 0)
        self.kpi_aprobados = int(conteo_rev.get("aprobado") or 0)

    def _poblar_edicion(self, proyecto: dict[str, Any]) -> None:
        self.edit_numero_camara = str(proyecto.get("numero_camara") or "")
        self.edit_numero_senado = str(proyecto.get("numero_senado") or "")
        self.edit_tipo_ley = str(proyecto.get("tipo_ley") or "")
        self.edit_tema = str(proyecto.get("tema") or "")
        self.edit_grupo_tematico = str(proyecto.get("grupo_tematico") or "")
        self.edit_servicio = str(proyecto.get("servicio") or "")
        self.edit_actividad = str(proyecto.get("actividad") or "")
        self.edit_efecto = str(proyecto.get("efecto") or "")
        self.edit_estado = str(proyecto.get("estado") or "")
        self.edit_objeto = str(proyecto.get("objeto") or "")
        self.edit_titulo_boletin = str(proyecto.get("titulo_boletin") or "")
        self.edit_ubicacion_url = str(proyecto.get("ubicacion_url") or "")
        self.edit_ubicacion_texto = str(proyecto.get("ubicacion_texto") or "")
        self.edit_fecha_actualizacion = _limpiar_fecha(
            proyecto.get("fecha_ultima_actualizacion_cr")
        )
        self.edit_vigente = bool(proyecto.get("vigente", True))
        self.edit_producto_final = bool(proyecto.get("producto_final"))
        self.edit_estado_revision = str(proyecto.get("estado_revision") or "")
        self.detalle_es_reciente = bool(proyecto.get("es_reciente"))
        self.detalle_pendiente_ponente = bool(proyecto.get("pendiente_ponente"))
        self.detalle_alerta_cambio = bool(proyecto.get("alerta_cambio_estado"))

        highlights = proyecto.get("highlights")
        if isinstance(highlights, dict):
            contexto = str(highlights.get("contexto") or "").strip()
            ideas_raw = highlights.get("ideas") or []
            ideas_norm = [
                _normalizar_idea_highlight_pl(idea)
                for idea in ideas_raw
                if isinstance(idea, dict)
            ]
            ideas_filtradas = [
                idea
                for idea in ideas_norm
                if idea["etiqueta"] or idea["texto"] or idea["sub"]
            ]
            if not contexto and not ideas_filtradas:
                contexto = str(proyecto.get("highlights_raw") or "").strip()
            self.edit_highlights_contexto = contexto
            self.edit_highlights_ideas = ideas_filtradas
        elif isinstance(highlights, str) and highlights.strip():
            self.edit_highlights_contexto = highlights.strip()
            self.edit_highlights_ideas = []
        else:
            self.edit_highlights_contexto = str(
                proyecto.get("highlights_raw") or ""
            ).strip()
            self.edit_highlights_ideas = []

    def _aplicar_detalle(self, proyecto_id: str, detalle: dict[str, Any]) -> None:
        self.proyecto_seleccionado_id = proyecto_id
        proyecto = dict(detalle.get("proyecto") or {})
        self._poblar_edicion(proyecto)
        self.detalle_historial = [
            _a_historial_item(h)
            for h in (detalle.get("historial") or [])
            if isinstance(h, dict)
        ]
        self.detalle_relaciones = [
            _a_relacion_item(r)
            for r in (detalle.get("relaciones") or [])
            if isinstance(r, dict)
        ]
        if "es_reciente" in detalle:
            self.detalle_es_reciente = bool(detalle["es_reciente"])

    def _construir_highlights_payload(self) -> dict[str, Any] | None:
        ideas_limpias: list[dict[str, Any]] = []
        for idea in self.edit_highlights_ideas:
            texto = str(idea.get("texto") or "").strip()
            if not texto:
                continue
            item: dict[str, Any] = {"texto": texto}
            etiqueta = str(idea.get("etiqueta") or "").strip()
            if etiqueta:
                item["etiqueta"] = etiqueta
            sub_raw = idea.get("sub") or []
            if isinstance(sub_raw, list):
                subs = [str(s).strip() for s in sub_raw if str(s).strip()]
                if subs:
                    item["sub"] = subs
            ideas_limpias.append(item)

        contexto = self.edit_highlights_contexto.strip()
        if not contexto and not ideas_limpias:
            return None
        return {"contexto": contexto or None, "ideas": ideas_limpias}

    async def _recargar_listado(self) -> None:
        self.cargando = True
        self.error_msg = ""
        access_token = self._access_token
        refresh_token = self._refresh_token
        filtros = self._construir_filtros()

        def _consultar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return listar_proyectos_ley(sb, filtros=filtros)

        try:
            datos = await asyncio.to_thread(_consultar)
        except Exception as exc:
            self.error_msg = f"No se pudieron cargar los proyectos de ley: {exc}"
            self.cargando = False
            return

        self._aplicar_listado(datos)
        self.cargando = False

    def _limpiar_form_nuevo(self) -> None:
        self.nuevo_numero_camara = ""
        self.nuevo_numero_senado = ""
        self.nuevo_tipo_ley = "ley_ordinaria"
        self.nuevo_tema = ""
        self.nuevo_servicio = "todos"
        self.nuevo_estado = "pend_ponente_1er_debate"
        self.nuevo_objeto = ""
        self.nuevo_ubicacion_url = ""
        self.nuevo_fecha_actualizacion = ""

    # --- Setters explícitos: vista y filtros ---

    @rx.event
    def cambiar_vista(self, vista: str) -> None:
        """Alterna entre vista Kanban y vista Tabla."""
        limpia = vista.strip().lower()
        self.vista_activa = limpia if limpia in {"kanban", "tabla"} else "kanban"

    @rx.event
    def set_filtro_busqueda(self, valor: str) -> None:
        """Actualiza el filtro de búsqueda textual."""
        self.filtro_busqueda = valor

    @rx.event
    def set_filtro_servicio(self, valor: str) -> None:
        """Actualiza el filtro de servicio o sector energético."""
        self.filtro_servicio = valor

    @rx.event
    def set_filtro_estado_revision(self, valor: str) -> None:
        """Actualiza el filtro de estado de revisión."""
        self.filtro_estado_revision = valor

    @rx.event
    def set_filtro_solo_vigentes(self, valor: bool) -> None:
        """Actualiza el filtro de proyectos vigentes."""
        self.filtro_solo_vigentes = valor

    @rx.event
    def set_filtro_solo_recientes(self, valor: bool) -> None:
        """Actualiza el filtro de proyectos recientes (<= 30 días)."""
        self.filtro_solo_recientes = valor

    @rx.event
    def set_filtro_solo_con_alerta(self, valor: bool) -> None:
        """Actualiza el filtro de proyectos con alerta de cambio."""
        self.filtro_solo_con_alerta = valor

    # --- Setters explícitos: campos editables ---

    @rx.event
    def set_edit_numero_camara(self, valor: str) -> None:
        """Actualiza el número de Cámara en edición."""
        self.edit_numero_camara = valor

    @rx.event
    def set_edit_numero_senado(self, valor: str) -> None:
        """Actualiza el número de Senado en edición."""
        self.edit_numero_senado = valor

    @rx.event
    def set_edit_tipo_ley(self, valor: str) -> None:
        """Actualiza el tipo de ley en edición."""
        self.edit_tipo_ley = valor

    @rx.event
    def set_edit_tema(self, valor: str) -> None:
        """Actualiza el tema en edición."""
        self.edit_tema = valor

    @rx.event
    def set_edit_grupo_tematico(self, valor: str) -> None:
        """Actualiza el grupo temático en edición."""
        self.edit_grupo_tematico = valor

    @rx.event
    def set_edit_servicio(self, valor: str) -> None:
        """Actualiza el servicio en edición."""
        self.edit_servicio = valor

    @rx.event
    def set_edit_actividad(self, valor: str) -> None:
        """Actualiza la actividad en edición."""
        self.edit_actividad = valor

    @rx.event
    def set_edit_efecto(self, valor: str) -> None:
        """Actualiza el efecto en edición."""
        self.edit_efecto = valor

    @rx.event
    def set_edit_estado(self, valor: str) -> None:
        """Actualiza el estado legislativo en edición."""
        self.edit_estado = valor

    @rx.event
    def set_edit_objeto(self, valor: str) -> None:
        """Actualiza el objeto oficial en edición."""
        self.edit_objeto = valor

    @rx.event
    def set_edit_titulo_boletin(self, valor: str) -> None:
        """Actualiza el título de boletín en edición."""
        self.edit_titulo_boletin = valor

    @rx.event
    def set_edit_ubicacion_url(self, valor: str) -> None:
        """Actualiza la URL de ubicación en edición."""
        self.edit_ubicacion_url = valor

    @rx.event
    def set_edit_ubicacion_texto(self, valor: str) -> None:
        """Actualiza el texto de ubicación en edición."""
        self.edit_ubicacion_texto = valor

    @rx.event
    def set_edit_fecha_actualizacion(self, valor: str) -> None:
        """Actualiza la fecha de última actualización CR en edición."""
        self.edit_fecha_actualizacion = valor

    @rx.event
    def set_edit_vigente(self, valor: bool) -> None:
        """Actualiza la vigencia del proyecto de ley en edición."""
        self.edit_vigente = valor

    @rx.event
    def set_edit_producto_final(self, valor: bool) -> None:
        """Actualiza la marca de producto final en edición."""
        self.edit_producto_final = valor

    @rx.event
    def set_edit_estado_revision(self, valor: str) -> None:
        """Actualiza el estado de revisión en edición."""
        self.edit_estado_revision = valor

    @rx.event
    def set_edit_highlights_contexto(self, valor: str) -> None:
        """Actualiza el contexto narrativo de highlights en edición."""
        self.edit_highlights_contexto = valor

    # --- Setters explícitos: nueva relación normativa ---

    @rx.event
    def set_nueva_rel_tipo(self, valor: str) -> None:
        """Actualiza el tipo de relación normativa del formulario."""
        self.nueva_rel_tipo = valor

    @rx.event
    def set_nueva_rel_destino(self, valor: str) -> None:
        """Actualiza la norma destino del formulario de relación."""
        self.nueva_rel_destino = valor

    @rx.event
    def set_nueva_rel_detalle(self, valor: str) -> None:
        """Actualiza el detalle del formulario de relación."""
        self.nueva_rel_detalle = valor

    @rx.event
    def set_nueva_rel_evidencia(self, valor: str) -> None:
        """Actualiza la evidencia textual del formulario de relación."""
        self.nueva_rel_evidencia = valor

    # --- Setters explícitos: modal nuevo proyecto de ley ---

    @rx.event
    def set_nuevo_numero_camara(self, valor: str) -> None:
        """Actualiza el número de Cámara del nuevo proyecto."""
        self.nuevo_numero_camara = valor

    @rx.event
    def set_nuevo_numero_senado(self, valor: str) -> None:
        """Actualiza el número de Senado del nuevo proyecto."""
        self.nuevo_numero_senado = valor

    @rx.event
    def set_nuevo_tipo_ley(self, valor: str) -> None:
        """Actualiza el tipo de ley del nuevo proyecto."""
        self.nuevo_tipo_ley = valor

    @rx.event
    def set_nuevo_tema(self, valor: str) -> None:
        """Actualiza el tema del nuevo proyecto."""
        self.nuevo_tema = valor

    @rx.event
    def set_nuevo_servicio(self, valor: str) -> None:
        """Actualiza el servicio del nuevo proyecto."""
        self.nuevo_servicio = valor

    @rx.event
    def set_nuevo_estado(self, valor: str) -> None:
        """Actualiza el estado legislativo inicial del nuevo proyecto."""
        self.nuevo_estado = valor

    @rx.event
    def set_nuevo_objeto(self, valor: str) -> None:
        """Actualiza el objeto oficial del nuevo proyecto."""
        self.nuevo_objeto = valor

    @rx.event
    def set_nuevo_ubicacion_url(self, valor: str) -> None:
        """Actualiza la URL de ubicación del nuevo proyecto."""
        self.nuevo_ubicacion_url = valor

    @rx.event
    def set_nuevo_fecha_actualizacion(self, valor: str) -> None:
        """Actualiza la fecha de actualización CR del nuevo proyecto."""
        self.nuevo_fecha_actualizacion = valor

    @rx.event
    def abrir_modal_nuevo(self) -> None:
        """Abre el modal para registrar un nuevo proyecto de ley."""
        self._limpiar_form_nuevo()
        self.modal_nuevo_abierto = True

    @rx.event
    def cerrar_modal_nuevo(self) -> None:
        """Cierra el modal de nuevo proyecto de ley."""
        self.modal_nuevo_abierto = False

    # --- Helpers de highlights ---

    @rx.event
    def agregar_idea_highlight(self) -> None:
        """Agrega una nueva idea vacía al editor de highlights."""
        self.edit_highlights_ideas = [
            *self.edit_highlights_ideas,
            {"etiqueta": "", "texto": "", "sub": [], "mostrar_sub": False},
        ]

    @rx.event
    def eliminar_idea_highlight(self, idx: int) -> None:
        """Elimina la idea en la posición indicada del editor de highlights."""
        if idx < 0 or idx >= len(self.edit_highlights_ideas):
            return
        self.edit_highlights_ideas = [
            idea for i, idea in enumerate(self.edit_highlights_ideas) if i != idx
        ]

    def _actualizar_campo_idea(self, idx: int, campo: str, valor: Any) -> None:
        if idx < 0 or idx >= len(self.edit_highlights_ideas):
            return
        actualizadas: list[IdeaHighlightPL] = [
            {
                "etiqueta": str(idea.get("etiqueta") or ""),
                "texto": str(idea.get("texto") or ""),
                "sub": list(idea.get("sub") or []),
                "mostrar_sub": bool(idea.get("mostrar_sub")),
            }
            for idea in self.edit_highlights_ideas
        ]
        if campo == "etiqueta":
            actualizadas[idx]["etiqueta"] = str(valor)
        elif campo == "texto":
            actualizadas[idx]["texto"] = str(valor)
        elif campo == "sub":
            actualizadas[idx]["sub"] = list(valor)
            actualizadas[idx]["mostrar_sub"] = True
        elif campo == "mostrar_sub":
            actualizadas[idx]["mostrar_sub"] = bool(valor)
        self.edit_highlights_ideas = actualizadas

    @rx.event
    def habilitar_sub_idea(self, idx: int) -> None:
        """Muestra el campo de sub-viñetas bajo demanda para la idea indicada."""
        self._actualizar_campo_idea(idx, "mostrar_sub", True)

    @rx.event
    def actualizar_idea_etiqueta(self, idx: int, valor: str) -> None:
        """Actualiza la etiqueta opcional de una idea de highlight."""
        self._actualizar_campo_idea(idx, "etiqueta", valor)

    @rx.event
    def actualizar_idea_texto(self, idx: int, valor: str) -> None:
        """Actualiza el texto explicativo de una idea de highlight."""
        self._actualizar_campo_idea(idx, "texto", valor)

    @rx.event
    def actualizar_idea_sub(self, idx: int, valor: str) -> None:
        """Actualiza las sub-viñetas separadas por salto de línea."""
        sub_lista = [linea.strip() for linea in valor.splitlines() if linea.strip()]
        self._actualizar_campo_idea(idx, "sub", sub_lista)

    # --- Acciones de red: listado y filtros ---

    @rx.event
    async def cargar_proyectos_ley(self) -> Any:
        """Verifica sesión y carga el inventario vivo de Proyectos de Ley."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")
        await self._recargar_listado()
        return None

    @rx.event
    async def aplicar_filtros(self) -> None:
        """Aplica los filtros actuales y recarga el listado."""
        await self._recargar_listado()

    @rx.event
    async def limpiar_filtros(self) -> None:
        """Restablece los filtros a valores por defecto y recarga."""
        self.filtro_busqueda = ""
        self.filtro_servicio = ""
        self.filtro_estado_revision = ""
        self.filtro_solo_vigentes = True
        self.filtro_solo_recientes = False
        self.filtro_solo_con_alerta = False
        await self._recargar_listado()

    # --- Drawer de detalle y edición ---

    @rx.event
    async def abrir_detalle(self, proyecto_id: str) -> None:
        """Abre el drawer de detalle preservando los filtros del listado."""
        pl_id = proyecto_id.strip()
        if not pl_id:
            return
        self.proyecto_seleccionado_id = pl_id
        self.drawer_abierto = True
        self.cargando_detalle = True
        self.error_msg = ""
        access_token = self._access_token
        refresh_token = self._refresh_token

        def _consultar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return obtener_detalle_proyecto_ley(sb, pl_id)

        try:
            detalle = await asyncio.to_thread(_consultar)
        except Exception as exc:
            self.error_msg = f"No se pudo cargar el proyecto de ley: {exc}"
            self.cargando_detalle = False
            return

        self._aplicar_detalle(pl_id, detalle)
        self.cargando_detalle = False

    @rx.event
    def cerrar_drawer(self) -> None:
        """Cierra el drawer de detalle conservando filtros y vista activa."""
        self.drawer_abierto = False

    @rx.event
    async def guardar_cambios(self) -> AsyncGenerator[Any, None]:
        """Guarda los cambios editados del proyecto de ley y refresca el tablero."""
        pl_id = self.proyecto_seleccionado_id.strip()
        if not pl_id:
            yield rx.toast.error("No hay proyecto de ley seleccionado.", duration=5000)
            return

        self.accion_en_curso = "guardar"
        self.error_msg = ""
        yield

        cambios: dict[str, Any] = {
            "numero_camara": self.edit_numero_camara.strip() or "N/A",
            "numero_senado": self.edit_numero_senado.strip() or "N/A",
            "tipo_ley": self.edit_tipo_ley.strip() or None,
            "tema": self.edit_tema.strip() or None,
            "grupo_tematico": self.edit_grupo_tematico.strip() or None,
            "servicio": self.edit_servicio.strip() or None,
            "actividad": self.edit_actividad.strip() or None,
            "efecto": self.edit_efecto.strip() or None,
            "estado": self.edit_estado.strip() or None,
            "objeto": self.edit_objeto.strip() or None,
            "titulo_boletin": self.edit_titulo_boletin.strip() or None,
            "ubicacion_url": self.edit_ubicacion_url.strip() or None,
            "ubicacion_texto": self.edit_ubicacion_texto.strip() or None,
            "fecha_ultima_actualizacion_cr": self.edit_fecha_actualizacion.strip() or None,
            "vigente": bool(self.edit_vigente),
            "producto_final": bool(self.edit_producto_final),
        }
        highlights_payload = self._construir_highlights_payload()
        if highlights_payload is not None:
            cambios["highlights"] = highlights_payload

        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id
        filtros = self._construir_filtros()

        def _guardar() -> tuple[dict[str, Any], dict[str, Any]]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            guardar_edicion_proyecto_ley(sb, usuario_id, pl_id, cambios)
            detalle_act = obtener_detalle_proyecto_ley(sb, pl_id)
            listado_act = listar_proyectos_ley(sb, filtros=filtros)
            return detalle_act, listado_act

        try:
            detalle, listado = await asyncio.to_thread(_guardar)
        except Exception as exc:
            self.error_msg = f"No se pudieron guardar los cambios: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self._aplicar_detalle(pl_id, detalle)
        self._aplicar_listado(listado)
        yield rx.toast.success("Cambios guardados correctamente.", duration=4000)

    async def _transicionar_estado(
        self, accion: str, nuevo_estado: str, mensaje_ok: str
    ) -> AsyncGenerator[Any, None]:
        pl_id = self.proyecto_seleccionado_id.strip()
        if not pl_id:
            yield rx.toast.error("No hay proyecto de ley seleccionado.", duration=5000)
            return

        self.accion_en_curso = accion
        self.error_msg = ""
        yield

        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id
        filtros = self._construir_filtros()

        def _ejecutar() -> tuple[dict[str, Any], dict[str, Any]]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            detalle_act = cambiar_estado_y_obtener_detalle_pl(
                sb, usuario_id, pl_id, nuevo_estado
            )
            listado_act = listar_proyectos_ley(sb, filtros=filtros)
            return detalle_act, listado_act

        try:
            detalle, listado = await asyncio.to_thread(_ejecutar)
        except Exception as exc:
            self.error_msg = f"No se pudo cambiar el estado: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self._aplicar_detalle(pl_id, detalle)
        self._aplicar_listado(listado)
        yield rx.toast.success(mensaje_ok, duration=4000)

    @rx.event
    async def aprobar_proyecto(self) -> AsyncGenerator[Any, None]:
        """Aprueba el proyecto de ley seleccionado."""
        async for ev in self._transicionar_estado(
            "aprobar", "aprobado", "Proyecto de ley aprobado."
        ):
            yield ev

    @rx.event
    async def rechazar_proyecto(self) -> AsyncGenerator[Any, None]:
        """Rechaza el proyecto de ley seleccionado."""
        async for ev in self._transicionar_estado(
            "rechazar", "rechazado", "Proyecto de ley rechazado."
        ):
            yield ev

    @rx.event
    async def devolver_proyecto(self) -> AsyncGenerator[Any, None]:
        """Devuelve el proyecto de ley seleccionado a revisión."""
        async for ev in self._transicionar_estado(
            "devolver", "pendiente_revision", "Proyecto de ley devuelto a revisión."
        ):
            yield ev

    # --- Creación manual ---

    @rx.event
    async def crear_proyecto_nuevo(self) -> AsyncGenerator[Any, None]:
        """Crea un nuevo proyecto de ley manual desde el modal y recarga la vista."""
        self.accion_en_curso = "crear"
        self.error_msg = ""
        yield

        datos: dict[str, Any] = {
            "numero_camara": self.nuevo_numero_camara.strip() or "N/A",
            "numero_senado": self.nuevo_numero_senado.strip() or "N/A",
            "tipo_ley": self.nuevo_tipo_ley.strip() or "ley_ordinaria",
            "tema": self.nuevo_tema.strip() or None,
            "servicio": self.nuevo_servicio.strip() or "todos",
            "estado": self.nuevo_estado.strip() or "pend_ponente_1er_debate",
            "objeto": self.nuevo_objeto.strip() or None,
            "ubicacion_url": self.nuevo_ubicacion_url.strip() or None,
            "fecha_ultima_actualizacion_cr": self.nuevo_fecha_actualizacion.strip() or None,
        }
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id
        filtros = self._construir_filtros()

        def _crear() -> tuple[dict[str, Any], dict[str, Any]]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            creado = crear_proyecto_ley_manual(sb, usuario_id, datos)
            listado_act = listar_proyectos_ley(sb, filtros=filtros)
            return creado, listado_act

        try:
            creado, listado = await asyncio.to_thread(_crear)
        except Exception as exc:
            self.error_msg = f"No se pudo crear el proyecto de ley: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self._aplicar_listado(listado)
        self.modal_nuevo_abierto = False
        self._limpiar_form_nuevo()
        nuevo_id = str(creado.get("id") or "")
        if nuevo_id:
            self.proyecto_seleccionado_id = nuevo_id
        yield rx.toast.success("Proyecto de ley creado correctamente.", duration=4000)

    # --- Relaciones normativas ---

    @rx.event
    async def confirmar_relacion(self, relacion_id: str) -> AsyncGenerator[Any, None]:
        """Marca una relación normativa detectada automáticamente como revisada."""
        pl_id = self.proyecto_seleccionado_id.strip()
        if not pl_id:
            yield rx.toast.error("No hay proyecto de ley seleccionado.", duration=5000)
            return

        self.accion_en_curso = f"rel_confirmar:{relacion_id}"
        self.error_msg = ""
        yield
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id

        def _confirmar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return gestionar_relacion_y_obtener_detalle_pl(
                sb, usuario_id, pl_id, "confirmar", {"id": relacion_id}
            )

        try:
            detalle = await asyncio.to_thread(_confirmar)
        except Exception as exc:
            self.error_msg = f"No se pudo confirmar la relación: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self._aplicar_detalle(pl_id, detalle)
        yield rx.toast.success("Relación normativa confirmada.", duration=4000)

    @rx.event
    async def crear_relacion(self) -> AsyncGenerator[Any, None]:
        """Crea una relación normativa con evidencia textual obligatoria."""
        pl_id = self.proyecto_seleccionado_id.strip()
        if not pl_id:
            yield rx.toast.error("No hay proyecto de ley seleccionado.", duration=5000)
            return

        self.accion_en_curso = "rel_crear"
        self.error_msg = ""
        yield
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id
        payload = {
            "tipo_relacion": self.nueva_rel_tipo,
            "destino_texto": self.nueva_rel_destino,
            "detalle": self.nueva_rel_detalle,
            "campo_fuente": "Manual",
            "evidencia": self.nueva_rel_evidencia,
        }

        def _crear() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return gestionar_relacion_y_obtener_detalle_pl(
                sb, usuario_id, pl_id, "crear", payload
            )

        try:
            detalle = await asyncio.to_thread(_crear)
        except Exception as exc:
            self.error_msg = f"No se pudo crear la relación: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.nueva_rel_destino = ""
        self.nueva_rel_detalle = ""
        self.nueva_rel_evidencia = ""
        self._aplicar_detalle(pl_id, detalle)
        yield rx.toast.success("Relación normativa agregada.", duration=4000)

    @rx.event
    async def eliminar_relacion(self, relacion_id: str) -> AsyncGenerator[Any, None]:
        """Elimina una relación normativa asociada al proyecto de ley."""
        pl_id = self.proyecto_seleccionado_id.strip()
        if not pl_id:
            yield rx.toast.error("No hay proyecto de ley seleccionado.", duration=5000)
            return

        self.accion_en_curso = f"rel_eliminar:{relacion_id}"
        self.error_msg = ""
        yield
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id

        def _eliminar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return gestionar_relacion_y_obtener_detalle_pl(
                sb, usuario_id, pl_id, "eliminar", {"id": relacion_id}
            )

        try:
            detalle = await asyncio.to_thread(_eliminar)
        except Exception as exc:
            self.error_msg = f"No se pudo eliminar la relación: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self._aplicar_detalle(pl_id, detalle)
        yield rx.toast.success("Relación normativa eliminada.", duration=4000)

    # --- Re-análisis con IA en segundo plano ---

    @rx.event(background=True)
    async def reanalizar_con_ia(self) -> Any:
        """Re-ejecuta el análisis de IA sobre el proyecto de ley sin bloquear la UI."""
        async with self:
            if not self.autenticado or not self.activo:
                return rx.redirect("/login")
            pl_id = self.proyecto_seleccionado_id.strip()
            if not pl_id:
                self.error_msg = "No hay proyecto de ley seleccionado para re-analizar."
                return rx.toast.error(self.error_msg, duration=5000)
            access_token = self._access_token
            refresh_token = self._refresh_token
            filtros = self._construir_filtros()
            self.accion_en_curso = "reanalizar"
            self.error_msg = ""

        error_msg = ""
        detalle: dict[str, Any] = {}
        listado: dict[str, Any] = {}
        try:
            await asyncio.to_thread(reanalizar_proyecto_ley, pl_id)

            def _recargar() -> tuple[dict[str, Any], dict[str, Any]]:
                sb = crear_cliente_supabase_usuario(
                    access_token=access_token,
                    refresh_token=refresh_token,
                )
                det = obtener_detalle_proyecto_ley(sb, pl_id)
                lst = listar_proyectos_ley(sb, filtros=filtros)
                return det, lst

            detalle, listado = await asyncio.to_thread(_recargar)
        except Exception as exc:
            error_msg = f"No se pudo re-analizar el proyecto de ley: {exc}"

        async with self:
            if error_msg:
                self.error_msg = error_msg
            else:
                if detalle:
                    self._aplicar_detalle(pl_id, detalle)
                if listado:
                    self._aplicar_listado(listado)
            self.accion_en_curso = ""

        if error_msg:
            return rx.toast.error(error_msg, duration=5000)
        return rx.toast.success("Proyecto de ley re-analizado con IA.", duration=4000)
