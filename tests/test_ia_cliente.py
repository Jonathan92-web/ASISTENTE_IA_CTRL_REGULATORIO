"""Pruebas TDD (rojo primero) para cliente Gemini IA, triage y análisis."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import types
from pydantic import SecretStr

from normativo.config import Settings
from normativo.ia.cliente import PresupuestoIAAgotadoError, invocar_estructurado
from normativo.ia.esquemas import (
    EtapaIA,
    Relevancia,
    ResultadoAnalisis,
    ResultadoTriage,
    TriageDecision,
)
from normativo.pipeline.analisis import reanalizar_documento
from normativo.pipeline.triage import ejecutar_triage_documento


class _RespuestaFake:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _TablaFake:
    def __init__(self, nombre: str, filas: list[dict[str, Any]]) -> None:
        self._nombre = nombre
        self._filas = filas
        self._filtros: list[tuple[str, Any]] = []
        self._filtros_gte: list[tuple[str, Any]] = []
        self._operacion = "select"
        self._payload: dict[str, Any] | None = None

    def select(self, *_args: str) -> _TablaFake:
        self._operacion = "select"
        return self

    def eq(self, campo: str, valor: Any) -> _TablaFake:
        self._filtros.append((campo, valor))
        return self

    def gte(self, campo: str, valor: Any) -> _TablaFake:
        self._filtros_gte.append((campo, valor))
        return self

    def order(self, *_args: Any, **_kwargs: Any) -> _TablaFake:
        return self

    def limit(self, _n: int) -> _TablaFake:
        return self

    def insert(self, payload: dict[str, Any]) -> _TablaFake:
        self._operacion = "insert"
        self._payload = dict(payload)
        return self

    def update(self, payload: dict[str, Any]) -> _TablaFake:
        self._operacion = "update"
        self._payload = dict(payload)
        return self

    def upsert(self, payload: dict[str, Any], **_kwargs: Any) -> _TablaFake:
        self._operacion = "upsert"
        self._payload = dict(payload)
        return self

    def _coincide(self, fila: dict[str, Any]) -> bool:
        for campo, valor in self._filtros:
            if fila.get(campo) != valor:
                return False
        for campo, valor in self._filtros_gte:
            actual = fila.get(campo)
            if actual is None or str(actual) < str(valor):
                return False
        return True

    def execute(self) -> _RespuestaFake:
        if self._operacion == "select":
            return _RespuestaFake([fila for fila in self._filas if self._coincide(fila)])

        if self._operacion == "insert" and self._payload is not None:
            nueva = {
                "id": f"{self._nombre}-{len(self._filas) + 1}",
                "created_at": datetime.now(UTC).isoformat(),
                **self._payload,
            }
            self._filas.append(nueva)
            return _RespuestaFake([nueva])

        if self._operacion == "update" and self._payload is not None:
            actualizadas: list[dict[str, Any]] = []
            for fila in self._filas:
                if self._coincide(fila):
                    fila.update(self._payload)
                    actualizadas.append(fila)
            return _RespuestaFake(actualizadas)

        if self._operacion == "upsert" and self._payload is not None:
            doc_id = self._payload.get("documento_id")
            if doc_id is not None:
                for fila in self._filas:
                    if fila.get("documento_id") == doc_id:
                        fila.update(self._payload)
                        return _RespuestaFake([fila])
            nueva = {"id": f"{self._nombre}-{len(self._filas) + 1}", **self._payload}
            self._filas.append(nueva)
            return _RespuestaFake([nueva])

        return _RespuestaFake([])


class _SupabaseFake:
    def __init__(self, tablas: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.tablas: dict[str, list[dict[str, Any]]] = {
            "documentos": [],
            "analisis_ia": [],
            "registros": [],
            **(tablas or {}),
        }

    def table(self, nombre: str) -> _TablaFake:
        if nombre not in self.tablas:
            self.tablas[nombre] = []
        return _TablaFake(nombre, self.tablas[nombre])


class _GenaiModelsFake:
    def __init__(self, respuestas: list[Any]) -> None:
        self._respuestas = list(respuestas)
        self.llamadas: list[dict[str, Any]] = []

    def generate_content(
        self,
        *,
        model: str,
        contents: Any,
        config: Any,
    ) -> Any:
        self.llamadas.append({"model": model, "contents": contents, "config": config})
        if not self._respuestas:
            raise RuntimeError("No hay más respuestas fake configuradas.")
        return self._respuestas.pop(0)


class _GenaiClientFake:
    def __init__(self, respuestas: list[Any]) -> None:
        self.models = _GenaiModelsFake(respuestas)


def _settings_test(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "gemini_api_key": SecretStr("fake-key-for-tests"),
        "gemini_model_triage": "gemini-3.5-flash-lite",
        "gemini_model_analisis": "gemini-helium",
        "gemini_model_redaccion": "gemini-helium",
        "gemini_max_usd_mes": 10.0,
        "gemini_thinking_triage": "low",
        "gemini_thinking_analisis": "medium",
        "gemini_thinking_redaccion": "medium",
    }
    base.update(overrides)
    return Settings(**base)


def _respuesta_gemini(
    text: str,
    *,
    prompt_tokens: int = 1000,
    candidates_tokens: int = 200,
    thoughts_tokens: int = 300,
) -> Any:
    return SimpleNamespace(
        text=text,
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tokens,
            candidates_token_count=candidates_tokens,
            thoughts_token_count=thoughts_tokens,
        ),
    )


def _json_triage(
    *,
    decision: str = "relevante",
    confianza: float = 0.92,
    categoria: str | None = None,
    motivo: str = "Afecta la regulación de energía.",
    acto_particular: bool = False,
) -> str:
    import json

    return json.dumps(
        {
            "decision": decision,
            "categoria": categoria,
            "motivo": motivo,
            "confianza": confianza,
            "acto_particular": acto_particular,
        }
    )


def _json_analisis(*, titulo: str = "Resolución de prueba") -> str:
    import json

    return json.dumps(
        {
            "proposito": "Actualizar criterios regulatorios.",
            "motivacion": "Garantizar confiabilidad del servicio.",
            "servicio": "energia_general",
            "actividad": "distribucion",
            "efecto": "ninguno",
            "normas_afectadas": [],
            "relaciones": [],
            "acciones": [],
            "relevancia": "equipo",
            "pestana_destino": "energia",
            "acto_particular": False,
            "titulo": titulo,
            "objeto": "Establecer criterios de confiabilidad.",
            "titulo_boletin": titulo,
            "highlights": {
                "ideas": [{"etiqueta": "Clave", "texto": "Aplica a distribuidores."}]
            },
        }
    )


# ---------------------------------------------------------------------------
# normativo.ia.cliente
# ---------------------------------------------------------------------------


def test_cortacircuitos_mensual_bloquea_sin_llamar_sdk() -> None:
    hoy_iso = datetime.now(UTC).isoformat()
    sb = _SupabaseFake(
        {
            "analisis_ia": [
                {
                    "id": "ia-1",
                    "documento_id": "doc-x",
                    "etapa": "analisis",
                    "costo_usd": 10.0,
                    "created_at": hoy_iso,
                }
            ]
        }
    )
    genai_fake = _GenaiClientFake([_respuesta_gemini(_json_triage())])
    settings = _settings_test(gemini_max_usd_mes=10.0)

    with pytest.raises(PresupuestoIAAgotadoError):
        invocar_estructurado(
            etapa=EtapaIA.triage,
            esquema=ResultadoTriage,
            system_instruction="Instrucción de prueba",
            contenido="Contenido del documento",
            documento_id="doc-1",
            sb_client=sb,
            genai_client=genai_fake,
            settings=settings,
        )

    assert len(genai_fake.models.llamadas) == 0


def test_invocar_estructurado_config_pdf_costo_y_versionado() -> None:
    sb = _SupabaseFake()
    genai_fake = _GenaiClientFake(
        [
            _respuesta_gemini(
                _json_triage(),
                prompt_tokens=1000,
                candidates_tokens=200,
                thoughts_tokens=300,
            ),
            _respuesta_gemini(
                _json_triage(confianza=0.95),
                prompt_tokens=500,
                candidates_tokens=100,
                thoughts_tokens=100,
            ),
        ]
    )
    settings = _settings_test()
    pdf_bytes = b"%PDF-1.4 contenido simulado"

    res1 = invocar_estructurado(
        etapa=EtapaIA.triage,
        esquema=ResultadoTriage,
        system_instruction="Eres un analista regulatorio.",
        contenido="Epígrafe de prueba",
        documento_id="doc-1",
        sb_client=sb,
        genai_client=genai_fake,
        settings=settings,
        adjuntos=[(pdf_bytes, "application/pdf")],
    )
    assert isinstance(res1, ResultadoTriage)
    assert res1.decision == TriageDecision.relevante

    llamada = genai_fake.models.llamadas[0]
    assert llamada["model"] == settings.gemini_model_triage
    cfg = llamada["config"]
    assert cfg.system_instruction == "Eres un analista regulatorio."
    assert cfg.response_mime_type == "application/json"
    assert cfg.response_schema is ResultadoTriage
    assert cfg.thinking_config.thinking_level == types.ThinkingLevel.LOW

    partes_pdf = [
        p
        for p in llamada["contents"]
        if isinstance(p, types.Part) and p.inline_data is not None
    ]
    assert len(partes_pdf) == 1
    assert partes_pdf[0].inline_data.mime_type == "application/pdf"
    assert partes_pdf[0].inline_data.data == pdf_bytes

    fila_v1 = sb.tablas["analisis_ia"][0]
    assert fila_v1["version"] == 1
    # thoughts_tokens (300) se suma a salida (200) = 500 tokens de salida
    costo_esperado = settings.calcular_costo_usd(settings.gemini_model_triage, 1000, 500)
    assert fila_v1["costo_usd"] == pytest.approx(costo_esperado)

    # Segunda invocación crea fila inmutable version=2
    invocar_estructurado(
        etapa=EtapaIA.triage,
        esquema=ResultadoTriage,
        system_instruction="Eres un analista regulatorio.",
        contenido="Epígrafe de prueba",
        documento_id="doc-1",
        sb_client=sb,
        genai_client=genai_fake,
        settings=settings,
    )
    assert len(sb.tablas["analisis_ia"]) == 2
    assert [f["version"] for f in sb.tablas["analisis_ia"]] == [1, 2]


def test_invocar_estructurado_reintenta_json_invalido_y_acumula_tokens() -> None:
    sb = _SupabaseFake()
    genai_fake = _GenaiClientFake(
        [
            _respuesta_gemini(
                "{json roto",
                prompt_tokens=400,
                candidates_tokens=100,
                thoughts_tokens=50,
            ),
            _respuesta_gemini(
                _json_triage(confianza=0.88),
                prompt_tokens=450,
                candidates_tokens=150,
                thoughts_tokens=100,
            ),
        ]
    )
    settings = _settings_test()

    resultado = invocar_estructurado(
        etapa=EtapaIA.triage,
        esquema=ResultadoTriage,
        system_instruction="Instrucción de prueba",
        contenido="Contenido del documento",
        documento_id="doc-retry",
        sb_client=sb,
        genai_client=genai_fake,
        settings=settings,
    )
    assert resultado.confianza == pytest.approx(0.88)
    assert len(genai_fake.models.llamadas) == 2
    assert len(sb.tablas["analisis_ia"]) == 1
    fila = sb.tablas["analisis_ia"][0]
    assert fila["tokens_entrada"] == 850
    assert fila["tokens_salida"] == 400
    costo_esperado = settings.calcular_costo_usd(settings.gemini_model_triage, 850, 400)
    assert fila["costo_usd"] == pytest.approx(costo_esperado)


# ---------------------------------------------------------------------------
# normativo.pipeline.triage
# ---------------------------------------------------------------------------


def test_triage_escala_si_confianza_menor_a_070() -> None:
    documento: dict[str, Any] = {
        "id": "doc-triage-1",
        "estado": "nuevo",
        "entidad": "creg",
        "epigrafe": "Por la cual se ajustan parámetros técnicos ambiguos.",
        "pistas": {},
    }
    sb = _SupabaseFake({"documentos": [documento]})
    genai_fake = _GenaiClientFake(
        [
            _respuesta_gemini(_json_triage(decision="dudoso", confianza=0.55)),
            _respuesta_gemini(_json_triage(decision="relevante", confianza=0.91)),
        ]
    )
    settings = _settings_test()

    resultado = ejecutar_triage_documento(
        documento,
        sb_client=sb,
        genai_client=genai_fake,
        settings=settings,
    )
    assert resultado.decision == TriageDecision.relevante
    assert len(genai_fake.models.llamadas) == 2
    assert genai_fake.models.llamadas[0]["model"] == settings.gemini_model_triage
    assert genai_fake.models.llamadas[1]["model"] == settings.gemini_model_analisis
    assert (
        genai_fake.models.llamadas[1]["config"].thinking_config.thinking_level
        == types.ThinkingLevel.MEDIUM
    )


def test_triage_protege_acto_particular_de_exclusion() -> None:
    documento: dict[str, Any] = {
        "id": "doc-particular",
        "estado": "nuevo",
        "entidad": "creg",
        "epigrafe": "Por la cual se aprueba el mercado relevante y cargo de distribución",
        "pistas": {"serie": "501", "kind": "particular_resolution"},
    }
    sb = _SupabaseFake({"documentos": [documento]})
    genai_fake = _GenaiClientFake(
        [
            _respuesta_gemini(
                _json_triage(
                    decision="excluir",
                    categoria="administrativo_entidad",
                    confianza=0.90,
                    motivo="Trámite individual de una empresa.",
                    acto_particular=False,
                )
            )
        ]
    )
    settings = _settings_test()

    resultado = ejecutar_triage_documento(
        documento,
        sb_client=sb,
        genai_client=genai_fake,
        settings=settings,
    )
    assert resultado.decision == TriageDecision.dudoso
    assert resultado.acto_particular is True
    fila_triage = sb.tablas["analisis_ia"][0]
    assert "salida_json" not in fila_triage
    # analisis_ia es inmutable: guarda la salida cruda de la IA; el pipeline protege `resultado`
    assert fila_triage["triage_decision"] == "excluir"
    assert fila_triage["triage_motivo"] == "Trámite individual de una empresa."
    assert fila_triage["triage_confianza"] == 0.9
    assert fila_triage["acto_particular"] is False
    assert fila_triage["prompt_version"] == "triage.v1"


# ---------------------------------------------------------------------------
# normativo.pipeline.analisis
# ---------------------------------------------------------------------------


def test_reanalizar_documento_crea_version_2_y_rechaza_aprobado() -> None:
    doc_pendiente: dict[str, Any] = {
        "id": "doc-a1",
        "estado": "pendiente_revision",
        "tipo_documento": "definitivo",
        "entidad": "creg",
        "tipo_norma": "resolucion",
        "numero": "101 070",
        "epigrafe": "Por la cual se establecen lineamientos.",
        "texto_limpio": "Texto completo del documento normativo.",
        "fecha_emision": "2026-12-01",
        "fecha_publicacion": "2026-12-02",
        "url_ubicacion": "https://gestornormativo.creg.gov.co/101070",
        "pistas": {},
    }
    sb = _SupabaseFake(
        {
            "documentos": [doc_pendiente],
            "analisis_ia": [
                {
                    "id": "ia-v1",
                    "documento_id": "doc-a1",
                    "etapa": "analisis",
                    "version": 1,
                    "costo_usd": 0.01,
                    "created_at": datetime.now(UTC).isoformat(),
                }
            ],
            "registros": [
                {
                    "id": "reg-1",
                    "documento_id": "doc-a1",
                    "titulo": "Título anterior",
                    "relevancia": Relevancia.equipo.value,
                }
            ],
        }
    )
    genai_fake = _GenaiClientFake(
        [_respuesta_gemini(_json_analisis(titulo="Título actualizado v2"))]
    )
    settings = _settings_test()

    res = reanalizar_documento(
        doc_pendiente,
        sb_client=sb,
        genai_client=genai_fake,
        settings=settings,
    )
    assert isinstance(res, ResultadoAnalisis)
    assert len(sb.tablas["analisis_ia"]) == 2
    fila_v2 = sb.tablas["analisis_ia"][1]
    assert fila_v2["version"] == 2
    assert "salida_json" not in fila_v2
    assert fila_v2["relevancia"] == "equipo"
    assert fila_v2["proposito"] == "Actualizar criterios regulatorios."
    assert fila_v2["servicio"] == "energia_general"
    assert fila_v2["actividad"] == "distribucion"
    assert fila_v2["efecto"] == "ninguno"
    assert fila_v2["highlights"]["ideas"][0]["texto"] == "Aplica a distribuidores."
    assert fila_v2["highlights_raw"]
    assert fila_v2["pestana_destino"] == "energia"
    assert fila_v2["titulo"] == "Título actualizado v2"
    assert fila_v2["prompt_version"] == "analisis.v1"
    assert sb.tablas["registros"][0]["titulo"] == "Título actualizado v2"

    doc_aprobado: dict[str, Any] = {**doc_pendiente, "id": "doc-aprobado", "estado": "aprobado"}
    with pytest.raises(ValueError, match="aprobado"):
        reanalizar_documento(
            doc_aprobado,
            sb_client=sb,
            genai_client=genai_fake,
            settings=settings,
        )


def test_triage_recorta_extracto_a_4000_caracteres() -> None:
    documento: dict[str, Any] = {
        "id": "doc-largo",
        "estado": "nuevo",
        "entidad": "creg",
        "epigrafe": "Por la cual se ajusta una fórmula.",
        "texto_limpio": "X" * 7000 + "MARCA_FINAL_NO_ENVIAR",
        "pistas": {},
    }
    sb = _SupabaseFake({"documentos": [documento]})
    genai_fake = _GenaiClientFake([_respuesta_gemini(_json_triage(confianza=0.95))])
    settings = _settings_test()

    ejecutar_triage_documento(
        documento,
        sb_client=sb,
        genai_client=genai_fake,
        settings=settings,
    )
    contenido_enviado = genai_fake.models.llamadas[0]["contents"][0]
    assert "MARCA_FINAL_NO_ENVIAR" not in contenido_enviado
    assert "X" * 4000 in contenido_enviado
    assert "X" * 4001 not in contenido_enviado
