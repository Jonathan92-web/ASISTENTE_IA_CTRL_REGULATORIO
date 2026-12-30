"""Generador de exportación a Excel (.xlsx) construido desde cero con openpyxl (T063, T064)."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from io import BytesIO
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from normativo.config import Settings, cargar_configuracion
from normativo.db import limpiar_url

HOJAS_EXCEL: tuple[str, ...] = (
    "Todos",
    "Energía",
    "Gas",
    "Proyectos",
    "Actos Adm. Particulares",
    "Proyectos de Ley",
    "Hoja5",
)

HOJAS_FLUJO: tuple[tuple[str, str], ...] = (
    ("todos", "Todos"),
    ("energia", "Energía"),
    ("gas", "Gas"),
    ("proyectos", "Proyectos"),
    ("actos_particulares", "Actos Adm. Particulares"),
)

_MAPA_PESTANA_A_HOJA: dict[str, str] = dict(HOJAS_FLUJO)

_ACTIVIDADES_HIDROGENO_COMO_OTRO: frozenset[str] = frozenset(
    {"acondicionamiento", "almacenamiento", "restitucion"}
)

_RELACIONES_FUERTES: frozenset[str] = frozenset(
    {"modifica", "adiciona", "deroga", "subroga", "sustituye"}
)

# Etiquetas canónicas sincronizadas con specs/001-control-normativo/data-model.md §2
ETIQUETAS_SERVICIO: dict[str, str] = {
    "gas_general": "Gas Combustible (General)",
    "gas_natural": "Gas Combustible (Gas Natural)",
    "gas_natural_licuado": "Gas Combustible (Gas Natural Licuado)",
    "glp": "Gas Combustible (GLP)",
    "energia_general": "Energía Eléctrica (General)",
    "energia_convencional": "Energía Eléctrica (Convencional)",
    "energia_renovable": "Energía Eléctrica (Renovable)",
    "energia_zni": "Energía Eléctrica (ZNI)",
    "petroleo": "Petróleo",
    "combustibles_liquidos": "Combustibles Líquidos",
    "biocombustibles": "Biocombustibles",
    "hidrogeno": "Hidrógeno",
    "todos": "Todos",
}

ETIQUETAS_ACTIVIDAD: dict[str, str] = {
    "produccion": "Producción",
    "generacion": "Generación",
    "transporte": "Transporte",
    "transmision": "Transmisión",
    "distribucion": "Distribución",
    "comercializacion": "Comercialización",
    "varios": "Varios",
    "otro": "Otro",
}

ETIQUETAS_ENTIDAD: dict[str, str] = {
    "cr": "CR",
    "conpes": "CONPES",
    "sspd": "SSPD",
    "mme": "MME",
    "upme": "UPME",
    "creg": "CREG",
    "mhacienda": "MHacienda",
    "mads": "MADS",
    "anh": "ANH",
    "gestor_mercado": "Gestor del Mercado",
    "otro": "Otro",
}

ETIQUETAS_TIPO_NORMA: dict[str, str] = {
    "ley": "Ley",
    "decreto": "Decreto",
    "resolucion": "Resolución",
    "circular": "Circular",
    "d_conpes": "D. CONPES",
    "acuerdo": "Acuerdo",
    "informe": "Informe",
    "boletin": "Boletín",
    "auto": "Auto",
    "otro": "Otro",
}

ETIQUETAS_TIPO_DOCUMENTO: dict[str, str] = {
    "proyecto": "Proyecto",
    "definitivo": "Definitiva",
}

ETIQUETAS_EFECTO: dict[str, str] = {
    "modifica": "Modifica",
    "adiciona": "Adiciona",
    "deroga": "Deroga",
    "ninguno": "Ninguno",
}

ETIQUETAS_TIPO_RELACION: dict[str, str] = {
    "modifica": "Modifica",
    "adiciona": "Adiciona",
    "deroga": "Deroga",
    "subroga": "Subroga",
    "sustituye": "Sustituye",
    "referencia": "Referencia",
    "relacionado": "Relacionado",
}

ETIQUETAS_TIPO_LEY: dict[str, str] = {
    "acto_legislativo": "Acto Legislativo",
    "ley_estatutaria": "Ley Estatutaria",
    "ley_ordinaria": "Ley Ordinaria",
    "ley_organica": "Ley Orgánica",
}

ETIQUETAS_ESTADO_LEGISLATIVO: dict[str, str] = {
    "pend_ponente_1er_debate": "Pendiente ponente 1er debate",
    "pend_ponente_2do_debate": "Pendiente ponente 2do debate",
    "pend_ponente_3er_debate": "Pendiente ponente 3er debate",
    "pend_ponente_4to_debate": "Pendiente ponente 4to debate",
    "pend_1er_debate_camara": "Pendiente 1er debate Cámara",
    "pend_1er_debate_senado": "Pendiente 1er debate Senado",
    "pend_2do_debate_plenaria_camara": "Pendiente 2do debate Plenaria Cámara",
    "pend_2do_debate_plenaria_senado": "Pendiente 2do debate Plenaria Senado",
    "pend_3er_debate_camara": "Pendiente 3er debate Cámara",
    "pend_3er_debate_senado": "Pendiente 3er debate Senado",
    "pend_4to_debate_plenaria_camara": "Pendiente 4to debate Plenaria Cámara",
    "pend_4to_debate_plenaria_senado": "Pendiente 4to debate Plenaria Senado",
    "pend_1er_debate_ambas": "Pendiente 1er debate ambas cámaras",
    "pend_2do_debate_ambas": "Pendiente 2do debate ambas cámaras",
    "pend_sancion": "Pendiente sanción presidencial",
    "ley_sancionada": "Ley sancionada",
}

# Estilos institucionales
_FILL_ENCABEZADO = PatternFill(fill_type="solid", start_color="00293F", end_color="00293F")
_FONT_ENCABEZADO = Font(bold=True, color="FFFFFF", size=10)
_FILL_GRUPO = PatternFill(fill_type="solid", start_color="E3F0F8", end_color="E3F0F8")
_FONT_GRUPO = Font(bold=True, color="00293F", size=10)
_FONT_LINK = Font(color="0563C1", underline="single", size=10)
_FONT_CELDA = Font(color="1F2937", size=10)
_ALIGN_ENCABEZADO = Alignment(horizontal="center", vertical="center", wrap_text=True)
_ALIGN_CELDA = Alignment(horizontal="left", vertical="top", wrap_text=True)
_ALIGN_GRUPO = Alignment(horizontal="left", vertical="center", wrap_text=True)
_BORDE_FINO = Side(style="thin", color="D1D5DB")
_BORDER_CELDA = Border(left=_BORDE_FINO, right=_BORDE_FINO, top=_BORDE_FINO, bottom=_BORDE_FINO)

_COLUMNAS_BASE_FLUJO: tuple[str, ...] = (
    "Servicio",
    "Actividad",
    "Entidad Emisora",
    "Tipo de Norma",
    "Tipo de Documento",
    "Número",
    "Fecha de Emisión o Publicación",
    "Objeto",
    "Highlights",
    "Efectos",
    "Ubicación",
)

_COLUMNAS_PROYECTOS_LEY: tuple[str, ...] = (
    "Servicio",
    "Actividad",
    "Tema",
    "Nro. Cámara",
    "Nro. Senado",
    "Fecha de última actualización en el CR",
    "Tipo",
    "Objeto",
    "Highlights",
    "Estado",
    "Efectos",
    "Ubicación",
)

_ANCHO_COLUMNAS_FLUJO: dict[int, float] = {
    1: 24,  # Servicio
    2: 18,  # Actividad
    3: 18,  # Entidad Emisora
    4: 16,  # Tipo de Norma
    5: 16,  # Tipo de Documento
    6: 14,  # Número
    7: 18,  # Fecha de Emisión o Publicación
    8: 38,  # Objeto
    9: 66,  # Highlights
    10: 14,  # Efectos
    11: 40,  # Ubicación
    12: 34,  # Disposición afectada (opcional)
    13: 18,  # Tipo de relación (opcional)
}

_ANCHO_COLUMNAS_PL: dict[int, float] = {
    1: 24,  # Servicio
    2: 18,  # Actividad
    3: 24,  # Tema
    4: 14,  # Nro. Cámara
    5: 14,  # Nro. Senado
    6: 20,  # Fecha de última actualización en el CR
    7: 18,  # Tipo
    8: 38,  # Objeto
    9: 66,  # Highlights
    10: 28,  # Estado
    11: 14,  # Efectos
    12: 40,  # Ubicación
}

_SELECT_REGISTROS = (
    "documento_id,servicio,actividad,entidad_emisora,tipo_norma,tipo_documento,"
    "numero,fecha_emision,fecha_publicacion,corte_mes,objeto,highlights,"
    "highlights_raw,efecto,ubicacion_url,ubicacion_texto,pestana_destino"
)
_SELECT_DOCUMENTOS = "id,estado,origen_captura,archivo_nombre"
_SELECT_PROYECTOS_LEY = (
    "id,numero_camara,numero_senado,tipo_ley,tema,grupo_tematico,servicio,"
    "actividad,objeto,highlights,highlights_raw,corte_mes,estado,"
    "fecha_ultima_actualizacion_cr,efecto,ubicacion_url,ubicacion_texto,"
    "vigente,estado_revision"
)
_SELECT_RELACIONES = "origen_documento_id,tipo_relacion,destino_texto,revisada"


def _etiqueta(valor: Any, mapa: dict[str, str], *, default: str = "") -> str:
    if valor is None:
        return default
    clave = str(valor).strip().lower()
    if not clave:
        return default
    return mapa.get(clave, str(valor).strip())


def _etiqueta_actividad(valor: Any) -> str:
    if valor is None:
        return ""
    clave = str(valor).strip().lower()
    if clave in _ACTIVIDADES_HIDROGENO_COMO_OTRO:
        return "Otro"
    return _etiqueta(clave, ETIQUETAS_ACTIVIDAD)


def _formatear_fecha(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    return str(valor).strip()


def _formatear_highlights(highlights: Any, highlights_raw: str | None = None) -> str:
    """Formatea highlights como 'Etiqueta: texto' con saltos de línea reales y sub-viñetas."""
    if isinstance(highlights, dict):
        lineas: list[str] = []
        contexto = highlights.get("contexto")
        if isinstance(contexto, str) and contexto.strip():
            lineas.append(contexto.strip())
        ideas = highlights.get("ideas")
        if isinstance(ideas, list):
            for idea in ideas:
                if not isinstance(idea, dict):
                    continue
                texto = str(idea.get("texto") or "").strip()
                if not texto:
                    continue
                etiqueta = idea.get("etiqueta")
                etiqueta_limpia = str(etiqueta).strip().rstrip(":").strip() if etiqueta else ""
                if etiqueta_limpia:
                    lineas.append(f"{etiqueta_limpia}: {texto}")
                else:
                    lineas.append(texto)
                subs = idea.get("sub")
                if isinstance(subs, list):
                    for sub_item in subs:
                        sub_txt = str(sub_item or "").strip()
                        if sub_txt:
                            lineas.append(f"  - {sub_txt}")
        if lineas:
            return "\n".join(lineas)
    if isinstance(highlights_raw, str) and highlights_raw.strip():
        return highlights_raw.strip()
    return ""


def _etiqueta_ubicacion_registro(registro: dict[str, Any]) -> str:
    tipo_norma = _etiqueta(registro.get("tipo_norma"), ETIQUETAS_TIPO_NORMA).upper()
    numero = str(registro.get("numero") or "").strip()
    entidad = _etiqueta(registro.get("entidad_emisora"), ETIQUETAS_ENTIDAD)
    fecha_ref = _formatear_fecha(registro.get("fecha_publicacion") or registro.get("fecha_emision"))
    anio = fecha_ref[:4] if len(fecha_ref) >= 4 else ""

    partes: list[str] = []
    if tipo_norma:
        partes.append(tipo_norma)
    if numero and numero.upper() != "N/A":
        partes.append(f"No. {numero}")
    if anio:
        partes.append(f"de {anio}")
    if entidad:
        partes.append(entidad)
    return " ".join(partes) if partes else "Ver norma oficial"


def _etiqueta_ubicacion_proyecto_ley(pl: dict[str, Any]) -> str:
    camara = str(pl.get("numero_camara") or "").strip()
    senado = str(pl.get("numero_senado") or "").strip()
    partes: list[str] = ["Proyecto de Ley"]
    if camara and camara.upper() != "N/A":
        partes.append(f"Cámara {camara}")
    if senado and senado.upper() != "N/A":
        partes.append(f"Senado {senado}")
    return " ".join(partes)


def _escribir_ubicacion(
    ws: Worksheet,
    fila: int,
    columna: int,
    *,
    url_raw: Any,
    ubicacion_texto: Any,
    etiqueta_default: str,
    documento_id: str | None = None,
    origen_captura: str | None = None,
    archivo_nombre: str | None = None,
    app_base_url: str = "http://localhost:3000",
) -> None:
    celda = ws.cell(row=fila, column=columna)
    url_limpia = limpiar_url(str(url_raw)) if url_raw else None

    if url_limpia:
        celda.value = etiqueta_default
        celda.hyperlink = url_limpia
        celda.font = _FONT_LINK
    elif origen_captura == "documento_subido" and documento_id:
        base = app_base_url.rstrip("/")
        nombre_archivo = str(archivo_nombre or "documento").strip()
        celda.value = f"Archivo cargado — {nombre_archivo}"
        celda.hyperlink = f"{base}/documentos/{documento_id}"
        celda.font = _FONT_LINK
    elif ubicacion_texto and str(ubicacion_texto).strip():
        celda.value = str(ubicacion_texto).strip()
        celda.font = _FONT_CELDA
    else:
        celda.value = ""
        celda.font = _FONT_CELDA

    celda.alignment = _ALIGN_CELDA
    celda.border = _BORDER_CELDA


def _resumir_trazabilidad(relaciones: list[dict[str, Any]] | None) -> tuple[str, str]:
    """Devuelve (disposiciones_afectadas, tipo_relacion_predominante) solo fuertes confirmadas."""
    if not relaciones:
        return "", ""
    fuertes = [
        r
        for r in relaciones
        if r.get("revisada") is True
        and str(r.get("tipo_relacion") or "").strip().lower() in _RELACIONES_FUERTES
    ]
    if not fuertes:
        return "", ""

    destinos: list[str] = []
    vistos: set[str] = set()
    tipos: list[str] = []
    for rel in fuertes:
        destino = str(rel.get("destino_texto") or "").strip()
        if destino and destino not in vistos:
            vistos.add(destino)
            destinos.append(destino)
        tipo = str(rel.get("tipo_relacion") or "").strip().lower()
        if tipo:
            tipos.append(tipo)

    predominante = Counter(tipos).most_common(1)[0][0] if tipos else ""
    return "; ".join(destinos), _etiqueta(predominante, ETIQUETAS_TIPO_RELACION)


def _construir_hoja5(wb: openpyxl.Workbook) -> dict[str, str]:
    """Crea la hoja de listas desplegables 'Hoja5' y devuelve las fórmulas de rango."""
    ws = wb.create_sheet("Hoja5")
    ws.freeze_panes = "A2"

    listas: list[tuple[str, list[str]]] = [
        ("Servicio", list(ETIQUETAS_SERVICIO.values())),
        ("Actividad", list(ETIQUETAS_ACTIVIDAD.values())),
        ("Entidad Emisora", list(ETIQUETAS_ENTIDAD.values())),
        ("Tipo de Norma", list(ETIQUETAS_TIPO_NORMA.values())),
        ("Tipo de Documento", list(ETIQUETAS_TIPO_DOCUMENTO.values())),
        ("Efectos", list(ETIQUETAS_EFECTO.values())),
        ("Tipo Ley", list(ETIQUETAS_TIPO_LEY.values())),
        ("Estado Legislativo", list(ETIQUETAS_ESTADO_LEGISLATIVO.values())),
    ]

    formulas: dict[str, str] = {}
    for col_idx, (titulo, valores) in enumerate(listas, start=1):
        encabezado = ws.cell(row=1, column=col_idx, value=titulo)
        encabezado.fill = _FILL_ENCABEZADO
        encabezado.font = _FONT_ENCABEZADO
        encabezado.alignment = _ALIGN_ENCABEZADO
        encabezado.border = _BORDER_CELDA

        for row_idx, val in enumerate(valores, start=2):
            celda = ws.cell(row=row_idx, column=col_idx, value=val)
            celda.font = _FONT_CELDA
            celda.alignment = _ALIGN_CELDA
            celda.border = _BORDER_CELDA

        col_letra = get_column_letter(col_idx)
        ws.column_dimensions[col_letra].width = max(18, len(titulo) + 4)
        formulas[titulo] = f"'Hoja5'!${col_letra}$2:${col_letra}${len(valores) + 1}"

    return formulas


def _agregar_validacion_lista(
    ws: Worksheet,
    columna: str,
    formula: str,
    fila_fin: int,
) -> None:
    dv = DataValidation(type="list", formula1=formula, allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"{columna}2:{columna}{max(fila_fin, 200)}")


def _aplicar_encabezados(
    ws: Worksheet,
    encabezados: list[str],
    anchos: dict[int, float],
) -> None:
    for col_idx, texto in enumerate(encabezados, start=1):
        celda = ws.cell(row=1, column=col_idx, value=texto)
        celda.fill = _FILL_ENCABEZADO
        celda.font = _FONT_ENCABEZADO
        celda.alignment = _ALIGN_ENCABEZADO
        celda.border = _BORDER_CELDA
        if col_idx in anchos:
            ws.column_dimensions[get_column_letter(col_idx)].width = anchos[col_idx]
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"


def _es_registro_aprobado(registro: dict[str, Any]) -> bool:
    if "estado" not in registro or registro["estado"] is None:
        return True
    return str(registro["estado"]) == "aprobado"


def _es_proyecto_ley_aprobado(pl: dict[str, Any]) -> bool:
    vigente = pl.get("vigente", True)
    estado_rev = pl.get("estado_revision", "aprobado")
    return bool(vigente) and str(estado_rev) == "aprobado"


def _llenar_hoja_flujo(
    ws: Worksheet,
    *,
    clave_pestana: str,
    registros: list[dict[str, Any]],
    relaciones_por_doc: dict[str, list[dict[str, Any]]],
    formulas_hoja5: dict[str, str],
    app_base_url: str,
    incluir_trazabilidad: bool,
) -> None:
    encabezados = list(_COLUMNAS_BASE_FLUJO)
    if clave_pestana == "todos":
        encabezados[0] = "Servicio | Tema"
    if incluir_trazabilidad:
        encabezados.extend(["Disposición afectada", "Tipo de relación"])

    _aplicar_encabezados(ws, encabezados, _ANCHO_COLUMNAS_FLUJO)

    fila = 2
    for reg in registros:
        doc_id = str(reg.get("documento_id") or "")
        fecha_unica = _formatear_fecha(reg.get("fecha_publicacion") or reg.get("fecha_emision"))
        highlights_txt = _formatear_highlights(reg.get("highlights"), reg.get("highlights_raw"))

        valores = [
            _etiqueta(reg.get("servicio"), ETIQUETAS_SERVICIO),
            _etiqueta_actividad(reg.get("actividad")),
            _etiqueta(reg.get("entidad_emisora"), ETIQUETAS_ENTIDAD),
            _etiqueta(reg.get("tipo_norma"), ETIQUETAS_TIPO_NORMA),
            _etiqueta(reg.get("tipo_documento"), ETIQUETAS_TIPO_DOCUMENTO),
            str(reg.get("numero") or ""),
            fecha_unica,
            str(reg.get("objeto") or ""),
            highlights_txt,
            _etiqueta(reg.get("efecto"), ETIQUETAS_EFECTO),
        ]

        for col_idx, val in enumerate(valores, start=1):
            celda = ws.cell(row=fila, column=col_idx, value=val)
            celda.font = _FONT_CELDA
            celda.alignment = _ALIGN_CELDA
            celda.border = _BORDER_CELDA

        _escribir_ubicacion(
            ws,
            fila,
            11,
            url_raw=reg.get("ubicacion_url"),
            ubicacion_texto=reg.get("ubicacion_texto"),
            etiqueta_default=_etiqueta_ubicacion_registro(reg),
            documento_id=doc_id or None,
            origen_captura=str(reg.get("origen_captura") or "") or None,
            archivo_nombre=str(reg.get("archivo_nombre") or "") or None,
            app_base_url=app_base_url,
        )

        if incluir_trazabilidad:
            disposiciones, tipo_rel = _resumir_trazabilidad(relaciones_por_doc.get(doc_id))
            for col_idx, val in ((12, disposiciones), (13, tipo_rel)):
                celda = ws.cell(row=fila, column=col_idx, value=val)
                celda.font = _FONT_CELDA
                celda.alignment = _ALIGN_CELDA
                celda.border = _BORDER_CELDA

        fila += 1

    ultima_fila = max(fila - 1, 2)
    _agregar_validacion_lista(ws, "A", formulas_hoja5["Servicio"], ultima_fila)
    _agregar_validacion_lista(ws, "B", formulas_hoja5["Actividad"], ultima_fila)
    _agregar_validacion_lista(ws, "C", formulas_hoja5["Entidad Emisora"], ultima_fila)
    _agregar_validacion_lista(ws, "D", formulas_hoja5["Tipo de Norma"], ultima_fila)
    _agregar_validacion_lista(ws, "E", formulas_hoja5["Tipo de Documento"], ultima_fila)
    _agregar_validacion_lista(ws, "J", formulas_hoja5["Efectos"], ultima_fila)


def _llenar_hoja_proyectos_ley(
    ws: Worksheet,
    *,
    proyectos_ley: list[dict[str, Any]],
    formulas_hoja5: dict[str, str],
    app_base_url: str,
) -> None:
    _aplicar_encabezados(ws, list(_COLUMNAS_PROYECTOS_LEY), _ANCHO_COLUMNAS_PL)

    # Agrupar preservando el orden de aparición de cada grupo_tematico
    grupos: dict[str, list[dict[str, Any]]] = {}
    for pl in proyectos_ley:
        grupo = str(pl.get("grupo_tematico") or "").strip() or "Sin grupo temático"
        grupos.setdefault(grupo, []).append(pl)

    fila = 2
    for nombre_grupo, items in grupos.items():
        ws.merge_cells(
            start_row=fila,
            start_column=1,
            end_row=fila,
            end_column=len(_COLUMNAS_PROYECTOS_LEY),
        )
        celda_grupo = ws.cell(row=fila, column=1, value=nombre_grupo)
        celda_grupo.fill = _FILL_GRUPO
        celda_grupo.font = _FONT_GRUPO
        celda_grupo.alignment = _ALIGN_GRUPO
        celda_grupo.border = _BORDER_CELDA
        for col_idx in range(2, len(_COLUMNAS_PROYECTOS_LEY) + 1):
            c = ws.cell(row=fila, column=col_idx)
            c.fill = _FILL_GRUPO
            c.border = _BORDER_CELDA
        ws.row_dimensions[fila].height = 22
        fila += 1

        for pl in items:
            highlights_txt = _formatear_highlights(pl.get("highlights"), pl.get("highlights_raw"))
            valores = [
                _etiqueta(pl.get("servicio"), ETIQUETAS_SERVICIO),
                _etiqueta_actividad(pl.get("actividad")),
                str(pl.get("tema") or ""),
                str(pl.get("numero_camara") or "N/A"),
                str(pl.get("numero_senado") or "N/A"),
                _formatear_fecha(pl.get("fecha_ultima_actualizacion_cr")),
                _etiqueta(pl.get("tipo_ley"), ETIQUETAS_TIPO_LEY),
                str(pl.get("objeto") or ""),
                highlights_txt,
                _etiqueta(pl.get("estado"), ETIQUETAS_ESTADO_LEGISLATIVO),
                _etiqueta(pl.get("efecto"), ETIQUETAS_EFECTO),
            ]
            for col_idx, val in enumerate(valores, start=1):
                celda = ws.cell(row=fila, column=col_idx, value=val)
                celda.font = _FONT_CELDA
                celda.alignment = _ALIGN_CELDA
                celda.border = _BORDER_CELDA

            _escribir_ubicacion(
                ws,
                fila,
                12,
                url_raw=pl.get("ubicacion_url"),
                ubicacion_texto=pl.get("ubicacion_texto"),
                etiqueta_default=_etiqueta_ubicacion_proyecto_ley(pl),
                app_base_url=app_base_url,
            )
            fila += 1

    ultima_fila = max(fila - 1, 2)
    _agregar_validacion_lista(ws, "A", formulas_hoja5["Servicio"], ultima_fila)
    _agregar_validacion_lista(ws, "B", formulas_hoja5["Actividad"], ultima_fila)
    _agregar_validacion_lista(ws, "G", formulas_hoja5["Tipo Ley"], ultima_fila)
    _agregar_validacion_lista(ws, "J", formulas_hoja5["Estado Legislativo"], ultima_fila)
    _agregar_validacion_lista(ws, "K", formulas_hoja5["Efectos"], ultima_fila)


def construir_excel_bytes(
    registros_aprobados: list[dict[str, Any]],
    proyectos_ley_aprobados: list[dict[str, Any]],
    relaciones_por_doc: dict[str, list[dict[str, Any]]] | None = None,
    *,
    app_base_url: str = "http://localhost:3000",
    incluir_trazabilidad: bool = False,
) -> bytes:
    """Construye el archivo Excel (.xlsx) desde cero con las 7 hojas requeridas."""
    relaciones = relaciones_por_doc or {}
    registros_validos = [r for r in registros_aprobados if _es_registro_aprobado(r)]
    proyectos_validos = [pl for pl in proyectos_ley_aprobados if _es_proyecto_ley_aprobado(pl)]

    por_pestana: dict[str, list[dict[str, Any]]] = {clave: [] for clave, _ in HOJAS_FLUJO}
    for reg in registros_validos:
        pestana = str(reg.get("pestana_destino") or "").strip().lower()
        if pestana in por_pestana:
            por_pestana[pestana].append(reg)

    wb = openpyxl.Workbook()
    # Remover hoja por defecto solo después de crear las 7 hojas en orden exacto
    hoja_defecto = wb.active

    hojas_flujo_ws: list[tuple[str, Worksheet]] = []
    for clave, titulo in HOJAS_FLUJO:
        ws = wb.create_sheet(titulo)
        hojas_flujo_ws.append((clave, ws))
    ws_pl = wb.create_sheet("Proyectos de Ley")
    formulas_hoja5 = _construir_hoja5(wb)

    if hoja_defecto is not None:
        wb.remove(hoja_defecto)

    for clave, ws in hojas_flujo_ws:
        _llenar_hoja_flujo(
            ws,
            clave_pestana=clave,
            registros=por_pestana[clave],
            relaciones_por_doc=relaciones,
            formulas_hoja5=formulas_hoja5,
            app_base_url=app_base_url,
            incluir_trazabilidad=incluir_trazabilidad,
        )

    _llenar_hoja_proyectos_ley(
        ws_pl,
        proyectos_ley=proyectos_validos,
        formulas_hoja5=formulas_hoja5,
        app_base_url=app_base_url,
    )

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _cargar_registros_con_documentos(
    sb_user: Any,
    *,
    corte_desde: str | None = None,
    corte_hasta: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Carga registros del periodo enriquecidos con `documentos` y cuenta pendientes."""
    consulta = sb_user.table("registros").select(_SELECT_REGISTROS)
    if corte_desde:
        consulta = consulta.gte("corte_mes", corte_desde)
    if corte_hasta:
        consulta = consulta.lte("corte_mes", corte_hasta)
    resp = consulta.order("fecha_publicacion", desc=True).execute()
    registros = list(resp.data or [])

    doc_ids = [str(r["documento_id"]) for r in registros if r.get("documento_id")]
    if not doc_ids:
        return [], 0

    docs_resp = (
        sb_user.table("documentos")
        .select(_SELECT_DOCUMENTOS)
        .in_("id", doc_ids)
        .execute()
    )
    docs_por_id = {str(d["id"]): d for d in (docs_resp.data or []) if d.get("id")}

    aprobados: list[dict[str, Any]] = []
    pendientes = 0
    for reg in registros:
        doc_id = str(reg.get("documento_id") or "")
        doc = docs_por_id.get(doc_id)
        if not doc:
            continue
        estado = str(doc.get("estado") or "")
        if estado == "aprobado":
            aprobados.append(
                {
                    **reg,
                    "estado": estado,
                    "origen_captura": doc.get("origen_captura"),
                    "archivo_nombre": doc.get("archivo_nombre"),
                }
            )
        elif estado == "pendiente_revision":
            pendientes += 1

    return aprobados, pendientes


def _cargar_proyectos_ley_vigentes(sb_user: Any) -> tuple[list[dict[str, Any]], int]:
    """Carga proyectos de ley vigentes aprobados y cuenta los pendientes de revisión."""
    resp = (
        sb_user.table("proyectos_ley")
        .select(_SELECT_PROYECTOS_LEY)
        .eq("vigente", True)
        .order("grupo_tematico", desc=False)
        .execute()
    )
    filas = list(resp.data or [])
    aprobados: list[dict[str, Any]] = []
    pendientes = 0
    for pl in filas:
        estado_rev = str(pl.get("estado_revision") or "")
        if estado_rev == "aprobado":
            aprobados.append(pl)
        elif estado_rev == "pendiente_revision":
            pendientes += 1
    return aprobados, pendientes


def _cargar_relaciones_por_documento(
    sb_user: Any,
    doc_ids: list[str],
) -> dict[str, list[dict[str, Any]]]:
    if not doc_ids:
        return {}
    resp = (
        sb_user.table("relaciones_normativas")
        .select(_SELECT_RELACIONES)
        .in_("origen_documento_id", doc_ids)
        .execute()
    )
    por_doc: dict[str, list[dict[str, Any]]] = {}
    for rel in resp.data or []:
        origen = str(rel.get("origen_documento_id") or "")
        if origen:
            por_doc.setdefault(origen, []).append(rel)
    return por_doc


def _armar_resumen(
    registros_aprobados: list[dict[str, Any]],
    proyectos_aprobados: list[dict[str, Any]],
    pendientes_revision: int,
) -> dict[str, Any]:
    por_hoja: dict[str, int] = {titulo: 0 for _, titulo in HOJAS_FLUJO}
    for reg in registros_aprobados:
        pestana = str(reg.get("pestana_destino") or "").strip().lower()
        titulo = _MAPA_PESTANA_A_HOJA.get(pestana)
        if titulo is not None:
            por_hoja[titulo] += 1
    por_hoja["Proyectos de Ley"] = len(proyectos_aprobados)
    return {
        "por_hoja": por_hoja,
        "total_aprobados": sum(por_hoja.values()),
        "pendientes_revision": pendientes_revision,
    }


def obtener_resumen_exportacion_excel(
    sb_user: Any,
    corte_desde: str | None = None,
    corte_hasta: str | None = None,
) -> dict[str, Any]:
    """Calcula el conteo de aprobados por las 6 hojas y los pendientes en el periodo."""
    reg_aprobados, pend_docs = _cargar_registros_con_documentos(
        sb_user,
        corte_desde=corte_desde,
        corte_hasta=corte_hasta,
    )
    pl_aprobados, pend_pl = _cargar_proyectos_ley_vigentes(sb_user)
    return _armar_resumen(reg_aprobados, pl_aprobados, pend_docs + pend_pl)


def _nombre_archivo_excel(corte_desde: str | None, corte_hasta: str | None) -> str:
    if corte_desde and corte_hasta and corte_desde != corte_hasta:
        etiqueta = f"{corte_desde}_a_{corte_hasta}"
    elif corte_desde:
        etiqueta = corte_desde
    elif corte_hasta:
        etiqueta = corte_hasta
    else:
        etiqueta = "historico"
    return f"control_normativo_{etiqueta}.xlsx"


def exportar_excel_periodo(
    sb_user: Any,
    *,
    corte_desde: str | None = None,
    corte_hasta: str | None = None,
    incluir_trazabilidad: bool = False,
    settings: Settings | None = None,
) -> tuple[bytes, str, dict[str, Any]]:
    """Exporta registros aprobados del periodo y proyectos de ley vigentes a Excel."""
    cfg = settings or cargar_configuracion()
    reg_aprobados, pend_docs = _cargar_registros_con_documentos(
        sb_user,
        corte_desde=corte_desde,
        corte_hasta=corte_hasta,
    )
    pl_aprobados, pend_pl = _cargar_proyectos_ley_vigentes(sb_user)

    relaciones_por_doc: dict[str, list[dict[str, Any]]] = {}
    if incluir_trazabilidad and reg_aprobados:
        doc_ids = [str(r["documento_id"]) for r in reg_aprobados if r.get("documento_id")]
        relaciones_por_doc = _cargar_relaciones_por_documento(sb_user, doc_ids)

    contenido = construir_excel_bytes(
        reg_aprobados,
        pl_aprobados,
        relaciones_por_doc=relaciones_por_doc,
        app_base_url=cfg.app_base_url,
        incluir_trazabilidad=incluir_trazabilidad,
    )
    nombre_archivo = _nombre_archivo_excel(corte_desde, corte_hasta)
    resumen = _armar_resumen(reg_aprobados, pl_aprobados, pend_docs + pend_pl)
    return contenido, nombre_archivo, resumen
