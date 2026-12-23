"""Estado de la vista de trazabilidad normativa (T109)."""

from __future__ import annotations

import asyncio
from typing import Any, TypedDict

import reflex as rx

from normativo.servicios_web import obtener_datos_trazabilidad
from normativo_web.estado.sesion import SesionState


class RelacionItem(TypedDict):
    """Relación normativa normalizada para tabla y pestaña de trámite."""

    id: str
    tipo_relacion: str
    origen_documento_id: str
    origen_proyecto_ley_id: str
    origen_titulo: str
    origen_numero: str
    origen_entidad: str
    origen_tipo_documento: str
    origen_estado: str
    destino_texto: str
    destino_clave: str
    destino_documento_id: str
    detalle: str
    campo_fuente: str
    evidencia: str
    detectada_auto: bool
    revisada: bool


class EnlaceGrupo(TypedDict):
    """Enlace individual dentro de un nodo agrupado por norma destino."""

    id: str
    tipo_relacion: str
    origen_documento_id: str
    origen_proyecto_ley_id: str
    origen_titulo: str
    origen_numero: str
    origen_entidad: str
    origen_tipo_documento: str
    detalle: str
    evidencia: str
    revisada: bool


class GrupoDestinoTrazabilidad(TypedDict):
    """Agrupación de relaciones que apuntan a la misma norma destino."""

    destino_clave: str
    destino_texto: str
    destino_documento_id: str
    total_enlaces: int
    enlaces: list[EnlaceGrupo]


class PendienteDocumentarItem(TypedDict):
    """Documento con efecto normativo sin relaciones documentadas."""

    documento_id: str
    titulo: str
    numero: str
    entidad_emisora: str
    efecto: str
    normas_afectadas: str
    estado: str


def _normalizar_relacion(raw: dict[str, Any]) -> RelacionItem:
    return {
        "id": str(raw.get("id") or ""),
        "tipo_relacion": str(raw.get("tipo_relacion") or ""),
        "origen_documento_id": str(raw.get("origen_documento_id") or ""),
        "origen_proyecto_ley_id": str(raw.get("origen_proyecto_ley_id") or ""),
        "origen_titulo": str(raw.get("origen_titulo") or ""),
        "origen_numero": str(raw.get("origen_numero") or ""),
        "origen_entidad": str(raw.get("origen_entidad") or ""),
        "origen_tipo_documento": str(raw.get("origen_tipo_documento") or ""),
        "origen_estado": str(raw.get("origen_estado") or ""),
        "destino_texto": str(raw.get("destino_texto") or ""),
        "destino_clave": str(raw.get("destino_clave") or ""),
        "destino_documento_id": str(raw.get("destino_documento_id") or ""),
        "detalle": str(raw.get("detalle") or ""),
        "campo_fuente": str(raw.get("campo_fuente") or ""),
        "evidencia": str(raw.get("evidencia") or ""),
        "detectada_auto": bool(raw.get("detectada_auto")),
        "revisada": bool(raw.get("revisada")),
    }


def _normalizar_enlace(raw: dict[str, Any]) -> EnlaceGrupo:
    return {
        "id": str(raw.get("id") or ""),
        "tipo_relacion": str(raw.get("tipo_relacion") or ""),
        "origen_documento_id": str(raw.get("origen_documento_id") or ""),
        "origen_proyecto_ley_id": str(raw.get("origen_proyecto_ley_id") or ""),
        "origen_titulo": str(raw.get("origen_titulo") or ""),
        "origen_numero": str(raw.get("origen_numero") or ""),
        "origen_entidad": str(raw.get("origen_entidad") or ""),
        "origen_tipo_documento": str(raw.get("origen_tipo_documento") or ""),
        "detalle": str(raw.get("detalle") or ""),
        "evidencia": str(raw.get("evidencia") or ""),
        "revisada": bool(raw.get("revisada")),
    }


def _normalizar_grupo_destino(raw: dict[str, Any]) -> GrupoDestinoTrazabilidad:
    enlaces_raw = list(raw.get("enlaces") or [])
    enlaces = [_normalizar_enlace(dict(e)) for e in enlaces_raw]
    total_raw = raw.get("total_enlaces")
    return {
        "destino_clave": str(raw.get("destino_clave") or ""),
        "destino_texto": str(raw.get("destino_texto") or ""),
        "destino_documento_id": str(raw.get("destino_documento_id") or ""),
        "total_enlaces": int(total_raw) if total_raw is not None else len(enlaces),
        "enlaces": enlaces,
    }


def _normalizar_pendiente(raw: dict[str, Any]) -> PendienteDocumentarItem:
    return {
        "documento_id": str(raw.get("documento_id") or raw.get("id") or ""),
        "titulo": str(raw.get("titulo") or ""),
        "numero": str(raw.get("numero") or ""),
        "entidad_emisora": str(raw.get("entidad_emisora") or ""),
        "efecto": str(raw.get("efecto") or ""),
        "normas_afectadas": str(raw.get("normas_afectadas") or ""),
        "estado": str(raw.get("estado") or ""),
    }


class TrazabilidadState(SesionState):
    """Administra filtros, métricas y vistas del mapa de trazabilidad normativa."""

    filtro_tipo: str = "todos"
    filtro_alcance: str = "todos"
    filtro_busqueda: str = ""
    tab_activa: str = "mapa"

    total_relaciones: int = 0
    pendientes_revisar: int = 0
    total_cambios_tramite: int = 0
    total_pendientes_documentar: int = 0

    relaciones: list[RelacionItem] = []
    cambios_en_tramite: list[RelacionItem] = []
    pendientes_documentar: list[PendienteDocumentarItem] = []
    grupos_destino: list[GrupoDestinoTrazabilidad] = []

    cargando: bool = False
    error_msg: str = ""

    # --- Setters explícitos (Reflex 0.12.1) ---

    @rx.event
    def set_filtro_tipo(self, valor: str) -> None:
        """Actualiza el filtro de tipo de relación."""
        self.filtro_tipo = valor

    @rx.event
    def set_filtro_alcance(self, valor: str) -> None:
        """Actualiza el filtro de alcance (todos, definitivas, proyectos)."""
        self.filtro_alcance = valor

    @rx.event
    def set_filtro_busqueda(self, valor: str) -> None:
        """Actualiza el término de búsqueda textual."""
        self.filtro_busqueda = valor

    @rx.event
    def set_tab_activa(self, valor: str) -> None:
        """Cambia la pestaña activa de trazabilidad."""
        if valor in {"mapa", "tabla", "tramite", "pendientes"}:
            self.tab_activa = valor

    # --- Carga y filtros ---

    @rx.event
    async def cargar_trazabilidad(self) -> Any:
        """Carga métricas, relaciones, cambios en trámite y pendientes bajo RLS."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        self.cargando = True
        self.error_msg = ""
        tipo_filtro = (
            self.filtro_tipo.strip()
            if self.filtro_tipo.strip() and self.filtro_tipo.strip() != "todos"
            else None
        )
        alcance = self.filtro_alcance.strip() or "todos"
        busqueda = self.filtro_busqueda.strip() or None

        try:
            sb = self._cliente_usuario()
            datos = await asyncio.to_thread(
                obtener_datos_trazabilidad,
                sb,
                tipo_relacion=tipo_filtro,
                alcance=alcance,
                busqueda=busqueda,
            )
        except Exception as exc:
            self.error_msg = f"No se pudo cargar la trazabilidad normativa: {exc}"
            self.cargando = False
            return None

        metricas = dict(datos.get("metricas") or {})
        self.total_relaciones = int(metricas.get("total_relaciones") or 0)
        self.pendientes_revisar = int(metricas.get("pendientes_revisar") or 0)
        self.total_cambios_tramite = int(metricas.get("cambios_en_tramite") or 0)
        self.total_pendientes_documentar = int(
            metricas.get("pendientes_documentar") or 0
        )
        self.relaciones = [
            _normalizar_relacion(dict(r)) for r in (datos.get("relaciones") or [])
        ]
        self.cambios_en_tramite = [
            _normalizar_relacion(dict(r))
            for r in (datos.get("cambios_en_tramite") or [])
        ]
        self.pendientes_documentar = [
            _normalizar_pendiente(dict(p))
            for p in (datos.get("pendientes_documentar") or [])
        ]
        self.grupos_destino = [
            _normalizar_grupo_destino(dict(g))
            for g in (datos.get("grupos_destino") or [])
        ]
        self.cargando = False
        return None

    @rx.event
    async def aplicar_filtros(self) -> Any:
        """Aplica los filtros actuales y recarga la vista."""
        return await self.cargar_trazabilidad()

    @rx.event
    async def limpiar_filtros(self) -> Any:
        """Restablece los filtros por defecto y recarga la vista."""
        self.filtro_tipo = "todos"
        self.filtro_alcance = "todos"
        self.filtro_busqueda = ""
        return await self.cargar_trazabilidad()
