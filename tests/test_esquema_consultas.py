"""Guardia AST permanente: verifica que toda consulta Supabase use columnas reales."""

from __future__ import annotations

import ast
from pathlib import Path

from tests import esquema_sql

_RAIZ_NORMATIVO = Path(__file__).resolve().parent.parent / "normativo"
_METODOS_LECTURA = ("select", "eq", "neq", "in_", "order", "gte", "lte", "gt", "lt")
_METODOS_ESCRITURA = ("insert", "update", "upsert")


def _tabla_raiz(nodo: ast.AST) -> str | None:
    actual = nodo
    while isinstance(actual, ast.Call) and isinstance(actual.func, ast.Attribute):
        if (
            actual.func.attr == "table"
            and actual.args
            and isinstance(actual.args[0], ast.Constant)
            and isinstance(actual.args[0].value, str)
        ):
            return actual.args[0].value
        actual = actual.func.value
    return None


def test_todas_las_consultas_select_y_filtros_usan_columnas_reales() -> None:
    esquema = esquema_sql.cargar_esquema()
    errores: list[str] = []

    for ruta in sorted(_RAIZ_NORMATIVO.rglob("*.py")):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for nodo in ast.walk(arbol):
            if not (
                isinstance(nodo, ast.Call)
                and isinstance(nodo.func, ast.Attribute)
                and nodo.func.attr in _METODOS_LECTURA
            ):
                continue
            tabla = _tabla_raiz(nodo.func.value)
            if tabla is None or tabla not in esquema:
                continue
            if not (
                nodo.args
                and isinstance(nodo.args[0], ast.Constant)
                and isinstance(nodo.args[0].value, str)
            ):
                continue
            expresion = nodo.args[0].value
            columnas = (
                [c.strip() for c in expresion.split(",")]
                if nodo.func.attr == "select"
                else [expresion.strip()]
            )
            for col in columnas:
                if not col or col == "*" or "(" in col or ")" in col:
                    continue
                col_limpia = col.split(":")[-1].split("::")[0].strip()
                if col_limpia not in esquema[tabla]:
                    rel = ruta.relative_to(_RAIZ_NORMATIVO.parent)
                    errores.append(
                        f"{rel}:{nodo.lineno} -> {tabla}.{nodo.func.attr}({col_limpia!r})"
                    )

    assert not errores, "Columnas inexistentes en consultas:\n" + "\n".join(errores)


def test_todas_las_escrituras_literales_usan_columnas_reales() -> None:
    esquema = esquema_sql.cargar_esquema()
    errores: list[str] = []

    for ruta in sorted(_RAIZ_NORMATIVO.rglob("*.py")):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        for nodo in ast.walk(arbol):
            if not (
                isinstance(nodo, ast.Call)
                and isinstance(nodo.func, ast.Attribute)
                and nodo.func.attr in _METODOS_ESCRITURA
            ):
                continue
            tabla = _tabla_raiz(nodo.func.value)
            if tabla is None or tabla not in esquema:
                continue
            if not (nodo.args and isinstance(nodo.args[0], ast.Dict)):
                continue
            for clave in nodo.args[0].keys:
                if isinstance(clave, ast.Constant) and isinstance(clave.value, str):
                    if clave.value not in esquema[tabla]:
                        rel = ruta.relative_to(_RAIZ_NORMATIVO.parent)
                        errores.append(
                            f"{rel}:{nodo.lineno} -> {tabla}.{nodo.func.attr}({clave.value!r})"
                        )

    assert not errores, "Columnas inexistentes en escrituras:\n" + "\n".join(errores)
