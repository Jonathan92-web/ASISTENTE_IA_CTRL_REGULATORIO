"""Estado de carga manual de documentos PDF/DOCX (T053)."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import Any
from uuid import uuid4

import reflex as rx

from normativo.servicios_web import procesar_documento_subido
from normativo_web.estado.sesion import SesionState

_EXTENSIONES_PERMITIDAS: frozenset[str] = frozenset({".pdf", ".docx"})
_MAX_BYTES_ARCHIVO = 50 * 1024 * 1024


class CargarState(SesionState):
    """Gestiona metadata opcional, subida temporal y procesamiento IA en segundo plano."""

    entidad_emisora: str = "otro"
    tipo_norma: str = "otro"
    tipo_documento: str = "definitivo"
    numero: str = ""
    epigrafe: str = ""
    url_ubicacion: str = ""
    fecha_emision: str = ""
    fecha_publicacion: str = ""

    subiendo: bool = False
    progreso_pct: int = 0
    etapa_actual: str = ""
    error_msg: str = ""
    archivo_nombre_actual: str = ""
    documento_creado_id: str = ""
    resultado_estado: str = ""
    resultado_titulo: str = ""
    aviso_duplicado: str = ""
    resultado_descartado: bool = False
    resultado_descarte_motivo: str = ""
    _ruta_archivo_temporal: str = ""

    # --- Setters explícitos (Reflex 0.12.1) ---

    @rx.event
    def set_entidad_emisora(self, valor: str) -> None:
        """Actualiza la entidad emisora sugerida."""
        self.entidad_emisora = valor

    @rx.event
    def set_tipo_norma(self, valor: str) -> None:
        """Actualiza el tipo de norma sugerido."""
        self.tipo_norma = valor

    @rx.event
    def set_tipo_documento(self, valor: str) -> None:
        """Actualiza si el documento es definitivo o proyecto."""
        self.tipo_documento = valor

    @rx.event
    def set_numero(self, valor: str) -> None:
        """Actualiza el número de norma opcional."""
        self.numero = valor

    @rx.event
    def set_epigrafe(self, valor: str) -> None:
        """Actualiza el epígrafe o descripción opcional."""
        self.epigrafe = valor

    @rx.event
    def set_url_ubicacion(self, valor: str) -> None:
        """Actualiza la URL oficial de ubicación opcional."""
        self.url_ubicacion = valor

    @rx.event
    def set_fecha_emision(self, valor: str) -> None:
        """Actualiza la fecha de emisión opcional."""
        self.fecha_emision = valor

    @rx.event
    def set_fecha_publicacion(self, valor: str) -> None:
        """Actualiza la fecha de publicación opcional."""
        self.fecha_publicacion = valor

    @rx.event
    def limpiar_resultado(self) -> None:
        """Limpia los datos del último procesamiento para cargar otro documento."""
        self.progreso_pct = 0
        self.etapa_actual = ""
        self.error_msg = ""
        self.archivo_nombre_actual = ""
        self.documento_creado_id = ""
        self.resultado_estado = ""
        self.resultado_titulo = ""
        self.aviso_duplicado = ""
        self.resultado_descartado = False
        self.resultado_descarte_motivo = ""
        self._ruta_archivo_temporal = ""

    # --- Recepción y procesamiento ---

    @rx.event
    async def recibir_archivo(self, files: list[rx.UploadFile]) -> Any:
        """Valida el archivo recibido, lo guarda en disco temporal y lanza el análisis."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        if not files:
            self.error_msg = "Debes seleccionar un archivo PDF o DOCX."
            return None

        archivo = files[0]
        nombre_original = str(archivo.filename or "documento").strip()
        extension = Path(nombre_original).suffix.lower()
        if extension not in _EXTENSIONES_PERMITIDAS:
            self.error_msg = (
                "Formato no soportado. Solo se admiten archivos .pdf y .docx."
            )
            return None

        self.limpiar_resultado()
        self.subiendo = True
        self.progreso_pct = 10
        self.etapa_actual = "Validando archivo cargado..."
        self.archivo_nombre_actual = nombre_original

        try:
            contenido = await archivo.read()
        except Exception as exc:
            self.error_msg = f"No se pudo leer el archivo seleccionado: {exc}"
            self.subiendo = False
            self.progreso_pct = 0
            self.etapa_actual = ""
            return None

        if not contenido:
            self.error_msg = "El archivo está vacío."
            self.subiendo = False
            self.progreso_pct = 0
            self.etapa_actual = ""
            return None

        if len(contenido) > _MAX_BYTES_ARCHIVO:
            self.error_msg = "El archivo supera el tamaño máximo permitido de 50 MiB."
            self.subiendo = False
            self.progreso_pct = 0
            self.etapa_actual = ""
            return None

        nombre_temp = f"normativo_upload_{uuid4().hex}{extension}"
        ruta_temp = Path(tempfile.gettempdir()) / nombre_temp
        try:
            await asyncio.to_thread(ruta_temp.write_bytes, contenido)
        except Exception as exc:
            self.error_msg = f"No se pudo preparar el archivo temporal: {exc}"
            self.subiendo = False
            self.progreso_pct = 0
            self.etapa_actual = ""
            return None

        self._ruta_archivo_temporal = str(ruta_temp)
        self.progreso_pct = 25
        self.etapa_actual = "Archivo listo. Iniciando análisis en segundo plano..."
        return CargarState.procesar_archivo_background

    @rx.event(background=True)
    async def procesar_archivo_background(self) -> Any:
        """Lee el temporal, ejecuta el pipeline de carga manual y limpia el archivo."""
        async with self:
            if not self.autenticado or not self.activo:
                return rx.redirect("/login")
            ruta_str = self._ruta_archivo_temporal
            usuario_id = self.usuario_id
            archivo_nombre = self.archivo_nombre_actual
            metadata: dict[str, Any] = {
                "entidad_emisora": self.entidad_emisora.strip() or "otro",
                "tipo_norma": self.tipo_norma.strip() or "otro",
                "tipo_documento": self.tipo_documento.strip() or "definitivo",
                "numero": self.numero.strip() or None,
                "epigrafe": self.epigrafe.strip() or None,
                "url_ubicacion": self.url_ubicacion.strip() or None,
                "fecha_emision": self.fecha_emision.strip() or None,
                "fecha_publicacion": self.fecha_publicacion.strip() or None,
            }

        if not ruta_str:
            async with self:
                self.error_msg = "No hay archivo temporal pendiente de procesar."
                self.subiendo = False
                self.progreso_pct = 0
                self.etapa_actual = ""
            return None

        ruta_temp = Path(ruta_str)
        resultado: dict[str, Any] | None = None
        error_texto = ""
        try:
            async with self:
                self.progreso_pct = 45
                self.etapa_actual = "Subiendo a almacenamiento y ejecutando triage..."
            archivo_bytes = await asyncio.to_thread(ruta_temp.read_bytes)

            async with self:
                self.progreso_pct = 70
                self.etapa_actual = "Analizando contenido y generando propuesta con IA..."
            resultado = await asyncio.to_thread(
                procesar_documento_subido,
                usuario_id,
                archivo_bytes,
                archivo_nombre,
                metadata,
            )
        except Exception as exc:
            error_texto = f"Error al procesar el documento: {exc}"
        finally:
            try:
                if ruta_temp.exists():
                    await asyncio.to_thread(ruta_temp.unlink)
            except OSError:
                pass

        async with self:
            self._ruta_archivo_temporal = ""
            self.subiendo = False
            if error_texto:
                self.error_msg = error_texto
                self.progreso_pct = 0
                self.etapa_actual = ""
                return None

            datos = dict(resultado or {})
            self.documento_creado_id = str(datos.get("documento_id") or "")
            self.resultado_estado = str(datos.get("estado") or "")
            self.resultado_titulo = str(datos.get("titulo") or archivo_nombre)
            self.aviso_duplicado = str(datos.get("aviso_duplicado") or "")
            self.resultado_descartado = bool(datos.get("descartado"))
            self.resultado_descarte_motivo = str(datos.get("descarte_motivo") or "")
            self.progreso_pct = 100
            self.etapa_actual = (
                "Documento descartado por triage."
                if self.resultado_descartado
                else "Procesamiento completado. Listo para revisión."
            )
        return None
