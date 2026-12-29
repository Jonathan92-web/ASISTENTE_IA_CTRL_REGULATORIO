"""Extracción, fusión y persistencia de trazabilidad normativa sin alucinaciones (T107)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from normativo.ia.esquemas import RelacionExtraida, TipoRelacion

_NORMA_REF_RE = re.compile(
    r"\b(?P<tipo>resoluci[oó]n|decreto|ley|circular|acuerdo|auto)"
    r"(?:\s+(?:creg|mme|upme|sspd|mhacienda|mads|anh|reglamentari[ao]|legislativo|ley))*"
    r"(?:\s+(?:no\.?|nro\.?|n[°º]\.?|n[uú]mero))?"
    r"\s+(?P<numero>\d[\d\s\-./]*\d|\d)"
    r"\s+de\s+(?P<anio>\d{4})\b",
    re.IGNORECASE,
)

_VERBOS_RELACION: tuple[tuple[TipoRelacion, re.Pattern[str]], ...] = (
    (
        TipoRelacion.modifica,
        re.compile(r"\bmodif[ií](?:ca|case|car|caci[oó]n|quese|quen|cado)\b", re.IGNORECASE),
    ),
    (
        TipoRelacion.adiciona,
        re.compile(r"\badicion(?:a|ase|ar|e|ese|ado|aci[oó]n)\b", re.IGNORECASE),
    ),
    (
        TipoRelacion.deroga,
        re.compile(r"\bderog(?:a|ase|ar|ue|uese|ado|atoria|aci[oó]n)\b", re.IGNORECASE),
    ),
    (
        TipoRelacion.subroga,
        re.compile(r"\bsubrog(?:a|ase|ar|ue|uese|ado|aci[oó]n)\b", re.IGNORECASE),
    ),
    (
        TipoRelacion.sustituye,
        re.compile(r"\bsustituy(?:e|ese|a|ase|endo|ó)|sustituir\b", re.IGNORECASE),
    ),
    (
        TipoRelacion.referencia,
        re.compile(
            r"\b(?:en\s+referencia\s+a(?:l)?|hace\s+referencia\s+a(?:l)?|referencia\s+a(?:l)?|"
            r"se\s+refiere\s+a(?:l)?|remite\s+a(?:l)?)\b",
            re.IGNORECASE,
        ),
    ),
)

_MAPA_TIPO_CROMA: dict[str, TipoRelacion] = {
    "modifies": TipoRelacion.modifica,
    "modify": TipoRelacion.modifica,
    "modifica": TipoRelacion.modifica,
    "amended": TipoRelacion.modifica,
    "adds": TipoRelacion.adiciona,
    "add": TipoRelacion.adiciona,
    "adiciona": TipoRelacion.adiciona,
    "repeals": TipoRelacion.deroga,
    "repeal": TipoRelacion.deroga,
    "deroga": TipoRelacion.deroga,
    "subrogates": TipoRelacion.subroga,
    "subrogate": TipoRelacion.subroga,
    "subroga": TipoRelacion.subroga,
    "replaces": TipoRelacion.sustituye,
    "replace": TipoRelacion.sustituye,
    "sustituye": TipoRelacion.sustituye,
    "references": TipoRelacion.referencia,
    "reference": TipoRelacion.referencia,
    "referencia": TipoRelacion.referencia,
    "related": TipoRelacion.relacionado,
    "relacionado": TipoRelacion.relacionado,
}

_EFECTOS_FUERTES = {"modifica", "adiciona", "deroga"}
_RELACIONES_FUERTES = {
    TipoRelacion.modifica,
    TipoRelacion.adiciona,
    TipoRelacion.deroga,
    TipoRelacion.subroga,
    TipoRelacion.sustituye,
}
_ORACION_SPLIT_RE = re.compile(r"[^.!?\n]+[.!?]?")

CAMPOS_FUENTE_VALIDOS: tuple[str, ...] = (
    "Objeto",
    "Highlights",
    "Texto_Completo",
    "Croma_Amendments",
    "Manual",
)


def normalizar_campo_fuente(valor: str | None) -> str:
    """Estandariza `campo_fuente` a los 5 valores oficiales de `data-model.md`."""
    clave = _sin_tildes(str(valor or "")).strip().lower()
    if clave in {"objeto", "epigrafe", "titulo", "titulo_oficial"}:
        return "Objeto"
    if clave in {"highlights", "highlight", "resumen"}:
        return "Highlights"
    if clave in {"croma_amendments", "croma", "amendments"}:
        return "Croma_Amendments"
    if clave == "manual":
        return "Manual"
    return "Texto_Completo"


def _sin_tildes(texto: str) -> str:
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c))


def normalizar_destino_clave(texto: str) -> str | None:
    """Normaliza una referencia normativa a `tipo-numero-anio` (ej. `decreto-1076-2015`)."""
    if not texto or not texto.strip():
        return None
    coincidencia = _NORMA_REF_RE.search(texto)
    if not coincidencia:
        return None
    tipo = _sin_tildes(coincidencia.group("tipo")).lower()
    numero = re.sub(r"[\s\-./]+", "", coincidencia.group("numero"))
    anio = coincidencia.group("anio")
    if not numero:
        return None
    return f"{tipo}-{numero}-{anio}"


def _parsear_destino_clave(clave: str) -> tuple[str, str, int] | None:
    partes = clave.split("-")
    if len(partes) != 3:
        return None
    tipo, numero, anio_str = partes
    if not anio_str.isdigit():
        return None
    return tipo, numero, int(anio_str)


def extraer_relaciones_croma(pistas: dict[str, Any]) -> list[RelacionExtraida]:
    """Convierte `pistas['amendments']` de Croma en relaciones verificadas con evidencia."""
    if not isinstance(pistas, dict):
        return []
    amendments = pistas.get("amendments")
    if not isinstance(amendments, list):
        return []

    relaciones: list[RelacionExtraida] = []
    for item in amendments:
        if not isinstance(item, dict):
            continue
        evidencia = str(item.get("evidence") or item.get("evidencia") or "").strip()
        if not evidencia:
            continue
        destino_texto = str(
            item.get("target") or item.get("destino") or item.get("norma") or ""
        ).strip()
        if not destino_texto:
            continue
        tipo_raw = _sin_tildes(str(item.get("type") or item.get("tipo") or "")).strip().lower()
        tipo_relacion = _MAPA_TIPO_CROMA.get(tipo_raw, TipoRelacion.relacionado)
        detalle_raw = item.get("detail") or item.get("detalle")
        detalle = (
            str(detalle_raw).strip()
            if detalle_raw is not None and str(detalle_raw).strip()
            else None
        )

        relaciones.append(
            RelacionExtraida(
                tipo_relacion=tipo_relacion,
                destino_texto=destino_texto,
                destino_clave=normalizar_destino_clave(destino_texto),
                detalle=detalle,
                campo_fuente="Croma_Amendments",
                evidencia=evidencia,
            )
        )
    return relaciones


def detectar_relaciones_regex(
    texto: str,
    *,
    campo_fuente: str = "Highlights",
) -> list[RelacionExtraida]:
    """Detecta relaciones normativas explícitas en texto libre conservando cita literal."""
    if not texto or not texto.strip():
        return []

    campo_norm = normalizar_campo_fuente(campo_fuente)
    relaciones: list[RelacionExtraida] = []
    vistas: set[tuple[TipoRelacion, str]] = set()

    for match_oracion in _ORACION_SPLIT_RE.finditer(texto):
        oracion = match_oracion.group(0).strip()
        if not oracion:
            continue

        referencias = list(_NORMA_REF_RE.finditer(oracion))
        if not referencias:
            continue

        for tipo_relacion, patron_verbo in _VERBOS_RELACION:
            verbo_match = patron_verbo.search(oracion)
            if not verbo_match:
                continue
            for ref in referencias:
                if ref.start() < verbo_match.start():
                    continue
                destino_texto = ref.group(0).strip()
                destino_clave = normalizar_destino_clave(destino_texto)
                clave_dedupe = (tipo_relacion, destino_clave or destino_texto.lower())
                if clave_dedupe in vistas:
                    continue
                vistas.add(clave_dedupe)
                relaciones.append(
                    RelacionExtraida(
                        tipo_relacion=tipo_relacion,
                        destino_texto=destino_texto,
                        destino_clave=destino_clave,
                        campo_fuente=campo_norm,
                        evidencia=oracion,
                    )
                )

    return relaciones


def fusionar_relaciones(
    croma: list[RelacionExtraida],
    ia: list[RelacionExtraida],
    regex: list[RelacionExtraida],
) -> list[RelacionExtraida]:
    """Deduplica por `destino_clave` priorizando Croma > IA > Regex sin evidencia vacía."""
    resultado: dict[str, RelacionExtraida] = {}
    for grupo in (croma, ia, regex):
        for rel in grupo:
            evidencia = (getattr(rel, "evidencia", "") or "").strip()
            destino_texto = (getattr(rel, "destino_texto", "") or "").strip()
            if not evidencia or not destino_texto:
                continue
            clave_destino = (
                rel.destino_clave
                or normalizar_destino_clave(destino_texto)
                or destino_texto.lower()
            )
            if clave_destino not in resultado:
                campo_norm = normalizar_campo_fuente(rel.campo_fuente)
                if rel.campo_fuente != campo_norm:
                    rel = rel.model_copy(update={"campo_fuente": campo_norm})
                resultado[clave_destino] = rel
    return list(resultado.values())


def es_pendiente_de_documentar(efecto: str, relaciones: list[RelacionExtraida]) -> bool:
    """Indica si un efecto normativo fuerte carece de relación fuerte documentada."""
    efecto_norm = (efecto or "").strip().lower()
    if efecto_norm not in _EFECTOS_FUERTES:
        return False
    return not any(rel.tipo_relacion in _RELACIONES_FUERTES for rel in relaciones)


def resolver_destinos_internos(
    sb_client: Any,
    relaciones: list[RelacionExtraida],
) -> dict[str, tuple[str | None, str | None]]:
    """Resuelve en lote (sin N+1) `destino_documento_id` para claves existentes en BD."""
    claves_parseadas: dict[str, tuple[str, str, int]] = {}
    numeros: set[str] = set()

    for rel in relaciones:
        clave = rel.destino_clave
        if not clave or clave in claves_parseadas:
            continue
        parsed = _parsear_destino_clave(clave)
        if parsed is not None:
            claves_parseadas[clave] = parsed
            numeros.add(parsed[1])

    if not numeros:
        return {}

    respuesta = (
        sb_client.table("documentos")
        .select("id, tipo_norma, numero_norm, fecha_emision, fecha_publicacion, clave_dedupe")
        .in_("numero_norm", sorted(numeros))
        .execute()
    )
    indice_docs: dict[tuple[str, str, int], str] = {}
    for fila in respuesta.data or []:
        tipo_doc = str(fila.get("tipo_norma") or "").strip().lower()
        numero_doc = str(fila.get("numero_norm") or "").strip().lower()
        anio_val: int | None = None
        anio_raw = fila.get("anio")
        if anio_raw is not None and str(anio_raw).isdigit():
            anio_val = int(anio_raw)
        else:
            for campo_fecha in ("fecha_emision", "fecha_publicacion"):
                valor_fecha = fila.get(campo_fecha)
                if isinstance(valor_fecha, str) and len(valor_fecha) >= 4:
                    prefijo = valor_fecha[:4]
                    if prefijo.isdigit():
                        anio_val = int(prefijo)
                        break
            if anio_val is None:
                clave_dedupe = fila.get("clave_dedupe")
                if isinstance(clave_dedupe, str):
                    partes_dedupe = clave_dedupe.split("|")
                    if len(partes_dedupe) >= 3 and partes_dedupe[2].isdigit():
                        anio_val = int(partes_dedupe[2])
        doc_id = fila.get("id")
        if tipo_doc and numero_doc and anio_val is not None and doc_id is not None:
            indice_docs[(tipo_doc, numero_doc, anio_val)] = str(doc_id)

    resueltos: dict[str, tuple[str | None, str | None]] = {}
    for clave, tripla in claves_parseadas.items():
        if tripla in indice_docs:
            resueltos[clave] = (indice_docs[tripla], None)
    return resueltos


def persistir_relaciones_normativas(
    sb_client: Any,
    *,
    origen_documento_id: str | None = None,
    origen_proyecto_ley_id: str | None = None,
    relaciones: list[RelacionExtraida],
) -> list[dict[str, Any]]:
    """Persiste relaciones automáticas sin borrar ni sobrescribir filas ya revisadas."""
    doc_id = (origen_documento_id or "").strip() or None
    pl_id = (origen_proyecto_ley_id or "").strip() or None
    if (doc_id is None) == (pl_id is None):
        raise ValueError(
            "Debe indicar exactamente uno de origen_documento_id o origen_proyecto_ley_id."
        )

    campo_origen = "origen_documento_id" if doc_id is not None else "origen_proyecto_ley_id"
    valor_origen = doc_id if doc_id is not None else pl_id

    existentes_resp = (
        sb_client.table("relaciones_normativas")
        .select("id, tipo_relacion, destino_clave, revisada")
        .eq(campo_origen, valor_origen)
        .execute()
    )
    claves_revisadas: set[str] = {
        str(
            fila.get("destino_clave")
            or normalizar_destino_clave(str(fila.get("destino_texto") or ""))
            or ""
        ).lower()
        for fila in (existentes_resp.data or [])
        if fila.get("revisada") is True
    }
    claves_revisadas.discard("")

    sb_client.table("relaciones_normativas").delete().eq(campo_origen, valor_origen).eq(
        "revisada", False
    ).execute()

    filtradas: list[RelacionExtraida] = []
    vistas_destino: set[str] = set()
    for rel in relaciones:
        if not (getattr(rel, "evidencia", "") or "").strip():
            continue
        clave_dest = (
            rel.destino_clave
            or normalizar_destino_clave(rel.destino_texto)
            or rel.destino_texto.strip().lower()
        ).lower()
        if clave_dest in claves_revisadas or clave_dest in vistas_destino:
            continue
        vistas_destino.add(clave_dest)
        filtradas.append(rel)
    if not filtradas:
        return []

    destinos = resolver_destinos_internos(sb_client, filtradas)
    payload: list[dict[str, Any]] = []
    for rel in filtradas:
        destino_doc_id, destino_pl_id = destinos.get(rel.destino_clave or "", (None, None))
        payload.append(
            {
                campo_origen: valor_origen,
                "tipo_relacion": rel.tipo_relacion.value,
                "destino_texto": rel.destino_texto,
                "destino_clave": rel.destino_clave,
                "destino_documento_id": destino_doc_id,
                "destino_proyecto_ley_id": destino_pl_id,
                "detalle": rel.detalle,
                "campo_fuente": normalizar_campo_fuente(rel.campo_fuente),
                "evidencia": rel.evidencia,
                "detectada_auto": True,
                "revisada": False,
            }
        )

    insertado = sb_client.table("relaciones_normativas").insert(payload).execute()
    return list(insertado.data or [])
