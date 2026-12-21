"""Componentes reutilizables de la interfaz web (DESIGN.md)."""

from normativo_web.componentes.badges import (
    badge_consulta_plazo,
    badge_efecto,
    badge_estado_documento,
    badge_relevancia,
    badge_rol,
    caja_icono,
)
from normativo_web.componentes.logo import viable_logo
from normativo_web.componentes.shell import platform_shell

__all__ = [
    "badge_consulta_plazo",
    "badge_efecto",
    "badge_estado_documento",
    "badge_relevancia",
    "badge_rol",
    "caja_icono",
    "platform_shell",
    "viable_logo",
]
