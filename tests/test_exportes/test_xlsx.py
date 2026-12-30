"""Pruebas unitarias para la exportación a Excel (.xlsx) (T063, T064)."""

from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace
from typing import Any

import openpyxl

from normativo.config import Settings
from normativo.exportes.xlsx import (
    HOJAS_EXCEL,
    construir_excel_bytes,
    exportar_excel_periodo,
    obtener_resumen_exportacion_excel,
)


class _FakeQuery:
    """Query builder mínimo en memoria compatible con supabase-py para tests."""

    def __init__(self, tabla: str, datos: dict[str, list[dict[str, Any]]]) -> None:
        self._tabla = tabla
        self._datos = datos
        self._filtros: list[tuple[str, str, Any]] = []
        self._orden: tuple[str, bool] | None = None

    def select(self, _cols: str = "*") -> _FakeQuery:
        return self

    def eq(self, col: str, val: Any) -> _FakeQuery:
        self._filtros.append(("eq", col, val))
        return self

    def in_(self, col: str, vals: list[Any]) -> _FakeQuery:
        self._filtros.append(("in", col, set(vals)))
        return self

    def gte(self, col: str, val: Any) -> _FakeQuery:
        self._filtros.append(("gte", col, val))
        return self

    def lte(self, col: str, val: Any) -> _FakeQuery:
        self._filtros.append(("lte", col, val))
        return self

    def order(self, col: str, *, desc: bool = False) -> _FakeQuery:
        self._orden = (col, desc)
        return self

    def execute(self) -> SimpleNamespace:
        filas = [dict(f) for f in self._datos.get(self._tabla, [])]
        for op, col, val in self._filtros:
            if op == "eq":
                filas = [f for f in filas if f.get(col) == val]
            elif op == "in":
                filas = [f for f in filas if f.get(col) in val]
            elif op == "gte":
                filas = [
                    f
                    for f in filas
                    if f.get(col) is not None and str(f.get(col)) >= str(val)
                ]
            elif op == "lte":
                filas = [
                    f
                    for f in filas
                    if f.get(col) is not None and str(f.get(col)) <= str(val)
                ]
        if self._orden is not None:
            col, desc = self._orden
            filas.sort(key=lambda f: str(f.get(col) or ""), reverse=desc)
        return SimpleNamespace(data=filas)


class _FakeSupabase:
    def __init__(self, datos: dict[str, list[dict[str, Any]]]) -> None:
        self._datos = datos

    def table(self, nombre: str) -> _FakeQuery:
        return _FakeQuery(nombre, self._datos)


def _registro_base(
    documento_id: str,
    *,
    pestana_destino: str = "gas",
    servicio: str = "gas_natural",
    actividad: str = "transporte",
    entidad_emisora: str = "creg",
    tipo_norma: str = "resolucion",
    tipo_documento: str = "definitivo",
    numero: str = "101 001",
    fecha_emision: str | None = "2026-12-01",
    fecha_publicacion: str | None = "2026-12-05",
    corte_mes: str = "2026-12",
    objeto: str = "Establecer reglas de transporte.",
    highlights: dict[str, Any] | None = None,
    highlights_raw: str | None = None,
    efecto: str = "modifica",
    ubicacion_url: str | None = "https://gestornormativo.creg.gov.co/norma/1?_gl=abc&utm_source=x&id=7",
    ubicacion_texto: str | None = None,
    origen_captura: str = "automatico_programado",
    archivo_nombre: str | None = None,
    estado: str = "aprobado",
) -> dict[str, Any]:
    return {
        "documento_id": documento_id,
        "pestana_destino": pestana_destino,
        "servicio": servicio,
        "actividad": actividad,
        "entidad_emisora": entidad_emisora,
        "tipo_norma": tipo_norma,
        "tipo_documento": tipo_documento,
        "numero": numero,
        "fecha_emision": fecha_emision,
        "fecha_publicacion": fecha_publicacion,
        "corte_mes": corte_mes,
        "objeto": objeto,
        "highlights": highlights
        or {
            "ideas": [
                {
                    "etiqueta": "Alcance",
                    "texto": "Aplica a agentes de transporte.",
                    "sub": ["Remitentes", "Transportadores"],
                },
                {"etiqueta": None, "texto": "Vigencia inmediata.", "sub": []},
            ]
        },
        "highlights_raw": highlights_raw,
        "efecto": efecto,
        "ubicacion_url": ubicacion_url,
        "ubicacion_texto": ubicacion_texto,
        "origen_captura": origen_captura,
        "archivo_nombre": archivo_nombre,
        "estado": estado,
    }


def _proyecto_ley_base(
    proyecto_id: str,
    *,
    grupo_tematico: str | None = "Tarifas",
    servicio: str = "energia_general",
    actividad: str = "generacion",
    tema: str = "Reglas tarifarias",
    numero_camara: str = "123/2026",
    numero_senado: str = "N/A",
    fecha_ultima_actualizacion_cr: str | None = "2026-12-10",
    tipo_ley: str = "ley_ordinaria",
    objeto: str = "Por medio de la cual se modifican tarifas.",
    highlights: dict[str, Any] | None = None,
    estado: str = "pend_1er_debate_camara",
    efecto: str = "modifica",
    ubicacion_url: str | None = "https://www.camara.gov.co/proyecto/123?utm_medium=web",
    ubicacion_texto: str | None = None,
    vigente: bool = True,
    estado_revision: str = "aprobado",
) -> dict[str, Any]:
    return {
        "id": proyecto_id,
        "grupo_tematico": grupo_tematico,
        "servicio": servicio,
        "actividad": actividad,
        "tema": tema,
        "numero_camara": numero_camara,
        "numero_senado": numero_senado,
        "fecha_ultima_actualizacion_cr": fecha_ultima_actualizacion_cr,
        "tipo_ley": tipo_ley,
        "objeto": objeto,
        "highlights": highlights or {"contexto": "Ajusta fórmula tarifaria."},
        "highlights_raw": None,
        "estado": estado,
        "efecto": efecto,
        "ubicacion_url": ubicacion_url,
        "ubicacion_texto": ubicacion_texto,
        "vigente": vigente,
        "estado_revision": estado_revision,
    }


def _cargar_wb(contenido: bytes) -> openpyxl.Workbook:
    return openpyxl.load_workbook(BytesIO(contenido))


def test_estructura_siete_hojas_encabezados_estilos_y_validaciones() -> None:
    registros = [
        _registro_base("d-todos", pestana_destino="todos", servicio="todos"),
        _registro_base("d-ener", pestana_destino="energia", servicio="energia_general"),
        _registro_base("d-gas", pestana_destino="gas", servicio="gas_natural"),
        _registro_base(
            "d-proy",
            pestana_destino="proyectos",
            servicio="gas_natural",
            tipo_documento="proyecto",
            numero="N/A",
        ),
        _registro_base(
            "d-part",
            pestana_destino="actos_particulares",
            servicio="energia_renovable",
        ),
    ]
    proyectos_ley = [_proyecto_ley_base("pl-1", grupo_tematico="Tarifas")]

    data = construir_excel_bytes(registros, proyectos_ley)
    wb = _cargar_wb(data)

    assert wb.sheetnames == [
        "Todos",
        "Energía",
        "Gas",
        "Proyectos",
        "Actos Adm. Particulares",
        "Proyectos de Ley",
        "Hoja5",
    ]
    assert all(len(nombre) <= 31 for nombre in wb.sheetnames)
    assert wb.sheetnames == list(HOJAS_EXCEL)

    ws_todos = wb["Todos"]
    assert ws_todos["A1"].value == "Servicio | Tema"
    assert ws_todos["G1"].value == "Fecha de Emisión o Publicación"
    assert ws_todos["K1"].value == "Ubicación"
    assert ws_todos["L1"].value is None
    assert ws_todos.freeze_panes == "A2"
    assert ws_todos["A1"].fill.start_color.rgb.endswith("00293F")
    assert ws_todos["A1"].font.bold is True
    assert ws_todos["A1"].font.color.rgb.endswith("FFFFFF")
    assert ws_todos["H2"].alignment.wrap_text is True
    assert ws_todos.column_dimensions["H"].width == 38
    assert ws_todos.column_dimensions["I"].width == 66
    assert ws_todos.column_dimensions["K"].width == 40

    ws_gas = wb["Gas"]
    assert ws_gas["A1"].value == "Servicio"
    assert ws_gas["E2"].value == "Definitiva"
    assert wb["Proyectos"]["E2"].value == "Proyecto"

    # Validaciones de lista apuntando a 'Hoja5'!$...
    for nombre in wb.sheetnames[:-1]:
        ws = wb[nombre]
        assert len(ws.data_validations.dataValidation) >= 4
        for dv in ws.data_validations.dataValidation:
            assert dv.type == "list"
            assert "'Hoja5'!$" in str(dv.formula1)


def test_hoja5_enums_y_actividades_hidrogeno_exportadas_como_otro() -> None:
    registros = [
        _registro_base(
            "d-h2-1",
            pestana_destino="todos",
            servicio="hidrogeno",
            actividad="acondicionamiento",
        ),
        _registro_base(
            "d-h2-2",
            pestana_destino="todos",
            servicio="hidrogeno",
            actividad="almacenamiento",
        ),
        _registro_base(
            "d-h2-3",
            pestana_destino="todos",
            servicio="hidrogeno",
            actividad="restitucion",
        ),
    ]
    wb = _cargar_wb(construir_excel_bytes(registros, []))

    ws_todos = wb["Todos"]
    assert [ws_todos[f"B{r}"].value for r in (2, 3, 4)] == ["Otro", "Otro", "Otro"]

    ws_h5 = wb["Hoja5"]
    actividades_h5 = [
        ws_h5.cell(row=r, column=2).value
        for r in range(2, ws_h5.max_row + 1)
        if ws_h5.cell(row=r, column=2).value is not None
    ]
    assert "Varios" in actividades_h5
    assert "Otro" in actividades_h5


def test_fecha_unica_highlights_y_hipervinculos_limpios_y_subidos() -> None:
    registros = [
        _registro_base(
            "d-web",
            pestana_destino="gas",
            fecha_emision="2026-11-20",
            fecha_publicacion="2026-12-03",
            ubicacion_url="https://gestornormativo.creg.gov.co/r101?id=7&_gl=123&_ga=456&utm_source=news",
        ),
        _registro_base(
            "d-fallback-fecha",
            pestana_destino="gas",
            fecha_emision="2026-11-15",
            fecha_publicacion=None,
            ubicacion_url=None,
            ubicacion_texto="gc_1400_2025.pdf",
        ),
        _registro_base(
            "d-subido",
            pestana_destino="gas",
            ubicacion_url=None,
            origen_captura="documento_subido",
            archivo_nombre="resolucion_interna.pdf",
        ),
    ]
    wb = _cargar_wb(
        construir_excel_bytes(
            registros,
            [],
            app_base_url="https://control.viable.co",
        )
    )
    ws = wb["Gas"]

    # Fecha: publicacion si existe, fallback emision
    assert ws["G2"].value == "2026-12-03"
    assert ws["G3"].value == "2026-11-15"

    # Highlights con Etiqueta: texto, saltos de línea reales y sub-viñetas indentadas
    hl = ws["I2"].value
    assert "Alcance: Aplica a agentes de transporte." in hl
    assert "\n  - Remitentes" in hl
    assert "\n  - Transportadores" in hl
    assert "\nVigencia inmediata." in hl

    # Hipervínculo real limpio (sin _gl, _ga, utm_*)
    celda_web = ws["K2"]
    assert celda_web.hyperlink is not None
    assert celda_web.hyperlink.target == "https://gestornormativo.creg.gov.co/r101?id=7"
    assert "_gl" not in celda_web.hyperlink.target
    assert "_ga" not in celda_web.hyperlink.target
    assert "utm_" not in celda_web.hyperlink.target

    # Fallback texto plano cuando no hay URL
    celda_txt = ws["K3"]
    assert celda_txt.hyperlink is None
    assert celda_txt.value == "gc_1400_2025.pdf"

    # Documento subido sin URL -> enlace a APP_BASE_URL/documentos/<id>
    celda_subido = ws["K4"]
    assert celda_subido.hyperlink is not None
    assert celda_subido.hyperlink.target == "https://control.viable.co/documentos/d-subido"
    assert celda_subido.value == "Archivo cargado — resolucion_interna.pdf"


def test_proyectos_ley_filas_combinadas_de_grupo() -> None:
    proyectos = [
        _proyecto_ley_base("pl-1", grupo_tematico="Tarifas"),
        _proyecto_ley_base("pl-2", grupo_tematico="Tarifas", numero_camara="124/2026"),
        _proyecto_ley_base("pl-3", grupo_tematico="Subsidios", numero_camara="200/2026"),
    ]
    wb = _cargar_wb(construir_excel_bytes([], proyectos))
    ws = wb["Proyectos de Ley"]

    encabezados = [ws.cell(row=1, column=c).value for c in range(1, 13)]
    assert encabezados == [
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
    ]
    assert len(ws.merged_cells.ranges) >= 2
    assert ws["A2"].value == "Tarifas"
    assert ws["A2"].fill.start_color.rgb.endswith("E3F0F8")
    assert ws["A2"].font.bold is True
    assert ws["A2"].font.color.rgb.endswith("00293F")
    assert ws["A5"].value == "Subsidios"
    # Hipervínculo limpio en Proyectos de Ley
    assert ws["L3"].hyperlink is not None
    assert "utm_" not in ws["L3"].hyperlink.target


def test_columnas_opcionales_trazabilidad_solo_fuertes_confirmadas() -> None:
    registros = [_registro_base("d-1", pestana_destino="energia")]
    relaciones = {
        "d-1": [
            {
                "origen_documento_id": "d-1",
                "tipo_relacion": "modifica",
                "destino_texto": "Resolución CREG 015 de 2018",
                "revisada": True,
            },
            {
                "origen_documento_id": "d-1",
                "tipo_relacion": "deroga",
                "destino_texto": "Resolución CREG 999 de 2010",
                "revisada": False,  # no confirmada -> ignorar
            },
            {
                "origen_documento_id": "d-1",
                "tipo_relacion": "referencia",
                "destino_texto": "Ley 142 de 1994",
                "revisada": True,  # no fuerte -> ignorar
            },
            {
                "origen_documento_id": "d-1",
                "tipo_relacion": "sustituye",
                "destino_texto": "Decreto 1073 de 2015",
                "revisada": True,
            },
        ]
    }
    wb = _cargar_wb(
        construir_excel_bytes(
            registros,
            [],
            relaciones_por_doc=relaciones,
            incluir_trazabilidad=True,
        )
    )
    ws = wb["Energía"]
    assert ws["L1"].value == "Disposición afectada"
    assert ws["M1"].value == "Tipo de relación"
    assert ws["L2"].value == "Resolución CREG 015 de 2018; Decreto 1073 de 2015"
    assert ws["M2"].value == "Modifica"


def test_filtro_aprobados_resumen_y_exportar_periodo() -> None:
    sb = _FakeSupabase(
        {
            "documentos": [
                {
                    "id": "d-ok-1",
                    "estado": "aprobado",
                    "origen_captura": "automatico_programado",
                    "archivo_nombre": None,
                },
                {
                    "id": "d-ok-2",
                    "estado": "aprobado",
                    "origen_captura": "documento_subido",
                    "archivo_nombre": "manual.pdf",
                },
                {
                    "id": "d-pend",
                    "estado": "pendiente_revision",
                    "origen_captura": "automatico_programado",
                    "archivo_nombre": None,
                },
            ],
            "registros": [
                _registro_base(
                    "d-ok-1",
                    pestana_destino="gas",
                    corte_mes="2026-12",
                    estado="aprobado",
                ),
                _registro_base(
                    "d-ok-2",
                    pestana_destino="energia",
                    corte_mes="2026-12",
                    ubicacion_url=None,
                    estado="aprobado",
                ),
                _registro_base(
                    "d-pend",
                    pestana_destino="gas",
                    corte_mes="2026-12",
                    estado="pendiente_revision",
                ),
            ],
            "proyectos_ley": [
                _proyecto_ley_base("pl-ok", vigente=True, estado_revision="aprobado"),
                _proyecto_ley_base(
                    "pl-pend", vigente=True, estado_revision="pendiente_revision"
                ),
                _proyecto_ley_base("pl-no-vig", vigente=False, estado_revision="aprobado"),
            ],
            "relaciones_normativas": [
                {
                    "origen_documento_id": "d-ok-1",
                    "tipo_relacion": "adiciona",
                    "destino_texto": "Ley 1715 de 2014",
                    "revisada": True,
                }
            ],
        }
    )

    resumen = obtener_resumen_exportacion_excel(
        sb,
        corte_desde="2026-12",
        corte_hasta="2026-12",
    )
    assert resumen["por_hoja"] == {
        "Todos": 0,
        "Energía": 1,
        "Gas": 1,
        "Proyectos": 0,
        "Actos Adm. Particulares": 0,
        "Proyectos de Ley": 1,
    }
    assert resumen["total_aprobados"] == 3
    assert resumen["pendientes_revision"] == 2  # d-pend + pl-pend

    cfg = Settings(app_base_url="https://app.viable.co")
    contenido, nombre, resumen_exp = exportar_excel_periodo(
        sb,
        corte_desde="2026-12",
        corte_hasta="2026-12",
        incluir_trazabilidad=True,
        settings=cfg,
    )
    assert nombre.endswith(".xlsx")
    assert "2026-12" in nombre
    assert resumen_exp["total_aprobados"] == 3

    wb = _cargar_wb(contenido)
    assert wb["Gas"].max_row == 2
    assert wb["Gas"]["L2"].value == "Ley 1715 de 2014"
    assert wb["Gas"]["M2"].value == "Adiciona"
    assert wb["Energía"].max_row == 2
    assert wb["Energía"]["K2"].hyperlink.target == "https://app.viable.co/documentos/d-ok-2"
    assert wb["Energía"]["K2"].value == "Archivo cargado — manual.pdf"
    # Proyectos de Ley: 1 fila grupo + 1 fila proyecto + 1 encabezado = 3
    assert wb["Proyectos de Ley"].max_row == 3
