"""Spike temporal T105: validación de Croma API (CREG e Imprenta Nacional) y respaldo Scrapling.

Uso:
    uv run python scripts/spike_t105_creg_croma.py
    uv run python scripts/spike_t105_creg_croma.py --solo-croma
    uv run python scripts/spike_t105_creg_croma.py --solo-scrapling
"""

from __future__ import annotations

import argparse
import re
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import httpx
from scrapling.fetchers import Fetcher

from normativo.config import cargar_configuracion

CROMA_BASE_URL = "https://api.croma.run"
USER_AGENT = "ControlNormativoViable/0.1 (+https://viableconsultores.com; spike-t105)"

CREG_ALEJANDRIA_URLS: tuple[tuple[str, str], ...] = (
    (
        "Resoluciones cronológicas",
        "https://gestornormativo.creg.gov.co/gestor/entorno/resoluciones_por_orden_cronologico.html",
    ),
    (
        "Proyectos de resolución cronológicos",
        "https://gestornormativo.creg.gov.co/gestor/entorno/proyectos_resolucion_por_orden_cronologico.html",
    ),
    (
        "Circulares cronológicas",
        "https://gestornormativo.creg.gov.co/gestor/entorno/circulares_por_orden_cronologico.html",
    ),
)

CREG_CIRCULARES_PORTAL_URL = (
    "Circulares CREG portal (loader.php)",
    "https://creg.gov.co/loader.php?lServicio=Documentos&lFuncion=infoCategoriaConsumo&tipo=CI",
)

ALEJANDRIA_MENU_EXCLUIR = (
    "index.htm",
    "resoluciones_por_orden_cronologico.html",
    "proyectos_resolucion_por_orden_cronologico.html",
    "circulares_por_orden_cronologico.html",
    "circulares.html",
)

CIRCULARES_OBJETIVO_C22 = set(range(363, 374))


@dataclass
class EstadoCreditos:
    """Rastrea el saldo previo de X-RateLimit-Remaining para calcular descuentos por llamada."""

    ultimo_remaining: int | None = None


def _parsear_entero(valor: str | None) -> int | None:
    if valor is None:
        return None
    try:
        return int(valor.strip())
    except ValueError:
        return None


def _imprimir_headers_croma(
    headers: httpx.Headers,
    estado: EstadoCreditos,
    etiqueta: str,
) -> None:
    limit = headers.get("X-RateLimit-Limit", "-")
    remaining_raw = headers.get("X-RateLimit-Remaining")
    reset = headers.get("X-RateLimit-Reset", "-")
    cache = headers.get("X-Cache", "-")

    remaining_int = _parsear_entero(remaining_raw)
    delta_txt = "n/a"
    if estado.ultimo_remaining is not None and remaining_int is not None:
        delta = estado.ultimo_remaining - remaining_int
        delta_txt = f"{delta} crédito(s)"
    if remaining_int is not None:
        estado.ultimo_remaining = remaining_int

    print(
        f"  [Créditos | {etiqueta}] "
        f"Limit={limit} | Remaining={remaining_raw or '-'} | "
        f"Reset={reset} | X-Cache={cache} | Descontado={delta_txt}"
    )


def post_croma(
    client: httpx.Client,
    path: str,
    payload: dict[str, Any],
    estado: EstadoCreditos,
    etiqueta: str,
) -> dict[str, Any] | None:
    """Ejecuta un POST contra Croma API, imprime cabeceras de cuota y maneja errores HTTP."""
    try:
        resp = client.post(path, json=payload)
    except httpx.HTTPError as exc:
        print(f"  [ERROR red] {path}: {exc}")
        return None

    _imprimir_headers_croma(resp.headers, estado, etiqueta)

    if resp.status_code == 401:
        print("  [ERROR 401] CROMA_API_KEY inválida o sin autorización.")
        return None
    if resp.status_code == 402:
        print("  [ERROR 402] Cuota de créditos Croma agotada; activar respaldo creg.py.")
        return None
    if resp.status_code == 429:
        print("  [ERROR 429] Límite de velocidad alcanzado en Croma API.")
        return None
    if resp.is_error:
        cuerpo = resp.text[:300].replace("\n", " ")
        print(f"  [ERROR HTTP {resp.status_code}] {path}: {cuerpo}")
        return None

    try:
        raw: Any = resp.json()
    except ValueError as exc:
        print(f"  [ERROR JSON] Respuesta no válida en {path}: {exc}")
        return None
    if isinstance(raw, dict) and isinstance(raw.get("data"), dict):
        return dict(raw["data"])
    if isinstance(raw, dict):
        return raw
    print(f"  [ERROR JSON] Estructura inesperada en {path}: {type(raw).__name__}")
    return None


def _extraer_numero_entero(numero_str: Any) -> int | None:
    if not isinstance(numero_str, str):
        return None
    match = re.search(r"\d+", numero_str)
    return int(match.group(0)) if match else None


def _imprimir_lista_actos(titulo: str, resultados: list[dict[str, Any]], limite: int) -> None:
    print(f"\n--- {titulo} (mostrando {min(len(resultados), limite)} de {len(resultados)}) ---")
    for idx, item in enumerate(resultados[:limite], start=1):
        titulo_acto = str(item.get("title") or "").strip().replace("\n", " ")
        if len(titulo_acto) > 95:
            titulo_acto = f"{titulo_acto[:92]}..."
        print(
            f"  {idx:>2}. num={item.get('number')!r} | issued={item.get('issued_at')} | "
            f"published={item.get('published_at')} | id={item.get('id')} | {titulo_acto}"
        )


def ejecutar_spike_croma_creg(
    client: httpx.Client,
    estado: EstadoCreditos,
) -> None:
    """Valida endpoints /co/creg/acts-search/v1 y /co/creg/act/v1 para 2026."""
    print("\n============================================================")
    print("PARTE A: Croma API — CREG (/co/creg/acts-search/v1 y /act/v1)")
    print("============================================================")

    circulares = post_croma(
        client,
        "/co/creg/acts-search/v1",
        {"kind": "circular", "year": 2026, "page": 1, "per_page": 20},
        estado,
        "CREG circulares 2026",
    )
    resultados_circ: list[dict[str, Any]] = []
    if circulares:
        resultados_circ = list(circulares.get("results") or [])
        print(
            f"  as_of={circulares.get('as_of')} | total={circulares.get('total')} | "
            f"recibidos={len(resultados_circ)}"
        )
        _imprimir_lista_actos("Últimas 15 circulares CREG 2026", resultados_circ, 15)
        numeros_encontrados = {
            n
            for item in resultados_circ
            if (n := _extraer_numero_entero(item.get("number"))) is not None
        }
        presentes_c22 = sorted(CIRCULARES_OBJETIVO_C22 & numeros_encontrados)
        faltantes_c22 = sorted(CIRCULARES_OBJETIVO_C22 - numeros_encontrados)
        print(
            f"\n  [Verificación C22 circulares 363–373] "
            f"Presentes={presentes_c22} | Faltantes en top-20={faltantes_c22}"
        )

    generales = post_croma(
        client,
        "/co/creg/acts-search/v1",
        {"kind": "resolution", "year": 2026, "page": 1, "per_page": 5},
        estado,
        "CREG resolution 2026",
    )
    resultados_gen: list[dict[str, Any]] = []
    if generales:
        resultados_gen = list(generales.get("results") or [])
        _imprimir_lista_actos("5 resoluciones generales (resolution) 2026", resultados_gen, 5)

    particulares = post_croma(
        client,
        "/co/creg/acts-search/v1",
        {"kind": "particular_resolution", "year": 2026, "page": 1, "per_page": 5},
        estado,
        "CREG particular_resolution 2026",
    )
    resultados_part: list[dict[str, Any]] = []
    if particulares:
        resultados_part = list(particulares.get("results") or [])
        _imprimir_lista_actos(
            "5 resoluciones particulares (particular_resolution) 2026",
            resultados_part,
            5,
        )

    proyectos = post_croma(
        client,
        "/co/creg/acts-search/v1",
        {"kind": "draft_resolution", "year": 2026, "page": 1, "per_page": 5},
        estado,
        "CREG draft_resolution 2026",
    )
    resultados_proy: list[dict[str, Any]] = []
    if proyectos:
        resultados_proy = list(proyectos.get("results") or [])
        _imprimir_lista_actos("5 proyectos (draft_resolution) 2026", resultados_proy, 5)

    candidato_id: str | None = None
    for lista in (resultados_gen, resultados_part, resultados_proy, resultados_circ):
        if lista and lista[0].get("id"):
            candidato_id = str(lista[0]["id"])
            break

    if not candidato_id:
        print("\n[AVISO] No se encontró ningún act_id de 2026 para consultar /co/creg/act/v1.")
        return

    print(f"\n--- Detalle de acto completo (/co/creg/act/v1): act_id={candidato_id} ---")
    detalle = post_croma(
        client,
        "/co/creg/act/v1",
        {"act_id": candidato_id},
        estado,
        f"CREG act/v1 {candidato_id}",
    )
    if not detalle:
        return

    act = detalle.get("act") or {}
    content = act.get("content") or {}
    texto = str(content.get("text") or "")
    amendments = act.get("amendments") or []
    documents = act.get("documents") or []
    tipos_docs = [
        f"{doc.get('format') or 'desconocido'} ({doc.get('name') or 'sin nombre'})"
        for doc in documents
        if isinstance(doc, dict)
    ]

    print(f"  found={detalle.get('found')} | as_of={detalle.get('as_of')}")
    print(f"  act.id={act.get('id')} | text_status={act.get('text_status')}")
    print(
        f"  len(content.text)={len(texto)} | total_length={content.get('total_length')} | "
        f"has_more={content.get('has_more')}"
    )
    print(f"  cantidad amendments[]={len(amendments)}")
    print(f"  tipos en documents[] ({len(tipos_docs)}): {tipos_docs}")
    print(
        f"  issued_at={act.get('issued_at')} | published_at={act.get('published_at')} | "
        f"gazette_date={act.get('gazette_date')}"
    )


def ejecutar_spike_croma_imprenta(
    client: httpx.Client,
    estado: EstadoCreditos,
) -> None:
    """Valida el endpoint de Diario Oficial de Imprenta Nacional en Croma API."""
    print("\n============================================================")
    print("PARTE B: Croma API — Imprenta Nacional (Diario Oficial)")
    print("============================================================")
    print(
        "  Documentación verificada (docs.usecroma.com/guides/colombia/imprenta.md):\n"
        "    - Endpoint Diario Oficial: POST /co/imprenta/diarios-search/v1 [Dataset: 1 crédito]\n"
        "    - Parámetros válidos: number, edition, published_from, published_to, page, per_page\n"
        "    - Hallazgo clave: NO soporta parámetro `query` de texto completo (solo lista "
        "ediciones del Diario Oficial; no filtra por entidad como CREG o MME).\n"
        "    - Para búsqueda `query` de texto completo existe "
        "POST /co/imprenta/gaceta-documents-search/v1 [Dataset: 1 crédito], "
        "exclusivo de Gaceta del Congreso."
    )

    resp = post_croma(
        client,
        "/co/imprenta/diarios-search/v1",
        {"published_from": "2026-10-01", "per_page": 5},
        estado,
        "Imprenta diarios-search/v1",
    )
    if resp:
        resultados = list(resp.get("results") or [])
        print(f"  Claves de payload (data): {sorted(resp.keys())}")
        print(
            f"  as_of={resp.get('as_of')} | total={resp.get('total')} | recibidos={len(resultados)}"
        )
        if resultados:
            primero = resultados[0]
            print(f"  Claves en results[0]: {sorted(primero.keys())}")
            print(f"  Primer ítem real results[0]: {primero}")

    print("\n--- Prueba Gaceta del Congreso (/co/imprenta/gaceta-documents-search/v1) ---")
    gaceta = post_croma(
        client,
        "/co/imprenta/gaceta-documents-search/v1",
        {"query": "energía eléctrica", "published_from": "2026-01-01", "per_page": 3},
        estado,
        "Imprenta gaceta-documents-search/v1",
    )
    if not gaceta:
        return

    resultados_gaceta = list(gaceta.get("results") or [])
    print(f"  Claves de payload (data): {sorted(gaceta.keys())}")
    print(
        f"  as_of={gaceta.get('as_of')} | total={gaceta.get('total')} | "
        f"recibidos={len(resultados_gaceta)}"
    )
    if resultados_gaceta:
        print(f"  Claves en results[0]: {sorted(resultados_gaceta[0].keys())}")
        for idx, item in enumerate(resultados_gaceta[:3], start=1):
            titulo_doc = str(item.get("title") or "").strip().replace("\n", " ")
            if len(titulo_doc) > 95:
                titulo_doc = f"{titulo_doc[:92]}..."
            print(
                f"    {idx}. id={item.get('id')} | chamber={item.get('chamber')} | "
                f"kind={item.get('kind')} | "
                f"bill={item.get('bill_number')}/{item.get('bill_year')} | "
                f"published={item.get('published_at')} | {titulo_doc}"
            )


def _es_enlace_alejandria_valido(href: str) -> bool:
    href_lower = href.lower()
    if not href_lower or href_lower.startswith("#") or href_lower.startswith("javascript:"):
        return False
    if any(excluido in href_lower for excluido in ALEJANDRIA_MENU_EXCLUIR):
        return False
    return "2026" in href_lower or ".htm" in href_lower


def _extraer_texto_anchor(anchor: Any) -> str:
    texto = " ".join(t.strip() for t in anchor.css("::text").getall() if t.strip())
    return texto or "(sin texto)"


def ejecutar_spike_scrapling_creg() -> None:
    """Valida respaldo HTML de CREG usando únicamente Fetcher simple (sin StealthyFetcher)."""
    print("\n============================================================")
    print("PARTE C: Scrapling — Respaldo CREG HTML (Fetcher simple)")
    print("============================================================")

    for idx, (nombre, url) in enumerate(CREG_ALEJANDRIA_URLS):
        if idx > 0:
            time.sleep(1.0)
        print(f"\n--- {nombre}: {url} ---")
        try:
            page = Fetcher.get(
                url,
                headers={"User-Agent": USER_AGENT},
                stealthy_headers=False,
                impersonate=None,
                timeout=30,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"  [ERROR Scrapling] No se pudo leer {url}: {exc}")
            continue

        print(f"  HTTP status: {page.status}")
        enlaces: list[tuple[str, str]] = []
        vistos: set[str] = set()
        for anchor in page.css("a"):
            href = (anchor.attrib.get("href") or "").strip()
            if not _es_enlace_alejandria_valido(href):
                continue
            destino = urljoin(url, href)
            if destino in vistos:
                continue
            vistos.add(destino)
            enlaces.append((_extraer_texto_anchor(anchor), destino))
            if len(enlaces) >= 5:
                break

        print(f"  Primeros {len(enlaces)} enlaces reales (filtro href 2026/.htm):")
        for n_enlace, (texto, destino) in enumerate(enlaces, start=1):
            print(f"    {n_enlace}. {texto} -> {destino}")

    time.sleep(1.0)
    nombre_portal, url_portal = CREG_CIRCULARES_PORTAL_URL
    print(f"\n--- {nombre_portal}: {url_portal} ---")
    try:
        portal = Fetcher.get(
            url_portal,
            headers={"User-Agent": USER_AGENT},
            stealthy_headers=False,
            impersonate=None,
            timeout=30,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"  [ERROR Scrapling] No se pudo leer {url_portal}: {exc}")
        return

    print(f"  HTTP status: {portal.status}")
    enlaces_portal: list[tuple[str, str]] = []
    vistos_portal: set[str] = set()
    for anchor in portal.css("a"):
        href = (anchor.attrib.get("href") or "").strip()
        if not href or href.startswith("#") or href.lower().startswith("javascript:"):
            continue
        texto = _extraer_texto_anchor(anchor)
        combinado = f"{texto} {href}".lower()
        if not any(
            clave in combinado
            for clave in ("circular", ".pdf", "id=", "documento", "descarga", "2026")
        ):
            continue
        destino = urljoin(url_portal, href)
        if destino in vistos_portal:
            continue
        vistos_portal.add(destino)
        enlaces_portal.append((texto, destino))
        if len(enlaces_portal) >= 5:
            break

    if enlaces_portal:
        print(f"  Primeros {len(enlaces_portal)} enlaces de circulares:")
        for n_enlace, (texto, destino) in enumerate(enlaces_portal, start=1):
            print(f"    {n_enlace}. {texto} -> {destino}")
        return

    textos_circulares: list[str] = []
    for nodo in portal.css("tr, li, p, div"):
        texto = " ".join(t.strip() for t in nodo.css("::text").getall() if t.strip())
        if "circular" in texto.lower() and 15 <= len(texto) <= 240:
            if texto not in textos_circulares:
                textos_circulares.append(texto)
            if len(textos_circulares) >= 5:
                break

    print(f"  Primeros {len(textos_circulares)} textos de circulares:")
    for n_texto, texto in enumerate(textos_circulares, start=1):
        print(f"    {n_texto}. {texto}")


def parsear_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Spike T105: validación de Croma API (CREG e Imprenta) y respaldo Scrapling."
    )
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--solo-croma",
        action="store_true",
        help="Ejecuta únicamente las pruebas de Croma API (Partes A y B).",
    )
    grupo.add_argument(
        "--solo-scrapling",
        action="store_true",
        help="Ejecuta únicamente el respaldo HTML con Scrapling Fetcher (Parte C).",
    )
    return parser.parse_args()


def main() -> int:
    args = parsear_argumentos()
    correr_croma = not args.solo_scrapling
    correr_scrapling = not args.solo_croma

    if correr_croma:
        cfg = cargar_configuracion()
        api_key = cfg.croma_api_key.get_secret_value().strip() if cfg.croma_api_key else ""
        if not api_key:
            print(
                "[AVISO] Falta CROMA_API_KEY en el entorno o en `.env`. "
                "Se omiten las Partes A y B (Croma API)."
            )
        else:
            estado = EstadoCreditos()
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            }
            with httpx.Client(
                base_url=CROMA_BASE_URL,
                headers=headers,
                timeout=30.0,
            ) as client:
                ejecutar_spike_croma_creg(client, estado)
                ejecutar_spike_croma_imprenta(client, estado)

    if correr_scrapling:
        ejecutar_spike_scrapling_creg()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
