"""Estado de administración de usuarios y fuentes (T055)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any, TypedDict

import reflex as rx

from normativo.servicios_web import (
    actualizar_fuente,
    actualizar_perfil_admin,
    crear_fuente,
    invitar_usuario_admin,
    listar_fuentes_admin,
    listar_usuarios_admin,
    toggle_fuente_activa,
)
from normativo_web.estado.sesion import SesionState


class UsuarioPerfilItem(TypedDict):
    """Perfil de usuario mostrado en la consola de administración."""

    id: str
    nombre: str
    iniciales: str
    rol: str
    activo: bool
    email: str


class FuenteAdminItem(TypedDict):
    """Fuente de captura editable por administradores."""

    id: str
    entidad: str
    nombre: str
    url: str
    grupo: str
    tipo_documento_default: str
    tecnologia: str
    requiere_actions: bool
    activa: bool
    notas: str
    ultimo_ok_at: str
    ultimo_error: str


def _normalizar_usuario(raw: dict[str, Any]) -> UsuarioPerfilItem:
    return {
        "id": str(raw.get("id") or ""),
        "nombre": str(raw.get("nombre") or ""),
        "iniciales": str(raw.get("iniciales") or ""),
        "rol": str(raw.get("rol") or "analista"),
        "activo": bool(raw.get("activo")),
        "email": str(raw.get("email") or ""),
    }


def _normalizar_fuente_admin(raw: dict[str, Any]) -> FuenteAdminItem:
    return {
        "id": str(raw.get("id") or ""),
        "entidad": str(raw.get("entidad") or ""),
        "nombre": str(raw.get("nombre") or ""),
        "url": str(raw.get("url") or ""),
        "grupo": str(raw.get("grupo") or ""),
        "tipo_documento_default": str(raw.get("tipo_documento_default") or ""),
        "tecnologia": str(raw.get("tecnologia") or "scrapling"),
        "requiere_actions": bool(raw.get("requiere_actions")),
        "activa": bool(raw.get("activa", True)),
        "notas": str(raw.get("notas") or ""),
        "ultimo_ok_at": str(raw.get("ultimo_ok_at") or ""),
        "ultimo_error": str(raw.get("ultimo_error") or ""),
    }


class AdminState(SesionState):
    """Gestiona usuarios, invitaciones y catálogo de fuentes para rol admin."""

    acceso_denegado: bool = False
    tab_activa: str = "usuarios"

    usuarios: list[UsuarioPerfilItem] = []
    fuentes: list[FuenteAdminItem] = []

    cargando: bool = False
    accion_en_curso: str = ""
    error_msg: str = ""
    mensaje_exito: str = ""

    # Formulario invitación de usuario
    inv_email: str = ""
    inv_nombre: str = ""
    inv_iniciales: str = ""
    inv_rol: str = "analista"

    # Formulario alta / edición de fuente
    f_edit_id: str = ""
    f_entidad: str = ""
    f_nombre: str = ""
    f_url: str = ""
    f_grupo: str = ""
    f_tipo_documento_default: str = ""
    f_tecnologia: str = "scrapling"
    f_requiere_actions: bool = False
    f_activa: bool = True
    f_notas: str = ""

    # --- Setters explícitos (Reflex 0.12.1) ---

    @rx.event
    def set_tab_activa(self, valor: str) -> None:
        """Cambia la pestaña activa en administración."""
        if valor in {"usuarios", "fuentes"}:
            self.tab_activa = valor

    @rx.event
    def set_inv_email(self, valor: str) -> None:
        """Actualiza el correo del usuario a invitar."""
        self.inv_email = valor

    @rx.event
    def set_inv_nombre(self, valor: str) -> None:
        """Actualiza el nombre del usuario a invitar."""
        self.inv_nombre = valor

    @rx.event
    def set_inv_iniciales(self, valor: str) -> None:
        """Actualiza las iniciales del usuario a invitar."""
        self.inv_iniciales = valor

    @rx.event
    def set_inv_rol(self, valor: str) -> None:
        """Actualiza el rol asignado al usuario invitado."""
        self.inv_rol = valor

    @rx.event
    def set_f_entidad(self, valor: str) -> None:
        """Actualiza la entidad de la fuente."""
        self.f_entidad = valor

    @rx.event
    def set_f_nombre(self, valor: str) -> None:
        """Actualiza el nombre de la fuente."""
        self.f_nombre = valor

    @rx.event
    def set_f_url(self, valor: str) -> None:
        """Actualiza la URL de la fuente."""
        self.f_url = valor

    @rx.event
    def set_f_grupo(self, valor: str) -> None:
        """Actualiza el grupo de la fuente."""
        self.f_grupo = valor

    @rx.event
    def set_f_tipo_documento_default(self, valor: str) -> None:
        """Actualiza el tipo de documento por defecto de la fuente."""
        self.f_tipo_documento_default = valor

    @rx.event
    def set_f_tecnologia(self, valor: str) -> None:
        """Actualiza la tecnología de captura de la fuente."""
        self.f_tecnologia = valor

    @rx.event
    def set_f_requiere_actions(self, valor: bool) -> None:
        """Marca si la fuente requiere GitHub Actions."""
        self.f_requiere_actions = bool(valor)

    @rx.event
    def set_f_activa(self, valor: bool) -> None:
        """Marca si la fuente está activa."""
        self.f_activa = bool(valor)

    @rx.event
    def set_f_notas(self, valor: str) -> None:
        """Actualiza las notas técnicas de la fuente."""
        self.f_notas = valor

    # --- Helpers locales ---

    @rx.event
    def limpiar_form_fuente(self) -> None:
        """Restablece el formulario de alta/edición de fuente."""
        self.f_edit_id = ""
        self.f_entidad = ""
        self.f_nombre = ""
        self.f_url = ""
        self.f_grupo = ""
        self.f_tipo_documento_default = ""
        self.f_tecnologia = "scrapling"
        self.f_requiere_actions = False
        self.f_activa = True
        self.f_notas = ""

    @rx.event
    def iniciar_edicion_fuente(self, fuente_id: str) -> None:
        """Carga en el formulario los datos de una fuente existente."""
        for fuente in self.fuentes:
            if fuente["id"] == fuente_id:
                self.f_edit_id = fuente["id"]
                self.f_entidad = fuente["entidad"]
                self.f_nombre = fuente["nombre"]
                self.f_url = fuente["url"]
                self.f_grupo = fuente["grupo"]
                self.f_tipo_documento_default = fuente["tipo_documento_default"]
                self.f_tecnologia = fuente["tecnologia"] or "scrapling"
                self.f_requiere_actions = bool(fuente["requiere_actions"])
                self.f_activa = bool(fuente["activa"])
                self.f_notas = fuente["notas"]
                self.tab_activa = "fuentes"
                return

    # --- Operaciones de servidor ---

    @rx.event
    async def cargar_admin(self) -> Any:
        """Valida rol admin y carga usuarios y fuentes."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")

        if self.rol != "admin":
            self.acceso_denegado = True
            self.usuarios = []
            self.fuentes = []
            return None

        self.acceso_denegado = False
        self.cargando = True
        self.error_msg = ""
        try:
            sb = self._cliente_usuario()
            usuarios_raw, fuentes_raw = await asyncio.gather(
                asyncio.to_thread(
                    listar_usuarios_admin,
                    sb,
                    solicitante_id=self.usuario_id,
                ),
                asyncio.to_thread(
                    listar_fuentes_admin,
                    sb,
                    solicitante_id=self.usuario_id,
                ),
            )
        except PermissionError as exc:
            self.acceso_denegado = True
            self.error_msg = str(exc)
            self.cargando = False
            return None
        except Exception as exc:
            self.error_msg = f"No se pudieron cargar los datos de administración: {exc}"
            self.cargando = False
            return None

        self.usuarios = [_normalizar_usuario(dict(u)) for u in usuarios_raw]
        self.fuentes = [_normalizar_fuente_admin(dict(f)) for f in fuentes_raw]
        self.cargando = False
        return None

    @rx.event
    async def cambiar_rol_usuario(
        self, perfil_id: str, nuevo_rol: str
    ) -> AsyncGenerator[Any, None]:
        """Actualiza el rol de un perfil de usuario."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return

        self.accion_en_curso = f"rol:{perfil_id}"
        self.error_msg = ""
        self.mensaje_exito = ""
        yield
        try:
            sb = self._cliente_usuario()
            await asyncio.to_thread(
                actualizar_perfil_admin,
                sb,
                solicitante_id=self.usuario_id,
                perfil_id=perfil_id,
                rol=nuevo_rol,
            )
        except Exception as exc:
            self.error_msg = f"No se pudo cambiar el rol del usuario: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.mensaje_exito = "Rol de usuario actualizado."
        await self.cargar_admin()
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    @rx.event
    async def toggle_usuario_activo(
        self, perfil_id: str, activo_actual: bool
    ) -> AsyncGenerator[Any, None]:
        """Activa o desactiva un perfil de usuario."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return

        self.accion_en_curso = f"toggle_usr:{perfil_id}"
        self.error_msg = ""
        self.mensaje_exito = ""
        nuevo_estado = not bool(activo_actual)
        yield
        try:
            sb = self._cliente_usuario()
            await asyncio.to_thread(
                actualizar_perfil_admin,
                sb,
                solicitante_id=self.usuario_id,
                perfil_id=perfil_id,
                activo=nuevo_estado,
            )
        except Exception as exc:
            self.error_msg = f"No se pudo actualizar el estado del usuario: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.mensaje_exito = (
            "Usuario activado." if nuevo_estado else "Usuario desactivado."
        )
        await self.cargar_admin()
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    @rx.event
    async def invitar_usuario(self) -> AsyncGenerator[Any, None]:
        """Envía una invitación y crea el perfil inicial del usuario."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return

        email = self.inv_email.strip()
        nombre = self.inv_nombre.strip()
        iniciales = self.inv_iniciales.strip().upper()
        if not email or not nombre:
            self.error_msg = "Debes ingresar correo y nombre del usuario."
            yield rx.toast.error(self.error_msg, duration=5000)
            return

        self.accion_en_curso = "invitar"
        self.error_msg = ""
        self.mensaje_exito = ""
        yield
        try:
            sb = self._cliente_usuario()
            await asyncio.to_thread(
                invitar_usuario_admin,
                sb,
                solicitante_id=self.usuario_id,
                email=email,
                nombre=nombre,
                iniciales=iniciales,
                rol=self.inv_rol.strip() or "analista",
            )
        except Exception as exc:
            self.error_msg = f"No se pudo invitar al usuario: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.inv_email = ""
        self.inv_nombre = ""
        self.inv_iniciales = ""
        self.inv_rol = "analista"
        self.mensaje_exito = f"Invitación enviada a {email}."
        await self.cargar_admin()
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    @rx.event
    async def guardar_fuente(self) -> AsyncGenerator[Any, None]:
        """Crea o actualiza una fuente de captura según `f_edit_id`."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return

        entidad = self.f_entidad.strip()
        nombre = self.f_nombre.strip()
        url = self.f_url.strip()
        if not entidad or not nombre or not url:
            self.error_msg = "Entidad, nombre y URL son obligatorios para la fuente."
            yield rx.toast.error(self.error_msg, duration=5000)
            return

        payload: dict[str, Any] = {
            "entidad": entidad,
            "nombre": nombre,
            "url": url,
            "grupo": self.f_grupo.strip() or None,
            "tipo_documento_default": self.f_tipo_documento_default.strip() or None,
            "tecnologia": self.f_tecnologia.strip() or "scrapling",
            "requiere_actions": bool(self.f_requiere_actions),
            "activa": bool(self.f_activa),
            "notas": self.f_notas.strip() or None,
        }

        self.accion_en_curso = "guardar_fuente"
        self.error_msg = ""
        self.mensaje_exito = ""
        editando = bool(self.f_edit_id.strip())
        yield
        try:
            sb = self._cliente_usuario()
            if editando:
                await asyncio.to_thread(
                    actualizar_fuente,
                    sb,
                    solicitante_id=self.usuario_id,
                    fuente_id=self.f_edit_id.strip(),
                    cambios=payload,
                )
            else:
                await asyncio.to_thread(
                    crear_fuente,
                    sb,
                    solicitante_id=self.usuario_id,
                    datos=payload,
                )
        except Exception as exc:
            self.error_msg = f"No se pudo guardar la fuente: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.limpiar_form_fuente()
        self.mensaje_exito = (
            "Fuente actualizada correctamente."
            if editando
            else "Fuente creada correctamente."
        )
        await self.cargar_admin()
        yield rx.toast.success(self.mensaje_exito, duration=4000)

    @rx.event
    async def toggle_fuente(
        self, fuente_id: str, activa_actual: bool
    ) -> AsyncGenerator[Any, None]:
        """Activa o desactiva una fuente del catálogo."""
        if not self.autenticado or not self.activo:
            yield rx.redirect("/login")
            return

        self.accion_en_curso = f"toggle_fuente:{fuente_id}"
        self.error_msg = ""
        self.mensaje_exito = ""
        nuevo_estado = not bool(activa_actual)
        yield
        try:
            sb = self._cliente_usuario()
            await asyncio.to_thread(
                toggle_fuente_activa,
                sb,
                solicitante_id=self.usuario_id,
                fuente_id=fuente_id,
                activa=nuevo_estado,
            )
        except Exception as exc:
            self.error_msg = f"No se pudo cambiar el estado de la fuente: {exc}"
            yield rx.toast.error(self.error_msg, duration=5000)
            return
        finally:
            self.accion_en_curso = ""

        self.mensaje_exito = (
            "Fuente activada." if nuevo_estado else "Fuente desactivada."
        )
        await self.cargar_admin()
        yield rx.toast.success(self.mensaje_exito, duration=4000)
