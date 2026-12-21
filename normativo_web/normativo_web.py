"""Punto de entrada y registro de rutas de la aplicación Reflex."""

from __future__ import annotations

import reflex as rx

from normativo_web.estado.documentos import DocumentosState
from normativo_web.estado.inicio import InicioState
from normativo_web.estado.sesion import SesionState
from normativo_web.estilos import GOOGLE_FONTS_URL
from normativo_web.paginas.detalle import pagina_detalle
from normativo_web.paginas.documentos import (
    pagina_actos,
    pagina_bandeja,
    pagina_documentos,
    pagina_inventario,
    pagina_proyectos,
)
from normativo_web.paginas.inicio import pagina_inicio
from normativo_web.paginas.login import pagina_login
from normativo_web.paginas.placeholder import pagina_placeholder

app = rx.App(
    theme=rx.theme(appearance="light", has_background=True, radius="large"),
    stylesheets=[GOOGLE_FONTS_URL, "/viable.css"],
    html_lang="es",
)

# Autenticación
app.add_page(pagina_login, route="/login", title="Iniciar sesión · Viable")

# Panorama y consulta principal
app.add_page(
    pagina_inicio,
    route="/",
    title="Inicio · Control Normativo",
    on_load=InicioState.cargar_inicio,
)
app.add_page(
    pagina_documentos,
    route="/documentos",
    title="Documentos · Control Normativo",
    on_load=DocumentosState.cargar_vista_documentos,
)
app.add_page(
    pagina_inventario,
    route="/inventario",
    title="Inventario normativo · Control Normativo",
    on_load=DocumentosState.cargar_vista_inventario,
)
app.add_page(
    pagina_proyectos,
    route="/proyectos",
    title="Proyectos regulatorios · Control Normativo",
    on_load=DocumentosState.cargar_vista_proyectos,
)
app.add_page(
    pagina_actos,
    route="/actos-particulares",
    title="Actos particulares · Control Normativo",
    on_load=DocumentosState.cargar_vista_actos,
)
app.add_page(
    pagina_bandeja,
    route="/bandeja",
    title="Bandeja de revisión · Control Normativo",
    on_load=DocumentosState.cargar_vista_bandeja,
)
app.add_page(
    pagina_detalle,
    route="/documentos/[doc_id]",
    title="Expediente normativo · Control Normativo",
    on_load=DocumentosState.cargar_detalle,
)

# Rutas placeholder (Paso 5B)
app.add_page(
    lambda: pagina_placeholder(
        "Proyectos de ley",
        "Inventario vivo del trámite legislativo energético y su estado de revisión.",
        pagina_activa="proyectos_ley",
    ),
    route="/proyectos-ley",
    title="Proyectos de ley · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
app.add_page(
    lambda: pagina_placeholder(
        "Trazabilidad normativa",
        "Mapa interactivo y listado de relaciones entre normas respaldadas por cita textual.",
        pagina_activa="trazabilidad",
    ),
    route="/trazabilidad",
    title="Trazabilidad · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
app.add_page(
    lambda: pagina_placeholder(
        "Balance Normativo Anual",
        "Consolidado histórico acumulativo por corte mensual y sector energético.",
        pagina_activa="balance",
    ),
    route="/balance",
    title="Balance Anual · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
app.add_page(
    lambda: pagina_placeholder(
        "Documentos descartados",
        "Historial auditado de documentos descartados con opción de restauración.",
        pagina_activa="descartados",
    ),
    route="/descartados",
    title="Descartados · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
app.add_page(
    lambda: pagina_placeholder(
        "Cargar documento",
        "Ingesta manual de PDF o Word con análisis asistido por IA.",
        pagina_activa="cargar",
    ),
    route="/cargar",
    title="Cargar documento · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
app.add_page(
    lambda: pagina_placeholder(
        "Fuentes y corridas",
        "Monitoreo de scrapers, Croma API y disparo manual de ingesta.",
        pagina_activa="fuentes",
    ),
    route="/fuentes",
    title="Fuentes · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
app.add_page(
    lambda: pagina_placeholder(
        "Exportar productos",
        "Generación de Excel operativo y borradores Word de boletín e informes.",
        pagina_activa="exportar",
    ),
    route="/exportar",
    title="Exportar · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
app.add_page(
    lambda: pagina_placeholder(
        "Administración",
        "Gestión de usuarios, roles, prompts versionados y presupuestos de IA.",
        pagina_activa="admin",
    ),
    route="/admin",
    title="Admin · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
