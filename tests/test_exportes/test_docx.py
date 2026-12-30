"""Pruebas TDD para redacción IA, generador Word (.docx) y servicios de productos."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from xml.etree import ElementTree as ET

import pytest
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from pydantic import SecretStr

from normativo.config import Settings
from normativo.exportes.docx import (
    RUTA_PLANTILLA_OFICIAL,
    construir_borrador_desde_highlights,
    construir_docx_producto_bytes,
    redactar_item_con_ia,
)
from normativo.exportes.servicios_productos import (
    agregar_item_boletin,
    crear_boletin,
    descargar_docx_guardado,
    eliminar_item_boletin,
    generar_y_guardar_docx_boletin,
    guardar_item_boletin,
    listar_candidatos_producto,
    obtener_boletin_detalle,
    reordenar_items_boletin,
)
from normativo.ia.cliente import ClienteGoogleGenAI, PresupuestoIAAgotadoError
from normativo.ia.esquemas import ResultadoRedaccion
from tests.esquema_sql import (
    validar_columnas,
    validar_columnas_seleccion,
    validar_insercion,
)


class _RespuestaFake:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _TablaEsquemaFake:
    def __init__(self, nombre: str, filas: list[dict[str, Any]]) -> None:
        self._nombre = nombre
        self._filas = filas
        self._operacion = "select"
        self._payload: dict[str, Any] | None = None
        self._filtros: list[tuple[str, str, Any]] = []
        self._order_col: str | None = None
        self._order_desc: bool = False
        self._limit: int | None = None

    def select(self, expresion: str = "*") -> _TablaEsquemaFake:
        validar_columnas_seleccion(self._nombre, expresion)
        self._operacion = "select"
        return self

    def eq(self, campo: str, valor: Any) -> _TablaEsquemaFake:
        validar_columnas(self._nombre, [campo])
        self._filtros.append(("eq", campo, valor))
        return self

    def in_(self, campo: str, valores: list[Any]) -> _TablaEsquemaFake:
        validar_columnas(self._nombre, [campo])
        self._filtros.append(("in", campo, list(valores)))
        return self

    def gte(self, campo: str, valor: Any) -> _TablaEsquemaFake:
        validar_columnas(self._nombre, [campo])
        self._filtros.append(("gte", campo, valor))
        return self

    def order(self, campo: str, desc: bool = False) -> _TablaEsquemaFake:
        validar_columnas(self._nombre, [campo])
        self._order_col = campo
        self._order_desc = desc
        return self

    def limit(self, n: int) -> _TablaEsquemaFake:
        self._limit = n
        return self

    def insert(self, payload: dict[str, Any]) -> _TablaEsquemaFake:
        validar_insercion(self._nombre, payload)
        self._operacion = "insert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> _TablaEsquemaFake:
        validar_columnas(self._nombre, list(payload))
        self._operacion = "update"
        self._payload = dict(payload)
        return self

    def delete(self) -> _TablaEsquemaFake:
        self._operacion = "delete"
        return self

    def _coincide(self, fila: dict[str, Any]) -> bool:
        for op, campo, valor in self._filtros:
            actual = fila.get(campo)
            if op == "eq" and actual != valor:
                return False
            if op == "in" and actual not in valor:
                return False
            if op == "gte" and (actual is None or str(actual) < str(valor)):
                return False
        return True

    def execute(self) -> _RespuestaFake:
        if self._operacion == "select":
            filas = [dict(f) for f in self._filas if self._coincide(f)]
            if self._order_col is not None:
                col = self._order_col
                filas.sort(
                    key=lambda f: (f.get(col) is None, str(f.get(col) or "")),
                    reverse=self._order_desc,
                )
            if self._limit is not None:
                filas = filas[: self._limit]
            return _RespuestaFake(filas)

        if self._operacion == "insert" and self._payload is not None:
            nueva = {
                "id": f"{self._nombre}-{len(self._filas) + 1}",
                "created_at": datetime.now(UTC).isoformat(),
                "updated_at": datetime.now(UTC).isoformat(),
                **self._payload,
            }
            if self._nombre == "boletines" and "estado" not in nueva:
                nueva["estado"] = "borrador"
            self._filas.append(nueva)
            return _RespuestaFake([dict(nueva)])

        if self._operacion == "update" and self._payload is not None:
            actualizadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if self._coincide(fila):
                    fila.update(self._payload)
                    fila["updated_at"] = datetime.now(UTC).isoformat()
                    actualizadas.append(dict(fila))
            return _RespuestaFake(actualizadas)

        if self._operacion == "delete":
            restantes: list[dict[str, Any]] = []
            eliminadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if self._coincide(fila):
                    eliminadas.append(dict(fila))
                else:
                    restantes.append(fila)
            self._filas[:] = restantes
            return _RespuestaFake(eliminadas)

        return _RespuestaFake([])


class _BucketFake:
    def __init__(self, nombre: str, store: dict[tuple[str, str], bytes]) -> None:
        self._nombre = nombre
        self._store = store
        self.uploads: list[tuple[str, bytes, dict[str, Any] | None]] = []

    def upload(
        self,
        path: str,
        file: bytes,
        file_options: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        self._store[(self._nombre, path)] = bytes(file)
        self.uploads.append((path, bytes(file), file_options))
        return {"path": path}

    def download(self, path: str) -> bytes:
        return self._store[(self._nombre, path)]


class _StorageFake:
    def __init__(self) -> None:
        self.store: dict[tuple[str, str], bytes] = {}
        self.buckets: dict[str, _BucketFake] = {}

    def from_(self, nombre: str) -> _BucketFake:
        if nombre not in self.buckets:
            self.buckets[nombre] = _BucketFake(nombre, self.store)
        return self.buckets[nombre]


class _SupabaseEsquemaFake:
    def __init__(self, tablas: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.tablas: dict[str, list[dict[str, Any]]] = {
            "perfiles": [],
            "documentos": [],
            "registros": [],
            "proyectos_ley": [],
            "analisis_ia": [],
            "boletines": [],
            "boletin_items": [],
            **(tablas or {}),
        }
        self.storage = _StorageFake()

    def table(self, nombre: str) -> _TablaEsquemaFake:
        if nombre not in self.tablas:
            self.tablas[nombre] = []
        return _TablaEsquemaFake(nombre, self.tablas[nombre])


class _GenaiModelsFake:
    def __init__(self, respuestas: list[Any]) -> None:
        self._respuestas = list(respuestas)
        self.llamadas: list[dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        self.llamadas.append({"model": model, "contents": contents, "config": config})
        return self._respuestas.pop(0)


class _GenaiClientFake:
    def __init__(self, respuestas: list[Any]) -> None:
        self.models = _GenaiModelsFake(respuestas)


def _settings_test(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "gemini_api_key": SecretStr("fake-key-test"),
        "gemini_model_triage": "gemini-3.5-flash-lite",
        "gemini_model_analisis": "gemini-helium",
        "gemini_model_redaccion": "gemini-helium",
        "gemini_max_usd_mes": 10.0,
        "gemini_thinking_redaccion": "medium",
    }
    base.update(overrides)
    return Settings(**base)


def _respuesta_gemini(payload: dict[str, Any]) -> Any:
    return SimpleNamespace(
        text=json.dumps(payload, ensure_ascii=False),
        usage_metadata=SimpleNamespace(
            prompt_token_count=800,
            candidates_token_count=220,
            thoughts_token_count=100,
        ),
    )


def _doc_y_registro_aprobado(
    doc_id: str = "doc-1",
    *,
    estado: str = "aprobado",
    entidad: str = "creg",
    servicio: str = "energia_general",
    url: str | None = "https://gestornormativo.creg.gov.co/res/101070?utm_source=web&_gl=abc123",
    origen_captura: str = "automatico_programado",
    que_implica: str | None = "Las empresas deben ajustar sus reportes en 30 días.",
) -> tuple[dict[str, Any], dict[str, Any]]:
    doc = {
        "id": doc_id,
        "origen_captura": origen_captura,
        "entidad_emisora": entidad,
        "tipo_norma": "resolucion",
        "tipo_documento": "definitivo",
        "numero": "101 070",
        "numero_norm": "101070",
        "epigrafe": "Por la cual se actualizan reglas del mercado mayorista.",
        "fecha_emision": "2026-12-05",
        "fecha_publicacion": "2026-12-08",
        "url_ubicacion": url,
        "clave_dedupe": f"f|{doc_id}",
        "estado": estado,
    }
    reg = {
        "documento_id": doc_id,
        "servicio": servicio,
        "actividad": "comercializacion",
        "entidad_emisora": entidad,
        "tipo_norma": "resolucion",
        "tipo_documento": "definitivo",
        "numero": "101 070",
        "fecha_emision": "2026-12-05",
        "fecha_publicacion": "2026-12-08",
        "corte_mes": "2026-12",
        "titulo": "Ajuste reglas mercado mayorista",
        "titulo_boletin": "Actualización de reglas del mercado mayorista de energía",
        "objeto": "Actualizar las reglas aplicables al mercado mayorista.",
        "proposito": "Mejorar la transparencia tarifaria.",
        "motivacion": "Volatilidad de precios en bolsa.",
        "highlights_raw": "- Alcance: Aplica a comercializadores.\n- Plazo: Vigencia inmediata.",
        "highlights": {
            "contexto": "La CREG actualizó reglas de reporte.",
            "ideas": [
                {"etiqueta": "Alcance", "texto": "Aplica a comercializadores."},
                {"etiqueta": "Plazo", "texto": "Vigencia inmediata."},
            ],
        },
        "efecto": "modifica",
        "ubicacion_url": url,
        "pestana_destino": "energia",
        "relevancia": "equipo_publico",
        "producto_final": True,
        "que_implica": que_implica,
    }
    return doc, reg


# ---------------------------------------------------------------------------
# Esquema ResultadoRedaccion
# ---------------------------------------------------------------------------


def test_resultado_redaccion_valida_y_normaliza() -> None:
    res = ResultadoRedaccion(
        titulo_sugerido="  Nuevo cargo de confiabilidad  ",
        parrafos=["  Primer párrafo.  ", "", "   ", "Segundo párrafo."],
        que_implica="   ",
    )
    assert res.titulo_sugerido == "Nuevo cargo de confiabilidad"
    assert res.parrafos == ["Primer párrafo.", "Segundo párrafo."]
    assert res.que_implica is None
    assert res.texto_redaccion == "Primer párrafo.\n\nSegundo párrafo."

    with pytest.raises(ValueError):
        ResultadoRedaccion(titulo_sugerido="   ", parrafos=["Algo"])
    with pytest.raises(ValueError):
        ResultadoRedaccion(titulo_sugerido="Título", parrafos=["   "])


# ---------------------------------------------------------------------------
# Borrador determinista y Redacción IA
# ---------------------------------------------------------------------------


def test_construir_borrador_desde_highlights_sin_ia() -> None:
    _, reg = _doc_y_registro_aprobado()
    borrador = construir_borrador_desde_highlights(reg)
    assert borrador["titulo"] == "Actualización de reglas del mercado mayorista de energía"
    assert "La CREG actualizó reglas de reporte." in borrador["texto"]
    assert "Alcance" in borrador["texto"]
    assert borrador["que_implica"] == "Las empresas deben ajustar sus reportes en 30 días."


@pytest.mark.parametrize("estado", ["pendiente_revision", "rechazado", "descartado"])
def test_redactar_item_con_ia_rechaza_documento_no_aprobado(estado: str) -> None:
    doc, reg = _doc_y_registro_aprobado(estado=estado)
    sb = _SupabaseEsquemaFake({"documentos": [doc], "registros": [reg]})
    genai_fake = _GenaiClientFake([])
    cliente = ClienteGoogleGenAI(settings=_settings_test(), genai_client=genai_fake)

    with pytest.raises(ValueError, match="aprobado"):
        redactar_item_con_ia(
            "boletin",
            documento_id=doc["id"],
            settings=_settings_test(),
            sb_pipeline=sb,
            cliente_ia=cliente,
        )
    assert len(genai_fake.models.llamadas) == 0


def test_redactar_item_con_ia_persiste_analisis_inmutable_y_usa_rol_redaccion() -> None:
    doc, reg = _doc_y_registro_aprobado(estado="aprobado")
    sb = _SupabaseEsquemaFake({"documentos": [doc], "registros": [reg]})
    genai_fake = _GenaiClientFake(
        [
            _respuesta_gemini(
                {
                    "titulo_sugerido": "CREG actualiza reglas del mercado mayorista",
                    "parrafos": [
                        "La CREG expidió la Resolución 101 070 de 2026 con el fin de "
                        "actualizar las reglas del mercado mayorista de energía.",
                        "La medida fortalece la transparencia en los reportes de agentes.",
                    ],
                    "que_implica": "Los comercializadores deben actualizar sus reportes.",
                }
            )
        ]
    )
    settings = _settings_test(gemini_model_redaccion="gemini-helium")
    cliente = ClienteGoogleGenAI(settings=settings, genai_client=genai_fake)

    resultado = redactar_item_con_ia(
        "boletin",
        documento_id=doc["id"],
        settings=settings,
        sb_pipeline=sb,
        cliente_ia=cliente,
    )

    assert len(genai_fake.models.llamadas) == 1
    assert genai_fake.models.llamadas[0]["model"] == "gemini-helium"
    assert resultado["titulo"] == "CREG actualiza reglas del mercado mayorista"
    assert "Resolución 101 070 de 2026" in resultado["texto"]
    assert resultado["que_implica"] == "Los comercializadores deben actualizar sus reportes."
    assert len(sb.tablas["analisis_ia"]) == 1
    fila = sb.tablas["analisis_ia"][0]
    assert fila["etapa"] == "redaccion"
    assert fila["version"] == 1
    assert fila["titulo_boletin"] == "CREG actualiza reglas del mercado mayorista"
    assert fila["texto_redaccion"] == resultado["texto"]
    assert fila["que_implica"] == resultado["que_implica"]


def test_redactar_item_con_ia_respeta_cortacircuitos() -> None:
    doc, reg = _doc_y_registro_aprobado(estado="aprobado")
    sb = _SupabaseEsquemaFake(
        {
            "documentos": [doc],
            "registros": [reg],
            "analisis_ia": [
                {
                    "id": "ia-1",
                    "documento_id": "otro",
                    "etapa": "analisis",
                    "version": 1,
                    "modelo": "gemini-helium",
                    "prompt_version": "analisis.v1",
                    "tokens_entrada": 1000,
                    "tokens_salida": 1000,
                    "costo_usd": 10.5,
                    "created_at": datetime.now(UTC).isoformat(),
                }
            ],
        }
    )
    settings = _settings_test(gemini_max_usd_mes=10.0)
    genai_fake = _GenaiClientFake([])
    cliente = ClienteGoogleGenAI(settings=settings, genai_client=genai_fake)

    with pytest.raises(PresupuestoIAAgotadoError):
        redactar_item_con_ia(
            "boletin",
            documento_id=doc["id"],
            settings=settings,
            sb_pipeline=sb,
            cliente_ia=cliente,
        )
    assert len(genai_fake.models.llamadas) == 0


# ---------------------------------------------------------------------------
# Generador Word (.docx)
# ---------------------------------------------------------------------------


def test_construir_docx_boletin_preserva_plantilla_estilos_orden_e_hipervinculos() -> None:
    assert RUTA_PLANTILLA_OFICIAL.exists()
    perfiles = {
        "u-1": "Ana Pérez",
        "u-2": "Carlos Gómez",
    }
    boletin = {
        "id": "bol-1",
        "tipo_producto": "boletin",
        "numero_edicion": 7,
        "periodo": "2026-12",
        "titulo": "Boletín de Actualidad Normativa del Sector Energético",
        "elaborado_por": "u-1",
        "dirigido_por": "u-2",
        "estado": "borrador",
    }
    items = [
        {
            "id": "it-2",
            "documento_id": "doc-subido",
            "proyecto_ley_id": None,
            "seccion": "gas_natural",
            "entidad": "mme",
            "tipo_norma": "decreto",
            "orden": 1,
            "titulo": "Lineamientos de abastecimiento de gas",
            "texto": "El MME expidió el Decreto 1234 de 2026.\n\nAplica a transportadores.",
            "que_implica": "Revisar contratos de transporte firme.",
            "url_ubicacion": None,
            "origen_captura": "documento_subido",
        },
        {
            "id": "it-1",
            "documento_id": "doc-creg",
            "proyecto_ley_id": None,
            "seccion": "energia_general",
            "entidad": "creg",
            "tipo_norma": "resolucion",
            "orden": 2,
            "titulo": "Actualización de cargos de transmisión",
            "texto": "La CREG expidió la Resolución 101 070 de 2026.",
            "que_implica": None,
            "url_ubicacion": (
                "https://gestornormativo.creg.gov.co/res/101070?utm_source=boletin&_gl=999"
            ),
            "origen_captura": "automatico_programado",
        },
        {
            "id": "it-3",
            "documento_id": "doc-upme",
            "proyecto_ley_id": None,
            "seccion": "energia_general",
            "entidad": "upme",
            "tipo_norma": "circular",
            "orden": 3,
            "titulo": "Convocatoria plan de expansión",
            "texto": "La UPME publicó circular informativa.",
            "que_implica": None,
            "url_ubicacion": "https://www1.upme.gov.co/circulares/2026",
            "origen_captura": "automatico_programado",
        },
    ]

    docx_bytes = construir_docx_producto_bytes(
        boletin,
        items,
        perfiles,
        app_base_url="https://control.viable.co",
    )
    assert docx_bytes[:2] == b"PK"

    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        media = [n for n in zf.namelist() if n.startswith("word/media/")]
        assert len(media) >= 1
        doc_xml = zf.read("word/document.xml").decode("utf-8")
        assert "<w:hyperlink" in doc_xml
        root = ET.fromstring(doc_xml)
        _ = root

    doc = Document(io.BytesIO(docx_bytes))
    seccion0 = doc.sections[0]
    header_txt = " ".join(p.text for p in seccion0.header.paragraphs)
    footer_txt = " ".join(p.text for p in seccion0.footer.paragraphs)
    assert "Privado y Confidencial" in header_txt
    assert "www.viableconsultores.com" in footer_txt

    textos = [p.text for p in doc.paragraphs]
    estilos = {p.style.name for p in doc.paragraphs if p.style is not None}
    assert "VC Título Principal" in estilos
    assert "V.C. Título 1" in estilos
    assert "VC Numeral" in estilos
    assert "VC Numeral 2" in estilos
    assert "Normal" in estilos

    texto_completo = "\n".join(textos)
    assert "Boletín de Actualidad Normativa del Sector Energético No. 07" in texto_completo
    assert "diciembre de 2026" in texto_completo
    assert "Ana Pérez" in texto_completo
    assert "Carlos Gómez" in texto_completo
    assert "BORRADOR" in texto_completo.upper()

    # Nombres institucionales completos y orden Servicio -> Entidad
    pos_creg = texto_completo.index("Comisión de Regulación de Energía y Gas (CREG)")
    pos_upme = texto_completo.index("Unidad de Planeación Minero – Energética (UPME)")
    pos_mme = texto_completo.index("Ministerio de Minas y Energía (MME)")
    assert pos_creg < pos_upme < pos_mme

    assert "Resolución | Actualización de cargos de transmisión" in texto_completo
    assert "Decreto | Lineamientos de abastecimiento de gas" in texto_completo
    assert "¿Qué implica?" in texto_completo
    assert "Revisar contratos de transporte firme." in texto_completo
    assert "Consulte la norma:" in texto_completo

    # Verificar hipervínculos OOXML limpios y fallback para documento_subido
    hyperlinks = [
        rel.target_ref
        for rel in doc.part.rels.values()
        if rel.reltype == RT.HYPERLINK
    ]
    assert "https://gestornormativo.creg.gov.co/res/101070" in hyperlinks
    assert all("utm_source" not in h and "_gl" not in h for h in hyperlinks)
    assert "https://control.viable.co/documentos/doc-subido" in hyperlinks


def test_construir_docx_nota_prensa_y_articulo_sin_edicion() -> None:
    perfiles = {"u-1": "Ana Pérez"}
    item = {
        "id": "it-1",
        "documento_id": "doc-sspd",
        "seccion": "energia_general",
        "entidad": "sspd",
        "tipo_norma": "circular",
        "orden": 1,
        "titulo": "Seguimiento a calidad del servicio",
        "texto": "La SSPD emitió directrices de reporte.",
        "que_implica": None,
        "url_ubicacion": "https://www.superservicios.gov.co/circular-1",
    }

    for tipo in ("nota_prensa", "articulo"):
        boletin = {
            "id": f"bol-{tipo}",
            "tipo_producto": tipo,
            "numero_edicion": None,
            "periodo": "2026-12",
            "titulo": f"Título de {tipo}",
            "elaborado_por": "u-1",
            "dirigido_por": None,
            "estado": "final",
        }
        data = construir_docx_producto_bytes(boletin, [item], perfiles)
        doc = Document(io.BytesIO(data))
        texto_completo = "\n".join(p.text for p in doc.paragraphs)
        assert f"Título de {tipo}" in texto_completo
        assert "Superintendencia de Servicios Públicos Domiciliarios (SSPD)" in texto_completo
        assert "BORRADOR PARA REVISIÓN" not in texto_completo.upper()


# ---------------------------------------------------------------------------
# servicios_productos.py (validado contra esquema SQL real)
# ---------------------------------------------------------------------------


def test_servicios_productos_crud_y_guardado_storage() -> None:
    doc1, reg1 = _doc_y_registro_aprobado("doc-1", estado="aprobado", entidad="creg")
    doc2, reg2 = _doc_y_registro_aprobado("doc-2", estado="aprobado", entidad="cr")
    doc_pend, reg_pend = _doc_y_registro_aprobado("doc-pend", estado="pendiente_revision")
    proyecto = {
        "id": "pl-1",
        "clave_dedupe": "cr|pl|123",
        "origen_captura": "automatico_programado",
        "numero_camara": "123/2026C",
        "numero_senado": "045/2026S",
        "tema": "Transición energética justa",
        "servicio": "energia_renovable",
        "highlights_raw": "Impulsa energías renovables.",
        "estado_revision": "aprobado",
        "producto_final": True,
        "ubicacion_url": "https://congreso.gov.co/pl-123",
    }

    sb = _SupabaseEsquemaFake(
        {
            "perfiles": [
                {
                    "id": "u-1",
                    "nombre": "Ana Pérez",
                    "iniciales": "AP",
                    "rol": "abogado",
                    "activo": True,
                }
            ],
            "documentos": [doc1, doc2, doc_pend],
            "registros": [reg1, reg2, reg_pend],
            "proyectos_ley": [proyecto],
            "boletines": [
                {
                    "id": "bol-prev",
                    "tipo_producto": "boletin",
                    "numero_edicion": 4,
                    "periodo": "2026-11",
                    "titulo": "Boletín previo",
                    "elaborado_por": "u-1",
                    "dirigido_por": "u-1",
                    "estado": "publicado",
                }
            ],
        }
    )

    candidatos = listar_candidatos_producto(sb)
    ids_docs = [c["documento_id"] for c in candidatos if c.get("documento_id")]
    ids_pl = [c["proyecto_ley_id"] for c in candidatos if c.get("proyecto_ley_id")]
    assert set(ids_docs) == {"doc-1", "doc-2"}
    assert "doc-pend" not in ids_docs
    assert ids_pl == ["pl-1"]

    nuevo = crear_boletin(
        sb,
        tipo_producto="boletin",
        titulo="Boletín Diciembre 2026",
        periodo="2026-12",
        elaborado_por="u-1",
        dirigido_por="u-1",
    )
    assert nuevo["numero_edicion"] == 5

    # Rechazar documento no aprobado
    with pytest.raises(ValueError, match="aprobado"):
        agregar_item_boletin(sb, nuevo["id"], documento_id="doc-pend")

    it1 = agregar_item_boletin(sb, nuevo["id"], documento_id="doc-1")
    it2 = agregar_item_boletin(sb, nuevo["id"], proyecto_ley_id="pl-1")
    assert it1["orden"] == 1
    assert it2["orden"] == 2

    # Editar item: nunca escribe que_implica en boletin_items, sí actualiza registros.que_implica
    guardar_item_boletin(
        sb,
        it1["id"],
        titulo="Título editado",
        texto="Texto editorial editado.",
        que_implica="Impacto actualizado en registros.",
    )
    assert "que_implica" not in sb.tablas["boletin_items"][0]
    reg_actualizado = next(r for r in sb.tablas["registros"] if r["documento_id"] == "doc-1")
    assert reg_actualizado["que_implica"] == "Impacto actualizado en registros."

    # Reordenar
    reordenar_items_boletin(sb, nuevo["id"], [it2["id"], it1["id"]])
    detalle = obtener_boletin_detalle(sb, nuevo["id"])
    assert [i["id"] for i in detalle["items"]] == [it2["id"], it1["id"]]
    assert detalle["items"][1]["que_implica"] == "Impacto actualizado en registros."

    # Generar y guardar en Storage
    ruta = generar_y_guardar_docx_boletin(sb, nuevo["id"])
    assert ruta.endswith(".docx")
    bol_db = next(b for b in sb.tablas["boletines"] if b["id"] == nuevo["id"])
    assert bol_db["archivo_storage_path"] == ruta

    bucket = sb.storage.buckets["productos-generados"]
    assert len(bucket.uploads) == 1
    assert bucket.uploads[0][2] is not None
    assert bucket.uploads[0][2].get("upsert") == "true"

    descargado = descargar_docx_guardado(sb, ruta)
    assert descargado == bucket.uploads[0][1]

    # Eliminar item
    eliminar_item_boletin(sb, it2["id"])
    detalle2 = obtener_boletin_detalle(sb, nuevo["id"])
    assert [i["id"] for i in detalle2["items"]] == [it1["id"]]
