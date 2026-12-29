"""Tokens visuales, paleta corporativa y etiquetas en español (DESIGN.md)."""

# ---------------------------------------------------------------------------
# Fuentes tipográficas (Google Fonts)
# ---------------------------------------------------------------------------

GOOGLE_FONTS_URL = "https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500;600;700&family=Newsreader:opsz,wght@6..72,500;6..72,600;6..72,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap"

# ---------------------------------------------------------------------------
# Paleta corporativa VIABLE Consultores (DESIGN.md §2)
# ---------------------------------------------------------------------------

VIABLE_NAVY = "#00293F"
VIABLE_NAVY_DEEP = "#001B2B"
VIABLE_NAVY_HOVER = "#003A59"
VIABLE_NAVY_ACCENT = "#0F4C6E"
VIABLE_LOGO_DARK_BASE = "#0A3B57"

VIABLE_ORANGE = "#FF7D05"
VIABLE_ORANGE_HOVER = "#E86F00"
VIABLE_ORANGE_TEXT = "#B85000"
VIABLE_ORANGE_TEXT_DARK = "#7A3500"

VIABLE_CANVAS = "#F4F8FB"
VIABLE_CARD_SURFACE = "#FFFFFF"
VIABLE_SUBTLE_TINT = "#F9FCFE"
VIABLE_SKY = "#E3F0F8"
VIABLE_SKY_SOFT = "#EAF3F8"
VIABLE_SKY_LIGHT = "#EDF5FA"
VIABLE_WARM_SOFT = "#FFF4E8"
VIABLE_WARM_LIGHT = "#FFF9F2"
VIABLE_BORDER = "#D8E2EA"
VIABLE_INPUT_BORDER = "#64748B"

# Colores semánticos
COLOR_EXITO_TEXT = "#166534"
COLOR_EXITO_BG = "#ECFDF5"
COLOR_EXITO_BORDER = "#A7F3D0"
COLOR_EXITO_ACCENT = "#059669"

COLOR_ALERTA_TEXT = "#7A3500"
COLOR_ALERTA_BG = "#FFF4E8"
COLOR_ALERTA_BORDER = "#FDBA74"

COLOR_CRITICO_TEXT = "#B42318"
COLOR_CRITICO_BG = "#FEF3F2"
COLOR_CRITICO_BORDER = "#FCA5A5"

COLOR_NEUTRO_TEXT = "#334155"
COLOR_NEUTRO_BG = "#F1F5F9"
COLOR_NEUTRO_BORDER = "#CBD5E1"

# Paleta categórica oficial para gráficos (DESIGN.md §6)
PALETA_GRAFICOS: list[str] = [
    "#00293F",
    "#0F4C6E",
    "#FF7D05",
    "#B85000",
    "#059669",
    "#334155",
    "#64748B",
]

# ---------------------------------------------------------------------------
# Etiquetas en español de enums de dominio (data-model.md §2)
# ---------------------------------------------------------------------------

ETIQUETAS_SERVICIO: dict[str, str] = {
    "gas_general": "Gas Combustible (General)",
    "gas_natural": "Gas Combustible (Gas Natural)",
    "gas_natural_licuado": "Gas Combustible (GNL)",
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
    "acondicionamiento": "Acondicionamiento",
    "almacenamiento": "Almacenamiento",
    "restitucion": "Restitución",
}

ETIQUETAS_ENTIDAD_EMISORA: dict[str, str] = {
    "cr": "CR (Congreso)",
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

ETIQUETAS_PESTANA_FLUJO: dict[str, str] = {
    "todos": "Todos",
    "energia": "Energía",
    "gas": "Gas",
    "proyectos": "Proyectos",
    "actos_particulares": "Actos Administrativos Particular",
}

ETIQUETAS_RELEVANCIA: dict[str, str] = {
    "equipo": "Equipo",
    "equipo_publico": "Equipo y Público",
    "ninguna": "Ninguna",
}

ETIQUETAS_ESTADO_DOCUMENTO: dict[str, str] = {
    "nuevo": "Nuevo",
    "descartado": "Descartado",
    "pendiente_revision": "Pendiente de Revisión",
    "aprobado": "Aprobado",
    "rechazado": "Rechazado",
    "error": "Error",
}

# ---------------------------------------------------------------------------
# Agrupación oficial de los 13 energéticos en 4 bloques
# ---------------------------------------------------------------------------

BLOQUES_SERVICIOS: dict[str, list[str]] = {
    "Energía eléctrica": [
        "energia_general",
        "energia_convencional",
        "energia_renovable",
        "energia_zni",
    ],
    "Gas combustible": [
        "gas_general",
        "gas_natural",
        "gas_natural_licuado",
        "glp",
    ],
    "Petróleo y combustibles": [
        "petroleo",
        "combustibles_liquidos",
        "biocombustibles",
    ],
    "Transversales": [
        "hidrogeno",
        "todos",
    ],
}

# ---------------------------------------------------------------------------
# Proyectos de Ley y Balance Normativo Anual (T093, T110)
# ---------------------------------------------------------------------------

ETIQUETAS_ESTADO_LEGISLATIVO: dict[str, str] = {
    "pend_ponente_1er_debate": "Pend. ponente (1.er debate)",
    "pend_ponente_2do_debate": "Pend. ponente (2.do debate)",
    "pend_ponente_3er_debate": "Pend. ponente (3.er debate)",
    "pend_ponente_4to_debate": "Pend. ponente (4.to debate)",
    "pend_1er_debate_camara": "Pend. 1.er debate (Cámara)",
    "pend_1er_debate_senado": "Pend. 1.er debate (Senado)",
    "pend_2do_debate_plenaria_camara": "Pend. 2.do debate (Plenaria Cámara)",
    "pend_2do_debate_plenaria_senado": "Pend. 2.do debate (Plenaria Senado)",
    "pend_3er_debate_camara": "Pend. 3.er debate (Cámara)",
    "pend_3er_debate_senado": "Pend. 3.er debate (Senado)",
    "pend_4to_debate_plenaria_camara": "Pend. 4.to debate (Plenaria Cámara)",
    "pend_4to_debate_plenaria_senado": "Pend. 4.to debate (Plenaria Senado)",
    "pend_1er_debate_ambas": "Pend. 1.er debate (Ambas cámaras)",
    "pend_2do_debate_ambas": "Pend. 2.do debate (Ambas cámaras)",
    "pend_sancion": "Pend. sanción presidencial",
    "ley_sancionada": "Ley sancionada",
}

ETIQUETAS_TIPO_LEY: dict[str, str] = {
    "acto_legislativo": "Acto Legislativo",
    "ley_estatutaria": "Ley Estatutaria",
    "ley_ordinaria": "Ley Ordinaria",
    "ley_organica": "Ley Orgánica",
}

ETAPAS_KANBAN_PL: dict[int, str] = {
    1: "1.er debate",
    2: "2.do debate",
    3: "3.er debate",
    4: "4.to debate",
    5: "Sanción / Ley",
}

MESES_CORTOS: dict[str, str] = {
    "01": "Ene",
    "02": "Feb",
    "03": "Mar",
    "04": "Abr",
    "05": "May",
    "06": "Jun",
    "07": "Jul",
    "08": "Ago",
    "09": "Sep",
    "10": "Oct",
    "11": "Nov",
    "12": "Dic",
}
