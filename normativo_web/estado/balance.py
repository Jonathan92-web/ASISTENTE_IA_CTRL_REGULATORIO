"""Estado del Balance Normativo Anual (T110)."""

from __future__ import annotations

import asyncio
from typing import Any, TypedDict

import reflex as rx

from normativo.db import crear_cliente_supabase_usuario
from normativo.servicios_balance import (
    listar_anios_disponibles_balance,
    obtener_balance_anual,
)
from normativo_web.estado.sesion import SesionState


class ConteoItem(TypedDict):
    """Par etiqueta/cantidad para gráficas y rankings."""

    nombre: str
    cantidad: int


class ServicioBloqueBalance(TypedDict):
    """Conteo de un energético dentro de un bloque temático."""

    servicio: str
    cantidad: int


class BloqueEnergeticoBalance(TypedDict):
    """Bloque temático de los 13 energéticos en el balance anual."""

    bloque: str
    total: int
    servicios: list[ServicioBloqueBalance]


class SerieMensualTipoItem(TypedDict):
    """Punto mensual clasificado por tipo documental."""

    mes: str
    etiqueta: str
    definitivas: int
    proyectos: int
    actos: int
    total: int


class SerieMensualSectorItem(TypedDict):
    """Punto mensual clasificado por macrosector energético."""

    mes: str
    etiqueta: str
    electrico: int
    hidrocarburos: int
    transversal: int
    total: int


class NormaIntervenidaItem(TypedDict):
    """Norma más frecuentemente referenciada/modificada en el año."""

    destino_clave: str
    destino_texto: str
    total_normas_origen: int
    total_menciones: int


class ConversionItem(TypedDict):
    """Seguimiento de conversión de proyecto regulatorio a norma definitiva."""

    proyecto_documento_id: str
    entidad_emisora: str
    tipo_norma: str
    numero: str
    titulo: str
    corte_mes: str
    convertido: bool
    metodo: str
    definitiva_documento_id: str
    definitiva_numero: str
    definitiva_corte_mes: str


class AvanceEtapaItem(TypedDict):
    """Conteo de proyectos de ley vigentes por etapa legislativa."""

    etapa: int
    etiqueta: str
    cantidad: int


class ActoResumenItem(TypedDict):
    """Resumen de un acto administrativo particular aprobado en el año."""

    documento_id: str
    entidad_emisora: str
    tipo_norma: str
    numero: str
    titulo: str
    servicio: str
    corte_mes: str
    fecha_publicacion: str
    ubicacion_url: str


def _a_conteo_items(raw: list[Any]) -> list[ConteoItem]:
    resultado: list[ConteoItem] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        nombre = str(
            item.get("nombre")
            or item.get("etiqueta")
            or item.get("clave")
            or ""
        ).strip()
        if not nombre:
            continue
        resultado.append(
            {
                "nombre": nombre,
                "cantidad": int(item.get("cantidad") or item.get("total") or 0),
            }
        )
    return resultado


def _a_bloques_energeticos(raw: list[Any]) -> list[BloqueEnergeticoBalance]:
    bloques: list[BloqueEnergeticoBalance] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        servicios: list[ServicioBloqueBalance] = []
        for srv in item.get("servicios") or []:
            if not isinstance(srv, dict):
                continue
            servicios.append(
                {
                    "servicio": str(srv.get("servicio") or ""),
                    "cantidad": int(srv.get("cantidad") or 0),
                }
            )
        bloques.append(
            {
                "bloque": str(item.get("bloque") or ""),
                "total": int(item.get("total") or 0),
                "servicios": servicios,
            }
        )
    return bloques


class BalanceState(SesionState):
    """Administra filtros anuales, KPIs, series y secciones del Balance Normativo."""

    anios_disponibles: list[int] = []
    anio_seleccionado: int = 2026
    macrosector_filtro: str = ""
    cargando: bool = False
    error_msg: str = ""

    # KPIs
    kpi_definitivas: int = 0
    kpi_proyectos: int = 0
    kpi_actos: int = 0
    kpi_proyectos_ley: int = 0
    kpi_relaciones_fuertes: int = 0
    kpi_meses_con_datos: int = 0
    cortes_acumulados_texto: str = ""

    # Series y rankings
    serie_mensual_tipo: list[SerieMensualTipoItem] = []
    serie_mensual_sector: list[SerieMensualSectorItem] = []
    por_entidad: list[ConteoItem] = []
    por_tipo_norma: list[ConteoItem] = []
    por_actividad: list[ConteoItem] = []
    por_efecto: list[ConteoItem] = []
    bloques_energeticos: list[BloqueEnergeticoBalance] = []
    normas_intervenidas: list[NormaIntervenidaItem] = []

    # Conversión de proyectos regulatorios
    conv_total: int = 0
    conv_convertidos: int = 0
    conv_tasa_pct: float = 0.0
    conv_items: list[ConversionItem] = []

    # Avance legislativo
    leg_por_etapa: list[AvanceEtapaItem] = []
    leg_vigentes: int = 0
    leg_recientes: int = 0
    leg_sancionadas: int = 0
    leg_pendientes_ponente: int = 0

    # Actos administrativos particulares
    actos_total: int = 0
    actos_por_entidad: list[ConteoItem] = []
    actos_items: list[ActoResumenItem] = []

    def _aplicar_balance(self, datos: dict[str, Any]) -> None:
        kpis = dict(datos.get("kpis") or {})
        self.kpi_definitivas = int(kpis.get("total_definitivas") or 0)
        self.kpi_proyectos = int(kpis.get("total_proyectos_regulatorios") or 0)
        self.kpi_actos = int(kpis.get("total_actos_particulares") or 0)
        self.kpi_proyectos_ley = int(kpis.get("total_proyectos_ley_vigentes") or 0)
        self.kpi_relaciones_fuertes = int(
            kpis.get("total_relaciones_fuertes")
            or datos.get("total_relaciones_fuertes")
            or 0
        )
        cortes = [str(c) for c in (datos.get("cortes_disponibles") or []) if str(c)]
        self.kpi_meses_con_datos = int(kpis.get("meses_con_datos") or len(cortes))
        if len(cortes) == 1:
            self.cortes_acumulados_texto = cortes[0]
        elif len(cortes) > 1:
            self.cortes_acumulados_texto = f"{cortes[0]} a {cortes[-1]}"
        else:
            self.cortes_acumulados_texto = "Sin cortes registrados"

        self.serie_mensual_tipo = [
            {
                "mes": str(it.get("mes") or ""),
                "etiqueta": str(it.get("etiqueta") or ""),
                "definitivas": int(it.get("definitivas") or 0),
                "proyectos": int(it.get("proyectos") or 0),
                "actos": int(it.get("actos") or 0),
                "total": int(it.get("total") or 0),
            }
            for it in (datos.get("serie_mensual_tipo") or [])
            if isinstance(it, dict)
        ]
        self.serie_mensual_sector = [
            {
                "mes": str(it.get("mes") or ""),
                "etiqueta": str(it.get("etiqueta") or ""),
                "electrico": int(it.get("electrico") or 0),
                "hidrocarburos": int(it.get("hidrocarburos") or 0),
                "transversal": int(it.get("transversal") or 0),
                "total": int(it.get("total") or 0),
            }
            for it in (datos.get("serie_mensual_sector") or [])
            if isinstance(it, dict)
        ]

        self.por_entidad = _a_conteo_items(list(datos.get("por_entidad") or []))
        self.por_tipo_norma = _a_conteo_items(list(datos.get("por_tipo_norma") or []))
        self.por_actividad = _a_conteo_items(list(datos.get("por_actividad") or []))
        self.por_efecto = _a_conteo_items(list(datos.get("por_efecto") or []))
        self.bloques_energeticos = _a_bloques_energeticos(
            list(datos.get("bloques_energeticos") or [])
        )
        self.normas_intervenidas = [
            {
                "destino_clave": str(it.get("destino_clave") or ""),
                "destino_texto": str(it.get("destino_texto") or ""),
                "total_normas_origen": int(it.get("total_normas_origen") or 0),
                "total_menciones": int(it.get("total_menciones") or 0),
            }
            for it in (datos.get("normas_intervenidas") or [])
            if isinstance(it, dict)
        ]

        conv = dict(datos.get("conversion_proyectos") or {})
        self.conv_total = int(conv.get("total_proyectos") or 0)
        self.conv_convertidos = int(conv.get("convertidos") or 0)
        self.conv_tasa_pct = float(conv.get("tasa_conversion_pct") or 0.0)
        self.conv_items = [
            {
                "proyecto_documento_id": str(it.get("proyecto_documento_id") or ""),
                "entidad_emisora": str(it.get("entidad_emisora") or ""),
                "tipo_norma": str(it.get("tipo_norma") or ""),
                "numero": str(it.get("numero") or ""),
                "titulo": str(it.get("titulo") or ""),
                "corte_mes": str(it.get("corte_mes") or ""),
                "convertido": bool(it.get("convertido")),
                "metodo": str(it.get("metodo") or ""),
                "definitiva_documento_id": str(it.get("definitiva_documento_id") or ""),
                "definitiva_numero": str(it.get("definitiva_numero") or ""),
                "definitiva_corte_mes": str(it.get("definitiva_corte_mes") or ""),
            }
            for it in (conv.get("items") or [])
            if isinstance(it, dict)
        ]

        leg = dict(datos.get("avance_legislativo") or {})
        self.leg_por_etapa = [
            {
                "etapa": int(it.get("etapa") or 0),
                "etiqueta": str(it.get("etiqueta") or ""),
                "cantidad": int(it.get("cantidad") or 0),
            }
            for it in (leg.get("por_etapa") or [])
            if isinstance(it, dict)
        ]
        self.leg_vigentes = int(leg.get("total_vigentes") or 0)
        self.leg_recientes = int(leg.get("recientes") or 0)
        self.leg_sancionadas = int(leg.get("sancionadas") or 0)
        self.leg_pendientes_ponente = int(leg.get("pendientes_ponente") or 0)

        actos = dict(datos.get("actos_particulares") or {})
        self.actos_total = int(actos.get("total") or 0)
        self.actos_por_entidad = _a_conteo_items(list(actos.get("por_entidad") or []))
        self.actos_items = [
            {
                "documento_id": str(it.get("documento_id") or ""),
                "entidad_emisora": str(it.get("entidad_emisora") or ""),
                "tipo_norma": str(it.get("tipo_norma") or ""),
                "numero": str(it.get("numero") or ""),
                "titulo": str(it.get("titulo") or ""),
                "servicio": str(it.get("servicio") or ""),
                "corte_mes": str(it.get("corte_mes") or ""),
                "fecha_publicacion": str(it.get("fecha_publicacion") or "")[:10],
                "ubicacion_url": str(it.get("ubicacion_url") or ""),
            }
            for it in (actos.get("items") or [])
            if isinstance(it, dict)
        ]

    # --- Setters explícitos ---

    @rx.event
    def set_anio_seleccionado(self, valor: str) -> None:
        """Actualiza el año seleccionado desde controles de formulario."""
        try:
            self.anio_seleccionado = int(valor.strip())
        except (TypeError, ValueError):
            return

    @rx.event
    def set_macrosector_filtro(self, valor: str) -> None:
        """Actualiza el filtro de macrosector energético."""
        self.macrosector_filtro = valor.strip().lower()

    # --- Acciones de red ---

    @rx.event
    async def cargar_balance(self) -> Any:
        """Verifica sesión y carga los años disponibles y el balance del año activo."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        self.cargando = True
        self.error_msg = ""
        access_token = self._access_token
        refresh_token = self._refresh_token
        anio = int(self.anio_seleccionado)
        macrosector = self.macrosector_filtro.strip() or None

        def _consultar() -> tuple[list[int], int, dict[str, Any]]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            anios = listar_anios_disponibles_balance(sb)
            anio_efectivo = anio
            if anios and anio_efectivo not in anios:
                anio_efectivo = anios[0]
            balance = obtener_balance_anual(
                sb,
                anio_efectivo,
                macrosector=macrosector,
            )
            return anios, anio_efectivo, balance

        try:
            anios, anio_efectivo, balance = await asyncio.to_thread(_consultar)
        except Exception as exc:
            self.error_msg = f"No se pudo cargar el Balance Normativo Anual: {exc}"
            self.cargando = False
            return None

        self.anios_disponibles = anios
        self.anio_seleccionado = anio_efectivo
        self._aplicar_balance(balance)
        self.cargando = False
        return None

    @rx.event
    async def cambiar_anio(self, valor: str) -> Any:
        """Cambia el año seleccionado y recarga el Balance Normativo."""
        try:
            self.anio_seleccionado = int(str(valor).strip())
        except (TypeError, ValueError):
            self.error_msg = f"Año inválido: {valor!r}."
            return None
        return await self.cargar_balance()

    @rx.event
    async def cambiar_macrosector(self, valor: str) -> Any:
        """Cambia el macrosector seleccionado y recarga el Balance Normativo."""
        limpio = str(valor).strip().lower()
        self.macrosector_filtro = "" if limpio == "todos" else limpio
        return await self.cargar_balance()
