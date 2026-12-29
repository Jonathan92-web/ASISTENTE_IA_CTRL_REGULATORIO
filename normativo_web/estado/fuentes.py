"""Estado de salud de fuentes, cuota Croma e ingesta manual (T052)."""

from __future__ import annotations

import asyncio
import time
from typing import Any, TypedDict

import reflex as rx

from normativo.pipeline.bloqueo import CorridaBloqueadaError
from normativo.servicios_web import (
    disparar_ingesta_y_proceso_manual,
    obtener_salud_fuentes,
)
from normativo_web.estado.sesion import SesionState


class BitacoraItem(TypedDict):
    """Hito compacto mostrado en la bitácora en vivo de ingesta."""

    hora: str
    texto: str
    estado: str


_MAPA_FASE_ETIQUETA: dict[str, str] = {
    "captura": "Captura",
    "ia": "Análisis IA",
    "cierre": "Cierre",
}


def _formatear_transcurrido(inicio_monotonic: float) -> str:
    segundos = max(int(time.monotonic() - inicio_monotonic), 0)
    minutos, resto = divmod(segundos, 60)
    return f"{minutos:02d}:{resto:02d}"


def _agregar_hito(
    bitacora: list[BitacoraItem],
    texto: str,
    estado: str,
    tiempo_str: str,
) -> list[BitacoraItem]:
    nuevo: BitacoraItem = {
        "hora": tiempo_str,
        "texto": texto,
        "estado": estado,
    }
    return [*bitacora, nuevo][-8:]


class FuenteItem(TypedDict):
    """Fuente de captura con su estado de salud operativo."""

    id: str
    entidad: str
    nombre: str
    url: str
    grupo: str
    tecnologia: str
    requiere_actions: bool
    activa: bool
    ultimo_ok_at: str
    ultimo_error: str
    alerta_inactiva: bool


class RunItem(TypedDict):
    """Resumen de una corrida registrada en `runs`."""

    id: str
    disparador: str
    estado: str
    inicio: str
    fin: str
    fuentes_procesadas: int
    fuentes_total: int
    nuevos: int
    modificados: int
    descartados: int
    errores: int


def _normalizar_fuente(raw: dict[str, Any], ids_alerta: set[str]) -> FuenteItem:
    fuente_id = str(raw.get("id") or "")
    nombre = str(raw.get("nombre") or "")
    return {
        "id": fuente_id,
        "entidad": str(raw.get("entidad") or ""),
        "nombre": nombre,
        "url": str(raw.get("url") or ""),
        "grupo": str(raw.get("grupo") or ""),
        "tecnologia": str(raw.get("tecnologia") or ""),
        "requiere_actions": bool(raw.get("requiere_actions")),
        "activa": bool(raw.get("activa")),
        "ultimo_ok_at": str(raw.get("ultimo_ok_at") or ""),
        "ultimo_error": str(raw.get("ultimo_error") or ""),
        "alerta_inactiva": bool(
            raw.get("alerta_inactiva")
            or fuente_id in ids_alerta
            or nombre in ids_alerta
        ),
    }


def _normalizar_run(raw: dict[str, Any]) -> RunItem:
    return {
        "id": str(raw.get("id") or ""),
        "disparador": str(raw.get("disparador") or ""),
        "estado": str(raw.get("estado") or ""),
        "inicio": str(raw.get("inicio") or ""),
        "fin": str(raw.get("fin") or ""),
        "fuentes_procesadas": int(raw.get("fuentes_procesadas") or 0),
        "fuentes_total": int(raw.get("fuentes_total") or 0),
        "nuevos": int(raw.get("nuevos") or 0),
        "modificados": int(raw.get("modificados") or 0),
        "descartados": int(raw.get("descartados") or 0),
        "errores": int(raw.get("errores") or 0),
    }


def _formatear_alerta(alerta: Any) -> str:
    if isinstance(alerta, dict):
        nombre = str(alerta.get("nombre") or alerta.get("id") or "Fuente")
        entidad = str(alerta.get("entidad") or "")
        ultimo = str(alerta.get("ultimo_ok_at") or "nunca")
        prefijo = f"{entidad} · " if entidad else ""
        return f"{prefijo}{nombre} (último éxito: {ultimo})"
    return str(alerta)


def _aplicar_salud_a_estado(state: FuentesState, datos: dict[str, Any]) -> None:
    alertas_raw = list(datos.get("alertas_inactividad") or [])
    ids_alerta: set[str] = set()
    alertas_texto: list[str] = []
    for alerta in alertas_raw:
        if isinstance(alerta, dict):
            if alerta.get("id"):
                ids_alerta.add(str(alerta["id"]))
            if alerta.get("nombre"):
                ids_alerta.add(str(alerta["nombre"]))
        alertas_texto.append(_formatear_alerta(alerta))

    state.alertas_inactividad = alertas_texto
    state.fuentes = [
        _normalizar_fuente(dict(f), ids_alerta) for f in (datos.get("fuentes") or [])
    ]
    state.runs = [_normalizar_run(dict(r)) for r in (datos.get("runs") or [])]

    croma = dict(datos.get("croma") or {})
    remaining = croma.get("remaining")
    if remaining is None:
        state.croma_remaining = -1
        state.croma_tiene_dato = False
    else:
        state.croma_remaining = int(remaining)
        state.croma_tiene_dato = True
    state.croma_limit = int(croma.get("limit") or 1500)
    state.croma_reset = str(croma.get("reset") or "")
    state.croma_alerta_cuota_baja = bool(croma.get("alerta_cuota_baja"))
    state.croma_porcentaje = int(croma.get("porcentaje") or 0)

    corrida = datos.get("corrida_en_curso")
    if isinstance(corrida, dict) and corrida:
        disparador = str(corrida.get("disparador") or "scraping")
        inicio = str(corrida.get("inicio") or "")[:19].replace("T", " ")
        state.corrida_en_curso_texto = f"Corrida activa ({disparador}) desde {inicio}"
    elif isinstance(corrida, str) and corrida.strip():
        state.corrida_en_curso_texto = corrida.strip()
    else:
        state.corrida_en_curso_texto = ""


class FuentesState(SesionState):
    """Monitorea fuentes, cuota de Croma, corridas y ejecución manual."""

    fuentes: list[FuenteItem] = []
    runs: list[RunItem] = []
    alertas_inactividad: list[str] = []

    croma_remaining: int = -1
    croma_limit: int = 1500
    croma_reset: str = ""
    croma_alerta_cuota_baja: bool = False
    croma_porcentaje: int = 0
    croma_tiene_dato: bool = False

    cargando: bool = False
    ejecutando_ingesta: bool = False
    grupo_ejecutando: str = ""
    mostrar_panel_progreso: bool = False
    fase_actual: str = ""
    tiempo_transcurrido: str = "00:00"
    progreso_pct: int = 0
    mensaje_progreso: str = ""
    bitacora_eventos: list[BitacoraItem] = []
    prog_capturados: int = 0
    prog_nuevos: int = 0
    prog_analizados: int = 0
    prog_descartados: int = 0
    prog_errores: int = 0
    prog_doc_actual: int = 0
    prog_doc_total: int = 0
    error_msg: str = ""
    mensaje_exito: str = ""
    corrida_en_curso_texto: str = ""

    @rx.event
    def ocultar_panel_progreso(self) -> None:
        """Oculta el panel de progreso una vez finalizada la corrida."""
        if not self.ejecutando_ingesta:
            self.mostrar_panel_progreso = False

    @rx.event
    async def cargar_fuentes(self) -> Any:
        """Carga el estado de salud de fuentes, corridas recientes y cuota Croma."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        self.cargando = True
        self.error_msg = ""
        try:
            sb = self._cliente_usuario()
            datos = await asyncio.to_thread(obtener_salud_fuentes, sb)
        except Exception as exc:
            self.error_msg = f"No se pudo cargar el estado de fuentes: {exc}"
            self.cargando = False
            return None

        _aplicar_salud_a_estado(self, datos)
        self.cargando = False
        return None

    @rx.event(background=True)
    async def ejecutar_ingesta_manual(self, grupo_fuente: str = "") -> Any:
        """Ejecuta ingesta y procesamiento IA manual con progreso en vivo."""
        grupo_limpio = grupo_fuente.strip()
        etiqueta = grupo_limpio if grupo_limpio else "todas las fuentes ligeras"
        inicio_mono = time.monotonic()

        async with self:
            if not self.autenticado or not self.activo:
                return rx.redirect("/login")
            if self.ejecutando_ingesta:
                return None
            self.ejecutando_ingesta = True
            self.grupo_ejecutando = grupo_limpio
            self.mostrar_panel_progreso = True
            self.fase_actual = "Captura"
            self.tiempo_transcurrido = "00:00"
            self.progreso_pct = 5
            self.mensaje_progreso = f"Iniciando ingesta manual para {etiqueta}..."
            self.bitacora_eventos = [
                {
                    "hora": "00:00",
                    "texto": f"Ingesta manual iniciada ({etiqueta})",
                    "estado": "en_curso",
                }
            ]
            self.prog_capturados = 0
            self.prog_nuevos = 0
            self.prog_analizados = 0
            self.prog_descartados = 0
            self.prog_errores = 0
            self.prog_doc_actual = 0
            self.prog_doc_total = 0
            self.error_msg = ""
            self.mensaje_exito = ""

        loop = asyncio.get_running_loop()
        cola: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        def _reportar(evento: dict[str, Any]) -> None:
            loop.call_soon_threadsafe(cola.put_nowait, dict(evento))

        async def _ejecutar_pipeline() -> dict[str, Any]:
            try:
                return await asyncio.to_thread(
                    disparar_ingesta_y_proceso_manual,
                    grupo_limpio or None,
                    on_progress=_reportar,
                )
            finally:
                loop.call_soon_threadsafe(cola.put_nowait, None)

        tarea = asyncio.create_task(_ejecutar_pipeline())

        while True:
            try:
                evento = await asyncio.wait_for(cola.get(), timeout=1.0)
            except TimeoutError:
                async with self:
                    self.tiempo_transcurrido = _formatear_transcurrido(inicio_mono)
                continue

            if evento is None:
                break

            tiempo_str = _formatear_transcurrido(inicio_mono)
            async with self:
                self.tiempo_transcurrido = tiempo_str
                fase_raw = str(evento.get("fase") or "").strip().lower()
                if fase_raw in _MAPA_FASE_ETIQUETA:
                    self.fase_actual = _MAPA_FASE_ETIQUETA[fase_raw]
                if "porcentaje" in evento and evento["porcentaje"] is not None:
                    self.progreso_pct = max(
                        self.progreso_pct,
                        min(int(evento["porcentaje"]), 99),
                    )
                if evento.get("mensaje"):
                    self.mensaje_progreso = str(evento["mensaje"])
                if "doc_actual" in evento:
                    self.prog_doc_actual = int(evento.get("doc_actual") or 0)
                if "doc_total" in evento:
                    self.prog_doc_total = int(evento.get("doc_total") or 0)
                contadores = evento.get("contadores")
                if isinstance(contadores, dict):
                    if "capturados" in contadores:
                        self.prog_capturados = int(contadores["capturados"] or 0)
                    if "nuevos" in contadores:
                        self.prog_nuevos = int(contadores["nuevos"] or 0)
                    if "analizados" in contadores:
                        self.prog_analizados = int(contadores["analizados"] or 0)
                    if "descartados" in contadores:
                        self.prog_descartados = int(contadores["descartados"] or 0)
                    if "errores" in contadores:
                        self.prog_errores = int(contadores["errores"] or 0)
                hito = str(evento.get("hito") or "").strip()
                if hito:
                    estado_hito = str(evento.get("estado_hito") or "ok")
                    self.bitacora_eventos = _agregar_hito(
                        self.bitacora_eventos,
                        hito,
                        estado_hito,
                        tiempo_str,
                    )

        resultado: dict[str, Any] | None = None
        error_texto = ""
        try:
            resultado = await tarea
        except CorridaBloqueadaError as exc:
            error_texto = (
                "Ya hay una corrida de scraping en curso. "
                f"Espera a que finalice antes de iniciar otra ({exc})."
            )
        except ValueError as exc:
            error_texto = str(exc)
        except Exception as exc:
            error_texto = f"Error al ejecutar la ingesta manual: {exc}"

        salud_actualizada: dict[str, Any] | None = None
        try:
            async with self:
                self.fase_actual = "Cierre"
                self.progreso_pct = max(self.progreso_pct, 96)
                self.tiempo_transcurrido = _formatear_transcurrido(inicio_mono)
                self.mensaje_progreso = "Actualizando estado de salud de fuentes..."
                sb = self._cliente_usuario()
            salud_actualizada = await asyncio.to_thread(obtener_salud_fuentes, sb)
        except Exception:
            salud_actualizada = None

        tiempo_final = _formatear_transcurrido(inicio_mono)
        async with self:
            self.tiempo_transcurrido = tiempo_final
            if salud_actualizada is not None:
                _aplicar_salud_a_estado(self, salud_actualizada)
            if error_texto:
                self.error_msg = error_texto
                self.mensaje_progreso = error_texto
                self.bitacora_eventos = _agregar_hito(
                    self.bitacora_eventos,
                    error_texto,
                    "error",
                    tiempo_final,
                )
            else:
                ingesta = dict((resultado or {}).get("ingesta") or {})
                proceso = dict((resultado or {}).get("proceso") or {})
                nuevos = int(ingesta.get("nuevos") or 0)
                pendientes = int(proceso.get("pendientes_revision") or 0)
                descartados = int(proceso.get("descartados") or 0)
                self.prog_nuevos = nuevos
                self.prog_analizados = int(proceso.get("procesados") or 0)
                self.prog_descartados = descartados
                self.progreso_pct = 100
                self.fase_actual = "Completada"
                self.mensaje_progreso = (
                    f"Ingesta completada en {tiempo_final}: {nuevos} nuevo(s), "
                    f"{pendientes} pendiente(s) de revisión, {descartados} descartado(s)."
                )
                self.mensaje_exito = self.mensaje_progreso
                self.bitacora_eventos = _agregar_hito(
                    self.bitacora_eventos,
                    (
                        f"Corrida finalizada ({nuevos} nuevos, "
                        f"{pendientes} a revisión, {descartados} desc.)"
                    ),
                    "ok",
                    tiempo_final,
                )
            self.ejecutando_ingesta = False
            self.grupo_ejecutando = ""
            mensaje_ok = self.mensaje_exito
        if error_texto:
            return rx.toast.error(error_texto, duration=6000)
        return rx.toast.success(mensaje_ok, duration=5000)
