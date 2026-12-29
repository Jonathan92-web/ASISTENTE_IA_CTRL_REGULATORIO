"""Lectura del esquema real de Postgres (`supabase/migrations/*.sql`) para fakes de tests."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

_RAIZ_MIGRACIONES = Path(__file__).resolve().parent.parent / "supabase" / "migrations"
_CREATE_TABLE_RE = re.compile(r"^CREATE TABLE public\.(\w+)\s*\(\s*$", re.IGNORECASE)
_COLUMNA_RE = re.compile(r"^\s{2}([a-z_][a-z0-9_]*)\s+(.+?),?\s*$")
_PALABRAS_RESTRICCION = ("constraint", "primary", "unique", "foreign", "check", "like")


@dataclass(frozen=True)
class ColumnaSQL:
    nombre: str
    obligatoria_sin_default: bool


@lru_cache(maxsize=1)
def cargar_esquema() -> dict[str, dict[str, ColumnaSQL]]:
    """Devuelve `{tabla: {columna: ColumnaSQL}}` leyendo los CREATE TABLE de las migraciones."""
    esquema: dict[str, dict[str, ColumnaSQL]] = {}
    for ruta in sorted(_RAIZ_MIGRACIONES.glob("*.sql")):
        tabla_actual: str | None = None
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            if tabla_actual is None:
                coincide = _CREATE_TABLE_RE.match(linea.strip())
                if coincide:
                    tabla_actual = coincide.group(1)
                    esquema[tabla_actual] = {}
                continue

            if linea.startswith(");"):
                tabla_actual = None
                continue

            sin_comentario = linea.split("--", 1)[0].rstrip()
            col = _COLUMNA_RE.match(sin_comentario)
            if not col:
                continue
            nombre = col.group(1)
            if nombre in _PALABRAS_RESTRICCION:
                continue
            definicion = col.group(2).upper()
            obligatoria = "NOT NULL" in definicion or "PRIMARY KEY" in definicion
            tiene_default = "DEFAULT" in definicion
            esquema[tabla_actual][nombre] = ColumnaSQL(
                nombre=nombre,
                obligatoria_sin_default=obligatoria and not tiene_default,
            )
    return esquema


def error_columna_inexistente(tabla: str, columna: str) -> Exception:
    """Replica el error de PostgREST para columnas inexistentes (código 42703)."""
    return RuntimeError(
        {
            "message": f"column {tabla}.{columna} does not exist",
            "code": "42703",
            "hint": None,
            "details": None,
        }
    )


def validar_columnas_seleccion(tabla: str, expresion: str) -> None:
    columnas = cargar_esquema().get(tabla)
    if columnas is None or not expresion or expresion.strip() == "*":
        return
    for crudo in expresion.split(","):
        nombre = crudo.strip()
        if not nombre or "(" in nombre or ")" in nombre or nombre == "*":
            continue
        nombre = nombre.split(":")[-1].split("::")[0].strip()
        if nombre not in columnas:
            raise error_columna_inexistente(tabla, nombre)


def validar_columnas(tabla: str, nombres: list[str]) -> None:
    columnas = cargar_esquema().get(tabla)
    if columnas is None:
        return
    for nombre in nombres:
        if nombre not in columnas:
            raise error_columna_inexistente(tabla, nombre)


def validar_insercion(tabla: str, payload: dict[str, object]) -> None:
    """Rechaza columnas inexistentes y columnas NOT NULL sin default ausentes (código 23502)."""
    columnas = cargar_esquema().get(tabla)
    if columnas is None:
        return
    validar_columnas(tabla, list(payload))
    for nombre, definicion in columnas.items():
        if definicion.obligatoria_sin_default and payload.get(nombre) is None:
            raise RuntimeError(
                {
                    "message": (
                        f'null value in column "{nombre}" of relation "{tabla}" '
                        "violates not-null constraint"
                    ),
                    "code": "23502",
                }
            )
