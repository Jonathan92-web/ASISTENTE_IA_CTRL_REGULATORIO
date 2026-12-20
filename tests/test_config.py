"""Pruebas mínimas de aislamiento, configuración y tarifas del núcleo `normativo`."""

import sys

import pytest

import normativo
from normativo.config import Settings, cargar_configuracion


def test_nucleo_se_importa_sin_reflex() -> None:
    assert normativo.__version__ == "0.1.0"
    assert "reflex" not in sys.modules


def test_cargar_configuracion_sin_modelos_fijos(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "CROMA_API_KEY",
        "GEMINI_API_KEY",
        "GEMINI_MODEL_TRIAGE",
        "GEMINI_MODEL_ANALISIS",
        "GEMINI_MODEL_REDACCION",
        "GEMINI_MAX_USD_MES",
        "GEMINI_THINKING_TRIAGE",
        "GEMINI_THINKING_ANALISIS",
        "GEMINI_THINKING_REDACCION",
        "SUPABASE_URL",
        "SUPABASE_ANON_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    cfg = Settings(_env_file=None)
    assert cfg.croma_api_key is None
    assert cfg.gemini_api_key is None
    assert cfg.gemini_model_triage == ""
    assert cfg.gemini_model_analisis == ""
    assert cfg.gemini_model_redaccion == ""
    assert cfg.gemini_max_usd_mes == 10.0
    assert cfg.gemini_thinking_triage == "low"
    assert cfg.gemini_thinking_analisis == "medium"
    assert cfg.gemini_thinking_redaccion == "medium"


def test_cargar_configuracion_lee_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CROMA_API_KEY", "croma-test-key")
    monkeypatch.setenv("GEMINI_MODEL_TRIAGE", "modelo-triage-test")
    monkeypatch.setenv("GEMINI_MAX_USD_MES", "25.5")
    monkeypatch.setenv("GEMINI_THINKING_ANALISIS", "high")
    monkeypatch.setenv("SUPABASE_URL", "https://ejemplo.supabase.co")

    cfg = cargar_configuracion()
    assert cfg.croma_api_key is not None
    assert cfg.croma_api_key.get_secret_value() == "croma-test-key"
    assert cfg.gemini_model_triage == "modelo-triage-test"
    assert cfg.gemini_max_usd_mes == 25.5
    assert cfg.gemini_thinking_analisis == "high"
    assert cfg.supabase_url == "https://ejemplo.supabase.co"


def test_obtener_modelo_por_rol_falla_si_falta_env() -> None:
    cfg = Settings(
        _env_file=None,
        gemini_model_triage="",
        gemini_model_analisis="modelo-a",
        gemini_model_redaccion="",
    )
    with pytest.raises(ValueError, match="GEMINI_MODEL_TRIAGE"):
        cfg.obtener_modelo_por_rol("triage")
    assert cfg.obtener_modelo_por_rol("analisis") == "modelo-a"
    with pytest.raises(ValueError, match="GEMINI_MODEL_REDACCION"):
        cfg.obtener_modelo_por_rol("redaccion")
    with pytest.raises(ValueError, match="no soportado"):
        cfg.obtener_modelo_por_rol("desconocido")


def test_obtener_thinking_por_rol_valida_valores() -> None:
    cfg = Settings(
        _env_file=None,
        gemini_thinking_triage="low",
        gemini_thinking_analisis="HIGH",
        gemini_thinking_redaccion="invalido",
    )
    assert cfg.obtener_thinking_por_rol("triage") == "low"
    assert cfg.obtener_thinking_por_rol("analisis") == "high"
    with pytest.raises(ValueError, match="Nivel de thinking inválido"):
        cfg.obtener_thinking_por_rol("redaccion")


@pytest.mark.parametrize(
    ("modelo", "esperado"),
    [
        ("gemini-3.5-flash-lite", 2.8),
        ("models/gemini-helium", 9.0),
        ("gemini-4-neon-preview", 18.0),
        ("gemini-4-carbon", 24.0),
        ("modelo-desconocido-xyz", 9.0),
    ],
)
def test_calcular_costo_usd_tarifas_y_fallback(modelo: str, esperado: float) -> None:
    cfg = Settings(_env_file=None)
    assert cfg.calcular_costo_usd(modelo, 1_000_000, 1_000_000) == esperado


def test_calcular_costo_usd_prioriza_tarifas_extra_y_redondea() -> None:
    cfg = Settings(
        _env_file=None,
        gemini_tarifas_extra={"models/mi-modelo": (2.0, 10.0)},
    )
    assert cfg.obtener_tarifa_modelo("mi-modelo") == (2.0, 10.0)
    assert cfg.calcular_costo_usd("mi-modelo", 1_234, 567) == 0.008138
