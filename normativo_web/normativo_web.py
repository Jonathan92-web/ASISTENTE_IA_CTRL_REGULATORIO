"""Punto de entrada y registro de rutas de la aplicación Reflex."""

from __future__ import annotations

import reflex as rx

from normativo_web.estado.admin import AdminState
from normativo_web.estado.descartados import DescartadosState
from normativo_web.estado.documentos import DocumentosState
from normativo_web.estado.fuentes import FuentesState
from normativo_web.estado.inicio import InicioState
from normativo_web.estado.sesion import SesionState
from normativo_web.estado.trazabilidad import TrazabilidadState
from normativo_web.estilos import GOOGLE_FONTS_URL
from normativo_web.paginas.admin import pagina_admin
from normativo_web.paginas.cargar import pagina_cargar
from normativo_web.paginas.descartados import pagina_descartados
from normativo_web.paginas.detalle import pagina_detalle
from normativo_web.paginas.documentos import (
    pagina_actos,
    pagina_bandeja,
    pagina_documentos,
    pagina_inventario,
    pagina_proyectos,
)
from normativo_web.paginas.fuentes import pagina_fuentes
from normativo_web.paginas.inicio import pagina_inicio
from normativo_web.paginas.login import pagina_login
from normativo_web.paginas.placeholder import pagina_placeholder
from normativo_web.paginas.trazabilidad import pagina_trazabilidad

app = rx.App(
    stylesheets=[GOOGLE_FONTS_URL, "/viable.css"],
    html_lang="es",
    toaster=rx.toast.provider(
        position="top-right",
        rich_colors=True,
        close_button=True,
    ),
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
    pagina_trazabilidad,
    route="/trazabilidad",
    title="Trazabilidad · Control Normativo",
    on_load=TrazabilidadState.cargar_trazabilidad,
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
    pagina_descartados,
    route="/descartados",
    title="Descartados · Control Normativo",
    on_load=DescartadosState.cargar_descartados,
)
app.add_page(
    pagina_cargar,
    route="/cargar",
    title="Cargar documento · Control Normativo",
    on_load=SesionState.verificar_sesion,
)
app.add_page(
    pagina_fuentes,
    route="/fuentes",
    title="Fuentes · Control Normativo",
    on_load=FuentesState.cargar_fuentes,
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
    pagina_admin,
    route="/admin",
    title="Admin · Control Normativo",
    on_load=AdminState.cargar_admin,
)
