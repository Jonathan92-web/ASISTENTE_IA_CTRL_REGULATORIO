"""CLI de trabajos programados y manuales del núcleo normativo."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import date

from normativo.pipeline.runner import ejecutar_ingesta


def _parsear_fecha(valor: str) -> date:
    try:
        return date.fromisoformat(valor)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Fecha inválida '{valor}'; usa el formato YYYY-MM-DD."
        ) from exc


def construir_parser() -> argparse.ArgumentParser:
    """Construye el parser CLI para `python -m normativo.jobs.cli`."""
    parser = argparse.ArgumentParser(
        prog="normativo.jobs.cli",
        description="CLI de ejecución del pipeline normativo.",
    )
    subparsers = parser.add_subparsers(dest="comando", required=True)

    ingesta_parser = subparsers.add_parser(
        "ingesta",
        help="Ejecuta la captura determinista de normativa desde fuentes oficiales.",
    )
    ingesta_parser.add_argument(
        "--desde",
        type=_parsear_fecha,
        default=None,
        help="Fecha inicial de captura en formato YYYY-MM-DD.",
    )
    ingesta_parser.add_argument(
        "--fuente",
        dest="grupo_fuente",
        default=None,
        help="Grupo o nombre de fuente a ejecutar (ej. creg, congreso).",
    )
    ingesta_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Ejecuta los scrapers sin escribir en base de datos.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Punto de entrada principal de la CLI."""
    parser = construir_parser()
    args = parser.parse_args(argv)

    if args.comando == "ingesta":
        resultado = ejecutar_ingesta(
            desde=args.desde,
            grupo_fuente=args.grupo_fuente,
            disparador="manual_boton",
            dry_run=bool(args.dry_run),
        )
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        errores = int(resultado.get("errores", 0))
        procesadas = int(resultado.get("fuentes_procesadas", 0))
        return 1 if errores > 0 and procesadas == errores else 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
