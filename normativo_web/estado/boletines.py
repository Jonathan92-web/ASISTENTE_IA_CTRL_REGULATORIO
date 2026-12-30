"""Estado de Boletines y Productos Editoriales (T094)."""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncGenerator
from typing import Any, TypedDict

import reflex as rx

from normativo.config import cargar_configuracion
from normativo.exportes.docx import (
    construir_borrador_desde_highlights,
    redactar_item_con_ia,
)
from normativo.exportes.servicios_productos import (
    actualizar_boletin,
    agregar_item_boletin,
    crear_boletin,
    descargar_docx_guardado,
    eliminar_item_boletin,
    generar_y_guardar_docx_boletin,
    guardar_item_boletin,
    listar_boletines,
    listar_candidatos_producto,
    listar_perfiles_activos_editorial,
    obtener_boletin_detalle,
    reordenar_items_boletin,
)
from normativo_web.estado.sesion import SesionState


class PerfilEditorialItem(TypedDict):
    """Perfil activo disponible para elaborado_por / dirigido_por."""

    id: str
    nombre: str
    iniciales: str
    rol: str


class BoletinResumenItem(TypedDict):
    """Resumen de un producto editorial listado."""

    id: str
    tipo_producto: str
    numero_edicion: str
    periodo: str
    titulo: str
    elaborado_por: str
    dirigido_por: str
    estado: str
    archivo_storage_path: str
    created_at: str
    updated_at: str


class CandidatoProductoItem(TypedDict):
    """Norma o proyecto de ley aprobado elegible para un producto editorial."""

    documento_id: str
    proyecto_ley_id: str
    tipo_origen: str
    servicio: str
    entidad: str
    tipo_norma: str
    numero: str
    titulo: str
    producto_final: bool
    corte_mes: str
    url_ubicacion: str


class BoletinItemUI(TypedDict):
    """Ítem enriquecido dentro de la edición editorial activa."""

    id: str
    boletin_id: str
    documento_id: str
    proyecto_ley_id: str
    seccion: str
    entidad: str
    orden: int
    titulo: str
    texto: str
    que_implica: str
    tipo_norma: str
    url_ubicacion: str


def _normalizar_perfil(raw: dict[str, Any]) -> PerfilEditorialItem:
    return {
        "id": str(raw.get("id") or ""),
        "nombre": str(raw.get("nombre") or "Sin nombre"),
        "iniciales": str(raw.get("iniciales") or ""),
        "rol": str(raw.get("rol") or ""),
    }


def _normalizar_boletin(raw: dict[str, Any]) -> BoletinResumenItem:
    edicion_raw = raw.get("numero_edicion")
    return {
        "id": str(raw.get("id") or ""),
        "tipo_producto": str(raw.get("tipo_producto") or "boletin"),
        "numero_edicion": str(edicion_raw) if edicion_raw is not None else "",
        "periodo": str(raw.get("periodo") or ""),
        "titulo": str(raw.get("titulo") or "Sin título"),
        "elaborado_por": str(raw.get("elaborado_por") or ""),
        "dirigido_por": str(raw.get("dirigido_por") or ""),
        "estado": str(raw.get("estado") or "borrador"),
        "archivo_storage_path": str(raw.get("archivo_storage_path") or ""),
        "created_at": str(raw.get("created_at") or "")[:10],
        "updated_at": str(raw.get("updated_at") or "")[:10],
    }


def _normalizar_candidato(raw: dict[str, Any]) -> CandidatoProductoItem:
    return {
        "documento_id": str(raw.get("documento_id") or ""),
        "proyecto_ley_id": str(raw.get("proyecto_ley_id") or ""),
        "tipo_origen": str(raw.get("tipo_origen") or "documento"),
        "servicio": str(raw.get("servicio") or "todos"),
        "entidad": str(raw.get("entidad") or "otro"),
        "tipo_norma": str(raw.get("tipo_norma") or "otro"),
        "numero": str(raw.get("numero") or "N/A"),
        "titulo": str(raw.get("titulo") or "Sin título"),
        "producto_final": bool(raw.get("producto_final")),
        "corte_mes": str(raw.get("corte_mes") or ""),
        "url_ubicacion": str(raw.get("url_ubicacion") or ""),
    }


def _normalizar_item(raw: dict[str, Any]) -> BoletinItemUI:
    return {
        "id": str(raw.get("id") or ""),
        "boletin_id": str(raw.get("boletin_id") or ""),
        "documento_id": str(raw.get("documento_id") or ""),
        "proyecto_ley_id": str(raw.get("proyecto_ley_id") or ""),
        "seccion": str(raw.get("seccion") or "todos"),
        "entidad": str(raw.get("entidad") or "otro"),
        "orden": int(raw.get("orden") or 0),
        "titulo": str(raw.get("titulo") or ""),
        "texto": str(raw.get("texto") or ""),
        "que_implica": str(raw.get("que_implica") or ""),
        "tipo_norma": str(raw.get("tipo_norma") or "otro"),
        "url_ubicacion": str(raw.get("url_ubicacion") or ""),
    }


def _parsear_entero_opcional(valor: str) -> int | None:
    limpio = valor.strip()
    if not limpio:
        return None
    if not limpio.isdigit():
        raise ValueError("El número de edición debe ser un número entero positivo.")
    numero = int(limpio)
    if numero <= 0:
        raise ValueError("El número de edición debe ser mayor que cero.")
    return numero


def _nombre_archivo_docx(titulo: str, tipo_producto: str = "boletin", periodo: str = "") -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", (titulo or tipo_producto).strip().lower()).strip("-")
    slug = slug[:60] or tipo_producto or "producto"
    if periodo.strip():
        per_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", periodo.strip().lower()).strip("-")
        if per_slug:
            return f"{slug}-{per_slug}.docx"
    return f"{slug}.docx"


def _obtener_fuente_para_highlights(
    sb_user: Any,
    *,
    documento_id: str | None = None,
    proyecto_ley_id: str | None = None,
) -> dict[str, Any]:
    """Lee el registro o proyecto de ley aprobado para copiar highlights sin IA."""
    if documento_id:
        resp = (
            sb_user.table("registros")
            .select(
                "documento_id, titulo, titulo_boletin, objeto, "
                "highlights, highlights_raw, que_implica"
            )
            .eq("documento_id", documento_id)
            .limit(1)
            .execute()
        )
        filas = getattr(resp, "data", None) or []
        if not filas:
            raise ValueError("No se encontró el registro aprobado del documento.")
        return dict(filas[0])
    if proyecto_ley_id:
        resp = (
            sb_user.table("proyectos_ley")
            .select("id, tema, titulo_boletin, objeto, highlights, highlights_raw")
            .eq("id", proyecto_ley_id)
            .limit(1)
            .execute()
        )
        filas = getattr(resp, "data", None) or []
        if not filas:
            raise ValueError("No se encontró el proyecto de ley aprobado.")
        return dict(filas[0])
    raise ValueError("El ítem no está vinculado a un documento ni a un proyecto de ley.")


class BoletinesState(SesionState):
    """Gestiona productos editoriales (boletines, notas de prensa, artículos) y Word (.docx)."""

    perfiles_activos: list[PerfilEditorialItem] = []
    boletines: list[BoletinResumenItem] = []
    candidatos: list[CandidatoProductoItem] = []

    filtro_tipo: str = "todos"
    solo_marcados_producto_final: bool = True

    cargando: bool = False
    accion_en_curso: bool = False
    guardando_metadatos: bool = False
    generando_docx: bool = False
    redactando_item_id: str = ""
    error_msg: str = ""
    mensaje_exito: str = ""

    # Modal de creación
    nuevo_modal_abierto: bool = False
    nuevo_tipo_producto: str = "boletin"
    nuevo_titulo: str = ""
    nuevo_periodo: str = ""
    nuevo_numero_edicion: str = ""
    nuevo_elaborado_por: str = ""
    nuevo_dirigido_por: str = ""

    # Edición activa
    boletin_activo_id: str = ""
    edit_titulo: str = ""
    edit_tipo_producto: str = "boletin"
    edit_numero_edicion: str = ""
    edit_periodo: str = ""
    edit_elaborado_por: str = ""
    edit_dirigido_por: str = ""
    edit_estado: str = "borrador"
    edit_archivo_storage_path: str = ""
    items_activos: list[BoletinItemUI] = []

    # Editor del ítem seleccionado
    item_edit_id: str = ""
    item_edit_titulo: str = ""
    item_edit_texto: str = ""
    item_edit_que_implica: str = ""

    # Redacción masiva con IA en segundo plano
    redactando_todos: bool = False
    progreso_redaccion: int = 0
    texto_progreso_redaccion: str = ""

    # --- Setters explícitos ---

    @rx.event
    def set_nuevo_tipo_producto(self, valor: str) -> None:
        self.nuevo_tipo_producto = valor
        if valor != "boletin":
            self.nuevo_numero_edicion = ""

    @rx.event
    def set_nuevo_titulo(self, valor: str) -> None:
        self.nuevo_titulo = valor

    @rx.event
    def set_nuevo_periodo(self, valor: str) -> None:
        self.nuevo_periodo = valor

    @rx.event
    def set_nuevo_numero_edicion(self, valor: str) -> None:
        self.nuevo_numero_edicion = valor

    @rx.event
    def set_nuevo_elaborado_por(self, valor: str) -> None:
        self.nuevo_elaborado_por = valor

    @rx.event
    def set_nuevo_dirigido_por(self, valor: str) -> None:
        self.nuevo_dirigido_por = valor

    @rx.event
    def abrir_modal_nuevo(self) -> None:
        self.error_msg = ""
        self.nuevo_modal_abierto = True

    @rx.event
    def cerrar_modal_nuevo(self) -> None:
        self.nuevo_modal_abierto = False

    @rx.event
    def set_edit_titulo(self, valor: str) -> None:
        self.edit_titulo = valor

    @rx.event
    def set_edit_numero_edicion(self, valor: str) -> None:
        self.edit_numero_edicion = valor

    @rx.event
    def set_edit_periodo(self, valor: str) -> None:
        self.edit_periodo = valor

    @rx.event
    def set_edit_elaborado_por(self, valor: str) -> None:
        self.edit_elaborado_por = valor

    @rx.event
    def set_edit_dirigido_por(self, valor: str) -> None:
        self.edit_dirigido_por = valor

    @rx.event
    def set_edit_estado(self, valor: str) -> None:
        self.edit_estado = valor

    @rx.event
    def set_item_edit_titulo(self, valor: str) -> None:
        self.item_edit_titulo = valor

    @rx.event
    def set_item_edit_texto(self, valor: str) -> None:
        self.item_edit_texto = valor

    @rx.event
    def set_item_edit_que_implica(self, valor: str) -> None:
        self.item_edit_que_implica = valor

    @rx.event
    def seleccionar_item_para_editar(self, item_id: str) -> None:
        """Carga el ítem seleccionado en el panel de edición."""
        for item in self.items_activos:
            if item["id"] == item_id:
                self.item_edit_id = item["id"]
                self.item_edit_titulo = item["titulo"]
                self.item_edit_texto = item["texto"]
                self.item_edit_que_implica = item["que_implica"]
                return

    @rx.event
    def cerrar_editor_item(self) -> None:
        self.item_edit_id = ""
        self.item_edit_titulo = ""
        self.item_edit_texto = ""
        self.item_edit_que_implica = ""

    @rx.event
    def cerrar_editor_boletin(self) -> None:
        self.boletin_activo_id = ""
        self.items_activos = []
        self.item_edit_id = ""
        self.item_edit_titulo = ""
        self.item_edit_texto = ""
        self.item_edit_que_implica = ""

    # --- Helpers internos ---

    def _aplicar_detalle(self, detalle: dict[str, Any]) -> None:
        bol = dict(detalle.get("boletin") or {})
        items_raw = list(detalle.get("items") or [])

        self.boletin_activo_id = str(bol.get("id") or "")
        self.edit_titulo = str(bol.get("titulo") or "")
        self.edit_tipo_producto = str(bol.get("tipo_producto") or "boletin")
        edicion_raw = bol.get("numero_edicion")
        self.edit_numero_edicion = str(edicion_raw) if edicion_raw is not None else ""
        self.edit_periodo = str(bol.get("periodo") or "")
        self.edit_elaborado_por = str(bol.get("elaborado_por") or "")
        self.edit_dirigido_por = str(bol.get("dirigido_por") or "")
        self.edit_estado = str(bol.get("estado") or "borrador")
        self.edit_archivo_storage_path = str(bol.get("archivo_storage_path") or "")
        self.items_activos = [_normalizar_item(dict(it)) for it in items_raw]

        if self.item_edit_id:
            encontrado = next(
                (it for it in self.items_activos if it["id"] == self.item_edit_id),
                None,
            )
            if encontrado is not None:
                self.item_edit_titulo = encontrado["titulo"]
                self.item_edit_texto = encontrado["texto"]
                self.item_edit_que_implica = encontrado["que_implica"]
            else:
                self.item_edit_id = ""
                self.item_edit_titulo = ""
                self.item_edit_texto = ""
                self.item_edit_que_implica = ""

    async def _recargar_detalle_activo(self) -> None:
        if not self.boletin_activo_id:
            return
        sb = self._cliente_usuario()
        detalle = await asyncio.to_thread(
            obtener_boletin_detalle, sb, self.boletin_activo_id
        )
        self._aplicar_detalle(detalle)

    async def _recargar_lista_boletines(self) -> None:
        sb = self._cliente_usuario()
        tipo = None if self.filtro_tipo == "todos" else self.filtro_tipo
        filas = await asyncio.to_thread(listar_boletines, sb, tipo_producto=tipo)
        self.boletines = [_normalizar_boletin(f) for f in filas]

    # --- Carga y filtros ---

    @rx.event
    async def cargar_boletines(self) -> Any:
        """Verifica sesión y carga perfiles, productos editoriales y candidatos."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        self.cargando = True
        self.error_msg = ""
        tipo = None if self.filtro_tipo == "todos" else self.filtro_tipo
        try:
            sb = self._cliente_usuario()
            perfiles_raw, boletines_raw, candidatos_raw = await asyncio.gather(
                asyncio.to_thread(listar_perfiles_activos_editorial, sb),
                asyncio.to_thread(listar_boletines, sb, tipo_producto=tipo),
                asyncio.to_thread(
                    listar_candidatos_producto,
                    sb,
                    solo_marcados=self.solo_marcados_producto_final,
                ),
            )
            self.perfiles_activos = [_normalizar_perfil(p) for p in perfiles_raw]
            self.boletines = [_normalizar_boletin(b) for b in boletines_raw]
            self.candidatos = [_normalizar_candidato(c) for c in candidatos_raw]
            if self.boletin_activo_id:
                detalle = await asyncio.to_thread(
                    obtener_boletin_detalle, sb, self.boletin_activo_id
                )
                self._aplicar_detalle(detalle)
        except Exception as exc:
            self.error_msg = f"No se pudieron cargar los productos editoriales: {exc}"
        finally:
            self.cargando = False
        return None

    @rx.event
    async def cambiar_filtro_tipo(self, tipo: str) -> Any:
        """Filtra la lista de ediciones por tipo de producto."""
        tipos_validos = {"todos", "boletin", "nota_prensa", "articulo"}
        self.filtro_tipo = tipo if tipo in tipos_validos else "todos"
        self.cargando = True
        self.error_msg = ""
        try:
            await self._recargar_lista_boletines()
        except Exception as exc:
            self.error_msg = f"No se pudo filtrar la lista: {exc}"
        finally:
            self.cargando = False
        return None

    @rx.event
    async def toggle_solo_marcados(self, solo_marcados: bool) -> Any:
        """Alterna entre candidatos marcados como producto final y todos los aprobados."""
        self.solo_marcados_producto_final = solo_marcados
        self.error_msg = ""
        try:
            sb = self._cliente_usuario()
            candidatos_raw = await asyncio.to_thread(
                listar_candidatos_producto,
                sb,
                solo_marcados=self.solo_marcados_producto_final,
            )
            self.candidatos = [_normalizar_candidato(c) for c in candidatos_raw]
        except Exception as exc:
            self.error_msg = f"No se pudieron actualizar los candidatos: {exc}"
        return None

    # --- CRUD de ediciones ---

    @rx.event
    async def crear_nuevo_boletin(self) -> AsyncGenerator[Any, None]:
        """Crea un nuevo producto editorial y lo abre en el editor."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return

        titulo = self.nuevo_titulo.strip()
        if not titulo:
            yield rx.toast.error("El título del producto editorial es obligatorio.")
            return

        try:
            edicion = (
                _parsear_entero_opcional(self.nuevo_numero_edicion)
                if self.nuevo_tipo_producto == "boletin"
                else None
            )
        except ValueError as exc:
            yield rx.toast.error(str(exc))
            return

        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb = self._cliente_usuario()
            creado = await asyncio.to_thread(
                crear_boletin,
                sb,
                tipo_producto=self.nuevo_tipo_producto,
                titulo=titulo,
                periodo=self.nuevo_periodo.strip() or None,
                numero_edicion=edicion,
                elaborado_por=self.nuevo_elaborado_por.strip() or None,
                dirigido_por=self.nuevo_dirigido_por.strip() or None,
            )
            nuevo_id = str(creado.get("id") or "")
            self.nuevo_modal_abierto = False
            self.nuevo_titulo = ""
            self.nuevo_periodo = ""
            self.nuevo_numero_edicion = ""
            await self._recargar_lista_boletines()
            if nuevo_id:
                detalle = await asyncio.to_thread(obtener_boletin_detalle, sb, nuevo_id)
                self._aplicar_detalle(detalle)
            self.mensaje_exito = "Producto editorial creado en borrador."
            yield rx.toast.success(self.mensaje_exito, duration=4000)
        except Exception as exc:
            self.error_msg = f"No se pudo crear el producto: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False

    @rx.event
    async def seleccionar_boletin(self, boletin_id: str) -> AsyncGenerator[Any, None]:
        """Abre una edición existente en el editor."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return
        bol_id = boletin_id.strip()
        if not bol_id:
            return
        self.accion_en_curso = True
        self.error_msg = ""
        self.item_edit_id = ""
        yield
        try:
            sb = self._cliente_usuario()
            detalle = await asyncio.to_thread(obtener_boletin_detalle, sb, bol_id)
            self._aplicar_detalle(detalle)
        except Exception as exc:
            self.error_msg = f"No se pudo abrir la edición: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False

    @rx.event
    async def guardar_metadatos_boletin(self) -> AsyncGenerator[Any, None]:
        """Persiste los cambios de metadatos de la edición activa."""
        if not self.boletin_activo_id:
            return
        titulo = self.edit_titulo.strip()
        if not titulo:
            yield rx.toast.error("El título no puede estar vacío.")
            return

        try:
            edicion = (
                _parsear_entero_opcional(self.edit_numero_edicion)
                if self.edit_tipo_producto == "boletin"
                else None
            )
        except ValueError as exc:
            yield rx.toast.error(str(exc))
            return

        self.guardando_metadatos = True
        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb = self._cliente_usuario()
            campos: dict[str, Any] = {
                "titulo": titulo,
                "periodo": self.edit_periodo.strip() or None,
                "numero_edicion": edicion,
                "elaborado_por": self.edit_elaborado_por.strip() or None,
                "dirigido_por": self.edit_dirigido_por.strip() or None,
                "estado": self.edit_estado or "borrador",
            }
            await asyncio.to_thread(
                actualizar_boletin, sb, self.boletin_activo_id, **campos
            )
            await self._recargar_lista_boletines()
            await self._recargar_detalle_activo()
            self.mensaje_exito = "Metadatos guardados correctamente."
            yield rx.toast.success(self.mensaje_exito, duration=3500)
        except Exception as exc:
            self.error_msg = f"No se pudieron guardar los metadatos: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.guardando_metadatos = False
            self.accion_en_curso = False

    # --- Candidatos e ítems ---

    @rx.event
    async def agregar_candidato(
        self,
        documento_id: str,
        proyecto_ley_id: str,
    ) -> AsyncGenerator[Any, None]:
        """Añade un documento o proyecto de ley aprobado a la edición activa."""
        if not self.boletin_activo_id:
            yield rx.toast.warning("Primero selecciona o crea un producto editorial.")
            return

        doc_id = documento_id.strip() or None
        pl_id = proyecto_ley_id.strip() or None
        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb = self._cliente_usuario()
            creado = await asyncio.to_thread(
                agregar_item_boletin,
                sb,
                self.boletin_activo_id,
                documento_id=doc_id,
                proyecto_ley_id=pl_id,
            )
            await self._recargar_detalle_activo()
            nuevo_item_id = str(creado.get("id") or "")
            if nuevo_item_id:
                self.seleccionar_item_para_editar(nuevo_item_id)
            yield rx.toast.success("Norma añadida a la edición.", duration=3000)
        except Exception as exc:
            self.error_msg = f"No se pudo añadir el candidato: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False

    @rx.event
    async def guardar_item(self) -> AsyncGenerator[Any, None]:
        """Guarda título, texto y ¿Qué implica? del ítem seleccionado."""
        if not self.item_edit_id:
            return
        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb = self._cliente_usuario()
            await asyncio.to_thread(
                guardar_item_boletin,
                sb,
                self.item_edit_id,
                titulo=self.item_edit_titulo,
                texto=self.item_edit_texto,
                que_implica=self.item_edit_que_implica,
            )
            await self._recargar_detalle_activo()
            yield rx.toast.success("Ítem guardado.", duration=3000)
        except Exception as exc:
            self.error_msg = f"No se pudo guardar el ítem: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False

    @rx.event
    async def eliminar_item(self, item_id: str) -> AsyncGenerator[Any, None]:
        """Elimina un ítem de la edición activa."""
        if not item_id:
            return
        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb = self._cliente_usuario()
            await asyncio.to_thread(eliminar_item_boletin, sb, item_id)
            if self.item_edit_id == item_id:
                self.cerrar_editor_item()
            await self._recargar_detalle_activo()
            yield rx.toast.success("Ítem eliminado de la edición.", duration=3000)
        except Exception as exc:
            self.error_msg = f"No se pudo eliminar el ítem: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False

    @rx.event
    async def mover_item_arriba(self, item_id: str) -> AsyncGenerator[Any, None]:
        """Mueve un ítem una posición hacia arriba."""
        ids = [it["id"] for it in self.items_activos]
        if item_id not in ids:
            return
        idx = ids.index(item_id)
        if idx <= 0:
            return
        ids[idx - 1], ids[idx] = ids[idx], ids[idx - 1]
        self.accion_en_curso = True
        yield
        try:
            sb = self._cliente_usuario()
            await asyncio.to_thread(
                reordenar_items_boletin, sb, self.boletin_activo_id, ids
            )
            await self._recargar_detalle_activo()
        except Exception as exc:
            self.error_msg = f"No se pudo reordenar: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False

    @rx.event
    async def mover_item_abajo(self, item_id: str) -> AsyncGenerator[Any, None]:
        """Mueve un ítem una posición hacia abajo."""
        ids = [it["id"] for it in self.items_activos]
        if item_id not in ids:
            return
        idx = ids.index(item_id)
        if idx >= len(ids) - 1:
            return
        ids[idx], ids[idx + 1] = ids[idx + 1], ids[idx]
        self.accion_en_curso = True
        yield
        try:
            sb = self._cliente_usuario()
            await asyncio.to_thread(
                reordenar_items_boletin, sb, self.boletin_activo_id, ids
            )
            await self._recargar_detalle_activo()
        except Exception as exc:
            self.error_msg = f"No se pudo reordenar: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False

    @rx.event
    async def copiar_highlights_item(self, item_id: str) -> AsyncGenerator[Any, None]:
        """Copia el borrador determinista desde Highlights aprobados (sin costo IA)."""
        item = next((it for it in self.items_activos if it["id"] == item_id), None)
        if item is None:
            return
        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb = self._cliente_usuario()
            doc_id = item["documento_id"] or None
            pl_id = item["proyecto_ley_id"] or None
            fuente = await asyncio.to_thread(
                _obtener_fuente_para_highlights,
                sb,
                documento_id=doc_id,
                proyecto_ley_id=pl_id,
            )
            borrador = construir_borrador_desde_highlights(fuente)
            await asyncio.to_thread(
                guardar_item_boletin,
                sb,
                item_id,
                titulo=str(borrador.get("titulo") or ""),
                texto=str(borrador.get("texto") or ""),
                que_implica=borrador.get("que_implica"),
            )
            await self._recargar_detalle_activo()
            self.seleccionar_item_para_editar(item_id)
            yield rx.toast.success("Borrador copiado desde Highlights (sin IA).", duration=3500)
        except Exception as exc:
            self.error_msg = f"No se pudo copiar desde Highlights: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False

    @rx.event
    async def redactar_item_ia(self, item_id: str) -> AsyncGenerator[Any, None]:
        """Redacta un único ítem usando IA con insumos aprobados."""
        item = next((it for it in self.items_activos if it["id"] == item_id), None)
        if item is None:
            return
        self.redactando_item_id = item_id
        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb_user = self._cliente_usuario()
            doc_id = item["documento_id"] or None
            pl_id = item["proyecto_ley_id"] or None
            res = await asyncio.to_thread(
                redactar_item_con_ia,
                self.edit_tipo_producto or "boletin",
                documento_id=doc_id,
                proyecto_ley_id=pl_id,
            )
            await asyncio.to_thread(
                guardar_item_boletin,
                sb_user,
                item_id,
                titulo=str(res.get("titulo") or item["titulo"]),
                texto=str(res.get("texto") or ""),
                que_implica=res.get("que_implica"),
            )
            await self._recargar_detalle_activo()
            self.seleccionar_item_para_editar(item_id)
            yield rx.toast.success("Ítem redactado con IA.", duration=3500)
        except Exception as exc:
            self.error_msg = f"No se pudo redactar con IA: {exc}"
            yield rx.toast.error(self.error_msg, duration=5500)
        finally:
            self.redactando_item_id = ""
            self.accion_en_curso = False

    @rx.event(background=True)
    async def redactar_todos_ia(self) -> Any:
        """Redacta todos los ítems de la edición activa en segundo plano con progreso."""
        async with self:
            if not self.autenticado or not self.activo:
                return rx.redirect("/login")
            if self.redactando_todos or not self.boletin_activo_id:
                return None
            items = list(self.items_activos)
            if not items:
                return rx.toast.warning("No hay ítems en la edición para redactar.")
            tipo_producto = self.edit_tipo_producto or "boletin"
            self.redactando_todos = True
            self.progreso_redaccion = 0
            self.texto_progreso_redaccion = f"Preparando redacción de {len(items)} ítems..."
            self.error_msg = ""

        total = len(items)
        errores = 0
        try:
            async with self:
                sb_user = self._cliente_usuario()

            for indice, item in enumerate(items, start=1):
                item_id = item["id"]
                doc_id = item["documento_id"] or None
                pl_id = item["proyecto_ley_id"] or None
                async with self:
                    self.redactando_item_id = item_id
                    self.texto_progreso_redaccion = (
                        f"Redactando {indice} de {total}: {item['titulo'][:60]}"
                    )
                try:
                    res = await asyncio.to_thread(
                        redactar_item_con_ia,
                        tipo_producto,
                        documento_id=doc_id,
                        proyecto_ley_id=pl_id,
                    )
                    await asyncio.to_thread(
                        guardar_item_boletin,
                        sb_user,
                        item_id,
                        titulo=str(res.get("titulo") or item["titulo"]),
                        texto=str(res.get("texto") or ""),
                        que_implica=res.get("que_implica"),
                    )
                except Exception:
                    errores += 1

                async with self:
                    self.progreso_redaccion = int((indice / total) * 100)

            async with self:
                await self._recargar_detalle_activo()
                self.progreso_redaccion = 100
                completados = total - errores
                self.texto_progreso_redaccion = (
                    f"Redacción finalizada: {completados} de {total} ítems redactados."
                )
        except Exception as exc:
            async with self:
                self.error_msg = f"Error durante la redacción masiva: {exc}"
                self.texto_progreso_redaccion = self.error_msg
            return rx.toast.error(f"Error en redacción masiva: {exc}", duration=5500)
        finally:
            async with self:
                self.redactando_todos = False
                self.redactando_item_id = ""

        if errores:
            return rx.toast.warning(
                f"Redacción terminada con {errores} error(es). Revisa los ítems.",
                duration=5000,
            )
        return rx.toast.success("Todos los ítems fueron redactados con IA.", duration=4000)

    # --- Generación y descarga Word (.docx) ---

    @rx.event
    async def generar_y_descargar_docx(self) -> AsyncGenerator[Any, None]:
        """Genera el .docx, lo guarda en Storage y dispara la descarga."""
        if not self.boletin_activo_id:
            return
        self.generando_docx = True
        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb = self._cliente_usuario()
            app_base_url = await asyncio.to_thread(
                lambda: cargar_configuracion().app_base_url
            )
            storage_path = await asyncio.to_thread(
                generar_y_guardar_docx_boletin,
                sb,
                self.boletin_activo_id,
                app_base_url=app_base_url,
            )
            docx_bytes = await asyncio.to_thread(
                descargar_docx_guardado, sb, storage_path
            )
            await self._recargar_lista_boletines()
            await self._recargar_detalle_activo()
            filename = _nombre_archivo_docx(
                self.edit_titulo, self.edit_tipo_producto, self.edit_periodo
            )
            yield rx.toast.success("Word (.docx) generado y guardado.", duration=4000)
            yield rx.download(data=docx_bytes, filename=filename)
        except Exception as exc:
            self.error_msg = f"No se pudo generar el documento Word: {exc}"
            yield rx.toast.error(self.error_msg, duration=5500)
        finally:
            self.generando_docx = False
            self.accion_en_curso = False

    @rx.event
    async def descargar_docx_existente(
        self,
        storage_path: str,
        titulo: str,
    ) -> AsyncGenerator[Any, None]:
        """Descarga un .docx previamente guardado en Storage."""
        ruta = storage_path.strip()
        if not ruta:
            return
        self.accion_en_curso = True
        self.error_msg = ""
        yield
        try:
            sb = self._cliente_usuario()
            docx_bytes = await asyncio.to_thread(descargar_docx_guardado, sb, ruta)
            filename = _nombre_archivo_docx(titulo)
            yield rx.download(data=docx_bytes, filename=filename)
        except Exception as exc:
            self.error_msg = f"No se pudo descargar el archivo: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
        finally:
            self.accion_en_curso = False
