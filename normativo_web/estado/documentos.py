"""Estado de consulta, bandeja operativa, ficha lateral y edición de documentos."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any, TypedDict

import reflex as rx

from normativo.db import crear_cliente_supabase_usuario
from normativo.servicios_web import (
    cambiar_estado_y_obtener_detalle,
    gestionar_relacion_normativa,
    gestionar_relacion_y_obtener_detalle,
    guardar_edicion_registro,
    listar_registros,
    obtener_detalle_registro,
    reanalizar_desde_ui,
)
from normativo_web.estado.sesion import SesionState

_VISTAS_BANDEJA_VALIDAS: frozenset[str] = frozenset(
    {"bandeja", "todos", "energia", "gas", "proyectos_bandeja", "actos_particulares"}
)


class IdeaHighlight(TypedDict):
    """Idea estructurada dentro del editor de highlights."""

    etiqueta: str
    texto: str
    sub: list[str]
    mostrar_sub: bool


def _normalizar_idea_highlight(raw: dict[str, Any]) -> IdeaHighlight:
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


def _limpiar_fecha_para_input(valor: Any) -> str:
    if not valor:
        return ""
    return str(valor).strip()[:10]


class DocumentosState(SesionState):
    """Administra listados, filtros persistentes, ficha lateral y detalle editable."""

    # Listado y filtros persistentes
    vista_activa: str = "inventario"
    pestana_bandeja: str = "todos"
    filtro_entidad: str = ""
    filtro_servicio: str = ""
    filtro_actividad: str = ""
    filtro_efecto: str = ""
    filtro_estado: str = ""
    filtro_corte_mes: str = ""
    filtro_busqueda: str = ""
    orden: str = "fecha_publicacion_desc"
    pagina: int = 1
    por_pagina: int = 20
    total: int = 0
    total_paginas: int = 1
    items: list[dict[str, Any]] = []
    cargando_lista: bool = False
    error_lista: str = ""

    # Ficha lateral rápida (preserva filtros y página)
    ficha_abierta: bool = False
    documento_seleccionado_id: str = ""
    ficha_registro: dict[str, Any] = {}
    ficha_documento: dict[str, Any] = {}
    ficha_relaciones: list[dict[str, Any]] = []
    ficha_advertencias: list[dict[str, Any]] = []
    aviso_relevancia_ninguna: bool = False
    cargando_detalle: bool = False
    error_detalle: str = ""
    mensaje_exito: str = ""

    # Campos editables de detalle (/documentos/[doc_id])
    edit_titulo: str = ""
    edit_objeto: str = ""
    edit_proposito: str = ""
    edit_motivacion: str = ""
    edit_servicio: str = ""
    edit_actividad: str = ""
    edit_efecto: str = ""
    edit_pestana_destino: str = ""
    edit_acto_particular: bool = False
    edit_ubicacion_url: str = ""
    edit_ubicacion_texto: str = ""
    edit_fecha_emision: str = ""
    edit_fecha_publicacion: str = ""
    edit_fecha_limite_comentarios: str = ""
    edit_relevancia: str = ""
    edit_producto_final: bool = False
    edit_titulo_boletin: str = ""
    edit_que_implica: str = ""
    edit_highlights_contexto: str = ""
    edit_highlights_ideas: list[IdeaHighlight] = []

    # Formulario de nueva relación normativa
    nueva_rel_tipo: str = "modifica"
    nueva_rel_destino: str = ""
    nueva_rel_detalle: str = ""
    nueva_rel_campo_fuente: str = "Manual"
    nueva_rel_evidencia: str = ""

    reanalizando: bool = False
    accion_en_curso: str = ""

    def _leer_query_params(self) -> dict[str, str]:
        """Extrae query params y doc_id de ruta exclusivamente desde self.router.url."""
        params: dict[str, str] = {}
        try:
            url_obj = getattr(self.router, "url", None)
            if url_obj is not None:
                qp = getattr(url_obj, "query_parameters", None)
                if isinstance(qp, dict):
                    for k, v in qp.items():
                        params[str(k)] = str(v[0] if isinstance(v, list) and v else v)
                if "doc_id" not in params and "documento_id" not in params:
                    path_raw = getattr(url_obj, "path", None)
                    if isinstance(path_raw, str):
                        segmentos = [s for s in path_raw.split("/") if s]
                        if len(segmentos) >= 2 and segmentos[0] == "documentos":
                            params["doc_id"] = segmentos[-1]
        except Exception:
            return {}
        return params

    def _construir_filtros(self) -> dict[str, Any]:
        filtros: dict[str, Any] = {}
        if self.filtro_entidad.strip():
            filtros["entidad_emisora"] = self.filtro_entidad.strip()
        if self.filtro_servicio.strip():
            filtros["servicio"] = self.filtro_servicio.strip()
        if self.filtro_actividad.strip():
            filtros["actividad"] = self.filtro_actividad.strip()
        if self.filtro_efecto.strip():
            filtros["efecto"] = self.filtro_efecto.strip()
        if self.filtro_estado.strip():
            filtros["estado"] = self.filtro_estado.strip()
        if self.filtro_corte_mes.strip():
            filtros["corte_mes"] = self.filtro_corte_mes.strip()
        if self.filtro_busqueda.strip():
            filtros["busqueda"] = self.filtro_busqueda.strip()
        return filtros

    def _poblar_campos_edicion(self, registro: dict[str, Any]) -> None:
        self.edit_titulo = str(registro.get("titulo") or "")
        self.edit_objeto = str(registro.get("objeto") or "")
        self.edit_proposito = str(registro.get("proposito") or "")
        self.edit_motivacion = str(registro.get("motivacion") or "")
        self.edit_servicio = str(registro.get("servicio") or "")
        self.edit_actividad = str(registro.get("actividad") or "")
        self.edit_efecto = str(registro.get("efecto") or "")
        self.edit_pestana_destino = str(registro.get("pestana_destino") or "")
        self.edit_acto_particular = bool(registro.get("acto_particular"))
        self.edit_ubicacion_url = str(registro.get("ubicacion_url") or "")
        self.edit_ubicacion_texto = str(registro.get("ubicacion_texto") or "")
        self.edit_fecha_emision = _limpiar_fecha_para_input(registro.get("fecha_emision"))
        self.edit_fecha_publicacion = _limpiar_fecha_para_input(
            registro.get("fecha_publicacion")
        )
        self.edit_fecha_limite_comentarios = _limpiar_fecha_para_input(
            registro.get("fecha_limite_comentarios")
        )
        self.edit_relevancia = str(registro.get("relevancia") or "")
        self.edit_producto_final = bool(registro.get("producto_final"))
        self.edit_titulo_boletin = str(registro.get("titulo_boletin") or "")
        self.edit_que_implica = str(registro.get("que_implica") or "")

        highlights = registro.get("highlights")
        if isinstance(highlights, dict):
            contexto = str(highlights.get("contexto") or "").strip()
            ideas_raw = highlights.get("ideas") or []
            ideas_norm = [
                _normalizar_idea_highlight(idea)
                for idea in ideas_raw
                if isinstance(idea, dict)
            ]
            ideas_filtradas = [
                idea
                for idea in ideas_norm
                if idea["etiqueta"] or idea["texto"] or idea["sub"]
            ]
            if not contexto and not ideas_filtradas:
                contexto = str(registro.get("highlights_raw") or "").strip()
            self.edit_highlights_contexto = contexto
            self.edit_highlights_ideas = ideas_filtradas
        elif isinstance(highlights, str) and highlights.strip():
            self.edit_highlights_contexto = highlights.strip()
            self.edit_highlights_ideas = []
        else:
            raw_txt = str(registro.get("highlights_raw") or "").strip()
            self.edit_highlights_contexto = raw_txt
            self.edit_highlights_ideas = []

    def _aplicar_detalle(self, doc_id: str, detalle: dict[str, Any]) -> None:
        self.documento_seleccionado_id = doc_id
        self.ficha_registro = dict(detalle.get("registro") or {})
        self.ficha_documento = dict(detalle.get("documento") or {})
        self.ficha_relaciones = list(detalle.get("relaciones") or [])
        self.ficha_advertencias = list(detalle.get("advertencias") or [])
        self.aviso_relevancia_ninguna = bool(detalle.get("aviso_relevancia_ninguna"))
        self._poblar_campos_edicion(self.ficha_registro)

    async def _cargar_lista_interna(self) -> None:
        self.cargando_lista = True
        self.error_lista = ""
        vista_consulta = self.vista_activa
        if vista_consulta == "bandeja":
            vista_consulta = (
                self.pestana_bandeja
                if self.pestana_bandeja in _VISTAS_BANDEJA_VALIDAS
                else "bandeja"
            )
        access_token = self._access_token
        refresh_token = self._refresh_token
        filtros = self._construir_filtros()
        orden = self.orden
        pagina = self.pagina
        por_pagina = self.por_pagina

        def _consultar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return listar_registros(
                sb,
                vista=vista_consulta,
                filtros=filtros,
                orden=orden,
                pagina=pagina,
                por_pagina=por_pagina,
            )

        try:
            res = await asyncio.to_thread(_consultar)
        except Exception as exc:
            self.error_lista = f"No se pudieron cargar los documentos: {exc}"
            self.cargando_lista = False
            return

        self.items = list(res.get("items") or [])
        self.total = int(res.get("total") or 0)
        self.total_paginas = max(int(res.get("total_paginas") or 1), 1)
        self.pagina = max(int(res.get("pagina") or 1), 1)
        self.cargando_lista = False

    async def _cargar_detalle_interno(self, documento_id: str) -> None:
        doc_id = documento_id.strip()
        if not doc_id:
            self.error_detalle = "Identificador de documento vacío."
            return

        self.cargando_detalle = True
        self.error_detalle = ""
        access_token = self._access_token
        refresh_token = self._refresh_token

        def _consultar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return obtener_detalle_registro(sb, doc_id)

        try:
            detalle = await asyncio.to_thread(_consultar)
        except Exception as exc:
            self.error_detalle = f"No se pudo cargar el detalle: {exc}"
            self.cargando_detalle = False
            return

        self._aplicar_detalle(doc_id, detalle)
        self.cargando_detalle = False

    async def _cargar_vista_con_query(self, vista_por_defecto: str) -> Any:
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        params = self._leer_query_params()
        vista_param = params.get("vista", "").strip().lower()
        if vista_param and vista_param in {
            "inventario",
            "proyectos",
            "actos",
            "bandeja",
        }:
            self.vista_activa = vista_param
        else:
            self.vista_activa = vista_por_defecto

        if "servicio" in params:
            self.filtro_servicio = params["servicio"].strip()
        if "q" in params:
            self.filtro_busqueda = params["q"].strip()
        self.pagina = 1
        await self._cargar_lista_interna()
        return None

    # --- Carga de vistas ---

    @rx.event
    async def cargar_vista_inventario(self) -> Any:
        """Carga la consulta ejecutiva de normativa definitiva aprobada."""
        return await self._cargar_vista_con_query("inventario")

    @rx.event
    async def cargar_vista_proyectos(self) -> Any:
        """Carga la consulta ejecutiva de proyectos regulatorios aprobados."""
        return await self._cargar_vista_con_query("proyectos")

    @rx.event
    async def cargar_vista_actos(self) -> Any:
        """Carga la consulta ejecutiva de actos administrativos particulares aprobados."""
        return await self._cargar_vista_con_query("actos")

    @rx.event
    async def cargar_vista_bandeja(self) -> Any:
        """Carga la bandeja operativa con todas las pestañas de revisión."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")
        params = self._leer_query_params()
        self.vista_activa = "bandeja"
        if "servicio" in params:
            self.filtro_servicio = params["servicio"].strip()
        if "q" in params:
            self.filtro_busqueda = params["q"].strip()
        self.pagina = 1
        await self._cargar_lista_interna()
        return None

    @rx.event
    async def cargar_vista_documentos(self) -> Any:
        """Carga el listado unificado respetando query params de URL."""
        return await self._cargar_vista_con_query(self.vista_activa or "inventario")

    # --- Filtros, pestañas y paginación ---

    @rx.event
    async def cambiar_pestana_bandeja(self, pestana: str) -> None:
        """Cambia la pestaña activa de la bandeja operativa y recarga."""
        self.pestana_bandeja = pestana.strip() or "todos"
        self.pagina = 1
        await self._cargar_lista_interna()

    @rx.event
    async def aplicar_filtros(self) -> None:
        """Aplica los filtros actuales desde la página 1."""
        self.pagina = 1
        await self._cargar_lista_interna()

    @rx.event
    async def limpiar_filtros(self) -> None:
        """Restablece los filtros del listado y recarga."""
        self.filtro_entidad = ""
        self.filtro_servicio = ""
        self.filtro_actividad = ""
        self.filtro_efecto = ""
        self.filtro_estado = ""
        self.filtro_corte_mes = ""
        self.filtro_busqueda = ""
        self.pagina = 1
        await self._cargar_lista_interna()

    @rx.event
    async def pagina_anterior(self) -> None:
        """Retrocede una página en el listado."""
        if self.pagina <= 1:
            return
        self.pagina -= 1
        await self._cargar_lista_interna()

    @rx.event
    async def pagina_siguiente(self) -> None:
        """Avanza una página en el listado."""
        if self.pagina >= self.total_paginas:
            return
        self.pagina += 1
        await self._cargar_lista_interna()

    @rx.event
    async def cambiar_orden(self, orden: str) -> None:
        """Actualiza el criterio de ordenamiento y recarga desde la página 1."""
        self.orden = orden.strip() or "fecha_publicacion_desc"
        self.pagina = 1
        await self._cargar_lista_interna()

    # --- Setters explícitos para filtros y edición (Reflex 0.12.1) ---

    @rx.event
    def set_filtro_entidad(self, valor: str) -> None:
        """Actualiza el filtro de entidad emisora."""
        self.filtro_entidad = valor

    @rx.event
    def set_filtro_servicio(self, valor: str) -> None:
        """Actualiza el filtro de servicio o sector energético."""
        self.filtro_servicio = valor

    @rx.event
    def set_filtro_actividad(self, valor: str) -> None:
        """Actualiza el filtro de actividad de la cadena."""
        self.filtro_actividad = valor

    @rx.event
    def set_filtro_efecto(self, valor: str) -> None:
        """Actualiza el filtro de efecto normativo."""
        self.filtro_efecto = valor

    @rx.event
    def set_filtro_estado(self, valor: str) -> None:
        """Actualiza el filtro de estado documental."""
        self.filtro_estado = valor

    @rx.event
    def set_filtro_corte_mes(self, valor: str) -> None:
        """Actualiza el filtro de corte mensual."""
        self.filtro_corte_mes = valor

    @rx.event
    def set_filtro_busqueda(self, valor: str) -> None:
        """Actualiza el texto de búsqueda en el listado."""
        self.filtro_busqueda = valor

    @rx.event
    def set_edit_titulo(self, valor: str) -> None:
        """Actualiza el título descriptivo en edición."""
        self.edit_titulo = valor

    @rx.event
    def set_edit_objeto(self, valor: str) -> None:
        """Actualiza el objeto normativo en edición."""
        self.edit_objeto = valor

    @rx.event
    def set_edit_proposito(self, valor: str) -> None:
        """Actualiza el propósito normativo en edición."""
        self.edit_proposito = valor

    @rx.event
    def set_edit_motivacion(self, valor: str) -> None:
        """Actualiza la motivación normativa en edición."""
        self.edit_motivacion = valor

    @rx.event
    def set_edit_servicio(self, valor: str) -> None:
        """Actualiza el servicio o energético en edición."""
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
    def set_edit_pestana_destino(self, valor: str) -> None:
        """Actualiza la pestaña de destino en edición."""
        self.edit_pestana_destino = valor

    @rx.event
    def set_edit_acto_particular(self, valor: bool) -> None:
        """Actualiza el indicador de acto administrativo particular."""
        self.edit_acto_particular = valor

    @rx.event
    def set_edit_ubicacion_url(self, valor: str) -> None:
        """Actualiza la URL de ubicación en edición."""
        self.edit_ubicacion_url = valor

    @rx.event
    def set_edit_ubicacion_texto(self, valor: str) -> None:
        """Actualiza el texto de ubicación en edición."""
        self.edit_ubicacion_texto = valor

    @rx.event
    def set_edit_fecha_emision(self, valor: str) -> None:
        """Actualiza la fecha de emisión en edición."""
        self.edit_fecha_emision = valor

    @rx.event
    def set_edit_fecha_publicacion(self, valor: str) -> None:
        """Actualiza la fecha de publicación en edición."""
        self.edit_fecha_publicacion = valor

    @rx.event
    def set_edit_fecha_limite_comentarios(self, valor: str) -> None:
        """Actualiza la fecha límite de comentarios en edición."""
        self.edit_fecha_limite_comentarios = valor

    @rx.event
    def set_edit_relevancia(self, valor: str) -> None:
        """Actualiza la relevancia editorial en edición."""
        self.edit_relevancia = valor

    @rx.event
    def set_edit_titulo_boletin(self, valor: str) -> None:
        """Actualiza el título editorial de boletín en edición."""
        self.edit_titulo_boletin = valor

    @rx.event
    def set_edit_que_implica(self, valor: str) -> None:
        """Actualiza el campo editorial qué implica."""
        self.edit_que_implica = valor

    @rx.event
    def set_edit_highlights_contexto(self, valor: str) -> None:
        """Actualiza el contexto narrativo de highlights."""
        self.edit_highlights_contexto = valor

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
    def set_nueva_rel_campo_fuente(self, valor: str) -> None:
        """Actualiza el campo fuente del formulario de relación."""
        self.nueva_rel_campo_fuente = valor

    @rx.event
    def set_nueva_rel_evidencia(self, valor: str) -> None:
        """Actualiza la evidencia textual del formulario de relación."""
        self.nueva_rel_evidencia = valor

    # --- Ficha lateral rápida ---

    @rx.event
    async def abrir_ficha(self, documento_id: str) -> None:
        """Abre la ficha lateral del documento sin alterar filtros ni paginación."""
        self.documento_seleccionado_id = documento_id
        self.ficha_abierta = True
        self.error_detalle = ""
        self.mensaje_exito = ""
        if getattr(self, "_access_token", ""):
            await self._cargar_detalle_interno(documento_id)

    @rx.event
    def cerrar_ficha(self) -> None:
        """Cierra la ficha lateral conservando filtros y página actuales."""
        self.ficha_abierta = False

    async def _navegar_ficha(self, desplazamiento: int) -> None:
        if not self.items or not self.documento_seleccionado_id:
            return
        ids = [str(it.get("documento_id") or "") for it in self.items]
        if self.documento_seleccionado_id not in ids:
            return
        nuevo_idx = ids.index(self.documento_seleccionado_id) + desplazamiento
        if nuevo_idx < 0 or nuevo_idx >= len(ids):
            return
        nuevo_id = ids[nuevo_idx]
        if nuevo_id:
            await self.abrir_ficha(nuevo_id)

    @rx.event
    async def navegar_ficha_anterior(self) -> None:
        """Muestra el documento anterior de la página actual en la ficha lateral."""
        await self._navegar_ficha(-1)

    @rx.event
    async def navegar_ficha_siguiente(self) -> None:
        """Muestra el siguiente documento de la página actual en la ficha lateral."""
        await self._navegar_ficha(1)

    # --- Detalle editable y flujo de aprobación ---

    @rx.event
    async def cargar_detalle(self) -> Any:
        """Carga el expediente del documento indicado en la ruta /documentos/[doc_id]."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        params = self._leer_query_params()
        doc_id = (
            params.get("doc_id")
            or params.get("documento_id")
            or self.documento_seleccionado_id
        ).strip()
        if not doc_id:
            self.error_detalle = "No se especificó el documento a consultar."
            return None

        await self._cargar_detalle_interno(doc_id)
        return None

    @rx.event
    async def guardar_cambios(self) -> AsyncGenerator[Any, None]:
        """Persiste la edición del registro con auditoría y recálculo de advertencias."""
        doc_id = self.documento_seleccionado_id.strip()
        if not doc_id:
            self.error_detalle = "No hay documento seleccionado."
            yield rx.toast.error(self.error_detalle, duration=5000)
            return

        self.accion_en_curso = "guardar"
        self.error_detalle = ""
        self.mensaje_exito = ""
        yield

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

        cambios: dict[str, Any] = {
            "titulo": self.edit_titulo.strip() or None,
            "objeto": self.edit_objeto.strip() or None,
            "proposito": self.edit_proposito.strip() or None,
            "motivacion": self.edit_motivacion.strip() or None,
            "servicio": self.edit_servicio.strip() or None,
            "actividad": self.edit_actividad.strip() or None,
            "efecto": self.edit_efecto.strip() or None,
            "pestana_destino": self.edit_pestana_destino.strip() or None,
            "acto_particular": bool(self.edit_acto_particular),
            "ubicacion_url": self.edit_ubicacion_url.strip() or None,
            "ubicacion_texto": self.edit_ubicacion_texto.strip() or None,
            "fecha_emision": self.edit_fecha_emision.strip() or None,
            "fecha_publicacion": self.edit_fecha_publicacion.strip() or None,
            "fecha_limite_comentarios": self.edit_fecha_limite_comentarios.strip() or None,
            "relevancia": self.edit_relevancia.strip() or None,
            "producto_final": bool(self.edit_producto_final),
            "titulo_boletin": self.edit_titulo_boletin.strip() or None,
            "que_implica": self.edit_que_implica.strip() or None,
        }
        if self.edit_highlights_contexto.strip() or ideas_limpias:
            cambios["highlights"] = {
                "contexto": self.edit_highlights_contexto.strip() or None,
                "ideas": ideas_limpias,
            }

        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id

        def _guardar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return guardar_edicion_registro(sb, usuario_id, doc_id, cambios)

        try:
            res = await asyncio.to_thread(_guardar)
        except Exception as exc:
            self.error_detalle = f"No se pudieron guardar los cambios: {exc}"
            yield rx.toast.error(self.error_detalle, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.ficha_registro = dict(res.get("registro") or self.ficha_registro)
        self.ficha_advertencias = list(res.get("advertencias") or [])
        self._poblar_campos_edicion(self.ficha_registro)
        self.mensaje_exito = "Cambios guardados correctamente."
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    async def _ejecutar_transicion_estado(
        self, accion: str, nuevo_estado: str, mensaje_ok: str
    ) -> AsyncGenerator[Any, None]:
        doc_id = self.documento_seleccionado_id.strip()
        if not doc_id:
            self.error_detalle = "No hay documento seleccionado."
            yield rx.toast.error(self.error_detalle, duration=5000)
            return

        self.accion_en_curso = accion
        self.error_detalle = ""
        self.mensaje_exito = ""
        yield
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id

        def _transicionar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return cambiar_estado_y_obtener_detalle(
                sb, usuario_id, doc_id, nuevo_estado
            )

        try:
            res = await asyncio.to_thread(_transicionar)
        except Exception as exc:
            self.error_detalle = f"No se pudo cambiar el estado: {exc}"
            yield rx.toast.error(self.error_detalle, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        detalle = dict(res.get("detalle") or {})
        if detalle:
            self._aplicar_detalle(doc_id, detalle)
        self.mensaje_exito = mensaje_ok
        yield rx.toast.success(mensaje_ok, duration=4000)

    @rx.event
    async def aprobar_registro(self) -> AsyncGenerator[Any, None]:
        """Aprueba el documento actual para consulta ejecutiva y exportación."""
        async for ev in self._ejecutar_transicion_estado(
            "aprobar", "aprobado", "Registro aprobado."
        ):
            yield ev

    @rx.event
    async def rechazar_registro(self) -> AsyncGenerator[Any, None]:
        """Rechaza el documento actual manteniéndolo trazable."""
        async for ev in self._ejecutar_transicion_estado(
            "rechazar", "rechazado", "Registro rechazado."
        ):
            yield ev

    @rx.event
    async def devolver_a_revision(self) -> AsyncGenerator[Any, None]:
        """Devuelve el documento actual al estado pendiente_revision."""
        async for ev in self._ejecutar_transicion_estado(
            "devolver", "pendiente_revision", "Registro devuelto a revisión."
        ):
            yield ev

    @rx.event
    async def toggle_producto_final(self) -> AsyncGenerator[Any, None]:
        """Alterna si el registro está marcado para el producto final editorial."""
        doc_id = self.documento_seleccionado_id.strip()
        nuevo_valor = not self.edit_producto_final
        self.edit_producto_final = nuevo_valor
        if not doc_id or not getattr(self, "_access_token", ""):
            return

        self.accion_en_curso = "producto_final"
        self.error_detalle = ""
        self.mensaje_exito = ""
        yield
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id

        def _actualizar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return guardar_edicion_registro(
                sb,
                usuario_id,
                doc_id,
                {"producto_final": nuevo_valor},
            )

        try:
            res = await asyncio.to_thread(_actualizar)
        except Exception as exc:
            self.edit_producto_final = not nuevo_valor
            self.error_detalle = f"No se pudo actualizar producto final: {exc}"
            yield rx.toast.error(self.error_detalle, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.ficha_registro = dict(res.get("registro") or self.ficha_registro)
        self.mensaje_exito = "Selección de producto final actualizada."
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    # --- Editor de highlights ---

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
        actualizadas: list[IdeaHighlight] = [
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

    # --- Relaciones normativas ---

    @rx.event
    async def confirmar_relacion(self, relacion_id: str) -> AsyncGenerator[Any, None]:
        """Marca una relación normativa detectada automáticamente como revisada."""
        doc_id = self.documento_seleccionado_id.strip()
        self.accion_en_curso = f"rel_confirmar:{relacion_id}"
        self.error_detalle = ""
        self.mensaje_exito = ""
        yield
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id

        def _confirmar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            if doc_id:
                return gestionar_relacion_y_obtener_detalle(
                    sb,
                    usuario_id,
                    doc_id,
                    "confirmar",
                    {"id": relacion_id},
                )
            gestionar_relacion_normativa(
                sb,
                usuario_id,
                "confirmar",
                {"id": relacion_id},
            )
            return {}

        try:
            res = await asyncio.to_thread(_confirmar)
        except Exception as exc:
            self.error_detalle = f"No se pudo confirmar la relación: {exc}"
            yield rx.toast.error(self.error_detalle, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        detalle = dict(res.get("detalle") or {})
        if doc_id and detalle:
            self._aplicar_detalle(doc_id, detalle)
        self.mensaje_exito = "Relación normativa confirmada."
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    @rx.event
    async def crear_relacion(self) -> AsyncGenerator[Any, None]:
        """Crea una nueva relación normativa con evidencia textual obligatoria."""
        doc_id = self.documento_seleccionado_id.strip()
        if not doc_id:
            self.error_detalle = "No hay documento seleccionado."
            yield rx.toast.error(self.error_detalle, duration=5000)
            return

        self.accion_en_curso = "rel_crear"
        self.error_detalle = ""
        self.mensaje_exito = ""
        yield
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id
        payload = {
            "origen_documento_id": doc_id,
            "tipo_relacion": self.nueva_rel_tipo,
            "destino_texto": self.nueva_rel_destino,
            "detalle": self.nueva_rel_detalle,
            "campo_fuente": self.nueva_rel_campo_fuente,
            "evidencia": self.nueva_rel_evidencia,
        }

        def _crear() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            return gestionar_relacion_y_obtener_detalle(
                sb,
                usuario_id,
                doc_id,
                "crear",
                payload,
            )

        try:
            res = await asyncio.to_thread(_crear)
        except Exception as exc:
            self.error_detalle = f"No se pudo crear la relación: {exc}"
            yield rx.toast.error(self.error_detalle, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.nueva_rel_destino = ""
        self.nueva_rel_detalle = ""
        self.nueva_rel_evidencia = ""
        detalle = dict(res.get("detalle") or {})
        if detalle:
            self._aplicar_detalle(doc_id, detalle)
        self.mensaje_exito = "Relación normativa agregada."
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    @rx.event
    async def eliminar_relacion(self, relacion_id: str) -> AsyncGenerator[Any, None]:
        """Elimina una relación normativa existente."""
        doc_id = self.documento_seleccionado_id.strip()
        self.accion_en_curso = f"rel_eliminar:{relacion_id}"
        self.error_detalle = ""
        self.mensaje_exito = ""
        yield
        access_token = self._access_token
        refresh_token = self._refresh_token
        usuario_id = self.usuario_id

        def _eliminar() -> dict[str, Any]:
            sb = crear_cliente_supabase_usuario(
                access_token=access_token,
                refresh_token=refresh_token,
            )
            if doc_id:
                return gestionar_relacion_y_obtener_detalle(
                    sb,
                    usuario_id,
                    doc_id,
                    "eliminar",
                    {"id": relacion_id},
                )
            gestionar_relacion_normativa(
                sb,
                usuario_id,
                "eliminar",
                {"id": relacion_id},
            )
            return {}

        try:
            res = await asyncio.to_thread(_eliminar)
        except Exception as exc:
            self.error_detalle = f"No se pudo eliminar la relación: {exc}"
            yield rx.toast.error(self.error_detalle, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        detalle = dict(res.get("detalle") or {})
        if doc_id and detalle:
            self._aplicar_detalle(doc_id, detalle)
        self.mensaje_exito = "Relación normativa eliminada."
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    # --- Re-análisis con IA en segundo plano ---

    @rx.event(background=True)
    async def reanalizar_con_ia(self) -> Any:
        """Re-ejecuta el análisis de IA sin bloquear el hilo de la interfaz."""
        async with self:
            if not self.autenticado or not self.activo:
                return rx.redirect("/login")
            doc_id = self.documento_seleccionado_id.strip()
            if not doc_id:
                self.error_detalle = "No hay documento seleccionado para re-analizar."
                return rx.toast.error(self.error_detalle, duration=5000)
            access_token = self._access_token
            refresh_token = self._refresh_token
            self.reanalizando = True
            self.accion_en_curso = "reanalizar"
            self.error_detalle = ""
            self.mensaje_exito = ""

        error_msg = ""
        detalle: dict[str, Any] = {}
        try:
            await asyncio.to_thread(reanalizar_desde_ui, doc_id)

            def _recargar_detalle() -> dict[str, Any]:
                sb = crear_cliente_supabase_usuario(
                    access_token=access_token,
                    refresh_token=refresh_token,
                )
                return obtener_detalle_registro(sb, doc_id)

            detalle = await asyncio.to_thread(_recargar_detalle)
        except Exception as exc:
            error_msg = f"No se pudo re-analizar el documento: {exc}"

        async with self:
            if error_msg:
                self.error_detalle = error_msg
            else:
                if detalle:
                    self._aplicar_detalle(doc_id, detalle)
                self.mensaje_exito = "Documento re-analizado con IA."
            self.reanalizando = False
            self.accion_en_curso = ""
        if error_msg:
            return rx.toast.error(error_msg, duration=5000)
        return rx.toast.success("Documento re-analizado con IA.", duration=4000)
