"""Estado del dashboard ejecutivo de inicio."""

from __future__ import annotations

import asyncio
from typing import Any, TypedDict

import reflex as rx

from normativo.db import crear_cliente_supabase_usuario
from normativo.servicios_web import obtener_dashboard_inicio
from normativo_web.estado.sesion import SesionState


class ServicioBloque(TypedDict):
    """Resumen de conteo de un energético dentro de un bloque."""

    servicio: str
    cantidad: int


class BloqueEnergetico(TypedDict):
    """Bloque temático de los 13 energéticos para el tablero de inicio."""

    bloque: str
    total: int
    servicios: list[ServicioBloque]


class InicioState(SesionState):
    """Carga KPIs, distribución por bloques energéticos y actividad aprobada."""

    corte_mes: str = ""
    cortes_disponibles: list[str] = []
    pendientes_revision: int = 0
    kpi_definitivas: dict[str, Any] = {}
    kpi_proyectos: dict[str, Any] = {}
    kpi_actos: dict[str, Any] = {}
    kpi_leyes: dict[str, Any] = {}
    bloques_energeticos: list[BloqueEnergetico] = []
    pulso_diario: list[dict[str, Any]] = []
    por_entidad: list[dict[str, Any]] = []
    por_tipo_norma: list[dict[str, Any]] = []
    por_actividad: list[dict[str, Any]] = []
    por_efecto: list[dict[str, Any]] = []
    ultimos_aprobados: list[dict[str, Any]] = []
    cargando_inicio: bool = False
    error_inicio: str = ""

    @rx.event
    async def cargar_inicio(self) -> Any:
        """Verifica sesión y consulta los agregados del dashboard ejecutivo."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        self.cargando_inicio = True
        self.error_inicio = ""
        access_token = self._access_token
        refresh_token = self._refresh_token
        corte_filtro = self.corte_mes.strip() or None

        def _consultar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return obtener_dashboard_inicio(sb, corte_mes=corte_filtro)

        try:
            datos = await asyncio.to_thread(_consultar)
        except Exception as exc:
            self.error_inicio = f"No se pudo cargar el tablero de inicio: {exc}"
            self.cargando_inicio = False
            return None

        kpis = dict(datos.get("kpis") or {})
        self.corte_mes = str(datos.get("corte_mes_activo") or "")
        self.cortes_disponibles = list(datos.get("cortes_disponibles") or [])
        self.pendientes_revision = int(datos.get("pendientes_revision") or 0)
        self.kpi_definitivas = dict(kpis.get("definitivas") or {})
        self.kpi_proyectos = dict(kpis.get("proyectos_regulatorios") or {})
        self.kpi_actos = dict(kpis.get("actos_particulares") or {})
        self.kpi_leyes = dict(kpis.get("proyectos_ley") or {})
        self.bloques_energeticos = list(datos.get("energeticos_bloques") or [])
        self.pulso_diario = list(datos.get("pulso_diario") or [])
        self.por_entidad = list(datos.get("por_entidad") or [])
        self.por_tipo_norma = list(datos.get("por_tipo_norma") or [])
        self.por_actividad = list(datos.get("por_actividad") or [])
        self.por_efecto = list(datos.get("por_efecto") or [])
        self.ultimos_aprobados = list(datos.get("ultimos_aprobados") or [])
        self.cargando_inicio = False
        return None

    @rx.event
    async def cambiar_corte_mes(self, corte: str) -> Any:
        """Actualiza el corte mensual seleccionado y recarga el dashboard."""
        self.corte_mes = corte.strip()
        return await self.cargar_inicio()
