"""Redacción editorial asistida por IA y generación de borradores Word (.docx).

Reemplaza la plantilla manual de boletines preservando los estilos oficiales,
encabezado, pie de página e imágenes incrustadas de Viable Consultores.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as DocumentObject
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Pt, RGBColor
from docx.text.paragraph import Paragraph

from normativo.config import Settings, cargar_configuracion
from normativo.db import limpiar_url
from normativo.ia.cliente import ClienteGoogleGenAI, ClienteIA
from normativo.ia.esquemas import EtapaIA, ResultadoRedaccion

RUTA_PLANTILLA_OFICIAL = Path(__file__).resolve().parent / "plantillas" / "boletin_vc_base.docx"
RUTA_PROMPT_REDACCION = (
    Path(__file__).resolve().parent.parent / "ia" / "prompts" / "redaccion.v1.md"
)
PROMPT_VERSION_REDACCION = "redaccion.v1"
SANGRIA_CONTENIDO_EMU = Emu(1080770)
TIPOS_PRODUCTO_VALIDOS = frozenset({"boletin", "nota_prensa", "articulo"})

MESES_ES: dict[int, str] = {
    1: "enero",
    2: "febrero",
    3: "marzo",
    4: "abril",
    5: "mayo",
    6: "junio",
    7: "julio",
    8: "agosto",
    9: "septiembre",
    10: "octubre",
    11: "noviembre",
    12: "diciembre",
}

NOMBRES_SERVICIOS: dict[str, str] = {
    "energia_general": "Energía Eléctrica",
    "energia_convencional": "Energía Eléctrica Convencional",
    "energia_renovable": "Energía Eléctrica Renovable",
    "energia_zni": "Energía Eléctrica — Zonas No Interconectadas (ZNI)",
    "gas_general": "Gas Combustible",
    "gas_natural": "Gas Natural",
    "gas_natural_licuado": "Gas Natural Licuado (GNL)",
    "glp": "Gas Licuado de Petróleo (GLP)",
    "petroleo": "Petróleo",
    "combustibles_liquidos": "Combustibles Líquidos",
    "biocombustibles": "Biocombustibles",
    "hidrogeno": "Hidrógeno",
    "todos": "Transversal — Sector Energético",
}

ORDEN_SERVICIOS: dict[str, int] = {
    "energia_general": 10,
    "energia_convencional": 11,
    "energia_renovable": 12,
    "energia_zni": 13,
    "gas_general": 20,
    "gas_natural": 21,
    "gas_natural_licuado": 22,
    "glp": 23,
    "petroleo": 30,
    "combustibles_liquidos": 31,
    "biocombustibles": 32,
    "hidrogeno": 40,
    "todos": 50,
}

NOMBRES_ENTIDADES: dict[str, str] = {
    "cr": "Congreso de la República de Colombia",
    "conpes": "Consejo Nacional de Política Económica y Social (CONPES)",
    "sspd": "Superintendencia de Servicios Públicos Domiciliarios (SSPD)",
    "mme": "Ministerio de Minas y Energía (MME)",
    "upme": "Unidad de Planeación Minero – Energética (UPME)",
    "creg": "Comisión de Regulación de Energía y Gas (CREG)",
    "mhacienda": "Ministerio de Hacienda y Crédito Público (MHacienda)",
    "mads": "Ministerio de Ambiente y Desarrollo Sostenible (MADS)",
    "anh": "Agencia Nacional de Hidrocarburos (ANH)",
    "gestor_mercado": "Gestor del Mercado de Gas Natural",
    "otro": "Otras Entidades",
}

ORDEN_ENTIDADES: dict[str, int] = {
    "cr": 10,
    "conpes": 20,
    "mme": 30,
    "creg": 40,
    "upme": 50,
    "sspd": 60,
    "mhacienda": 70,
    "mads": 80,
    "anh": 90,
    "gestor_mercado": 100,
    "otro": 110,
}

NOMBRES_TIPO_NORMA: dict[str, str] = {
    "ley": "Ley",
    "decreto": "Decreto",
    "resolucion": "Resolución",
    "circular": "Circular",
    "d_conpes": "Documento CONPES",
    "acuerdo": "Acuerdo",
    "informe": "Informe",
    "boletin": "Boletín",
    "auto": "Auto",
    "proyecto_ley": "Proyecto de Ley",
    "otro": "Documento",
}


def cargar_prompt_redaccion() -> str:
    """Lee el prefijo estático de sistema para la etapa de redacción editorial."""
    return RUTA_PROMPT_REDACCION.read_text(encoding="utf-8")


def _extraer_texto_highlights(highlights: Any) -> str:
    if isinstance(highlights, str):
        return highlights.strip()
    if not isinstance(highlights, dict):
        return ""
    partes: list[str] = []
    contexto = str(highlights.get("contexto") or "").strip()
    if contexto:
        partes.append(contexto)
    ideas = highlights.get("ideas")
    if isinstance(ideas, list):
        for idea in ideas:
            if not isinstance(idea, dict):
                continue
            texto = str(idea.get("texto") or "").strip()
            if not texto:
                continue
            etiqueta = str(idea.get("etiqueta") or "").strip().rstrip(":")
            linea = f"{etiqueta}: {texto}" if etiqueta else texto
            partes.append(linea)
            sub_items = idea.get("sub")
            if isinstance(sub_items, list):
                for sub in sub_items:
                    sub_txt = str(sub or "").strip()
                    if sub_txt:
                        partes.append(f"- {sub_txt}")
    return "\n\n".join(partes)


def construir_borrador_desde_highlights(registro_o_proyecto: dict[str, Any]) -> dict[str, Any]:
    """Construye un borrador editorial determinista (sin costo de IA) desde highlights."""
    titulo = str(
        registro_o_proyecto.get("titulo_boletin")
        or registro_o_proyecto.get("titulo")
        or registro_o_proyecto.get("tema")
        or registro_o_proyecto.get("objeto")
        or "Novedad normativa"
    ).strip()

    texto = _extraer_texto_highlights(registro_o_proyecto.get("highlights"))
    if not texto:
        texto = str(registro_o_proyecto.get("highlights_raw") or "").strip()
    if not texto:
        texto = str(
            registro_o_proyecto.get("objeto") or registro_o_proyecto.get("epigrafe") or ""
        ).strip()

    que_implica_raw = registro_o_proyecto.get("que_implica")
    que_implica = str(que_implica_raw).strip() if que_implica_raw is not None else ""

    return {
        "titulo": titulo or "Novedad normativa",
        "texto": texto,
        "que_implica": que_implica or None,
    }


def _construir_contenido_redaccion(
    tipo_producto: str,
    datos_fuente: dict[str, Any],
    *,
    es_proyecto_ley: bool,
) -> str:
    entidad = str(datos_fuente.get("entidad_emisora") or ("cr" if es_proyecto_ley else "otro"))
    entidad_nombre = NOMBRES_ENTIDADES.get(entidad, entidad)
    lineas: list[str] = [
        f"Tipo de producto editorial: {tipo_producto}",
        f"Entidad emisora: {entidad_nombre}",
    ]
    if es_proyecto_ley:
        lineas.extend(
            [
                "Tipo de documento: Proyecto de Ley",
                f"Número Cámara: {datos_fuente.get('numero_camara') or 'N/A'}",
                f"Número Senado: {datos_fuente.get('numero_senado') or 'N/A'}",
                f"Tema: {datos_fuente.get('tema') or 'N/D'}",
                f"Estado legislativo: {datos_fuente.get('estado') or 'N/D'}",
            ]
        )
    else:
        tipo_norma = str(datos_fuente.get("tipo_norma") or "otro")
        lineas.extend(
            [
                f"Tipo de norma: {NOMBRES_TIPO_NORMA.get(tipo_norma, tipo_norma)}",
                f"Tipo de documento: {datos_fuente.get('tipo_documento') or 'definitivo'}",
                f"Número: {datos_fuente.get('numero') or 'N/A'}",
                f"Fecha de emisión: {datos_fuente.get('fecha_emision') or 'N/D'}",
                f"Fecha de publicación: {datos_fuente.get('fecha_publicacion') or 'N/D'}",
                f"Epígrafe: {datos_fuente.get('epigrafe') or 'N/D'}",
                f"Título actual: {datos_fuente.get('titulo') or 'N/D'}",
                f"Propósito: {datos_fuente.get('proposito') or 'N/D'}",
                f"Motivación: {datos_fuente.get('motivacion') or 'N/D'}",
                f"Efecto normativo: {datos_fuente.get('efecto') or 'ninguno'}",
            ]
        )

    lineas.append(f"Objeto: {datos_fuente.get('objeto') or 'N/D'}")
    highlights_txt = _extraer_texto_highlights(datos_fuente.get("highlights")) or str(
        datos_fuente.get("highlights_raw") or ""
    )
    if highlights_txt:
        lineas.append(f"Highlights aprobados:\n{highlights_txt}")
    normas_afectadas = datos_fuente.get("normas_afectadas")
    if normas_afectadas:
        lineas.append(
            f"Normas afectadas: {json.dumps(normas_afectadas, ensure_ascii=False)}"
        )
    que_implica = str(datos_fuente.get("que_implica") or "").strip()
    if que_implica:
        lineas.append(f"¿Qué implica? previo: {que_implica}")
    return "\n".join(lineas)


def _obtener_fila_unica(sb_client: Any, tabla: str, campo: str, valor: str) -> dict[str, Any]:
    resp = sb_client.table(tabla).select("*").eq(campo, valor).limit(1).execute()
    filas = getattr(resp, "data", None) or []
    if not filas:
        raise ValueError(f"No se encontró registro en '{tabla}' con {campo}={valor!r}.")
    return dict(filas[0])


def redactar_item_con_ia(
    tipo_producto: str,
    *,
    documento_id: str | None = None,
    proyecto_ley_id: str | None = None,
    settings: Settings | None = None,
    sb_pipeline: Any | None = None,
    cliente_ia: ClienteIA | None = None,
) -> dict[str, Any]:
    """Redacta un borrador editorial con IA usando únicamente insumos aprobados."""
    tipo_norm = tipo_producto.strip().lower()
    if tipo_norm not in TIPOS_PRODUCTO_VALIDOS:
        validos = ", ".join(sorted(TIPOS_PRODUCTO_VALIDOS))
        raise ValueError(f"Tipo de producto inválido: {tipo_producto!r}. Válidos: {validos}.")
    if bool(documento_id) == bool(proyecto_ley_id):
        raise ValueError("Debes indicar exactamente uno entre 'documento_id' y 'proyecto_ley_id'.")
    cfg = settings or cargar_configuracion()
    if sb_pipeline is None:
        from normativo.db import crear_cliente_supabase_pipeline

        sb_pipeline = crear_cliente_supabase_pipeline(cfg)

    es_proyecto_ley = proyecto_ley_id is not None
    if documento_id is not None:
        doc = _obtener_fila_unica(sb_pipeline, "documentos", "id", documento_id)
        if doc.get("estado") != "aprobado":
            raise ValueError(
                f"Solo se puede redactar con IA un documento en estado 'aprobado' "
                f"(actual: {doc.get('estado')!r})."
            )
        reg = _obtener_fila_unica(sb_pipeline, "registros", "documento_id", documento_id)
        datos_fuente = {**doc, **reg}
    else:
        assert proyecto_ley_id is not None
        pl = _obtener_fila_unica(sb_pipeline, "proyectos_ley", "id", proyecto_ley_id)
        if pl.get("estado_revision") != "aprobado":
            raise ValueError(
                f"Solo se puede redactar con IA un proyecto de ley en estado 'aprobado' "
                f"(actual: {pl.get('estado_revision')!r})."
            )
        datos_fuente = pl

    cliente = cliente_ia or ClienteGoogleGenAI(settings=cfg)
    prompt_sistema = cargar_prompt_redaccion()
    contenido_usuario = _construir_contenido_redaccion(
        tipo_norm,
        datos_fuente,
        es_proyecto_ley=es_proyecto_ley,
    )

    invocacion = cliente.invocar_estructurado(
        etapa=EtapaIA.redaccion,
        esquema=ResultadoRedaccion,
        system_instruction=prompt_sistema,
        contenido=contenido_usuario,
        documento_id=documento_id,
        proyecto_ley_id=proyecto_ley_id,
        sb_client=sb_pipeline,
        prompt_version=PROMPT_VERSION_REDACCION,
    )
    res = invocacion.resultado
    return {
        "titulo": res.titulo_sugerido,
        "parrafos": list(res.parrafos),
        "texto": res.texto_redaccion,
        "que_implica": res.que_implica,
        "modelo": invocacion.modelo,
        "prompt_version": invocacion.prompt_version,
        "analisis_ia_id": invocacion.analisis_ia_id,
        "version": invocacion.version,
        "costo_usd": invocacion.costo_usd,
    }


# ---------------------------------------------------------------------------
# Helpers OOXML / estilos Word
# ---------------------------------------------------------------------------


def _parsear_mes_anio(periodo: str | None) -> tuple[str, int]:
    if periodo and "-" in periodo:
        partes = periodo.strip().split("-", 1)
        if len(partes) == 2 and partes[0].isdigit() and partes[1][:2].isdigit():
            anio = int(partes[0])
            mes_num = int(partes[1][:2])
            if 1 <= mes_num <= 12:
                return MESES_ES[mes_num], anio
    return "mes", 2026


def _agregar_parrafo_con_estilo(
    doc: DocumentObject,
    texto: str = "",
    nombre_estilo: str = "Normal",
) -> Paragraph:
    parrafo = doc.add_paragraph()
    try:
        parrafo.style = doc.styles[nombre_estilo]
    except KeyError:
        pass
    if texto:
        parrafo.add_run(texto)
    return parrafo


def _agregar_hipervinculo(parrafo: Paragraph, url: str, texto_visible: str | None = None) -> None:
    """Agrega un hipervínculo OOXML real (`w:hyperlink`) a `parrafo`."""
    etiqueta = texto_visible or url
    rel_id = parrafo.part.relate_to(url, RT.HYPERLINK, is_external=True)

    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), rel_id)

    run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")

    r_style = OxmlElement("w:rStyle")
    r_style.set(qn("w:val"), "Hyperlink")
    r_pr.append(r_style)

    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    r_pr.append(color)

    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.append(underline)

    run.append(r_pr)
    t_elem = OxmlElement("w:t")
    t_elem.text = etiqueta
    run.append(t_elem)
    hyperlink.append(run)
    parrafo._p.append(hyperlink)


def _resolver_url_item(item: dict[str, Any], app_base_url: str) -> str | None:
    url_cruda = str(item.get("url_ubicacion") or item.get("ubicacion_url") or "").strip()
    if url_cruda:
        limpia = limpiar_url(url_cruda)
        if limpia:
            return limpia
    origen = str(item.get("origen_captura") or "").strip()
    doc_id = str(item.get("documento_id") or "").strip()
    if origen == "documento_subido" and doc_id:
        return f"{app_base_url.rstrip('/')}/documentos/{doc_id}"
    return None


def _clave_orden_item(item: dict[str, Any]) -> tuple[int, int, int, str]:
    servicio = str(item.get("seccion") or item.get("servicio") or "todos").strip()
    entidad = str(item.get("entidad") or item.get("entidad_emisora") or "otro").strip()
    try:
        orden = int(item.get("orden") or 0)
    except (TypeError, ValueError):
        orden = 0
    titulo = str(item.get("titulo") or "").strip().lower()
    return (
        ORDEN_SERVICIOS.get(servicio, 999),
        ORDEN_ENTIDADES.get(entidad, 999),
        orden,
        titulo,
    )


def _nombre_perfil(perfiles_map: dict[str, str], user_id: Any) -> str:
    if not user_id:
        return "Equipo Viable Consultores"
    return perfiles_map.get(str(user_id), "Equipo Viable Consultores")


def _dividir_parrafos(texto: str) -> list[str]:
    if not texto or not texto.strip():
        return []
    bloques = [b.strip() for b in texto.replace("\r\n", "\n").split("\n\n")]
    return [b for b in bloques if b]


def _agregar_encabezado_borrador(doc: DocumentObject) -> None:
    nota = _agregar_parrafo_con_estilo(doc, "", "Normal")
    nota.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = nota.add_run("BORRADOR PARA REVISIÓN — Pendiente de validación editorial")
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)


def _agregar_introduccion_boletin(
    doc: DocumentObject,
    boletin: dict[str, Any],
    perfiles_map: dict[str, str],
) -> None:
    edicion_raw = boletin.get("numero_edicion")
    edicion = int(edicion_raw) if edicion_raw is not None else 1
    mes, anio = _parsear_mes_anio(boletin.get("periodo"))
    elaborado_por = _nombre_perfil(perfiles_map, boletin.get("elaborado_por"))
    dirigido_por = _nombre_perfil(perfiles_map, boletin.get("dirigido_por"))

    p1 = _agregar_parrafo_con_estilo(
        doc,
        (
            "La firma Viable Consultores presenta el Boletín de Actualidad Normativa del "
            f"Sector Energético No. {edicion:02d}, correspondiente al mes de {mes} de {anio}, "
            "el cual reúne y analiza las principales novedades regulatorias y normativas que "
            "impactaron el sector energético colombiano durante dicho período. En esta edición "
            "encontrará las normas expedidas, los proyectos regulatorios en curso y los demás "
            "documentos de interés que reflejan los cambios más relevantes en los subsectores "
            "de energía eléctrica, gas combustible e hidrocarburos."
        ),
        "Normal",
    )
    p1.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p2 = _agregar_parrafo_con_estilo(
        doc,
        (
            "Este boletín tiene como propósito ofrecer una herramienta de consulta que facilite "
            "el seguimiento de la evolución normativa del sector energético, brindando "
            "información clara, organizada y actualizada para apoyar la toma de decisiones de "
            "empresas, entidades y demás actores interesados. Su contenido es exclusivamente "
            "informativo y no constituye asesoría jurídica o técnica especializada."
        ),
        "Normal",
    )
    p2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    p3 = _agregar_parrafo_con_estilo(
        doc,
        f"El Boletín fue elaborado por {elaborado_por}, bajo la dirección de {dirigido_por}.",
        "Normal",
    )
    p3.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def _agregar_item_al_documento(
    doc: DocumentObject,
    item: dict[str, Any],
    *,
    app_base_url: str,
) -> None:
    tipo_raw = str(
        item.get("tipo_norma")
        or ("proyecto_ley" if item.get("proyecto_ley_id") else "otro")
    ).strip()
    tipo_etiqueta = NOMBRES_TIPO_NORMA.get(tipo_raw, "Documento")
    titulo_item = str(item.get("titulo") or "Sin título").strip()

    _agregar_parrafo_con_estilo(doc, f"{tipo_etiqueta} | {titulo_item}", "VC Numeral 2")

    texto_item = str(item.get("texto") or "").strip()
    for bloque in _dividir_parrafos(texto_item):
        p_txt = _agregar_parrafo_con_estilo(doc, bloque, "Normal")
        p_txt.paragraph_format.left_indent = SANGRIA_CONTENIDO_EMU
        p_txt.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    que_implica = str(item.get("que_implica") or "").strip()
    if que_implica:
        p_imp = _agregar_parrafo_con_estilo(doc, "", "Normal")
        p_imp.paragraph_format.left_indent = SANGRIA_CONTENIDO_EMU
        p_imp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r_lbl = p_imp.add_run("¿Qué implica? ")
        r_lbl.bold = True
        p_imp.add_run(que_implica)

    url_final = _resolver_url_item(item, app_base_url)
    if url_final:
        p_link = _agregar_parrafo_con_estilo(doc, "", "Normal")
        p_link.paragraph_format.left_indent = SANGRIA_CONTENIDO_EMU
        r_intro = p_link.add_run("Consulte la norma:")
        r_intro.bold = True
        r_intro.add_break()
        _agregar_hipervinculo(p_link, url_final, url_final)


def _limpiar_hipervinculos_huerfanos(doc: DocumentObject) -> None:
    """Elimina relaciones HYPERLINK heredadas de la plantilla que no se usan en el cuerpo."""
    rids_en_cuerpo = {
        el.get(qn("r:id"))
        for el in doc.element.body.findall(f".//{qn('w:hyperlink')}")
        if el.get(qn("r:id"))
    }
    huerfanos = [
        rId
        for rId, rel in list(doc.part.rels.items())
        if rel.reltype == RT.HYPERLINK and rId not in rids_en_cuerpo
    ]
    for rId in huerfanos:
        doc.part.rels.pop(rId, None)


def construir_docx_producto_bytes(
    boletin: dict[str, Any],
    items: list[dict[str, Any]],
    perfiles_map: dict[str, str],
    *,
    app_base_url: str = "http://localhost:3000",
    ruta_plantilla: Path | str | None = None,
) -> bytes:
    """Genera los bytes de un `.docx` editorial a partir de la plantilla oficial VC."""
    ruta = Path(ruta_plantilla) if ruta_plantilla is not None else RUTA_PLANTILLA_OFICIAL
    doc = Document(str(ruta)) if ruta.exists() else Document()
    _limpiar_hipervinculos_huerfanos(doc)

    if str(boletin.get("estado") or "borrador").strip().lower() == "borrador":
        _agregar_encabezado_borrador(doc)

    titulo_principal = str(
        boletin.get("titulo") or "Boletín de Actualidad Normativa del Sector Energético"
    ).strip()
    _agregar_parrafo_con_estilo(doc, titulo_principal, "VC Título Principal")

    tipo_producto = str(boletin.get("tipo_producto") or "boletin").strip().lower()
    if tipo_producto == "boletin":
        _agregar_introduccion_boletin(doc, boletin, perfiles_map)

    items_ordenados = sorted(items, key=_clave_orden_item)
    servicio_actual: str | None = None
    entidad_actual: str | None = None

    for item in items_ordenados:
        servicio = str(item.get("seccion") or item.get("servicio") or "todos").strip()
        entidad = str(item.get("entidad") or item.get("entidad_emisora") or "otro").strip()

        if servicio != servicio_actual:
            servicio_actual = servicio
            entidad_actual = None
            nombre_servicio = NOMBRES_SERVICIOS.get(servicio, servicio)
            _agregar_parrafo_con_estilo(doc, nombre_servicio, "V.C. Título 1")

        if entidad != entidad_actual:
            entidad_actual = entidad
            nombre_entidad = NOMBRES_ENTIDADES.get(entidad, entidad)
            _agregar_parrafo_con_estilo(doc, nombre_entidad, "VC Numeral")

        _agregar_item_al_documento(doc, item, app_base_url=app_base_url)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
