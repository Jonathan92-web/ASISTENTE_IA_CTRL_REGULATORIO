"""Estado de sesión y navegación global basado en Supabase Auth (JWT + RLS)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any
from urllib.parse import quote

import reflex as rx

from normativo.db import crear_cliente_supabase_usuario
from normativo.servicios_web import autenticar_usuario_supabase


class SesionState(rx.State):
    """Gestiona la sesión del usuario sin exponer tokens al navegador."""

    _access_token: str = ""
    _refresh_token: str = ""

    autenticado: bool = False
    usuario_id: str = ""
    correo: str = ""
    nombre: str = ""
    iniciales: str = ""
    rol: str = ""
    activo: bool = False

    login_correo: str = ""
    login_contrasena: str = ""
    error_login: str = ""
    cargando_login: bool = False

    drawer_abierto: bool = False
    busqueda_global: str = ""

    def _cliente_usuario(self) -> Any:
        """Crea un cliente Supabase anon autenticado con el JWT de la sesión actual."""
        return crear_cliente_supabase_usuario(
            access_token=self._access_token,
            refresh_token=self._refresh_token,
        )

    @rx.event
    async def iniciar_sesion(self) -> AsyncGenerator[Any, None]:
        """Autentica al usuario en Supabase Auth y valida perfil activo."""
        self.error_login = ""
        correo_limpio = self.login_correo.strip()
        contrasena = self.login_contrasena

        if not correo_limpio or not contrasena:
            self.error_login = "Debes ingresar correo y contraseña."
            self.login_contrasena = ""
            return

        self.cargando_login = True
        yield
        try:
            sesion = await asyncio.to_thread(
                autenticar_usuario_supabase,
                correo_limpio,
                contrasena,
            )
        except (PermissionError, ValueError) as exc:
            self.error_login = str(exc)
            self.login_contrasena = ""
            self.cargando_login = False
            yield rx.toast.error(self.error_login, duration=5000)
            return
        except Exception as exc:
            self.error_login = f"No se pudo iniciar sesión: {exc}"
            self.login_contrasena = ""
            self.cargando_login = False
            yield rx.toast.error(self.error_login, duration=5000)
            return

        self._access_token = sesion.access_token
        self._refresh_token = sesion.refresh_token
        self.autenticado = True
        self.usuario_id = sesion.usuario_id
        self.correo = sesion.correo
        self.nombre = sesion.nombre
        self.iniciales = sesion.iniciales
        self.rol = sesion.rol
        self.activo = sesion.activo
        self.login_contrasena = ""
        self.error_login = ""
        self.cargando_login = False
        yield rx.redirect("/")

    @rx.event
    def cerrar_sesion(self) -> Any:
        """Limpia credenciales en servidor y estado de sesión en la interfaz."""
        self._access_token = ""
        self._refresh_token = ""
        self.autenticado = False
        self.usuario_id = ""
        self.correo = ""
        self.nombre = ""
        self.iniciales = ""
        self.rol = ""
        self.activo = False
        self.login_correo = ""
        self.login_contrasena = ""
        self.error_login = ""
        self.cargando_login = False
        self.drawer_abierto = False
        self.busqueda_global = ""
        return rx.redirect("/login")

    @rx.event
    def verificar_sesion(self) -> Any:
        """Redirige a /login si el usuario no está autenticado o su perfil no está activo."""
        if not self.autenticado or not self.activo:
            return rx.redirect("/login")
        return None

    @rx.event
    def toggle_drawer(self) -> None:
        """Alterna la apertura del menú lateral móvil."""
        self.drawer_abierto = not self.drawer_abierto

    @rx.event
    def cerrar_drawer(self) -> None:
        """Cierra el menú lateral móvil."""
        self.drawer_abierto = False

    @rx.event
    def set_login_correo(self, valor: str) -> None:
        """Actualiza el correo ingresado en el formulario de acceso."""
        self.login_correo = valor

    @rx.event
    def set_login_contrasena(self, valor: str) -> None:
        """Actualiza la contraseña ingresada en el formulario de acceso."""
        self.login_contrasena = valor

    @rx.event
    def set_busqueda_global(self, valor: str) -> None:
        """Actualiza el término de búsqueda global en la barra superior."""
        self.busqueda_global = valor

    @rx.event
    def ejecutar_busqueda_global(self) -> Any:
        """Redirige al listado unificado aplicando el término de búsqueda global."""
        termino = self.busqueda_global.strip()
        self.drawer_abierto = False
        if not termino:
            return rx.redirect("/documentos")
        return rx.redirect(f"/documentos?q={quote(termino)}")
