"""Tokens visuales, paleta corporativa y etiquetas en español (DESIGN.md)."""

# ---------------------------------------------------------------------------
# Fuentes tipográficas (Google Fonts)
# ---------------------------------------------------------------------------

GOOGLE_FONTS_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=Geist:wght@400;500;600;700"
    "&family=Plus+Jakarta+Sans:wght@400;500;600;700"
    "&family=Newsreader:ital,opsz,wght@0,6..72,400..700;1,6..72,400..700"
    "&family=Geist+Mono:wght@400;500;600;700"
    "&display=swap"
)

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
