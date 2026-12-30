"""Estado de exportación de Excel (.xlsx) por corte mensual o rango acumulado (T099)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from typing import Any

import reflex as rx

from normativo.exportes.xlsx import (
    exportar_excel_periodo,
    obtener_resumen_exportacion_excel,
)
from normativo_web.estado.sesion import SesionState

_ZONA_COLOMBIA = timezone(timedelta(hours=-5))


def _mes_actual_colombia() -> str:
    """Devuelve el mes actual en formato YYYY-MM para hora Colombia (UTC-5)."""
    return datetime.now(_ZONA_COLOMBIA).strftime("%Y-%m")


class ExportarState(SesionState):
    """Gestiona filtros de periodo, resumen por hoja y descarga de Excel (.xlsx)."""

    modo_periodo: str = "unico"
    corte_desde: str = ""
    corte_hasta: str = ""
    incluir_trazabilidad: bool = False

    cargando: bool = False
    descargando: bool = False
    error: str = ""

    total_aprobados: int = 0
    pendientes_revision: int = 0
    conteo_todos: int = 0
    conteo_energia: int = 0
    conteo_gas: int = 0
    conteo_proyectos: int = 0
    conteo_actos: int = 0
    conteo_proyectos_ley: int = 0

    def _asegurar_cortes_por_defecto(self) -> None:
        if not self.corte_desde.strip():
            self.corte_desde = _mes_actual_colombia()
        if self.modo_periodo == "unico" or not self.corte_hasta.strip():
            self.corte_hasta = self.corte_desde

    def _rango_efectivo(self) -> tuple[str | None, str | None, str]:
        desde = self.corte_desde.strip() or None
        if self.modo_periodo == "unico":
            return desde, desde, ""
        hasta = self.corte_hasta.strip() or None
        if desde and hasta and desde > hasta:
            return (
                desde,
                hasta,
                "El corte inicial no puede ser posterior al corte final.",
            )
        return desde, hasta, ""

    def _aplicar_resumen(self, resumen: dict[str, Any]) -> None:
        por_hoja_raw = resumen.get("por_hoja")
        por_hoja = por_hoja_raw if isinstance(por_hoja_raw, dict) else {}
        self.conteo_todos = int(por_hoja.get("Todos") or 0)
        self.conteo_energia = int(por_hoja.get("Energía") or 0)
        self.conteo_gas = int(por_hoja.get("Gas") or 0)
        self.conteo_proyectos = int(por_hoja.get("Proyectos") or 0)
        self.conteo_actos = int(
            por_hoja.get("Actos Adm. Particulares") or 0
        )
        self.conteo_proyectos_ley = int(por_hoja.get("Proyectos de Ley") or 0)
        self.total_aprobados = int(resumen.get("total_aprobados") or 0)
        self.pendientes_revision = int(resumen.get("pendientes_revision") or 0)

    async def _cargar_resumen_actual(self) -> AsyncGenerator[Any, None]:
        desde, hasta, error_rango = self._rango_efectivo()
        if error_rango:
            self.error = error_rango
            self.cargando = False
            return

        self.error = ""
        self.cargando = True
        yield
        try:
            sb_user = self._cliente_usuario()
            resumen = await asyncio.to_thread(
                obtener_resumen_exportacion_excel,
                sb_user,
                desde,
                hasta,
            )
        except Exception as exc:
            self.error = f"No se pudo consultar el resumen de exportación: {exc}"
            self.cargando = False
            yield rx.toast.error(self.error, duration=5000)
            return

        self._aplicar_resumen(resumen)
        self.cargando = False

    @rx.event
    async def cargar_exportar(self) -> AsyncGenerator[Any, None]:
        """Verifica sesión, fija el mes actual por defecto y consulta el resumen."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return
        self._asegurar_cortes_por_defecto()
        async for evento in self._cargar_resumen_actual():
            yield evento

    @rx.event
    async def cambiar_modo_periodo(self, modo: str) -> AsyncGenerator[Any, None]:
        """Alterna entre corte mensual único y rango acumulado."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return
        modo_normalizado = "rango" if modo == "rango" else "unico"
        self.modo_periodo = modo_normalizado
        self._asegurar_cortes_por_defecto()
        if modo_normalizado == "unico":
            self.corte_hasta = self.corte_desde
        async for evento in self._cargar_resumen_actual():
            yield evento

    @rx.event
    async def set_corte_desde(self, valor: str) -> AsyncGenerator[Any, None]:
        """Actualiza el corte inicial y refresca los conteos por hoja."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return
        self.corte_desde = valor.strip()
        if self.modo_periodo == "unico":
            self.corte_hasta = self.corte_desde
        async for evento in self._cargar_resumen_actual():
            yield evento

    @rx.event
    async def set_corte_hasta(self, valor: str) -> AsyncGenerator[Any, None]:
        """Actualiza el corte final y refresca los conteos por hoja."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return
        self.corte_hasta = valor.strip()
        async for evento in self._cargar_resumen_actual():
            yield evento

    @rx.event
    def toggle_trazabilidad(self, valor: bool) -> None:
        """Activa o desactiva la inclusión de columnas de trazabilidad."""
        self.incluir_trazabilidad = bool(valor)

    @rx.event
    async def descargar_excel(self) -> AsyncGenerator[Any, None]:
        """Genera y descarga el archivo Excel (.xlsx) del periodo seleccionado."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return

        self._asegurar_cortes_por_defecto()
        desde, hasta, error_rango = self._rango_efectivo()
        if error_rango:
            self.error = error_rango
            yield rx.toast.error(error_rango, duration=5000)
            return

        self.error = ""
        self.descargando = True
        yield
        try:
            sb_user = self._cliente_usuario()
            contenido, nombre_archivo, resumen = await asyncio.to_thread(
                lambda: exportar_excel_periodo(
                    sb_user,
                    corte_desde=desde,
                    corte_hasta=hasta,
                    incluir_trazabilidad=self.incluir_trazabilidad,
                )
            )
        except Exception as exc:
            self.error = f"No se pudo generar el archivo Excel: {exc}"
            self.descargando = False
            yield rx.toast.error(self.error, duration=6000)
            return

        self._aplicar_resumen(resumen)
        self.descargando = False
        yield rx.toast.success(
            f"Excel generado: {nombre_archivo} ({self.total_aprobados} registros).",
            duration=4500,
        )
        yield rx.download(data=contenido, filename=nombre_archivo)
