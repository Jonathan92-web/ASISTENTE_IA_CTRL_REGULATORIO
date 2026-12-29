"""Estado de la bandeja de documentos descartados y restauración (T051)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any, TypedDict

import reflex as rx

from normativo.servicios_web import listar_descartados, restaurar_descartado
from normativo_web.estado.sesion import SesionState


class DescartadoItem(TypedDict):
    """Documento descartado presentado en la tabla de auditoría."""

    id: str
    entidad_emisora: str
    tipo_norma: str
    tipo_documento: str
    numero: str
    epigrafe: str
    fecha_emision: str
    fecha_publicacion: str
    url_ubicacion: str
    descarte_categoria: str
    descarte_motivo: str
    origen_captura: str
    updated_at: str


def _normalizar_descartado(raw: dict[str, Any]) -> DescartadoItem:
    return {
        "id": str(raw.get("id") or ""),
        "entidad_emisora": str(raw.get("entidad_emisora") or ""),
        "tipo_norma": str(raw.get("tipo_norma") or ""),
        "tipo_documento": str(raw.get("tipo_documento") or ""),
        "numero": str(raw.get("numero") or ""),
        "epigrafe": str(raw.get("epigrafe") or ""),
        "fecha_emision": str(raw.get("fecha_emision") or "")[:10],
        "fecha_publicacion": str(raw.get("fecha_publicacion") or "")[:10],
        "url_ubicacion": str(raw.get("url_ubicacion") or ""),
        "descarte_categoria": str(raw.get("descarte_categoria") or ""),
        "descarte_motivo": str(raw.get("descarte_motivo") or ""),
        "origen_captura": str(raw.get("origen_captura") or ""),
        "updated_at": str(raw.get("updated_at") or ""),
    }


class DescartadosState(SesionState):
    """Gestiona filtros, paginación y restauración de documentos descartados."""

    filtro_categoria: str = "todas"
    filtro_busqueda: str = ""
    pagina: int = 1
    por_pagina: int = 20
    total: int = 0
    total_paginas: int = 1

    cargando: bool = False
    restaurando_id: str = ""
    error_msg: str = ""
    mensaje_exito: str = ""
    ultimo_restaurado_id: str = ""
    aviso_ia: str = ""

    items: list[DescartadoItem] = []
    conteo_giro_pago: int = 0
    conteo_administrativo: int = 0
    conteo_informativo: int = 0
    conteo_fuera_alcance: int = 0
    conteo_otro: int = 0

    # --- Setters explícitos (Reflex 0.12.1) ---

    @rx.event
    def set_filtro_categoria(self, valor: str) -> None:
        """Actualiza el filtro por categoría de descarte."""
        self.filtro_categoria = valor

    @rx.event
    def set_filtro_busqueda(self, valor: str) -> None:
        """Actualiza el texto de búsqueda en descartados."""
        self.filtro_busqueda = valor

    # --- Carga y acciones ---

    @rx.event
    async def cargar_descartados(self) -> Any:
        """Consulta la lista paginada de documentos descartados bajo RLS."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        self.cargando = True
        self.error_msg = ""
        categoria = (
            self.filtro_categoria.strip()
            if self.filtro_categoria.strip() and self.filtro_categoria.strip() != "todas"
            else None
        )
        busqueda = self.filtro_busqueda.strip() or None

        try:
            sb = self._cliente_usuario()
            datos = await asyncio.to_thread(
                listar_descartados,
                sb,
                categoria=categoria,
                busqueda=busqueda,
                pagina=self.pagina,
                por_pagina=self.por_pagina,
            )
        except Exception as exc:
            self.error_msg = f"No se pudieron cargar los descartados: {exc}"
            self.cargando = False
            return None

        self.pagina = int(datos.get("pagina") or 1)
        self.por_pagina = int(datos.get("por_pagina") or self.por_pagina)
        self.total = int(datos.get("total") or 0)
        self.total_paginas = max(int(datos.get("total_paginas") or 1), 1)
        self.items = [
            _normalizar_descartado(dict(it)) for it in (datos.get("items") or [])
        ]

        conteo = dict(datos.get("conteo_por_categoria") or {})
        self.conteo_giro_pago = int(conteo.get("giro_pago") or 0)
        self.conteo_administrativo = int(conteo.get("administrativo_entidad") or 0)
        self.conteo_informativo = int(conteo.get("informativo") or 0)
        self.conteo_fuera_alcance = int(conteo.get("fuera_de_alcance") or 0)
        self.conteo_otro = int(conteo.get("otro") or 0)
        self.cargando = False
        return None

    @rx.event
    async def aplicar_filtros(self) -> Any:
        """Reinicia la paginación y recarga descartados con los filtros activos."""
        self.pagina = 1
        return await self.cargar_descartados()

    @rx.event
    async def limpiar_filtros(self) -> Any:
        """Limpia filtros y recarga la primera página."""
        self.filtro_categoria = "todas"
        self.filtro_busqueda = ""
        self.pagina = 1
        return await self.cargar_descartados()

    @rx.event
    async def pagina_anterior(self) -> Any:
        """Avanza a la página anterior si está disponible."""
        if self.pagina <= 1:
            return None
        self.pagina -= 1
        return await self.cargar_descartados()

    @rx.event
    async def pagina_siguiente(self) -> Any:
        """Avanza a la página siguiente si está disponible."""
        if self.pagina >= self.total_paginas:
            return None
        self.pagina += 1
        return await self.cargar_descartados()

    @rx.event
    async def restaurar(self, documento_id: str) -> AsyncGenerator[Any, None]:
        """Restaura un documento descartado a `pendiente_revision`."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return

        doc_id = documento_id.strip()
        if not doc_id:
            return

        self.restaurando_id = doc_id
        self.error_msg = ""
        self.mensaje_exito = ""
        self.aviso_ia = ""
        yield
        try:
            sb = self._cliente_usuario()
            resultado = await asyncio.to_thread(restaurar_descartado, sb, doc_id)
        except Exception as exc:
            self.error_msg = f"No se pudo restaurar el documento: {exc}"
            self.restaurando_id = ""
            yield rx.toast.error(self.error_msg, duration=5000)
            return

        self.ultimo_restaurado_id = doc_id
        aviso = str(resultado.get("aviso_ia") or "").strip()
        self.aviso_ia = aviso
        if resultado.get("analisis_ejecutado"):
            self.mensaje_exito = (
                "Documento restaurado a pendiente de revisión y analizado con IA."
            )
        else:
            self.mensaje_exito = "Documento restaurado a pendiente de revisión."
        self.restaurando_id = ""
        await self.cargar_descartados()
        if aviso:
            yield rx.toast.warning(f"{self.mensaje_exito} {aviso}", duration=6000)
        else:
            yield rx.toast.success(self.mensaje_exito, duration=4000)
